import base64
import json
import re
import zipfile
import zlib
from xml.etree import ElementTree

from commerceiq import ROOT
from commerceiq.powerbi import COLUMNS, MEASURES, rollup


def test_power_bi_integrity(facts):
    path = ROOT / "powerbi"
    model = json.loads((path / "CommerceIQ.SemanticModel/model.bim").read_text())
    table = model["model"]["tables"][0]
    m = "".join(table["partitions"][0]["source"]["expression"])
    source = re.search(r'Binary.FromText\("([^"]+)"', m).group(1)
    assert json.loads(zlib.decompress(base64.b64decode(source), -15)) == rollup(facts[0]).values.tolist()
    assert {d["name"] for d in table["measures"]} == set(MEASURES)
    files = list(path.glob("**/visual.json"))
    assert len(files) == 16
    for file in files:
        props = json.loads(file.read_text())["visual"]["query"]["queryState"]
        for role in props.values():
            for p in role["projections"]:
                assert p["queryRef"].split(".")[1] in [*MEASURES, *COLUMNS]


def test_excel_integrity():
    with zipfile.ZipFile(ROOT / "reports" / "CommerceIQ.xlsx") as z:
        assert z.testzip() is None
        assert any("charts/chart" in n for n in z.namelist())
        assert len([n for n in z.namelist() if re.match("xl/worksheets/sheet[0-9]+.xml", n)]) == 4
        for n in z.namelist():
            if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
                doc = ElementTree.fromstring(z.read(n))
                assert not doc.findall('.//{*}c[@t="e"]')
        brief = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
        for addr, expected in [("C6", 12342450.49), ("C7", 89860), ("C26", 0), ("F26", 0)]:
            cell = brief.find('.//{*}c[@r="' + addr + '"]')
            assert cell.find("{*}f") is not None
            assert abs(float(cell.find("{*}v").text) - expected) < 0.0001


def test_offline_export():
    page = (ROOT / "OPEN_DASHBOARD.html").read_text("utf8")
    template = (ROOT / "web/template.html").read_text("utf8")
    before, after = template.split("__PAYLOAD__")
    payload = json.loads(page.removeprefix(before).removesuffix(after))
    assert len(payload["slices"]) == 24
    for s in payload["slices"].values():
        for dimension in ["monthly", "category", "state", "segment"]:
            assert sum(r["gmv"] for r in s[dimension]) == s["k"]["gmv"]
