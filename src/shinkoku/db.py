"""Database initialization and connection management."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection(db_path: str) -> sqlite3.Connection:
    """Create a connection with WAL mode and foreign keys enabled."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> sqlite3.Connection:
    """Initialize the database: create file, apply schema, return connection."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = get_connection(db_path)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    # schema.sql は追加カラムへのインデックスを含むため、既存DBは先にカラムを追加する
    _migrate(conn)
    conn.executescript(schema_sql)
    conn.commit()
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    """既存DBに新しいカラムを追加するマイグレーション。テーブルが未作成なら何もしない。"""
    # journals.counterparty カラム追加（電帳法 検索機能要件: 取引先検索）
    cols = {row[1] for row in conn.execute("PRAGMA table_info(journals)").fetchall()}
    if cols and "counterparty" not in cols:
        conn.execute("ALTER TABLE journals ADD COLUMN counterparty TEXT")

    # housing_loan_details: 重複適用（中古購入＋リフォーム同時）対応カラム追加
    hl_cols = {row[1] for row in conn.execute("PRAGMA table_info(housing_loan_details)").fetchall()}
    if hl_cols and "dual_application_group" not in hl_cols:
        conn.execute("ALTER TABLE housing_loan_details ADD COLUMN dual_application_group TEXT")
    if hl_cols and "cost_for_proration" not in hl_cols:
        conn.execute(
            "ALTER TABLE housing_loan_details "
            "ADD COLUMN cost_for_proration INTEGER NOT NULL DEFAULT 0"
        )
    # housing_loan_details: R10以後入居の新築省エネ基準適合住宅の建築確認要件（令和8年度改正）
    if hl_cols and "has_pre_r10_building_permit" not in hl_cols:
        conn.execute(
            "ALTER TABLE housing_loan_details "
            "ADD COLUMN has_pre_r10_building_permit INTEGER NOT NULL DEFAULT 0"
        )
