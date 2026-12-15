from datetime import date

import pytest

from valuer import calcs

TODAY = date(2026, 12, 1)


# ---------------------------------------------------------------- net effective rent
def test_ner_no_incentives_equals_headline():
    assert calcs.net_effective(100_000, 10, 0, 0, 0) == pytest.approx(100_000)


def test_ner_rent_free_and_contribution_over_full_term():
    # 10 yrs, 6 months free, £20k contribution: (100k * 9.5 - 20k) / 10
    assert calcs.net_effective(100_000, 10, 0, 6, 20_000) == pytest.approx(93_000)


def test_ner_spread_to_first_break_not_expiry():
    with_break = calcs.net_effective(100_000, 10, 5, 6, 0)
    no_break = calcs.net_effective(100_000, 10, 0, 6, 0)
    assert with_break == pytest.approx((100_000 * 4.5) / 5)  # 90,000
    assert no_break == pytest.approx(95_000)
    assert with_break < no_break


def test_term_certain_handles_break_only_and_break_after_expiry():
    assert calcs.term_certain(10, 5) == 5
    assert calcs.term_certain(5, 8) == 5
    assert calcs.term_certain(0, 3) == 3
    assert calcs.term_certain(None, None) == 0


def test_ner_zero_term_returns_headline():
    assert calcs.net_effective(50_000, 0, 0, 6, 0) == 50_000


def test_discounted_ner_matches_straight_line_near_zero_and_is_lower_when_discounted():
    sl = calcs.net_effective(100_000, 5, 0, 12, 10_000)
    near_zero = calcs.net_effective(100_000, 5, 0, 12, 10_000, discount_rate=1e-9)
    disc = calcs.net_effective(100_000, 5, 0, 12, 10_000, discount_rate=7)
    assert near_zero == pytest.approx(sl, rel=1e-6)
    assert disc < sl  # back-loaded rent is worth less once discounted


def test_fnum_handles_nan_and_text():
    assert calcs.fnum(float("nan")) == 0
    assert calcs.fnum("abc") == 0
    assert calcs.fnum("12.5") == 12.5


# ---------------------------------------------------------------- dates & categories
@pytest.mark.parametrize("text,expected", [
    ("Sep 2026", date(2026, 9, 1)), ("Q3 2026", date(2026, 9, 1)), ("2026-03-15", date(2026, 3, 15)),
    ("15/03/2026", date(2026, 3, 15)), ("", None), ("n/a", None)])
def test_to_date(text, expected):
    assert calcs.to_date(text) == expected


def _comp(**kw):
    base = dict(ref="C1", description="Grade A office, Belfast CBD", area_sqft=5000, headline_rent_pa=110_000,
                term_years=10, break_years=0, rent_free_months=6, capital_contribution=0,
                basis="Completed letting", similarity="Direct", date=date(2026, 9, 1), zone_a_psf=0, notes="EPC B")
    base.update(kw)
    return base


def test_rics_categories():
    assert calcs.rics_category(_comp(), TODAY)[0] == "A"
    assert calcs.rics_category(_comp(basis="Asking / quoting"), TODAY)[0] == "B"
    assert calcs.rics_category(_comp(similarity="Adjacent / indirect"), TODAY)[0] == "B"
    assert calcs.rics_category(_comp(date=date(2025, 1, 1)), TODAY)[0] == "B"
    assert calcs.rics_category(_comp(basis="Market commentary"), TODAY)[0] == "C"
    assert calcs.rics_category(_comp(area_sqft=0), TODAY)[0] == "C"


# ---------------------------------------------------------------- adjustments -> adopted rent
def test_suggested_adjustments_quantified():
    subject = dict(description="Grade A office, Linen Quarter Belfast", area_sqft=5000, notes="EPC B")
    s = calcs.suggest_adjustments(subject, _comp(description="Suburban business park office", notes="EPC D",
                                                 area_sqft=12_000, date=date(2025, 6, 1)), 2.0, TODAY)
    assert s["adj_location"] == 5           # suburban comp vs CBD subject
    assert s["adj_spec"] == 5 + 5           # not Grade A (+5) and EPC D vs B (+5)
    assert s["adj_size"] == 5               # materially larger
    assert s["adj_time"] == pytest.approx(3.0)  # 18 months at 2% pa
    assert s["adj_other"] == 0
    asking = calcs.suggest_adjustments(subject, _comp(basis="Asking / quoting"), 2.0, TODAY)
    assert asking["adj_other"] == -7.5
    bg = calcs.suggest_adjustments(subject, _comp(basis="Market commentary"), 2.0, TODAY)
    assert all(bg[k] == 0 for k in calcs.ADJ_KEYS)


def test_adjustments_to_adopted_rent_weighting():
    comps = [_comp(ref="C1", headline_rent_pa=100_000, rent_free_months=0),            # A: £20.00
             _comp(ref="C2", headline_rent_pa=125_000, rent_free_months=0,
                   basis="Asking / quoting"),                                        # B: £25.00
             _comp(ref="C3", basis="Market commentary")]                              # C: excluded
    adj = {"C2": dict(adj_other=-10, weight=1, include=True)}
    rows, za = calcs.analyse(comps, {"area_sqft": 5000}, "Office", adj, today=TODAY)
    assert not za
    r = {x["ref"]: x for x in rows}
    assert r["C1"]["adjusted"] == pytest.approx(20.0)
    assert r["C2"]["adjusted"] == pytest.approx(22.5)
    assert r["C3"]["include"] is False and r["C3"]["weight"] == 0
    ad = calcs.adopted_rent(rows)
    assert ad["value"] == pytest.approx((20 * 3 + 22.5 * 1) / 4)
    assert ad["refs"] == ["C1", "C2"] and ad["n_a"] == 1
    assert "£" in calcs.rationale(ad, rows, {}, "overall", ad["value"], False)


def test_adopted_rent_none_when_everything_excluded():
    rows, _ = calcs.analyse([_comp(basis="Market commentary")], {}, "Office", today=TODAY)
    assert calcs.adopted_rent(rows) is None


# ---------------------------------------------------------------- retail Zone A path
def test_zone_a_path_used_for_retail_with_zone_a_figures():
    comps = [_comp(ref="C1", headline_rent_pa=40_000, area_sqft=1500, zone_a_psf=60, rent_free_months=12,
                   term_years=10),
             _comp(ref="C2", headline_rent_pa=30_000, area_sqft=1500, zone_a_psf=0)]
    rows, za = calcs.analyse(comps, {"area_sqft": 1500}, "Retail", today=TODAY)
    assert za is True
    c1, c2 = rows
    assert c1["base"] == pytest.approx(60 * 0.9)        # Zone A net of 12 months free over 10 years
    assert c2["base"] is None and c2["adjusted"] is None  # overall-only comp drops out of Zone A analysis
    assert calcs.adopted_rent(rows)["value"] == pytest.approx(54.0)
    rows_office, za_office = calcs.analyse(comps, {}, "Office", today=TODAY)
    assert za_office is False and rows_office[0]["base"] == pytest.approx(rows_office[0]["ner_psf"])


def test_itza_halving_back():
    total, zones = calcs.itza(depth_ft=70, frontage_ft=20, zone_depth=20)
    # A 400 + B 400/2 + C 400/4 + remainder 200/8
    assert total == pytest.approx(400 + 200 + 100 + 25)
    assert [z[0] for z in zones] == ["Zone A", "Zone B", "Zone C", "Remainder"]
    shallow, _ = calcs.itza(15, 20)
    assert shallow == pytest.approx(300)


def test_valuation_date_drives_category_and_time_adjustment():
    deal = _comp(date=date(2026, 9, 1))
    assert calcs.rics_category(deal, date(2026, 12, 1))[0] == "A"
    assert calcs.rics_category(deal, date(2027, 12, 1))[0] == "B"   # same deal, a year later as at date
    subject = dict(description="Grade A office", area_sqft=5000)
    assert calcs.suggest_adjustments(subject, deal, 2.0, date(2026, 10, 1))["adj_time"] == 0      # under 6 months
    assert calcs.suggest_adjustments(subject, deal, 2.0, date(2027, 9, 1))["adj_time"] == pytest.approx(2.0)


def test_rationale_states_valuation_date():
    rows, _ = calcs.analyse([_comp()], {"area_sqft": 5000}, "Office", today=TODAY)
    ad = calcs.adopted_rent(rows)
    assert calcs.rationale(ad, rows, {}, "overall", ad["value"], False, as_at=date(2026, 12, 1)).startswith("As at 01 December 2026")
