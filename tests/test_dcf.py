"""DCF engine tests — the math, hand-verified.

The Excel formulas in workbook.py mirror this engine; getting the numbers
right here is how we know the live model is right (openpyxl can't evaluate
formulas).
"""

import json
from pathlib import Path

import pytest

from edgarval.comps import build_peer
from edgarval.dcf import DcfAssumptions, project, seed_from_target, value
from edgarval.facts import parse_company_facts
from edgarval.marketdata import ManualProvider

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


def flat_case(**over) -> DcfAssumptions:
    """A zero-growth, zero-NWC case with hand-computable UFCF = 150/yr."""
    base = dict(
        base_revenue=1000.0, growth=0.0, ebit_margin=0.20, tax_rate=0.25,
        da_pct=0.10, capex_pct=0.10, nwc_pct=0.0,
        rf=0.045, erp=0.05, beta=1.0, cost_of_debt=0.05,
        terminal_g=0.02, exit_multiple=6.375, midyear=False,
        shares=100.0, market_price=None,
        total_debt=0.0, preferred=0.0, nci=0.0, cash=0.0, sti=0.0,
        subtract_sti=True,
    )
    base.update(over)
    return DcfAssumptions(**base)


def test_projection_flat_case():
    a = flat_case()
    proj = project(a, 5)
    for p in proj:
        assert p.revenue == pytest.approx(1000.0)
        assert p.ebit == pytest.approx(200.0)
        assert p.nopat == pytest.approx(150.0)   # 200 * (1 - 0.25)
        assert p.ufcf == pytest.approx(150.0)    # 150 + 100 - 100 - 0
        assert p.ebitda == pytest.approx(300.0)  # 200 + 100


def test_hand_computed_perpetuity():
    a = flat_case()
    v = value(a, horizon=5, method="perpetuity", wacc=0.10)
    # PV of 150/yr for 5 yrs at 10% (end-of-year) = 568.618
    assert v.pv_explicit == pytest.approx(568.618, abs=0.05)
    # TV = 150*1.02/(0.10-0.02) = 1912.5 ; PV = /1.1^5
    assert v.terminal_value == pytest.approx(1912.5, abs=0.1)
    assert v.enterprise_value == pytest.approx(568.618 + 1912.5 / 1.1 ** 5, abs=0.1)
    assert v.implied_price == pytest.approx(v.equity_value / 100.0)
    # implied exit multiple cross-check = TV / EBITDA5
    assert v.cross_check == pytest.approx(1912.5 / 300.0, abs=0.01)  # 6.375


def test_methods_reconcile_at_implied_multiple():
    # Exit multiple set to the perpetuity method's implied exit multiple ->
    # both methods must give the same price, and implied g == terminal g.
    a = flat_case(exit_multiple=6.375)
    p = value(a, 5, "perpetuity", wacc=0.10)
    e = value(a, 5, "exit", wacc=0.10)
    assert e.implied_price == pytest.approx(p.implied_price, abs=0.01)
    assert e.cross_check == pytest.approx(a.terminal_g, abs=1e-6)  # implied g


def test_higher_wacc_lowers_price():
    a = flat_case()
    lo = value(a, 5, "perpetuity", wacc=0.09)
    hi = value(a, 5, "perpetuity", wacc=0.12)
    assert hi.implied_price < lo.implied_price


def test_perpetuity_requires_wacc_above_g():
    a = flat_case(terminal_g=0.11)
    with pytest.raises(ValueError):
        value(a, 5, "perpetuity", wacc=0.10)


def test_midyear_raises_pv_vs_year_end():
    end = value(flat_case(midyear=False), 5, "perpetuity", wacc=0.10)
    mid = value(flat_case(midyear=True), 5, "perpetuity", wacc=0.10)
    assert mid.implied_price > end.implied_price  # cash arrives sooner


def test_net_debt_bridge_reduces_equity():
    no_debt = value(flat_case(), 5, "perpetuity", wacc=0.10)
    with_debt = value(flat_case(total_debt=500.0, cash=100.0), 5, "perpetuity", wacc=0.10)
    # net debt 400 lowers equity by exactly 400
    assert with_debt.equity_value == pytest.approx(no_debt.equity_value - 400.0, abs=0.01)


def test_wacc_from_capital_structure():
    a = flat_case(market_price=10.0, total_debt=250.0)  # E = 10*100 = 1000, D = 250
    # coe = 0.045 + 1.0*0.05 = 0.095 ; wacc = (1000/1250)*0.095 + (250/1250)*0.05*0.75
    expected = (1000 / 1250) * 0.095 + (250 / 1250) * 0.05 * (1 - 0.25)
    assert a.wacc() == pytest.approx(expected)


def test_seed_from_fixture_derives_ratios():
    facts = parse_company_facts(json.loads(FIXTURE.read_text(encoding="utf-8")))
    target = build_peer("TGT", "Target", facts, ManualProvider({"TGT": 50}))
    a = seed_from_target(target, market_price=50.0)
    assert a.ebit_margin == pytest.approx(260 / 1040)   # operating income / revenue LTM
    assert a.da_pct == pytest.approx(85 / 1040)
    assert a.capex_pct == pytest.approx(115 / 1040)
    # fixture has no tax_expense/pretax -> default 21% with a warning
    assert a.tax_rate == pytest.approx(0.21)
    assert any("tax rate" in w for w in a.warnings)
