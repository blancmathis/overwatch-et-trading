/* Ce que les deux pages partagent : écrire en français, fabriquer des éléments, dessiner une figurine. */
const $ = id => document.getElementById(id);
const calme = matchMedia("(prefers-reduced-motion: reduce)");

/* ---------- Écriture française ---------- */
const nombre = (v, d = 0, signe = false) => new Intl.NumberFormat("fr-FR", {
  minimumFractionDigits: d, maximumFractionDigits: d, signDisplay: signe ? "exceptZero" : "auto" }).format(v).replace("-", "−");
const prix = v => nombre(v, Math.abs(v) < 10 ? 4 : Math.abs(v) < 1000 ? 2 : 0);
const pct = (v, d = 0, signe = false) => nombre(v * 100, d, signe) + " %";
const date = (t, o = { day: "numeric", month: "short", year: "numeric" }) => new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", ...o }).format(t).replace(/(^| )1(?= \p{L})/u, "$11er");
const instant = iso => { const o = { timeZone: "Europe/Paris" }, t = Noyau.ms(iso); return date(t, { day: "numeric", month: "short", year: "numeric", ...o }) + " à " + date(t, { hour: "2-digit", minute: "2-digit", ...o }); };
const phrase = s => s ? (s.charAt(0).toUpperCase() + s.slice(1) + (/[.!?…]$/.test(s) ? "" : ".")).replace(/(^|[\s(])-(?=\d)/g, "$1−").replace(/ (?=[%:;?!])/g, "\u00a0") : "";
/* [première phrase, le reste] : un titre reste court. */
const couper = s => { const k = phrase(s).search(/[.!?] (?=[A-ZÉÀ])/); return k < 0 ? [phrase(s), ""] : [phrase(s).slice(0, k + 1), phrase(s).slice(k + 2)]; };
const fini = Number.isFinite;

const pluriel = (n, mot) => n + " " + mot + (n > 1 ? "s" : "");
const fleche = s => s > 0 ? "▲" : s < 0 ? "▼" : "•";
const camp = s => s > 0 ? "hausse" : s < 0 ? "baisse" : "";

const SVG = new Set(["svg", "g", "path", "line", "rect", "text", "circle"]);
function el(nom, attributs = {}, ...enfants) {
  const e = SVG.has(nom) ? document.createElementNS("http://www.w3.org/2000/svg", nom) : document.createElement(nom);
  for (const [k, v] of Object.entries(attributs)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...enfants.filter(x => x !== null && x !== undefined));
  return e;
}
const signe = s => el("span", { class: "fleche " + camp(s), "aria-label": s > 0 ? "hausse" : s < 0 ? "baisse" : "neutre" }, fleche(s));

function choix(id, valeur, liste, changer) {
  $(id).replaceChildren(...liste.map(([v, titre]) => {
    const entree = el("input", { type: "radio", name: id, value: v, onchange: () => changer(v) });
    entree.checked = v === valeur;
    return el("label", {}, entree, el("span", {}, titre));
  }));
}


function figurine(type, sens = 0) {
  const m = dessinDe(type), bas = m && !m.droit && sens < 0, y = v => bas ? 40 - v : v;
  const s = el("svg", { class: "figurine", viewBox: "0 0 64 40", "aria-hidden": "true" });
  if (!m) return s;
  const tour = bas ? "matrix(1 0 0 -1 0 40)" : null, trace = d => d.startsWith("M") ? d : "M" + d;
  (m.v ?? []).forEach((v, k) => s.append(el("rect", { class: "plein", x: 5 + k * 8, y: 39 - v, width: 5, height: v, rx: 1 })));
  (m.h ?? []).forEach((v, k) => s.append(el("rect", { class: "plein", x: 1, y: 3 + k * 6, width: v * 0.6, height: 3.5, rx: 1 })));
  if (m.p) s.append(el("path", { class: "rep", d: m.p, transform: tour }));
  if (m.t) s.append(el("path", { d: trace(m.t), transform: tour }));
  for (const [x, h, b, o, c] of m.b ?? []) {
    const monte = bas ? c > o : c < o, haut = Math.min(y(o), y(c));
    s.append(el("path", { d: "M" + x + " " + y(h) + "V" + y(b) }), el("rect", { class: monte ? "creuse" : "plein", x: x - 5, y: haut, width: 10, height: Math.max(1.5, Math.abs(o - c)), rx: 1 }));
  }
  return s;
}
