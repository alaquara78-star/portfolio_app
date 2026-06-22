"""
Excel parser with intelligent column mapping.
Handles variations in column names and normalizes data.
"""
import pandas as pd
import numpy as np
from typing import Dict, Optional, Tuple, List


# Canonical column names used throughout the application
CANONICAL_COLUMNS = {
    "date": "Date",
    "ticker": "Ticker",
    "type": "Type",
    "quantity": "Quantite",
    "price": "Prix",
    "amount": "Montant",      # total transaction amount (optional — overrides Prix when present)
    "currency": "Devise",
    "country": "Pays",
    "company": "Entreprise",
}

# Fuzzy aliases for each canonical column
COLUMN_ALIASES: Dict[str, List[str]] = {
    "date": [
        "date", "trade date", "date de transaction", "date transaction",
        "trade_date", "dt", "date opération", "date operation",
        "date d opération", "date d operation",
        "date d exécution", "date d execution",
        "date ordre", "date valeur", "date trade",
    ],
    "ticker": [
        "ticker", "symbol", "symbole", "isin", "code", "valeur",
        "instrument", "titre", "stock", "action", "security",
        "code isin", "code valeur", "référence", "reference",
        # fallback: use company name as identifier when no ISIN column
        "denomination", "dénomination", "libelle", "libellé", "nom société",
        "nom", "name", "societe", "société",
    ],
    "type": [
        "type", "sens", "direction", "operation", "opération",
        "order type", "trade type", "buy/sell", "achat/vente",
        "sens opération", "sens operation", "côté", "cote",
        "nature", "nature opération", "nature operation",
    ],
    "quantity": [
        "quantity", "quantite", "quantité", "qty", "nombre",
        "nombre de titres", "volume", "qté", "shares", "nb titres",
        "nb de titres", "quantité titres", "quantite titres",
        "nombre titres", "qtt",
    ],
    "price": [
        "price", "prix", "cours", "prix unitaire", "unit price",
        "cours unitaire", "price per share", "prix d exécution",
        "prix d execution", "cours d exécution", "cours execution",
        "prix net", "montant unitaire",
    ],
    "currency": [
        "currency", "devise", "ccy", "monnaie", "currency code",
        "devise transaction", "devise titre", "currency code",
    ],
    "country": [
        "country", "pays", "country code", "marché", "market",
        "place de cotation", "place", "bourse", "exchange",
    ],
    "company": [
        "company", "entreprise", "société", "societe", "emetteur",
        "émetteur", "issuer", "nom société", "denomination",
        "dénomination", "libellé", "libelle", "nom", "name",
        "raison sociale", "titre", "valeur",
    ],
}

# Normalization maps for the "type" column
BUY_LABELS = {
    "achat", "buy", "b", "a", "purchase", "bought", "long",
    "achat titre", "buy order",
}
SELL_LABELS = {
    "vente", "sell", "s", "v", "sale", "sold", "short",
    "vente titre", "sell order",
}


def _normalize_col(col) -> str:
    return (
        str(col).strip().lower()
        .replace("_", " ").replace("-", " ")
        .replace("'", " ").replace("'", " ").replace("'", " ")
    )


def detect_header_row(file, sheet_name: Optional[str] = None, max_scan: int = 15) -> int:
    """
    Scan the first `max_scan` rows to find which one contains column headers.
    Returns the 0-based row index that best matches known column aliases.
    Falls back to 0 if nothing found.
    """
    xl = pd.ExcelFile(file, engine="openpyxl")
    sheet = sheet_name or xl.sheet_names[0]
    # Read without header to get raw rows
    raw = xl.parse(sheet, header=None, nrows=max_scan)

    all_aliases = set()
    for aliases in COLUMN_ALIASES.values():
        all_aliases.update(aliases)

    best_row = 0
    best_score = 0

    for row_idx in range(len(raw)):
        row_values = raw.iloc[row_idx].dropna().astype(str)
        score = sum(
            1 for v in row_values
            if _normalize_col(v) in all_aliases
        )
        if score > best_score:
            best_score = score
            best_row = row_idx

    return best_row if best_score > 0 else 0


def auto_map_columns(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    """
    Attempt to automatically map DataFrame columns to canonical names.
    Returns a dict: canonical_key -> actual_column_name (or None if not found).
    Each source column is assigned to at most one canonical key (first match wins).
    """
    normalized_df_cols = {_normalize_col(c): c for c in df.columns}
    mapping: Dict[str, Optional[str]] = {}
    used_cols: set = set()

    for canonical, aliases in COLUMN_ALIASES.items():
        found = None
        for alias in aliases:
            if alias in normalized_df_cols:
                col = normalized_df_cols[alias]
                if col not in used_cols:
                    found = col
                    used_cols.add(col)
                    break
        mapping[canonical] = found

    return mapping


def apply_mapping(df: pd.DataFrame, mapping: Dict[str, Optional[str]]) -> pd.DataFrame:
    """
    Rename and select columns based on the provided mapping.
    Raises ValueError if a required column is missing.
    Only uses mapping entries whose source column actually exists in df
    (guards against stale mappings from a different sheet).
    """
    # Keep only mapping entries whose column exists in df
    valid_mapping = {k: v for k, v in mapping.items() if v and v in df.columns}

    # If valid_mapping is mostly empty, try auto-mapping from scratch
    if len(valid_mapping) < 2:
        valid_mapping = {k: v for k, v in auto_map_columns(df).items() if v}

    required = {"date", "ticker", "type", "quantity", "price"}
    missing = [k for k in required if k not in valid_mapping]
    if missing:
        raise ValueError(
            f"Colonnes obligatoires manquantes ou non mappées : "
            f"{[CANONICAL_COLUMNS[m] for m in missing]}"
        )

    rename: Dict[str, str] = {
        actual: CANONICAL_COLUMNS[canonical]
        for canonical, actual in valid_mapping.items()
    }

    result = df.rename(columns=rename)

    # Keep only canonical columns that were successfully mapped
    keep = [CANONICAL_COLUMNS[k] for k in valid_mapping]
    result = result[keep].copy()

    # Fill optional columns with defaults if absent
    if "Devise" not in result.columns:
        result["Devise"] = "USD"
    if "Pays" not in result.columns:
        result["Pays"] = "Inconnu"
    if "Entreprise" not in result.columns:
        result["Entreprise"] = result["Ticker"]

    return result


def normalize_types(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize the Type column to BUY or SELL."""
    def _map(val: str) -> str:
        v = str(val).strip().lower()
        if v in BUY_LABELS:
            return "BUY"
        if v in SELL_LABELS:
            return "SELL"
        return "UNKNOWN"

    df = df.copy()
    df["Type"] = df["Type"].apply(_map)
    return df


def normalize_data(df: pd.DataFrame) -> pd.DataFrame:
    """Convert types, parse dates, ensure numeric columns."""
    df = df.copy()

    # Parse dates — try both column names if two date columns exist
    date_col = "Date"
    df[date_col] = pd.to_datetime(df[date_col], dayfirst=True, errors="coerce")
    # If all NaT, try with dayfirst=False (MM/DD/YYYY files)
    if df[date_col].isna().all():
        df[date_col] = pd.to_datetime(df[date_col], dayfirst=False, errors="coerce")

    # Numeric conversion
    for col in ["Quantite", "Prix"]:
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", ".").str.replace(" ", ""),
                errors="coerce",
            )

    # Handle negative quantities:
    # Some systems encode sells as negative quantities.
    # If Type=SELL and Qty<0  -> take absolute value (normal case)
    # If Type=UNKNOWN and Qty<0 -> infer as SELL, take absolute value
    if "Quantite" in df.columns and "Type" in df.columns:
        neg_mask = df["Quantite"] < 0
        if neg_mask.any():
            # For rows already typed as SELL with negative qty: just abs()
            sell_neg = neg_mask & (df["Type"] == "SELL")
            df.loc[sell_neg, "Quantite"] = df.loc[sell_neg, "Quantite"].abs()
            # For UNKNOWN type with negative qty: infer as SELL
            unknown_neg = neg_mask & (df["Type"] == "UNKNOWN")
            df.loc[unknown_neg, "Type"] = "SELL"
            df.loc[unknown_neg, "Quantite"] = df.loc[unknown_neg, "Quantite"].abs()
            # For BUY with negative qty: still abs (likely data entry error)
            buy_neg = neg_mask & (df["Type"] == "BUY")
            df.loc[buy_neg, "Quantite"] = df.loc[buy_neg, "Quantite"].abs()

    # Strip strings
    for col in ["Ticker", "Devise", "Pays", "Entreprise"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.upper()

    return df


def load_excel(
    file, sheet_name: Optional[str] = None, header_row: Optional[int] = None
) -> Tuple[pd.DataFrame, List[str], int]:
    """
    Load an Excel file. Auto-detects the header row if not provided.
    Returns (df, sheet_names, detected_header_row).
    """
    xl = pd.ExcelFile(file, engine="openpyxl")
    sheets = xl.sheet_names
    sheet = sheet_name or sheets[0]

    if header_row is None:
        header_row = detect_header_row(file, sheet_name=sheet)

    df = xl.parse(sheet, header=header_row)
    return df, sheets, header_row


def parse_transactions(
    file,
    sheet_name: Optional[str] = None,
    column_mapping: Optional[Dict[str, Optional[str]]] = None,
    header_row: Optional[int] = None,
) -> Tuple[pd.DataFrame, Dict[str, Optional[str]], List[str]]:
    """
    Full pipeline: load Excel -> auto-map -> apply mapping -> normalize.

    Returns:
        df: cleaned DataFrame with canonical columns
        mapping: column mapping used (auto or provided)
        warnings: list of non-fatal warnings
    """
    xl = pd.ExcelFile(file, engine="openpyxl")
    sheet = sheet_name or xl.sheet_names[0]

    if header_row is None:
        header_row = detect_header_row(file, sheet_name=sheet)

    raw = xl.parse(sheet, header=header_row)

    warnings: List[str] = []

    user_mapping = column_mapping
    if column_mapping is None:
        column_mapping = auto_map_columns(raw)

    try:
        df = apply_mapping(raw, column_mapping)
    except ValueError:
        if user_mapping is None and header_row is not None:
            alt_header = detect_header_row(file, sheet_name=sheet)
            if alt_header != header_row:
                raw = xl.parse(sheet, header=alt_header)
                column_mapping = auto_map_columns(raw)
                df = apply_mapping(raw, column_mapping)
                header_row = alt_header
            else:
                raise
        else:
            raise

    df = normalize_types(df)
    df = normalize_data(df)

    # Warn about UNKNOWN types
    unknown_mask = df["Type"] == "UNKNOWN"
    if unknown_mask.any():
        warnings.append(
            f"{unknown_mask.sum()} ligne(s) avec type non reconnu (ni Achat ni Vente) "
            f"— elles seront ignorées."
        )
        df = df[~unknown_mask].copy()

    # Warn about NaT dates
    nat_mask = df["Date"].isna()
    if nat_mask.any():
        warnings.append(
            f"{nat_mask.sum()} ligne(s) avec date invalide — elles seront ignorées."
        )
        df = df[~nat_mask].copy()

    # Warn about NaN quantities or prices
    invalid_mask = df["Quantite"].isna() | df["Prix"].isna()
    if invalid_mask.any():
        warnings.append(
            f"{invalid_mask.sum()} ligne(s) avec quantité/prix invalide — ignorées."
        )
        df = df[~invalid_mask].copy()

    df = df.sort_values(["Date", "Ticker"]).reset_index(drop=True)
    df.index = df.index + 1  # 1-based index for display

    return df, column_mapping, warnings
