"""Provision missing resources or perform a read-only deployment check."""

import os
import sys
from urllib.parse import parse_qs, urlsplit

import psycopg

from .analytics import load
from .database import import_snapshot
from .neon_http import HOST, query
from .settings import read_settings
from .storage import read_report, upload_report

PROJECT = "divine-star-15179306"
ENDPOINT = "https://br-sweet-snow-biosg90q.storage.c-5.ap-southeast-1.aws.neon.tech"
SUMMARY = """SELECT count(*),sum(gmv),count(distinct buyer_key),
 (SELECT count(*) FROM commerceiq.reconciliation WHERE item_gap<>0 OR freight_gap<>0 OR payment_gap<>0)
 FROM commerceiq.delivered"""


def validate(s):
    if s.legacy or not s.database or not s.storage or s.branch not in ("", "production"):
        raise ValueError("Run neon deploy and clear local overrides first.")
    if s.storage.endpoint.rstrip("/") != ENDPOINT:
        raise ValueError("Wrong storage endpoint.")
    for d in [s.database, s.direct or s.database]:
        u = urlsplit(d)
        if (
            u.hostname not in [HOST, HOST.replace(".c-5", "-pooler.c-5")]
            or u.path != "/commerceiq_db"
            or parse_qs(u.query).get("sslmode", [""])[0] not in ("require", "verify-full")
        ):
            raise ValueError("Expected the CommerceIQ production database with TLS.")


def run(write):
    s = read_settings()
    validate(s)
    http = os.getenv("COMMERCEIQ_TRANSPORT") == "https"
    if write:
        if not s.direct or http:
            raise ValueError("Snapshot provisioning requires the direct database URL and TCP.")
        with psycopg.connect(s.direct, connect_timeout=20) as db:
            project, exists = db.execute(
                "SELECT current_setting('neon.project_id'),to_regnamespace('commerceiq') IS NOT NULL"
            ).fetchone()
        if project != PROJECT:
            raise ValueError("Incorrect project")
        if not exists:
            import_snapshot(s.direct, load())
    if http:
        stats = query(s.database, SUMMARY)[0]
    else:
        with psycopg.connect(s.database, connect_timeout=20) as db:
            db.execute("SET TRANSACTION READ ONLY")
            stats = db.execute(SUMMARY).fetchone()
    if tuple(map(int, stats)) != (89860, 1234245049, 86960, 0):
        raise ValueError("Unexpected totals. Existing records preserved.")
    print(
        "Neon Postgres PASS | 89,860 delivered | 86,960 buyers | 1,234,245,049 cents | 0 reconciliation gaps"
    )
    content = (upload_report if write else read_report)(s.storage)
    print(f"Neon Object Storage PASS | private uploads | {len(content):,} bytes matched")


if __name__ == "__main__":
    if sys.argv[1:] not in (["provision"], ["verify"]):
        sys.exit("Use provision or verify")
    try:
        run(sys.argv[1] == "provision")
    except ValueError as error:
        sys.exit(str(error))
    except Exception as error:
        sys.exit(
            f"Cloud verification failed ({type(error).__name__}). Check credentials, connectivity and docs/NEON.md."
        )
