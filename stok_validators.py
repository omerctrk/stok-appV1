from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


VALID_UNITS = {"adet", "metre"}
MAX_MIKTAR = 1_000_000
MAX_FIYAT = 1_000_000_000


class ValidationError(ValueError):
    """Raised when user-provided business input is invalid."""


@dataclass(frozen=True)
class ProductInput:
    urun: str
    birim: str


def _validate_required_text(value: str, field_name: str) -> str:
    temiz = value.strip()
    if not temiz:
        raise ValidationError(f"{field_name} bos birakilamaz.")
    return temiz


def _validate_unit(birim: str) -> str:
    temiz = _validate_required_text(birim, "Birim")
    if temiz not in VALID_UNITS:
        raise ValidationError("Birim yalnizca 'adet' veya 'metre' olabilir.")
    return temiz


def _validate_positive_number(value: float, field_name: str, max_value: float) -> float:
    if value <= 0:
        raise ValidationError(f"{field_name} sifirdan buyuk olmali.")
    if value > max_value:
        raise ValidationError(f"{field_name} cok buyuk gorunuyor. Lutfen degeri kontrol edin.")
    return value


def validate_product_input(urun: str, birim: str) -> ProductInput:
    temiz_urun = _validate_required_text(urun, "Urun adi")
    temiz_birim = _validate_unit(birim)
    return ProductInput(urun=temiz_urun, birim=temiz_birim)


def validate_product_name(urun: str) -> str:
    return _validate_required_text(urun, "Urun adi")


def validate_purchase_input(urun: str, adet: float, fiyat: float, birim: str) -> ProductInput:
    product = validate_product_input(urun, birim)
    _validate_positive_number(adet, "Miktar", MAX_MIKTAR)
    _validate_positive_number(fiyat, "Fiyat", MAX_FIYAT)
    return product


def validate_sale_input(
    urun: str,
    adet: float,
    fiyat: float,
    birim: str,
    mevcut_adet: Optional[float] = None,
) -> ProductInput:
    product = validate_product_input(urun, birim)
    _validate_positive_number(adet, "Miktar", MAX_MIKTAR)
    _validate_positive_number(fiyat, "Fiyat", MAX_FIYAT)
    if mevcut_adet is not None and adet > mevcut_adet:
        raise ValidationError("Istenen miktar mevcut stogu asiyor.")
    return product


def validate_stock_adjustment_input(
    urun: str,
    adet: float,
    birim: str,
    neden: str,
    mevcut_adet: Optional[float] = None,
) -> ProductInput:
    product = validate_product_input(urun, birim)
    _validate_positive_number(adet, "Miktar", MAX_MIKTAR)
    _validate_required_text(neden, "Stok dusme nedeni")
    if mevcut_adet is not None and adet > mevcut_adet:
        raise ValidationError("Dusulecek miktar mevcut stogu asiyor.")
    return product


def validate_archive_input(urun: str, neden: str) -> str:
    _validate_required_text(neden, "Arsive alma nedeni")
    return validate_product_name(urun)


def validate_return_input(
    urun: str,
    adet: float,
    fiyat: float,
    birim: str,
    neden: str,
    mevcut_adet: Optional[float] = None,
) -> ProductInput:
    product = validate_product_input(urun, birim)
    _validate_positive_number(adet, "Miktar", MAX_MIKTAR)
    _validate_positive_number(fiyat, "Fiyat", MAX_FIYAT)
    _validate_required_text(neden, "Iade nedeni")
    if mevcut_adet is not None and adet > mevcut_adet:
        raise ValidationError("Iade miktari mevcut stogu asiyor.")
    return product
