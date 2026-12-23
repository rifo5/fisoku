"""Ayıklama kuralları: farklı kasa düzenleri ve OCR bozuklukları, fotoğraf olmadan."""
from datetime import date, timedelta

import pytest

from app.ayiklayici import ayikla, paralar, sayi_coz
from app.metin import duzelt, sade


def urunler(fis):
    return [(u.ad, u.adet, u.tutar) for u in fis.urunler]


@pytest.mark.parametrize("metin,deger", [
    ("38,50", 38.5), ("38.50", 38.5), ("1.269,00", 1269), ("1,269.00", 1269), ("1269,00", 1269),
    ("12.345.678,90", 12345678.9), ("1 269,00", 1269), ("0,05", 0.05)])
def test_sayi_coz(metin, deger):
    assert sayi_coz(metin) == pytest.approx(deger)


@pytest.mark.parametrize("satir,beklenen", [
    ("SÜT %1 *77,00", [77]), ("İNDİRİM -10,00", [-10]), ("İNDİRİM 10,00-", [-10]), ("İNDİRİM *-10,00", [-10]),
    ("TARİH: 19.12.2026", []), ("TEL 0312 000 00 00", []), ("0,845 KG", []), ("KAHVE 65,00 TL", [65]), ("₺", [])])
def test_paralar(satir, beklenen):
    assert [p[0] for p in paralar(satir)] == beklenen


@pytest.mark.parametrize("ocr,dogru", [
    ("TAM BUČDAY EKMEK", "TAM BUĞDAY EKMEK"), ("KURSUNSUZ BENZIN 95", "KURŞUNSUZ BENZİN 95"),
    ("YUMURTA 15'LÍ", "YUMURTA 15'Lİ"), ("LTD. $Tİ.", "LTD. ŞTİ."), ("Çilekli süt", "ÇİLEKLİ SÜT"), ("XYZ IŞIK", "XYZ IŞIK")])
def test_turkce_harf_duzeltme(ocr, dogru):
    assert duzelt(ocr) == dogru


def test_sade():
    assert sade("Çiğ köfte ığüşöç İI") == "CIG KOFTE IGUSOC II"


def test_adet_satiri_ustte():
    f = ayikla(["ABC MARKET", "TARİH: 05.11.2026 SAAT: 09:07", "2 AD X 38,50", "SÜT 1L %1 *77,00", "EKMEK %1 *22,50", "TOPLAM *99,50"])
    assert urunler(f) == [("SÜT 1L", 2, 77.0), ("EKMEK", 1, 22.5)]
    assert (f.magaza, f.tarih, f.saat, f.toplam, f.kategori, f.uyarilar) == ("ABC MARKET", "2026-11-05", "09:07", 99.5, "market", [])


def test_adet_satiri_altta():
    f = ayikla(["ABC MARKET", "05/11/2026 09:07", "SÜT 1L *77,00", "2 x 38,50", "EKMEK *22,50", "SU 5L *60,00", "3 x 20,00", "TOPLAM 159,50"])
    assert urunler(f) == [("SÜT 1L", 2, 77.0), ("EKMEK", 1, 22.5), ("SU 5L", 3, 60.0)]


def test_adet_ayni_satirda():
    f = ayikla(["KAFE", "05.11.2026", "ÇAY 3 X 20,00 60,00", "KAHVE 2 AD X 55,00", "TOPLAM 170,00"])
    assert urunler(f) == [("ÇAY", 3, 60.0), ("KAHVE", 2, 110.0)]
    assert not f.uyarilar


def test_addaki_sayilar_adet_sanilmaz():
    f = ayikla(["ABC MARKET", "05.11.2026", "CAM SUYU 3L %20 *79,90", "PİRİNÇ 5KG *250,00", "YUMURTA 15 *94,75", "KOLA 2,5L *45,00", "TOPLAM 469,65"])
    assert urunler(f) == [("CAM SUYU 3L", 1, 79.9), ("PİRİNÇ 5KG", 1, 250.0), ("YUMURTA 15", 1, 94.75), ("KOLA 2,5L", 1, 45.0)]


def test_indirim_ve_iptal_eksi_yazilir():
    f = ayikla(["ABC MARKET", "05.11.2026", "ŞAMPUAN *120,00", "İNDİRİM *20,00", "SABUN *30,00", "SATIR İPTAL SABUN *30,00", "TOPLAM *100,00"])
    assert [u.tutar for u in f.urunler] == [120, -20, 30, -30]
    assert not f.uyarilar


def test_ara_toplamdan_sonraki_indirim():
    f = ayikla(["ABC MARKET", "05.11.2026", "ŞAMPUAN *120,00", "ARA TOPLAM *120,00", "KAMPANYA İNDİRİMİ -15,00", "TOPLAM KDV *9,00", "TOPLAM *105,00"])
    assert f.toplam == 105 and [u.tutar for u in f.urunler] == [120, -15] and not f.uyarilar


def test_toplam_kdv_ve_para_ustu_toplam_sanilmaz():
    f = ayikla(["LOKANTA", "05.11.2026", "ÇORBA 85,00", "KDV TOPLAMI 7,73", "TOPLAM 85,00", "NAKİT 200,00", "PARA ÜSTÜ 115,00"])
    assert f.toplam == 85 and len(f.urunler) == 1


@pytest.mark.parametrize("satirlar", [
    ["GENEL TOPLAM 85,00"], ["T0PLAM *85,00"], ["TOPLAN 85,00"], ["ÖDENECEK TUTAR 85,00 TL"], ["TOPLAM", "*85,00"], ["KREDİ KARTI *85,00"]])
def test_toplam_yazim_cesitleri(satirlar):
    assert ayikla(["LOKANTA", "05.11.2026", "ÇORBA 85,00", *satirlar]).toplam == 85


def test_iki_satira_bolunen_urun():
    f = ayikla(["ABC MARKET", "05.11.2026", "GÜNLÜK PASTÖRİZE SÜT", "%1 *38,50", "TOPLAM 38,50"])
    assert urunler(f) == [("GÜNLÜK PASTÖRİZE SÜT", 1, 38.5)]


def test_barkod_addan_atilir():
    f = ayikla(["ABC MARKET", "05.11.2026", "8690000000012 BİSKÜVİ %10 *18,00", "TOPLAM 18,00"])
    assert urunler(f) == [("BİSKÜVİ", 1, 18.0)]


def test_yanlis_okunan_kdv_orani_addan_atilir():
    f = ayikla(["ABC MARKET", "05.11.2026", "SÜT 1L 81 *38,50", "GOFRET 810 *18,00", "SABUN 820 *30,00", "TOPLAM 86,50"])
    assert [u.ad for u in f.urunler] == ["SÜT 1L", "GOFRET", "SABUN"]
    f = ayikla(["ABC MARKET", "05.11.2026", "KREM NO 81 *38,50", "GOFRET %10 *18,00", "SABUN %20 *30,00", "TOPLAM 86,50"])
    assert f.urunler[0].ad == "KREM NO 81"


def test_eksik_urun_uyarisi():
    f = ayikla(["ABC MARKET", "05.11.2026", "SÜT 38,50", "TOPLAM 100,00"])
    assert f.toplam == 100 and "38,50 TL" in f.uyarilar[0] and "100,00 TL" in f.uyarilar[0]


def test_toplam_yoksa_urunlerden_hesaplanir():
    f = ayikla(["ABC MARKET", "05.11.2026", "SÜT 38,50", "EKMEK 22,50"])
    assert f.toplam == 61 and "TOPLAM satırı okunamadı" in f.uyarilar[0]


def test_gecersiz_ve_gelecek_tarih_alinmaz():
    gelecek = (date.today() + timedelta(days=40)).strftime("%d.%m.%Y")
    assert ayikla(["ABC", "31.02.2026", "SÜT 1,00"]).tarih is None
    assert ayikla(["ABC", gelecek, "SÜT 1,00"]).tarih is None
    assert ayikla(["ABC", "05.11.26", "SÜT 1,00"]).tarih == "2026-11-05"


def test_bos_ve_anlamsiz_girdi():
    assert ayikla([]).toplam is None
    f = ayikla(["merhaba", "bu bir fiş değil"])
    assert f.toplam is None and f.urunler == [] and f.uyarilar


@pytest.mark.parametrize("ilk,urun,beklenen", [
    ("ŞOK", "SÜT 10,00", "market"), ("BURÇAK ECZANESİ", "KREM 10,00", "saglik"), ("ÖRNEK PETROL", "MOTORİN 10,00", "ulasim"),
    ("ALİ USTA", "ADANA DÜRÜM 10,00", "yemek"), ("KALEM KIRTASİYE", "DEFTER 10,00", "egitim"), ("ALİ TİCARET", "ŞEY 10,00", "diger")])
def test_kategori_tahmini(ilk, urun, beklenen):
    assert ayikla([ilk, "GÜL MAH. IHLAMUR SOK. NO:4", "05.11.2026", urun, "TOPLAM 10,00"]).kategori == beklenen
