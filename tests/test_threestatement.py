"""Three-statement engine tests.

The one that matters: the balance sheet balances every projected year. If
the articulation is wrong anywhere, assets stop equalling L+E.
"""

import json
from pathlib import Path

import pytest

from edgarval.comps import build_peer
from edgarval.facts import parse_company_facts
from edgarval.marketdata import ManualProvider
from edgarval.threestatement import (
    ThreeStmtAssumptions,
    project_three_statement,
    seed_three_statement,
)

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


def simple_assumptions(**over) -> ThreeStmtAssumptions:
    base = dict(
        base_revenue=1000.0, growth=0.10, ebit_margin=0.20, tax_rate=0.25,
        da_pct=0.05, capex_pct=0.06, ar_pct=0.10, inv_pct=0.08, ap_pct=0.07,
        cost_of_debt=0.05, cash_yield=0.02, payout=0.0, min_cash=50.0, years=5,
        cash0=100.0, sti0=20.0, ar0=100.0, inv0=80.0, other_ca0=30.0, ppe0=400.0,
        ap0=70.0, other_cl0=40.0, term_debt0=300.0, revolver0=0.0,
        other_ncl0=50.0, equity0=None,
    )
    base.update(over)
    if base["equity0"] is None:
        # make the opening sheet balance: A = cash+sti+ar+inv+other_ca+ppe
        assets = (base["cash0"] + base["sti0"] + base["ar0"] + base["inv0"]
                  + base["other_ca0"] + base["ppe0"])
        liab = base["ap0"] + base["other_cl0"] + base["term_debt0"] + base["other_ncl0"]
        base["equity0"] = assets - liab
    return ThreeStmtAssumptions(**base)


def test_balance_sheet_balances_every_year():
    rows = project_three_statement(simple_assumptions())
    assert len(rows) == 5
    for y in rows:
        assert y.balance_error == pytest.approx(0.0, abs=1e-4), f"year {y.year} off by {y.balance_error}"


def test_balances_with_dividends_and_revolver():
    # high payout + heavy capex forces revolver draws; must still balance
    rows = project_three_statement(simple_assumptions(payout=0.5, capex_pct=0.25, min_cash=150.0))
    for y in rows:
        assert y.balance_error == pytest.approx(0.0, abs=1e-4)


def test_interest_reflects_average_debt_circularity():
    # interest expense must be charged on average debt, so a revolver draw in
    # the year raises interest above cost_of_debt * beginning debt.
    rows = project_three_statement(simple_assumptions(capex_pct=0.40, min_cash=200.0))
    y1 = rows[0]
    assert y1.revolver > 0                       # a draw happened
    begin_only = 0.05 * 300.0
    assert y1.interest_expense > begin_only       # average > beginning-only


def test_retained_earnings_roll_forward():
    rows = project_three_statement(simple_assumptions(payout=0.0))
    # with no dividends, equity increases by exactly net income each year
    prev_eq = simple_assumptions().equity0
    for y in rows:
        assert y.equity == pytest.approx(prev_eq + y.net_income, abs=1e-4)
        prev_eq = y.equity


def test_cash_flow_ties_to_balance_sheet_cash():
    a = simple_assumptions()
    rows = project_three_statement(a)
    prev_cash = a.cash0
    for y in rows:
        net_change = y.cfo + y.cfi + y.cff
        assert y.cash == pytest.approx(prev_cash + net_change, abs=1e-4)
        prev_cash = y.cash


def test_seed_from_fixture_balances():
    facts = parse_company_facts(json.loads(FIXTURE.read_text(encoding="utf-8")))
    target = build_peer("TGT", "Target", facts, ManualProvider({"TGT": 50}))
    a = seed_three_statement(target)
    rows = project_three_statement(a)
    for y in rows:
        assert y.balance_error == pytest.approx(0.0, abs=1e-3)
