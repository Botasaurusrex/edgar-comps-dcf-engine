"""End-to-end normalization over the synthetic fixture.

Ties together parse -> dedupe -> resolve -> LTM/instant -> derivation with
no network. Asserts the specific normalized outcomes the fixture is built
to produce.
"""

import json
from pathlib import Path

import pytest

from edgarval.facts import parse_company_facts
from edgarval.normalize import normalize

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


@pytest.fixture(scope="module")
def facts():
    return parse_company_facts(json.loads(FIXTURE.read_text(encoding="utf-8")))


def _row(rows, concept):
    return next(r for r in rows if r.concept == concept)


def test_revenue_ltm_uses_preferred_tag_and_as_reported(facts):
    rows, _ = normalize(facts, prefer="as_reported")
    rev = _row(rows, "revenue")
    # 1000 (as-reported FY, not the 1010 restatement) + 560 - 520
    assert rev.value == pytest.approx(1040)
    assert rev.tag == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert rev.method == "ytd_stub"
    assert rev.confidence == "HIGH"
    assert rev.derived is False


def test_restated_preference_changes_fy_component(facts):
    rows, _ = normalize(facts, prefer="restated")
    rev = _row(rows, "revenue")
    # 1010 (restated FY) + 560 - 520
    assert rev.value == pytest.approx(1050)


def test_derived_gross_profit(facts):
    rows, _ = normalize(facts)
    gp = _row(rows, "gross_profit")
    assert gp.value == pytest.approx(1040 - 620)  # 420
    assert gp.derived is True
    assert gp.tag is None


def test_ebitda_always_derived(facts):
    rows, _ = normalize(facts)
    ebitda = _row(rows, "ebitda")
    # operating_income LTM (260) + D&A LTM (85)
    assert ebitda.value == pytest.approx(345)
    assert ebitda.derived is True


def test_capex_discrete_quarter_path(facts):
    rows, _ = normalize(facts)
    capex = _row(rows, "capex")
    assert capex.value == pytest.approx(115)  # 100 + (30+35) - (25+25)
    assert capex.method == "discrete_quarters"
    assert capex.confidence == "MEDIUM"


def test_total_debt_derived_from_components(facts):
    rows, _ = normalize(facts)
    td = _row(rows, "total_debt")
    assert td.value == pytest.approx(600)  # 500 + 100
    assert td.derived is True


def test_instant_takes_latest_balance_sheet_date(facts):
    rows, _ = normalize(facts)
    cash = _row(rows, "cash")
    assert cash.value == pytest.approx(350)      # 2024-03-30, not 2023-09-30
    assert cash.period_end == "2024-03-30"
    assert cash.period_kind == "instant"


def test_interest_fallback_tag_flagged_medium(facts):
    rows, _ = normalize(facts)
    interest = _row(rows, "interest_expense")
    assert interest.tag == "InterestExpenseNonoperating"
    assert interest.confidence == "MEDIUM"      # fallback tag


def test_diluted_shares_fy_only(facts):
    rows, _ = normalize(facts)
    shares = _row(rows, "diluted_shares")
    assert shares.value == pytest.approx(100)
    assert shares.method == "fy_only"
    assert shares.unit == "shares"


def test_net_income_ltm(facts):
    rows, _ = normalize(facts)
    assert _row(rows, "net_income").value == pytest.approx(185)  # 180 + 90 - 85
