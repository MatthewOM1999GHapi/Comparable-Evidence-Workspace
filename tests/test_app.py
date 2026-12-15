"""End-to-end UI tests with Streamlit's AppTest, run fully offline (no API key)."""
import os

import pytest
from streamlit.testing.v1 import AppTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app.py")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def run(at):
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def click(at, text):
    btn = [b for b in at.button if text in b.label]
    assert btn, f"no button containing {text!r}: {[b.label for b in at.button]}"
    btn[0].click()
    return run(at)


def new_app():
    return run(AppTest.from_file(APP, default_timeout=120))


def comps(at):
    return at.session_state["comps_current"]


def test_app_loads_offline_without_exceptions():
    at = new_app()
    assert any("Comparable Evidence Workspace" in m.value for m in at.markdown)
    assert at.session_state["mode"].startswith("Offline")
    assert comps(at) == []


def test_import_synthetic_deal_log_gives_category_a_evidence():
    at = new_app()
    click(at, "SYNTHETIC sample deal log")
    assert any("SYNTHETIC demo data" in m.value for m in at.markdown)
    click(at, "Import 45 deals")
    c = comps(at)
    assert len(c) == 45 and all(x["origin"] == "import" for x in c)
    assert len({x["ref"] for x in c}) == 45


def test_scout_appends_and_does_not_overwrite_existing_evidence():
    at = new_app()
    click(at, "SYNTHETIC sample deal log")
    click(at, "Import 45 deals")
    before = [(x["ref"], x["description"]) for x in comps(at)]
    click(at, "Scout public NI comparables")
    after = comps(at)
    assert [(x["ref"], x["description"]) for x in after[:45]] == before
    scouted = after[45:]
    assert scouted and all(x["origin"] == "scout" and x["basis"] == "Asking / quoting" for x in scouted)
    assert len({x["ref"] for x in after}) == len(after)
    # the scout filled the blank subject with an editable record
    assert at.session_state["subject_current"]["area_sqft"] > 0


def test_replace_mode_replaces_evidence():
    at = new_app()
    click(at, "Scout public NI comparables")
    n_first = len(comps(at))
    at.radio(key="add_mode").set_value("Replace")
    run(at)
    click(at, "Scout public NI comparables")
    assert len(comps(at)) == n_first
    assert [x["ref"] for x in comps(at)] == [f"C{i}" for i in range(1, n_first + 1)]


def test_retail_sample_pack_uses_zone_a_and_itza_helper():
    at = new_app()
    at.selectbox(key="scenario").set_value("Shop unit — Lisburn Road, Belfast BT9 (Zone A)")
    run(at)
    click(at, "Load scenario")
    assert at.session_state["asset_class"] == "Retail"
    assert any("Zone A (ITZA)" in m.value for m in at.markdown)
    assert at.session_state["subject_current"]["itza_sqft"] == 738
    click(at, "Use as subject ITZA")
    assert at.session_state["subject_current"]["itza_sqft"] > 0


def test_adopted_rent_feeds_calculators():
    at = new_app()
    click(at, "Load scenario")  # default scenario: Grade A office
    adopted = at.session_state["_last_adopted"]
    area = at.session_state["subject_current"]["area_sqft"]
    assert adopted and area
    assert at.session_state["k_nr"] == pytest.approx(round(adopted * area, 2))
    assert at.session_state["k_ar"] == pytest.approx(area)
    # override flows through as well
    at.toggle(key="ov_on").set_value(True)
    run(at)
    at.number_input(key="ov_val").set_value(30.0)
    run(at)
    assert at.session_state["k_nr"] == pytest.approx(30.0 * area)


def test_offline_paste_extracts_into_grid():
    at = new_app()
    at.text_area(key="paste_text").set_value(
        "SUBJECT | S1 | Grade A office Belfast | 5,000 | 0 | 0 | 0 | 0 | n/a | Direct | Nov 2026 | 0 | EPC B\n"
        "COMP | C1 | Grade A office Bedford St | 4,000 | 96,000 | 10 | 6 | 0 | Completed letting | Direct | Sep 2026 | 0 | EPC B")
    run(at)
    click(at, "Extract into the grid")
    c = comps(at)
    assert len(c) == 1 and c[0]["origin"] == "ai" and c[0]["headline_rent_pa"] == 96000
    assert at.session_state["subject_current"]["description"] == "Grade A office Belfast"


def test_purge_keeps_api_key():
    at = new_app()
    at.text_input(key="api_key_input").set_value("dummy-key-for-test")
    run(at)
    click(at, "Scout public NI comparables")  # mode is still offline, so no API call is made
    at.radio(key="mode").set_value("Offline (no API key)")
    run(at)
    click(at, "Purge job data")
    assert at.session_state["api_key_input"] == "dummy-key-for-test"
    assert comps(at) == []


def test_valuation_date_changes_categories():
    import datetime as dt
    at = new_app()
    click(at, "SYNTHETIC sample deal log")
    click(at, "Import 45 deals")
    at.date_input(key="val_date").set_value(dt.date(2026, 12, 1))
    run(at)
    n_a_now = sum(1 for m in at.markdown if "Cat A</span>" in m.value)
    at.date_input(key="val_date").set_value(dt.date(2028, 6, 1))
    run(at)
    n_a_later = sum(1 for m in at.markdown if "Cat A</span>" in m.value)
    assert any("As at 01 Jun 2028" in m.value for m in at.markdown)
    assert n_a_now > n_a_later


@pytest.mark.parametrize("name", ["Grade A office — Linen Quarter, Belfast BT2", "Shop unit — Lisburn Road, Belfast BT9 (Zone A)",
                                  "Warehouse — Mallusk, Newtownabbey BT36"])
def test_each_demo_scenario_loads_complete_example(name):
    import datetime as dt
    at = new_app()
    at.selectbox(key="scenario").set_value(name)
    run(at)
    click(at, "Load scenario")
    assert at.session_state["val_date"] == dt.date(2026, 12, 1)
    assert len(comps(at)) >= 10 and at.session_state["subject_current"]["area_sqft"] > 0
    assert at.session_state["_last_adopted"] > 0
    assert any("SYNTHETIC" in m.value for m in at.markdown)


def test_scenario_replaces_previous_evidence():
    at = new_app()
    click(at, "Scout public NI comparables")
    click(at, "Load scenario")
    assert all(c["origin"] in ("import", "scout") for c in comps(at))
    assert len({c["ref"] for c in comps(at)}) == len(comps(at))


def test_paste_example_parses_offline():
    at = new_app()
    click(at, "Load an example")
    click(at, "Extract into the grid")
    assert len(comps(at)) == 3 and {c["basis"] for c in comps(at)} == {"Completed letting", "Agreed terms / under offer", "Asking / quoting"}
