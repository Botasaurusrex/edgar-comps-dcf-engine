"""Generator for tests/fixtures/companyfacts_synthetic.json.

Run once to (re)create the committed fixture. Kept in the repo so the
fixture's construction is auditable rather than a wall of opaque JSON.

Company: "Fixture Co", September fiscal year-end (fy_end = Sep 30).
Exercises: competing revenue tags, duplicate/restated facts filed on
different dates, YTD stubs, discrete-quarter-only reporting (capex), a
fallback tag (interest), and a missing tag requiring derivation (gross
profit; plus always-derived EBITDA and total debt).
"""

import json
from pathlib import Path

OUT = Path(__file__).parent / "fixtures" / "companyfacts_synthetic.json"


def dur(start, end, val, accn, filed, form="10-Q", fy=2024, fp="Q2"):
    return {"start": start, "end": end, "val": val, "accn": accn,
            "fy": fy, "fp": fp, "form": form, "filed": filed}


def inst(end, val, accn, filed, form="10-Q", fy=2024, fp="Q2"):
    return {"end": end, "val": val, "accn": accn, "fy": fy, "fp": fp,
            "form": form, "filed": filed}


def usd(entries):
    return {"units": {"USD": entries}}


def shares(entries):
    return {"units": {"shares": entries}}


# --- revenue: preferred tag present, plus a competing fallback tag ------
# FY2023 has an original (1000, filed 2023-11) and a restatement (1010,
# filed 2024-11). as_reported keeps 1000; restated keeps 1010.
rev_pref = [
    dur("2022-10-01", "2023-09-30", 1000, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
    dur("2022-10-01", "2023-09-30", 1010, "0000-FY24-restate", "2024-11-01", "10-K", 2024, "FY"),
    dur("2023-10-01", "2024-03-30", 560, "0000-Q2-24", "2024-05-01", "10-Q", 2024, "Q2"),   # H1 FY24 stub
    dur("2022-10-01", "2023-04-01", 520, "0000-Q2-23", "2023-05-01", "10-Q", 2023, "Q2"),   # prior H1
    # a comparative reprint of the prior H1 in a later filing (dup, earliest wins)
    dur("2022-10-01", "2023-04-01", 520, "0000-Q2-24-comp", "2024-05-01", "10-Q", 2024, "Q2"),
]
rev_fallback = [  # "Revenues" — must be ignored because the preferred tag resolves
    dur("2022-10-01", "2023-09-30", 9999, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
]

cost = [
    dur("2022-10-01", "2023-09-30", 600, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
    dur("2023-10-01", "2024-03-30", 340, "0000-Q2-24", "2024-05-01", "10-Q", 2024, "Q2"),
    dur("2022-10-01", "2023-04-01", 320, "0000-Q2-23", "2023-05-01", "10-Q", 2023, "Q2"),
]
oper = [
    dur("2022-10-01", "2023-09-30", 250, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
    dur("2023-10-01", "2024-03-30", 130, "0000-Q2-24", "2024-05-01", "10-Q", 2024, "Q2"),
    dur("2022-10-01", "2023-04-01", 120, "0000-Q2-23", "2023-05-01", "10-Q", 2023, "Q2"),
]
da = [  # cash-flow D&A
    dur("2022-10-01", "2023-09-30", 80, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
    dur("2023-10-01", "2024-03-30", 45, "0000-Q2-24", "2024-05-01", "10-Q", 2024, "Q2"),
    dur("2022-10-01", "2023-04-01", 40, "0000-Q2-23", "2023-05-01", "10-Q", 2023, "Q2"),
]
ni = [
    dur("2022-10-01", "2023-09-30", 180, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
    dur("2023-10-01", "2024-03-30", 90, "0000-Q2-24", "2024-05-01", "10-Q", 2024, "Q2"),
    dur("2022-10-01", "2023-04-01", 85, "0000-Q2-23", "2023-05-01", "10-Q", 2023, "Q2"),
]
# capex: discrete quarters only (no YTD stub) -> discrete-quarter path
capex = [
    dur("2022-10-01", "2023-09-30", 100, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
    dur("2023-10-01", "2023-12-31", 30, "0000-Q1-24", "2024-02-01", "10-Q", 2024, "Q1"),
    dur("2024-01-01", "2024-03-30", 35, "0000-Q2-24", "2024-05-01", "10-Q", 2024, "Q2"),
    dur("2022-10-01", "2022-12-31", 25, "0000-Q1-23", "2023-02-01", "10-Q", 2023, "Q1"),
    dur("2023-01-01", "2023-03-30", 25, "0000-Q2-23", "2023-05-01", "10-Q", 2023, "Q2"),
]
# interest: only a fallback tag present -> MEDIUM confidence
interest_fallback = [
    dur("2022-10-01", "2023-09-30", 20, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
]
diluted = [
    {"start": "2022-10-01", "end": "2023-09-30", "val": 100, "accn": "0000-FY23-orig",
     "fy": 2023, "fp": "FY", "form": "10-K", "filed": "2023-11-01"},
]

facts = {
    "cik": 1234567,
    "entityName": "Fixture Co",
    "facts": {
        "us-gaap": {
            "RevenueFromContractWithCustomerExcludingAssessedTax": usd(rev_pref),
            "Revenues": usd(rev_fallback),
            "CostOfRevenue": usd(cost),
            "OperatingIncomeLoss": usd(oper),
            "DepreciationDepletionAndAmortization": usd(da),
            "NetIncomeLoss": usd(ni),
            "PaymentsToAcquirePropertyPlantAndEquipment": usd(capex),
            "InterestExpenseNonoperating": usd(interest_fallback),
            "WeightedAverageNumberOfDilutedSharesOutstanding": shares(diluted),
            # --- balance sheet (instant): latest end wins ---
            "CashAndCashEquivalentsAtCarryingValue": usd([
                inst("2023-09-30", 300, "0000-FY23-orig", "2023-11-01", "10-K", 2023, "FY"),
                inst("2024-03-30", 350, "0000-Q2-24", "2024-05-01"),
            ]),
            "ShortTermInvestments": usd([
                inst("2024-03-30", 150, "0000-Q2-24", "2024-05-01"),
            ]),
            "LongTermDebtNoncurrent": usd([
                inst("2024-03-30", 500, "0000-Q2-24", "2024-05-01"),
            ]),
            "LongTermDebtCurrent": usd([
                inst("2024-03-30", 100, "0000-Q2-24", "2024-05-01"),
            ]),
        },
        "dei": {
            "EntityCommonStockSharesOutstanding": shares([
                inst("2024-04-15", 102, "0000-Q2-24", "2024-05-01"),
            ]),
        },
    },
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(facts, indent=2), encoding="utf-8")
print(f"wrote {OUT}")
