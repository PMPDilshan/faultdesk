"""Release rules: the gate, the pipeline graph and the deploy checks."""

import io
import json
import subprocess
import sys

import pytest
from botocore.exceptions import ClientError

import deploy_approved as deploy
import gate
import pipeline_definition
from conftest import ROOT

ARN = "arn:aws:sagemaker:us-east-1:123456789012:model-package/faultdesk-models/2"
PLATFORM = {"ImageRepositoryUri": "123456789012.dkr.ecr.us-east-1.amazonaws.com/repo",
            "ArtifactBucket": "bucket", "ServingRoleArn": "role"}


def package(**changes):
    return {"ModelApprovalStatus": "Approved", "ModelPackageStatus": "Completed",
            "CustomerMetadataProperties": {"ReleaseVersion": "v2"},
            "InferenceSpecification": {
                "Containers": [{"Image": PLATFORM["ImageRepositoryUri"] + "@sha256:" + "a" * 64,
                                "ModelDataUrl": "s3://bucket/training-output/x/output/model.tar.gz"}],
                "SupportedRealtimeInferenceInstanceTypes": ["ml.t2.medium"]}, **changes}


def report(f1, recall):
    return {"metrics": {"macro_f1": {"value": f1}, "security_recall": {"value": recall}}}


@pytest.mark.parametrize("f1,recall,problems", [(0.7, 0.8, 0), (0.69, 0.9, 1), (0.9, 0.79, 1), (0.1, 0.1, 2),
                                                (float("nan"), 0.9, 1)])
def test_gate(f1, recall, problems):
    criteria = json.loads(gate.CRITERIA.read_text())
    assert len(gate.failures(report(f1, recall), criteria)) == problems


def test_gate_fails_closed_on_missing_metric():
    with pytest.raises(KeyError):
        gate.failures({"metrics": {}}, json.loads(gate.CRITERIA.read_text()))


def test_pipeline_uses_the_same_thresholds_and_requires_approval():
    graph = pipeline_definition.build(bucket="b", data_uri="s3://b/d", training_image="t", serving_image="s",
                                      job_role="r", group="g", version="v1")
    criteria = json.loads(gate.CRITERIA.read_text())
    defaults = {item["Name"]: item["DefaultValue"] for item in graph["Parameters"]}
    assert defaults["MinimumMacroF1"] == criteria["minimum_macro_f1"]
    assert defaults["MinimumSecurityRecall"] == criteria["minimum_security_recall"]
    check = graph["Steps"][-1]["Arguments"]
    assert check["IfSteps"][0]["Arguments"]["ModelApprovalStatus"] == "PendingManualApproval"
    assert check["ElseSteps"][0]["Type"] == "Fail"


def test_approved_package_is_accepted():
    version, parameters = deploy.check_package(package(), ARN, PLATFORM)
    assert version == "v2" and parameters["ModelPackageArn"] == ARN


@pytest.mark.parametrize("changes", [{"ModelApprovalStatus": "PendingManualApproval"},
                                     {"ModelApprovalStatus": "Rejected"}, {"ModelPackageStatus": "Failed"},
                                     {"CustomerMetadataProperties": {}}])
def test_unapproved_or_incomplete_package_is_refused(changes):
    with pytest.raises(deploy.Refused):
        deploy.check_package(package(**changes), ARN, PLATFORM)


def test_foreign_package_group_is_refused():
    with pytest.raises(deploy.Refused):
        deploy.check_package(package(), ARN.replace("faultdesk-models", "other"), PLATFORM)


class FakeAws:
    """Just enough CloudFormation and SageMaker to run main() end to end."""

    def __init__(self, answers, approval="Approved"):
        self.answers, self.approval, self.updates = answers, approval, []
        self.running = {"ModelPackageArn": ARN[:-1] + "1", "ImageUri": "old"}

    def client(self, _name):
        return self

    def describe_stacks(self, StackName):
        if StackName.endswith("platform"):
            values = [{"OutputKey": k, "OutputValue": v} for k, v in PLATFORM.items()]
            return {"Stacks": [{"Outputs": values}]}
        values = [{"ParameterKey": k, "ParameterValue": v} for k, v in self.running.items()]
        return {"Stacks": [{"StackStatus": "UPDATE_COMPLETE", "Parameters": values}]}

    def describe_model_package(self, ModelPackageName):
        return package(ModelApprovalStatus=self.approval)

    def update_stack(self, **arguments):
        values = {p["ParameterKey"]: p["ParameterValue"] for p in arguments["Parameters"]}
        self.updates.append(values["ModelPackageArn"])

    def get_waiter(self, _name):
        return self

    def wait(self, **_arguments):
        pass

    def invoke_endpoint(self, **_arguments):
        answer = {"category": "line_fault", "score": 0.9, "modelVersion": self.answers}
        return {"Body": io.BytesIO(json.dumps(answer).encode())}


def run(monkeypatch, fake):
    monkeypatch.setattr(deploy, "boto3", fake)
    monkeypatch.setattr(sys, "argv", ["deploy_approved.py", ARN])
    try:
        deploy.main()
        return 0
    except SystemExit as stop:
        return stop.code


def test_deploy_verifies_version_and_names_rollback_target(monkeypatch, capsys):
    fake = FakeAws("v2")
    assert run(monkeypatch, fake) == 0 and fake.updates == [ARN]
    assert "Rollback target" in capsys.readouterr().out


def test_pending_package_changes_nothing(monkeypatch):
    fake = FakeAws("v2", approval="PendingManualApproval")
    assert run(monkeypatch, fake) == 3 and fake.updates == []


def test_failed_verification_restores_previous_release(monkeypatch):
    fake = FakeAws("wrong")
    assert run(monkeypatch, fake) == 1 and fake.updates == [ARN, ARN[:-1] + "1"]


def test_missing_stack_means_first_deployment():
    class Missing:
        def describe_stacks(self, StackName):
            raise ClientError({"Error": {"Code": "ValidationError", "Message": "Stack does not exist"}}, "x")
    assert deploy.current_parameters(Missing()) is None


def test_local_gate_script_rejects_the_bad_model():
    done = subprocess.run(["bash", "scripts/local-gate-test.sh"], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0 and "GATE REJECTED bad-local" in done.stdout, done.stdout + done.stderr
