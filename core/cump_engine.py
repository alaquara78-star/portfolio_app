"""
CUMP (Coût Unitaire Moyen Pondéré) engine.

Rules:
- On BUY:  CUMP = (prev_qty * prev_cump + buy_qty * buy_price) / (prev_qty + buy_qty)
- On SELL: CUMP is unchanged (cost basis doesn't change when selling)
- If position reaches zero: CUMP resets to 0 for the next buy cycle

Returns full history for traceability plus final values.
"""
from __future__ import annotations

import pandas as pd
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


def _build_asset_keys(df: pd.DataFrame) -> Dict[Tuple[str, str], str]:
    """
    Groups transactions by asset using union-find:
    two rows belong to the same asset if they share the same Ticker OR the same Entreprise.
    Returns a dict (ticker, company) -> canonical_ticker.
    """
    pairs = list({(str(r["Ticker"]), str(r["Entreprise"])) for _, r in df.iterrows()})

    parent: Dict[Tuple, Tuple] = {p: p for p in pairs}

    def find(x: Tuple) -> Tuple:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: Tuple, b: Tuple) -> None:
        parent[find(a)] = find(b)

    by_ticker: Dict[str, Tuple] = {}
    by_company: Dict[str, Tuple] = {}

    for pair in pairs:
        ticker, company = pair
        if ticker in by_ticker:
            union(pair, by_ticker[ticker])
        else:
            by_ticker[ticker] = pair
        if company in by_company:
            union(pair, by_company[company])
        else:
            by_company[company] = pair

    # Canonical key: prefer the value that looks like an ISIN (length ~12, alphanumeric)
    # otherwise just take the first ticker seen in each root group.
    root_canon: Dict[Tuple, str] = {}
    for pair in pairs:
        root = find(pair)
        if root not in root_canon:
            root_canon[root] = pair[0]
        else:
            # Prefer ISIN-like values (12 chars, starts with 2 letters)
            current = root_canon[root]
            candidate = pair[0]
            if (
                len(candidate) == 12
                and candidate[:2].isalpha()
                and len(current) != 12
            ):
                root_canon[root] = candidate

    return {pair: root_canon[find(pair)] for pair in pairs}


@dataclass
class CUMPSnapshot:
    """State of CUMP after processing one transaction."""
    row_index: int
    date: pd.Timestamp
    ticker: str
    company: str
    country: str
    currency: str
    transaction_type: str   # BUY or SELL
    transaction_qty: float
    transaction_price: float
    qty_before: float
    qty_after: float
    cump_before: float
    cump_after: float


@dataclass
class CUMPResult:
    history: List[CUMPSnapshot] = field(default_factory=list)

    def final_cump_per_ticker(self) -> Dict[str, float]:
        """Last CUMP value for each ticker."""
        result: Dict[str, float] = {}
        for snap in self.history:
            result[snap.ticker] = snap.cump_after
        return result

    def to_history_df(self) -> pd.DataFrame:
        if not self.history:
            return pd.DataFrame()
        rows = []
        for s in self.history:
            rows.append({
                "Date": s.date.date(),
                "Ticker": s.ticker,
                "Entreprise": s.company,
                "Pays": s.country,
                "Devise": s.currency,
                "Type": s.transaction_type,
                "Qté Transaction": s.transaction_qty,
                "Prix Transaction": round(s.transaction_price, 6),
                "Qté Avant": round(s.qty_before, 6),
                "Qté Après": round(s.qty_after, 6),
                "CUMP Avant": round(s.cump_before, 6),
                "CUMP Après": round(s.cump_after, 6),
            })
        return pd.DataFrame(rows)

    def to_final_df(self) -> pd.DataFrame:
        """One row per ticker with final position and CUMP."""
        if not self.history:
            return pd.DataFrame()

        # Keep last snapshot per ticker
        last: Dict[str, CUMPSnapshot] = {}
        meta: Dict[str, dict] = {}
        for snap in self.history:
            last[snap.ticker] = snap
            meta[snap.ticker] = {
                "Entreprise": snap.company,
                "Pays": snap.country,
                "Devise": snap.currency,
            }

        rows = []
        for ticker, snap in last.items():
            rows.append({
                "Ticker": ticker,
                "Entreprise": meta[ticker]["Entreprise"],
                "Pays": meta[ticker]["Pays"],
                "Devise": meta[ticker]["Devise"],
                "Qté Finale": round(snap.qty_after, 6),
                "CUMP Final": round(snap.cump_after, 6),
                "Valeur Position": round(snap.qty_after * snap.cump_after, 4),
            })
        return pd.DataFrame(rows)

    def to_by_company_df(self) -> pd.DataFrame:
        """Weighted average CUMP grouped by Entreprise."""
        final_df = self.to_final_df()
        if final_df.empty:
            return pd.DataFrame()

        # Weighted average CUMP = sum(qty * cump) / sum(qty) per company
        final_df["_weight"] = final_df["Qté Finale"] * final_df["CUMP Final"]
        grouped = (
            final_df.groupby("Entreprise")
            .agg(
                Qté_Totale=("Qté Finale", "sum"),
                Valeur_Totale=("Valeur Position", "sum"),
                _weight_sum=("_weight", "sum"),
            )
            .reset_index()
        )
        grouped["CUMP Moyen Pondéré"] = grouped.apply(
            lambda r: r["_weight_sum"] / r["Qté_Totale"] if r["Qté_Totale"] > 0 else 0,
            axis=1,
        )
        return grouped[["Entreprise", "Qté_Totale", "Valeur_Totale", "CUMP Moyen Pondéré"]].rename(
            columns={"Qté_Totale": "Qté Totale", "Valeur_Totale": "Valeur Totale"}
        )

    def to_by_country_df(self) -> pd.DataFrame:
        """Weighted average CUMP grouped by Pays."""
        final_df = self.to_final_df()
        if final_df.empty:
            return pd.DataFrame()

        final_df["_weight"] = final_df["Qté Finale"] * final_df["CUMP Final"]
        grouped = (
            final_df.groupby("Pays")
            .agg(
                Qté_Totale=("Qté Finale", "sum"),
                Valeur_Totale=("Valeur Position", "sum"),
                _weight_sum=("_weight", "sum"),
            )
            .reset_index()
        )
        grouped["CUMP Moyen Pondéré"] = grouped.apply(
            lambda r: r["_weight_sum"] / r["Qté_Totale"] if r["Qté_Totale"] > 0 else 0,
            axis=1,
        )
        return grouped[["Pays", "Qté_Totale", "Valeur_Totale", "CUMP Moyen Pondéré"]].rename(
            columns={"Qté_Totale": "Qté Totale", "Valeur_Totale": "Valeur Totale"}
        )


class CUMPEngine:
    """
    Computes CUMP for each ticker sequentially through transactions.

    Thread-safety: not guaranteed. Create a new instance per analysis.
    """

    def process(self, df: pd.DataFrame) -> CUMPResult:
        """
        df must have canonical columns and be sorted by Date ascending.
        Transactions sharing the same Ticker OR the same Entreprise are treated
        as the same asset (union-find grouping).
        """
        result = CUMPResult()
        asset_key_map = _build_asset_keys(df)

        # State per canonical asset key
        qty: Dict[str, float] = {}
        cump: Dict[str, float] = {}
        meta: Dict[str, dict] = {}  # last seen company/country/currency per ticker

        for idx, row in df.iterrows():
            ticker = asset_key_map.get(
                (str(row["Ticker"]), str(row["Entreprise"])), row["Ticker"]
            )
            current_qty = qty.get(ticker, 0.0)
            current_cump = cump.get(ticker, 0.0)

            meta[ticker] = {
                "company": row["Entreprise"],
                "country": row["Pays"],
                "currency": row["Devise"],
            }

            tx_qty = row["Quantite"]
            tx_price = row["Prix"]
            tx_type = row["Type"]

            if tx_type == "BUY":
                new_total_value = current_qty * current_cump + tx_qty * tx_price
                new_qty = current_qty + tx_qty
                new_cump = new_total_value / new_qty if new_qty > 0 else 0.0

            elif tx_type == "SELL":
                new_qty = current_qty - tx_qty
                new_cump = current_cump  # CUMP unchanged on sell
                # Reset if position fully closed
                if new_qty < 1e-9:
                    new_qty = 0.0
                    new_cump = 0.0
            else:
                continue

            snap = CUMPSnapshot(
                row_index=idx,
                date=row["Date"],
                ticker=ticker,
                company=meta[ticker]["company"],
                country=meta[ticker]["country"],
                currency=meta[ticker]["currency"],
                transaction_type=tx_type,
                transaction_qty=tx_qty,
                transaction_price=tx_price,
                qty_before=current_qty,
                qty_after=new_qty,
                cump_before=current_cump,
                cump_after=new_cump,
            )
            result.history.append(snap)

            qty[ticker] = new_qty
            cump[ticker] = new_cump

        return result
