"""Call the approved SageMaker model and decide the queue. The FM never changes this decision."""

import json

CATEGORIES = {"billing", "line_fault", "router_hardware", "security"}


def classify(client, endpoint, text):
    response = client.invoke_endpoint(
        EndpointName=endpoint,
        ContentType="application/json",
        Accept="application/json",
        Body=json.dumps({"message": text}).encode(),
    )
    insight = json.loads(response["Body"].read())
    score = insight.get("score")
    if insight.get("category") not in CATEGORIES:
        raise ValueError("model returned an unknown category")
    if type(score) not in (int, float) or not 0 <= score <= 1:
        raise ValueError("model returned an invalid score")
    if not isinstance(insight.get("modelVersion"), str) or not insight["modelVersion"].strip():
        raise ValueError("model returned no version")
    return insight


def route(insight, minimum_score):
    """Low-confidence tickets and model outages go to a person."""
    if insight is None or insight["score"] < minimum_score:
        return "manual_review"
    return insight["category"]
