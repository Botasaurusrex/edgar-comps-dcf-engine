"""Service-layer tests using a fake offline client (no network)."""

import json
from pathlib import Path

import pytest

from edgarval.service import run_analysis

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


class FakeClient:
    """Stands in for EdgarClient — returns the committed fixture."""

    def __init__(self):
        self._facts = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def company_tickers(self):
        return {"0": {"cik_str": 1234567, "ticker": "TGT", "title": "Fixture Co"}}

    def submissions(self, cik10):
        return {"sic": "3571", "name": "Fixture Co"}

    def company_facts(self, cik10):
        return self._facts


def test_run_analysis_basic(tmp_path):
    r = run_analysis(FakeClient(), "TGT", price=50.0, dcf=True, three_statement=True,
                     out_dir=str(tmp_path))
    assert r.ticker == "TGT"
    assert r.company == "Fixture Co"
    # financials
    rev = next(f for f in r.view["financials"] if f["concept"] == "revenue")
    assert rev["value"] == pytest.approx(1040)
    # dcf computed (price supplied -> WACC available)
    assert r.view["dcf"]["wacc"] is not None
    assert len(r.view["dcf"]["horizons"]) == 3
    assert r.view["dcf"]["range"]["mean"] > 0
    # 3-statement balances
    for y in r.view["three_statement"]["years"]:
        assert abs(y["balance_error"]) < 1e-2
    # workbook written
    assert Path(r.workbook_path).exists()


def test_run_analysis_without_price_skips_wacc(tmp_path):
    r = run_analysis(FakeClient(), "TGT", price=None, dcf=True, out_dir=str(tmp_path))
    assert r.view["dcf"]["wacc"] is None      # can't weight without market cap
    assert Path(r.workbook_path).exists()      # workbook still builds


def test_unknown_ticker_raises(tmp_path):
    with pytest.raises(KeyError):
        run_analysis(FakeClient(), "NOPE", out_dir=str(tmp_path))


def test_webapp_imports_and_page_is_complete():
    from edgarval import webapp
    assert "<!doctype html>" in webapp.PAGE
    assert "/api/model" in webapp.PAGE
    assert callable(webapp.serve)
