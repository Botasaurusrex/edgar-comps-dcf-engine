"""Deduplication tests: the same (tag, unit, start, end) reported across
several filings must collapse to one, per the as_reported/restated rule.
"""

from datetime import date

from edgarval.dedup import dedupe
from edgarval.models import Fact


def fact(val, filed, form="10-Q", accn="a", start=date(2023, 1, 1), end=date(2023, 3, 31)):
    return Fact(
        tag="Revenues", taxonomy="us-gaap", unit="USD", val=val,
        end=end, start=start, accn=accn, form=form, filed=filed,
    )


def test_as_reported_keeps_earliest_filing():
    facts = [
        fact(100.0, date(2023, 5, 1), accn="orig"),    # original 10-Q
        fact(105.0, date(2024, 2, 1), form="10-K", accn="restate"),  # restated in next 10-K
    ]
    kept = dedupe(facts, prefer="as_reported")
    assert len(kept) == 1
    assert kept[0].val == 100.0
    assert kept[0].accn == "orig"


def test_restated_keeps_latest_filing():
    facts = [
        fact(100.0, date(2023, 5, 1), accn="orig"),
        fact(105.0, date(2024, 2, 1), form="10-K", accn="restate"),
    ]
    kept = dedupe(facts, prefer="restated")
    assert len(kept) == 1
    assert kept[0].val == 105.0
    assert kept[0].accn == "restate"


def test_form_tiebreak_prefers_canonical_over_amendment():
    # Same filing date; a 10-Q/A amendment and the original 10-Q.
    facts = [
        fact(100.0, date(2023, 5, 1), form="10-Q", accn="canon"),
        fact(999.0, date(2023, 5, 1), form="10-Q/A", accn="amend"),
    ]
    kept = dedupe(facts, prefer="as_reported")
    assert len(kept) == 1
    assert kept[0].accn == "canon"


def test_distinct_periods_are_not_merged():
    facts = [
        fact(100.0, date(2023, 5, 1), start=date(2023, 1, 1), end=date(2023, 3, 31)),
        fact(110.0, date(2023, 8, 1), start=date(2023, 4, 1), end=date(2023, 6, 30)),
    ]
    kept = dedupe(facts)
    assert len(kept) == 2


def test_comparative_reprints_collapse():
    # A prior quarter re-printed as a comparative column in three later
    # filings -> still one surviving fact.
    p = dict(start=date(2022, 1, 1), end=date(2022, 3, 31))
    facts = [
        fact(50.0, date(2022, 5, 1), accn="q1-2022", **p),
        fact(50.0, date(2023, 5, 1), accn="q1-2023-comparative", **p),
        fact(50.0, date(2024, 5, 1), accn="q1-2024-comparative", **p),
    ]
    kept = dedupe(facts, prefer="as_reported")
    assert len(kept) == 1
    assert kept[0].accn == "q1-2022"
