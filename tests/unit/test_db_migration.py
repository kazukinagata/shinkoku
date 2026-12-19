"""既存DBのマイグレーションのテスト。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from shinkoku.db import init_db

OLD_SCHEMA = Path(__file__).parents[1] / "fixtures" / "schema_v0_1_0.sql"


def _create_old_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.executescript(OLD_SCHEMA.read_text(encoding="utf-8"))
    conn.execute("INSERT INTO fiscal_years (year) VALUES (2025)")
    conn.execute(
        "INSERT INTO journals (fiscal_year, date, description) VALUES (2025, '2025-04-01', '旧仕訳')"
    )
    conn.commit()
    conn.close()


def _layout(conn: sqlite3.Connection) -> tuple[dict[str, set[tuple]], set[str]]:
    """テーブルごとのカラム定義（順序を除く）とインデックス名を返す。"""
    rows = conn.execute("SELECT type, name FROM sqlite_master").fetchall()
    tables = {
        name: {tuple(col)[1:] for col in conn.execute(f"PRAGMA table_info({name})")}
        for kind, name in rows
        if kind == "table"
    }
    return tables, {name for kind, name in rows if kind == "index"}


def test_old_db_gets_same_layout_as_new_db(tmp_path: Path) -> None:
    """v0.1.0 のDBを開くと、新規DBと同じテーブル・カラム・インデックスになる。"""
    old_path = str(tmp_path / "old.db")
    _create_old_db(old_path)

    old = init_db(old_path)
    new = init_db(str(tmp_path / "new.db"))

    assert _layout(old) == _layout(new)
    old.close()
    new.close()


def test_old_db_keeps_rows_when_opened_twice(tmp_path: Path) -> None:
    """移行後も、続けて開き直しても、既存の仕訳が残る。"""
    db_path = str(tmp_path / "old.db")
    _create_old_db(db_path)

    for _ in range(2):
        conn = init_db(db_path)
        rows = conn.execute("SELECT date, description, counterparty FROM journals").fetchall()
        conn.close()
        assert [tuple(row) for row in rows] == [("2025-04-01", "旧仕訳", None)]
