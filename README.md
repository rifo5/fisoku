# FişOku

**Fişin fotoğrafını çek, harcaman kendiliğinden kaydedilsin.** FişOku market, lokanta ve akaryakıt fişlerindeki mağazayı, tarihi, ürünleri, adetleri, fiyatları ve toplamı okur, haftalık ve aylık harcama grafiklerine çevirir.

Her şey kendi bilgisayarında çalışır. Üyelik yok, API anahtarı yok, fişlerin internete gönderilmez.

![Nasıl çalışıyor](docs/nasil-calisiyor.gif)

## Başlat

Önce projeyi indir: bu sayfada **Code > Download ZIP** de ve klasörü çıkar, ya da `git clone` kullan.

**Windows:** [Python](https://www.python.org/downloads/) 3.11 ya da üstü kurulu olsun (3.11'de denendi), sonra `baslat.bat` dosyasına çift tıkla. İlk açılışta gerekli paketleri kendisi kurar.

**macOS / Linux** (henüz denenmedi, Windows'ta geliştirildi):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python calistir.py
```

Tarayıcıda `http://127.0.0.1:8000` açılır. Yanında fiş yoksa sayfadaki **Market / Yemek / Ulaşım** örneklerine tıkla. Grafikleri dolu görmek için `baslat.bat --demo` çalıştır. Demo ayrı bir veritabanı kullanır, kendi kayıtlarına dokunmaz.

### Telefondan kullan

1. `telefondan-kullan.bat` dosyasını aç.
2. Ekranda yazan adresi (örneğin `http://192.168.1.20:8000`) aynı Wi-Fi'daki telefonunda aç.

**Sayfa beyaz kalıyor ya da açılmıyorsa** Windows bağlantıyı engelliyordur. `telefon-izni.bat` dosyasına çift tıkla: neyi değiştireceğini anlatır, sorar ve yalnızca kendi ağındaki cihazlara izin verir. Geri almak için `telefon-izni.bat -Geri` çalıştır.

Yine açılmazsa iPhone'da **Ayarlar > Gizlilik ve Güvenlik > Yerel Ağ** bölümünden tarayıcına izin ver.

> Bu modda şifre yoktur: aynı ağdaki herkes harcamalarını görebilir. Kafe, okul ya da yurt ağında kullanma.

## Neler yapıyor

- Fotoğrafı sürükle, yapıştır ya da seç. Birden çok fişi arka arkaya okur (JPG, PNG, WebP, iPhone HEIC).
- Eğik, yan ya da ters çekilmiş fişi kendisi düzeltir.
- `2 AD X 38,50` ve `0,845 KG X 49,90` gibi satırları doğru ürüne bağlar, indirimi ve iptali düşer.
- Kaydetmeden önce fotoğrafı ve okunanları yan yana gösterir. Ürünlerin toplamı fişle tutmuyorsa uyarır.
- Kategoriyi tahmin eder. Düzeltirsen o mağaza için hatırlar.
- Aynı fişi ikinci kez eklersen haber verir.
- Haftalık ve aylık grafik, kategori filtresi, aylık bütçe, ürün adıyla arama ve Excel'de açılan CSV çıktısı.

## Örnek fişler

| Market | Lokanta | Akaryakıt |
|---|---|---|
| ![Market fişi](ornekler/fis-1-market.jpg) | ![Lokanta fişi](ornekler/fis-2-lokanta.jpg) | ![Akaryakıt fişi](ornekler/fis-3-akaryakit.jpg) |

Bu fişler `araclar/ornek_fis_uret.py` ile üretildi. İşletmeler ve tutarlar uydurmadır.

## Nasıl çalışıyor

1. **`app/ocr.py`** fotoğrafı [RapidOCR](https://github.com/RapidAI/RapidOCR) (PP-OCRv6) ile okur ve eğik satırları birleştirir.
2. **`app/ayiklayici.py`** satırlardan mağaza, tarih, ürün, adet ve toplamı çıkarır.
3. **`app/metin.py`** Türkçe harf hatalarını düzeltir (`BUČDAY` → `BUĞDAY`), **`app/kategoriler.py`** kategoriyi tahmin eder.
4. Sen onaylayınca **`app/veritabani.py`** kaydı SQLite'a yazar. Her şey `veri/` klasöründedir, yedek almak için onu kopyala.

Sunucu FastAPI, arayüz kütüphanesiz HTML/CSS/JavaScript. Tesseract yerine RapidOCR seçildi, çünkü `pip` ile kurulur ve ayrıca program yüklemek gerekmez.

## Sınırları

- Doğruluk şimdiye kadar yalnızca üretilmiş fişlerle ölçüldü. Buruşuk, solmuş ya da çok uzun gerçek fişlerde hata çıkabilir, bu yüzden kontrol ekranı var.
- Kategori fişin tamamına verilir, ürün ürün ayrılmaz.
- Okuma işlemciye göre genelde 2-6 saniye sürer. Yan ya da ters fişte daha uzundur.

Yanlış okunan bir fiş bulursan kontrol ekranındaki "Fişten okunan ham metin" bölümünü kopyalayıp `tests/test_ayiklayici.py` içine yeni bir test olarak ekle, sonra kuralı düzelt.

## Geliştirme

```bash
pip install -r requirements-dev.txt
pytest                                  # hepsi
pytest --ignore=tests/test_ocr.py       # hızlı olanlar, birkaç saniye
```

## Sırada ne var

- Barkod okuma
- Banka ekstresi içe aktarma
- Aile bütçesi (birden çok kişi)
