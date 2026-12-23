"""FişOku web uygulaması: fiş fotoğrafı -> düzenlenebilir harcama kaydı -> grafikler."""
from __future__ import annotations

import csv
import io
import json
import logging
import os
import re
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import ocr
from .ayiklayici import ayikla
from .kategoriler import KATEGORILER
from .veritabani import Veritabani

KOK = Path(__file__).resolve().parent.parent
VERI = Path(os.environ.get("FISOKU_VERI") or KOK / "veri")
FOTOLAR = VERI / "fotolar"
ORNEKLER = KOK / "ornekler"
EN_BUYUK_DOSYA = 20 * 1024 * 1024
FOTO_ADI = re.compile(r"[0-9a-f]{32}\.jpg")

log = logging.getLogger("fisoku")
FOTOLAR.mkdir(parents=True, exist_ok=True)
vt = Veritabani(VERI / "fisoku.db")


def _sahipsiz_fotolari_sil() -> None:
    """Okunup da kaydedilmeyen fişlerin bir günden eski fotoğraflarını temizler."""
    kullanilan = vt.kullanilan_fotolar()
    for yol in FOTOLAR.iterdir():
        if FOTO_ADI.fullmatch(yol.name) and yol.name not in kullanilan and time.time() - yol.stat().st_mtime > 86400:
            yol.unlink(missing_ok=True)


@asynccontextmanager
async def _yasam(_: FastAPI):
    _sahipsiz_fotolari_sil()
    # Model birkaç saniyede yüklenir; ilk fiş beklemesin diye arka planda hazırlanır
    threading.Thread(target=ocr.motor, daemon=True).start()
    yield


app = FastAPI(title="FişOku", lifespan=_yasam)


@app.exception_handler(RequestValidationError)
async def _dogrulama_hatasi(_: Request, h: RequestValidationError):
    alanlar = sorted({str(e["loc"][-1]) for e in h.errors()})
    return JSONResponse({"detail": "Geçersiz ya da eksik alan: " + ", ".join(alanlar)}, status_code=422)


class UrunGirdi(BaseModel):
    ad: str = Field(min_length=1, max_length=120)
    adet: float = Field(1, gt=0, le=100_000)
    tutar: float = Field(ge=-10_000_000, le=10_000_000)


class HarcamaGirdi(BaseModel):
    magaza: str = Field(min_length=1, max_length=120)
    tarih: date
    saat: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    toplam: float = Field(gt=0, le=10_000_000)
    kategori: Literal[tuple(KATEGORILER)]
    aciklama: str = Field("", max_length=500)
    foto: str | None = Field(None, pattern=r"^[0-9a-f]{32}\.jpg$")
    urunler: list[UrunGirdi] = Field(default_factory=list, max_length=500)

    @field_validator("magaza")
    @classmethod
    def _bos_olmasin(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("boş")
        return v.strip()


class ButceGirdi(BaseModel):
    aylik: float | None = Field(None, gt=0, le=100_000_000)


Kategori = Annotated[Literal[tuple(KATEGORILER)] | None, Query()]


@app.get("/api/kategoriler")
def kategoriler() -> dict[str, str]:
    return KATEGORILER


@app.post("/api/fis/oku")
def fis_oku(dosya: UploadFile):
    """Fotoğrafı okur ve taslak döndürür. Kayıt, kullanıcı onaylayınca oluşur."""
    veri = dosya.file.read(EN_BUYUK_DOSYA + 1)
    if len(veri) > EN_BUYUK_DOSYA:
        raise HTTPException(413, "Fotoğraf 20 MB'den büyük olamaz.")
    try:
        foto = ocr.fotograf_ac(veri)
    except ocr.GoruntuHatasi as h:
        raise HTTPException(415, str(h)) from h
    satirlar, foto = ocr.oku(foto)
    fis = ayikla(satirlar)
    ad = f"{uuid.uuid4().hex}.jpg"
    foto.save(FOTOLAR / ad, quality=85)           # yeniden kaydedilir: konum gibi EXIF bilgileri silinir
    return {**fis.sozluk(), "kategori": vt.ogrenilen_kategori(fis.magaza) or fis.kategori, "foto": ad, "metin": satirlar,
            "benzer": vt.benzer(fis.magaza, fis.tarih, fis.saat, fis.toplam)}


@app.get("/api/harcamalar")
def harcama_listesi(baslangic: date | None = None, bitis: date | None = None, kategori: Kategori = None,
                    ara: Annotated[str | None, Query(max_length=100)] = None):
    return vt.listele(baslangic=baslangic, bitis=bitis, kategori=kategori, ara=ara)


@app.get("/api/harcamalar/{id_}")
def harcama_getir(id_: int):
    return vt.getir(id_) or _yok()


@app.post("/api/harcamalar", status_code=201)
def harcama_ekle(girdi: HarcamaGirdi):
    return vt.getir(vt.kaydet(girdi.model_dump()))


@app.put("/api/harcamalar/{id_}")
def harcama_degistir(id_: int, girdi: HarcamaGirdi):
    return vt.getir(vt.kaydet(girdi.model_dump(), id_) or _yok())


@app.delete("/api/harcamalar/{id_}", status_code=204)
def harcama_sil(id_: int) -> Response:
    kayit = vt.sil(id_) or _yok()
    if kayit["foto"] and kayit["foto"] not in vt.kullanilan_fotolar():
        (FOTOLAR / kayit["foto"]).unlink(missing_ok=True)
    return Response(status_code=204)


def _yok():
    raise HTTPException(404, "Kayıt bulunamadı.")


@app.get("/api/ozet")
def ozet(baslangic: date | None = None, bitis: date | None = None, kategori: Kategori = None):
    return vt.ozet(baslangic, bitis, kategori)


@app.get("/api/butce")
def butce():
    bugun = date.today()
    aylik = vt.ayar("aylik_butce")
    ay = vt.ozet(bugun.replace(day=1), None)
    return {"aylik": float(aylik) if aylik else None, "harcanan": ay["toplam"], "adet": ay["adet"]}


@app.put("/api/butce")
def butce_yaz(girdi: ButceGirdi):
    vt.ayar_yaz("aylik_butce", "" if girdi.aylik is None else str(girdi.aylik))
    return butce()


@app.get("/api/disa-aktar.csv")
def disa_aktar(baslangic: date | None = None, bitis: date | None = None, kategori: Kategori = None):
    """Excel'in Türkçe sürümünde doğrudan açılan CSV: her ürün bir satır."""
    def hucre(metin: str) -> str:                 # "=", "+" ile başlayan metni Excel formül sanmasın
        return "'" + metin if metin and metin[0] in "=+-@\t\r" else metin

    def sayi(x: float, basamak=2) -> str:
        return f"{x:.{basamak}f}".replace(".", ",")

    cikti = io.StringIO()
    yaz = csv.writer(cikti, delimiter=";")
    yaz.writerow(["Tarih", "Saat", "Mağaza", "Kategori", "Fiş toplamı", "Ürün", "Adet", "Tutar", "Açıklama"])
    for h in vt.listele(limit=1_000_000, baslangic=baslangic, bitis=bitis, kategori=kategori):
        bas = [h["tarih"], h["saat"] or "", hucre(h["magaza"]), KATEGORILER[h["kategori"]], sayi(h["toplam"])]
        for u in vt.getir(h["id"])["urunler"] or [None]:
            yaz.writerow(bas + ([hucre(u["ad"]), sayi(u["adet"], 3), sayi(u["tutar"])] if u else ["", "", ""]) + [hucre(h["aciklama"])])
    return Response("\ufeff" + cikti.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="harcamalar.csv"'})


@app.get("/api/foto/{ad}")
def foto(ad: str):
    if not FOTO_ADI.fullmatch(ad) or not (FOTOLAR / ad).is_file():
        raise HTTPException(404, "Fotoğraf bulunamadı.")
    return FileResponse(FOTOLAR / ad, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.get("/api/ornekler")
def ornekler():
    dosya = ORNEKLER / "beklenen.json"
    bilgi = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
    return [{"dosya": f"{ad}.jpg", "ad": KATEGORILER[b["kategori"]]} for ad, b in bilgi.items()]


app.mount("/ornekler", StaticFiles(directory=ORNEKLER, check_dir=False), name="ornekler")
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
