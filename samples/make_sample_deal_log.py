"""Generate the SYNTHETIC Belfast deal log used to demo the import feature.

Every deal, occupier and figure below is FICTIONAL. Street names are real places so the demo reads
naturally, but no row describes a real transaction, tenant or confidential term.

Run:  python samples/make_sample_deal_log.py
"""
import os

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

HERE = os.path.dirname(os.path.abspath(__file__))
XLSX = os.path.join(HERE, "belfast_deal_log_SYNTHETIC.xlsx")
CSV = os.path.join(HERE, "belfast_deal_log_SYNTHETIC.csv")

# Headers deliberately differ from the app's field names to show the column-mapping step.
COLS = ["Deal Ref", "Completion / Quote Date", "Property Address", "Town", "Sub-market", "Use", "Occupier",
        "Size (sq ft NIA/GIA)", "Rent (£ per annum)", "Lease Length (yrs)", "Tenant Break (yr)", "Rent Free (mths)",
        "Landlord Contribution (£)", "Deal Status", "Zone A (£/sq ft)", "EPC", "Eaves (m)", "Agent", "Comments",
        "Confidential?"]

O, I, R = "Office", "Industrial", "Retail"
DEALS = [
    # date, address, town, sub-market, use, size, rent, term, break, rf, capcon, status, zoneA, epc, eaves, comments, conf
    ("2026-10-14", "2nd Floor, 9 Bedford Street", "Belfast BT2", "Belfast CBD", O, 6200, 155000, 10, 5, 9, 0, "Completed", None, "B", None, "Grade A, Linen Quarter; 4 car spaces licensed separately", "Y"),
    ("2026-09-03", "4th Floor, 21 Donegall Square East", "Belfast BT1", "Belfast CBD", O, 4100, 98400, 5, 0, 6, 0, "Completed", None, "B", None, "Grade A; refurbished floor plate", "N"),
    ("2026-08-19", "Part 3rd Floor, 2 Lanyon Place", "Belfast BT1", "Belfast CBD", O, 9800, 254800, 10, 5, 12, 60000, "Completed", None, "A", None, "Grade A; heavy incentive package; Cat A fit-out contribution", "Y"),
    ("2026-06-30", "1st Floor, 44 Great Victoria Street", "Belfast BT2", "Belfast CBD", O, 3000, 54000, 5, 3, 3, 0, "Completed", None, "C", None, "Grade B; lift; no parking", "N"),
    ("2026-11-10", "Upper Floors, 15 Chichester Street", "Belfast BT1", "Belfast CBD", O, 5500, 143000, 10, 0, 0, 0, "Quoting", None, "B", None, "Quoting only; incentives negotiable", "N"),
    ("2026-11-02", "Ground Floor, 7 Clarendon Road", "Belfast BT1", "Belfast CBD", O, 7200, 176400, 10, 5, 9, 25000, "Heads agreed", None, "A", None, "Grade A waterfront; under offer", "Y"),
    ("2025-11-20", "3rd Floor, 1 Cromac Place, Gasworks", "Belfast BT7", "Belfast CBD", O, 8400, 189000, 10, 5, 12, 40000, "Completed", None, "B", None, "Grade A; historic deal", "N"),
    ("2026-07-15", "Unit 5, Weavers Court Business Park, Linfield Road", "Belfast BT12", "Belfast suburban", O, 2600, 39000, 5, 3, 3, 0, "Completed", None, "C", None, "Suburban business park office; free parking 1:250 sq ft", "N"),
    ("2026-03-04", "Unit 12, Weavers Court Business Park, Linfield Road", "Belfast BT12", "Belfast suburban", O, 4200, 60900, 10, 5, 6, 0, "Completed", None, "C", None, "Suburban; open plan; parking included", "N"),
    ("2026-05-21", "Block 2, Balmoral Business Park, Boucher Crescent", "Belfast BT12", "Belfast suburban", O, 3800, 49400, 5, 0, 3, 0, "Completed", None, "D", None, "Suburban business park; EPC D", "N"),
    ("2025-09-12", "Suite 4, 330 Ormeau Road", "Belfast BT7", "Belfast suburban", O, 1900, 26600, 3, 0, 0, 0, "Completed", None, "E", None, "Secondary suburban office; EPC E", "N"),
    ("2026-09-25", "Unit 3, Mallusk Road Business Park", "Newtownabbey BT36", "Mallusk", I, 22000, 143000, 10, 5, 3, 0, "Completed", None, "B", 8, "Detached warehouse; 5 dock doors; secure yard", "N"),
    ("2026-06-11", "Unit 9, Global Point, Ballyhenry Road", "Newtownabbey BT36", "Mallusk", I, 40000, 270000, 15, 10, 6, 0, "Completed", None, "A", 10, "Modern distribution unit; 10 dock doors; larger quantum", "Y"),
    ("2026-11-05", "Unit 1, Antrim Road Industrial Estate", "Newtownabbey BT36", "Mallusk", I, 20000, 170000, 10, 0, 0, 0, "Quoting", None, "B", 8, "Quoting only; 8 m eaves", "N"),
    ("2026-02-18", "Unit 6, Kilbegs Business Park, Kilbegs Road", "Antrim BT41", "Antrim", I, 15000, 93750, 10, 5, 3, 0, "Completed", None, "C", 7, "7 m eaves; good yard; outer location", "N"),
    ("2025-08-07", "Unit 14, Enkalon Industrial Estate", "Antrim BT41", "Antrim", I, 12000, 66000, 5, 0, 3, 0, "Completed", None, "D", 6, "Older stock; 6 m eaves; tight yard", "N"),
    ("2026-04-29", "Unit 2, Trooperslane Industrial Estate", "Carrickfergus BT38", "Carrickfergus", I, 9500, 57000, 10, 5, 3, 0, "Completed", None, "C", 6.5, "Mid-terrace; 6.5 m eaves; limited yard", "N"),
    ("2026-10-01", "Unit 8, Kilroot Business Park, Larne Road", "Carrickfergus BT38", "Carrickfergus", I, 18000, 117000, 10, 5, 6, 0, "Heads agreed", None, "B", 8, "Under offer; new build; 8 m eaves", "Y"),
    ("2026-08-08", "412 Lisburn Road", "Belfast BT9", "Lisburn Road", R, 1450, 46000, 10, 5, 6, 0, "Completed", 70, "C", None, "Prime Lisburn Road pitch; cafe/retail", "N"),
    ("2026-05-14", "389 Lisburn Road", "Belfast BT9", "Lisburn Road", R, 1600, 48000, 10, 0, 3, 0, "Completed", 66, "C", None, "Good pitch; A1 retail", "N"),
    ("2026-11-12", "455 Lisburn Road", "Belfast BT9", "Lisburn Road", R, 1500, 52500, 10, 0, 0, 0, "Quoting", 75, "C", None, "Quoting only", "N"),
    ("2026-09-17", "18 Donegall Place", "Belfast BT1", "Belfast city centre retail", R, 3200, 160000, 10, 5, 12, 50000, "Completed", 165, "B", None, "Prime city centre; turnover top-up above base", "Y"),
    ("2025-10-02", "41 Ann Street", "Belfast BT1", "Belfast city centre retail", R, 1800, 45000, 5, 0, 6, 0, "Completed", 58, "D", None, "Secondary city centre pitch", "N"),
    ("2026-07-03", "27 Bow Street", "Lisburn BT28", "Lisburn", R, 1800, 34200, 5, 3, 3, 0, "Completed", 45, "C", None, "Lisburn prime pitch; service charge nil", "N"),
    ("2026-03-26", "Unit 4, Bow Street Mall", "Lisburn BT28", "Lisburn", R, 2400, 42000, 10, 5, 6, 10000, "Completed", 40, "B", None, "Shopping centre unit; service charge £3.20 psf", "N"),
    ("2026-06-05", "62 Main Street", "Bangor BT20", "Bangor", R, 1300, 19500, 5, 0, 3, 0, "Completed", 32, "D", None, "Bangor town centre; secondary", "N"),
    ("2026-10-22", "15 High Street", "Bangor BT20", "Bangor", R, 1100, 18700, 10, 5, 6, 0, "Heads agreed", 36, "C", None, "Under offer; good pitch", "N"),
    ("2026-09-09", "Market commentary — Belfast CBD offices", "Belfast", "Belfast CBD", O, None, None, None, None, None, None, "Market commentary", None, None, None, "Agency research: prime Grade A headline £25–£27 psf", "N"),
    # ---- additional offices
    ("2026-04-16", "5th Floor, 10 Linenhall Street", "Belfast BT2", "Belfast CBD", O, 5200, 122200, 10, 5, 9, 0, "Completed", None, "B", None, "Grade A; Linen Quarter; open plan", "N"),
    ("2026-07-28", "Ground & 1st Floor, Ebrington Square", "Derry~Londonderry BT47", "Derry~Londonderry", O, 4800, 72000, 10, 5, 6, 0, "Completed", None, "B", None, "Refurbished heritage building; regional office", "N"),
    # ---- additional retail (Zone A)
    ("2026-02-11", "367 Lisburn Road", "Belfast BT9", "Lisburn Road", R, 1350, 40500, 10, 5, 3, 0, "Completed", 64, "C", None, "Good pitch; former boutique", "N"),
    ("2026-10-08", "430 Lisburn Road", "Belfast BT9", "Lisburn Road", R, 1700, 55250, 10, 5, 6, 0, "Completed", 73, "B", None, "Prime Lisburn Road; corner frontage", "Y"),
    ("2026-11-18", "398 Lisburn Road", "Belfast BT9", "Lisburn Road", R, 1250, 40000, 10, 0, 3, 0, "Heads agreed", 70, "C", None, "Under offer; restaurant use", "N"),
    ("2026-10-30", "Market commentary — Lisburn Road retail", "Belfast", "Lisburn Road", R, None, None, None, None, None, None, "Market commentary", None, None, None, "Agency research: Lisburn Road Zone A £60–£75 psf; voids low", "N"),
    ("2026-08-25", "9 Castle Lane", "Belfast BT1", "Belfast city centre retail", R, 2100, 79800, 10, 5, 9, 15000, "Completed", 110, "C", None, "Prime pedestrian link", "N"),
    ("2026-09-30", "44 Bow Street", "Lisburn BT28", "Lisburn", R, 1600, 30400, 10, 5, 6, 0, "Completed", 44, "C", None, "Lisburn prime pitch", "N"),
    ("2026-04-09", "21 Hill Street", "Newry BT34", "Newry", R, 1500, 27000, 10, 5, 6, 0, "Completed", 40, "C", None, "Newry core pitch", "N"),
    ("2026-11-03", "58 Hill Street", "Newry BT34", "Newry", R, 1750, 33250, 10, 0, 0, 0, "Quoting", 44, "D", None, "Quoting only", "N"),
    ("2026-06-19", "12 Ferryquay Street", "Derry~Londonderry BT48", "Derry~Londonderry", R, 1400, 23800, 5, 3, 3, 0, "Completed", 38, "C", None, "Walled city; good footfall", "N"),
    ("2025-12-04", "3 Shipquay Street", "Derry~Londonderry BT48", "Derry~Londonderry", R, 1200, 19200, 5, 0, 6, 0, "Completed", 35, "D", None, "Secondary; steep street", "N"),
    # ---- additional industrial
    ("2026-11-12", "Unit 7, Mallusk Park, Mallusk Road", "Newtownabbey BT36", "Mallusk", I, 26000, 175500, 10, 5, 3, 0, "Completed", None, "B", 8.5, "Detached; 4 dock doors; yard c. 40%", "Y"),
    ("2026-01-22", "Unit 15, Michelin Road", "Newtownabbey BT36", "Mallusk", I, 14000, 91000, 10, 5, 3, 0, "Completed", None, "C", 7, "Mid-terrace; 7 m eaves; shared yard", "N"),
    ("2026-10-27", "Unit 2, Ballyhenry Road", "Newtownabbey BT36", "Mallusk", I, 30000, 199500, 15, 10, 6, 0, "Heads agreed", None, "A", 10, "New build; 10 m eaves; under offer", "N"),
    ("2026-09-15", "Market commentary — Mallusk industrial", "Newtownabbey", "Mallusk", I, None, None, None, None, None, None, "Market commentary", None, None, None, "Agency research: modern Mallusk warehousing £6.50–£7.25 psf; supply tight", "N"),
    ("2026-05-07", "Unit 4, Carnbane Business Park", "Newry BT35", "Newry", I, 16000, 88000, 10, 5, 3, 0, "Completed", None, "C", 7, "7 m eaves; yard; border logistics", "N"),
]

rows = []
for n, d in enumerate(DEALS, 1):
    (dt, addr, town, sub, use, size, rent, term, brk, rf, cap, status, za, epc, eaves, comment, conf) = d
    commentary = status == "Market commentary"
    rows.append({
        "Deal Ref": f"DL-{n:03d}", "Completion / Quote Date": pd.Timestamp(dt), "Property Address": addr, "Town": town,
        "Sub-market": sub, "Use": use, "Occupier": "" if commentary or status == "Quoting" else f"Synthetic Occupier {n:02d} Ltd",
        "Size (sq ft NIA/GIA)": size, "Rent (£ per annum)": rent, "Lease Length (yrs)": term, "Tenant Break (yr)": brk or None,
        "Rent Free (mths)": rf, "Landlord Contribution (£)": cap, "Deal Status": status, "Zone A (£/sq ft)": za,
        "EPC": epc, "Eaves (m)": eaves, "Agent": "Agency team (synthetic)", "Comments": comment, "Confidential?": conf,
    })
df = pd.DataFrame(rows, columns=COLS)

if __name__ == "__main__":
    df.to_csv(CSV, index=False, date_format="%Y-%m-%d")
    with pd.ExcelWriter(XLSX, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Deal log", index=False)
        pd.DataFrame({"SYNTHETIC DEMO DATA": [
            "Every deal, occupier and figure in this workbook is FICTIONAL and was generated for demonstration only.",
            "Street names are real places, but no row describes a real transaction, tenant or confidential lease term.",
            "Do not rely on these figures for any valuation. Columns are named differently from the app's fields on purpose,",
            "to demonstrate the flexible column-mapping step on import.",
        ]}).to_excel(xw, sheet_name="README", index=False)
    wb = load_workbook(XLSX)
    ws = wb["Deal log"]
    ws.freeze_panes = "A2"
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="181719")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    widths = dict(A=9, B=14, C=44, D=18, E=22, F=11, G=26, H=12, I=13, J=10, K=10, L=10, M=14, N=16, O=11, P=6, Q=9, R=22, S=50, T=12)
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=2):
        row[0].number_format = "dd/mm/yyyy"
    rm = wb["README"]
    rm.column_dimensions["A"].width = 120
    rm["A1"].font = Font(bold=True, color="E2001A", size=14)
    wb.active = 0
    wb.save(XLSX)
    print(f"Wrote {len(df)} SYNTHETIC deals to {XLSX} and {CSV}")
