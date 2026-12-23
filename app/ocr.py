"""Fotoğraftan metin satırları çıkarır (RapidOCR / PP-OCRv6, tamamen yerelde çalışır)."""
from __future__ import annotations

import io
import threading
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

from .ayiklayici import paralar

register_heif_opener()                            # iPhone'un HEIC fotoğrafları
Image.MAX_IMAGE_PIXELS = 80_000_000               # açıldığında belleği dolduran dosyalara karşı
EN_UZUN_KENAR = 2000

_motor = None
_kilit = threading.Lock()


class GoruntuHatasi(ValueError):
    """Dosya geçerli bir fotoğraf değil."""


@dataclass
class Kutu:
    metin: str
    guven: float
    kose: np.ndarray                              # 4x2, sol üstten saat yönünde

    @property
    def sol(self): return (self.kose[0] + self.kose[3]) / 2

    @property
    def sag(self): return (self.kose[1] + self.kose[2]) / 2

    @property
    def en(self): return float(np.linalg.norm(self.sag - self.sol))

    @property
    def boy(self): return float(np.linalg.norm(self.kose[3] - self.kose[0]) + np.linalg.norm(self.kose[2] - self.kose[1])) / 2


def motor():
    global _motor
    if _motor is None:
        from rapidocr import RapidOCR
        _motor = RapidOCR(params={"Global.log_level": "error", "Global.max_side_len": EN_UZUN_KENAR,
                                  "Global.use_cls": False})   # yönü oku() bütün fotoğraf için belirler
    return _motor


def fotograf_ac(veri: bytes) -> Image.Image:
    """Dosyayı açar, telefonun yön bilgisini uygular ve makul boyuta küçültür."""
    try:
        foto = ImageOps.exif_transpose(Image.open(io.BytesIO(veri))).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as h:
        raise GoruntuHatasi("Bu dosya fotoğraf olarak açılamadı.") from h
    foto.thumbnail((EN_UZUN_KENAR, EN_UZUN_KENAR), Image.LANCZOS)
    return foto


def _tani(dizi: np.ndarray) -> list[Kutu]:
    sonuc = motor()(dizi)
    if sonuc.boxes is None:
        return []
    return [Kutu(t, float(p), np.asarray(k, float)) for k, t, p in zip(sonuc.boxes, sonuc.txts, sonuc.scores) if t.strip()]


def satirlara_ayir(kutular: list[Kutu]) -> list[str]:
    """Aynı satırdaki parçaları (ad ... %KDV ... tutar) birleştirir.

    Fotoğraf eğik ya da perspektifli olduğunda sol ve sağ uç aynı yükseklikte durmaz.
    Bu yüzden her parçanın eğimi, yakınındaki uzun satırlardan tahmin edilir ve
    parçalar o eğim boyunca kaydırılarak karşılaştırılır.
    """
    if not kutular:
        return []
    orta = np.array([(k.sol + k.sag) / 2 for k in kutular])
    en = np.array([k.en for k in kutular])
    boy = float(np.median([k.boy for k in kutular]))
    egim = np.array([(k.sag[1] - k.sol[1]) / max(k.sag[0] - k.sol[0], 1e-6) if k.sag[0] > k.sol[0] else 0.0 for k in kutular])
    uzun = en > 3 * boy
    if uzun.sum() >= 2:
        fark = (orta[:, None, 1] - orta[None, uzun, 1]) / (8 * boy)
        agirlik = np.exp(-fark ** 2) * en[None, uzun] + 1e-9
        yerel = (agirlik * egim[uzun][None, :]).sum(1) / agirlik.sum(1)
    else:
        yerel = np.zeros(len(kutular))
    x0 = float(np.median(orta[:, 0]))
    hiza = orta[:, 1] - yerel * (orta[:, 0] - x0)  # satırın, fişin ortasındaki yüksekliği

    satirlar: list[list[int]] = []
    for i in np.argsort(hiza):
        if satirlar and hiza[i] - np.mean([hiza[j] for j in satirlar[-1]]) < 0.55 * boy:
            satirlar[-1].append(int(i))
        else:
            satirlar.append([int(i)])
    return ["  ".join(kutular[j].metin for j in sorted(s, key=lambda j: orta[j, 0])) for s in satirlar]


def _puan(kutular: list[Kutu]) -> float:
    """Okumanın ne kadar fişe benzediği: güven x harf sayısı, para tutarları fazladan puan."""
    return sum(k.guven * len(k.metin) + (10 if paralar(k.metin) else 0) for k in kutular)


def _okunakli(kutular: list[Kutu]) -> bool:
    return sum(bool(paralar(k.metin)) for k in kutular) >= 2 and np.mean([k.guven for k in kutular]) > 0.82


def oku(foto: Image.Image) -> tuple[list[str], Image.Image]:
    """Satırları ve (yan çekilmişse düzeltilmiş) fotoğrafı döndürür."""
    with _kilit:
        kutular = _tani(np.asarray(foto)[:, :, ::-1])
        dik = sum(k.boy > 1.5 * k.en for k in kutular if len(k.metin) > 2)
        yan = len(kutular) > 3 and dik > len(kutular) / 2
        if yan or not _okunakli(kutular):
            # Yazılar yan ya da ters: diğer yönleri dene, en iyi okunanı kullan
            en_iyi = (_puan(kutular) if not yan else 0.0, kutular, foto)
            for aci in (90, 270) if yan else (180, 90, 270):
                donuk = foto.rotate(aci, expand=True)
                k = _tani(np.asarray(donuk)[:, :, ::-1])
                if _puan(k) > en_iyi[0] * 1.15:
                    en_iyi = (_puan(k), k, donuk)
                if _okunakli(k):
                    break
            _, kutular, foto = en_iyi
    return satirlara_ayir(kutular), foto
