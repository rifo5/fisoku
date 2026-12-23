import { kategoriCiz, zamanCiz } from "./grafik.js";
import { adetOku, adetYaz, api, el, iso, paraOku, sayi, tarih, tarihYaz, tl } from "./yardimci.js";

const $ = (id) => document.getElementById(id);
const durum = { kategoriler: {}, butce: {}, ozet: null, dilim: "haftalar", kayit: null, kuyruk: [], sira: 0, toplamSayi: 0, istek: 0 };

// --- Bildirim ---------------------------------------------------------------
let bildirimSaati;
function bildir(metin, eylemAdi, eylem) {
  clearTimeout(bildirimSaati);
  const kapat = () => $("bildirim").replaceChildren();
  $("bildirim").replaceChildren(el("div", {}, metin, eylem && el("button", { type: "button", onclick: () => { kapat(); eylem(); } }, eylemAdi)));
  bildirimSaati = setTimeout(kapat, eylem ? 8000 : 4500);
}

// --- Filtre ve ana ekran ------------------------------------------------------
const gunEkle = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
/** Ay eklerken gün taşmaz: 31 Mart - 1 ay = 28/29 Şubat. */
const ayEkle = (d, n) => new Date(d.getFullYear(), d.getMonth() + n, Math.min(d.getDate(), new Date(d.getFullYear(), d.getMonth() + n + 1, 0).getDate()));

/** Seçili dönem ve karşılaştırılacağı önceki dönem. */
function donem() {
  const b = new Date(), ayBasi = new Date(b.getFullYear(), b.getMonth(), 1);
  const gunluk = (bas, son) => { const n = Math.round((son - bas) / 864e5) + 1; return [bas, son, gunEkle(bas, -n), gunEkle(bas, -1)]; };
  let d = [];
  switch ($("donem").value) {
    case "buay": d = [ayBasi, b, ayEkle(ayBasi, -1), ayEkle(b, -1)]; break;
    case "gecenay": d = [ayEkle(ayBasi, -1), gunEkle(ayBasi, -1), ayEkle(ayBasi, -2), gunEkle(ayEkle(ayBasi, -1), -1)]; break;
    case "30": d = gunluk(gunEkle(b, -29), b); break;
    case "3ay": d = [ayEkle(ayBasi, -2), b, ayEkle(ayBasi, -5), ayEkle(b, -3)]; break;
    case "buyil": d = [new Date(b.getFullYear(), 0, 1), b, new Date(b.getFullYear() - 1, 0, 1), ayEkle(b, -12)]; break;
    case "ozel": {
      const [bas, son] = [$("tarih-bas").value, $("tarih-son").value];
      if (bas && son && bas <= son) d = gunluk(tarih(bas), tarih(son));
      else return { baslangic: bas, bitis: son };
    }
  }
  const [baslangic, bitis, oncekiBas, oncekiSon] = d.map(iso);
  return { baslangic, bitis, oncekiBas, oncekiSon };
}

const sorgu = (nesne) => new URLSearchParams(Object.entries(nesne).filter(([, v]) => v)).toString();

async function yenile() {
  const istek = ++durum.istek, d = donem(), kategori = $("kategori").value;
  const aralik = { baslangic: d.baslangic, bitis: d.bitis };
  $("grafikler").classList.add("bekliyor");
  try {
    const [ozet, hepsi, onceki, butce, liste] = await Promise.all([
      api(`/api/ozet?${sorgu({ ...aralik, kategori })}`),
      kategori ? api(`/api/ozet?${sorgu(aralik)}`) : null,
      d.oncekiBas ? api(`/api/ozet?${sorgu({ baslangic: d.oncekiBas, bitis: d.oncekiSon, kategori })}`) : null,
      api("/api/butce"),
      api(`/api/harcamalar?${sorgu({ ...aralik, kategori, ara: $("ara").value.trim() })}`),
    ]);
    if (istek !== durum.istek) return;          // bu arada filtre yeniden değişti
    Object.assign(durum, { ozet, butce });
    $("csv").href = `/api/disa-aktar.csv?${sorgu({ ...aralik, kategori })}`;
    ozetYaz(ozet, onceki);
    butceYaz();
    zamanYaz();
    kategoriCiz($("kategori-grafik"), (hepsi ?? ozet).kategoriler, durum.kategoriler, kategori, (k) => { $("kategori").value = k; yenile(); });
    listeYaz(liste);
  } catch (h) {
    if (istek === durum.istek) bildir(h.message, "Tekrar dene", yenile);
  } finally {
    if (istek === durum.istek) $("grafikler").classList.remove("bekliyor");
  }
}

function ozetYaz(ozet, onceki) {
  const parca = [el("b", {}, tl(ozet.toplam)), `, ${ozet.adet} harcama`];
  if (onceki?.toplam > 0 && ozet.toplam > 0) {
    const oran = Math.round((ozet.toplam / onceki.toplam - 1) * 100);
    parca.push(oran === 0 ? ", önceki dönemle aynı" : `, önceki döneme göre %${Math.abs(oran)} ${oran > 0 ? "fazla" : "az"}`);
  }
  $("ozet").replaceChildren(...parca);
}

function zamanYaz() {
  if (!durum.ozet) return;
  const cokUzun = durum.ozet.haftalar.length > 60;
  const dilim = cokUzun ? "aylar" : durum.dilim;
  for (const b of document.querySelectorAll("[data-dilim]")) {
    b.setAttribute("aria-pressed", String(b.dataset.dilim === dilim));
    b.disabled = cokUzun && b.dataset.dilim === "haftalar";
    b.title = b.disabled ? "Haftalık görünüm için daha kısa bir dönem seç" : "";
  }
  $("zaman-baslik").textContent = dilim === "aylar" ? "Aylık harcama" : "Haftalık harcama";
  // Bütçe bütün kategoriler içindir; tek kategori seçiliyken çizilmez
  zamanCiz($("zaman-grafik"), $("zaman-tablo"), durum.ozet[dilim], dilim, dilim === "aylar" && !$("kategori").value ? durum.butce.aylik : null);
}

function butceYaz() {
  const { aylik, harcanan, adet } = durum.butce;
  $("buay-baslik").textContent = `Bu ay (${new Date().toLocaleDateString("tr-TR", { month: "long" })})`;
  $("buay-tutar").replaceChildren(sayi(harcanan), el("small", {}, "TL"));
  const ac = (ad) => el("button", { type: "button", class: "dugme sade", onclick: butceDuzenle }, ad);
  if (!aylik) {
    $("butce-durum").replaceChildren(el("div", { class: "butce-satir" }, adet ? `${adet} harcama` : "Henüz harcama yok", ac("Aylık bütçe belirle")));
    return;
  }
  const oran = harcanan / aylik, kalan = aylik - harcanan;
  const seviye = oran > 1 ? "asti" : oran >= 0.8 ? "uyar" : "";
  const metin = oran > 1 ? ["⚠ Bütçeyi ", el("b", {}, tl(-kalan)), " aştın"] : [oran >= 0.8 ? "⚠ Az kaldı: " : "Kalan: ", el("b", {}, tl(kalan)), ` / ${tl(aylik)}`];
  $("butce-durum").replaceChildren(
    el("div", { class: `olcek ${seviye}`, role: "meter", "aria-label": "Aylık bütçenin kullanılan kısmı", "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.min(100, Math.round(oran * 100)) },
      el("i", { style: `width:${Math.min(100, oran * 100)}%` })),
    el("div", { class: "butce-satir" }, el("span", {}, ...metin), ac("Değiştir")));
}

function butceDuzenle() {
  $("butce-durum").hidden = true;
  $("butce-form").hidden = false;
  $("butce-girdi").value = durum.butce.aylik ? sayi(durum.butce.aylik) : "";
  $("butce-girdi").focus();
}
function butceKapat() {
  $("butce-form").hidden = true;
  $("butce-durum").hidden = false;
}

function listeYaz(liste) {
  const filtreli = $("ara").value.trim() || $("kategori").value || $("donem").value !== "tumu";
  if (!liste.length) {
    $("liste").replaceChildren(el("div", { class: "bos" }, el("strong", {}, filtreli ? "Bu filtreye uyan harcama yok" : "Henüz harcama yok"),
      filtreli ? "Dönemi ya da aramayı değiştirip tekrar bak." : "İlk fişini yukarıdan ekle."));
    return;
  }
  const satirlar = [];
  let gun = "";
  for (const h of liste) {
    if (h.tarih !== gun) satirlar.push(el("h3", { class: "gun" }, tarihYaz(gun = h.tarih, { day: "numeric", month: "long", year: "numeric", weekday: "long" })));
    satirlar.push(el("button", { type: "button", class: "harcama", onclick: () => kayitAc(h.id) },
      el("strong", {}, h.magaza), el("span", {}, durum.kategoriler[h.kategori]), el("span", { class: "adet" }, h.urun_sayisi ? `${h.urun_sayisi} ürün` : ""), el("b", {}, tl(h.toplam))));
  }
  $("liste").replaceChildren(...satirlar);
}

// --- Fiş okuma ----------------------------------------------------------------
async function dosyalariOku(dosyalar) {
  const uygun = [...dosyalar].filter((f) => f.type.startsWith("image/") || /\.(heic|heif)$/i.test(f.name));
  if (!uygun.length) return bildir("Bu bir fotoğraf değil. JPG, PNG ya da HEIC dosyası seç.");
  durum.kuyruk.push(...uygun);
  durum.toplamSayi += uygun.length;
  if (durum.toplamSayi === uygun.length) siradaki();
}

async function siradaki() {
  const dosya = durum.kuyruk.shift();
  if (!dosya) {
    durum.sira = durum.toplamSayi = 0;
    return;
  }
  durum.sira++;
  const adres = URL.createObjectURL(dosya);
  $("tarama-foto").src = adres;
  $("tarama-foto").onerror = () => { $("tarama-foto").removeAttribute("src"); };   // tarayıcı HEIC gösteremeyebilir
  $("okunuyor-not").textContent = durum.toplamSayi > 1 ? `${durum.sira} / ${durum.toplamSayi}` : "Genelde birkaç saniye sürer.";
  $("birak").hidden = $("ornekler").hidden = true;
  $("okunuyor").hidden = false;
  try {
    const form = new FormData();
    form.append("dosya", dosya);
    const fis = await api("/api/fis/oku", { method: "POST", body: form });
    pencereAc({ ...fis, tarih: fis.tarih ?? iso(new Date()), aciklama: "" });
  } catch (h) {
    bildir(h.message);
    siradaki();
  } finally {
    URL.revokeObjectURL(adres);
    $("okunuyor").hidden = true;
    $("birak").hidden = $("ornekler").hidden = false;
  }
}

// --- Kontrol / düzenleme penceresi ----------------------------------------------
async function kayitAc(id) {
  try {
    pencereAc(await api(`/api/harcamalar/${id}`));
  } catch (h) {
    bildir(h.message);
    yenile();
  }
}

function pencereAc(k) {
  durum.kayit = k;
  $("pencere-baslik").textContent = k.id ? "Harcamayı düzenle" : k.foto ? "Fişi kontrol et" : "Harcama ekle";
  $("sira").textContent = durum.toplamSayi > 1 && !k.id ? `${durum.sira} / ${durum.toplamSayi}` : "";
  $("pencere").classList.toggle("fotosuz", !k.foto);
  $("foto-alani").hidden = !k.foto;
  $("foto-alani").classList.remove("buyuk");
  if (k.foto) $("foto").src = `/api/foto/${k.foto}`;
  $("f-magaza").value = k.magaza ?? "";
  $("f-tarih").value = k.tarih ?? iso(new Date());
  $("f-saat").value = k.saat ?? "";
  $("f-kategori").value = k.kategori ?? "market";
  $("f-toplam").value = k.toplam ? sayi(k.toplam) : "";
  $("f-aciklama").value = k.aciklama ?? "";
  $("f-urunler").replaceChildren(...(k.urunler ?? []).map(urunSatiri));
  $("uyarilar").replaceChildren(...(k.benzer ? ["Bu fiş daha önce eklenmiş olabilir: aynı gün ve aynı tutarda bir kayıt var."] : []).concat(k.uyarilar ?? []).map((u) => el("p", {}, u)));
  $("metin-kutu").hidden = !k.metin?.length;
  $("metin-kutu").open = false;
  $("metin").textContent = (k.metin ?? []).join("\n");
  $("sil").hidden = !k.id;
  $("sil").textContent = "Sil";
  $("vazgec").textContent = durum.kuyruk.length ? "Bunu atla" : "Vazgeç";
  hataTemizle();
  dengeYaz();
  $("pencere").showModal();
  document.querySelector(".pencere-govde").scrollTop = 0;
  (k.foto ? $("kaydet") : $("f-magaza")).focus({ preventScroll: true });
}

function urunSatiri(u = { ad: "", adet: 1, tutar: "" }) {
  const satir = el("tr", {},
    el("td", {}, el("input", { value: u.ad, maxlength: 120, "aria-label": "Ürün adı", autocomplete: "off" })),
    el("td", {}, el("input", { value: adetYaz(u.adet), inputmode: "decimal", "aria-label": "Adet", autocomplete: "off" })),
    el("td", {}, el("input", { value: u.tutar === "" ? "" : sayi(u.tutar), inputmode: "decimal", "aria-label": "Tutar", autocomplete: "off" })),
    el("td", {}, el("button", { type: "button", "aria-label": "Satırı sil", title: "Satırı sil", onclick: () => { satir.remove(); dengeYaz(); } }, "✕")));
  return satir;
}

const urunHucreleri = () => [...$("f-urunler").rows].map((r) => [...r.querySelectorAll("input")]);
const urunToplami = () => Math.round(urunHucreleri().reduce((t, [, , tutar]) => t + (paraOku(tutar.value) || 0), 0) * 100) / 100;

function dengeYaz() {
  const ara = urunToplami(), toplam = paraOku($("f-toplam").value), fark = Math.round((ara - toplam) * 100) / 100;
  const urunVar = $("f-urunler").rows.length > 0;
  $("denge").classList.toggle("fark", urunVar && !!fark);
  $("denge").textContent = !urunVar || Number.isNaN(toplam) ? "" : fark === 0 ? "✓ Ürünlerin toplamı fişle aynı" : `Ürünlerin toplamı ${tl(ara)}, fark ${tl(Math.abs(fark))}`;
}

function hataTemizle() {
  $("form-hata").textContent = "";
  for (const e of document.querySelectorAll(".hatali")) e.classList.remove("hatali");
}

/** Formu okur; hatalı alan varsa işaretler ve null döndürür. */
function formuOku() {
  hataTemizle();
  let mesaj = "";
  const hata = (alan, m) => {
    alan.classList.add("hatali");
    if (!mesaj) { mesaj = m; alan.focus(); }
  };
  const magaza = $("f-magaza").value.trim(), toplam = paraOku($("f-toplam").value);
  if (!magaza) hata($("f-magaza"), "Mağaza adını yaz.");
  if (!$("f-tarih").value) hata($("f-tarih"), "Tarihi seç.");
  const urunler = [];
  for (const [ad, adet, tutar] of urunHucreleri()) {
    if (!ad.value.trim() && !tutar.value.trim()) continue;      // boş bırakılan satır
    const u = { ad: ad.value.trim(), adet: adetOku(adet.value), tutar: paraOku(tutar.value) };
    if (!u.ad) hata(ad, "Ürünün adını yaz ya da satırı sil.");
    if (Number.isNaN(u.adet)) hata(adet, "Adet sıfırdan büyük bir sayı olmalı.");
    if (Number.isNaN(u.tutar)) hata(tutar, "Tutarı 38,50 gibi yaz.");
    urunler.push(u);
  }
  if (!(toplam > 0)) hata($("f-toplam"), "Toplamı 555,52 gibi yaz.");
  $("form-hata").textContent = mesaj;
  return mesaj ? null : {
    magaza, toplam, urunler, tarih: $("f-tarih").value, saat: $("f-saat").value.slice(0, 5) || null,
    kategori: $("f-kategori").value, aciklama: $("f-aciklama").value.trim(), foto: durum.kayit.foto ?? null,
  };
}

async function kaydet(e) {
  e.preventDefault();
  const veri = formuOku();
  if (!veri) return;
  const { id } = durum.kayit;
  $("kaydet").disabled = true;
  try {
    await api(id ? `/api/harcamalar/${id}` : "/api/harcamalar", { method: id ? "PUT" : "POST", json: veri });
    $("pencere").close();
    const d = donem();
    const disarida = (d.baslangic && veri.tarih < d.baslangic) || (d.bitis && veri.tarih > d.bitis) || ($("kategori").value && $("kategori").value !== veri.kategori);
    if (disarida) bildir("Kaydedildi, ama seçili filtrenin dışında kalıyor.", "Hepsini göster", () => { $("donem").value = "tumu"; $("kategori").value = $("ara").value = ""; donemDegisti(); });
    else bildir(id ? "Değişiklik kaydedildi." : `${tl(veri.toplam)} harcamalarına eklendi.`);
    await yenile();
  } catch (h) {
    $("form-hata").textContent = h.message;
  } finally {
    $("kaydet").disabled = false;
  }
}

async function sil() {
  if ($("sil").textContent === "Sil") {
    $("sil").textContent = "Silmek için tekrar bas";
    return;
  }
  try {
    await api(`/api/harcamalar/${durum.kayit.id}`, { method: "DELETE" });
    $("pencere").close();
    bildir("Harcama silindi.");
    await yenile();
  } catch (h) {
    $("form-hata").textContent = h.message;
  }
}

// --- Olaylar --------------------------------------------------------------------
function donemDegisti() {
  const ozel = $("donem").value === "ozel";
  if (ozel && !$("tarih-bas").value) {
    const b = new Date();
    $("tarih-bas").value = iso(new Date(b.getFullYear(), b.getMonth(), 1));
    $("tarih-son").value = iso(b);
  }
  $("ozel-aralik").hidden = !ozel;
  yenile();
}

$("dosya").addEventListener("change", (e) => { dosyalariOku(e.target.files); e.target.value = ""; });
let surukleme = 0;
addEventListener("dragenter", (e) => { e.preventDefault(); surukleme++; $("birak").classList.add("ustunde"); });
addEventListener("dragleave", () => { if (--surukleme <= 0) { surukleme = 0; $("birak").classList.remove("ustunde"); } });
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", (e) => {
  e.preventDefault();
  surukleme = 0;
  $("birak").classList.remove("ustunde");
  if (!$("pencere").open && e.dataTransfer.files.length) dosyalariOku(e.dataTransfer.files);
});
addEventListener("paste", (e) => { if (!$("pencere").open && e.clipboardData.files.length) dosyalariOku(e.clipboardData.files); });

$("elle-ekle").addEventListener("click", () => pencereAc({}));
$("donem").addEventListener("change", donemDegisti);
for (const id of ["tarih-bas", "tarih-son", "kategori"]) $(id).addEventListener("change", yenile);
let aramaSaati;
$("ara").addEventListener("input", () => { clearTimeout(aramaSaati); aramaSaati = setTimeout(yenile, 200); });
for (const b of document.querySelectorAll("[data-dilim]")) b.addEventListener("click", () => { durum.dilim = b.dataset.dilim; zamanYaz(); });

$("butce-vazgec").addEventListener("click", butceKapat);
$("butce-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const metin = $("butce-girdi").value.trim(), aylik = metin ? paraOku(metin) : null;
  if (metin && !(aylik > 0)) return bildir("Bütçeyi 12.000 gibi yaz. Kaldırmak için boş bırak.");
  try {
    durum.butce = await api("/api/butce", { method: "PUT", json: { aylik } });
    butceKapat();
    butceYaz();
    zamanYaz();
  } catch (h) {
    bildir(h.message);
  }
});

$("fis-form").addEventListener("submit", kaydet);
$("fis-form").addEventListener("input", dengeYaz);
$("satir-ekle").addEventListener("click", () => { const s = urunSatiri(); $("f-urunler").append(s); s.querySelector("input").focus(); });
$("foto-dugme").addEventListener("click", () => $("foto-alani").classList.toggle("buyuk"));
$("sil").addEventListener("click", sil);
for (const id of ["kapat", "vazgec"]) $(id).addEventListener("click", () => $("pencere").close());
$("pencere").addEventListener("close", () => { if (durum.toplamSayi && !durum.kayit?.id) siradaki(); });

new ResizeObserver(() => requestAnimationFrame(zamanYaz)).observe($("zaman-grafik").parentElement);

// --- Başlangıç --------------------------------------------------------------------
(async () => {
  try {
    durum.kategoriler = await api("/api/kategoriler");
    for (const [kod, ad] of Object.entries(durum.kategoriler)) for (const id of ["kategori", "f-kategori"]) $(id).append(el("option", { value: kod }, ad));
    await yenile();
    const ornekler = await api("/api/ornekler");
    for (const o of ornekler) {
      $("ornekler").append(el("button", { type: "button", onclick: async () => {
        const veri = await (await fetch(`/ornekler/${o.dosya}`)).blob();
        dosyalariOku([new File([veri], o.dosya, { type: "image/jpeg" })]);
      } }, o.ad));
    }
    $("ornekler").hidden = !ornekler.length;
  } catch (h) {
    bildir(h.message, "Yenile", () => location.reload());
  }
})();
