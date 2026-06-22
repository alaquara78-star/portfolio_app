"""
SQLite persistence layer: users, portfolios, column-mapping preferences.
Replaces the flat users.json file.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

_DB_PATH = Path(__file__).parent.parent / "portfolio_app.db"


def _conn() -> sqlite3.Connection:
    con = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con


def init_db() -> None:
    with _conn() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at    TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS portfolios (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id             INTEGER NOT NULL REFERENCES users(id),
                name                TEXT NOT NULL,
                created_at          TEXT NOT NULL,
                transactions_json   TEXT,
                column_mapping_json TEXT
            );
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id             INTEGER PRIMARY KEY REFERENCES users(id),
                dark_mode           INTEGER NOT NULL DEFAULT 0,
                column_mapping_json TEXT
            );
        """)


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# ── Auth ──────────────────────────────────────────────────────────────────────

def register(username: str, password: str) -> tuple[bool, str]:
    username = username.strip()
    if not username or not password:
        return False, "Nom d'utilisateur et mot de passe requis."
    if len(password) < 6:
        return False, "Le mot de passe doit contenir au moins 6 caractères."
    try:
        with _conn() as con:
            con.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, _hash(password), datetime.utcnow().isoformat()),
            )
        return True, "Compte créé avec succès !"
    except sqlite3.IntegrityError:
        return False, "Ce nom d'utilisateur est déjà pris."


def login(username: str, password: str) -> tuple[bool, str]:
    username = username.strip()
    with _conn() as con:
        row = con.execute(
            "SELECT password_hash FROM users WHERE username = ?", (username,)
        ).fetchone()
    if not row or row["password_hash"] != _hash(password):
        return False, "Nom d'utilisateur ou mot de passe incorrect."
    return True, "Connexion réussie."


def get_user_id(username: str) -> Optional[int]:
    with _conn() as con:
        row = con.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
    return int(row["id"]) if row else None


def migrate_from_json(json_path: Path) -> None:
    """One-time migration: import users.json hashes into SQLite."""
    if not json_path.exists():
        return
    import json as _json
    data = _json.loads(json_path.read_text(encoding="utf-8"))
    with _conn() as con:
        for username, info in data.items():
            try:
                con.execute(
                    "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                    (username, info.get("password_hash", ""), datetime.utcnow().isoformat()),
                )
            except sqlite3.IntegrityError:
                pass  # already migrated


# ── Preferences ───────────────────────────────────────────────────────────────

def get_preferences(user_id: int) -> dict:
    with _conn() as con:
        row = con.execute(
            "SELECT dark_mode, column_mapping_json FROM user_preferences WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        return {"dark_mode": False, "column_mapping": None}
    return {
        "dark_mode": bool(row["dark_mode"]),
        "column_mapping": json.loads(row["column_mapping_json"]) if row["column_mapping_json"] else None,
    }


def save_dark_mode(user_id: int, dark_mode: bool) -> None:
    with _conn() as con:
        con.execute("""
            INSERT INTO user_preferences (user_id, dark_mode, column_mapping_json)
            VALUES (?, ?, NULL)
            ON CONFLICT(user_id) DO UPDATE SET dark_mode = excluded.dark_mode
        """, (user_id, int(dark_mode)))


def save_column_mapping(user_id: int, column_mapping: dict) -> None:
    with _conn() as con:
        con.execute("""
            INSERT INTO user_preferences (user_id, dark_mode, column_mapping_json)
            VALUES (?, 0, ?)
            ON CONFLICT(user_id) DO UPDATE SET column_mapping_json = excluded.column_mapping_json
        """, (user_id, json.dumps(column_mapping)))


# ── Portfolios ────────────────────────────────────────────────────────────────

def list_portfolios(user_id: int) -> list[dict]:
    with _conn() as con:
        rows = con.execute(
            "SELECT id, name, created_at FROM portfolios WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    return [{"id": r["id"], "name": r["name"], "created_at": r["created_at"]} for r in rows]


def save_portfolio(user_id: int, name: str, transactions_df: pd.DataFrame, column_mapping: dict) -> int:
    tx_json = transactions_df.to_json(orient="records", date_format="iso") if transactions_df is not None else None
    with _conn() as con:
        cur = con.execute(
            """INSERT INTO portfolios
               (user_id, name, created_at, transactions_json, column_mapping_json)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, name, datetime.utcnow().isoformat(), tx_json, json.dumps(column_mapping)),
        )
        return int(cur.lastrowid)


def load_portfolio(portfolio_id: int, user_id: int) -> Optional[dict]:
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM portfolios WHERE id = ? AND user_id = ?",
            (portfolio_id, user_id),
        ).fetchone()
    if not row:
        return None
    df = None
    if row["transactions_json"]:
        import io as _io
        df = pd.read_json(_io.StringIO(row["transactions_json"]))
        if "Date" in df.columns:
            df["Date"] = pd.to_datetime(df["Date"])
    mapping = json.loads(row["column_mapping_json"]) if row["column_mapping_json"] else {}
    return {"id": row["id"], "name": row["name"], "transactions": df, "mapping": mapping}


def delete_portfolio(portfolio_id: int, user_id: int) -> bool:
    with _conn() as con:
        cur = con.execute(
            "DELETE FROM portfolios WHERE id = ? AND user_id = ?",
            (portfolio_id, user_id),
        )
    return cur.rowcount > 0


# ── Bootstrap ─────────────────────────────────────────────────────────────────

init_db()
migrate_from_json(Path(__file__).parent.parent / "users.json")
