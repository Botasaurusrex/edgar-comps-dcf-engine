"""Calendarization engine tests."""

from datetime import date

import pytest

from edgarval.calendarize import (
    Quarter,
    calendarize_ltm,
    common_reference_date,
    latest_quarter,
)
from edgarval.models import Fact


def dur(start, end, val):
    return Fact(tag="Revenues", taxonomy="us-gaap", unit="USD", val=val,
               end=end, start=start, accn="a", form="10-Q", filed=end)


def test_latest_quarter_picks_most_recent_3month_fact():
    facts = [
        dur(date(2024, 1, 1), date(2024, 3, 31), 100.0),   # Q, older
        dur(date(2024, 4, 1), date(2024, 6, 30), 110.0),   # Q, newer
        dur(date(2023, 10, 1), date(2024, 6, 30), 300.0),  # 9M YTD -> not a Q
    ]
    q = latest_quarter(facts)
    assert q.value == 110.0
    assert q.end == date(2024, 6, 30)


def test_latest_quarter_none_when_only_ytd():
    facts = [dur(date(2023, 10, 1), date(2024, 6, 30), 300.0)]  # H1/9M only
    assert latest_quarter(facts) is None


def test_calendarize_extends_forward():
    # LTM 1200 ending Mar 31, latest quarter 300 over ~90d -> ~3.33/day.
    q = Quarter(300.0, date(2024, 1, 1), date(2024, 3, 31))  # 90 days
    adjusted, note = calendarize_ltm(1200.0, date(2024, 3, 31), q, date(2024, 6, 30))
    gap = (date(2024, 6, 30) - date(2024, 3, 31)).days       # 91
    assert adjusted == pytest.approx(1200.0 + (300.0 / 90) * gap)
    assert "extended" in note


def test_calendarize_no_change_at_reference_date():
    q = Quarter(300.0, date(2024, 1, 1), date(2024, 3, 31))
    adjusted, note = calendarize_ltm(1200.0, date(2024, 3, 31), q, date(2024, 3, 31))
    assert adjusted == 1200.0
    assert "already" in note


def test_calendarize_trims_backward():
    q = Quarter(300.0, date(2024, 1, 1), date(2024, 3, 31))
    adjusted, _ = calendarize_ltm(1200.0, date(2024, 6, 30), q, date(2024, 3, 31))
    assert adjusted < 1200.0                     # rolled back in time


def test_calendarize_unadjusted_without_quarter():
    adjusted, note = calendarize_ltm(1200.0, date(2024, 3, 31), None, date(2024, 6, 30))
    assert adjusted == 1200.0
    assert "unadjusted" in note


def test_common_reference_is_latest_end():
    ends = [date(2024, 3, 31), date(2024, 6, 30), date(2023, 12, 31)]
    assert common_reference_date(ends) == date(2024, 6, 30)
