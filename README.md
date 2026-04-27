# Aydin Elektrik Stok Sistemi

Kucuk isletmeler icin gelistirilmis, Python + Tkinter + SQLite tabanli yerel bir stok takip ve temel karlilik uygulamasi.

Bu proje bir ERP degildir. Amaci:
- urun alis ve satis kayitlarini tutmak
- stok miktarini takip etmek
- ortalama maliyet hesabini korumak
- temel raporlar ve CSV ciktilari uretmek
- veriyi yerel ve guvenli sekilde saklamak

## Temel Ozellikler

- Urun alis kaydi
- Urun satis kaydi
- Satis iadesi
- Alis iadesi
- Manuel stok duzeltme
- Urun arsivleme ve arsivden geri alma
- Kalici silme icin korumali akis
- Gunluk / aylik / secili tarih bazli raporlar
- Aylik CSV disa aktarma
- Otomatik ve manuel veritabani yedegi
- Kritik stok ve stok bitti gorunumu
- Urun metadata alanlari:
  - alt limit
  - kategori
  - tedarikci
  - barkod

## Teknik Yapi

Proje hafif kalacak sekilde tasarlanmistir:
- Arayuz: `tkinter`, `ttk`
- Veritabani: `sqlite3`
- Rapor/CSV: Python standart kutuphaneleri
- Loglama: `logging`

Harici agir kutuphane kullanilmaz.

## Dosya Yapisi

- `app.py`
  Ana uygulama giris noktasi ve ana pencere orkestrasyonu
- `stok_data.py`
  SQLite baglantisi, schema hazirligi, transaction yardimcilari
- `stok_repositories.py`
  SQL veri erisim katmani
- `stok_services.py`
  Is mantigi, raporlama, CSV, yedekleme, stok islemleri
- `stok_validators.py`
  Girdi dogrulama kurallari
- `stok_utils.py`
  Formatlama ve yardimci fonksiyonlar
- `stok_logging.py`
  Log konfigrasyonu
- `stok_ui_stock.py`
  Ana stok ekrani akislari
- `stok_ui_maintenance.py`
  Bakim, arsiv, iade, urun detayi pencereleri
- `stok_ui_reports.py`
  Rapor penceresi
- `tests/`
  Otomatik testler

## Is Kurallari

- Alista agirlikli ortalama maliyet kullanilir
- Satista mevcut ortalama maliyet transaction kaydina yazilir
- Iadeler raporlara ters etkiyle yansir
- Kritik islemler transaction guvenligi ile calisir
- Veri kaybini azaltmak icin yedekleme ve loglama vardir

## Calistirma

Python kurulu bir ortamda:

```powershell
python app.py
```

## Test

Tum testleri calistirmak icin:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Sadece derleme kontrolu icin:

```powershell
@'
import py_compile
for path in [
    'app.py',
    'stok_data.py',
    'stok_services.py',
    'stok_repositories.py',
    'stok_validators.py',
    'stok_utils.py',
    'stok_logging.py',
    'stok_ui_stock.py',
    'stok_ui_maintenance.py',
    'stok_ui_reports.py',
]:
    py_compile.compile(path, doraise=True)
print("compile-ok")
'@ | python -
```

## Hedef Kullanim

- Tek bilgisayar
- Yerel kullanim
- Kucuk isletme
- Dusuk / eski Windows sistemlerde de calisabilecek hafif masaustu uygulamasi

## Repo Notu

Bu repo artik projenin ana gelisim kaynagi olarak kullanilmaktadir.
