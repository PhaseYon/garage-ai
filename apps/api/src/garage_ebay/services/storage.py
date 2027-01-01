from functools import lru_cache
from itertools import batched
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config

from garage_ebay.config import get_settings

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_DELETES = 1000
LINK_SECONDS = 3600
PUBLIC_FOLDER = "photos/"


@lru_cache
def s3_client() -> Any:
    options = Config(signature_version="s3v4", s3={"addressing_style": "virtual"})
    return boto3.client("s3", region_name=get_settings().aws_region, config=options)


class Bucket:
    def __init__(self, name: str) -> None:
        self.name = name

    def upload_link(self, key: str) -> tuple[str, dict[str, str]]:
        link = s3_client().generate_presigned_post(
            self.name,
            key,
            Conditions=[["content-length-range", 1, MAX_UPLOAD_BYTES]],
            ExpiresIn=LINK_SECONDS,
        )
        return link["url"], link["fields"]

    def link(self, key: str) -> str:
        if key.startswith(PUBLIC_FOLDER):
            return f"https://{self.name}.s3.{get_settings().aws_region}.amazonaws.com/{key}"
        where = {"Bucket": self.name, "Key": key}
        return str(s3_client().generate_presigned_url("get_object", where, LINK_SECONDS))

    def read(self, key: str) -> bytes:
        return bytes(s3_client().get_object(Bucket=self.name, Key=key)["Body"].read())

    def write(self, key: str, jpeg: bytes) -> None:
        s3_client().put_object(Bucket=self.name, Key=key, Body=jpeg, ContentType="image/jpeg")

    def delete(self, *keys: str) -> None:
        for batch in batched(keys, MAX_DELETES, strict=False):
            objects = [{"Key": key} for key in batch]
            s3_client().delete_objects(Bucket=self.name, Delete={"Objects": objects, "Quiet": True})


class Folder:
    def path(self, key: str) -> Path:
        return get_settings().photo_dir / key

    def upload_link(self, key: str) -> tuple[str, dict[str, str]]:
        return self.link(key), {}

    def link(self, key: str) -> str:
        path = self.path(key)
        changes = not key.startswith(PUBLIC_FOLDER) and path.exists()
        return f"/api/files/{key}" + (f"?v={path.stat().st_mtime_ns}" if changes else "")

    def read(self, key: str) -> bytes:
        return self.path(key).read_bytes()

    def write(self, key: str, data: bytes) -> None:
        self.path(key).parent.mkdir(parents=True, exist_ok=True)
        self.path(key).write_bytes(data)

    def delete(self, *keys: str) -> None:
        for key in keys:
            self.path(key).unlink(missing_ok=True)


def storage() -> Bucket | Folder:
    bucket = get_settings().s3_bucket
    return Bucket(bucket) if bucket else Folder()
