from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from stok_data import DatabaseManager
from stok_validators import (
    ValidationError,
    validate_archive_input,
    validate_product_name,
    validate_purchase_input,
    validate_return_input,
    validate_sale_input,
    validate_stock_adjustment_input,
)
from tests.support import ServiceTestCase


class DatabaseSchemaTests(ServiceTestCase):
    def test_schema_creates_tables_columns_and_indexes(self) -> None:
        tablo_adlari = {
            row["name"]
            for row in self.database.fetchall(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        self.assertTrue(
            {"products", "transactions", "csv_export_log", "backup_log"}.issubset(tablo_adlari)
        )

        product_kolonlari = {
            row["name"] for row in self.database.fetchall("PRAGMA table_info(products)")
        }
        transaction_kolonlari = {
            row["name"] for row in self.database.fetchall("PRAGMA table_info(transactions)")
        }
        self.assertTrue(
            {
                "urun",
                "adet",
                "maliyet",
                "birim",
                "min_stock",
                "category",
                "supplier",
                "barcode",
                "active",
                "created_at",
                "updated_at",
            }.issubset(product_kolonlari)
        )
        self.assertTrue({"birim", "neden"}.issubset(transaction_kolonlari))

        indeksler = {
            row["name"]
            for row in self.database.fetchall("PRAGMA index_list('products')")
        }
        self.assertIn("idx_products_active_urun", indeksler)
        self.assertIn("idx_products_barcode", indeksler)

    def test_old_schema_is_extended_without_breaking(self) -> None:
        self.database.close()
        legacy_path = self.base_dir / "legacy.db"
        legacy_conn = sqlite3.connect(legacy_path)
        try:
            legacy_conn.execute(
                """
                CREATE TABLE products (
                    urun TEXT PRIMARY KEY,
                    adet REAL NOT NULL,
                    maliyet REAL NOT NULL
                )
                """
            )
            legacy_conn.execute(
                """
                CREATE TABLE transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    urun TEXT NOT NULL,
                    adet REAL NOT NULL,
                    fiyat REAL NOT NULL,
                    maliyet REAL NOT NULL,
                    tip TEXT NOT NULL,
                    tarih TEXT NOT NULL
                )
                """
            )
            legacy_conn.execute(
                "CREATE TABLE csv_export_log (yil_ay TEXT PRIMARY KEY, tarih TEXT NOT NULL)"
            )
            legacy_conn.execute(
                "CREATE TABLE backup_log (gun TEXT PRIMARY KEY, tarih TEXT NOT NULL, dosya TEXT NOT NULL)"
            )
            legacy_conn.commit()
        finally:
            legacy_conn.close()

        upgraded = DatabaseManager(legacy_path)
        try:
            product_kolonlari = {
                row["name"] for row in upgraded.fetchall("PRAGMA table_info(products)")
            }
            transaction_kolonlari = {
                row["name"] for row in upgraded.fetchall("PRAGMA table_info(transactions)")
            }
            self.assertTrue({"min_stock", "category", "supplier", "barcode", "active"}.issubset(product_kolonlari))
            self.assertTrue({"birim", "neden"}.issubset(transaction_kolonlari))
        finally:
            upgraded.close()

    def test_transaction_context_rolls_back_on_error(self) -> None:
        with self.assertRaises(RuntimeError):
            with self.database.transaction():
                self.database.conn.execute(
                    "INSERT INTO products (urun, adet, maliyet, birim) VALUES (?, ?, ?, ?)",
                    ("TEST", 1, 10, "adet"),
                )
                raise RuntimeError("rollback")

        row = self.database.fetchone("SELECT urun FROM products WHERE urun = ?", ("TEST",))
        self.assertIsNone(row)

    def test_transaction_context_commits_on_success(self) -> None:
        with self.database.transaction():
            self.database.conn.execute(
                "INSERT INTO products (urun, adet, maliyet, birim) VALUES (?, ?, ?, ?)",
                ("TEST", 1, 10, "adet"),
            )

        row = self.database.fetchone("SELECT urun FROM products WHERE urun = ?", ("TEST",))
        self.assertIsNotNone(row)


class ValidatorTests(ServiceTestCase):
    def test_product_name_cannot_be_empty(self) -> None:
        with self.assertRaises(ValidationError):
            validate_product_name("   ")

    def test_invalid_unit_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_purchase_input("KABLO", 1, 10, "kutu")

    def test_zero_and_negative_values_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_purchase_input("KABLO", 0, 10, "adet")
        with self.assertRaises(ValidationError):
            validate_purchase_input("KABLO", 1, -10, "adet")

    def test_sale_cannot_exceed_stock(self) -> None:
        with self.assertRaises(ValidationError):
            validate_sale_input("KABLO", 6, 10, "adet", mevcut_adet=5)

    def test_return_cannot_exceed_stock_and_reason_is_required(self) -> None:
        with self.assertRaises(ValidationError):
            validate_return_input("KABLO", 6, 10, "adet", "iade", mevcut_adet=5)
        with self.assertRaises(ValidationError):
            validate_return_input("KABLO", 1, 10, "adet", "   ")

    def test_stock_adjustment_reason_is_required(self) -> None:
        with self.assertRaises(ValidationError):
            validate_stock_adjustment_input("KABLO", 1, "adet", " ")

    def test_archive_requires_reason(self) -> None:
        with self.assertRaises(ValidationError):
            validate_archive_input("KABLO", " ")

    def test_excessive_numbers_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_purchase_input("KABLO", 1_000_001, 10, "adet")
        with self.assertRaises(ValidationError):
            validate_purchase_input("KABLO", 1, 1_000_000_001, "adet")
