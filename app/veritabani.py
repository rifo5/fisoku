"""SQLite kayıt katmanı. Para, yuvarlama hatası olmasın diye kuruş (tam sayı) olarak tutulur."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from .kategoriler import KATEGORILER
from .metin import sade

_SEMA = """
CREATE TABLE IF NOT EXISTS harcamalar (
    id INTEGER PRIMARY KEY,
    magaza TEXT NOT NULL,
    magaza_sade TEXT NOT NULL,
    tarih TEXT NOT NULL,
    saat TEXT,
    toplam INTEGER NOT NULL,
    kategori TEXT NOT NULL,
    aciklama TEXT NOT NULL DEFAULT '',
    foto TEXT,
    eklenme TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_harcama_tarih ON harcamalar(tarih);
CREATE TABLE IF NOT EXISTS urunler (
    id INTEGER PRIMARY KEY,
    harcama_id INTEGER NOT NULL REFERENCES harcamalar(id) ON DELETE CASCADE,
    ad TEXT NOT NULL,
    adet REAL NOT NULL,
    tutar INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_urun_harcama ON urunler(harcama_id);
CREATE TABLE IF NOT EXISTS ayarlar (anahtar TEXT PRIMARY KEY, deger TEXT NOT NULL);
"""


def kurus(tl) -> int:
    return int(round(float(tl) * 100))


def tl(kurus_: int | None) -> float:
    return round((kurus_ or 0) / 100, 2)


class Veritabani:
    def __init__(self, dosya: Path):
        self.dosya = dosya
        dosya.parent.mkdir(parents=True, exist_ok=True)
        with self._baglan() as b:
            b.executescript(_SEMA)

    @contextmanager
    def _baglan(self):
        b = sqlite3.connect(self.dosya, timeout=10)
        b.row_factory = sqlite3.Row
        b.execute("PRAGMA foreign_keys = ON")
        try:
            with b:                               # başarılıysa commit, hata olursa rollback
                yield b
        finally:
            b.close()

    # --- harcamalar ---------------------------------------------------------
    @staticmethod
    def _satir(s: sqlite3.Row) -> dict:
        return {"id": s["id"], "magaza": s["magaza"], "tarih": s["tarih"], "saat": s["saat"], "toplam": tl(s["toplam"]),
                "kategori": s["kategori"], "aciklama": s["aciklama"], "foto": s["foto"]}

    @staticmethod
    def _filtre(baslangic=None, bitis=None, kategori=None, ara=None) -> tuple[str, list]:
        kosul, deger = ["1=1"], []
        if baslangic:
            kosul.append("tarih >= ?"); deger.append(str(baslangic))
        if bitis:
            kosul.append("tarih <= ?"); deger.append(str(bitis))
        if kategori:
            kosul.append("kategori = ?"); deger.append(kategori)
        if ara and ara.strip():
            # Türkçe harf ve büyük/küçük farkı gözetmeden: "sut" -> "SÜT"
            kosul.append("(instr(magaza_sade, ?) OR id IN (SELECT harcama_id FROM urunler WHERE instr(sade(ad), ?)))")
            deger += [sade(ara.strip())] * 2
        return " AND ".join(kosul), deger

    def listele(self, limit: int = 1000, **filtre) -> list[dict]:
        kosul, deger = self._filtre(**filtre)
        with self._baglan() as b:
            b.create_function("sade", 1, sade, deterministic=True)
            satirlar = b.execute(
                f"SELECT *, (SELECT COUNT(*) FROM urunler WHERE harcama_id = harcamalar.id) AS urun_sayisi "
                f"FROM harcamalar WHERE {kosul} ORDER BY tarih DESC, COALESCE(saat, '') DESC, id DESC LIMIT ?",
                [*deger, limit]).fetchall()
        return [{**self._satir(s), "urun_sayisi": s["urun_sayisi"]} for s in satirlar]

    def getir(self, id_: int) -> dict | None:
        with self._baglan() as b:
            s = b.execute("SELECT * FROM harcamalar WHERE id = ?", [id_]).fetchone()
            if not s:
                return None
            urunler = b.execute("SELECT ad, adet, tutar FROM urunler WHERE harcama_id = ? ORDER BY id", [id_]).fetchall()
        return {**self._satir(s), "urunler": [{"ad": u["ad"], "adet": u["adet"], "tutar": tl(u["tutar"])} for u in urunler]}

    def kaydet(self, v: dict, id_: int | None = None) -> int | None:
        """Yeni kayıt ekler; id verilirse var olanı değiştirir (kayıt yoksa None)."""
        alan = (v["magaza"], sade(v["magaza"]), str(v["tarih"]), v.get("saat"), kurus(v["toplam"]),
                v["kategori"], v.get("aciklama") or "", v.get("foto"))
        with self._baglan() as b:
            if id_ is None:
                id_ = b.execute("INSERT INTO harcamalar (magaza, magaza_sade, tarih, saat, toplam, kategori, aciklama, foto) "
                                "VALUES (?,?,?,?,?,?,?,?)", alan).lastrowid
            else:
                degisen = b.execute("UPDATE harcamalar SET magaza=?, magaza_sade=?, tarih=?, saat=?, toplam=?, kategori=?, "
                                    "aciklama=?, foto=? WHERE id=?", (*alan, id_)).rowcount
                if not degisen:
                    return None
                b.execute("DELETE FROM urunler WHERE harcama_id = ?", [id_])
            b.executemany("INSERT INTO urunler (harcama_id, ad, adet, tutar) VALUES (?,?,?,?)",
                          [(id_, u["ad"], u["adet"], kurus(u["tutar"])) for u in v.get("urunler", [])])
        return id_

    def sil(self, id_: int) -> dict | None:
        kayit = self.getir(id_)
        if kayit:
            with self._baglan() as b:
                b.execute("DELETE FROM harcamalar WHERE id = ?", [id_])
        return kayit

    # --- fiş okurken kullanılan ipuçları --------------------------------------
    def ogrenilen_kategori(self, magaza: str) -> str | None:
        """Bu mağaza daha önce hangi kategoriyle kaydedildi? Kullanıcının düzeltmesi hatırlanır."""
        with self._baglan() as b:
            s = b.execute("SELECT kategori FROM harcamalar WHERE magaza_sade = ? ORDER BY id DESC LIMIT 1",
                          [sade(magaza)]).fetchone() if magaza else None
        return s["kategori"] if s and s["kategori"] in KATEGORILER else None

    def benzer(self, magaza: str, tarih: str | None, saat: str | None, toplam: float | None) -> int | None:
        """Aynı fiş daha önce kaydedilmiş mi? Aynı gün, aynı tutar ve aynı saat ya da mağaza."""
        if not tarih or not toplam:
            return None
        with self._baglan() as b:
            s = b.execute("SELECT id FROM harcamalar WHERE tarih = ? AND toplam = ? AND (magaza_sade = ? OR saat = ?) LIMIT 1",
                          [tarih, kurus(toplam), sade(magaza), saat]).fetchone()
        return s["id"] if s else None

    def kullanilan_fotolar(self) -> set[str]:
        with self._baglan() as b:
            return {s[0] for s in b.execute("SELECT foto FROM harcamalar WHERE foto IS NOT NULL")}

    # --- özet -----------------------------------------------------------------
    def ozet(self, baslangic: date | None, bitis: date | None, kategori: str | None = None) -> dict:
        kosul, deger = self._filtre(baslangic, bitis, kategori)
        with self._baglan() as b:
            gunler = b.execute(f"SELECT tarih, SUM(toplam) t, COUNT(*) n FROM harcamalar WHERE {kosul} GROUP BY tarih ORDER BY tarih",
                               deger).fetchall()
            kategoriler = b.execute(f"SELECT kategori, SUM(toplam) t, COUNT(*) n FROM harcamalar WHERE {kosul} "
                                    f"GROUP BY kategori ORDER BY t DESC", deger).fetchall()
        toplam = sum(g["t"] for g in gunler)
        sonuc = {
            "toplam": tl(toplam), "adet": sum(g["n"] for g in gunler),
            "kategoriler": [{"kod": k["kategori"], "tutar": tl(k["t"]), "adet": k["n"]} for k in kategoriler],
            "haftalar": [], "aylar": [],
        }
        ilk = baslangic or (date.fromisoformat(gunler[0]["tarih"]) if gunler else None)
        son = bitis or (date.fromisoformat(gunler[-1]["tarih"]) if gunler else None)
        if ilk and son:
            tutarlar = {date.fromisoformat(g["tarih"]): g["t"] for g in gunler}
            sonuc["haftalar"] = _dilimle(tutarlar, ilk, son, _hafta_basi, lambda d: d + timedelta(days=7))
            sonuc["aylar"] = _dilimle(tutarlar, ilk, son, lambda d: d.replace(day=1),
                                      lambda d: (d + timedelta(days=32)).replace(day=1))
        return sonuc

    # --- ayarlar --------------------------------------------------------------
    def ayar(self, anahtar: str) -> str | None:
        with self._baglan() as b:
            s = b.execute("SELECT deger FROM ayarlar WHERE anahtar = ?", [anahtar]).fetchone()
        return s["deger"] if s else None

    def ayar_yaz(self, anahtar: str, deger: str) -> None:
        with self._baglan() as b:
            b.execute("INSERT INTO ayarlar VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [anahtar, deger])


def _hafta_basi(d: date) -> date:
    return d - timedelta(days=d.weekday())        # Pazartesi


def _dilimle(tutarlar: dict[date, int], ilk: date, son: date, bas, sonraki) -> list[dict]:
    """Harcama olmayan hafta/ayları da 0 olarak içeren zaman dizisi."""
    kova: dict[date, int] = {}
    for gun, t in tutarlar.items():
        kova[bas(gun)] = kova.get(bas(gun), 0) + t
    dizi, d = [], bas(ilk)
    while d <= son:
        bitis = sonraki(d) - timedelta(days=1)
        dizi.append({"baslangic": max(d, ilk).isoformat(), "bitis": min(bitis, son).isoformat(), "tutar": tl(kova.get(d, 0))})
        d = sonraki(d)
    return dizi
