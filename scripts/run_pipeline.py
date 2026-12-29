"""Upload the dataset, publish the pipeline definition, run it and wait for the result.

Usage: python scripts/run_pipeline.py VERSION TRAINING_IMAGE SERVING_IMAGE [--corrupt-labels]
With --corrupt-labels the script succeeds only if the cloud gate rejects the candidate.
"""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from common import PROJECT, outputs, summary
from pipeline_definition import build

DATA = Path(__file__).resolve().parents[1] / "data/tickets.csv"


def upsert(sagemaker, name, role, definition):
    arguments = {"PipelineName": name, "PipelineDefinition": json.dumps(definition), "RoleArn": role}
    try:
        sagemaker.describe_pipeline(PipelineName=name)
    except ClientError as error:
        if error.response["Error"]["Code"] not in {"ResourceNotFound", "ValidationException"}:
            raise
        sagemaker.create_pipeline(**arguments, ClientRequestToken=hashlib.sha256(
            json.dumps(definition).encode()).hexdigest())
    else:
        sagemaker.update_pipeline(**arguments)


def wait(sagemaker, execution, delay=20):
    seen = {}
    while True:
        steps = sagemaker.list_pipeline_execution_steps(
            PipelineExecutionArn=execution, SortOrder="Ascending")["PipelineExecutionSteps"]
        for step in steps:
            if seen.get(step["StepName"]) != step["StepStatus"]:
                seen[step["StepName"]] = step["StepStatus"]
                print(f"{step['StepName']}: {step['StepStatus']} {step.get('FailureReason', '')}", flush=True)
        status = sagemaker.describe_pipeline_execution(
            PipelineExecutionArn=execution)["PipelineExecutionStatus"]
        if status in {"Succeeded", "Failed", "Stopped"}:
            return status, steps
        time.sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("training_image")
    parser.add_argument("serving_image")
    parser.add_argument("--corrupt-labels", action="store_true")
    args = parser.parse_args()

    platform = outputs(boto3.client("cloudformation"), f"{PROJECT}-platform")
    bucket, name = platform["ArtifactBucket"], f"{PROJECT}-pipeline"
    s3, sagemaker = boto3.client("s3"), boto3.client("sagemaker")

    key = f"training-data/{hashlib.sha256(DATA.read_bytes()).hexdigest()}/tickets.csv"
    s3.put_object(Bucket=bucket, Key=key, Body=DATA.read_bytes())
    definition = build(bucket=bucket, data_uri=f"s3://{bucket}/{key}", training_image=args.training_image,
                       serving_image=args.serving_image, job_role=platform["TrainingRoleArn"],
                       group=f"{PROJECT}-models", version=args.version,
                       training_type=os.environ.get("TRAINING_INSTANCE") or "ml.t3.medium",
                       evaluation_type=os.environ.get("EVALUATION_INSTANCE") or "ml.t3.medium",
                       serving_type=os.environ.get("SERVING_INSTANCE") or "ml.t2.medium")
    upsert(sagemaker, name, platform["PipelineRoleArn"], definition)
    execution = sagemaker.start_pipeline_execution(
        PipelineName=name, PipelineExecutionDescription=args.version,
        PipelineParameters=[{"Name": "CorruptLabels", "Value": str(args.corrupt_labels).lower()}],
    )["PipelineExecutionArn"]
    summary(f"Pipeline execution: `{execution}`")

    status, steps = wait(sagemaker, execution)
    by_name = {step["StepName"]: step for step in steps}
    packages = [step["Metadata"]["RegisterModel"]["Arn"] for step in steps
                if step.get("Metadata", {}).get("RegisterModel", {}).get("Arn")]
    rejected = "RejectCandidate" in by_name and not packages
    if args.corrupt_labels:
        if status == "Failed" and rejected:
            summary(f"**Expected result:** `{args.version}` was rejected by the gate and not registered.")
            return
        raise SystemExit(f"The corrupted candidate was not rejected as expected (status {status})")
    if status != "Succeeded":
        raise SystemExit(f"Pipeline finished with status {status}")
    if len(packages) != 1:
        raise SystemExit("Pipeline succeeded but no model package was registered")
    summary(f"Registered `{args.version}` as **PendingManualApproval**: `{packages[0]}`")


if __name__ == "__main__":
    main()
