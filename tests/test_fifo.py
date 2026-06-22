"""
Unit tests for the FIFO engine.
Run with: python -m pytest tests/ -v
"""
import pytest
import pandas as pd
from core.fifo_engine import FIFOEngine


def _make_df(rows):
    """Helper to build a transaction DataFrame from a list of dicts."""
    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)
    df.index = df.index + 1
    return df


# ──────────────────────────────────────────────────────────────────────────────
# Basic FIFO cases
# ──────────────────────────────────────────────────────────────────────────────

class TestFIFOBasic:

    def test_simple_buy_sell(self):
        """Buy 100, sell 100 — should fully consume the lot."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 100, "Prix": 160.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)

        assert len(result.matches) == 1
        m = result.matches[0]
        assert m.matched_qty == 100.0
        assert m.buy_price == 150.0
        assert m.sell_price == 160.0
        assert abs(m.realized_pnl - 1000.0) < 1e-6  # (160-150) * 100
        assert not result.errors
        assert "AAPL" not in result.remaining_lots or \
               sum(l.remaining_qty for l in result.remaining_lots.get("AAPL", [])) < 1e-9

    def test_partial_sell(self):
        """Buy 100, sell 40 — 60 should remain."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 40, "Prix": 160.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)

        assert len(result.matches) == 1
        assert result.matches[0].matched_qty == 40.0
        remaining = sum(l.remaining_qty for l in result.remaining_lots.get("AAPL", []))
        assert abs(remaining - 60.0) < 1e-9

    def test_sell_across_two_lots(self):
        """Buy 50 @ 100, buy 50 @ 120, sell 80 — should consume first lot fully then 30 from second."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 50, "Prix": 100.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-01-15", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 50, "Prix": 120.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 80, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)

        assert len(result.matches) == 2
        # First match: 50 @ 100
        assert result.matches[0].matched_qty == 50.0
        assert result.matches[0].buy_price == 100.0
        # Second match: 30 @ 120
        assert result.matches[1].matched_qty == 30.0
        assert result.matches[1].buy_price == 120.0

        # Remaining: 20 @ 120
        remaining = sum(l.remaining_qty for l in result.remaining_lots.get("AAPL", []))
        assert abs(remaining - 20.0) < 1e-9

    def test_pnl_calculation(self):
        """PnL = (sell - buy) * qty, check sign."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "MSFT", "Type": "BUY",
             "Quantite": 200, "Prix": 300.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Microsoft"},
            {"Date": "2024-02-01", "Ticker": "MSFT", "Type": "SELL",
             "Quantite": 200, "Prix": 280.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Microsoft"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)

        pnl = result.matches[0].realized_pnl
        assert abs(pnl - (-4000.0)) < 1e-6  # loss: (280-300)*200

    def test_sell_without_stock_generates_error(self):
        """Selling without any prior buy should generate an error, not crash."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "GOOG", "Type": "SELL",
             "Quantite": 10, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Google"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)

        assert len(result.errors) == 1
        assert "GOOG" in result.errors[0]
        assert len(result.matches) == 0

    def test_multiple_tickers_independent(self):
        """FIFO queues are independent per ticker."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-01-01", "Ticker": "MSFT", "Type": "BUY",
             "Quantite": 50, "Prix": 300.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Microsoft"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 100, "Prix": 160.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)

        assert len(result.matches) == 1
        assert result.matches[0].ticker == "AAPL"
        # MSFT remains untouched
        msft_remaining = sum(l.remaining_qty for l in result.remaining_lots.get("MSFT", []))
        assert abs(msft_remaining - 50.0) < 1e-9

    def test_holding_days_calculation(self):
        """Check holding period in days is correct."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-04-10", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 100, "Prix": 160.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)

        expected_days = (pd.Timestamp("2024-04-10") - pd.Timestamp("2024-01-01")).days
        assert result.matches[0].holding_days == expected_days

    def test_multiple_sells_deplete_fifo_correctly(self):
        """3 buys of 100 each, 3 sells of 100 — all consumed in order."""
        prices_buy = [100.0, 110.0, 120.0]
        prices_sell = [105.0, 115.0, 125.0]
        rows = []
        for i, p in enumerate(prices_buy):
            rows.append({
                "Date": f"2024-01-{i+1:02d}",
                "Ticker": "X", "Type": "BUY",
                "Quantite": 100, "Prix": p,
                "Devise": "EUR", "Pays": "FR", "Entreprise": "XCo",
            })
        for i, p in enumerate(prices_sell):
            rows.append({
                "Date": f"2024-06-{i+1:02d}",
                "Ticker": "X", "Type": "SELL",
                "Quantite": 100, "Prix": p,
                "Devise": "EUR", "Pays": "FR", "Entreprise": "XCo",
            })
        df = _make_df(rows)
        engine = FIFOEngine()
        result = engine.process(df)

        assert len(result.matches) == 3
        for i, m in enumerate(result.matches):
            assert abs(m.buy_price - prices_buy[i]) < 1e-9
            assert abs(m.sell_price - prices_sell[i]) < 1e-9
        assert not result.errors

    def test_sell_exceeding_stock_generates_error(self):
        """Sell 150 when only 100 available."""
        df = _make_df([
            {"Date": "2024-01-01", "Ticker": "AAPL", "Type": "BUY",
             "Quantite": 100, "Prix": 150.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
            {"Date": "2024-02-01", "Ticker": "AAPL", "Type": "SELL",
             "Quantite": 150, "Prix": 160.0, "Devise": "USD", "Pays": "USA", "Entreprise": "Apple"},
        ])
        engine = FIFOEngine()
        result = engine.process(df)
        assert len(result.errors) == 1
        assert "150" in result.errors[0] or "AAPL" in result.errors[0]
