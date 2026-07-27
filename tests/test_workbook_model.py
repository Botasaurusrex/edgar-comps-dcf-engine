"""3-statement Model sheet tests: live circular formulas + iterative calc."""

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from edgarval.comps import CompsModel, build_peer
from edgarval.facts import parse_company_facts
from edgarval.marketdata import ManualProvider
from edgarval.threestatement import seed_three_statement
from edgarval.workbook import CompsWorkbook

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


@pytest.fixture
def model_wb(tmp_path):
    facts = parse_company_facts(json.loads(FIXTURE.read_text(encoding="utf-8")))
    target = build_peer("TGT", "Target Co", facts, ManualProvider({"TGT": 50.0}))
    ts = seed_three_statement(target)
    model = CompsModel(target=target, peers=[])
    out = tmp_path / "model.xlsx"
    CompsWorkbook(model, three_stmt=ts).save(out)
    return load_workbook(out)


def test_model_sheet_exists(model_wb):
    assert "Model" in model_wb.sheetnames


def test_iterative_calc_enabled(model_wb):
    # required for the interest<->cash circularity to resolve in Excel
    assert model_wb.calculation.iterate is True
    assert model_wb.calculation.iterateCount >= 1


def test_interest_is_circular_on_average_balances(model_wb):
    ws = model_wb["Model"]
    # interest expense (row 6), first projection column C, references the
    # current-year debt cell (C30) -> which depends on the revolver -> circular
    intexp = ws["C6"].value
    assert isinstance(intexp, str) and intexp.startswith("=")
    assert "C30" in intexp and "B30" in intexp        # average of begin & end debt


def test_balance_check_row_is_a_formula(model_wb):
    ws = model_wb["Model"]
    # balance check row 35: total assets - (L+E)
    chk = ws["C35"].value
    assert chk.startswith("=") and "C26" in chk and "C34" in chk


def test_equity_rolls_net_income(model_wb):
    ws = model_wb["Model"]
    eq = ws["C33"].value            # equity = prior equity + NI - dividends
    assert "B33" in eq and "C10" in eq and "C11" in eq


def test_opening_balance_sheet_links_to_data(model_wb):
    ws = model_wb["Model"]
    assert ws["B20"].value.startswith("=Data!")     # opening cash from Data
    # opening balance check should be present and reference totals
    assert ws["B35"].value.startswith("=")
