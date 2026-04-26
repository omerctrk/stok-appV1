from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from stok_utils import guvli_float, miktar_formatla, miktar_sayi_formatla, para, sayi_formatla


class MaintenanceUiMixin:
    def gelismis_islemler_ac(self):
        pencere = tk.Toplevel(self.root)
        pencere.title("Detaylar")
        pencere.resizable(False, False)
        pencere.transient(self.root)
        pencere.grab_set()
        pencere.configure(bg="#f0f2f5")

        tk.Label(
            pencere,
            text="DETAYLAR",
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(padx=18, pady=(16, 8))

        secili_urun = self._secili_urun_adi()
        bilgilendirme = (
            f"Secili urun: {secili_urun}"
            if secili_urun
            else "Secili urun yok. Listeden bir urun secerseniz hizli islem yapabilirsiniz."
        )
        tk.Label(
            pencere,
            text=bilgilendirme,
            font=("Segoe UI", 9),
            bg="#f0f2f5",
            fg="#555",
        ).pack(padx=18, pady=(0, 10))

        btn_fr = tk.Frame(pencere, bg="#f0f2f5")
        btn_fr.pack(fill="both", expand=True, padx=18, pady=(0, 18))

        tk.Button(
            btn_fr,
            text="Stoktan Dus",
            bg="#e76f51",
            fg="white",
            activebackground="#d95d39",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=8,
            command=lambda win=pencere: self.stoktan_dus_penceresi_ac(win),
        ).pack(fill="x", pady=(0, 10))

        islem_kart = tk.Frame(
            btn_fr,
            bg="#ffffff",
            padx=12,
            pady=10,
            highlightbackground="#dde2ee",
            highlightthickness=1,
        )
        islem_kart.pack(fill="x", pady=(0, 10))

        tk.Label(
            islem_kart,
            text="Urun Islemleri",
            font=("Segoe UI", 10, "bold"),
            bg="#ffffff",
            fg="#1a1a2e",
        ).pack(anchor="w")
        tk.Label(
            islem_kart,
            text="Secili urun icin detay ve iade islemleri.",
            font=("Segoe UI", 9),
            bg="#ffffff",
            fg="#555",
        ).pack(anchor="w", pady=(4, 8))

        satir = tk.Frame(islem_kart, bg="#ffffff")
        satir.pack(fill="x")
        for metin, komut in (
            ("Urun Detayi", self.urun_detayi_ac),
            ("Satis Iadesi", self.satis_iadesi_ac),
            ("Alis Iadesi", self.alis_iadesi_ac),
        ):
            tk.Button(
                satir,
                text=metin,
                bg="#e9ecef",
                fg="#1a1a2e",
                activebackground="#dfe5ea",
                font=("Segoe UI", 9),
                relief="flat",
                cursor="hand2",
                padx=10,
                pady=6,
                command=lambda fn=komut, win=pencere: fn(win),
            ).pack(side="left", padx=(0, 6))

        bakim_kart = tk.Frame(
            btn_fr,
            bg="#ffffff",
            padx=12,
            pady=10,
            highlightbackground="#dde2ee",
            highlightthickness=1,
        )
        bakim_kart.pack(fill="x")

        tk.Label(
            bakim_kart,
            text="Bakim",
            font=("Segoe UI", 10, "bold"),
            bg="#ffffff",
            fg="#1a1a2e",
        ).pack(anchor="w")
        tk.Label(
            bakim_kart,
            text="Arsiv, yedek ve diger nadir islemler burada durur.",
            font=("Segoe UI", 9),
            bg="#ffffff",
            fg="#555",
        ).pack(anchor="w", pady=(4, 8))
        tk.Button(
            bakim_kart,
            text="Bakim ve Arsiv",
            bg="#e9ecef",
            fg="#1a1a2e",
            activebackground="#dfe5ea",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=6,
            command=lambda win=pencere: self.bakim_ve_arsiv_ac(win),
        ).pack(anchor="w")

        self._pencereyi_ortala(pencere)

    def _secili_aktif_urun_kaydi(self, uyari_baslik, uyari_metin):
        urun = self._secili_urun_adi()
        if not urun:
            messagebox.showwarning(uyari_baslik, uyari_metin)
            return None, None

        kayit = self.inventory_service.get_product_record(urun, include_inactive=False)
        if not kayit:
            messagebox.showerror("Urun Bulunamadi", "Secili urun aktif stok listesinde bulunamadi.")
            return urun, None
        return urun, kayit

    def urun_detayi_ac(self, _parent=None):
        urun, kayit = self._secili_aktif_urun_kaydi(
            "Urun Secin",
            "Urun detayi icin once listeden bir urun secin.",
        )
        if not kayit:
            return

        pencere = tk.Toplevel(self.root)
        pencere.title("Urun Detayi")
        pencere.resizable(False, False)
        pencere.transient(self.root)
        pencere.grab_set()
        pencere.configure(bg="#f0f2f5")

        tk.Label(
            pencere,
            text="URUN DETAYI",
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(anchor="w", padx=16, pady=(14, 8))

        form = tk.Frame(pencere, bg="#f0f2f5")
        form.pack(fill="x", padx=16, pady=(0, 14))

        readonly_bg = "#e9ecef"
        readonly_cfg = dict(font=("Segoe UI", 10), relief="solid", bd=1, state="readonly")
        entry_cfg = dict(font=("Segoe UI", 10), relief="solid", bd=1)

        detaylar = (
            ("Urun:", urun),
            ("Stok:", miktar_formatla(float(kayit["adet"]), kayit["birim"])),
            ("Birim:", kayit["birim"]),
            ("Ort. maliyet:", para(float(kayit["maliyet"]))),
        )
        for index, (etiket, deger) in enumerate(detaylar):
            tk.Label(form, text=etiket, bg="#f0f2f5").grid(row=index, column=0, sticky="e", padx=(0, 8), pady=4)
            entry = tk.Entry(form, width=28, readonlybackground=readonly_bg, **readonly_cfg)
            entry.grid(row=index, column=1, pady=4, sticky="w")
            entry.configure(state="normal")
            entry.insert(0, deger)
            entry.configure(state="readonly")

        tk.Label(form, text="Alt limit:", bg="#f0f2f5").grid(row=4, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_min_stock = tk.Entry(form, width=28, **entry_cfg)
        entry_min_stock.grid(row=4, column=1, pady=4, sticky="w")
        entry_min_stock.insert(0, sayi_formatla(float(kayit["min_stock"]), 2))

        tk.Label(form, text="Kategori:", bg="#f0f2f5").grid(row=5, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_category = tk.Entry(form, width=28, **entry_cfg)
        entry_category.grid(row=5, column=1, pady=4, sticky="w")
        entry_category.insert(0, kayit["category"] or "")

        tk.Label(form, text="Tedarikci:", bg="#f0f2f5").grid(row=6, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_supplier = tk.Entry(form, width=28, **entry_cfg)
        entry_supplier.grid(row=6, column=1, pady=4, sticky="w")
        entry_supplier.insert(0, kayit["supplier"] or "")

        tk.Label(form, text="Barkod:", bg="#f0f2f5").grid(row=7, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_barcode = tk.Entry(form, width=28, **entry_cfg)
        entry_barcode.grid(row=7, column=1, pady=4, sticky="w")
        entry_barcode.insert(0, kayit["barcode"] or "")

        tk.Button(
            form,
            text="Urun Adini Degistir",
            bg="#e9ecef",
            fg="#1a1a2e",
            activebackground="#dfe5ea",
            font=("Segoe UI", 9),
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=5,
            command=lambda: self.urun_adi_degistir_ac(urun, parent=pencere),
        ).grid(row=8, column=1, sticky="w", pady=(10, 0))

        def kaydet():
            min_stock_raw = entry_min_stock.get().strip()
            try:
                min_stock = 0.0 if not min_stock_raw else round(guvli_float(min_stock_raw), 6)
            except ValueError:
                messagebox.showerror(
                    "Alt Limit Hatasi",
                    "Alt limit sayisal olmali.",
                    parent=pencere,
                )
                return
            if min_stock < 0:
                messagebox.showerror(
                    "Alt Limit Hatasi",
                    "Alt limit sifirdan kucuk olamaz.",
                    parent=pencere,
                )
                return

            try:
                self.inventory_service.update_product_metadata(
                    urun,
                    min_stock=min_stock,
                    category=entry_category.get().strip(),
                    supplier=entry_supplier.get().strip(),
                    barcode=entry_barcode.get().strip(),
                )
            except ValueError as exc:
                messagebox.showerror("Kaydedilemedi", str(exc), parent=pencere)
                return
            except Exception as exc:
                self.logger.exception("Urun detayi kaydi beklenmeyen hata verdi.")
                messagebox.showerror("Beklenmeyen Hata", str(exc), parent=pencere)
                return

            pencere.destroy()
            self.tabloyu_yenile()
            self._secili_urun_bilgisi_guncelle(urun)
            messagebox.showinfo("Tamam", "Urun detaylari guncellendi.")

        alt = tk.Frame(pencere, bg="#f0f2f5")
        alt.pack(fill="x", padx=16, pady=(0, 16))
        tk.Button(
            alt,
            text="Kaydet",
            bg="#457b9d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=kaydet,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            alt,
            text="Kapat",
            bg="#6c757d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=pencere.destroy,
        ).pack(side="left")

        self._pencereyi_ortala(pencere)

    def urun_adi_degistir_ac(self, urun=None, parent=None):
        if urun is None:
            urun, kayit = self._secili_aktif_urun_kaydi(
                "Urun Secin",
                "Urun adini degistirmek icin once listeden bir urun secin.",
            )
            if not kayit:
                return
        else:
            kayit = self.inventory_service.get_product_record(urun, include_inactive=True)
            if not kayit:
                messagebox.showerror("Urun Bulunamadi", "Secili urun kaydi bulunamadi.", parent=parent)
                return

        pencere = tk.Toplevel(self.root)
        pencere.title("Urun Adini Degistir")
        pencere.resizable(False, False)
        pencere.transient(parent or self.root)
        pencere.grab_set()
        pencere.configure(bg="#f0f2f5")

        tk.Label(
            pencere,
            text="URUN ADINI DEGISTIR",
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(anchor="w", padx=16, pady=(14, 8))

        form = tk.Frame(pencere, bg="#f0f2f5")
        form.pack(fill="x", padx=16, pady=(0, 14))

        tk.Label(form, text="Mevcut ad:", bg="#f0f2f5").grid(row=0, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_eski = tk.Entry(
            form,
            width=28,
            state="readonly",
            readonlybackground="#e9ecef",
            font=("Segoe UI", 10),
        )
        entry_eski.grid(row=0, column=1, sticky="w", pady=4)
        entry_eski.configure(state="normal")
        entry_eski.insert(0, urun)
        entry_eski.configure(state="readonly")

        tk.Label(form, text="Yeni ad:", bg="#f0f2f5").grid(row=1, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_yeni = tk.Entry(form, width=28, font=("Segoe UI", 10))
        entry_yeni.grid(row=1, column=1, sticky="w", pady=4)
        entry_yeni.insert(0, urun)
        entry_yeni.selection_range(0, tk.END)
        entry_yeni.focus_set()

        def kaydet():
            yeni_ad = self._urun_adi_temizle(entry_yeni.get())
            if not yeni_ad:
                messagebox.showerror(
                    "Gecersiz Bilgi",
                    "Yeni urun adi bos birakilamaz.",
                    parent=pencere,
                )
                return
            if yeni_ad == urun:
                messagebox.showinfo("Degisiklik Yok", "Yeni urun adi mevcut adla ayni.", parent=pencere)
                return
            if not self._kritik_islem_oncesi_yedek():
                return
            try:
                self.inventory_service.rename_product(urun, yeni_ad)
            except ValueError as exc:
                messagebox.showerror("Ad Degistirilemedi", str(exc), parent=pencere)
                return
            except Exception as exc:
                self.logger.exception("Urun adi degistirme islemi beklenmeyen hata verdi.")
                messagebox.showerror("Beklenmeyen Hata", str(exc), parent=pencere)
                return

            pencere.destroy()
            if parent is not None:
                parent.destroy()
            self.tabloyu_yenile()
            self.entry_urun.delete(0, tk.END)
            self.entry_urun.insert(0, yeni_ad)
            self._secili_urun_bilgisi_guncelle(yeni_ad)
            messagebox.showinfo("Tamam", "Urun adi guncellendi.")

        alt = tk.Frame(pencere, bg="#f0f2f5")
        alt.pack(fill="x", padx=16, pady=(0, 16))
        tk.Button(
            alt,
            text="Kaydet",
            bg="#457b9d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=kaydet,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            alt,
            text="Kapat",
            bg="#6c757d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=pencere.destroy,
        ).pack(side="left")

        self._pencereyi_ortala(pencere)

    def _iade_penceresi_ac(self, islem_tipi):
        urun, kayit = self._secili_aktif_urun_kaydi(
            "Urun Secin",
            "Iade islemi icin once listeden bir urun secin.",
        )
        if not kayit:
            return

        pencere = tk.Toplevel(self.root)
        pencere.title("Iade Islemi")
        pencere.resizable(False, False)
        pencere.transient(self.root)
        pencere.grab_set()
        pencere.configure(bg="#f0f2f5")

        baslik = "SATIS IADESI" if islem_tipi == "satis_iade" else "ALIS IADESI"
        tk.Label(
            pencere,
            text=baslik,
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(anchor="w", padx=16, pady=(14, 8))

        form = tk.Frame(pencere, bg="#f0f2f5")
        form.pack(fill="x", padx=16, pady=(0, 14))

        tk.Label(form, text="Urun:", bg="#f0f2f5").grid(row=0, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_urun = tk.Entry(form, width=28, state="readonly", readonlybackground="#e9ecef", font=("Segoe UI", 10))
        entry_urun.grid(row=0, column=1, pady=4, sticky="w")
        entry_urun.configure(state="normal")
        entry_urun.insert(0, urun)
        entry_urun.configure(state="readonly")

        tk.Label(form, text="Miktar:", bg="#f0f2f5").grid(row=1, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_miktar = tk.Entry(form, width=28, font=("Segoe UI", 10))
        entry_miktar.grid(row=1, column=1, pady=4, sticky="w")
        entry_miktar.insert(0, "1" if kayit["birim"] == "adet" else "1,00")

        tk.Label(form, text="Birim:", bg="#f0f2f5").grid(row=2, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_birim = tk.Entry(form, width=28, state="readonly", readonlybackground="#e9ecef", font=("Segoe UI", 10))
        entry_birim.grid(row=2, column=1, pady=4, sticky="w")
        entry_birim.configure(state="normal")
        entry_birim.insert(0, kayit["birim"])
        entry_birim.configure(state="readonly")

        tk.Label(form, text="Birim fiyat:", bg="#f0f2f5").grid(row=3, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_fiyat = tk.Entry(form, width=28, font=("Segoe UI", 10))
        entry_fiyat.grid(row=3, column=1, pady=4, sticky="w")
        entry_fiyat.insert(0, sayi_formatla(float(kayit["maliyet"])))

        tk.Label(form, text="Not:", bg="#f0f2f5").grid(row=4, column=0, sticky="e", padx=(0, 8), pady=4)
        entry_neden = tk.Entry(form, width=28, font=("Segoe UI", 10))
        entry_neden.grid(row=4, column=1, pady=4, sticky="w")

        def kaydet():
            try:
                adet = self._miktar_oku(entry_miktar.get(), kayit["birim"])
                fiyat = self._fiyat_oku(entry_fiyat.get())
            except ValueError as exc:
                messagebox.showerror("Gecersiz Bilgi", str(exc), parent=pencere)
                return

            neden = entry_neden.get().strip()
            if not neden:
                messagebox.showerror("Not Gerekli", "Iade islemi icin kisa bir not yazin.", parent=pencere)
                return

            if not self._kritik_islem_oncesi_yedek():
                return

            try:
                if islem_tipi == "satis_iade":
                    self.inventory_service.record_sale_return(urun, adet, fiyat, kayit["birim"], neden)
                else:
                    self.inventory_service.record_purchase_return(urun, adet, fiyat, kayit["birim"], neden)
            except ValueError as exc:
                messagebox.showerror("Iade Kaydedilemedi", str(exc), parent=pencere)
                return
            except Exception as exc:
                self.logger.exception("Iade islemi beklenmeyen hata verdi.")
                messagebox.showerror("Beklenmeyen Hata", str(exc), parent=pencere)
                return

            pencere.destroy()
            self.tabloyu_yenile()
            self._secili_urun_bilgisi_guncelle(urun)
            messagebox.showinfo("Tamam", "Iade islemi kaydedildi.")

        alt = tk.Frame(pencere, bg="#f0f2f5")
        alt.pack(fill="x", padx=16, pady=(0, 16))
        tk.Button(
            alt,
            text="Kaydet",
            bg="#457b9d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=kaydet,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            alt,
            text="Iptal",
            bg="#6c757d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=pencere.destroy,
        ).pack(side="left")

        self._pencereyi_ortala(pencere)

    def satis_iadesi_ac(self, _parent=None):
        self._iade_penceresi_ac("satis_iade")

    def alis_iadesi_ac(self, _parent=None):
        self._iade_penceresi_ac("alim_iade")

    def bakim_ve_arsiv_ac(self, _parent=None):
        pencere = tk.Toplevel(self.root)
        pencere.title("Bakim ve Arsiv")
        pencere.resizable(False, False)
        pencere.transient(self.root)
        pencere.grab_set()
        pencere.configure(bg="#f0f2f5")

        tk.Label(
            pencere,
            text="BAKIM VE ARSIV",
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(anchor="w", padx=16, pady=(14, 6))

        tk.Label(
            pencere,
            text="Bu alandaki islemler daha seyrek kullanilir. Veri guvenligi icin ek onaylarla calisir.",
            font=("Segoe UI", 9),
            bg="#f0f2f5",
            fg="#555",
            wraplength=360,
            justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 10))

        btn_fr = tk.Frame(pencere, bg="#f0f2f5")
        btn_fr.pack(fill="x", padx=16, pady=(0, 16))

        for metin, komut, renk in (
            ("Arsive Kaldir", self.arsive_kaldir, "#f4a261"),
            ("Arsivdeki Urunler", self.arsiv_urunleri_ac, "#457b9d"),
            ("Manuel Yedek Al", self.yedekler_ac, "#2a9d8f"),
            ("Sistem Bilgisi", self.sistem_bilgisi_ac, "#6c757d"),
        ):
            tk.Button(
                btn_fr,
                text=metin,
                bg=renk,
                fg="white",
                activebackground=renk,
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                cursor="hand2",
                padx=12,
                pady=7,
                command=lambda fn=komut, win=pencere: fn(win),
            ).pack(fill="x", pady=4)

        self._pencereyi_ortala(pencere)

    def stoktan_dus_penceresi_ac(self, _parent=None):
        urun = self._secili_urun_adi()
        if not urun:
            messagebox.showwarning(
                "Urun Secin",
                "Stoktan dusme islemi icin once listeden bir urun secin.",
            )
            return

        kayit = self.inventory_service.get_product_record(urun, include_inactive=False)
        if not kayit:
            messagebox.showerror("Urun Bulunamadi", "Secili urun aktif stok listesinde bulunamadi.")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Stoktan Dus")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg="#f0f2f5")

        tk.Label(
            dialog,
            text=urun,
            font=("Segoe UI", 11, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(pady=(18, 4))
        tk.Label(
            dialog,
            text=f"Mevcut stok: {miktar_formatla(float(kayit['adet']), kayit['birim'])}",
            font=("Segoe UI", 9),
            bg="#f0f2f5",
            fg="#555",
        ).pack()

        form = tk.Frame(dialog, bg="#f0f2f5")
        form.pack(padx=18, pady=12)

        tk.Label(form, text="Dusulecek miktar:", bg="#f0f2f5").grid(row=0, column=0, sticky="e", padx=(0, 6))
        entry_miktar = tk.Entry(form, width=12, font=("Segoe UI", 10))
        entry_miktar.grid(row=0, column=1, padx=(0, 8))
        entry_miktar.insert(0, "1" if kayit["birim"] == "adet" else "1,00")

        tk.Label(form, text="Neden:", bg="#f0f2f5").grid(row=1, column=0, sticky="e", padx=(0, 6), pady=(8, 0))
        entry_neden = tk.Entry(form, width=28, font=("Segoe UI", 10))
        entry_neden.grid(row=1, column=1, pady=(8, 0))

        def onayla():
            try:
                adet = self._miktar_oku(entry_miktar.get(), kayit["birim"])
            except ValueError as exc:
                messagebox.showerror("Miktar Hatasi", f"Lutfen gecerli miktar girin.\n\nDetay: {exc}", parent=dialog)
                return

            neden = entry_neden.get().strip()
            if not neden:
                messagebox.showerror(
                    "Neden Gerekli",
                    "Bu islem icin kisa bir neden yazin.\nOrnek: Sayim farki",
                    parent=dialog,
                )
                return

            ilk_onay = messagebox.askyesno(
                "Onay",
                f"{urun} icin {miktar_formatla(adet, kayit['birim'])} stok dusulsun mu?",
                parent=dialog,
            )
            if not ilk_onay:
                return

            ikinci_onay = messagebox.askyesno(
                "Son Onay",
                "Bu islem kayit altina alinacak.\nDevam etmek istiyor musunuz?",
                icon="warning",
                parent=dialog,
            )
            if not ikinci_onay:
                return

            if not self._kritik_islem_oncesi_yedek():
                return

            try:
                self.inventory_service.reduce_stock(urun, adet, neden)
            except ValueError as exc:
                messagebox.showerror("Islem Tamamlanamadi", str(exc), parent=dialog)
                return
            except Exception as exc:
                self.logger.exception("Stoktan dusme islemi beklenmeyen hata verdi.")
                messagebox.showerror("Beklenmeyen Hata", str(exc), parent=dialog)
                return

            dialog.destroy()
            self.tabloyu_yenile()
            self._formu_temizle()
            messagebox.showinfo("Tamam", f"{urun} icin stok dusme islemi kaydedildi.")

        btn_fr = tk.Frame(dialog, bg="#f0f2f5")
        btn_fr.pack(pady=(0, 16))
        tk.Button(
            btn_fr,
            text="Kaydet",
            bg="#e76f51",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=16,
            pady=6,
            command=onayla,
        ).pack(side="left", padx=6)
        tk.Button(
            btn_fr,
            text="Iptal",
            bg="#6c757d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=16,
            pady=6,
            command=dialog.destroy,
        ).pack(side="left", padx=6)

    def arsive_kaldir(self, _parent=None):
        urun = self._secili_urun_adi()
        if not urun:
            messagebox.showwarning(
                "Urun Secin",
                "Arsive kaldirmak icin once listeden bir urun secin.",
            )
            return

        kayit = self.inventory_service.get_product_record(urun, include_inactive=False)
        if not kayit:
            messagebox.showerror("Urun Bulunamadi", "Secili urun aktif stok listesinde bulunamadi.")
            return

        neden = "Kullanim disi / pasif urun"
        ilk_onay = messagebox.askyesno(
            "Arsive Kaldir",
            f"{urun} urunu arsive kaldirilsin mi?\n\nNot: Arsive alma icin stok miktari sifir olmali.",
        )
        if not ilk_onay:
            return

        ikinci_onay = messagebox.askyesno(
            "Son Onay",
            "Arsive alinan urun ana listede gorunmez.\nDevam etmek istiyor musunuz?",
            icon="warning",
        )
        if not ikinci_onay:
            return

        if not self._kritik_islem_oncesi_yedek():
            return

        try:
            self.inventory_service.archive_product(urun, neden)
        except ValueError as exc:
            messagebox.showerror(
                "Arsive Alinamadi",
                f"Urun arsive alinamadi.\n\nDetay: {exc}",
            )
            return
        except Exception as exc:
            self.logger.exception("Urun arsivleme islemi beklenmeyen hata verdi.")
            messagebox.showerror("Beklenmeyen Hata", str(exc))
            return

        self.tabloyu_yenile()
        self._formu_temizle()
        messagebox.showinfo("Tamam", f"{urun} arsive kaldirildi.")

    def arsiv_urunleri_ac(self, _parent=None):
        pencere = tk.Toplevel(self.root)
        pencere.title("Arsivdeki Urunler")
        pencere.geometry("760x420")
        pencere.configure(bg="#f0f2f5")

        tk.Label(
            pencere,
            text="ARSIVDEKI URUNLER",
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(anchor="w", padx=16, pady=(14, 6))

        kart = tk.Frame(pencere, bg="#ffffff", highlightbackground="#dde2ee", highlightthickness=1)
        kart.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        tree = ttk.Treeview(
            kart,
            columns=("urun", "miktar", "birim", "maliyet"),
            show="headings",
        )
        for kolon, baslik, genislik, anchor in (
            ("urun", "Urun", 280, "w"),
            ("miktar", "Miktar", 110, "center"),
            ("birim", "Birim", 90, "center"),
            ("maliyet", "Ort. maliyet", 130, "e"),
        ):
            tree.heading(kolon, text=baslik)
            tree.column(kolon, width=genislik, anchor=anchor)
        y_scroll = ttk.Scrollbar(kart, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=y_scroll.set)
        tree.pack(fill="both", expand=True, side="left")
        y_scroll.pack(side="right", fill="y")

        def doldur():
            self._tree_temizle(tree)
            for row in self.inventory_service.list_archived_products():
                tree.insert(
                    "",
                    "end",
                    values=(
                        row["urun"],
                        miktar_sayi_formatla(float(row["adet"]), row["birim"]),
                        row["birim"],
                        para(float(row["maliyet"])),
                    ),
                )

        def secili_arsiv_urunu():
            return self._tree_ilk_deger(tree)

        def geri_al():
            urun = secili_arsiv_urunu()
            if not urun:
                messagebox.showwarning("Urun Secin", "Lutfen listeden bir urun secin.", parent=pencere)
                return
            if not self._kritik_islem_oncesi_yedek():
                return
            try:
                self.inventory_service.restore_product(urun)
            except ValueError as exc:
                messagebox.showerror("Geri Alinamadi", str(exc), parent=pencere)
                return
            except Exception as exc:
                self.logger.exception("Arsivden geri alma islemi beklenmeyen hata verdi.")
                messagebox.showerror("Beklenmeyen Hata", str(exc), parent=pencere)
                return
            doldur()
            self.tabloyu_yenile()
            messagebox.showinfo("Tamam", f"{urun} tekrar aktif listeye alindi.", parent=pencere)

        def kalici_sil():
            urun = secili_arsiv_urunu()
            if not urun:
                messagebox.showwarning("Urun Secin", "Lutfen listeden bir urun secin.", parent=pencere)
                return
            ilk_onay = messagebox.askyesno(
                "Kalici Sil",
                f"{urun} icin tum hareket gecmisi ve urun kaydi kalici olarak silinsin mi?",
                parent=pencere,
            )
            if not ilk_onay:
                return
            ikinci_onay = messagebox.askyesno(
                "Son Onay",
                "Bu islem geri alinmaz.\nDevam etmek istiyor musunuz?",
                icon="warning",
                parent=pencere,
            )
            if not ikinci_onay:
                return
            yazilan = simpledialog.askstring(
                "Urun Adini Yaz",
                f"Kalici silme icin urun adini aynen yazin:\n\n{urun}",
                parent=pencere,
            )
            if yazilan is None:
                return
            if yazilan.strip() != urun:
                messagebox.showerror(
                    "Onay Eslesmedi",
                    "Yazilan urun adi secili kayit ile eslesmiyor. Islem iptal edildi.",
                    parent=pencere,
                )
                return
            if not self._kritik_islem_oncesi_yedek():
                return
            try:
                self.inventory_service.delete_product_permanently(urun)
            except ValueError as exc:
                messagebox.showerror("Silinemedi", str(exc), parent=pencere)
                return
            except Exception as exc:
                self.logger.exception("Kalici silme islemi beklenmeyen hata verdi.")
                messagebox.showerror("Beklenmeyen Hata", str(exc), parent=pencere)
                return
            doldur()
            self.tabloyu_yenile()
            self._formu_temizle()
            messagebox.showinfo("Tamam", f"{urun} kalici olarak silindi.", parent=pencere)

        alt = tk.Frame(pencere, bg="#f0f2f5")
        alt.pack(fill="x", padx=16, pady=(0, 14))
        tk.Button(
            alt,
            text="Geri Al",
            bg="#2a9d8f",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=geri_al,
        ).pack(side="left", padx=(0, 8))

        tehlikeli_btn = tk.Button(
            alt,
            text="Tehlikeli Islemleri Goster",
            bg="#e9ecef",
            fg="#8b0000",
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=6,
        )
        tehlikeli_btn.pack(side="left")

        tehlikeli_kart = tk.Frame(
            pencere,
            bg="#fff5f5",
            padx=12,
            pady=10,
            highlightbackground="#f1c0c0",
            highlightthickness=1,
        )
        tk.Label(
            tehlikeli_kart,
            text="TEHLIKELI ISLEMLER",
            font=("Segoe UI", 9, "bold"),
            bg="#fff5f5",
            fg="#8b0000",
        ).pack(anchor="w")
        tk.Label(
            tehlikeli_kart,
            text="Kalici silme urun kaydini ve tum hareket gecmisini geri alinmaz sekilde siler.",
            font=("Segoe UI", 9),
            bg="#fff5f5",
            fg="#6b4f4f",
            wraplength=520,
            justify="left",
        ).pack(anchor="w", pady=(4, 8))
        tk.Button(
            tehlikeli_kart,
            text="Kalici Sil",
            bg="#d62828",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=kalici_sil,
        ).pack(anchor="w")

        gorunuyor = {"durum": False}

        def tehlikeli_alani_degistir():
            gorunuyor["durum"] = not gorunuyor["durum"]
            if gorunuyor["durum"]:
                tehlikeli_kart.pack(fill="x", padx=16, pady=(0, 14))
                tehlikeli_btn.config(text="Tehlikeli Islemleri Gizle")
            else:
                tehlikeli_kart.pack_forget()
                tehlikeli_btn.config(text="Tehlikeli Islemleri Goster")

        tehlikeli_btn.config(command=tehlikeli_alani_degistir)

        doldur()

    def yedekler_ac(self, _parent=None):
        pencere = tk.Toplevel(self.root)
        pencere.title("Yedekler")
        pencere.geometry("780x420")
        pencere.configure(bg="#f0f2f5")

        tk.Label(
            pencere,
            text="YEDEKLER",
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(anchor="w", padx=16, pady=(14, 6))

        tk.Label(
            pencere,
            text="Yedekler otomatik olarak gunluk alinir. Isterseniz buradan hemen ek yedek de alabilirsiniz.",
            font=("Segoe UI", 9),
            bg="#f0f2f5",
            fg="#555",
        ).pack(anchor="w", padx=16, pady=(0, 8))

        listbox = tk.Listbox(pencere, font=("Consolas", 10))
        listbox.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def doldur():
            listbox.delete(0, tk.END)
            yedekler = self.backup_service.list_backups()
            if not yedekler:
                listbox.insert(tk.END, "Henuz yedek bulunmuyor.")
                return
            for dosya in yedekler:
                listbox.insert(tk.END, str(dosya))

        def simdi_yedek_al():
            try:
                yol = self.backup_service.create_backup("manuel")
            except Exception as exc:
                self.logger.exception("Manuel yedek alma islemi basarisiz oldu.")
                messagebox.showerror("Yedek Alinamadi", str(exc), parent=pencere)
                return
            doldur()
            if hasattr(self, "lbl_yedek_durum"):
                self.lbl_yedek_durum.config(text=self._yedek_durum_metni())
            messagebox.showinfo("Tamam", f"Yeni yedek olusturuldu.\n\n{yol}", parent=pencere)

        tk.Button(
            pencere,
            text="Simdi Yedek Al",
            bg="#2a9d8f",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=simdi_yedek_al,
        ).pack(anchor="e", padx=16, pady=(0, 16))

        doldur()

    def sistem_bilgisi_ac(self, _parent=None):
        pencere = tk.Toplevel(self.root)
        pencere.title("Sistem Bilgisi")
        pencere.resizable(False, False)
        pencere.transient(self.root)
        pencere.grab_set()
        pencere.configure(bg="#f0f2f5")

        tk.Label(
            pencere,
            text="SISTEM BILGISI",
            font=("Segoe UI", 12, "bold"),
            bg="#f0f2f5",
            fg="#1a1a2e",
        ).pack(anchor="w", padx=16, pady=(14, 8))

        son_yedek = self.backup_service.get_last_backup_log()
        son_yedek_tarihi = son_yedek["tarih"] if son_yedek else "-"
        bilgiler = (
            ("Toplam urun", str(self.product_repository.count_products())),
            ("Aktif urun", str(self.product_repository.count_products(active_only=True))),
            ("Toplam islem", str(self.transaction_repository.count_transactions())),
            ("Son yedek", son_yedek_tarihi),
            ("Veritabani", str(self.db_path)),
            ("Log dosyasi", str(self.log_file)),
            ("Yedek klasoru", str(self.yedekler_dir)),
            ("Rapor klasoru", str(self.raporlar_dir)),
        )

        govde = tk.Frame(pencere, bg="#ffffff", padx=14, pady=12, highlightbackground="#dde2ee", highlightthickness=1)
        govde.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        for index, (etiket, deger) in enumerate(bilgiler):
            tk.Label(
                govde,
                text=f"{etiket}:",
                font=("Segoe UI", 9, "bold"),
                bg="#ffffff",
                fg="#1a1a2e",
                anchor="e",
            ).grid(row=index, column=0, sticky="ne", padx=(0, 10), pady=4)
            tk.Label(
                govde,
                text=deger,
                font=("Segoe UI", 9),
                bg="#ffffff",
                fg="#495057",
                justify="left",
                wraplength=420,
                anchor="w",
            ).grid(row=index, column=1, sticky="nw", pady=4)

        tk.Button(
            pencere,
            text="Kapat",
            bg="#6c757d",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
            command=pencere.destroy,
        ).pack(anchor="e", padx=16, pady=(0, 16))

        self._pencereyi_ortala(pencere)
