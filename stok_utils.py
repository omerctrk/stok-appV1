from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

EPSILON = 1e-9
TARIH_FORMATI = "%Y-%m-%d %H:%M:%S"
CSV_KONTROL_ARALIGI_MS = 3_600_000
TURKCE_AYLAR = (
    "",
    "Ocak",
    "Şubat",
    "Mart",
    "Nisan",
    "Mayıs",
    "Haziran",
    "Temmuz",
    "Ağustos",
    "Eylül",
    "Ekim",
    "Kasım",
    "Aralık",
)


def uygulama_dizini() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def normalize_product_name(metin: str) -> str:
    return " ".join(metin.strip().upper().split())


def tam_sayi_gibi(deger: float) -> bool:
    return abs(deger - round(deger)) <= EPSILON


def sayi_formatla(deger: float, basamak: int = 2) -> str:
    metin = f"{deger:,.{basamak}f}"
    return metin.replace(",", "_").replace(".", ",").replace("_", ".")


def para(deger: float) -> str:
    return f"{sayi_formatla(deger)} ₺"


def guvli_float(metin: str) -> float:
    temiz = metin.strip().replace(" ", "")
    if not temiz:
        raise ValueError("Boş değer")

    if "," in temiz and "." in temiz:
        if temiz.rfind(",") > temiz.rfind("."):
            temiz = temiz.replace(".", "").replace(",", ".")
        else:
            temiz = temiz.replace(",", "")
    else:
        temiz = temiz.replace(",", ".")

    return float(temiz)


def birim_kisa_etiketi(birim: str) -> str:
    return "mt" if birim == "metre" else "adet"


def miktar_sayi_formatla(miktar: float, birim: str) -> str:
    if birim == "metre":
        if tam_sayi_gibi(miktar):
            return sayi_formatla(round(miktar), 0)
        return sayi_formatla(miktar)
    return sayi_formatla(round(miktar), 0)


def miktar_formatla(miktar: float, birim: str) -> str:
    return f"{miktar_sayi_formatla(miktar, birim)} {birim_kisa_etiketi(birim)}"


def ay_baslangici(yil: int, ay: int) -> datetime:
    return datetime(yil, ay, 1)


def sonraki_ay_baslangici(yil: int, ay: int) -> datetime:
    if ay == 12:
        return datetime(yil + 1, 1, 1)
    return datetime(yil, ay + 1, 1)


def ay_anahtari(yil: int, ay: int) -> str:
    return f"{yil:04d}-{ay:02d}"


def ay_anahtari_coz(yil_ay: str) -> tuple[int, int]:
    yil_str, ay_str = yil_ay.split("-", 1)
    return int(yil_str), int(ay_str)


def sonraki_ay_ilk_gunu(gun: date) -> date:
    if gun.month == 12:
        return date(gun.year + 1, 1, 1)
    return date(gun.year, gun.month + 1, 1)


def turkce_ay_yil(yil: int, ay: int) -> str:
    return f"{TURKCE_AYLAR[ay]} {yil}"
