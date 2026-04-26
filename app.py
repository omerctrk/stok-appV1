from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk
from typing import Optional

from stok_data import DatabaseManager
from stok_logging import configure_logging, get_logger
from stok_repositories import ProductRepository, ReportRepository, TransactionRepository
from stok_services import (
    BackupService,
    CsvExportService,
    InputParser,
    InventoryService,
    ReportService,
)
from stok_ui_maintenance import MaintenanceUiMixin
from stok_ui_reports import ReportsUiMixin
from stok_ui_stock import StockUiMixin
from stok_utils import (
    EPSILON,
    para,
    miktar_formatla,
    miktar_sayi_formatla,
    normalize_product_name,
    uygulama_dizini,
)


class StokSistemi(StockUiMixin, MaintenanceUiMixin, ReportsUiMixin):
    def __init__(self, root: tk.Tk):
        self.root = root
        self.base_dir = uygulama_dizini()
        self.db_path = self.base_dir / "stok.db"
        self.raporlar_dir = self.base_dir / "raporlar"
        self.yedekler_dir = self.base_dir / "yedekler"
        self.log_file = configure_logging(self.base_dir)
        self.logger = get_logger(__name__)

        self.sv_stok_filtre = tk.StringVar()
        self.sv_sifir_stoklari_goster = tk.BooleanVar(value=True)
        self.ana_stok_satirlari = []

        self.root.title("AYDIN Elektrik Stok Sistemi")
        self.root.geometry("1100x720")
        self.root.configure(bg="#f0f2f5")

        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except Exception:
                pass

        self._stil_ayarla()
        self.db_baglan()
        self.arayuz_olustur()
        self._acilis_yedegi_kontrol_et()
        self.tabloyu_yenile()
        self._csv_periyodik_kontrol()
        self.root.protocol("WM_DELETE_WINDOW", self.kapat)

    def _stil_ayarla(self):
        stil = ttk.Style()
        stil.theme_use("clam")

        stil.configure(
            "Treeview",
            background="#ffffff",
            foreground="#1a1a2e",
            rowheight=28,
            fieldbackground="#ffffff",
            font=("Segoe UI", 10),
        )
        stil.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background="#1a1a2e",
            foreground="#ffffff",
            relief="flat",
        )
        stil.map("Treeview", background=[("selected", "#4361ee")])

        for prefix, renk in [("Rapor", "#16213e"), ("Ozet", "#0f3460")]:
            stil.configure(
                f"{prefix}.Treeview",
                background="#ffffff",
                foreground="#1a1a2e",
                rowheight=24,
                fieldbackground="#ffffff",
                font=("Segoe UI", 9),
            )
            stil.configure(
                f"{prefix}.Treeview.Heading",
                font=("Segoe UI", 9, "bold"),
                background=renk,
                foreground="#ffffff",
                relief="flat",
            )

    def db_baglan(self):
        self.database = DatabaseManager(self.db_path)
        self.product_repository = ProductRepository(self.database)
        self.transaction_repository = TransactionRepository(self.database)
        self.report_repository = ReportRepository(self.database)

        self.inventory_service = InventoryService(
            self.database,
            self.product_repository,
            self.transaction_repository,
        )
        self.report_service = ReportService(self.transaction_repository)
        self.csv_service = CsvExportService(
            self.database,
            self.report_repository,
            self.transaction_repository,
            self.report_service,
            self.raporlar_dir,
        )
        self.backup_service = BackupService(
            self.database,
            self.yedekler_dir,
            self.report_repository,
        )
        self.input_parser = InputParser()

    def _urun_adi_temizle(self, metin: str) -> str:
        return normalize_product_name(metin)

    def _miktar_oku(self, metin: str, birim: str) -> float:
        return self.input_parser.parse_miktar(metin, birim)

    def _fiyat_oku(self, metin: str) -> float:
        return self.input_parser.parse_fiyat(metin)

    def _secili_urun_adi(self) -> Optional[str]:
        item = self.tree.focus()
        if not item:
            return None
        values = self.tree.item(item, "values")
        if not values:
            return None
        return values[0]

    @staticmethod
    def _tree_ilk_deger(tree: ttk.Treeview) -> Optional[str]:
        item = tree.focus()
        if not item:
            return None
        values = tree.item(item, "values")
        return values[0] if values else None

    @staticmethod
    def _tree_temizle(tree: ttk.Treeview) -> None:
        cocuklar = tree.get_children()
        if cocuklar:
            tree.delete(*cocuklar)

    @staticmethod
    def _pencereyi_ortala(pencere: tk.Toplevel) -> None:
        pencere.update_idletasks()
        genislik = pencere.winfo_width()
        yukseklik = pencere.winfo_height()
        ekran_genislik = pencere.winfo_screenwidth()
        ekran_yukseklik = pencere.winfo_screenheight()
        x = int((ekran_genislik / 2) - (genislik / 2))
        y = int((ekran_yukseklik / 2) - (yukseklik / 2))
        pencere.geometry(f"{genislik}x{yukseklik}+{x}+{y}")

    def _aktif_stok_satirlari(self):
        return list(self.inventory_service.list_products(active_only=True))

    def _filtrelenmis_stok_satirlari(self, satirlar):
        filtre = self.sv_stok_filtre.get().strip().upper()
        sifir_goster = self.sv_sifir_stoklari_goster.get()
        filtrelenmis = []
        for row in satirlar:
            adet = float(row["adet"])
            if not sifir_goster and abs(adet) <= EPSILON:
                continue
            if filtre and filtre not in row["urun"].upper():
                continue
            filtrelenmis.append(row)
        return filtrelenmis

    def _durum_bilgisi(self, row) -> tuple[str, str]:
        adet = float(row["adet"])
        if abs(adet) <= EPSILON:
            return "Stok Bitti", "sifir"
        min_stock = float(row["min_stock"]) if "min_stock" in row.keys() else 0.0
        if min_stock <= EPSILON:
            min_stock = self.inventory_service.default_min_stock_for_unit(row["birim"])
        kritik = adet <= min_stock
        if kritik:
            return "Kritik", "kritik"
        return "Normal", "normal"

    def _stok_ozeti_hesapla(self, satirlar) -> dict:
        toplam_urun = len(satirlar)
        sifir_stok = 0
        kritik_stok = 0
        toplam_deger = 0.0
        for row in satirlar:
            adet = float(row["adet"])
            maliyet = float(row["maliyet"])
            toplam_deger += adet * maliyet
            durum, _ = self._durum_bilgisi(row)
            if durum == "Stok Bitti":
                sifir_stok += 1
            elif durum == "Kritik":
                kritik_stok += 1
        return {
            "toplam_urun": toplam_urun,
            "sifir_stok": sifir_stok,
            "kritik_stok": kritik_stok,
            "toplam_deger": toplam_deger,
        }

    def _ana_ozeti_guncelle(self, satirlar, gorunen_satir_sayisi: int):
        ozet = self._stok_ozeti_hesapla(satirlar)
        self.lbl_ozet_toplam.config(
            text=f"Toplam urun: {ozet['toplam_urun']} | Gorunen: {gorunen_satir_sayisi}"
        )
        self.lbl_ozet_durum.config(
            text=f"Kritik: {ozet['kritik_stok']} | Stok bitti: {ozet['sifir_stok']}"
        )
        self.lbl_ozet_deger.config(
            text=f"Toplam stok degeri: {para(ozet['toplam_deger'])}"
        )

    def _yedek_durum_metni(self) -> str:
        bugun_kaydi = self.report_repository.get_backup_log(date.today().isoformat())
        if bugun_kaydi:
            return "Son yedek: Bugun alindi"
        if self.backup_service.list_backups():
            return "Yedekleme: Aktif"
        return "Yedekleme: Hazir"

    def _secili_urun_bilgisi_guncelle(self, urun: Optional[str] = None):
        if not hasattr(self, "lbl_secili_urun"):
            return

        urun = self._urun_adi_temizle(urun or self.entry_urun.get())
        if not urun:
            self.lbl_secili_urun.config(
                text="Secili urun: Yok | Listeden urun secin ya da yeni urun yazin."
            )
            if hasattr(self, "lbl_arsiv_oneri"):
                self.lbl_arsiv_oneri.config(text="")
            return

        kayit = self.inventory_service.get_product_record(urun, include_inactive=True)
        if not kayit:
            self.lbl_secili_urun.config(text=f"Secili urun: {urun} | Bu urun henuz kayitli degil.")
            if hasattr(self, "lbl_arsiv_oneri"):
                self.lbl_arsiv_oneri.config(text="")
            return

        son_alis = self.inventory_service.get_last_transaction_by_type(urun, "alim")
        son_satis = self.inventory_service.get_last_transaction_by_type(urun, "satis")
        son_alis_fiyati = para(float(son_alis["fiyat"])) if son_alis else "-"
        son_satis_fiyati = para(float(son_satis["fiyat"])) if son_satis else "-"
        durum = "Arsivde" if not int(kayit["active"]) else self._durum_bilgisi(kayit)[0]
        min_stock = float(kayit["min_stock"]) if "min_stock" in kayit.keys() else 0.0
        if min_stock <= EPSILON:
            min_stock = self.inventory_service.default_min_stock_for_unit(kayit["birim"])
        self.lbl_secili_urun.config(
            text=(
                f"Secili urun: {urun} | "
                f"Stok: {miktar_formatla(float(kayit['adet']), kayit['birim'])} | "
                f"Birim: {kayit['birim']} | "
                f"Ort. maliyet: {para(float(kayit['maliyet']))} | "
                f"Son alis: {son_alis_fiyati} | "
                f"Son satis: {son_satis_fiyati} | "
                f"Alt limit: {miktar_formatla(min_stock, kayit['birim'])} | "
                f"Durum: {durum}"
            )
        )
        if hasattr(self, "lbl_arsiv_oneri"):
            if self.inventory_service.needs_archive_suggestion(urun):
                self.lbl_arsiv_oneri.config(
                    text="Bu urunun stogu bitti. Isterseniz Detaylar > Bakim alanindan arsive alabilirsiniz."
                )
            else:
                self.lbl_arsiv_oneri.config(text="")

    def _acilis_yedegi_kontrol_et(self):
        try:
            self.backup_service.ensure_daily_backup_silent("acilis")
        except Exception:
            self.logger.exception("Acilis yedegi kontrolu basarisiz oldu.")
        finally:
            if hasattr(self, "lbl_yedek_durum"):
                self.lbl_yedek_durum.config(text=self._yedek_durum_metni())

    def _kritik_islem_oncesi_yedek(self):
        try:
            self.backup_service.ensure_daily_backup("gunluk")
        except Exception as exc:
            self.logger.exception("Kritik islem oncesi gunluk yedek alinamadi.")
            messagebox.showerror(
                "Yedek Alinamadi",
                "Islemden once gunluk yedek alinmaya calisildi ama basarisiz oldu.\n\n"
                f"Detay: {exc}",
            )
            return False
        if hasattr(self, "lbl_yedek_durum"):
            self.lbl_yedek_durum.config(text=self._yedek_durum_metni())
        return True

    def arayuz_olustur(self):
        baslik_fr = tk.Frame(self.root, bg="#1a1a2e", pady=12)
        baslik_fr.pack(fill="x")

        tk.Label(
            baslik_fr,
            text="AYDIN ELEKTRIK STOK SISTEMI",
            font=("Segoe UI", 14, "bold"),
            bg="#1a1a2e",
            fg="#e0e0ff",
        ).pack(side="left", padx=16)

        sag_baslik = tk.Frame(baslik_fr, bg="#1a1a2e")
        sag_baslik.pack(side="right", padx=16)

        self.lbl_yedek_durum = tk.Label(
            sag_baslik,
            text=self._yedek_durum_metni(),
            font=("Segoe UI", 9),
            bg="#1a1a2e",
            fg="#b8f2e6",
        )
        self.lbl_yedek_durum.pack(side="left", padx=(0, 12))

        tk.Button(
            sag_baslik,
            text="Detaylar",
            bg="#e9ecef",
            fg="#1a1a2e",
            activebackground="#dfe5ea",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=6,
            command=self.gelismis_islemler_ac,
        ).pack(side="left")

        form = tk.Frame(
            self.root,
            bg="#ffffff",
            pady=14,
            padx=20,
            highlightbackground="#dde2ee",
            highlightthickness=1,
        )
        form.pack(fill="x", padx=15, pady=(12, 6))

        lbl_cfg = dict(bg="#ffffff", font=("Segoe UI", 10, "bold"), fg="#1a1a2e")
        ent_cfg = dict(font=("Segoe UI", 10), relief="solid", bd=1)

        tk.Label(form, text="Urun:", **lbl_cfg).grid(row=0, column=0, padx=(0, 4), pady=4, sticky="e")
        self.entry_urun = tk.Entry(form, width=24, **ent_cfg)
        self.entry_urun.grid(row=0, column=1, padx=(0, 18), pady=4)

        tk.Label(form, text="Miktar:", **lbl_cfg).grid(row=0, column=2, padx=(0, 4), sticky="e")
        self.entry_adet = tk.Entry(form, width=10, **ent_cfg)
        self.entry_adet.grid(row=0, column=3, padx=(0, 6))

        self.sv_birim = tk.StringVar(value="adet")
        self.cmb_birim = ttk.Combobox(
            form,
            textvariable=self.sv_birim,
            values=["adet", "metre"],
            state="readonly",
            width=8,
            font=("Segoe UI", 10),
        )
        self.cmb_birim.grid(row=0, column=4, padx=(0, 18))
        self.cmb_birim.bind("<<ComboboxSelected>>", self._birim_degisti)

        self.lbl_fiyat = tk.Label(form, text="Birim fiyat (TL/adet):", **lbl_cfg)
        self.lbl_fiyat.grid(row=0, column=5, padx=(0, 4), sticky="e")
        self.entry_fiyat = tk.Entry(form, width=14, **ent_cfg)
        self.entry_fiyat.grid(row=0, column=6, padx=(0, 10))

        self.entry_urun.bind("<FocusOut>", lambda _event: self._secili_urun_bilgisi_guncelle())

        btn_fr = tk.Frame(self.root, bg="#f0f2f5")
        btn_fr.pack(fill="x", padx=15, pady=4)

        tk.Button(
            btn_fr,
            text="Urun Al",
            bg="#2dc653",
            fg="white",
            activebackground="#23a142",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            padx=18,
            pady=10,
            command=lambda: self.islem_yap("alim"),
        ).pack(side="left", padx=(0, 10), expand=True, fill="x")

        tk.Button(
            btn_fr,
            text="Urun Sat",
            bg="#e63946",
            fg="white",
            activebackground="#b52d38",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            padx=18,
            pady=10,
            command=lambda: self.islem_yap("satis"),
        ).pack(side="left", padx=(0, 10), expand=True, fill="x")

        tk.Button(
            btn_fr,
            text="Raporlar",
            bg="#4361ee",
            fg="white",
            activebackground="#3451d1",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            padx=18,
            pady=10,
            command=self.rapor_ac,
        ).pack(side="left", expand=True, fill="x")

        ozet_fr = tk.Frame(
            self.root,
            bg="#ffffff",
            padx=18,
            pady=8,
            highlightbackground="#dde2ee",
            highlightthickness=1,
        )
        ozet_fr.pack(fill="x", padx=15, pady=(4, 6))

        self.lbl_ozet_toplam = tk.Label(
            ozet_fr,
            text="Toplam urun: 0 | Gorunen: 0",
            font=("Segoe UI", 10, "bold"),
            bg="#ffffff",
            fg="#1a1a2e",
        )
        self.lbl_ozet_toplam.pack(side="left", padx=(0, 18))

        self.lbl_ozet_durum = tk.Label(
            ozet_fr,
            text="Kritik: 0 | Stok bitti: 0",
            font=("Segoe UI", 10),
            bg="#ffffff",
            fg="#8d6e00",
        )
        self.lbl_ozet_durum.pack(side="left", padx=(0, 18))

        self.lbl_ozet_deger = tk.Label(
            ozet_fr,
            text="Toplam stok degeri: 0,00 TL",
            font=("Segoe UI", 10),
            bg="#ffffff",
            fg="#1a7a3f",
        )
        self.lbl_ozet_deger.pack(side="right")

        filtre_fr = tk.Frame(
            self.root,
            bg="#ffffff",
            padx=18,
            pady=10,
            highlightbackground="#dde2ee",
            highlightthickness=1,
        )
        filtre_fr.pack(fill="x", padx=15, pady=(0, 8))

        tk.Label(
            filtre_fr,
            text="Stokta ara:",
            font=("Segoe UI", 10, "bold"),
            bg="#ffffff",
            fg="#1a1a2e",
        ).pack(side="left")

        self.entry_stok_filtre = tk.Entry(
            filtre_fr,
            textvariable=self.sv_stok_filtre,
            width=24,
            font=("Segoe UI", 10),
            relief="solid",
            bd=1,
        )
        self.entry_stok_filtre.pack(side="left", padx=(8, 12))
        self.sv_stok_filtre.trace_add("write", lambda *_: self.tabloyu_yenile())

        tk.Checkbutton(
            filtre_fr,
            text="Sifir stoklari goster",
            variable=self.sv_sifir_stoklari_goster,
            command=self.tabloyu_yenile,
            bg="#ffffff",
            font=("Segoe UI", 9),
            fg="#555",
            activebackground="#ffffff",
        ).pack(side="left")

        self.lbl_secili_urun = tk.Label(
            self.root,
            text="Secili urun: Yok | Listeden urun secin ya da yeni urun yazin.",
            font=("Segoe UI", 9),
            bg="#f0f2f5",
            fg="#555",
            anchor="w",
        )
        self.lbl_secili_urun.pack(fill="x", padx=18, pady=(0, 4))

        self.lbl_arsiv_oneri = tk.Label(
            self.root,
            text="",
            font=("Segoe UI", 9),
            bg="#f0f2f5",
            fg="#8d6e00",
            anchor="w",
        )
        self.lbl_arsiv_oneri.pack(fill="x", padx=18, pady=(0, 6))

        tablo_kart = tk.Frame(
            self.root,
            bg="#ffffff",
            highlightbackground="#dde2ee",
            highlightthickness=1,
        )
        tablo_kart.pack(fill="both", expand=True, padx=15, pady=(0, 10))

        vsb = ttk.Scrollbar(tablo_kart, orient="vertical")
        self.tree = ttk.Treeview(
            tablo_kart,
            columns=("urun", "adet", "birim", "maliyet", "durum"),
            show="headings",
            height=14,
            yscrollcommand=vsb.set,
        )
        vsb.config(command=self.tree.yview)
        vsb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)

        kolonlar = (
            ("urun", "Urun", 260, "w"),
            ("adet", "Miktar", 120, "center"),
            ("birim", "Birim", 90, "center"),
            ("maliyet", "Ort. maliyet", 150, "e"),
            ("durum", "Durum", 140, "center"),
        )
        for kolon, baslik, genislik, anchor in kolonlar:
            self.tree.heading(kolon, text=baslik)
            self.tree.column(kolon, width=genislik, anchor=anchor)

        self.tree.tag_configure("normal", background="#ffffff")
        self.tree.tag_configure("cift_normal", background="#f8f9ff")
        self.tree.tag_configure("kritik", background="#fff4cc")
        self.tree.tag_configure("cift_kritik", background="#ffefbf")
        self.tree.tag_configure("sifir", background="#eef1f5", foreground="#6c757d")
        self.tree.tag_configure("cift_sifir", background="#e7ebf0", foreground="#6c757d")
        self.tree.bind("<<TreeviewSelect>>", self._secim_yap)

    def kapat(self):
        try:
            self.database.close()
            self.logger.info("Uygulama kapatildi.")
        finally:
            self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    StokSistemi(root)
    root.mainloop()
