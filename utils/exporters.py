"""
Excel export utilities. Writes a multi-sheet workbook with all results.
"""
from __future__ import annotations

import io
import pandas as pd
from typing import Dict


def _style_sheet(writer: pd.ExcelWriter, sheet_name: str, df: pd.DataFrame) -> None:
    """Apply basic formatting to a worksheet."""
    if df.empty:
        return
    ws = writer.sheets[sheet_name]
    # Auto-size columns (approximate)
    for col_idx, col in enumerate(df.columns):
        max_len = max(
            len(str(col)),
            df[col].astype(str).str.len().max() if not df.empty else 0,
        )
        ws.set_column(col_idx, col_idx, min(max_len + 2, 40))


def export_to_excel(results: Dict[str, pd.DataFrame]) -> bytes:
    """
    Export a dict of {sheet_name: DataFrame} to an in-memory Excel file.
    Returns bytes that can be sent as a download.

    Expected keys (any subset is accepted):
        "Positions"
        "FIFO Matchings"
        "Lots Restants"
        "CUMP par Ticker"
        "CUMP par Entreprise"
        "CUMP par Pays"
        "P&L Résumé"
        "Transactions"
    """
    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        wb = writer.book

        # Formats
        header_fmt = wb.add_format({
            "bold": True, "bg_color": "#1F4E79", "font_color": "white",
            "border": 1, "align": "center",
        })
        money_fmt = wb.add_format({"num_format": "#,##0.0000", "border": 1})
        date_fmt = wb.add_format({"num_format": "dd/mm/yyyy", "border": 1})
        cell_fmt = wb.add_format({"border": 1})
        positive_fmt = wb.add_format({"num_format": "#,##0.0000", "border": 1, "font_color": "#006100"})
        negative_fmt = wb.add_format({"num_format": "#,##0.0000", "border": 1, "font_color": "#9C0006"})

        for sheet_name, df in results.items():
            if df is None or df.empty:
                # Write empty sheet with notice
                ws = wb.add_worksheet(sheet_name[:31])
                ws.write(0, 0, "Aucune donnée disponible.")
                continue

            # Write DataFrame
            df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
            ws = writer.sheets[sheet_name[:31]]

            # Header row formatting
            for col_idx, col in enumerate(df.columns):
                ws.write(0, col_idx, col, header_fmt)
                # Auto-size
                max_len = max(
                    len(str(col)),
                    df[col].astype(str).str.len().max() if len(df) > 0 else 0,
                )
                ws.set_column(col_idx, col_idx, min(max_len + 3, 45))

            # Add autofilter
            ws.autofilter(0, 0, len(df), len(df.columns) - 1)

        # Summary sheet
        summary_ws = wb.add_worksheet("Résumé")
        summary_ws.write(0, 0, "Portfolio Analysis Export", wb.add_format({
            "bold": True, "font_size": 14, "font_color": "#1F4E79"
        }))
        row = 2
        for sheet_name, df in results.items():
            n = len(df) if df is not None and not df.empty else 0
            summary_ws.write(row, 0, sheet_name)
            summary_ws.write(row, 1, f"{n} lignes")
            row += 1
        summary_ws.set_column(0, 0, 30)
        summary_ws.set_column(1, 1, 15)

    return output.getvalue()
