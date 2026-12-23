"""Fiş metninden mağaza, tarih, ürün, adet, fiyat ve toplamı ayıklar.

Girdi, OCR'dan gelen satırların listesidir; görüntüyle hiç ilgilenmez. Bu sayede
kurallar fotoğraf olmadan, düz metinle test edilebilir.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from difflib import SequenceMatcher

from .kategoriler import tahmin_et
from .metin import duzelt, sade

# 1.269,00 | 38,50 | 38.50 | 1269,00 | 1 269,00 — arkasından rakam gelirse (tarih, barkod) para değildir
_SAYI = r"(?:\d{1,3}(?:[.,\s]\d{3})+|\d+)\s?[.,]\s?\d{2}"
PARA = re.compile(
    rf"(?<![\d.,])(?P<eksi>-\s?)?[*+#]?\s?(?P<eksi2>-\s?)?(?P<sayi>{_SAYI})(?![.,]?\d)\s*(?:TL\b|₺)?(?P<eksi3>\s?-(?!\s?\d))?")
KDV = re.compile(r"(?:%\s?\d{1,2}\b|\bKDV\s?\d{1,2}\b|\b\d{1,2}\s?%(?!\s?\d))")
# "*" çarpma sayılmaz: fişlerde tutarın önüne konur ("CAM SUYU 3L *79,90")
MIKTAR = re.compile(
    rf"(?<![\d.,%])(?P<adet>\d{{1,4}}(?:[.,]\d{{1,3}})?)\s*"
    rf"(?:(?P<birim>ADET|AD|KG|GR|LT|L|PKT|PAKET|KUTU|PORSİYON|PORSIYON|PRS)\b\.?\s*)?X\s*\*?(?P<fiyat>{_SAYI})(?![.,]?\d)"
    rf"\s*(?:TL|₺)?(?:\s?/\s?(?:ADET|AD|KG|LT|L)\b)?")
TARIH = re.compile(r"(?<!\d)(\d{1,2})\s?[./-]\s?(\d{1,2})\s?[./-]\s?(20\d{2}|\d{2})(?!\d)")
TARIH_ISO = re.compile(r"(?<!\d)(20\d{2})-(\d{2})-(\d{2})(?!\d)")
SAAT = re.compile(r"(?<![\d.,:])([01]?\d|2[0-3])\s?:\s?([0-5]\d)(?!\d)")
SAAT_NOKTALI = re.compile(r"SAAT\s*:?\s*([01]?\d|2[0-3])[.:]([0-5]\d)")
# Bazı yazı tiplerinde OCR "%10" yerine "810" okur ve oran ürün adının sonuna yapışır
YANLIS_KDV = re.compile(r"\s[8B&](?:0?1|0?8|10|18|20)$")
HARF = re.compile(r"[A-ZÇĞİÖŞÜ]")

_ODEME = re.compile(r"\b(KREDI KART|BANKA KART|KREDI|NAKIT|POS\b|VISA|MASTERCARD|TROY|YEMEK KART|MULTINET|SODEXO|TICKET)")
_BITIS = re.compile(r"\b(TOPKDV|TOP KDV|KDV TOPLAM|TOPLAM KDV|TOPLAM|ODENECEK|GENEL TOP|TUTAR)\b")
_INDIRIM = re.compile(r"INDIRIM|ISKONTO|KAMPANYA|\bIND\b")
_IPTAL = re.compile(r"\bIPTAL\b")
_URUN_DEGIL = re.compile(
    r"\b(TARIH|SAAT|FIS NO|FISNO|BELGE NO|KASA|KASIYER|TEL|TELEFON|VERGI|V\.?D\.?|VKN|TCKN|MERSIS|EKU|Z NO|"
    r"MATRAH|PARA USTU|ALINAN|KART NO|ONAY|REFERANS|PUAN|BAKIYE|MASA|PLAKA|POMPA|GARSON|TESEKKUR|"
    r"ARA TOP|KDV)\b")
_MAGAZA_DEGIL = re.compile(
    r"HOS ?GELDINIZ|MALI DEGERI|BILGI FISI|E-?ARSIV|E-?FATURA|FATURA|DEMO|TESEKKUR|^SAYIN|WWW|HTTP|"
    r"\b(MAH|CAD|CADDESI|SOK|SK|BULV|BLV|NO|TEL|TARIH|SAAT|FIS|VERGI|V\.?D|VKN|MERSIS)\b")


@dataclass
class Urun:
    ad: str
    adet: float
    tutar: float


@dataclass
class Fis:
    magaza: str = ""
    tarih: str | None = None
    saat: str | None = None
    toplam: float | None = None
    kategori: str = "diger"
    urunler: list[Urun] = field(default_factory=list)
    uyarilar: list[str] = field(default_factory=list)

    def sozluk(self) -> dict:
        return asdict(self)


def sayi_coz(metin: str) -> float:
    """'1.269,00', '1,269.00' ve '1269.00' -> 1269.0. Son ayraç kuruşu ayırır."""
    rakam = re.sub(r"\s", "", metin)
    tam, kurus = re.split(r"[.,](?=\d{2}$)", rakam)
    return int(re.sub(r"[.,]", "", tam)) + int(kurus) / 100


def paralar(satir: str) -> list[tuple[float, int, int]]:
    """Satırdaki para tutarları: (değer, başlangıç, bitiş)."""
    sonuc = []
    for m in PARA.finditer(satir):
        eksi = m["eksi"] or m["eksi2"] or m["eksi3"]
        sonuc.append((-sayi_coz(m["sayi"]) if eksi else sayi_coz(m["sayi"]), m.start(), m.end()))
    return sonuc


def _tl(deger: float) -> str:
    return f"{deger:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".") + " TL"


def _toplam_mi(satir: str) -> bool:
    """TOPLAM satırı mı? OCR bozukluklarına (T0PLAM, TOPLAN) dayanıklıdır."""
    s = sade(satir)
    if re.search(r"KDV|ARA\s?TOP|INDIRIM|ISKONTO|TASARRUF|MATRAH|PUAN|ADET|URUN|KALEM", s):
        return False
    if re.search(r"ODENECEK|GENEL TOP|\bTUTAR\b", s):
        return True
    return any(SequenceMatcher(None, k.replace("0", "O"), "TOPLAM").ratio() >= 0.83
               for k in re.findall(r"[A-Z0]{5,8}", s))


def _bitis_mi(satir: str) -> bool:
    s = sade(satir)
    return bool(_BITIS.search(s) or _ODEME.search(s)) or _toplam_mi(satir)


def _tarih_bul(satirlar: list[str]) -> str | None:
    son = date.today() + timedelta(days=1)
    adaylar = sorted(satirlar, key=lambda s: "TARIH" not in sade(s))
    for s in adaylar:
        olasi = [(int(y), int(a), int(g)) for g, a, y in TARIH.findall(s)]
        olasi += [(int(y), int(a), int(g)) for y, a, g in TARIH_ISO.findall(s)]
        for y, a, g in olasi:
            try:
                t = date(y + 2000 if y < 100 else y, a, g)
            except ValueError:
                continue
            if date(2000, 1, 1) <= t <= son:
                return t.isoformat()
    return None


def _saat_bul(satirlar: list[str]) -> str | None:
    for s in satirlar:
        if m := SAAT_NOKTALI.search(sade(s)):
            return f"{int(m[1]):02d}:{m[2]}"
    for s in satirlar:
        if m := SAAT.search(s):
            return f"{int(m[1]):02d}:{m[2]}"
    return None


def _magaza_bul(satirlar: list[str]) -> str:
    for s in satirlar[:8]:
        if len(HARF.findall(s)) >= 3 and not _MAGAZA_DEGIL.search(sade(s)) and not paralar(s) \
                and not TARIH.search(s):
            return s.strip(" *-_.:")
    return ""


def _toplam_bul(satirlar: list[str]) -> float | None:
    adaylar = []
    for i, s in enumerate(satirlar):
        if not _toplam_mi(s):
            continue
        p = paralar(s)
        # Tutar bir alt satıra kaymış olabilir
        if not p and i + 1 < len(satirlar) and not HARF.search(sade(satirlar[i + 1]).replace("TL", "")):
            p = paralar(satirlar[i + 1])
        if p and p[-1][0] > 0:
            adaylar.append(p[-1][0])
    if adaylar:
        return max(adaylar)
    # TOPLAM okunamadıysa kartla ödenen tutar toplamdır; nakitte para üstü olabileceği için bakılmaz
    kart = [p[-1][0] for s in satirlar
            if _ODEME.search(sade(s)) and "NAKIT" not in sade(s) and (p := paralar(s)) and p[-1][0] > 0]
    return sum(kart) if kart else None


def _ad_temizle(ad: str) -> str:
    ad = re.sub(r"\b\d{8,}\b", " ", ad)          # barkod
    ad = re.sub(r"\s+", " ", ad)
    return ad.strip(" *-_.:,;#%+=|/")


def _urunleri_bul(satirlar: list[str]) -> list[Urun]:
    """Satırları gezer; adet satırlarını ("2 AD X 38,50") ait olduğu ürüne bağlar."""
    olaylar: list[tuple[str, object]] = []        # ("urun", Urun) | ("miktar", (adet, fiyat))
    ad_bekleyen = ""                              # tutarı alt satırda kalan ürün adı
    urun_basladi = ara_toplam = False

    for s in satirlar:
        duz = sade(s)
        indirim = bool(_INDIRIM.search(duz) or _IPTAL.search(duz))
        if re.search(r"ARA\s?TOP", duz):
            ara_toplam = True
            continue
        if not indirim and _bitis_mi(s):
            if urun_basladi:
                break
            continue
        if TARIH.search(s) or SAAT.search(s) or _URUN_DEGIL.search(duz):
            ad_bekleyen = ""
            continue

        s = KDV.sub(" ", s)
        s = re.sub(r"^\W*(\d+(?:[.,]\d+)?\s*(?:ADET|AD|KG))\s*\*", r"\1 X ", s)   # satır başında "2 AD * 38,50"
        miktar = MIKTAR.search(s)
        kalan = s[:miktar.start()] + " " + s[miktar.end():] if miktar else s
        tutarlar = paralar(kalan)
        ad = _ad_temizle(kalan[:tutarlar[-1][1]] if tutarlar else kalan)
        ad_var = len(HARF.findall(ad)) >= 2

        if miktar and not tutarlar and not ad_var:
            olaylar.append(("miktar", (sayi_adet(miktar), sayi_coz(miktar["fiyat"]))))
            continue
        if not tutarlar:
            if miktar and ad_var:                 # "SÜT 2 AD X 38,50" — tutar yazılmamış
                adet, fiyat = sayi_adet(miktar), sayi_coz(miktar["fiyat"])
                olaylar.append(("urun", Urun(ad, adet, round(adet * fiyat, 2))))
                urun_basladi = True
            else:
                ad_bekleyen = ad if ad_var else ""
            continue

        if not ad_var:
            if not ad_bekleyen:
                continue
            ad = ad_bekleyen
        ad_bekleyen = ""
        tutar = tutarlar[-1][0]
        if tutar == 0:
            continue
        if indirim:
            tutar = -abs(tutar)
        elif ara_toplam:
            continue                              # ara toplamdan sonra yalnızca indirim satırı ürün sayılır
        olaylar.append(("urun", Urun(ad, sayi_adet(miktar) if miktar else 1, tutar)))
        urun_basladi = True

    # Adet satırı kimi fişte ürünün üstünde, kimisinde altındadır. Çarpımı tutan yön seçilir.
    def eslesenler(yon: int) -> dict[int, float]:
        bulunan = {}
        for i, (tur, veri) in enumerate(olaylar):
            j = i + yon
            if tur == "miktar" and 0 <= j < len(olaylar) and olaylar[j][0] == "urun":
                adet, fiyat = veri
                if abs(adet * fiyat - olaylar[j][1].tutar) <= max(0.02, 0.002 * adet * fiyat):
                    bulunan[j] = adet
        return bulunan

    ustte, altta = eslesenler(+1), eslesenler(-1)
    for j, adet in (ustte if len(ustte) >= len(altta) else altta).items():
        olaylar[j][1].adet = adet

    urunler = [veri for tur, veri in olaylar if tur == "urun"]
    # Tek üründe "81" adın parçası olabilir; satırların çoğunda varsa yanlış okunmuş KDV oranıdır
    normal = [u for u in urunler if u.tutar > 0]
    supheli = [u for u in normal if YANLIS_KDV.search(u.ad)]
    if len(supheli) >= 2 and len(supheli) >= 0.6 * len(normal):
        for u in supheli:
            u.ad = YANLIS_KDV.sub("", u.ad)
    return urunler


def sayi_adet(m: re.Match) -> float:
    deger = float(m["adet"].replace(",", "."))
    return int(deger) if deger == int(deger) else deger


def ayikla(ham_satirlar: list[str]) -> Fis:
    satirlar = [s for s in (duzelt(h) for h in ham_satirlar) if s]
    fis = Fis(
        magaza=_magaza_bul(satirlar), tarih=_tarih_bul(satirlar), saat=_saat_bul(satirlar),
        toplam=_toplam_bul(satirlar), urunler=_urunleri_bul(satirlar))
    fis.kategori = tahmin_et(fis.magaza, satirlar[:6], [u.ad for u in fis.urunler])

    ara = round(sum(u.tutar for u in fis.urunler), 2)
    if fis.toplam is None and ara > 0:
        fis.toplam = ara
        fis.uyarilar.append("Fişte TOPLAM satırı okunamadı. Toplam, ürünlerden hesaplandı.")
    elif fis.toplam is None:
        fis.uyarilar.append("Fişte tutar okunamadı. Daha yakından ve ışıklı bir fotoğraf dene ya da elle gir.")
    elif not fis.urunler:
        fis.uyarilar.append("Ürün satırları okunamadı ama toplam bulundu.")
    elif abs(ara - fis.toplam) > 0.05:
        fis.uyarilar.append(
            f"Ürünlerin toplamı {_tl(ara)}, fişteki toplam {_tl(fis.toplam)}. Eksik ya da yanlış satır olabilir.")
    if fis.tarih is None:
        fis.uyarilar.append("Tarih okunamadı. Bugünün tarihi yazıldı, gerekirse düzelt.")
    return fis
