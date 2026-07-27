"""LTM (last-twelve-months) construction tests.

This is where correctness actually lives, so the cases are written first
and spelled out explicitly. Values are chosen so the arithmetic is
obvious by inspection.

Convention for the fixtures below: a September fiscal-year-end company
(Apple-like) for the YTD-stub cases, a December fiscal-year-end company
for the discrete-quarter cases.
"""

from datetime import date

import pytest

from edgarval.models import Confidence, Fact
from edgarval.ltm import compute_ltm


def dur(start: date, end: date, val: float, *, form="10-Q", filed=None) -> Fact:
    return Fact(
        tag="Revenues", taxonomy="us-gaap", unit="USD", val=val,
        end=end, start=start, accn="a", form=form, filed=filed or end,
    )


# --------------------------------------------------------------------------
# Path A — year-to-date stub
# LTM = FY + stub - prior_year_stub
# --------------------------------------------------------------------------

def test_ytd_stub_half_year():
    facts = [
        # FY2023: Oct 2022 -> Sep 2023 (365d)
        dur(date(2022, 10, 1), date(2023, 9, 30), 100.0, form="10-K"),
        # current stub: H1 FY2024, Oct 2023 -> Mar 2024 (~182d, starts at FY start+1)
        dur(date(2023, 10, 1), date(2024, 3, 30), 60.0),
        # prior-year stub: H1 FY2023, Oct 2022 -> Mar 2023
        dur(date(2022, 10, 1), date(2023, 4, 1), 50.0),
    ]
    r = compute_ltm(facts)
    assert r.value == pytest.approx(110.0)   # 100 + 60 - 50
    assert r.method == "ytd_stub"
    assert r.confidence == Confidence.HIGH


def test_ytd_stub_nine_month():
    facts = [
        dur(date(2022, 10, 1), date(2023, 9, 30), 400.0, form="10-K"),
        # 9M stub FY2024: Oct 2023 -> Jun 2024 (~274d)
        dur(date(2023, 10, 1), date(2024, 6, 29), 300.0),
        # prior 9M stub FY2023
        dur(date(2022, 10, 1), date(2023, 7, 1), 280.0),
    ]
    r = compute_ltm(facts)
    assert r.value == pytest.approx(420.0)   # 400 + 300 - 280
    assert r.method == "ytd_stub"


def test_ytd_stub_prefers_latest_stub_when_several_present():
    # A 10-Q history often carries H1 and 9M both; the latest end wins.
    facts = [
        dur(date(2022, 10, 1), date(2023, 9, 30), 100.0, form="10-K"),
        dur(date(2023, 10, 1), date(2024, 3, 30), 60.0),   # H1 stub
        dur(date(2023, 10, 1), date(2024, 6, 29), 95.0),   # 9M stub (later)
        dur(date(2022, 10, 1), date(2023, 4, 1), 50.0),    # prior H1
        dur(date(2022, 10, 1), date(2023, 7, 1), 82.0),    # prior 9M
    ]
    r = compute_ltm(facts)
    # uses the 9M stub: 100 + 95 - 82
    assert r.value == pytest.approx(113.0)
    assert r.method == "ytd_stub"


# --------------------------------------------------------------------------
# Path B — no stub at all: the annual figure *is* the trailing twelve months
# --------------------------------------------------------------------------

def test_fy_only_when_nothing_newer_than_fiscal_year_end():
    facts = [
        dur(date(2022, 10, 1), date(2023, 9, 30), 100.0, form="10-K"),
        # a prior full year, older — must be ignored
        dur(date(2021, 10, 1), date(2022, 9, 30), 90.0, form="10-K"),
    ]
    r = compute_ltm(facts)
    assert r.value == pytest.approx(100.0)
    assert r.method == "fy_only"
    assert r.confidence == Confidence.HIGH


# --------------------------------------------------------------------------
# Path C — discrete quarters only (no YTD durations)
# LTM = FY + sum(new quarters) - sum(prior-year matching quarters)
#     = trailing four quarters
# --------------------------------------------------------------------------

def test_discrete_quarter_fallback():
    facts = [
        # FY2023 (Dec year-end) = 4x25 = 100
        dur(date(2023, 1, 1), date(2023, 12, 31), 100.0, form="10-K"),
        # discrete quarters *after* fy_end
        dur(date(2024, 1, 1), date(2024, 3, 31), 30.0),   # Q1'24
        dur(date(2024, 4, 1), date(2024, 6, 30), 35.0),   # Q2'24
        # prior-year matching quarters
        dur(date(2023, 1, 1), date(2023, 3, 31), 25.0),   # Q1'23
        dur(date(2023, 4, 1), date(2023, 6, 30), 25.0),   # Q2'23
    ]
    r = compute_ltm(facts)
    # 100 + (30+35) - (25+25) = 115
    assert r.value == pytest.approx(115.0)
    assert r.method == "discrete_quarters"
    assert r.confidence == Confidence.MEDIUM


def test_discrete_matches_trailing_four_quarters():
    # Property: the FY-anchored discrete result equals summing the
    # literal trailing four quarters.
    q = {
        ("2023Q3"): dur(date(2023, 7, 1), date(2023, 9, 30), 26.0),
        ("2023Q4"): dur(date(2023, 10, 1), date(2023, 12, 31), 24.0),
        ("2024Q1"): dur(date(2024, 1, 1), date(2024, 3, 31), 30.0),
        ("2024Q2"): dur(date(2024, 4, 1), date(2024, 6, 30), 35.0),
    }
    trailing_four = sum(f.val for f in q.values())  # 115
    facts = [
        dur(date(2023, 1, 1), date(2023, 12, 31), 100.0, form="10-K"),  # FY = 26+24+25+25
        q["2024Q1"], q["2024Q2"],
        dur(date(2023, 1, 1), date(2023, 3, 31), 25.0),  # Q1'23
        dur(date(2023, 4, 1), date(2023, 6, 30), 25.0),  # Q2'23
    ]
    r = compute_ltm(facts)
    assert r.value == pytest.approx(trailing_four)


# --------------------------------------------------------------------------
# Unresolvable — never return a partial number silently
# --------------------------------------------------------------------------

def test_stub_without_prior_year_returns_none_with_reason():
    facts = [
        dur(date(2022, 10, 1), date(2023, 9, 30), 100.0, form="10-K"),
        dur(date(2023, 10, 1), date(2024, 3, 30), 60.0),  # stub, no prior counterpart
    ]
    r = compute_ltm(facts)
    assert r.value is None
    assert r.method == "unresolved"
    assert "prior" in r.reason.lower()


def test_no_full_year_anywhere_returns_none():
    facts = [
        dur(date(2024, 1, 1), date(2024, 3, 31), 30.0),
        dur(date(2024, 4, 1), date(2024, 6, 30), 35.0),
    ]
    r = compute_ltm(facts)
    assert r.value is None
    assert r.method == "unresolved"


def test_instant_facts_are_not_valid_ltm_input():
    inst = Fact(
        tag="Assets", taxonomy="us-gaap", unit="USD", val=1.0,
        end=date(2024, 3, 31), start=None, accn="x", form="10-Q",
        filed=date(2024, 3, 31),
    )
    r = compute_ltm([inst])
    assert r.value is None
    assert r.method == "unresolved"
