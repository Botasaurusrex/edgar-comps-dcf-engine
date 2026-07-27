"""Market-data provider tests."""

import json

import pytest

from edgarval.marketdata import ManualProvider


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
