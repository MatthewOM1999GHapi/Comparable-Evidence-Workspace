"""Evidence handling: grid schema, converters (AI / scout / pipe text / sample packs), append,
deal-log import with flexible column mapping, anonymisation and job save/load.
No Streamlit here so everything is unit-testable.
"""
from __future__ import annotations

import io
import json
import re
from datetime import date, datetime
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field

from .calcs import ADJ_KEYS, fnum, to_date

ASSET_CLASSES = ["Retail", "Office", "Residential & Development Land", "Specialist & Industrial"]
ORIGINS = {"manual": "Manual", "scout": "Scout", "import": "Import", "ai": "AI paste", "sample": "Sample pack", "job": "Saved job"}

# ---------------------------------------------------------------- grid schema
COMP_FIELDS = [  # key, label
    ("ref", "Ref"), ("origin", "Origin"), ("description", "Address / description"), ("tenant", "Tenant"),
    ("area_sqft", "Area (sq ft)"), ("headline_rent_pa", "Headline rent £ pa"), ("term_years", "Term (yrs)"),
    ("break_years", "First break (yr)"), ("rent_free_months", "Rent-free (months)"),
    ("capital_contribution", "Capital contribution £"), ("basis", "Basis"), ("similarity", "Similarity"),
    ("date", "Date"), ("zone_a_psf", "Zone A £/sq ft"), ("source", "Source"), ("confidential", "Confidential"),
    ("notes", "Notes / spec"),
]
COMP_KEYS = [k for k, _ in COMP_FIELDS]
NUM_KEYS = ["area_sqft", "headline_rent_pa", "term_years", "break_years", "rent_free_months", "capital_contribution", "zone_a_psf"]
TEXT_KEYS = ["ref", "origin", "description", "tenant", "basis", "similarity", "source", "notes"]

SUBJECT_FIELDS = [("ref", "Ref"), ("description", "Address / description"), ("area_sqft", "Area (sq ft)"),
                  ("itza_sqft", "ITZA (sq ft, retail)"), ("epc", "EPC"), ("eaves_m", "Eaves (m)"), ("notes", "Notes / spec")]
SUBJECT_KEYS = [k for k, _ in SUBJECT_FIELDS]


def blank_comp(**kw) -> dict:
    c = dict(ref="", origin="manual", description="", tenant="", area_sqft=0.0, headline_rent_pa=0.0, term_years=0.0,
             break_years=0.0, rent_free_months=0.0, capital_contribution=0.0, basis="Completed letting",
             similarity="Direct", date=None, zone_a_psf=0.0, source="", confidential=False, notes="")
    c.update({k: v for k, v in kw.items() if k in c or k == "ai_hint"})
    return c


def blank_subject(**kw) -> dict:
    s = dict(ref="S1", description="", area_sqft=0.0, itza_sqft=0.0, epc="", eaves_m=0.0, notes="")
    s.update({k: v for k, v in kw.items() if k in s})
    return s


def comps_df(rows) -> pd.DataFrame:
    """Typed DataFrame for st.data_editor (dates as datetime64 so DateColumn works)."""
    df = pd.DataFrame([{k: r.get(k) for k in COMP_KEYS} for r in rows], columns=COMP_KEYS)
    for k in NUM_KEYS:
        df[k] = pd.to_numeric(df[k], errors="coerce").fillna(0.0).astype(float)
    for k in TEXT_KEYS:
        df[k] = df[k].fillna("").astype(str)
    df["confidential"] = df["confidential"].map(to_bool).astype(bool)
    df["date"] = pd.to_datetime(df["date"].map(to_date), errors="coerce")
    return df.reset_index(drop=True)


def subject_df(s: dict) -> pd.DataFrame:
    df = pd.DataFrame([{k: s.get(k) for k in SUBJECT_KEYS}], columns=SUBJECT_KEYS)
    df["epc"] = df["epc"].map(lambda v: v if v else None)
    for k in ("area_sqft", "itza_sqft", "eaves_m"):
        df[k] = pd.to_numeric(df[k], errors="coerce").fillna(0.0).astype(float)
    for k in ("ref", "description", "notes"):
        df[k] = df[k].fillna("").astype(str)
    return df


def records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> list of plain dicts (python types, dates as date, blank rows dropped)."""
    out = []
    if df is None or df.empty:
        return out
    for r in df.to_dict("records"):
        r = {k: (None if (isinstance(v, float) and v != v) or v is pd.NaT else v) for k, v in r.items()}
        if "date" in r:
            r["date"] = to_date(r["date"])
        for k in NUM_KEYS + ["itza_sqft", "eaves_m"]:
            if k in r:
                r[k] = fnum(r[k])
        for k in TEXT_KEYS + ["epc"]:
            if k in r and r[k] is None:
                r[k] = ""
        if "confidential" in r:
            r["confidential"] = to_bool(r["confidential"])
        if not any(str(r.get(k) or "").strip() for k in ("description", "notes")) and not fnum(r.get("headline_rent_pa")) \
                and not fnum(r.get("area_sqft")):
            continue  # blank row added in the editor
        out.append(r)
    return out


def subject_raw(df: pd.DataFrame) -> dict:
    """The subject exactly as entered (for saving and re-editing)."""
    if df is None or df.empty:
        return blank_subject()
    r = df.iloc[0].to_dict()
    s = blank_subject(**{k: ("" if v is None or (isinstance(v, float) and v != v) else v) for k, v in r.items()})
    for k in ("area_sqft", "itza_sqft", "eaves_m"):
        s[k] = fnum(s[k])
    for k in ("ref", "description", "epc", "notes"):
        s[k] = str(s[k] or "")
    return s


def subject_record(df: pd.DataFrame) -> dict:
    """The subject for analysis: EPC / eaves folded into the notes so the heuristics can read them."""
    s = subject_raw(df)
    # EPC / eaves feed the adjustment heuristics through the notes text
    extra = []
    if s["epc"] and not re.search(r"epc", s["notes"], re.I):
        extra.append(f"EPC {s['epc']}")
    if s["eaves_m"] and "eaves" not in s["notes"].lower():
        extra.append(f"{s['eaves_m']:g} m eaves")
    s["notes"] = "; ".join([x for x in [s["notes"]] + extra if x])
    return s


def subject_is_blank(s: dict) -> bool:
    return not str(s.get("description") or "").strip() and not fnum(s.get("area_sqft"))


# ---------------------------------------------------------------- normalisers
def to_bool(x) -> bool:
    if isinstance(x, bool):
        return x
    if x is None or (isinstance(x, float) and x != x):
        return False
    return str(x).strip().lower() in ("y", "yes", "true", "1", "x", "✓", "confidential")


def normalise_basis(text) -> str:
    b = str(text or "").strip().lower()
    if not b or b == "nan":
        return "Completed letting"
    if re.search(r"comment|background|research|market view", b):
        return "Market commentary"
    if re.search(r"ask|quot|to let|available|marketing|guide", b):
        return "Asking / quoting"
    if re.search(r"agreed|offer|hots|heads|sstc|pending|in legals", b):
        return "Agreed terms / under offer"
    if re.search(r"complet|let\b|signed|exchanged|done|achieved|letting|settled", b):
        return "Completed letting"
    return "Completed letting"


def normalise_similarity(text) -> str:
    return "Direct" if re.search(r"direct", str(text or ""), re.I) else "Adjacent / indirect"


def _num(s) -> float:
    if isinstance(s, (int, float)):
        return fnum(s)
    s = re.sub(r"[£,\s]|sq\s*ft|months?|years?|yrs?|psf", "", str(s or ""), flags=re.I)
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else 0.0


# ---------------------------------------------------------------- append / renumber
def next_refs(existing_refs, n, prefix="C"):
    used = {str(r).strip().upper() for r in existing_refs}
    nums = [int(m.group(1)) for r in used for m in [re.match(rf"{prefix}(\d+)$", r)] if m]
    i, out = (max(nums) if nums else 0), []
    while len(out) < n:
        i += 1
        if f"{prefix}{i}" not in used:
            out.append(f"{prefix}{i}")
    return out


def append_comps(existing: list[dict], new: list[dict], mode: str = "add") -> list[dict]:
    """Add new comps after the existing ones (default) or replace them. New refs never clash."""
    base = [] if mode == "replace" else [dict(r) for r in existing]
    refs = next_refs([r.get("ref") for r in base], len(new))
    added = []
    for r, ref in zip(new, refs):
        r = dict(r)
        r["ref"] = ref
        added.append(r)
    out = base + added
    # also fix any duplicate refs already present (e.g. hand-typed)
    seen = set()
    for r in out:
        if not r.get("ref") or r["ref"] in seen:
            r["ref"] = next_refs([x.get("ref") for x in out], 1)[0]
        seen.add(r["ref"])
    return out


# ---------------------------------------------------------------- AI extraction models
Basis = Literal["Completed letting", "Agreed terms / under offer", "Asking / quoting", "Market commentary"]
Similarity = Literal["Direct", "Adjacent / indirect"]


class Comp(BaseModel):
    ref: str
    description: str = Field(description="Location, type and specification")
    area_sqft: float = Field(description="Area in sq ft; 0 if not stated")
    headline_rent_pa: float = Field(description="Headline rent £ per annum; 0 if not stated")
    term_years: float = Field(description="Full lease term in years; 0 if not stated")
    break_years: float = Field(description="Year of the first tenant break option; 0 if none stated")
    rent_free_months: float
    capital_contribution: float = Field(description="Landlord capital contribution in £")
    basis: Basis
    similarity: Similarity
    date: str = Field(description="Transaction / quoting date, e.g. 'Sep 2026'")
    zone_a_psf: float = Field(description="Zone A £/sq ft if stated (retail), else 0")
    source: str = Field(description="Agent, website or 'internal deal log' if stated, else ''")
    notes: str
    adjustment_hint: Literal["+", "-", "="] = Field(description="Location/specification adjustment of THIS comp to reflect the SUBJECT: + adjust up, - adjust down")
    adjustment_reason: str


class CompExtraction(BaseModel):
    subject: Comp
    comps: list[Comp]
    market_flags: list[str]
    verification_questions: list[str]


def rows_from_extraction(ext: CompExtraction):
    s = ext.subject
    subject = blank_subject(ref="S1", description=s.description, area_sqft=s.area_sqft, notes=s.notes)
    comps = []
    for c in ext.comps:
        notes = c.notes + (f" · AI: {c.adjustment_reason}" if c.adjustment_reason else "")
        comps.append(blank_comp(origin="ai", description=c.description, area_sqft=c.area_sqft,
                                headline_rent_pa=c.headline_rent_pa, term_years=c.term_years, break_years=c.break_years,
                                rent_free_months=c.rent_free_months, capital_contribution=c.capital_contribution,
                                basis=c.basis, similarity=c.similarity, date=to_date(c.date), zone_a_psf=c.zone_a_psf,
                                source=c.source or "AI extraction", notes=notes, ai_hint=c.adjustment_hint))
    return subject, comps, ext.market_flags, ext.verification_questions


COMP_SYSTEM = """
You are a Northern Ireland commercial property comparable-evidence analyst supporting a RICS Registered Valuer.
Extract the subject asset and every comparable from the evidence text into the schema.
RULES:
1. NEVER invent figures. If a value is not stated use 0 (numbers) or "" (text).
2. headline_rent_pa is total £ per annum (convert £ per sq ft x area only if both are stated). term_years is the full lease term; break_years is the year of the first tenant break (0 if none).
3. basis: 'Completed letting' only for completed transactions; asking/quoting rents are 'Asking / quoting'; agreed but unsigned are 'Agreed terms / under offer'; agent commentary is 'Market commentary'.
4. similarity: 'Direct' if same sub-market and use/specification; otherwise 'Adjacent / indirect'.
5. adjustment_hint: judge only location/specification differences of each comp relative to the SUBJECT ('+' adjust comp rent up, '-' down, '=' none) and explain briefly in adjustment_reason. Do not adjust for size, date or incentives (computed separately).
6. market_flags: 3-6 short risk flags specific to the asset class (e.g. Retail: ITZA/Zone A vs overall rate, turnover rents, LPS NAV rates and service charge affordability; Office: Grade A vs suburban vs flex, car parking separation, EPC/capex obsolescence; Residential & Development: gross-to-net yield leakage, residual/GDV, planning, NI Water constraints; Specialist & Industrial: eaves height, yard ratio, loading doors, FMOP profits method).
7. verification_questions: 3-5 specific checks for the Registered Valuer. Use Northern Ireland context (LPS, Business Tenancies (NI) Order 1996, NI Planning), not England-only rules.
8. source: the agent, website or 'internal deal log' if stated.
9. Redacted placeholders such as [ENTITY_1] are intentional.
"""

CLASS_CHECKS = {
    "Retail": [
        "Confirm ITZA / Zone A measurement basis for the subject and every comp so Zone A £/sq ft is like-for-like.",
        "Identify turnover-linked rents: adopt base rent only unless turnover is evidenced and the top-up is reliable.",
        "Obtain current NAV and rate poundage from Land & Property Services (LPS) / the council and test occupancy cost and service charge affordability.",
        "Confirm permitted use against the Planning (Use Classes) Order (Northern Ireland) 2015 and any user restrictions in the lease.",
    ],
    "Office": [
        "Separate car parking from office rent (£ per space) so office-only £/sq ft is comparable.",
        "Check EPC ratings and energy-efficiency requirements in Northern Ireland (these differ from England's MEES regime) and price refurbishment capex for E–G rated space.",
        "For flex / serviced comps confirm strip-out, reinstatement and dilapidations liabilities.",
        "Verify incentives (rent-free, capital contributions, breaks) directly with the agents or tenants.",
    ],
    "Residential & Development Land": [
        "Investment units: reconcile gross to net yield (voids, management, repairs, insurance, service charge leakage).",
        "Development land: prepare a residual appraisal (GDV, build cost, fees, finance, profit on GDV, abnormals) with sensitivities.",
        "Check planning status and conditions via the Planning Portal NI / council, plus developer contributions.",
        "Confirm NI Water capacity (e.g. Wastewater Impact Assessment), drainage/flood constraints and abnormal ground costs.",
    ],
    "Specialist & Industrial": [
        "Compare eaves height, yard depth/ratio, loading doors, floor loading and power supply with each comp.",
        "Leisure/specialist: obtain 3 years' accounts to establish Fair Maintainable Operating Profit (FMOP) before applying the profits method.",
        "Test trading potential against alternative use value and confirm licensing and planning use class.",
        "Check contamination, specialist plant and any special purchaser assumptions.",
    ],
}

# ---------------------------------------------------------------- pipe-text parser (offline fallback for AI paste)
COMP_FORMAT_HELP = (
    "**Offline format (one line each, `|` separated):**  \n"
    "`ROLE | Ref | Description | Sq ft | Headline rent pa | Term yrs | Rent-free months | Capital contribution | Basis | Similarity | Date | Zone A £psf | Notes`  \n"
    "ROLE = SUBJECT or COMP. With a Gemini key, free-text evidence (emails, agent schedules) is also accepted."
)


def parse_comp_table(text: str, origin: str = "ai"):
    subject, comps, errs = None, [], []
    for n, line in enumerate(text.splitlines(), 1):
        if "|" not in line or line.strip().startswith("#"):
            continue
        p = [x.strip() for x in line.split("|")]
        role = p[0].upper()
        if role not in ("SUBJECT", "COMP"):
            continue
        if len(p) < 11:
            errs.append(f"Line {n}: expected at least 11 columns, found {len(p)}.")
            continue
        p += [""] * (13 - len(p))
        if role == "SUBJECT":
            subject = blank_subject(ref=p[1] or "S1", description=p[2], area_sqft=_num(p[3]), notes=p[12])
            continue
        comps.append(blank_comp(origin=origin, ref=p[1], description=p[2], area_sqft=_num(p[3]), headline_rent_pa=_num(p[4]),
                                term_years=_num(p[5]), rent_free_months=_num(p[6]), capital_contribution=_num(p[7]),
                                basis=normalise_basis(p[8]), similarity=normalise_similarity(p[9]), date=to_date(p[10]),
                                zone_a_psf=_num(p[11]), notes=p[12]))
    return subject, comps, errs


# ---------------------------------------------------------------- one-click demo scenarios (SYNTHETIC)
DEMO_DATE = date(2026, 12, 1)
SAMPLE_LOG = "belfast_deal_log_SYNTHETIC.xlsx"
DEMO_SCENARIOS = {
    "Grade A office — Linen Quarter, Belfast BT2": dict(
        asset_class="Office", use="Office", direct="Belfast CBD", submarkets=["Belfast CBD", "Belfast suburban"],
        subject=dict(description="Grade A office suite, Linen Quarter, Belfast BT2", area_sqft=5000, epc="B",
                     notes="Grade A; open plan; 4 car spaces by separate licence"),
        scout=dict(cls="Office", loc="Belfast BT1", size="3,000 - 8,000 sq ft", deal="To Let (Quoting Rents)")),
    "Shop unit — Lisburn Road, Belfast BT9 (Zone A)": dict(
        asset_class="Retail", use="Retail", direct="Lisburn Road",
        submarkets=["Lisburn Road", "Belfast city centre retail", "Lisburn"],
        subject=dict(description="Ground floor shop, Lisburn Road, Belfast BT9", area_sqft=1500, epc="C",
                     notes="20 ft frontage; 75 ft depth; A1 retail", itza=(75, 20)),
        scout=dict(cls="Retail", loc="Lisburn Road, Belfast BT9", size="1,200 - 1,800 sq ft", deal="To Let (Quoting Rents)")),
    "Warehouse — Mallusk, Newtownabbey BT36": dict(
        asset_class="Specialist & Industrial", use="Industrial", direct="Mallusk", submarkets=["Mallusk", "Antrim", "Carrickfergus"],
        subject=dict(description="Detached warehouse, Mallusk, Newtownabbey BT36", area_sqft=25000, epc="B", eaves_m=8,
                     notes="6 dock-level doors; yard c. 40% of site"),
        scout=dict(cls="Industrial / Warehouse", loc="Mallusk", size="15,000 - 35,000 sq ft", deal="To Let (Quoting Rents)")),
}


def load_scenario(name: str, samples_dir: str):
    """Subject + matching deal-log evidence + location-matched synthetic quoting rents, as at DEMO_DATE."""
    from .calcs import itza
    sc = DEMO_SCENARIOS[name]
    path = f"{samples_dir}/{SAMPLE_LOG}"
    with open(path, "rb") as fh:
        df = read_upload(SAMPLE_LOG, fh.read())
    mapping = auto_map(df.columns)
    df = df[df[mapping["use"]].astype(str) == sc["use"]]
    df = df[df[mapping["submarket"]].astype(str).isin(sc["submarkets"])]
    deals, _ = apply_mapping(df, mapping, direct_submarket=sc["direct"])
    quotes = rows_from_scout(scout_fallback(sc["scout"], n=3), DEMO_DATE)
    subj = dict(sc["subject"])
    depth_front = subj.pop("itza", None)
    subject = blank_subject(**subj)
    if depth_front:
        subject["itza_sqft"] = round(itza(*depth_front)[0])
    return subject, append_comps([], deals + quotes, "add"), sc["asset_class"], DEMO_DATE


# ---------------------------------------------------------------- blank deal-log template
TEMPLATE_HEADERS = ["Address", "Town", "Sub-market", "Use", "Tenant", "Area (sq ft)", "Headline rent (£ pa)", "Term (years)",
                    "First break (year)", "Rent free (months)", "Capital contribution (£)", "Deal status", "Date",
                    "Zone A (£/sq ft)", "EPC", "Eaves (m)", "Source", "Confidential", "Notes"]


def template_xlsx() -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Deal log"
    ws.append(TEMPLATE_HEADERS)
    ws.append(["EXAMPLE — 12 Example Street (delete this row)", "Belfast BT1", "Belfast CBD", "Office", "Example Occupier Ltd",
               4000, 96000, 10, 5, 6, 0, "Completed", date(2026, 9, 1), None, "B", None, "Internal deal log", "N",
               "Grade A; 2 car spaces"])
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="181719")
    ws["M2"].number_format = "dd/mm/yyyy"
    for col, w in zip("ABCDEFGHIJKLMNOPQRS", [40, 14, 18, 12, 22, 12, 16, 11, 14, 14, 18, 16, 12, 14, 6, 9, 18, 12, 40]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    notes = wb.create_sheet("README")
    for line in ["One row per deal. Required: Address, Area (sq ft), Headline rent (£ pa).",
                 "Deal status: Completed / Signed, Heads agreed / Under offer, Quoting / Asking, or Market commentary.",
                 "Dates as real Excel dates (or 2026-09-01 / Sep 2026). Confidential: Y or N.",
                 "Sub-market lets the app tag deals in the subject's sub-market as Direct and the rest as Adjacent.",
                 "Other header names also work — the app matches common synonyms and lets you map columns by hand."]:
        notes.append([line])
    notes.column_dimensions["A"].width = 110
    import io as _io
    buf = _io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- Category B scout
SCOUT_CLASSES = ["Retail", "Office", "Industrial / Warehouse", "Residential / Land", "Specialist / Leisure"]
DEAL_TYPES = ["To Let (Quoting Rents)", "Investment / For Sale"]
SCOUT_TO_CLASS = {
    "Retail": "Retail", "Office": "Office", "Industrial / Warehouse": "Specialist & Industrial",
    "Residential / Land": "Residential & Development Land", "Specialist / Leisure": "Specialist & Industrial",
}
SCOUT_BANNER = (
    "**RICS governance:** public listings are **Category B (quoting / asking) evidence**. They are not achieved rents. "
    "Verify against completed deals (Category A) and confidential incentives (rent-free, capital contributions, breaks) before relying on them."
)
SCOUT_SYSTEM = """
You are a Northern Ireland commercial property market researcher supporting a RICS Registered Valuer.
Use Google Search to find CURRENT public listings in Northern Ireland that match the request. Preferred sources include
PropertyPal Commercial, LoopNet UK, McConnell, CBRE NI, Savills NI, Osborne King, Lisney and BRG Gibson Auctions.
RULES:
1. Return 3 to 5 comparables that you actually found. NEVER invent listings, figures or sources. Write n/a for any value the listing does not state.
2. Output ONLY a Markdown table with exactly these 8 columns, in this order, then nothing else except up to two short lines starting with "Note:":
| Property | Location | Floor area (sq ft) | Quoting rent pa (£) | Asking price (£) | £/sq ft | Spec notes | Source |
3. Use plain numbers in the numeric columns (e.g. 49500, not "£49.5k"). If only £/sq ft is quoted, multiply by the area for rent pa when the area is stated.
4. For investment / for-sale searches, put the asking price in 'Asking price' and any stated passing rent in 'Quoting rent pa'.
5. Source = the agent or site name (e.g. "PropertyPal", "McConnell"). These are quoting / asking figures only; do not describe them as achieved rents.
6. Use Northern Ireland terminology (LPS, NAV, Business Tenancies (NI) Order 1996) where relevant.
"""

# Synthetic, clearly-labelled offline sample listings (NOT real): (property, location, sq ft, rent pa, price, spec, Zone A £psf)
SCOUT_FALLBACK = {
    "Retail": [
        ("Ground floor shop, fitted", "Lisburn Road, Belfast BT9", 1550, 49600, 640000, "Good pitch; A1/A3 consent; fitted", 72),
        ("Mid-terrace shop", "Lisburn Road, Belfast BT9", 1300, 39000, 520000, "Secondary end of Lisburn Road", 62),
        ("Prime unit", "Donegall Place, Belfast BT1", 3500, 175000, 2400000, "Prime city centre pitch", 160),
        ("Shop with upper floors", "Bow Street, Lisburn BT28", 1900, 36100, 450000, "Lisburn prime pitch; storage above", 46),
        ("Retail unit", "Main Street, Bangor BT20", 1400, 21000, 280000, "Town centre; secondary", 34),
        ("Shop unit", "Hill Street, Newry BT34", 1600, 28800, 360000, "Newry core pitch", 42),
        ("Corner shop", "Ferryquay Street, Derry~Londonderry BT48", 1500, 25500, 330000, "Walled city; good footfall", 40),
        ("Retail park unit", "Sprucefield, Lisburn BT27", 10000, 125000, 1650000, "Overall basis; service charge £2.10 psf", 0),
    ],
    "Office": [
        ("Grade A open-plan suite", "Linen Quarter, Belfast BT2", 4200, 107100, 1450000, "Grade A; EPC B; 2 car spaces", 0),
        ("Refurbished upper floor", "Donegall Square, Belfast BT1", 6000, 144000, 1900000, "Grade A refurbishment; EPC A", 0),
        ("Second floor suite", "Great Victoria Street, Belfast BT2", 3000, 51000, 680000, "Grade B; EPC C; no parking", 0),
        ("Waterfront floor", "Lanyon Place, Belfast BT1", 9000, 234000, 3100000, "Grade A; EPC A; quoting", 0),
        ("Business park office", "Weavers Court, Belfast BT12", 3200, 46400, 600000, "Suburban business park; EPC C; parking", 0),
        ("Office building", "Dundonald, Belfast BT16", 3800, 47500, 640000, "Suburban; EPC D; free parking", 0),
        ("Town centre offices", "Bachelors Walk, Lisburn BT28", 2500, 33750, 450000, "EPC C; 10 car spaces", 0),
        ("Upper floor offices", "Hill Street, Newry BT34", 2200, 26400, 330000, "EPC D; lift", 0),
    ],
    "Industrial / Warehouse": [
        ("Detached warehouse", "Mallusk, Newtownabbey BT36", 24000, 162000, 2300000, "8 m eaves; 4 dock doors; secure yard", 0),
        ("Modern distribution unit", "Global Point, Newtownabbey BT36", 45000, 315000, 4400000, "10 m eaves; 8 dock doors; EPC A", 0),
        ("Mid-terrace industrial unit", "Mallusk, Newtownabbey BT36", 12000, 81000, 1100000, "7 m eaves; roller doors; shared yard", 0),
        ("Industrial unit", "Duncrue, Belfast BT3", 15000, 108750, 1500000, "6 m eaves; tight yard; port-adjacent", 0),
        ("Warehouse", "Kilbegs, Antrim BT41", 18000, 112500, 1500000, "8 m eaves; good yard", 0),
        ("Trade counter unit", "Boucher Road, Belfast BT12", 5000, 42500, 600000, "5.5 m eaves; showroom frontage", 0),
        ("Industrial unit", "Carnbane, Newry BT35", 16000, 88000, 1150000, "7 m eaves; yard", 0),
        ("Warehouse", "Trooperslane, Carrickfergus BT38", 10000, 60000, 800000, "6.5 m eaves; limited yard", 0),
    ],
    "Residential / Land": [
        ("Block of 6 apartments (investment)", "Malone Road, Belfast BT9", 5400, 72000, 1050000, "Fully let; gross yield c. 6.9%", 0),
        ("HMO investment", "Stranmillis, Belfast BT9", 3200, 48000, 690000, "Student let; 8 rooms; HMO licensing to confirm", 0),
        ("Residential development site", "Lisburn BT27", 0, 0, 1800000, "2.1 acres; outline planning for 28 units", 0),
        ("Edge-of-settlement land", "Newtownabbey BT36", 0, 0, 950000, "4 acres; zoned housing; abnormal ground costs likely", 0),
        ("Townhouse terrace (4 units)", "Bangor BT20", 4000, 43200, 640000, "Fully let; older stock", 0),
        ("Apartment block (12 units)", "Derry~Londonderry BT48", 9000, 99000, 1450000, "Fully let; service charge leakage to check", 0),
    ],
    "Specialist / Leisure": [
        ("Gym / leisure unit", "Boucher Road, Belfast BT12", 12000, 96000, 1300000, "Former fitness operator; FMOP needed", 0),
        ("Day nursery premises", "Lisburn BT28", 4500, 54000, 720000, "Purpose-built; trading-based value", 0),
        ("Hotel (30 bedrooms)", "Antrim BT41", 0, 0, 2400000, "Trading hotel; accounts needed; profits method", 0),
        ("Car wash / forecourt site", "Newtownards BT23", 0, 0, 850000, "Trading site; FMOP; licence to confirm", 0),
        ("Restaurant unit", "Cathedral Quarter, Belfast BT1", 3000, 60000, 800000, "Fitted; extraction installed", 0),
    ],
}


def _band_mid(size: str) -> float:
    nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", size or "")]
    return sum(nums[:2]) / len(nums[:2]) if nums else 0.0


def scout_fallback(p: dict, n: int = 5):
    """Synthetic listings, ranked by match to the location typed, then closeness to the size band."""
    import math
    loc = str(p.get("loc") or "").lower()
    tokens = {t for t in re.findall(r"[a-z~]+|bt\d{1,2}", loc) if len(t) >= 3 or t.startswith("bt")}
    tokens -= {"the", "and", "road", "street", "city", "centre", "northern", "ireland"}
    mid = _band_mid(p.get("size"))
    scored = []
    for i, (prop, l, area, rent, price, spec, za) in enumerate(SCOUT_FALLBACK[p["cls"]]):
        words = set(re.findall(r"[a-z~]+|bt\d{1,2}", l.lower()))
        score = sum(2 if t.startswith("bt") else 1 for t in tokens if t in words or (not t.startswith("bt") and t in l.lower()))
        size_gap = abs(math.log(area / mid)) if area and mid else 1.0
        scored.append((-score, size_gap, i))
    rows = []
    for _, _, i in sorted(scored)[:n]:
        prop, l, area, rent, price, spec, za = SCOUT_FALLBACK[p["cls"]][i]
        sale = p["deal"] == DEAL_TYPES[1]
        rows.append(dict(property=prop, location=l, area=float(area), rent=float(rent),
                         price=float(price) if sale else 0.0, psf=(rent / area if area and rent else 0.0),
                         spec=spec + (f"; Zone A £{za}/sq ft quoting" if za else ""), zone_a=float(za),
                         source="Offline sample (SYNTHETIC — not a live listing)"))
    return rows


def parse_scout_table(text: str):
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 8 or cells[0].lower().startswith("property") or set(cells[0]) <= set("-: "):
            continue
        area, rent, price = _num(cells[2]), _num(cells[3]), _num(cells[4])
        psf = _num(cells[5]) or (rent / area if area and rent else 0.0)
        if not rent and psf and area:
            rent = psf * area
        rows.append(dict(property=cells[0], location=cells[1], area=area, rent=rent, price=price, psf=psf,
                         spec=cells[6], source=cells[7]))
    return rows


def rows_from_scout(rows, today: date | None = None):
    today = today or date.today()
    out = []
    for r in rows:
        notes = [r["spec"]]
        if r["price"]:
            notes.append(f"Asking price £{r['price']:,.0f}" + (f" (£{r['price'] / r['area']:,.0f}/sq ft)" if r["area"] else ""))
        out.append(blank_comp(origin="scout", description=f"{r['property']}, {r['location']}", area_sqft=r["area"],
                              headline_rent_pa=r["rent"], zone_a_psf=r.get("zone_a", 0.0), basis="Asking / quoting",
                              similarity="Direct",
                              date=today.replace(day=1), source=r["source"], notes=" · ".join(x for x in notes if x)))
    return out


def subject_from_scout(p: dict) -> dict:
    nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", p.get("size") or "")]
    area = sum(nums[:2]) / len(nums[:2]) if nums else 0.0
    return blank_subject(description=f"{p['cls']} subject, {p['loc']}", area_sqft=area,
                         notes="From scout search — edit size, spec, EPC / eaves")


# ---------------------------------------------------------------- deal-log import
IMPORT_TARGETS = {  # key: (label, synonyms on normalised headers, required?)
    "description": ("Address / property", ["address", "property", "property address", "premises", "location", "description", "subject property", "street"], True),
    "town": ("Town / city", ["town", "city", "locality", "postcode", "post town"], False),
    "submarket": ("Sub-market", ["sub market", "submarket", "market", "district", "scheme", "estate"], False),
    "use": ("Use / type", ["use", "use class", "type", "property type", "sector", "asset class"], False),
    "tenant": ("Tenant / occupier", ["tenant", "occupier", "lessee", "client", "occupier name"], False),
    "area_sqft": ("Area (sq ft)", ["area", "size", "sq ft", "sqft", "nia", "gia", "floor area", "size sq ft", "area sq ft", "nia gia sq ft"], True),
    "headline_rent_pa": ("Headline rent £ pa", ["rent", "headline rent", "rent pa", "annual rent", "rent per annum", "passing rent", "rent £ pa", "agreed rent", "quoting rent"], True),
    "term_years": ("Term (years)", ["term", "lease term", "term years", "lease length", "length", "lease length yrs", "years"], False),
    "break_years": ("First break (year)", ["break", "break option", "tenant break", "first break", "break year", "break yr"], False),
    "rent_free_months": ("Rent-free (months)", ["rent free", "rent free months", "rf", "rent free period", "free months", "incentive months"], False),
    "capital_contribution": ("Capital contribution £", ["capital contribution", "contribution", "landlord contribution", "fit out contribution", "cap con", "capital"], False),
    "basis": ("Deal status / basis", ["status", "deal status", "basis", "deal type", "stage", "evidence type"], False),
    "similarity": ("Similarity", ["similarity", "comparability", "direct indirect", "relevance"], False),
    "date": ("Date", ["date", "completion date", "deal date", "lease start", "date of letting", "quote date", "completion quote date", "transaction date"], False),
    "zone_a_psf": ("Zone A £/sq ft", ["zone a", "zone a psf", "za", "itza rate", "zone a rate", "zone a £ sq ft"], False),
    "epc": ("EPC", ["epc", "epc rating", "energy rating"], False),
    "eaves": ("Eaves (m)", ["eaves", "eaves height", "eaves m", "clear height"], False),
    "source": ("Source / agent", ["source", "agent", "agency", "instructing agent", "surveyor", "letting agent"], False),
    "confidential": ("Confidential?", ["confidential", "private", "conf", "restricted"], False),
    "notes": ("Notes", ["notes", "comments", "comment", "remarks", "spec", "specification", "details"], False),
}


def norm_header(h) -> str:
    h = str(h or "").lower().replace("£", " ").replace("/", " ").replace("_", " ")
    h = re.sub(r"\(.*?\)", lambda m: " " + m.group(0)[1:-1] + " ", h)
    h = re.sub(r"[^a-z0-9 ]+", " ", h)
    return re.sub(r"\s+", " ", h).strip()


def auto_map(columns) -> dict:
    """Best-effort header matching: exact synonym, then synonym contained in header. Each column used once."""
    cols = list(columns)
    normed = {c: norm_header(c) for c in cols}
    mapping, used = {}, set()
    for exact in (True, False):
        for key, (_, syns, _) in IMPORT_TARGETS.items():
            if mapping.get(key):
                continue
            best, best_len = None, 0
            for c in cols:
                if c in used:
                    continue
                n = normed[c]
                for s in syns:
                    hit = (n == s) if exact else (re.search(rf"\b{re.escape(s)}\b", n) is not None)
                    if hit and len(s) > best_len:
                        best, best_len = c, len(s)
            if best is not None:
                mapping[key] = best
                used.add(best)
    return {k: mapping.get(k) for k in IMPORT_TARGETS}


def read_upload(name: str, data: bytes) -> pd.DataFrame:
    if name.lower().endswith(".csv"):
        df = pd.read_csv(io.BytesIO(data))
    else:
        xl = pd.ExcelFile(io.BytesIO(data))
        # use the first sheet that looks like data (most columns), skipping README-style sheets
        sheets = [s for s in xl.sheet_names if not re.search(r"read ?me|notes|about", s, re.I)] or xl.sheet_names
        df = max((xl.parse(s) for s in sheets), key=lambda d: d.shape[1])
    df = df.dropna(how="all")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def apply_mapping(df: pd.DataFrame, mapping: dict, today: date | None = None, direct_submarket: str | None = None):
    """Convert an uploaded deal log into comp rows. Returns (rows, warnings).

    ``direct_submarket``: when the log has a sub-market column, deals in this sub-market are tagged 'Direct'
    and all others 'Adjacent / indirect'.
    """
    warns = []
    missing = [IMPORT_TARGETS[k][0] for k, (_, _, req) in IMPORT_TARGETS.items() if req and not mapping.get(k)]
    if missing:
        return [], [f"Map these required columns first: {', '.join(missing)}."]
    get = lambda r, k: r.get(mapping[k]) if mapping.get(k) else None
    rows = []
    for r in df.to_dict("records"):
        addr = str(get(r, "description") or "").strip()
        if not addr or addr.lower() == "nan":
            continue
        town = str(get(r, "town") or "").strip()
        use = str(get(r, "use") or "").strip()
        desc = addr + (f", {town}" if town and town.lower() != "nan" and town.lower() not in addr.lower() else "")
        if use and use.lower() != "nan":
            desc = f"{use} — {desc}"
        notes = [str(get(r, "notes") or "").strip()]
        sub = str(get(r, "submarket") or "").strip()
        if sub and sub.lower() != "nan":
            notes.append(f"Sub-market: {sub}")
        epc = str(get(r, "epc") or "").strip()
        if epc and epc.lower() != "nan":
            notes.append(f"EPC {epc}")
        eav = _num(get(r, "eaves"))
        if eav:
            notes.append(f"{eav:g} m eaves")
        rows.append(blank_comp(
            origin="import", description=desc, tenant=str(get(r, "tenant") or "").replace("nan", "").strip(),
            area_sqft=_num(get(r, "area_sqft")), headline_rent_pa=_num(get(r, "headline_rent_pa")),
            term_years=_num(get(r, "term_years")), break_years=_num(get(r, "break_years")),
            rent_free_months=_num(get(r, "rent_free_months")), capital_contribution=_num(get(r, "capital_contribution")),
            basis=normalise_basis(get(r, "basis")),
            similarity=(normalise_similarity(get(r, "similarity")) if mapping.get("similarity")
                        else ("Direct" if sub.lower() == str(direct_submarket).lower() else "Adjacent / indirect")
                        if direct_submarket and mapping.get("submarket") else "Direct"),
            date=to_date(get(r, "date")), zone_a_psf=_num(get(r, "zone_a_psf")),
            source=str(get(r, "source") or "").replace("nan", "").strip() or "Internal deal log",
            confidential=to_bool(get(r, "confidential")),
            notes="; ".join(x for x in notes if x and x.lower() != "nan")))
    if not mapping.get("similarity") and not (direct_submarket and mapping.get("submarket")):
        warns.append("No similarity column mapped — every imported deal is set to 'Direct'. Review against the subject.")
    if not mapping.get("date"):
        warns.append("No date column mapped — deals cannot be time-adjusted or aged; add dates in the grid.")
    if not rows:
        warns.append("No rows with an address were found.")
    return rows, warns


# ---------------------------------------------------------------- anonymisation for exports
def anonymise_text(desc: str) -> str:
    s = str(desc or "")
    s = re.sub(r"\b(?:unit|suite|block|plot|apartment|apt)\s*[\w\-/]+\s*,?\s*", "", s, flags=re.I)
    s = re.sub(r"\b(?:part\s+)?(?:ground|basement|lower ground|upper ground|upper|lower|first|second|third|fourth|fifth|\d+(?:st|nd|rd|th))\s+floors?\b\s*,?\s*(?:(?:and|&)\s*)?", "", s, flags=re.I)
    s = re.sub(r"(?<![A-Z])\b\d+[A-Za-z]?(?:\s*[-–]\s*\d+[A-Za-z]?)?\b\s*,?\s*(?=[A-Z])", "", s)
    s = re.sub(r"\b(BT\d{1,2})\s*\d[A-Z]{2}\b", r"\1", s)  # keep postcode district only
    s = re.sub(r"\s{2,}", " ", s).strip(" ,—-")
    return s or "Location withheld"


def anonymise_comp(c: dict) -> dict:
    c = dict(c)
    c["description"] = anonymise_text(c.get("description"))
    c["tenant"] = ""
    c["notes"] = "Confidential — details withheld"
    c["source"] = "Confidential deal"
    return c


# ---------------------------------------------------------------- job save / load
JOB_APP = "comparable-evidence-workspace"
JOB_VERSION = 1


def _jsonable(v):
    if isinstance(v, (date, datetime)):
        return v.isoformat()[:10]
    if isinstance(v, float) and v != v:
        return None
    return v


def job_to_json(subject: dict, comps: list[dict], adjustments: dict, asset_class: str,
                adopted_override, settings: dict) -> str:
    payload = dict(app=JOB_APP, version=JOB_VERSION, saved=datetime.now().isoformat(timespec="seconds"),
                   asset_class=asset_class, subject={k: _jsonable(subject.get(k)) for k in SUBJECT_KEYS},
                   comps=[{k: _jsonable(c.get(k)) for k in COMP_KEYS} for c in comps],
                   adjustments={ref: {k: _jsonable(v) for k, v in a.items()} for ref, a in (adjustments or {}).items()},
                   adopted_override=adopted_override, settings=settings or {})
    return json.dumps(payload, indent=2)


def job_from_json(text) -> dict:
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("app") != JOB_APP:
        raise ValueError("This file is not a saved Comparable Evidence job.")
    if int(data.get("version", 0)) > JOB_VERSION:
        raise ValueError("This job was saved by a newer version of the app.")
    if data.get("asset_class") not in ASSET_CLASSES:
        raise ValueError("Unknown asset class in job file.")
    subject = blank_subject(**(data.get("subject") or {}))
    comps = [blank_comp(**{k: v for k, v in (c or {}).items()}) for c in data.get("comps") or []]
    for c in comps:
        c["date"] = to_date(c["date"])
        c["confidential"] = to_bool(c["confidential"])
        for k in NUM_KEYS:
            c[k] = fnum(c[k])
    adjustments = {}
    for ref, a in (data.get("adjustments") or {}).items():
        adjustments[ref] = {k: (fnum(a.get(k)) if k in ADJ_KEYS + ["weight"] else a.get(k)) for k in a}
    return dict(asset_class=data["asset_class"], subject=subject, comps=comps, adjustments=adjustments,
                adopted_override=data.get("adopted_override"), settings=data.get("settings") or {})
