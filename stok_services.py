from __future__ import annotations

import csv
import sqlite3
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, TypedDict

from stok_data import DatabaseManager
from stok_logging import get_logger
from stok_repositories import ProductRepository, ReportRepository, TransactionRepository
from stok_utils import (
    EPSILON,
    TARIH_FORMATI,
    ay_anahtari,
    ay_anahtari_coz,
    ay_baslangici,
    birim_kisa_etiketi,
    guvli_float,
    miktar_sayi_formatla,
    normalize_product_name,
    sayi_formatla,
    sonraki_ay_baslangici,
    sonraki_ay_ilk_gunu,
    turkce_ay_yil,
)
from stok_validators import (
    ValidationError,
    validate_archive_input,
    validate_product_name,
    validate_product_input,
    validate_purchase_input,
    validate_return_input,
    validate_sale_input,
    validate_stock_adjustment_input,
)


class ArchiveSuggestion(TypedDict):
    urun: str
    birim: str
    adet: float
    maliyet: float
    category: str
    supplier: str
    barcode: str
    onerilen_neden: str


class InputParser:
    """Parses and validates user-entered primitive values for the UI layer."""

    def parse_miktar(self, metin: str, birim: str) -> float:
        if birim == "metre":
            miktar = round(guvli_float(metin), 6)
        else:
            temiz = metin.strip()
            if not temiz or any(imlec in temiz for imlec in ",."):
                raise ValueError("Adet alanina tam sayi girin.")
            miktar = int(temiz)

        if miktar <= 0:
            raise ValueError("Miktar sifirdan buyuk olmali.")
        return float(miktar)

    def parse_fiyat(self, metin: str) -> float:
        fiyat = round(guvli_float(metin), 6)
        if fiyat <= 0:
            raise ValueError("Fiyat sifirdan buyuk olmali.")
        return fiyat

    def parse_tamsayi(
        self,
        metin: str,
        varsayilan: int,
        alt_sinir: int,
        ust_sinir: int,
        alan_adi: str,
    ) -> int:
        temiz = metin.strip()
        if not temiz:
            return varsayilan
        if not temiz.isdigit():
            raise ValueError(f"{alan_adi} alani sayisal olmali.")
        deger = int(temiz)
        if not alt_sinir <= deger <= ust_sinir:
            raise ValueError(
                f"{alan_adi} alani {alt_sinir} ile {ust_sinir} arasinda olmali."
            )
        return deger

    def build_tarih_araligi(
        self,
        mod: str,
        gun_metin: str,
        ay_metin: str,
        yil_metin: str,
    ) -> tuple[datetime, datetime, str]:
        simdi = datetime.now()
        yil = self.parse_tamsayi(yil_metin, simdi.year, 2000, 2099, "Yil")
        ay = self.parse_tamsayi(ay_metin, simdi.month, 1, 12, "Ay")
        son_gun = monthrange(yil, ay)[1]

        if mod == "gun":
            varsayilan_gun = simdi.day if (yil, ay) == (simdi.year, simdi.month) else 1
            gun = self.parse_tamsayi(gun_metin, varsayilan_gun, 1, 31, "Gun")
            if gun > son_gun:
                raise ValueError(f"{gun:02d}.{ay:02d}.{yil} gecerli bir tarih degil.")
            baslangic = datetime(yil, ay, gun)
            return baslangic, baslangic + timedelta(days=1), baslangic.strftime("%d.%m.%Y")

        gun_filtre = gun_metin.strip()
        if gun_filtre:
            gun = self.parse_tamsayi(gun_filtre, 1, 1, 31, "Gun")
            if gun > son_gun:
                raise ValueError(f"{gun:02d}.{ay:02d}.{yil} gecerli bir tarih degil.")
            baslangic = datetime(yil, ay, gun)
            return baslangic, baslangic + timedelta(days=1), baslangic.strftime("%d.%m.%Y")

        baslangic = ay_baslangici(yil, ay)
        return baslangic, sonraki_ay_baslangici(yil, ay), turkce_ay_yil(yil, ay)


class InventoryService:
    """Inventory business rules for stock and product lifecycle operations."""

    def __init__(
        self,
        database: DatabaseManager,
        product_repository: ProductRepository,
        transaction_repository: TransactionRepository,
    ):
        self.database = database
        self.product_repository = product_repository
        self.transaction_repository = transaction_repository
        self.logger = get_logger(__name__)

    def list_products(self, active_only: bool = True):
        return self.product_repository.list_products(active_only=active_only)

    def list_archived_products(self):
        return self.product_repository.list_archived_products()

    @staticmethod
    def _build_archive_suggestion(row) -> ArchiveSuggestion:
        return {
            "urun": row["urun"],
            "birim": row["birim"],
            "adet": float(row["adet"]),
            "maliyet": float(row["maliyet"]),
            "category": row["category"],
            "supplier": row["supplier"],
            "barcode": row["barcode"],
            "onerilen_neden": "Stok miktari sifir oldugu icin arsive alinabilir.",
        }

    def list_archive_suggestions(self) -> list[ArchiveSuggestion]:
        """Return active products that reached zero stock and can be archived."""
        return [
            self._build_archive_suggestion(row)
            for row in self.product_repository.list_zero_stock_active_products()
        ]

    def needs_archive_suggestion(self, urun: str) -> bool:
        """Tell whether an active product should be suggested for archiving."""
        kayit = self.get_product_record(urun, include_inactive=True)
        if not kayit:
            return False
        return bool(int(kayit["active"]) and abs(float(kayit["adet"])) <= EPSILON)

    def get_product_record(self, urun: str, include_inactive: bool = True):
        return self.product_repository.get_by_name(
            urun,
            include_inactive=include_inactive,
        )

    def get_last_transaction(self, urun: str):
        return self.transaction_repository.get_last_transaction(urun)

    def get_last_transaction_by_type(self, urun: str, tip: str):
        temiz_urun = normalize_product_name(urun)
        return self.transaction_repository.get_last_transaction_by_type(temiz_urun, tip)

    def _timestamp(self) -> str:
        return datetime.now().strftime(TARIH_FORMATI)

    @staticmethod
    def default_min_stock_for_unit(birim: str) -> float:
        return 10.0 if birim == "metre" else 5.0

    def _normalize_product_metadata(
        self,
        birim: str,
        existing=None,
        min_stock: Optional[float] = None,
        category: Optional[str] = None,
        supplier: Optional[str] = None,
        barcode: Optional[str] = None,
    ) -> dict[str, object]:
        varsayilan_min_stock = self.default_min_stock_for_unit(birim)
        mevcut_min_stock = varsayilan_min_stock
        if existing and "min_stock" in existing.keys():
            mevcut_deger = float(existing["min_stock"])
            if mevcut_deger > 0:
                mevcut_min_stock = mevcut_deger

        belirlenen_min_stock = mevcut_min_stock if min_stock is None else max(float(min_stock), 0.0)
        return {
            "min_stock": round(belirlenen_min_stock, 6),
            "category": (
                existing["category"]
                if existing and category is None
                else (category or "").strip()
            ),
            "supplier": (
                existing["supplier"]
                if existing and supplier is None
                else (supplier or "").strip()
            ),
            "barcode": (
                existing["barcode"]
                if existing and barcode is None
                else (barcode or "").strip()
            ),
        }

    def _set_product(
        self,
        urun: str,
        adet: float,
        maliyet: float,
        birim: str,
        active: int,
        existing,
        min_stock: Optional[float] = None,
        category: Optional[str] = None,
        supplier: Optional[str] = None,
        barcode: Optional[str] = None,
    ) -> None:
        now = self._timestamp()
        metadata = self._normalize_product_metadata(
            birim=birim,
            existing=existing,
            min_stock=min_stock,
            category=category,
            supplier=supplier,
            barcode=barcode,
        )
        if existing:
            self.product_repository.update_product(
                urun=urun,
                adet=adet,
                maliyet=maliyet,
                birim=birim,
                min_stock=float(metadata["min_stock"]),
                category=str(metadata["category"]),
                supplier=str(metadata["supplier"]),
                barcode=str(metadata["barcode"]),
                active=active,
                updated_at=now,
            )
        else:
            self.product_repository.insert_product(
                urun=urun,
                adet=adet,
                maliyet=maliyet,
                birim=birim,
                min_stock=float(metadata["min_stock"]),
                category=str(metadata["category"]),
                supplier=str(metadata["supplier"]),
                barcode=str(metadata["barcode"]),
                active=active,
                created_at=now,
                updated_at=now,
            )

    def _insert_transaction(
        self,
        urun: str,
        adet: float,
        fiyat: float,
        maliyet: float,
        tip: str,
        birim: str,
        neden: str = "",
    ) -> None:
        self.transaction_repository.insert_transaction(
            urun=urun,
            adet=round(adet, 6),
            fiyat=round(fiyat, 6),
            maliyet=round(maliyet, 6),
            tip=tip,
            tarih=self._timestamp(),
            birim=birim,
            neden=neden.strip(),
        )

    def update_product_metadata(
        self,
        urun: str,
        min_stock: Optional[float] = None,
        category: Optional[str] = None,
        supplier: Optional[str] = None,
        barcode: Optional[str] = None,
    ) -> None:
        temiz_urun = validate_product_name(urun)
        mevcut = self.get_product_record(temiz_urun, include_inactive=True)
        if not mevcut:
            raise ValueError("Urun bulunamadi.")

        metadata = self._normalize_product_metadata(
            birim=mevcut["birim"],
            existing=mevcut,
            min_stock=min_stock,
            category=category,
            supplier=supplier,
            barcode=barcode,
        )
        with self.database.transaction():
            self.product_repository.update_product_metadata(
                urun=temiz_urun,
                min_stock=float(metadata["min_stock"]),
                category=str(metadata["category"]),
                supplier=str(metadata["supplier"]),
                barcode=str(metadata["barcode"]),
                updated_at=self._timestamp(),
            )
        self.logger.info(
            "Urun metadatasi guncellendi | urun=%s | min_stock=%s | category=%s | supplier=%s | barcode=%s",
            temiz_urun,
            metadata["min_stock"],
            metadata["category"],
            metadata["supplier"],
            metadata["barcode"],
        )

    def rename_product(self, old_name: str, new_name: str) -> None:
        eski_urun = validate_product_name(normalize_product_name(old_name))
        yeni_urun = validate_product_name(normalize_product_name(new_name))
        if eski_urun == yeni_urun:
            raise ValueError("Yeni urun adi mevcut adla ayni.")

        mevcut = self.get_product_record(eski_urun, include_inactive=True)
        if not mevcut:
            raise ValueError("Urun bulunamadi.")

        cakisan = self.get_product_record(yeni_urun, include_inactive=True)
        if cakisan:
            raise ValueError("Bu adla kayitli baska bir urun zaten var.")

        with self.database.transaction():
            self.product_repository.rename_product(
                old_name=eski_urun,
                new_name=yeni_urun,
                updated_at=self._timestamp(),
            )
            self.transaction_repository.rename_product(eski_urun, yeni_urun)
        self.logger.warning("Urun adi degistirildi | eski=%s | yeni=%s", eski_urun, yeni_urun)

    def record_purchase(self, urun: str, adet: float, fiyat: float, birim: str) -> None:
        product = validate_purchase_input(urun, adet, fiyat, birim)
        mevcut = self.get_product_record(urun, include_inactive=True)
        with self.database.transaction():
            if mevcut:
                stok_birimi = mevcut["birim"]
                if stok_birimi != product.birim:
                    raise ValidationError(
                        f"Bu urun sistemde '{stok_birimi}' birimiyle kayitli."
                    )
                mevcut_adet = float(mevcut["adet"])
                mevcut_maliyet = float(mevcut["maliyet"])
                yeni_adet = round(mevcut_adet + adet, 6)
                yeni_maliyet = round(
                    ((mevcut_adet * mevcut_maliyet) + (adet * fiyat)) / yeni_adet,
                    6,
                )
                self._set_product(urun, yeni_adet, yeni_maliyet, product.birim, 1, mevcut)
            else:
                self._set_product(urun, adet, fiyat, product.birim, 1, None)
            self._insert_transaction(urun, adet, fiyat, fiyat, "alim", product.birim)
        self.logger.info(
            "Alim kaydi olusturuldu | urun=%s | miktar=%s | fiyat=%s | birim=%s",
            urun,
            adet,
            fiyat,
            product.birim,
        )

    def record_sale(self, urun: str, adet: float, fiyat: float, birim: str) -> None:
        mevcut = self.get_product_record(urun, include_inactive=False)
        if not mevcut:
            raise ValueError("Urun stokta bulunamadi.")
        product = validate_sale_input(
            urun,
            adet,
            fiyat,
            birim,
            mevcut_adet=float(mevcut["adet"]),
        )
        if mevcut["birim"] != product.birim:
            raise ValidationError(
                f"Bu urun stokta '{mevcut['birim']}' birimiyle kayitli."
            )
        mevcut_adet = float(mevcut["adet"])

        with self.database.transaction():
            yeni_adet = round(max(mevcut_adet - adet, 0.0), 6)
            if abs(yeni_adet) <= EPSILON:
                yeni_adet = 0.0
            self._set_product(
                urun,
                yeni_adet,
                float(mevcut["maliyet"]),
                product.birim,
                int(mevcut["active"]),
                mevcut,
            )
            self._insert_transaction(
                urun,
                adet,
                fiyat,
                float(mevcut["maliyet"]),
                "satis",
                product.birim,
            )
        self.logger.info(
            "Satis kaydi olusturuldu | urun=%s | miktar=%s | fiyat=%s | birim=%s",
            urun,
            adet,
            fiyat,
            product.birim,
        )

    def record_sale_return(
        self,
        urun: str,
        adet: float,
        fiyat: float,
        birim: str,
        neden: str,
    ) -> None:
        mevcut = self.get_product_record(urun, include_inactive=False)
        if not mevcut:
            raise ValueError("Urun stokta bulunamadi.")
        product = validate_return_input(urun, adet, fiyat, birim, neden)
        if mevcut["birim"] != product.birim:
            raise ValidationError(
                f"Bu urun stokta '{mevcut['birim']}' birimiyle kayitli."
            )

        with self.database.transaction():
            yeni_adet = round(float(mevcut["adet"]) + adet, 6)
            self._set_product(
                urun,
                yeni_adet,
                float(mevcut["maliyet"]),
                product.birim,
                int(mevcut["active"]),
                mevcut,
            )
            self._insert_transaction(
                urun,
                adet,
                fiyat,
                float(mevcut["maliyet"]),
                "satis_iade",
                product.birim,
                neden,
            )
        self.logger.info(
            "Satis iadesi kaydi olusturuldu | urun=%s | miktar=%s | fiyat=%s | birim=%s | neden=%s",
            urun,
            adet,
            fiyat,
            product.birim,
            neden,
        )

    def record_purchase_return(
        self,
        urun: str,
        adet: float,
        fiyat: float,
        birim: str,
        neden: str,
    ) -> None:
        mevcut = self.get_product_record(urun, include_inactive=False)
        if not mevcut:
            raise ValueError("Urun stokta bulunamadi.")
        product = validate_return_input(
            urun,
            adet,
            fiyat,
            birim,
            neden,
            mevcut_adet=float(mevcut["adet"]),
        )
        if mevcut["birim"] != product.birim:
            raise ValidationError(
                f"Bu urun stokta '{mevcut['birim']}' birimiyle kayitli."
            )

        with self.database.transaction():
            yeni_adet = round(max(float(mevcut["adet"]) - adet, 0.0), 6)
            if abs(yeni_adet) <= EPSILON:
                yeni_adet = 0.0
            self._set_product(
                urun,
                yeni_adet,
                float(mevcut["maliyet"]),
                product.birim,
                int(mevcut["active"]),
                mevcut,
            )
            self._insert_transaction(
                urun,
                adet,
                fiyat,
                float(mevcut["maliyet"]),
                "alim_iade",
                product.birim,
                neden,
            )
        self.logger.info(
            "Alis iadesi kaydi olusturuldu | urun=%s | miktar=%s | fiyat=%s | birim=%s | neden=%s",
            urun,
            adet,
            fiyat,
            product.birim,
            neden,
        )

    def reduce_stock(self, urun: str, adet: float, neden: str) -> None:
        mevcut = self.get_product_record(urun, include_inactive=False)
        if not mevcut:
            raise ValueError("Urun stokta bulunamadi.")
        product = validate_stock_adjustment_input(
            urun,
            adet,
            mevcut["birim"],
            neden,
            mevcut_adet=float(mevcut["adet"]),
        )
        mevcut_adet = float(mevcut["adet"])

        with self.database.transaction():
            yeni_adet = round(max(mevcut_adet - adet, 0.0), 6)
            if abs(yeni_adet) <= EPSILON:
                yeni_adet = 0.0
            self._set_product(
                urun,
                yeni_adet,
                float(mevcut["maliyet"]),
                product.birim,
                int(mevcut["active"]),
                mevcut,
            )
            self._insert_transaction(
                urun,
                adet,
                float(mevcut["maliyet"]),
                float(mevcut["maliyet"]),
                "duzeltme",
                product.birim,
                neden,
            )
        self.logger.warning(
            "Stok duzeltme kaydi olusturuldu | urun=%s | miktar=%s | birim=%s | neden=%s",
            urun,
            adet,
            product.birim,
            neden,
        )

    def archive_product(self, urun: str, neden: str) -> None:
        temiz_urun = validate_archive_input(urun, neden)
        mevcut = self.get_product_record(urun, include_inactive=True)
        if not mevcut:
            raise ValueError("Urun bulunamadi.")
        if not int(mevcut["active"]):
            raise ValueError("Urun zaten arsivde.")
        if abs(float(mevcut["adet"])) > EPSILON:
            raise ValueError("Arsive kaldirmadan once stok miktari sifir olmali.")

        with self.database.transaction():
            self._set_product(
                temiz_urun,
                float(mevcut["adet"]),
                float(mevcut["maliyet"]),
                mevcut["birim"],
                0,
                mevcut,
            )
            self._insert_transaction(
                temiz_urun,
                0.0,
                0.0,
                float(mevcut["maliyet"]),
                "arsiv",
                mevcut["birim"],
                neden,
            )
        self.logger.warning(
            "Urun arsive kaldirildi | urun=%s | neden=%s",
            temiz_urun,
            neden,
        )

    def restore_product(self, urun: str, neden: str = "Arsivden geri alindi") -> None:
        temiz_urun = validate_product_name(urun)
        mevcut = self.get_product_record(urun, include_inactive=True)
        if not mevcut:
            raise ValueError("Urun bulunamadi.")
        if int(mevcut["active"]):
            raise ValueError("Urun zaten aktif listede.")

        with self.database.transaction():
            self._set_product(
                temiz_urun,
                float(mevcut["adet"]),
                float(mevcut["maliyet"]),
                mevcut["birim"],
                1,
                mevcut,
            )
            self._insert_transaction(
                temiz_urun,
                0.0,
                0.0,
                float(mevcut["maliyet"]),
                "arsiv",
                mevcut["birim"],
                neden,
            )
        self.logger.info("Arsivdeki urun geri alindi | urun=%s | neden=%s", temiz_urun, neden)

    def delete_product_permanently(self, urun: str) -> None:
        temiz_urun = validate_product_name(urun)
        mevcut = self.get_product_record(urun, include_inactive=True)
        if not mevcut:
            raise ValueError("Urun bulunamadi.")
        if int(mevcut["active"]):
            raise ValueError("Kalici silme once urunu arsive kaldirin.")
        if abs(float(mevcut["adet"])) > EPSILON:
            raise ValueError("Kalici silme icin stok miktari sifir olmali.")

        with self.database.transaction():
            self.transaction_repository.delete_by_product(temiz_urun)
            self.product_repository.delete_product(temiz_urun)
        self.logger.critical("Urun kalici olarak silindi | urun=%s", temiz_urun)


class ReportService:
    """Reporting rules and summary calculations over transaction data."""

    def __init__(self, transaction_repository: TransactionRepository):
        self.transaction_repository = transaction_repository
        self.logger = get_logger(__name__)

    def get_transaction_rows(
        self,
        baslangic: datetime,
        bitis: datetime,
        urun_filtre: str = "",
        descending: bool = True,
    ):
        return self.transaction_repository.get_transaction_rows(
            baslangic=baslangic,
            bitis=bitis,
            urun_filtre=urun_filtre,
            descending=descending,
        )

    def build_summary(self, satirlar) -> dict:
        toplam_alim = 0.0
        toplam_ciro = 0.0
        toplam_cogs = 0.0
        duzeltme_tutari = 0.0
        sayilar = defaultdict(int)
        urun_ozet = defaultdict(
            lambda: {"adet": 0.0, "ciro": 0.0, "cogs": 0.0, "birim": "adet"}
        )

        for row in satirlar:
            tip = row["tip"]
            adet = float(row["adet"])
            fiyat = float(row["fiyat"])
            maliyet = float(row["maliyet"])
            sayilar[tip] += 1

            if tip == "alim":
                toplam_alim += fiyat * adet
            elif tip == "alim_iade":
                toplam_alim -= fiyat * adet
            elif tip == "satis":
                toplam_ciro += fiyat * adet
                toplam_cogs += maliyet * adet
                veri = urun_ozet[row["urun"]]
                veri["adet"] += adet
                veri["ciro"] += fiyat * adet
                veri["cogs"] += maliyet * adet
                veri["birim"] = row["birim"]
            elif tip == "satis_iade":
                toplam_ciro -= fiyat * adet
                toplam_cogs -= maliyet * adet
                veri = urun_ozet[row["urun"]]
                veri["adet"] -= adet
                veri["ciro"] -= fiyat * adet
                veri["cogs"] -= maliyet * adet
                veri["birim"] = row["birim"]
            elif tip == "duzeltme":
                duzeltme_tutari += maliyet * adet

        urun_kar_listesi = self._build_product_profit_rows(urun_ozet)
        satis_olanlar = [row for row in urun_kar_listesi if row["adet"] > 0]
        en_cok_satanlar = sorted(
            satis_olanlar,
            key=lambda row: (row["adet"], row["ciro"], row["urun"]),
            reverse=True,
        )[:5]
        en_az_satanlar = sorted(
            satis_olanlar,
            key=lambda row: (row["adet"], row["ciro"], row["urun"]),
        )[:5]
        en_karli_urunler = sorted(
            urun_kar_listesi,
            key=lambda row: (row["net_kar"], row["ciro"], row["urun"]),
            reverse=True,
        )[:5]

        return {
            "toplam_alim": toplam_alim,
            "toplam_ciro": toplam_ciro,
            "toplam_cogs": toplam_cogs,
            "net_kar": toplam_ciro - toplam_cogs,
            "duzeltme_tutari": duzeltme_tutari,
            "sayilar": sayilar,
            "urun_ozet": urun_ozet,
            "urun_kar_listesi": urun_kar_listesi,
            "en_cok_satanlar": en_cok_satanlar,
            "en_az_satanlar": en_az_satanlar,
            "en_karli_urunler": en_karli_urunler,
            "stok_devir_tahmini": None,
        }

    @staticmethod
    def _build_product_profit_rows(urun_ozet) -> list[dict]:
        rows = []
        for urun, veri in urun_ozet.items():
            net_kar = veri["ciro"] - veri["cogs"]
            rows.append(
                {
                    "urun": urun,
                    "adet": veri["adet"],
                    "ciro": veri["ciro"],
                    "cogs": veri["cogs"],
                    "net_kar": net_kar,
                    "birim": veri["birim"],
                }
            )
        return sorted(rows, key=lambda row: (row["net_kar"], row["ciro"], row["urun"]), reverse=True)

    @staticmethod
    def transaction_type_label(tip: str) -> str:
        return {
            "alim": "Alim",
            "satis": "Satis",
            "alim_iade": "Alis Iadesi",
            "satis_iade": "Satis Iadesi",
            "duzeltme": "Stok Duzeltme",
            "arsiv": "Arsiv",
        }.get(tip, tip.title())


class BackupService:
    """Backup orchestration and retention rules."""

    def __init__(
        self,
        database: DatabaseManager,
        backup_dir: Path,
        report_repository: ReportRepository,
        max_backup_sayisi: int = 15,
    ):
        self.database = database
        self.backup_dir = backup_dir
        self.report_repository = report_repository
        self.max_backup_sayisi = max_backup_sayisi
        self.logger = get_logger(__name__)

    def _gun_anahtari(self) -> str:
        return date.today().isoformat()

    def _backup_dosya_yolu(self, neden: str) -> Path:
        zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
        guvenli_neden = neden.strip().lower().replace(" ", "_") or "manuel"
        return self.backup_dir / f"stok_yedek_{zaman}_{guvenli_neden}.db"

    def ensure_daily_backup(self, neden: str = "gunluk") -> Optional[Path]:
        gun = self._gun_anahtari()
        kayit = self.report_repository.get_backup_log(gun)
        if kayit:
            return None
        return self.create_backup(neden)

    def ensure_daily_backup_silent(self, neden: str = "gunluk") -> Optional[Path]:
        """Try to create the daily backup without interrupting the caller on failure."""
        try:
            return self.ensure_daily_backup(neden)
        except Exception:
            self.logger.exception("Sessiz gunluk yedek basarisiz oldu | neden=%s", neden)
            return None

    def create_backup(self, neden: str = "manuel") -> Path:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        hedef = self._backup_dosya_yolu(neden)
        yedek_conn = sqlite3.connect(hedef)
        try:
            with yedek_conn:
                self.database.conn.backup(yedek_conn)
        finally:
            yedek_conn.close()

        with self.database.conn:
            self.report_repository.upsert_backup_log(
                gun=self._gun_anahtari(),
                tarih=datetime.now().strftime(TARIH_FORMATI),
                dosya=str(hedef),
            )
        self._eski_yedekleri_temizle()
        self.logger.info("Veritabani yedegi olusturuldu | neden=%s | dosya=%s", neden, hedef)
        return hedef

    def create_backup_silent(self, neden: str = "otomatik") -> Optional[Path]:
        """Try to create a backup and log failures instead of raising them."""
        try:
            return self.create_backup(neden)
        except Exception:
            self.logger.exception("Sessiz yedek olusturma basarisiz oldu | neden=%s", neden)
            return None

    def _eski_yedekleri_temizle(self) -> None:
        dosyalar = sorted(self.backup_dir.glob("stok_yedek_*.db"))
        fazla = len(dosyalar) - self.max_backup_sayisi
        if fazla <= 0:
            return
        for dosya in dosyalar[:fazla]:
            try:
                dosya.unlink()
            except OSError:
                pass

    def list_backups(self) -> list[Path]:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        return sorted(self.backup_dir.glob("stok_yedek_*.db"), reverse=True)

    def get_last_backup_log(self):
        yedekler = self.list_backups()
        if not yedekler:
            return None
        son_dosya = str(yedekler[0])
        return self.database.fetchone(
            """
            SELECT gun, tarih, dosya
            FROM backup_log
            WHERE dosya = ?
            ORDER BY tarih DESC
            LIMIT 1
            """,
            (son_dosya,),
        )


class CsvExportService:
    """Monthly CSV export generation and export bookkeeping."""

    def __init__(
        self,
        database: DatabaseManager,
        report_repository: ReportRepository,
        transaction_repository: TransactionRepository,
        report_service: ReportService,
        raporlar_dir: Path,
    ):
        self.database = database
        self.report_repository = report_repository
        self.transaction_repository = transaction_repository
        self.report_service = report_service
        self.raporlar_dir = raporlar_dir
        self.logger = get_logger(__name__)

    def csv_dosya_yolu(self, yil: int, ay: int) -> Path:
        return self.raporlar_dir / f"rapor_{yil:04d}_{ay:02d}.csv"

    def csv_log_kaydi_yaz(self, yil_ay: str, tarih: Optional[str] = None) -> None:
        with self.database.conn:
            self.report_repository.upsert_csv_export_log(
                yil_ay=yil_ay,
                tarih=tarih or datetime.now().strftime(TARIH_FORMATI),
            )

    def csv_log_kaydi_var_mi(self, yil_ay: str) -> bool:
        return self.report_repository.csv_export_log_exists(yil_ay)

    def csv_dosyasi_gecerli_mi(self, yil: int, ay: int) -> bool:
        dosya = self.csv_dosya_yolu(yil, ay)
        return dosya.is_file() and dosya.stat().st_size > 0

    def ilk_islem_ayi(self) -> Optional[date]:
        satir = self.transaction_repository.get_min_transaction_date()
        if not satir or not satir["min_tarih"]:
            return None

        try:
            return datetime.strptime(satir["min_tarih"][:7], "%Y-%m").date().replace(day=1)
        except ValueError:
            return None

    def kapsamdaki_csv_aylari(self) -> list[str]:
        ilk_ay = self.ilk_islem_ayi()
        if ilk_ay is None:
            return []

        bu_ay = date.today().replace(day=1)
        aylar = []
        kontrol = ilk_ay
        while kontrol < bu_ay:
            aylar.append(kontrol.strftime("%Y-%m"))
            kontrol = sonraki_ay_ilk_gunu(kontrol)
        return aylar

    def bekleyen_csv_aylari(self) -> list[str]:
        bekleyen = []
        for yil_ay in self.kapsamdaki_csv_aylari():
            yil, ay = ay_anahtari_coz(yil_ay)
            log_var = self.csv_log_kaydi_var_mi(yil_ay)
            dosya_var = self.csv_dosyasi_gecerli_mi(yil, ay)

            if dosya_var and not log_var:
                self.csv_log_kaydi_yaz(yil_ay)
                continue

            if not (log_var and dosya_var):
                bekleyen.append(yil_ay)

        return bekleyen

    def csv_olustur(self, yil: int, ay: int) -> bool:
        yil_ay = ay_anahtari(yil, ay)
        dosya = self.csv_dosya_yolu(yil, ay)

        self.raporlar_dir.mkdir(parents=True, exist_ok=True)
        baslangic = ay_baslangici(yil, ay)
        bitis = sonraki_ay_baslangici(yil, ay)
        satirlar = self.report_service.get_transaction_rows(
            baslangic, bitis, urun_filtre="", descending=False
        )
        ozet = self.report_service.build_summary(satirlar)
        sirali_urunler = sorted(
            ozet["urun_ozet"].items(),
            key=lambda item: item[1]["ciro"] - item[1]["cogs"],
            reverse=True,
        )

        with dosya.open("w", newline="", encoding="utf-8-sig") as csv_dosyasi:
            yaz = csv.writer(csv_dosyasi, delimiter=";")
            yaz.writerow(["AYDIN ELEKTRIK STOK SISTEMI - AYLIK RAPOR"])
            yaz.writerow(["Donem", turkce_ay_yil(yil, ay)])
            yaz.writerow(["Olusturma Tarihi", datetime.now().strftime("%d.%m.%Y %H:%M")])
            yaz.writerow([])

            yaz.writerow(["AYLIK FINANSAL OZET"])
            yaz.writerow(["Toplam Alim Harcamasi", sayi_formatla(ozet["toplam_alim"])])
            yaz.writerow(["Toplam Satis Cirosu", sayi_formatla(ozet["toplam_ciro"])])
            yaz.writerow(["Satilan Malin Maliyeti", sayi_formatla(ozet["toplam_cogs"])])
            yaz.writerow(["Stok Duzeltme Etkisi", sayi_formatla(ozet["duzeltme_tutari"])])
            yaz.writerow(["Net Kar", sayi_formatla(ozet["net_kar"])])
            yaz.writerow([])

            yaz.writerow(["ONE CIKANLAR"])
            yaz.writerow(["En Cok Satanlar"])
            if ozet["en_cok_satanlar"]:
                for row in ozet["en_cok_satanlar"]:
                    yaz.writerow(
                        [
                            row["urun"],
                            miktar_sayi_formatla(row["adet"], row["birim"]),
                            birim_kisa_etiketi(row["birim"]),
                            sayi_formatla(row["ciro"]),
                        ]
                    )
            else:
                yaz.writerow(["Bu donemde satis hareketi bulunamadi."])
            yaz.writerow([])

            yaz.writerow(["En Az Satanlar"])
            if ozet["en_az_satanlar"]:
                for row in ozet["en_az_satanlar"]:
                    yaz.writerow(
                        [
                            row["urun"],
                            miktar_sayi_formatla(row["adet"], row["birim"]),
                            birim_kisa_etiketi(row["birim"]),
                            sayi_formatla(row["ciro"]),
                        ]
                    )
            else:
                yaz.writerow(["Bu donemde satis hareketi bulunamadi."])
            yaz.writerow([])

            yaz.writerow(["En Karli Urunler"])
            if ozet["en_karli_urunler"]:
                for row in ozet["en_karli_urunler"]:
                    yaz.writerow(
                        [
                            row["urun"],
                            miktar_sayi_formatla(row["adet"], row["birim"]),
                            birim_kisa_etiketi(row["birim"]),
                            sayi_formatla(row["net_kar"]),
                        ]
                    )
            else:
                yaz.writerow(["Bu donemde urun bazli kar verisi bulunamadi."])
            yaz.writerow([])

            yaz.writerow(["URUN BAZLI KAR OZETI"])
            yaz.writerow(
                ["Urun", "Satis Miktari", "Birim", "Satis Cirosu", "Maliyet", "Net Kar"]
            )
            if sirali_urunler:
                for urun, veri in sirali_urunler:
                    net_kar = veri["ciro"] - veri["cogs"]
                    yaz.writerow(
                        [
                            urun,
                            miktar_sayi_formatla(veri["adet"], veri["birim"]),
                            birim_kisa_etiketi(veri["birim"]),
                            sayi_formatla(veri["ciro"]),
                            sayi_formatla(veri["cogs"]),
                            sayi_formatla(net_kar),
                        ]
                    )
            else:
                yaz.writerow(["Bu donemde satis kaydi bulunamadi."])
            yaz.writerow([])

            yaz.writerow(["ISLEM KAYITLARI"])
            yaz.writerow(
                [
                    "Tarih",
                    "Urun",
                    "Islem Tipi",
                    "Miktar",
                    "Birim",
                    "Birim Fiyat",
                    "Birim Maliyet",
                    "Tutar",
                    "Neden",
                ]
            )
            if satirlar:
                for row in satirlar:
                    adet = float(row["adet"])
                    fiyat = float(row["fiyat"])
                    maliyet = float(row["maliyet"])
                    tip = row["tip"]
                    tutar = fiyat * adet
                    if tip == "duzeltme":
                        tutar *= -1
                    yaz.writerow(
                        [
                            row["tarih"],
                            row["urun"],
                            self.report_service.transaction_type_label(tip),
                            miktar_sayi_formatla(adet, row["birim"]),
                            birim_kisa_etiketi(row["birim"]),
                            sayi_formatla(fiyat),
                            sayi_formatla(maliyet),
                            sayi_formatla(tutar),
                            row["neden"],
                        ]
                    )
            else:
                yaz.writerow(["Bu donemde kayitli islem bulunamadi."])

        self.csv_log_kaydi_yaz(yil_ay)
        self.logger.info("Aylik CSV olusturuldu | donem=%s | dosya=%s", yil_ay, dosya)
        return True
