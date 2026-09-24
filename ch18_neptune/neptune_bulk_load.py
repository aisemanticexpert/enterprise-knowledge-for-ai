# file: ch18_neptune/neptune_bulk_load.py
"""Bulk-load an N-Quads file (default out/kestrelford.nq; see --file and --key)
into Amazon Neptune. REQUIRES AWS, except with --dry-run, which signs each
request with dummy keys and prints it instead of sending it.

  python ch18_neptune/neptune_bulk_load.py upload --bucket BUCKET
  python ch18_neptune/neptune_bulk_load.py start --bucket BUCKET --role-arn ARN
  python ch18_neptune/neptune_bulk_load.py wait --load-id LOAD_ID

Needs NEPTUNE_ENDPOINT and AWS_REGION, network access to the cluster's VPC,
and an IAM role (attached to the cluster) that can read the S3 bucket.
"""
import argparse
import json
import os
import time

import requests
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import Credentials
from botocore.session import get_session

from export_nquads import GRAPH, OUT

RUNNING = {"LOAD_NOT_STARTED", "LOAD_IN_QUEUE", "LOAD_IN_PROGRESS"}


def signed(method: str, path: str, args, body: dict | None = None) -> dict:
    """Send one SigV4-signed request (service neptune-db) to the loader API."""
    url = f"https://{args.endpoint}:8182{path}"
    data = json.dumps(body) if body else None
    headers = {"Content-Type": "application/json"} if body else {}
    creds = (Credentials("AKIDEXAMPLE", "dry-run-secret") if args.dry_run
             else get_session().get_credentials())
    request = AWSRequest(method=method, url=url, data=data, headers=headers)
    SigV4Auth(creds.get_frozen_credentials(), "neptune-db",
              args.region).add_auth(request)
    prepared = request.prepare()
    if args.dry_run:
        auth = prepared.headers["Authorization"]
        print(method, path)
        print("  host:", args.endpoint)
        print("  signed:", auth.split(" ")[0], auth.split("/", 1)[1].split(",")[0])
        print("  body:", json.dumps(body, indent=2) if body else "(none)")
        return {"payload": {"loadId": "dry-run",
                            "overallStatus": {"status": "LOAD_COMPLETED"}}}
    response = requests.request(method, prepared.url, data=data,
                                headers=dict(prepared.headers), timeout=60)
    response.raise_for_status()
    return response.json()


def upload(args) -> None:
    if args.dry_run:
        print(f"would upload {args.file}\n  to s3://{args.bucket}/{args.key}")
        return
    import boto3  # the S3 bucket must be in the same region as the cluster
    boto3.client("s3", region_name=args.region).upload_file(
        args.file, args.bucket, args.key)
    print(f"uploaded s3://{args.bucket}/{args.key}")


def start(args) -> None:
    body = {
        "source": f"s3://{args.bucket}/{args.key}",
        "format": "nquads",  # each quad carries its own named graph
        "iamRoleArn": args.role_arn,
        "region": args.region,
        "mode": "AUTO",  # resume a failed job for the same source
        "failOnError": "TRUE",
        "parallelism": "MEDIUM",
        "queueRequest": "TRUE",
        # only used for lines without a graph; ours all have one
        "parserConfiguration": {"namedGraphUri": GRAPH + "unassigned"},
    }
    print("loadId:", signed("POST", "/loader", args, body)["payload"]["loadId"])


def wait(args) -> None:
    path = f"/loader/{args.load_id}?details=TRUE&errors=TRUE"
    while True:
        status = signed("GET", path, args)["payload"]["overallStatus"]
        print(time.strftime("%H:%M:%S"), status["status"],
              {k: status.get(k) for k in ("totalRecords", "parsingErrors",
                                          "insertErrors") if k in status})
        if status["status"] not in RUNNING:
            break
        time.sleep(args.every)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["upload", "start", "wait"])
    parser.add_argument("--file", default=os.path.relpath(OUT))
    parser.add_argument("--key", default="kestrelford/kestrelford.nq")
    parser.add_argument("--bucket", default="kestrelford-kg-staging")
    parser.add_argument("--role-arn",
                        default="arn:aws:iam::111122223333:role/NeptuneLoadFromS3")
    parser.add_argument("--load-id", default="")
    parser.add_argument("--every", type=int, default=10, help="poll seconds")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--endpoint", default=os.getenv(
        "NEPTUNE_ENDPOINT", "kf-kg.cluster-abc.us-east-1.neptune.amazonaws.com"))
    parser.add_argument("--region", default=os.getenv("AWS_REGION", "us-east-1"))
    args = parser.parse_args()
    {"upload": upload, "start": start, "wait": wait}[args.step](args)


if __name__ == "__main__":
    main()
