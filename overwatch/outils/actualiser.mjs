// Relit OverFast, Blizzard et le wiki, montre ce qui change, puis reconstruit le site.
// Lancer : node outils/actualiser.mjs            (compte environ 110 requêtes, une à la fois)
//          node outils/actualiser.mjs --voir     montre les changements sans rien écrire
//          --sources overfast,blizzard,wiki      n'en relit que certaines
//          --donnees DOSSIER                     travaille sur une copie de data/ (essais)
// Une source qui échoue garde son ancien relevé, et le programme le dit.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { empreinte } from './contrat.mjs';
import { releverBlizzard, releverOverfast, releverWiki } from './sources.mjs';
const opt = (n, d = '') => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : process.argv[i + 1] || ''; }, voir = process.argv.includes('--voir');
const data = path.resolve(opt('donnees', fileURLToPath(new URL('../data', import.meta.url)))), brut = f => path.join(data, 'brut', f + '.json'), lire = f => JSON.parse(fs.readFileSync(brut(f)));
const choisies = opt('sources', 'overfast,blizzard,wiki').split(','), d = new Date(), date = [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-');
const pannes = (process.env.ALBUM_PANNE || '').split(','); // essai : force l'échec d'une source
const reseau = nom => ({ attente: 350, ...(pannes.includes(nom) ? { attente: 0, fetch: async () => { throw new Error('panne simulée'); } } : {}) });
const neufs = {}, avant = {}, echecs = [], dire = (t, l, max = 12) => { if (l.length) console.log('  ' + t + '\n    ' + l.slice(0, max).join('\n    ') + (l.length > max ? '\n    et ' + (l.length - max) + ' autres' : '')); };
async function source(nom, titre, f) {
  if (!choisies.includes(nom)) return; console.log(titre);
  try { if (await f() === 0) console.log('  Rien de nouveau.'); } catch (e) { echecs.push(titre); console.log('  ÉCHEC : ' + e.message + '. L’ancien relevé est gardé.'); }
}
const of0 = lire('overfast-heroes'), noms0 = lire('noms-cartes');

await source('overfast', 'OverFast (héros, textes, cartes)', async () => {
  const n = await releverOverfast(reseau('overfast')), h0 = of0.heroes, l = [], nom = k => (n.heroes[k] || h0[k]).name;
  dire('Nouveaux héros :', Object.keys(n.heroes).filter(k => !h0[k]).map(nom)); dire('Héros disparus :', Object.keys(h0).filter(k => !n.heroes[k]).map(nom));
  for (const k of Object.keys(n.heroes)) if (h0[k] && empreinte(h0[k]) !== empreinte(n.heroes[k])) {
    const a = h0[k], b = n.heroes[k], ch = []; if (JSON.stringify(a.hitpoints) !== JSON.stringify(b.hitpoints)) ch.push('points de vie ' + a.hitpoints.total + ' puis ' + b.hitpoints.total);
    const de = (x, y, quoi) => { for (const p of y) { const o = x.find(z => z.name === p.name); if (!o) ch.push(quoi + ' nouveau : ' + p.name); else if (o.description !== p.description) ch.push(quoi + ' modifié : ' + p.name); } for (const o of x) if (!y.some(p => p.name === o.name)) ch.push(quoi + ' retiré : ' + o.name); };
    de(a.abilities, b.abilities, 'sort'); de([...a.perks.minor, ...a.perks.major], [...b.perks.minor, ...b.perks.major], 'atout'); l.push(b.name + ' : ' + (ch.join(' ; ') || 'ordre des textes'));
  }
  dire('Héros modifiés (leurs conseils seront marqués « à relire ») :', l, 60);
  const m0 = lire('overfast-maps'), cartes = n.maps.filter(m => !m0.maps.some(x => x.key === m.key)).map(m => m.name); dire('Nouvelles cartes :', cartes);
  neufs['overfast-heroes'] = { ...of0, date, list: n.list, heroes: n.heroes }; neufs['overfast-maps'] = { ...m0, date, maps: n.maps };
  return l.length + cartes.length + Object.keys(n.heroes).filter(k => !h0[k]).length;
});
await source('blizzard', 'Blizzard (taux par carte et par rang)', async () => {
  const n = await releverBlizzard(null, reseau('blizzard')), r0 = lire('blizzard-rates'), g0 = lire('blizzard-rangs'), par = l => Object.fromEntries(l.map(x => [x.id, x])), a = par(r0.rates['all-maps']), b = n.rates['all-maps'];
  const bouge = b.filter(x => a[x.id] && Math.abs(x.winrate - a[x.id].winrate) >= .1).sort((x, y) => Math.abs(y.winrate - a[y.id].winrate) - Math.abs(x.winrate - a[x.id].winrate)).map(x => x.name + ' : ' + a[x.id].winrate + ' % puis ' + x.winrate + ' %');
  dire('Taux de victoire qui bougent :', bouge, 10); const cartes = Object.keys(n.rates).filter(c => !r0.rates[c]), parties = Object.keys(r0.rates).filter(c => !n.rates[c]); dire('Cartes ajoutées :', cartes); dire('Cartes retirées :', parties);
  neufs['blizzard-rates'] = { ...r0, date, rates: n.rates }; neufs['blizzard-rangs'] = { ...g0, date, rangs: n.rangs };
  neufs['noms-cartes'] = { ...noms0, date, noms: { ...noms0.noms, ...Object.fromEntries(Object.entries(n.noms).filter(([k]) => !noms0.noms[k])) }, couleurs: { ...noms0.couleurs, ...n.couleurs }, nomsAnglais: { ...noms0.nomsAnglais, ...n.nomsAnglais } };
  return bouge.length + cartes.length + parties.length;
});
await source('wiki', 'Wiki Overwatch (chiffres des capacités)', async () => {
  const w0 = lire('wiki-capacites'), heros = (neufs['overfast-heroes'] || of0).heroes, noms = Object.fromEntries(Object.keys(heros).map(k => [k, (neufs['noms-cartes'] || noms0).nomsAnglais[k]]).filter(x => x[1])), pages = await releverWiki(noms, reseau('wiki'));
  const chiffres = s => (String(s).match(/\d+(?:\.\d+)?/g) || []).join(' '), l = [], perdus = [], capacites = structuredClone(w0.capacites);
  for (const [k, liste] of Object.entries(capacites)) for (const c of liste) {
    const v = pages[k]?.[String(c.en).toLowerCase()]; if (!v) { perdus.push(noms[k] + ' : ' + c.en); continue; }
    const w = v.find(x => x.ability_type === c.ability_type) || v[0];
    for (const champ of Object.keys(c)) if (!['en', 'key', 'ability_type', 'headshot', 'dps', 'hps'].includes(champ) && w[champ] && chiffres(w[champ]) && chiffres(w[champ]) !== chiffres(c[champ])) { l.push(noms[k] + ', ' + c.en + ', ' + champ + ' : ' + c[champ] + ' puis ' + w[champ]); c[champ] = w[champ]; }
  }
  const nus = Object.keys(heros).filter(k => (capacites[k]?.length || 0) !== heros[k].abilities.length).map(k => heros[k].name);
  dire('Chiffres modifiés :', l, 40); dire('Capacités introuvables sur le wiki, anciens chiffres gardés :', perdus); dire('À associer à la main dans data/brut/wiki-capacites.json (même ordre que les sorts officiels) :', nus);
  neufs['wiki-capacites'] = { ...w0, date, capacites }; return l.length + nus.length;
});

if (voir) { console.log('\nMode --voir : rien n’a été écrit.'); process.exit(echecs.length ? 1 : 0); }
if (!Object.keys(neufs).length) { console.log('\nAucune source lue. Le site n’a pas changé.'); process.exit(1); }
const ecrire = (f, t) => { fs.writeFileSync(brut(f) + '.tmp', t); fs.renameSync(brut(f) + '.tmp', brut(f)); };
for (const [f, v] of Object.entries(neufs)) { avant[f] = fs.readFileSync(brut(f), 'utf8'); ecrire(f, JSON.stringify(v)); }
const construire = () => spawnSync(process.execPath, [fileURLToPath(new URL('construire.mjs', import.meta.url)), '--donnees', data], { encoding: 'utf8' });
console.log('\nReconstruction'); let r = construire(); console.log((r.stdout + r.stderr).trim().replace(/^/gm, '  '));
if (r.status !== 0) { for (const [f, t] of Object.entries(avant)) ecrire(f, t); construire(); console.log('La reconstruction a échoué. Les anciens relevés sont remis en place.'); process.exit(1); }
console.log(echecs.length ? '\nTerminé, sauf : ' + echecs.join(', ') + '. Ces relevés gardent leur ancienne date.' : '\nTerminé. Lance maintenant : node outils/tests.mjs');
if (echecs.length) process.exitCode = 1;
