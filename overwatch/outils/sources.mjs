// Lecture des sources publiques. Une requête à la fois, avec une pause : ce sont les serveurs des autres.
export const RANGS = { tous: 'All', bronze: 'Bronze', argent: 'Silver', or: 'Gold', platine: 'Platinum', emeraude: 'Emerald', diamant: 'Diamond', maitre: 'Master', 'grand-maitre': 'Grandmaster' };
const pause = ms => new Promise(r => setTimeout(r, ms));
const html = s => s.replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');

export async function lireUrl(url, { fetch = globalThis.fetch, attente = 400 } = {}) {
  // Trois essais : une seule page lente ne doit pas faire perdre tout le relevé. Un refus (4xx) arrête tout de suite.
  for (let essai = 1; ; essai++) {
    await pause(attente * (essai === 1 ? 1 : 8 * essai));
    try {
      const r = await fetch(url, { headers: { 'user-agent': 'Mozilla/5.0 (site de fans)', accept: '*/*' }, signal: AbortSignal.timeout(30000) });
      if (!r.ok) throw Object.assign(new Error('réponse ' + r.status + ' de ' + new URL(url).host), { refus: r.status < 500 && r.status !== 429 });
      return await r.text();
    } catch (e) { if (e.refus || essai >= 3) throw e; }
  }
}

/* ---------- Blizzard ---------- */
export const urlTaux = ({ carte = 'all-maps', rang = 'All', langue = 'en-us' } = {}) =>
  `https://overwatch.blizzard.com/${langue}/rates/?input=PC&map=${carte}&region=Europe&role=All&rq=1&tier=${rang}`;
export function lireTaux(page) {
  const m = page.match(/allrows="([^"]*)"/);
  if (!m) throw new Error('tableau des taux introuvable');
  const l = JSON.parse(html(m[1])).map(x => ({ id: x.id, name: x.cells.name, winrate: x.cells.winrate, pickrate: x.cells.pickrate, banrate: x.cells.banrate, couleur: (x.hero?.color || '').slice(0, 6) }));
  if (l.length < 45) throw new Error('seulement ' + l.length + ' héros dans le tableau');
  return l;
}
export const nu = ({ couleur, ...x }) => x;
export const lireOptionsCartes = page => Object.fromEntries([...page.matchAll(/<option[^>]*data-rqs="[^"]*"[^>]*value="([^"]+)"[^>]*>([^<]*)/g)].map(m => [m[1], html(m[2]).trim()]));

export async function releverRangs(opt) {
  const rangs = {};
  for (const [id, t] of Object.entries(RANGS)) {
    const page = await lireUrl(urlTaux({ rang: t }), opt);
    // La page dit elle-même quel rang elle montre : on refuse un relevé qui ne correspond pas.
    if (!new RegExp('selected="selected" value="' + t + '"').test(page) || !/selected="selected" value="1"/.test(page)) throw new Error('la page ne montre pas le rang demandé (' + t + ')');
    rangs[id] = lireTaux(page).map(nu);
  }
  return rangs;
}

export async function releverBlizzard(cartesConnues, opt) {
  const une = async o => { const page = await lireUrl(urlTaux(o), opt); if (!page.includes('selected="selected" value="' + (o.carte || 'all-maps') + '"')) throw new Error('la page ne montre pas la carte demandée (' + o.carte + ')'); return page; };
  const accueil = await une({}), cartes = Object.keys(lireOptionsCartes(accueil)).filter(c => c !== 'all-maps'), tout = lireTaux(accueil), rates = { 'all-maps': tout.map(nu) };
  if (cartes.length < 20) throw new Error('seulement ' + cartes.length + ' cartes dans le menu');
  for (const c of cartes) rates[c] = lireTaux(await une({ carte: c })).map(nu);
  const rangs = await releverRangs(opt), fr = lireOptionsCartes(await lireUrl(urlTaux({ langue: 'fr-fr' }), opt));
  return { rates, rangs, noms: fr, couleurs: Object.fromEntries(tout.filter(x => /^[0-9a-f]{6}$/i.test(x.couleur)).map(x => [x.id, '#' + x.couleur])), nomsAnglais: Object.fromEntries(tout.map(x => [x.id, x.name])) };
}

/* ---------- OverFast ---------- */
const OF = 'https://overfast-api.tekrop.fr';
export async function releverOverfast(opt) {
  const json = async u => JSON.parse(await lireUrl(OF + u, opt)), list = await json('/heroes?locale=fr-fr'), heroes = {};
  if (!Array.isArray(list) || list.length < 45) throw new Error('liste des héros incomplète');
  for (const h of list) {
    const d = await json('/heroes/' + h.key + '?locale=fr-fr');
    if (!d.abilities?.length || ['minor', 'major'].some(t => d.perks?.[t]?.length !== 2) || !d.hitpoints?.total) throw new Error('fiche incomplète : ' + h.key);
    heroes[h.key] = d;
  }
  const maps = await json('/maps'); if (!Array.isArray(maps) || maps.length < 20) throw new Error('liste des cartes incomplète');
  return { list, heroes, maps };
}

/* ---------- Wiki ---------- */
// Lit les modèles {{Ability_details}} d'une page et déplie les modèles simples qui portent les chiffres.
function modele(texte, i) { let n = 0; for (let j = i; j < texte.length; j++) { if (texte.startsWith('{{', j)) { n++; j++; } else if (texte.startsWith('}}', j)) { n--; j++; if (!n) return texte.slice(i + 2, j - 1); } } return ''; }
function couper(s) { const out = []; let n = 0, d = 0; for (let j = 0; j < s.length; j++) { const p = s.slice(j, j + 2); if (p === '{{' || p === '[[') { n++; j++; } else if (p === '}}' || p === ']]') { n--; j++; } else if (s[j] === '|' && !n) { out.push(s.slice(d, j)); d = j + 1; } } out.push(s.slice(d)); return out; }
function deplier(s, vars) {
  s = s.replace(/<!--[\s\S]*?-->/g, '').replace(/<ref[\s\S]*?(<\/ref>|\/>)/g, '');
  for (let i; (i = s.lastIndexOf('{{')) >= 0;) {
    const m = modele(s, i); if (!m) { s = s.slice(0, i) + s.slice(i + 2); continue; }
    const p = couper(m), tete = p[0].trim(); let v = '';
    if (/^#vardefineecho:/i.test(tete)) { v = p.slice(1).join('|').trim(); vars[tete.split(':')[1].trim()] = v; }
    else if (/^#vardefine:/i.test(tete)) vars[tete.split(':')[1].trim()] = p.slice(1).join('|').trim();
    else if (/^#var:/i.test(tete)) v = vars[tete.split(':')[1].trim()] ?? (p[1] || '').trim();
    else if (/^tt$/i.test(tete)) v = p[1].trim() + (p[2] ? ' (' + p[2].trim() + ')' : '');
    else v = (p[1] || '').trim();
    s = s.slice(0, i) + v + s.slice(i + m.length + 4);
  }
  return s.replace(/\[\[(?:[^\]|]*\|)?([^\]]*)\]\]/g, '$1').replace(/<br\s*\/?>/gi, ' ; ').replace(/<[^>]+>/g, '').replace(/'{2,}/g, '').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();
}
export function lireWiki(texte) {
  const vars = {}, out = {};
  for (const m of texte.matchAll(/\{\{ability[ _]details/gi)) {
    const champs = {}; for (const c of couper(modele(texte, m.index)).slice(1)) { const i = c.indexOf('='); if (i > 0) champs[c.slice(0, i).trim()] = deplier(c.slice(i + 1), vars); }
    if (champs.ability_name) (out[champs.ability_name.toLowerCase()] = out[champs.ability_name.toLowerCase()] || []).push(champs);
  }
  return out;
}
export async function releverWiki(noms, opt) { // noms : { id: nom anglais }
  const ids = Object.keys(noms), pages = {};
  for (let i = 0; i < ids.length; i += 20) {
    const lot = ids.slice(i, i + 20), r = JSON.parse(await lireUrl('https://overwatch.fandom.com/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&redirects=1&format=json&formatversion=2&titles=' + encodeURIComponent(lot.map(k => noms[k]).join('|')), opt));
    const vers = {}; for (const x of [...(r.query?.normalized || []), ...(r.query?.redirects || [])]) vers[x.from] = x.to;
    const par = Object.fromEntries((r.query?.pages || []).map(p => [p.title, p.revisions?.[0]?.slots?.main?.content]));
    for (const k of lot) { let t = noms[k]; for (let j = 0; j < 3 && vers[t]; j++) t = vers[t]; if (par[t]) pages[k] = lireWiki(par[t]); }
  }
  if (Object.keys(pages).length < ids.length * .8) throw new Error('seulement ' + Object.keys(pages).length + ' pages lues');
  return pages;
}
