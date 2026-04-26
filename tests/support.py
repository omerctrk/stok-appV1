from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from stok_data import DatabaseManager
from stok_repositories import ProductRepository, ReportRepository, TransactionRepository
from stok_services import BackupService, CsvExportService, InventoryService, ReportService


class ServiceTestCase(unittest.TestCase):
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
