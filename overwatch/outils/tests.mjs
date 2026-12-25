// Tests du moteur : node outils/tests.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import '../moteur.js';
const ici = new URL('.', import.meta.url), lire = u => JSON.parse(fs.readFileSync(u));
const A = lire(new URL('../data/site.json', ici)), M = globalThis.MOTEUR.creer(A), { K, LIMITES } = globalThis.MOTEUR;
let ok = 0, ko = 0;
const test = (nom, f) => { try { f(); ok++; console.log('  ok  ' + nom); } catch (e) { ko++; console.log('ÉCHEC ' + nom + '\n      ' + e.message.split('\n').slice(0, 6).join('\n      ')); } };
const etat = q => M.lireEtat(q), r1 = x => Math.round(x * 10) / 10;
const enregle = e => { const c = M.compte([...(e.moi ? [e.moi] : []), ...e.avec]), d = M.compte(e.contre); for (const r in LIMITES) { assert.ok(c[r] <= LIMITES[r]); assert.ok(d[r] <= LIMITES[r]); } assert.equal(new Set(e.contre).size, e.contre.length); assert.equal(new Set([e.moi, ...e.avec]).size, e.avec.length + 1); };

test('zéro entrée : état vide, classement possible, aucun verdict', () => { const { etat: e, alertes } = etat(''); assert.ok(M.estVide(e)); assert.equal(alertes.length, 0); const l = M.classer(e); assert.equal(l.length, 55); assert.ok(l.every(s => s.parts.carte === 0 && Number.isFinite(s.total))); assert.equal(M.verdict(e), null); assert.ok(Array.isArray(M.bannir(e))); assert.deepEqual(M.lecture(e).dangers, []); });
test('une seule entrée suffit : un ennemi', () => { const { etat: e } = etat('contre=pharah&role=degats'); const l = M.classer(e); assert.ok(l.length >= 5); assert.ok(l.every(s => M.H[s.id].role === 'damage')); assert.deepEqual(M.lecture(e).dangers.length > 0, true); assert.ok(l.some(s => M.utile(s.id, e).length)); });
test('une seule entrée suffit : la carte', () => { const { etat: e } = etat('carte=busan'); assert.equal(e.carte, 'busan'); assert.ok(M.classer(e).some(s => s.parts.carte !== 0)); });
test('équipes pleines : dix héros, cinq conseils, total égal à la somme des parts', () => {
  const { etat: e, alertes } = etat('carte=kings-row&rang=or&moi=ana&avec=reinhardt,genji,tracer,kiriko&contre=winston,echo,pharah,juno,lucio');
  assert.deepEqual(alertes, []); enregle(e); assert.equal(e.avec.length, 4); assert.equal(e.contre.length, 5); assert.equal(e.role, 'support');
  const l = M.classer(e); assert.ok(l.length >= 5); assert.ok(!l.some(s => e.avec.includes(s.id)));
  for (const s of l) assert.equal(s.total, r1(s.parts.forme + s.parts.carte));
  { const suite = l.filter(s => !s.devant); for (let i = 1; i < suite.length; i++) assert.ok(suite[i - 1].total >= suite[i].total); assert.ok(l.every((s, i) => !s.devant || i === 0)); }
  for (const s of l) assert.ok(M.raison(s, e).texte.length > 10);
});
test('héros en double : gardé une fois, signalé', () => { const { etat: e, alertes } = etat('moi=ana&avec=ana,kiriko,kiriko&contre=genji,genji,tracer'); assert.deepEqual(e.avec, ['kiriko']); assert.deepEqual(e.contre, ['genji', 'tracer']); assert.equal(alertes.length, 3); });
test('même héros dans les deux équipes : permis', () => { const { etat: e, alertes } = etat('moi=ana&contre=ana'); assert.equal(e.moi, 'ana'); assert.deepEqual(e.contre, ['ana']); assert.equal(alertes.length, 0); assert.ok(Number.isFinite(M.score('ana', e).total)); });
for (const q of ['contre=%E0%A4%A&carte=<script>&rang=9&role=chef&moi=__proto__', '&&&===', 'contre=' + 'x,'.repeat(5000), 'moi=constructor&avec=toString,,,&contre=winston', 'CARTE=busan&contre=WINSTON', '%', 'contre=winston,dva,orisa,zarya,sigma,mauga'])
  test('URL abîmée : ' + q.slice(0, 44), () => { const { etat: e } = etat(q); enregle(e); assert.ok(e.carte === '' || M.C[e.carte]); assert.ok(M.classer(e).length >= 5); M.lecture(e); M.bannir(e); M.lireEtat(M.ecrireEtat(e)); });
test('trop de tanks : un seul reste, signalé', () => { const { etat: e, alertes } = etat('contre=winston,dva'); assert.deepEqual(e.contre, ['winston']); assert.equal(alertes.length, 1); });
test('le lien écrit puis relu redonne le même état', () => { const { etat: e } = etat('carte=ilios&rang=grand-maitre&moi=genji&avec=winston,ana&contre=sigma,ashe'); assert.deepEqual(etat(M.ecrireEtat(e)).etat, e); });
test('saisie « winston gen tra »', () => assert.deepEqual(M.analyser('winston gen tra').map(x => x.id), ['winston', 'genji', 'tracer']));
test('saisie française et anglaise, accents, noms en plusieurs mots', () => {
  assert.deepEqual(M.analyser('Fatale widow écho echo torbjorn').map(x => x.id), ['widowmaker', 'widowmaker', 'echo', 'echo', 'torbjorn']);
  assert.deepEqual(M.analyser('junker queen, reine des junkers; wrecking ball soldat 76 jetpack cat').map(x => x.id), ['junker-queen', 'junker-queen', 'wrecking-ball', 'soldier-76', 'jetpack-cat']);
  assert.deepEqual(M.analyser('d.va dva D.Mon s76 rein zen').map(x => x.id), ['dva', 'dva', 'dmon', 'soldier-76', 'reinhardt', 'zenyatta']);
});
test('saisie avec une faute, inconnue, ambiguë', () => { assert.equal(M.analyser('wintson')[0].id, 'winston'); assert.equal(M.analyser('kirko')[0].id, 'kiriko'); assert.equal(M.analyser('zzzz')[0].id, ''); const j = M.analyser('jun')[0]; assert.ok(j.id && j.autres.length); });
test('chaque nom complet, FR ou EN, trouve son héros', () => { for (const h of A.heros) for (const n of [h.nom, h.en, h.id]) assert.deepEqual(M.analyser(n).map(x => x.id), [h.id], n); });
test('ajout : le tank est remplacé, un troisième soutien demande qui part', () => {
  let e = etat('contre=winston,ana,kiriko').etat, r = M.ajouter(e, 'contre', 'dva'); assert.equal(r.parti, 'winston'); assert.deepEqual(r.etat.contre, ['dva', 'ana', 'kiriko']);
  r = M.ajouter(e, 'contre', 'lucio'); assert.equal(r.statut, 'plein'); assert.deepEqual(r.remplacables, ['ana', 'kiriko']); r = M.ajouter(e, 'contre', 'lucio', 'ana'); assert.deepEqual(r.etat.contre, ['winston', 'lucio', 'kiriko']);
  assert.equal(M.ajouter(e, 'contre', 'ana').statut, 'deja'); assert.equal(M.ajouter(etat('moi=winston').etat, 'avec', 'dva').statut, 'mien');
  r = M.ajouter(etat('avec=ana,kiriko').etat, 'moi', 'lucio'); assert.equal(r.statut, 'plein'); r = M.ajouter(etat('avec=ana,kiriko').etat, 'moi', 'ana'); assert.equal(r.etat.moi, 'ana'); assert.deepEqual(r.etat.avec, ['kiriko']); enregle(r.etat);
});
test('verdict : petit gain, on garde ; grand gain, on change', () => {
  let garde = 0, change = 0;
  for (const h of A.heros) { const v = M.verdict(etat('moi=' + h.id + '&carte=busan').etat); assert.equal(v.garder, v.gain < K.seuil); v.garder ? garde++ : change++; assert.equal(v.gain, r1(v.mieux.total - v.moi.total)); }
  assert.ok(garde && change);
});
test('à score presque égal, le premier est le plus utile face aux ennemis placés', () => {
  let n = 0;
  for (const t of A.heros.filter(h => h.role === 'tank')) for (const d of A.heros.filter(h => h.role === 'damage')) for (const role of ['tank', 'degats', 'soutien']) {
    const { etat: e } = etat('role=' + role + '&contre=' + t.id + ',' + d.id), l = M.classer(e), max = Math.max(...l.map(s => s.total)), u = s => M.utile(s.id, e).length;
    assert.ok(max - l[0].total < K.proche); assert.ok(l.every(s => max - s.total >= K.proche || u(s) <= u(l[0]))); if (l[0].devant) { n++; assert.equal(M.score(l[0].devant, e).total, max); assert.ok(u(l[0]) > 0); }
  }
  assert.ok(n > 0);
});
test('utile : rien si un allié le fait déjà, rien sans ennemi', () => { assert.ok(M.utile('soldier-76', etat('contre=pharah').etat).length); assert.deepEqual(M.utile('soldier-76', etat('avec=cassidy&contre=pharah').etat), []); for (const h of A.heros) assert.deepEqual(M.utile(h.id, etat('').etat), []); });
test('filtre « mes héros » et favoris absents du rôle', () => { const e = etat('role=soutien').etat; assert.deepEqual(M.classer(e, { seulement: ['ana', 'genji'] }).map(s => s.id), ['ana']); assert.equal(M.classer(e, { seulement: ['genji'] }).length, 0); });
test('données publiques : aucun champ de duel, de synergie ou de part d’atout', () => { const cles = new Set(); const voir = x => { if (x && typeof x === 'object') for (const [k, y] of Object.entries(x)) { if (!Array.isArray(x)) cles.add(k); voir(y); } }; for (const { v2, ...h } of A.heros) voir(h); for (const k of ['gagne', 'perd', 'partenaires', 'avec', 'style', 'forceEquipe', 'apport', 'cw', 'part', 'bon']) assert.ok(!cles.has(k), k); assert.deepEqual(Object.keys(A).sort(), ['cartes', 'dates', 'date', 'heros'].sort()); });
test('conseils par adversaire : héros connus, ordre alphabétique', () => { for (const h of A.heros) { const l = Object.keys(h.v2?.duels || {}); assert.ok(l.every(x => M.H[x] && x !== h.id)); assert.deepEqual(l, [...l].sort()); } });
test('bannir : jamais le héros conseillé en premier', () => { for (const role of ['tank', 'damage', 'support']) { const e = etat('role=' + role + '&rang=or').etat; assert.equal(e.role, role); assert.ok(!M.bannir(e).some(b => b.id === M.classer(e)[0].id)); } });
test('bannir : jamais un héros déjà pris, toujours un héros au-dessus de la moyenne', () => { const e = etat('moi=ana&avec=reinhardt,genji&contre=winston&rang=or').etat, l = M.bannir(e); assert.ok(l.length > 0); for (const b of l) { assert.ok(!['ana', 'reinhardt', 'genji', 'winston'].includes(b.id)); assert.ok(b.valeur > 0 && b.gene > 0); assert.ok(b.presence > 0 && b.presence <= 100); } });
test('chaque rang donne un score fini pour chaque héros', () => { for (const [r] of globalThis.MOTEUR.RANGS) for (const h of A.heros) assert.ok(Number.isFinite(M.forme(h.id, r)), r + ' ' + h.id); });
test('étiquettes absentes : aucun manque affirmé', () => { const N = globalThis.MOTEUR.creer({ ...A, heros: A.heros.map(({ v2, ...h }) => h) }); const e = N.lireEtat('moi=ana&avec=genji,tracer,kiriko&contre=pharah').etat; assert.deepEqual(N.lecture(e).manques, []); assert.equal(N.lecture(e).inconnus.length, 5); assert.ok(N.raison(N.classer(e)[0], e).texte); });

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'album-')), node = a => execFileSync(process.execPath, [new URL('construire.mjs', ici).pathname, ...a], { encoding: 'utf8' });
test('textes v2 : trois fiches d’essai lues, les autres retombent sur la version 1', () => { const s = node(['--v2', new URL('essai-v2', ici).pathname, '--sortie', tmp]); assert.match(s, /3 héros sur 55, 1 cartes sur 31/); const B = lire(path.join(tmp, 'site.json')); const N = globalThis.MOTEUR.creer(B); assert.ok(N.H.ana.v2.essentiel.plan && !N.H.ana.perime); assert.ok(!N.H.winston.v2 && N.H.winston.resume); const l = N.lecture(N.lireEtat('moi=ana&avec=dva,echo&contre=echo,dva').etat); assert.ok(l.dangers.length > 0); });
test('textes v2 abîmés : la partie fausse est ignorée, une vieille empreinte est signalée', () => { const d = path.join(tmp, 'v2'); fs.mkdirSync(path.join(d, 'heros'), { recursive: true }); const a = lire(new URL('essai-v2/heros/ana.json', ici)); a.empreinte = '000000000000'; a.capacites.pop(); a.etiquettes.push('inventee'); delete a.jeu; fs.writeFileSync(path.join(d, 'heros/ana.json'), JSON.stringify(a)); fs.writeFileSync(path.join(d, 'heros/dva.json'), '{ cassé'); const s = node(['--v2', d, '--sortie', tmp]); assert.match(s, /illisible/); const B = lire(path.join(tmp, 'site.json')), h = B.heros.find(x => x.id === 'ana'); assert.equal(h.perime, true); assert.ok(!h.v2.capacites && !h.v2.jeu && h.v2.essentiel); assert.ok(!h.v2.etiquettes.includes('inventee')); assert.ok(!B.heros.find(x => x.id === 'dva').v2); });
fs.rmSync(tmp, { recursive: true, force: true });
console.log((ok + ko) + ' tests, ' + ko + ' échec' + (ko > 1 ? 's' : '') + '.');
if (ko) process.exitCode = 1;
