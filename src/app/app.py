"""POST /tickets: mask -> classify and route (SageMaker) -> handover note (Bedrock)."""

import json
import os
import uuid

import boto3
from botocore.config import Config

import classifier
import handover
from pii import mask

MAX_CHARS = 2_000

# Short timeouts keep the worst case under API Gateway's 30 second limit.
_ml = boto3.client("sagemaker-runtime", config=Config(
    connect_timeout=2, read_timeout=4, retries={"total_max_attempts": 1}))
_fm = boto3.client("bedrock-runtime", config=Config(
    connect_timeout=2, read_timeout=7, retries={"total_max_attempts": 1}))


def reply(status, body):
    return {"statusCode": status, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body)}


def lambda_handler(event, context):
    ticket_id = str(uuid.uuid4())

    def log(message, **fields):  # never pass ticket text to this function
        print(json.dumps({"message": message, "ticketId": ticket_id, **fields}))

    try:
        payload = json.loads(event.get("body") or "")
        message = payload["message"]
        if not isinstance(message, str) or not 1 <= len(message.strip()) <= MAX_CHARS:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return reply(400, {"error": f"body must be JSON with a 'message' of 1 to {MAX_CHARS} characters"})

    text, masked = mask(message.strip())

    insight = None
    try:
        insight = classifier.classify(_ml, os.environ["ENDPOINT_NAME"], text)
    except Exception as error:  # endpoint outage or bad response: a person routes the ticket
        log("ml_unavailable", error=type(error).__name__)
    queue = classifier.route(insight, float(os.environ["MINIMUM_SCORE"]))

    note, status = handover.write_note(
        _fm,
        os.environ["BEDROCK_MODEL_ID"],
        {"id": os.environ["GUARDRAIL_ID"], "version": os.environ["GUARDRAIL_VERSION"]},
        queue, text, context.get_remaining_time_in_millis, log,
    )
    result = {
        "ticketId": ticket_id,
        "queue": queue,
        "classification": insight or {"status": "UNAVAILABLE"},
        "handover": note,
        "handoverStatus": status,
        "maskedBeforeProcessing": masked,
        "needsHumanReview": queue == "manual_review" or status != "OK",
    }
    log("ticket_processed", queue=queue, handoverStatus=status, masked=masked,
        modelVersion=(insight or {}).get("modelVersion"))
    return reply(200, result)
