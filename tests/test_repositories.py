from __future__ import annotations

from datetime import datetime

from tests.support import ServiceTestCase


class RepositoryTests(ServiceTestCase):
    def test_product_count_helpers_respect_active_filter(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 10, "adet")
        self.inventory_service.record_purchase("AMPUL", 3, 20, "adet")
        self.inventory_service.record_sale("AMPUL", 3, 30, "adet")
        self.inventory_service.archive_product("AMPUL", "Pasif")

        self.assertEqual(self.product_repository.count_products(), 2)
        self.assertEqual(self.product_repository.count_products(active_only=True), 1)
        self.assertEqual(self.product_repository.count_products(active_only=False), 1)

    def test_transaction_count_helper_returns_total(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 10, "adet")
        self.inventory_service.record_sale("KABLO", 2, 20, "adet")
        self.inventory_service.reduce_stock("KABLO", 1, "Sayim")

        self.assertEqual(self.transaction_repository.count_transactions(), 3)

    def test_last_transaction_by_type_returns_latest_matching_row(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 10, "adet")
        self.inventory_service.record_purchase("KABLO", 2, 15, "adet")
        self.inventory_service.record_sale("KABLO", 1, 20, "adet")
        self.inventory_service.record_sale("KABLO", 1, 25, "adet")
        self.inventory_service.record_sale_return("KABLO", 1, 999, "adet", "Iade")

        son_alis = self.transaction_repository.get_last_transaction_by_type("KABLO", "alim")
        son_satis = self.transaction_repository.get_last_transaction_by_type("KABLO", "satis")

        self.assertIsNotNone(son_alis)
        self.assertIsNotNone(son_satis)
        self.assertEqual(float(son_alis["fiyat"]), 15.0)
        self.assertEqual(float(son_satis["fiyat"]), 25.0)

    def test_product_repository_rename_updates_products_table(self) -> None:
        self.inventory_service.record_purchase("ESKI", 2, 10, "adet")

        with self.database.transaction():
            self.product_repository.rename_product("ESKI", "YENI", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        self.assertIsNone(self.product_repository.get_by_name("ESKI"))
        self.assertIsNotNone(self.product_repository.get_by_name("YENI"))

    def test_transaction_repository_rename_updates_transaction_rows(self) -> None:
        self.inventory_service.record_purchase("ESKI", 2, 10, "adet")
        self.inventory_service.record_sale("ESKI", 1, 20, "adet")

        with self.database.transaction():
            self.transaction_repository.rename_product("ESKI", "YENI")

        eski = self.transaction_repository.get_last_transaction("ESKI")
        yeni = self.transaction_repository.get_last_transaction("YENI")
        self.assertIsNone(eski)
        self.assertIsNotNone(yeni)

    def test_backup_log_returns_last_known_backup_for_latest_file(self) -> None:
        first_path = self.base_dir / "yedekler" / "stok_yedek_20260101_000000_a.db"
        second_path = self.base_dir / "yedekler" / "stok_yedek_20260101_000001_b.db"
        yollar = iter([first_path, second_path])
        self.backup_service._backup_dosya_yolu = lambda _neden: next(yollar)  # type: ignore[method-assign]

        self.backup_service.create_backup("ilk")
        self.backup_service.create_backup("ikinci")

        kayit = self.backup_service.get_last_backup_log()
        self.assertIsNotNone(kayit)
        self.assertEqual(kayit["dosya"], str(second_path))
