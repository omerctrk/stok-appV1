from __future__ import annotations

from unittest import mock

from tests.support import ServiceTestCase


class AtomicityTests(ServiceTestCase):
    def test_purchase_rolls_back_if_transaction_insert_fails(self) -> None:
        self.inventory_service.record_purchase("KABLO", 2, 10, "adet")

        with mock.patch.object(
            self.transaction_repository,
            "insert_transaction",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.record_purchase("KABLO", 3, 20, "adet")

        row = self.inventory_service.get_product_record("KABLO", include_inactive=True)
        self.assertEqual(float(row["adet"]), 2.0)
        self.assertEqual(float(row["maliyet"]), 10.0)

    def test_sale_rolls_back_if_transaction_insert_fails(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 10, "adet")

        with mock.patch.object(
            self.transaction_repository,
            "insert_transaction",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.record_sale("KABLO", 2, 20, "adet")

        row = self.inventory_service.get_product_record("KABLO", include_inactive=True)
        self.assertEqual(float(row["adet"]), 5.0)

    def test_sale_return_rolls_back_if_transaction_insert_fails(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 10, "adet")

        with mock.patch.object(
            self.transaction_repository,
            "insert_transaction",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.record_sale_return("KABLO", 1, 20, "adet", "Iade")

        row = self.inventory_service.get_product_record("KABLO", include_inactive=True)
        self.assertEqual(float(row["adet"]), 5.0)

    def test_purchase_return_rolls_back_if_transaction_insert_fails(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 10, "adet")

        with mock.patch.object(
            self.transaction_repository,
            "insert_transaction",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.record_purchase_return("KABLO", 1, 10, "adet", "Iade")

        row = self.inventory_service.get_product_record("KABLO", include_inactive=True)
        self.assertEqual(float(row["adet"]), 5.0)

    def test_stock_reduction_rolls_back_if_transaction_insert_fails(self) -> None:
        self.inventory_service.record_purchase("KABLO", 5, 10, "adet")

        with mock.patch.object(
            self.transaction_repository,
            "insert_transaction",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.reduce_stock("KABLO", 1, "Sayim")

        row = self.inventory_service.get_product_record("KABLO", include_inactive=True)
        self.assertEqual(float(row["adet"]), 5.0)

    def test_rename_rolls_back_if_transaction_rename_fails(self) -> None:
        self.inventory_service.record_purchase("ESKI", 5, 10, "adet")
        self.inventory_service.record_sale("ESKI", 1, 20, "adet")

        with mock.patch.object(
            self.transaction_repository,
            "rename_product",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.rename_product("ESKI", "YENI")

        self.assertIsNotNone(self.inventory_service.get_product_record("ESKI", include_inactive=True))
        self.assertIsNone(self.inventory_service.get_product_record("YENI", include_inactive=True))
        son = self.inventory_service.get_last_transaction("ESKI")
        self.assertIsNotNone(son)
        self.assertEqual(son["urun"], "ESKI")

    def test_archive_rolls_back_if_transaction_insert_fails(self) -> None:
        self.inventory_service.record_purchase("ESKI", 1, 10, "adet")
        self.inventory_service.record_sale("ESKI", 1, 20, "adet")

        with mock.patch.object(
            self.transaction_repository,
            "insert_transaction",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.archive_product("ESKI", "Pasif")

        row = self.inventory_service.get_product_record("ESKI", include_inactive=True)
        self.assertEqual(int(row["active"]), 1)

    def test_restore_rolls_back_if_transaction_insert_fails(self) -> None:
        self.inventory_service.record_purchase("ESKI", 1, 10, "adet")
        self.inventory_service.record_sale("ESKI", 1, 20, "adet")
        self.inventory_service.archive_product("ESKI", "Pasif")

        with mock.patch.object(
            self.transaction_repository,
            "insert_transaction",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.restore_product("ESKI")

        row = self.inventory_service.get_product_record("ESKI", include_inactive=True)
        self.assertEqual(int(row["active"]), 0)

    def test_permanent_delete_rolls_back_if_product_delete_fails(self) -> None:
        self.inventory_service.record_purchase("ESKI", 1, 10, "adet")
        self.inventory_service.record_sale("ESKI", 1, 20, "adet")
        self.inventory_service.archive_product("ESKI", "Pasif")

        with mock.patch.object(
            self.product_repository,
            "delete_product",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.inventory_service.delete_product_permanently("ESKI")

        row = self.inventory_service.get_product_record("ESKI", include_inactive=True)
        self.assertIsNotNone(row)
        self.assertIsNotNone(self.inventory_service.get_last_transaction("ESKI"))
