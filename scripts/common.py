"""Small helpers shared by the release scripts."""

import os

PROJECT = os.environ.get("PROJECT", "faultdesk")


def outputs(cloudformation, stack):
    result = cloudformation.describe_stacks(StackName=stack)["Stacks"][0]
    return {item["OutputKey"]: item["OutputValue"] for item in result.get("Outputs", [])}


def summary(text):
    """Print, and add to the GitHub run page when running in Actions."""
    print(text, flush=True)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n\n")
