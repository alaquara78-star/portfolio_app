"""
Unit tests for the CUMP engine.
Run with: python -m pytest tests/ -v
"""
import pytest
import pandas as pd
from core.cump_engine import CUMPEngine


def _make_df(rows):
    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)
    df.index = df.index + 1
    return df


class TestCUMP:

    def test_single_buy(self):
        """CUMP after first buy = buy price."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)
        cump_final = result.final_cump_per_ticker()
        assert abs(cump_final["AAPL"] - 150.0) < 1e-9

    def test_two_buys_same_price(self):
        """Two buys at same price: CUMP = that price."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)
        assert abs(result.final_cump_per_ticker()["AAPL"] - 150.0) < 1e-9

    def test_two_buys_different_prices(self):
        """100 @ 100 + 200 @ 130 = CUMP = (100*100 + 200*130) / 300 = 120."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 100.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 200, "Prix": 130.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)
        expected_cump = (100 * 100 + 200 * 130) / 300  # = 120.0
        assert abs(result.final_cump_per_ticker()["AAPL"] - expected_cump) < 1e-9

    def test_cump_unchanged_after_sell(self):
        """Selling shares does not change CUMP."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 40, "Prix": 200.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)
        assert abs(result.final_cump_per_ticker()["AAPL"] - 150.0) < 1e-9

    def test_cump_reset_after_full_sell(self):
        """When position reaches 0, CUMP resets to 0."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 100, "Prix": 200.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)
        assert abs(result.final_cump_per_ticker()["AAPL"]) < 1e-9

    def test_cump_resets_then_new_buy(self):
        """Buy 100 @ 150, sell all, buy 50 @ 200 — CUMP should be 200."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 100, "Prix": 180.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-03-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 50, "Prix": 200.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)
        assert abs(result.final_cump_per_ticker()["AAPL"] - 200.0) < 1e-9

    def test_cump_complex_sequence(self):
        """
        Buy 100 @ 100 -> CUMP = 100
        Buy 100 @ 120 -> CUMP = 110
        Sell 50       -> CUMP unchanged = 110
        Buy 200 @ 140 -> CUMP = (150 * 110 + 200 * 140) / 350 = 127.14...
        """
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "X", "Type": "BUY",
             "Quantite": 100, "Prix": 100.0, "Devise": "EUR", "Pays": "FR", "Entreprise": "XCo"},
            {"Date": "2024-01-10", "Ticker": "X", "Type": "BUY",
             "Quantite": 100, "Prix": 120.0, "Devise": "EUR", "Pays": "FR", "Entreprise": "XCo"},
            {"Date": "2024-02-01", "Ticker": "X", "Type": "SELL",
             "Quantite": 50, "Prix": 130.0, "Devise": "EUR", "Pays": "FR", "Entreprise": "XCo"},
            {"Date": "2024-02-15", "Ticker": "X", "Type": "BUY",
             "Quantite": 200, "Prix": 140.0, "Devise": "EUR", "Pays": "FR", "Entreprise": "XCo"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)

        # After step 1: 100 * 100 / 100 = 100
        # After step 2: (100*100 + 100*120) / 200 = 110
        # After step 3 (sell): CUMP stays 110, qty = 150
        # After step 4: (150*110 + 200*140) / 350
        expected = (150 * 110 + 200 * 140) / 350
        assert abs(result.final_cump_per_ticker()["X"] - expected) < 1e-6

    def test_cump_history_length(self):
        """History should have one entry per valid transaction."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 50, "Prix": 160.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-03-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 30, "Prix": 170.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)
        assert len(result.history) == 3

    def test_quantity_tracking(self):
        """Verify quantity before/after is correct at each step."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 60, "Prix": 160.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = CUMPEngine()
        result = engine.process(df)

        snap_buy = result.history[0]
        assert snap_buy.qty_before == 0.0
        assert snap_buy.qty_after == 100.0

        snap_sell = result.history[1]
        assert snap_sell.qty_before == 100.0
        assert snap_sell.qty_after == 40.0
