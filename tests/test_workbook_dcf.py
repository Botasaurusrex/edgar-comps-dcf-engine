"""DCF/Sensitivity Excel-writer tests — the model must be live formulas.

Verifies the DCF and Sensitivity sheets exist, computed cells are formulas
(not literals), the WACC/UFCF/valuation chain is wired by reference, and
the sensitivity cells depend on their WACC/g axis headers so editing an
axis (or any Inputs assumption) recalculates the grid.
"""

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from edgarval.comps import CompsModel, build_peer
from edgarval.dcf import seed_from_target
from edgarval.facts import parse_company_facts
from edgarval.marketdata import ManualProvider
from edgarval.workbook import CompsWorkbook

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


@pytest.fixture
def dcf_wb(tmp_path):
    facts = parse_company_facts(json.loads(FIXTURE.read_text(encoding="utf-8")))
    provider = ManualProvider({"TGT": 50.0})
    target = build_peer("TGT", "Target Co", facts, provider)
    dcf = seed_from_target(target, market_price=50.0)
    model = CompsModel(target=target, peers=[])   # DCF-only, no Comps sheet
    out = tmp_path / "dcf.xlsx"
    CompsWorkbook(model, dcf=dcf).save(out)
    return load_workbook(out)


def test_dcf_and_sensitivity_sheets_exist(dcf_wb):
    assert "DCF" in dcf_wb.sheetnames
    assert "Sensitivity" in dcf_wb.sheetnames
    # DCF-only build should not create a Comps sheet
    assert "Comps" not in dcf_wb.sheetnames


def test_wacc_is_a_formula_from_capm_and_weights(dcf_wb):
    ws = dcf_wb["DCF"]
    wacc = ws["B14"].value
    assert isinstance(wacc, str) and wacc.startswith("=")
    # references cost of equity (B7) and the weights (B10/B11)
    for ref in ("B7", "B10", "B11", "B12"):
        assert ref in wacc


def test_projection_ufcf_is_formula(dcf_wb):
    ws = dcf_wb["DCF"]
    # UFCF row 26, first projected year in column C
    ufcf = ws["C26"].value
    assert isinstance(ufcf, str) and ufcf.startswith("=")


def test_valuation_grid_has_both_methods_for_three_horizons(dcf_wb):
    ws = dcf_wb["DCF"]
    # header row 32; horizons in col A rows 33-35
    horizons = [ws.cell(row=r, column=1).value for r in (33, 34, 35)]
    assert horizons == [5, 7, 10]
    for r in (33, 34, 35):
        perp_px = ws.cell(row=r, column=4).value   # implied px (perp)
        exit_px = ws.cell(row=r, column=7).value   # implied px (exit)
        assert perp_px.startswith("=") and exit_px.startswith("=")


def test_sensitivity_cells_reference_wacc_axis(dcf_wb):
    ws = dcf_wb["Sensitivity"]
    # grid A price cell B5 must depend on its column's WACC header (B$4)
    cell = ws["B5"].value
    assert isinstance(cell, str) and cell.startswith("=")
    assert "B$4" in cell            # WACC axis header for this column
    assert "$A5" in cell            # g axis header for this row
    assert "SUMPRODUCT" in cell     # closed-form PV of the UFCF stream


def test_no_numeric_literals_in_dcf_computed_region(dcf_wb):
    # The projection + valuation region (rows 19+) must be all formulas/labels,
    # never hardcoded numbers — except the year-index header row (structural axis).
    ws = dcf_wb["DCF"]
    offenders = []
    for row in ws.iter_rows(min_row=19):
        for c in row:
            if isinstance(c.value, (int, float)):
                offenders.append((c.coordinate, c.value))
    # allow the horizon labels in column A of the valuation grid (5/7/10)
    offenders = [o for o in offenders if not (o[0].startswith("A") and o[1] in (5, 7, 10))]
    assert offenders == [], f"hardcoded numbers in DCF: {offenders}"
