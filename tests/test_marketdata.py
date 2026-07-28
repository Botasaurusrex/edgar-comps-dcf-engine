"""Market-data provider tests (no network — parsers + chaining only)."""

import json

import pytest

from edgarval.marketdata import (
    ChainProvider,
    ManualProvider,
    parse_stooq_csv,
    parse_yahoo_json,
)


def test_manual_provider_case_insensitive():
    p = ManualProvider({"aapl": 210.5})
    assert p.price("AAPL") == 210.5
    assert p.price("aapl") == 210.5


def test_manual_provider_missing_returns_none():
    assert ManualProvider({}).price("MSFT") is None


def test_from_pairs():
    p = ManualProvider.from_pairs(["AAPL=210.5", "MSFT=430"])
    assert p.price("AAPL") == 210.5
    assert p.price("MSFT") == 430.0


def test_from_pairs_rejects_bad_input():
    with pytest.raises(ValueError):
        ManualProvider.from_pairs(["AAPL"])


def test_from_file(tmp_path):
    f = tmp_path / "prices.json"
    f.write_text(json.dumps({"AAPL": 210.5}), encoding="utf-8")
    assert ManualProvider.from_file(f).price("AAPL") == 210.5


# --- live-provider parsers (pure; the HTTP fetch itself isn't unit-tested) ---

def test_parse_stooq_csv():
    csv = "Symbol,Date,Time,Open,High,Low,Close,Volume\nNVDA.US,2026-07-24,22:00:04,196.0,199.1,195.2,197.53,180000000"
    assert parse_stooq_csv(csv) == pytest.approx(197.53)


def test_parse_stooq_csv_unknown_ticker():
    csv = "Symbol,Date,Time,Open,High,Low,Close,Volume\nZZZZ.US,N/D,N/D,N/D,N/D,N/D,N/D,N/D"
    assert parse_stooq_csv(csv) is None


def test_parse_yahoo_json():
    payload = {"chart": {"result": [{"meta": {"regularMarketPrice": 197.53}}]}}
    assert parse_yahoo_json(payload) == pytest.approx(197.53)


def test_parse_yahoo_json_malformed():
    assert parse_yahoo_json({"chart": {"result": []}}) is None
    assert parse_yahoo_json({}) is None


class _FakeLive:
    def __init__(self, prices):
        self._p = prices
    def price(self, ticker):
        return self._p.get(ticker.upper())


def test_chain_prefers_manual_then_live():
    chain = ChainProvider({"AAPL": 200.0}, _FakeLive({"AAPL": 999.0, "MSFT": 505.0}))
    assert chain.price("AAPL") == 200.0     # manual wins
    assert chain.price("MSFT") == 505.0     # falls through to live
    assert chain.price("NADA") is None      # neither has it
