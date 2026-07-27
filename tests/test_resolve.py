"""Tag-resolution tests: preferred tag wins; fallback is flagged, never
silent; a missing concept resolves to None with LOW confidence.
"""

from datetime import date

from edgarval.facts import index_by_tag
from edgarval.models import Confidence, Fact
from edgarval.resolve import resolve_concept

REVENUE_CANDIDATES = [
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
]


def rev(tag, val):
    return Fact(
        tag=tag, taxonomy="us-gaap", unit="USD", val=val,
        end=date(2023, 12, 31), start=date(2023, 1, 1), accn="a",
        form="10-K", filed=date(2024, 2, 1),
    )


def test_prefers_top_candidate_high_confidence():
    facts = [rev("RevenueFromContractWithCustomerExcludingAssessedTax", 100.0),
             rev("Revenues", 999.0)]
    r = resolve_concept("revenue", REVENUE_CANDIDATES, index_by_tag(facts))
    assert r.tag == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert r.confidence == Confidence.HIGH
    assert r.fallback_rank == 0


def test_falls_back_and_flags_medium_confidence():
    # Preferred tag absent; only the #1 fallback is present.
    facts = [rev("Revenues", 100.0)]
    r = resolve_concept("revenue", REVENUE_CANDIDATES, index_by_tag(facts))
    assert r.tag == "Revenues"
    assert r.confidence == Confidence.MEDIUM
    assert r.fallback_rank == 1
    assert "fell back" in r.reason


def test_unresolved_when_no_candidate_present():
    facts = [rev("SomeCustomExtensionTag", 100.0)]
    r = resolve_concept("revenue", REVENUE_CANDIDATES, index_by_tag(facts))
    assert r.tag is None
    assert r.confidence == Confidence.LOW
    assert r.facts == []


def rev_at(tag, val, end, start):
    return Fact(tag=tag, taxonomy="us-gaap", unit="USD", val=val, end=end,
                start=start, accn="a", form="10-K", filed=end)


def test_skips_stale_top_tag_for_current_lower_tag():
    # Real NVDA pattern: preferred tag stopped in 2022, current data under a
    # lower-priority tag. Recency-aware resolution must pick the current one.
    facts = [
        rev_at("RevenueFromContractWithCustomerExcludingAssessedTax", 27_000,
               date(2022, 1, 30), date(2021, 2, 1)),
        rev_at("SalesRevenueNet", 148_000, date(2026, 4, 26), date(2025, 4, 28)),
    ]
    r = resolve_concept("revenue", REVENUE_CANDIDATES, index_by_tag(facts))
    assert r.tag == "SalesRevenueNet"
    assert r.confidence == Confidence.MEDIUM
    assert "stale" in r.reason.lower()
    assert r.facts[0].val == 148_000  # the current series, not the 2022 stub


def test_keeps_top_tag_when_it_is_current():
    # Both current -> priority wins, HIGH confidence, no recency override.
    facts = [
        rev_at("RevenueFromContractWithCustomerExcludingAssessedTax", 100,
               date(2026, 3, 31), date(2025, 4, 1)),
        rev_at("Revenues", 999, date(2026, 3, 31), date(2025, 4, 1)),
    ]
    r = resolve_concept("revenue", REVENUE_CANDIDATES, index_by_tag(facts))
    assert r.tag == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert r.confidence == Confidence.HIGH


def test_does_not_merge_two_tags():
    # Both preferred and fallback present -> only the preferred series is
    # returned; the fallback facts are not concatenated in.
    facts = [rev("RevenueFromContractWithCustomerExcludingAssessedTax", 100.0),
             rev("Revenues", 999.0)]
    r = resolve_concept("revenue", REVENUE_CANDIDATES, index_by_tag(facts))
    assert all(f.tag == "RevenueFromContractWithCustomerExcludingAssessedTax" for f in r.facts)
    assert len(r.facts) == 1
