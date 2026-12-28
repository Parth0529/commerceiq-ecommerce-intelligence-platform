"""One definition of each metric, shared by the browser and Streamlit reports."""

import json

import numpy as np
import pandas as pd

from . import DATA, FIRST, LAST
from .build import sha

MONTHS = pd.period_range(FIRST, LAST, freq="M").astype(str).tolist()


def load(directory=DATA):
    manifest = json.loads((directory / "manifest.json").read_text())
    out = []
    for name in ("orders", "items", "payments"):
        filename = f"{name}.parquet"
        path = directory / filename
        if sha(path) != manifest["files"][filename]["sha256"]:
            raise ValueError(f"Checksum mismatch for {filename}. Restore the snapshot or rebuild.")
        out.append(pd.read_parquet(path))
    return tuple(out)


def selection(orders, start=FIRST, end=LAST, region="Brazil", states=None):
    active = orders.month.between(start, end)
    if region != "Brazil":
        active &= orders.region.eq(region)
    if states:
        active &= orders.state.isin(states)
    return orders.loc[active].copy()


def completed(orders):
    return orders.loc[orders.status.eq("delivered")].copy()


def ratio(num, den):
    return float(num / den) if den else None


def headline(o):
    d = completed(o)
    buyers = d.buyer_key.value_counts()
    late = d.late_days.dropna()
    return dict(
        placed=len(o),
        orders=len(d),
        gmv=int(d.gmv.sum()),
        units=int(d.units.sum()),
        freight=int(d.freight.sum()),
        buyers=len(buyers),
        repeaters=int(buyers.gt(1).sum()),
        aov=ratio(d.gmv.sum(), len(d)),
        repeat=ratio(buyers.gt(1).sum(), len(buyers)),
        ontime=ratio(late.le(0).sum(), len(late)),
        timed=len(late),
        late=int(late.gt(0).sum()),
        rated=int(d.stars.count()),
        rating=ratio(d.stars.sum(), d.stars.count()),
    )


def breakdown(d, key):
    """Only use completed order rows. Preserve all-null denominators."""
    return (
        d.assign(ontime=d.late_days.le(0), low=d.stars.le(2))
        .groupby(key, observed=True)
        .agg(
            gmv=("gmv", "sum"),
            orders=("order_key", "size"),
            buyers=("buyer_key", "nunique"),
            freight=("freight", "sum"),
            units=("units", "sum"),
            timed=("late_days", "count"),
            late=("late_days", lambda x: int(x.gt(0).sum())),
            ontime=("ontime", "mean"),
            cycle=("cycle_days", "median"),
            rating=("stars", "mean"),
            rated=("stars", "count"),
            low=("low", "mean"),
        )
        .sort_values("gmv", ascending=False)
        .reset_index()
    )


def monthly(o, start=FIRST, end=LAST):
    m = (
        breakdown(completed(o), "month")
        .set_index("month")
        .reindex(pd.period_range(start, end, freq="M").astype(str))
    )
    m.index.name = "month"
    m["placed"] = o.groupby("month").size()
    for k in ["placed", "orders", "gmv", "buyers", "units", "freight", "timed", "late", "rated"]:
        m[k] = m[k].fillna(0).astype(int)
    m["growth"] = m.gmv.div(m.gmv.shift(1).replace(0, np.nan)) - 1
    return m.reset_index()


def assortment(d, items, key="category"):
    lines = items.loc[items.order_key.isin(d.order_key)]
    result = (
        lines.groupby(key)
        .agg(
            gmv=("value_cents", "sum"),
            freight=("freight_cents", "sum"),
            units=("line", "size"),
            orders=("order_key", "nunique"),
            products=("product_key", "nunique"),
            sellers=("seller_key", "nunique"),
        )
        .sort_values("gmv", ascending=False)
        .reset_index()
    )
    result["share"] = result.gmv / result.gmv.sum() if result.gmv.sum() else np.nan
    result["cumulative"] = result.share.cumsum()
    return result


def payment_mix(d, payments):
    rows = payments[payments.order_key.isin(d.order_key)]
    result = (
        rows.groupby("method")
        .agg(paid=("amount_cents", "sum"), entries=("sequence", "size"), orders=("order_key", "nunique"))
        .sort_values("paid", ascending=False)
        .reset_index()
    )
    result["share"] = result.paid / result.paid.sum() if result.paid.sum() else np.nan
    return result


def rfm(d, end=LAST):
    r = d.groupby("buyer_key").agg(
        last=("purchased", "max"), frequency=("order_key", "size"), monetary=("gmv", "sum")
    )
    r["recency"] = ((pd.Period(end, "M") + 1).start_time - r["last"]).dt.days
    recent = r.recency.le(90)
    repeated = r.frequency.ge(2)
    premium = r.monetary.ge(r.monetary.quantile(0.75))
    r["segment"] = np.select(
        [recent & repeated, repeated, recent & premium, recent, premium],
        [
            "Active repeat",
            "Lapsed repeat",
            "Recent high value",
            "Recent first order",
            "Lapsed high value",
        ],
        default="Lapsed first order",
    )
    return r.reset_index()


def segments(d, end=LAST):
    return (
        rfm(d, end)
        .groupby("segment")
        .agg(
            buyers=("buyer_key", "size"),
            gmv=("monetary", "sum"),
            median_days=("recency", "median"),
            orders=("frequency", "sum"),
        )
        .sort_values("buyers", ascending=False)
        .reset_index()
    )


def cohorts(d, end=LAST):
    """First purchase in selection. An observed zero is different from a future month."""
    b = d[["month", "buyer_key"]].drop_duplicates().copy()
    b["cohort"] = b.groupby("buyer_key").month.transform("min")
    idx = {m: i for i, m in enumerate(MONTHS)}
    b["age"] = b.month.map(idx) - b.cohort.map(idx)
    counts = b.groupby(["cohort", "age"]).size().unstack(fill_value=0)
    if counts.empty:
        return counts
    span = np.array([idx[end] - idx[c] for c in counts.index])
    counts = counts.reindex(columns=range(span.max() + 1), fill_value=0)
    return counts.where(span[:, None] >= counts.columns.to_numpy()[None, :])


def delivery(d):
    timed = d[d.late_days.notna()].copy()
    timed["speed"] = np.where(timed.late_days.gt(0), "Late", "On time")
    return breakdown(timed, "speed")


def forecast(o):
    """Model selection on validation only. Rolling one-step tests update history each month."""
    series = o.groupby("month").gmv.sum().reindex(MONTHS)
    if series.isna().any():
        raise ValueError("Forecast requires a complete 19-month placed-order series.")
    y = series.to_numpy(float) / 100

    def predict(history):
        level = history[0]
        for v in history[1:]:
            level = 0.6 * v + 0.4 * level
        return [history[-1], history[-3:].mean(), level]

    names = ["Previous month", "3-month mean", "Smoothing 0.6"]
    prediction = np.array([predict(y[:j]) for j in range(6, len(y) + 1)])
    actual = y[6:]
    errors = np.abs(actual[:, None] - prediction[:-1])
    if min(actual[:-4].sum(), actual[-4:].sum()) <= 0:
        raise ValueError("Validation and test totals must be positive.")
    scores = pd.DataFrame(
        dict(
            model=names,
            validation_wape=errors[:-4].sum(axis=0) / actual[:-4].sum(),
            test_wape=errors[-4:].sum(axis=0) / actual[-4:].sum(),
            test_mae=errors[-4:].mean(axis=0),
        )
    )
    k = int(scores.validation_wape.argmin())
    path = pd.DataFrame(
        dict(
            month=MONTHS[6:] + [str(pd.Period(LAST, "M") + 1)],
            actual=[*actual, None],
            predicted=prediction[:, k],
            stage=["Validation"] * (len(actual) - 4) + ["Holdout"] * 4 + ["Outlook"],
        )
    )
    return scores, path, names[k]
