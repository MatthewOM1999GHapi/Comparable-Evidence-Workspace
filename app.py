import html as _html
import json
import os
import re
from datetime import date, datetime

import pandas as pd
import streamlit as st

from valuer import calcs, evidence as ev, exports as ex
from valuer.ai import AIError, with_model_fallback
from valuer.calcs import fnum

st.set_page_config(page_title="Comparable Evidence Workspace", page_icon="🏢", layout="wide")

# =========================================================
# DESIGN SYSTEM — every colour is a token on :root, so the brand palette
# (navy shell + one accent) can be swapped in one place.
# =========================================================
PALETTE = dict(
    navy="#181719", navy2="#2B2829", accent="#E2001A", accent2="#C72723",
    bg="#FFFAFA", card="#FFFFFF", ink="#181719", muted="#6F6A6B", line="#EEE5E3",
    high="#B42318", med="#EE9B27", low="#22A06B", catc="#8A94A6", up="#2F6FDB", down="#8B5CF6",
)
P = PALETTE

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Montserrat:wght@600;700;800&display=swap');
:root{
  --navy:%(navy)s; --navy2:%(navy2)s; --accent:%(accent)s; --accent2:%(accent2)s;
  --bg:%(bg)s; --card:%(card)s; --ink:%(ink)s; --muted:%(muted)s; --line:%(line)s;
  --high:%(high)s; --med:%(med)s; --low:%(low)s; --catc:%(catc)s; --up:%(up)s; --down:%(down)s;
  --radius:16px; --shadow:0 1px 2px rgba(16,34,64,.04),0 6px 24px rgba(16,34,64,.06);
}
html,body,[class*="css"],.stApp,.stMarkdown,button,input,textarea,select{font-family:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif}
.stApp{background:var(--bg)}
.block-container{padding-top:3.2rem;padding-bottom:3rem;max-width:1440px}
h1,h2,h3,h4,h5,.hero h1,.sec .tt,.kpi .v,.sb-name{font-family:'Montserrat','Inter',sans-serif!important}
h1,h2,h3,h4,h5{color:var(--ink);letter-spacing:-.01em}

/* ---------- sidebar (navy shell) ---------- */
section[data-testid="stSidebar"]{background:linear-gradient(180deg,var(--navy) 0%%,var(--navy2) 100%%)}
section[data-testid="stSidebar"] *{color:#E8EEF7}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:rgba(232,238,247,.62)!important}
section[data-testid="stSidebar"] input{background:rgba(255,255,255,.08)!important;color:#fff!important;border-radius:10px}
section[data-testid="stSidebar"] [data-testid="stTextInputRootElement"],section[data-testid="stSidebar"] [data-baseweb="input"]{background:rgba(255,255,255,.08)!important;border:1px solid rgba(255,255,255,.14)!important;border-radius:10px}
section[data-testid="stSidebar"] [data-testid="stNumberInputContainer"],section[data-testid="stSidebar"] [data-testid="stNumberInputContainer"] div,section[data-testid="stSidebar"] [data-testid="stNumberInputContainer"] button{background:rgba(255,255,255,.08)!important;border-color:rgba(255,255,255,.14)!important;color:#fff!important}
.muted{color:var(--muted)}
section[data-testid="stSidebar"] [data-testid="stDateInputField"],section[data-testid="stSidebar"] [data-testid="stDateInput"] [data-baseweb="input"],section[data-testid="stSidebar"] [data-testid="stDateInput"] [data-baseweb="input"] div{background:rgba(255,255,255,.08)!important;border-color:rgba(255,255,255,.14)!important}
section[data-testid="stSidebar"] [data-testid="stDateInput"] input,section[data-testid="stSidebar"] [data-testid="stDateInput"] [role="spinbutton"],section[data-testid="stSidebar"] [data-testid="stDateInputField"] *{color:#fff!important;-webkit-text-fill-color:#fff!important}
section[data-testid="stSidebar"] [data-testid="stAlert"]{background:rgba(255,255,255,.06)!important;border:1px solid rgba(255,255,255,.1);border-radius:12px}
section[data-testid="stSidebar"] .stButton>button{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18)}
section[data-testid="stSidebar"] .stButton>button:hover{background:rgba(224,79,58,.25);border-color:var(--high)}
.sb-brand{display:flex;align-items:center;gap:.65rem;padding:.2rem 0 1rem;border-bottom:1px solid rgba(255,255,255,.1);margin-bottom:1rem}
.sb-logo{width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,var(--accent),var(--accent2));display:grid;place-items:center;font-size:1.15rem}
.sb-name{font-weight:800;font-size:1.02rem;line-height:1.1}
.sb-sub{font-size:.72rem;opacity:.6}
.sb-h{font-size:.68rem;text-transform:uppercase;letter-spacing:.12em;opacity:.55;font-weight:700;margin:.9rem 0 .4rem}
.sb-list{list-style:none;padding:0;margin:0}
.sb-list li{font-size:.8rem;padding:.32rem 0;display:flex;gap:.5rem;opacity:.88}
.sb-list li:before{content:"";width:6px;height:6px;border-radius:50%%;background:var(--accent2);margin-top:.45rem;flex:none}

/* ---------- hero ---------- */
.hero{position:relative;overflow:hidden;border-radius:22px;padding:1.6rem 1.8rem;margin-bottom:1.1rem;color:#fff;
  background:radial-gradient(90%% 130%% at 100%% 0%%,rgba(226,0,26,.38) 0%%,rgba(226,0,26,0) 55%%),linear-gradient(120deg,var(--navy) 0%%,var(--navy2) 100%%)}
.hero:after{content:"";position:absolute;right:-60px;bottom:-80px;width:280px;height:280px;border-radius:50%%;border:40px solid rgba(255,255,255,.05)}
.hero h1{color:#fff;font-size:1.75rem;font-weight:800;margin:0 0 .6rem;padding:0 0 .45rem;text-transform:uppercase;letter-spacing:.01em;border-bottom:2px solid var(--accent);display:inline-block}
.hero p{margin:0;opacity:.78;font-size:.92rem;max-width:760px}
.hero .chips{margin-top:1rem;display:flex;flex-wrap:wrap;gap:.45rem}
.glass{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
  border-radius:999px;padding:.3rem .8rem;font-size:.75rem;font-weight:600;color:#fff;display:inline-flex;align-items:center;gap:.4rem}
.dot{width:7px;height:7px;border-radius:50%%;display:inline-block}

/* ---------- tabs as segmented pills ---------- */
.stTabs [role="tablist"]{gap:.35rem;background:var(--card);padding:.35rem;border-radius:14px;box-shadow:var(--shadow);width:fit-content;max-width:100%%;border:none!important}
.stTabs [data-testid="stTab"]{border-bottom:none!important;box-shadow:none!important}
.stTabs [data-testid="stTab"],.stTabs [data-baseweb="tab"]{height:auto;padding:.55rem 1.15rem;border-radius:10px;font-weight:700;color:var(--muted);border:none!important;background:transparent}
.stTabs [data-testid="stTab"] p{font-weight:700;font-size:.92rem}
.stTabs [data-testid="stTab"][aria-selected="true"],.stTabs [aria-selected="true"]{background:var(--navy)!important;color:#fff!important;box-shadow:inset 0 -3px 0 var(--accent)!important}
.stTabs [aria-selected="true"] p{color:#fff!important}
.stTabs [role="tablist"]>*:not([data-testid="stTab"]):not([role="tab"]){display:none!important}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none}
.stTabs [role="tabpanel"]{padding-top:1.1rem}

/* ---------- cards / containers ---------- */
[data-testid="stLayoutWrapper"]>[data-testid="stVerticalBlock"],div[data-testid="stVerticalBlockBorderWrapper"]{
  background:var(--card);border-radius:var(--radius)!important;border-color:var(--line)!important;box-shadow:var(--shadow)}
header[data-testid="stHeader"]{background:transparent}
[data-testid="stAppDeployButton"]{display:none}
[data-testid="stExpander"] details{background:var(--card);border:1px solid var(--line)!important;border-radius:14px!important;box-shadow:var(--shadow)}
[data-testid="stExpander"] summary{font-weight:700}
.sec{display:flex;align-items:center;gap:.7rem;margin:.2rem 0 .9rem;padding-bottom:.55rem;border-bottom:2px solid var(--accent2)}
.sec .n{width:30px;height:30px;border-radius:9px;background:rgba(226,0,26,.08);color:var(--accent);display:grid;place-items:center;font-weight:800;font-size:.85rem;flex:none}
.sec .tt{font-weight:800;font-size:1.02rem;color:var(--ink);line-height:1.15;text-transform:uppercase;letter-spacing:.02em}
.sec .ss{font-size:.78rem;color:var(--muted)}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:1rem 1.1rem;box-shadow:var(--shadow);height:100%%;margin-bottom:.6rem}
.kpi .t{font-size:.7rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-weight:700;display:flex;align-items:center;gap:.4rem}
.kpi .v{font-size:1.5rem;font-weight:800;line-height:1.25;color:var(--ink);margin-top:.25rem}
.kpi .s{font-size:.76rem;color:var(--muted);margin-top:.1rem}
.kpi.accent{border-top:3px solid var(--accent)}
.kpi .ic{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;background:rgba(226,0,26,.07);font-size:.85rem}
.panel{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:1rem 1.15rem;box-shadow:var(--shadow);margin-bottom:.8rem;color:var(--ink)}
.panel .ph{margin:0 0 .45rem;font-weight:800;font-size:.78rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.panel p{margin:0;font-size:.88rem;line-height:1.5}
.note{border-radius:14px;padding:.8rem 1rem;font-size:.84rem;line-height:1.5;margin:.6rem 0;border:1px solid}
.note.warn{background:#FFF7EA;border-color:#F6D7A4;color:#7A4B07}
.note.info{background:#F7F3F2;border-color:#E6DCD9;color:#3B3638}
.note.danger{background:#FDEEEB;border-color:#F4C2B9;color:#8A2414}
.empty{text-align:center;padding:2.6rem 1.4rem;border:2px dashed var(--line);border-radius:var(--radius);color:var(--muted);background:rgba(255,255,255,.55)}
.empty .big{font-size:2rem}
.empty b{color:var(--ink)}

/* ---------- pills ---------- */
.pill{display:inline-flex;align-items:center;gap:.3rem;padding:.16rem .6rem;border-radius:999px;font-size:.7rem;font-weight:700;border:1px solid transparent;white-space:nowrap}
.risk-high,.cat-c{background:rgba(224,79,58,.1);color:var(--high);border-color:rgba(224,79,58,.28)}
.risk-medium,.cat-b{background:rgba(238,155,39,.12);color:#C2770C;border-color:rgba(238,155,39,.32)}
.risk-low,.cat-a,.good{background:rgba(34,160,107,.1);color:var(--low);border-color:rgba(34,160,107,.28)}
.cat-c{background:rgba(138,148,166,.14);color:#5B6578;border-color:rgba(138,148,166,.35)}
.adj-up{background:rgba(47,111,219,.1);color:var(--up);border-color:rgba(47,111,219,.28)}
.adj-down{background:rgba(139,92,246,.1);color:var(--down);border-color:rgba(139,92,246,.28)}
.adj-eq{background:rgba(138,148,166,.12);color:#5B6578;border-color:rgba(138,148,166,.3)}
.chip{display:inline-flex;align-items:center;gap:.35rem;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:.22rem .7rem;font-size:.75rem;font-weight:600;color:var(--ink);margin:0 .3rem .35rem 0;text-decoration:none!important}
.chip.solid{background:rgba(226,0,26,.06);border-color:rgba(226,0,26,.28);color:var(--accent2)}
a.chip:hover{border-color:var(--accent);color:var(--accent)}

.legend{display:flex;flex-direction:column;gap:.35rem;font-size:.82rem;color:var(--ink);margin-top:.4rem}
.mini{font-weight:800;font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.legend div{display:flex;align-items:center;gap:.5rem}
.legend b{margin-left:auto}

/* ---------- tables ---------- */
.wrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow)}
table.mx{border-collapse:separate;border-spacing:0;width:100%%;font-size:.83rem;color:var(--ink)}
table.mx th{text-align:left;font-size:.68rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);font-weight:800;background:#F7F9FC;border-bottom:1px solid var(--line);padding:.7rem .75rem;white-space:nowrap}
table.mx th,table.mx td{border-left:none!important;border-right:none!important;border-top:none!important}
table.mx{margin:0!important}
.pc{display:flex;align-items:flex-start;gap:.55rem}.pc b{padding-top:.4rem}
table.mx td{border-bottom:1px solid var(--line);padding:.65rem .75rem;vertical-align:top}
table.mx tr:last-child td{border-bottom:none}
table.mx tbody tr:hover td{background:#F9FBFD}
table.mx tr.subj td{background:rgba(226,0,26,.04);font-weight:600}
table.mx small{color:var(--muted)}
.ref{display:inline-grid;place-items:center;min-width:32px;height:32px;padding:0 .35rem;border-radius:10px;background:var(--navy);color:#fff;font-weight:800;font-size:.75rem}
.ref.s{background:var(--accent)}
.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.checks{list-style:none;padding:0;margin:0}
.checks li{display:flex;gap:.6rem;padding:.55rem 0;border-bottom:1px solid var(--line);font-size:.85rem;line-height:1.45;color:var(--ink)}
.checks li:last-child{border-bottom:none}
.checks li:before{content:"✓";flex:none;width:20px;height:20px;border-radius:6px;border:1.5px solid var(--accent);color:var(--accent);font-size:.7rem;font-weight:800;display:grid;place-items:center;margin-top:.1rem}
.checks.flags li:before{content:"!";border-color:var(--med);color:var(--med)}

/* ---------- controls ---------- */
.stButton>button,.stDownloadButton>button{border-radius:12px;font-weight:700;padding:.55rem 1rem}
.stButton>button[kind="primary"],button[data-testid="stBaseButton-primary"]{background:var(--ink);color:#fff;border:none;box-shadow:0 6px 16px rgba(24,23,25,.18)}
.stButton>button[kind="primary"]:hover,button[data-testid="stBaseButton-primary"]:hover{background:var(--accent);color:#fff}
[data-baseweb="select"]>div,[data-baseweb="input"],.stTextArea textarea,.stNumberInput input{border-radius:10px!important}
.stTextArea textarea{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.8rem}
@media (max-width:640px){.hero{padding:1.2rem}.hero h1{font-size:1.35rem}.kpi .v{font-size:1.25rem}}
</style>
""" % PALETTE
st.markdown(CSS, unsafe_allow_html=True)

RICS_REMINDER = (
    "**RICS Registered Valuer Verification Required:** this is an automated preliminary triage. All evidence, "
    "measurements, figures and legal interpretations must be verified against source documents and reviewed by a "
    "RICS Registered Valuer before use in any valuation or appraisal, in line with the RICS Red Book (Global Standards)."
)


def esc(x) -> str:
    return _html.escape(str(x))


def md_bold(s: str) -> str:
    """Escape text, then render **bold** markdown as <b>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(s))


def card(title, value, sub="", icon="", accent=False):
    ic = f'<span class="ic">{icon}</span>' if icon else ""
    return (f'<div class="kpi{" accent" if accent else ""}"><div class="t">{ic}{esc(title)}</div>'
            f'<div class="v">{esc(value)}</div><div class="s">{esc(sub)}</div></div>')


def section(title, sub="", n=""):
    badge = f'<div class="n">{esc(n)}</div>' if n else ""
    st.markdown(f'<div class="sec">{badge}<div><div class="tt">{esc(title)}</div><div class="ss">{esc(sub)}</div></div></div>',
                unsafe_allow_html=True)


def note(text, kind="info"):
    st.markdown(f'<div class="note {kind}">{md_bold(text)}</div>', unsafe_allow_html=True)


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def donut(values, labels, colors, centre, sub="Total", height=190):
    import plotly.graph_objects as go
    vals = values if sum(values) else [1]
    cols = colors if sum(values) else [P["line"]]
    fig = go.Figure(go.Pie(values=vals, labels=labels if sum(values) else [""], hole=.74, sort=False, direction="clockwise",
                           marker=dict(colors=cols, line=dict(color="#fff", width=3)), textinfo="none",
                           hoverinfo="label+value" if sum(values) else "skip"))
    fig.update_layout(showlegend=False, margin=dict(l=0, r=0, t=0, b=0), height=height,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Inter, sans-serif", color=P["ink"]),
                      annotations=[dict(text=f"<b style='font-size:30px'>{centre}</b><br><span style='font-size:12px;color:{P['muted']}'>{sub}</span>",
                                        showarrow=False, x=.5, y=.5)])
    return fig


def legend(items):
    return '<div class="legend">' + "".join(
        f'<div><span class="dot" style="background:{c}"></span>{esc(l)}<b>{v}</b></div>' for l, v, c in items) + "</div>"


def plot(fig):
    st.plotly_chart(fig, config={"displayModeBar": False}, width="stretch")


def gbp(x, dp=0):
    return f"£{x:,.{dp}f}"


# =========================================================
# GEMINI HELPER (model fallback chain with error classification)
# =========================================================
def _models():
    chain = []
    pref = os.environ.get("GEMINI_MODEL", "").strip()
    if pref:
        chain.append(pref)
    chain += ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash"]
    return list(dict.fromkeys(chain))


def call_gemini(schema, system: str, prompt: str, api_key: str):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    def one(model):
        r = client.models.generate_content(
            model=model, contents=prompt,
            config=types.GenerateContentConfig(system_instruction=system, response_mime_type="application/json",
                                               response_schema=schema, temperature=0.1))
        if isinstance(getattr(r, "parsed", None), schema):
            return r.parsed
        raw = re.sub(r"^```(?:json)?|```$", "", (r.text or "").strip(), flags=re.M).strip()
        return schema(**json.loads(raw))

    return with_model_fallback(one, _models())


# =========================================================
# LOCAL PII / ENTITY REDACTOR
# =========================================================
def redact_sensitive_entities(text: str):
    redacted, log = text, []
    pc = r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b"
    if re.search(pc, redacted):
        redacted = re.sub(pc, "[POSTCODE_REDACTED]", redacted)
        log.append("postcodes masked")

    company = r"\b[A-Z][\w&()\-]*(?:[ \t]+[\w&()\-]+){0,5}?[ \t]+(?:Ltd|Limited|PLC|plc|LLP)\b\.?"
    names = list(dict.fromkeys(m.group(0) for m in re.finditer(company, redacted)))
    mapping = {n: f"[ENTITY_{i}]" for i, n in enumerate(names, 1)}
    for n in sorted(mapping, key=len, reverse=True):
        redacted = redacted.replace(n, mapping[n])
    if names:
        log.append(f"{len(names)} corporate name(s) masked")

    suffix = r"(?:Road|Street|Square|Estate|Avenue|Lane|Park|Place)"
    mixed = rf"\b(?:\d+[A-Za-z]?|Unit[ \t]+\d+),?[ \t]+[A-Z][A-Za-z]*(?:[ \t]+[A-Z][A-Za-z]*){{0,3}}?[ \t]+{suffix}(?:[ \t]+(?:East|West|North|South))?\b"
    upper = r"\b(?:UNIT[ \t]+\d+,[ \t]+)?(?:[A-Z]{3,}[ \t]+){1,3}(?:ROAD|STREET|SQUARE|ESTATE|AVENUE|LANE|PARK|PLACE)(?:[ \t]+(?:EAST|WEST|NORTH|SOUTH))?\b"
    changed = False
    for pat in (mixed, upper):
        if re.search(pat, redacted):
            redacted = re.sub(pat, "[PROPERTY_ADDRESS_REDACTED]", redacted)
            changed = True
    if changed:
        log.append("street/unit addresses masked")
    return redacted, log


# =========================================================
# CATEGORY B SCOUT (Gemini + Google Search grounding)
# =========================================================
SCOUT_BANNER = ev.SCOUT_BANNER


def extract_grounding_links(resp):
    links = []
    try:
        gm = resp.candidates[0].grounding_metadata
        for ch in (getattr(gm, "grounding_chunks", None) or []):
            w = getattr(ch, "web", None)
            uri = getattr(w, "uri", None) if w else None
            if uri:
                links.append((getattr(w, "title", None) or uri, uri))
    except Exception:  # noqa: BLE001 — metadata is optional
        pass
    return list(dict.fromkeys(links))


def scout_with_google_search(api_key: str, p: dict):
    """Google Search grounding (no response schema: not supported together with search)."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    prompt = (f"Today's date: {datetime.now():%d %B %Y}\nFind current public Northern Ireland commercial property listings.\n"
              f"Asset class: {p['cls']}\nLocation / postcode: {p['loc']}\nSize band: {p['size']}\nDeal type: {p['deal']}\n"
              "Return the Markdown table as instructed.")

    def one(model):
        r = client.models.generate_content(model=model, contents=prompt, config=types.GenerateContentConfig(
            system_instruction=ev.SCOUT_SYSTEM, tools=[types.Tool(google_search=types.GoogleSearch())], temperature=0.2))
        text = (r.text or "").strip()
        if not text:
            raise ValueError("empty response")
        return text, extract_grounding_links(r)

    (text, links), model = with_model_fallback(one, _models())
    return text, links, model


# =========================================================
# RENDERING HELPERS
# =========================================================
def origin_chip(o):
    return f'<span class="chip org-{esc(o)}">{esc(ev.ORIGINS.get(o, o or "Manual"))}</span>'


def adj_pill(total):
    cls = "adj-up" if total > 0.05 else "adj-down" if total < -0.05 else "adj-eq"
    return f'<span class="pill {cls}">{total:+.1f}%</span>'


def matrix_html(subject: dict, rows, za: bool) -> str:
    base_h = "NER Zone A £psf" if za else "NER £psf"
    head = ["Ref", "Location / type", "Size (sq ft)", "Headline £psf", base_h, "RICS cat.", "Σ adj.", "Adjusted £psf", "Weight"]
    h = '<div class="wrap"><table class="mx"><thead><tr>' + "".join(f"<th>{x}</th>" for x in head) + "</tr></thead><tbody>"
    area = f"{fnum(subject.get('area_sqft')):,.0f}" + (f"<br><small>ITZA {fnum(subject.get('itza_sqft')):,.0f}</small>" if fnum(subject.get("itza_sqft")) else "")
    h += (f'<tr class="subj"><td><span class="ref s">{esc(subject.get("ref") or "S1")}</span></td>'
          f'<td>{esc(subject.get("description") or "Subject (enter details on the Evidence tab)")}<br><small>Subject asset</small></td>'
          f'<td class="num">{area}</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td></tr>')
    for r in rows:
        c = r["comp"]
        hp = gbp(r["headline_psf"], 2) if r["headline_psf"] else "n/a"
        bp = gbp(r["base"], 2) if r["base"] else "n/a"
        ap = gbp(r["adjusted"], 2) if r["adjusted"] else "n/a"
        w = f"{r['weight']:g}" if r["include"] and r["weight"] > 0 and r["adjusted"] else '<span class="muted">excl.</span>'
        d = f"{c['date']:%b %Y}" if c.get("date") else "no date"
        h += (f'<tr><td><span class="ref">{esc(c["ref"])}</span><br>{origin_chip(c.get("origin"))}</td>'
              f'<td>{esc(c.get("description"))}<br><small>{esc(d)} · {esc(c.get("basis"))}'
              f'{" · 🔒 confidential" if c.get("confidential") else ""}</small></td>'
              f'<td class="num">{fnum(c.get("area_sqft")):,.0f}</td><td class="num">{hp}</td><td class="num">{bp}</td>'
              f'<td><span class="pill cat-{r["cat"].lower()}">Cat {r["cat"]}</span></td><td>{adj_pill(r["total_adj"])}</td>'
              f'<td class="num"><b>{ap}</b></td><td class="num">{w}</td></tr>')
    return h + "</tbody></table></div>"


def scout_table_html(rows) -> str:
    head = ["Property", "Location", "Area (sq ft)", "Quoting rent pa", "Asking price", "£/sq ft", "Spec notes", "Evidence", "Source"]
    h = '<div class="wrap"><table class="mx"><thead><tr>' + "".join(f"<th>{x}</th>" for x in head) + "</tr></thead><tbody>"
    for r in rows:
        area = f"{r['area']:,.0f}" if r["area"] else "n/a"
        h += (f'<tr><td><b>{esc(r["property"])}</b></td><td>{esc(r["location"])}</td><td class="num">{area}</td>'
              f'<td class="num">{gbp(r["rent"]) if r["rent"] else "n/a"}</td><td class="num">{gbp(r["price"]) if r["price"] else "n/a"}</td>'
              f'<td class="num"><b>{"£%.2f" % r["psf"] if r["psf"] else "n/a"}</b></td><td><small>{esc(r["spec"])}</small></td>'
              f'<td><span class="pill cat-b">Cat B</span></td><td><small>{esc(r["source"])}</small></td></tr>')
    return h + "</tbody></table></div>"


def derived_flags(rows, za, cls, today=None):
    """Deterministic market/evidence flags (used offline and alongside any AI flags)."""
    cats = [r["cat"] for r in rows]
    f = []
    if rows and "A" not in cats:
        f.append("No Category A evidence: the adopted rent rests on asking, agreed or indirect deals — lower confidence.")
    n_ask = sum(1 for r in rows if r["comp"].get("basis") == "Asking / quoting")
    if n_ask:
        f.append(f"{n_ask} asking/quoting comparable(s): quoting rents typically exceed achieved rents once incentives are agreed.")
    old = [r["ref"] for r in rows if (calcs.months_ago(r["comp"].get("date"), today) or 0) > 12]
    if old:
        f.append(f"Historic evidence ({', '.join(old)}) is over 12 months old — check the time adjustment against market movement.")
    nodate = [r["ref"] for r in rows if not r["comp"].get("date") and r["cat"] != "C"]
    if nodate:
        f.append(f"No date recorded for {', '.join(nodate)} — they cannot be aged or time-adjusted.")
    heavy = [r["ref"] for r in rows if r["headline_psf"] and r["ner_psf"] and r["ner_psf"] < r["headline_psf"] * .85]
    if heavy:
        f.append(f"Heavy incentives on {', '.join(heavy)} (net effective >15% below headline) — confirm side letters.")
    if za:
        f.append("Retail analysis is on Zone A (ITZA) — confirm zoning depth and measurement basis for every comparable.")
    elif cls == "Retail":
        f.append("Retail evidence without Zone A figures is analysed on overall £/sq ft — not like-for-like with ITZA evidence.")
    return f


# =========================================================
# SESSION STATE
# =========================================================
def _env_key() -> str:
    k = os.environ.get("GEMINI_API_KEY", "")
    if not k:
        try:
            k = st.secrets.get("GEMINI_API_KEY", "")
        except Exception:  # noqa: BLE001 — no secrets file
            k = ""
    return k


SAMPLES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")
PASTE_EXAMPLE = (
    "# SYNTHETIC example — offline pipe format (with a Gemini key you can paste free text instead)\n"
    "COMP | | Office, 2nd Floor, 30 Bedford Street, Belfast BT2 | 3,600 | 86,400 | 10 | 6 | 0 | Completed letting | Direct | Oct 2026 | 0 | Grade A; EPC B\n"
    "COMP | | Office, 1st Floor, 14 Adelaide Street, Belfast BT2 | 2,900 | 66,700 | 5 | 3 | 0 | Agreed terms | Direct | Nov 2026 | 0 | Grade A; EPC B; under offer\n"
    "COMP | | Office, Upper floors, 8 Wellington Place, Belfast BT1 | 4,400 | 99,000 | 10 | 0 | 0 | Asking | Direct | Nov 2026 | 0 | Refurbished; EPC C; quoting")
MODE_AI, MODE_OFF = "Gemini AI (live scout + AI extraction)", "Offline (no API key)"
ADD, REPLACE = "Add to existing", "Replace"
CALC_DEFAULTS = dict(
    k_hr=100000.0, k_ar=5000.0, k_tm=5.0, k_br=0.0, k_rf=6.0, k_cap=0.0, k_nr=100000.0, k_ny=7.5, k_pc=6.8, k_cx=0.0,
    k_rr=40000.0, k_nav=35000.0, k_pp=58.0, k_sc=3000.0, k_to=350000.0, k_or=99750.0, k_oa=4200.0, k_sp=2, k_spr=1500.0,
    k_pr=2000000.0, k_gr=150000.0, k_lk=22.0, k_gdv=12000000.0, k_bc=7000000.0, k_fee=12.0, k_fin=7.0, k_prof=17.5,
    k_ab=250000.0, k_bld=25000.0, k_site=62500.0, k_fm=400000.0, k_op=150000.0, k_yl=8.0,
    z_area=1200.0, z_front=20.0, z_depth=20.0)
_k = _env_key()
DEFAULTS = dict(
    api_key_input=_k, mode=MODE_AI if _k else MODE_OFF, asset_class="Office", growth_pa=2.0, discount_on=False,
    discount_rate=7.0, anonymise=True, val_date=date.today(), add_mode=ADD, subject_base=ev.blank_subject(), subject_ver=0, comps_base=[],
    comps_ver=0, adj_base={}, adj_ver=0, adj_refs=None, ai_flags=[], ai_checks=[], s_class=ev.SCOUT_CLASSES[1],
    s_loc="Belfast BT1", s_size="3,000 - 8,000 sq ft", s_deal=ev.DEAL_TYPES[0], scenario=list(ev.DEMO_SCENARIOS)[0],
    ov_on=False, ov_val=0.0, last_push=None, import_ver=0, **CALC_DEFAULTS)
for _key, _val in DEFAULTS.items():
    st.session_state.setdefault(_key, _val)
ss = st.session_state

# values queued by buttons for widgets that were already drawn this run (applied before any widget renders)
for _key, _val in ss.pop("_pending", {}).items():
    ss[_key] = _val


def queue(**kv):
    ss.setdefault("_pending", {}).update(kv)


def set_comps(rows):
    ss.comps_base = rows
    ss.comps_ver += 1
    ss.pop("comps_current", None)


def set_subject(s):
    ss.subject_base = s
    ss.subject_ver += 1
    ss.pop("subject_current", None)


def current_comps():
    return ss.get("comps_current", ss.comps_base)


def current_subject():
    return ss.get("subject_current", ss.subject_base)


def add_evidence(rows, what, subject=None):
    existing = current_comps()
    mode = "replace" if (ss.add_mode == REPLACE and existing) else "add"
    set_comps(ev.append_comps(existing, rows, mode))
    if subject and ev.subject_is_blank(current_subject()):
        set_subject(subject)
    ss.flash = f"{len(rows)} {what} {'replaced the previous evidence' if mode == 'replace' else 'added to the evidence grid'}."


def purge():
    """Clear all job data but keep the API key and engine choice."""
    keep = {k: ss[k] for k in ("api_key_input", "mode") if k in ss}
    ss.clear()
    ss.update(keep)


def clear_key():
    ss.api_key_input = ""
    ss.mode = MODE_OFF


def ov_toggled():
    if ss.ov_on and ss.get("_last_adopted"):
        ss.ov_val = round(ss._last_adopted, 2)


# =========================================================
# SIDEBAR
# =========================================================
with st.sidebar:
    html('<div class="sb-brand"><div class="sb-logo">📊</div><div><div class="sb-name">Comparable Evidence</div>'
         '<div class="sb-sub">RICS Red Book evidence workspace</div></div></div>')
    html('<div class="sb-h">Data governance</div>')
    enable_redaction = st.toggle("Auto-redact names before any AI call", value=True,
                                 help="Masks company names, postcodes and street addresses locally before text is sent to the AI model.")
    html('<ul class="sb-list"><li>Stateless session (no database)</li><li>Local masking before any API call</li>'
         '<li>Confidential comps anonymised in exports</li><li>Registered Valuer sign-off required</li></ul>')
    st.button("🗑️ Purge job data (keeps API key)", width="stretch", on_click=purge)
    html('<div class="sb-h">Analysis engine</div>')
    st.radio("Mode", [MODE_AI, MODE_OFF], key="mode", label_visibility="collapsed")
    st.text_input("Gemini API key", type="password", key="api_key_input",
                  help="Or set GEMINI_API_KEY as an environment variable. Held for this session only.")
    if ss.api_key_input:
        st.button("Clear API key", on_click=clear_key)
    elif ss.mode == MODE_AI:
        st.warning("No API key — enter one, or switch to offline mode.")
    html('<div class="sb-h">Analysis settings</div>')
    st.number_input("Rental growth for time adjustments (% pa)", -10.0, 20.0, step=0.5, key="growth_pa",
                    help="Used to suggest date/time adjustments. Click 'Reset to suggestions' on the Analysis tab to re-apply.")
    st.date_input("Valuation date", key="val_date", format="DD/MM/YYYY",
                  help="'As at' date: drives Category A (≤12 months old), time adjustments and the exports.")
    st.toggle("Discounted net effective rent", key="discount_on",
              help="Off = incentives spread straight-line over the term certain to first break.")
    if ss.discount_on:
        st.number_input("Discount rate (% pa)", 0.0, 25.0, step=0.25, key="discount_rate")
    st.caption("Model order: " + " → ".join(_models()))

use_ai = ss.mode == MODE_AI and bool(ss.api_key_input)
disc = ss.discount_rate if ss.discount_on else 0.0

# =========================================================
# HERO
# =========================================================
_eng = ("Gemini AI", P["low"]) if use_ai else ("Offline", P["med"])
html(f'''<div class="hero"><h1>Comparable Evidence Workspace</h1>
<p>Gather, grade and analyse Northern Ireland letting evidence: import the agency deal log, scout public quoting rents,
tag every comparable RICS Category A/B/C, quantify adjustments and adopt a rent — ready for a Registered Valuer to review.</p>
<div class="chips"><span class="glass"><span class="dot" style="background:{_eng[1]}"></span>Engine: {_eng[0]}</span>
<span class="glass"><span class="dot" style="background:{P['low'] if enable_redaction else P['high']}"></span>Redaction {"on" if enable_redaction else "off"}</span>
<span class="glass">📍 Northern Ireland · LPS · BT(NI)O 1996</span><span class="glass">📘 RICS Red Book aligned</span></div></div>''')

t_ev, t_an, t_calc, t_out = st.tabs(["📥  Evidence", "📊  Analysis & adopted rent", "🧮  Calculators", "📤  Export & save"])

# =========================================================
# TAB 1 — EVIDENCE
# =========================================================
with t_ev:
    if ss.get("flash"):
        note("✅ " + ss.pop("flash"), "info")
    with st.container(border=True):
        d1, d2 = st.columns([2.2, 1])
        d1.selectbox("▶ Demo scenario (SYNTHETIC data — loads a complete worked example)", list(ev.DEMO_SCENARIOS), key="scenario")
        d2.write("")
        if d2.button("Load scenario", type="primary", width="stretch"):
            s_, comps_, cls_, vd_ = ev.load_scenario(ss.scenario, SAMPLES_DIR)
            set_subject(s_)
            set_comps(comps_)
            ss.ai_flags, ss.ai_checks = [], []
            ss.ov_on = False
            queue(asset_class=cls_, val_date=vd_)
            ss.flash = (f"Loaded the demo scenario '{ss.scenario}': {len(comps_)} SYNTHETIC comparables "
                        f"(deal log + quoting rents) as at {vd_:%d %b %Y}. It replaced any previous evidence. "
                        "Open the Analysis tab to see the adopted rent.")
            st.rerun()
        st.caption("Each scenario fills the subject and the grid from the synthetic deal log and synthetic quoting rents, "
                   "and sets the valuation date. Or build your own job below.")
    st.selectbox("Asset class", ev.ASSET_CLASSES, key="asset_class")

    # ---- subject
    with st.container(border=True):
        section("Subject property", "Editable — the comparables are adjusted to this property", "1")
        sdf = st.data_editor(
            ev.subject_df(ss.subject_base), key=f"subj_ed_{ss.subject_ver}", hide_index=True, num_rows="fixed", width="stretch",
            column_config={
                "ref": st.column_config.TextColumn("Ref", width="small"),
                "description": st.column_config.TextColumn("Address / description", width="large",
                                                           help="Include grade/spec words (e.g. 'Grade A', 'prime') — they drive the suggestions"),
                "area_sqft": st.column_config.NumberColumn("Area (sq ft)", min_value=0, format="%d"),
                "itza_sqft": st.column_config.NumberColumn("ITZA (sq ft)", min_value=0, format="%d", help="Retail only — use the ITZA helper"),
                "epc": st.column_config.SelectboxColumn("EPC", options=["A", "B", "C", "D", "E", "F", "G"]),
                "eaves_m": st.column_config.NumberColumn("Eaves (m)", min_value=0, format="%.1f"),
                "notes": st.column_config.TextColumn("Notes / spec", width="large")})
        subject_raw = ev.subject_raw(sdf)
        ss.subject_current = subject_raw
        subject = ev.subject_record(sdf)
        if ss.asset_class == "Retail":
            with st.expander("📐 ITZA zoning helper (halving back)"):
                z1, z2, z3 = st.columns(3)
                z1.number_input("Ground-floor sales area (sq ft)", 0.0, step=50.0, key="z_area")
                z2.number_input("Frontage (ft)", 1.0, step=1.0, key="z_front")
                z3.number_input("Zone depth (ft)", 5.0, 50.0, step=1.0, key="z_depth")
                depth = ss.z_area / ss.z_front if ss.z_front else 0
                itza_val, zones = calcs.itza(depth, ss.z_front, ss.z_depth)
                html('<div class="panel"><p>' + f"Depth {depth:,.1f} ft → " + " · ".join(
                    f"{n} {a:,.0f} sq ft × {f:g}" for n, a, f in zones) + f" = <b>ITZA {itza_val:,.0f} sq ft</b></p></div>")
                if st.button("Use as subject ITZA"):
                    set_subject(dict(subject_raw, itza_sqft=round(itza_val)))
                    st.rerun()

    # ---- add evidence
    with st.container(border=True):
        section("Add evidence", "Import the deal log, scout public listings or paste evidence — everything lands in the grid below", "2")
        if current_comps():
            st.radio(f"The grid already holds {len(current_comps())} comparable(s). New evidence should:", [ADD, REPLACE],
                     key="add_mode", horizontal=True)
        s_imp, s_scout, s_paste = st.tabs(["📂 Import deal log (Category A)", "🔍 Category B scout", "✍️ Paste evidence (AI extraction)"])

        # ---- deal log import
        with s_imp:
            st.caption("Your agency team's completed lettings become Category A evidence. Upload an .xlsx or .csv deal log — "
                       "columns are matched automatically and can be re-mapped by hand.")
            u1, u2 = st.columns([2, 1])
            up = u1.file_uploader("Deal log (.xlsx / .csv)", type=["xlsx", "csv"], key=f"upload_{ss.import_ver}")
            u2.write("")
            if u2.button("Use the SYNTHETIC sample deal log", width="stretch"):
                path = os.path.join(SAMPLES_DIR, ev.SAMPLE_LOG)
                with open(path, "rb") as fh:
                    ss.import_src = (os.path.basename(path), fh.read())
            u2.download_button("Download a blank deal-log template", ev.template_xlsx(), "deal_log_template.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
            src = (up.name, up.getvalue()) if up is not None else ss.get("import_src")
            if src:
                try:
                    raw_df = ev.read_upload(*src)
                except Exception as e:  # noqa: BLE001 — any unreadable file
                    raw_df = None
                    st.error(f"Couldn't read {src[0]}: it doesn't look like a valid Excel or CSV deal log ({type(e).__name__}).")
                if raw_df is not None:
                    if "synthetic" in src[0].lower():
                        note("**SYNTHETIC demo data** — fictional deals for demonstration only, not real transactions.", "warn")
                    sig = abs(hash((src[0], len(src[1])))) % 10 ** 8
                    auto = ev.auto_map(raw_df.columns)
                    cols = ["— not mapped —"] + list(raw_df.columns)
                    missing = [k for k, (_, _, req) in ev.IMPORT_TARGETS.items() if req and not auto.get(k)]
                    st.caption(f"**{src[0]}** — {len(raw_df)} rows, {raw_df.shape[1]} columns. "
                               f"{sum(1 for v in auto.values() if v)} fields matched automatically.")
                    with st.expander("🔗 Column mapping" + (" — required fields need mapping" if missing else ""), expanded=bool(missing)):
                        mapping = {}
                        mc = st.columns(3)
                        for i, (k, (label, _, req)) in enumerate(ev.IMPORT_TARGETS.items()):
                            choice = mc[i % 3].selectbox(label + (" *" if req else ""), cols,
                                                         index=cols.index(auto[k]) if auto.get(k) else 0, key=f"map_{k}_{sig}")
                            mapping[k] = None if choice == cols[0] else choice
                    f1, f2 = st.columns(2)
                    df_use = raw_df
                    if mapping.get("use"):
                        uses = sorted(str(x) for x in raw_df[mapping["use"]].dropna().unique())
                        pick = f1.multiselect("Include uses", uses, default=uses, key=f"uses_{sig}")
                        df_use = raw_df[raw_df[mapping["use"]].astype(str).isin(pick)]
                    direct_sub = None
                    if mapping.get("submarket") and not mapping.get("similarity"):
                        subs = sorted(str(x) for x in raw_df[mapping["submarket"]].dropna().unique())
                        opt = f2.selectbox("Subject's sub-market (deals here = Direct, others = Adjacent)",
                                           ["(treat every deal as Direct)"] + subs, key=f"sub_{sig}")
                        direct_sub = None if opt.startswith("(") else opt
                    rows_imp, warns = ev.apply_mapping(df_use, mapping, direct_submarket=direct_sub)
                    for w_ in warns:
                        st.caption("⚠️ " + w_)
                    if rows_imp:
                        prev = [{"Address": r["description"], "Date": f"{r['date']:%b %Y}" if r["date"] else "",
                                 "Basis": r["basis"], "Similarity": r["similarity"], "Sq ft": r["area_sqft"],
                                 "Rent £ pa": r["headline_rent_pa"], "Cat": calcs.rics_category(r, ss.val_date)[0],
                                 "Confidential": "🔒" if r["confidential"] else ""} for r in rows_imp]
                        st.dataframe(prev, hide_index=True, width="stretch", height=min(38 * len(prev) + 40, 320))
                        cats_ = [p_["Cat"] for p_ in prev]
                        if st.button(f"⬇️ Import {len(rows_imp)} deals into the grid  ·  A {cats_.count('A')} · "
                                     f"B {cats_.count('B')} · C {cats_.count('C')}", type="primary", width="stretch"):
                            add_evidence(rows_imp, "deal-log comparables")
                            ss.pop("import_src", None)
                            ss.import_ver += 1
                            st.rerun()

        # ---- Category B scout
        with s_scout:
            st.caption("Search public NI listings for quoting-rent / asking-price evidence. Search terms only — "
                       "no client names or confidential details. No sites are scraped: live mode uses Google Search grounding.")
            sa, sb, sc_, sd = st.columns(4)
            sa.selectbox("Asset class", ev.SCOUT_CLASSES, key="s_class")
            sb.text_input("NI location / postcode", key="s_loc", placeholder="e.g. Belfast BT1, Lisburn BT28, Mallusk")
            sc_.text_input("Size band (sq ft)", key="s_size", placeholder="e.g. 1,500 - 3,000 sq ft")
            sd.selectbox("Deal type", ev.DEAL_TYPES, key="s_deal")
            note(SCOUT_BANNER, "warn")
            if st.button("🔍 Scout public NI comparables", type="primary", width="stretch"):
                sp = dict(cls=ss.s_class, loc=ss.s_loc.strip() or "Belfast", size=ss.s_size.strip(), deal=ss.s_deal)
                s_rows, s_raw, s_links, s_live, s_engine, s_msg = [], "", [], False, "", ""
                with st.spinner("Searching public Northern Ireland sources..."):
                    if use_ai:
                        try:
                            s_raw, s_links, s_model = scout_with_google_search(ss.api_key_input, sp)
                            s_rows = ev.parse_scout_table(s_raw)
                            if s_rows:
                                s_live, s_engine = True, f"Gemini + Google Search ({s_model})"
                            else:
                                s_msg = "The live search answered in an unexpected format — showing synthetic samples instead."
                        except AIError as e:
                            s_msg = f"{e} Showing synthetic sample comps instead."
                    if not s_rows:
                        s_rows, s_links = ev.scout_fallback(sp), []
                        s_engine = "Offline sample (SYNTHETIC — not live listings)"
                ss.scout = dict(rows=s_rows, raw=s_raw, links=s_links, live=s_live, engine=s_engine, params=sp, msg=s_msg)
                was_empty = not current_comps()
                add_evidence(ev.rows_from_scout(s_rows, ss.val_date), "scouted Category B comparables", subject=ev.subject_from_scout(sp))
                if was_empty or ss.add_mode == REPLACE:
                    queue(asset_class=ev.SCOUT_TO_CLASS[sp["cls"]])
                st.rerun()
            scout = ss.get("scout")
            if scout:
                Pm = scout["params"]
                if scout.get("msg"):
                    note(scout["msg"], "warn")
                html(f'<span class="chip solid">⚙️ {esc(scout["engine"])}</span>' + "".join(
                    f'<span class="chip">{esc(x)}</span>' for x in (Pm["cls"], Pm["loc"], Pm["size"], Pm["deal"]) if x))
                if not scout["live"]:
                    note("Last scout used **SYNTHETIC illustrative comps — not live listings**. Add a Gemini API key for live search.", "warn")
                html(scout_table_html(scout["rows"]))
                if scout["links"]:
                    html('<div style="margin-top:.7rem"><b style="font-size:.8rem">Source links (Google Search grounding)</b><br>' + "".join(
                        f'<a class="chip" href="{esc(u)}" target="_blank" rel="noopener">🔗 {esc(t[:60])}</a>' for t, u in scout["links"][:10]) + "</div>")

        # ---- paste evidence (AI extraction)
        with s_paste:
            st.caption("Optional: paste agent emails, schedules or notes. With a Gemini key the text is redacted locally, then "
                       "extracted into the grid. Offline, use the pipe format below.")
            st.button("Load an example", on_click=lambda: ss.update(paste_text=PASTE_EXAMPLE),
                      help="Fills the box with evidence in the offline pipe format")
            st.text_area("Evidence text", key="paste_text", height=160,
                         placeholder="e.g. 'Unit 4 Mallusk let at £6.50 psf, 10 yrs, 3 months free, Sept 2026...'")
            with st.expander("ℹ️ Offline pipe format"):
                st.markdown(ev.COMP_FORMAT_HELP)
            ptxt = ss.get("paste_text", "")
            if enable_redaction and ptxt.strip():
                pproc, plog = redact_sensitive_entities(ptxt)
                if plog:
                    st.caption("Local masks applied before AI: " + ", ".join(plog))
            else:
                pproc = ptxt
            if st.button("✨ Extract into the grid", width="stretch", disabled=not ptxt.strip()):
                subj_new, rows_new, flags_, checks_, err = None, [], [], [], ""
                if use_ai:
                    try:
                        with st.spinner("Extracting comparables..."):
                            prompt = f"Today's date: {datetime.now():%d %B %Y}\nAsset class: {ss.asset_class}\n\nEvidence:\n{pproc}"
                            ext, _model = call_gemini(ev.CompExtraction, ev.COMP_SYSTEM, prompt, ss.api_key_input)
                        subj_new, rows_new, flags_, checks_ = ev.rows_from_extraction(ext)
                    except AIError as e:
                        err = f"{e} Trying the offline pipe format instead."
                if not rows_new:
                    subj_new, rows_new, errs = ev.parse_comp_table(ptxt, origin="ai")
                    if not rows_new:
                        err = (err + " " if err else "") + ("No comparables found. " + " ".join(errs) if errs else
                                                            "No comparables found — use a Gemini key for free text, or the pipe format.")
                if rows_new:
                    ss.ai_flags, ss.ai_checks = flags_, checks_
                    add_evidence(rows_new, "pasted comparables", subject=subj_new)
                    if err:
                        ss.flash += " " + err
                    st.rerun()
                else:
                    st.error(err)

    # ---- comps grid
    with st.container(border=True):
        section("Comparable evidence grid", "Edit any cell · add rows at the bottom · origin shows where each comp came from", "3")
        cdf = st.data_editor(
            ev.comps_df(ss.comps_base), key=f"comps_ed_{ss.comps_ver}", num_rows="dynamic", hide_index=True, width="stretch",
            height=min(38 * (len(ss.comps_base) + 2) + 10, 560),
            column_config={
                "ref": st.column_config.TextColumn("Ref", width="small", disabled=True),
                "origin": st.column_config.SelectboxColumn("Origin", options=list(ev.ORIGINS), width="small", disabled=True),
                "description": st.column_config.TextColumn("Address / description", width="large"),
                "tenant": st.column_config.TextColumn("Tenant"),
                "area_sqft": st.column_config.NumberColumn("Area sq ft", min_value=0, format="%d"),
                "headline_rent_pa": st.column_config.NumberColumn("Headline £ pa", min_value=0, format="£%d"),
                "term_years": st.column_config.NumberColumn("Term yrs", min_value=0, max_value=999, format="%g"),
                "break_years": st.column_config.NumberColumn("Break yr", min_value=0, max_value=999, format="%g",
                                                             help="Year of the first tenant break; incentives are spread to it"),
                "rent_free_months": st.column_config.NumberColumn("Rent-free mths", min_value=0, format="%g"),
                "capital_contribution": st.column_config.NumberColumn("Cap. contribution £", min_value=0, format="£%d"),
                "basis": st.column_config.SelectboxColumn("Basis", options=calcs.BASES, required=True),
                "similarity": st.column_config.SelectboxColumn("Similarity", options=calcs.SIMILARITY, required=True),
                "date": st.column_config.DateColumn("Date", format="MMM YYYY"),
                "zone_a_psf": st.column_config.NumberColumn("Zone A £psf", min_value=0, format="£%.2f"),
                "source": st.column_config.TextColumn("Source", help="Agent, URL or 'internal deal log'"),
                "confidential": st.column_config.CheckboxColumn("Confidential", help="Anonymised in exports when the toggle is on"),
                "notes": st.column_config.TextColumn("Notes / spec", width="large", help="EPC, eaves, grade etc. feed the suggestions")})
        comps = ev.records(cdf)
        fixed = ev.append_comps(comps, [], "add")
        needs_fix = any(not c.get("origin") for c in comps) or [c["ref"] for c in fixed] != [c.get("ref") for c in comps]
        for c in fixed:
            c["origin"] = c.get("origin") or "manual"
            c["basis"] = c.get("basis") or "Completed letting"
            c["similarity"] = c.get("similarity") or "Direct"
        ss.comps_current = fixed
        comps = fixed
        if needs_fix:  # give hand-added rows a ref and origin, then redraw the grid
            set_comps(fixed)
            st.rerun()
        if comps:
            counts = {}
            for c in comps:
                counts[c["origin"]] = counts.get(c["origin"], 0) + 1
            html("".join(f'{origin_chip(o)}<span class="chip">{n}</span>&nbsp;' for o, n in counts.items()))
        else:
            html('<div class="empty"><div class="big">📥</div><b>No evidence yet.</b><br>Import the deal log, run the scout, '
                 'paste evidence, load a sample pack — or type straight into the grid.</div>')

cls = ss.asset_class


# =========================================================
# ANALYSIS (computed once, shown on the Analysis tab, used by calculators and exports)
# =========================================================
def init_adj(c):
    s_ = calcs.suggest_adjustments(subject, c, ss.growth_pa, ss.val_date)
    cat_ = calcs.rics_category(c, ss.val_date)[0]
    return dict(desc=c.get("description", ""), reasons=s_["reasons"], weight=calcs.default_weight(cat_),
                include=cat_ != "C", **{k: s_[k] for k in calcs.ADJ_KEYS})


refs_sig = [(c["ref"], c.get("description", "")) for c in comps]
if ss.adj_refs != refs_sig:  # comps added/removed: keep the user's values for unchanged comps, suggest for new ones
    cur = ss.get("adj_current", ss.adj_base)
    ss.adj_base = {c["ref"]: (cur[c["ref"]] if c["ref"] in cur and cur[c["ref"]].get("desc") == c.get("description", "")
                              else init_adj(c)) for c in comps}
    ss.adj_refs = refs_sig
    ss.adj_ver += 1
    ss.pop("adj_current", None)

with t_an:
    if not comps:
        html('<div class="empty"><div class="big">📊</div><b>No evidence to analyse yet.</b><br>Add comparables on the '
             '<b>Evidence</b> tab first.</div>')
    kpi_box = st.container()  # filled after the adjustments are read, but shown above them
    adj_df = pd.DataFrame([dict(ref=ref, desc=a["desc"], **{k: float(a[k]) for k in calcs.ADJ_KEYS},
                                weight=float(a["weight"]), include=bool(a["include"])) for ref, a in ss.adj_base.items()],
                          columns=["ref", "desc"] + calcs.ADJ_KEYS + ["weight", "include"])
    if comps:
        section("Adjustments", "Suggested % adjustments of each comparable to the subject — edit any figure. "
                "Category A carries most weight; Category C is excluded by default.", "4")
        pct = lambda label, h: st.column_config.NumberColumn(label, min_value=-50.0, max_value=50.0, step=0.5, format="%+.1f%%", help=h)
        edited_adj = st.data_editor(
            adj_df, key=f"adj_ed_{ss.adj_ver}", hide_index=True, num_rows="fixed", width="stretch",
            column_config={
                "ref": st.column_config.TextColumn("Ref", width="small", disabled=True),
                "desc": st.column_config.TextColumn("Comparable", width="large", disabled=True),
                "adj_location": pct("Location", "Pitch, sub-market, prominence"),
                "adj_spec": pct("Spec / EPC", "Grade, EPC band, eaves, fit-out"),
                "adj_size": pct("Size / quantum", "Quantum allowance or small-unit premium"),
                "adj_time": pct("Date / time", "Market movement since the deal (growth setting in the sidebar)"),
                "adj_other": pct("Other", "Asking-rent discount, terms, anything else"),
                "weight": st.column_config.NumberColumn("Weight", min_value=0.0, max_value=10.0, step=0.5, format="%g",
                                                        help="Default A = 3, B = 1, C = 0"),
                "include": st.column_config.CheckboxColumn("Include")})
        b1, b2 = st.columns([1, 3])
        if b1.button("↺ Reset to suggestions"):
            ss.adj_base = {c["ref"]: init_adj(c) for c in comps}
            ss.adj_ver += 1
            ss.pop("adj_current", None)
            st.rerun()
        b2.caption("Pre-filled figures are **suggestions** from the specification/location heuristics, AI hints, deal age and basis. "
                   "A Registered Valuer must review every adjustment.")
    else:
        edited_adj = adj_df
adj_current = {}
for r_ in edited_adj.to_dict("records"):
    a_ = dict(ss.adj_base.get(r_["ref"], {}))
    a_.update({k: fnum(r_[k]) for k in calcs.ADJ_KEYS}, weight=fnum(r_["weight"]), include=bool(r_["include"]))
    adj_current[r_["ref"]] = a_
ss.adj_current = adj_current
for c in comps:  # live suggestion text for the detail view and exports
    if c["ref"] in adj_current:
        adj_current[c["ref"]]["reasons"] = calcs.suggest_adjustments(subject, c, ss.growth_pa, ss.val_date)["reasons"]

rows, za = calcs.analyse(comps, subject, cls, adj_current, disc, ss.val_date)
adopted = calcs.adopted_rent(rows)
ss._last_adopted = adopted["value"] if adopted else None
final = (ss.ov_val if ss.ov_on and ss.ov_val > 0 else (adopted["value"] if adopted else 0.0))
overridden = bool(ss.ov_on and ss.ov_val > 0)
rent_area = (fnum(subject.get("itza_sqft")) if za else fnum(subject.get("area_sqft"))) or 0.0
unit = "Zone A £/sq ft" if za else "£/sq ft"
rationale = calcs.rationale(adopted, rows, subject, "zone_a" if za else "overall", final, overridden, as_at=ss.val_date)
flags = list(ss.ai_flags) + derived_flags(rows, za, cls, ss.val_date)
checks = ss.ai_checks or ev.CLASS_CHECKS[cls]

with t_an:
    if comps:
        with kpi_box:
            cats = [r["cat"] for r in rows]
            html(f'<span class="chip solid">📅 As at {ss.val_date:%d %b %Y}</span><span class="chip solid">🏷️ {esc(cls)}</span><span class="chip">Basis: {"Zone A (ITZA)" if za else "overall £/sq ft"}</span>'
                 f'<span class="chip">NER: {"discounted at %g%%" % disc if disc else "straight-line to first break"}</span>')
            k1, k2, k3, k4 = st.columns(4)
            k1.markdown(card("Subject", f"{fnum(subject.get('area_sqft')):,.0f} sq ft",
                             f"ITZA {fnum(subject.get('itza_sqft')):,.0f}" if za else (subject.get("description") or "enter on Evidence tab")[:40],
                             "📐", True), unsafe_allow_html=True)
            k2.markdown(card("Comparables", str(len(rows)), f"A: {cats.count('A')} · B: {cats.count('B')} · C: {cats.count('C')}", "🗂️", True),
                        unsafe_allow_html=True)
            k3.markdown(card("Adjusted range", f"£{adopted['min']:.2f}–£{adopted['max']:.2f}" if adopted else "n/a",
                             f"{unit}, weighted evidence only" if adopted else "No weighted evidence", "📊", True), unsafe_allow_html=True)
            k4.markdown(card("Adopted rate", f"£{final:.2f}" if final else "n/a",
                             ("valuer override" if overridden else f"{unit} · weighted") if final else "—", "🎯", True), unsafe_allow_html=True)
            if rows and "A" not in cats:
                note("No Category A evidence: the adopted figure rests on Category B comps and needs careful adjustment.", "warn")
            if cls == "Retail" and not za:
                note("No Zone A figures in the evidence, so retail is analysed on overall £/sq ft. Add Zone A rates to switch to ITZA analysis.", "info")
            if za and not fnum(subject.get("itza_sqft")):
                note("Zone A analysis: enter the subject's **ITZA** on the Evidence tab (ITZA helper) to get a rent in £ pa.", "warn")

            g1, g2 = st.columns([1, 1.7])
            with g1:
                with st.container(border=True):
                    html('<div class="mini">RICS evidence mix</div>')
                    plot(donut([cats.count("A"), cats.count("B"), cats.count("C")], ["Category A", "Category B", "Category C"],
                               [P["low"], P["med"], P["catc"]], len(rows), "Comps", height=160))
                    html(legend([("Cat A · completed, direct", cats.count("A"), P["low"]),
                                 ("Cat B · asking / adjusted", cats.count("B"), P["med"]),
                                 ("Cat C · background", cats.count("C"), P["catc"])]))
            with g2:
                with st.container(border=True):
                    html(f'<div class="mini">Adjusted {esc(unit)} by comparable</div>')
                    pr = [r for r in rows if r["adjusted"]]
                    if pr:
                        import plotly.graph_objects as go
                        ccol = {"A": P["low"], "B": P["med"], "C": P["catc"]}
                        used = lambda r: r["include"] and r["weight"] > 0
                        fig = go.Figure(go.Bar(
                            y=[r["ref"] for r in pr][::-1], x=[r["adjusted"] for r in pr][::-1], orientation="h",
                            marker=dict(color=[ccol[r["cat"]] if used(r) else P["line"] for r in pr][::-1], cornerradius=6),
                            text=[f"£{r['adjusted']:.2f}" + ("" if used(r) else " (excl.)") for r in pr][::-1],
                            textposition="outside", cliponaxis=False,
                            hovertext=[r["comp"].get("description", "") for r in pr][::-1], hoverinfo="text+x"))
                        if final:
                            fig.add_vline(x=final, line=dict(color=P["accent"], dash="dot", width=2), annotation_text=f"Adopted £{final:.2f}",
                                          annotation_position="top", annotation_font=dict(size=11, color=P["accent"]))
                        fig.update_layout(height=max(200, 30 * len(pr) + 70), margin=dict(l=0, r=60, t=26, b=0),
                                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                          font=dict(family="Inter, sans-serif", color=P["ink"], size=12),
                                          xaxis=dict(showgrid=True, gridcolor=P["line"], tickprefix="£", zeroline=False),
                                          yaxis=dict(showgrid=False), bargap=.3)
                        plot(fig)
                    else:
                        st.caption("No comparables with both area and rent to chart.")

        # ---- adopted rent panel
        with st.container(border=True):
            section("Adopted rent", "Weighted adjusted evidence, with a valuer override", "5")
            a1, a2, a3 = st.columns([1, 1, 1.2])
            a1.markdown(card("Weighted evidence", f"£{adopted['value']:.2f}" if adopted else "n/a",
                             f"{unit} · {adopted['n']} comps ({adopted['n_a']} Cat A)" if adopted else "include a comparable", "⚖️"),
                        unsafe_allow_html=True)
            with a2:
                st.toggle("Override adopted rate", key="ov_on", on_change=ov_toggled)
                if ss.ov_on:
                    st.number_input(f"Adopted {unit}", 0.0, step=0.25, format="%.2f", key="ov_val")
            a3.markdown(card("Indicative rent", gbp(final * rent_area) + " pa" if final and rent_area else "n/a",
                             f"£{final:.2f} × {rent_area:,.0f} sq ft{' ITZA' if za else ''}" if final and rent_area else
                             "needs the subject area" + (" (ITZA)" if za else ""), "💷", True), unsafe_allow_html=True)
            html(f'<div class="panel"><div class="ph">Rationale</div><p>{esc(rationale)}</p></div>')

        section("Adjustment matrix", "Comparable → subject. Net effective rent spreads incentives over the term certain to the first break.")
        html(matrix_html(subject, rows, za))
        st.write("")
        section("Comparable detail")
        for r in rows:
            c = r["comp"]
            with st.expander(f"{c['ref']} — {c.get('description', '')}  ·  Cat {r['cat']}  ·  {ev.ORIGINS.get(c.get('origin'), '')}"):
                html(f'<span class="pill cat-{r["cat"].lower()}">Category {r["cat"]}</span> &nbsp;<small>{esc(r["cat_why"])}</small>')
                if r["ner_psf"]:
                    tc = calcs.term_certain(c.get("term_years"), c.get("break_years"))
                    st.markdown(f"- **Headline:** {gbp(fnum(c.get('headline_rent_pa')))} pa ({gbp(r['headline_psf'], 2)} /sq ft); "
                                f"term {fnum(c.get('term_years')):g} yrs, term certain {tc:g} yrs\n"
                                f"- **Incentives:** {fnum(c.get('rent_free_months')):g} months rent-free, "
                                f"{gbp(fnum(c.get('capital_contribution')))} contribution\n"
                                f"- **Net effective:** {gbp(r['ner_pa'])} pa ({gbp(r['ner_psf'], 2)} /sq ft)"
                                + (f"\n- **Zone A:** {gbp(fnum(c.get('zone_a_psf')), 2)} headline → {gbp(r['zone_a_ner'], 2)} net effective"
                                   if r["zone_a_ner"] else ""))
                st.markdown(f"- **Suggestion basis:** {r.get('reasons') or '—'}")
                if c.get("source"):
                    st.markdown(f"- **Source:** {c['source']}")
                if c.get("notes"):
                    st.markdown(f"- **Notes:** {c['notes']}")
                for a in r["alerts"]:
                    st.markdown(f"⚠️ {a}")
        f1, f2 = st.columns(2)
        f1.markdown(f'<div class="panel"><div class="ph">🚩 {esc(cls)} market & evidence flags</div><ul class="checks flags">'
                    + "".join(f"<li>{esc(x)}</li>" for x in flags or ["No flags raised."]) + "</ul></div>", unsafe_allow_html=True)
        f2.markdown('<div class="panel"><div class="ph">✅ Registered Valuer checklist</div><ul class="checks">'
                    + "".join(f"<li>{esc(q)}</li>" for q in checks) + "</ul></div>", unsafe_allow_html=True)
        note(RICS_REMINDER, "warn")

# ---- push the adopted rent into the calculators when it changes (user can still edit them)
if final and rent_area:
    push = (round(final, 4), round(rent_area, 2))
    if ss.last_push != push:
        ss.k_hr = round(final * rent_area, 2)
        ss.k_ar = float(rent_area)
        ss.k_rf, ss.k_cap, ss.k_br = 0.0, 0.0, 0.0
        ss.k_nr = round(final * rent_area, 2)
        ss.last_push = push

# =========================================================
# TAB 3 — CALCULATORS
# =========================================================
with t_calc:
    if final and rent_area:
        note(f"Prefilled from the adopted rent: **£{final:.2f} {unit} × {rent_area:,.0f} sq ft = {gbp(final * rent_area)} pa**. "
             "Edit any input to test alternatives.", "info")
    cc1, cc2, cc3 = st.columns(3, gap="medium")
    with cc1:
        with st.container(border=True):
            html('<div class="sec"><div class="tt" style="font-size:.95rem">💷 Net effective rent</div></div>')
            a1, a2 = st.columns(2)
            a1.number_input("Headline rent (£ pa)", 0.0, step=1000.0, key="k_hr")
            a2.number_input("Area (sq ft)", 1.0, step=100.0, key="k_ar")
            a1.number_input("Term (yrs)", 0.0, step=0.5, key="k_tm")
            a2.number_input("First break (yr, 0 = none)", 0.0, step=0.5, key="k_br")
            a1.number_input("Rent-free (months)", 0.0, step=1.0, key="k_rf")
            a2.number_input("Capital contribution (£)", 0.0, step=1000.0, key="k_cap")
            n_ = calcs.net_effective(ss.k_hr, ss.k_tm, ss.k_br, ss.k_rf, ss.k_cap, disc)
            tc_ = calcs.term_certain(ss.k_tm, ss.k_br)
            html(card("Net effective rent", f"{gbp(n_ / ss.k_ar, 2)}/sq ft",
                      f"{gbp(n_)} pa · headline {gbp(ss.k_hr / ss.k_ar, 2)}/sq ft · "
                      f"{(1 - n_ / ss.k_hr) * 100 if ss.k_hr else 0:.1f}% leakage over {tc_:g} yrs certain", accent=True))
            if final and rent_area and tc_ > 0 and (ss.k_rf or ss.k_cap):
                need = (final * rent_area * tc_ + ss.k_cap) / max(tc_ - min(ss.k_rf / 12, tc_), 1e-9)
                st.caption(f"To deliver the adopted £{final:.2f} {unit} net effective with these incentives, the headline rent "
                           f"would need to be about **{gbp(need)} pa ({gbp(need / rent_area, 2)}/sq ft)** (straight-line).")
    with cc2:
        with st.container(border=True):
            html('<div class="sec"><div class="tt" style="font-size:.95rem">📈 Yield & capital value</div></div>')
            b1, b2 = st.columns(2)
            b1.number_input("Net rent (£ pa)", 0.0, step=1000.0, key="k_nr")
            b2.number_input("Net initial yield (%)", 0.1, step=0.25, key="k_ny")
            b1.number_input("Purchaser's costs (%)", 0.0, step=0.1, key="k_pc")
            b2.number_input("Capex deduction (£)", 0.0, step=5000.0, key="k_cx")
            gross = ss.k_nr / (ss.k_ny / 100)
            val = gross / (1 + ss.k_pc / 100) - ss.k_cx
            html(card("Net value after costs & capex", gbp(val), f"Gross value before costs {gbp(gross)}", accent=True))
            st.caption("Illustrative arithmetic: yield evidence must come from comparable investment sales. "
                       "Purchaser's costs also feed the residential and residual helpers.")
    with cc3:
        with st.container(border=True):
            html(f'<div class="sec"><div class="tt" style="font-size:.95rem">🧩 Asset-class helper</div></div><span class="chip solid">{esc(cls)}</span>')
            pcf = 1 + ss.k_pc / 100
            if cls == "Retail":
                r1, r2 = st.columns(2)
                r1.number_input("Rent (£ pa)", 0.0, step=1000.0, key="k_rr")
                r2.number_input("NAV (£)", 0.0, step=1000.0, key="k_nav")
                r1.number_input("Poundage (p in £) — LPS", 0.0, step=1.0, key="k_pp")
                r2.number_input("Service charge (£ pa)", 0.0, step=500.0, key="k_sc")
                r1.number_input("Tenant turnover (£ pa)", 0.0, step=10000.0, key="k_to")
                rates = ss.k_nav * ss.k_pp / 100
                occ = ss.k_rr + rates + ss.k_sc
                html(card("Occupancy cost", f"{occ / ss.k_to * 100 if ss.k_to else 0:.1f}% of turnover",
                          f"Rates {gbp(rates)} pa · total {gbp(occ)} pa", accent=True))
                st.caption("Poundage is illustrative — obtain current figures from LPS. The ITZA helper is on the Evidence tab.")
            elif cls == "Office":
                o1, o2 = st.columns(2)
                o1.number_input("Headline rent (£ pa)", 0.0, step=1000.0, key="k_or")
                o2.number_input("Area (sq ft)", 1.0, step=100.0, key="k_oa")
                o1.number_input("Car spaces included", 0, key="k_sp")
                o2.number_input("Value per space (£ pa)", 0.0, step=100.0, key="k_spr")
                html(card("Office-only rent", f"{gbp((ss.k_or - ss.k_sp * ss.k_spr) / ss.k_oa, 2)}/sq ft",
                          f"All-in {gbp(ss.k_or / ss.k_oa, 2)}/sq ft", accent=True))
            elif cls == "Residential & Development Land":
                st.markdown("**Gross-to-net yield (multi-unit)**")
                g1_, g2_ = st.columns(2)
                g1_.number_input("Price (£)", 1.0, step=50000.0, key="k_pr")
                g2_.number_input("Gross rent (£ pa)", 0.0, step=1000.0, key="k_gr")
                g1_.number_input("Leakage (% of gross)", 0.0, step=1.0, key="k_lk", help="Voids + management + repairs + insurance")
                net_ = ss.k_gr * (1 - ss.k_lk / 100)
                html(card("Net yield", f"{net_ / (ss.k_pr * pcf) * 100:.2f}%",
                          f"Gross {ss.k_gr / ss.k_pr * 100:.2f}% · after {ss.k_lk:.0f}% leakage and {ss.k_pc:g}% purchaser's costs", accent=True))
                st.markdown("**Residual land value**")
                s1, s2 = st.columns(2)
                s1.number_input("GDV (£)", 0.0, step=100000.0, key="k_gdv")
                s2.number_input("Build cost (£)", 0.0, step=100000.0, key="k_bc")
                s1.number_input("Fees + contingency (%)", 0.0, step=0.5, key="k_fee")
                s2.number_input("Finance (% of costs)", 0.0, step=0.5, key="k_fin")
                s1.number_input("Profit (% of GDV)", 0.0, step=0.5, key="k_prof")
                s2.number_input("Abnormals / NI Water / S76 (£)", 0.0, step=10000.0, key="k_ab")
                costs = ss.k_bc * (1 + ss.k_fee / 100) + ss.k_ab
                resid = (ss.k_gdv * 0.98 - ss.k_gdv * ss.k_prof / 100 - costs * (1 + ss.k_fin / 100)) / pcf
                html(card("Indicative residual land value", gbp(resid),
                          f"Assumes 2% sales costs; land acquisition costs {ss.k_pc:g}% (purchaser's costs)", accent=True))
            else:
                i1, i2 = st.columns(2)
                i1.number_input("Building (sq ft)", 1.0, step=500.0, key="k_bld")
                i2.number_input("Site (sq ft)", 1.0, step=500.0, key="k_site")
                html(card("Site cover", f"{ss.k_bld / ss.k_site * 100:.0f}%",
                          f"Yard-to-building ratio {max(ss.k_site - ss.k_bld, 0) / ss.k_bld:.2f}:1", accent=True))
                st.markdown("**Profits method (FMOP)**")
                f1_, f2_ = st.columns(2)
                f1_.number_input("FMOP EBITDA (£ pa)", 0.0, step=10000.0, key="k_fm")
                f2_.number_input("Operator's return (£ pa)", 0.0, step=10000.0, key="k_op")
                f1_.number_input("Yield (%)", 0.1, step=0.25, key="k_yl")
                div = max(ss.k_fm - ss.k_op, 0)
                html(card("Capital value (profits)", gbp(div / (ss.k_yl / 100)),
                          f"Divisible balance {gbp(div)} pa · rent cover {ss.k_fm / div if div else 0:.2f}x", accent=True))
                st.caption("Profits method inputs must come from verified trading accounts (3 years) and an assessment of the operator's return.")

# =========================================================
# TAB 4 — EXPORT & SAVE
# =========================================================
with t_out:
    o1, o2 = st.columns([1.3, 1], gap="large")
    with o1:
        with st.container(border=True):
            section("Export the analysis", "Word note for the file, Excel schedule with live formulas", "6")
            st.toggle("Anonymise confidential comps in exports", key="anonymise",
                      help="Addresses generalised to street/area; occupier and notes removed for comps ticked Confidential.")
            n_conf = sum(1 for c in comps if c.get("confidential"))
            st.caption(f"{n_conf} comparable(s) flagged confidential." + (" They will be anonymised." if n_conf and ss.anonymise else ""))
            if not comps:
                st.caption("Add evidence first — exports need at least one comparable.")
            else:
                report = ex.build_report(subject=subject, rows=rows, metric="zone_a" if za else "overall", adopted=adopted,
                                         adopted_value=final, overridden=overridden, rationale=rationale, asset_class=cls,
                                         flags=flags, checks=checks, settings=dict(growth_pa=ss.growth_pa, discount_rate=disc),
                                         anonymise=ss.anonymise, today=ss.val_date)
                stamp = datetime.now().strftime("%Y%m%d")
                try:
                    st.download_button("📄 Word — Comparable Evidence Schedule & Rental Analysis (.docx)", ex.build_docx(report),
                                       f"Comparable_Evidence_Schedule_{stamp}.docx",
                                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document", width="stretch")
                    st.download_button("📊 Excel — comp schedule with live formulas (.xlsx)", ex.build_xlsx(report),
                                       f"Comp_Schedule_{stamp}.xlsx",
                                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
                except Exception as e:  # noqa: BLE001 — never show a stack trace in the demo
                    st.error(f"Couldn't build the export ({type(e).__name__}). Check the grid for unusual values and try again.")
                if report["synthetic"]:
                    st.caption("Exports are marked as containing SYNTHETIC demonstration data.")
    with o2:
        with st.container(border=True):
            section("Save / load job", "Subject, comps, adjustments, asset class and adopted rent as a JSON file", "7")
            job_json = ev.job_to_json(subject_raw, comps, {r: {k: v for k, v in a.items() if k != "reasons"} for r, a in adj_current.items()},
                                      cls, ss.ov_val if overridden else None,
                                      dict(growth_pa=ss.growth_pa, discount_on=ss.discount_on, discount_rate=ss.discount_rate,
                                           anonymise=ss.anonymise, val_date=ss.val_date.isoformat()))
            st.download_button("💾 Save job (.json)", job_json, f"comparable_job_{datetime.now():%Y%m%d_%H%M}.json",
                               "application/json", width="stretch", disabled=not comps)
            jf = st.file_uploader("Load a saved job", type=["json"], key=f"job_up_{ss.get('job_ver', 0)}")

            def load_job():
                f = ss.get(f"job_up_{ss.get('job_ver', 0)}")
                try:
                    job = ev.job_from_json(f.getvalue().decode("utf-8"))
                except Exception as e:  # noqa: BLE001
                    ss.job_error = str(e) if isinstance(e, ValueError) and "json" not in str(e).lower() else \
                        "That file isn't a readable saved job."
                    return
                set_subject(job["subject"])
                set_comps(job["comps"])
                ss.adj_base = {c["ref"]: dict(desc=c["description"], reasons="",
                                              **{k: fnum(job["adjustments"].get(c["ref"], {}).get(k)) for k in calcs.ADJ_KEYS},
                                              weight=fnum(job["adjustments"].get(c["ref"], {}).get("weight")),
                                              include=bool(job["adjustments"].get(c["ref"], {}).get("include", True)))
                               for c in job["comps"] if c["ref"] in job["adjustments"]}
                ss.adj_refs = None  # rebuild, keeping these values for matching comps
                ss.adj_current = ss.adj_base
                ss.asset_class = job["asset_class"]
                ss.ov_on = job["adopted_override"] is not None
                ss.ov_val = fnum(job["adopted_override"])
                for k in ("growth_pa", "discount_on", "discount_rate", "anonymise"):
                    if k in job["settings"]:
                        ss[k] = job["settings"][k]
                if calcs.to_date(job["settings"].get("val_date")):
                    ss.val_date = calcs.to_date(job["settings"]["val_date"])
                ss.job_ver = ss.get("job_ver", 0) + 1
                ss.flash = f"Loaded saved job: {len(job['comps'])} comparables."

            st.button("📂 Load job", width="stretch", disabled=jf is None, on_click=load_job)
            if ss.get("job_error"):
                st.error(ss.pop("job_error"))
    note(RICS_REMINDER, "warn")
