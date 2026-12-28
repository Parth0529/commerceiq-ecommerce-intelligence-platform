"""Optional integration test. Requires a populated dedicated CommerceIQ database."""

import os

import psycopg
import pytest

from commerceiq import ROOT
from commerceiq.analytics import headline, segments, selection
from commerceiq.database import import_snapshot, read_database

DSN = os.getenv("COMMERCEIQ_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DSN, reason="No optional PostgreSQL URL")


def test_sql_vs_python(facts, window, delivered):
    o, i, p = read_database(DSN)
    assert [len(o), len(i), len(p)] == [len(f) for f in facts]
    assert headline(selection(o)) == headline(window)
    with psycopg.connect(DSN) as db:
        db.execute("SET TRANSACTION READ ONLY")
        assert db.execute("SELECT count(*) FROM commerceiq.cohort_retention").fetchone()[0] == 190
        assert db.execute("SELECT sum(late) FROM commerceiq.service_levels").fetchone()[0] == 6138
        assert (
            db.execute("SELECT sum(gmv_brl)*100 FROM commerceiq.category_mix").fetchone()[0]
            == 1234245049
        )
        assert (
            db.execute(
                "SELECT count(*) FROM commerceiq.reconciliation WHERE source_difference<>0"
            ).fetchone()[0]
            == 505
        )
        assert (
            dict(
                db.execute(
                    "SELECT segment,count(*) FROM commerceiq.buyer_rfm GROUP BY segment"
                ).fetchall()
            )
            == segments(delivered).set_index("segment").buyers.to_dict()
        )
        db.execute((ROOT / "sql" / "03_analysis.sql").read_text())
        assert db.execute("SELECT count(*) FROM commerceiq.monthly").fetchone()[0] == 19


def test_refuse_accidental_overwrite(facts):
    if os.getenv("COMMERCEIQ_TEST_WRITER") != "1":
        pytest.skip("Run only in a disposable CI database")
    with pytest.raises(ValueError, match="Snapshot exists"):
        import_snapshot(DSN, facts)
