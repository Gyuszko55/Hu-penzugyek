/* Pénzügyek – Home Assistant oldalsáv-panel (build nélküli, önálló modul). */

const DOMAIN = "hu_penzugyek";

const KIND = { expense: "Kiadás", income: "Bevétel", transfer: "Átvezetés" };
const FREQ = {
  once: "Egyszeri",
  daily: "Naponta",
  weekly: "Hetente",
  monthly: "Havonta",
  yearly: "Évente",
};
const FREQ_EVERY = { daily: "naponta", weekly: "hetente", monthly: "havonta", yearly: "évente" };
const ACC_TYPE = {
  bank: "Bankszámla",
  cash: "Készpénz",
  card: "Kártya",
  credit: "Hitelkártya",
  savings: "Megtakarítás",
  other: "Egyéb",
};
const GROUP = {
  category_top: "Főkategória",
  category: "Kategória",
  cost_center: "Költséghely",
  partner: "Partner",
  location: "Hely",
  account: "Számla",
  month: "Hónap",
};
const MASTER = {
  accounts: "Számlák",
  partners: "Partnerek",
  cost_centers: "Költséghelyek",
  categories: "Kategóriák",
  locations: "Helyek",
};
const VIEWS = {
  overview: "Számlák",
  tx: "Bizonylatok",
  sched: "Ütemezett",
  budget: "Költségvetés",
  reports: "Kimutatások",
  wealth: "Vagyon",
  master: "Törzsadatok",
};
// A nyitóképernyő csempéi: nézet, cím, alcím.
const HOME_TILES = [
  ["tx", "Bizonylatok", "Bevételek, kiadások, átvezetések"],
  ["overview", "Számlák", "Bank, készpénz, kártyák"],
  ["reports", "Kimutatások", "Elemzések, diagramok"],
  ["budget", "Költségvetés", "Keretek, megtakarítási célok"],
  ["sched", "Ütemezések", "Esedékes tételek, cash-flow"],
  ["wealth", "Vagyon", "Eszközök, kötelezettségek"],
  ["master", "Törzsadatok", "Beállítások, importálás, mentés"],
];
// A nyitókép háttere (lebegő bankjegyek); a panel mellől töltődik be, a panel változatával együtt frissül.
const HOME_BG = (() => {
  try {
    const url = new URL("./hatter.jpg", import.meta.url);
    url.search = new URL(import.meta.url).search;
    return url.href;
  } catch (err) {
    return "";
  }
})();
// A fejléc ikonjai (a név a fejlécben és súgószövegként).
const ICONS = {
  overview: '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18M7 15h4"/>',
  tx: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>',
  sched: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8 3v4M16 3v4"/>',
  budget: '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5V12l6 6"/>',
  wealth: '<path d="M3 11l9-7 9 7M5 10v10h14V10M10 20v-6h4v6"/>',
  reports: '<path d="M3 20h19M6 20v-8M11 20V5M16 20v-6M21 20V9"/>',
  master: '<path d="M4 7h16M4 12h16M4 17h16"/>',
};
// Az űrlap ikonjai: mínusz (törlés), plusz (új), megosztás (több tételsor), számológép.
const IB = {
  minus: '<path d="M6 12h12"/>',
  plus: '<path d="M12 6v12M6 12h12"/>',
  split: '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="M8.2 10.8l7.6-4.4M8.2 13.2l7.6 4.4"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  copy: '<rect x="9" y="9" width="11" height="12" rx="2"/><path d="M15 9V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h3"/>',
  calc: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01"/>',
};
// A Rezsikövető közműfajtáihoz tartozó szavak (ékezet nélkül): ezekről ismerhető fel a saját ütemezés.
// Egy feltöltött fájl legfeljebb ekkora lehet: base64-ben egy websocket-üzenetbe kell férnie (4 MiB).
const MAX_UPLOAD = 2500000;
const WEALTH_KIND = {
  real_estate: "Ingatlan", vehicle: "Jármű", investment: "Befektetés", valuable: "Értéktárgy", other: "Egyéb",
  mortgage: "Lakáshitel", loan: "Kölcsön", debt: "Tartozás",
};
// Az időszakválasztó gyors gombjai: rövid felirat, teljes név és hossz (nap vagy hónap) a mai nappal bezárólag.
const QUICK = {
  "7d": { short: "7 N", label: "Utolsó 7 nap", span: ["d", 7] },
  "30d": { short: "30 N", label: "Utolsó 30 nap", span: ["d", 30] },
  "12w": { short: "12 H", label: "Utolsó 12 hét", span: ["d", 84] },
  "6m": { short: "6 hó", label: "Utolsó 6 hónap", span: ["m", 6] },
  "1y": { short: "1 É", label: "Utolsó 1 év", span: ["m", 12] },
};
const UNIT = { day: "Ma", week: "Ez a hét", month: "Ez a hónap", year: "Ez az év" };
// A számlagrafikon korábban mentett időszakai az új gombokra fordítva.
const OLD_PERIOD = { "1w": "7d", "1m": "30d", "1y": "1y", "5y": "1y" };
// A Kimutatások nézetei; az első nyílik meg.
const REP_MODE = { month: "Havi körkép", statement: "Jelentés", drill: "Kategóriák lefúrása", group: "Csoportosítás" };
const MONTHS = ["január", "február", "március", "április", "május", "június", "július", "augusztus", "szeptember", "október", "november", "december"];
const IN_MONTH = ["Januárban", "Februárban", "Márciusban", "Áprilisban", "Májusban", "Júniusban", "Júliusban", "Augusztusban", "Szeptemberben", "Októberben", "Novemberben", "Decemberben"];
const MONTH_SHORT = ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.", "nov.", "dec."];
const NONE = "(nincs megadva)";
// Az ütemezéseknél és a Rezsikövető fizetendőinél ennyi napra előre látszanak a tételek (a lejártak mindig).
const HORIZON_DAYS = 30;
// Miből számolta a Rezsikövető a még meg nem érkezett számlát.
const BASIS = { meres: "mérésből", diktalas: "diktálásból", atalany: "átalányból", fix: "ütemezés szerint", elszamolas: "éves elszámolás" };
// Fizetési állapot a Financisto szerint; a listában a sor bal szélén színes sáv jelzi.
// A bizonylatok szűrői; az üres érték a kikapcsolt szűrő.
const FILTERS = { account_id: "Számla", kind: "Típus", category_id: "Kategória", partner_id: "Partner", cost_center_id: "Költséghely", location_id: "Hely", currency: "Pénznem", status: "Állapot", split: "Felosztás" };
const FILTER_KIND = { expense: "Kiadás", income: "Bevétel", transfer: "Átvezetés", no_transfer: "Átvezetés nélkül" };
const FILTER_SPLIT = { yes: "Csak felosztott", no: "Csak fel nem osztott" };
const noFilters = () => ({ date_from: "", date_to: "", ...Object.fromEntries(Object.keys(FILTERS).map((k) => [k, ""])) });

const STATUS = {
  UR: "○ Nem egyeztetett",
  PN: "… Függőben",
  CL: "✓ Elszámolva",
  RC: "✓✓ Egyeztetve",
};

const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ESC[c]);
const pad = (n) => String(n).padStart(2, "0");
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const today = () => iso(new Date());
const num = (s) => parseFloat(String(s ?? "").replace(/\s/g, "").replace(",", ".")) || 0;
// Kereséshez: kisbetűs, ékezet nélküli alak; a kategória útvonalából az utolsó szint neve.
const plain = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
const leafName = (s) => String(s || "").split(" › ").pop();
// Az utalvány forrása: most kapott, sehol fel nem vett utalvány (számla helyett).
const NEW_VOUCHER = "uj";
const idOrNull = (v) => (v ? Number(v) : null);
const nowTime = () => {
  const d = new Date();
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

function periodRange(period) {
  const now = new Date();
  const y = now.getFullYear();
  const m = now.getMonth();
  switch (period) {
    case "last_month":
      return [iso(new Date(y, m - 1, 1)), iso(new Date(y, m, 0))];
    case "last_12":
      return [iso(new Date(y, m - 11, 1)), iso(new Date(y, m + 1, 0))];
    case "this_year":
      return [`${y}-01-01`, `${y}-12-31`];
    case "last_year":
      return [`${y - 1}-01-01`, `${y - 1}-12-31`];
    default:
      return [iso(new Date(y, m, 1)), iso(new Date(y, m + 1, 0))];
  }
}

const STYLE = `
  /* A panel mindig a telefon értesítési és navigációs sávja között marad: a két sáv helyét egyszer, itt hagyjuk ki.
     Ha a Home Assistant kerete már kihagyta (.framed), akkor csak a magasságból vonjuk le. */
  :host { --hp-top:var(--safe-area-inset-top, env(safe-area-inset-top, 0px)); --hp-bottom:var(--safe-area-inset-bottom, env(safe-area-inset-bottom, 0px));
    display:block; box-sizing:border-box; height:100vh; height:100dvh; padding:var(--hp-top) 0 var(--hp-bottom); background:var(--primary-background-color);
    color:var(--primary-text-color);
    font-family:var(--paper-font-body1_-_font-family, Roboto, "Segoe UI", sans-serif); font-size:15px; }
  :host(.framed) { padding:0; height:calc(100vh - var(--hp-top) - var(--hp-bottom)); height:calc(100dvh - var(--hp-top) - var(--hp-bottom)); }
  * { box-sizing:border-box; }
  /* A fejléc, a fülek és az alsó műveletsáv rögzített; csak a középső rész gördül. */
  #content { height:100%; overflow:hidden; display:flex; flex-direction:column; }
  .page { flex:1 1 auto; min-height:0; overflow:auto; -webkit-overflow-scrolling:touch; }
  /* Ahol nincs alsó sáv, a lista vége kapja a kézi ráhagyást. */
  .page:last-child main, .page:not(:has(+ .tbar)) main { padding-bottom:calc(12px + var(--hp-gap, 0px)); }
  .top { display:flex; align-items:center; gap:8px; padding:8px 12px; position:sticky; top:0; z-index:2;
    background:var(--app-header-background-color, var(--primary-color));
    color:var(--app-header-text-color, #fff); }
  .top h1 { font-size:20px; font-weight:400; margin:0; flex:1; }
  .top .gohome { margin-left:auto; }
  .top .gohome svg { width:26px; height:26px; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; display:block; }
  /* Nyitóképernyő: meleg sárgás-barnás átmenet, borostyán keret, lebegő bankjegyek, fölöttük áttetsző csempék. */
  .home { --h-ink:#3b2508; --h-sub:#6b4a1c; --h-amber:#ffbf00; --h-tile:255,248,228; position:relative; flex:1 1 auto; min-height:0; overflow:auto;
    background:linear-gradient(160deg,#fff3cf 0%,#f6d891 38%,#dca552 72%,#a9702c 100%); color:var(--h-ink);
    padding:12px 12px calc(12px + var(--hp-gap, 0px)); }
  :host(.dark) .home { --h-ink:#ffe9b8; --h-sub:#e0bd7c; --h-tile:46,31,12; background:linear-gradient(160deg,#2a1c0c 0%,#4a3012 45%,#6e4516 80%,#8a5a1c 100%); }
  /* A háttérkép a teljes lapot kitölti; fölötte halvány meleg fátyol, hogy a szöveg olvasható maradjon. */
  .notes { position:absolute; inset:0; pointer-events:none; background-size:cover; background-position:center; }
  .notes::after { content:""; position:absolute; inset:0; background:linear-gradient(160deg,rgba(255,236,180,.30) 0%,rgba(214,150,60,.28) 100%); }
  :host(.dark) .notes::after { background:linear-gradient(160deg,rgba(30,18,4,.55) 0%,rgba(70,40,8,.55) 100%); }
  .hmenu { position:absolute; left:24px; top:22px; z-index:2; color:var(--h-ink); background:none; border:0; font-size:22px; padding:8px; cursor:pointer; }
  .hframe { position:relative; z-index:1; max-width:640px; margin:0 auto; padding:18px 14px 14px; border:2px solid var(--h-amber); border-radius:22px;
    background:rgba(var(--h-tile),.18); box-shadow:0 6px 24px rgba(40,22,0,.35); text-align:center; }
  .hlogo { width:46px; height:46px; fill:none; stroke:#b8770a; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round; }
  :host(.dark) .hlogo { stroke:var(--h-amber); }
  .hframe h1 { margin:2px 0 0; font-size:30px; font-weight:700; letter-spacing:.2px; }
  .hsub { color:var(--h-ink); font-size:15px; margin:2px 0 10px; }
  .hframe h1, .hsub, .hfoot, .hmenu { text-shadow:0 0 5px rgba(var(--h-tile),1), 0 0 10px rgba(var(--h-tile),.9), 0 0 2px rgba(var(--h-tile),1); }
  .hpill { display:inline-block; border:1px solid var(--h-amber); border-radius:999px; padding:6px 14px; margin:0 0 14px; font:inherit; font-size:14px; color:var(--h-ink);
    background:rgba(var(--h-tile),.5); -webkit-backdrop-filter:blur(3px); backdrop-filter:blur(3px); cursor:pointer; }
  .tiles { display:grid; grid-template-columns:1fr 1fr; gap:10px; text-align:left; }
  .tile { position:relative; display:flex; flex-direction:column; gap:2px; min-height:104px; padding:12px; border:1.5px solid var(--h-amber); border-radius:16px; font:inherit; color:var(--h-ink);
    background:rgba(var(--h-tile),.5); -webkit-backdrop-filter:blur(3px); backdrop-filter:blur(3px); cursor:pointer; text-align:left; }
  .tile:last-child:nth-child(odd) { grid-column:1 / -1; min-height:0; }
  .tile:active { background:rgba(var(--h-tile),.75); }
  .tile svg { width:28px; height:28px; fill:none; stroke:currentColor; stroke-width:1.9; stroke-linecap:round; stroke-linejoin:round; margin-bottom:6px; }
  .tile .tt { font-size:18px; font-weight:700; } .tile .ts { font-size:13px; color:var(--h-sub); line-height:1.25; }
  .hbadge { position:absolute; right:10px; top:10px; min-width:22px; height:22px; padding:0 6px; border-radius:11px; background:#c62828; color:#fff; font-size:13px; font-weight:700; line-height:22px; text-align:center; }
  .hfoot { margin-top:12px; font-size:12px; color:var(--h-ink); }
  nav { display:flex; overflow-x:auto; background:var(--card-background-color);
    border-bottom:1px solid var(--divider-color); position:sticky; top:52px; z-index:2; }
  nav button { flex:1 1 0; padding:10px 0 8px; border:0; background:none; color:var(--secondary-text-color);
    font:inherit; cursor:pointer; border-bottom:3px solid transparent; display:flex; justify-content:center; }
  nav svg { width:26px; height:26px; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
  .frow { display:flex; align-items:flex-end; gap:2px; border-bottom:1px solid var(--divider-color); padding:4px 0 2px; }
  .flabel { font-size:12.5px; color:var(--secondary-text-color); }
  .frow select, .frow input[type=text] { border:0; background:transparent; padding:5px 0; font-size:16px; border-radius:0; }
  .fval { padding:5px 0; font-size:16px; }
  .ib { flex:0 0 auto; width:40px; height:40px; border-radius:50%; border:0; background:none; cursor:pointer;
    display:flex; align-items:center; justify-content:center; color:var(--secondary-text-color); padding:0; }
  .ib svg { width:26px; height:26px; fill:none; stroke:currentColor; stroke-width:2.6; stroke-linecap:round; stroke-linejoin:round; }
  .ib.minus { color:var(--error-color, #db4437); }
  .ib.plus { color:var(--success-color, #43a047); }
  .ib.split { color:var(--primary-color); }
  .ib.split.on { background:var(--primary-color); color:#fff; }
  .vch[hidden] { display:none; }
  .vrest { display:flex; justify-content:space-between; align-items:baseline; gap:12px; padding:8px 0; border-bottom:1px solid var(--divider-color); }
  .vrest b { font-size:20px; white-space:nowrap; }
  .splits { border-left:3px solid var(--primary-color); padding-left:8px; }
  .calc-display { font-size:24px; text-align:right; padding:10px; border-radius:8px; min-height:50px; word-break:break-all;
    background:var(--secondary-background-color, rgba(127,127,127,.18)); font-variant-numeric:tabular-nums; }
  .calc-keys { display:grid; grid-template-columns:repeat(4, 1fr); gap:6px; }
  .calc-keys .btn { padding:13px 0; font-size:19px; }
  .calc-keys .op { color:var(--primary-color); font-weight:600; }
  .cmb { position:relative; display:flex; align-items:center; }
  .cmb select { display:none; }
  .cmb input { flex:1 1 auto; min-width:0; text-overflow:ellipsis; }
  .cmb input.bad { color:var(--error-color, #db4437); }
  .cmb .car { flex:0 0 32px; height:32px; border:0; background:none; cursor:pointer; font-size:12px; color:var(--secondary-text-color); padding:0; }
  .cmbl { position:absolute; left:0; right:0; top:100%; z-index:6; max-height:232px; overflow:auto; background:var(--card-background-color);
    border:1px solid var(--divider-color); border-radius:0 0 10px 10px; box-shadow:0 6px 16px rgba(0,0,0,.3); }
  .cmbl[hidden] { display:none; }
  .cmbl button { display:block; width:100%; min-height:44px; padding:8px 12px; border:0; border-bottom:1px solid var(--divider-color); background:none;
    color:var(--primary-text-color); font:inherit; font-size:16px; text-align:left; cursor:pointer; }
  .cmbl .empty { padding:12px; }
  .ctree { max-height:60vh; overflow:auto; }
  .crow { display:flex; align-items:center; border-bottom:1px solid var(--divider-color); min-height:44px; }
  .crow.sel .cname { color:var(--primary-color); font-weight:600; }
  .cname { flex:1 1 auto; min-width:0; border:0; background:none; color:inherit; font:inherit; font-size:16px; text-align:left;
    padding:10px 4px; cursor:pointer; }
  .ib.tw svg { width:20px; height:20px; transition:transform .15s; }
  .ib.tw.open svg { transform:rotate(90deg); }
  .tw-gap { flex:0 0 40px; }
  [hidden] { display:none !important; }
  .top, nav { flex:0 0 auto; }
  .tbar { z-index:2; flex:0 0 auto; background:var(--card-background-color);
    border-top:1px solid var(--divider-color); box-shadow:0 -2px 6px rgba(0,0,0,.18); }
  .bbtns, .bsheet { max-width:900px; margin:0 auto; box-sizing:border-box; }
  .bbtns { display:flex; gap:8px;
    padding:6px 12px calc(6px + var(--hp-gap, 0px)); }
  .tb { flex:1 1 0; height:48px; border:0; border-radius:8px; cursor:pointer; display:flex; align-items:center; justify-content:center;
    background:var(--secondary-background-color, rgba(127,127,127,.18)); color:var(--secondary-text-color); padding:0; }
  .tb svg { width:26px; height:26px; fill:none; stroke:currentColor; stroke-width:2.2; stroke-linecap:round; stroke-linejoin:round; }
  .tb.add { background:var(--primary-color); color:#fff; }
  .tb.add svg { width:32px; height:32px; stroke-width:2.8; }
  .tb.total { flex:0 1 auto; padding:0 10px; font:inherit; font-size:15px; font-weight:700; white-space:nowrap; min-width:0;
    overflow:hidden; text-overflow:ellipsis; display:block; font-variant-numeric:tabular-nums; }
  .tb.total.pos { color:var(--success-color, #43a047); }
  .tb.total.neg { color:var(--error-color, #db4437); }
  .ib:disabled { opacity:.25; cursor:default; }
  .tb.on { color:var(--primary-color); background:color-mix(in srgb, var(--primary-color) 18%, transparent); }
  /* Időszakválasztó az alsó sáv helyén: oldalra lapozható, a kitöltött rész az érvényes választás. */
  .pb { position:relative; max-width:560px; margin:0 auto; padding:8px 0 calc(6px + var(--hp-gap, 0px)); }
  .bsheet .pb, .dlg .pb { width:100%; padding:0; }
  .pb-track { display:flex; overflow-x:auto; scroll-snap-type:x mandatory; scrollbar-width:none; overscroll-behavior-x:contain; } .pb-track::-webkit-scrollbar { display:none; }
  .pb-page { flex:0 0 100%; min-width:0; scroll-snap-align:start; scroll-snap-stop:always; padding:0 12px; }
  .bsheet .pb-page, .dlg .pb-page { padding:0 1px; }
  .pb-seg { display:flex; height:46px; border:1px solid var(--secondary-text-color); border-radius:23px; overflow:hidden; }
  .pb-seg button, .pb-seg label, .pb-seg .mid { flex:1 1 0; min-width:0; border:0; background:none; color:inherit; font:inherit; font-size:16px; font-weight:500; display:flex; align-items:center; justify-content:center; cursor:pointer; padding:0 4px; white-space:nowrap; }
  .pb-seg.quick button + button { border-left:1px solid var(--secondary-text-color); }
  .pb-seg button.on, .pb-seg.act { background:var(--primary-color); color:var(--text-primary-color, #fff); } .pb-seg.act { border-color:var(--primary-color); }
  .pb-seg.step button:not(.mid) { font-size:28px; } .pb-seg button:disabled { opacity:.35; cursor:default; }
  .pb-seg .mid { flex:3 1 0; margin:3px 0; border-radius:10px; gap:8px; background:var(--secondary-background-color, rgba(127,127,127,.18)); } .pb-seg .mid i { font-size:11px; font-style:normal; }
  .pb-seg.act .mid { background:var(--card-background-color); color:var(--primary-text-color); }
  .pb-seg .dash { flex:0 0 52px; cursor:default; }
  .pb-seg label { position:relative; } .pb-seg label input { position:absolute; inset:0; width:100%; height:100%; margin:0; padding:0; border:0; opacity:0; cursor:pointer; }
  .pb-dots { display:flex; justify-content:center; } .pb-dots button { width:32px; height:24px; border:0; background:none; padding:0; display:grid; place-items:center; cursor:pointer; }
  .pb-dots button::after { content:""; width:8px; height:8px; border-radius:50%; background:var(--secondary-text-color); opacity:.5; } .pb-dots button.on::after { width:13px; height:13px; background:var(--primary-color); opacity:1; }
  .pb-menu { position:absolute; left:50%; bottom:calc(100% - 6px); transform:translateX(-50%); z-index:5; min-width:220px; max-height:50vh; overflow:auto; padding:6px 0; border-radius:10px; background:var(--card-background-color); border:1px solid var(--divider-color); box-shadow:0 4px 18px rgba(0,0,0,.4); }
  .pb-menu button { display:block; width:100%; padding:13px 20px; border:0; background:none; color:inherit; font:inherit; font-size:17px; text-align:left; cursor:pointer; } .pb-menu button.on { color:var(--primary-color); font-weight:700; }
  .bsheet { display:flex; gap:8px; align-items:center; padding:10px 12px; border-bottom:1px solid var(--divider-color); }
  .bsheet input[type=search] { flex:1 1 auto; min-width:0; }
  .acc .big { font-size:30px; font-weight:700; line-height:1.2; font-variant-numeric:tabular-nums; }
  .accsvg { width:100%; height:auto; display:block; margin-top:8px; touch-action:pan-y; cursor:crosshair; }
  .accsvg .cgrid { stroke:var(--divider-color); stroke-width:1; }
  .accsvg .cstart { stroke:var(--secondary-text-color); stroke-width:1; stroke-dasharray:2 5; }
  .accsvg .ccross { stroke:var(--secondary-text-color); stroke-width:1; }
  .accsvg .cdot { stroke:var(--card-background-color, #fff); stroke-width:2; }
  .accsvg .clab { font-size:21px; fill:var(--secondary-text-color); font-variant-numeric:tabular-nums; }
  .accbar { display:flex; align-items:flex-start; gap:8px; }
  .chips { display:flex; gap:2px; justify-content:space-between; margin-top:8px; }
  .chip { border:0; background:none; color:var(--secondary-text-color); font:inherit; font-size:15px; padding:8px 9px; border-radius:16px; cursor:pointer; }
  .chip.on { color:var(--primary-text-color); font-weight:700; background:var(--secondary-background-color, rgba(127,127,127,.18)); }
  .rb { flex:0 0 auto; width:44px; height:44px; border-radius:50%; border:0; cursor:pointer; display:flex; align-items:center; justify-content:center;
    background:var(--secondary-background-color, rgba(127,127,127,.18)); color:var(--secondary-text-color); padding:0; }
  .rb svg { width:22px; height:22px; fill:none; stroke:currentColor; stroke-width:2.2; stroke-linecap:round; stroke-linejoin:round; }
  .rb.on { background:var(--primary-color); color:#fff; }
  label.btn.pick { display:inline-flex; align-items:center; gap:6px; cursor:pointer; font-size:14px; color:var(--primary-text-color);
    width:auto; margin:0; border:1px solid var(--divider-color); border-radius:8px; padding:8px 12px; min-height:40px; box-sizing:border-box; }
  .foldh { display:flex; align-items:center; gap:8px; cursor:pointer; min-height:40px; }
  .foldi { flex:0 0 auto; width:20px; height:20px; fill:none; stroke:var(--secondary-text-color); stroke-width:2.4; stroke-linecap:round; stroke-linejoin:round; transition:transform .15s; }
  .foldi.open { transform:rotate(90deg); }
  .foldb { margin-top:8px; }
  .fxh { font-size:12.5px; color:var(--secondary-text-color); text-align:center; }
  .hdr { display:flex; gap:6px; }
  .hbtn { position:relative; display:flex; align-items:center; justify-content:center; min-height:46px; border-radius:8px;
    background:var(--secondary-background-color, rgba(127,127,127,.18)); font-size:16px; padding:0 10px; overflow:hidden; }
  .hbtn input, .hbtn select { position:absolute; inset:0; width:100%; height:100%; opacity:0; cursor:pointer; border:0; padding:0; }
  .hbtn input::-webkit-calendar-picker-indicator { position:absolute; inset:0; width:100%; height:100%; margin:0; padding:0; cursor:pointer; }
  .hst { flex:0 0 54px; font-weight:700; color:#fff; }
  .hst.UR { background:#8a8a8a; } .hst.PN { background:var(--warning-color, #ffa600); color:#000; }
  .hst.CL { background:var(--primary-color); } .hst.RC { background:var(--success-color, #43a047); }
  .hdate { flex:1 1 auto; font-weight:500; }
  .htime { flex:0 0 86px; font-weight:500; }
  nav button.on { color:var(--primary-color); border-bottom-color:var(--primary-color); }
  main { max-width:900px; margin:0 auto; padding:12px; display:grid; gap:12px; grid-template-columns:minmax(0, 1fr); }
  .card { background:var(--card-background-color); border-radius:12px; padding:12px 14px;
    border:1px solid var(--divider-color); }
  .card h2 { font-size:16px; font-weight:500; margin:0 0 8px; display:flex; align-items:center; gap:8px; }
  .card h2 span.grow { flex:1; }
  .row { display:flex; align-items:center; gap:10px; padding:9px 0; border-top:1px solid var(--divider-color); }
  .row:first-of-type { border-top:0; }
  /* Bizonylatlista: a választóvonal előtt és után alig marad hely, hogy több tétel férjen a képernyőre. */
  .row.txr { padding-top:1px; padding-bottom:1px; line-height:1.25; }
  .row.click { cursor:pointer; }
  .row.dim { opacity:.55; }
  .grow { flex:1; min-width:0; }
  .t { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .s { font-size:12.5px; color:var(--secondary-text-color); }
  .amt { font-variant-numeric:tabular-nums; white-space:nowrap; text-align:right; }
  .neg { color:var(--error-color, #db4437); }
  .pos { color:var(--success-color, #43a047); }
  .sum { font-weight:600; }
  .badge { font-size:11.5px; padding:1px 7px; border-radius:9px; background:var(--divider-color); white-space:nowrap; }
  .btnrow { display:flex; flex-wrap:wrap; gap:8px; margin-top:8px; }
  .badge.late { background:var(--error-color, #db4437); color:#fff; }
  .badge.due { background:var(--warning-color, #ffa600); color:#000; }
  button.btn { border:1px solid var(--divider-color); background:none; color:var(--primary-text-color);
    border-radius:8px; padding:7px 11px; font:inherit; cursor:pointer; white-space:nowrap; }
  button.primary { background:var(--primary-color); border-color:var(--primary-color);
    color:var(--text-primary-color, #fff); }
  button.danger { background:var(--error-color, #db4437); border-color:var(--error-color, #db4437); color:#fff; }
  .top button.btn { border-color:currentColor; color:inherit; background:none; }
  button.icon { border:0; background:none; color:inherit; font-size:22px; cursor:pointer; padding:4px 8px; }
  .filters { display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr)); gap:8px; }
  label { display:grid; gap:3px; font-size:12.5px; color:var(--secondary-text-color); }
  label.check { display:flex; align-items:center; gap:8px; font-size:15px; color:var(--primary-text-color); }
  input, select { font:inherit; padding:8px; border-radius:8px; border:1px solid var(--divider-color);
    background:var(--primary-background-color); color:var(--primary-text-color); width:100%; min-width:0; }
  input[type=checkbox] { width:auto; }
  .bar { height:6px; border-radius:3px; background:var(--primary-color); margin-top:4px; min-width:2px; }
  .child { padding:3px 0 3px 14px; display:flex; gap:10px; font-size:13.5px; color:var(--secondary-text-color); }
  .scroll { overflow-x:auto; }
  table { border-collapse:collapse; width:100%; font-size:13.5px; }
  th, td { padding:6px 8px; text-align:right; white-space:nowrap; border-top:1px solid var(--divider-color);
    font-variant-numeric:tabular-nums; }
  th:first-child, td:first-child { text-align:left; position:sticky; left:0; background:var(--card-background-color); }
  .empty { color:var(--secondary-text-color); padding:8px 0; }
  /* Az ablak a két rendszersáv között görgethető; a sávok mögött csak az árnyék látszik. */
  .overlay { position:fixed; inset:var(--hp-top) 0 var(--hp-bottom); background:rgba(0,0,0,.5); box-shadow:0 0 0 max(var(--hp-top), var(--hp-bottom)) rgba(0,0,0,.5); z-index:10; display:flex;
    align-items:flex-start; justify-content:center; padding:12px; overflow:auto; }
  .dlg { background:var(--card-background-color); border-radius:14px; padding:16px; width:100%;
    max-width:560px; display:grid; grid-template-columns:minmax(0, 1fr); gap:10px; margin:auto 0; }
  .dlg h2 { margin:0; font-size:18px; font-weight:500; }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
  #remain { font-size:13.5px; }
  .actions { display:flex; gap:8px; justify-content:flex-end; flex-wrap:wrap; }
  .actions .left { margin-right:auto; }
  .actions.tight { flex-wrap:nowrap; gap:4px; align-items:center; }
  .actions.tight .btn { padding-left:9px; padding-right:9px; white-space:nowrap; }
  .actions.tight .ib { width:36px; }
  :host { --s1:#257de0; --s2:#f47230; --s3:#00b894; --s4:#f2a600; --s5:#ee7fac; --s6:#008a17; --s7:#6a4ce2; --s8:#ec4647; --s0:#9c9c9c; }
  :host(.dark) { --s1:#338ced; --s2:#e76624; --s3:#00a888; --s4:#d28e05; --s5:#e24d8b; --s6:#0aac23; --s7:#9887ef; --s8:#eb6263; --s0:#7a7a7a; }
  .chart { max-width:620px; }
  .chart svg { width:100%; height:auto; display:block; }
  .chart text { fill:var(--secondary-text-color); font-size:10px; }
  .chart .grid { stroke:var(--divider-color); stroke-width:1; }
  .chart rect.cbar { cursor:pointer; }
  .bbar { height:8px; border-radius:4px; background:var(--divider-color); margin:5px 0 3px; overflow:hidden; }
  .bbar i { display:block; height:100%; border-radius:4px; }
  .ok-bg { background:var(--success-color, #43a047); }
  .warn-bg { background:var(--warning-color, #ffa600); }
  .over-bg { background:var(--error-color, #db4437); }
  .prog-bg { background:var(--primary-color); }
  .checks { max-height:240px; overflow:auto; border:1px solid var(--divider-color); border-radius:8px; padding:8px; display:grid; gap:8px; }
  .st { border-left:4px solid transparent; padding-left:8px; }
  .st-UR { border-left-color:var(--divider-color); }
  .st-PN { border-left-color:var(--warning-color, #ffa600); }
  .st-CL { border-left-color:var(--primary-color); }
  .st-RC { border-left-color:var(--success-color, #43a047); }
  .grid3 { display:grid; grid-template-columns:1.25fr 1.2fr .85fr; gap:8px; }
  .c-cc { color:#b26a00; }
  .c-par { color:var(--primary-color); }
  .c-loc { color:#2e7d32; }
  :host(.dark) .c-cc { color:#ffb74d; }
  :host(.dark) .c-loc { color:#81c784; }
  .link { cursor:pointer; text-decoration:underline dotted; text-underline-offset:3px; }
  .trow { display:flex; gap:8px; align-items:center; padding:7px 0; border-top:1px solid var(--divider-color); }
  .trow .name { cursor:pointer; }
  .pct { flex:0 0 50px; text-align:right; font-size:12.5px; white-space:nowrap; }
  .sect { display:flex; gap:8px; align-items:center; font-weight:600; padding:8px; margin-top:10px; border-radius:6px;
    background:var(--secondary-background-color, rgba(127,127,127,.12)); }
  .mr-head { display:flex; flex-wrap:wrap; gap:8px 16px; align-items:flex-end; justify-content:space-between; }
  .mr-head label { flex:1 1 150px; }
  .mr-title { font-size:clamp(21px, 5.6vw, 28px); line-height:1.2; font-weight:700; text-wrap:balance; }
  .mr-fig { display:flex; justify-content:space-between; gap:8px; max-width:560px; margin:12px 0; }
  .mr-fig b { font-size:clamp(15px, 4.3vw, 21px); font-weight:500; white-space:nowrap; }
  .mr-svg { display:block; width:100%; height:auto; } .mr-flow { margin-top:8px; }
  .mr-svg text { fill:var(--primary-text-color); font-size:13.5px; } .mr-svg text.q { fill:var(--secondary-text-color); font-size:13px; } .mr-svg text.on { font-weight:700; }
  .mr-svg g[data-act] { cursor:pointer; } .mr-flow g path { opacity:.5; } .mr-flow g.on path, .mr-flow g[data-act]:hover path { opacity:.8; }
  .mr-ink { fill:var(--primary-text-color); } .legend i.mr-dash { height:3px; width:16px; background:var(--primary-text-color); }
  .mr-det { border-top:1px solid var(--divider-color); margin-top:8px; padding-top:10px; }
  .mr-dh, .mr-line { display:flex; gap:8px; align-items:center; padding:5px 0; } .mr-dh i { width:12px; height:12px; border-radius:3px; }
  .mr-dh b, .mr-line span:first-child { flex:1; min-width:0; } .mr-dh b { font-weight:500; }
  .mr-chg { display:grid; grid-template-columns:minmax(0, 1fr) auto; gap:0 12px; width:100%; padding:10px 0; border:0; border-top:1px solid var(--divider-color); background:none; color:inherit; font:inherit; text-align:left; cursor:pointer; }
  .mr-chg b { font-weight:500; white-space:nowrap; } .mr-chg .s { grid-column:1 / -1; }
  .mr-bar { grid-column:1 / -1; position:relative; height:10px; margin:6px 0 5px; } .mr-bar i { position:absolute; top:0; bottom:0; }
  .mr-bar::after { content:""; position:absolute; left:50%; top:-3px; bottom:-3px; width:1px; background:var(--secondary-text-color); }
  .legend { display:flex; flex-wrap:wrap; gap:4px 12px; font-size:12.5px; margin-top:6px; }
  .legend i { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:5px; }
  .tip { min-height:18px; margin-top:4px; }
  .warn { color:var(--warning-color, #ffa600); font-size:12.5px; }
  #toast { position:fixed; left:50%; bottom:calc(76px + var(--hp-bottom)); transform:translateX(-50%); background:#323232; color:#fff;
    padding:10px 16px; border-radius:8px; z-index:100; max-width:90%; display:none; }
`;

class HuPenzugyekPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._view = "home";
    this._boot = null;
    this._data = {};
    this._dlg = null;
    this._subs = [];
    this._expanded = new Set();
    // A Bizonylatok fül alapból minden bizonylatot mutat; a szűrés az alsó sávból nyílik.
    this._txFilter = { ...noFilters(), search: "" };
    this._txLimit = 300;
    this._txPanel = "";
    this._folds = new Set(["rezsi-later"]); // a kinyitott listák (a „Később várható” alapból nyitva)
    this._accOpen = null;
    // Az időszakválasztók állapota nézetenként: kind = quick (gyors), unit (léptethető), custom (egyéni) vagy üres (nincs szűrés).
    this._per = {
      rep: { page: 1, kind: "unit", unit: "month", off: 0 },
      acc: { page: 0, kind: "quick", q: "30d" },
      tx: { page: 0, kind: "" },
      prn: { page: 1, kind: "unit", unit: "month", off: 0 },
    };
    this._perMenu = "";
    this._rep = {
      mode: "month",
      kind: "expense",
      group_by: "category_top",
      then_by: "category",
      account_id: "",
      currency: "",
      monthly: false,
    };
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><div id="content"></div><div id="toast"></div>`;
    this._content = this.shadowRoot.getElementById("content");
    this._toastEl = this.shadowRoot.getElementById("toast");
    this.shadowRoot.addEventListener("click", (e) => this._onClick(e));
    // Gépelős listamező: a találatra koppintás ne vegye el a fókuszt, a mező elhagyása csukja be a listát.
    this.shadowRoot.addEventListener("mousedown", (e) => {
      if (e.target.closest && e.target.closest(".cmbl, .cmb .car")) e.preventDefault();
    });
    this.shadowRoot.addEventListener("focusin", (e) => {
      if (e.target.dataset && e.target.dataset.cmb) e.target.select();
    });
    this.shadowRoot.addEventListener("focusout", (e) => {
      if (e.target.dataset && e.target.dataset.cmb) this._comboClose();
    });
    this.shadowRoot.addEventListener("keydown", (e) => {
      const box = e.target.dataset && e.target.dataset.cmb && e.target.parentNode.querySelector(".cmbl");
      if (!box || box.hidden) return;
      if (e.key === "Escape") this._comboClose();
      if (e.key === "Enter" && box.querySelector("button")) {
        e.preventDefault();
        box.querySelector("button").click();
      }
    });
    // A lenyitható kártyák fejléce billentyűzetről is működik (Enter, szóköz).
    this.shadowRoot.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === " ") && e.target && e.target.classList && (e.target.classList.contains("foldh") || e.target.closest(".mr-svg"))) {
        e.preventDefault();
        this._onClick(e);
      }
    });
    // Az időszakválasztó lapozása: csak a pöttyök változnak, az érvényes időszak nem.
    this.shadowRoot.addEventListener("scroll", (e) => {
      const t = e.target;
      if (!t.classList || !t.classList.contains("pb-track") || !t.clientWidth) return;
      const page = Math.round(t.scrollLeft / t.clientWidth);
      this._per[t.dataset.key].page = page;
      t.closest(".pb").querySelectorAll(".pb-dots button").forEach((b, i) => b.classList.toggle("on", i === page));
    }, true);
    this.shadowRoot.addEventListener("pointermove", (e) => this._onChartMove(e));
    this.shadowRoot.addEventListener("pointerdown", (e) => this._onChartMove(e));
    this.shadowRoot.addEventListener("pointerout", (e) => this._onChartMove(e, true));
    try {
      this._accMode = localStorage.getItem("hu_penzugyek_acc_mode") === "chart" ? "chart" : "list";
      const saved = localStorage.getItem("hu_penzugyek_acc_period");
      const quick = OLD_PERIOD[saved] || saved;
      if (QUICK[quick]) this._per.acc.q = quick;
    } catch (err) {
      this._accMode = "list";
    }
    let gap = 0;
    try {
      gap = Number(localStorage.getItem("hu_penzugyek_gap")) || 0;
    } catch (err) {
      gap = 0;
    }
    this._setGap(gap);
    this.shadowRoot.addEventListener("input", (e) => this._onField(e, false));
    this.shadowRoot.addEventListener("change", (e) => this._onField(e, true));
  }

  connectedCallback() {
    // A Home Assistant újabb változatai a panel köré tett keretben már kihagyják a rendszersávok helyét.
    const frame = this.parentElement;
    this.classList.toggle("framed", Boolean(frame && frame.style && !["", "0", "0px"].includes(frame.style.paddingTop)));
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    this.classList.toggle("dark", Boolean(hass.themes && hass.themes.darkMode));
    if (first) this._run(() => this._load());
  }

  set panel(panel) {
    this._panel = panel;
  }

  get _currency() {
    if (this._boot && this._boot.currency) return this._boot.currency;
    return (this._panel && this._panel.config && this._panel.config.currency) || "HUF";
  }

  // ------------------------------------------------------------- adatok

  _api(method, params) {
    return this._hass.callWS({ type: `${DOMAIN}/call`, method, params: params || {} });
  }

  async _run(fn) {
    try {
      await fn();
    } catch (err) {
      this._toast((err && err.message) || String(err));
    }
  }

  async _load() {
    this._boot = await this._api("bootstrap");
    await this._loadView();
    this._render();
  }

  async _loadView() {
    const d = {};
    // Gyors léptetésnél a később indított lekérés számít, akkor is, ha egy korábbi válasz utána ér be.
    const seq = (this._loadSeq = (this._loadSeq || 0) + 1);
    if (this._view === "home") {
      if (seq === this._loadSeq) this._data = d;
      return;
    }
    if (this._view === "overview") {
      if (this._accOpen) {
        // Megnyitott számla a Számlák fülön: a bizonylatai, grafikon nézetben a napi egyenlegek.
        d.tx = await this._api("tx_list", { account_id: this._accOpen, limit: 10000 });
        if (this._accMode === "chart") {
          const [from, to] = this._perRange("acc");
          d.hist = await this._api("account_history", { account_id: this._accOpen, date_from: from, date_to: to });
        }
        if (seq === this._loadSeq) this._data = d;
        return;
      }
      d.recent = await this._api("tx_list", { limit: 10 });
      await this._loadRezsi();
      const [from, to] = periodRange("last_12");
      const base = { group_by: "month", date_from: from, date_to: to, currency: this._repCurrency("") };
      d.trendExp = await this._api("report", { ...base, kind: "expense" });
      d.trendInc = await this._api("report", { ...base, kind: "income" });
    } else if (this._view === "tx") {
      d.tx = await this._api("tx_list", { ...this._txParams(), limit: this._txLimit + 1 });
    } else if (this._view === "wealth") {
      d.net = await this._api("net_worth", { months: this._wealthMonths || 12 });
      d.wealth = await this._api("wealth_list");
    } else if (this._view === "budget") {
      // A keretek előrejelzése függ attól, mely ütemezéseket kezeli a Rezsikövető.
      await this._loadRezsi();
      if (this._budgetMonth && this._budgetMonth !== this._boot.summary.today.slice(0, 7)) {
        d.budgets = await this._api("budget_list", { month: this._budgetMonth });
      }
      d.goals = await this._api("goal_list");
    } else if (this._view === "sched") {
      const until = new Date();
      until.setDate(until.getDate() + HORIZON_DAYS);
      await this._loadRezsi();
      d.sched = await this._api("schedule_list");
      d.forecast = await this._api("forecast", { until: iso(until) });
      // Cash-flow: a saját ütemezések mellett a Rezsikövető fizetendői is, ha ismert, melyik számláról mennek.
      const extra = ((this._rezsi && this._rezsi.items) || [])
        .filter((it) => !it.forced && !it.maybe)
        .map((it) => ({ date: it.due, amount: it.amount, name: it.name, account_id: it.account_id || null }));
      d.cashflow = await this._api("cashflow", { days: this._cfDays || 90, extra });
    } else if (this._view === "master") {
      await this._loadRezsi();
      d.backups = (await this._api("backup_list")).items;
      d.audit = await this._api("audit_list", { limit: this._auditLimit || 20 });
      d.batches = await this._api("bank_batches", { limit: 5 });
      d.orphans = await this._api("doc_orphans");
      d.sched = await this._api("schedule_list");
      d.health = await this._api("health", { deep: true });
    } else if (this._view === "reports") {
      const r = this._rep;
      if (r.mode === "month") {
        d.review = await this._api("month_review", { month: this._revMonth || null, currency: this._repCurrency("") });
        if (seq === this._loadSeq) this._data = d;
        return;
      }
      const [from, to] = this._perRange("rep");
      const params = {
        group_by: r.group_by,
        date_from: from,
        date_to: to,
        kind: r.kind,
        account_ids: r.account_id ? [Number(r.account_id)] : [],
        currency: this._repCurrency(r.currency),
      };
      if (r.mode === "statement" || r.mode === "drill") {
        d.statement = await this._api("statement", {
          date_from: from,
          date_to: to,
          account_ids: params.account_ids,
          currency: params.currency,
        });
      } else if (r.monthly && r.group_by !== "month") {
        d.monthly = await this._api("report_monthly", params);
      } else {
        d.report = await this._api("report", { ...params, then_by: r.then_by || null });
      }
    }
    if (seq === this._loadSeq) this._data = d;
  }

  _toast(message) {
    this._toastEl.textContent = message;
    this._toastEl.style.display = "block";
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => {
      this._toastEl.style.display = "none";
    }, 4000);
  }

  _money(value, currency) {
    const cur = currency || this._currency;
    this._fmts = this._fmts || {};
    if (!this._fmts[cur]) {
      try {
        this._fmts[cur] = new Intl.NumberFormat("hu-HU", {
          style: "currency",
          currency: cur,
          minimumFractionDigits: 0,
          maximumFractionDigits: 2,
        });
      } catch (err) {
        this._fmts[cur] = new Intl.NumberFormat("hu-HU", { maximumFractionDigits: 2 });
      }
    }
    return this._fmts[cur].format(value || 0);
  }

  _repCurrency(chosen) {
    // Több pénznemnél, ha mindhez van árfolyam, alapból átszámított összesítés.
    if (chosen) return chosen;
    const multi = new Set(this._boot.accounts.map((a) => a.currency)).size > 1;
    return multi && !this._boot.summary.missing_rates.length ? "ALL" : this._currency;
  }

  _months(from, to) {
    const out = [];
    let [y, m] = from.split("-").map(Number);
    const end = to.slice(0, 7);
    while (`${y}-${pad(m)}` <= end && out.length < 120) {
      out.push(`${y}-${pad(m)}`);
      m += 1;
      if (m > 12) {
        m = 1;
        y += 1;
      }
    }
    return out;
  }

  // Oszlopdiagram: series = [{ name, color, values }]; stacked esetén halmozott.
  _chart(id, months, series, stacked, currency) {
    const W = 360, H = 190, L = 40, R = 4, T = 8, B = 22;
    const pw = W - L - R;
    const ph = H - T - B;
    const val = (s, i) => Math.max(s.values[i] || 0, 0);
    const tops = months.map((_, i) =>
      stacked ? series.reduce((a, s) => a + val(s, i), 0) : Math.max(0, ...series.map((s) => val(s, i)))
    );
    const raw = Math.max(1, ...tops);
    const pow = 10 ** Math.floor(Math.log10(raw));
    const n = raw / pow;
    const max = (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * pow;
    const y = (v) => T + ph - (v / max) * ph;
    const compact = new Intl.NumberFormat("hu-HU", { notation: "compact", maximumFractionDigits: 1 });
    let svg = "";
    for (let k = 0; k <= 4; k += 1) {
      const gy = y((max * k) / 4);
      svg += `<line class="grid" x1="${L}" x2="${W - R}" y1="${gy}" y2="${gy}"/>`;
      svg += `<text x="${L - 4}" y="${gy + 3}" text-anchor="end">${esc(compact.format((max * k) / 4))}</text>`;
    }
    const slot = pw / months.length;
    const groupW = Math.min(slot * 0.74, stacked ? 22 : 30);
    const barW = stacked ? groupW : (groupW - 2 * (series.length - 1)) / series.length;
    months.forEach((month, i) => {
      const x0 = L + slot * i + (slot - groupW) / 2;
      const [yy, mm] = month.split("-");
      const label = new Date(Number(yy), Number(mm) - 1, 1).toLocaleDateString("hu-HU", { month: "short" });
      const showYear = mm === "01" || i === 0;
      svg += `<text x="${L + slot * i + slot / 2}" y="${H - 8}" text-anchor="middle">${esc(showYear ? `${yy.slice(2)}/${mm}` : label.replace(".", ""))}</text>`;
      let acc = 0;
      series.forEach((s, si) => {
        const v = val(s, i);
        if (!v) return;
        const h = Math.max((v / max) * ph, 1);
        const tip = `${month} · ${s.name}: ${this._money(v, currency)}`;
        // Halmozásnál 2 px rés a szeletek között, hogy szín nélkül is elváljanak.
        const x = stacked ? x0 : x0 + si * (barW + 2);
        const top = stacked ? y(acc + v) : y(v);
        const hh = stacked ? Math.max(h - 2, 1) : h;
        svg += `<rect class="cbar" x="${x.toFixed(1)}" y="${top.toFixed(1)}" width="${barW.toFixed(1)}" height="${hh.toFixed(1)}" rx="2" style="fill:${s.color}" data-act="tip" data-target="${id}" data-tip="${esc(tip)}"><title>${esc(tip)}</title></rect>`;
        acc += v;
      });
    });
    const legend =
      series.length > 1
        ? `<div class="legend">${series.map((s) => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join("")}</div>`
        : "";
    return `<div class="chart"><svg viewBox="0 0 ${W} ${H}" role="img">${svg}</svg>${legend}
      <div class="s tip" id="tip-${id}">Koppints egy oszlopra az értékéhez.</div></div>`;
  }

  _accCur(id) {
    const acc = this._boot.accounts.find((a) => a.id === Number(id));
    return acc ? acc.currency : this._currency;
  }

  // ---------------------------------------------------------- megjelenítés

  // Nyitóképernyő: a területek csempéi lebegő bankjegyek előtt; innen nyílik minden nézet.
  _viewHome() {
    const s = this._boot && this._boot.summary;
    let total = "";
    if (s) {
      const known = s.total_all !== null && s.total_all !== undefined;
      total = `<button type="button" class="hpill" data-act="tx-total" title="Rendelkezésre álló pénz összesen – koppints a pénznemenkénti bontáshoz">Rendelkezésre áll: <b>${this._money(known ? s.total_all : s.total, s.currency)}${known ? "" : " + deviza"}</b></button>`;
    }
    const due = s && s.due_count ? `<span class="hbadge" title="Esedékes tétel">${s.due_count}</span>` : "";
    const tiles = HOME_TILES.map(
      ([view, title, sub]) =>
        `<button type="button" class="tile" data-act="nav" data-view="${view}"><svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[view]}</svg>${view === "sched" ? due : ""}
          <span class="tt">${title}</span><span class="ts">${sub}</span></button>`
    ).join("");
    return `<div class="home"><div class="notes" aria-hidden="true"${HOME_BG ? ` style="background-image:url('${HOME_BG}')"` : ""}></div>
      <button class="icon hmenu" data-act="menu" title="Menü" aria-label="Menü">☰</button>
      <div class="hframe">
        <svg class="hlogo" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7a2 2 0 0 1 2-2h11v3"/><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M21 12h-4a1.5 1.5 0 0 0 0 3h4"/></svg>
        <h1>Pénzügyek</h1>
        <div class="hsub">Háztartási pénzügyi nyilvántartás</div>
        ${total}
        <div class="tiles">${tiles}</div>
        <div class="hfoot">Home Assistant-integráció</div>
      </div></div>`;
  }

  _render() {
    const dlgEl = this._content.querySelector(".overlay");
    const dlgScroll = dlgEl ? dlgEl.scrollTop : 0;
    // A gördülő rész minden rajzoláskor újra létrejön: a helyzetét megőrizzük, amíg ugyanaz a nézet.
    const scrollEl = this._content.querySelector(".page");
    const scrollKey = `${this._view}:${this._accOpen || ""}`;
    const scrollTop = scrollEl && this._scrollKey === scrollKey ? scrollEl.scrollTop : 0;
    this._scrollKey = scrollKey;
    if (this._view === "home") {
      this._bar = "";
      this._content.innerHTML = `${this._viewHome()}${this._dlg ? this._renderDialog() : ""}${this._renderSubs()}`;
      this._comboInit();
      return;
    }
    let body = `<div class="card"><div class="empty">Betöltés…</div></div>`;
    this._bar = "";
    if (this._boot) {
      body = {
        overview: () => this._viewOverview(),
        tx: () => this._viewTx(),
        sched: () => this._viewSched(),
        budget: () => this._budgetCard(),
        wealth: () => this._viewWealth(),
        reports: () => this._viewReports(),
        master: () => this._viewMaster(),
      }[this._view]();
    }
    this._content.innerHTML = `
      <div class="top">
        <button class="icon" data-act="menu" title="Menü">☰</button>
        <h1>${VIEWS[this._view]}</h1>
        <button class="icon gohome" data-act="nav" data-view="home" title="Vissza a nyitóképernyőre" aria-label="Vissza a nyitóképernyőre"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z"/></svg></button>
      </div>
      <div class="page"><main>${body}</main></div>${this._bar}
      ${this._dlg ? this._renderDialog() : ""}${this._renderSubs()}`;
    this._comboInit();
    this._content.querySelectorAll(".pb-track").forEach((t) => (t.scrollLeft = this._per[t.dataset.key].page * t.clientWidth));
    const newDlg = this._content.querySelector(".overlay");
    if (newDlg) newDlg.scrollTop = dlgScroll;
    const newScroll = this._content.querySelector(".page");
    if (newScroll && scrollTop) newScroll.scrollTop = scrollTop;
    if (this._accSearch && this._view === "overview") this._accFilter();
    if (this._dlg && this._dlg.type === "tx") {
      this._updateRemain();
      this._updateVoucher();
    }
  }

  _longDate(date) {
    const [y, m, d] = String(date || "").split("-").map(Number);
    if (!y || !m || !d) return "Dátum";
    return new Date(y, m - 1, d).toLocaleDateString("hu-HU", { year: "numeric", month: "long", day: "numeric" });
  }

  _fmtDate(date, time) {
    const [y, m, d] = date.split("-").map(Number);
    const text = new Date(y, m - 1, d).toLocaleDateString("hu-HU", {
      year: "numeric",
      month: "short",
      day: "numeric",
      weekday: "short",
    });
    return time ? `${text} ${time}` : text;
  }

  // Bizonylatsor a Financisto mintájára: számla és költséghely felül, középen
  // kategória, partner, hely és megjegyzés, jobbra az összeg és a számla egyenlege utána.
  _txRow(tx) {
    const leaf = (p) => (p || "").split(" › ").pop();
    const ccs = [...new Set(tx.lines.map((l) => l.cost_center_name).filter(Boolean))];
    const cats = [...new Set(tx.lines.map((l) => leaf(l.category_name)).filter(Boolean))];
    const split = tx.lines.length > 1;
    const has = (v) => v !== null && v !== undefined;
    let top;
    let main;
    let bal = "";
    if (tx.kind === "transfer") {
      top = "Átvezetés";
      main = `<span class="c-cc">${esc(tx.account_name)} » ${esc(tx.to_account_name)}</span>`;
      if (has(tx.balance) && has(tx.to_balance)) {
        bal = `${this._money(tx.balance, tx.currency)} » ${this._money(tx.to_balance, tx.to_currency)}`;
      }
    } else {
      top = esc(tx.account_name) + (ccs.length ? ` <span class="c-cc">${esc(ccs.join(", "))}</span>` : "");
      const head = split ? `[${tx.partner_name || "Felosztás"}…]` : cats[0] || (tx.partner_name ? "" : KIND[tx.kind]);
      main = `<b>${esc(head)}</b>`;
      if (!split && tx.partner_name) main += ` <span class="c-par">${esc(tx.partner_name)}</span>`;
      if (tx.location_name) main += ` <span class="c-loc">${esc(tx.location_name)}</span>`;
      if (has(tx.balance)) bal = this._money(tx.balance, tx.currency);
    }
    if (tx.note) main += ` ${esc(tx.note)}`;
    const sub = this._fmtDate(tx.date, tx.time) + (split ? ` · ${tx.lines.length} tétel: ${cats.join(", ")}` : "");
    const vch = tx.voucher ? `<div class="s t">Ebből utalvánnyal: ${this._money(tx.voucher.amount, tx.currency)}</div>` : "";
    const cls = tx.kind === "income" ? "pos" : tx.kind === "expense" ? "neg" : "";
    const sign = tx.kind === "expense" ? "−" : tx.kind === "income" ? "+" : "";
    const fx = tx.to_amount ? ` → ${this._money(tx.to_amount, tx.to_currency)}` : "";
    // Devizában fizetett tétel: az eredeti összeg, zárójelben a számla pénznemében levont összeg.
    const shown = tx.orig_amount
      ? `${sign}${this._money(tx.orig_amount, tx.orig_currency)} (${sign}${this._money(tx.amount, tx.currency)})`
      : `${sign}${this._money(tx.amount, tx.currency)}`;
    // Gemkapocs, ha a bizonylathoz dokumentum van csatolva.
    const clip = tx.doc_count
      ? ` <svg viewBox="0 0 24 24" width="14" height="14" role="img" aria-label="${tx.doc_count} csatolmány" style="fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;vertical-align:-2px"><title>${tx.doc_count} csatolmány</title><path d="M20 11.5l-8.2 8.2a5 5 0 0 1-7.1-7.1l8.5-8.5a3.3 3.3 0 0 1 4.7 4.7l-8.5 8.5a1.7 1.7 0 0 1-2.4-2.4l7.8-7.8"/></svg>`
      : "";
    return `<div class="row click txr st st-${STATUS[tx.status] ? tx.status : "UR"}" data-act="tx-edit" data-id="${tx.id}" title="${esc((STATUS[tx.status] || STATUS.UR).replace(/^\S+ /, ""))}">
      <div class="grow"><div class="s t">${top}</div><div class="t">${main}</div><div class="s t">${esc(sub)}${clip}</div>${vch}</div>
      <div class="amt"><div class="${cls}">${shown}${fx}</div>
        <div class="s">${bal}</div></div></div>`;
  }

  _accountRow(a) {
    const sub = [ACC_TYPE[a.type] || "", a.info, a.last_date ? `utolsó: ${a.last_date}` : ""].filter(Boolean).join(" · ");
    let limit = "";
    if (a.credit_limit > 0) {
      const used = Math.max(0, -a.balance);
      const pct = Math.min(100, Math.round((used / a.credit_limit) * 100));
      const M = (v) => this._money(v, a.currency);
      limit = `<div class="bbar"><i class="${pct >= 90 ? "over" : pct >= 70 ? "warn" : "ok"}-bg" style="width:${pct}%"></i></div>
        <div class="s">Hitelkeret ${M(a.credit_limit)} · felhasznált ${M(used)} (${pct}%) · szabad ${M(a.credit_limit - used)}</div>`;
    }
    return `<div class="row click" data-act="acc-open" data-id="${a.id}" data-accname="${esc(a.name.toLocaleLowerCase("hu"))}"><div class="grow">
        <div style="display:flex;gap:10px"><div class="grow"><div class="t">${esc(a.name)}</div><div class="s">${esc(sub)}</div></div>
          <div class="amt ${a.balance < 0 ? "neg" : ""}">${this._money(a.balance, a.currency)}</div></div>
        ${limit}</div></div>`;
  }

  _dueBadge(date) {
    const t = this._boot.summary.today;
    if (date < t) {
      const days = Math.round((Date.parse(t) - Date.parse(date)) / 864e5);
      return `<span class="badge late">${days} napja lejárt</span>`;
    }
    if (date === t) return `<span class="badge due">ma esedékes</span>`;
    return "";
  }

  // A Számlák fül alsó sávja: új számla, sorrend, keresés, jobbra a rendelkezésre álló pénz.
  _accBar() {
    const q = this._accSearch || "";
    const bb = (cls, act, title, path) =>
      `<button type="button" class="tb ${cls}" data-act="${act}" title="${title}" aria-label="${title}"><svg viewBox="0 0 24 24" aria-hidden="true">${path}</svg></button>`;
    const sheet = this._accPanel
      ? `<div class="bsheet"><input type="search" id="acc-search" data-accsearch="1" value="${esc(q)}" placeholder="Keresés: számla neve" aria-label="Keresés a számlák között">
          <button type="button" class="btn" data-act="acc-search-clear">Törlés</button></div>`
      : "";
    return `<div class="tbar">${sheet}<div class="bbtns">
        ${bb("add", "acc-new", "Új számla", '<path d="M12 5v14M5 12h14"/>')}
        ${bb("", "acc-sort", "Számlák sorrendje", '<path d="M7 4v16M7 4L4 7M7 4l3 3M17 20V4M17 20l-3-3M17 20l3-3"/>')}
        ${bb(q || this._accPanel ? "on" : "", "acc-panel", q ? `Keresés: ${esc(q)}` : "Keresés", '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>')}
        ${this._totalButton()}
      </div></div>`;
  }

  // A keresés a már kirajzolt sorokat szűri (újrarajzolás nélkül, hogy gépelés közben megmaradjon a fókusz).
  _accFilter() {
    const q = (this._accSearch || "").trim().toLocaleLowerCase("hu");
    let shown = 0;
    this._content.querySelectorAll("[data-accname]").forEach((row) => {
      const hit = !q || row.dataset.accname.includes(q);
      row.hidden = !hit;
      shown += hit ? 1 : 0;
    });
    const none = this._content.querySelector("#acc-none");
    if (none) none.hidden = shown > 0 || !q;
    this._content.querySelectorAll("[data-acchide]").forEach((x) => (x.hidden = Boolean(q)));
  }

  _openAccSort() {
    this._dlg = { type: "accsort", order: this._boot.accounts.filter((a) => !a.archived).map((a) => a.id) };
    this._render();
  }

  _dialogAccSort(d) {
    const byId = Object.fromEntries(this._boot.accounts.map((a) => [a.id, a]));
    const arrow = (id, dir, off, title, path) =>
      `<button type="button" class="ib" data-act="acc-move" data-id="${id}" data-dir="${dir}" ${off ? "disabled" : ""} title="${title}" aria-label="${title}"><svg viewBox="0 0 24 24" aria-hidden="true" style="stroke-width:2">${path}</svg></button>`;
    const rows = d.order
      .map((id, i) => {
        const a = byId[id];
        return `<div class="row"><div class="grow"><div class="t">${esc(a.name)}</div><div class="s">${esc(ACC_TYPE[a.type] || "")} · ${this._money(a.balance, a.currency)}</div></div>
          ${arrow(id, -1, i === 0, "Feljebb", '<path d="M12 19V5M5 12l7-7 7 7"/>')}
          ${arrow(id, 1, i === d.order.length - 1, "Lejjebb", '<path d="M12 5v14M5 12l7 7 7-7"/>')}</div>`;
      })
      .join("");
    return `<div class="overlay"><div class="dlg"><h2>Számlák sorrendje</h2>
      <div class="s">A nyilakkal állítsd be a sorrendet. Ez érvényes a Számlák fülön és minden számlaválasztó listában.</div>
      ${rows || `<div class="empty">Még nincs számla.</div>`}
      <div class="actions"><button class="btn left" data-act="acc-sort-az" title="Vissza a névsor szerinti sorrendhez">Névsor</button>
        <button class="btn" data-act="dlg-close">Mégse</button>
        <button class="btn primary" data-act="acc-sort-save">Mentés</button></div></div></div>`;
  }

  _viewOverview() {
    if (this._accOpen && this._boot.accounts.some((a) => a.id === Number(this._accOpen))) return this._viewAccount();
    this._bar = this._accBar();
    const s = this._boot.summary;
    const due = s.due.length
      ? `<div class="card"><h2>Megerősítésre vár</h2>
          <div class="s">Ezek a tételek még nem számítanak bele az egyenlegbe.</div>
          ${s.due
            .map(
              (d) => `<div class="row">
                <div class="grow click" data-act="sch-open" data-id="${d.id}" style="cursor:pointer"><div class="t">${esc(d.name)}</div>
                  <div class="s">${this._occStatus({ date: d.occurrence, due: d.next_due, moved: d.moved })}</div>
                  <div class="s t">${esc(d.account_name)} · ${this._money(d.amount, d.currency)}</div></div>
                <button class="btn primary" data-act="sch-confirm" data-id="${d.id}" data-occ="${d.occurrence}">Megerősítés</button></div>`
            )
            .join("")}</div>`
      : "";
    const accounts = s.accounts.length
      ? s.accounts
          .map(
(a) => this._accountRow(a))
          .join("") +
        `<div class="empty" id="acc-none" hidden>Nincs ilyen nevű számla.</div>` +
        Object.entries(s.totals)
          .map(
            ([cur, v]) =>
              `<div class="row sum" data-acchide="1"><div class="grow">Összesen (${esc(cur)})</div><div class="amt">${this._money(v, cur)}</div></div>`
          )
          .join("")
      : `<div class="empty">Még nincs számla. Az alsó sáv plusz gombjával vehetsz fel egyet.</div>`;
    const recent = (this._data.recent || []).map((tx) => this._txRow(tx)).join("");
    return `${due}
      ${this._rezsiHint()}
      <div class="card"><h2>Számlák</h2>${accounts}<div data-acchide="1">${this._totalAll(s)}</div></div>
      ${this._trendCard()}
      <div class="card"><h2>Ez a hónap (${esc(s.currency)})</h2>
        <div class="row"><div class="grow">Kiadás</div><div class="amt neg">${this._money(s.month_expense)}</div></div>
        <div class="row"><div class="grow">Bevétel</div><div class="amt pos">${this._money(s.month_income)}</div></div>
      </div>
      <div class="card"><h2>Legutóbbi bizonylatok</h2>${recent || `<div class="empty">Még nincs rögzített bizonylat.</div>`}</div>`;
  }

  _budgetMonthNow() {
    return this._budgetMonth || this._boot.summary.today.slice(0, 7);
  }

  _budgetList() {
    return this._data.budgets || this._boot.summary.budgets;
  }

  _budgetCard() {
    const s = this._boot.summary;
    const M = (v) => this._money(v, s.currency);
    const month = this._budgetMonthNow();
    const current = month === s.today.slice(0, 7);
    this._bar = this._monthBar("budget", month);
    const [y, m] = month.split("-").map(Number);
    const label = new Date(y, m - 1, 1).toLocaleDateString("hu-HU", { year: "numeric", month: "long" });
    const list = this._budgetList().filter((b) => !b.archived);
    const rows = list
      .map((b) => {
        // Átvitellel a hónapban elkölthető összeg a havi keret és az áthozott maradvány együtt.
        const limit = b.rollover ? b.available : b.amount;
        const pct = limit > 0 ? Math.max(0, Math.min(100, Math.round((b.spent / limit) * 100))) : 100;
        const carry = !b.rollover
          ? ""
          : `<div class="s">Havi keret ${M(b.amount)} · áthozva: <span class="${b.carried < 0 ? "neg" : "pos"}">${b.carried > 0 ? "+" : b.carried < 0 ? "−" : ""}${M(Math.abs(b.carried))}</span></div>`;
        const note =
          b.status === "over"
            ? "Túllépve"
            : b.status === "warn"
              ? `Túlköltés várható – hó végére kb. ${M(b.projected)}`
              : current
                ? "A tervezett szerint"
                : "Kereten belül";
        const scope = b.cost_centers.length ? ` · csak: ${b.cost_centers.join(", ")}` : "";
        return `<div class="row click" data-act="b-edit" data-id="${b.id}"><div class="grow">
          <div style="display:flex;gap:10px"><div class="grow t">${esc(b.name)}</div><div class="amt">${M(limit)}</div></div>
          <div style="display:flex;gap:10px"><div class="grow s t">${esc(b.categories.map((c) => c.split(" › ").pop()).join(", ") + scope)}</div>
            <div class="amt" style="font-size:13.5px"><span class="neg">${b.spent ? "−" : ""}${M(b.spent)}</span> | <span class="${b.remaining < 0 ? "neg" : "pos"}">${M(b.remaining)}</span></div></div>
          <div class="bbar"><i class="${b.status}-bg" style="width:${pct}%"></i></div>
          ${carry}<div class="s">${note}</div></div></div>`;
      })
      .join("");
    const spent = list.reduce((a, b) => a + b.spent, 0);
    const remaining = list.reduce((a, b) => a + b.remaining, 0);
    const total = list.length
      ? `<div class="sect"><span class="grow">Összesen (elköltött | maradék)</span>
          <span class="amt neg">${spent ? "−" : ""}${M(spent)}</span><span>|</span><span class="amt ${remaining < 0 ? "neg" : "pos"}">${M(remaining)}</span></div>`
      : "";
    return `<div class="card"><h2><span class="grow">Költségvetés</span>
      <button class="btn" data-act="b-new">+ Új keret</button></h2>
      <div class="s">${esc(label)}${current ? " (ez a hónap)" : ""}</div>
      ${rows || `<div class="empty">Még nincs költségkeret. Kategóriánként adhatsz meg havi keretet.</div>`}${total}</div>${this._goalsCard()}`;
  }

  // Cash-flow: számlánként a várható egyenleg, a legalacsonyabb pont és a hiány jelzése.
  _cashflowCard() {
    const cf = this._data.cashflow;
    if (!cf) return "";
    const days = this._cfDays || 90;
    const chips = [30, 90, 180]
      .map((n) => `<button type="button" class="chip ${n === days ? "on" : ""}" data-act="cf-days" data-d="${n}" aria-pressed="${n === days}">${n} nap</button>`)
      .join("");
    const spark = (a) => {
      const W = 120;
      const H = 30;
      const t = (day) => new Date(`${day}T12:00:00`).getTime();
      const t0 = t(cf.from);
      const t1 = t(cf.until);
      const vals = a.points.map((p) => p.balance);
      const lo = Math.min(...vals, 0);
      const hi = Math.max(...vals, 0);
      const y = (v) => (hi === lo ? H / 2 : 2 + (1 - (v - lo) / (hi - lo)) * (H - 4));
      const x = (day) => ((t(day) - t0) / (t1 - t0 || 1)) * W;
      let path = `M0 ${y(a.points[0].balance).toFixed(1)}`;
      a.points.slice(1).forEach((p) => {
        path += ` H${x(p.date).toFixed(1)} V${y(p.balance).toFixed(1)}`;
      });
      const zero = lo < 0 && hi > 0 ? `<line x1="0" x2="${W}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}" stroke="var(--divider-color)" stroke-dasharray="2 3"/>` : "";
      return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">${zero}<path d="${path}" fill="none" stroke="${a.shortfall ? "var(--error-color, #db4437)" : "var(--primary-color)"}" stroke-width="2"/></svg>`;
    };
    const active = cf.accounts.filter((a) => a.moves > 0);
    const rows = active
      .map((a) => {
        const M = (v) => this._money(v, a.currency);
        const low = a.lowest < a.balance ? `legalacsonyabb: <span class="${a.lowest < 0 ? "neg" : ""}">${M(a.lowest)}</span> (${esc(a.lowest_date)}${a.lowest_cause ? `, ${esc(a.lowest_cause)}` : ""})` : "nem csökken a mai szint alá";
        return `<div class="row"><div class="grow"><div class="t"><b>${esc(a.name)}</b></div>
            ${a.shortfall ? `<div class="s neg">Hiány várható</div>` : ""}
            <div class="s">${M(a.balance)} → <span class="${a.end < 0 ? "neg" : ""}">${M(a.end)}</span> (${a.change >= 0 ? "+" : "−"}${M(Math.abs(a.change))})</div>
            <div class="s">${low}</div></div>${spark(a)}</div>`;
      })
      .join("");
    const warn = cf.shortfalls.length
      ? `<div class="row"><div class="grow neg"><b>Figyelem:</b> a tervezett tételek alapján nem lesz elég fedezet ezen: ${esc(cf.shortfalls.join(", "))}.</div></div>`
      : "";
    const idle = cf.accounts.length - active.length;
    const unassigned = cf.unassigned
      ? `<div class="s" style="margin-top:6px">A Rezsikövető ${this._money(cf.unassigned, this._currency)} összegű fizetendőjénél még nem ismert, melyik számláról megy – ezek itt nem szerepelnek.</div>`
      : "";
    return `<div class="card"><h2 class="grow">Várható egyenlegek</h2>
      <div class="chips" style="justify-content:flex-start;margin:0 0 6px">${chips}</div>
      <div class="s">${esc(cf.from)} – ${esc(cf.until)}: a mai egyenleg és a még ki nem fizetett ütemezett tételek alapján. A lejárt tételek a mai napra számítanak.</div>
      ${warn}${rows || `<div class="empty">Ebben az időszakban nincs tervezett pénzmozgás.</div>`}
      ${idle && rows ? `<div class="s" style="margin-top:6px">${idle} számlán nincs tervezett mozgás.</div>` : ""}${unassigned}</div>`;
  }

  // ------------------------------------------------ vagyon
  _viewWealth() {
    const n = this._data.net;
    const list = this._data.wealth;
    if (!n || !list) return `<div class="card"><div class="empty">Betöltés…</div></div>`;
    const M = (v) => this._money(v, n.currency);
    const months = this._wealthMonths || 12;
    const chips = [[6, "6 hó"], [12, "1 év"], [36, "3 év"], [120, "10 év"]]
      .map(([m, label]) => `<button type="button" class="chip ${m === months ? "on" : ""}" data-act="w-months" data-m="${m}" aria-pressed="${m === months}">${label}</button>`)
      .join("");
    const up = n.change >= 0;
    const first = n.history.length ? n.history[0].net : n.net;
    const pct = first ? ` ${up ? "▲" : "▼"} ${this._fxText(Math.abs((n.change / Math.abs(first)) * 100), 2)}%` : "";
    this._accBig = M(n.net);
    this._accSub = `<span class="${up ? "pos" : "neg"}">${up ? "+" : "−"}${M(Math.abs(n.change))}${pct}</span> · ${chips ? ({ 6: "6 hó", 12: "1 év", 36: "3 év", 120: "10 év" })[months] : ""}`;
    const chart = n.history.length > 1 ? this._accChart({ points: n.history.map((p) => ({ date: p.date, balance: p.net })), currency: n.currency, name: "Nettó vagyon", aria: "A nettó vagyon alakulása havonta" }, up, true) : "";
    const missing = n.missing_rates.length
      ? `<div class="row"><div class="grow warn">Hiányzik az árfolyam: ${esc(n.missing_rates.join(", "))} – az ebben lévő érték nincs beleszámolva. A Törzsadatok fülön vehető fel.</div></div>`
      : "";
    const side = (which, title, add, empty) => {
      const items = list.filter((i) => i.side === which && !i.archived);
      const rows = items
        .map((i) => {
          const V = (v) => this._money(v, i.currency);
          // Eszköznél a növekedés jó, tartozásnál a csökkenés.
          const good = which === "asset" ? i.change > 0 : i.change < 0;
          const change = i.change ? ` · <span class="${good ? "pos" : "neg"}">${i.change > 0 ? "+" : "−"}${V(Math.abs(i.change))}</span> ${esc(i.previous_date)} óta` : "";
          return `<div class="row click" data-act="w-edit" data-id="${i.id}"><div class="grow"><div class="t">${esc(i.name)}</div>
            <div class="s">${esc(WEALTH_KIND[i.kind] || "")} · értékelve: ${esc(i.value_date || "–")}${change}</div></div>
            <div class="amt ${which === "liability" ? "neg" : ""}">${which === "liability" ? "−" : ""}${V(i.value)}</div></div>`;
        })
        .join("");
      return `<div class="card"><h2><span class="grow">${title}</span><button class="btn" data-act="w-new" data-side="${which}">${add}</button></h2>
        ${rows || `<div class="empty">${empty}</div>`}</div>`;
    };
    return `<div class="card acc"><div class="s t">Nettó vagyon</div>
        <div class="big ${n.net < 0 ? "neg" : ""}" id="acc-big">${this._accBig}</div><div class="s" id="acc-sub">${this._accSub}</div>
        ${chart}<div class="chips">${chips}</div>
        <div class="row"><div class="grow">Számlák összesen</div><div class="amt ${n.accounts < 0 ? "neg" : ""}">${M(n.accounts)}</div></div>
        <div class="row"><div class="grow">Eszközök</div><div class="amt">+${M(n.assets)}</div></div>
        <div class="row"><div class="grow">Kötelezettségek</div><div class="amt neg">−${M(n.liabilities)}</div></div>
        <div class="row sum"><div class="grow">Nettó vagyon</div><div class="amt ${n.net < 0 ? "neg" : ""}">${M(n.net)}</div></div>${missing}
        <div class="s" style="margin-top:6px">A számlák egyenlege – a hitelkártya tartozása is – már a „Számlák összesen” sorban van; az alábbi listákba csak az kerüljön, ami nem számla.
          Az érték változása nem bevétel és nem kiadás.</div></div>
      ${side("asset", "Eszközök", "+ Új eszköz", "Még nincs eszköz. Ide kerülhet az ingatlan, a jármű, a befektetés, az értéktárgy.")}
      ${side("liability", "Kötelezettségek", "+ Új tartozás", "Még nincs kötelezettség. Ide kerülhet a lakáshitel, a személyi kölcsön, a tartozás.")}`;
  }

  _openWealth(item, side) {
    const i = item || { side };
    const kinds = i.side === "asset" ? ["real_estate", "vehicle", "investment", "valuable", "other"] : ["mortgage", "loan", "debt", "other"];
    const what = i.side === "asset" ? "érték" : "fennálló tartozás";
    const history = (i.history || []).map((h) => `${h.date}: ${this._money(h.value, i.currency)}`).join("\n");
    this._dlg = {
      type: "simple",
      title: i.id ? `${i.name}` : i.side === "asset" ? "Új eszköz" : "Új kötelezettség",
      text: i.id ? `Eddigi értékelések:\n${history}` : "",
      v: { name: i.name || "", kind: i.kind || kinds[0], currency: i.currency || this._currency, value: "", value_date: this._boot.summary.today, note: i.note || "" },
      fields: [
        { key: "name", label: "Megnevezés", type: "text" },
        { key: "kind", label: "Típus", type: "select", options: kinds.map((k) => `<option value="${k}" ${k === (i.kind || kinds[0]) ? "selected" : ""}>${WEALTH_KIND[k]}</option>`).join("") },
        { key: "currency", label: "Pénznem", type: "text" },
        { key: "value", label: i.id ? `Új ${what} (üresen hagyva nem változik)` : `Jelenlegi ${what}`, type: "money" },
        { key: "value_date", label: "Az értékelés napja", type: "date" },
        { key: "note", label: "Megjegyzés", type: "text" },
      ],
      onSave: async (v) => {
        await this._api("wealth_save", {
          item: { id: i.id || null, name: v.name, side: i.side, kind: v.kind, currency: v.currency, note: v.note,
                  value: v.value === "" ? null : num(v.value), value_date: v.value_date || null },
        });
      },
      onDelete: i.id
        ? async () => {
            await this._api("wealth_delete", { id: i.id });
          }
        : null,
      deleteText: "A tétel és minden értékelése törlődik.",
    };
    this._render();
  }

  // Megtakarítási célok: célösszeg, hol tart, és havonta mennyit kell félretenni a határidőig.
  _goalsCard() {
    const list = (this._data.goals || []).filter((g) => !g.archived);
    const rows = list
      .map((g) => {
        const M = (v) => this._money(v, g.currency);
        const state = g.done ? "ok" : g.overdue ? "over" : "prog";
        const plan = g.done
          ? "Elérted a célt."
          : g.overdue
            ? `A határidő (${esc(g.target_date)}) elmúlt – még ${M(g.remaining)} hiányzik.`
            : g.target_date
              ? `${esc(g.target_date)}-ig havonta kb. ${M(g.monthly_needed)} kell (még ${g.months_left} hónap).`
              : `Még ${M(g.remaining)} hiányzik.`;
        return `<div class="row click" data-act="g-edit" data-id="${g.id}"><div class="grow">
          <div style="display:flex;gap:10px"><div class="grow t">${esc(g.name)}</div><div class="amt">${M(g.target)}</div></div>
          <div style="display:flex;gap:10px"><div class="grow s t">${g.account_name ? `Számla: ${esc(g.account_name)}` : "Kézzel vezetve"}</div>
            <div class="amt" style="font-size:13.5px"><span class="pos">${M(g.current)}</span> · ${g.percent}%</div></div>
          <div class="bbar"><i class="${state}-bg" style="width:${g.percent}%"></i></div>
          <div class="s">${plan}</div></div></div>`;
      })
      .join("");
    return `<div class="card"><h2><span class="grow">Megtakarítási célok</span>
      <button class="btn" data-act="g-new">+ Új cél</button></h2>
      ${rows || `<div class="empty">Még nincs cél. Megadhatsz célösszeget és határidőt, számlához kötve vagy kézzel vezetve.</div>`}</div>`;
  }

  _openGoal(goal) {
    const g = goal || {};
    this._dlg = {
      type: "simple",
      title: g.id ? "Megtakarítási cél szerkesztése" : "Új megtakarítási cél",
      v: { name: g.name || "", target: g.target ? String(g.target).replace(".", ",") : "", account_id: g.account_id || "", saved: g.saved ? String(g.saved).replace(".", ",") : "", target_date: g.target_date || "", note: g.note || "" },
      fields: [
        { key: "name", label: "Megnevezés", type: "text" },
        { key: "target", label: "Célösszeg", type: "money" },
        { key: "account_id", label: "Hol gyűlik? (a számla egyenlege számít megtakarításnak)", type: "select", combo: true, options: this._options(this._boot.accounts, g.account_id, "Nincs számlához kötve – kézzel vezetem") },
        { key: "saved", label: "Eddig összegyűlt (csak ha nincs számlához kötve)", type: "money" },
        { key: "target_date", label: "Határidő (nem kötelező)", type: "date" },
        { key: "note", label: "Megjegyzés", type: "text" },
      ],
      onSave: async (v) => {
        await this._api("goal_save", {
          goal: { id: g.id || null, name: v.name, target: num(v.target), account_id: idOrNull(v.account_id), saved: v.account_id ? 0 : num(v.saved), target_date: v.target_date || "", note: v.note },
        });
      },
      onDelete: g.id
        ? async () => {
            await this._api("goal_delete", { id: g.id });
          }
        : null,
      deleteText: "A cél törlődik; a számlák és a bizonylatok megmaradnak.",
    };
    this._render();
  }

  _openBudget(budget) {
    const b = budget || {};
    this._dlg = {
      type: "simple",
      title: b.id ? "Költségkeret szerkesztése" : "Új költségkeret",
      v: { name: b.name || "", amount: b.amount ? String(b.amount) : "", category_ids: [...(b.category_ids || [])], cost_center_ids: [...(b.cost_center_ids || [])], rollover: Boolean(b.rollover) },
      fields: [
        { key: "name", label: "Megnevezés", type: "text" },
        { key: "amount", label: `Havi keret (${this._currency})`, type: "money" },
        {
          key: "category_ids",
          label: "Kategóriák (az alkategóriák is beleszámítanak)",
          type: "checks",
          items: this._boot.categories.filter((c) => !c.archived || (b.category_ids || []).includes(c.id)),
        },
        {
          key: "cost_center_ids",
          label: "Költséghelyek (ha egyet sem jelölsz, mind beleszámít)",
          type: "checks",
          items: this._boot.cost_centers.filter((c) => !c.archived || (b.cost_center_ids || []).includes(c.id)),
        },
        { key: "rollover", label: "A hó végi maradék (vagy túlköltés) átmegy a következő hónapra", type: "checkbox" },
      ],
      onSave: async (v) => {
        await this._api("budget_save", {
          budget: {
            id: b.id || null,
            name: v.name,
            amount: num(v.amount),
            category_ids: v.category_ids,
            cost_center_ids: v.cost_center_ids,
            rollover: Boolean(v.rollover),
          },
        });
      },
      onDelete: b.id
        ? async () => {
            await this._api("budget_delete", { id: b.id });
          }
        : null,
      deleteText: "A költségkeret törlődik, a bizonylatok megmaradnak.",
    };
    this._render();
  }

  _totalAll(s) {
    if (Object.keys(s.totals).length < 2) return "";
    if (s.total_all === null || s.total_all === undefined) {
      return `<div class="warn">Nincs árfolyam: ${esc(s.missing_rates.join(", "))} – a Törzsadatok fülön adható meg, utána lesz átszámított összesítés.</div>`;
    }
    return `<div class="row sum"><div class="grow">Mindösszesen ${esc(s.currency)}-ban<div class="s">a legfrissebb árfolyamon</div></div>
      <div class="amt">${this._money(s.total_all, s.currency)}</div></div>`;
  }

  _trendCard() {
    const exp = this._data.trendExp;
    const inc = this._data.trendInc;
    if (!exp || !inc) return "";
    const months = this._months(exp.date_from, exp.date_to);
    const values = (rep) => months.map((m) => (rep.rows.find((r) => r.id === m) || {}).total || 0);
    const series = [
      { name: "Bevétel", color: "var(--s1)", values: values(inc) },
      { name: "Kiadás", color: "var(--s2)", values: values(exp) },
    ];
    const note = exp.converted ? `minden pénznem ${esc(exp.currency)}-ra átszámítva` : esc(exp.currency);
    return `<div class="card"><h2>Utolsó 12 hónap</h2><div class="s">${note}</div>
      ${this._chart("trend", months, series, false, exp.currency)}</div>`;
  }

  _options(list, selected, emptyLabel) {
    const sel = selected ? Number(selected) : null;
    const items = list
      .filter((i) => !i.archived || i.id === sel)
      .map((i) => `<option value="${i.id}" ${i.id === sel ? "selected" : ""}>${esc(i.label || i.name)}</option>`)
      .join("");
    return (emptyLabel !== undefined ? `<option value="">${esc(emptyLabel)}</option>` : "") + items;
  }

  _mapOptions(map, selected) {
    return Object.entries(map)
      .map(([k, v]) => `<option value="${k}" ${k === selected ? "selected" : ""}>${v}</option>`)
      .join("");
  }

  // A beállított szűrők a lekérdezéshez: csak ami nem üres.
  _txParams() {
    return Object.fromEntries(Object.entries(this._txFilter).filter(([, v]) => v));
  }

  // A beállított szűrők szövege, pl. „Partner: Minta Bolt”.
  _txFilterText() {
    const f = this._txFilter;
    const b = this._boot;
    const lists = { account_id: b.accounts, category_id: b.categories, partner_id: b.partners, cost_center_id: b.cost_centers, location_id: b.locations };
    const maps = { kind: FILTER_KIND, status: STATUS, split: FILTER_SPLIT };
    const text = Object.entries(FILTERS)
      .filter(([k]) => f[k])
      .map(([k, label]) => {
        if (f[k] === "none") return `${label}: nincs megadva`;
        const item = lists[k] && lists[k].find((i) => i.id === Number(f[k]));
        return `${label}: ${item ? item.label || item.name : (maps[k] || {})[f[k]] || f[k]}`;
      });
    if (f.date_from || f.date_to) text.unshift(`Időszak: ${this._perLabel("tx")}`);
    return text;
  }

  _openFilter() {
    this._afterSave = null;
    this._txPanel = "";
    this._per.flt = { ...this._per.tx };
    this._dlg = { type: "filter", v: { ...this._txFilter } };
    this._render();
  }

  _dialogFilter(d) {
    const b = this._boot;
    const v = d.v;
    const used = new Set([b.currency || this._currency, ...b.accounts.map((a) => a.currency)]);
    const map = (key, options) => `<select data-ff="${key}"><option value="">Mind</option>${this._mapOptions(options, v[key])}</select>`;
    const list = (key, items) =>
      this._combo(FILTERS[key], `data-ff="${key}"`, `<option value="">Mind</option><option value="none" ${v[key] === "none" ? "selected" : ""}>(nincs megadva)</option>${this._options(items, v[key] === "none" ? "" : v[key])}`);
    const row = (key, field) => `<div class="frow"><div class="grow"><div class="flabel">${FILTERS[key]}</div>${field}</div></div>`;
    return `<div class="overlay"><div class="dlg"><h2>Szűrés</h2>
      <div><div class="s" style="margin-bottom:6px;display:flex;align-items:center;gap:8px"><span class="grow">Időszak: ${esc(this._perLabel("flt"))}</span>
        ${this._perRange("flt") ? `<button type="button" class="btn" data-act="flt-days">Minden nap</button>` : ""}</div>${this._periodBar("flt", true)}</div>
      ${row("account_id", this._combo(FILTERS.account_id, `data-ff="account_id"`, this._options(b.accounts, v.account_id, "Mind")))}
      ${row("kind", map("kind", FILTER_KIND))}
      ${row("category_id", list("category_id", b.categories))}
      ${row("partner_id", list("partner_id", b.partners))}
      ${row("cost_center_id", list("cost_center_id", b.cost_centers))}
      ${row("location_id", list("location_id", b.locations))}
      ${used.size > 1 ? row("currency", map("currency", Object.fromEntries([...used].sort().map((c) => [c, c])))) : ""}
      ${row("status", map("status", STATUS))}
      ${row("split", map("split", FILTER_SPLIT))}
      <div class="actions"><button class="btn left" data-act="tx-filter-clear">Szűrők törlése</button>
        <button class="btn" data-act="dlg-close">Mégse</button><button class="btn primary" data-act="flt-go">Szűrés</button></div></div></div>`;
  }

  _viewTx() {
    const f = this._txFilter;
    const list = this._data.tx || [];
    const sums = (kind) => {
      const byCur = {};
      list.filter((t) => t.kind === kind).forEach((t) => {
        byCur[t.currency] = (byCur[t.currency] || 0) + t.amount;
      });
      return Object.entries(byCur).map(([cur, v]) => this._money(v, cur)).join(" + ") || this._money(0);
    };
    const more = list.length > this._txLimit;
    if (more) list.length = this._txLimit;
    const active = this._txFilterText();
    const filtered = active.length > 0;
    const bb = (cls, act, title, path) =>
      `<button type="button" class="tb ${cls}" data-act="${act}" title="${title}" aria-label="${title}"><svg viewBox="0 0 24 24" aria-hidden="true">${path}</svg></button>`;
    // Alul rögzített sáv a Financisto mintájára: új bizonylat, átvezetés, keresés, szűrés.
    let sheet = "";
    if (this._txPanel === "search") {
      sheet = `<div class="bsheet"><input type="search" id="tx-search" data-flt="search" value="${esc(f.search)}" placeholder="Keresés: partner, megjegyzés" aria-label="Keresés">
        <button type="button" class="btn" data-act="tx-search-clear">Törlés</button></div>`;
    }
    this._bar = `<div class="tbar">${sheet}<div class="bbtns">
        ${bb("add", "tx-new", "Új bizonylat", '<path d="M12 5v14M5 12h14"/>')}
        ${bb("", "tx-transfer", "Átvezetés számlák között", '<path d="M4 8h14l-3-3M20 16H6l3 3"/>')}
        ${bb(f.search ? "on" : "", "tx-panel", f.search ? `Keresés: ${esc(f.search)}` : "Keresés", '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>').replace('data-act="tx-panel"', 'data-act="tx-panel" data-panel="search"')}
        ${bb(filtered ? "on" : "", "tx-filter", filtered ? "Szűrés (be van állítva)" : "Szűrés", '<path d="M4 5h16l-6 8v6l-4-2v-4z"/>')}
        ${this._totalButton()}
      </div></div>`;
    const title = filtered || f.search ? "Szűrt bizonylatok" : "Összes bizonylat";
    return `<div class="card"><div style="display:flex;align-items:center;gap:8px"><h2 class="grow" style="margin:0">${title} (${list.length}${more ? "+" : ""})</h2>
          <button class="btn" data-act="tx-export" title="A szűrt bizonylatok letöltése CSV-fájlban">Exportálás</button>
          <button type="button" class="btn" data-act="print-open" title="Pénztárkönyv, naplófőkönyv vagy költséghely-kimutatás nyomtatása, PDF">Nyomtatás</button></div>
        ${filtered ? `<div class="s" style="display:flex;align-items:center;gap:8px;margin:4px 0"><span class="grow">${esc(active.join(" · "))}</span><button type="button" class="btn" data-act="tx-filter-clear">Szűrők törlése</button></div>` : ""}
        <div class="s">Kiadás ${sums("expense")} · Bevétel ${sums("income")}</div>
        ${list.map((tx) => this._txRow(tx)).join("") || `<div class="empty">Nincs találat.</div>`}
        ${more ? `<div class="actions" style="justify-content:center;margin-top:10px"><button class="btn" data-act="tx-more">További bizonylatok betöltése</button></div>` : ""}</div>`;
  }

  // ------------------------------------------------ banki CSV-importálás
  _bankCard() {
    const list = this._data.batches || [];
    const rows = list
      .map(
        (b) => `<div class="row ${b.undone ? "dim" : ""}"><div class="grow"><div class="t">${esc(b.at.replace("T", " "))} · ${esc(b.account_name || "törölt számla")}</div>
            <div class="s">${b.undone ? "visszavonva" : `${b.remaining} bizonylat`}${b.filename ? ` · ${esc(b.filename)}` : ""}</div></div>
          ${b.undone || !b.remaining ? "" : `<button class="btn" data-act="bank-undo" data-id="${b.id}" data-n="${b.remaining}" data-when="${esc(b.at.replace("T", " "))}">Visszavonás</button>`}</div>`
      )
      .join("");
    const accounts = this._boot.accounts.filter((a) => !a.archived);
    const chosen = this._bankAccount || this._lastAccount || this._boot.last_account_id || "";
    return `<div class="card"><h2>Banki kivonat importálása (CSV)</h2>
      <div class="s">Válaszd ki a számlát, majd a bank vagy a Revolut által exportált CSV-fájlt. Előbb előnézetet kapsz:
        a már rögzített tételeket megjelöli, és csak azt veszi fel, amit jóváhagysz.</div>
      <label style="margin-top:8px">Melyik számla kivonata?<select data-bank="account">${this._options(accounts, chosen, "Válassz…")}</select></label>
      <input type="file" data-bank="file" accept=".csv,.txt,text/csv,text/plain" style="margin-top:8px">
      ${rows ? `<div class="sect" style="margin-top:10px"><span class="grow">Legutóbbi importálások</span></div>${rows}` : ""}</div>`;
  }

  async _bankRead(file) {
    const select = this._content.querySelector('[data-bank="account"]');
    const account = this._bankAccount || (select && select.value) || "";
    if (!account) {
      this._toast("Előbb válaszd ki, melyik számla kivonata ez.");
      return;
    }
    let data = "";
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      let bin = "";
      for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      data = btoa(bin);
    } catch (err) {
      this._toast(`A fájl nem olvasható: ${(err && err.message) || err}`);
      return;
    }
    if (!data) {
      this._toast("A kiválasztott fájl üres.");
      return;
    }
    if (file.size > MAX_UPLOAD) {
      this._toast("A kivonat túl nagy (legfeljebb 2,5 MB). Exportáld rövidebb időszakra.");
      return;
    }
    this._dlg = { type: "bank", data, filename: file.name || "", account_id: Number(account), mapping: {}, picks: {}, preview: null, showMap: false };
    this._run(() => this._bankPreview(true));
  }

  async _bankPreview(first) {
    const d = this._dlg;
    let preview;
    try {
      preview = await this._api("bank_preview", { data_b64: d.data, account_id: d.account_id, mapping: first ? null : d.mapping });
    } catch (err) {
      if (first) this._dlg = null; // az első értelmezés hibája: nincs mit mutatni
      this._render();
      throw err;
    }
    d.preview = preview;
    d.mapping = { ...preview.mapping };
    d.picks = {};
    preview.rows.forEach((r) => {
      d.picks[r.index] = { on: r.selected, category_id: r.category_id || "", partner: r.partner || "" };
    });
    this._render();
  }

  _bankCount() {
    const d = this._dlg;
    const n = d.preview.rows.filter((r) => d.picks[r.index].on).length;
    const button = this._content.querySelector("#bank-go");
    if (button) {
      button.textContent = `Importálás (${n})`;
      button.disabled = n === 0;
    }
  }

  _dialogBank(d) {
    const p = d.preview;
    if (!p) return `<div class="overlay"><div class="dlg"><h2>Kivonat értelmezése…</h2><div class="empty">Betöltés…</div></div></div>`;
    const cats = this._options(this._boot.categories, "", NONE);
    const map = p.fields
      .map(
        (f) => `<label>${esc(f.label)}<select data-bmap="${f.key}"><option value="">– nincs –</option>${p.columns
          .map((c, i) => `<option value="${i}" ${d.mapping[f.key] === i ? "selected" : ""}>${esc(c)}</option>`)
          .join("")}</select></label>`
      )
      .join("");
    const rows = p.rows
      .map((r) => {
        const pick = d.picks[r.index];
        const blocked = Boolean(r.error) || r.duplicate === "már importálva";
        const state = r.error ? `<span class="neg">Kimarad: ${esc(r.error)}</span>` : r.duplicate ? `<span class="warn">${esc(r.duplicate)}</span>` : "";
        const amount = r.amount === null ? "" : `<span class="${r.kind === "income" ? "pos" : "neg"}">${r.kind === "income" ? "+" : "−"}${this._money(r.amount, p.currency)}</span>`;
        const category = blocked
          ? ""
          : `<select data-bpick="category_id" data-i="${r.index}" aria-label="Kategória">${cats.replace(`value="${pick.category_id}"`, `value="${pick.category_id}" selected`)}</select>`;
        return `<div class="row ${blocked ? "dim" : ""}" style="align-items:flex-start">
          <input type="checkbox" data-bpick="on" data-i="${r.index}" ${pick.on ? "checked" : ""} ${blocked ? "disabled" : ""} aria-label="Importálás" style="margin-top:4px">
          <div class="grow"><div style="display:flex;gap:8px"><div class="grow t"><b>${esc(pick.partner || r.original || "(nincs megnevezés)")}</b></div><div class="amt">${amount}</div></div>
            <div class="s t">${esc(r.date || "")}${r.time ? ` ${esc(r.time)}` : ""}${r.original && r.original !== r.partner ? ` · ${esc(r.original)}` : ""}${r.note ? ` · ${esc(r.note)}` : ""}</div>
            ${state ? `<div class="s">${state}</div>` : ""}${category}</div></div>`;
      })
      .join("");
    const n = p.rows.filter((r) => d.picks[r.index].on).length;
    const c = p.counts;
    return `<div class="overlay"><div class="dlg"><h2>Kivonat: ${esc(p.account_name)}</h2>
      <div class="s">${c.all} sor${p.date_from ? ` · ${esc(p.date_from)} – ${esc(p.date_to)}` : ""} · <b>${c.new} új</b> · ${c.duplicate} már megvan · ${c.error} kimarad</div>
      <div><span class="link s" data-act="bank-map">${d.showMap ? "Oszlopok elrejtése" : "Nem jól ismerte fel? Oszlopok beállítása"}</span></div>
      ${d.showMap ? `<div class="grid2">${map}</div>` : ""}
      <div class="s">A pipával jelölt sorokból lesz bizonylat. A kategória soronként megadható; üresen is importálható.</div>
      <div style="max-height:46vh;overflow:auto">${rows}</div>
      <div class="actions"><button class="btn" data-act="dlg-close">Mégse</button>
        <button class="btn primary" id="bank-go" data-act="bank-go" ${n ? "" : "disabled"}>Importálás (${n})</button></div></div></div>`;
  }

  // Adatbiztonság: az adatbázis állapota, mentések készítése, letöltése és visszaállítása.
  _safetyCard() {
    const h = this._data.health;
    const list = this._data.backups || [];
    const size = (n) => (n >= 1048576 ? `${this._fxText(n / 1048576, 1)} MB` : `${Math.max(1, Math.round(n / 1024))} kB`);
    const health = !h
      ? ""
      : h.ok
        ? `<div class="row"><div class="grow"><span class="pos">✔ Az adatbázis rendben van.</span>
            <div class="s">${h.counts.transactions} bizonylat, ${h.counts.accounts} számla, ${h.counts.schedules} ütemezés · ellenőrizve: ${esc(h.checked.replace("T", " "))}</div></div></div>`
        : `<div class="row"><div class="grow"><span class="neg">✖ Az ellenőrzés hibát talált:</span>
            ${h.problems.map((x) => `<div class="s">• ${esc(x)}</div>`).join("")}
            <div class="s">Az adatok egy korábbi mentésből visszaállíthatók.</div></div></div>`;
    const rows = list
      .map(
        (b) => `<div class="row"><div class="grow"><div class="t">${esc(b.created.replace("T", " "))}</div>
            <div class="s">${esc(b.reason_label)} · ${size(b.size)}</div></div>
          <button class="btn" data-act="bk-download" data-name="${esc(b.name)}" title="A mentés letöltése erre az eszközre">Letöltés</button>
          <button class="btn" data-act="bk-restore" data-name="${esc(b.name)}" data-when="${esc(b.created.replace("T", " "))}">Visszaállítás</button></div>`
      )
      .join("");
    const o = this._data.orphans;
    const stray = o && o.stray
      ? `<div class="row"><div class="grow"><div class="t">Bejegyzés nélküli fájlok a dokumentumtárolóban: ${o.stray} db</div>
          <div class="s">Megszakadt feltöltésből vagy régebbi mentés visszaállításából maradhattak. Egyik bizonylathoz sem tartoznak, törölhetők.</div></div>
          <button class="btn" data-act="doc-purge" data-n="${o.count}" data-stray="${o.stray}">Törlés</button></div>`
      : "";
    const orphans = (o && o.count
      ? `<div class="row"><div class="grow"><div class="t">Törölt bizonylatok csatolmányai: ${o.count} db (${size(o.size)})</div>
          <div class="s">Megmaradnak, hogy a bizonylat visszahozásakor újra hozzá kerüljenek. Ha már biztosan nem kellenek, véglegesen törölhetők.</div></div>
          <button class="btn" data-act="doc-purge" data-n="${o.count}" data-stray="${o.stray || 0}">Törlés</button></div>`
      : "") + stray;
    return `<div class="card"><div style="display:flex;align-items:center;gap:8px"><h2 class="grow" style="margin:0">Adatbiztonság</h2>
        <button class="btn primary" data-act="bk-create">Mentés most</button></div>
      ${health}
      <div class="s" style="margin-top:8px">Mentés magától is készül: naponta egyszer, verziófrissítés előtt, Financisto-importálás előtt és visszaállítás előtt.
        A fájlok a Home Assistant <code>config/hu_penzugyek_backups</code> mappájában vannak. A csatolt dokumentumok külön mappában
        (<code>config/hu_penzugyek_docs</code>) vannak, ezekről a Home Assistant saját mentése gondoskodik.</div>
      ${rows || `<div class="empty">Még nincs mentés.</div>`}${orphans}</div>`;
  }

  // Változásnapló: ki, mikor, mit rögzített, módosított vagy törölt; a törölt bizonylat visszahozható.
  _auditCard() {
    const a = this._data.audit;
    if (!a || !a.items) return "";
    const rows = a.items
      .map(
        (r) => `<div class="row"><div class="grow"><div class="t"><b>${esc(r.label)}</b>${r.restored ? ` <span class="s">(visszahozva)</span>` : ""}</div>
            <div class="s">${esc(r.summary)}</div>
            <div class="s">${esc(r.at.replace("T", " "))}${r.source ? ` · ${esc(r.source)}` : ""}</div></div>
          ${r.can_restore ? `<button class="btn" data-act="audit-restore" data-id="${r.id}" title="A törölt bizonylat újra felvétele">Visszahozás</button>` : ""}</div>`
      )
      .join("");
    const more = a.total > a.items.length ? `<div class="actions" style="justify-content:center;margin-top:10px"><button class="btn" data-act="audit-more">Korábbi bejegyzések (${a.total - a.items.length})</button></div>` : "";
    return this._fold(
      "audit",
      "Változásnapló",
      a.total,
      "",
      `<div class="s">Minden rögzítés, módosítás és törlés ide kerül. A törölt bizonylat innen visszahozható.</div>
      ${rows || `<div class="empty">Még nincs bejegyzés.</div>`}${more}`
    );
  }

  // Kézi ráhagyás az alsó sáv alatt, ha a telefon rendszersávja az eszközön mégis rátakarna.
  _setGap(value) {
    this._gap = Math.min(Math.max(Math.round(Number(value) || 0), 0), 120);
    // A belső elemre kerül: egyéni elem a konstruktorában nem kaphat saját attribútumot.
    this._content.style.setProperty("--hp-gap", `${this._gap}px`);
    try {
      localStorage.setItem("hu_penzugyek_gap", String(this._gap));
    } catch (err) {
      // nem létfontosságú
    }
  }

  // A sáv jobb szélén a rendelkezésre álló pénz összesen, a fő pénznemben (a Financisto mintájára).
  _totalButton() {
    const s = this._boot.summary;
    const known = s.total_all !== null && s.total_all !== undefined;
    const value = known ? s.total_all : s.total;
    const text = this._money(value, s.currency) + (known ? "" : " + deviza");
    return `<button type="button" class="tb total ${value < 0 ? "neg" : "pos"}" data-act="tx-total" title="Rendelkezésre álló pénz összesen – koppints a pénznemenkénti bontáshoz" aria-label="Rendelkezésre álló pénz összesen: ${esc(text)}">${esc(text)}</button>`;
  }

  // Felugró bontás: pénznemenként az egyenleg, az árfolyam és a fő pénznemben számolt érték.
  _openTotals() {
    const b = this._boot;
    const s = b.summary;
    const rows = Object.entries(s.totals)
      .sort(([x], [y]) => (x === s.currency ? -1 : y === s.currency ? 1 : x.localeCompare(y)))
      .map(([cur, amount]) => {
        const main = cur === s.currency;
        const rate = main ? null : b.rates.find((r) => r.currency === cur); // a lista dátum szerint csökkenő
        const value = main ? amount : rate ? amount * rate.rate : null;
        const info = main
          ? "fő pénznem"
          : rate
            ? `1 ${esc(cur)} = ${esc(this._fxText(rate.rate, 5))} ${esc(s.currency)} · ${esc(rate.date)}`
            : `<span class="warn">nincs árfolyam – vedd fel a Törzsadatok fülön</span>`;
        return `<div class="row"><div class="grow"><div class="t"><b>${esc(cur)}</b> ${this._money(amount, cur)}</div><div class="s">${info}</div></div>
          <div class="amt ${value !== null && value < 0 ? "neg" : ""}">${value === null ? "–" : this._money(value, s.currency)}</div></div>`;
      })
      .join("");
    const known = s.total_all !== null && s.total_all !== undefined;
    const sum = `<div class="row sum"><div class="grow">Összesen (${esc(s.currency)})</div><div class="amt ${known && s.total_all < 0 ? "neg" : ""}">${known ? this._money(s.total_all, s.currency) : "–"}</div></div>`;
    this._dlg = {
      type: "html",
      title: "Rendelkezésre álló pénz",
      html: `<div class="s">Minden számla egyenlege pénznemenként, a legutóbbi árfolyamon átszámítva.</div>${rows || `<div class="empty">Még nincs számla.</div>`}${sum}`,
    };
    this._render();
  }

  // A Számlák fülön megnyitott számla: fejléc, alatta bizonylatlista vagy egyenleggrafikon.
  _viewAccount() {
    const list = this._data.tx || [];
    const chart = this._accMode === "chart";
    if (chart) this._bar = this._periodBar("acc");
    return `<div><button type="button" class="btn" data-act="acc-back">‹ Vissza a számlákhoz</button></div>
      ${this._accCard()}
      <div class="card" ${chart ? "hidden" : ""}><h2><span class="grow">Bizonylatok (${list.length})</span><button type="button" class="btn" data-act="print-open" title="Pénztárkönyv, naplófőkönyv vagy költséghely-kimutatás nyomtatása, PDF">Nyomtatás</button></h2>
        ${list.map((tx) => this._txRow(tx)).join("") || `<div class="empty">Ezen a számlán még nincs bizonylat.</div>`}</div>`;
  }

  // Egy számlára szűrve: fejléc a számla egyenlegével, és választás a lista és a grafikon között.
  _accCard() {
    const acc = this._boot.accounts.find((a) => a.id === Number(this._accOpen));
    if (!acc) return "";
    const chart = this._accMode === "chart";
    const mode = (m, title, path) =>
      `<button type="button" class="rb ${this._accMode === m ? "on" : ""}" data-act="acc-mode" data-mode="${m}" title="${title}" aria-label="${title}" aria-pressed="${this._accMode === m}"><svg viewBox="0 0 24 24" aria-hidden="true">${path}</svg></button>`;
    const toggle =
      mode("list", "Bizonylatok listája", '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>') +
      mode("chart", "Egyenleg grafikonja", '<path d="M4 19h16M5 15l4-5 4 3 6-8"/>');
    const hist = chart ? this._data.hist : null;
    let sub = `<div class="s">${esc(ACC_TYPE[acc.type] || "")}</div>`;
    let body = "";
    if (chart && hist && hist.points.length) {
      const pts = hist.points;
      const first = pts[0].balance;
      const last = pts[pts.length - 1].balance;
      const diff = Math.round((last - first) * 100) / 100;
      const pct = first ? ` ${diff >= 0 ? "▲" : "▼"} ${this._fxText(Math.abs((diff / Math.abs(first)) * 100), 2)}%` : "";
      this._accSub = `<span class="${diff >= 0 ? "pos" : "neg"}">${diff >= 0 ? "+" : "−"}${this._money(Math.abs(diff), hist.currency)}${pct}</span> · ${esc(this._perLabel("acc"))}`;
      sub = `<div class="s" id="acc-sub">${this._accSub}</div>`;
      body = this._accChart(hist, diff >= 0);
    } else if (chart) {
      body = `<div class="empty">Betöltés…</div>`;
    }
    this._accBig = this._money(acc.balance, acc.currency);
    return `<div class="card acc"><div class="accbar"><div class="grow"><div class="s t">${esc(acc.name)}</div>
        <div class="big ${acc.balance < 0 ? "neg" : ""}" id="acc-big">${this._accBig}</div>${sub}</div>${toggle}</div>${body}</div>`;
  }

  // Egyenleggörbe: lépcsős vonal (az egyenleg két mozgás között nem változik), alatta halvány kitöltés.
  _accChart(hist, up, straight) {
    const pts = hist.points;
    const W = 600;
    const H = 300;
    const padR = 128;
    const padT = 16;
    const padB = 14;
    const t = (d) => new Date(`${d}T12:00:00`).getTime();
    const t0 = t(pts[0].date);
    const t1 = Math.max(t(pts[pts.length - 1].date), t0 + 86400000);
    const vals = pts.map((p) => p.balance);
    let lo = Math.min(...vals);
    let hi = Math.max(...vals);
    if (hi === lo) {
      hi += Math.abs(hi) * 0.05 || 1;
      lo -= Math.abs(lo) * 0.05 || 1;
    }
    const x = (d) => ((t(d) - t0) / (t1 - t0)) * (W - padR);
    const y = (v) => padT + (1 - (v - lo) / (hi - lo)) * (H - padT - padB);
    const xy = pts.map((p) => ({ x: x(p.date), y: y(p.balance), p }));
    let line = `M${xy[0].x.toFixed(1)} ${xy[0].y.toFixed(1)}`;
    // Az egyenleg lépcsős (két mozgás között nem változik); a havi pillanatképeket egyenes köti össze.
    for (let i = 1; i < xy.length; i += 1) line += straight ? ` L${xy[i].x.toFixed(1)} ${xy[i].y.toFixed(1)}` : ` H${xy[i].x.toFixed(1)} V${xy[i].y.toFixed(1)}`;
    const end = xy[xy.length - 1];
    const area = `${line} V${H} H${xy[0].x.toFixed(1)} Z`;
    const color = up ? "var(--success-color, #43a047)" : "var(--error-color, #db4437)";
    const grid = [0.25, 0.5, 0.75].map((k) => `<line class="cgrid" x1="0" x2="${W - padR}" y1="${(padT + k * (H - padT - padB)).toFixed(1)}" y2="${(padT + k * (H - padT - padB)).toFixed(1)}"/>`).join("");
    // A tengelyfelirat helye szűk: tízmillió felett milliókban írjuk (36,58 M Ft).
    const short = (v) => {
      const full = this._money(Math.round(v), hist.currency);
      return Math.abs(v) < 1e7 ? full : `${this._fxText(v / 1e6, 2)} M ${full.replace(/^[\d\s.,\u00a0\u202f−-]+/, "").trim() || hist.currency}`;
    };
    const lab = (v, yy) => `<text class="clab" x="${W - padR + 8}" y="${Math.min(H - 4, Math.max(12, yy + 4)).toFixed(1)}">${esc(short(v))}</text>`;
    const yHi = y(hi);
    const yLo = y(lo);
    const labels = [lab(hi, yHi), lab(lo, yLo)];
    if (Math.abs(end.y - yHi) > 26 && Math.abs(end.y - yLo) > 26) labels.push(lab(end.p.balance, end.y));
    // A hüvelykujj alatt a legközelebbi nap egyenlege jelenik meg a nagy számban.
    this._accGeo = { W, xy, currency: hist.currency, straight: Boolean(straight) };
    return `<svg class="accsvg" data-chart="acc" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(hist.aria || `${hist.name} egyenlege, ${esc(this._perLabel("acc"))}`)}">
      <defs><linearGradient id="accfill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${color}" stop-opacity=".28"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs>
      ${grid}
      <line class="cstart" x1="0" x2="${W - padR}" y1="${xy[0].y.toFixed(1)}" y2="${xy[0].y.toFixed(1)}"/>
      <path d="${area}" fill="url(#accfill)"/>
      <path d="${line}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/>
      <line id="acc-cross" class="ccross" x1="0" x2="0" y1="0" y2="${H}" visibility="hidden"/>
      <circle id="acc-dot" class="cdot" cx="${end.x.toFixed(1)}" cy="${end.y.toFixed(1)}" r="5" fill="${color}"/>
      ${labels.join("")}</svg>`;
  }

  _onChartMove(e, leave) {
    const svg = e.target && e.target.closest ? e.target.closest('[data-chart="acc"]') : null;
    const g = this._accGeo;
    if (!svg || !g) return;
    const big = this._content.querySelector("#acc-big");
    const sub = this._content.querySelector("#acc-sub");
    const cross = svg.querySelector("#acc-cross");
    const dot = svg.querySelector("#acc-dot");
    if (!big || !sub || !cross || !dot) return;
    const end = g.xy[g.xy.length - 1];
    if (leave) {
      big.textContent = this._accBig;
      sub.innerHTML = this._accSub;
      cross.setAttribute("visibility", "hidden");
      dot.setAttribute("cx", end.x);
      dot.setAttribute("cy", end.y);
      return;
    }
    const box = svg.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * g.W;
    // Lépcsős görbe: az adott napon az utolsó, nem későbbi pont egyenlege érvényes.
    let hit = g.xy[0];
    for (const q of g.xy) if (q.x <= px) hit = q;
    const cx = Math.min(Math.max(px, 0), end.x);
    big.textContent = this._money(hit.p.balance, g.currency);
    sub.textContent = g.straight ? this._fmtDate(hit.p.date) : `${this._fmtDate(hit.p.date)} óta`;
    cross.setAttribute("visibility", "visible");
    cross.setAttribute("x1", cx);
    cross.setAttribute("x2", cx);
    dot.setAttribute("cx", cx);
    dot.setAttribute("cy", hit.y);
  }

  _freqLabel(s) {
    if (s.freq === "once") return FREQ.once;
    return s.interval_n > 1 ? `${s.interval_n} ${FREQ_EVERY[s.freq]}` : FREQ[s.freq];
  }

  _viewSched() {
    const every = this._data.sched || [];
    const fc = this._data.forecast;
    const end = new Date(`${this._boot.summary.today}T00:00:00`);
    end.setDate(end.getDate() + HORIZON_DAYS);
    const limit = iso(end);
    // Alapból csak a lejárt és a következő 30 napban esedékes ütemezések; a teljes lista külön kérhető.
    const counted = every.filter((s) => !s.ignored);
    const soon = counted.filter((s) => s.active && s.pending.some((o) => o.due <= limit));
    const list = this._schedAll ? counted : soon;
    const rows = list
      .map((s) => {
        const first = s.pending[0];
        const buttons = !s.active
          ? `<span class="badge">lezárt</span>`
          : first
            ? `<button class="btn ${first.due <= this._boot.summary.today ? "primary" : ""}" data-act="sch-confirm" data-id="${s.id}" data-occ="${first.date}">Megerősítés</button>`
            : "";
        const late = s.overdue > 1 ? ` <span class="badge late">${s.overdue} lejárt</span>` : "";
        return `<div class="row ${s.active ? "" : "dim"}">
          <div class="grow click" data-act="sch-open" data-id="${s.id}" style="cursor:pointer">
            <div class="t">${esc(s.name)}${late}</div>
            <div class="s">${first ? this._occStatus(first) : esc(s.next_due)}</div>
            <div class="s t">${this._freqLabel(s)} · ${esc(s.account_name)} · ${KIND[s.kind]} ${this._money(s.amount, s.currency)}</div>
            ${s.ext_covered && s.ext_force ? `<div class="s">A Rezsikövetőben is szerepel (${esc(s.ext_name)}) – kérésedre itt is számít. <span class="link" data-act="sch-force" data-id="${s.id}" data-v="0">Kezelje a Rezsikövető</span></div>` : ""}
          </div>${buttons}</div>`;
      })
      .join("");
    let forecast = "";
    if (fc) {
      const accounts = fc.accounts
        .map(
          (a) => `<tr><td>${esc(a.name)}</td><td>${this._money(a.balance, a.currency)}</td>
            <td class="${a.projected < 0 ? "neg" : ""}">${this._money(a.projected, a.currency)}</td></tr>`
        )
        .join("");
      const items = fc.items
        .map(
          (i) => `<div class="row"><div class="grow"><div class="t">${esc(i.name)}</div>
            <div class="s">${esc(i.date)} · ${esc(i.account_name)}${i.moved ? ` · halasztva (eredetileg ${esc(i.occurrence)})` : ""}</div></div>
            <div class="amt ${i.kind === "income" ? "pos" : i.kind === "expense" ? "neg" : ""}">${this._money(i.amount, i.currency)}</div></div>`
        )
        .join("");
      forecast = `<div class="card"><h2>Előrejelzés ${esc(fc.until)}-ig</h2>
        <div class="s">Tervezett kiadás ${this._money(fc.planned_expense, fc.currency)} · tervezett bevétel ${this._money(fc.planned_income, fc.currency)}.
          A tervezett tételek csak itt látszanak, az egyenlegben nem.</div>
        ${this._data.cashflow ? "" : `<div class="scroll"><table><tr><th>Számla</th><th>Jelenlegi</th><th>Várható</th></tr>${accounts}</table></div>`}
        ${items || `<div class="empty">Nincs tervezett tétel ebben az időszakban.</div>`}</div>`;
      forecast = this._cashflowCard() + forecast;
    }
    const hidden = counted.length - soon.length;
    const toggle = hidden
      ? `<div style="margin-top:8px"><span class="link s" data-act="sch-all">${
          this._schedAll ? `Csak a lejártak és a következő ${HORIZON_DAYS} nap` : `Minden ütemezés mutatása (még ${hidden})`
        }</span></div>`
      : "";
    return `${this._rezsiCard()}<div class="card"><h2><span class="grow">Ütemezett tételek</span>
        <button class="btn primary" data-act="sch-new">+ Új ütemezés</button></h2>
        <div class="s">${this._schedAll ? "Minden ütemezés, a lezártakkal együtt." : `A lejárt és a következő ${HORIZON_DAYS} napban esedékes tételek.`}</div>
        ${rows || `<div class="empty">${every.length ? `Nincs lejárt vagy ${HORIZON_DAYS} napon belül esedékes tétel.` : "Még nincs ütemezett tétel."}</div>`}${toggle}</div>${forecast}`;
  }

  // Havi körkép: egy hónap mondatban, pénzfolyam-ábrán, és a szokásostól való eltérések.
  _reviewView(rv) {
    const head = `<div class="card mr-head"><label>Nézet<select data-rep="mode">${this._mapOptions(REP_MODE, "month")}</select></label><button type="button" class="btn" data-act="print-open" title="Pénztárkönyv, naplófőkönyv vagy költséghely-kimutatás nyomtatása, PDF">Nyomtatás</button></div>`;
    if (!rv) return head + `<div class="card"><div class="empty">Betöltés…</div></div>`;
    const at = (key) => key.split("-").map(Number);
    const [year, mon] = at(rv.month);
    const M = (v) => this._whole(Math.abs(v), rv.currency);
    this._bar = this._monthBar("review", rv.month, rv.first, rv.last);
    if (!rv.rows.length && !rv.sources.length) return head + `<div class="card"><div class="empty">Ebben a hónapban nincs bevétel és kiadás.</div></div>`;

    const when = `${IN_MONTH[mon - 1]}${rv.partial ? " eddig" : ""}`;
    // Csak a „Ft” ragozható biztosan; más pénznemnél rag nélküli mondat áll.
    const title = rv.balance < 0 ? (rv.currency === "HUF" ? `${when} ${M(rv.balance)}\u2011tal több ment ki, mint amennyi bejött` : `${when} több ment ki, mint amennyi bejött: a hiány ${M(rv.balance)}`) : `${when} ${M(rv.balance)} maradt meg`;
    const figures = [["Bevétel", rv.income], ["Kiadás", rv.expense], [rv.balance < 0 ? "Hiány" : "Megmaradt", rv.balance]]
      .map(([name, v]) => `<div><div class="s">${name}</div><b>${M(v)}</b></div>`).join("");
    const width = Math.min(Math.max((this._content.clientWidth || 400) - 54, 260), 846);
    const notes = [];
    if (rv.converted) notes.push("A devizás tételek átváltva szerepelnek.");
    else if (new Set(this._boot.accounts.map((a) => a.currency)).size > 1) notes.push(`Csak a ${rv.currency} számlák tételei: a többi pénznemhez nincs árfolyam.`);
    if (rv.estimated_rates && rv.estimated_rates.length) notes.push("Becslés: a legkorábbi ismert árfolyam előtti tételek is vannak benne.");
    notes.push("A saját számlák közti átvezetés nem számít bele.");
    const summary = `<div class="card"><div class="mr-title">${esc(title)}</div><div class="mr-fig">${figures}</div>
      ${this._reviewBars(rv, Math.min(width, 560))}<div class="s" style="margin-top:8px">${esc(notes.join(" "))}</div></div>`;

    const rows = this._reviewRows(rv);
    const picked = [...rows, ...rv.rows, ...rv.changes].map((x) => ({ children: [], ...x, key: x.key || String(x.id) })).find((x) => x.key === this._revCat) || rows[0];
    const link = (c, total) =>
      c.id === undefined ? M(total) : `<span class="link" data-act="mr-open" data-c="${c.id === null ? "null" : esc(c.id)}" data-g="${c.group}" data-title="${esc(c.name || NONE)}">${M(total)}</span>`;
    const shown = picked ? picked.children.slice(0, 8) : [];
    const more = picked ? picked.children.slice(8) : [];
    const detail = picked
      ? `<div class="mr-det"><div class="mr-dh"><i style="background:var(--s${picked.color})"></i><b>${esc(picked.name || NONE)}</b><span>${link({ ...picked, group: "category_top" }, picked.total)}</span></div>
          ${shown.map((c) => `<div class="mr-line"><span>${esc(c.name || NONE)}</span><span>${link({ group: "category", ...c }, c.total)}</span></div>`).join("")}
          ${more.length ? `<div class="mr-line"><span>további ${more.length}</span><span>${M(more.reduce((a, c) => a + c.total, 0))}</span></div>` : ""}</div>`
      : "";
    const flow = `<div class="card"><h2>Honnan jött, hová ment</h2><div class="s">A sáv vastagsága az összeg. Koppints egy kategóriára a részletekért, az összegre a bizonylatokért.</div>
      ${this._reviewFlow(rv, rows, width, picked && picked.key)}${detail}</div>`;

    const top = rv.changes.length ? Math.max(...rv.changes.map((c) => Math.abs(c.diff))) : 1;
    const up = rv.changes.find((c) => c.diff > 0);
    const down = rv.changes.find((c) => c.diff < 0);
    const say = [
      up && `Legjobban nőtt: ${up.name || NONE} (+${M(up.diff)}).`,
      down && `Legjobban csökkent: ${down.name || NONE} (−${M(down.diff)}).`,
      rv.partial && "A hónap még tart, ezért a kevesebb még nem végleges.",
    ].filter(Boolean).join(" ");
    const changes = rv.usual_months < rv.usual_min
      ? `<div class="empty">Ehhez legalább ${rv.usual_min} korábbi hónap kell.</div>`
      : !rv.changes.length
        ? `<div class="empty">Minden a szokásos szerint alakult.</div>`
        : `<div class="s">${esc(say)} A szokásos a korábbi hónapok középső értéke.</div>${rv.changes
            .map((c) => {
              const w = (Math.abs(c.diff) / top) * 50;
              const side = c.diff > 0 ? `left:50%;border-radius:0 4px 4px 0;background:var(--s2)` : `right:50%;border-radius:4px 0 0 4px;background:var(--s1)`;
              return `<button type="button" class="mr-chg" data-act="mr-cat" data-c="${esc(c.id)}"><span>${esc(c.name || NONE)}</span><b>${c.diff > 0 ? "+" : "−"}${M(c.diff)}</b>
                <i class="mr-bar"><i style="width:${w.toFixed(1)}%;${side}"></i></i><span class="s">most ${M(c.total)}, szokásos ${M(c.usual)}</span></button>`;
            })
            .join("")}`;
    return `${head}${summary}${flow}<div class="card"><h2>Mi változott?</h2>${changes}</div>`;
  }

  // Kerek összeg fillér nélkül, törhetetlen szóközökkel.
  _whole(value, currency) {
    const key = `0:${currency}`;
    this._fmts = this._fmts || {};
    if (!this._fmts[key]) {
      try {
        this._fmts[key] = new Intl.NumberFormat("hu-HU", { style: "currency", currency, minimumFractionDigits: 0, maximumFractionDigits: 0, useGrouping: "always" });
      } catch (err) {
        this._fmts[key] = new Intl.NumberFormat("hu-HU", { maximumFractionDigits: 0 });
      }
    }
    return this._fmts[key].format(value || 0).replace(/ /g, "\u00a0");
  }

  // A hónap hét legnagyobb főkategóriája, a többi összevonva.
  _reviewRows(rv) {
    const all = rv.rows.filter((x) => x.total > 0).map((x) => ({ ...x, key: String(x.id) }));
    if (all.length <= 8) return all;
    const rest = all.slice(7);
    return [...all.slice(0, 7), { key: "rest", name: "Többi", color: 0, total: rest.reduce((a, x) => a + x.total, 0), children: rest.map((x) => ({ id: x.id, name: x.name, total: x.total, group: "category_top" })) }];
  }

  _reviewBars(rv, W) {
    const H = 180, base = H - 24, top = 26, slot = W / rv.months.length;
    // A kiugró bevétel (pl. egyszeri jóváírás) ne nyomja össze a többi oszlopot: a léc tetején, felirattal jelenik meg.
    const exp = Math.max(...rv.months.map((m) => m.expense));
    const inc = rv.months.map((m) => m.income);
    const max = Math.max(exp, ...inc.filter((v) => !exp || v <= exp * 1.5), 1);
    const compact = new Intl.NumberFormat("hu-HU", { notation: "compact", maximumFractionDigits: 1 });
    const y = (v) => base - ((base - top) * v) / max;
    const bars = rv.months.map((m, i) => {
      const [yy, mm] = m.month.split("-").map(Number);
      const bw = Math.min(46, slot * 0.6), x = i * slot + (slot - bw) / 2, on = m.month === rv.month, h = base - y(m.expense), over = m.income > max;
      const iy = over ? top - 8 : y(m.income);
      const tip = `${yy}. ${MONTHS[mm - 1]}: bevétel ${this._whole(m.income, rv.currency)}, kiadás ${this._whole(m.expense, rv.currency)}`;
      return `<g data-act="mr-go" data-m="${m.month}" tabindex="0" role="button" aria-label="${esc(tip)}"><title>${esc(tip)}</title><rect x="${i * slot}" y="0" width="${slot}" height="${H}" fill="transparent"/>
        ${h > 1 ? `<rect x="${x}" y="${base - h}" width="${bw}" height="${h}" rx="${Math.min(4, h / 2)}" style="fill:var(--s2)" opacity="${on ? 1 : 0.4}"/>` : ""}
        ${m.income > 0 ? `<rect x="${x - 5}" y="${iy - 1.5}" width="${bw + 10}" height="3" class="mr-ink"/>` : ""}
        ${over ? `<text class="q" x="${x + bw / 2}" y="${iy - 6}" text-anchor="middle">${esc(compact.format(m.income))} ↑</text>` : ""}
        <text class="${on ? "on" : "q"}" x="${x + bw / 2}" y="${H - 6}" text-anchor="middle">${MONTH_SHORT[mm - 1]}</text></g>`;
    });
    return `<svg class="mr-svg" viewBox="0 0 ${W} ${H}" style="max-width:${W}px">${bars.join("")}</svg>
      <div class="legend"><span><i style="background:var(--s2)"></i>kiadás</span><span><i class="mr-dash"></i>bevétel</span></div>`;
  }

  _reviewFlow(rv, rows, W, picked) {
    const out = rows.map((x) => ({ key: x.key, name: x.name || NONE, v: x.total, color: `var(--s${x.color})` }));
    const all = rv.sources.filter((x) => x.total > 0);
    const big = all.filter((x) => x.total >= rv.income * 0.03).slice(0, 5);
    const src = big.map((x) => ({ name: x.name || NONE, v: x.total, color: "var(--s0)" }));
    const small = all.reduce((a, x) => a + x.total, 0) - big.reduce((a, x) => a + x.total, 0);
    if (small >= 1) src.push({ name: "Egyéb bevétel", v: small, color: "var(--s0)" });
    const sum = (list) => list.reduce((a, x) => a + x.v, 0);
    const gap = sum(src) - sum(out);
    if (gap <= -1) src.push({ name: "Korábbi pénzből", v: -gap, color: "var(--s8)" });
    else if (gap >= 1) out.push({ name: "Megmaradt", v: gap, color: "var(--s6)" });
    const P = 300, sc = P / Math.max(sum(src), sum(out), 1), bar = 9, R = Math.min(150, Math.max(106, W * 0.3)), xr = W - R, xm = xr * (W < 480 ? 0.66 : 0.5);
    const place = (list, min) => {
      let y = 6;
      return list.map((x) => {
        const h = Math.max(2, x.v * sc), p = Math.max(h + 8, min), o = y + (p - h) / 2;
        y += p;
        return { ...x, h, y: o };
      });
    };
    const right = place(out, 40), left = place(src, 44);
    const H = Math.max(...[...right, ...left].map((x) => x.y + Math.max(x.h, 36)), P) + 14;
    const mid = (H - P) / 2;
    const ribbon = (x0, y0, x1, y1, h0, h1) => {
      const c = (x0 + x1) / 2;
      return `M${x0} ${y0}C${c} ${y0} ${c} ${y1} ${x1} ${y1}V${y1 + h1}C${c} ${y1 + h1} ${c} ${y0 + h0} ${x0} ${y0 + h0}Z`;
    };
    let y = mid, svg = "", labels = "";
    for (const l of left) {
      const h = l.v * sc, cy = l.y + l.h / 2;
      svg += `<path d="${ribbon(0, l.y, xm, y, l.h, h)}" style="fill:${l.color}" opacity=".32"/><rect x="0" y="${l.y}" width="${bar}" height="${l.h}" style="fill:${l.color}"/>`;
      const fits = l.name.length * 7 <= xm - bar - 10;
      const words = fits ? [l.name] : l.h > 50 && l.name.includes(" ") ? [l.name.slice(0, l.name.indexOf(" ")), l.name.slice(l.name.indexOf(" ") + 1)] : [this._cut(l.name, Math.floor((xm - bar - 10) / 7))];
      labels += words.map((w, i) => `<text x="${bar + 7}" y="${cy - 2 - (words.length - 1 - i) * 16}">${esc(w)}</text>`).join("") + `<text x="${bar + 7}" y="${cy + 14}">${this._whole(l.v, rv.currency)}</text>`;
      y += h;
    }
    y = mid;
    for (const r of right) {
      const h = r.v * sc, cy = r.y + r.h / 2;
      svg += `<g ${r.key ? `data-act="mr-cat" data-c="${esc(r.key)}" tabindex="0" role="button" aria-label="${esc(r.name)}" class="${picked === r.key ? "on" : ""}"` : ""}><rect x="${xr}" y="${cy - 19}" width="${R}" height="38" fill="transparent"/>
        <path d="${ribbon(xm + bar, y, xr, r.y, h, r.h)}" style="fill:${r.color}"/><rect x="${xr}" y="${r.y}" width="${bar}" height="${r.h}" style="fill:${r.color}"/>
        <text x="${xr + bar + 7}" y="${cy - 3}">${esc(this._cut(r.name, Math.floor((R - bar - 7) / 6.6)))}</text><text class="q" x="${xr + bar + 7}" y="${cy + 13}">${this._whole(r.v, rv.currency)}</text></g>`;
      y += h;
    }
    return `<svg class="mr-svg mr-flow" viewBox="0 0 ${W} ${H.toFixed(0)}">${svg}<rect x="${xm}" y="${mid}" width="${bar}" height="${P}" class="mr-ink"/>${labels}</svg>`;
  }

  _cut(text, n) {
    return text.length > n ? `${text.slice(0, Math.max(n - 1, 3))}…` : text;
  }

  _viewReports() {
    const r = this._rep;
    if (r.mode === "month") return this._reviewView(this._data.review);
    const thenBy = { "": "Nincs", ...GROUP };
    const curs = [...new Set(this._boot.accounts.map((a) => a.currency))];
    const curSel =
      curs.length > 1
        ? `<label>Pénznem<select data-rep="currency">${curs
            .concat(["ALL"])
            .map(
              (c) =>
                `<option value="${esc(c)}" ${c === this._repCurrency(r.currency) ? "selected" : ""}>${
                  c === "ALL" ? `Mind, ${esc(this._currency)}-ra váltva` : esc(c)
                }</option>`
            )
            .join("")}</select></label>`
        : "";
    const statement = r.mode === "statement" || r.mode === "drill";
    const groupControls = statement
      ? ""
      : `<label>Típus<select data-rep="kind">${this._mapOptions({ expense: "Kiadás", income: "Bevétel" }, r.kind)}</select></label>
        <label>Csoportosítás<select data-rep="group_by">${this._mapOptions(GROUP, r.group_by)}</select></label>
        <label>Azon belül<select data-rep="then_by" ${r.monthly ? "disabled" : ""}>${this._mapOptions(thenBy, r.then_by)}</select></label>`;
    this._bar = this._periodBar("rep");
    const controls = `<div class="card"><div class="filters">
        <label>Nézet<select data-rep="mode">${this._mapOptions(REP_MODE, r.mode)}</select></label>
        ${groupControls}
        <label>Számla<select data-rep="account_id">${this._options(this._boot.accounts, r.account_id, "Mind")}</select></label>
        ${curSel}
      </div>
      ${
        statement
          ? ""
          : `<label class="check" style="margin-top:10px"><input type="checkbox" data-rep="monthly" ${r.monthly ? "checked" : ""}> Havi bontás táblázatban</label>`
      }
      <div class="actions"><button type="button" class="btn" data-act="print-open" title="Pénztárkönyv, naplófőkönyv vagy költséghely-kimutatás nyomtatása, PDF">Nyomtatás</button></div>
      </div>`;
    if (r.mode === "drill") return controls + this._drillView(this._data.statement);
    if (statement) return controls + this._statementView(this._data.statement);
    return controls + (this._data.monthly ? this._reportMonthly(this._data.monthly) : this._reportTable(this._data.report));
  }

  // ------------------------------------------------------ időszakválasztó

  // Az érvényes időszak [kezdő, záró] napja; null, ha nincs szűrés.
  _perRange(key) {
    const p = this._per[key];
    const now = new Date();
    const y = now.getFullYear(), m = now.getMonth(), day = now.getDate();
    if (p.kind === "custom") return [p.from, p.to];
    if (p.kind === "quick") {
      const [unit, n] = QUICK[p.q].span;
      if (unit === "d") return [iso(new Date(y, m, day - n + 1)), iso(now)];
      // Hónap végén (pl. aug. 31.) a rövidebb hónap utolsó napjától számolunk.
      const last = new Date(y, m - n + 1, 0).getDate();
      return [iso(new Date(y, m - n, Math.min(day, last) + 1)), iso(now)];
    }
    if (p.kind !== "unit") return null;
    if (p.unit === "day") return [iso(new Date(y, m, day + p.off)), iso(new Date(y, m, day + p.off))];
    if (p.unit === "week") {
      const monday = day - ((now.getDay() + 6) % 7) + p.off * 7;
      return [iso(new Date(y, m, monday)), iso(new Date(y, m, monday + 6))];
    }
    if (p.unit === "year") return [`${y + p.off}-01-01`, `${y + p.off}-12-31`];
    return [iso(new Date(y, m + p.off, 1)), iso(new Date(y, m + p.off + 1, 0))];
  }

  _perDay(value) {
    return value === today() ? "Ma" : value.replace(/-/g, ". ") + ".";
  }

  _perLabel(key) {
    const p = this._per[key];
    if (p.kind === "quick") return QUICK[p.q].label;
    const range = this._perRange(key);
    if (!range) return "Minden nap";
    if (p.kind === "custom") return `${this._perDay(range[0])} – ${this._perDay(range[1])}`;
    return this._perUnit(p, range);
  }

  _perUnit(p, range) {
    if (!p.off) return UNIT[p.unit];
    const [y, m, d] = range[0].split("-").map(Number);
    if (p.unit === "year") return String(y);
    if (p.unit === "month") return `${y}. ${MONTHS[m - 1]}`;
    if (p.unit === "day") return p.off === -1 ? "Tegnap" : `${y}. ${MONTH_SHORT[m - 1]} ${d}.`;
    const [, m2, d2] = range[1].split("-").map(Number);
    return p.off === -1 ? "Előző hét" : `${MONTH_SHORT[m - 1]} ${d}. – ${m2 === m ? "" : `${MONTH_SHORT[m2 - 1]} `}${d2}.`;
  }

  _perSet(key, change) {
    const p = Object.assign(this._per[key], change);
    this._perMenu = "";
    if (key === "acc" && p.kind === "quick") {
      try {
        localStorage.setItem("hu_penzugyek_acc_period", p.q);
      } catch (err) {
        // a választás megjegyzése nem létfontosságú
      }
    }
    if (key === "tx") {
      const [from, to] = this._perRange("tx") || ["", ""];
      Object.assign(this._txFilter, { date_from: from, date_to: to });
      this._txLimit = 300;
    }
    this._render(); // a gomb azonnal átvált, az adatok utána jönnek
    if (key === "prn" || key === "flt") return;
    this._run(async () => {
      await this._loadView();
      this._render();
    });
  }

  // Alsó, oldalra lapozható sáv: gyors időszakok, léptethető nap–hét–hónap–év, egyéni napok. inner: másik sávon belül áll.
  _periodBar(key, inner) {
    const p = this._per[key];
    const quick = Object.entries(QUICK)
      .map(([k, v]) => `<button type="button" class="${p.kind === "quick" && p.q === k ? "on" : ""}" data-act="per-quick" data-key="${key}" data-q="${k}" aria-label="${v.label}" aria-pressed="${p.kind === "quick" && p.q === k}">${v.short}</button>`)
      .join("");
    const on = p.kind === "unit";
    const unit = on ? p : { unit: p.unit || "month", off: 0 };
    const label = on ? this._perUnit(p, this._perRange(key)) : UNIT[unit.unit];
    const step = (n, text, sign, off) => `<button type="button" data-act="per-step" data-key="${key}" data-step="${n}" aria-label="${text}" ${off ? "disabled" : ""}>${sign}</button>`;
    const range = this._perRange(key) || ["", ""];
    const date = (which, value, text) =>
      `<label><span>${value ? this._perDay(value) : text}</span><input type="date" data-act="per-date" data-per="${which}" data-key="${key}" value="${value}" aria-label="${text}"></label>`;
    const menu = this._perMenu === key
      ? `<div class="pb-menu">${Object.entries(UNIT).map(([k, v]) => `<button type="button" class="${on && p.unit === k && !p.off ? "on" : ""}" data-act="per-unit" data-key="${key}" data-u="${k}">${v}</button>`).join("")}</div>`
      : "";
    const dots = ["Gyors időszakok", "Léptethető időszak", "Egyéni időszak"]
      .map((t, i) => `<button type="button" class="${i === p.page ? "on" : ""}" data-act="per-page" data-n="${i}" aria-label="${t}"></button>`)
      .join("");
    const body = `<div class="pb">${menu}<div class="pb-track" data-key="${key}">
        <div class="pb-page"><div class="pb-seg quick">${quick}</div></div>
        <div class="pb-page"><div class="pb-seg step ${on ? "act" : ""}">${step(-1, "Előző időszak", "‹")}<button type="button" class="mid" data-act="per-menu" data-key="${key}" aria-haspopup="true" aria-expanded="${this._perMenu === key}">${esc(label)} <i>▼</i></button>${step(1, "Következő időszak", "›", unit.off >= 0)}</div></div>
        <div class="pb-page"><div class="pb-seg step ${p.kind === "custom" ? "act" : ""}">${date("from", range[0], "Kezdő nap")}<span class="mid dash">–</span>${date("to", range[1], "Záró nap")}</div></div>
      </div><div class="pb-dots">${dots}</div></div>`;
    return inner ? body : `<div class="tbar">${body}</div>`;
  }

  // Ugyanaz a sáv olyan nézethez, amely mindig egy egész hónapot mutat.
  _monthBar(key, month, first, last) {
    const [y, m] = month.split("-").map(Number);
    const at = (n) => iso(new Date(y, m - 1 + n, 1)).slice(0, 7);
    const now = today().slice(0, 7);
    const name = (v) => `${v.slice(0, 4)}. ${MONTHS[Number(v.slice(5)) - 1]}`;
    const arrow = (v, text, sign, off) => `<button type="button" data-act="per-go" data-key="${key}" data-m="${v}" aria-label="${text}" ${off ? "disabled" : ""}>${sign}</button>`;
    let menu = "";
    if (this._perMenu === key) {
      const [ny, nm] = now.split("-").map(Number);
      const list = Array.from({ length: 24 }, (_, i) => iso(new Date(ny, nm - 1 - i, 1)).slice(0, 7)).filter((v) => !first || v >= first);
      menu = `<div class="pb-menu">${list.map((v) => `<button type="button" class="${v === month ? "on" : ""}" data-act="per-go" data-key="${key}" data-m="${v}">${name(v)}</button>`).join("")}</div>`;
    }
    return `<div class="tbar"><div class="pb">${menu}<div class="pb-page"><div class="pb-seg step act">${arrow(at(-1), "Előző hónap", "‹", first && month <= first)}<button type="button" class="mid" data-act="per-menu" data-key="${key}" aria-haspopup="true" aria-expanded="${this._perMenu === key}">${name(month)} <i>▼</i></button>${arrow(at(1), "Következő hónap", "›", last && month >= last)}</div></div></div></div>`;
  }

  _repParams() {
    const r = this._rep;
    const [from, to] = this._perRange("rep");
    return {
      date_from: from,
      date_to: to,
      account_ids: r.account_id ? [Number(r.account_id)] : [],
      currency: this._repCurrency(r.currency),
    };
  }

  // Kategóriák lépésenkénti lefúrása: szintenként sávok, a legalsó szinten a bizonylatok.
  _drillView(st) {
    if (!st) return "";
    const M = (v) => this._money(v, st.currency);
    let exp = st.expense.tree;
    let inc = st.income.tree;
    let parentId;
    const crumbs = [];
    for (const id of this._rep.path || []) {
      const e = exp.find((n) => n.id === id && n.children.length);
      const i = inc.find((n) => n.id === id && n.children.length);
      if (!e && !i) break;
      crumbs.push((e || i).name);
      exp = e ? e.children : [];
      inc = i ? i.children : [];
      parentId = id;
    }
    this._rep.path = (this._rep.path || []).slice(0, crumbs.length);
    const items = new Map();
    const add = (nodes, side) =>
      nodes.forEach((n) => {
        const general = crumbs.length > 0 && n.id === parentId;
        const key = `${n.id}:${general ? "g" : ""}`;
        const item = items.get(key) || { id: n.id, name: n.name, general, has: false };
        item[side] = n;
        item.has = item.has || n.children.length > 0;
        items.set(key, item);
      });
    add(exp, "exp");
    add(inc, "inc");
    const list = [...items.values()].sort(
      (a, b) => Math.max(b.exp ? b.exp.total : 0, b.inc ? b.inc.total : 0) - Math.max(a.exp ? a.exp.total : 0, a.inc ? a.inc.total : 0)
    );
    const max = Math.max(1, ...list.map((it) => Math.max(it.exp ? Math.abs(it.exp.total) : 0, it.inc ? Math.abs(it.inc.total) : 0)));
    const rows = list
      .map((it) => {
        const name = it.name === null ? NONE : it.general ? `Általános – ${it.name}` : it.name;
        const group = it.has || it.id === null ? "category_tree" : "category";
        const key = it.id === null ? "null" : it.id;
        const bar = (node, kind) =>
          node && (node.total || node.prev)
            ? `<div style="display:flex;gap:8px;align-items:center;margin-top:3px">
                <div class="grow"><div class="bar" style="margin:0;background:var(--${kind === "expense" ? "s2" : "s1"});width:${Math.max(1, Math.round((Math.abs(node.total) / max) * 100))}%"></div></div>
                <div class="amt link ${kind === "expense" ? "neg" : "pos"}" data-act="drill" data-kind="${kind}" data-g="${group}" data-k="${key}" data-title="${esc(name)}">${kind === "expense" ? "−" : "+"}${M(node.total)}</div>
                ${this._pct(node.total, node.prev, kind === "expense")}</div>`
            : "";
        const firstKind = it.exp && it.exp.total ? "expense" : "income";
        const nameAttrs = it.has
          ? `data-act="drill-into" data-id="${key}"`
          : `data-act="drill" data-kind="${firstKind}" data-g="${group}" data-k="${key}" data-title="${esc(name)}"`;
        return `<div class="row"><div class="grow">
          <div class="t name" style="cursor:pointer;font-weight:500" ${nameAttrs}>${it.has ? "▸ " : ""}${esc(name)}</div>
          ${bar(it.exp, "expense")}${bar(it.inc, "income")}</div></div>`;
      })
      .join("");
    const trail = ["Összes", ...crumbs]
      .map((c, i) =>
        i === crumbs.length ? `<b>${esc(c)}</b>` : `<span class="link" data-act="drill-to" data-depth="${i}">${esc(c)}</span>`
      )
      .join(" › ");
    const sum = (nodes) => nodes.reduce((a, n) => a + n.total, 0);
    return `<div class="card"><h2>Kategóriák szerint</h2>
      <div class="s">${esc(st.date_from)} – ${esc(st.date_to)}. A névre koppintva egy szinttel lejjebb lépsz, a legalsó szinten (vagy bármelyik összegre koppintva) a bizonylatok jelennek meg.</div>
      ${this._fxNote(st)}
      <div style="margin:8px 0">${trail}</div>
      ${rows || `<div class="empty">Ebben az időszakban nincs adat.</div>`}
      <div class="sect"><span class="grow">Ezen a szinten</span><span class="amt pos">+${M(sum(inc))}</span><span class="amt neg">−${M(sum(exp))}</span></div></div>`;
  }

  _pct(cur, prev, goodWhenDown) {
    if (!prev) return `<span class="pct s">—</span>`;
    const p = Math.round(((cur - prev) / Math.abs(prev)) * 100);
    const good = goodWhenDown ? p <= 0 : p >= 0;
    return `<span class="pct ${good ? "pos" : "neg"}">${p > 0 ? "+" : ""}${p}%</span>`;
  }

  _treeRows(nodes, kind, depth, parentId, M) {
    return nodes
      .map((n) => {
        const key = `${kind}:${n.id}`;
        const has = n.children.length > 0;
        const open = has && this._expanded.has(key);
        const general = depth > 0 && n.id === parentId;
        const name = n.name === null ? NONE : general ? `Általános – ${n.name}` : n.name;
        // Szülősorra a teljes ágat, levélre és „Általános” sorra csak a saját tételeit mutatjuk.
        const group = has || n.id === null ? "category_tree" : "category";
        const drill = `data-act="drill" data-kind="${kind}" data-g="${group}" data-k="${n.id === null ? "null" : n.id}" data-title="${esc(name)}"`;
        const nameAttrs = has ? `data-act="tree-toggle" data-key="${key}"` : drill;
        return `<div class="trow" style="padding-left:${depth * 16}px">
            <div class="grow t name" ${nameAttrs}>${has ? (open ? "▾ " : "▸ ") : ""}${esc(name)}</div>
            <div class="amt link" ${drill}>${M(n.total)}</div>${this._pct(n.total, n.prev, kind === "expense")}</div>
          ${open ? this._treeRows(n.children, kind, depth + 1, n.id, M) : ""}`;
      })
      .join("");
  }

  _statementView(st) {
    if (!st) return "";
    const M = (v) => this._money(v, st.currency);
    const avg = (total, n) => (n ? M(total / n) : "—");
    const inc = st.income;
    const exp = st.expense;
    const cash = `<div class="card"><h2>Cash flow</h2>
      <div class="s">${esc(st.date_from)} – ${esc(st.date_to)} · előző időszak: ${esc(st.prev_from)} – ${esc(st.prev_to)}</div>
      ${this._fxNote(st)}
      <div class="scroll"><table>
        <tr><th></th><th>Bevételek</th><th>Kiadások</th></tr>
        <tr><td>Darabszám</td><td>${inc.count}</td><td>${exp.count}</td></tr>
        <tr><td>Átlag (nap)</td><td>${M(inc.total / st.days)}</td><td>${M(exp.total / st.days)}</td></tr>
        <tr><td>Átlag (bizonylat)</td><td>${avg(inc.total, inc.count)}</td><td>${avg(exp.total, exp.count)}</td></tr>
        <tr><td class="sum">Összesen</td><td class="sum pos">${M(inc.total)}</td><td class="sum neg">${M(exp.total)}</td></tr>
      </table></div>
      <div class="sect"><span class="grow">Pénzforgalom</span>
        <span class="amt ${st.net < 0 ? "neg" : "pos"}">${M(st.net)}</span>${this._pct(st.net, st.prev_net, false)}</div>
      <div class="s" style="margin-top:4px">Előző időszak pénzforgalma: ${M(st.prev_net)}</div></div>`;
    const side = (title, data, kind) =>
      `<div class="sect"><span class="grow">${title}</span><span class="amt">${M(data.total)}</span>${this._pct(data.total, data.prev, kind === "expense")}</div>
       ${this._treeRows(data.tree, kind, 0, undefined, M) || `<div class="empty">Ebben az időszakban nincs adat.</div>`}`;
    return `${cash}<div class="card"><h2>Bevétel és kiadás kategóriánként</h2>
      <div class="s">A névre koppintva lenyílik az ág, az összegre koppintva megjelennek a mögötte lévő bizonylatok. A százalék az előző időszakhoz mért változás.</div>
      ${side("Bevételek", inc, "income")}${side("Kiadások", exp, "expense")}</div>`;
  }

  async _openEntries(kind, filters, title, review) {
    // A Havi körképből a megjelenített hónap tételei nyílnak meg, nem a többi nézet időszaka.
    const range = review ? { date_from: review.date_from, date_to: review.date_to, currency: this._repCurrency("") } : this._repParams();
    const data = await this._api("entries", { ...range, kind, filters, limit: 300 });
    this._dlg = { type: "entries", title: title || "Bizonylatok", data };
    this._render();
  }

  _dialogEntries(d) {
    const items = d.data.items;
    const sign = d.data.kind === "expense" ? "−" : "+";
    const rows = items
      .map((e) => {
        const top = esc(e.account_name) + (e.cost_center_name ? ` <span class="c-cc">${esc(e.cost_center_name)}</span>` : "");
        let main = `<b>${esc(e.category_name ? e.category_name.split(" › ").pop() : NONE)}</b>`;
        if (e.partner_name) main += ` <span class="c-par">${esc(e.partner_name)}</span>`;
        if (e.location_name) main += ` <span class="c-loc">${esc(e.location_name)}</span>`;
        if (e.note) main += ` ${esc(e.note)}`;
        return `<div class="row click" data-act="tx-edit" data-id="${e.tx_id}">
          <div class="grow"><div class="s t">${top}</div><div class="t">${main}</div>
            <div class="s t">${esc(this._fmtDate(e.date, e.time))}</div></div>
          <div class="amt ${d.data.kind === "expense" ? "neg" : "pos"}">${sign}${this._money(e.amount, e.currency)}</div></div>`;
      })
      .join("");
    return `<div class="s">${items.length} tételsor${d.data.truncated ? " (csak az első 300 látszik)" : ""}. Egy sorra koppintva megnyílik a bizonylat.</div>
      ${rows || `<div class="empty">Nincs tételsor.</div>`}`;
  }

  _groupName(row) {
    return row.name === null || row.name === undefined ? NONE : row.name;
  }

  _childName(row, child) {
    // Főkategórián belül a kategória útvonalából elhagyjuk az ismétlődő előtagot.
    const name = this._groupName(child);
    const parent = this._groupName(row);
    if (this._rep.group_by !== "category_top" || this._rep.then_by !== "category") return name;
    if (name === parent) return "(közvetlenül a főkategórián)";
    return name.startsWith(`${parent} › `) ? name.slice(parent.length + 3) : name;
  }

  _reportTable(rep) {
    if (!rep) return "";
    const M = (v) => this._money(v, rep.currency);
    const max = Math.max(...rep.rows.map((r) => Math.abs(r.total)), 1);
    const fxNote = this._fxNote(rep);
    const monthChart =
      this._rep.group_by === "month" && rep.rows.length > 1
        ? this._chart(
            "rep",
            this._months(rep.date_from, rep.date_to),
            [
              {
                name: this._rep.kind === "income" ? "Bevétel" : "Kiadás",
                color: this._rep.kind === "income" ? "var(--s1)" : "var(--s2)",
                values: this._months(rep.date_from, rep.date_to).map(
                  (m) => (rep.rows.find((r) => r.id === m) || {}).total || 0
                ),
              },
            ],
            false,
            rep.currency
          )
        : "";
    const delta = (cur, prev) => {
      if (!prev) return cur ? "előző időszakban nem volt" : "";
      const pct = Math.round(((cur - prev) / Math.abs(prev)) * 100);
      return `előző: ${M(prev)} (${pct > 0 ? "+" : ""}${pct}%)`;
    };
    const rows = rep.rows
      .map((row) => {
        const share = rep.total ? Math.round((row.total / rep.total) * 100) : 0;
        const children = row.children
          .map(
            (c) => `<div class="child"><div class="grow t">${esc(this._childName(row, c))}</div>
              <div class="amt link" data-act="drill" data-g="${this._rep.group_by}" data-k="${row.id === null ? "null" : esc(row.id)}" data-g2="${this._rep.then_by}" data-k2="${c.id === null ? "null" : esc(c.id)}" data-title="${esc(this._childName(row, c))}">${M(c.total)}</div></div>`
          )
          .join("");
        return `<div class="row"><div class="grow">
            <div style="display:flex;gap:10px"><div class="grow t">${esc(this._groupName(row))}</div>
              <div class="amt link" data-act="drill" data-g="${this._rep.group_by}" data-k="${row.id === null ? "null" : esc(row.id)}" data-title="${esc(this._groupName(row))}">${M(row.total)}</div></div>
            <div class="s">${share}% · ${delta(row.total, row.prev)}</div>
            <div class="bar" style="width:${Math.round((Math.abs(row.total) / max) * 100)}%"></div>
            ${children}</div></div>`;
      })
      .join("");
    return `<div class="card"><h2><span class="grow">${esc(rep.date_from)} – ${esc(rep.date_to)}</span>
        <span>${M(rep.total)}</span></h2>
        <div class="s">Előző időszak (${esc(rep.prev_from)} – ${esc(rep.prev_to)}): ${M(rep.prev_total)}</div>
        ${fxNote}${monthChart}
        ${rows || `<div class="empty">Ebben az időszakban nincs adat.</div>`}</div>`;
  }

  _fxNote(rep) {
    if (!rep.converted) return "";
    const missing = rep.missing_rates.length
      ? ` <span class="warn">Árfolyam híján kimaradt: ${esc(rep.missing_rates.join(", "))}.</span>`
      : "";
    const early = (rep.estimated_rates || [])
      .map((e) => `${e.count} ${esc(e.currency)} bizonylat régebbi a legelső ismert árfolyamnál (${this._fmtDate(e.first_rate)}), ezek azzal számolnak`)
      .join("; ");
    const estimated = early ? ` <span class="warn">Becslés: ${early}. Pontosításhoz vegyél fel korábbi árfolyamot.</span>` : "";
    return `<div class="s">Minden pénznem ${esc(rep.currency)}-ra váltva, a tétel napján érvényes árfolyamon.${missing}${estimated}</div>`;
  }

  _reportMonthly(rep) {
    const M = (v) => this._money(v, rep.currency);
    if (!rep.rows.length) {
      return `<div class="card"><div class="empty">Ebben az időszakban nincs adat.</div></div>`;
    }
    const head = rep.months.map((m) => `<th>${esc(m)}</th>`).join("");
    const rows = rep.rows
      .map(
        (row) => `<tr><td>${esc(this._groupName(row))}</td>
          ${row.values.map((v) => `<td>${v ? M(v) : ""}</td>`).join("")}
          <td class="sum">${M(row.total)}</td></tr>`
      )
      .join("");
    const totals = rep.totals.map((v) => `<td class="sum">${M(v)}</td>`).join("");
    const grand = rep.totals.reduce((a, v) => a + v, 0);
    // A hét legnagyobb csoport kap saját színt, a többi „Egyéb” néven összevonva.
    const top = rep.rows.slice(0, 7).map((row, i) => ({
      name: this._groupName(row),
      color: `var(--s${i + 1})`,
      values: row.values,
    }));
    const rest = rep.rows.slice(7);
    if (rest.length) {
      top.push({
        name: "Egyéb",
        color: "var(--s0)",
        values: rep.months.map((_, i) => rest.reduce((a, row) => a + row.values[i], 0)),
      });
    }
    return `<div class="card">${this._fxNote(rep)}${this._chart("stack", rep.months, top, true, rep.currency)}</div>
      <div class="card"><div class="scroll"><table>
        <tr><th>${GROUP[this._rep.group_by]}</th>${head}<th>Összesen</th></tr>${rows}
        <tr><td class="sum">Összesen</td>${totals}<td class="sum">${M(grand)}</td></tr>
      </table></div></div>`;
  }

  // Lenyitható kártya: alapból csak a cím és a darabszám látszik, a lista koppintásra nyílik.
  _fold(key, title, count, button, body) {
    const open = this._folds.has(key);
    return `<div class="card"><div class="foldh" data-act="fold" data-key="${key}" role="button" tabindex="0" aria-expanded="${open}">
        <svg class="foldi ${open ? "open" : ""}" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>
        <h2 class="grow" style="margin:0">${title}${count === null ? "" : ` <span class="s">(${count})</span>`}</h2>${button || ""}</div>
      ${open ? `<div class="foldb">${body}</div>` : ""}</div>`;
  }

  _viewMaster() {
    return Object.entries(MASTER)
      .map(([table, title]) => {
        const rows = this._boot[table]
          .map((item) => {
            const extra =
              table === "accounts"
                ? `<div class="amt">${this._money(item.balance, item.currency)}</div>`
                : "";
            const sub = [];
            if (table === "accounts") sub.push(ACC_TYPE[item.type] || "");
            if (item.archived) sub.push("archivált");
            return `<div class="row click ${item.archived ? "dim" : ""}" data-act="m-edit" data-table="${table}" data-id="${item.id}">
              <div class="grow" style="padding-left:${(item.depth || 0) * 16}px"><div class="t">${esc(item.name)}</div>
              ${sub.length ? `<div class="s">${sub.join(" · ")}</div>` : ""}</div>${extra}</div>`;
          })
          .join("");
        return this._fold(
          `m-${table}`,
          title,
          this._boot[table].length,
          `<button class="btn" data-act="m-new" data-table="${table}">+ Új</button>`,
          rows || `<div class="empty">Még nincs felvéve.</div>`
        );
      })
      .join("") + this._rezsiSettingsCard() + this._ratesCard() + this._bankCard() + `<div class="card"><h2>Importálás Financistóból</h2>
        <div class="s">Válaszd ki a Financisto biztonsági mentését (.backup). Átkerülnek a számlák, bizonylatok
          felosztással, partnerek, kategóriák, költséghelyek, helyek és az ütemezett tételek.</div>
        <input type="file" data-import="1" style="margin-top:8px"></div>
      ${this._safetyCard()}
      ${this._auditCard()}
      <div class="card"><h2>Megjelenítés</h2>
        <label>Az alsó műveletsáv megemelése (képpont)
          <input type="number" min="0" max="120" step="4" data-ui="gap" value="${this._gap}"></label>
        <div class="s">Ha a telefon navigációs sávja eltakarja a Bizonylatok fül alsó gombsorát, növeld ezt az értéket
          (általában 24–48 elég). Ezen az eszközön tárolódik.</div></div>`;
  }

  _ratesCard() {
    const b = this._boot;
    const foreign = [...new Set(b.accounts.map((a) => a.currency))].filter((c) => c !== b.currency);
    if (!foreign.length && !b.rates.length) return "";
    const rows = b.rates
      .map(
        (r) => `<div class="row click" data-act="r-edit" data-id="${r.id}">
          <div class="grow"><div class="t">1 ${esc(r.currency)} = ${this._money(r.rate, b.currency)}</div>
          <div class="s">${esc(r.date)}-tól érvényes</div></div></div>`
      )
      .join("");
    return this._fold(
      "rates",
      "Árfolyamok",
      b.rates.length,
      `<button class="btn" data-act="r-new">+ Új</button>`,
      `<div class="s">Az átszámított összesítésekhez. Egy tételre az aznap érvényes (annál nem későbbi) árfolyam vonatkozik.</div>
      ${rows || `<div class="empty">Még nincs árfolyam megadva.</div>`}`
    );
  }

  _openRate(rate) {
    const b = this._boot;
    const r = rate || {};
    const foreign = [...new Set(b.accounts.map((a) => a.currency))].filter((c) => c !== b.currency);
    this._dlg = {
      type: "simple",
      title: r.id ? "Árfolyam szerkesztése" : "Új árfolyam",
      v: { currency: r.currency || foreign[0] || "", date: r.date || today(), rate: r.rate ? String(r.rate) : "" },
      fields: [
        { key: "currency", label: "Pénznem (pl. EUR)", type: "text" },
        { key: "date", label: "Ettől a naptól érvényes", type: "date" },
        { key: "rate", label: `1 egység ára ${b.currency}-ban`, type: "money" },
      ],
      onSave: async (v) => {
        await this._api("rate_save", { id: r.id || null, currency: v.currency, date: v.date, rate: num(v.rate) });
      },
      onDelete: r.id
        ? async () => {
            await this._api("rate_delete", { id: r.id });
          }
        : null,
      deleteText: "Az árfolyam törlődik.",
    };
    this._render();
  }

  // -------------------------------------------------------------- dialógus

  _renderDialog() {
    const d = this._dlg;
    if (d.type === "sched") return this._dialogSched(d);
    if (d.type === "bank") return this._dialogBank(d);
    if (d.type === "accsort") return this._dialogAccSort(d);
    if (d.type === "print") return this._dialogPrint(d);
    if (d.type === "filter") return this._dialogFilter(d);
    if (d.type === "html") {
      return `<div class="overlay"><div class="dlg"><h2>${esc(d.title)}</h2>${d.html}
        <div class="actions"><button class="btn primary" data-act="dlg-close">Bezár</button></div></div></div>`;
    }
    if (d.type === "entries") {
      return `<div class="overlay"><div class="dlg"><h2>${esc(d.title)}</h2>${this._dialogEntries(d)}
        <div class="actions"><button class="btn primary" data-act="dlg-close">Bezár</button></div></div></div>`;
    }
    const inner = d.type === "tx" ? this._dialogTx(d) : this._dialogSimple(d);
    const isTx = d.type === "tx" && d.mode === "tx";
    const icon = (cls, act, title, path) =>
      `<button type="button" class="ib ${cls}" data-act="${act}" title="${title}" aria-label="${title}"><svg viewBox="0 0 24 24" aria-hidden="true" style="stroke-width:2">${path}</svg></button>`;
    // A bizonylatnál a törlés kuka, a másolat dupla lap ikon; a Mégse szöveg marad.
    const del = !d.onDelete
      ? ""
      : isTx
        ? icon("minus left", "dlg-del", "Törlés", IB.trash)
        : `<button class="btn left" data-act="dlg-del">Törlés</button>`;
    return `<div class="overlay"><div class="dlg"><h2>${esc(d.title)}</h2>${inner}
      <div class="actions ${isTx ? "tight" : ""}">${del}
        ${isTx && d.v.id ? icon("split", "tx-copy", "Másolat készítése", IB.copy) : ""}
        <button class="btn" data-act="dlg-close">Mégse</button>
        ${isTx && !d.ext ? `<button class="btn" data-act="dlg-save-new" title="Mentés, majd új bizonylat ugyanezzel a számlával, dátummal és időponttal">Mentés és új</button>` : ""}
        <button class="btn ${d.danger ? "danger" : "primary"}" data-act="dlg-save">${esc(d.saveLabel || "Mentés")}</button>
      </div></div></div>`;
  }

  _dialogSimple(d) {
    const fields = (d.fields || [])
      .map((f) => {
        const value = d.v[f.key];
        if (f.type === "checkbox") {
          return `<label class="check"><input type="checkbox" data-f="${f.key}" ${value ? "checked" : ""}> ${esc(f.label)}</label>`;
        }
        if (f.type === "checks") {
          const chosen = new Set(value || []);
          return `<div class="s">${esc(f.label)}</div><div class="checks">${f.items
            .map(
              (it) =>
                `<label class="check" style="padding-left:${(it.depth || 0) * 14}px"><input type="checkbox" data-fc="${f.key}" value="${it.id}" ${chosen.has(it.id) ? "checked" : ""}> ${esc(it.name)}</label>`
            )
            .join("")}</div>`;
        }
        if (f.type === "select" && f.combo) {
          return `<div class="frow"><div class="grow"><div class="flabel">${esc(f.label)}</div>${this._combo(f.label, `data-f="${f.key}"`, f.options)}</div></div>`;
        }
        if (f.type === "select") {
          return `<label>${esc(f.label)}<select data-f="${f.key}">${f.options}</select></label>`;
        }
        const attrs = f.type === "money" ? `type="text" inputmode="decimal"` : `type="${f.type || "text"}"`;
        return `<label>${esc(f.label)}<input ${attrs} data-f="${f.key}" value="${esc(value)}"></label>`;
      })
      .join("");
    return (d.text ? `<div style="white-space:pre-line">${esc(d.text)}</div>` : "") + fields;
  }

  _dialogTx(d) {
    const v = d.v;
    const b = this._boot;
    const sched = d.mode === "sched";
    const transfer = v.kind === "transfer";
    const dateFields = sched
      ? `<label>Megnevezés<input type="text" data-f="name" value="${esc(v.name)}"></label>
         <div class="grid2">
           <label>Következő esedékesség<input type="date" data-f="next_due" value="${esc(v.next_due)}"></label>
           <label>Ismétlődés<select data-f="freq">${this._mapOptions(FREQ, v.freq)}</select></label>
         </div>
         <div class="grid2">
           <label>Köz (pl. 2 = kéthavonta)<input type="number" min="1" data-f="interval_n" value="${esc(v.interval_n)}"></label>
           <label>Utolsó nap (nem kötelező)<input type="date" data-f="end_date" value="${esc(v.end_date)}"></label>
         </div>`
      : "";
    // A bizonylat fejléce a Financisto szerint: fizetési állapot, dátum, időpont.
    const header = sched
      ? ""
      : `<div class="hdr">
           <div class="hbtn hst ${v.status}" title="Fizetési állapot: ${esc(STATUS[v.status].replace(/^\S+ /, ""))}">${esc(STATUS[v.status].split(" ")[0])}
             <select data-f="status" data-rr="1" aria-label="Fizetési állapot">${this._mapOptions(STATUS, v.status)}</select></div>
           <div class="hbtn hdate" title="Dátum">${esc(this._longDate(v.date))}
             <input type="date" data-f="date" data-rr="1" aria-label="Dátum" value="${esc(v.date)}"></div>
           <div class="hbtn htime" title="Időpont">${esc(v.time ? v.time.replace(/^0/, "") : "–:–")}
             <input type="time" data-f="time" data-rr="1" aria-label="Időpont" value="${esc(v.time)}"></div>
         </div>`;
    // A törzs a Financisto tranzakció-űrlapja szerint: soronként felirat, alatta az érték, jobbra az
    // ikonok – piros mínusz: törlés, zöld plusz: új felvétele, kék megosztás: több tételsor.
    const ib = (cls, act, title, icon, extra = "") =>
      `<button type="button" class="ib ${cls}" data-act="${act}" ${extra} title="${title}" aria-label="${title}"><svg viewBox="0 0 24 24" aria-hidden="true">${icon}</svg></button>`;
    const minus = (field) => ib("minus", "fx-clear", "Törlés", IB.minus, `data-field="${field}"`);
    const plus = (table) => ib("plus", "fx-add", "Új felvétele", IB.plus, `data-table="${table}"`);
    const frow = (label, control, buttons = "") =>
      `<div class="frow"><div class="grow"><div class="flabel">${label}</div>${control}</div>${buttons}</div>`;
    const l0 = d.lines[0] || {};
    const cur = this._accCur(v.account_id);
    const sign = transfer
      ? ""
      : ib(`sign ${v.kind === "income" ? "plus" : "minus"}`, "fx-sign", v.kind === "income" ? "Bevétel (koppints a kiadáshoz)" : "Kiadás (koppints a bevételhez)", v.kind === "income" ? IB.plus : IB.minus);
    const rows = [];
    rows.push(frow("Típus", `<select data-f="kind" data-rr="1">${this._mapOptions(KIND, v.kind)}</select>`));
    rows.push(
      frow(
        transfer ? "Forrásszámla" : "Számla",
        this._combo("Számla", `data-f="account_id" data-rr="1"`, this._options(b.accounts, v.account_id, "Válassz…"))
      )
    );
    if (transfer) {
      rows.push(
        frow("Célszámla", this._combo("Célszámla", `data-f="to_account_id" data-rr="1"`, this._options(b.accounts, v.to_account_id, "Válassz…")))
      );
    } else {
      rows.push(
        frow(
          "Partner",
          `<div class="cmb"><input type="text" data-cmb="partners" data-f="partner_name" value="${esc(v.partner_name)}" placeholder="írd be a nevét" autocomplete="off" autocorrect="off" spellcheck="false" aria-label="Partner">
             ${this._comboMore()}<div class="cmbl" hidden></div></div>`,
          minus("partner_name") + plus("partners")
        )
      );
      rows.push(
        d.split
          ? frow("Kategória", `<div class="fval">[Megosztás…]</div>`, ib("split on", "fx-unsplit", "Megosztás megszüntetése", IB.split))
          : frow(
              "Kategória",
              this._catField(l0.category_id, "l0"),
              ib("split", "fx-split", "Megosztás több tételsorra", IB.split) + minus("l0:category_id") + plus("categories")
            )
      );
    }
    const amountRow = (label, field, value, lead, hint) =>
      frow(
        label,
        `<div style="display:flex;align-items:center;gap:4px">${lead}<input type="text" inputmode="decimal" data-f="${field}" value="${esc(value)}" placeholder="0" style="text-align:right;font-size:20px"></div>${hint}`,
        ib("", "calc-open", "Számológép", IB.calc, `data-target="${field}"`)
      );
    const fxOn = this._fxOn();
    if (!transfer && !sched) {
      rows.push(
        frow(
          "Pénznem",
          `<select data-f="orig_currency" data-rr="1"><option value="" ${fxOn ? "" : "selected"}>A számláéval megegyező</option>${this._currencies(cur)
            .filter((c) => c !== cur)
            .map((c) => `<option value="${esc(c)}" ${fxOn && c === v.orig_currency ? "selected" : ""}>${esc(c)}</option>`)
            .join("")}</select>`
        )
      );
    }
    if (fxOn) {
      const hints = this._fxHints();
      rows.push(amountRow(`Összeg (${esc(v.orig_currency)})`, "orig_amount", v.orig_amount, sign, `<div class="fxh" id="fx-h1">${esc(hints[0])}</div>`));
      rows.push(amountRow(`Összeg (${esc(cur)}) – ennyi megy le a számláról`, "amount", v.amount, "", `<div class="fxh" id="fx-h2">${esc(hints[1])}</div>`));
      rows.push(amountRow("Átváltási árfolyam", "fx_rate", v.fx_rate, "", `<div class="fxh">Mentéskor a nap árfolyamaként is rögzül.</div>`));
    } else {
      rows.push(amountRow(`Összeg (${esc(cur)})`, "amount", v.amount, sign, ""));
    }
    if (transfer && !sched && v.to_account_id && cur !== this._accCur(v.to_account_id)) {
      rows.push(
        frow(
          `Jóváírt összeg (${esc(this._accCur(v.to_account_id))})`,
          `<input type="text" inputmode="decimal" data-f="to_amount" value="${esc(v.to_amount)}" placeholder="0" style="text-align:right;font-size:20px">`,
          ib("", "calc-open", "Számológép", IB.calc, `data-target="to_amount"`)
        )
      );
    }
    if (v.kind === "expense" && !sched) {
      const src = this._voucherAccount();
      rows.push(
        frow(
          `Ebből utalvánnyal (${esc(cur)})`,
          `<input type="text" inputmode="decimal" data-f="voucher_amount" value="${esc(v.voucher_amount)}" placeholder="0" aria-label="Utalvánnyal fizetett összeg" style="text-align:right;font-size:20px">`,
          minus("voucher_amount") + ib("", "calc-open", "Számológép", IB.calc, `data-target="voucher_amount"`)
        )
      );
      // Csak akkor látszik, ha van utalványos rész: honnan van az utalvány, és mennyit kell még fizetni.
      rows.push(
        `<div id="vch" class="vch" hidden>${frow(
          "Honnan van az utalvány?",
          `<select data-f="voucher_account_id"><option value="${NEW_VOUCHER}" ${src === NEW_VOUCHER ? "selected" : ""}>Most kaptam (pl. palackvisszaváltás)</option>${this._options(this._voucherAccounts(), src)}</select>
           <div class="fxh" id="vch-h"></div>`
        )}<div class="vrest"><span id="vch-l"></span><b id="vch-r"></b></div></div>`
      );
    }
    if (!transfer && d.split) {
      const catName = (id) => (b.categories.find((c) => c.id === Number(id)) || {}).name || NONE;
      const ccName = (id) => (b.cost_centers.find((c) => c.id === Number(id)) || {}).name || "";
      rows.push(frow("Megosztatlan összeg", `<div id="remain" class="fval"></div>`, ib("plus", "ln-add", "Új tételsor", IB.plus)));
      rows.push(
        `<div class="splits">${
          d.lines
            .map(
              (l, i) => `<div class="row click" data-act="ln-edit" data-i="${i}">
                <div class="grow t"><b>${esc(catName(l.category_id))}</b>${l.cost_center_id ? ` <span class="c-cc">${esc(ccName(l.cost_center_id))}</span>` : ""}${l.note ? ` ${esc(l.note)}` : ""}</div>
                <div class="amt ${v.kind === "income" ? "pos" : "neg"}">${v.kind === "income" ? "+" : "−"}${this._money(num(l.amount), cur)}</div>
                ${ib("minus", "ln-del", "Tételsor törlése", IB.minus, `data-i="${i}"`)}</div>`
            )
            .join("") || `<div class="empty">Még nincs tételsor – a zöld plusszal adhatsz hozzá.</div>`
        }</div>`
      );
    }
    if (!transfer && !sched) {
      rows.push(
        frow(
          "Hely (helység, város vagy online)",
          this._combo("Hely", `data-f="location_id"`, this._options(b.locations, v.location_id, NONE)),
          minus("location_id") + plus("locations")
        )
      );
    }
    rows.push(frow("Megjegyzés", `<input type="text" data-f="note" value="${esc(v.note)}">`));
    if (!transfer) {
      rows.push(
        d.split
          ? frow(
              "Költséghely (projekt) – új tételsorokhoz",
              this._combo("Költséghely", `data-f="default_cc"`, this._options(b.cost_centers, v.default_cc, NONE)),
              minus("default_cc") + plus("cost_centers")
            )
          : frow(
              "Költséghely (projekt)",
              this._combo("Költséghely", `data-l0="cost_center_id"`, this._options(b.cost_centers, l0.cost_center_id, NONE)),
              minus("l0:cost_center_id") + plus("cost_centers")
            )
      );
    }
    const active = sched
      ? `<label class="check"><input type="checkbox" data-f="active" ${v.active ? "checked" : ""}> Aktív</label>`
      : "";
    return `${header}${dateFields}${rows.join("")}${active}${sched ? "" : this._docSection(d)}${this._extNote(d)}`;
  }

  // Utalvány bármely más, azonos pénznemű számláról mehet (pl. Utalványok, SZÉP-kártya).
  _voucherAccounts() {
    const v = this._dlg.v;
    const cur = this._accCur(v.account_id);
    return this._boot.accounts.filter(
      (a) => a.id !== Number(v.account_id) && a.currency === cur && (!a.archived || a.id === Number(v.voucher_account_id))
    );
  }

  // Honnan van az utalvány: kezdetben az „utalvány” nevű számla, ha van rajta pénz, különben most kapott.
  _voucherAccount() {
    const list = this._voucherAccounts();
    const own = this._dlg.v.voucher_account_id;
    const hit = own ? list.find((a) => a.id === Number(own)) : list.find((a) => /utalv/i.test(a.name) && a.balance > 0);
    return hit ? hit.id : NEW_VOUCHER;
  }

  // Az utalványos sor alatt: mennyi marad a fizető számlára, és mennyi van az utalványszámlán.
  _updateVoucher() {
    const d = this._dlg;
    const el = this._content.querySelector("#vch-h");
    if (!d || !el) return;
    const v = d.v;
    const cur = this._accCur(v.account_id);
    const acc = this._boot.accounts.find((a) => a.id === this._voucherAccount());
    const part = num(v.voucher_amount);
    const total = num(v.amount);
    const r2 = (n) => Math.round(n * 100) / 100;
    // Szerkesztéskor a már elszámolt rész visszaszámít: ennyi utalványból lehet gazdálkodni.
    const free = acc ? r2(acc.balance + (d.voucher && d.voucher.account_id === acc.id ? d.voucher.amount : 0)) : null;
    const over = part > total;
    const bad = over || (acc && part > free);
    const payer = this._boot.accounts.find((a) => a.id === Number(v.account_id));
    el.textContent = over
      ? "Az utalvány több, mint a vásárlás összege."
      : acc
        ? `${this._money(free, cur)} van rajta${bad ? ", ez kevesebb" : ""}.`
        : "Bevételként a program könyveli, külön nem kell rögzíteni.";
    el.classList.toggle("neg", Boolean(bad));
    this._content.querySelector("#vch").hidden = !part;
    this._content.querySelector("#vch-l").textContent = `Fizetendő${payer ? ` (${payer.name})` : ""}`;
    this._content.querySelector("#vch-r").textContent = this._money(Math.max(0, r2(total - part)), cur);
  }

  // Új bizonylatnál a partner legutóbbi kategóriája, költséghelye és helye kerül az üres mezőkbe.
  _partnerFill() {
    const d = this._dlg;
    const name = (d.v.partner_name || "").trim();
    if (!name || d.v.id || d.split || d.v.kind === "transfer") return;
    const known = this._boot.partners.some((p) => p.name.toLowerCase() === name.toLowerCase());
    if (!known) return;
    this._run(async () => {
      const res = await this._api("partner_defaults", { name });
      if (!res.found || this._dlg !== d || d.split) return;
      const line = d.lines[0];
      let filled = false;
      const put = (target, key, value) => {
        if (value && !target[key]) {
          target[key] = value;
          filled = true;
        }
      };
      put(line, "category_id", res.category_id);
      put(line, "cost_center_id", res.cost_center_id);
      if (d.mode === "tx") put(d.v, "location_id", res.location_id);
      if (filled) this._render();
    });
  }

  async _exportTx() {
    const res = await this._api("tx_export", this._txParams());
    const url = URL.createObjectURL(new Blob([res.csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = res.filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    this._toast(`${res.count} bizonylat exportálva: ${res.filename}`);
  }

  // ------------------------------------------------------------ nyomtatás

  // Az ablak a megnyitás helyéhez illő számlával és időszakkal indul.
  async _openPrint() {
    // Külön fájl, csak nyomtatáskor töltődik be; a változatszám a paneléval közös, így a kettő mindig összeillik.
    this._printer = this._printer || (await import(new URL(`print.js${new URL(import.meta.url).search}`, import.meta.url).href));
    const acc = this._accOpen || (this._view === "tx" ? this._txFilter.account_id : this._view === "reports" ? this._rep.account_id : "");
    const from = this._view === "tx" ? "tx" : this._accOpen && this._accMode === "chart" ? "acc" : "rep";
    let per = this._per[from];
    if (this._view === "reports" && this._rep.mode === "month" && this._data.review) {
      const [y, m] = this._data.review.month.split("-").map(Number);
      const now = new Date();
      per = { page: 1, kind: "unit", unit: "month", off: (y - now.getFullYear()) * 12 + m - 1 - now.getMonth() };
    } else if (!per.kind || (this._accOpen && from === "rep")) {
      per = { page: 1, kind: "unit", unit: "month", off: new Date().getDate() <= 10 ? -1 : 0 };
    }
    this._per.prn = { ...per };
    const first = this._boot.accounts.find((a) => !a.archived);
    // A költséghely szerinti kimutatásból a költséghely-nyomtatás nyílik meg.
    const center = this._view === "reports" && this._rep.mode !== "month" && [this._rep.group_by, this._rep.then_by].includes("cost_center");
    this._dlg = { type: "print", form: center ? "center" : acc || this._view === "tx" || this._accOpen ? "cashbook" : "journal", center: "", detail: "sum", account_id: acc || this._lastAccount || this._boot.last_account_id || (first ? first.id : "") };
    this._render();
  }

  _dialogPrint(d) {
    const book = d.form === "cashbook";
    const center = d.form === "center";
    const file = this._printer.needsPdf();
    return `<div class="overlay"><div class="dlg"><h2>Nyomtatás</h2>
      <label>Elrendezés<select data-prn="form">${this._mapOptions({ cashbook: "Pénztárkönyv (egy számla)", journal: "Naplófőkönyv (minden számla)", center: "Költséghely / projekt" }, d.form)}</select></label>
      ${book ? `<label>Számla<select data-prn="account_id">${this._options(this._boot.accounts, d.account_id)}</select></label>` : ""}
      ${center ? `<label>Költséghely (projekt)<select data-prn="center"><option value="">Mind</option>${this._options(this._boot.cost_centers, d.center)}<option value="none" ${d.center === "none" ? "selected" : ""}>Költséghely nélkül</option></select></label>
      <label>Részletesség<select data-prn="detail">${this._mapOptions({ sum: "Összesítő (kategóriánként)", rows: "Tételes (minden tétel)" }, d.detail)}</select></label>` : ""}
      <div class="s">${center ? "Bevétel és kiadás költséghelyenként, a végén összesen. Álló A4." : book ? "A számla bevételei és kiadásai időrendben, futó egyenleggel. Álló A4." : "Minden bizonylat, számlánként Tartozik és Követel oszloppal, a kiadás kategóriánként. Fekvő A4."}</div>
      <div><div class="s" style="margin-bottom:6px">Időszak: ${esc(this._printer.rangeText(...this._perRange("prn")))}</div>${this._periodBar("prn", true)}</div>
      <div class="actions"><button class="btn" data-act="dlg-close">Mégse</button>
        <button class="btn primary" data-act="print-go" ${d.busy ? "disabled" : ""}>${d.busy ? "Készül…" : file ? "PDF készítése" : "Nyomtatás"}</button></div></div></div>`;
  }

  async _print() {
    const d = this._dlg;
    if (d.busy) return;
    const P = this._printer;
    const [from, to] = this._perRange("prn");
    d.busy = true;
    this._render();
    try {
      const book = d.form === "cashbook";
      const center = d.form === "center";
      const data = await this._api(book ? "print_cashbook" : center ? "print_centers" : "print_journal", {
        date_from: from,
        date_to: to,
        ...(book ? { account_id: idOrNull(d.account_id) } : center ? { cost_center_id: d.center || null } : {}),
      });
      if (!(data.rows || data.groups).length) throw new Error("Ebben az időszakban nincs nyomtatható bizonylat.");
      const sheet = book ? P.cashbook(data) : center ? P.centers(data, d.detail === "rows") : P.journal(data);
      if (P.needsPdf()) {
        const { blob, pages } = await P.pdf(sheet);
        P.save(blob, sheet.name);
        this._toast(`Elkészült a PDF (${pages} oldal), a letöltések között találod.`);
      } else await P.print(sheet);
      if (this._dlg === d) this._dlg = null;
    } finally {
      d.busy = false;
      this._render();
    }
  }

  // ------------------------------------------------ devizában fizetett tétel
  _fxOn() {
    const d = this._dlg;
    if (!d || d.type !== "tx" || d.mode === "sched" || d.v.kind === "transfer") return false;
    return Boolean(d.v.orig_currency) && d.v.orig_currency !== this._accCur(d.v.account_id);
  }

  _currencies(first) {
    const b = this._boot;
    const all = [first, b.currency, ...b.accounts.map((a) => a.currency), ...b.rates.map((r) => r.currency), "EUR", "USD"];
    return [...new Set(all.filter(Boolean))];
  }

  // 1 egység hány fő pénznem a bizonylat napján (vagy a legutóbbi ismert árfolyamon).
  _curValue(currency, day) {
    const b = this._boot;
    if (currency === b.currency) return 1;
    const own = b.rates.filter((r) => r.currency === currency).sort((x, y) => (x.date < y.date ? 1 : -1));
    const hit = own.find((r) => r.date <= day) || own[own.length - 1];
    return hit ? hit.rate : null;
  }

  _fxText(value, digits) {
    return String(Number(value.toFixed(digits))).replace(".", ",");
  }

  _fxHints() {
    const v = this._dlg.v;
    const cur = this._accCur(v.account_id);
    const r = num(v.fx_rate);
    if (!r) return ["Add meg mindkét összeget vagy az árfolyamot.", ""];
    // A fordított árfolyam a két összegből pontosabb, mint a kerekített árfolyamból.
    const back = num(v.orig_amount) && num(v.amount) ? num(v.orig_amount) / num(v.amount) : 1 / r;
    return [`1 ${v.orig_currency} = ${this._fxText(r, 5)} ${cur}`, `1 ${cur} = ${this._fxText(back, 5)} ${v.orig_currency}`];
  }

  // A pénznem kiválasztása után: az eddig beírt összeg az eredeti pénznemben értendő.
  _fxStart() {
    const v = this._dlg.v;
    const cur = this._accCur(v.account_id);
    if (!v.orig_currency || v.orig_currency === cur) {
      Object.assign(v, { orig_currency: "", orig_amount: "", fx_rate: "" });
      return;
    }
    if (!num(v.orig_amount)) {
      v.orig_amount = v.amount;
      v.amount = "";
    }
    const from = this._curValue(v.orig_currency, v.date);
    const to = this._curValue(cur, v.date);
    v.fx_rate = from && to ? String(Number((from / to).toPrecision(6))).replace(".", ",") : "";
    this._fxSync("fx_rate");
  }

  // A két összeg és az árfolyam együtt mozog: az összegből árfolyam, az árfolyamból összeg lesz.
  _fxSync(changed) {
    const d = this._dlg;
    if (!this._fxOn()) return;
    const v = d.v;
    const o = num(v.orig_amount);
    const set = (field, text) => {
      v[field] = text;
      const input = this._content.querySelector(`[data-f="${field}"]`);
      if (input) input.value = text;
    };
    if (changed === "amount") {
      if (o && num(v.amount)) set("fx_rate", String(Number((num(v.amount) / o).toPrecision(6))).replace(".", ","));
    } else if (o && num(v.fx_rate)) {
      set("amount", this._fxText(o * num(v.fx_rate), 2));
    }
    if (!d.split && d.lines[0]) d.lines[0].amount = v.amount;
    const hints = this._fxHints();
    ["#fx-h1", "#fx-h2"].forEach((id, i) => {
      const el = this._content.querySelector(id);
      if (el) el.textContent = hints[i];
    });
  }

  // ------------------------------------------------ gépelős listamező
  // A mező sima beviteli mező; a második betűtől ajánlja fel a találatokat. Az értéket rejtett <select> őrzi,
  // ezért a választás ugyanazon az úton jut a bizonylatba, mint egy hagyományos listánál.
  _combo(label, attrs, options, more = this._comboMore()) {
    return `<div class="cmb"><select ${attrs} hidden tabindex="-1" aria-hidden="true">${options}</select>
      <input type="text" data-cmb="list" autocomplete="off" autocorrect="off" spellcheck="false" aria-label="${esc(label)}">${more}<div class="cmbl" hidden></div></div>`;
  }

  _comboMore() {
    return `<button type="button" class="car" data-act="cmb-all" title="Teljes lista" aria-label="Teljes lista">▾</button>`;
  }

  // A kategória mezőjében csak a kiválasztott szint neve látszik; a nyíl a kategóriafát nyitja.
  _catField(id, target) {
    const tree = `<button type="button" class="car" data-act="cat-pick" data-target="${target}" title="Kategóriafa" aria-label="Kategóriafa">▾</button>`;
    return this._combo("Kategória", target === "line" ? `data-sf="category_id"` : `data-l0="category_id"`, this._options(this._boot.categories, id, NONE), tree);
  }

  // Újrarajzolás után a mezők szövege a kiválasztott tétel neve.
  _comboInit() {
    this._content.querySelectorAll('input[data-cmb="list"]').forEach((input) => this._comboShow(input));
  }

  _comboShow(input) {
    const sel = input.parentNode.querySelector("select");
    const opt = sel.options[sel.selectedIndex];
    const empty = [...sel.options].find((o) => !o.value);
    input.value = opt && opt.value ? leafName(opt.text) : "";
    input.placeholder = empty ? empty.text : "írd be a nevét";
    input.title = opt && opt.value ? opt.text : "";
    input.classList.remove("bad");
  }

  _comboItems(input) {
    return input.dataset.cmb === "partners"
      ? this._boot.partners.filter((p) => !p.archived).map((p) => ({ value: p.name, text: p.name }))
      : [...input.parentNode.querySelector("select").options].map((o) => ({ value: o.value, text: o.text }));
  }

  // Találatok: előbb a beírt szöveggel kezdődő nevek, majd a szókezdő, végül a szó közbeni egyezések.
  _comboFind(input, text) {
    const q = plain(text);
    const rank = (i) => {
      const n = plain(leafName(i.text));
      if (n.startsWith(q)) return 0;
      const at = n.indexOf(q);
      return at < 0 ? 9 : n.split(/[^a-z0-9]+/).some((w) => w.startsWith(q)) || n.includes(` ${q}`) ? 1 : 2;
    };
    return this._comboItems(input)
      .filter((i) => i.value)
      .map((i) => [rank(i), i])
      .filter(([r]) => r < 9)
      .sort((a, b) => a[0] - b[0])
      .map(([, i]) => i);
  }

  _comboOpen(input, items, none) {
    const box = input.parentNode.querySelector(".cmbl");
    this._comboClose(box);
    box.innerHTML = items.length
      ? items
          .map((i) => {
            const path = i.text.split(" › ").slice(0, -1).join(" › ");
            return `<button type="button" data-act="cmb-pick" data-v="${esc(i.value)}">${esc(leafName(i.text))}${path ? `<span class="s"> ${esc(path)}</span>` : ""}</button>`;
          })
          .join("")
      : `<div class="empty">${none}</div>`;
    box.hidden = false;
    box.scrollTop = 0;
    box.scrollIntoView({ block: "nearest" });
  }

  _comboClose(keep) {
    this._content.querySelectorAll(".cmbl").forEach((b) => {
      if (b !== keep) b.hidden = true;
    });
  }

  _comboType(input) {
    input.classList.remove("bad");
    if (input.value.trim().length < 2) return this._comboClose();
    const own = input.dataset.cmb === "partners";
    this._comboOpen(input, this._comboFind(input, input.value), own ? "Új partner – mentéskor felvesszük." : "Nincs ilyen a listában.");
  }

  _comboSet(input, value) {
    this._comboClose();
    const own = input.dataset.cmb === "partners";
    const target = own ? input : input.parentNode.querySelector("select");
    const same = target.value === value && !own;
    target.value = value;
    if (!own) this._comboShow(input);
    if (!same) target.dispatchEvent(new Event("change", { bubbles: true }));
  }

  // A mező elhagyásakor: a pontosan beírt név (vagy az egyetlen találat) kiválasztódik, az ismeretlen szöveg piros marad.
  _comboLeave(input) {
    this._comboClose();
    if (input.dataset.cmb === "partners") return;
    const text = input.value.trim();
    const items = this._comboItems(input);
    const sel = input.parentNode.querySelector("select");
    const now = sel.options[sel.selectedIndex];
    if (now && now.value && plain(leafName(now.text)) === plain(text)) return this._comboShow(input);
    if (!text) return items.some((i) => !i.value) ? this._comboSet(input, "") : this._comboShow(input);
    const exact = items.filter((i) => i.value && plain(leafName(i.text)) === plain(text));
    const hits = exact.length ? exact : text.length > 1 ? this._comboFind(input, text) : [];
    if (hits.length === 1) return this._comboSet(input, hits[0].value);
    input.classList.add("bad");
  }

  _comboCheck() {
    const bad = this._content.querySelector(".cmb input.bad");
    if (bad) throw new Error(`${bad.getAttribute("aria-label")}: válassz a listából, vagy töröld a beírt szöveget („${bad.value.trim()}”).`);
  }

  // ------------------------------------------------ az űrlap segédablakai
  // Új törzsadat, tételsor és számológép: a bizonylat fölé nyíló kis ablakok (egymásra is nyílhatnak).
  _renderSubs() {
    if (!this._dlg || this._dlg.type !== "tx" || !this._subs || !this._subs.length) return "";
    const b = this._boot;
    return this._subs
      .map((sub, i) => {
        let title = "";
        let body = "";
        let ok = "Rendben";
        if (sub.type === "doc") {
          return `<div class="overlay" style="z-index:${30 + i}"><div class="dlg"><h2>${esc(sub.name)}</h2>
            <img src="${sub.url}" alt="${esc(sub.name)}" style="max-width:100%;max-height:64vh;object-fit:contain;display:block;margin:0 auto">
            <div class="actions"><a class="btn" href="${sub.url}" download="${esc(sub.name)}">Letöltés</a>
              <button class="btn primary" data-act="sub-cancel">Bezár</button></div></div></div>`;
        }
        if (sub.type === "add") {
          title = { partners: "Új partner", categories: "Új kategória", locations: "Új hely", cost_centers: "Új költséghely" }[sub.table];
          ok = "Hozzáadás";
          body =
            `<label>Név<input type="text" data-sf="name" value="${esc(sub.v.name)}"></label>` +
            (sub.table === "categories"
              ? `<div class="frow"><div class="grow"><div class="flabel">Főkategória (ami alá tartozik)</div>${this._combo("Főkategória", `data-sf="parent_id"`, this._options(b.categories, sub.v.parent_id, "Nincs – ez főkategória"))}</div></div>`
              : "");
        } else if (sub.type === "line") {
          title = sub.index === null ? "Új tételsor" : "Tételsor szerkesztése";
          body = `<div class="frow"><div class="grow"><div class="flabel">Kategória</div>${this._catField(sub.v.category_id, "line")}</div></div>
            <div class="frow"><div class="grow"><div class="flabel">Költséghely (projekt)</div>${this._combo("Költséghely", `data-sf="cost_center_id"`, this._options(b.cost_centers, sub.v.cost_center_id, NONE))}</div></div>
            <div class="frow"><div class="grow"><div class="flabel">Összeg</div>
              <input type="text" inputmode="decimal" data-sf="amount" value="${esc(sub.v.amount)}" placeholder="0" style="text-align:right;font-size:20px"></div>
              <button type="button" class="ib" data-act="calc-open" data-target="line" title="Számológép" aria-label="Számológép"><svg viewBox="0 0 24 24" aria-hidden="true">${IB.calc}</svg></button></div>
            <label>Megjegyzés<input type="text" data-sf="note" value="${esc(sub.v.note)}"></label>`;
        } else if (sub.type === "calc") {
          title = "Számológép";
          const keys = ["7", "8", "9", "÷", "4", "5", "6", "×", "1", "2", "3", "−", "0", ",", "⌫", "+", "C", "="];
          body = `<div class="calc-display" id="calc-display">${esc(sub.expr || "0")}</div>
            <div class="calc-keys">${keys
              .map((k) => `<button type="button" class="btn ${/[÷×−+=]/.test(k) ? "op" : ""}" ${k === "=" ? 'style="grid-column:span 3"' : ""} data-act="calc-key" data-k="${k}">${k}</button>`)
              .join("")}</div>`;
        }
        if (sub.type === "catpick") {
          // Kategóriafa: a nyíl kibontja az alkategóriákat, a névre koppintva az a szint lesz kiválasztva.
          title = "Kategória kiválasztása";
          ok = "";
          const cats = b.categories.filter((c) => !c.archived || c.id === Number(sub.selected));
          const level = (parent, depth) =>
            cats
              .filter((c) => (c.parent_id || null) === parent)
              .map((c) => {
                const kids = cats.some((k) => k.parent_id === c.id);
                const open = sub.open.includes(c.id);
                return `<div class="crow ${c.id === Number(sub.selected) ? "sel" : ""}" style="padding-left:${depth * 22}px">
                  ${
                    kids
                      ? `<button type="button" class="ib tw ${open ? "open" : ""}" data-act="cat-toggle" data-id="${c.id}" title="${open ? "Összecsukás" : "Kibontás"}" aria-label="${open ? "Összecsukás" : "Kibontás"}" aria-expanded="${open}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg></button>`
                      : `<span class="tw-gap"></span>`
                  }<button type="button" class="cname" data-act="cat-choose" data-id="${c.id}">${esc(c.name)}</button></div>${open ? level(c.id, depth + 1) : ""}`;
              })
              .join("");
          body = `<div class="ctree"><div class="crow ${sub.selected ? "" : "sel"}"><span class="tw-gap"></span><button type="button" class="cname" data-act="cat-choose" data-id="">${NONE}</button></div>${level(null, 0)}</div>`;
        }
        return `<div class="overlay" style="z-index:${30 + i}"><div class="dlg" style="max-width:380px"><h2>${esc(title)}</h2>${body}
          <div class="actions"><button class="btn" data-act="sub-cancel">Mégse</button>
            ${ok ? `<button class="btn primary" data-act="sub-ok">${ok}</button>` : ""}</div></div></div>`;
      })
      .join("");
  }

  _calcEval(expr) {
    const src = String(expr || "")
      .replace(/\s/g, "")
      .replace(/,/g, ".")
      .replace(/×/g, "*")
      .replace(/÷/g, "/")
      .replace(/−/g, "-");
    if (!src) return 0;
    const tokens = src.match(/\d+(?:\.\d+)?|\.\d+|[+\-*/]/g);
    if (!tokens || tokens.join("") !== src) throw new Error("Hibás kifejezés.");
    let pos = 0;
    const number = () => {
      let sign = 1;
      while (tokens[pos] === "-" || tokens[pos] === "+") {
        if (tokens[pos] === "-") sign = -sign;
        pos += 1;
      }
      const t = tokens[pos];
      pos += 1;
      if (t === undefined || /^[+\-*/]$/.test(t)) throw new Error("Hibás kifejezés.");
      return sign * parseFloat(t);
    };
    const term = () => {
      let value = number();
      while (tokens[pos] === "*" || tokens[pos] === "/") {
        const op = tokens[pos];
        pos += 1;
        const right = number();
        if (op === "/" && right === 0) throw new Error("Nullával nem lehet osztani.");
        value = op === "*" ? value * right : value / right;
      }
      return value;
    };
    let value = term();
    while (pos < tokens.length) {
      const op = tokens[pos];
      pos += 1;
      const right = term();
      value = op === "+" ? value + right : value - right;
    }
    return Math.round(value * 100) / 100;
  }

  _subOk() {
    this._comboCheck();
    const d = this._dlg;
    const sub = this._subs[this._subs.length - 1];
    const below = this._subs[this._subs.length - 2];
    if (sub.type === "calc") {
      const text = String(this._calcEval(sub.expr)).replace(".", ",");
      if (sub.target === "line" && below) below.v.amount = text;
      else {
        d.v[sub.target] = text;
        if (sub.target === "amount" && !d.split && d.lines[0]) d.lines[0].amount = text;
        this._fxSync(sub.target);
      }
      this._subs.pop();
      this._render();
      return;
    }
    if (sub.type === "line") {
      if (!num(sub.v.amount)) throw new Error("A tételsor összege nem lehet nulla.");
      const line = { ...sub.v };
      if (sub.index === null) d.lines.push(line);
      else d.lines[sub.index] = line;
      d.touched = true;
      this._subs.pop();
      this._render();
      return;
    }
    // új törzsadat
    const name = (sub.v.name || "").trim();
    if (!name) throw new Error("A név kötelező.");
    const choose = (id) => {
      if (below && below.type === "line") {
        if (sub.table === "categories") below.v.category_id = id;
        if (sub.table === "cost_centers") below.v.cost_center_id = id;
      } else if (sub.table === "categories") d.lines[0].category_id = id;
      else if (sub.table === "cost_centers") {
        if (d.split) d.v.default_cc = id;
        else d.lines[0].cost_center_id = id;
      } else if (sub.table === "locations") d.v.location_id = id;
    };
    if (sub.table === "partners") {
      d.v.partner_name = name; // a partner a bizonylat mentésekor jön létre
      this._subs.pop();
      this._render();
      return;
    }
    this._run(async () => {
      const res = await this._api("master_save", {
        table: sub.table,
        name,
        parent_id: sub.table === "categories" ? idOrNull(sub.v.parent_id) : null,
      });
      this._boot = await this._api("bootstrap");
      choose(res.id);
      this._subs.pop();
      this._render();
    });
  }

  _updateRemain() {
    const d = this._dlg;
    const el = this._content.querySelector("#remain");
    if (!d || !el) return;
    const rest = Math.round((num(d.v.amount) - d.lines.reduce((a, l) => a + num(l.amount), 0)) * 100) / 100;
    el.textContent = this._money(rest, this._accCur(d.v.account_id));
    el.className = `fval ${rest === 0 ? "pos" : "neg"}`;
  }

  _openTx(mode, src) {
    this._subs = [];
    // Új bizonylatnál az utoljára használt számla az alapérték.
    const usable = (id) => this._boot.accounts.some((a) => a.id === Number(id) && !a.archived);
    const firstAccount =
      [this._lastAccount, this._boot.last_account_id].find((id) => id && usable(id)) ||
      (this._boot.accounts.find((a) => !a.archived) || {}).id ||
      "";
    const s = src || {};
    const v = {
      id: s.id || null,
      kind: s.kind || "expense",
      date: s.date || today(),
      account_id: s.account_id || firstAccount,
      to_account_id: s.to_account_id || "",
      to_amount: s.to_amount ? String(s.to_amount) : "",
      orig_currency: s.orig_amount ? s.orig_currency || "" : "",
      orig_amount: s.orig_amount ? String(s.orig_amount).replace(".", ",") : "",
      fx_rate: s.orig_amount && s.amount ? String(Number((s.amount / s.orig_amount).toPrecision(6))).replace(".", ",") : "",
      location_id: s.location_id || "",
      partner_name: s.partner_name || "",
      amount: s.amount !== undefined ? String(s.amount).replace(".", ",") : "",
      voucher_account_id: s.voucher ? s.voucher.account_id || NEW_VOUCHER : null,
      voucher_amount: s.voucher ? String(s.voucher.amount).replace(".", ",") : "",
      note: s.note || "",
      name: s.name || "",
      time: s.time !== undefined ? s.time : nowTime(),
      status: STATUS[s.status] ? s.status : "UR",
      freq: s.freq || "monthly",
      interval_n: s.interval_n || 1,
      next_due: s.next_due || today(),
      end_date: s.end_date || "",
      active: s.active !== undefined ? s.active : true,
    };
    const lines = (s.lines || []).map((l) => ({
      category_id: l.category_id || "",
      cost_center_id: l.cost_center_id || "",
      amount: String(l.amount),
      note: l.note || "",
    }));
    if (!lines.length) lines.push({ category_id: "", cost_center_id: "", amount: v.amount, note: "" });
    const sched = mode === "sched";
    this._dlg = {
      type: "tx",
      mode,
      title: sched ? (v.id ? "Ütemezés szerkesztése" : "Új ütemezés") : v.id ? "Bizonylat szerkesztése" : "Új bizonylat",
      v,
      lines,
      voucher: s.voucher || null,
      touched: lines.length > 1 || Boolean(v.id),
      split: lines.length > 1,
      onSave: () => this._saveTx(),
      onDelete: v.id
        ? async () => {
            await this._api(sched ? "schedule_delete" : "tx_delete", { id: v.id });
          }
        : null,
      deleteText: sched
        ? "Az ütemezés törlődik. A már kifizetett bizonylatok megmaradnak."
        : `${s.voucher ? "A bizonylat és az utalványos része törlődik." : "A bizonylat törlődik."} Ha mégis kell, a Törzsadatok fül Változásnaplójából visszahozható.`,
      docs: [],
      pending: [],
    };
    this._render();
    if (!sched && v.id) this._docLoad();
  }

  // ------------------------------------------------ csatolt dokumentumok
  async _docLoad() {
    const d = this._dlg;
    try {
      const docs = await this._api("doc_list", { tx_id: d.v.id });
      if (this._dlg !== d) return;
      d.docs = docs;
      this._render();
    } catch (err) {
      // a csatolmánylista hiánya nem akadályozza a bizonylat szerkesztését
    }
  }

  _docSection(d) {
    const size = (n) => (n >= 1048576 ? `${this._fxText(n / 1048576, 1)} MB` : `${Math.max(1, Math.round(n / 1024))} kB`);
    const clip = '<path d="M20 11.5l-8.2 8.2a5 5 0 0 1-7.1-7.1l8.5-8.5a3.3 3.3 0 0 1 4.7 4.7l-8.5 8.5a1.7 1.7 0 0 1-2.4-2.4l7.8-7.8"/>';
    const saved = (d.docs || [])
      .map(
        (x) => `<div class="row"><div class="grow click" data-act="doc-open" data-id="${x.id}"><div class="t">${esc(x.name)}</div>
            <div class="s">${x.missing ? `<span class="neg">a fájl hiányzik</span>` : `${x.image ? "kép" : "PDF"} · ${size(x.size)}`}</div></div>
          <button type="button" class="ib minus" data-act="doc-del" data-id="${x.id}" title="Csatolmány törlése" aria-label="Csatolmány törlése"><svg viewBox="0 0 24 24" aria-hidden="true">${IB.minus}</svg></button></div>`
      )
      .join("");
    const queued = (d.pending || [])
      .map(
        (x, i) => `<div class="row"><div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${size(x.size)} · mentéskor kerül fel</div></div>
          <button type="button" class="ib minus" data-act="doc-unqueue" data-i="${i}" title="Mégsem csatolom" aria-label="Mégsem csatolom"><svg viewBox="0 0 24 24" aria-hidden="true">${IB.minus}</svg></button></div>`
      )
      .join("");
    return `<div class="frow"><div class="grow"><div class="flabel">Csatolmányok (blokk, számla)</div>
        <div style="display:flex;gap:8px;padding:6px 0;flex-wrap:wrap">
          <label class="btn pick"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" style="fill:none;stroke:currentColor;stroke-width:2;vertical-align:-4px"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/></svg>
            Fénykép<input type="file" data-doc="1" accept="image/*" capture="environment" hidden></label>
          <label class="btn pick"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" style="fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;vertical-align:-4px">${clip}</svg>
            Fájl<input type="file" data-doc="1" accept="image/*,application/pdf" multiple hidden></label>
        </div>${saved}${queued}</div></div>`;
  }

  // A fényképet feltöltés előtt lekicsinyítjük: egy blokk fotója így néhány száz kilobájt marad.
  async _docPrepare(file) {
    let blob = file;
    let name = file.name || "dokumentum";
    if (/^image\/(jpeg|png|webp)$/.test(file.type || "") && typeof createImageBitmap === "function") {
      try {
        // Ha a böngésző nem végez a kép beolvasásával, nem várunk rá: az eredeti fájl megy fel.
        const bitmap = await Promise.race([
          createImageBitmap(file),
          new Promise((_, reject) => setTimeout(() => reject(new Error("időtúllépés")), 5000)),
        ]);
        const scale = Math.min(1, 1800 / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(bitmap.width * scale);
        canvas.height = Math.round(bitmap.height * scale);
        canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        const small = await Promise.race([
          new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.82)),
          new Promise((_, reject) => setTimeout(() => reject(new Error("időtúllépés")), 5000)),
        ]);
        if (small && (small.size < file.size || scale < 1)) {
          blob = small;
          name = name.replace(/\.[^.]*$/, "") + ".jpg";
        }
      } catch (err) {
        blob = file; // ha a kicsinyítés nem megy, az eredeti megy fel
      }
    }
    const bytes = new Uint8Array(await blob.arrayBuffer());
    if (bytes.length > MAX_UPLOAD) throw new Error(`A(z) ${name} túl nagy (legfeljebb 2,5 MB csatolható).`);
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return { name, data_b64: btoa(bin), size: bytes.length };
  }

  async _docAttach(files) {
    const d = this._dlg;
    for (const file of files) {
      const doc = await this._docPrepare(file);
      if (this._dlg !== d) return;
      if (d.v.id) await this._api("doc_add", { tx_id: d.v.id, name: doc.name, data_b64: doc.data_b64 });
      else d.pending.push(doc); // új bizonylatnál mentés után kerül fel
    }
    if (d.v.id) d.docs = await this._api("doc_list", { tx_id: d.v.id });
    this._docsChanged = true;
    this._render();
  }

  async _docOpen(id) {
    const res = await this._api("doc_get", { id });
    const bytes = Uint8Array.from(atob(res.data_b64), (ch) => ch.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: res.mime }));
    if (res.mime.startsWith("image/")) {
      this._subs.push({ type: "doc", url, name: res.name });
      this._render();
      return;
    }
    const link = document.createElement("a");
    link.href = url;
    link.download = res.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }

  async _saveTx() {
    const d = this._dlg;
    const v = d.v;
    const payload = {
      id: v.id,
      kind: v.kind,
      account_id: idOrNull(v.account_id),
      to_account_id: idOrNull(v.to_account_id),
      to_amount: v.to_amount ? num(v.to_amount) : null,
      orig_currency: this._fxOn() ? v.orig_currency : null,
      orig_amount: this._fxOn() ? num(v.orig_amount) : null,
      location_id: idOrNull(v.location_id),
      partner_name: v.partner_name,
      amount: num(v.amount),
      note: v.note,
      time: d.mode === "sched" ? "" : v.time || "",
      status: v.status || "UR",
      // Megosztás nélkül egyetlen tételsor a teljes összeggel; megosztva a felvett tételsorok.
      lines: (d.split ? d.lines : [{ ...(d.lines[0] || {}), amount: v.amount }]).map((l) => ({
        category_id: idOrNull(l.category_id),
        cost_center_id: idOrNull(l.cost_center_id),
        amount: num(l.amount),
        note: l.note || "",
      })),
    };
    if (d.mode === "sched") {
      Object.assign(payload, {
        name: v.name,
        freq: v.freq,
        interval_n: Number(v.interval_n) || 1,
        next_due: v.next_due,
        end_date: v.end_date || null,
        active: Boolean(v.active),
      });
      await this._api("schedule_save", { schedule: payload });
    } else {
      payload.date = v.date;
      payload.voucher = v.kind === "expense" && num(v.voucher_amount) ? { account_id: idOrNull(this._voucherAccount() === NEW_VOUCHER ? null : this._voucherAccount()), amount: num(v.voucher_amount) } : null;
      const saved = await this._api("tx_save", { tx: payload });
      if (d.ext) await this._bookExt(d.ext, saved.id);
      // Az új bizonylathoz kiválasztott csatolmányok most, az azonosító ismeretében kerülnek fel.
      for (const doc of d.pending || []) await this._api("doc_add", { tx_id: saved.id, name: doc.name, data_b64: doc.data_b64 });
      d.pending = [];
    }
  }

  // ---------------------------------------------------------- Rezsikövető
  // Ha a Rezsikövető (hu_rezsi) integráció is fut, a fizetendő számlákat onnan vesszük át: azok az adatok az
  // elsődlegesek, a saját ütemezés csak arra kell, ami ott nincs. A párosítást és a számlák figyelését a háttér
  // végzi (engine/rezsi.py), így az értesítés, a szenzorok és a keretek nyitott panel nélkül is ugyanezt látják.
  async _loadRezsi() {
    this._rezsi = null;
    try {
      const r = await this._api("ext_refresh");
      // Más ütemezések számítanak, mint eddig: az esedékes tételek és a keretek újra kellenek.
      if (r.changed) this._boot = await this._api("bootstrap");
      if (r.present) this._rezsi = { ...r, error: r.error || "" };
    } catch (err) {
      this._rezsi = { error: (err && err.message) || String(err), items: [], homes: 0, all_homes: [], chosen: "" };
    }
  }

  _rezsiSettingsCard() {
    const r = this._rezsi;
    if (!r) return "";
    if (r.error) {
      return `<div class="card"><h2>Rezsikövető</h2><div class="warn">A Rezsikövető adatai nem olvashatók: ${esc(r.error)}</div></div>`;
    }
    const options =
      `<option value="">Mind</option>` +
      r.all_homes
        .map((h) => `<option value="${esc(h.entry_id)}" ${h.entry_id === r.chosen ? "selected" : ""}>${esc(h.name)}</option>`)
        .join("");
    const missing = r.missing
      ? `<div class="warn">A korábban kiválasztott háztartás már nincs meg a Rezsikövetőben, ezért most mind számít.</div>`
      : "";
    // Az itt felvett, de a Rezsikövető által kezelt ütemezések az Ütemezett fülön nem látszanak; innen vehetők vissza.
    const covered = (this._data.sched || []).filter((x) => x.ext_covered);
    const handled = covered.length
      ? `<div class="foldh" style="margin-top:8px" data-act="fold" data-key="rezsi-covered" role="button" tabindex="0" aria-expanded="${this._folds.has("rezsi-covered")}">
          <svg class="foldi ${this._folds.has("rezsi-covered") ? "open" : ""}" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>
          <div class="grow">Itt felvett ütemezések, amelyeket a Rezsikövető kezel <span class="s">(${covered.length})</span></div></div>
        ${
          this._folds.has("rezsi-covered")
            ? `<div class="s">Ezek ugyanarra szólnak, mint a Rezsikövető egy fiókja vagy előfizetése, ezért az Ütemezett fülön nem jelennek meg, és sehol nem számítanak.
                Ha egy találat téves, itt visszavehető.</div>${covered
                .map(
                  (x) => `<div class="row"><div class="grow"><div class="t">${esc(x.name)}</div>
                    <div class="s t">Rezsikövető: ${esc(x.ext_name)} · ${this._money(x.amount, x.currency)}${x.ext_force ? " · kérésedre itt is számít" : ""}</div></div>
                    <button class="btn" data-act="sch-force" data-id="${x.id}" data-v="${x.ext_force ? 0 : 1}">${x.ext_force ? "Kezelje a Rezsikövető" : "Mégis itt"}</button></div>`
                )
                .join("")}`
            : ""
        }`
      : "";
    return `<div class="card"><h2>Rezsikövető</h2>
      <label>Háztartás<select data-set="rezsi_home">${options}</select></label>
      <label>Kifizetett számlák könyvelése ettől a naptól<input type="date" data-set="rezsi_from" value="${esc(r.since || "")}"></label>
      <label>A Rezsikövetőben kifizetett számla bizonylata<select data-set="rezsi_auto"><option value="">magától elkészül, ha a fióknál már könyveltél</option>
        <option value="0" ${r.auto ? "" : "selected"}>mindig kézzel könyvelem</option></select></label>
      ${r.skipped ? `<div class="s">${r.skipped} számla „nem kell könyvelni” jelöléssel. <span class="link" data-act="rz-unskip">Visszaállítás</span></div>` : ""}${handled}
      <div class="s" style="margin-top:6px">Ennek a háztartásnak a fizetendő számlái jelennek meg az Ütemezett fülön. „Mind” esetén a Rezsikövető összes háztartása számít.</div>
      ${missing}</div>`;
  }

  _rezsiHint() {
    const r = this._rezsi;
    if (!r || r.error) return "";
    const open = r.items.filter((i) => i.state === "open" && !i.forced && !i.later);
    const paid = r.items.filter((i) => i.state === "paid" && !i.forced);
    const asks = (r.notices || []).length;
    if (!open.length && !paid.length && !asks) return "";
    const late = open.filter((i) => i.due < this._boot.summary.today).length;
    const parts = [];
    if (open.length) parts.push(`${open.length} fizetendő számla${late ? `, ebből ${late} lejárt` : ""}`);
    if (paid.length) parts.push(`${paid.length} kifizetett számla könyvelésre vár`);
    if (asks) parts.push(`${asks} kérdés vár válaszra`);
    return `<div class="card"><div class="row click" data-act="nav" data-view="sched">
      <div class="grow"><div class="t"><b>Rezsikövető</b></div><div class="s">${parts.join(" · ")}</div></div>
      <div class="amt">${this._money([...open, ...paid].reduce((a, i) => a + i.amount, 0), "HUF")}</div></div></div>`;
  }

  _rezsiCard() {
    const r = this._rezsi;
    if (!r) return "";
    if (r.error) {
      return `<div class="card"><h2>Rezsikövető</h2><div class="warn">A Rezsikövető adatai nem olvashatók: ${esc(r.error)}</div></div>`;
    }
    const M = (v) => this._money(v, "HUF");
    const row = (it) => {
      const i = r.items.indexOf(it);
      const home = r.homes > 1 ? ` · ${esc(it.home)}` : "";
      const status =
        it.state === "open"
          ? `${this._occStatus({ date: it.due, due: it.due, moved: false })} · ${esc(it.number)}`
          : it.state === "paid"
            ? `kifizetve: ${esc(it.due)} · ${it.unbilled ? "a számla még nem érkezett meg" : esc(it.number)}`
            : `${esc(it.due)} · várható${BASIS[it.basis] ? ` (${BASIS[it.basis]})` : ""}, a számla még nem érkezett meg`;
      const button =
        it.state === "expected"
          ? it.key
            ? `<button class="btn" data-act="rz-confirm" data-i="${i}">Kifizettem</button>`
            : `<span class="badge">várható</span>`
          : `<button class="btn ${it.state === "paid" || it.due <= this._boot.summary.today ? "primary" : ""}" data-act="rz-confirm" data-i="${i}">${it.state === "paid" ? "Könyvelés" : "Megerősítés"}</button>`;
      const notes = [];
      if (it.forced) notes.push("A saját ütemezésed számít helyette.");
      if (it.maybe)
        notes.push(`Talán már megvan: ${esc(it.maybe.date)}, ${M(it.maybe.amount)}. <span class="link" data-act="rz-link" data-i="${i}">Ez az, összekötöm</span>`);
      if (it.state === "paid") notes.push(`<span class="link" data-act="rz-skip" data-i="${i}">Nem kell könyvelni</span>`);
      const note = notes.length ? `<div class="s">${notes.join(" · ")}</div>` : "";
      return `<div class="row"><div class="grow">
          <div style="display:flex;gap:10px"><div class="grow t">${esc(it.name)}</div><div class="amt neg">−${M(it.amount)}</div></div>
          <div class="s">${status}</div>
          <div class="s t">${esc([...new Set([it.account, it.partner])].filter((x) => x && x !== it.name).join(" · "))}${home}</div>${note}</div>${button}</div>`;
    };
    const sum = (list) => M(list.reduce((a, i) => a + i.amount, 0));
    const grouped = (items) =>
      [
        ["rezsi", "Rezsi"],
        ["elofizetes", "Előfizetések"],
        ["egyeb", "Egyéb"],
      ]
        .map(([key, label]) => {
          const list = items.filter((i) => i.group === key);
          if (!list.length) return "";
          return `<div class="sect"><span class="grow">${label}</span><span class="amt">${sum(list)}</span></div>
          ${list.map(row).join("")}`;
        })
        .join("");
    const asks = (r.notices || [])
      .map((n) => {
        const what = `${esc(n.name)}${n.number ? ` · ${esc(n.number)}` : ""}`;
        return n.kind === "withdrawn"
          ? `<div class="row"><div class="grow"><div class="t"><b>${what}</b></div>
              <div class="s">A Rezsikövetőben visszavontad a fizetést, de a bizonylata itt még megvan: ${esc(n.date)}, ${M(n.amount)}. Törlöd?</div>
              <div class="btnrow"><button class="btn danger" data-act="rz-drop" data-id="${n.tx_id}">Bizonylat törlése</button>
              <button class="btn" data-act="rz-keep" data-key="${esc(n.key)}">Marad, ki van fizetve</button></div></div></div>`
          : `<div class="row"><div class="grow"><div class="t"><b>${what}</b></div>
              <div class="s">Megjött a számla, amelyet előre kifizettél. A fizetendő ${M(n.bill_amount)}, a bizonylaton ${M(n.amount)} áll.</div>
              <div class="btnrow"><button class="btn" data-act="tx-edit" data-id="${n.tx_id}">Bizonylat javítása</button>
              <button class="btn" data-act="rz-keep" data-key="${esc(n.key)}">Így jó</button></div></div></div>`;
      })
      .join("");
    const askCard = asks ? `<div class="card"><h2>Döntésre vár</h2>${asks}</div>` : "";
    const groups = grouped(r.items.filter((i) => i.state !== "paid" && !i.later));
    // A 30 napon túl fizetendők, főleg a Rezsikövető által előre kiszámolt számlák.
    const later = r.items.filter((i) => i.later);
    const open = this._folds.has("rezsi-later");
    const laterCard = later.length
      ? `<div class="card"><div class="foldh" data-act="fold" data-key="rezsi-later" role="button" tabindex="0" aria-expanded="${open}">
          <svg class="foldi ${open ? "open" : ""}" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>
          <div class="grow"><b>Később várható</b> <span class="s">(${later.length})</span></div><span class="amt">${sum(later)}</span></div>
          ${open ? `<div class="s">A Rezsikövető által előre kiszámolt, ${HORIZON_DAYS} napon túl fizetendő számlák. A várható egyenlegekben is benne vannak.</div>${grouped(later)}` : ""}</div>`
      : "";
    const paid = r.items.filter((i) => i.state === "paid");
    const paidCard = paid.length
      ? `<div class="card"><h2>Kifizetve, könyvelésre vár</h2>
          <div class="s">A Rezsikövető szerint ezek már ki vannak fizetve (pl. beszedéssel), de itt még nincs bizonylatuk, ezért az egyenlegből hiányoznak.</div>
          ${paid.map(row).join("")}</div>`
      : "";
    const scope =
      r.all_homes.length > 1
        ? `<div class="s">Háztartás: <b>${esc(r.homes === 1 ? (r.all_homes.find((h) => h.entry_id === r.chosen) || {}).name : "mind")}</b> (a Törzsadatok fülön választható)</div>`
        : "";
    return `${askCard}${paidCard}<div class="card"><h2>Rezsikövető – fizetendők</h2>${scope}
      <div class="s">A Rezsikövető ki nem fizetett számlái: a lejártak és a következő ${HORIZON_DAYS} napban esedékesek. Ami itt szerepel, ahhoz nem kell saját ütemezés.</div>
      ${groups || `<div class="empty">Nincs lejárt vagy ${HORIZON_DAYS} napon belül esedékes számla.</div>`}</div>${laterCard}`;
  }

  _rezsiConfirm(it) {
    this._openTx("tx", {
      kind: "expense",
      date: it.state === "paid" ? it.due : today(),
      account_id: it.account_id || undefined,
      partner_name: it.partner,
      amount: it.amount,
      note: it.name !== it.partner ? it.name : "",
      lines: [{ category_id: it.category_id || "", cost_center_id: it.cost_center_id || "", amount: it.amount, note: "" }],
    });
    this._dlg.title = `${{ paid: "Könyvelés", expected: "Előre kifizetve" }[it.state] || "Megerősítés"}: ${it.name}`;
    this._dlg.touched = false;
    this._dlg.ext = { ...it, markPaid: true };
    this._render();
  }

  _extNote(d) {
    if (!d.ext) return "";
    const box =
      d.ext.state === "open"
        ? `<label class="check"><input type="checkbox" data-x="markPaid" ${d.ext.markPaid ? "checked" : ""}> Jelölje fizetettnek a Rezsikövetőben is</label>`
        : "";
    const before = d.ext.unbilled
      ? "a számla még nem érkezett meg. A Rezsikövető is kifizetettnek jelöli; amikor a számla megjön, a fizetés ezzel a dátummal rákerül"
      : esc(d.ext.number);
    return `<div class="s">Rezsikövető: ${esc(d.ext.account)} · ${before}. Mentés után a tétel eltűnik a fizetendők közül, a választott számla, kategória és költséghely pedig megjegyződik ehhez a fiókhoz.</div>${box}`;
  }

  // A Rezsikövetőnek a háttér küldi el a fizetés napját (és később a javítását is), nem a panel.
  async _bookExt(ext, txId) {
    await this._api("ext_book", { key: ext.key, tx_id: txId, link_key: ext.link_key, mark: !!ext.markPaid });
  }

  // Egy alkalom állapota: mikor esedékes, mennyit késik, el lett-e halasztva.
  _occStatus(occ) {
    const diff = Math.round((Date.parse(occ.due) - Date.parse(this._boot.summary.today)) / 864e5);
    const text = diff < 0 ? `⚠ ${-diff} nap késésben` : diff === 0 ? "ma esedékes" : `${diff} nap múlva esedékes`;
    const moved = occ.moved ? ` · halasztva (eredetileg ${esc(occ.date)})` : "";
    return `${esc(occ.due)} · <span class="${diff < 0 ? "neg" : "c-cc"}">${text}</span>${moved}`;
  }

  async _openSched(id) {
    const list = await this._api("schedule_list");
    const s = list.find((x) => x.id === id);
    if (!s) return;
    this._dlg = { type: "sched", s };
    this._render();
  }

  _dialogSched(d) {
    const s = d.s;
    const cats = [...new Set(s.lines.map((l) => (this._boot.categories.find((c) => c.id === l.category_id) || {}).name).filter(Boolean))];
    const info = [this._freqLabel(s), s.account_name + (s.to_account_name ? ` » ${s.to_account_name}` : ""), s.partner_name, cats.join(", ")]
      .filter(Boolean)
      .join(" · ");
    const rows = s.pending
      .map(
        (o) => `<div class="row"><div class="grow">
          <div>${this._occStatus(o)}</div>
          <div class="actions" style="justify-content:flex-start;margin-top:6px">
            <button class="btn primary" data-act="occ-confirm" data-id="${s.id}" data-occ="${o.date}">Megerősítés</button>
            <button class="btn" data-act="occ-postpone" data-id="${s.id}" data-occ="${o.date}" data-due="${o.due}">Halasztás</button>
            <button class="btn" data-act="occ-skip" data-id="${s.id}" data-occ="${o.date}">Kihagyás</button>
          </div></div></div>`
      )
      .join("");
    const body = !s.active
      ? `<div class="empty">Lezárt ütemezés: nincs több fizetés. A Szerkesztésben újra aktívvá tehető.</div>`
      : rows || `<div class="empty">Nincs függő alkalom.</div>`;
    return `<div class="overlay"><div class="dlg"><h2>${esc(s.name)}</h2>
      <div style="display:flex;gap:10px"><div class="grow s">${esc(info)}</div>
        <div class="amt ${s.kind === "income" ? "pos" : s.kind === "expense" ? "neg" : ""}">${s.kind === "expense" ? "−" : s.kind === "income" ? "+" : ""}${this._money(s.amount, s.currency)}</div></div>
      <div class="sect">Fizetési áttekintés</div>
      ${body}
      <div class="actions">
        ${s.active ? `<button class="btn left" data-act="sch-close" data-id="${s.id}">Lezárás</button>` : ""}
        <button class="btn" data-act="sch-edit" data-id="${s.id}">Szerkesztés</button>
        <button class="btn primary" data-act="dlg-close">Bezár</button>
      </div></div></div>`;
  }

  // Megerősítés, halasztás, kihagyás után a részletező ablakba térünk vissza, ha onnan indult.
  _returnToSched(id) {
    this._afterSave = this._dlg && this._dlg.type === "sched" ? () => this._openSched(id) : null;
  }

  _openConfirmSchedule(s, occurrence) {
    this._returnToSched(s.id);
    this._dlg = {
      type: "simple",
      title: `Megerősítés: ${s.name}`,
      text:
        (occurrence ? `Esedékesség: ${occurrence}\n` : "") +
        "A megerősítéssel a tétel valódi bizonylatként bekerül a könyvelésbe.",
      saveLabel: "Megerősítés",
      v: { date: today(), amount: String(s.amount), account_id: s.account_id },
      fields: [
        { key: "date", label: "Fizetés napja", type: "date" },
        { key: "amount", label: "Tényleges összeg", type: "money" },
        {
          key: "account_id",
          label: "Számla",
          type: "select",
          combo: true,
          options: this._options(
            this._boot.accounts.filter((a) => a.currency === this._accCur(s.account_id)),
            s.account_id
          ),
        },
      ],
      onSave: async (v) => {
        await this._api("schedule_confirm", {
          id: s.id,
          date: v.date,
          amount: num(v.amount),
          account_id: idOrNull(v.account_id),
          occurrence: occurrence || null,
        });
      },
    };
    this._render();
  }

  _openMaster(table, item) {
    const isAccount = table === "accounts";
    const it = item || {};
    const fields = [{ key: "name", label: "Név", type: "text" }];
    if (isAccount) {
      fields.push(
        { key: "type", label: "Típus", type: "select", options: this._mapOptions(ACC_TYPE, it.type || "bank") },
        { key: "opening_balance", label: "Nyitó egyenleg", type: "money" },
        { key: "currency", label: "Pénznem (pl. HUF, EUR)", type: "text" },
        { key: "credit_limit", label: "Hitelkeret (0 = nincs)", type: "money" },
        { key: "info", label: "Megjegyzés (pl. bank, kártyaszám vége)", type: "text" }
      );
    }
    if (table === "categories") {
      const others = this._boot.categories.filter((c) => c.id !== it.id);
      fields.push({
        key: "parent_id",
        label: "Főkategória (ami alá tartozik)",
        type: "select",
        combo: true,
        options: this._options(others, it.parent_id, "Nincs – ez főkategória"),
      });
    }
    if (it.id) fields.push({ key: "archived", label: "Archivált (új rögzítésnél nem választható)", type: "checkbox" });
    this._dlg = {
      type: "simple",
      title: `${MASTER[table]} – ${it.id ? "szerkesztés" : "új"}`,
      v: {
        name: it.name || "",
        type: it.type || "bank",
        opening_balance: String(it.opening_balance || 0),
        currency: it.currency || this._currency,
        credit_limit: String(it.credit_limit || 0),
        info: it.info || "",
        parent_id: it.parent_id || "",
        archived: Boolean(it.archived),
      },
      fields,
      onSave: async (v) => {
        if (isAccount) {
          await this._api("account_save", {
            id: it.id || null,
            name: v.name,
            type: v.type,
            opening_balance: num(v.opening_balance),
            currency: v.currency,
            credit_limit: num(v.credit_limit),
            info: v.info,
            archived: v.archived,
          });
        } else {
          await this._api("master_save", {
            table,
            id: it.id || null,
            name: v.name,
            archived: v.archived,
            parent_id: table === "categories" ? idOrNull(v.parent_id) : null,
          });
        }
      },
      onDelete: it.id
        ? async () => {
            const res = isAccount
              ? await this._api("account_delete", { id: it.id })
              : await this._api("master_delete", { table, id: it.id });
            if (res.archived) this._toast("Használatban van, ezért törlés helyett archiválva lett.");
          }
        : null,
      deleteText: "Ha már használatban van, törlés helyett archiválva lesz.",
    };
    this._render();
  }

  // A fájlt azonnal, a kiválasztás pillanatában beolvassuk: a telefonos alkalmazásban
  // a kiválasztott fájl később (a megerősítés után) már nem mindig olvasható.
  async _readImport(file) {
    let data;
    let bytes_len = 0;
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      bytes_len = bytes.length;
      let bin = "";
      for (let i = 0; i < bytes.length; i += 0x8000) {
        bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      }
      data = btoa(bin);
    } catch (err) {
      this._showImportError(`A fájl nem olvasható: ${(err && err.message) || err}`);
      return;
    }
    if (!data) {
      this._showImportError("A kiválasztott fájl üres.");
      return;
    }
    if (bytes_len > MAX_UPLOAD) {
      this._showImportError("A mentés túl nagy (legfeljebb 2,5 MB tölthető fel).");
      return;
    }
    this._startImport(file.name || "mentés", data);
  }

  _showImportError(message) {
    this._dlg = {
      type: "simple",
      title: "Az importálás nem sikerült",
      text: `${message}\n\nA meglévő adatok változatlanok maradtak.`,
      saveLabel: "Rendben",
      v: {},
      onSave: async () => {},
    };
    this._render();
  }

  _startImport(name, data) {
    const b = this._boot;
    const hasData = b.accounts.length || b.categories.length || b.partners.length;
    const run = async () => {
      try {
        this._importResult = await this._api("import_financisto", {
          data_b64: data,
          tz: Intl.DateTimeFormat().resolvedOptions().timeZone,
          replace: true,
        });
      } catch (err) {
        this._importError = (err && err.message) || String(err);
      }
    };
    this._dlg = {
      type: "simple",
      title: "Financisto mentés importálása",
      text:
        `Fájl: ${name}\n\n` +
        (hasData
          ? "FIGYELEM: az importálás minden meglévő adatot töröl és lecserél a mentés tartalmára."
          : "Az adatbázis üres, a mentés teljes tartalma betöltődik."),
      saveLabel: "Importálás",
      danger: Boolean(hasData),
      v: {},
      onSave: run,
    };
    this._render();
  }

  _showImportResult(r) {
    const lines = [
      `Számlák: ${r.accounts}`,
      `Bizonylatok: ${r.transactions} (${r.lines} tételsorral), ebből átvezetés: ${r.transfers}`,
      `Nyitó egyenlegek: ${r.opening}`,
      `Partnerek: ${r.partners} · Kategóriák: ${r.categories}`,
      `Költséghelyek: ${r.cost_centers} · Helyek: ${r.locations}`,
      `Ütemezett tételek: ${r.schedules} · Árfolyamok: ${r.rates}`,
    ];
    if (r.schedules_skipped.length) lines.push(`Nem értelmezhető ütemezés: ${r.schedules_skipped.join(", ")}`);
    if (r.skipped) lines.push(`Kihagyott (nulla összegű vagy hibás) tétel: ${r.skipped}`);
    if (r.split_fixed) lines.push(`Kiegészített felosztás: ${r.split_fixed}`);
    if (r.templates_skipped) lines.push(`Kihagyott sablon: ${r.templates_skipped}`);
    lines.push(`Költségkeretek: ${r.budgets}`);
    if (r.backup) lines.push("A korábbi adatokról mentés készült – a Törzsadatok fül Adatbiztonság kártyáján visszaállítható.");
    lines.push(
      r.balance_mismatches.length
        ? "Egyenleg-eltérés: " +
            r.balance_mismatches.map((m) => `${m.name} (itt ${m.imported}, Financisto ${m.financisto})`).join("; ")
        : "Minden számla egyenlege egyezik a Financistóval."
    );
    this._dlg = {
      type: "simple",
      title: "Az importálás kész",
      text: lines.join("\n"),
      saveLabel: "Rendben",
      v: {},
      onSave: async () => {},
    };
    this._render();
  }

  // -------------------------------------------------------------- események

  _onField(e, isChange) {
    const el = e.target;
    if (!el || !el.dataset) return;
    const value = el.type === "checkbox" ? el.checked : el.value;
    const d = this._dlg;
    if (el.dataset.cmb) {
      if (isChange) this._comboLeave(el);
      else this._comboType(el);
      if (el.dataset.cmb === "list") return; // az értéket a rejtett lista adja tovább
    }
    if (el.dataset.accsearch) {
      this._accSearch = value;
      this._accFilter();
      return;
    }
    if (el.dataset.x && d && d.ext) {
      d.ext[el.dataset.x] = el.checked;
      return;
    }
    if (el.dataset.fc && d) {
      const list = d.v[el.dataset.fc] || (d.v[el.dataset.fc] = []);
      const id = Number(el.value);
      const at = list.indexOf(id);
      if (el.checked && at < 0) list.push(id);
      if (!el.checked && at >= 0) list.splice(at, 1);
      return;
    }
    if (el.dataset.sf && this._subs && this._subs.length) {
      this._subs[this._subs.length - 1].v[el.dataset.sf] = value;
      return;
    }
    if (el.dataset.l0 && d && d.type === "tx") {
      d.lines[0][el.dataset.l0] = value;
      return;
    }
    if (el.dataset.f && d) {
      d.v[el.dataset.f] = value;
      if (d.type === "tx") {
        const f = el.dataset.f;
        if (f === "amount" && !d.split && d.lines[0]) d.lines[0].amount = value;
        if (isChange && f === "partner_name") this._partnerFill();
        if (isChange && (f === "orig_currency" || f === "account_id")) this._fxStart();
        else if (f === "orig_amount" || f === "amount" || f === "fx_rate") this._fxSync(f);
        this._updateRemain();
        this._updateVoucher();
        if (isChange && el.dataset.rr) this._render();
      }
      return;
    }
    if (!isChange) return;
    if (el.dataset.ui === "gap") {
      this._setGap(value);
      return;
    }
    if (el.dataset.set) {
      this._run(async () => {
        await this._api("setting_save", { key: el.dataset.set, value });
        await this._load();
      });
      return;
    }
    if (el.dataset.doc && this._dlg && this._dlg.type === "tx") {
      const files = Array.from(el.files || []);
      if (files.length) this._run(() => this._docAttach(files));
      return;
    }
    if (el.dataset.bank === "file") {
      const file = el.files && el.files[0];
      if (file) this._bankRead(file);
      return;
    }
    if (el.dataset.bank === "account") {
      this._bankAccount = value;
      return;
    }
    if (el.dataset.bmap && this._dlg && this._dlg.type === "bank") {
      // Oszlop-hozzárendelés módosítása: a szerver újra értelmezi a fájlt.
      this._dlg.mapping[el.dataset.bmap] = value === "" ? null : Number(value);
      this._run(() => this._bankPreview());
      return;
    }
    if (el.dataset.bpick !== undefined && this._dlg && this._dlg.type === "bank") {
      const pick = this._dlg.picks[Number(el.dataset.i)];
      if (el.dataset.bpick === "on") pick.on = el.checked;
      else pick[el.dataset.bpick] = value;
      if (el.dataset.bpick === "on") this._bankCount();
      return;
    }
    if (el.dataset.import) {
      const file = el.files && el.files[0];
      if (file) this._readImport(file);
      return;
    }
    if (el.dataset.prn && d) {
      d[el.dataset.prn] = value;
      if (isChange) this._render();
      return;
    }
    if (el.dataset.per) {
      if (!isChange || !el.value) return;
      const [from, to] = this._perRange(el.dataset.key) || [today(), today()];
      const next = el.dataset.per === "from" ? [el.value, to < el.value ? el.value : to] : [from > el.value ? el.value : from, el.value];
      this._perSet(el.dataset.key, { kind: "custom", from: next[0], to: next[1], page: 2 });
      return;
    }
    if (el.dataset.ff && d && d.type === "filter") {
      d.v[el.dataset.ff] = value;
      return;
    }
    if (el.dataset.flt) {
      this._txFilter[el.dataset.flt] = value;
      this._txLimit = 300;
      this._run(async () => {
        await this._loadView();
        this._render();
      });
    } else if (el.dataset.rep) {
      this._rep[el.dataset.rep] = value;
      this._run(async () => {
        await this._loadView();
        this._render();
      });
    }
  }

  _onClick(e) {
    const el = e.target.closest ? e.target.closest("[data-act]") : null;
    // A nyitott időszaklista bárhová koppintva becsukódik.
    const menuWas = this._perMenu;
    this._perMenu = "";
    if (menuWas) {
      const menu = this._content.querySelector(".pb-menu");
      if (menu) menu.remove();
    }
    if (!el) return;
    const act = el.dataset.act;
    const id = Number(el.dataset.id);
    const d = this._dlg;
    switch (act) {
      case "cmb-pick": {
        const input = el.closest(".cmb").querySelector("input");
        this._comboSet(input, el.dataset.v);
        input.blur();
        break;
      }
      case "cmb-all": {
        const input = el.closest(".cmb").querySelector("input");
        const open = !el.parentNode.querySelector(".cmbl").hidden;
        if (open) this._comboClose();
        else this._comboOpen(input, this._comboItems(input), "A lista üres.");
        break;
      }
      case "menu":
        this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
        break;
      case "tx-filter":
        this._openFilter();
        break;
      case "flt-days":
        this._per.flt = { page: 0, kind: "" };
        this._render();
        break;
      case "flt-go":
        this._run(async () => {
          this._comboCheck();
          const [from, to] = this._perRange("flt") || ["", ""];
          this._txFilter = { ...this._dlg.v, date_from: from, date_to: to };
          this._per.tx = { ...this._per.flt };
          this._txLimit = 300;
          this._dlg = null;
          await this._loadView();
          this._render();
        });
        break;
      case "tx-panel":
        // Keresés és szűrés: a sáv fölött nyíló lap; ugyanarra a gombra koppintva becsukódik.
        this._txPanel = this._txPanel === el.dataset.panel ? "" : el.dataset.panel;
        this._render();
        if (this._txPanel === "search") {
          const input = this._content.querySelector("#tx-search");
          if (input && input.focus) input.focus();
        }
        break;
      case "acc-new":
        this._openMaster("accounts");
        break;
      case "acc-sort":
        this._openAccSort();
        break;
      case "acc-move": {
        const i = d.order.indexOf(id);
        const j = i + Number(el.dataset.dir);
        if (i >= 0 && j >= 0 && j < d.order.length) [d.order[i], d.order[j]] = [d.order[j], d.order[i]];
        this._render();
        break;
      }
      case "acc-sort-save":
      case "acc-sort-az":
        this._run(async () => {
          await this._api("account_order", { ids: act === "acc-sort-az" ? [] : d.order });
          this._dlg = null;
          await this._load();
        });
        break;
      case "acc-panel":
        this._accPanel = !this._accPanel;
        this._render();
        if (this._accPanel) {
          const input = this._content.querySelector("#acc-search");
          if (input && input.focus) input.focus();
        }
        break;
      case "acc-search-clear":
        this._accSearch = "";
        this._accPanel = false;
        this._render();
        break;
      case "tx-search-clear":
      case "tx-filter-clear":
        if (act === "tx-search-clear") this._txFilter.search = "";
        else Object.assign(this._txFilter, noFilters()), (this._per.tx = { page: 0, kind: "" }), (this._dlg = null);
        this._txPanel = "";
        this._txLimit = 300;
        this._run(async () => {
          await this._loadView();
          this._render();
        });
        break;
      case "tx-more":
        this._txLimit += 300;
        this._run(async () => {
          await this._loadView();
          this._render();
        });
        break;
      case "doc-purge":
        this._afterSave = null;
        this._dlg = {
          type: "simple",
          title: "Véglegesen törlöd a csatolmányokat?",
          text: `A törölt bizonylatokhoz tartozó ${el.dataset.n} dokumentum és a bejegyzés nélküli ${el.dataset.stray || 0} fájl véglegesen törlődik; ezután a bizonylatok visszahozásakor a csatolmányok már nem kerülnek vissza.`,
          saveLabel: "Végleges törlés",
          danger: true,
          v: {},
          onSave: async () => {
            const res = await this._api("doc_purge_orphans", {});
            this._notice = `${res.deleted} dokumentum és ${res.stray || 0} bejegyzés nélküli fájl törölve.`;
          },
        };
        this._render();
        break;
      case "doc-open":
        this._run(() => this._docOpen(id));
        break;
      case "doc-del":
        this._run(async () => {
          await this._api("doc_delete", { id });
          d.docs = await this._api("doc_list", { tx_id: d.v.id });
          this._docsChanged = true;
          this._render();
        });
        break;
      case "doc-unqueue":
        d.pending.splice(Number(el.dataset.i), 1);
        this._render();
        break;
      case "fold":
        if (this._folds.has(el.dataset.key)) this._folds.delete(el.dataset.key);
        else this._folds.add(el.dataset.key);
        this._render();
        break;
      case "bank-map":
        d.showMap = !d.showMap;
        this._render();
        break;
      case "bank-go":
        this._run(async () => {
          const rows = d.preview.rows
            .filter((r) => d.picks[r.index].on)
            .map((r) => ({ index: r.index, category_id: idOrNull(d.picks[r.index].category_id), partner: d.picks[r.index].partner }));
          const res = await this._api("bank_commit", { data_b64: d.data, account_id: d.account_id, mapping: d.mapping, rows, filename: d.filename });
          this._dlg = null;
          await this._load();
          this._toast(`${res.created} bizonylat importálva. Ha mégsem kell, a Törzsadatok fülön visszavonható.`);
        });
        break;
      case "bank-undo": {
        const batch = id;
        this._afterSave = null;
        this._dlg = {
          type: "simple",
          title: "Visszavonod ezt az importálást?",
          text: `A(z) ${el.dataset.when} időpontú importálásból született ${el.dataset.n} bizonylat törlődik. A kivonat ezután újra importálható.`,
          saveLabel: "Visszavonás",
          danger: true,
          v: {},
          onSave: async () => {
            const res = await this._api("bank_undo", { batch_id: batch });
            this._notice = `${res.deleted} bizonylat törölve.`;
          },
        };
        this._render();
        break;
      }
      case "audit-more":
        this._auditLimit = (this._auditLimit || 20) + 50;
        this._run(() => this._load());
        break;
      case "audit-restore":
        this._run(async () => {
          await this._api("tx_restore", { audit_id: id });
          await this._load();
          this._toast("A bizonylat visszakerült.");
        });
        break;
      case "bk-create":
        this._run(async () => {
          const made = await this._api("backup_create", {});
          await this._load();
          this._toast(`Mentés elkészült: ${made.created.replace("T", " ")}`);
        });
        break;
      case "bk-download":
        this._run(async () => {
          const res = await this._api("backup_download", { name: el.dataset.name });
          const bytes = Uint8Array.from(atob(res.data_b64), (ch) => ch.charCodeAt(0));
          const url = URL.createObjectURL(new Blob([bytes], { type: "application/octet-stream" }));
          const link = document.createElement("a");
          link.href = url;
          link.download = res.name;
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 10000);
        });
        break;
      case "bk-restore": {
        const name = el.dataset.name;
        this._afterSave = null;
        this._dlg = {
          type: "simple",
          title: "Visszaállítod ezt a mentést?",
          text: `Minden adat a(z) ${el.dataset.when} időpontú mentés állapotára áll vissza; az azóta rögzített bizonylatok eltűnnek. Előtte a mostani állapotról is mentés készül, így a visszaállítás visszacsinálható.`,
          saveLabel: "Visszaállítás",
          danger: true,
          v: {},
          onSave: async () => {
            const res = await this._api("backup_restore", { name });
            this._notice = res.health.ok ? "A visszaállítás sikerült, az adatbázis rendben van." : "A visszaállítás megtörtént, de az ellenőrzés hibát talált – nézd meg az Adatbiztonság kártyát.";
          },
        };
        this._render();
        break;
      }
      case "sch-force":
        this._run(async () => {
          await this._api("schedule_ext_force", { id, force: el.dataset.v === "1" });
          await this._load();
        });
        break;
      case "tx-total":
        this._openTotals();
        break;
      case "tx-transfer":
        if (this._boot.accounts.filter((a) => !a.archived).length < 2) {
          this._toast("Átvezetéshez legalább két számla kell.");
          break;
        }
        this._openTx("tx", { kind: "transfer" });
        break;
      case "acc-back":
        this._accOpen = null;
        this._data = {};
        this._render();
        this._run(() => this._load());
        break;
      case "nav":
        this._accOpen = null;
        this._txPanel = "";
        this._view = el.dataset.view;
        this._data = {};
        this._render();
        this._run(() => this._load());
        break;
      case "tx-new":
        if (!this._boot) break;
        if (!this._boot.accounts.some((a) => !a.archived)) {
          this._toast("Előbb vegyél fel egy számlát a Törzsadatok fülön.");
          break;
        }
        this._openTx("tx");
        break;
      case "print-open":
        this._run(() => this._openPrint());
        break;
      case "print-go":
        this._run(() => this._print());
        break;
      case "tx-export":
        this._run(() => this._exportTx());
        break;
      case "tx-edit":
        this._run(async () => {
          const tx = await this._api("tx_get", { id });
          if (!tx.voucher_for) return this._openTx("tx", tx);
          // Az utalványos tétel a vásárlás része: annak az űrlapja nyílik meg.
          this._openTx("tx", await this._api("tx_get", { id: tx.voucher_for }));
          this._toast("Az utalványos rész a vásárlásnál módosítható.");
        });
        break;
      case "sch-new":
        if (!this._boot.accounts.some((a) => !a.archived)) {
          this._toast("Előbb vegyél fel egy számlát a Törzsadatok fülön.");
          break;
        }
        this._openTx("sched");
        break;
      case "sch-edit": {
        const s =
          (d && d.type === "sched" && d.s.id === id ? d.s : null) ||
          (this._data.sched || []).find((x) => x.id === id);
        this._afterSave = null;
        if (s) this._openTx("sched", s);
        break;
      }
      case "rz-link":
      case "rz-skip": {
        const item = this._rezsi && this._rezsi.items[Number(el.dataset.i)];
        if (!item) break;
        this._run(async () => {
          if (act === "rz-skip") await this._api("ext_skip", { key: item.key });
          else await this._api("ext_book", { key: item.key, tx_id: item.maybe.tx_id, link_key: item.link_key });
          await this._load();
        });
        break;
      }
      case "rz-drop":
        this._afterSave = null;
        this._dlg = {
          type: "simple",
          title: "Törlöd a bizonylatot?",
          text: "A bizonylat törlődik. Ha mégis kell, a Törzsadatok fül Változásnaplójából visszahozható.",
          saveLabel: "Törlés",
          danger: true,
          v: {},
          onSave: () => this._api("tx_delete", { id }),
        };
        this._render();
        break;
      case "rz-keep":
        this._run(async () => {
          await this._api("ext_keep", { key: el.dataset.key });
          await this._load();
        });
        break;
      case "rz-unskip":
        this._run(async () => {
          await this._api("ext_skip_clear");
          await this._load();
        });
        break;
      case "rz-confirm": {
        const item = this._rezsi && this._rezsi.items[Number(el.dataset.i)];
        if (item) this._rezsiConfirm(item);
        break;
      }
      case "sch-all":
        this._schedAll = !this._schedAll;
        this._render();
        break;
      case "sch-open":
        this._run(() => this._openSched(id));
        break;
      case "sch-confirm":
      case "occ-confirm": {
        const s =
          (d && d.type === "sched" && d.s.id === id ? d.s : null) ||
          (this._data.sched || []).find((x) => x.id === id) ||
          this._boot.summary.due.find((x) => x.id === id);
        if (s) this._openConfirmSchedule(s, el.dataset.occ);
        break;
      }
      case "occ-skip": {
        const occurrence = el.dataset.occ;
        this._returnToSched(id);
        this._dlg = {
          type: "simple",
          title: "Kihagyod ezt az alkalmat?",
          text: `Esedékesség: ${occurrence}\nNem jön létre bizonylat, a sorozat többi alkalma változatlan.`,
          saveLabel: "Kihagyás",
          v: {},
          onSave: async () => {
            await this._api("schedule_skip", { id, occurrence });
          },
        };
        this._render();
        break;
      }
      case "occ-postpone": {
        const occurrence = el.dataset.occ;
        this._returnToSched(id);
        this._dlg = {
          type: "simple",
          title: "Halasztás",
          text: `Eredeti esedékesség: ${occurrence}\nCsak ez az alkalom kerül új napra, a sorozat többi része változatlan.`,
          saveLabel: "Halasztás",
          v: { new_date: el.dataset.due > today() ? el.dataset.due : today() },
          fields: [{ key: "new_date", label: "Új esedékesség", type: "date" }],
          onSave: async (v) => {
            await this._api("schedule_postpone", { id, occurrence, new_date: v.new_date });
          },
        };
        this._render();
        break;
      }
      case "sch-close":
        this._afterSave = null;
        this._dlg = {
          type: "simple",
          title: "Lezárod az ütemezést?",
          text: "Nincs több fizetés: a függő alkalmak eltűnnek, a tétel lezártként megmarad. A már megerősített bizonylatok megmaradnak.",
          saveLabel: "Lezárás",
          danger: true,
          v: {},
          onSave: async () => {
            await this._api("schedule_close", { id });
          },
        };
        this._render();
        break;
      case "w-new":
        this._openWealth(null, el.dataset.side === "liability" ? "liability" : "asset");
        break;
      case "w-edit":
        this._openWealth((this._data.wealth || []).find((x) => x.id === id));
        break;
      case "w-months":
        this._wealthMonths = Number(el.dataset.m) || 12;
        this._run(() => this._load());
        break;
      case "g-new":
        this._openGoal();
        break;
      case "g-edit":
        this._openGoal((this._data.goals || []).find((x) => x.id === id));
        break;
      case "cf-days":
        this._cfDays = Number(el.dataset.d) || 90;
        this._run(() => this._load());
        break;
      case "b-new":
        this._openBudget();
        break;
      case "b-edit":
        this._openBudget(this._budgetList().find((x) => x.id === id));
        break;
      case "per-go":
        this._perMenu = "";
        if (el.dataset.key === "budget") this._budgetMonth = el.dataset.m;
        else {
          this._revMonth = el.dataset.m;
          this._revCat = null;
        }
        this._run(async () => {
          await this._loadView();
          this._render();
        });
        break;
      case "per-menu":
        this._perMenu = menuWas === el.dataset.key ? "" : el.dataset.key;
        this._render();
        break;
      case "per-page": {
        const track = el.closest(".pb").querySelector(".pb-track");
        track.scrollTo({ left: Number(el.dataset.n) * track.clientWidth, behavior: "smooth" });
        break;
      }
      case "per-quick":
        this._perSet(el.dataset.key, { kind: "quick", q: el.dataset.q, page: 0 });
        break;
      case "per-unit":
        this._perSet(el.dataset.key, { kind: "unit", unit: el.dataset.u, off: 0, page: 1 });
        break;
      case "per-step": {
        const p = this._per[el.dataset.key];
        const on = p.kind === "unit";
        this._perSet(el.dataset.key, { kind: "unit", unit: p.unit || "month", off: Math.min((on ? p.off : 0) + Number(el.dataset.step), 0), page: 1 });
        break;
      }
      case "per-date":
        try {
          el.showPicker();
        } catch (err) {
          // a böngésző magától nyitja meg a naptárat
        }
        break;
      case "tree-toggle":
        if (this._expanded.has(el.dataset.key)) this._expanded.delete(el.dataset.key);
        else this._expanded.add(el.dataset.key);
        this._render();
        break;
      case "drill": {
        const parse = (k) => (k === "null" ? null : /^-?\d+$/.test(k) ? Number(k) : k);
        const filters = [{ group: el.dataset.g, key: parse(el.dataset.k) }];
        if (el.dataset.g2) filters.push({ group: el.dataset.g2, key: parse(el.dataset.k2) });
        this._run(() => this._openEntries(el.dataset.kind || this._rep.kind, filters, el.dataset.title));
        break;
      }
      case "tip": {
        const tipEl = this._content.querySelector(`#tip-${el.dataset.target}`);
        if (tipEl) tipEl.textContent = el.dataset.tip;
        break;
      }
      case "r-new":
        this._openRate();
        break;
      case "r-edit":
        this._openRate(this._boot.rates.find((x) => x.id === id));
        break;
      case "acc-mode":
        this._accMode = el.dataset.mode === "chart" ? "chart" : "list";
        try {
          localStorage.setItem("hu_penzugyek_acc_mode", this._accMode);
        } catch (err) {
          // a választás megjegyzése nem létfontosságú
        }
        this._render();
        this._run(() => this._load());
        break;
      case "acc-open":
        // A számla a Számlák fülön nyílik meg (lista vagy grafikon), nem a Bizonylatok fülön.
        this._accOpen = id;
        this._view = "overview";
        this._data = {};
        this._render();
        this._run(() => this._load());
        break;
      case "tx-copy": {
        const copy = { ...d.v, id: null, date: today(), time: nowTime(), lines: d.lines.map((l) => ({ ...l })) };
        this._dlg = null;
        this._openTx("tx", copy);
        this._toast("Másolat készült – mentés után új bizonylat lesz.");
        break;
      }
      case "mr-go":
        this._revMonth = el.dataset.m;
        this._revCat = null;
        this._run(async () => {
          await this._loadView();
          this._render();
        });
        break;
      case "mr-cat": {
        this._revCat = el.dataset.c;
        this._render();
        // A „Mi változott?” sorából a részletekhez ugrik.
        const det = el.classList.contains("mr-chg") && this._content.querySelector(".mr-det");
        if (det) det.scrollIntoView({ block: "center" });
        break;
      }
      case "mr-open": {
        const key = el.dataset.c === "null" ? null : Number(el.dataset.c);
        const rv = this._data.review;
        this._run(() => this._openEntries("expense", [{ group: el.dataset.g, key }], el.dataset.title, rv));
        break;
      }
      case "drill-into":
        this._rep.path = [...(this._rep.path || []), Number(el.dataset.id)];
        this._render();
        break;
      case "drill-to":
        this._rep.path = (this._rep.path || []).slice(0, Number(el.dataset.depth));
        this._render();
        break;
      case "m-new":
        this._openMaster(el.dataset.table);
        break;
      case "m-edit":
        this._openMaster(
          el.dataset.table,
          this._boot[el.dataset.table].find((x) => x.id === id)
        );
        break;
      case "cat-pick": {
        const top = this._subs[this._subs.length - 1];
        const target = el.dataset.target;
        const selected = target === "line" && top ? top.v.category_id : d.lines[0].category_id;
        // A kiválasztott kategória szülői nyitva indulnak.
        const open = [];
        let at = this._boot.categories.find((c) => c.id === Number(selected));
        while (at && at.parent_id) {
          open.push(at.parent_id);
          at = this._boot.categories.find((c) => c.id === at.parent_id);
        }
        this._subs.push({ type: "catpick", target, selected: selected || "", open });
        this._render();
        break;
      }
      case "cat-toggle": {
        const pick = this._subs[this._subs.length - 1];
        const id = Number(el.dataset.id);
        pick.open = pick.open.includes(id) ? pick.open.filter((x) => x !== id) : [...pick.open, id];
        this._render();
        break;
      }
      case "cat-choose": {
        const pick = this._subs.pop();
        const below = this._subs[this._subs.length - 1];
        const id = el.dataset.id ? Number(el.dataset.id) : "";
        if (pick.target === "line" && below) below.v.category_id = id;
        else d.lines[0].category_id = id;
        this._render();
        break;
      }
      case "fx-sign":
        d.v.kind = d.v.kind === "income" ? "expense" : "income";
        this._render();
        break;
      case "fx-clear": {
        const field = el.dataset.field;
        if (field.startsWith("l0:")) d.lines[0][field.slice(3)] = "";
        else d.v[field] = "";
        this._render();
        break;
      }
      case "fx-add":
        this._subs.push({ type: "add", table: el.dataset.table, v: { name: "", parent_id: "" } });
        this._render();
        break;
      case "fx-split":
        // Megosztás: az eddigi kategória és költséghely az első tételsor lesz a teljes összeggel.
        d.split = true;
        d.touched = true;
        d.v.default_cc = d.lines[0].cost_center_id || "";
        d.lines[0].amount = d.v.amount;
        if (!num(d.lines[0].amount)) d.lines = [];
        this._render();
        break;
      case "fx-unsplit": {
        const first = d.lines[0] || { category_id: "", cost_center_id: d.v.default_cc || "", note: "" };
        d.split = false;
        d.lines = [{ ...first, amount: d.v.amount }];
        this._render();
        break;
      }
      case "ln-add": {
        const rest = Math.round((num(d.v.amount) - d.lines.reduce((a, l) => a + num(l.amount), 0)) * 100) / 100;
        this._subs.push({
          type: "line",
          index: null,
          v: { category_id: "", cost_center_id: d.v.default_cc || "", amount: rest > 0 ? String(rest).replace(".", ",") : "", note: "" },
        });
        this._render();
        break;
      }
      case "ln-edit":
        this._subs.push({ type: "line", index: Number(el.dataset.i), v: { ...d.lines[Number(el.dataset.i)] } });
        this._render();
        break;
      case "ln-del":
        d.lines.splice(Number(el.dataset.i), 1);
        this._render();
        break;
      case "calc-open": {
        const top = this._subs[this._subs.length - 1];
        const current = el.dataset.target === "line" && top ? top.v.amount : d.v[el.dataset.target];
        this._subs.push({ type: "calc", target: el.dataset.target, expr: String(current || "").replace(/\s/g, "") });
        this._render();
        break;
      }
      case "calc-key": {
        const calc = this._subs[this._subs.length - 1];
        const key = el.dataset.k;
        if (key === "C") calc.expr = "";
        else if (key === "⌫") calc.expr = calc.expr.slice(0, -1);
        else if (key === "=") {
          try {
            calc.expr = String(this._calcEval(calc.expr)).replace(".", ",");
          } catch (err) {
            this._toast(err.message);
          }
        } else calc.expr += key;
        const display = this._content.querySelector("#calc-display");
        if (display) display.textContent = calc.expr || "0";
        break;
      }
      case "sub-cancel":
        this._subs.pop();
        this._render();
        break;
      case "sub-ok":
        try {
          this._subOk();
        } catch (err) {
          this._toast(err.message);
        }
        break;
      case "dlg-close":
        this._dlg = null;
        if (this._docsChanged) {
          // Csatolmány változott: a lista gemkapcsa is frissüljön.
          this._docsChanged = false;
          this._run(() => this._load());
        }
        if (this._afterSave) {
          // Megszakított megerősítés vagy halasztás: vissza a részletező ablakba.
          const back = this._afterSave;
          this._afterSave = null;
          this._run(back);
        } else {
          this._render();
        }
        break;
      case "dlg-del":
        this._dlg = {
          type: "simple",
          title: "Biztosan törlöd?",
          text: d.deleteText || "",
          saveLabel: "Törlés",
          danger: true,
          v: {},
          onSave: d.onDelete,
        };
        this._render();
        break;
      case "dlg-save":
      case "dlg-save-new":
        this._run(async () => {
          this._comboCheck();
          await d.onSave(d.v);
          const again = act === "dlg-save-new" ? { account_id: d.v.account_id, date: d.v.date, time: d.v.time } : null;
          if (d.type === "tx" && d.mode === "tx") this._lastAccount = d.v.account_id;
          this._dlg = null;
          await this._load();
          if (again) {
            // Mentés és új: a számla, a dátum és az időpont megmarad.
            this._afterSave = null;
            this._openTx("tx", again);
            this._toast("Mentve – jöhet a következő bizonylat.");
            return;
          }
          if (this._afterSave) {
            const back = this._afterSave;
            this._afterSave = null;
            await back();
          }
          if (this._importError) {
            const message = this._importError;
            this._importError = null;
            this._showImportError(message);
          } else if (this._importResult) {
            const result = this._importResult;
            this._importResult = null;
            this._showImportResult(result);
          }
          if (this._notice) {
            this._toast(this._notice);
            this._notice = null;
          }
        });
        break;
      default:
        break;
    }
  }
}

if (!customElements.get("hu-penzugyek-panel")) {
  customElements.define("hu-penzugyek-panel", HuPenzugyekPanel);
}
