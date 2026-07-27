"""Period-classification tests. Boundaries are the whole point here —
an off-by-one on a band edge silently misclassifies a real filing.
"""

from datetime import date

import pytest

from edgarval.models import Fact, PeriodKind
from edgarval.periods import classify, classify_days


@pytest.mark.parametrize(
    "days, expected",
    [
        # --- FY band [350, 380] ---
        (365, PeriodKind.FY),
        (350, PeriodKind.FY),   # lower edge, inclusive
        (380, PeriodKind.FY),   # upper edge, inclusive
        (371, PeriodKind.FY),   # 53-week year
        (349, PeriodKind.OTHER),  # just below
        (381, PeriodKind.OTHER),  # just above
        # --- 9M band [260, 285] ---
        (273, PeriodKind.NM),
        (260, PeriodKind.NM),
        (285, PeriodKind.NM),
        (259, PeriodKind.OTHER),
        (286, PeriodKind.OTHER),
        # --- H1 band [170, 195] ---
        (182, PeriodKind.H1),
        (170, PeriodKind.H1),
        (195, PeriodKind.H1),
        (169, PeriodKind.OTHER),
        (196, PeriodKind.OTHER),
        # --- Q band [80, 100] ---
        (91, PeriodKind.Q),
        (80, PeriodKind.Q),
        (100, PeriodKind.Q),
        (79, PeriodKind.OTHER),
        (101, PeriodKind.OTHER),
        # --- gaps between bands and extremes ---
        (0, PeriodKind.OTHER),
        (45, PeriodKind.OTHER),   # stub transition period
        (130, PeriodKind.OTHER),  # between Q and H1
        (500, PeriodKind.OTHER),
    ],
)
def test_classify_days_bands(days, expected):
    assert classify_days(days) == expected


def _dur(start: date, end: date) -> Fact:
    return Fact(
        tag="Revenues", taxonomy="us-gaap", unit="USD", val=1.0,
        end=end, start=start, accn="x", form="10-Q", filed=end,
    )


def test_classify_uses_actual_calendar_gap():
    # 2023-10-01 .. 2024-09-30 is 365 days -> FY, regardless of fy/fp.
    f = _dur(date(2023, 10, 1), date(2024, 9, 30))
    assert classify(f) == PeriodKind.FY


def test_classify_quarter_from_real_dates():
    f = _dur(date(2024, 1, 1), date(2024, 3, 31))  # 90 days
    assert classify(f) == PeriodKind.Q


def test_classify_rejects_instant_fact():
    inst = Fact(
        tag="Assets", taxonomy="us-gaap", unit="USD", val=1.0,
        end=date(2024, 3, 31), start=None, accn="x", form="10-Q",
        filed=date(2024, 3, 31),
    )
    with pytest.raises(ValueError):
        classify(inst)
