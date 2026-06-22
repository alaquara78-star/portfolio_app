"""
Data validation for transaction DataFrames.
Returns lists of errors (blocking) and warnings (non-blocking).
"""
from __future__ import annotations

import pandas as pd
from typing import List, Tuple


def validate_transactions(df: pd.DataFrame) -> Tuple[List[str], List[str]]:
    """
    Returns (errors, warnings).
    Errors prevent computation; warnings are informational.
    """
    errors: List[str] = []
    warnings: List[str] = []

    if df.empty:
        errors.append("Le fichier ne contient aucune transaction valide.")
        return errors, warnings

    # Negative quantities
    neg_qty = df[df["Quantite"] <= 0]
    if not neg_qty.empty:
        errors.append(
            f"{len(neg_qty)} ligne(s) avec quantité nulle ou négative "
            f"(lignes: {list(neg_qty.index)[:5]}...)."
        )

    # Negative prices
    neg_price = df[df["Prix"] <= 0]
    if not neg_price.empty:
        errors.append(
            f"{len(neg_price)} ligne(s) avec prix nul ou négatif "
            f"(lignes: {list(neg_price.index)[:5]}...)."
        )

    # Check per ticker: cumulative sell cannot exceed cumulative buy
    # Treated as a warning — the FIFO engine skips unmatched sells gracefully.
    for ticker, group in df.groupby("Ticker"):
        total_buy = group.loc[group["Type"] == "BUY", "Quantite"].sum()
        total_sell = group.loc[group["Type"] == "SELL", "Quantite"].sum()
        if total_sell > total_buy + 1e-9:
            warnings.append(
                f"[{ticker}] Ventes ({total_sell:.4f}) > Achats ({total_buy:.4f}) : "
                f"les ventes sans achat correspondant seront ignorées."
            )

    # Warn about tickers with only sells (no buys)
    tickers_with_sells = set(df.loc[df["Type"] == "SELL", "Ticker"])
    tickers_with_buys = set(df.loc[df["Type"] == "BUY", "Ticker"])
    sells_only = tickers_with_sells - tickers_with_buys
    if sells_only:
        warnings.append(
            f"Tickers avec ventes mais aucun achat dans le fichier : "
            f"{sorted(sells_only)}. Ces transactions seront ignorées."
        )

    # Warn if many transactions on same ticker/date (possible duplicate)
    dup_check = df.groupby(["Ticker", "Date", "Type"]).size().reset_index(name="count")
    dups = dup_check[dup_check["count"] > 3]
    if not dups.empty:
        warnings.append(
            f"{len(dups)} combinaisons (Ticker, Date, Type) avec plus de 3 transactions. "
            f"Vérifiez les doublons potentiels."
        )

    # Warn if date range is very large
    if not df["Date"].isna().all():
        date_range = (df["Date"].max() - df["Date"].min()).days
        if date_range > 365 * 20:
            warnings.append(
                f"Plage de dates très large : {date_range} jours "
                f"({df['Date'].min().date()} à {df['Date'].max().date()})."
            )

    return errors, warnings


def validate_mapping_completeness(
    mapping: dict,
    required: list = None,
) -> Tuple[List[str], List[str]]:
    """Check that required columns are mapped."""
    if required is None:
        required = ["date", "ticker", "type", "quantity", "price"]

    errors: List[str] = []
    warnings: List[str] = []

    col_labels = {
        "date": "Date",
        "ticker": "Ticker/Symbole",
        "type": "Type (Achat/Vente)",
        "quantity": "Quantité",
        "price": "Prix",
        "currency": "Devise",
        "country": "Pays",
        "company": "Entreprise",
    }

    for key in required:
        if not mapping.get(key):
            errors.append(f"Colonne obligatoire non mappée : '{col_labels.get(key, key)}'")

    optional = ["currency", "country", "company"]
    for key in optional:
        if not mapping.get(key):
            warnings.append(
                f"Colonne optionnelle non trouvée : '{col_labels.get(key, key)}' "
                f"— une valeur par défaut sera utilisée."
            )

    return errors, warnings
