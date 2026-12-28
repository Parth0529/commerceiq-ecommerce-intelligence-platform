"""Generate a portable Power BI Project (PBIP + PBIR + Tabular model) from aggregate facts."""

import base64
import hashlib
import json
import zlib

from . import ROOT
from .analytics import completed, load, selection

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
COLUMNS = [
    "Month",
    "Region",
    "State",
    "ValueCents",
    "FreightCents",
    "Orders",
    "Units",
    "Timed",
    "Late",
    "Rated",
    "StarSum",
]
BRL = '"R$" #,0.00'
NUM = "#,0"
PCT = "0.0%"
MEASURES = {
    "Delivered GMV": ("DIVIDE(SUM(Sales[ValueCents]), 100)", BRL),
    "Freight": ("DIVIDE(SUM(Sales[FreightCents]), 100)", BRL),
    "Delivered orders": ("SUM(Sales[Orders])", NUM),
    "Items delivered": ("SUM(Sales[Units])", NUM),
    "Mean basket": ("DIVIDE([Delivered GMV], [Delivered orders])", BRL),
    "Items per basket": ("DIVIDE([Items delivered], [Delivered orders])", "0.00"),
    "Freight to GMV": ("DIVIDE([Freight], [Delivered GMV])", PCT),
    "Timed deliveries": ("SUM(Sales[Timed])", NUM),
    "Late orders": ("SUM(Sales[Late])", NUM),
    "On time": ("DIVIDE([Timed deliveries] - [Late orders], [Timed deliveries])", PCT),
    "Mean review": ("DIVIDE(SUM(Sales[StarSum]), SUM(Sales[Rated]))", "0.00"),
    "Rated share": ("DIVIDE(SUM(Sales[Rated]), [Delivered orders])", PCT),
}


def rollup(o):
    frame = completed(selection(o))
    frame["late"] = frame.late_days.gt(0).fillna(False).astype(int)
    data = (
        frame.groupby(["month", "region", "state"])
        .agg(
            ValueCents=("gmv", "sum"),
            FreightCents=("freight", "sum"),
            Orders=("order_key", "size"),
            Units=("units", "sum"),
            Timed=("late_days", "count"),
            Late=("late", "sum"),
            Rated=("stars", "count"),
            StarSum=("stars", "sum"),
        )
        .reset_index()
    )
    data.columns = COLUMNS
    return data


def model_spec(df):
    packed = base64.b64encode(zlib.compress(df.to_json(orient="values").encode(), 9)[2:-4]).decode()
    names = "{" + ",".join(json.dumps(col) for col in COLUMNS) + "}"
    types = (
        "{"
        + ",".join(
            '{"' + name + '", ' + ("type text" if idx < 3 else "Int64.Type") + "}"
            for idx, name in enumerate(COLUMNS)
        )
        + "}"
    )
    expression = [
        "let",
        f'    Rows = Json.Document(Binary.Decompress(Binary.FromText("{packed}", BinaryEncoding.Base64), Compression.Deflate)),',
        f"    Raw = Table.FromRows(Rows, {names}),",
        f"    Typed = Table.TransformColumnTypes(Raw, {types})",
        "in",
        "    Typed",
    ]
    columns = [
        {
            "name": k,
            "dataType": "string" if index < 3 else "int64",
            "sourceColumn": k,
            "summarizeBy": "none" if index < 3 else "sum",
            "isHidden": index >= 3,
        }
        for index, k in enumerate(COLUMNS)
    ]
    measures = [
        {"name": k, "expression": formula, "formatString": fmt} for k, (formula, fmt) in MEASURES.items()
    ]
    sales = {
        "name": "Sales",
        "columns": columns,
        "measures": measures,
        "partitions": [
            {"name": "Sales", "mode": "import", "source": {"type": "m", "expression": expression}}
        ],
    }
    return {
        "name": "CommerceIQ",
        "compatibilityLevel": 1567,
        "model": {
            "culture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "tables": [sales],
        },
    }


def uid(name):
    return hashlib.sha256(name.encode()).hexdigest()[:20]


def dump(file, spec, schema=None):
    if schema:
        spec = {"$schema": SCHEMA + schema + "/schema.json", **spec}
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def projection(k):
    kind = "Measure" if k in MEASURES else "Column"
    assert k in MEASURES or k in COLUMNS
    return {
        "field": {kind: {"Expression": {"SourceRef": {"Entity": "Sales"}}, "Property": k}},
        "queryRef": "Sales." + k,
        "nativeQueryRef": k,
    }


def page_spec(pages, title, cards, trend, ranking, detail):
    name = uid(title)
    path = pages / name
    dump(
        path / "page.json",
        {"name": name, "displayName": title, "displayOption": "FitToPage", "height": 800, "width": 1320},
        "page/2.0.0",
    )
    z = 0

    def visual(kind, x, y, w, h, **roles):
        nonlocal z
        z += 1
        vid = uid(title + str(z))
        spec = {
            "name": vid,
            "position": {"x": x, "y": y, "width": w, "height": h, "z": z * 1000, "tabOrder": z * 1000},
            "visual": {
                "visualType": kind,
                "query": {
                    "queryState": {
                        k: {"projections": [projection(f) for f in fields]}
                        for k, fields in roles.items()
                    }
                },
                "drillFilterOtherVisuals": True,
            },
        }
        dump(path / "visuals" / vid / "visual.json", spec, "visualContainer/2.1.0")

    for j, field in enumerate(cards):
        visual("card", 12 + 259 * j, 12, 249, 120, Values=[field])
    visual("slicer", 1056, 12, 250, 120, Values=["Region"])
    visual("lineChart", 12, 147, 755, 324, Category=["Month"], Y=[trend])
    visual("clusteredBarChart", 782, 147, 524, 324, Category=["State"], Y=[ranking])
    visual("tableEx", 12, 485, 1294, 300, Values=detail)
    return name


def generate(o, base=ROOT / "powerbi"):
    df = rollup(o)
    model = base / "CommerceIQ.SemanticModel"
    report = base / "CommerceIQ.Report"
    definition = report / "definition"
    dump(
        base / "CommerceIQ.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": report.name}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    dump(model / "definition.pbism", {"version": "1.0", "settings": {}})
    dump(model / "model.bim", model_spec(df))
    dump(
        report / "definition.pbir",
        {"version": "4.0", "datasetReference": {"byPath": {"path": "../" + model.name}}},
    )
    dump(definition / "version.json", {"version": "2.0.0"}, "versionMetadata/1.0.0")
    dump(
        definition / "report.json",
        {
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU10",
                    "reportVersionAtImport": "5.59",
                    "type": "SharedResources",
                }
            }
        },
        "report/2.1.0",
    )
    pages = definition / "pages"
    order = [
        page_spec(
            pages,
            "Sales overview",
            ["Delivered GMV", "Delivered orders", "Mean basket", "Freight"],
            "Delivered GMV",
            "Delivered GMV",
            [
                "Month",
                "Delivered GMV",
                "Delivered orders",
                "Items delivered",
                "Mean basket",
                "Items per basket",
                "Freight",
                "Freight to GMV",
            ],
        ),
        page_spec(
            pages,
            "Delivery and reviews",
            ["Timed deliveries", "Late orders", "On time", "Mean review"],
            "On time",
            "Late orders",
            [
                "Region",
                "State",
                "Delivered orders",
                "Timed deliveries",
                "Late orders",
                "On time",
                "Mean review",
                "Rated share",
            ],
        ),
    ]
    dump(pages / "pages.json", {"pageOrder": order, "activePageName": order[0]}, "pagesMetadata/1.0.0")
    df.to_csv(base / "Sales.csv", index=False, lineterminator="\n")
    (base / "Measures.dax").write_text(
        "DEFINE\n"
        + "".join(f"    MEASURE 'Sales'[{k}] = {expr}\n" for k, (expr, _) in MEASURES.items())
        + 'EVALUATE\n    SUMMARIZECOLUMNS(Sales[Month], "Value", [Delivered GMV], "Delivery rate", [On time])\nORDER BY Sales[Month]\n',
        encoding="utf8",
    )
    print("Created Power BI project with", len(df), "aggregate rows.")


if __name__ == "__main__":
    generate(load()[0])
