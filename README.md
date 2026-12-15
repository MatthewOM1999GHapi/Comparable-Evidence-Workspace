# Comparable Evidence Workspace

**From the agency deal log to a defensible adopted rent in minutes.** It's a Streamlit tool for Northern Ireland commercial
property valuers. It gathers letting evidence, grades it into RICS Category A/B/C, quantifies the adjustments and adopts a
rent, then exports a Word note and a live-formula Excel schedule for a RICS Registered Valuer to review.

**Live demo:** _add your Render URL here_. Open it, pick a **Demo scenario** and click **Load scenario**: no API key or
upload is needed. All demo data is **synthetic**.

| Evidence | Analysis & adopted rent | Retail on Zone A |
|---|---|---|
| ![Evidence tab](docs/screenshots/evidence.png) | ![Analysis tab](docs/screenshots/analysis-office.png) | ![Retail Zone A analysis](docs/screenshots/analysis-retail-zone-a.png) |

## What it does

- **Import the agency deal log** (.xlsx / .csv). Completed lettings from your own agency team become Category A evidence.
- **Scout public quoting rents** (Category B). This uses Gemini with Google Search grounding; offline it falls back to clearly labelled synthetic samples. Nothing is scraped.
- **Paste evidence**, such as agent emails or schedules. With a Gemini key the text is extracted into the grid after local redaction.
- **An editable grid** holds the subject and the comparables, with typed columns. Every comparable shows its origin: Import, Scout, AI paste, Sample pack or Manual.
- **RICS Category A/B/C tagging**, net effective rents and **quantified % adjustments** per comparable (location, specification/EPC, size, time, other).
- **A weighted adopted rent** with a valuer override and an auto-written rationale. It feeds the NER and yield calculators.
- **Retail Zone A / ITZA** analysis, with a zoning helper that halves back.
- **Exports:** a Word note (*Comparable Evidence Schedule & Rental Analysis*) and an Excel comp schedule with live formulas. Confidential comps can be anonymised.
- **Save / load a job** as JSON.
- **A valuation (as at) date.** Category A status, time adjustments and the exports are all measured from it, so retrospective valuations work.
- **Three one-click demo scenarios**, all synthetic:
  - a Grade A office in the Linen Quarter;
  - a Lisburn Road shop analysed on Zone A;
  - a Mallusk warehouse.

> Everything here is preliminary analysis. A RICS Registered Valuer must verify all evidence, measurements and
> adjustments before use in any valuation.

## Run it

```bash
pip install -r requirements.txt
```

```bash
streamlit run app.py
```

The app works fully **offline**, with no API key: import, analysis, adjustments, exports and save/load all run locally.
The scout then shows synthetic sample listings, labelled as such, and evidence pasting accepts the pipe format shown in the app.

### Gemini (optional)

Live scouting and free-text extraction need a Google Gemini API key. Any one of these works:

- set an environment variable: `export GEMINI_API_KEY=...`
- add `GEMINI_API_KEY = "..."` to `.streamlit/secrets.toml` (git-ignored)
- paste it into the sidebar; it's held for the session only

`GEMINI_MODEL` can name a preferred model. The app tries the model chain in order and moves to the next model **only**
when a model is not found or is overloaded. An invalid or unauthorised key stops at once with a plain-English message.

Pasted text is **redacted locally** before any API call: company names, postcodes and street addresses are masked.

### Deploying (e.g. Render)

- Build command: `pip install -r requirements.txt`
- Start command: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
- Set `GEMINI_API_KEY` as an environment variable if you want live AI features.

## Deal-log import format

Download the **blank deal-log template** from the Import tab, or upload any .xlsx or .csv with one deal per row; for workbooks, the widest sheet that isn't a README is used. Headers are matched
automatically using the synonyms below, and any column can be re-mapped by hand in **Column mapping**.
**Required:** address, area and rent.

| Field | Recognised headers (examples) | Notes |
|---|---|---|
| Address / property * | Address, Property, Property Address, Premises, Location | |
| Town / city | Town, City, Postcode | Appended to the address |
| Sub-market | Sub-market, District, Estate, Scheme | Pick the subject's sub-market. Deals there are **Direct**, the rest **Adjacent** |
| Use / type | Use, Use Class, Property Type, Sector | Filter which uses to import |
| Tenant / occupier | Tenant, Occupier, Lessee | Removed in anonymised exports |
| Area (sq ft) * | Area, Size, Sq Ft, NIA, GIA, Floor Area | |
| Headline rent £ pa * | Rent, Rent pa, Annual Rent, Passing Rent, Rent per annum | |
| Term (years) | Term, Lease Term, Lease Length | |
| First break (year) | Break, Tenant Break, Break Option | Incentives are spread to the break |
| Rent-free (months) | Rent Free, RF, Rent Free Period | |
| Capital contribution £ | Capital Contribution, Landlord Contribution, Cap Con | |
| Deal status / basis | Status, Deal Status, Basis, Stage | Completed / Signed → completed letting; Agreed / Heads / Under offer → agreed terms; Quoting / Asking / To let → asking; Commentary → market commentary |
| Similarity | Similarity, Comparability | If absent, set from the sub-market (above), or Direct |
| Date | Date, Completion Date, Deal Date, Quote Date | Excel dates, `2026-09-01`, `01/09/2026`, `Sep 2026` and `Q3 2026` all work |
| Zone A £/sq ft | Zone A, ZA, Zone A Rate | Switches retail analysis to Zone A |
| EPC / Eaves (m) | EPC, EPC Rating / Eaves, Eaves Height | Feed the specification suggestions |
| Source / agent | Source, Agent, Agency | Defaults to "Internal deal log" |
| Confidential? | Confidential, Private | Yes/Y/True/1/x |
| Notes | Notes, Comments, Remarks, Spec | |

### Synthetic sample data

`samples/belfast_deal_log_SYNTHETIC.xlsx` (and the `.csv` copy) hold **45 FICTIONAL deals** for 2025–26:
- Belfast CBD offices, Weavers Court and other suburban offices, and a Derry~Londonderry office;
- Mallusk, Antrim, Carrickfergus and Newry industrial;
- Lisburn Road, Belfast city centre, Lisburn, Bangor, Newry and Derry~Londonderry retail with Zone A;
- a market-commentary row for each demo sub-market.

The offline scout draws on a separate set of synthetic quoting listings across NI, ranked by the location and size typed.

They include rent-free periods, capital contributions, breaks, quoting vs agreed vs completed deals and confidential flags.
Street names are real places, but **no row describes a real transaction, tenant or confidential term**. Occupiers are
"Synthetic Occupier NN Ltd". The headers deliberately differ from the app's field names to show the mapping step.
`samples/make_sample_deal_log.py` regenerates the files.

## Method

- **Net effective rent:** a single function, `valuer.calcs.net_effective`, is used everywhere. Rent-free periods and capital contributions are spread over the **term certain to the first break**:
  `NER = (rent × (T − rent-free years) − contribution) / T`.
  An optional sidebar toggle discounts the rent stream monthly in advance at a chosen rate and annuitises it back over T. At 0% the discounted figure equals the straight-line one.
- **RICS hierarchy** (ages measured at the valuation date):
  - **A** = completed, direct, no more than 12 months old.
  - **B** = asking / agreed / historic / indirect.
  - **C** = market commentary or no transaction detail.
- **Adjustments** are percentages of the comparable towards the subject, and adjusted rate = base × (1 + Σ adj / 100). Suggestions are pre-filled and must be reviewed:
  - location / pitch: ±5%;
  - Grade A: ±5%;
  - EPC: 2.5% per band;
  - eaves: 2.5% per metre;
  - size (quantum): ±5% when the area ratio is above 1.5 or below 0.67;
  - time: growth % pa × age;
  - asking rents: −7.5%;
  - Gemini location/spec hints, when present.
- **Weights:** A = 3, B = 1, C = 0 (excluded) by default, editable per comparable. The adopted rent is the weighted mean of the adjusted rates, and a valuer can override it.
- **Retail:** when any comparable has a Zone A rate, the analysis runs on **Zone A net effective** (Zone A × NER / headline), and the rent is Zone A × subject ITZA. The ITZA helper halves back: A × 1, B × ½, C × ¼, remainder × ⅛, over a configurable zone depth.
- **Calculators:** the adopted rent prefills the NER and yield calculators, and you can still edit them. Purchaser's costs feed the residential yield and residual helpers.

## Exports

- **Word**: the *Comparable Evidence Schedule & Rental Analysis* note. It contains:
  - subject;
  - evidence table with A/B/C tags;
  - adjustment detail;
  - adopted rent and rationale;
  - alerts and market flags;
  - Registered Valuer checklist;
  - RICS caveat.
- **Excel**: the comp schedule with live formulas for term certain, NER (straight-line or discounted via `Settings!B2`), Zone A NER, total adjustment, adjusted rate, weighting and the adopted rent.
- **Anonymise confidential comps** (on by default): addresses are generalised to street/area, and occupier and notes are removed.

## Tests

```bash
pip install -r requirements-dev.txt
```

```bash
pytest -q
```

The tests run offline. There are unit tests for:
- NER with and without breaks, and the discounted variant;
- adjustments → adopted rent;
- the Zone A path and ITZA;
- deal-log import with mismatched headers;
- append and renumbering;
- save/load round trip;
- Word and Excel builds;
- Gemini error handling.

`streamlit.testing.v1.AppTest` flows cover:
- app load;
- deal-log import;
- scout append without overwriting;
- replace mode;
- the retail pack and ITZA;
- adopted rent → calculators;
- offline paste;
- purge keeping the API key.

## Project layout

```
app.py                 Streamlit UI (design system, redaction, Gemini calls, tabs)
valuer/calcs.py        NER, RICS categories, adjustment suggestions, adopted rent, ITZA, alerts
valuer/evidence.py     grid schema, converters, append/renumber, deal-log import, anonymise, job JSON
valuer/exports.py      Word and Excel builders
valuer/ai.py           Gemini error classification and model fallback
samples/               SYNTHETIC deal log + generator
tests/                 pytest + AppTest suite
```

## 5-minute demo script
1. **Frame it (30 s).** "Valuers spend hours assembling comparables from deal logs, agents and listings. This puts them in one
   RICS-graded grid and gets to a defensible adopted rent." Point out the governance chips: redaction, NI context, Red Book.
2. **Load a worked example (30 s).** On **Evidence**, choose *Grade A office — Linen Quarter* and click **Load scenario**. The
   subject, 16 synthetic comparables and the valuation date (1 Dec 2026) load in one click.
3. **Deal log → Category A (1 min).** Show the grid's Origin column: *Import* rows came from the deal log, and *Scout* rows are quoting rents.
   Under **Import deal log**:
   - click **Use the SYNTHETIC sample deal log**;
   - open **Column mapping** to show that headers like "Rent (£ per annum)" were matched automatically;
   - show the use filter and the sub-market picker (*Belfast CBD* = Direct).
   - Line: "Your agency team's completed lettings become Category A evidence." Mention the blank template download.
4. **Category B scout (30 s).** Type *Lisburn* and click **Scout**. The listings are **added**, not replacing the evidence, and their refs
   continue the numbering. Note the Category B governance banner.
5. **Analysis (1 min 30 s).** Open **Analysis & adopted rent**.
   - Walk through the KPIs, the evidence-mix donut and the adjusted £/sq ft chart.
   - Edit one adjustment and watch the adopted rate and rationale update.
   - Move the **valuation date** a year forward: deals drop from Category A to B and the time adjustments change.
   - Show the matrix and a comparable's detail (incentives spread to the break).
6. **Retail (30 s).** Load the *Lisburn Road* scenario. The analysis switches to Zone A, with the ITZA worked out by halving back.
7. **Outputs (45 s).** On **Export & save**, download the **Word** note and the **Excel** schedule, and open them.
   - Point out the anonymised confidential deals, and the live formulas in Excel (change a weight and the adopted rent recalculates).
   - **Save job** to JSON.
8. **Close (10 s).** "Offline-first, nothing scraped, nothing leaves the machine without redaction, and every figure is
   tagged for Registered Valuer sign-off."
