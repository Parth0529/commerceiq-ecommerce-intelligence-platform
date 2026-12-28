"""PostgreSQL adapter. Loading is an explicit operation and uses one transaction."""

import argparse
from io import StringIO

import pandas as pd
import psycopg
from psycopg import sql

from . import ROOT
from .analytics import headline, load, selection
from .settings import read_settings

TABLES = ("orders", "items", "payments")


def url():
    settings = read_settings()
    value = settings.direct or settings.database
    if not value:
        raise RuntimeError("Provide the database URL for a dedicated CommerceIQ database.")
    return value


def import_snapshot(dsn, facts, refresh=False):
    with psycopg.connect(dsn, connect_timeout=15) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(38112506)")
        conn.execute((ROOT / "sql" / "01_schema.sql").read_text())
        if not refresh and any(
            conn.execute(
                sql.SQL("SELECT 1 FROM commerceiq.{} LIMIT 1").format(sql.Identifier(t))
            ).fetchone()
            for t in TABLES
        ):
            raise ValueError("Snapshot exists. Pass --refresh to replace only the CommerceIQ facts.")
        if refresh:
            conn.execute("TRUNCATE commerceiq.payments,commerceiq.items,commerceiq.orders")
        for name, frame in zip(TABLES, facts, strict=True):
            copy = sql.SQL("COPY commerceiq.{} ({}) FROM STDIN WITH (FORMAT CSV)").format(
                sql.Identifier(name), sql.SQL(",").join(map(sql.Identifier, frame.columns))
            )
            buffer = StringIO()
            frame.to_csv(buffer, index=False, header=False, date_format="%Y-%m-%d", lineterminator="\n")
            with conn.cursor().copy(copy) as writer:
                writer.write(buffer.getvalue())
        conn.execute("ANALYZE commerceiq.orders, commerceiq.items, commerceiq.payments")
        conn.execute((ROOT / "sql" / "02_views.sql").read_text())
        result = conn.execute(
            "SELECT count(*),sum(gmv),count(distinct buyer_key) FROM commerceiq.delivered"
        ).fetchone()
        h = headline(selection(facts[0]))
        if result != (h["orders"], h["gmv"], h["buyers"]):
            raise ValueError("Postgres and Python summaries disagree.")
        if conn.execute(
            "SELECT count(*) FROM commerceiq.reconciliation WHERE item_gap<>0 OR freight_gap<>0 OR payment_gap<>0"
        ).fetchone()[0]:
            raise ValueError("Reconciliation failed.")
    print("Committed snapshot. Delivered orders in reporting window:", result[0])


def read_database(dsn):
    import os

    if os.getenv("COMMERCEIQ_TRANSPORT") == "https" and not read_settings().legacy:
        from .neon_http import read_snapshot

        return read_snapshot(dsn)
    frames = []
    with psycopg.connect(dsn, connect_timeout=15) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for table in TABLES:
            stream = StringIO()
            with conn.cursor().copy(
                sql.SQL("COPY commerceiq.{} TO STDOUT WITH (FORMAT CSV, HEADER)").format(
                    sql.Identifier(table)
                )
            ) as reader:
                for chunk in reader:
                    stream.write(bytes(chunk).decode("utf8"))
            stream.seek(0)
            dates = ["purchased", "promised", "shipped", "delivered"] if table == "orders" else None
            frames.append(pd.read_csv(stream, parse_dates=dates))
    for col in ["late_days", "cycle_days", "stars"]:
        frames[0][col] = frames[0][col].astype("Int32")
    return tuple(frames)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Replace facts in commerceiq schema only")
    options = parser.parse_args()
    if not read_settings().legacy:
        parser.error(
            "Use the dedicated local COMMERCEIQ_DATABASE_URL here. Use npm run provision for Neon."
        )
    import_snapshot(url(), load(), options.refresh)
