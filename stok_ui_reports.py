from __future__ import annotations

import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox, ttk

from stok_utils import (
    CSV_KONTROL_ARALIGI_MS,
    miktar_formatla,
    para,
    turkce_ay_yil,
)


class ReportsUiMixin:
    def rapor_ac(self):
        c = self.ui_colors
        f = self.ui_fonts
        simdi = datetime.now()
        win = tk.Toplevel(self.root)
        win.title("Raporlar")
        win.geometry("1320x720")
        win.configure(bg=c["bg"])

        baslik_fr = tk.Frame(
            win,
            bg=c["header"],
            pady=10,
            highlightbackground=c["header_border"],
            highlightthickness=1,
        )
        baslik_fr.pack(fill="x")
        tk.Label(
            baslik_fr,
            text="Raporlar",
            font=f["title"],
            bg=c["header"],
            fg=c["title_on_dark"],
        ).pack(side="left", padx=16)

        tk.Button(
            baslik_fr,
            text="Bu Ay CSV Al",
            font=f["button_small"],
            padx=12,
            pady=5,
            command=lambda: self._secili_ayi_csv_olustur(parent=win),
            **self._buton_stili("primary"),
        ).pack(side="right", padx=16)

        filtre_fr = tk.Frame(
            win,
            bg=c["panel"],
            pady=10,
            padx=15,
            highlightbackground=c["border"],
            highlightthickness=1,
        )
        filtre_fr.pack(fill="x", padx=12, pady=(10, 4))

        sv_mod = tk.StringVar(value="gun")
        sv_urun = tk.StringVar()
        sv_gun = tk.StringVar(value=f"{simdi.day:02d}")
        sv_ay = tk.StringVar(value=f"{simdi.month:02d}")
        sv_yil = tk.StringVar(value=str(simdi.year))
        rapor_yenileme = {"job": None}

        tk.Label(
            filtre_fr,
            text="Rapor:",
            font=f["label_bold"],
            bg=c["panel"],
            fg=c["text"],
        ).grid(row=0, column=0, padx=(0, 12))

        secenekler = [("Bugun", "gun"), ("Bu Ay", "ay"), ("Secili Tarih", "tarih")]
        for index, (etiket, deger) in enumerate(secenekler, start=1):
            tk.Radiobutton(
                filtre_fr,
                text=etiket,
                value=deger,
                variable=sv_mod,
                bg=c["panel"],
                activebackground=c["panel"],
                fg=c["text"],
                activeforeground=c["text"],
                font=f["label"],
                selectcolor=c["panel"],
                command=lambda: verileri_doldur(),
            ).grid(row=0, column=index, padx=4)

        tk.Label(filtre_fr, text="Urun:", bg=c["panel"], fg=c["muted"], font=f["label"]).grid(row=0, column=4, padx=(14, 4))
        tk.Entry(
            filtre_fr,
            textvariable=sv_urun,
            width=18,
            font=f["label"],
            relief="solid",
            bd=1,
            bg=c["panel"],
            fg=c["text"],
            highlightthickness=1,
            highlightbackground=c["border"],
            highlightcolor=c["primary"],
            insertbackground=c["text"],
        ).grid(
            row=0, column=5, padx=(0, 18)
        )

        tk.Label(filtre_fr, text="Gun:", bg=c["panel"], fg=c["muted"], font=f["label"]).grid(row=0, column=6, padx=(0, 3))
        tk.Spinbox(filtre_fr, from_=1, to=31, textvariable=sv_gun, width=5, format="%02.0f", font=f["label"]).grid(
            row=0, column=7, padx=(0, 8)
        )
        tk.Label(filtre_fr, text="Ay:", bg=c["panel"], fg=c["muted"], font=f["label"]).grid(row=0, column=8, padx=(0, 3))
        tk.Spinbox(filtre_fr, from_=1, to=12, textvariable=sv_ay, width=5, format="%02.0f", font=f["label"]).grid(
            row=0, column=9, padx=(0, 8)
        )
        tk.Label(filtre_fr, text="Yil:", bg=c["panel"], fg=c["muted"], font=f["label"]).grid(row=0, column=10, padx=(0, 3))
        tk.Spinbox(filtre_fr, from_=2000, to=2099, textvariable=sv_yil, width=7, font=f["label"]).grid(
            row=0, column=11, padx=(0, 8)
        )

        def planli_yenile(*_):
            onceki_is = rapor_yenileme["job"]
            if onceki_is is not None:
                win.after_cancel(onceki_is)
            rapor_yenileme["job"] = win.after(250, verileri_doldur)

        def bugune_don():
            sv_mod.set("gun")
            sv_gun.set(f"{simdi.day:02d}")
            sv_ay.set(f"{simdi.month:02d}")
            sv_yil.set(str(simdi.year))
            verileri_doldur()

        tk.Button(
            filtre_fr,
            text="Bugune Don",
            font=f["button_small"],
            command=bugune_don,
            padx=10,
            pady=4,
            **self._buton_stili("neutral"),
        ).grid(row=0, column=12, padx=4)

        sekmeler = ttk.Notebook(win)
        sekmeler.pack(fill="both", expand=True, padx=12, pady=4)

        ozet_sekme = tk.Frame(sekmeler, bg=c["bg"])
        detay_sekme = tk.Frame(sekmeler, bg=c["bg"])
        sekmeler.add(ozet_sekme, text="Ozet")
        sekmeler.add(detay_sekme, text="Detaylar")

        ozet_grid = tk.Frame(ozet_sekme, bg=c["bg"])
        ozet_grid.pack(fill="x", padx=8, pady=(10, 8))
        for index in range(2):
            ozet_grid.columnconfigure(index, weight=1)

        def ozet_karti(parent, satir, sutun, baslik, renk):
            kart = tk.Frame(
                parent,
                bg=c["panel"],
                padx=14,
                pady=12,
                highlightbackground=c["border"],
                highlightthickness=1,
            )
            kart.grid(row=satir, column=sutun, sticky="nsew", padx=6, pady=6)
            tk.Label(
                kart,
                text=baslik,
                font=f["label_bold"],
                bg=c["panel"],
                fg=c["muted"],
            ).pack(anchor="w")
            deger_lbl = tk.Label(
                kart,
                text="-",
                font=f["title"],
                bg=c["panel"],
                fg=renk,
            )
            deger_lbl.pack(anchor="w", pady=(6, 0))
            return deger_lbl

        lbl_ozet_satis = ozet_karti(ozet_grid, 0, 0, "Toplam satis", c["success"])
        lbl_ozet_alis = ozet_karti(ozet_grid, 0, 1, "Toplam alis", c["primary"])
        lbl_ozet_kar = ozet_karti(ozet_grid, 1, 0, "Tahmini kar", c["danger"])
        lbl_ozet_cok_satan = ozet_karti(ozet_grid, 1, 1, "En cok satan urun", c["text"])

        lbl_ozet_donem = tk.Label(
            ozet_sekme,
            text="Donem ozeti hazirlaniyor.",
            font=f["label"],
            bg=c["bg"],
            fg=c["text"],
            anchor="w",
        )
        lbl_ozet_donem.pack(fill="x", padx=14, pady=(0, 8))

        lbl_ozet_not = tk.Label(
            ozet_sekme,
            text="Detayli finansal alanlari gormek icin Detaylar sekmesini acabilirsiniz.",
            font=f["label"],
            bg=c["bg"],
            fg=c["muted"],
            anchor="w",
        )
        lbl_ozet_not.pack(fill="x", padx=14, pady=(0, 10))

        icerik_fr = tk.Frame(detay_sekme, bg=c["bg"])
        icerik_fr.pack(fill="both", expand=True, padx=4, pady=(6, 0))
        icerik_fr.columnconfigure(0, weight=3)
        icerik_fr.columnconfigure(1, weight=2)
        icerik_fr.rowconfigure(0, weight=1)

        def kolonlari_oranli_sigdir(tree: ttk.Treeview, kolonlar, min_genislik: int = 80):
            kolon_listesi = tuple(kolonlar)
            toplam_agirlik = sum(agirlik for _, agirlik in kolon_listesi) or 1

            def uygula(_event=None):
                toplam_genislik = max(
                    tree.winfo_width() - 6,
                    min_genislik * len(kolon_listesi),
                )
                dagilimlar = []
                kullanilan = 0
                for kolon, agirlik in kolon_listesi:
                    genislik = max(
                        min_genislik,
                        int((toplam_genislik * agirlik) / toplam_agirlik),
                    )
                    dagilimlar.append([kolon, genislik])
                    kullanilan += genislik

                fark = toplam_genislik - kullanilan
                index = 0
                while fark > 0 and dagilimlar:
                    dagilimlar[index % len(dagilimlar)][1] += 1
                    fark -= 1
                    index += 1

                for kolon, genislik in dagilimlar:
                    tree.column(kolon, width=genislik, minwidth=min_genislik, stretch=True)

            tree.bind("<Configure>", uygula, add="+")
            tree.after_idle(uygula)

        sol_fr = tk.Frame(icerik_fr, bg=c["bg"])
        sol_fr.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(sol_fr, text="ISLEM KAYITLARI", font=f["section"], bg=c["bg"], fg=c["accent"]).pack(anchor="w", pady=(0, 4))

        sol_kart = tk.Frame(sol_fr, bg=c["panel"], highlightbackground=c["border"], highlightthickness=1)
        sol_kart.pack(fill="both", expand=True)

        r_vsb = ttk.Scrollbar(sol_kart, orient="vertical")
        r_tree = ttk.Treeview(
            sol_kart,
            columns=("tarih", "urun", "tip", "adet", "fiyat", "maliyet", "neden"),
            show="headings",
            style="Rapor.Treeview",
            yscrollcommand=r_vsb.set,
        )
        r_vsb.config(command=r_tree.yview)
        r_vsb.pack(side="right", fill="y")
        r_tree.pack(fill="both", expand=True)
        for kolon, baslik, genislik, anchor in (
            ("tarih", "Tarih", 145, "center"),
            ("urun", "Urun", 125, "w"),
            ("tip", "Islem", 105, "center"),
            ("adet", "Miktar", 90, "center"),
            ("fiyat", "Birim Fiyat", 95, "e"),
            ("maliyet", "Birim Maliyet", 95, "e"),
            ("neden", "Neden", 180, "w"),
        ):
            r_tree.heading(kolon, text=baslik)
            r_tree.column(kolon, width=genislik, anchor=anchor, stretch=True)
        kolonlari_oranli_sigdir(
            r_tree,
            (
                ("tarih", 12),
                ("urun", 12),
                ("tip", 10),
                ("adet", 9),
                ("fiyat", 10),
                ("maliyet", 10),
                ("neden", 22),
            ),
        )

        sag_fr = tk.Frame(icerik_fr, bg=c["bg"])
        sag_fr.grid(row=0, column=1, sticky="nsew")
        tk.Label(sag_fr, text="URUN BAZLI OZET", font=f["section"], bg=c["bg"], fg=c["accent"]).pack(anchor="w", pady=(0, 4))

        sag_kart = tk.Frame(sag_fr, bg=c["panel"], highlightbackground=c["border"], highlightthickness=1)
        sag_kart.pack(fill="both", expand=True)

        o_vsb = ttk.Scrollbar(sag_kart, orient="vertical")
        o_tree = ttk.Treeview(
            sag_kart,
            columns=("urun", "adet", "ciro", "cogs", "kar"),
            show="headings",
            style="Ozet.Treeview",
            yscrollcommand=o_vsb.set,
        )
        o_vsb.config(command=o_tree.yview)
        o_vsb.pack(side="right", fill="y")
        o_tree.pack(fill="both", expand=True)
        for kolon, baslik, genislik, anchor in (
            ("urun", "Urun", 130, "w"),
            ("adet", "Satis Miktari", 95, "center"),
            ("ciro", "Ciro", 100, "e"),
            ("cogs", "Maliyet", 100, "e"),
            ("kar", "Net Kar", 100, "e"),
        ):
            o_tree.heading(kolon, text=baslik)
            o_tree.column(kolon, width=genislik, anchor=anchor, stretch=True)
        kolonlari_oranli_sigdir(
            o_tree,
            (
                ("urun", 20),
                ("adet", 20),
                ("ciro", 20),
                ("cogs", 20),
                ("kar", 20),
            ),
        )

        icgoru_kart = tk.Frame(
            sag_fr,
            bg=c["panel"],
            padx=12,
            pady=10,
            highlightbackground=c["border"],
            highlightthickness=1,
        )
        icgoru_kart.pack(fill="x", pady=(8, 0))
        tk.Label(
            icgoru_kart,
            text="ONE CIKANLAR",
            font=f["section"],
            bg=c["panel"],
            fg=c["accent"],
        ).pack(anchor="w")
        lbl_icgoruler = tk.Label(
            icgoru_kart,
            text="Bu donem icin ozet hazirlaniyor.",
            justify="left",
            anchor="w",
            wraplength=420,
            font=f["label"],
            bg=c["panel"],
            fg=c["muted"],
        )
        lbl_icgoruler.pack(fill="x", pady=(6, 0))

        alt_fr = tk.Frame(detay_sekme, bg=c["panel"], pady=8, highlightbackground=c["border"], highlightthickness=1)
        alt_fr.pack(fill="x", side="bottom")
        lbl_donem = tk.Label(alt_fr, text="", font=f["label"], bg=c["panel"], fg=c["muted"])
        lbl_donem.pack()
        lbl_ozet = tk.Label(
            alt_fr,
            text="",
            font=("Segoe UI", 10, "bold"),
            bg=c["panel"],
            fg="#d97706",
        )
        lbl_ozet.pack()

        def ozet_satiri_basligi(satirlar, gosterim_alani: str) -> str:
            if not satirlar:
                return "-"
            ilk = satirlar[0]
            deger = ilk[gosterim_alani]
            birim = ilk.get("birim", "adet")
            if gosterim_alani == "adet":
                deger_metin = miktar_formatla(deger, birim)
            else:
                deger_metin = para(deger)
            return f"{ilk['urun']} ({deger_metin})"

        def tarih_araligi_olustur():
            mod = sv_mod.get()
            if mod == "gun":
                return self.input_parser.build_tarih_araligi("gun", sv_gun.get(), sv_ay.get(), sv_yil.get())
            if mod == "ay":
                return self.input_parser.build_tarih_araligi("ay", "", sv_ay.get(), sv_yil.get())
            return self.input_parser.build_tarih_araligi("ay", sv_gun.get(), sv_ay.get(), sv_yil.get())

        def verileri_doldur(*_):
            rapor_yenileme["job"] = None
            for tree in (r_tree, o_tree):
                self._tree_temizle(tree)

            try:
                baslangic, bitis, donem_etiketi = tarih_araligi_olustur()
            except ValueError as exc:
                hata = str(exc)
                lbl_ozet_donem.config(text=hata, fg=c["danger"])
                for lbl in (lbl_ozet_satis, lbl_ozet_alis, lbl_ozet_kar, lbl_ozet_cok_satan):
                    lbl.config(text="-")
                lbl_donem.config(text=hata, fg=c["danger"])
                lbl_ozet.config(text="")
                lbl_icgoruler.config(text="")
                return

            satirlar = self.report_service.get_transaction_rows(
                baslangic,
                bitis,
                urun_filtre=self._urun_adi_temizle(sv_urun.get()),
                descending=True,
            )
            ozet = self.report_service.build_summary(satirlar)

            lbl_ozet_donem.config(text=f"{donem_etiketi} icin ozet", fg=c["text"])
            lbl_ozet_satis.config(text=para(ozet["toplam_ciro"]))
            lbl_ozet_alis.config(text=para(ozet["toplam_alim"]))
            lbl_ozet_kar.config(text=para(ozet["net_kar"]))
            lbl_ozet_cok_satan.config(text=ozet_satiri_basligi(ozet["en_cok_satanlar"], "adet"))

            for row in satirlar:
                r_tree.insert(
                    "",
                    "end",
                    values=(
                        row["tarih"],
                        row["urun"],
                        self.report_service.transaction_type_label(row["tip"]),
                        miktar_formatla(float(row["adet"]), row["birim"]),
                        para(float(row["fiyat"])),
                        para(float(row["maliyet"])),
                        row["neden"],
                    ),
                )

            for veri in ozet["urun_kar_listesi"]:
                o_tree.insert(
                    "",
                    "end",
                    values=(
                        veri["urun"],
                        miktar_formatla(veri["adet"], veri["birim"]),
                        para(veri["ciro"]),
                        para(veri["cogs"]),
                        para(veri["net_kar"]),
                    ),
                )

            sayilar = ozet["sayilar"]
            lbl_donem.config(
                text=(
                    f"{donem_etiketi} | "
                    f"Alim: {sayilar.get('alim', 0)} | "
                    f"Satis: {sayilar.get('satis', 0)} | "
                    f"Stok duzeltme: {sayilar.get('duzeltme', 0)} | "
                    f"Arsiv: {sayilar.get('arsiv', 0)}"
                ),
                fg=c["muted"],
            )
            lbl_ozet.config(
                text=(
                    f"Alim harcamasi: {para(ozet['toplam_alim'])}"
                    f"     Satis cirosu: {para(ozet['toplam_ciro'])}"
                    f"     Satilan malin maliyeti: {para(ozet['toplam_cogs'])}"
                    f"     Stok duzeltme etkisi: {para(ozet['duzeltme_tutari'])}"
                    f"     Net kar: {para(ozet['net_kar'])}"
                )
            )
            lbl_icgoruler.config(
                text=(
                    f"En cok satan: {ozet_satiri_basligi(ozet['en_cok_satanlar'], 'adet')}\n"
                    f"En az satan: {ozet_satiri_basligi(ozet['en_az_satanlar'], 'adet')}\n"
                    f"En karli urun: {ozet_satiri_basligi(ozet['en_karli_urunler'], 'net_kar')}"
                )
            )

        for sv in (sv_urun, sv_gun, sv_ay, sv_yil):
            sv.trace_add("write", planli_yenile)
        verileri_doldur()

    def _secili_ayi_csv_olustur(self, parent=None):
        bugun = date.today()
        yil, ay = bugun.year, bugun.month
        if not self._csv_olustur(yil, ay):
            return
        dosya = self.csv_service.csv_dosya_yolu(yil, ay)
        messagebox.showinfo(
            "CSV Hazir",
            f"{turkce_ay_yil(yil, ay)} icin CSV olusturuldu.\n\nDosya: {dosya}",
            parent=parent,
        )

    def _csv_periyodik_kontrol(self):
        self._csv_kontrol()
        self.root.after(CSV_KONTROL_ARALIGI_MS, self._csv_periyodik_kontrol)

    def _csv_kontrol(self):
        olusturulacak_aylar = self.csv_service.bekleyen_csv_aylari()
        if not olusturulacak_aylar:
            return

        for yil_ay in olusturulacak_aylar:
            yil, ay = map(int, yil_ay.split("-"))
            if self._csv_olustur(yil, ay):
                self.logger.info("Eksik aylik CSV sessizce olusturuldu | donem=%s", yil_ay)

    def _csv_olustur(self, yil: int, ay: int) -> bool:
        try:
            return self.csv_service.csv_olustur(yil, ay)
        except Exception as exc:
            self.logger.exception("CSV olusturma islemi basarisiz oldu.")
            messagebox.showerror(
                "CSV Hatasi",
                f"CSV olusturulamadi.\n\nDetay: {exc}",
            )
            return False
