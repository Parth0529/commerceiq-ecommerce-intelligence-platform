"""Only the fixed CommerceIQ workbook is served from private object storage."""

from contextlib import closing
from hashlib import sha256

from . import ROOT
from .settings import Storage

BUCKET = "uploads"
WORKBOOK = ROOT / "reports" / "CommerceIQ.xlsx"
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def object_key(content):
    return f"commerceiq/reports/{sha256(content).hexdigest()}/CommerceIQ.xlsx"


def storage_client(store: Storage):
    import boto3
    from botocore.config import Config

    store.check()
    return boto3.client(
        "s3",
        endpoint_url=store.endpoint,
        region_name=store.region,
        aws_access_key_id=store.key,
        aws_secret_access_key=store.secret,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
            connect_timeout=10,
            read_timeout=35,
            retries={"mode": "standard", "max_attempts": 2},
        ),
    )


def read_report(store: Storage):
    expected = WORKBOOK.read_bytes()
    with closing(storage_client(store)) as client:
        result = client.get_object(Bucket=BUCKET, Key=object_key(expected))
        with closing(result["Body"]) as stream:
            blob = stream.read(len(expected) + 1)
    if blob != expected:
        raise ValueError("Stored workbook differs from the packaged release.")
    return blob


def upload_report(store: Storage):
    """Run once, server-side, during setup. Never overwrite unrelated objects."""
    from botocore.exceptions import ClientError

    blob = WORKBOOK.read_bytes()
    where = {"Bucket": BUCKET, "Key": object_key(blob)}
    with closing(storage_client(store)) as client:
        client.head_bucket(Bucket=BUCKET)
        try:
            client.head_object(**where)
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("404", "NoSuchKey", "NotFound"):
                raise
            client.put_object(**where, Body=blob, ContentType=MIME)
            print("Uploaded private report to uploads/commerceiq/reports/.")
    return read_report(store)
