"""--demo için son dört aya yayılmış uydurma harcamalar ekler. Kendi veritabanına dokunmaz."""
from __future__ import annotations

import random
from datetime import date, timedelta

ISLETMELER = {
    "market": [("MAVİ SEPET MARKET", [("SÜT 1L", 38.5), ("EKMEK", 22.5), ("YUMURTA 15'Lİ", 94.75), ("BEYAZ PEYNİR 600G", 189.9),
                                      ("DOMATES", 42.2), ("MAKARNA 500G", 24.9), ("ÇAY 1KG", 285.0), ("DETERJAN", 164.9)]),
               ("KÖŞE MANAV", [("PATATES", 48.0), ("ELMA", 64.5), ("MUZ", 92.0), ("SALATALIK", 39.9)])],
    "yemek": [("ÇINARALTI LOKANTASI", [("MERCİMEK ÇORBASI", 85.0), ("ADANA DÜRÜM", 240.0), ("AYRAN", 45.0), ("KÜNEFE", 165.0)]),
              ("KÖŞEBAŞI KAFE", [("FİLTRE KAHVE", 110.0), ("CHEESECAKE", 175.0), ("ÇAY", 35.0)])],
    "ulasim": [("UZUN YOL AKARYAKIT", [("KURŞUNSUZ BENZİN 95", 900.0)]), ("ÖĞRENCİ KART DOLUM", [("KART DOLUM", 200.0)])],
    "saglik": [("ŞİFA ECZANESİ", [("AĞRI KESİCİ", 96.0), ("VİTAMİN C", 184.0)])],
    "egitim": [("KALEM KIRTASİYE", [("DEFTER A4", 74.5), ("TÜKENMEZ KALEM", 28.0), ("FOTOKOPİ", 45.0)])],
    "giyim": [("ORTA SOKAK GİYİM", [("TİŞÖRT", 349.9), ("ÇORAP 3'LÜ", 129.9)])],
    "fatura": [("EV İNTERNETİ", [("AYLIK İNTERNET", 449.0)])],
}
SIKLIK = {"market": 40, "yemek": 28, "ulasim": 14, "saglik": 4, "egitim": 5, "giyim": 4}


def doldur() -> None:
    from app.main import vt
    if vt.listele(limit=1):
        return
    r = random.Random(7)
    bugun = date.today()
    ilk = (bugun.replace(day=1) - timedelta(days=95)).replace(day=1)
    kayitlar = []
    for gun in range((bugun - ilk).days + 1):
        t = ilk + timedelta(days=gun)
        if t.day == 5:
            kayitlar.append((t, "fatura"))
        for _ in range(r.choices([0, 1, 2], [48, 40, 12])[0]):
            kayitlar.append((t, r.choices(list(SIKLIK), list(SIKLIK.values()))[0]))
    for t, kategori in kayitlar:
        magaza, secenek = r.choice(ISLETMELER[kategori])
        urunler = [{"ad": ad, "adet": (n := r.choice([1, 1, 1, 2])), "tutar": round(n * fiyat * r.uniform(0.92, 1.12), 2)}
                   for ad, fiyat in r.sample(secenek, r.randint(1, len(secenek)))]
        vt.kaydet({"magaza": magaza, "tarih": t, "saat": f"{r.randint(8, 21):02d}:{r.randint(0, 59):02d}",
                   "toplam": round(sum(u["tutar"] for u in urunler), 2), "kategori": kategori, "urunler": urunler})
    vt.ayar_yaz("aylik_butce", "12000")
