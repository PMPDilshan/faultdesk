import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ("src/app", "src/ml", "scripts"):
    sys.path.insert(0, str(ROOT / folder))
os.environ.update(AWS_DEFAULT_REGION="us-east-1", AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test",
                  ENDPOINT_NAME="e", MINIMUM_SCORE="0.45", BEDROCK_MODEL_ID="m",
                  GUARDRAIL_ID="gr1", GUARDRAIL_VERSION="1")
