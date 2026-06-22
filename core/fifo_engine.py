"""
FIFO (First In, First Out) engine for portfolio transaction processing.

Each SELL consumes the oldest BUY lots first.
Full traceability: every matched pair is recorded.
"""
from __future__ import annotations

import pandas as pd
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Deque


@dataclass
class BuyLot:
    """A single buy lot in the FIFO queue."""
    lot_id: int
    date: pd.Timestamp
    ticker: str
    original_qty: float
    remaining_qty: float
    price: float
    currency: str
    company: str
    country: str


@dataclass
class FIFOMatch:
    """
    A single matched pair between a sell transaction and a buy lot.
    Multiple matches can result from one sell if it spans several lots.
    """
    sell_index: int          # original row index in input df
    sell_date: pd.Timestamp
    ticker: str
    company: str
    country: str
    currency: str

    buy_lot_id: int
    buy_date: pd.Timestamp
    buy_price: float

    sell_price: float
    matched_qty: float

    realized_pnl: float      # (sell_price - buy_price) * matched_qty
    holding_days: int        # sell_date - buy_date


@dataclass
class FIFOResult:
    matches: List[FIFOMatch] = field(default_factory=list)
    remaining_lots: Dict[str, List[BuyLot]] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_matches_df(self) -> pd.DataFrame:
        if not self.matches:
            return pd.DataFrame()
        rows = []
        for m in self.matches:
            rows.append({
                "Ticker": m.ticker,
                "Entreprise": m.company,
                "Pays": m.country,
                "Devise": m.currency,
                "Date Vente": m.sell_date.date(),
                "Date Achat (lot)": m.buy_date.date(),
                "Durée Détention (j)": m.holding_days,
                "Qté Matchée": m.matched_qty,
                "Prix Achat": round(m.buy_price, 6),
                "Prix Vente": round(m.sell_price, 6),
                "P&L Réalisé": round(m.realized_pnl, 4),
            })
        return pd.DataFrame(rows)

    def to_remaining_df(self) -> pd.DataFrame:
        rows = []
        for ticker, lots in self.remaining_lots.items():
            for lot in lots:
                if lot.remaining_qty > 1e-9:
                    rows.append({
                        "Ticker": lot.ticker,
                        "Entreprise": lot.company,
                        "Pays": lot.country,
                        "Devise": lot.currency,
                        "Date Achat": lot.date.date(),
                        "Qté Originale": lot.original_qty,
                        "Qté Restante": lot.remaining_qty,
                        "Prix Achat": round(lot.price, 6),
                        "Valeur Restante": round(lot.remaining_qty * lot.price, 4),
                    })
        return pd.DataFrame(rows)


class FIFOEngine:
    """
    Processes a transaction DataFrame and applies strict FIFO matching.

    Assumptions:
    - Transactions are already sorted by Date ascending.
    - Each ticker is processed independently (no cross-ticker netting).
    - Short selling is flagged as a warning (sell without prior buy).
    - Quantities must be positive.
    """

    def __init__(self):
        self._lot_counter = 0

    def _next_lot_id(self) -> int:
        self._lot_counter += 1
        return self._lot_counter

    def process(self, df: pd.DataFrame) -> FIFOResult:
        """
        Main entry point. df must have canonical columns:
        Date, Ticker, Type (BUY/SELL), Quantite, Prix,
        Devise, Pays, Entreprise
        """
        result = FIFOResult()
        # queues[ticker] -> deque of BuyLot
        queues: Dict[str, Deque[BuyLot]] = {}

        for idx, row in df.iterrows():
            ticker = row["Ticker"]
            if ticker not in queues:
                queues[ticker] = deque()

            if row["Type"] == "BUY":
                lot = BuyLot(
                    lot_id=self._next_lot_id(),
                    date=row["Date"],
                    ticker=ticker,
                    original_qty=row["Quantite"],
                    remaining_qty=row["Quantite"],
                    price=row["Prix"],
                    currency=row["Devise"],
                    company=row["Entreprise"],
                    country=row["Pays"],
                )
                queues[ticker].append(lot)

            elif row["Type"] == "SELL":
                self._process_sell(
                    result=result,
                    queues=queues,
                    row_index=idx,
                    ticker=ticker,
                    sell_date=row["Date"],
                    sell_qty=row["Quantite"],
                    sell_price=row["Prix"],
                    currency=row["Devise"],
                    company=row["Entreprise"],
                    country=row["Pays"],
                )

        # Consolidate remaining lots
        for ticker, queue in queues.items():
            remaining = [lot for lot in queue if lot.remaining_qty > 1e-9]
            if remaining:
                result.remaining_lots[ticker] = remaining

        return result

    def _process_sell(
        self,
        result: FIFOResult,
        queues: Dict[str, Deque[BuyLot]],
        row_index: int,
        ticker: str,
        sell_date: pd.Timestamp,
        sell_qty: float,
        sell_price: float,
        currency: str,
        company: str,
        country: str,
    ) -> None:
        queue = queues.get(ticker, deque())
        remaining_sell = sell_qty

        available = sum(lot.remaining_qty for lot in queue)
        if available < remaining_sell - 1e-9:
            result.errors.append(
                f"[{sell_date.date()}] VENTE DÉCOUVERTE: {ticker} — "
                f"tentative de vendre {sell_qty:.4f} mais seulement "
                f"{available:.4f} disponible. "
                f"Vente ignorée."
            )
            return

        while remaining_sell > 1e-9 and queue:
            lot = queue[0]

            if lot.remaining_qty <= remaining_sell + 1e-9:
                # Consume entire remaining lot
                matched = lot.remaining_qty
                pnl = (sell_price - lot.price) * matched
                holding = (sell_date - lot.date).days

                result.matches.append(FIFOMatch(
                    sell_index=row_index,
                    sell_date=sell_date,
                    ticker=ticker,
                    company=company,
                    country=country,
                    currency=currency,
                    buy_lot_id=lot.lot_id,
                    buy_date=lot.date,
                    buy_price=lot.price,
                    sell_price=sell_price,
                    matched_qty=matched,
                    realized_pnl=pnl,
                    holding_days=holding,
                ))

                remaining_sell -= matched
                lot.remaining_qty = 0.0
                queue.popleft()

            else:
                # Partial lot consumption
                matched = remaining_sell
                pnl = (sell_price - lot.price) * matched
                holding = (sell_date - lot.date).days

                result.matches.append(FIFOMatch(
                    sell_index=row_index,
                    sell_date=sell_date,
                    ticker=ticker,
                    company=company,
                    country=country,
                    currency=currency,
                    buy_lot_id=lot.lot_id,
                    buy_date=lot.date,
                    buy_price=lot.price,
                    sell_price=sell_price,
                    matched_qty=matched,
                    realized_pnl=pnl,
                    holding_days=holding,
                ))

                lot.remaining_qty -= matched
                remaining_sell = 0.0
