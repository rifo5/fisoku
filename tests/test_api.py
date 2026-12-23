import csv
import io
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import main, ocr
from app.main import FOTOLAR, app, vt

KAYIT = {"magaza": "ABC MARKET", "tarih": "2026-11-05", "saat": "09:07", "toplam": 99.5, "kategori": "market",
         "urunler": [{"ad": "SÜT 1L", "adet": 2, "tutar": 77}, {"ad": "EKMEK", "adet": 1, "tutar": 22.5}]}


@pytest.fixture
def c(monkeypatch):
    monkeypatch.setattr(ocr, "motor", lambda: None)            # bu dosyada gerçek OCR çalışmaz
    with vt._baglan() as b:
        b.executescript("DELETE FROM harcamalar; DELETE FROM ayarlar;")
    return TestClient(app)


def ekle(c, **degisen):
    r = c.post("/api/harcamalar", json={**KAYIT, **degisen})
    assert r.status_code == 201, r.text
    return r.json()


def test_ekle_getir_degistir_sil(c):
    k = ekle(c)
    assert c.get(f"/api/harcamalar/{k['id']}").json()["urunler"] == KAYIT["urunler"]
    r = c.put(f"/api/harcamalar/{k['id']}", json={**KAYIT, "toplam": 50, "urunler": []}).json()
    assert r["id"] == k["id"] and r["toplam"] == 50 and r["urunler"] == []
    assert c.delete(f"/api/harcamalar/{k['id']}").status_code == 204
    for r in (c.get(f"/api/harcamalar/{k['id']}"), c.delete(f"/api/harcamalar/{k['id']}"), c.put(f"/api/harcamalar/{k['id']}", json=KAYIT)):
        assert r.status_code == 404


@pytest.mark.parametrize("bozuk", [
    {"magaza": "  "}, {"toplam": 0}, {"toplam": -5}, {"tarih": "2026-13-01"}, {"kategori": "yok"}, {"saat": "25:00"},
    {"foto": "../../fisoku.db"}, {"urunler": [{"ad": "", "adet": 1, "tutar": 1}]}, {"urunler": [{"ad": "A", "adet": 0, "tutar": 1}]}])
def test_gecersiz_kayit_reddedilir(c, bozuk):
    r = c.post("/api/harcamalar", json={**KAYIT, **bozuk})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert c.get("/api/harcamalar").json() == []


def test_filtre_ve_turkce_arama(c):
    ekle(c)
    ekle(c, magaza="ÇINAR LOKANTASI", kategori="yemek", tarih="2026-12-01", urunler=[{"ad": "KÜNEFE", "adet": 1, "tutar": 99.5}])
    bul = lambda **p: [h["magaza"] for h in c.get("/api/harcamalar", params=p).json()]
    assert bul() == ["ÇINAR LOKANTASI", "ABC MARKET"]
    assert bul(kategori="yemek") == bul(ara="cinar") == bul(ara="künefe") == bul(baslangic="2026-12-01") == ["ÇINAR LOKANTASI"]
    assert bul(ara="süt") == bul(ara="sut") == bul(bitis="2026-11-30") == ["ABC MARKET"]
    assert bul(ara="%") == []


def test_ozet_hafta_ay_ve_bos_dilimler(c):
    ekle(c, tarih="2026-11-02", toplam=10.10)     # pazartesi
    ekle(c, tarih="2026-11-08", toplam=20.20)     # aynı haftanın pazarı
    ekle(c, tarih="2026-11-16", toplam=30.30, kategori="yemek")
    o = c.get("/api/ozet", params={"baslangic": "2026-11-01", "bitis": "2026-12-15"}).json()
    assert o["toplam"] == 60.6 and o["adet"] == 3
    assert [(h["baslangic"], h["tutar"]) for h in o["haftalar"]][:4] == [
        ("2026-11-01", 0), ("2026-11-02", 30.3), ("2026-11-09", 0), ("2026-11-16", 30.3)]
    assert [(a["baslangic"], a["bitis"], a["tutar"]) for a in o["aylar"]] == [("2026-11-01", "2026-11-30", 60.6), ("2026-12-01", "2026-12-15", 0)]
    assert [k["kod"] for k in o["kategoriler"]] in (["market", "yemek"], ["yemek", "market"])
    assert c.get("/api/ozet", params={"kategori": "yemek"}).json()["toplam"] == 30.3


def test_bos_ozet(c):
    assert c.get("/api/ozet").json() == {"toplam": 0, "adet": 0, "kategoriler": [], "haftalar": [], "aylar": []}


def test_kurus_birikmesi(c):
    for _ in range(30):
        ekle(c, toplam=0.1, urunler=[])
    assert c.get("/api/ozet").json()["toplam"] == 3.0


def test_butce_yalnizca_bu_ayi_sayar(c):
    bugun = date.today()
    ekle(c, tarih=bugun.isoformat(), toplam=40)
    ekle(c, tarih=(bugun.replace(day=1) - timedelta(days=1)).isoformat(), toplam=500)
    assert c.put("/api/butce", json={"aylik": 1000}).json() == {"aylik": 1000, "harcanan": 40, "adet": 1}
    assert c.put("/api/butce", json={"aylik": None}).json()["aylik"] is None
    assert c.put("/api/butce", json={"aylik": -1}).status_code == 422


def test_csv_excel_uyumlu_ve_formul_guvenli(c):
    ekle(c, magaza="=HYPERLINK(1)")
    metin = c.get("/api/disa-aktar.csv").content.decode("utf-8")
    satirlar = list(csv.reader(io.StringIO(metin.removeprefix("\ufeff")), delimiter=";"))
    assert metin.startswith("\ufeff") and len(satirlar) == 3
    assert satirlar[1] == ["2026-11-05", "09:07", "'=HYPERLINK(1)", "Market", "99,50", "SÜT 1L", "2,000", "77,00", ""]


def fis_oku(c, monkeypatch, satirlar):
    monkeypatch.setattr(ocr, "oku", lambda foto: (satirlar, foto))
    tampon = io.BytesIO()
    ocr.Image.new("RGB", (40, 60), "white").save(tampon, "PNG")
    return c.post("/api/fis/oku", files={"dosya": ("fis.png", tampon.getvalue())}).json()


def test_fis_oku_ogrenir_tekrari_fark_eder_ve_fotografi_siler(c, monkeypatch):
    satirlar = ["ALİ TİCARET", "05.11.2026 09:07", "ŞEY 99,50", "TOPLAM 99,50"]
    ilk = fis_oku(c, monkeypatch, satirlar)
    assert ilk["kategori"] == "diger" and ilk["benzer"] is None and (FOTOLAR / ilk["foto"]).exists()
    assert c.get("/api/harcamalar").json() == []               # onaylanmadan kaydedilmez
    k = ekle(c, magaza=ilk["magaza"], kategori="ev", foto=ilk["foto"])
    ikinci = fis_oku(c, monkeypatch, satirlar)
    assert ikinci["kategori"] == "ev" and ikinci["benzer"] == k["id"]
    assert c.get(f"/api/foto/{ilk['foto']}").status_code == 200
    c.delete(f"/api/harcamalar/{k['id']}")
    assert not (FOTOLAR / ilk["foto"]).exists()


def test_bozuk_ve_buyuk_dosya(c, monkeypatch):
    assert c.post("/api/fis/oku", files={"dosya": ("a.jpg", b"fotograf degil")}).status_code == 415
    monkeypatch.setattr(main, "EN_BUYUK_DOSYA", 10)
    assert c.post("/api/fis/oku", files={"dosya": ("a.jpg", b"x" * 11)}).status_code == 413


@pytest.mark.parametrize("ad", ["..%2Ffisoku.db", "fisoku.db", "a.jpg"])
def test_foto_adresi_disari_cikamaz(c, ad):
    assert c.get(f"/api/foto/{ad}").status_code == 404
