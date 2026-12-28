"""Acceptance tests use integer centavos before display conversion."""

import numpy as np
import pandas as pd
import pytest

from commerceiq import analytics as a
from commerceiq.build import cents, unpack


def test_keys_and_coverage(facts):
    o, i, p = facts
    assert [len(f) for f in facts] == [99441, 112650, 103886]
    assert o.order_key.is_unique and o.state.nunique() == 27
    assert not i.duplicated(["order_key", "line"]).any()
    assert not p.duplicated(["order_key", "sequence"]).any()
    assert all(x.order_key.isin(o.order_key).all() for x in (i, p))


def test_rollups_per_order(facts):
    o, i, p = facts
    for lines, field, target in [
        (i, "value_cents", "gmv"),
        (i, "freight_cents", "freight"),
        (p, "amount_cents", "paid"),
    ]:
        expected = o.order_key.map(lines.groupby("order_key")[field].sum()).fillna(0)
        assert expected.eq(o[target]).all()


def test_currency():
    assert cents(pd.Series([0, 0.07, 3.14])).tolist() == [0, 7, 314]
    for bad in (-1, 1.234, None):
        with pytest.raises(ValueError):
            cents(pd.Series([bad]))


def test_zip_input_allowlist(tmp_path):
    from zipfile import ZipFile

    archive = tmp_path / "corrupt.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("olist_orders_dataset.csv", "wrong file")
    with pytest.raises(ValueError, match="Unexpected size"):
        unpack(archive, tmp_path)


def test_reporting_window(window):
    h = a.headline(window)
    assert (h["placed"], h["orders"], h["buyers"], h["gmv"], h["freight"]) == (
        92580,
        89860,
        86960,
        1234245049,
        204517788,
    )
    assert (h["timed"], h["late"], h["repeaters"]) == (89852, 6138, 2609)
    assert h["ontime"] == pytest.approx(83714 / 89852)


def test_filters(facts):
    s = a.selection(facts[0], "2018-01", "2018-07", "Southeast", ["SP"])
    assert s.state.eq("SP").all() and s.month.nunique() == 7 and len(s) > 0
    h = a.headline(a.selection(facts[0], region="North", states=["RJ"]))
    assert h["aov"] is None and h["repeat"] is None and h["ontime"] is None


def test_product_and_payment_grains(delivered, facts):
    _, i, p = facts
    for group in ("category", "seller_key", "product_key"):
        mix = a.assortment(delivered, i, group)
        assert mix.gmv.sum() == delivered.gmv.sum()
        assert mix.cumulative.iloc[-1] == pytest.approx(1)
    payments = a.payment_mix(delivered, p)
    assert payments.paid.sum() == delivered.paid.sum()
    assert (delivered.gmv + delivered.freight != delivered.paid).sum() == 505


def test_missing_dates_excluded(delivered):
    speed = a.delivery(delivered)
    assert speed.orders.sum() == 89852 and len(speed) == 2
    assert speed.rated.sum() <= speed.orders.sum()
    assert speed.loc[speed.speed.eq("Late"), "low"].iloc[0] == pytest.approx(0.63691, abs=0.00001)


def test_retention_boundary():
    d = pd.DataFrame({"month": ["2017-01", "2017-01", "2017-03", "2017-02"], "buyer_key": [1, 1, 1, 2]})
    c = a.cohorts(d, "2017-03")
    assert c.loc["2017-01"].tolist() == [1, 0, 1]
    assert np.isnan(c.loc["2017-02", 2])
    assert a.cohorts(d.iloc[:0], "2017-03").empty


def test_rfm_partition(delivered):
    table = a.segments(delivered)
    assert table.buyers.sum() == 86960 and table.gmv.sum() == 1234245049
    assert table.loc[table.segment.eq("Lapsed high value"), "buyers"].iloc[0] == 15924


def test_monthly(window):
    m = a.monthly(window)
    assert len(m) == 19 and m.gmv.sum() == 1234245049
    assert pd.isna(m.growth.iloc[0])
    assert m.loc[m.gmv.idxmax(), "month"] == "2017-11"


def test_forecast_has_no_holdout_selection_leakage(window):
    scores, path, model = a.forecast(window)
    assert model == "3-month mean"
    assert scores.loc[1, "test_wape"] == pytest.approx(0.082655, abs=0.00001)
    assert pd.isna(path.actual.iloc[-1])
    changed = window.copy()
    changed.loc[changed.month >= "2018-04", "gmv"] *= 3
    s2, p2, m2 = a.forecast(changed)
    assert m2 == model
    assert scores.validation_wape.equals(s2.validation_wape)
    # A change to April's actuals cannot influence the April prediction.
    assert path.predicted.iloc[:10].equals(p2.predicted.iloc[:10])
    assert not scores.test_wape.equals(s2.test_wape)


def test_forecast_rejects_gaps(window):
    with pytest.raises(ValueError, match="complete"):
        a.forecast(window[window.month.ne("2017-09")])
