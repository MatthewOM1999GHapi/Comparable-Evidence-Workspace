import io
import os
from datetime import date

import pytest
from docx import Document
from openpyxl import load_workbook

from valuer import calcs, evidence as ev, exports as ex

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = date(2026, 12, 2)


def _report(asset_class="Office", anonymise=True, discount=0.0):
    f = os.path.join(ROOT, "samples", "belfast_deal_log_SYNTHETIC.csv")
    df = ev.read_upload(f, open(f, "rb").read())
    rows, _ = ev.apply_mapping(df, ev.auto_map(df.columns), direct_submarket="Belfast CBD")
    use = "Retail" if asset_class == "Retail" else "Office"
    comps = ev.append_comps([], [r for r in rows if r["description"].startswith(use)], "add")
    subject = ev.blank_subject(description="Subject, Belfast BT1", area_sqft=5000, itza_sqft=900, epc="B")
    adj = {}
    for c in comps:
        cat = calcs.rics_category(c, TODAY)[0]
        adj[c["ref"]] = dict(calcs.suggest_adjustments(subject, c, 2.0, TODAY), weight=calcs.default_weight(cat), include=cat != "C")
    an, za = calcs.analyse(comps, subject, asset_class, adj, discount, TODAY)
    ad = calcs.adopted_rent(an)
    return ex.build_report(subject=subject, rows=an, metric="zone_a" if za else "overall", adopted=ad,
                           adopted_value=ad["value"], overridden=False,
                           rationale=calcs.rationale(ad, an, subject, "overall", ad["value"], False), asset_class=asset_class,
                           flags=["Test flag"], checks=ev.CLASS_CHECKS[asset_class], settings=dict(growth_pa=2, discount_rate=discount),
                           anonymise=anonymise, today=TODAY), comps


@pytest.mark.parametrize("asset_class", ["Office", "Retail"])
def test_docx_builds_with_all_sections(asset_class):
    rep, _ = _report(asset_class)
    doc = Document(io.BytesIO(ex.build_docx(rep)))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "COMPARABLE EVIDENCE SCHEDULE & RENTAL ANALYSIS" in text
    for h in ("Subject property", "Evidence schedule", "Adjustments", "Adopted rent", "Market flags",
              "Registered Valuer checklist", "Caveats", "SYNTHETIC"):
        assert h in text
    assert "Registered Valuer" in text and "Rationale" in text
    cells = " ".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert "Valuation date" in cells and "02 December 2026" in cells
    assert len(doc.tables) >= 4


def test_docx_anonymises_confidential_comps():
    rep, comps = _report(anonymise=True)
    conf = [c for c in comps if c["confidential"]]
    assert conf
    body = "\n".join(cell.text for t in Document(io.BytesIO(ex.build_docx(rep))).tables for row in t.rows for cell in row.cells)
    for c in conf:
        assert c["tenant"] not in body
        assert c["description"] not in body  # full address replaced by street/area
    rep2, _ = _report(anonymise=False)
    body2 = "\n".join(cell.text for t in Document(io.BytesIO(ex.build_docx(rep2))).tables for row in t.rows for cell in row.cells)
    assert conf[0]["description"] in body2


def test_xlsx_builds_with_live_formulas():
    rep, _ = _report()
    wb = load_workbook(io.BytesIO(ex.build_xlsx(rep)))
    ws = wb["Comp schedule"]
    assert ws["K5"].value.startswith("=") and ws["N5"].value.startswith("=") and ws["Z5"].value.startswith("=")
    assert "Settings!$B$2" in ws["N5"].value  # discount toggle wired in
    assert wb["Adopted rent"]["B3"].value.startswith("=IFERROR(SUM(")
    assert {"Comp schedule", "Settings", "Adopted rent"} <= set(wb.sheetnames)
    assert wb["Settings"]["A5"].value.startswith("Valuation date") and wb["Settings"]["B5"].value.year == 2026


def test_spreadsheet_ner_logic_matches_engine():
    rep, comps = _report()
    for c in comps:
        assert ex.ner_formula_check(c) == pytest.approx(calcs.net_effective(
            c["headline_rent_pa"], c["term_years"], c["break_years"], c["rent_free_months"], c["capital_contribution"]))
