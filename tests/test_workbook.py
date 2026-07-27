"""Excel-writer tests: the workbook must be a LIVE model.

The load-bearing assertions:
  * every computed cell on Comps is a formula string (starts with '='),
    never a numeric literal;
  * price inputs are blue, numeric, and editable;
  * the dependency chain price -> equity -> EV -> multiples is wired by
    cell reference, so editing a price in Excel recalculates every multiple;
  * Data value cells carry an audit-trail comment.
"""

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from edgarval.comps import CompsModel, build_peer
from edgarval.facts import parse_company_facts
from edgarval.marketdata import ManualProvider
from edgarval.workbook import CompsWorkbook

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"

# Comps column indices (see workbook._write_comps)
COL = {"Company": 1, "Equity value": 2, "Enterprise value": 8,
       "LTM Revenue": 9, "LTM EBITDA": 10, "LTM Net income": 11,
       "EV / Revenue": 12, "EV / EBITDA": 13, "P / E": 14}
PEER_ROWS = [3, 4, 5]  # target + 2 peers


@pytest.fixture
def workbook_path(tmp_path):
    facts = parse_company_facts(json.loads(FIXTURE.read_text(encoding="utf-8")))
    provider = ManualProvider({"TGT": 50.0, "PEER1": 40.0, "PEER2": 60.0})
    target = build_peer("TGT", "Target Co", facts, provider)
    peer1 = build_peer("PEER1", "Peer One", facts, provider)
    peer2 = build_peer("PEER2", "Peer Two", facts, provider)
    model = CompsModel(target=target, peers=[peer1, peer2])
    out = tmp_path / "comps.xlsx"
    CompsWorkbook(model).save(out)
    return out


def test_all_computed_comps_cells_are_formulas(workbook_path):
    wb = load_workbook(workbook_path)
    ws = wb["Comps"]
    computed = ["Equity value", "Enterprise value",
                "EV / Revenue", "EV / EBITDA", "P / E"]
    for r in PEER_ROWS:
        for name in computed:
            v = ws.cell(row=r, column=COL[name]).value
            assert isinstance(v, str) and v.startswith("="), f"{name} r{r} = {v!r}"


def test_no_numeric_literals_anywhere_on_comps(workbook_path):
    # If any Comps cell is a raw number, a value was hardcoded where a
    # formula belongs — the model would not be live.
    wb = load_workbook(workbook_path)
    ws = wb["Comps"]
    offenders = [
        (c.coordinate, c.value)
        for row in ws.iter_rows()
        for c in row
        if isinstance(c.value, (int, float))
    ]
    assert offenders == [], f"hardcoded numbers on Comps: {offenders}"


def test_price_inputs_are_blue_and_numeric(workbook_path):
    wb = load_workbook(workbook_path)
    ws = wb["Inputs"]
    # find the TGT price cell in column B
    found = False
    for row in ws.iter_rows():
        if row[0].value == "TGT":
            price = row[1]
            assert isinstance(price.value, (int, float))
            assert price.value == 50.0
            assert (price.font.color.rgb or "").endswith("0000FF")
            found = True
    assert found


def test_price_change_propagates_by_reference(workbook_path):
    wb = load_workbook(workbook_path)
    ws = wb["Comps"]
    # equity value references an Inputs price cell...
    eq = ws.cell(row=3, column=COL["Equity value"]).value
    assert "Inputs!" in eq
    # ...EV references the equity cell...
    ev = ws.cell(row=3, column=COL["Enterprise value"]).value
    eq_coord = ws.cell(row=3, column=COL["Equity value"]).coordinate
    assert eq_coord in ev
    # ...and each multiple references the EV cell -> price change flows through.
    ev_coord = ws.cell(row=3, column=COL["Enterprise value"]).coordinate
    for name in ("EV / Revenue", "EV / EBITDA"):
        assert ev_coord in ws.cell(row=3, column=COL[name]).value


def test_median_row_uses_median_over_peers(workbook_path):
    wb = load_workbook(workbook_path)
    ws = wb["Comps"]
    median_row = next(r for r in range(1, ws.max_row + 1)
                      if ws.cell(row=r, column=1).value == "Median")
    f = ws.cell(row=median_row, column=COL["EV / EBITDA"]).value
    assert f.startswith("=MEDIAN(")


def test_data_cells_have_audit_comments(workbook_path):
    wb = load_workbook(workbook_path)
    ws = wb["Data"]
    # find a TGT revenue row and check its value cell has a comment w/ tag
    for row in ws.iter_rows():
        if row[0].value == "TGT" and row[1].value == "revenue":
            value_cell = row[2]
            assert value_cell.comment is not None
            assert "tag:" in value_cell.comment.text
            return
    pytest.fail("no TGT revenue row found on Data")


def test_ev_bridge_is_reversible_sign_convention(workbook_path):
    # EV subtracts cash and ST investments (the (-) columns hold positive
    # links; EV formula must subtract them).
    wb = load_workbook(workbook_path)
    ws = wb["Comps"]
    ev = ws.cell(row=3, column=COL["Enterprise value"]).value
    # cash column is F, ST inv column is G on the sheet
    assert "-F3" in ev and "-G3" in ev
