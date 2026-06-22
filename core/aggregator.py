"""
Multi-dimensional aggregator: combines FIFO and CUMP results
to produce position tables by ticker, company, country.
"""
from __future__ import annotations

import pandas as pd
from typing import List

from core.fifo_engine import FIFOResult
from core.cump_engine import CUMPResult


def build_positions_table(
    fifo_result: FIFOResult,
    cump_result: CUMPResult,
) -> pd.DataFrame:
    """
    Build the master positions table combining:
    - Remaining quantities from FIFO
    - CUMP from CUMP engine
    - Realized P&L summary from FIFO matches
    """
    # --- Remaining lots from FIFO ---
    remaining_df = fifo_result.to_remaining_df()

    if remaining_df.empty:
        return pd.DataFrame(
            columns=[
                "Ticker", "Entreprise", "Pays", "Devise",
                "Qté Restante", "CUMP", "Valeur Position",
                "P&L Réalisé Total",
            ]
        )

    # Aggregate remaining by ticker
    pos = (
        remaining_df.groupby(["Ticker", "Entreprise", "Pays", "Devise"])
        .agg(
            Qté_Restante=("Qté Restante", "sum"),
        )
        .reset_index()
        .rename(columns={"Qté_Restante": "Qté Restante"})
    )

    # --- CUMP final per ticker ---
    cump_final_df = cump_result.to_final_df()
    if not cump_final_df.empty:
        cump_map = cump_final_df.set_index("Ticker")["CUMP Final"].to_dict()
    else:
        cump_map = {}

    pos["CUMP"] = pos["Ticker"].map(cump_map).fillna(0.0)
    pos["Valeur Position"] = (pos["Qté Restante"] * pos["CUMP"]).round(4)

    # --- Realized P&L per ticker ---
    matches_df = fifo_result.to_matches_df()
    if not matches_df.empty:
        pnl_map = matches_df.groupby("Ticker")["P&L Réalisé"].sum().to_dict()
    else:
        pnl_map = {}

    pos["P&L Réalisé Total"] = pos["Ticker"].map(pnl_map).fillna(0.0).round(4)

    # Round
    pos["Qté Restante"] = pos["Qté Restante"].round(6)
    pos["CUMP"] = pos["CUMP"].round(6)

    return pos.sort_values("Ticker").reset_index(drop=True)


def build_summary_by_company(positions: pd.DataFrame) -> pd.DataFrame:
    if positions.empty:
        return pd.DataFrame()

    summary = (
        positions.groupby(["Entreprise", "Pays"])
        .agg(
            Nb_Tickers=("Ticker", "nunique"),
            Valeur_Totale=("Valeur Position", "sum"),
            PnL_Réalisé=("P&L Réalisé Total", "sum"),
        )
        .reset_index()
        .rename(columns={
            "Nb_Tickers": "Nb Tickers",
            "Valeur_Totale": "Valeur Totale",
            "PnL_Réalisé": "P&L Réalisé",
        })
    )
    summary["Valeur Totale"] = summary["Valeur Totale"].round(4)
    summary["P&L Réalisé"] = summary["P&L Réalisé"].round(4)
    return summary.sort_values("Valeur Totale", ascending=False).reset_index(drop=True)


def build_summary_by_country(positions: pd.DataFrame) -> pd.DataFrame:
    if positions.empty:
        return pd.DataFrame()

    summary = (
        positions.groupby("Pays")
        .agg(
            Nb_Tickers=("Ticker", "nunique"),
            Nb_Entreprises=("Entreprise", "nunique"),
            Valeur_Totale=("Valeur Position", "sum"),
            PnL_Réalisé=("P&L Réalisé Total", "sum"),
        )
        .reset_index()
        .rename(columns={
            "Nb_Tickers": "Nb Tickers",
            "Nb_Entreprises": "Nb Entreprises",
            "Valeur_Totale": "Valeur Totale",
            "PnL_Réalisé": "P&L Réalisé",
        })
    )
    summary["Valeur Totale"] = summary["Valeur Totale"].round(4)
    summary["P&L Réalisé"] = summary["P&L Réalisé"].round(4)
    return summary.sort_values("Valeur Totale", ascending=False).reset_index(drop=True)


def compute_pnl_summary(fifo_result: FIFOResult) -> pd.DataFrame:
    """Summary of realized P&L per ticker with buy/sell stats."""
    matches_df = fifo_result.to_matches_df()
    if matches_df.empty:
        return pd.DataFrame()

    summary = (
        matches_df.groupby(["Ticker", "Entreprise", "Pays", "Devise"])
        .agg(
            Nb_Matchs=("Qté Matchée", "count"),
            Qté_Vendue=("Qté Matchée", "sum"),
            PnL_Réalisé=("P&L Réalisé", "sum"),
            Durée_Pondérée=("Durée Détention (j)", lambda s: (s * matches_df.loc[s.index, "Qté Matchée"]).sum()),
            Prix_Achat_Pondérée=("Prix Achat", lambda s: (s * matches_df.loc[s.index, "Qté Matchée"]).sum()),
            Prix_Vente_Pondérée=("Prix Vente", lambda s: (s * matches_df.loc[s.index, "Qté Matchée"]).sum()),
        )
        .reset_index()
    )

    summary = summary.rename(columns={
        "Nb_Matchs": "Nb Matchs",
        "Qté_Vendue": "Qté Vendue",
        "PnL_Réalisé": "P&L Réalisé",
    })

    if "Qté Vendue" in summary.columns and "Qté Vendue" in summary.columns:
        summary["Durée Moy. Détention (j)"] = (summary["Durée_Pondérée"] / summary["Qté Vendue"]).round(1)
        summary["Prix Achat Moyen"] = (summary["Prix_Achat_Pondérée"] / summary["Qté Vendue"]).round(6)
        summary["Prix Vente Moyen"] = (summary["Prix_Vente_Pondérée"] / summary["Qté Vendue"]).round(6)
        summary = summary.drop(columns=["Durée_Pondérée", "Prix_Achat_Pondérée", "Prix_Vente_Pondérée"])
    else:
        summary["Durée Moy. Détention (j)"] = 0.0
        summary["Prix Achat Moyen"] = 0.0
        summary["Prix Vente Moyen"] = 0.0

    summary["P&L Réalisé"] = summary["P&L Réalisé"].round(4)
    return summary.sort_values("P&L Réalisé", ascending=False).reset_index(drop=True)
