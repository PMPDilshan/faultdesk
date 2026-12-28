"""Send a ticket to the API. Requests are signed with your AWS credentials (SigV4).

Usage: python3 scripts/submit_ticket.py events/line-fault.json [--unsigned]
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

from common import PROJECT, outputs


def main():
    session = boto3.Session()
    url = outputs(session.client("cloudformation"), f"{PROJECT}-app")["TicketUrl"]
    body = Path(sys.argv[1]).read_bytes()
    print("REQUEST ", body.decode().strip())
    request = AWSRequest("POST", url, data=body, headers={"Content-Type": "application/json"})
    if "--unsigned" not in sys.argv:
        SigV4Auth(session.get_credentials().get_frozen_credentials(), "execute-api",
                  session.region_name).add_auth(request)
    try:
        with urllib.request.urlopen(urllib.request.Request(
                url, data=body, headers=dict(request.headers), method="POST"), timeout=35) as response:
            print("HTTP", response.status)
            print(json.dumps(json.loads(response.read()), indent=2))
    except urllib.error.HTTPError as error:
        print("HTTP", error.code, error.read().decode())


if __name__ == "__main__":
    main()
