"""Harcama kategorileri ve fişten kategori tahmini."""
from __future__ import annotations

import re

from .metin import sade

KATEGORILER: dict[str, str] = {
    "market": "Market", "yemek": "Yemek", "ulasim": "Ulaşım", "fatura": "Fatura",
    "saglik": "Sağlık", "giyim": "Giyim", "ev": "Ev ve elektronik",
    "egitim": "Eğitim", "eglence": "Eğlence", "diger": "Diğer",
}

# Kelimeler işaretsiz büyük harfle yazılır ve kelime başından eşleşir (LOKANTA -> LOKANTASI).
# Sonu "$" olanlar tam kelime ister: "BIM$" "BIMEKS" ile eşleşmez.
_ISLETME = {
    "ulasim": "AKARYAKIT PETROL BENZIN OPET$ SHELL$ AYTEMIZ TOTALENERGIES OTOPARK TAKSI OTOGAR TCDD$ "
              "HAVALIMANI SEYAHAT OTOBUS BP$ LUKOIL",
    "saglik": "ECZANE HASTANE OPTIK KLINIK POLIKLINIK MEDIKAL TIP$ LABORATUVAR",
    "egitim": "KIRTASIYE KITAP KITABEVI OKUL UNIVERSITE KURS$ DERSHANE FOTOKOPI",
    "giyim": "GIYIM TEKSTIL AYAKKABI KOTON$ DEFACTO$ LCWAIKIKI LCW$ KUNDURA BUTIK",
    "ev": "MOBILYA ELEKTRONIK TEKNOSA$ MEDIAMARKT KOCTAS$ NALBUR HIRDAVAT ZUCCACIYE BILGISAYAR IKEA$ VATAN$",
    "eglence": "SINEMA TIYATRO KONSER BOWLING PLAYSTATION MUZE EGLENCE",
    "fatura": "TELEKOM TURKCELL$ VODAFONE$ DOGALGAZ ELEKTRIK SU$IDARESI ASKI$ ISKI$",
    "yemek": "LOKANTA RESTORAN RESTAURANT RESTO$ CAFE KAFE KEBAP DONER PIDE PIZZA BURGER KOFTE CIGKOFTE "
             "PASTANE KAHVE COFFEE BUFE TATLI$ TATLICI BAKLAVA SIMIT COMMAGENE YEMEK CORBA OCAKBASI BORO$ TANTUNI",
    "market": "MARKET MIGROS BIM$ A101$ SOK$ CARREFOUR CARREFOURSA HAKMAR GROSS BAKKAL MANAV KASAP "
              "SARKUTERI SUPERMARKET HIPERMARKET KURUYEMIS FIRIN TARIM$KREDI",
}
_URUN = {
    "ulasim": "BENZIN MOTORIN KURSUNSUZ EURODIESEL LPG OTOGAZ BILET OTOPARK",
    "saglik": "TABLET KAPSUL ILAC SURUP ANTIBIYOTIK MERHEM",
    "egitim": "DEFTER KALEM KITAP SILGI KLASOR FOTOKOPI",
    "giyim": "PANTOLON GOMLEK TISORT T-SHIRT KAZAK CORAP AYAKKABI ELBISE CEKET MONT",
    "ev": "KULAKLIK BATARYA KABLO AMPUL MATKAP TENCERE",
    "yemek": "CORBA DURUM KEBAP DONER PIDE LAHMACUN KUNEFE MENU ISKENDER LATTE AMERICANO ESPRESSO "
             "CAPPUCCINO TOST HAMBURGER GARSON KUVER",
    "market": "SUT EKMEK PEYNIR YUMURTA DOMATES YOGURT MAKARNA DETERJAN PIRINC SEKER UN$ PATATES SOGAN "
              "MUZ ELMA SALCA ZEYTIN BISKUVI POSET BIBER SALATALIK",
}


def _derle(sozluk: dict[str, str]) -> dict[str, re.Pattern]:
    sonuc = {}
    for kategori, kelimeler in sozluk.items():
        parcalar = []
        for k in kelimeler.split():
            tam = k.endswith("$")
            parcalar.append(re.escape(k.rstrip("$")).replace(r"\$", r"\s+") + (r"\b" if tam else ""))
        sonuc[kategori] = re.compile(r"\b(?:" + "|".join(parcalar) + ")")
    return sonuc


_ISLETME_RE, _URUN_RE = _derle(_ISLETME), _derle(_URUN)


def tahmin_et(magaza: str, ust_satirlar: list[str], urunler: list[str]) -> str:
    """Önce mağaza adına, sonra ürünlere, en son fişin üst satırlarına bakar."""
    ad = sade(magaza)
    for kategori, kalip in _ISLETME_RE.items():
        if kalip.search(ad):
            return kategori
    puan = {k: sum(1 for u in urunler if kalip.search(sade(u))) for k, kalip in _URUN_RE.items()}
    en_iyi = max(puan, key=puan.get)
    if puan[en_iyi]:
        return en_iyi
    # Adresteki "IHLAMUR SOK." ŞOK marketi sanılmasın
    ust = re.sub(r"\bSOK\b", " ", " ".join(sade(s) for s in ust_satirlar))
    for kategori, kalip in _ISLETME_RE.items():
        if kalip.search(ust):
            return kategori
    return "diger"
