"""Market-data providers: share price and share count.

Comps need a *current* share price and share count, which XBRL filings do
not carry. The brief requires this be pluggable behind an interface so a
live source (a paid feed, a scraper, an API) can drop in later without
touching the comps or Excel code.

v1 ships a ManualProvider: prices are supplied by the user (CLI flag or a
JSON file) and land in blue input cells on the Inputs sheet, where they
remain live — edit the price in Excel and every multiple recalculates.
Share count defaults to the EDGAR cover-page count but is itself an
editable input.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol


class MarketDataProvider(Protocol):
    """Anything that can supply a share price for a ticker.

    ``price`` returns None when the provider has no value — the workbook
    then leaves a blank blue input cell for the user to fill in, rather
    than fabricating a number.
    """

    def price(self, ticker: str) -> float | None: ...


class ManualProvider:
    """User-supplied prices, keyed by ticker (case-insensitive)."""

    def __init__(self, prices: dict[str, float] | None = None):
        self._prices = {k.upper(): float(v) for k, v in (prices or {}).items()}

    @classmethod
    def from_file(cls, path: str | Path) -> "ManualProvider":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(data)

    @classmethod
    def from_pairs(cls, pairs: list[str]) -> "ManualProvider":
        """Parse ["AAPL=210.5", "MSFT=430"] into a provider."""
        prices: dict[str, float] = {}
        for pair in pairs:
            if "=" not in pair:
                raise ValueError(f"expected TICKER=PRICE, got {pair!r}")
            tkr, val = pair.split("=", 1)
            prices[tkr.strip()] = float(val)
        return cls(prices)

    def price(self, ticker: str) -> float | None:
        return self._prices.get(ticker.upper())
