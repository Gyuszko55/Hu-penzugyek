/* Pénzügyek – nyomtatható könyvek. Számítógépen a böngésző nyomtatási ablaka nyílik meg; telefonon, ahol az
   alkalmazás beágyazott böngészője nem tud nyomtatni, kész A4-es PDF töltődik le. */

const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ESC[c]);
const MONTHS = ["január", "február", "március", "április", "május", "június", "július", "augusztus", "szeptember", "október", "november", "december"];

const CSS = `
  * { box-sizing:border-box; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
  .sheet { font:9pt/1.3 Roboto, "Segoe UI", Arial, sans-serif; color:#111; background:#fff; }
  .head { display:flex; justify-content:space-between; align-items:flex-end; border-bottom:1.5pt solid #1d5c63; padding-bottom:5pt; margin-bottom:6pt; }
  .head h1 { font-size:15pt; line-height:1.2; margin:0; } .head div { text-align:right; color:#444; }
  table { border-collapse:collapse; width:100%; table-layout:fixed; }
  th { background:#e6eeef; font-weight:600; } td, th { border:.5pt solid #9aa8aa; padding:2.2pt 4pt; vertical-align:top; overflow-wrap:break-word; }
  .r { text-align:right; white-space:nowrap; font-variant-numeric:tabular-nums; }
  tr { break-inside:avoid; } tr.sum td { background:#f1f5f5; font-weight:700; } thead { display:table-header-group; }
  tr.grp td { background:#e6eeef; font-weight:700; font-size:10pt; padding-top:4pt; }
  .foot { margin-top:7pt; color:#444; font-size:8pt; }
  .wide { font-size:6.4pt; } .wide td, .wide th { padding:1.6pt 2pt; } .wide .foot { font-size:7.5pt; } .wide th.cat { font-size:5pt; padding:2pt 1pt; }`;

const day = (d, year) => `${year ? `${d.slice(0, 4)}. ` : ""}${d.slice(5, 7)}. ${d.slice(8)}.`;

export function rangeText(from, to) {
  const [y, m, d] = from.split("-").map(Number);
  const [y2, m2, d2] = to.split("-").map(Number);
  const name = (i) => MONTHS[i - 1];
  const last = new Date(y2, m2, 0).getDate();
  if (d === 1 && d2 === last && y === y2) {
    if (m === m2) return `${y}. ${name(m)}`;
    if (m === 1 && m2 === 12) return `${y}. év`;
  }
  if (from === to) return `${y}. ${name(m)} ${d}.`;
  if (y === y2 && m === m2) return `${y}. ${name(m)} ${d}–${d2}.`;
  return `${y}. ${name(m)} ${d}. – ${y === y2 ? "" : `${y2}. `}${name(m2)} ${d2}.`;
}

// Összeg: nulla helyett üres cella, kivéve ha zero.
const amount = (dec) => {
  const fmt = new Intl.NumberFormat("hu-HU", { minimumFractionDigits: dec, maximumFractionDigits: dec, useGrouping: "always" });
  return (v, zero) => {
    const text = fmt.format(Math.abs(v || 0));
    if (!/[1-9]/.test(text)) return zero ? text : "";
    return (v < 0 ? "−" : "") + text;
  };
};
const td = (v) => `<td class="r">${v}</td>`;

// A fájl neve a fejléc szövege; a fájlnévben tiltott jelek helyett kötőjel, a végén nincs pont.
const fileName = (...parts) =>
  parts.join(" – ").replace(/[\\/:*?"<>|\u0000-\u001f]+/g, "-").replace(/\s+/g, " ").trim().replace(/[. ]+$/, "");

function page(title, right, wide, table, foot, name) {
  return {
    landscape: wide,
    name,
    title,
    body: `<div class="head"><h1>${esc(title)}</h1><div>${right}</div></div>${table}<div class="foot">${foot}</div>`,
  };
}

export function cashbook(d) {
  const values = [d.opening, ...d.rows.flatMap((r) => [r.delta, r.balance])];
  const n = amount(d.currency !== "HUF" || values.some((v) => Math.round(v * 100) % 100) ? 2 : 0);
  const year = d.date_from.slice(0, 4) !== d.date_to.slice(0, 4);
  const sum = (text, a, b, c) => `<tr class="sum"><td></td><td></td><td colspan="2">${text}</td>${td(a)}${td(b)}${td(c)}</tr>`;
  const rows = d.rows
    .map((r, i) => `<tr>${td(i + 1)}<td>${day(r.date, year)}</td><td>${esc(r.partner)}</td><td>${esc(r.text)}</td>${td(n(Math.max(r.delta, 0)))}${td(n(Math.max(-r.delta, 0)))}${td(n(r.balance, true))}</tr>`)
    .join("");
  const table = `<table><colgroup><col style="width:10mm"><col style="width:${year ? 21 : 14}mm"><col style="width:40mm"><col><col style="width:23mm"><col style="width:23mm"><col style="width:25mm"></colgroup>
    <thead><tr><th>Ssz.</th><th>Dátum</th><th>Partner</th><th>Megnevezés</th><th>Bevétel</th><th>Kiadás</th><th>Egyenleg</th></tr></thead>
    <tbody>${sum("Nyitó egyenleg", "", "", n(d.opening, true))}${rows}${sum("Forgalom összesen", n(d.income, true), n(d.expense, true), "")}${sum("Záró egyenleg", "", "", n(d.closing, true))}</tbody></table>`;
  return page("Pénztárkönyv", `<b>${esc(d.account)}</b> (${esc(d.currency)})<br>${rangeText(d.date_from, d.date_to)}`, false, table,
    "Nyitó egyenleg + bevétel − kiadás = záró egyenleg. A saját számlák közti átvezetés is mozgás ezen a számlán.",
    fileName("Pénztárkönyv", `${d.account} (${d.currency})`, rangeText(d.date_from, d.date_to)));
}

export function journal(d) {
  const n = amount(d.currency === "HUF" ? 0 : 2);
  const year = d.date_from.slice(0, 4) !== d.date_to.slice(0, 4);
  const keys = [...d.accounts.flatMap((_, i) => [`a${i}T`, `a${i}K`]), "i", ...d.categories.map((_, i) => `c${i}`)];
  const line = (text, cells) => `<tr class="sum"><td></td><td></td><td>${text}</td>${cells}</tr>`;
  const side = (list) => list.map((v) => td(n(Math.max(v, 0))) + td(n(Math.max(-v, 0)))).join("") + td("").repeat(1 + d.categories.length);
  const rows = d.rows
    .map((r, i) => `<tr>${td(i + 1)}<td>${day(r.date, year)}</td><td>${r.partner ? `<b>${esc(r.partner)}</b> ` : ""}${esc(r.text)}${r.other.length ? ` [${esc(r.other.join(", "))}]` : ""}</td>${keys.map((k) => td(n(r.cells[k]))).join("")}</tr>`)
    .join("");
  const diff = d.diff.some((v) => n(v)) ? line("Árfolyam-különbözet", side(d.diff)) : "";
  const table = `<table><colgroup><col style="width:7mm"><col style="width:${year ? 15 : 10.5}mm"><col>${keys.map(() => '<col style="width:11.6mm">').join("")}</colgroup>
    <thead><tr><th rowspan="2">Ssz.</th><th rowspan="2">Dátum</th><th rowspan="2">Partner, megnevezés</th>${d.accounts.map((a) => `<th colspan="2">${esc(a)}</th>`).join("")}<th rowspan="2">Bevétel<br>K</th>${d.categories.length ? `<th colspan="${d.categories.length}">Kiadás kategóriánként (T)</th>` : ""}</tr>
    <tr>${d.accounts.map(() => "<th>T</th><th>K</th>").join("")}${d.categories.map((c) => `<th class="cat">${esc(c)}</th>`).join("")}</tr></thead>
    <tbody>${line("Nyitó egyenleg", side(d.opening))}${rows}${line("Forgalom összesen", keys.map((k) => td(n(d.totals[k], true))).join(""))}${diff}${line("Záró egyenleg", side(d.closing))}</tbody></table>`;
  const unit = d.currency === "HUF" ? "Ft" : esc(d.currency);
  const foot = `<b>Egyeztetés:</b> Tartozik összesen ${n(d.debit, true)} ${unit}, Követel összesen ${n(d.credit, true)} ${unit}, eltérés ${n(d.debit - d.credit, true)} ${unit}.
    T (Tartozik): a számlán növekedés, a kategóriánál kiadás. K (Követel): a számlán csökkenés, illetve bevétel.${d.foreign ? " A devizás tételek a tétel napján érvényes árfolyamon szerepelnek." : ""}${d.rows.some((r) => r.other.length) ? " Az „Egyéb” kiadás kategóriája a megnevezés után, szögletes zárójelben áll." : ""}${d.missing_rates.length ? ` <b>Árfolyam hiányában kimaradt: ${esc(d.missing_rates.join(", "))}.</b>` : ""}`;
  const scope = `minden számla, ${d.currency === "HUF" ? "forintban" : d.currency}`;
  return page("Naplófőkönyv", `${rangeText(d.date_from, d.date_to)}<br>${esc(scope)}`, true, table, foot,
    fileName("Naplófőkönyv", rangeText(d.date_from, d.date_to), scope));
}

// Költséghelyenként egy szakasz: összesítve kategóriánként, tételesen időrendben.
export function centers(d, detail) {
  const all = d.groups.flatMap((g) => g.rows.flatMap((r) => [r.income, r.expense]));
  const n = amount(d.currency !== "HUF" || all.some((v) => Math.round(v * 100) % 100) ? 2 : 0);
  const year = d.date_from.slice(0, 4) !== d.date_to.slice(0, 4);
  const nameOf = (g) => g.name || "Költséghely nélkül";
  const money = (x, zero) => td(n(x.income, zero)) + td(n(x.expense, zero)) + td(n(x.income - x.expense, zero));
  const sum = (text, x) => `<tr class="sum"><td colspan="${detail ? 3 : 2}">${text}</td>${detail ? td(n(x.income, true)) + td(n(x.expense, true)) : money(x, true)}</tr>`;
  const section = (g) => {
    const lines = detail
      ? g.rows.map((r) => `<tr><td>${day(r.date, year)}</td><td>${esc(r.partner)}</td><td>${esc([r.category, r.note].filter(Boolean).join(" – "))}</td>${td(n(r.income))}${td(n(r.expense))}</tr>`)
      : g.categories.map((c) => `<tr><td>${esc(c.name || "kategória nélkül")}</td>${td(c.count)}${money(c)}</tr>`);
    return `${d.single ? "" : `<tr class="grp"><td colspan="5">${esc(nameOf(g))}</td></tr>`}${lines.join("")}${d.single ? "" : sum(`${esc(nameOf(g))} összesen`, g)}`;
  };
  const cols = detail ? [year ? 21 : 14, 42, 0, 25, 25] : [0, 14, 27, 27, 27];
  const heads = detail ? ["Dátum", "Partner", "Kategória, megjegyzés", "Bevétel", "Kiadás"] : ["Kategória", "Tétel", "Bevétel", "Kiadás", "Különbözet"];
  const table = `<table><colgroup>${cols.map((w) => `<col${w ? ` style="width:${w}mm"` : ""}>`).join("")}</colgroup>
    <thead><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
    <tbody>${d.groups.map(section).join("")}${sum("Mindösszesen", d)}</tbody></table>`;
  const scope = d.single ? nameOf(d.groups[0]) : "minden költséghely";
  const kind = detail ? "tételes" : "összesítő";
  const unit = d.currency === "HUF" ? "Ft" : esc(d.currency);
  const foot = `Bevétel − kiadás = ${n(d.income - d.expense, true)} ${unit}. A több költséghelyre osztott bizonylat mindegyiknél a saját részével szerepel. A saját számlák közti átvezetés nincs benne.${
    d.foreign ? " A devizás tételek a tétel napján érvényes árfolyamon szerepelnek." : ""}${d.missing_rates.length ? ` <b>Árfolyam hiányában kimaradt: ${esc(d.missing_rates.join(", "))}.</b>` : ""}`;
  return page("Költséghely-kimutatás", `<b>${esc(scope)}</b> (${kind}, ${esc(d.currency)})<br>${rangeText(d.date_from, d.date_to)}`, false, table, foot,
    fileName("Költséghely-kimutatás", scope, kind, rangeText(d.date_from, d.date_to)));
}

const documentOf = (p) => `<!doctype html><html lang="hu"><head><meta charset="utf-8"><title>${esc(p.name)}</title><style>
  @page { size:A4 ${p.landscape ? "landscape" : "portrait"}; margin:${p.landscape ? "9mm 8mm 11mm" : "14mm 12mm"}; @bottom-right { content:counter(page) " / " counter(pages); font:8pt Arial, sans-serif; } }
  body { margin:0; }${CSS}</style></head><body><div class="sheet ${p.landscape ? "wide" : ""}">${p.body}</div></body></html>`;

// Ahol a nyomtatási ablak nem használható: a Home Assistant alkalmazásban és általában telefonon, tableten.
export function needsPdf() {
  return Boolean(window.externalApp || (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.externalBus)) ||
    /Android|iPhone|iPad|iPod|Mobile|Home Assistant\//i.test(navigator.userAgent) || matchMedia("(pointer: coarse)").matches;
}

function frame(html, style) {
  const f = document.createElement("iframe");
  f.setAttribute("aria-hidden", "true");
  Object.assign(f.style, { position: "fixed", border: "0", ...style });
  document.body.appendChild(f);
  f.contentDocument.open();
  f.contentDocument.write(html);
  f.contentDocument.close();
  return f;
}

let printing = null;
export async function print(p) {
  if (printing) printing.remove();
  printing = frame(documentOf(p), { right: "0", bottom: "0", width: "0", height: "0" });
  await new Promise((ok) => setTimeout(ok, 300));
  // „Mentés PDF-ként” esetén a böngésző a lap címét ajánlja fel fájlnévnek: a nyomtatás idejére ez a fejléc szövege.
  const old = document.title;
  const back = () => {
    if (document.title === p.name) document.title = old;
  };
  printing.contentWindow.addEventListener("afterprint", back, { once: true });
  setTimeout(back, 60000);
  document.title = p.name;
  printing.contentWindow.focus();
  printing.contentWindow.print();
}

// Az oldalak képként kerülnek a PDF-be: így azonosak a nyomtatott lappal, és a betűkészletet sem kell beágyazni.
// A táblázat sorhatáron törik, a fejléce minden oldalon megismétlődik.
export async function pdf(p) {
  const [W, H] = p.landscape ? [1123, 794] : [794, 1123]; // A4, 96 dpi
  const M = p.landscape ? 32 : 45; // margó
  const FOOT = 14; // az oldalszám helye
  const SCALE = p.landscape ? 2.5 : 2;
  const width = W - 2 * M;
  const room = H - 2 * M - FOOT;
  const f = frame(documentOf(p), { left: "-9999px", top: "0", width: `${width}px`, height: `${H}px`, visibility: "hidden" });
  try {
    await new Promise((ok) => setTimeout(ok, 100));
    const doc = f.contentDocument;
    const sheet = doc.querySelector(".sheet");
    const [head, table, foot] = sheet.children;
    const rows = [...table.tBodies[0].rows];
    const heights = rows.map((r) => r.getBoundingClientRect().height);
    const top = table.getBoundingClientRect().top - sheet.getBoundingClientRect().top;
    const header = table.tHead.getBoundingClientRect().height;
    const tail = sheet.getBoundingClientRect().bottom - table.getBoundingClientRect().bottom + 2;
    const pages = [[]];
    let y = top + header + 1;
    heights.forEach((h, i) => {
      if (y + h + (i === rows.length - 1 ? tail : 0) > room && pages[pages.length - 1].length) {
        pages.push([]);
        y = header + 1;
      }
      pages[pages.length - 1].push(i);
      y += h;
    });
    const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(W * SCALE), height: Math.round(H * SCALE) });
    const c = canvas.getContext("2d");
    const images = [];
    for (const [n, list] of pages.entries()) {
      const part = sheet.cloneNode(false);
      part.style.width = `${width}px`;
      const style = doc.createElement("style");
      style.textContent = CSS;
      part.appendChild(style);
      if (!n) part.appendChild(head.cloneNode(true));
      const copy = table.cloneNode(false);
      copy.append(table.querySelector("colgroup").cloneNode(true), table.tHead.cloneNode(true));
      const body = doc.createElement("tbody");
      list.forEach((i) => body.appendChild(rows[i].cloneNode(true)));
      copy.appendChild(body);
      part.appendChild(copy);
      if (n === pages.length - 1) part.appendChild(foot.cloneNode(true));
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${canvas.width}" height="${canvas.height}" viewBox="0 0 ${W} ${H}"><foreignObject x="${M}" y="${M}" width="${width}" height="${H - 2 * M}">${new XMLSerializer().serializeToString(part)}</foreignObject></svg>`;
      const image = new Image();
      image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
      await image.decode();
      c.fillStyle = "#fff";
      c.fillRect(0, 0, canvas.width, canvas.height);
      c.drawImage(image, 0, 0, canvas.width, canvas.height);
      c.fillStyle = "#444";
      c.font = `${11 * SCALE}px Roboto, Arial, sans-serif`;
      c.textAlign = "right";
      c.fillText(`${n + 1} / ${pages.length}`, (W - M) * SCALE, (H - M) * SCALE);
      const blob = await new Promise((ok) => canvas.toBlob(ok, "image/jpeg", 0.9));
      if (!blob) throw new Error("A PDF oldala nem készült el.");
      images.push(new Uint8Array(await blob.arrayBuffer()));
    }
    return { blob: jpegPdf(images, canvas.width, canvas.height, p.landscape ? [842, 595] : [595, 842]), pages: pages.length };
  } finally {
    f.remove();
  }
}

export function save(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${name}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

// Legegyszerűbb PDF: oldalanként egy JPEG a teljes lapon.
function jpegPdf(images, w, h, [pw, ph]) {
  const enc = new TextEncoder();
  const parts = [];
  const offsets = [];
  let length = 0;
  const put = (d) => {
    const b = typeof d === "string" ? enc.encode(d) : d;
    parts.push(b);
    length += b.length;
  };
  const obj = (n, ...content) => {
    offsets[n] = length;
    put(`${n} 0 obj\n`);
    content.forEach(put);
    put("\nendobj\n");
  };
  const id = (i) => 3 + i * 3;
  put("%PDF-1.4\n%âãÏÓ\n");
  obj(1, "<< /Type /Catalog /Pages 2 0 R >>");
  obj(2, `<< /Type /Pages /Count ${images.length} /Kids [${images.map((_, i) => `${id(i)} 0 R`).join(" ")}] >>`);
  images.forEach((jpg, i) => {
    const n = id(i);
    const draw = `q ${pw} 0 0 ${ph} 0 0 cm /Im0 Do Q`;
    obj(n, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pw} ${ph}] /Resources << /XObject << /Im0 ${n + 2} 0 R >> >> /Contents ${n + 1} 0 R >>`);
    obj(n + 1, `<< /Length ${draw.length} >>\nstream\n${draw}\nendstream`);
    obj(n + 2, `<< /Type /XObject /Subtype /Image /Width ${w} /Height ${h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpg.length} >>\nstream\n`, jpg, "\nendstream");
  });
  const count = 3 + images.length * 3;
  const xref = length;
  put(`xref\n0 ${count}\n0000000000 65535 f \n${offsets.slice(1).map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("")}`);
  put(`trailer\n<< /Size ${count} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
  return new Blob(parts, { type: "application/pdf" });
}
