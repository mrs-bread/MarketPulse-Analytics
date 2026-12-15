import os
import json
from pathlib import Path

import boto3
from botocore.config import Config
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class ObjectStorage:

    def __init__(self):
        self.bucket = os.environ["S3_BUCKET"]

        self.client = boto3.client(
            "s3",
            endpoint_url=os.environ["S3_ENDPOINT"],
            region_name=os.environ["S3_REGION"],
            aws_access_key_id=os.environ["S3_ACCESS_KEY"],
            aws_secret_access_key=os.environ["S3_SECRET_KEY"],
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=10,
                read_timeout=30,
                retries={"max_attempts": 3},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required"
            )
        )

    def upload_json(self, key, data):
        body = json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ).encode("utf-8")

        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=body,
            ContentType="application/json"
        )

    def download_json(self, key):
        response = self.client.get_object(
            Bucket=self.bucket,
            Key=key
        )

        return json.loads(response["Body"].read())

    def upload_file(self, file_path, key):
        self.client.upload_file(
            str(file_path),
            self.bucket,
            key
        )

    def download_file(self, key, file_path):
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        self.client.download_file(
            self.bucket,
            key,
            str(path)
        )

    def list_objects(self, prefix=""):
        paginator = self.client.get_paginator("list_objects_v2")
        objects = []

        for page in paginator.paginate(
            Bucket=self.bucket,
            Prefix=prefix
        ):
            objects.extend(page.get("Contents", []))

        return objects

    def delete_object(self, key):
        self.client.delete_object(
            Bucket=self.bucket,
            Key=key
        )
