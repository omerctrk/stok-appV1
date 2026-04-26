from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from stok_data import DatabaseManager
from stok_utils import EPSILON, TARIH_FORMATI


PRODUCT_SELECT_FIELDS = """
    urun,
    adet,
    maliyet,
    birim,
    min_stock,
    category,
    supplier,
    barcode,
    active,
    created_at,
    updated_at
"""


class ProductRepository:
    """Encapsulates product table reads and writes."""

    def __init__(self, database: DatabaseManager):
        self.database = database

    def _select_products_sql(self) -> str:
        return f"SELECT {PRODUCT_SELECT_FIELDS} FROM products"

    def list_products(self, active_only: bool = True) -> list[sqlite3.Row]:
        sorgu = self._select_products_sql()
        params: list[object] = []
        if active_only:
            sorgu += " WHERE active = 1"
        sorgu += " ORDER BY CASE WHEN ABS(adet) <= ? THEN 1 ELSE 0 END, urun ASC"
        params.append(EPSILON)
        return self.database.fetchall(sorgu, params)

    def list_archived_products(self) -> list[sqlite3.Row]:
        return self.database.fetchall(
            f"""
            {self._select_products_sql()}
            WHERE active = 0
            ORDER BY urun ASC
            """
        )

    def list_zero_stock_active_products(self) -> list[sqlite3.Row]:
        return self.database.fetchall(
            f"""
            {self._select_products_sql()}
            WHERE active = 1 AND ABS(adet) <= ?
            ORDER BY updated_at DESC, urun ASC
            """,
            (EPSILON,),
        )

    def get_by_name(
        self,
        urun: str,
        include_inactive: bool = True,
    ) -> Optional[sqlite3.Row]:
        sorgu = f"""
            {self._select_products_sql()}
            WHERE urun = ?
        """
        params = [urun]
        if not include_inactive:
            sorgu += " AND active = 1"
        return self.database.fetchone(sorgu, params)

    def insert_product(
        self,
        urun: str,
        adet: float,
        maliyet: float,
        birim: str,
        min_stock: float,
        category: str,
        supplier: str,
        barcode: str,
        active: int,
        created_at: str,
        updated_at: str,
    ) -> None:
        self.database.conn.execute(
            """
            INSERT INTO products (
                urun,
                adet,
                maliyet,
                birim,
                min_stock,
                category,
                supplier,
                barcode,
                active,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                urun,
                adet,
                maliyet,
                birim,
                min_stock,
                category,
                supplier,
                barcode,
                active,
                created_at,
                updated_at,
            ),
        )

    def update_product(
        self,
        urun: str,
        adet: float,
        maliyet: float,
        birim: str,
        min_stock: float,
        category: str,
        supplier: str,
        barcode: str,
        active: int,
        updated_at: str,
    ) -> None:
        self.database.conn.execute(
            """
            UPDATE products
            SET
                adet = ?,
                maliyet = ?,
                birim = ?,
                min_stock = ?,
                category = ?,
                supplier = ?,
                barcode = ?,
                active = ?,
                updated_at = ?
            WHERE urun = ?
            """,
            (
                adet,
                maliyet,
                birim,
                min_stock,
                category,
                supplier,
                barcode,
                active,
                updated_at,
                urun,
            ),
        )

    def update_product_metadata(
        self,
        urun: str,
        min_stock: float,
        category: str,
        supplier: str,
        barcode: str,
        updated_at: str,
    ) -> None:
        self.database.conn.execute(
            """
            UPDATE products
            SET
                min_stock = ?,
                category = ?,
                supplier = ?,
                barcode = ?,
                updated_at = ?
            WHERE urun = ?
            """,
            (min_stock, category, supplier, barcode, updated_at, urun),
        )

    def rename_product(self, old_name: str, new_name: str, updated_at: str) -> None:
        self.database.conn.execute(
            """
            UPDATE products
            SET urun = ?, updated_at = ?
            WHERE urun = ?
            """,
            (new_name, updated_at, old_name),
        )

    def delete_product(self, urun: str) -> None:
        self.database.conn.execute("DELETE FROM products WHERE urun = ?", (urun,))

    def count_products(self, active_only: Optional[bool] = None) -> int:
        sorgu = "SELECT COUNT(*) AS toplam FROM products"
        params: list[object] = []
        if active_only is True:
            sorgu += " WHERE active = 1"
        elif active_only is False:
            sorgu += " WHERE active = 0"
        satir = self.database.fetchone(sorgu, params)
        return int(satir["toplam"]) if satir else 0


class TransactionRepository:
    """Encapsulates transaction table reads and writes."""

    def __init__(self, database: DatabaseManager):
        self.database = database

    def get_last_transaction(self, urun: str) -> Optional[sqlite3.Row]:
        return self.database.fetchone(
            """
            SELECT id, tarih, urun, tip, adet, fiyat, maliyet, birim, neden
            FROM transactions
            WHERE urun = ?
            ORDER BY tarih DESC, id DESC
            LIMIT 1
            """,
            (urun,),
        )

    def get_last_transaction_by_type(self, urun: str, tip: str) -> Optional[sqlite3.Row]:
        return self.database.fetchone(
            """
            SELECT id, tarih, urun, tip, adet, fiyat, maliyet, birim, neden
            FROM transactions
            WHERE urun = ? AND tip = ?
            ORDER BY tarih DESC, id DESC
            LIMIT 1
            """,
            (urun, tip),
        )

    def insert_transaction(
        self,
        urun: str,
        adet: float,
        fiyat: float,
        maliyet: float,
        tip: str,
        tarih: str,
        birim: str,
        neden: str = "",
    ) -> None:
        self.database.conn.execute(
            """
            INSERT INTO transactions (urun, adet, fiyat, maliyet, tip, tarih, birim, neden)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (urun, adet, fiyat, maliyet, tip, tarih, birim, neden),
        )

    def delete_by_product(self, urun: str) -> None:
        self.database.conn.execute("DELETE FROM transactions WHERE urun = ?", (urun,))

    def rename_product(self, old_name: str, new_name: str) -> None:
        self.database.conn.execute(
            "UPDATE transactions SET urun = ? WHERE urun = ?",
            (new_name, old_name),
        )

    def get_transaction_rows(
        self,
        baslangic: datetime,
        bitis: datetime,
        urun_filtre: str = "",
        descending: bool = True,
    ) -> list[sqlite3.Row]:
        sira = "DESC" if descending else "ASC"
        sorgu = """
            SELECT id, tarih, urun, tip, adet, fiyat, maliyet, birim, neden
            FROM transactions
            WHERE tarih >= ? AND tarih < ?
        """
        params = [baslangic.strftime(TARIH_FORMATI), bitis.strftime(TARIH_FORMATI)]
        if urun_filtre:
            sorgu += " AND urun LIKE ?"
            params.append(f"%{urun_filtre}%")
        sorgu += f" ORDER BY tarih {sira}, id {sira}"
        return self.database.fetchall(sorgu, params)

    def get_min_transaction_date(self) -> Optional[sqlite3.Row]:
        return self.database.fetchone("SELECT MIN(tarih) AS min_tarih FROM transactions")

    def count_transactions(self) -> int:
        satir = self.database.fetchone("SELECT COUNT(*) AS toplam FROM transactions")
        return int(satir["toplam"]) if satir else 0


class ReportRepository:
    """Encapsulates non-transaction reporting and backup bookkeeping tables."""

    def __init__(self, database: DatabaseManager):
        self.database = database

    def csv_export_log_exists(self, yil_ay: str) -> bool:
        return (
            self.database.fetchone(
                "SELECT 1 FROM csv_export_log WHERE yil_ay = ?",
                (yil_ay,),
            )
            is not None
        )

    def upsert_csv_export_log(self, yil_ay: str, tarih: str) -> None:
        self.database.conn.execute(
            "INSERT OR REPLACE INTO csv_export_log (yil_ay, tarih) VALUES (?, ?)",
            (yil_ay, tarih),
        )

    def get_backup_log(self, gun: str) -> Optional[sqlite3.Row]:
        return self.database.fetchone(
            "SELECT gun, tarih, dosya FROM backup_log WHERE gun = ?",
            (gun,),
        )

    def upsert_backup_log(self, gun: str, tarih: str, dosya: str) -> None:
        self.database.conn.execute(
            """
            INSERT OR REPLACE INTO backup_log (gun, tarih, dosya)
            VALUES (?, ?, ?)
            """,
            (gun, tarih, dosya),
        )
