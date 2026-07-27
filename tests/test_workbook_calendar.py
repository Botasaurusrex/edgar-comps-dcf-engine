"""Calendar sheet tests: live calendarization + rewired Comps multiples."""

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from edgarval.comps import CompsModel, build_peer
from edgarval.facts import parse_company_facts
from edgarval.marketdata import ManualProvider
from edgarval.workbook import CompsWorkbook

FIXTURE = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


@pytest.fixture
def cal_wb(tmp_path):
    facts = parse_company_facts(json.loads(FIXTURE.read_text(encoding="utf-8")))
    prov = ManualProvider({"TGT": 50.0, "PEER1": 40.0})
    target = build_peer("TGT", "Target", facts, prov)
    peer = build_peer("PEER1", "Peer", facts, prov)
    model = CompsModel(target=target, peers=[peer])
    out = tmp_path / "cal.xlsx"
    CompsWorkbook(model, calendarize=True).save(out)
    return load_workbook(out)


def test_calendar_sheet_exists_with_reference_date(cal_wb):
    assert "Calendar" in cal_wb.sheetnames
    ws = cal_wb["Calendar"]
    assert ws["A2"].value == "Reference date"
    assert ws["B2"].value is not None          # a seeded reference date


def test_calendarized_cell_is_prorata_formula(cal_wb):
    ws = cal_wb["Calendar"]
    # first data row 5, calendarized column G: raw + (qtr/qtr_days)*(ref - end)
    g5 = ws["G5"].value
    assert isinstance(g5, str) and g5.startswith("=")
    # either the pro-rata formula (references reference date $B$2) or the
    # unadjusted fallback (=C5) when no quarter exists
    assert "$B$2" in g5 or g5 == "=C5"


def test_comps_multiples_reference_calendar_when_enabled(cal_wb):
    ws = cal_wb["Comps"]
    # LTM Revenue column (9); with calendarization on it links to Calendar
    rev_link = ws.cell(row=3, column=9).value
    assert "Calendar!" in rev_link


def test_fixture_revenue_unadjusted_without_standalone_quarter(cal_wb):
    # the fixture reports revenue as YTD stubs (no 3-month facts), so
    # calendarization must leave it unadjusted rather than invent a run-rate
    ws = cal_wb["Calendar"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == "TGT" and ws.cell(r, 2).value == "Revenue":
            cell = ws.cell(r, 7)
            assert cell.value == f"=C{r}"          # unadjusted fallback
            assert cell.comment is not None and "unadjusted" in cell.comment.text
            return
    pytest.fail("no TGT Revenue row on Calendar")
