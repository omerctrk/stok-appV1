from __future__ import annotations

from tkinter import END, messagebox

from stok_utils import miktar_sayi_formatla, para


class StockUiMixin:
    def _birim_degisti(self, _event=None):
        if self.sv_birim.get() == "metre":
            self.lbl_fiyat.config(text="Birim fiyat (TL/mt):")
        else:
            self.lbl_fiyat.config(text="Birim fiyat (TL/adet):")

    def tabloyu_yenile(self):
        secili_urun = self._secili_urun_adi()
        self._tree_temizle(self.tree)

        self.ana_stok_satirlari = self._aktif_stok_satirlari()
        filtrelenmis = self._filtrelenmis_stok_satirlari(self.ana_stok_satirlari)

        yeniden_sec = None
        for index, row in enumerate(filtrelenmis):
            durum, tag_adi = self._durum_bilgisi(row)
            tag = f"cift_{tag_adi}" if index % 2 else tag_adi
            item_id = self.tree.insert(
                "",
                "end",
                values=(
                    row["urun"],
                    miktar_sayi_formatla(float(row["adet"]), row["birim"]),
                    row["birim"],
                    para(float(row["maliyet"])),
                    durum,
                ),
                tags=(tag,),
            )
            if row["urun"] == secili_urun:
                yeniden_sec = item_id

        if yeniden_sec:
            self.tree.selection_set(yeniden_sec)
            self.tree.focus(yeniden_sec)
            self.tree.see(yeniden_sec)

        self._ana_ozeti_guncelle(self.ana_stok_satirlari, len(filtrelenmis))
        self._secili_urun_bilgisi_guncelle(secili_urun)

    def _secim_yap(self, _event=None):
        urun = self._secili_urun_adi()
        if not urun:
            return

        kayit = self.inventory_service.get_product_record(urun, include_inactive=True)
        if not kayit:
            return

        self.entry_urun.delete(0, END)
        self.entry_urun.insert(0, urun)
        self.sv_birim.set(kayit["birim"])
        self._birim_degisti()
        self.entry_fiyat.delete(0, END)

        self._secili_urun_bilgisi_guncelle(urun)

    def _formu_temizle(self):
        for entry in (self.entry_urun, self.entry_adet, self.entry_fiyat):
            entry.delete(0, END)
        self.sv_birim.set("adet")
        self._birim_degisti()
        secim = self.tree.selection()
        if secim:
            self.tree.selection_remove(*secim)
        self.tree.focus("")
        self._secili_urun_bilgisi_guncelle("")

    def islem_yap(self, tip: str):
        urun = self._urun_adi_temizle(self.entry_urun.get())
        birim = self.sv_birim.get()

        if not urun:
            messagebox.showerror(
                "Eksik Bilgi",
                "Urun adi bos birakilamaz.\n\nLutfen urun adini yazin ya da listeden secin.",
            )
            self.entry_urun.focus_set()
            return

        try:
            adet = self._miktar_oku(self.entry_adet.get(), birim)
        except ValueError as exc:
            messagebox.showerror(
                "Miktar Hatasi",
                f"Miktar bilgisi anlasilamadi.\n\nDetay: {exc}",
            )
            self.entry_adet.focus_set()
            return

        try:
            fiyat = self._fiyat_oku(self.entry_fiyat.get())
        except ValueError as exc:
            messagebox.showerror(
                "Fiyat Hatasi",
                f"Fiyat bilgisi anlasilamadi.\n\nDetay: {exc}",
            )
            self.entry_fiyat.focus_set()
            return

        if not self._kritik_islem_oncesi_yedek():
            return

        try:
            if tip == "alim":
                self.inventory_service.record_purchase(urun, adet, fiyat, birim)
                message = f"{urun} icin alim kaydi eklendi."
            else:
                self.inventory_service.record_sale(urun, adet, fiyat, birim)
                message = f"{urun} icin satis kaydi eklendi."
        except ValueError as exc:
            messagebox.showerror(
                "Islem Tamamlanamadi",
                f"Islem kaydedilemedi.\n\nDetay: {exc}",
            )
            return
        except Exception as exc:
            self.logger.exception("Ana islem akisi beklenmeyen hata ile sonlandi.")
            messagebox.showerror(
                "Beklenmeyen Hata",
                f"Islem sirasinda beklenmeyen bir hata oldu.\n\nDetay: {exc}",
            )
            return

        self.tabloyu_yenile()
        self._formu_temizle()
        messagebox.showinfo("Islem Tamam", message)
