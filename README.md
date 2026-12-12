<div align="center">

# Aydın Elektrik Stok Sistemi

**Küçük işletmeler için hafif, yerel stok takibi ve temel kârlılık analizi**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Tkinter](https://img.shields.io/badge/UI-Tkinter-0F766E?style=flat-square)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Masaüstü](https://img.shields.io/badge/Platform-Masa%C3%BCst%C3%BC-334155?style=flat-square)

[Özellikler](#özellikler) · [Çalıştırma](#çalıştırma) · [İş kuralları](#iş-kuralları) · [Teknik yapı](#teknik-yapı)

</div>

---

Tek bilgisayarda çalışan küçük işletmelerin ürün hareketlerini, stok miktarlarını ve maliyetlerini takip etmek için geliştirildi. Veriler yerel SQLite veritabanında tutulur; raporlar CSV olarak dışa aktarılabilir.

## Özellikler

| Alan | İşlevler |
| :--- | :--- |
| **Stok hareketleri** | Alış, satış, alış iadesi, satış iadesi ve manuel stok düzeltme |
| **Ürün yönetimi** | Kategori, tedarikçi, barkod ve alt limit bilgileri; arşivleme ve geri alma |
| **Stok durumu** | Kritik stok ve stok bitti göstergeleri |
| **Raporlama** | Günlük, aylık ve seçili tarih aralığı raporları; aylık CSV çıktısı |
| **Bakım** | Otomatik ve manuel veritabanı yedeği, loglama, korumalı kalıcı silme akışı |

## Çalıştırma

Python ve Tkinter bulunan bir ortamda:

```powershell
git clone https://github.com/omerctrk/stok-appV1.git
cd stok-appV1
python app.py
```

Uygulamanın temel bileşenleri Python standart kütüphanesini kullanır. Tkinter'ın kullanılabilirliğini kontrol etmek için `python -m tkinter` komutunu çalıştırabilirsiniz.

## İş kuralları

- **Alışta:** ürünün ağırlıklı ortalama maliyeti hesaplanır.
- **Satışta:** o andaki ortalama maliyet işlem kaydına yazılır.
- **İadelerde:** ilgili hareket raporlara ters etkiyle yansıtılır.
- **Kritik işlemlerde:** veritabanı transaction mekanizması kullanılır.
- **Veri bakımında:** yedekleme ve loglama ile işlemlerin takibi desteklenir.

## Teknik yapı

| Katman | Dosyalar | Sorumluluk |
| :--- | :--- | :--- |
| Uygulama | `app.py` | Giriş noktası ve ana pencere |
| Veri | `stok_data.py`, `stok_repositories.py` | SQLite bağlantısı, şema, transaction yardımcıları ve SQL işlemleri |
| İş mantığı | `stok_services.py` | Stok hareketleri, raporlar, CSV ve yedekleme |
| Doğrulama | `stok_validators.py` | Girdi kontrolü |
| Yardımcılar | `stok_utils.py`, `stok_logging.py` | Biçimlendirme ve loglama |
| Arayüz | `stok_ui_stock.py`, `stok_ui_maintenance.py`, `stok_ui_reports.py` | Stok, bakım, arşiv, iade ve rapor ekranları |
| Testler | `tests/` | Otomatik testler |

**Arayüz:** Tkinter / ttk · **Veritabanı:** sqlite3 · **Raporlar:** CSV · **Loglar:** logging

## Testler

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

<details>
<summary>Yalnızca Python derleme kontrolü</summary>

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

</details>

## Kullanım kapsamı

Tek bilgisayar ve yerel kullanım için tasarlanmıştır. Düşük kaynak tüketen bir masaüstü uygulaması olmayı hedefler; kapsamı stok takibi ve temel kârlılık raporlamasıdır. Tam kapsamlı bir ERP değildir.

Bu depo projenin ana geliştirme kaynağıdır.
