"""Gerçek OCR ile uçtan uca: örnek fişler, bozulmuş kopyaları ve yan/ters çekimler."""
import json

import numpy as np
import pytest

from app import ocr
from app.ayiklayici import ayikla
from araclar.ornek_fis_uret import FISLER, KOK, fis_ciz, fotografla

BEKLENEN = json.loads((KOK / "ornekler" / "beklenen.json").read_text(encoding="utf-8"))


def kontrol(satirlar, b, adlar=True):
    f = ayikla(satirlar)
    assert (f.magaza, f.tarih, f.saat, f.toplam, f.kategori) == (b["magaza"], b["tarih"], b["saat"], b["toplam"], b["kategori"])
    assert [(u.adet, u.tutar) for u in f.urunler] == [(a, t) for _, a, t in b["urunler"]]
    if adlar:
        assert [u.ad for u in f.urunler] == [a for a, _, _ in b["urunler"]]
    assert f.uyarilar == []


@pytest.mark.parametrize("ad", BEKLENEN)
def test_ornek_fisler(ad):
    satirlar, _ = ocr.oku(ocr.fotograf_ac((KOK / "ornekler" / f"{ad}.jpg").read_bytes()))
    kontrol(satirlar, BEKLENEN[ad])


@pytest.mark.parametrize("ad,ayar", [
    ("fis-1-market", dict(aci=6, egim=0.06, bulanik=1.4, gurultu=9, golge=0.5)),
    ("fis-2-lokanta", dict(aci=-7, egim=-0.05, bulanik=1.6, gurultu=8, golge=0.6)),
    ("fis-3-akaryakit", dict(aci=4, egim=0.08, bulanik=1.2, gurultu=12, golge=0.65))])
def test_kotu_cekilmis_fis(ad, ayar):
    foto = ocr.Image.fromarray(fotografla(fis_ciz(FISLER[ad]["satirlar"]), tohum=9, **ayar)[:, :, ::-1])
    satirlar, _ = ocr.oku(foto)
    kontrol(satirlar, BEKLENEN[ad], adlar=False)


@pytest.mark.parametrize("aci", [90, 180, 270])
def test_yan_ve_ters_fis(aci):
    duz = ocr.fotograf_ac((KOK / "ornekler" / "fis-3-akaryakit.jpg").read_bytes())
    satirlar, duzeltilmis = ocr.oku(duz.rotate(aci, expand=True))
    kontrol(satirlar, BEKLENEN["fis-3-akaryakit"], adlar=False)
    assert duzeltilmis.size == duz.size


def test_yazisiz_fotograf():
    satirlar, _ = ocr.oku(ocr.Image.fromarray(np.full((300, 300, 3), 200, np.uint8)))
    assert satirlar == []
