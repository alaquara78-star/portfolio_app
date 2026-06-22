"""
Courtier-specific CSV/Excel importers.

Each importer returns a DataFrame with canonical columns:
  Date, Ticker, Type (BUY/SELL), Quantite, Prix, Devise, Pays, Entreprise
"""
from __future__ import annotations

import io
from typing import Union

import pandas as pd

_FileInput = Union[bytes, io.BytesIO]


def _buf(data: _FileInput) -> io.BytesIO:
    if isinstance(data, bytes):
        return io.BytesIO(data)
    data.seek(0)
    return data


def _norm(col: str) -> str:
    return (
        str(col).strip().lower()
        .replace("é", "e").replace("è", "e").replace("ê", "e")
        .replace("à", "a").replace("ô", "o").replace("û", "u")
        .replace("ï", "i").replace("'", " ").replace("'", " ")
        .replace("_", " ").replace("-", " ")
    )


def _find(df: pd.DataFrame, *candidates: str) -> str | None:
    normed = {_norm(c): c for c in df.columns}
    for cand in candidates:
        if _norm(cand) in normed:
            return normed[_norm(cand)]
    return None


def _to_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype(str)
        .str.replace(" ", "", regex=False)  # non-breaking space
        .str.replace(" ", "", regex=False)
        .str.replace(",", ".", regex=False),
        errors="coerce",
    )


# ── Dégiro ────────────────────────────────────────────────────────────────────

def import_degiro(data: _FileInput) -> pd.DataFrame:
    """
    Import Dégiro CSV export.
    Typical columns: Date, Heure, Produit, ISIN, Code bourse,
    Lieu d'exécution, Quantité, Cours, Valeur locale, ...
    """
    buf = _buf(data)
    try:
        df = pd.read_csv(buf, sep=",", encoding="utf-8-sig")
    except Exception:
        buf.seek(0)
        df = pd.read_csv(buf, sep=";", encoding="utf-8-sig")

    # Normalise column names for lookup
    df.columns = [_norm(c) for c in df.columns]

    date_col  = _find(df, "date")
    prod_col  = _find(df, "produit", "product", "libelle")
    isin_col  = _find(df, "isin", "code isin")
    qty_col   = _find(df, "quantite", "quantity", "qte", "nombre")
    price_col = _find(df, "cours", "price", "prix")
    ccy_col   = _find(df, "devise", "currency", "ccy")

    if not date_col or not qty_col or not price_col:
        raise ValueError(
            "Fichier Dégiro : colonnes Date, Quantité ou Cours introuvables. "
            "Vérifiez que le fichier est bien un export Dégiro."
        )

    out = pd.DataFrame()
    out["Date"] = pd.to_datetime(df[date_col], dayfirst=True, errors="coerce")

    ticker_src = df[isin_col] if isin_col else (df[prod_col] if prod_col else pd.Series(["UNKNOWN"] * len(df)))
    out["Ticker"] = ticker_src.astype(str).str.strip()
    out["Entreprise"] = df[prod_col].astype(str).str.strip() if prod_col else out["Ticker"]

    qty = _to_numeric(df[qty_col])
    out["Type"] = qty.apply(lambda x: "SELL" if x < 0 else "BUY")
    out["Quantite"] = qty.abs()
    out["Prix"] = _to_numeric(df[price_col])
    out["Devise"] = df[ccy_col].astype(str).str.upper() if ccy_col else "EUR"
    out["Pays"] = "Inconnu"

    out = out.dropna(subset=["Date", "Quantite", "Prix"])
    out = out[out["Quantite"] > 0].copy()
    return out.reset_index(drop=True)


# ── Boursorama ────────────────────────────────────────────────────────────────

def import_boursorama(data: _FileInput) -> pd.DataFrame:
    """
    Import Boursorama CSV export (semicolon-separated, French locale).
    Typical columns: Date, Libellé, ISIN, Quantité, Cours, Montant brut,
    Frais, Montant net, Devise
    """
    buf = _buf(data)
    try:
        df = pd.read_csv(buf, sep=";", encoding="utf-8-sig")
    except Exception:
        buf.seek(0)
        df = pd.read_csv(buf, sep=",", encoding="utf-8-sig")

    df.columns = [_norm(c) for c in df.columns]

    date_col  = _find(df, "date")
    label_col = _find(df, "libelle", "libelle valeur", "label", "designation")
    isin_col  = _find(df, "isin", "code isin", "code valeur")
    qty_col   = _find(df, "quantite", "quantity", "nombre", "nombre de titres")
    price_col = _find(df, "cours", "prix", "prix unitaire", "valeur liquidative")
    ccy_col   = _find(df, "devise", "currency")
    type_col  = _find(df, "sens", "type", "nature", "operation")

    if not date_col or not qty_col or not price_col:
        raise ValueError(
            "Fichier Boursorama : colonnes obligatoires introuvables. "
            "Vérifiez que c'est bien un export Boursorama."
        )

    out = pd.DataFrame()
    out["Date"] = pd.to_datetime(df[date_col], dayfirst=True, errors="coerce")
    out["Ticker"] = df[isin_col].astype(str).str.strip() if isin_col else "UNKNOWN"
    out["Entreprise"] = df[label_col].astype(str).str.strip() if label_col else out["Ticker"]

    qty = _to_numeric(df[qty_col])

    if type_col:
        raw_type = df[type_col].astype(str).str.lower()
        out["Type"] = raw_type.apply(
            lambda v: "BUY" if any(k in v for k in ("achat", "buy", "souscription"))
            else "SELL" if any(k in v for k in ("vente", "sell", "rachat", "cession"))
            else ("SELL" if qty.iloc[raw_type.tolist().index(v)] < 0 else "BUY")
            if v in raw_type.tolist() else ("SELL" if qty.iloc[0] < 0 else "BUY")
        )
        # Re-derive cleanly using vectorised approach
        def _map_type(row):
            v = str(row[type_col])
            if any(k in v.lower() for k in ("achat", "buy", "souscription")):
                return "BUY"
            if any(k in v.lower() for k in ("vente", "sell", "rachat", "cession")):
                return "SELL"
            return "SELL" if row[qty_col] < 0 else "BUY"

        out["Type"] = df.apply(_map_type, axis=1)
    else:
        out["Type"] = qty.apply(lambda x: "SELL" if x < 0 else "BUY")

    out["Quantite"] = qty.abs()
    out["Prix"] = _to_numeric(df[price_col])
    out["Devise"] = df[ccy_col].astype(str).str.upper() if ccy_col else "EUR"
    out["Pays"] = "Inconnu"

    out = out.dropna(subset=["Date", "Quantite", "Prix"])
    out = out[out["Quantite"] > 0].copy()
    return out.reset_index(drop=True)


# ── Interactive Brokers ───────────────────────────────────────────────────────

def import_ibkr(data: _FileInput) -> pd.DataFrame:
    """
    Import Interactive Brokers Activity Statement CSV (Flex Query).
    Looks for lines in the 'Trades' section with DataDiscriminator = 'Trade'.
    """
    buf = _buf(data)
    content = buf.read().decode("utf-8-sig", errors="replace")
    lines = content.splitlines()

    header_line: str | None = None
    data_lines: list[str] = []

    for line in lines:
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 3:
            continue
        if parts[0] == "Trades":
            if parts[1] == "Header":
                header_line = line
            elif parts[1] == "Data" and parts[2] in ("Trade", "Order"):
                data_lines.append(line)

    if not header_line or not data_lines:
        raise ValueError(
            "Fichier IBKR : section 'Trades' introuvable. "
            "Exportez un Activity Statement → Format CSV via Flex Query."
        )

    combined = "\n".join([header_line] + data_lines)
    df = pd.read_csv(io.StringIO(combined))
    df.columns = [c.strip() for c in df.columns]

    symbol_col = _find(df, "Symbol")
    date_col   = _find(df, "Date/Time", "TradeDate", "Date", "Settlement Date")
    qty_col    = _find(df, "Quantity")
    price_col  = _find(df, "T. Price", "TradePrice", "Price")
    ccy_col    = _find(df, "Currency")
    desc_col   = _find(df, "Description")

    if not symbol_col or not qty_col or not price_col:
        raise ValueError("Fichier IBKR : colonnes Symbol, Quantity ou Price introuvables.")

    out = pd.DataFrame()
    raw_dates = df[date_col].astype(str).str[:10] if date_col else pd.Series([""] * len(df))
    out["Date"] = pd.to_datetime(raw_dates, errors="coerce")
    out["Ticker"] = df[symbol_col].astype(str).str.strip()
    out["Entreprise"] = df[desc_col].astype(str).str.strip() if desc_col else out["Ticker"]

    qty = pd.to_numeric(df[qty_col], errors="coerce")
    out["Type"] = qty.apply(lambda x: "SELL" if x < 0 else "BUY")
    out["Quantite"] = qty.abs()
    out["Prix"] = pd.to_numeric(df[price_col], errors="coerce")
    out["Devise"] = df[ccy_col].astype(str).str.upper() if ccy_col else "USD"
    out["Pays"] = "USA"

    out = out.dropna(subset=["Date", "Quantite", "Prix"])
    out = out[out["Quantite"] > 0].copy()
    return out.reset_index(drop=True)


# ── Registry ──────────────────────────────────────────────────────────────────

IMPORTERS: dict[str, callable] = {
    "Dégiro":                import_degiro,
    "Boursorama":            import_boursorama,
    "Interactive Brokers":   import_ibkr,
}
