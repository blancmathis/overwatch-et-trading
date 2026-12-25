// Ouvre toutes les pages dans un navigateur sans fenêtre et cherche : erreur JS, débordement horizontal, page vide, lien interne mort, cible tactile trop petite.
// Lancer : PLAYWRIGHT=/chemin/node_modules/playwright-core node outils/verifier-pages.mjs [--dossier SITE] [--captures DOSSIER]
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
const opt = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : process.argv[i + 1]; };
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT || 'playwright-core');
const dossier = path.resolve(opt('dossier', fileURLToPath(new URL('..', import.meta.url)))), captures = opt('captures', '');
const A = JSON.parse(fs.readFileSync(path.join(dossier, 'data/site.json')));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.woff2': 'font/woff2' };
const serveur = http.createServer((q, r) => { const f = path.join(dossier, decodeURIComponent(new URL(q.url, 'http://x').pathname).replace(/\/$/, '/index.html')); if (!f.startsWith(dossier) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); r.end(fs.readFileSync(f)); });
await new Promise(r => serveur.listen(0, '127.0.0.1', r));
const bases = { file: pathToFileURL(path.join(dossier, 'index.html')).href, http: 'http://127.0.0.1:' + serveur.address().port + '/' };
const PAGES = { accueil: '#/', 'match-vide': '#/?vide', 'match-plein': '#/?carte=kings-row&rang=or&moi=ana&avec=reinhardt,genji,tracer,kiriko&contre=winston,echo,pharah,juno,lucio', 'match-abime': '#/?carte=%E0%A4%A&moi=<b>x&contre=winston,winston,zzz&rang=99', heros: '#/heros', classement: '#/heros?vue=classement&rang=grand-maitre', fiche: '#/heros/ana', duel: '#/duel/ana/winston', 'duel-sans-texte': '#/duel/sierra/juno', 'duel-miroir': '#/duel/ana/ana', duels: '#/duels', 'duels-heros': '#/duels?heros=genji', cartes: '#/cartes', carte: '#/cartes/busan', methode: '#/methode', inconnue: '#/nimporte/quoi' };
const nav = await chromium.launch({ headless: true, ...(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {}) });
let vues = 0; const pannes = [], petites = new Map(), liens = new Map(), reperes = new Map();
const idsH = new Set(A.heros.map(h => h.id)), idsC = new Set(A.cartes.map(c => c.id));
// Un lien interne est bon s'il mène à une page, un héros, une carte et un repère qui existent.
function mort(h) {
  const [chemin, q = ''] = h.replace(/^#\/?/, '').split('?'), [p, a, b, ...reste] = chemin.split('/'), P = new URLSearchParams(q);
  if (reste.length || (P.get('heros') && !idsH.has(P.get('heros'))) || (P.get('carte') && !idsC.has(P.get('carte')))) return true;
  if (p === 'heros') return !!a && (!idsH.has(a) || (!!b && !reperes.get(a)?.has(b)));
  if (p === 'duel') return !idsH.has(a) || !idsH.has(b);
  if (p === 'cartes') return !!a && !idsC.has(a);
  return !['', 'duels', 'methode'].includes(p) || !!a;
}
async function voir(p, nom, url, erreurs) {
  erreurs.length = 0; await p.goto('about:blank'); await p.goto(url, { waitUntil: 'domcontentloaded' }); await p.waitForTimeout(60); vues++;
  const r = await p.evaluate(() => { const w = document.documentElement.clientWidth, larges = document.documentElement.scrollWidth > w ? [...document.querySelectorAll('main *')].filter(x => x.getBoundingClientRect().right > w + 1 && !x.closest('.sommaire')).slice(0, 3).map(x => x.tagName + '.' + x.className) : null;
    const petites = [...document.querySelectorAll('button,select,input:not([type=checkbox]),summary')].filter(x => x.offsetParent && x.getBoundingClientRect().height < 40).map(x => x.className || x.tagName);
    return { larges, texte: document.querySelector('main').innerText.length, casse: /undefined|\bNaN\b|\[object/.test(document.querySelector('main').innerText + document.querySelector('main').innerHTML), hrefs: [...document.querySelectorAll('a')].map(x => x.getAttribute('href')), ids: [...document.querySelectorAll('main [id]')].map(x => x.id), petites: [...new Set(petites)] }; });
  if (erreurs.length) pannes.push(nom + ' : ' + erreurs.join(' | ')); if (r.larges) pannes.push(nom + ' : déborde ' + r.larges); if (r.texte < 200) pannes.push(nom + ' : page vide'); if (r.casse) pannes.push(nom + ' : undefined ou NaN dans le texte');
  const fiche = url.match(/#\/heros\/([\w-]+)$/); if (fiche) reperes.set(fiche[1], new Set(r.ids));
  for (const x of r.hrefs) if (!x || x === '#') pannes.push(nom + ' : lien sans adresse'); else if (x.startsWith('#/')) liens.set(x, nom); else if (x !== '#contenu' && !(x[0] === '#' && r.ids.includes(x.slice(1))) && !/^https:\/\//.test(x)) pannes.push(nom + ' : lien inattendu ' + x);
  for (const x of r.petites) petites.set(x, nom);
}
for (const [proto, base] of Object.entries(bases)) for (const [larg, haut] of [[1440, 900], [390, 844]]) for (const theme of ['light', 'dark']) {
  const ctx = await nav.newContext({ viewport: { width: larg, height: haut }, colorScheme: theme, reducedMotion: 'reduce', hasTouch: larg < 500, isMobile: larg < 500 }), p = await ctx.newPage(), erreurs = [];
  p.on('pageerror', e => erreurs.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|net::/.test(m.text())) erreurs.push(m.text()); });
  if (!captures) await ctx.route(/^https:/, r => r.abort());
  const etiq = [proto, larg, theme].join(' ');
  for (const [n, h] of Object.entries(PAGES)) await voir(p, etiq + ' ' + n, base + h, erreurs);
  if (proto === 'file') { for (const h of A.heros) await voir(p, etiq + ' ' + h.id, base + '#/heros/' + h.id, erreurs); for (const c of A.cartes) await voir(p, etiq + ' ' + c.id, base + '#/cartes/' + c.id, erreurs); }
  if (captures && proto === 'http') for (const n of ['accueil', 'match-plein', 'fiche', 'duel', 'duels', 'heros', 'classement', 'cartes', 'carte', 'methode']) {
    await p.goto('about:blank'); await p.goto(base + PAGES[n]); await p.evaluate(async () => { document.querySelectorAll('img').forEach(i => i.loading = 'eager'); await Promise.race([Promise.all([...document.images].map(i => i.complete || new Promise(r => { i.onload = i.onerror = r; }))), new Promise(r => setTimeout(r, 9000))]); });
    fs.mkdirSync(captures, { recursive: true }); await p.screenshot({ path: path.join(captures, [n, larg < 500 ? 'mobile' : 'bureau', theme === 'dark' ? 'sombre' : 'clair'].join('-') + '.jpg'), type: 'jpeg', quality: 82, fullPage: true });
  }
  await ctx.close();
}
await nav.close(); serveur.close();
const morts = [...liens].filter(([h]) => mort(h)); for (const [h, n] of morts) pannes.push('lien mort ' + h + ' (' + n + ')');
console.log(vues + ' pages ouvertes. ' + (pannes.length ? pannes.length + ' pannes :\n  ' + pannes.slice(0, 25).join('\n  ') : 'Aucune erreur JS, aucun débordement, ' + liens.size + ' liens internes, aucun mort.'));
if (petites.size) console.log('Cibles de moins de 40 px : ' + [...petites].map(([k, v]) => k + ' (' + v + ')').slice(0, 12).join(' ; '));
if (pannes.length) process.exitCode = 1;
