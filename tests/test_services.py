from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from stok_data import DatabaseManager
from stok_repositories import ProductRepository, ReportRepository, TransactionRepository
from stok_services import BackupService, CsvExportService, InventoryService, ReportService


class InventoryServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base_dir = Path(self.temp_dir.name)
        self.database = DatabaseManager(self.base_dir / "test.db")
        self.product_repository = ProductRepository(self.database)
        self.transaction_repository = TransactionRepository(self.database)
        self.report_repository = ReportRepository(self.database)
        self.inventory_service = InventoryService(
            self.database,
            self.product_repository,
            self.transaction_repository,
        )
        self.report_service = ReportService(self.transaction_repository)
        self.backup_service = BackupService(
            self.database,
            self.base_dir / "yedekler",
            self.report_repository,
        )
        self.csv_service = CsvExportService(
            self.database,
            self.report_repository,
            self.transaction_repository,
            self.report_service,
            self.base_dir / "raporlar",
        )

    def tearDown(self) -> None:
        self.database.close()
        self.temp_dir.cleanup()

    def _all_rows_summary(self) -> dict:
        rows = self.report_service.get_transaction_rows(
            datetime(2000, 1, 1),
            datetime(2100, 1, 1),
            descending=False,
        )
        return self.report_service.build_summary(rows)

    def test_purchase_updates_weighted_average_cost(self) -> None:
        self.inventory_service.record_purchase("KABLO", 10, 100, "adet")
        self.inventory_service.record_purchase("KABLO", 10, 200, "adet")

        row = self.inventory_service.get_product_record("KABLO", include_inactive=True)
        self.assertIsNotNone(row)
        self.assertEqual(float(row["adet"]), 20.0)
        self.assertEqual(float(row["maliyet"]), 150.0)

    def test_sale_uses_current_average_cost(self) -> None:
        self.inventory_service.record_purchase("KABLO", 10, 100, "adet")
        self.inventory_service.record_purchase("KABLO", 10, 200, "adet")
        self.inventory_service.record_sale("KABLO", 4, 250, "adet")

        son_hareket = self.inventory_service.get_last_transaction("KABLO")
        self.assertIsNotNone(son_hareket)
        self.assertEqual(son_hareket["tip"], "satis")
        self.assertEqual(float(son_hareket["maliyet"]), 150.0)

    def test_last_normal_purchase_and_sale_prices_ignore_returns(self) -> None:
        self.inventory_service.record_purchase("KABLO", 10, 100, "adet")
        self.inventory_service.record_purchase("KABLO", 5, 120, "adet")
        self.inventory_service.record_sale("KABLO", 4, 180, "adet")
        self.inventory_service.record_sale("KABLO", 1, 190, "adet")
        self.inventory_service.record_sale_return("KABLO", 1, 999, "adet", "Iade")
        self.inventory_service.record_purchase_return("KABLO", 1, 888, "adet", "Iade")

        son_alis = self.inventory_service.get_last_transaction_by_type("KABLO", "alim")
        son_satis = self.inventory_service.get_last_transaction_by_type("KABLO", "satis")

        self.assertIsNotNone(son_alis)
        self.assertIsNotNone(son_satis)
        self.assertEqual(float(son_alis["fiyat"]), 120.0)
        self.assertEqual(float(son_satis["fiyat"]), 190.0)

    def test_sale_return_increases_stock(self) -> None:
        self.inventory_service.record_purchase("KABLO", 10, 100, "adet")
        self.inventory_service.record_sale("KABLO", 4, 150, "adet")
        self.inventory_service.record_sale_return("KABLO", 2, 150, "adet", "Musteri iadesi")

        row = self.inventory_service.get_product_record("KABLO", include_inactive=True)
        self.assertEqual(float(row["adet"]), 8.0)

        son_hareket = self.inventory_service.get_last_transaction("KABLO")
        self.assertEqual(son_hareket["tip"], "satis_iade")
        self.assertEqual(son_hareket["neden"], "Musteri iadesi")

    def test_purchase_return_decreases_stock(self) -> None:
        self.inventory_service.record_purchase("AMPUL", 10, 20, "adet")
        self.inventory_service.record_purchase_return("AMPUL", 3, 20, "adet", "Tedarikci iadesi")

        row = self.inventory_service.get_product_record("AMPUL", include_inactive=True)
        self.assertEqual(float(row["adet"]), 7.0)

        son_hareket = self.inventory_service.get_last_transaction("AMPUL")
        self.assertEqual(son_hareket["tip"], "alim_iade")
        self.assertEqual(son_hareket["neden"], "Tedarikci iadesi")

    def test_purchase_return_cannot_exceed_stock(self) -> None:
        self.inventory_service.record_purchase("SIGORTA", 2, 40, "adet")
        with self.assertRaises(ValueError):
            self.inventory_service.record_purchase_return(
                "SIGORTA",
                3,
                40,
                "adet",
                "Fazla iade denemesi",
            )

    def test_reduce_stock_records_correction(self) -> None:
        self.inventory_service.record_purchase("SIGORTA", 8, 20, "adet")
        self.inventory_service.reduce_stock("SIGORTA", 3, "Sayim farki")

        row = self.inventory_service.get_product_record("SIGORTA", include_inactive=True)
        self.assertEqual(float(row["adet"]), 5.0)

        son_hareket = self.inventory_service.get_last_transaction("SIGORTA")
        self.assertEqual(son_hareket["tip"], "duzeltme")
        self.assertEqual(son_hareket["neden"], "Sayim farki")

    def test_product_metadata_defaults_and_updates_are_preserved(self) -> None:
        self.inventory_service.record_purchase("AMPUL", 5, 25, "adet")
        row = self.inventory_service.get_product_record("AMPUL", include_inactive=True)
        self.assertEqual(float(row["min_stock"]), 5.0)
        self.assertEqual(row["category"], "")
        self.assertEqual(row["supplier"], "")
        self.assertEqual(row["barcode"], "")

        self.inventory_service.update_product_metadata(
            "AMPUL",
            min_stock=12,
            category="AYDINLATMA",
            supplier="TEDARIKCI A",
            barcode="869000000001",
        )
        self.inventory_service.record_sale("AMPUL", 1, 30, "adet")

        updated = self.inventory_service.get_product_record("AMPUL", include_inactive=True)
        self.assertEqual(float(updated["min_stock"]), 12.0)
        self.assertEqual(updated["category"], "AYDINLATMA")
        self.assertEqual(updated["supplier"], "TEDARIKCI A")
        self.assertEqual(updated["barcode"], "869000000001")

    def test_rename_updates_products_and_transactions(self) -> None:
        self.inventory_service.record_purchase("ESKI KABLO", 5, 50, "adet")
        self.inventory_service.record_sale("ESKI KABLO", 2, 80, "adet")

        self.inventory_service.rename_product(" eski   kablo ", " yeni kablo ")

        yeni = self.inventory_service.get_product_record("YENI KABLO", include_inactive=True)
        eski = self.inventory_service.get_product_record("ESKI KABLO", include_inactive=True)
        self.assertIsNone(eski)
        self.assertIsNotNone(yeni)
        self.assertEqual(float(yeni["adet"]), 3.0)
        self.assertEqual(yeni["birim"], "adet")

        son_hareket = self.inventory_service.get_last_transaction("YENI KABLO")
        self.assertIsNotNone(son_hareket)
        self.assertEqual(son_hareket["urun"], "YENI KABLO")

    def test_rename_to_existing_product_name_is_rejected(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 50, "adet")
        self.inventory_service.record_purchase("AMPUL", 3, 20, "adet")

        with self.assertRaises(ValueError):
            self.inventory_service.rename_product("KABLO", "AMPUL")

    def test_rename_preserves_metadata_and_active_state(self) -> None:
        self.inventory_service.record_purchase("DUY", 4, 15, "adet")
        self.inventory_service.update_product_metadata(
            "DUY",
            min_stock=9,
            category="ELEKTRIK",
            supplier="TEDARIKCI",
            barcode="12345",
        )
        self.inventory_service.record_sale("DUY", 4, 30, "adet")
        self.inventory_service.archive_product("DUY", "Pasif")

        self.inventory_service.rename_product("DUY", "DUY YENI")

        kayit = self.inventory_service.get_product_record("DUY YENI", include_inactive=True)
        self.assertIsNotNone(kayit)
        self.assertEqual(float(kayit["adet"]), 0.0)
        self.assertEqual(float(kayit["maliyet"]), 15.0)
        self.assertEqual(kayit["birim"], "adet")
        self.assertEqual(float(kayit["min_stock"]), 9.0)
        self.assertEqual(kayit["category"], "ELEKTRIK")
        self.assertEqual(kayit["supplier"], "TEDARIKCI")
        self.assertEqual(kayit["barcode"], "12345")
        self.assertEqual(int(kayit["active"]), 0)

    def test_archive_suggestions_follow_zero_stock_state(self) -> None:
        self.inventory_service.record_purchase("PRIZ", 2, 30, "adet")
        self.assertFalse(self.inventory_service.needs_archive_suggestion("PRIZ"))
        self.assertEqual(self.inventory_service.list_archive_suggestions(), [])

        self.inventory_service.record_sale("PRIZ", 2, 45, "adet")
        self.assertTrue(self.inventory_service.needs_archive_suggestion("PRIZ"))

        suggestions = self.inventory_service.list_archive_suggestions()
        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0]["urun"], "PRIZ")

        self.inventory_service.archive_product("PRIZ", "Kullanim disi")
        self.assertFalse(self.inventory_service.needs_archive_suggestion("PRIZ"))
        self.assertEqual(self.inventory_service.list_archive_suggestions(), [])

    def test_archive_restore_and_permanent_delete_keep_rules(self) -> None:
        self.inventory_service.record_purchase("DUY", 1, 10, "adet")
        self.inventory_service.record_sale("DUY", 1, 18, "adet")
        self.inventory_service.archive_product("DUY", "Pasif urun")

        archived = self.inventory_service.get_product_record("DUY", include_inactive=True)
        self.assertEqual(int(archived["active"]), 0)

        self.inventory_service.restore_product("DUY")
        restored = self.inventory_service.get_product_record("DUY", include_inactive=True)
        self.assertEqual(int(restored["active"]), 1)

        self.inventory_service.archive_product("DUY", "Yeniden pasif")
        self.inventory_service.delete_product_permanently("DUY")
        deleted = self.inventory_service.get_product_record("DUY", include_inactive=True)
        self.assertIsNone(deleted)

    def test_reporting_summary_and_csv_include_extended_metrics(self) -> None:
        self.inventory_service.record_purchase("KABLO", 10, 100, "adet")
        self.inventory_service.record_purchase("AMPUL", 20, 50, "adet")
        self.inventory_service.record_sale("KABLO", 6, 150, "adet")
        self.inventory_service.record_sale("AMPUL", 2, 80, "adet")
        self.inventory_service.record_sale("AMPUL", 1, 70, "adet")

        summary = self._all_rows_summary()
        self.assertEqual(summary["en_cok_satanlar"][0]["urun"], "KABLO")
        self.assertEqual(summary["en_az_satanlar"][0]["urun"], "AMPUL")
        self.assertEqual(summary["en_karli_urunler"][0]["urun"], "KABLO")

        yil = datetime.now().year
        ay = datetime.now().month
        self.assertTrue(self.csv_service.csv_olustur(yil, ay))
        icerik = self.csv_service.csv_dosya_yolu(yil, ay).read_text(encoding="utf-8-sig")
        self.assertIn("ONE CIKANLAR", icerik)
        self.assertIn("En Cok Satanlar", icerik)
        self.assertIn("En Karli Urunler", icerik)

    def test_reporting_summary_handles_returns(self) -> None:
        self.inventory_service.record_purchase("KABLO", 10, 100, "adet")
        self.inventory_service.record_sale("KABLO", 4, 150, "adet")
        self.inventory_service.record_sale_return("KABLO", 1, 150, "adet", "Musteri iadesi")
        self.inventory_service.record_purchase_return("KABLO", 2, 100, "adet", "Tedarikci iadesi")

        summary = self._all_rows_summary()
        self.assertEqual(summary["toplam_alim"], 800.0)
        self.assertEqual(summary["toplam_ciro"], 450.0)
        self.assertEqual(summary["toplam_cogs"], 300.0)
        self.assertEqual(summary["net_kar"], 150.0)
        self.assertEqual(summary["en_cok_satanlar"][0]["urun"], "KABLO")
        self.assertEqual(summary["en_cok_satanlar"][0]["adet"], 3.0)

    def test_silent_backup_returns_none_on_failure(self) -> None:
        blocker = self.base_dir / "blok.txt"
        blocker.write_text("x", encoding="utf-8")
        broken_backup = BackupService(self.database, blocker, self.report_repository)
        self.assertIsNone(broken_backup.create_backup_silent("broken"))

    def test_unicode_path_support_for_database_backup_and_csv(self) -> None:
        unicode_klasor_adi = "\u00f6zel_\u00e7al\u0131\u015fma"
        unicode_dir = self.base_dir / unicode_klasor_adi
        unicode_dir.mkdir()
        unicode_db = DatabaseManager(unicode_dir / "stok.db")
        try:
            product_repo = ProductRepository(unicode_db)
            transaction_repo = TransactionRepository(unicode_db)
            report_repo = ReportRepository(unicode_db)
            inventory = InventoryService(unicode_db, product_repo, transaction_repo)
            reports = ReportService(transaction_repo)
            backup = BackupService(unicode_db, unicode_dir / "yedekler", report_repo)
            csv_service = CsvExportService(
                unicode_db,
                report_repo,
                transaction_repo,
                reports,
                unicode_dir / "raporlar",
            )

            inventory.record_purchase("KABLO", 2, 50, "adet")
            inventory.record_sale("KABLO", 1, 80, "adet")

            backup_path = backup.create_backup("unicode")
            self.assertTrue(backup_path.exists())
            self.assertIn(unicode_klasor_adi, str(backup_path))

            yil = datetime.now().year
            ay = datetime.now().month
            self.assertTrue(csv_service.csv_olustur(yil, ay))
            csv_path = csv_service.csv_dosya_yolu(yil, ay)
            self.assertTrue(csv_path.exists())
            self.assertIn(unicode_klasor_adi, str(csv_path))
        finally:
            unicode_db.close()


if __name__ == "__main__":
    unittest.main()
