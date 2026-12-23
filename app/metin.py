"""Türkçe metin yardımcıları: büyük harf, sadeleştirme ve OCR harf düzeltme."""
from __future__ import annotations

import re

# OCR'ın Türkçe harf yerine sık sık yazdığı benzer işaretler
_BENZER = str.maketrans({
    "Č": "Ğ", "č": "ğ", "Ǧ": "Ğ", "ǧ": "ğ", "Ĝ": "Ğ", "Ģ": "Ğ",
    "Í": "İ", "Ì": "İ", "Î": "İ", "Ï": "İ", "Ĭ": "İ", "í": "i", "ì": "i",
    "Š": "Ş", "Ș": "Ş", "š": "ş", "ș": "ş", "Ć": "Ç", "ć": "ç",
    "Ō": "Ö", "Ő": "Ö", "Õ": "Ö", "Ū": "Ü", "Ű": "Ü", "Û": "Ü",
    "×": "X", "✕": "X", "：": ":", "，": ",", "．": ".", "％": "%",
    "’": "'", "‘": "'", "´": "'", "`": "'", "–": "-", "—": "-", "−": "-", "＊": "*",
})
_BUYUK = str.maketrans({"i": "İ", "ı": "I"})
_SADE = str.maketrans("İIıŞĞÜÖÇÂ", "IIISGUOCA")


def buyuk(metin: str) -> str:
    """Türkçe kurallarına göre büyük harf (i -> İ, ı -> I)."""
    return metin.translate(_BUYUK).upper()


def sade(metin: str) -> str:
    """Karşılaştırma anahtarı: büyük harf, Türkçe işaretsiz. 'Çiğ köfte' -> 'CIG KOFTE'."""
    return buyuk(metin.translate(_BENZER)).translate(_SADE)


# Fişlerde sık geçen kelimelerin doğru yazılışı. OCR "KURSUNSUZ BENZIN" okuduğunda
# işaretsiz hâli buradaki bir kelimeyle aynıysa doğrusu yazılır.
_KELIMELER = """
SÜT SÜTÜ SÜTLÜ SÜTLAÇ YOĞURT YOĞURDU PEYNİR PEYNİRİ PEYNİRLİ KAŞAR TEREYAĞI TEREYAĞ YAĞ YAĞI YAĞLI
KAHVALTI KAHVALTILIK YARIM BUĞDAY ÇAVDAR ÇİLEK ÇİLEKLİ ŞEKER ŞEKERİ ŞEKERSİZ ŞEKERLİ PİRİNÇ PİRİNCİ
BULGUR MERCİMEK MERCİMEĞİ KIRMIZI YEŞİL FASULYE FASULYESİ BÖREK BÖREĞİ BÖREKLİK SALÇA SALÇASI DOMATES
BİBER BİBERİ PATLICAN SARIMSAK SOĞAN PATATES SALATALIK HAVUÇ ISPANAK MARUL LİMON LİMONLU ÜZÜM ÜZÜMÜ
KİRAZ KAYISI ŞEFTALİ İNCİR KİVİ MANDALİNA ANANAS KARIŞIK FINDIK FINDIKLI FISTIK FISTIĞI FISTIKLI
CEVİZ ÇEKİRDEK ÇEKİRDEĞİ LEBLEBİ TAVUK PİLİÇ GÖĞÜS GÖĞSÜ DANA KIYMA KUŞBAŞI KÖFTE KÖFTESİ SUCUK SOSİS
BALIK BALIĞI ÇAY ÇAYI KAHVE KAHVESİ TÜRK MADEN SUYU MEYVE MEYVELİ PORTAKAL VİŞNE ŞEFTALİLİ ÇİKOLATA
ÇİKOLATALI ÇİKOLATASI BİSKÜVİ GOFRET KRAKER DONDURMA KÜNEFE BAKLAVA ŞURUP ŞURUBU ŞAMPUAN ŞAMPUANI
SABUN SIVI DİŞ MACUNU FIRÇA FIRÇASI KAĞIT KAĞIDI TUVALET PEÇETE HAVLU ISLAK MENDİL DETERJAN DETERJANI
BULAŞIK ÇAMAŞIR SUYU YUMUŞATICI ÇÖP POŞET POŞETİ TORBA TORBASI PLASTİK TEMİZLİK TEMİZLEYİCİ ÇORBA
ÇORBASI EZOGELİN İŞKEMBE PİLAV PİLAVI DÖNER DÜRÜM KEBAP KEBABI ŞİŞ İSKENDER ADANA PİDE PİDESİ LAHMACUN
ÇİĞ ÇOBAN SALATA SALATASI AYRAN KAŞARLI KIYMALI SUCUKLU ÇEŞİTLERİ PİZZA HAMBURGER MENÜ MENÜSÜ TOST
İÇECEK GAZOZ TATLI TATLISI SİMİT AÇMA POĞAÇA GÜNLÜK KURŞUNSUZ BENZİN MOTORİN ÖZEL FİLTRE KIŞ LASTİK
YIKAMA CAM SİLECEK OTOPARK İLAÇ VİTAMİN AĞRI KESİCİ TABLET KREM GÜNEŞ GÖZLÜK DEFTER KALEM KİTAP SİLGİ
GÖMLEK TİŞÖRT PANTOLON ÇORAP AYAKKABI KAZAK CEKET ŞAPKA ELBİSE ŞARJ KABLOSU BATARYA KULAKLIK
İNDİRİM İNDİRİMİ İSKONTO KAMPANYA İPTAL TAZE DİLİM DİLİMLİ BÜYÜK KÜÇÜK ORTA AĞIR YERLİ KÖY ORGANİK
MARKET MARKETİ MARKETÇİLİK GIDA LOKANTA LOKANTASI RESTORAN FIRIN FIRINI ECZANE ECZANESİ ŞARKÜTERİ
KASAP MANAV BÜFE PASTANE PASTANESİ AKARYAKIT PETROL ÜRÜNLERİ KIRTASİYE GİYİM TEKSTİL TİCARET SANAYİ
MAVİ ALTIN YILDIZ GÜNAYDIN ŞEHİR ÇINAR ÇINARALTI LEZZET ANADOLU ANKARA İSTANBUL İZMİR ŞUBE ŞUBESİ LİMİTED
""".split()
_DOGRU: dict[str, str] = {}
for _k in _KELIMELER:
    _DOGRU.setdefault(sade(_k), _k)


def _kelime_duzelt(eslesme: re.Match) -> str:
    kelime = eslesme.group(0)
    return _DOGRU.get(sade(kelime), kelime)


def duzelt(metin: str) -> str:
    """OCR çıktısındaki harf karışıklıklarını giderir, büyük harfe çevirir."""
    metin = metin.translate(_BENZER)
    # "LTD. $Tİ." ve "A.$." içindeki $ aslında Ş
    metin = re.sub(r"\$(?=[A-Za-zÇĞİÖŞÜçğıöşü.])", "Ş", metin)
    metin = buyuk(metin)
    metin = re.sub(r"[A-ZÇĞİÖŞÜÂ]{2,}", _kelime_duzelt, metin)
    return re.sub(r"\s+", " ", metin).strip()
