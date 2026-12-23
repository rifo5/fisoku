"""Demo ve testler için fotoğraf gibi görünen örnek fişler üretir.

Fişlerdeki işletmeler ve tutarlar uydurmadır; her fişin üstünde bu yazar.

    python araclar/ornek_fis_uret.py            # ornekler/ klasörüne 3 fiş
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

KOK = Path(__file__).resolve().parent.parent
GENISLIK = 40  # fişin karakter genişliği

YAZI_TIPLERI = [
    "C:/Windows/Fonts/consola.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
]


def yazi_tipi(boyut: int, dosya: str | None = None):
    for yol in ([dosya] if dosya else []) + YAZI_TIPLERI:
        if yol and Path(yol).exists():
            return ImageFont.truetype(yol, boyut)
    raise SystemExit("Eş aralıklı (monospace) bir yazı tipi bulunamadı.")


def orta(metin: str) -> str:
    return metin.center(GENISLIK).rstrip()


def iki_uc(sol: str, sag: str) -> str:
    return sol + " " * max(1, GENISLIK - len(sol) - len(sag)) + sag


def urun(ad: str, kdv: str, tutar: str) -> str:
    return iki_uc(f"{ad:<24}{kdv:>4}", f"*{tutar}")


CIZGI = "-" * GENISLIK
DEMO = [orta("DEMO FİŞTİR"), orta("MALİ DEĞERİ YOKTUR"), ""]

FISLER: dict[str, dict] = {
    "fis-1-market": {
        "satirlar": [
            orta("MAVİ SEPET MARKET"),
            orta("ÇİÇEK MAH. IHLAMUR SOK. NO:7"),
            orta("ÇANKAYA / ANKARA"),
            "",
            *DEMO,
            iki_uc("TARİH: 19.12.2026", "SAAT: 18:42"),
            iki_uc("FİŞ NO: 0042", "KASA: 3"),
            CIZGI,
            "  2 AD X 38,50",
            urun("YARIM YAĞLI SÜT 1L", "%1", "77,00"),
            urun("TAM BUĞDAY EKMEK", "%1", "22,50"),
            "  0,845 KG X 49,90",
            urun("DOMATES SALKIM", "%1", "42,17"),
            urun("BEYAZ PEYNİR 600G", "%1", "189,90"),
            urun("YUMURTA 15'Lİ", "%1", "94,75"),
            "  3 AD X 12,00",
            urun("MADEN SUYU 200ML", "%10", "36,00"),
            urun("BULAŞIK DETERJANI", "%20", "84,95"),
            urun("ÇİKOLATALI GOFRET", "%10", "18,25"),
            iki_uc("  İNDİRİM", "-10,00"),
            CIZGI,
            iki_uc("TOPKDV", "*24,87"),
            iki_uc("TOPLAM", "*555,52"),
            CIZGI,
            iki_uc("KREDİ KARTI", "*555,52"),
            "",
            orta("BİZİ TERCİH ETTİĞİNİZ İÇİN"),
            orta("TEŞEKKÜR EDERİZ"),
        ],
        "beklenen": {
            "magaza": "MAVİ SEPET MARKET", "tarih": "2026-12-19", "saat": "18:42",
            "toplam": 555.52, "kategori": "market",
            "urunler": [
                ["YARIM YAĞLI SÜT 1L", 2, 77.00], ["TAM BUĞDAY EKMEK", 1, 22.50],
                ["DOMATES SALKIM", 0.845, 42.17], ["BEYAZ PEYNİR 600G", 1, 189.90],
                ["YUMURTA 15'Lİ", 1, 94.75], ["MADEN SUYU 200ML", 3, 36.00],
                ["BULAŞIK DETERJANI", 1, 84.95], ["ÇİKOLATALI GOFRET", 1, 18.25],
                ["İNDİRİM", 1, -10.00],
            ],
        },
        "goruntu": {"aci": -2.5, "egim": 0.035, "tohum": 1, "zemin": (96, 128, 158)},
    },
    "fis-2-lokanta": {
        "satirlar": [
            orta("ÇINARALTI LOKANTASI"),
            orta("LEZZET GIDA LTD. ŞTİ."),
            orta("KIZILAY / ANKARA"),
            "",
            *DEMO,
            "TARİH : 16/12/2026",
            "SAAT  : 12:58",
            "FİŞ NO: 0117",
            "",
            urun("MERCİMEK ÇORBASI", "%10", "85,00"),
            "2 ADET x 240,00",
            urun("ADANA DÜRÜM", "%10", "480,00"),
            urun("ÇOBAN SALATA", "%10", "95,00"),
            "2 ADET x 45,00",
            urun("AYRAN", "%10", "90,00"),
            urun("KÜNEFE", "%10", "165,00"),
            "",
            iki_uc("ARA TOPLAM", "*915,00"),
            iki_uc("TOPLAM KDV", "*83,18"),
            iki_uc("TOPLAM", "*915,00"),
            "",
            iki_uc("NAKİT", "*1.000,00"),
            iki_uc("PARA ÜSTÜ", "*85,00"),
            "",
            orta("AFİYET OLSUN"),
        ],
        "beklenen": {
            "magaza": "ÇINARALTI LOKANTASI", "tarih": "2026-12-16", "saat": "12:58",
            "toplam": 915.00, "kategori": "yemek",
            "urunler": [
                ["MERCİMEK ÇORBASI", 1, 85.00], ["ADANA DÜRÜM", 2, 480.00],
                ["ÇOBAN SALATA", 1, 95.00], ["AYRAN", 2, 90.00], ["KÜNEFE", 1, 165.00],
            ],
        },
        "goruntu": {"aci": 3.0, "egim": -0.03, "tohum": 2, "zemin": (70, 74, 80)},
    },
    "fis-3-akaryakit": {
        "satirlar": [
            orta("UZUN YOL AKARYAKIT"),
            orta("PETROL ÜRÜNLERİ SAN. TİC. A.Ş."),
            orta("ESKİŞEHİR YOLU 14. KM"),
            "",
            *DEMO,
            iki_uc("TARİH: 12.12.2026", "SAAT: 08:15"),
            iki_uc("FİŞ NO: 0009", "POMPA: 4"),
            "PLAKA: 06 DEMO 06",
            CIZGI,
            "  22,50 LT X 56,40",
            urun("KURŞUNSUZ BENZİN 95", "%20", "1.269,00"),
            urun("CAM SUYU 3L", "%20", "79,90"),
            urun("FİLTRE KAHVE", "%10", "65,00"),
            CIZGI,
            iki_uc("TOPKDV", "*230,73"),
            iki_uc("TOPLAM", "*1.413,90"),
            iki_uc("BANKA KARTI", "*1.413,90"),
            "",
            orta("İYİ YOLCULUKLAR"),
        ],
        "beklenen": {
            "magaza": "UZUN YOL AKARYAKIT", "tarih": "2026-12-12", "saat": "08:15",
            "toplam": 1413.90, "kategori": "ulasim",
            "urunler": [
                ["KURŞUNSUZ BENZİN 95", 22.5, 1269.00], ["CAM SUYU 3L", 1, 79.90],
                ["FİLTRE KAHVE", 1, 65.00],
            ],
        },
        "goruntu": {"aci": 1.2, "egim": 0.05, "tohum": 3, "zemin": (118, 150, 140)},
    },
}


def fis_ciz(satirlar: list[str], boyut: int = 34, dosya: str | None = None) -> np.ndarray:
    """Fişi düz bir kâğıt görüntüsü olarak çizer (BGR)."""
    yazi = yazi_tipi(boyut, dosya)
    harf = yazi.getlength("M")
    satir_y = int(boyut * 1.42)
    kenar = int(boyut * 1.6)
    en = int(harf * GENISLIK + kenar * 2)
    boy = satir_y * len(satirlar) + kenar * 2
    kagit = Image.new("RGB", (en, boy), (250, 249, 245))
    cizim = ImageDraw.Draw(kagit)
    for i, satir in enumerate(satirlar):
        cizim.text((kenar, kenar + i * satir_y), satir, font=yazi, fill=(42, 42, 48))
    return cv2.cvtColor(np.asarray(kagit), cv2.COLOR_RGB2BGR)


def fotografla(kagit: np.ndarray, aci=0.0, egim=0.0, tohum=0, zemin=(90, 110, 130),
               bulanik=0.8, gurultu=4.0, golge=0.28) -> np.ndarray:
    """Kâğıdı masaya konmuş ve telefonla çekilmiş gibi gösterir."""
    rng = np.random.default_rng(tohum)
    h, w = kagit.shape[:2]
    H, W = int(h * 1.16 + 120), int(w * 1.22 + 120)

    # Zemin: hafif damarlı, düz olmayan bir masa yüzeyi
    damar = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), sigmaX=90, sigmaY=2)
    damar = damar / (np.abs(damar).max() + 1e-6)
    masa = np.array(zemin, np.float32)[None, None, :] * (1 + 0.16 * damar[..., None])

    # Döndürme + perspektif
    t = np.deg2rad(aci)
    R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    kose = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    kose[0, 0] += w * abs(egim)
    kose[1, 0] -= w * abs(egim)
    kose[1, 1] += h * egim * 0.35
    hedef = (kose @ R.T + [W / 2, H / 2]).astype(np.float32)
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), hedef)
    kagit_f = cv2.warpPerspective(kagit.astype(np.float32), M, (W, H), flags=cv2.INTER_AREA)
    maske = cv2.warpPerspective(np.ones((h, w), np.float32), M, (W, H))

    # Kâğıdın masaya düşen gölgesi
    dusen = cv2.GaussianBlur(np.roll(maske, (14, 12), (0, 1)), (0, 0), 16)
    foto = masa * (1 - 0.45 * dusen[..., None])
    foto = foto * (1 - maske[..., None]) + kagit_f * maske[..., None]

    # Eşit olmayan ışık, odak yumuşaması ve sensör gürültüsü
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    foto *= (1.02 - golge * (0.6 * xx / W + 0.4 * yy / H))[..., None]
    if bulanik:
        foto = cv2.GaussianBlur(foto, (0, 0), bulanik)
    foto += rng.normal(0, gurultu, foto.shape)
    return np.clip(foto, 0, 255).astype(np.uint8)


def kaydet(yol: Path, goruntu: np.ndarray, kalite: int = 88) -> None:
    # cv2.imwrite Windows'ta Türkçe karakterli klasör yollarında sessizce başarısız olur.
    yol.write_bytes(cv2.imencode(".jpg", goruntu, [cv2.IMWRITE_JPEG_QUALITY, kalite])[1].tobytes())


def main() -> None:
    hedef = KOK / "ornekler"
    hedef.mkdir(exist_ok=True)
    for ad, fis in FISLER.items():
        kaydet(hedef / f"{ad}.jpg", fotografla(fis_ciz(fis["satirlar"]), **fis["goruntu"]))
        print("yazıldı:", hedef / f"{ad}.jpg")
    (hedef / "beklenen.json").write_text(
        json.dumps({ad: f["beklenen"] for ad, f in FISLER.items()}, ensure_ascii=False, indent=2),
        encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
