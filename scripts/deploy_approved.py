"""Deploy one approved registry version and prove that it is the version answering requests.

Usage: python scripts/deploy_approved.py MODEL_PACKAGE_ARN
A rollback is the same command with the ARN of an earlier approved version.
"""

import json
import re
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError, WaiterError

from common import PROJECT, outputs, summary

ROOT = Path(__file__).resolve().parents[1]
STACK = f"{PROJECT}-endpoint"
SMOKE_TICKET = {"message": "The internet has been down across our whole street since this morning."}


class Refused(Exception):
    """The package may not be deployed."""


def check_package(package, arn, platform):
    """Return the values to deploy, or refuse. Runs before anything is changed."""
    group = f":model-package/{PROJECT}-models/"
    if not re.fullmatch(r"arn:[a-z0-9-]+:sagemaker:[a-z0-9-]+:\d{12}" + re.escape(group) + r"[1-9]\d*", arn):
        raise Refused("use a versioned ARN from this project's model group")
    approval, status = package["ModelApprovalStatus"], package["ModelPackageStatus"]
    if approval != "Approved" or status != "Completed":
        raise Refused(f"package must be Approved and Completed, found {approval} and {status}")
    specification = package["InferenceSpecification"]
    container = specification["Containers"][0]
    version = package.get("CustomerMetadataProperties", {}).get("ReleaseVersion")
    if not version:
        raise Refused("package has no ReleaseVersion")
    if not re.fullmatch(re.escape(platform["ImageRepositoryUri"]) + r"@sha256:[0-9a-f]{64}", container["Image"]):
        raise Refused("serving image is not a pinned image from this project's repository")
    if not container["ModelDataUrl"].startswith(f"s3://{platform['ArtifactBucket']}/training-output/"):
        raise Refused("model artifact is outside this project's bucket")
    return version, {
        "Project": PROJECT, "ModelPackageArn": arn, "ImageUri": container["Image"],
        "ModelDataUrl": container["ModelDataUrl"], "ServingRoleArn": platform["ServingRoleArn"],
        "InstanceType": specification["SupportedRealtimeInferenceInstanceTypes"][0],
    }


def current_parameters(cloudformation):
    """Parameters of the running release, or None when nothing is deployed."""
    try:
        stack = cloudformation.describe_stacks(StackName=STACK)["Stacks"][0]
    except ClientError as error:
        if "does not exist" in str(error):
            return None
        raise
    if stack["StackStatus"] == "ROLLBACK_COMPLETE":
        raise Refused(f"the first deployment failed; run: aws cloudformation delete-stack --stack-name {STACK}")
    return {item["ParameterKey"]: item["ParameterValue"] for item in stack["Parameters"]}


def apply(cloudformation, parameters, exists):
    arguments = {
        "StackName": STACK, "TemplateBody": (ROOT / "infra/endpoint.yaml").read_text(),
        "Parameters": [{"ParameterKey": key, "ParameterValue": value} for key, value in parameters.items()],
    }
    if exists:
        try:
            cloudformation.update_stack(**arguments)
        except ClientError as error:
            if "No updates are to be performed" in str(error):
                return
            raise
        waiter = "stack_update_complete"
    else:
        cloudformation.create_stack(**arguments)
        waiter = "stack_create_complete"
    print("Waiting for the endpoint (usually 5 to 10 minutes)...", flush=True)
    cloudformation.get_waiter(waiter).wait(StackName=STACK, WaiterConfig={"Delay": 20, "MaxAttempts": 150})


def verify(runtime, expected):
    response = runtime.invoke_endpoint(EndpointName=STACK, ContentType="application/json",
                                       Body=json.dumps(SMOKE_TICKET).encode())
    insight = json.loads(response["Body"].read())
    if insight.get("modelVersion") != expected:
        raise RuntimeError(f"expected version {expected}, endpoint answered {insight.get('modelVersion')}")
    if insight.get("category") != "line_fault":
        raise RuntimeError(f"smoke ticket was classified as {insight.get('category')}")
    return insight


def main():
    arn = sys.argv[1]
    cloudformation = boto3.client("cloudformation")
    platform = outputs(cloudformation, f"{PROJECT}-platform")
    try:
        package = boto3.client("sagemaker").describe_model_package(ModelPackageName=arn)
        version, parameters = check_package(package, arn, platform)
        previous = current_parameters(cloudformation)
    except Refused as reason:
        summary(f"**Deployment blocked:** {reason}. The endpoint was not changed.")
        sys.exit(3)

    try:
        apply(cloudformation, parameters, exists=previous is not None)
        insight = verify(boto3.client("sagemaker-runtime"), version)
    except WaiterError as error:
        # CloudFormation has already returned an existing endpoint to its previous configuration.
        summary(f"**Deployment failed:** {error}. Check the stack events for {STACK}.")
        sys.exit(1)
    except Exception as error:
        summary(f"**Verification failed:** {error}")
        if previous and previous["ModelPackageArn"] != arn:
            apply(cloudformation, previous, exists=True)
            summary(f"Restored the previous release: `{previous['ModelPackageArn']}`")
        sys.exit(1)

    summary(f"Deployed and verified **{version}** (`{arn}`)\n\n```json\n{json.dumps(insight, indent=2)}\n```")
    if previous and previous["ModelPackageArn"] != arn:
        summary(f"Rollback target: `{previous['ModelPackageArn']}`")


if __name__ == "__main__":
    main()
