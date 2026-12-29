"""Build the SageMaker Pipelines graph: Train -> Evaluate -> quality gate -> Register or Fail.

The graph layout is adapted from the workshop. Changes here: training runs as a Processing job, thresholds come from
config/release-criteria.json, the gate checks two metrics, and a CorruptLabels parameter
lets the rejection path run in the cloud.
"""

import json
from pathlib import Path

CRITERIA = Path(__file__).resolve().parents[1] / "config/release-criteria.json"


def build(*, bucket, data_uri, training_image, serving_image, job_role, group, version,
          training_type="ml.t3.medium", evaluation_type="ml.t3.medium", serving_type="ml.t2.medium"):
    criteria = json.loads(CRITERIA.read_text())
    report_parts = [f"s3://{bucket}/evaluation-output", {"Get": "Execution.PipelineExecutionId"}]

    def join(parts):
        return {"Std:Join": {"On": "/", "Values": parts}}

    model_parts = [f"s3://{bucket}/training-output", {"Get": "Execution.PipelineExecutionId"}]
    model_uri = join([*model_parts, "model.tar.gz"])

    def processing_input(name, uri):
        return {"InputName": name, "S3Input": {
            "S3Uri": uri, "LocalPath": f"/opt/ml/processing/{name}", "S3DataType": "S3Prefix",
            "S3InputMode": "File", "S3DataDistributionType": "FullyReplicated"}}

    # Training runs as a Processing job. New AWS accounts have no quota for CPU training jobs,
    # and this small model does not need a GPU. The container and train.py are unchanged.
    train = {"Name": "TrainModel", "Type": "Processing", "Arguments": {
        "RoleArn": job_role,
        "AppSpecification": {
            "ImageUri": training_image,
            "ContainerEntrypoint": ["sh", "-c",
                "python /opt/program/train.py && "
                "tar -czf /opt/ml/processing/output/model.tar.gz -C /tmp/model ."]},
        "Environment": {"MODEL_VERSION": version, "CORRUPT_LABELS": {"Get": "Parameters.CorruptLabels"},
                        "DATA_PATH": "/opt/ml/processing/data/tickets.csv", "MODEL_DIR": "/tmp/model"},
        "ProcessingInputs": [processing_input("data", data_uri)],
        "ProcessingResources": {"ClusterConfig": {
            "InstanceCount": 1, "InstanceType": training_type, "VolumeSizeInGB": 10}},
        "ProcessingOutputConfig": {"Outputs": [{"OutputName": "model", "S3Output": {
            "S3Uri": join(model_parts), "LocalPath": "/opt/ml/processing/output",
            "S3UploadMode": "EndOfJob"}}]},
        "NetworkConfig": {"EnableNetworkIsolation": True},
        "StoppingCondition": {"MaxRuntimeInSeconds": 900},
    }}
    evaluate = {"Name": "EvaluateModel", "Type": "Processing", "DependsOn": ["TrainModel"],
        "PropertyFiles": [{"PropertyFileName": "EvaluationReport", "OutputName": "evaluation",
                           "FilePath": "evaluation.json"}],
        "Arguments": {
            "RoleArn": job_role,
            "AppSpecification": {
                "ImageUri": training_image,
                "ContainerEntrypoint": ["python", "/opt/program/evaluate.py"],
                "ContainerArguments": ["--model", "/opt/ml/processing/model/model.tar.gz",
                                       "--data", "/opt/ml/processing/data/tickets.csv",
                                       "--report", "/opt/ml/processing/evaluation/evaluation.json"]},
            "ProcessingInputs": [processing_input("model", model_uri), processing_input("data", data_uri)],
            "ProcessingResources": {"ClusterConfig": {
                "InstanceCount": 1, "InstanceType": evaluation_type, "VolumeSizeInGB": 10}},
            "ProcessingOutputConfig": {"Outputs": [{"OutputName": "evaluation", "S3Output": {
                "S3Uri": join(report_parts), "LocalPath": "/opt/ml/processing/evaluation",
                "S3UploadMode": "EndOfJob"}}]},
            "NetworkConfig": {"EnableNetworkIsolation": True},
            "StoppingCondition": {"MaxRuntimeInSeconds": 900},
        }}
    register = {"Name": "RegisterCandidate", "Type": "RegisterModel", "Arguments": {
        "ModelPackageGroupName": group,
        "ModelPackageDescription": f"Ticket classifier {version}",
        "ModelApprovalStatus": "PendingManualApproval",
        "SkipModelValidation": "All",
        "CustomerMetadataProperties": {"ReleaseVersion": version},
        "InferenceSpecification": {
            "Containers": [{"Image": serving_image, "ModelDataUrl": model_uri}],
            "SupportedContentTypes": ["application/json"],
            "SupportedResponseMIMETypes": ["application/json"],
            "SupportedRealtimeInferenceInstanceTypes": [serving_type]},
        "ModelMetrics": {"ModelQuality": {"Statistics": {
            "ContentType": "application/json", "S3Uri": join([*report_parts, "evaluation.json"])}}},
    }}

    def at_least(metric, parameter):
        return {"Type": "GreaterThanOrEqualTo",
                "LeftValue": {"Std:JsonGet": {
                    "PropertyFile": {"Get": "Steps.EvaluateModel.PropertyFiles.EvaluationReport"},
                    "Path": f"metrics.{metric}.value"}},
                "RightValue": {"Get": f"Parameters.{parameter}"}}

    gate = {"Name": "CheckReleaseCriteria", "Type": "Condition", "Arguments": {
        # All conditions must hold.
        "Conditions": [at_least("macro_f1", "MinimumMacroF1"),
                       at_least("security_recall", "MinimumSecurityRecall")],
        "IfSteps": [register],
        "ElseSteps": [{"Name": "RejectCandidate", "Type": "Fail", "Arguments": {
            "ErrorMessage": "Candidate is below the release criteria and was not registered."}}],
    }}
    return {
        "Version": "2020-12-01",
        "Parameters": [
            {"Name": "MinimumMacroF1", "Type": "Float", "DefaultValue": criteria["minimum_macro_f1"]},
            {"Name": "MinimumSecurityRecall", "Type": "Float",
             "DefaultValue": criteria["minimum_security_recall"]},
            {"Name": "CorruptLabels", "Type": "String", "DefaultValue": "false"},
        ],
        "Steps": [train, evaluate, gate],
    }
