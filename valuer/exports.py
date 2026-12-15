"""Word and Excel outputs for the comparable evidence analysis.

``report`` is a plain dict assembled by the app (see ``build_report``) so these builders are testable
without Streamlit.
"""
from __future__ import annotations

import io
from datetime import date, datetime

from .calcs import ADJ_KEYS, ADJ_LABELS, fnum, term_certain
from .evidence import ORIGINS, anonymise_comp

RICS_CAVEAT = (
    "RICS Registered Valuer verification required. This schedule is an automated preliminary analysis. All evidence, "
    "measurements, figures and adjustments must be verified against source documents and reviewed by a RICS Registered "
    "Valuer before use in any valuation, in line with the RICS Valuation – Global Standards (Red Book) and the Business "
    "Tenancies (Northern Ireland) Order 1996 where relevant. Category B and C evidence must not be treated as achieved rents."
)
RED, INK, MUTED = "E2001A", "181719", "6F6A6B"


def build_report(*, subject, rows, metric, adopted, adopted_value, overridden, rationale, asset_class, flags, checks,
                 settings, anonymise=True, engine="", today=None):
    """Bundle everything the exports need. Confidential comps are anonymised here when requested."""
    out_rows = []
    any_conf = False
    for r in rows:
        c = r["comp"]
        if anonymise and c.get("confidential"):
            c = anonymise_comp(c)
            any_conf = True
        out_rows.append(dict(r, comp=c))
    synthetic = any("synthetic" in f"{r['comp'].get('source', '')} {r['comp'].get('notes', '')}".lower() for r in rows) or \
        any(r["comp"].get("origin") == "sample" for r in rows)
    area = fnum(subject.get("itza_sqft")) if metric == "zone_a" and fnum(subject.get("itza_sqft")) else fnum(subject.get("area_sqft"))
    return dict(generated=datetime.now(), today=today or date.today(), subject=subject, rows=out_rows, metric=metric,
                adopted=adopted, adopted_value=adopted_value, overridden=overridden, rationale=rationale,
                asset_class=asset_class, flags=flags or [], checks=checks or [], settings=settings or {},
                anonymised=any_conf, synthetic=synthetic, engine=engine, rent_area=area,
                subject_rent=(adopted_value or 0) * area)


def _metric_label(report):
    return "Zone A £/sq ft (net effective)" if report["metric"] == "zone_a" else "£/sq ft overall (net effective)"


def _m(x, dp=2):
    return f"£{x:,.{dp}f}" if x not in (None, "") else "n/a"


# ================================================================= Word
def build_docx(report) -> bytes:
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Cm(1.8))
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10)
    for name, size in (("Heading 1", 14), ("Heading 2", 12)):
        h = doc.styles[name]
        h.font.name, h.font.size, h.font.bold = "Calibri", Pt(size), True
        h.font.color.rgb = RGBColor.from_string(INK)

    def shade(cell, hex_fill):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
        tcPr.append(shd)

    def table(headers, data, widths=None, font=8.5):
        t = doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(headers):
            cell = t.rows[0].cells[i]
            cell.text = ""
            run = cell.paragraphs[0].add_run(h)
            run.bold, run.font.size = True, Pt(font)
            run.font.color.rgb = RGBColor(255, 255, 255)
            shade(cell, INK)
        for row in data:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                run = cells[i].paragraphs[0].add_run(str(v))
                run.font.size = Pt(font)
        if widths:
            t.autofit = False
            for i, gc in enumerate(t._tbl.tblGrid.findall(qn("w:gridCol"))):
                gc.set(qn("w:w"), str(int(Cm(widths[i]).twips)))
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        return t

    def heading(text, level=1):
        p = doc.add_heading(text, level=level)
        if level == 1:
            pPr = p._p.get_or_add_pPr()
            bdr = OxmlElement("w:pBdr")
            b = OxmlElement("w:bottom")
            b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "12"); b.set(qn("w:space"), "1"); b.set(qn("w:color"), RED)
            bdr.append(b); pPr.append(bdr)
        return p

    s, set_ = report["subject"], report["settings"]
    title = doc.add_paragraph()
    r = title.add_run("COMPARABLE EVIDENCE SCHEDULE & RENTAL ANALYSIS")
    r.bold, r.font.size = True, Pt(18)
    r.font.color.rgb = RGBColor.from_string(INK)
    sub = doc.add_paragraph()
    r = sub.add_run(f"{s.get('description') or 'Subject property'} · {report['asset_class']} · prepared "
                    f"{report['generated']:%d %B %Y}")
    r.font.color.rgb = RGBColor.from_string(MUTED)
    warn = doc.add_paragraph()
    r = warn.add_run("DRAFT — preliminary analysis for RICS Registered Valuer review. Not a valuation.")
    r.bold = True
    r.font.color.rgb = RGBColor.from_string(RED)
    if report["synthetic"]:
        r = doc.add_paragraph().add_run("Contains SYNTHETIC demonstration data — not real transactions.")
        r.bold = True
        r.font.color.rgb = RGBColor.from_string(RED)

    heading("1. Subject property")
    table(["Item", "Detail"], [
        ["Valuation date", f"{report['today']:%d %B %Y}"],
        ["Address / description", s.get("description") or "—"],
        ["Area (sq ft)", f"{fnum(s.get('area_sqft')):,.0f}"],
        ["ITZA (sq ft)", f"{fnum(s.get('itza_sqft')):,.0f}" if fnum(s.get("itza_sqft")) else "—"],
        ["EPC / eaves", " / ".join(x for x in [str(s.get('epc') or ''), f"{fnum(s.get('eaves_m')):g} m" if fnum(s.get('eaves_m')) else ""] if x) or "—"],
        ["Notes", s.get("notes") or "—"],
        ["Analysis basis", _metric_label(report)],
        ["Net effective method", "Incentives spread over term certain to first break" +
         (f", discounted at {set_.get('discount_rate'):g}% pa" if fnum(set_.get("discount_rate")) else " (straight-line)")],
        ["Rental growth for time adjustments", f"{fnum(set_.get('growth_pa')):g}% pa"],
    ], widths=[6, 18], font=9)

    heading("2. Evidence schedule")
    za = report["metric"] == "zone_a"
    data = []
    for x in report["rows"]:
        c = x["comp"]
        data.append([x["ref"], c.get("description", ""), f"{c['date']:%b %Y}" if c.get("date") else "—", c.get("basis", ""),
                     x["cat"], f"{fnum(c.get('area_sqft')):,.0f}", _m(x["headline_psf"]), _m(x["ner_psf"]),
                     _m(x["zone_a_ner"]) if za else "—", f"{x['total_adj']:+.1f}%", _m(x["adjusted"]),
                     f"{x['weight']:g}" if x["include"] else "excl.", ORIGINS.get(c.get("origin"), "")])
    table(["Ref", "Address", "Date", "Basis", "Cat", "Sq ft", "Headline £psf", "NER £psf", "NER Zone A", "Σ adj",
           "Adjusted", "Weight", "Origin"], data, widths=[1.1, 6.2, 1.6, 2.6, 0.9, 1.4, 1.7, 1.6, 1.7, 1.3, 1.7, 1.3, 1.6])
    doc.add_paragraph().add_run(
        "RICS hierarchy: Category A = direct, completed, recent lettings; B = asking/agreed/historic/indirect evidence requiring "
        "adjustment; C = background market data (excluded from the calculation).").font.size = Pt(8)

    heading("3. Adjustments (comparable → subject)")
    adj_rows = [[x["ref"]] + [f"{x['adj'][k]:+.1f}%" for k in ADJ_KEYS] + [f"{x['total_adj']:+.1f}%", x.get("reasons") or ""]
                for x in report["rows"] if x["cat"] != "C"]
    table(["Ref"] + [ADJ_LABELS[k] for k in ADJ_KEYS] + ["Total", "Reasoning"], adj_rows,
          widths=[1.1, 1.8, 1.8, 1.8, 1.8, 1.6, 1.5, 13.5])

    heading("4. Adopted rent")
    ad = report["adopted"]
    unit = "Zone A £/sq ft" if za else "£/sq ft"
    lines = [["Adopted rate", f"{_m(report['adopted_value'])} {unit}" + (" (valuer override)" if report["overridden"] else "")]]
    if ad:
        lines += [["Weighted evidence", f"{_m(ad['value'])} from {ad['n']} comparables ({ad['n_a']} Category A)"],
                  ["Adjusted range / median", f"{_m(ad['min'])} – {_m(ad['max'])} / {_m(ad['median'])}"]]
    if report["rent_area"]:
        lines.append(["Indicative rent", f"{_m(report['subject_rent'], 0)} pa ({unit} × {report['rent_area']:,.0f} sq ft "
                                         f"{'ITZA' if za else ''})".replace(" )", ")")])
    table(["Measure", "Figure"], lines, widths=[6, 18], font=9.5)
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.add_run("Rationale: ").bold = True
    p.add_run(report["rationale"])

    alerts = [(x["ref"], x["alerts"]) for x in report["rows"] if x["alerts"]]
    if alerts:
        heading("5. Comparable alerts")
        for ref, al in alerts:
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"{ref}: ").bold = True
            p.add_run(" ".join(al))
    heading("6. Market flags")
    for f in report["flags"] or ["None recorded."]:
        doc.add_paragraph(f, style="List Bullet")
    heading("7. Registered Valuer checklist")
    for q in report["checks"]:
        doc.add_paragraph(f"☐  {q}")
    heading("8. Caveats")
    doc.add_paragraph(RICS_CAVEAT)
    if report["anonymised"]:
        doc.add_paragraph("Comparables flagged confidential have been anonymised: addresses generalised to street/area and "
                          "occupier details removed.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ================================================================= Excel
XL_COLS = ["Ref", "Origin", "Address", "Date", "Basis", "RICS cat", "Area sq ft", "Headline rent £ pa", "Term yrs",
           "First break yr", "Term certain yrs", "Rent-free months", "Capital contribution £", "NER £ pa",
           "Headline £psf", "NER £psf", "Zone A £psf (headline)", "Zone A NER £psf", "Analysis base £psf",
           "Adj location %", "Adj spec/EPC %", "Adj size %", "Adj time %", "Adj other %", "Total adj %",
           "Adjusted £psf", "Weight", "Include (1/0)", "Weighted value", "Weight used"]


def build_xlsx(report) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = "Comp schedule"
    sset = wb.create_sheet("Settings")
    summ = wb.create_sheet("Adopted rent")

    # ---- settings (named cells referenced by formulas)
    dr = fnum(report["settings"].get("discount_rate"))
    sset["A1"], sset["B1"] = "Analysis on Zone A (1) or overall (0)", 1 if report["metric"] == "zone_a" else 0
    sset["A2"], sset["B2"] = "NER discount rate % pa (0 = straight-line)", dr
    sset["A3"], sset["B3"] = "Monthly rate", "=(1+B2/100)^(1/12)-1"
    sset["A4"], sset["B4"] = "Rental growth % pa (used for suggested time adjustments)", fnum(report["settings"].get("growth_pa"))
    sset["A5"], sset["B5"] = "Valuation date (as at)", report["today"]
    sset["B5"].number_format = "dd/mm/yyyy"
    sset["A6"] = "Formulas spread incentives over the term certain to the first break (straight-line when B2 = 0)."
    sset.column_dimensions["A"].width = 58

    head_font, fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=INK)
    title = "COMPARABLE EVIDENCE SCHEDULE — " + (report["subject"].get("description") or "Subject")
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = ("DRAFT for RICS Registered Valuer review. Blue cells are inputs; black cells are formulas."
                + ("  Contains SYNTHETIC demonstration data." if report["synthetic"] else ""))
    ws["A2"].font = Font(color=RED, bold=True)
    hr = 4
    for i, h in enumerate(XL_COLS, 1):
        c = ws.cell(row=hr, column=i, value=h)
        c.font, c.fill = head_font, fill
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[hr].height = 42
    inp = Font(color="1F4E9E")
    first = hr + 1
    for n, x in enumerate(report["rows"]):
        r = first + n
        c = x["comp"]
        vals = {1: x["ref"], 2: ORIGINS.get(c.get("origin"), ""), 3: c.get("description", ""), 4: c.get("date"),
                5: c.get("basis", ""), 6: x["cat"], 7: fnum(c.get("area_sqft")), 8: fnum(c.get("headline_rent_pa")),
                9: fnum(c.get("term_years")), 10: fnum(c.get("break_years")), 12: fnum(c.get("rent_free_months")),
                13: fnum(c.get("capital_contribution")), 17: fnum(c.get("zone_a_psf")),
                20: x["adj"]["adj_location"], 21: x["adj"]["adj_spec"], 22: x["adj"]["adj_size"],
                23: x["adj"]["adj_time"], 24: x["adj"]["adj_other"], 27: x["weight"], 28: 1 if x["include"] else 0}
        for col, v in vals.items():
            cell = ws.cell(row=r, column=col, value=v)
            if col >= 7:
                cell.font = inp
        ws.cell(row=r, column=4).number_format = "mmm yyyy"
        G, H, I, J, K, Lc, M, N = (f"{L(i)}{r}" for i in (7, 8, 9, 10, 11, 12, 13, 14))
        ws[K] = f"=IF(AND({J}>0,{I}>0),MIN({I},{J}),IF({J}>0,{J},{I}))"
        straight = f"({H}*({K}-MIN({Lc}/12,{K}))-{M})/{K}"
        n_m = f"ROUND({K}*12,0)"
        k_m = f"MIN(ROUND({Lc},0),{n_m})"
        disc = (f"({H}/12*PV(Settings!$B$3,{n_m}-{k_m},-1,0,1)/(1+Settings!$B$3)^{k_m}-{M})"
                f"/PV(Settings!$B$3,{n_m},-1,0,1)*12")
        ws[N] = f"=IF({H}<=0,0,IF({K}<=0,{H},IF(Settings!$B$2>0,{disc},{straight})))"
        ws[f"O{r}"] = f'=IF(AND({G}>0,{H}>0),{H}/{G},"")'
        ws[f"P{r}"] = f'=IF(AND({G}>0,{H}>0),{N}/{G},"")'
        ws[f"R{r}"] = f'=IF(AND(Q{r}>0,{H}>0),Q{r}*{N}/{H},"")'
        ws[f"S{r}"] = f'=IF(Settings!$B$1=1,R{r},P{r})'
        ws[f"Y{r}"] = f"=SUM(T{r}:X{r})"
        ws[f"Z{r}"] = f'=IF(S{r}="","",S{r}*(1+Y{r}/100))'
        ws[f"AC{r}"] = f'=IF(AND(AB{r}=1,Z{r}<>"",AA{r}>0),Z{r}*AA{r},0)'
        ws[f"AD{r}"] = f'=IF(AND(AB{r}=1,Z{r}<>"",AA{r}>0),AA{r},0)'
        for col in "NOPRSZ":
            ws[f"{col}{r}"].number_format = '£#,##0.00' if col != "N" else '£#,##0'
        ws[H].number_format = ws[M].number_format = '£#,##0'
        ws[G].number_format = '#,##0'
    last = first + max(len(report["rows"]), 1) - 1
    dv = DataValidation(type="list", formula1='"1,0"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add(f"AB{first}:AB{last}")
    widths = [6, 10, 44, 10, 20, 7, 10, 12, 7, 8, 9, 9, 12, 12, 10, 10, 11, 11, 11] + [8] * 6 + [10, 8, 9, 11, 9]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[L(i)].width = w
    ws.freeze_panes = ws.cell(row=first, column=4)

    # ---- adopted rent summary
    za = report["metric"] == "zone_a"
    unit = "Zone A £/sq ft" if za else "£/sq ft"
    summ.column_dimensions["A"].width = 46
    summ.column_dimensions["B"].width = 18
    summ["A1"] = "ADOPTED RENT"
    summ["A1"].font = Font(bold=True, size=14)
    rows = [
        ("Weighted adjusted evidence (" + unit + ")", f"=IFERROR(SUM('Comp schedule'!AC{first}:AC{last})/SUM('Comp schedule'!AD{first}:AD{last}),0)", '£#,##0.00'),
        ("Valuer override (leave blank to use weighted)", report["adopted_value"] if report["overridden"] else None, '£#,##0.00'),
        ("Adopted rate (" + unit + ")", "=IF(B4<>\"\",B4,B3)", '£#,##0.00'),
        ("Subject area used (sq ft" + (" ITZA" if za else "") + ")", report["rent_area"], '#,##0'),
        ("Indicative rent £ pa", "=B5*B6", '£#,##0'),
    ]
    for i, (label, val, fmt) in enumerate(rows, 3):
        summ[f"A{i}"] = label
        summ[f"B{i}"] = val
        summ[f"B{i}"].number_format = fmt
        if i in (4, 6):
            summ[f"B{i}"].font = inp
    summ["B5"].font = summ["B7"].font = Font(bold=True)
    summ["A9"] = "Rationale"
    summ["A9"].font = Font(bold=True)
    summ["A10"] = report["rationale"]
    summ["A10"].alignment = Alignment(wrap_text=True, vertical="top")
    summ.merge_cells("A10:F16")
    summ["A18"] = RICS_CAVEAT
    summ["A18"].alignment = Alignment(wrap_text=True, vertical="top")
    summ.merge_cells("A18:F23")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def ner_formula_check(c: dict) -> float:
    """Straight-line NER exactly as the spreadsheet computes it (used by tests)."""
    T = term_certain(c.get("term_years"), c.get("break_years"))
    rent = fnum(c.get("headline_rent_pa"))
    if rent <= 0:
        return 0.0
    if T <= 0:
        return rent
    return (rent * (T - min(fnum(c.get("rent_free_months")) / 12, T)) - fnum(c.get("capital_contribution"))) / T
