import json

import boto3
from botocore.exceptions import ClientError

# --- Config ---------------------------------------------------------------

TABLE_NAME = "caninecommunication-group-credits"
REGION = "us-east-2"

# Read-only: the unlisted /credits/ page fetches every row and renders the
# table. Rows are written by hand (aws dynamodb put-item/update-item), never
# through this function. One row per handler and dog:
#   id (S, "jon-donar"), handler, dog, purchased (N, visits bought),
#   used (N, visits attended), updated (S, ISO date), history (L of S), notes (S)
# CORS comes from the Function URL config (deploy.sh), not from here.

dynamodb = boto3.client("dynamodb", region_name=REGION)


def handler(event, context):
    try:
        items = []
        kwargs = {"TableName": TABLE_NAME}
        while True:
            page = dynamodb.scan(**kwargs)
            items += page.get("Items", [])
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
    except ClientError as e:
        print("DynamoDB scan failed:", str(e))
        return _response(502, {"error": "Could not read credits."})

    rows = sorted((_row(i) for i in items), key=lambda r: (r["handler"].lower(), r["dog"].lower()))
    return _response(200, {"rows": rows})


def _row(item):
    purchased = int(item.get("purchased", {}).get("N", "0"))
    used = int(item.get("used", {}).get("N", "0"))
    return {
        "id": item["id"]["S"],
        "handler": item.get("handler", {}).get("S", ""),
        "dog": item.get("dog", {}).get("S", ""),
        "purchased": purchased,
        "used": used,
        "remaining": purchased - used,
        "updated": item.get("updated", {}).get("S", ""),
        "history": [h["S"] for h in item.get("history", {}).get("L", [])],
        "notes": item.get("notes", {}).get("S", ""),
    }


def _response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(body),
    }
