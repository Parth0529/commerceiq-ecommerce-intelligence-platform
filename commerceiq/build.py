"""Rebuild the compact facts from Olist v2, without extracting arbitrary paths."""

import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd

from . import DATA, ROOT

API = "https://api.kaggle.com/v1/datasets/download/olistbr/brazilian-ecommerce"
SOURCE = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
FILES = {
    k: f"olist_{k}_dataset.csv"
    for k in (
        "orders",
        "customers",
        "sellers",
        "products",
        "order_items",
        "order_reviews",
        "order_payments",
    )
}
FILES["translation"] = "product_category_name_translation.csv"
REGIONS = {
    s: r
    for r, group in {
        "North": "AC AP AM PA RO RR TO",
        "Northeast": "AL BA CE MA PB PE PI RN SE",
        "Central-West": "DF GO MT MS",
        "Southeast": "ES MG RJ SP",
        "South": "PR RS SC",
    }.items()
    for s in group.split()
}


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(test, msg):
    if not test:
        raise ValueError(msg)


def download(target):
    req = Request(API, headers={"User-Agent": "CommerceIQ-academic/1.0"})
    with urlopen(req, timeout=90) as src, target.open("wb") as out:
        while block := src.read(1 << 20):
            if out.tell() > 75_000_000:
                raise ValueError("Unexpectedly large archive. Check the Olist version.")
            out.write(block)


def unpack(source, tmp):
    expected = json.loads((ROOT / "source-lock.json").read_text())
    source = Path(source)
    paths = {}
    if source.is_dir():
        paths = {k: source / v for k, v in FILES.items()}
    else:
        with ZipFile(source) as archive:
            for k, filename in FILES.items():
                entry = archive.getinfo(filename)
                require(entry.file_size == expected[k]["bytes"], f"Unexpected size for {filename}")
                paths[k] = tmp / filename
                with archive.open(entry) as f, paths[k].open("wb") as out:
                    shutil.copyfileobj(f, out)
    for k, path in paths.items():
        require(sha(path) == expected[k]["sha256"], f"Checksum mismatch for {path.name}. Use Olist v2.")
    return paths


def cents(values):
    raw = pd.to_numeric(values, errors="raise") * 100
    require(
        raw.notna().all() and (raw >= 0).all() and np.allclose(raw, raw.round(), rtol=0, atol=1e-5),
        "Bad currency",
    )
    return raw.round().astype("int64")


def key(values):
    require(not values.isna().any(), "Null identifier")
    return pd.factorize(values, sort=True)[0].astype("int32") + 1


def clean(paths):
    counts = {}

    def read(k, cols=None):
        frame = pd.read_csv(paths[k], usecols=cols, encoding="utf-8-sig")
        counts[k] = len(frame)
        return frame

    o = read("orders")
    c = read("customers", ["customer_id", "customer_unique_id", "customer_state"])
    p = read("products", ["product_id", "product_category_name"])
    s = read("sellers", ["seller_id", "seller_state"])
    t = read("translation")
    i = read("order_items")
    pay = read("order_payments")
    rev = read("order_reviews", ["order_id", "review_score", "review_answer_timestamp"])
    require(o.order_id.is_unique and len(o) == 99441, "Unexpected orders")
    for child in [i, pay, rev]:
        require(child.order_id.isin(o.order_id).all(), "Unknown order in child table")
    require(not i.duplicated(["order_id", "order_item_id"]).any(), "Duplicate item")
    require(not pay.duplicated(["order_id", "payment_sequential"]).any(), "Duplicate payment")
    o = o.merge(c, on="customer_id", how="left", validate="1:1")
    o["order_key"] = key(o.order_id)
    o["buyer_key"] = key(o.customer_unique_id)
    o["state"] = o.customer_state
    o["region"] = o.state.map(REGIONS)
    require(o.region.notna().all(), "Unknown state")
    o["status"] = o.order_status
    for a, b in [
        ("purchased", "order_purchase_timestamp"),
        ("promised", "order_estimated_delivery_date"),
        ("delivered", "order_delivered_customer_date"),
        ("shipped", "order_delivered_carrier_date"),
    ]:
        o[a] = pd.to_datetime(o[b]).dt.normalize()
    o["month"] = o.purchased.dt.strftime("%Y-%m")
    require(o.purchased.notna().all(), "No purchase date")
    valid = o.status.eq("delivered") & o.delivered.ge(o.purchased) & o.promised.notna()
    o["late_days"] = (o.delivered - o.promised).dt.days.where(valid).astype("Int32")
    o["cycle_days"] = (o.delivered - o.purchased).dt.days.where(valid).astype("Int32")
    # Keep the most recently answered review, irrespective of its score.
    rev = rev.sort_values("review_answer_timestamp", kind="stable").drop_duplicates(
        "order_id", keep="last"
    )
    o["stars"] = o.order_id.map(rev.set_index("order_id").review_score).astype("Int8")
    lookup = o.set_index("order_id").order_key
    i = i.merge(p, on="product_id", how="left", validate="m:1").merge(
        s, on="seller_id", how="left", validate="m:1"
    )
    i = i.merge(t, on="product_category_name", how="left", validate="m:1")
    i["category"] = (
        i.product_category_name_english.fillna(i.product_category_name)
        .fillna("Unclassified")
        .str.replace("_", " ")
        .str.strip()
        .str.title()
    )
    i["category"] = i.category.replace(
        {
            "Home Confort": "Home Comfort",
            "Home Comfort 2": "Home Comfort II",
            "Costruction Tools Tools": "Construction Tools",
            "Fashion Underwear Beach": "Fashion & Swimwear",
            "Cds Dvds Musicals": "CDs & DVDs",
            "Computers Accessories": "Computer Accessories",
            "Health Beauty": "Health & Beauty",
            "Bed Bath Table": "Bed, Bath & Table",
            "Sports Leisure": "Sports & Leisure",
            "Watches Gifts": "Watches & Gifts",
            "Furniture Decor": "Furniture & Decor",
            "Audio": "Audio",
        }
    )
    i["product_key"] = key(i.product_id)
    i["seller_key"] = key(i.seller_id)
    i["order_key"] = i.order_id.map(lookup)
    i["line"] = i.order_item_id
    i["value_cents"] = cents(i.price)
    i["freight_cents"] = cents(i.freight_value)
    pay["order_key"] = pay.order_id.map(lookup)
    pay["method"] = pay.payment_type.map(
        {
            "credit_card": "Credit card",
            "debit_card": "Debit card",
            "voucher": "Voucher",
            "boleto": "Boleto",
            "not_defined": "Unspecified",
        }
    )
    pay["amount_cents"] = cents(pay.payment_value)
    pay["installments"] = pay.payment_installments
    pay["sequence"] = pay.payment_sequential
    require(pay.method.notna().all() and i.seller_state.notna().all(), "Unexpected mapping")
    lines = i.groupby("order_key").agg(
        gmv=("value_cents", "sum"),
        freight=("freight_cents", "sum"),
        units=("line", "size"),
        seller_count=("seller_key", "nunique"),
    )
    paid = pay.groupby("order_key").agg(paid=("amount_cents", "sum"), payment_count=("sequence", "size"))
    o = o.join(lines, on="order_key").join(paid, on="order_key")
    for col in [*lines.columns, *paid.columns]:
        o[col] = o[col].fillna(0).astype("int64")
    require(
        o.gmv.sum() == i.value_cents.sum() and o.paid.sum() == pay.amount_cents.sum(),
        "Fact reconciliation failed",
    )
    facts = {
        "orders": o[
            "order_key buyer_key purchased month state region status promised shipped delivered cycle_days late_days stars gmv freight units seller_count paid payment_count".split()
        ],
        "items": i[
            "order_key line product_key seller_key seller_state category value_cents freight_cents".split()
        ],
        "payments": pay["order_key sequence method installments amount_cents".split()],
    }
    return facts, counts


def build(source=None, out=DATA):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        if not source:
            source = tmp / "olist.zip"
            download(source)
        facts, counts = clean(unpack(source, tmp))
        info = {
            "source": SOURCE,
            "version": 2,
            "license": "CC BY-NC-SA 4.0",
            "source_rows": counts,
            "files": {},
        }
        for name, frame in facts.items():
            file = tmp / (name + ".parquet")
            frame.to_parquet(file, compression="zstd", index=False)
            info["files"][file.name] = {"rows": len(frame), "sha256": sha(file)}
        for name in info["files"]:
            shutil.copyfile(tmp / name, out / name)
        (out / "manifest.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        print("Built", counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, help="Local Kaggle ZIP or extracted folder. Otherwise downloads v2."
    )
    parser.add_argument("--out", type=Path, default=DATA)
    args = parser.parse_args()
    build(args.source, args.out)
