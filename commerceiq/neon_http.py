"""Optional read transport for environments where TCP 5432 is unavailable."""

import os
from urllib.parse import urlsplit

import pandas as pd
import requests

HOST = "ep-morning-base-biyk4au2.c-5.ap-southeast-1.aws.neon.tech"


def query(dsn, sql, params=()):
    host = urlsplit(dsn).hostname
    if host not in {HOST, HOST.replace(".c-5", "-pooler.c-5")}:
        raise ValueError("Unexpected Neon host")
    r = requests.post(
        "https://" + HOST + "/sql",
        headers={
            "Neon-Connection-String": dsn,
            "Neon-Array-Mode": "true",
            "Neon-Raw-Text-Output": "true",
        },
        json={"query": sql, "params": list(params)},
        timeout=90,
        allow_redirects=False,
        verify=os.environ.get("SSL_CERT_FILE") or True,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Neon SQL HTTP {r.status_code}")
    return r.json()["rows"]


def read_snapshot(dsn):
    """Fetch the immutable release in bounded pages within the HTTP response limit."""
    import csv
    from concurrent.futures import ThreadPoolExecutor
    from io import StringIO

    def table_frame(info):
        table, order, expected = info
        stream = StringIO()
        writer = csv.writer(stream)
        columns = query(
            dsn,
            "SELECT column_name FROM information_schema.columns WHERE table_schema='commerceiq' AND table_name=$1 ORDER BY ordinal_position",
            [table],
        )
        writer.writerow([c[0] for c in columns])
        size = 25000
        for offset in range(0, expected, size):
            batch = query(
                dsn,
                f"SELECT * FROM commerceiq.{table} ORDER BY {order} LIMIT $1 OFFSET $2",
                [size, offset],
            )
            writer.writerows(batch)
        stream.seek(0)
        dates = ["purchased", "promised", "shipped", "delivered"] if table == "orders" else None
        df = pd.read_csv(stream, parse_dates=dates)
        if len(df) != expected:
            raise ValueError("Unexpected snapshot size")
        if dates:
            for name in ["late_days", "cycle_days", "stars"]:
                df[name] = df[name].astype("Int32")
        return df

    with ThreadPoolExecutor(max_workers=3) as pool:
        return tuple(
            pool.map(
                table_frame,
                [
                    ("orders", "order_key", 99441),
                    ("items", "order_key,line", 112650),
                    ("payments", "order_key,sequence", 103886),
                ],
            )
        )
