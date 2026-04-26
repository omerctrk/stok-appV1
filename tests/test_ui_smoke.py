from __future__ import annotations

import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

import app as stok_app_module


class UiSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = mock.MagicMock()
        self.real_temp = None
        self.root = None
        self.app = None

    def tearDown(self) -> None:
        if self.app is not None:
            try:
                self.app.kapat()
            except Exception:
                pass
        elif self.root is not None:
            try:
                self.root.destroy()
            except Exception:
                pass
        if self.real_temp is not None:
            self.real_temp.cleanup()

    def _create_app(self):
        import tempfile

        self.real_temp = tempfile.TemporaryDirectory()
        with mock.patch.object(
            stok_app_module,
            "uygulama_dizini",
            return_value=Path(self.real_temp.name),
        ), mock.patch.object(
            stok_app_module,
            "configure_logging",
            return_value=Path(self.real_temp.name) / "logs" / "app.log",
        ), mock.patch.object(
            stok_app_module.StokSistemi,
            "_csv_periyodik_kontrol",
            autospec=True,
            side_effect=lambda _self: None,
        ):
            try:
                self.root = tk.Tk()
            except tk.TclError as exc:
                self.skipTest(f"Tkinter kullanilamiyor: {exc}")
            self.root.withdraw()
            self.app = stok_app_module.StokSistemi(self.root)
            self.root.update_idletasks()
            return self.app

    def _destroy_new_toplevels(self):
        self.root.update_idletasks()
        for child in list(self.root.winfo_children()):
            if isinstance(child, tk.Toplevel):
                child.destroy()
        self.root.update_idletasks()

    def _hazir_urun_sec(self):
        self.app.inventory_service.record_purchase("KABLO", 5, 10, "adet")
        self.app.tabloyu_yenile()
        ilk = self.app.tree.get_children()[0]
        self.app.tree.selection_set(ilk)
        self.app.tree.focus(ilk)
        self.app._secim_yap()
        self.root.update_idletasks()

    def test_app_initializes(self) -> None:
        app_instance = self._create_app()
        self.assertIsNotNone(app_instance.tree)
        self.assertEqual(app_instance.root.title(), "AYDIN Elektrik Stok Sistemi")

    def test_report_window_opens_without_exception(self) -> None:
        self._create_app()
        self.app.rapor_ac()
        self.root.update_idletasks()
        self.assertTrue(any(isinstance(child, tk.Toplevel) for child in self.root.winfo_children()))
        self._destroy_new_toplevels()

    def test_details_window_opens_without_exception(self) -> None:
        self._create_app()
        self.app.gelismis_islemler_ac()
        self.root.update_idletasks()
        self.assertTrue(any(isinstance(child, tk.Toplevel) for child in self.root.winfo_children()))
        self._destroy_new_toplevels()

    def test_product_detail_window_opens_for_selected_product(self) -> None:
        self._create_app()
        self._hazir_urun_sec()
        self.app.urun_detayi_ac()
        self.root.update_idletasks()
        self.assertTrue(any(isinstance(child, tk.Toplevel) for child in self.root.winfo_children()))
        self._destroy_new_toplevels()

    def test_archive_window_opens_without_exception(self) -> None:
        self._create_app()
        self.app.arsiv_urunleri_ac()
        self.root.update_idletasks()
        self.assertTrue(any(isinstance(child, tk.Toplevel) for child in self.root.winfo_children()))
        self._destroy_new_toplevels()

    def test_system_info_window_opens_without_exception(self) -> None:
        self._create_app()
        self.app.sistem_bilgisi_ac()
        self.root.update_idletasks()
        self.assertTrue(any(isinstance(child, tk.Toplevel) for child in self.root.winfo_children()))
        self._destroy_new_toplevels()

    def test_report_window_layout_configures_without_exception(self) -> None:
        self._create_app()
        self.app.rapor_ac()
        self.root.update()
        self._destroy_new_toplevels()
