// Le calcul de l'album, sans affichage. Utilisé par app.js dans le navigateur et par outils/tests.mjs dans Node.
(() => {
'use strict';
// Les constantes de la formule. La page « Méthode » les lit ici : elle ne peut pas dire autre chose que le calcul.
const K = {
  forme: .5,      // part gardée de l'écart de victoire : l'autre part peut venir des joueurs spécialistes
  lissage: 2,     // points de sélection : en dessous, le taux du rang se rapproche du taux de tous les rangs
  seuil: 2,       // gain minimal, en points, pour conseiller de changer de héros
  proche: 1,      // écart, en points, sous lequel deux scores se valent
};
const LIMITES = { tank: 1, damage: 2, support: 2 };
const RANGS = [['tous', 'Tous les rangs'], ['bronze', 'Bronze'], ['argent', 'Argent'], ['or', 'Or'], ['platine', 'Platine'], ['emeraude', 'Émeraude'], ['diamant', 'Diamant'], ['maitre', 'Maître'], ['grand-maitre', 'Grand maître et Champion']];
const ROLE_URL = { tank: 'tank', degats: 'damage', soutien: 'support' }, URL_ROLE = { tank: 'tank', damage: 'degats', support: 'soutien' };
const SURNOMS = {
  'soldier-76': ['s76', '76', 'soldat'], 'wrecking-ball': ['hammond', 'hamster', 'ball'], cassidy: ['mccree', 'cree'], roadhog: ['hog'], 'junker-queen': ['jq', 'queen', 'reine'],
  lifeweaver: ['lw', 'weaver'], widowmaker: ['wm', 'veuve'], symmetra: ['symm'], torbjorn: ['torb'], brigitte: ['brig'], baptiste: ['bap', 'bapt'], zenyatta: ['zen'],
  ramattra: ['ram'], doomfist: ['doom'], reinhardt: ['rein'], 'jetpack-cat': ['chat', 'cat', 'jet'], pharah: ['phara'], dva: ['diva'], dmon: ['demon'], winston: ['singe', 'monkey'],
};
const plat = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/œ/g, 'oe').replace(/[^a-z0-9]/g, '');
const mots = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/([a-z])\.(?=[a-z])/g, '$1').split(/[^a-z0-9]+/).filter(Boolean);
const r1 = x => Math.round(x * 10) / 10;
const liste = l => l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' et ' + l[l.length - 1];
// Une seule faute de frappe : lettre changée, oubliée, ajoutée ou inversée.
function presque(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0; while (i < a.length && a[i] === b[i]) i++;
  const x = a.slice(i), y = b.slice(i);
  return x.slice(1) === y.slice(1) || x.slice(1) === y || x === y.slice(1) || (x[0] === y[1] && x[1] === y[0] && x.slice(2) === y.slice(2));
}

function creer(A) {
  const H = Object.fromEntries(A.heros.map(h => [h.id, h])), C = Object.fromEntries(A.cartes.map(c => [c.id, c]));
  const ids = A.heros.map(h => h.id), nomRang = Object.fromEntries(RANGS);
  const taux = (id, rang = 'tous') => { const t = H[id].rangs[rang] || H[id].rangs.tous; return { victoire: t[0], choix: t[1], bannis: t[2] }; };
  const moyenne = {};
  for (const [r] of RANGS) { let s = 0, n = 0; for (const h of A.heros) { const t = h.rangs[r]; if (t) { s += t[0] * t[1]; n += t[1]; } } moyenne[r] = n ? s / n : 50; }

  /* ---------- État du match ---------- */
  const vide = () => ({ carte: '', rang: 'tous', role: '', moi: '', avec: [], contre: [] });
  const compte = l => l.reduce((o, id) => (o[H[id].role]++, o), { tank: 0, damage: 0, support: 0 });
  // Remet un état dans les règles : héros connus, sans double, une équipe d'un tank, deux dégâts, deux soutiens.
  function normaliser(e) {
    const n = vide(), alertes = [];
    if (e.carte) C[e.carte] ? n.carte = e.carte : alertes.push('Carte inconnue : ' + e.carte + '.');
    if (e.rang) nomRang[e.rang] ? n.rang = e.rang : alertes.push('Rang inconnu : ' + e.rang + '.');
    if (e.role) LIMITES[e.role] ? n.role = e.role : alertes.push('Rôle inconnu : ' + e.role + '.');
    if (e.moi) H[e.moi] ? n.moi = e.moi : alertes.push('Héros inconnu : ' + e.moi + '.');
    if (n.moi) n.role = H[n.moi].role;
    for (const [camp, base, max] of [['avec', n.moi ? [n.moi] : [], 4], ['contre', [], 5]]) {
      const c = compte(base); if (camp === 'avec' && !n.moi && n.role) c[n.role]++;
      for (const id of e[camp] || []) {
        if (!id) continue;
        if (!H[id]) alertes.push('Héros inconnu : ' + id + '.');
        else if (n[camp].includes(id) || base.includes(id)) alertes.push(H[id].nom + ' était deux fois dans la même équipe.');
        else if (n[camp].length >= max || c[H[id].role] >= LIMITES[H[id].role]) alertes.push('Plus de place pour ' + H[id].nom + '.');
        else { n[camp].push(id); c[H[id].role]++; }
      }
    }
    return { etat: n, alertes };
  }
  function lireEtat(q) {
    const p = new URLSearchParams(q || ''), l = k => (p.get(k) || '').slice(0, 400).split(',').map(x => x.trim().toLowerCase()).filter(Boolean).slice(0, 12), un = k => (p.get(k) || '').slice(0, 40).trim().toLowerCase();
    const role = un('role');
    return normaliser({ carte: un('carte'), rang: un('rang'), role: ROLE_URL[role] || role, moi: un('moi'), avec: l('avec'), contre: l('contre') });
  }
  function ecrireEtat(e) {
    const p = [];
    if (e.carte) p.push('carte=' + e.carte); if (e.rang && e.rang !== 'tous') p.push('rang=' + e.rang);
    if (e.moi) p.push('moi=' + e.moi); else if (e.role) p.push('role=' + URL_ROLE[e.role]);
    if (e.avec.length) p.push('avec=' + e.avec.join(',')); if (e.contre.length) p.push('contre=' + e.contre.join(','));
    return p.join('&');
  }
  const estVide = e => !e.carte && !e.moi && !e.role && !e.avec.length && !e.contre.length && e.rang === 'tous';
  // Ajoute un héros. Rôle plein : le tank est remplacé d'office, sinon on rend la liste de ceux qui peuvent partir.
  function ajouter(e, camp, id, remplace) {
    const n = { ...e, avec: [...e.avec], contre: [...e.contre] }, role = H[id].role;
    if (camp === 'moi') {
      if (e.moi === id) return { etat: e, statut: 'deja' };
      n.avec = n.avec.filter(x => x !== id); n.moi = id; n.role = role;
      const memes = n.avec.filter(x => H[x].role === role);
      if (memes.length >= LIMITES[role]) { if (!remplace && memes.length > 1) return { etat: e, statut: 'plein', remplacables: memes }; n.avec = n.avec.filter(x => x !== (remplace || memes[0])); }
      return { etat: n, statut: 'ok' };
    }
    if (n[camp].includes(id) || (camp === 'avec' && e.moi === id)) return { etat: e, statut: 'deja' };
    const memes = n[camp].filter(x => H[x].role === role), mien = camp === 'avec' && e.role === role ? 1 : 0;
    if (memes.length + mien >= LIMITES[role]) {
      const part = remplace || (memes.length === 1 && LIMITES[role] === 1 ? memes[0] : '');
      if (!memes.length) return { etat: e, statut: 'mien' };
      if (!part) return { etat: e, statut: 'plein', remplacables: memes };
      n[camp] = n[camp].map(x => x === part ? id : x);
      return { etat: n, statut: 'ok', parti: part };
    }
    n[camp].push(id);
    return { etat: n, statut: 'ok' };
  }

  /* ---------- Saisie rapide ---------- */
  const index = A.heros.map(h => { const noms = [...new Set([h.nom, h.en, h.id])]; return { id: h.id, choix: h.stats.choix, plats: [...noms.map(plat), ...(SURNOMS[h.id] || [])], mots: noms.map(mots) }; });
  function chercher(q) { // du plus sûr au moins sûr ; les plus joués d'abord à égalité
    const p = plat(q), m = mots(q); if (!p) return [];
    const note = x => x.plats.includes(p) ? 0
      : x.plats.some(n => n.startsWith(p)) ? 1
      : x.mots.some(w => m.length > 1 && m.length <= w.length && m.every((t, i) => w[i].startsWith(t))) ? 1
      : x.mots.some(w => w.some(y => y.startsWith(p))) ? 2
      : p.length >= 3 && x.plats.some(n => n.includes(p)) ? 3
      : p.length >= 4 && x.plats.some(n => presque(p, n.slice(0, p.length)) || presque(p, n.slice(0, p.length + 1)) || presque(p, n)) ? 4 : 9;
    return index.map(x => ({ id: x.id, n: note(x), c: x.choix })).filter(x => x.n < 9).sort((a, b) => a.n - b.n || b.c - a.c);
  }
  function analyser(texte) { // « winston gen tra » donne trois trouvailles, « junker queen » une seule
    const t = String(texte).split(/[\s,;+/]+/).filter(x => plat(x)), out = [];
    for (let i = 0; i < t.length;) {
      let pris = 1, l = null;
      for (const n of [3, 2]) if (i + n <= t.length) { const x = chercher(t.slice(i, i + n).join(' ')).filter(y => y.n < 2); if (x.length) { l = x; pris = n; break; } }
      l = l || chercher(t[i]);
      const haut = l.filter(x => x.n === l[0].n);
      out.push({ mot: t.slice(i, i + pris).join(' '), id: l[0]?.id || '', autres: haut.slice(1, 5).map(x => x.id) });
      i += pris;
    }
    return out;
  }

  /* ---------- Score ---------- */
  function forme(id, rang = 'tous') {
    const t = taux(id, rang), g = taux(id), p = rang === 'tous' ? 1 : t.choix / (t.choix + K.lissage);
    return K.forme * (p * (t.victoire - moyenne[rang]) + (1 - p) * (g.victoire - moyenne.tous));
  }
  // Le score ne compte ni les duels ni les alliés : aucune source ouverte ne les mesure.
  function score(id, e) {
    const parts = {
      forme: r1(forme(id, e.rang)),
      carte: r1(e.carte ? C[e.carte].bonus[id] || 0 : 0),
    };
    return { id, parts, total: r1(parts.forme + parts.carte) };
  }
  function classer(e, { seulement } = {}) {
    const role = e.role || (e.moi && H[e.moi].role), pleins = compte(e.avec);
    const l = ids.filter(id => (role ? H[id].role === role : pleins[H[id].role] < LIMITES[H[id].role]) && !e.avec.includes(id) && (!seulement || seulement.includes(id)))
      .map(id => score(id, e)).sort((a, b) => b.total - a.total || forme(b.id, e.rang) - forme(a.id, e.rang) || (a.id < b.id ? -1 : 1));
    // À score presque égal, on met d'abord un héros qui répond le mieux aux ennemis placés (étiquettes, pas de chiffre).
    const n = l.map(s => l[0].total - s.total < K.proche ? utile(s.id, e).length : -1), i = n.indexOf(Math.max(...n));
    if (i > 0) { const [s] = l.splice(i, 1); s.devant = l[0].id; l.unshift(s); }
    return l;
  }
  function verdict(e, opt) {
    if (!e.moi) return null;
    const moi = score(e.moi, e), mieux = classer(e, opt).find(x => x.id !== e.moi);
    const gain = mieux ? r1(mieux.total - moi.total) : 0;
    return { moi, mieux, gain, garder: gain < K.seuil };
  }

  /* ---------- Raisons : une phrase tirée des textes ---------- */
  function raison(s, e) {
    const h = H[s.id], b = e.carte ? C[e.carte].bonus[s.id] || 0 : 0;
    if (s.parts.carte >= Math.max(.5, s.parts.forme * .6)) return { type: 'carte', texte: C[e.carte].nom + ' lui réussit : ' + r1(b).toLocaleString('fr-FR') + (b >= 2 ? ' points' : ' point') + ' de victoire en plus que sur ses autres cartes.' };
    const p = h.resume.match(/.*?[.!?](?=\s|$)/g) || [h.resume];
    return { type: 'forme', texte: h.v2?.essentiel?.force || (p[0].length < 45 && p[1] ? p[0] + p[1] : p[0]).trim() };
  }

  /* ---------- Lecture des équipes ---------- */
  const tags = id => H[id].v2?.etiquettes || null;
  const qui = (l, ...t) => l.filter(id => tags(id)?.some(x => t.includes(x)));
  const noms = l => liste(l.map(id => H[id].nom));
  const pl = (l, un, des) => l.length > 1 ? des : un;
  function lecture(e) {
    const moi = [...(e.moi ? [e.moi] : []), ...e.avec], eux = e.contre, dangers = [], manques = [];
    const sur = moi.length >= 3 && moi.every(tags);       // sans étiquettes complètes, on n'affirme aucun manque
    const air = qui(moi, 'anti-air'), droit = qui(moi, 'tir-instantane'), vol = qui(eux, 'vol'), vifs = qui(eux, 'grande-mobilite');
    const d = (l, min, fait, faire) => { if (l.length >= min) dangers.push({ qui: l, fait, faire }); };
    d(vol, 1, noms(vol) + pl(vol, ' vole.', ' volent.'), air.length ? noms(air) + pl(air, ' peut', ' peuvent') + ' toucher en l’air.' : droit.length ? 'Pas de spécialiste contre le vol : ' + noms(droit) + pl(droit, ' a', ' ont') + ' au moins un tir instantané.' : 'Prévois un héros qui touche en l’air.');
    d(vifs, 2, noms(vifs) + ' arrivent vite sur l’arrière.', 'Reste à portée de tes soutiens.');
    let l = qui(eux, 'invisibilite'); d(l, 1, noms(l) + pl(l, ' peut', ' peuvent') + ' devenir invisible' + pl(l, '', 's') + '.', 'Regarde souvent derrière toi.');
    l = qui(eux, 'elimine-un-tir'); d(l, 1, noms(l) + pl(l, ' peut', ' peuvent') + ' tuer en un seul coup.', 'Avance d’un abri à l’autre.');
    l = qui(eux, 'anti-soin'); d(l, 1, noms(l) + pl(l, ' peut', ' peuvent') + ' bloquer vos soins.', 'Ne restez pas collés quand vous êtes blessés.');
    l = qui(eux, 'ecran'); d(l, 2, noms(l) + ' ont chacun un écran.', 'Passe par les côtés au lieu de tirer dedans.');
    l = qui(eux, 'controle'); d(l, 2, noms(l) + ' peuvent t’immobiliser ou te gêner.', 'Garde ton déplacement pour sortir.');
    l = qui(eux, 'tourelle'); d(l, 1, noms(l) + pl(l, ' a une tourelle.', ' ont des tourelles.'), 'Détruis-la avant d’avancer.');
    l = qui(eux, 'immortalite'); d(l, 1, noms(l) + pl(l, ' peut', ' peuvent') + ' empêcher une mort.', 'Attends que cette défense soit passée pour ton ultime.');
    if (sur) {
      const m = (t, fait, faire) => { if (!qui(moi, ...t).length) manques.push({ tags: t, fait, faire }); };
      m(['ecran'], 'Aucun écran.', 'Avance d’un mur à l’autre.');
      if (vol.length) m(['anti-air', 'tir-instantane'], 'Personne pour toucher en l’air.', 'Reste sous un toit quand c’est possible.');
      if (vifs.length > 1) m(['controle', 'repousse'], 'Rien pour arrêter une plongée.', 'Restez groupés.');
      if (qui(eux, 'anti-soin').length) m(['purge', 'immortalite'], 'Personne pour retirer un blocage de soins.', 'Reculez dès qu’il touche.');
    }
    return { dangers: dangers.slice(0, 4), manques, inconnus: [...new Set([...moi, ...eux])].filter(id => !tags(id)) };
  }
  // Ce qu'un héros apporte face aux ennemis placés, quand aucun allié ne le fait déjà. Vient des étiquettes, donc des capacités.
  function utile(id, e) {
    const eux = e.contre, nous = e.avec.filter(x => x !== id), out = [], a = (...t) => qui([id], ...t).length && !qui(nous, ...t).length;
    const vol = qui(eux, 'vol'), vifs = qui(eux, 'grande-mobilite');
    if (vol.length && a('anti-air', 'tir-instantane')) out.push('peut toucher ' + noms(vol) + ' en l’air');
    if (vifs.length > 1 && a('controle', 'repousse')) out.push('peut freiner ' + noms(vifs));
    if (qui(eux, 'anti-soin').length && a('purge')) out.push('peut retirer un blocage de soins');
    if (nous.length >= 3 && nous.every(tags) && a('ecran')) out.push('apporte l’écran qui manque');
    return out;
  }

  /* ---------- Qui bannir ---------- */
  function bannir(e, { favoris = [], n = 3 } = {}) {
    const equipe = [...(e.moi ? [e.moi] : []), ...e.avec], miens = equipe.length ? equipe : favoris.filter(f => !e.role || H[f].role === e.role), pris = new Set([...equipe, ...e.contre]);
    // Le héros conseillé en premier n'est jamais proposé au bannissement : les deux conseils se contrediraient.
    if (!e.moi && e.role) { const [s] = classer(e); if (s) pris.add(s.id); }
    return ids.filter(id => !pris.has(id) && !miens.includes(id)).map(id => {
      const t = taux(id, e.rang), presence = Math.min(100, t.choix / Math.max(.2, 1 - t.bannis / 100));
      const gene = forme(id, e.rang) + (e.carte ? C[e.carte].bonus[id] || 0 : 0);
      return { id, presence, victoire: t.victoire, gene: r1(gene), valeur: presence / 100 * gene };
    }).filter(x => x.valeur > 0).sort((a, b) => b.valeur - a.valeur).slice(0, n);
  }

  const ORD = { tank: 0, damage: 1, support: 2 }, ordre = l => [...l].sort((a, b) => ORD[H[a].role] - ORD[H[b].role]);
  return { A, H, C, K, taux, moyenne, vide, normaliser, lireEtat, ecrireEtat, estVide, ajouter, chercher, analyser, forme, score, classer, verdict, raison, lecture, utile, bannir, compte, ordre };
}
globalThis.MOTEUR = { creer, K, LIMITES, RANGS, plat, liste };
})();
