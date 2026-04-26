from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path


class DatabaseManager:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        try:
            self.conn.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass
        self.conn.execute("PRAGMA synchronous = NORMAL")
        self.cursor = self.conn.cursor()
        self._prepare_schema()

    def _prepare_schema(self) -> None:
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                urun        TEXT PRIMARY KEY,
                adet        REAL    NOT NULL,
                maliyet     REAL    NOT NULL,
                birim       TEXT    NOT NULL DEFAULT 'adet',
                min_stock   REAL    NOT NULL DEFAULT 0,
                category    TEXT    NOT NULL DEFAULT '',
                supplier    TEXT    NOT NULL DEFAULT '',
                barcode     TEXT    NOT NULL DEFAULT '',
                active      INTEGER NOT NULL DEFAULT 1,
                created_at  TEXT    NOT NULL DEFAULT '',
                updated_at  TEXT    NOT NULL DEFAULT ''
            )
            """
        )
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                urun    TEXT    NOT NULL,
                adet    REAL    NOT NULL,
                fiyat   REAL    NOT NULL,
                maliyet REAL    NOT NULL,
                tip     TEXT    NOT NULL,
                tarih   TEXT    NOT NULL,
                birim   TEXT    NOT NULL DEFAULT 'adet',
                neden   TEXT    NOT NULL DEFAULT ''
            )
            """
        )
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS csv_export_log (
                yil_ay  TEXT PRIMARY KEY,
                tarih   TEXT NOT NULL
            )
            """
        )
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS backup_log (
                gun     TEXT PRIMARY KEY,
                tarih   TEXT NOT NULL,
                dosya   TEXT NOT NULL
            )
            """
        )
        self.conn.commit()

        self._ensure_column("products", "birim", "TEXT NOT NULL DEFAULT 'adet'")
        self._ensure_column("products", "min_stock", "REAL NOT NULL DEFAULT 0")
        self._ensure_column("products", "category", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("products", "supplier", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("products", "barcode", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("products", "active", "INTEGER NOT NULL DEFAULT 1")
        self._ensure_column("products", "created_at", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("products", "updated_at", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("transactions", "birim", "TEXT NOT NULL DEFAULT 'adet'")
        self._ensure_column("transactions", "neden", "TEXT NOT NULL DEFAULT ''")

        self.cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_products_active_urun ON products (active, urun)"
        )
        self.cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_products_birim_urun ON products (birim, urun)"
        )
        self.cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_products_barcode ON products (barcode)"
        )
        self.cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_products_category_urun ON products (category, urun)"
        )
        self.cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_tarih ON transactions (tarih)"
        )
        self.cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_urun_tarih ON transactions (urun, tarih DESC)"
        )
        self.cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_tip_tarih ON transactions (tip, tarih DESC)"
        )
        self.conn.commit()

    def _ensure_column(self, table_name: str, column_name: str, definition: str) -> None:
        try:
            self.cursor.execute(
                f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
            )
            self.conn.commit()
        except sqlite3.OperationalError:
            pass

    def fetchone(self, sorgu: str, params=()):
        return self.conn.execute(sorgu, params).fetchone()

    def fetchall(self, sorgu: str, params=()):
        return self.conn.execute(sorgu, params).fetchall()

    @contextmanager
    def transaction(self):
        try:
            self.conn.execute("BEGIN")
            yield self.conn
        except Exception:
            self.conn.rollback()
            raise
        else:
            self.conn.commit()

    def close(self) -> None:
        self.conn.close()
