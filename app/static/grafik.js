// Zaman sütunları ve kategori çubukları. Harici kütüphane yok, düz SVG/HTML.
import { el, sayi, tarihYaz, tl } from "./yardimci.js";

const ipucu = document.getElementById("ipucu");

function ipucuGoster(x, y, deger, ...satirlar) {
  ipucu.replaceChildren(el("b", {}, deger), ...satirlar.filter(Boolean).map((s) => el("div", {}, s)));
  ipucu.classList.add("acik");
  const { width: w, height: h } = ipucu.getBoundingClientRect();
  ipucu.style.left = `${Math.max(8, Math.min(x - w / 2, innerWidth - w - 8))}px`;
  ipucu.style.top = `${y - h - 12 < 8 ? y + 16 : y - h - 12}px`;
}
const ipucuGizle = () => ipucu.classList.remove("acik");
addEventListener("scroll", ipucuGizle, { passive: true, capture: true });

/** 0'dan başlayan, yuvarlak aralıklı eksen değerleri. */
export function eksen(enBuyuk) {
  if (!(enBuyuk > 0)) return [0, 100];
  const ham = enBuyuk / 4, us = 10 ** Math.floor(Math.log10(ham));
  const adim = [1, 2, 2.5, 5, 10].map((k) => k * us).find((a) => a >= ham);
  return Array.from({ length: Math.ceil(enBuyuk / adim - 1e-9) + 1 }, (_, i) => i * adim);
}

const aralikAdi = (d, dilim) => {
  if (dilim === "aylar") return tarihYaz(d.baslangic, { month: "long", year: "numeric" });
  return d.baslangic === d.bitis ? tarihYaz(d.baslangic) : `${tarihYaz(d.baslangic, { day: "numeric", month: "short" })} - ${tarihYaz(d.bitis, { day: "numeric", month: "short", year: "numeric" })}`;
};

/** Haftalık/aylık harcama sütunları. sinir: aylık bütçe (yalnızca aylık görünümde). */
export function zamanCiz(kap, tabloKap, dizi, dilim, sinir) {
  const adlar = dizi.map((d) => aralikAdi(d, dilim));
  tabloKap.replaceChildren(el("table", {}, el("tbody", {}, dizi.map((d, i) => el("tr", {}, el("th", { scope: "row" }, adlar[i]), el("td", {}, tl(d.tutar)))),
    sinir && el("tr", {}, el("th", { scope: "row" }, "Aylık bütçe"), el("td", {}, tl(sinir))))));
  ipucuGizle();
  if (!dizi.some((d) => d.tutar > 0)) {
    kap.replaceChildren(el("div", { class: "bos" }, el("strong", {}, "Bu dönemde harcama yok"), "Fiş ekledikçe burada görünecek."));
    return;
  }
  const W = Math.max(280, kap.clientWidth), H = 250, sol = 54, sag = 6, ust = 26, alt = 28;
  const cizgiler = eksen(Math.max(...dizi.map((d) => d.tutar), sinir || 0)), tepe = cizgiler.at(-1);
  const y = (v) => ust + (H - ust - alt) * (1 - v / tepe);
  const bant = (W - sol - sag) / dizi.length, en = Math.max(2, Math.min(24, bant - 2, bant * 0.62));
  const kisa = (v) => (tepe >= 10000 && v ? `${(v / 1000).toLocaleString("tr-TR")} bin` : v.toLocaleString("tr-TR"));
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "group", "aria-label": dilim === "aylar" ? "Aylık harcama grafiği" : "Haftalık harcama grafiği" });

  for (const v of cizgiler) {
    svg.append(el("line", { class: v ? "izgara" : "taban", x1: sol, x2: W - sag, y1: y(v), y2: y(v) }),
      el("text", { x: sol - 10, y: y(v) + 4, "text-anchor": "end" }, kisa(v)));
  }
  const enYuksek = dizi.reduce((m, d, i) => (d.tutar > dizi[m].tutar ? i : m), 0);
  const cokYil = dizi[0].baslangic.slice(0, 4) !== dizi.at(-1).baslangic.slice(0, 4);
  const atla = Math.ceil((dilim === "aylar" && !cokYil ? 44 : 54) / bant);       // etiketler üst üste binmesin
  dizi.forEach((d, i) => {
    const x = sol + bant * i + (bant - en) / 2, ty = y(d.tutar), r = Math.min(4, en / 2, y(0) - ty), orta = x + en / 2;
    const goster = (e) => {
      const k = e.currentTarget.querySelector(".sutun").getBoundingClientRect();
      ipucuGoster(e.type === "pointermove" ? e.clientX : k.x + k.width / 2, e.type === "pointermove" ? e.clientY : k.y, tl(d.tutar), adlar[i],
        sinir && `Bütçe: ${tl(sinir)}`);
    };
    svg.append(el("g", { tabindex: 0, role: "img", "aria-label": `${adlar[i]}: ${tl(d.tutar)}`, onpointermove: goster, onpointerleave: ipucuGizle, onfocus: goster, onblur: ipucuGizle },
      el("rect", { class: "bant", x: sol + bant * i, y: ust, width: bant, height: H - ust - alt }),
      el("path", { class: "sutun", d: d.tutar > 0 ? `M${x} ${y(0)}V${ty + r}q0 ${-r} ${r} ${-r}h${en - 2 * r}q${r} 0 ${r} ${r}V${y(0)}z` : `M${x} ${y(0)}h${en}` })));
    if (i === enYuksek) svg.append(el("text", { class: "deger", x: Math.max(sol + 34, Math.min(orta, W - sag - 34)), y: ty - 8, "text-anchor": "middle" }, sayi(d.tutar)));
    if ((dizi.length - 1 - i) % atla === 0) {
      svg.append(el("text", { x: orta, y: H - 8, "text-anchor": "middle" }, tarihYaz(d.baslangic, dilim === "aylar" ? { month: "short", year: cokYil ? "2-digit" : undefined } : { day: "numeric", month: "short" })));
    }
  });
  if (sinir) {
    svg.append(el("line", { class: "sinir", x1: sol, x2: W - sag, y1: y(sinir), y2: y(sinir) }),
      el("text", { x: sol + 6, y: y(sinir) - 6 }, `Bütçe ${sayi(sinir)}`));
  }
  kap.replaceChildren(svg);
}

/** Büyükten küçüğe kategori çubukları. Tıklanan kategori bütün sayfayı filtreler. */
export function kategoriCiz(kap, kategoriler, adlar, secili, sec) {
  if (!kategoriler.length) {
    kap.replaceChildren(el("div", { class: "bos" }, "Kategoriler ilk harcamadan sonra görünür."));
    return;
  }
  const toplam = kategoriler.reduce((t, k) => t + k.tutar, 0), enBuyuk = kategoriler[0].tutar;
  kap.replaceChildren(...kategoriler.map((k) => el("button", {
    type: "button", class: `kat${secili && secili !== k.kod ? " sonuk" : ""}`, "aria-pressed": String(secili === k.kod),
    title: `${k.adet} harcama`, onclick: () => sec(secili === k.kod ? "" : k.kod),
  }, el("span", {}, adlar[k.kod]), el("b", {}, tl(k.tutar), el("small", {}, `%${Math.round((100 * k.tutar) / toplam)}`)), el("i", { style: `width:${(100 * k.tutar) / enBuyuk}%` }))));
}
