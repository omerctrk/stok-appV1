from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from stok_utils import ay_anahtari, sonraki_ay_ilk_gunu
from tests.support import ServiceTestCase


class BackupAndCsvTests(ServiceTestCase):
    def test_daily_backup_only_creates_once_per_day(self) -> None:
        first = self.backup_service.ensure_daily_backup("gunluk")
        second = self.backup_service.ensure_daily_backup("gunluk")

        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(len(self.backup_service.list_backups()), 1)

    def test_backup_retention_keeps_only_latest_limit(self) -> None:
        yollar = [
            self.base_dir / "yedekler" / f"stok_yedek_20260101_0000{i:02d}_{i}.db"
            for i in range(17)
        ]
        iterator = iter(yollar)
        self.backup_service._backup_dosya_yolu = lambda _neden: next(iterator)  # type: ignore[method-assign]

        for index in range(17):
            self.backup_service.create_backup(f"manuel_{index}")

        kalanlar = self.backup_service.list_backups()
        self.assertEqual(len(kalanlar), 15)
        self.assertFalse(yollar[0].exists())
        self.assertFalse(yollar[1].exists())
        self.assertTrue(yollar[-1].exists())

    def test_csv_empty_file_is_not_valid(self) -> None:
        today = date.today()
        dosya = self.csv_service.csv_dosya_yolu(today.year, today.month)
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_bytes(b"")
        self.assertFalse(self.csv_service.csv_dosyasi_gecerli_mi(today.year, today.month))

    def test_pending_csv_months_complete_log_if_file_exists(self) -> None:
        hedef_ay = self._hedef_ay()
        yil_ay = ay_anahtari(hedef_ay.year, hedef_ay.month)
        self._manuel_islem_ekle(hedef_ay)

        dosya = self.csv_service.csv_dosya_yolu(hedef_ay.year, hedef_ay.month)
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_text("ok", encoding="utf-8-sig")

        bekleyen = self.csv_service.bekleyen_csv_aylari()
        self.assertNotIn(yil_ay, bekleyen)
        self.assertTrue(self.csv_service.csv_log_kaydi_var_mi(yil_ay))

    def test_pending_csv_months_include_logged_but_missing_file(self) -> None:
        hedef_ay = self._hedef_ay()
        yil_ay = ay_anahtari(hedef_ay.year, hedef_ay.month)
        self._manuel_islem_ekle(hedef_ay)
        self.csv_service.csv_log_kaydi_yaz(yil_ay)

        bekleyen = self.csv_service.bekleyen_csv_aylari()
        self.assertIn(yil_ay, bekleyen)

    def test_csv_month_scope_starts_from_first_transaction_month(self) -> None:
        hedef_ay = self._hedef_ay()
        self._manuel_islem_ekle(hedef_ay)

        aylar = self.csv_service.kapsamdaki_csv_aylari()
        self.assertTrue(aylar)
        self.assertEqual(aylar[0], ay_anahtari(hedef_ay.year, hedef_ay.month))

    def _hedef_ay(self) -> date:
        bugun = date.today().replace(day=1)
        if bugun.month == 1:
            return date(bugun.year - 1, 12, 1)
        return date(bugun.year, bugun.month - 1, 1)

    def _manuel_islem_ekle(self, hedef_ay: date) -> None:
        sonraki_ay = sonraki_ay_ilk_gunu(hedef_ay)
        tarih = datetime(hedef_ay.year, hedef_ay.month, 10, 12, 0, 0).strftime("%Y-%m-%d %H:%M:%S")
        self.transaction_repository.insert_transaction(
            urun="KABLO",
            adet=1,
            fiyat=10,
            maliyet=10,
            tip="alim",
            tarih=tarih,
            birim="adet",
        )
        self.assertLess(hedef_ay, sonraki_ay)
