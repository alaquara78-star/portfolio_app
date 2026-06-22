"""
Generate sample Excel files for testing the Portfolio Analyzer.
Run: python sample_data/generate_samples.py
Creates:
  - sample_data/sample_simple.xlsx    (simple, one ticker)
  - sample_data/sample_complex.xlsx   (multi-ticker, multi-country, multi-currency)
  - sample_data/sample_french_cols.xlsx (French column names)
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from pathlib import Path

OUT_DIR = Path(__file__).parent


def make_simple():
    """Simple case: one ticker, clear FIFO and CUMP."""
    rows = [
        # Lot 1: buy 100 @ 150
        ("2024-01-05", "AAPL", "Achat",  100, 150.00, "USD", "USA", "Apple Inc."),
        # Lot 2: buy 50 @ 165
        ("2024-02-10", "AAPL", "Achat",   50, 165.00, "USD", "USA", "Apple Inc."),
        # Sell 80 -> consumes 80 from Lot 1 (FIFO)
        ("2024-03-15", "AAPL", "Vente",   80, 175.00, "USD", "USA", "Apple Inc."),
        # Sell 40 -> consumes 20 from Lot 1 + 20 from Lot 2 (FIFO)
        ("2024-04-20", "AAPL", "Vente",   40, 180.00, "USD", "USA", "Apple Inc."),
        # Buy 200 @ 170
        ("2024-05-01", "AAPL", "Achat",  200, 170.00, "USD", "USA", "Apple Inc."),
    ]
    df = pd.DataFrame(rows, columns=["Date", "Ticker", "Type", "Quantite", "Prix", "Devise", "Pays", "Entreprise"])
    df.to_excel(OUT_DIR / "sample_simple.xlsx", index=False)
    print("Created sample_simple.xlsx")
    print("\nExpected FIFO matches:")
    print("  Sell 80 on 2024-03-15: 80 units from lot 2024-01-05 @ 150 -> PnL = (175-150)*80 = 2000")
    print("  Sell 40 on 2024-04-20: 20 from lot 2024-01-05 @ 150 + 20 from lot 2024-02-10 @ 165")
    print("    PnL = (180-150)*20 + (180-165)*20 = 600 + 300 = 900")
    print("\nExpected CUMP after all buys:")
    print("  After 2024-01-05: CUMP = 150.00 (qty=100)")
    print("  After 2024-02-10: CUMP = (100*150 + 50*165) / 150 = 155.00 (qty=150)")
    print("  After sell 80:    CUMP = 155.00 (unchanged, qty=70)")
    print("  After sell 40:    CUMP = 155.00 (unchanged, qty=30)")
    print("  After 2024-05-01: CUMP = (30*155 + 200*170) / 230 = 168.48... (qty=230)")


def make_complex():
    """Complex case: multiple tickers, countries, currencies."""
    rows = [
        # ── Apple (USA, USD) ──────────────────────────────────────────────────
        ("2023-01-10", "AAPL",  "Achat",   200,  130.00, "USD", "USA",    "Apple Inc."),
        ("2023-03-15", "AAPL",  "Achat",   100,  155.00, "USD", "USA",    "Apple Inc."),
        ("2023-06-01", "AAPL",  "Vente",   150,  170.00, "USD", "USA",    "Apple Inc."),
        ("2023-09-10", "AAPL",  "Vente",    50,  175.00, "USD", "USA",    "Apple Inc."),
        ("2024-01-05", "AAPL",  "Achat",   300,  185.00, "USD", "USA",    "Apple Inc."),

        # ── Microsoft (USA, USD) ──────────────────────────────────────────────
        ("2023-02-01", "MSFT",  "Achat",    50,  250.00, "USD", "USA",    "Microsoft Corp."),
        ("2023-05-20", "MSFT",  "Achat",    50,  310.00, "USD", "USA",    "Microsoft Corp."),
        ("2023-11-01", "MSFT",  "Vente",    60,  360.00, "USD", "USA",    "Microsoft Corp."),
        ("2024-02-01", "MSFT",  "Achat",   100,  400.00, "USD", "USA",    "Microsoft Corp."),

        # ── LVMH (France, EUR) ────────────────────────────────────────────────
        ("2023-01-15", "MC.PA", "Achat",    10,  700.00, "EUR", "FRANCE", "LVMH"),
        ("2023-04-10", "MC.PA", "Achat",     5,  820.00, "EUR", "FRANCE", "LVMH"),
        ("2023-08-01", "MC.PA", "Vente",     8,  860.00, "EUR", "FRANCE", "LVMH"),
        ("2024-01-20", "MC.PA", "Achat",    20,  780.00, "EUR", "FRANCE", "LVMH"),

        # ── Nestle (Switzerland, CHF) ─────────────────────────────────────────
        ("2023-03-01", "NESN",  "Achat",   100,   98.00, "CHF", "CH",     "Nestlé"),
        ("2023-07-15", "NESN",  "Achat",    50,  105.00, "CHF", "CH",     "Nestlé"),
        ("2023-10-01", "NESN",  "Vente",    80,  110.00, "CHF", "CH",     "Nestlé"),
        ("2024-03-01", "NESN",  "Achat",   200,   95.00, "CHF", "CH",     "Nestlé"),

        # ── Toyota (Japan, JPY) ───────────────────────────────────────────────
        ("2023-02-15", "TM",    "Achat",    20, 18500.0, "JPY", "JAPAN",  "Toyota"),
        ("2023-09-01", "TM",    "Vente",    10, 22000.0, "JPY", "JAPAN",  "Toyota"),
        ("2024-01-10", "TM",    "Achat",    30, 23000.0, "JPY", "JAPAN",  "Toyota"),

        # ── Total Energies (France, EUR) ──────────────────────────────────────
        ("2023-04-01", "TTE.PA","Achat",   200,   55.00, "EUR", "FRANCE", "TotalEnergies"),
        ("2023-09-15", "TTE.PA","Vente",   100,   62.00, "EUR", "FRANCE", "TotalEnergies"),
        ("2024-02-01", "TTE.PA","Achat",   150,   58.00, "EUR", "FRANCE", "TotalEnergies"),
    ]
    df = pd.DataFrame(rows, columns=["Date", "Ticker", "Type", "Quantite", "Prix", "Devise", "Pays", "Entreprise"])
    df.to_excel(OUT_DIR / "sample_complex.xlsx", index=False)
    print("\nCreated sample_complex.xlsx")
    print(f"  {len(df)} transactions | {df['Ticker'].nunique()} tickers | "
          f"{df['Pays'].nunique()} pays | {df['Devise'].nunique()} devises")


def make_french_cols():
    """Same data but with French/variant column names to test auto-mapping."""
    rows = [
        ("05/01/2024", "AAPL",  "Buy",   100, 185.00, "USD", "USA",    "Apple"),
        ("10/01/2024", "MSFT",  "Buy",    50, 400.00, "USD", "USA",    "Microsoft"),
        ("01/03/2024", "AAPL",  "Sell",   30, 190.00, "USD", "USA",    "Apple"),
    ]
    # Intentionally different column names
    df = pd.DataFrame(rows, columns=[
        "date opération",   # -> Date
        "symbole",          # -> Ticker
        "sens",             # -> Type
        "nombre de titres", # -> Quantite
        "cours unitaire",   # -> Prix
        "monnaie",          # -> Devise
        "marché",           # -> Pays
        "nom société",      # -> Entreprise
    ])
    df.to_excel(OUT_DIR / "sample_french_cols.xlsx", index=False)
    print("\nCreated sample_french_cols.xlsx (French/variant column names)")


if __name__ == "__main__":
    make_simple()
    make_complex()
    make_french_cols()
    print("\nAll sample files generated in sample_data/")
