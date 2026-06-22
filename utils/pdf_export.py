"""
PDF report generator using fpdf2 (pure-Python, no system dependencies).
Install: pip install fpdf2
"""
from __future__ import annotations

from datetime import date
from typing import Optional

import pandas as pd


def _fpdf():
    try:
        from fpdf import FPDF
        return FPDF
    except ImportError:
        return None


def _col_widths(n: int, total: int = 190) -> list[int]:
    base = total // n
    widths = [base] * n
    widths[-1] = total - base * (n - 1)
    return widths


def _write_table(pdf, df: pd.DataFrame, max_rows: int = 60) -> None:
    cols = list(df.columns)
    widths = _col_widths(len(cols))

    FPDF = _fpdf()

    # Header
    pdf.set_fill_color(31, 78, 121)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7)
    for col, w in zip(cols, widths):
        pdf.cell(w, 6, str(col)[:22], border=0, fill=True, align="C")
    pdf.ln()

    # Rows
    pdf.set_font("Helvetica", "", 7)
    for i, (_, row) in enumerate(df.iterrows()):
        if i >= max_rows:
            pdf.set_text_color(107, 117, 153)
            pdf.set_font("Helvetica", "I", 7)
            pdf.cell(0, 5, f"  … {len(df) - max_rows} lignes supplémentaires non affichées.", ln=True)
            break
        fill = i % 2 == 0
        if fill:
            pdf.set_fill_color(245, 247, 252)
        else:
            pdf.set_fill_color(255, 255, 255)
        for col, w in zip(cols, widths):
            val = row[col]
            is_pnl = "p&l" in col.lower() or "pnl" in col.lower()
            if isinstance(val, float):
                txt = f"{val:,.4f}"
                if is_pnl:
                    pdf.set_text_color(15, 153, 86) if val >= 0 else pdf.set_text_color(214, 48, 48)
                else:
                    pdf.set_text_color(15, 22, 41)
            else:
                txt = str(val)[:22]
                pdf.set_text_color(15, 22, 41)
            pdf.cell(w, 5, txt, border=0, fill=True, align="R" if isinstance(val, float) else "L")
        pdf.ln()


def generate_pdf_report(
    username: str,
    nb_transactions: int,
    nb_tickers: int,
    total_positions: int,
    total_value: float,
    total_pnl: float,
    positions_df: pd.DataFrame,
    pnl_df: pd.DataFrame,
) -> Optional[bytes]:
    FPDF = _fpdf()
    if FPDF is None:
        return None

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_left_margin(10)
    pdf.set_right_margin(10)
    pdf.add_page()

    # ── Title ──────────────────────────────────────────────────────────────────
    pdf.set_fill_color(31, 78, 121)
    pdf.rect(0, 0, 210, 28, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_y(7)
    pdf.cell(0, 8, "Portfolio Analyzer - Rapport d'analyse", ln=True, align="C")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, f"Généré le {date.today().strftime('%d/%m/%Y')}  ·  Utilisateur : {username}", ln=True, align="C")
    pdf.ln(10)

    # ── KPI section ────────────────────────────────────────────────────────────
    pdf.set_text_color(15, 22, 41)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Résumé du portefeuille", ln=True)
    pdf.ln(1)

    kpis = [
        ("Transactions importées", str(nb_transactions)),
        ("Tickers distincts",      str(nb_tickers)),
        ("Positions ouvertes",     str(total_positions)),
        ("Valeur totale (coût)",   f"{total_value:,.2f}"),
        ("P&L Réalisé",           f"{total_pnl:+,.2f}"),
    ]
    pdf.set_font("Helvetica", "", 9)
    half = 95
    for label, value in kpis:
        pdf.set_fill_color(239, 243, 254)
        pdf.set_text_color(52, 64, 96)
        pdf.cell(half, 6, f"  {label}", fill=True)
        if "P&L" in label:
            pdf.set_text_color(15, 153, 86) if total_pnl >= 0 else pdf.set_text_color(214, 48, 48)
        else:
            pdf.set_text_color(15, 22, 41)
        pdf.cell(half, 6, f"  {value}", fill=True, ln=True)
        pdf.set_text_color(15, 22, 41)
    pdf.ln(8)

    # ── Positions table ────────────────────────────────────────────────────────
    if not positions_df.empty:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 22, 41)
        pdf.cell(0, 7, "Positions actuelles", ln=True)
        pdf.ln(1)
        cols = ["Ticker", "Entreprise", "Qté Restante", "CUMP", "Valeur Position", "P&L Réalisé Total"]
        display = [c for c in cols if c in positions_df.columns]
        _write_table(pdf, positions_df[display])
        pdf.ln(7)

    # ── P&L summary ────────────────────────────────────────────────────────────
    if not pnl_df.empty:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 22, 41)
        pdf.cell(0, 7, "P&L Réalisé par Ticker", ln=True)
        pdf.ln(1)
        cols = ["Ticker", "Entreprise", "Qté Vendue", "P&L Réalisé", "Durée Moy. Détention (j)"]
        display = [c for c in cols if c in pnl_df.columns]
        _write_table(pdf, pnl_df[display])

    # ── Footer ─────────────────────────────────────────────────────────────────
    pdf.ln(10)
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(160, 168, 192)
    pdf.cell(0, 5, "Portfolio Analyzer  |  FIFO strict & CUMP  |  Rapport automatique", align="C")

    return bytes(pdf.output())
