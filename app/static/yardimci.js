// Biçimlendirme, sayı okuma ve güvenli DOM kurma yardımcıları.

const paraBicim = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const adetBicim = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 3 });
export const sayi = (n) => paraBicim.format(n);
export const adetYaz = (n) => adetBicim.format(n);
export const tl = (n) => `${sayi(n)} TL`;

/** "1.269,00", "1269.00", "38,5 TL" -> sayı; okunamazsa NaN. */
export function paraOku(metin) {
  let s = String(metin).replace(/\s|TL|₺/gi, "").replace("−", "-");
  if (s.includes(",")) s = s.replace(/\./g, "").replace(",", ".");
  else if (/^-?\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, "");
  return /^-?\d+(\.\d+)?$/.test(s) ? Math.round(Number(s) * 100) / 100 : NaN;
}

/** Adette nokta her zaman ondalıktır: "0.845" sekiz yüz kırk beş değildir. */
export function adetOku(metin) {
  const s = String(metin).trim().replace(",", ".");
  return /^\d+(\.\d+)?$/.test(s) && Number(s) > 0 ? Number(s) : NaN;
}

// Tarihler yerel saatle kurulur; toISOString() gece yarısı civarında günü kaydırır.
export const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const tarih = (s) => new Date(`${s}T00:00:00`);
export const tarihYaz = (s, secenek = { day: "numeric", month: "long", year: "numeric" }) => tarih(s).toLocaleDateString("tr-TR", secenek);

/** el("p", {class: "x", onclick: f}, "metin", çocuk) — metinler her zaman textContent olarak eklenir. */
export function el(ad, ozellik = {}, ...cocuklar) {
  const svg = ["svg", "g", "path", "line", "rect", "text"].includes(ad);
  const e = svg ? document.createElementNS("http://www.w3.org/2000/svg", ad) : document.createElement(ad);
  for (const [k, v] of Object.entries(ozellik)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "value") e.value = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...cocuklar.flat().filter((c) => c != null && c !== false));
  return e;
}

export async function api(yol, secenek = {}) {
  if (secenek.json !== undefined) {
    secenek = { ...secenek, body: JSON.stringify(secenek.json), headers: { "Content-Type": "application/json" } };
  }
  let yanit;
  try {
    yanit = await fetch(yol, secenek);
  } catch {
    throw new Error("Uygulamaya ulaşılamıyor. FişOku penceresi açık mı?");
  }
  if (yanit.status === 204) return null;
  const veri = await yanit.json().catch(() => null);
  if (!yanit.ok) throw new Error(veri?.detail ?? "Beklenmeyen bir hata oluştu. Tekrar dene.");
  return veri;
}
