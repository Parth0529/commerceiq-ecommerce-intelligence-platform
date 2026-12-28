"""Publish a portable dashboard. Only aggregate results are embedded."""

import json

from . import FIRST, LAST, ROOT
from .analytics import (
    assortment,
    breakdown,
    cohorts,
    completed,
    delivery,
    forecast,
    headline,
    load,
    monthly,
    payment_mix,
    segments,
    selection,
)

WINDOWS = {
    "Full period": (FIRST, LAST),
    "2017": (FIRST, "2017-12"),
    "Jan–Jul 2017": (FIRST, "2017-07"),
    "Jan–Jul 2018": ("2018-01", LAST),
}


def records(df):
    return json.loads(df.to_json(orient="records", double_precision=8))


def payload(facts):
    o, i, p = facts
    result = {}
    for key, (start, end) in WINDOWS.items():
        for region in ["Brazil", *sorted(o.region.unique())]:
            x = selection(o, start, end, region)
            d = completed(x)
            c = cohorts(d, end)
            result[key + "|" + region] = dict(
                k=headline(x),
                monthly=records(monthly(x, start, end)),
                category=records(assortment(d, i)),
                state=records(breakdown(d, "state")),
                segment=records(segments(d, end)),
                delivery=records(delivery(d)),
                payments=records(payment_mix(d, p)),
                cohort=records(c.reset_index()),
            )
    scores, path, best = forecast(selection(o))
    return dict(slices=result, scores=records(scores), path=records(path), best=best)


def publish(facts):
    template = (ROOT / "web" / "template.html").read_text("utf8")
    data = json.dumps(
        payload(facts), ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", r"\u003c")
    (ROOT / "OPEN_DASHBOARD.html").write_text(template.replace("__PAYLOAD__", data), encoding="utf-8")
    print("Wrote OPEN_DASHBOARD.html")


if __name__ == "__main__":
    publish(load())
