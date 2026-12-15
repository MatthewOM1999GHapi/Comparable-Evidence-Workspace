"""Deterministic valuation arithmetic for comparable evidence (no Streamlit, no AI).

Every comparable is a plain dict using the grid field names in ``valuer.evidence``.
"""
from __future__ import annotations

import re
import statistics
from datetime import date, datetime

BASES = ["Completed letting", "Agreed terms / under offer", "Asking / quoting", "Market commentary"]
SIMILARITY = ["Direct", "Adjacent / indirect"]
ADJ_KEYS = ["adj_location", "adj_spec", "adj_size", "adj_time", "adj_other"]
ADJ_LABELS = {"adj_location": "Location", "adj_spec": "Spec / EPC", "adj_size": "Size / quantum",
              "adj_time": "Date / time", "adj_other": "Other"}
DEFAULT_WEIGHTS = {"A": 3.0, "B": 1.0, "C": 0.0}


def fnum(x) -> float:
    """Robust float: None/NaN/blank -> 0."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if v != v else v  # NaN check


# ---------------------------------------------------------------- net effective rent
def term_certain(term, break_years=0) -> float:
    """Years of certain income: to the first break if there is one, otherwise the full term."""
    t, b = fnum(term), fnum(break_years)
    if b > 0 and t > 0:
        return min(t, b)
    return b if b > 0 else t


def net_effective(rent, term, break_years=0, rf_months=0, cap=0, discount_rate=0.0) -> float:
    """Net effective rent pa — the ONE NER function used everywhere.

    Incentives (rent-free, landlord capital contribution) are spread over the term certain to
    the first break. With ``discount_rate`` > 0 (% pa) the rent stream is discounted monthly in
    advance and annuitised back over the term certain; at 0% this equals the straight-line figure.
    """
    rent, rf_months, cap = fnum(rent), fnum(rf_months), fnum(cap)
    T = term_certain(term, break_years)
    if rent <= 0:
        return 0.0
    if T <= 0:
        return rent
    rf = min(rf_months / 12, T)
    rate = fnum(discount_rate)
    if rate <= 0:
        return (rent * (T - rf) - cap) / T
    n = max(int(round(T * 12)), 1)
    r = (1 + rate / 100) ** (1 / 12) - 1
    v = 1 / (1 + r)
    annuity = sum(v ** m for m in range(n))
    pv = rent / 12 * sum(v ** m for m in range(int(round(rf * 12)), n)) - cap
    return pv / annuity * 12


# ---------------------------------------------------------------- dates
def to_date(x):
    """Accept date/datetime/pandas Timestamp/text ('Sep 2026', 'Q3 2026', '2026-09-01', '01/09/2026')."""
    if x is None:
        return None
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    if hasattr(x, "to_pydatetime"):
        try:
            return x.to_pydatetime().date()
        except (ValueError, TypeError):
            return None
    s = str(x).strip()
    if not s or s.lower() in ("nan", "nat", "none", "n/a"):
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d %B %Y", "%d %b %Y", "%b %Y", "%B %Y", "%b-%y", "%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    m = re.match(r"Q([1-4])\s*(\d{4})", s, re.I)
    if m:
        return date(int(m.group(2)), int(m.group(1)) * 3, 1)
    return None


def months_ago(d, today: date | None = None):
    d = to_date(d)
    if d is None:
        return None
    today = today or date.today()
    return (today.year - d.year) * 12 + today.month - d.month


# ---------------------------------------------------------------- RICS hierarchy
def rics_category(c: dict, today: date | None = None):
    """Deterministic RICS comparable hierarchy tagging (A best, C background)."""
    basis = c.get("basis") or ""
    if basis == "Market commentary" or fnum(c.get("area_sqft")) <= 0 or fnum(c.get("headline_rent_pa")) <= 0:
        return "C", "Background market data (no transaction detail)"
    if basis == "Asking / quoting":
        return "B", "Asking/quoting evidence — not an achieved rent"
    if basis == "Agreed terms / under offer":
        return "B", "Agreed terms not yet completed"
    age = months_ago(c.get("date"), today)
    if age is not None and age > 12:
        return "B", f"Historic deal ({age} months old) — needs time adjustment"
    if c.get("similarity") != "Direct":
        return "B", "Completed but adjacent/indirect — needs adjustment"
    return "A", "Direct completed transaction"


def epc_band(text: str):
    m = re.search(r"epc\s*(?:rating\s*)?[:\-]?\s*([a-g])\b", str(text or ""), re.I)
    return m.group(1).upper() if m else None


def eaves_m(text: str):
    m = re.search(r"(\d+(?:\.\d+)?)\s*m\s*eaves|eaves[^0-9]{0,12}(\d+(?:\.\d+)?)\s*m", str(text or ""), re.I)
    return float(m.group(1) or m.group(2)) if m else None


def _text(c: dict) -> str:
    return " ".join(str(c.get(k) or "") for k in ("description", "notes", "epc", "spec")).lower()


# ---------------------------------------------------------------- quantified adjustment suggestions
def _round(x, step=0.5):
    return round(round(x / step) * step, 2)


def suggest_adjustments(subject: dict, c: dict, growth_pa: float = 2.0, today: date | None = None) -> dict:
    """Pre-filled % adjustments of the comparable TO the subject (+ = comp rent moves up).

    Suggestions only: a Registered Valuer must review every figure.
    """
    out = {k: 0.0 for k in ADJ_KEYS}
    why = []
    cat, _ = rics_category(c, today)
    if cat == "C":
        out["reasons"] = "Background data — not adjusted"
        return out
    s, t = _text(subject), _text(c)

    # location
    weak = ("suburban", "business park", "secondary", "outer", "edge")
    loc = 0.0
    if any(w in t for w in weak) and not any(w in s for w in weak):
        loc += 5; why.append("weaker location/pitch than subject (+5%)")
    if "prime" in t and "prime" not in s:
        loc -= 5; why.append("prime pitch superior to subject (−5%)")
    hint = c.get("ai_hint") or ""
    if loc == 0 and hint in ("+", "-"):
        loc = 5.0 if hint == "+" else -5.0
        why.append(f"AI location/spec hint ({'+' if hint == '+' else '−'}5%)")
    out["adj_location"] = loc

    # specification / EPC / eaves
    spec = 0.0
    if "grade a" in s and "grade a" not in t:
        spec += 5; why.append("lower specification than Grade A subject (+5%)")
    elif "grade a" in t and "grade a" not in s:
        spec -= 5; why.append("higher specification than subject (−5%)")
    es, et = epc_band(s), epc_band(t)
    if es and et and es != et:
        d = max(min((ord(et) - ord(es)) * 2.5, 10), -10)
        spec += d; why.append(f"EPC {et} vs subject {es} ({d:+g}%)")
    vs, vt = eaves_m(s), eaves_m(t)
    if vs and vt and vs != vt:
        d = max(min((vs - vt) * 2.5, 10), -10)
        spec += d; why.append(f"eaves {vt:g} m vs subject {vs:g} m ({d:+g}%)")
    out["adj_spec"] = _round(spec)

    # size / quantum
    sa, ca = fnum(subject.get("area_sqft")), fnum(c.get("area_sqft"))
    if sa > 0 and ca > 0:
        ratio = ca / sa
        if ratio > 1.5:
            out["adj_size"] = 5.0; why.append("comp materially larger — quantum allowance (+5%)")
        elif ratio < 0.67:
            out["adj_size"] = -5.0; why.append("comp materially smaller — small-unit premium (−5%)")

    # date / time
    age = months_ago(c.get("date"), today)
    if c.get("basis") in ("Completed letting", "Agreed terms / under offer") and age is not None and age > 6 and growth_pa:
        out["adj_time"] = _round(growth_pa * age / 12)
        why.append(f"{age} months old at {growth_pa:g}% pa rental growth ({out['adj_time']:+g}%)")

    # other
    if c.get("basis") == "Asking / quoting":
        out["adj_other"] = -7.5; why.append("asking rent — discount to likely achieved (−7.5%)")
    out["reasons"] = "; ".join(why) or "No adjustment indicated — confirm on inspection"
    return out


def default_weight(cat: str) -> float:
    return DEFAULT_WEIGHTS.get(cat, 0.0)


# ---------------------------------------------------------------- analysis
def use_zone_a(asset_class: str, comps) -> bool:
    return asset_class == "Retail" and any(fnum(c.get("zone_a_psf")) > 0 for c in comps)


def analyse(comps, subject, asset_class, adjustments=None, discount_rate=0.0, today=None):
    """Per-comp figures. ``adjustments`` maps ref -> {adj_*, weight, include}."""
    adjustments = adjustments or {}
    za = use_zone_a(asset_class, comps)
    rows = []
    for c in comps:
        rent, area = fnum(c.get("headline_rent_pa")), fnum(c.get("area_sqft"))
        ner = net_effective(rent, c.get("term_years"), c.get("break_years"), c.get("rent_free_months"),
                            c.get("capital_contribution"), discount_rate)
        has = area > 0 and rent > 0
        cat, cat_why = rics_category(c, today)
        zone_a = fnum(c.get("zone_a_psf"))
        za_ner = zone_a * ner / rent if zone_a > 0 and rent > 0 else None
        base = za_ner if za else (ner / area if has else None)
        a = adjustments.get(c.get("ref"), {})
        adj = {k: fnum(a.get(k)) for k in ADJ_KEYS}
        total = sum(adj.values())
        weight = fnum(a["weight"]) if "weight" in a and a["weight"] is not None else default_weight(cat)
        include = bool(a.get("include", cat != "C"))
        rows.append(dict(
            comp=c, ref=c.get("ref"), cat=cat, cat_why=cat_why, ner_pa=ner,
            headline_psf=rent / area if has else None, ner_psf=ner / area if has else None,
            zone_a_psf=zone_a or None, zone_a_ner=za_ner, base=base, adj=adj, total_adj=total,
            adjusted=base * (1 + total / 100) if base else None, weight=weight, include=include,
            reasons=a.get("reasons", ""), alerts=comp_alerts(c, asset_class, ner)))
    return rows, za


def adopted_rent(rows):
    used = [r for r in rows if r["include"] and r["weight"] > 0 and r["adjusted"]]
    if not used:
        return None
    w = sum(r["weight"] for r in used)
    vals = [r["adjusted"] for r in used]
    return dict(value=sum(r["adjusted"] * r["weight"] for r in used) / w, n=len(used), weight_total=w,
                min=min(vals), max=max(vals), median=statistics.median(vals), refs=[r["ref"] for r in used],
                n_a=sum(1 for r in used if r["cat"] == "A"))


def rationale(adopted: dict, rows, subject: dict, metric: str, final_value: float, overridden: bool, as_at=None) -> str:
    if not adopted:
        return "No weighted evidence is available: include at least one comparable with a weight above zero."
    used = [r for r in rows if r["ref"] in adopted["refs"]]
    top = sorted(used, key=lambda r: -r["weight"])[:3]
    unit = "Zone A" if metric == "zone_a" else "overall"
    cats = f"{adopted['n_a']} Category A and {adopted['n'] - adopted['n_a']} Category B comparables"
    when = f"As at {as_at:%d %B %Y}, t" if as_at else "T"
    txt = (f"{when}he adjusted evidence ranges from £{adopted['min']:.2f} to £{adopted['max']:.2f} per sq ft {unit} "
           f"(median £{adopted['median']:.2f}) across {cats}. Weighting completed, direct lettings most heavily "
           f"({', '.join(r['ref'] for r in top)} carry the greatest weight) gives £{adopted['value']:.2f} per sq ft. ")
    if overridden:
        txt += f"The valuer has adopted £{final_value:.2f} per sq ft having regard to factors not captured in the grid. "
    else:
        txt += f"£{final_value:.2f} per sq ft is adopted. "
    if adopted["n_a"] == 0:
        txt += "There is no Category A evidence, so the figure rests on adjusted asking/indirect evidence and carries lower confidence. "
    txt += "Category C background data informs the market view but is excluded from the calculation."
    return txt


# ---------------------------------------------------------------- retail ITZA
def itza(depth_ft, frontage_ft, zone_depth=20.0):
    """In Terms of Zone A area by halving back: Zone A at 1, B at 1/2, C at 1/4, remainder at 1/8."""
    depth, width, zd = fnum(depth_ft), fnum(frontage_ft), fnum(zone_depth) or 20.0
    zones, remaining, total = [], depth, 0.0
    for name, factor in (("Zone A", 1), ("Zone B", .5), ("Zone C", .25)):
        d = min(zd, max(remaining, 0))
        zones.append((name, d * width, factor))
        total += d * width * factor
        remaining -= d
    if remaining > 0:
        zones.append(("Remainder", remaining * width, .125))
        total += remaining * width * .125
    return total, zones


# ---------------------------------------------------------------- alerts
def comp_alerts(c: dict, cls: str, ner: float):
    t = _text(c)
    rent = fnum(c.get("headline_rent_pa"))
    a = []
    if rent > 0 and ner < rent * 0.95:
        a.append(f"Headline overstates net effective rent by {(1 - ner / rent) * 100:.0f}% — adopt net effective.")
    if c.get("basis") == "Asking / quoting":
        a.append("Asking evidence only — do not treat as achieved rent.")
    if fnum(c.get("break_years")) > 0 and fnum(c.get("break_years")) < fnum(c.get("term_years")):
        a.append(f"Break at year {fnum(c.get('break_years')):g} — incentives spread to the break, not expiry.")
    if cls == "Retail":
        if "turnover" in t:
            a.append("Turnover rent element — adopt base rent only unless turnover is evidenced.")
        if "service charge" in t and not re.search(r"service charge\s*(nil|£?0\b)", t):
            a.append("Service charge noted — test affordability against NAV rates and occupancy cost.")
        if fnum(c.get("zone_a_psf")) == 0 and fnum(c.get("area_sqft")) > 0:
            a.append("Overall £/sq ft only (no Zone A) — not directly comparable with ITZA/Zone A evidence.")
    if cls == "Office":
        e = epc_band(t)
        if e and e >= "E":
            a.append(f"EPC {e} — energy-efficiency / refurbishment capex obsolescence risk.")
        if re.search(r"car space|parking|spaces", t) and "included" in t:
            a.append("Parking included in rent — separate office-only £/sq ft.")
        if re.search(r"flex|serviced|strip-out", t):
            a.append("Flex/serviced — strip-out and reinstatement liabilities.")
    if cls == "Specialist & Industrial":
        ev = eaves_m(t)
        if ev and ev < 8:
            a.append(f"Eaves {ev:g} m below modern logistics norm — spec discount likely.")
        if "yard" in t and re.search(r"tight|limited", t):
            a.append("Constrained yard — adjust for HGV circulation.")
    return a
