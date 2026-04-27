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
        self._tema_hazirla()
        self.root.configure(bg=self.ui_colors["bg"])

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
        try:
            stil.theme_use("clam")
        except tk.TclError:
            pass

        stil.configure(
            "Treeview",
            background=self.ui_colors["panel"],
            foreground=self.ui_colors["text"],
            rowheight=27,
            fieldbackground=self.ui_colors["panel"],
            borderwidth=0,
            font=self.ui_fonts["table"],
        )
        stil.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold"),
            background="#10233f",
            foreground="#ffffff",
            relief="solid",
            borderwidth=1,
        )
        for stil_adi in ("Rapor.Treeview", "Ozet.Treeview", "Arsiv.Treeview"):
            stil.configure(
                stil_adi,
                background=self.ui_colors["panel"],
                foreground=self.ui_colors["text"],
                rowheight=27,
                fieldbackground=self.ui_colors["panel"],
                borderwidth=0,
                font=self.ui_fonts["table"],
            )
            stil.configure(
                f"{stil_adi}.Heading",
                font=("Segoe UI", 9, "bold"),
                background="#10233f",
                foreground="#ffffff",
                relief="solid",
                borderwidth=1,
            )
        stil.map(
            "Treeview",
            background=[("selected", self.ui_colors["select"])],
            foreground=[("selected", self.ui_colors["text"])],
        )
        stil.map(
            "Treeview.Heading",
            background=[("active", "#173258")],
            foreground=[("active", "#ffffff")],
        )
        for stil_adi in ("Rapor.Treeview.Heading", "Ozet.Treeview.Heading", "Arsiv.Treeview.Heading"):
            stil.map(
                stil_adi,
                background=[("active", "#173258")],
                foreground=[("active", "#ffffff")],
            )
        stil.configure("TNotebook", background=self.ui_colors["bg"], borderwidth=0)
        stil.configure(
            "TNotebook.Tab",
            font=self.ui_fonts["label"],
            padding=(10, 5),
            background=self.ui_colors["panel_alt"],
            foreground=self.ui_colors["muted"],
        )
        stil.map(
            "TNotebook.Tab",
            background=[("selected", self.ui_colors["panel"])],
            foreground=[("selected", self.ui_colors["text"])],
        )
        stil.configure("TCombobox", padding=3, font=self.ui_fonts["label"])

    def _tema_hazirla(self):
        self.ui_colors = {
            "bg": "#eef2f7",
            "panel": "#ffffff",
            "panel_alt": "#f8fafc",
            "border": "#d8dee9",
            "header": "#10233f",
            "header_border": "#0f2037",
            "text": "#1f2937",
            "muted": "#64748b",
            "title_on_dark": "#ffffff",
            "backup_text": "#cfe8d8",
            "accent": "#2563eb",
            "success": "#31b869",
            "success_active": "#2ba25d",
            "danger": "#dc5f63",
            "danger_active": "#c85659",
            "primary": "#4f79d9",
            "primary_active": "#456dc4",
            "warning": "#d99a3a",
            "warning_active": "#c58c31",
            "neutral": "#eef2f6",
            "neutral_active": "#dde4ec",
            "neutral_text": "#314155",
            "select": "#dbe8ff",
            "kritik": "#fff4cc",
            "kritik_alt": "#fff0bd",
            "sifir": "#eef1f5",
            "sifir_alt": "#e8edf3",
            "accent_text": "#8b6b21",
            "danger_text": "#dc2626",
            "success_text": "#15803d",
        }
        self.ui_fonts = {
            "title": ("Segoe UI", 13, "bold"),
            "section": ("Segoe UI", 9, "bold"),
            "label": ("Segoe UI", 9),
            "label_bold": ("Segoe UI", 9, "bold"),
            "button": ("Segoe UI", 10, "bold"),
            "button_small": ("Segoe UI", 9, "bold"),
            "table": ("Segoe UI", 9),
            "value": ("Segoe UI", 11, "bold"),
        }

    def _buton_stili(self, tur: str = "neutral") -> dict:
        harita = {
            "success": ("success", "success_active", "white"),
            "danger": ("danger", "danger_active", "white"),
            "primary": ("primary", "primary_active", "white"),
            "warning": ("warning", "warning_active", "white"),
            "neutral": ("neutral", "neutral_active", self.ui_colors["neutral_text"]),
        }
        bg_key, active_key, fg = harita.get(tur, harita["neutral"])
        return {
            "bg": self.ui_colors[bg_key],
            "fg": fg,
            "activebackground": self.ui_colors[active_key],
            "activeforeground": fg,
            "relief": "flat",
            "bd": 0,
            "cursor": "hand2",
            "highlightthickness": 0,
        }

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
        self.lbl_ozet_toplam.config(text=str(ozet["toplam_urun"]))
        self.lbl_ozet_durum.config(text=str(ozet["kritik_stok"]))
        self.lbl_ozet_sifir.config(text=str(ozet["sifir_stok"]))
        self.lbl_ozet_deger.config(text=para(ozet["toplam_deger"]))

    def _yedek_durum_metni(self) -> str:
        bugun_kaydi = self.report_repository.get_backup_log(date.today().isoformat())
        if bugun_kaydi:
            return "✓ Son yedek: Bugun alindi"
        if self.backup_service.list_backups():
            return "✓ Yedekleme: Aktif"
        return "i Yedekleme: Hazir"

    def _secili_urun_bilgisi_guncelle(self, urun: Optional[str] = None):
        if not hasattr(self, "lbl_secili_baslik"):
            return

        urun = self._urun_adi_temizle(urun or self.entry_urun.get())
        if not urun:
            self.lbl_secili_baslik.config(text="Urun secilmedi")
            self.lbl_secili_aciklama.config(text="Listeden urun secin veya yeni urun yazin.")
            for lbl in self.secili_bilgi_alanlari.values():
                lbl.config(text="-")
            if hasattr(self, "lbl_arsiv_oneri"):
                self.lbl_arsiv_oneri.config(text="")
            return

        kayit = self.inventory_service.get_product_record(urun, include_inactive=True)
        if not kayit:
            self.lbl_secili_baslik.config(text=urun)
            self.lbl_secili_aciklama.config(text="Bu urun henuz kayitli degil.")
            for lbl in self.secili_bilgi_alanlari.values():
                lbl.config(text="-")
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
        self.lbl_secili_baslik.config(text=urun)
        self.lbl_secili_aciklama.config(text="Secili urune ait guncel bilgiler")
        self.secili_bilgi_alanlari["stok"].config(
            text=miktar_formatla(float(kayit["adet"]), kayit["birim"])
        )
        self.secili_bilgi_alanlari["birim"].config(text=kayit["birim"])
        self.secili_bilgi_alanlari["maliyet"].config(text=para(float(kayit["maliyet"])))
        self.secili_bilgi_alanlari["son_alis"].config(text=son_alis_fiyati)
        self.secili_bilgi_alanlari["son_satis"].config(text=son_satis_fiyati)
        self.secili_bilgi_alanlari["alt_limit"].config(
            text=miktar_formatla(min_stock, kayit["birim"])
        )
        self.secili_bilgi_alanlari["durum"].config(text=durum)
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
        c = self.ui_colors
        f = self.ui_fonts

        def kart_olustur(parent, baslik, padx=14, pady=12):
            kart = tk.Frame(
                parent,
                bg=c["panel"],
                padx=padx,
                pady=pady,
                highlightbackground=c["border"],
                highlightthickness=1,
            )
            tk.Label(
                kart,
                text=baslik,
                font=f["section"],
                bg=c["panel"],
                fg=c["accent"],
                anchor="w",
            ).pack(anchor="w", pady=(0, 8))
            return kart

        baslik_fr = tk.Frame(
            self.root,
            bg=c["header"],
            pady=10,
            highlightbackground=c["header_border"],
            highlightthickness=1,
        )
        baslik_fr.pack(fill="x")

        tk.Label(
            baslik_fr,
            text="AYDIN ELEKTRIK STOK SISTEMI",
            font=f["title"],
            bg=c["header"],
            fg=c["title_on_dark"],
        ).pack(side="left", padx=16)

        sag_baslik = tk.Frame(baslik_fr, bg=c["header"])
        sag_baslik.pack(side="right", padx=16)

        self.lbl_yedek_durum = tk.Label(
            sag_baslik,
            text=self._yedek_durum_metni(),
            font=f["label"],
            bg=c["header"],
            fg=c["backup_text"],
        )
        self.lbl_yedek_durum.pack(side="left", padx=(0, 12))

        tk.Button(
            sag_baslik,
            text="Detaylar",
            font=f["button_small"],
            padx=12,
            pady=6,
            command=self.gelismis_islemler_ac,
            **self._buton_stili("warning"),
        ).pack(side="left")

        govde = tk.Frame(self.root, bg=c["bg"])
        govde.pack(fill="both", expand=True, padx=15, pady=(12, 10))
        govde.columnconfigure(0, weight=4)
        govde.columnconfigure(1, weight=2)
        govde.rowconfigure(1, weight=1)

        sol_ust = tk.Frame(govde, bg=c["bg"])
        sol_ust.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        sag_ust = tk.Frame(govde, bg=c["bg"])
        sag_ust.grid(row=0, column=1, sticky="nsew")

        form = kart_olustur(sol_ust, "ISLEM BILGILERI", padx=18, pady=14)
        form.pack(fill="x", pady=(0, 8))
        form_govde = tk.Frame(form, bg=c["panel"])
        form_govde.pack(fill="x")

        lbl_cfg = dict(bg=c["panel"], font=f["label_bold"], fg=c["text"])
        ent_cfg = dict(
            font=f["label"],
            relief="solid",
            bd=1,
            bg=c["panel"],
            fg=c["text"],
            highlightthickness=1,
            highlightbackground=c["border"],
            highlightcolor=c["primary"],
            insertbackground=c["text"],
        )

        tk.Label(form_govde, text="Urun:", **lbl_cfg).grid(row=0, column=0, padx=(0, 4), pady=4, sticky="w")
        self.entry_urun = tk.Entry(form_govde, width=24, **ent_cfg)
        self.entry_urun.grid(row=0, column=1, padx=(0, 18), pady=4, sticky="ew")

        tk.Label(form_govde, text="Miktar:", **lbl_cfg).grid(row=0, column=2, padx=(0, 4), sticky="w")
        self.entry_adet = tk.Entry(form_govde, width=10, **ent_cfg)
        self.entry_adet.grid(row=0, column=3, padx=(0, 6))

        self.sv_birim = tk.StringVar(value="adet")
        self.cmb_birim = ttk.Combobox(
            form_govde,
            textvariable=self.sv_birim,
            values=["adet", "metre"],
            state="readonly",
            width=8,
            font=("Segoe UI", 10),
        )
        self.cmb_birim.grid(row=0, column=4, padx=(0, 18))
        self.cmb_birim.bind("<<ComboboxSelected>>", self._birim_degisti)

        self.lbl_fiyat = tk.Label(
            form_govde,
            text="Birim fiyat (TL/adet):",
            width=22,
            anchor="w",
            **lbl_cfg,
        )
        self.lbl_fiyat.grid(row=0, column=5, padx=(0, 4), sticky="w")
        self.entry_fiyat = tk.Entry(form_govde, width=14, **ent_cfg)
        self.entry_fiyat.grid(row=0, column=6, padx=(0, 10), sticky="w")
        form_govde.grid_columnconfigure(1, weight=1)

        self.entry_urun.bind("<FocusOut>", lambda _event: self._secili_urun_bilgisi_guncelle())

        btn_kart = kart_olustur(sol_ust, "ISLEMLER", padx=16, pady=12)
        btn_kart.pack(fill="x", pady=(0, 8))
        btn_fr = tk.Frame(btn_kart, bg=c["panel"])
        btn_fr.pack(fill="x")

        tk.Button(
            btn_fr,
            text="Urun Al",
            font=f["button"],
            padx=18,
            pady=10,
            command=lambda: self.islem_yap("alim"),
            **self._buton_stili("success"),
        ).pack(side="left", padx=(0, 10), expand=True, fill="x")

        tk.Button(
            btn_fr,
            text="Urun Sat",
            font=f["button"],
            padx=18,
            pady=10,
            command=lambda: self.islem_yap("satis"),
            **self._buton_stili("danger"),
        ).pack(side="left", padx=(0, 10), expand=True, fill="x")

        tk.Button(
            btn_fr,
            text="Raporlar",
            font=f["button"],
            padx=18,
            pady=10,
            command=self.rapor_ac,
            **self._buton_stili("primary"),
        ).pack(side="left", expand=True, fill="x")

        ozet_fr = kart_olustur(sol_ust, "STOK OZETI", padx=14, pady=12)
        ozet_fr.pack(fill="x", pady=(0, 8))
        ozet_grid = tk.Frame(ozet_fr, bg=c["panel"])
        ozet_grid.pack(fill="x")
        for col in range(4):
            ozet_grid.columnconfigure(col, weight=1)

        def mini_ozet(parent, col, baslik, renk):
            blok = tk.Frame(
                parent,
                bg=c["panel_alt"],
                padx=10,
                pady=10,
                highlightbackground=c["border"],
                highlightthickness=1,
            )
            blok.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0))
            tk.Label(blok, text=baslik, font=f["label"], bg=c["panel_alt"], fg=c["muted"]).pack(anchor="w")
            deger_lbl = tk.Label(blok, text="0", font=f["value"], bg=c["panel_alt"], fg=renk)
            deger_lbl.pack(anchor="w", pady=(4, 0))
            return deger_lbl

        self.lbl_ozet_toplam = mini_ozet(ozet_grid, 0, "Toplam Urun", c["accent"])
        self.lbl_ozet_durum = mini_ozet(ozet_grid, 1, "Kritik Urun", c["warning"])
        self.lbl_ozet_sifir = mini_ozet(ozet_grid, 2, "Stok Bitti", c["danger_text"])
        self.lbl_ozet_deger = mini_ozet(ozet_grid, 3, "Toplam Deger", c["success_text"])

        filtre_kart = kart_olustur(sol_ust, "STOKTA ARA", padx=18, pady=12)
        filtre_kart.pack(fill="x", pady=(0, 8))
        filtre_fr = tk.Frame(filtre_kart, bg=c["panel"])
        filtre_fr.pack(fill="x")

        tk.Label(
            filtre_fr,
            text="Stokta ara:",
            font=f["label_bold"],
            bg=c["panel"],
            fg=c["text"],
        ).pack(side="left")

        self.entry_stok_filtre = tk.Entry(
            filtre_fr,
            textvariable=self.sv_stok_filtre,
            width=24,
            font=f["label"],
            relief="solid",
            bd=1,
            bg=c["panel"],
            fg=c["text"],
            highlightthickness=1,
            highlightbackground=c["border"],
            highlightcolor=c["primary"],
            insertbackground=c["text"],
        )
        self.entry_stok_filtre.pack(side="left", padx=(8, 12))
        self.sv_stok_filtre.trace_add("write", lambda *_: self.tabloyu_yenile())

        tk.Checkbutton(
            filtre_fr,
            text="Sifir stoklari goster",
            variable=self.sv_sifir_stoklari_goster,
            command=self.tabloyu_yenile,
            bg=c["panel"],
            font=f["label"],
            fg=c["muted"],
            activebackground=c["panel"],
            activeforeground=c["text"],
            selectcolor=c["panel"],
        ).pack(side="left")

        secili_kart = kart_olustur(sag_ust, "SECILI URUN BILGILERI", padx=14, pady=12)
        secili_kart.pack(fill="x")
        self.lbl_secili_baslik = tk.Label(
            secili_kart,
            text="Urun secilmedi",
            font=f["section"],
            bg=c["panel"],
            fg=c["text"],
            anchor="w",
        )
        self.lbl_secili_baslik.pack(fill="x")
        self.lbl_secili_aciklama = tk.Label(
            secili_kart,
            text="Listeden urun secin veya yeni urun yazin.",
            font=f["label"],
            bg=c["panel"],
            fg=c["muted"],
            anchor="w",
            wraplength=280,
            justify="left",
        )
        self.lbl_secili_aciklama.pack(fill="x", pady=(4, 10))

        bilgi_grid = tk.Frame(secili_kart, bg=c["panel"])
        bilgi_grid.pack(fill="x")
        alanlar = (
            ("stok", "Stok"),
            ("birim", "Birim"),
            ("maliyet", "Ort. maliyet"),
            ("son_alis", "Son alis"),
            ("son_satis", "Son satis"),
            ("alt_limit", "Alt limit"),
            ("durum", "Durum"),
        )
        self.secili_bilgi_alanlari = {}
        for index, (anahtar, etiket) in enumerate(alanlar):
            tk.Label(
                bilgi_grid,
                text=f"{etiket}:",
                font=f["label_bold"],
                bg=c["panel"],
                fg=c["muted"],
                anchor="w",
            ).grid(row=index, column=0, sticky="w", pady=2)
            lbl = tk.Label(
                bilgi_grid,
                text="-",
                font=f["label"],
                bg=c["panel"],
                fg=c["text"],
                anchor="w",
            )
            lbl.grid(row=index, column=1, sticky="w", padx=(10, 0), pady=2)
            self.secili_bilgi_alanlari[anahtar] = lbl

        arsiv_oneri_frame = tk.Frame(
            secili_kart,
            bg=c["panel"],
            height=42,
        )
        arsiv_oneri_frame.pack(fill="x", pady=(10, 0))
        arsiv_oneri_frame.pack_propagate(False)

        self.lbl_arsiv_oneri = tk.Label(
            arsiv_oneri_frame,
            text="",
            font=f["label"],
            bg=c["panel"],
            fg=c["accent_text"],
            anchor="nw",
            wraplength=280,
            justify="left",
        )
        self.lbl_arsiv_oneri.pack(fill="both", expand=True)

        tablo_dis = tk.Frame(govde, bg=c["bg"])
        tablo_dis.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(2, 0))
        tablo_kart = kart_olustur(tablo_dis, "STOK LISTESI", padx=0, pady=0)
        tablo_kart.pack(fill="both", expand=True)
        tablo_govde = tk.Frame(tablo_kart, bg=c["panel"], padx=14, pady=8)
        tablo_govde.pack(fill="both", expand=True)

        vsb = ttk.Scrollbar(tablo_govde, orient="vertical")
        self.tree = ttk.Treeview(
            tablo_govde,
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

        self.tree.tag_configure("normal", background=c["panel"])
        self.tree.tag_configure("cift_normal", background=c["panel_alt"])
        self.tree.tag_configure("kritik", background=c["kritik"])
        self.tree.tag_configure("cift_kritik", background=c["kritik_alt"])
        self.tree.tag_configure("sifir", background=c["sifir"], foreground=c["muted"])
        self.tree.tag_configure("cift_sifir", background=c["sifir_alt"], foreground=c["muted"])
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
