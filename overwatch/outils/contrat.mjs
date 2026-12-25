// Contrat entre les textes (data/editorial/v2) et l'interface. Une partie non conforme est ignorée et signalée ; le reste sert.
import { createHash } from 'node:crypto';
export const ETIQUETTES = ['ecran', 'anti-air', 'vol', 'tir-instantane', 'anti-soin', 'purge', 'immortalite', 'grande-mobilite', 'controle', 'repousse', 'anti-projectile', 'soin-zone', 'soin-cible', 'amplification', 'auto-soin', 'invisibilite', 'degats-zone', 'elimine-un-tir', 'vitesse-equipe', 'tourelle'];
export const empreinte = h => createHash('sha1').update(JSON.stringify([h.hitpoints, h.abilities.map(a => [a.name, a.description]), ['minor', 'major'].map(t => h.perks[t].map(p => [p.name, p.description]))])).digest('hex').slice(0, 12);
const t = x => typeof x === 'string' && x.trim().length > 0;
const plat = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]/g, '');

export function lireHeros(brut, officiel, heros) { // heros : identifiants connus
  const x = {}, manque = [], v = (ok, nom, f) => { if (ok) f(); else manque.push(nom); };
  const objet = (o, cles) => o && cles.every(c => t(o[c]));
  v(objet(brut.essentiel, ['plan', 'force', 'erreur']), 'essentiel', () => x.essentiel = brut.essentiel);
  v([1, 2, 3].includes(brut.difficulte?.note) && t(brut.difficulte.raison), 'difficulte', () => x.difficulte = brut.difficulte);
  v(objet(brut.jeu, ['placement', 'cibles', 'ultime']), 'jeu', () => x.jeu = brut.jeu);
  const connus = new Set([...officiel.abilities.map(a => plat(a.name)), 'melee']);
  const suites = (Array.isArray(brut.enchainements) ? brut.enchainements : []).filter(e => t(e?.nom) && t(e.but) && Array.isArray(e.etapes) && e.etapes.length && e.etapes.every(t));
  v(suites.length > 0 && suites.length === brut.enchainements.length, 'enchainements', () => {}); if (suites.length) x.enchainements = suites;
  const etrangeres = [...new Set(suites.flatMap(e => e.etapes).filter(n => !connus.has(plat(n))))]; if (etrangeres.length) manque.push('étapes inconnues : ' + etrangeres.join(', '));
  v(Array.isArray(brut.capacites) && brut.capacites.length === officiel.abilities.length && brut.capacites.every(c => t(c?.usage) && t(c.erreur)), 'capacites', () => x.capacites = brut.capacites);
  // Un conseil par atout, dans l'ordre officiel. Aucun des deux n'est présenté comme le meilleur.
  v(['minor', 'major'].every(k => Array.isArray(brut.atouts?.[k]) && brut.atouts[k].length === officiel.perks[k].length && brut.atouts[k].every(t)), 'atouts', () => x.atouts = brut.atouts);
  const contre = (Array.isArray(brut.contre) ? brut.contre : []).filter(t); v(contre.length === 3, 'contre', () => {}); if (contre.length) x.contre = contre;
  const duels = Object.entries(brut.duels || {}).filter(([d, s]) => t(s) && heros.includes(d) && d !== brut.id), faux = Object.keys(brut.duels || {}).filter(d => !duels.some(x => x[0] === d));
  v(duels.length > 0, 'duels', () => {}); if (faux.length) manque.push('duels ignorés : ' + faux.join(', '));
  x.duels = Object.fromEntries(duels);
  const et = (Array.isArray(brut.etiquettes) ? brut.etiquettes : []), fausses = et.filter(e => !ETIQUETTES.includes(e));
  v(et.length > 0 && !fausses.length, 'etiquettes' + (fausses.length ? ' : ' + fausses.join(', ') : ''), () => {}); if (Array.isArray(brut.etiquettes)) x.etiquettes = et.filter(e => ETIQUETTES.includes(e));
  if (!t(brut.empreinte)) manque.push('empreinte');
  return { texte: x, manque };
}
export function lireCarte(brut) {
  const x = {}, manque = [];
  if (t(brut.lecture)) x.lecture = brut.lecture; else manque.push('lecture');
  const c = (Array.isArray(brut.conseils) ? brut.conseils : []).filter(t); if (c.length) x.conseils = c; if (c.length < 2 || c.length > 4) manque.push('conseils');
  if (/^https?:\/\//.test(brut.source || '')) x.source = brut.source; else manque.push('source');
  return { texte: x, manque };
}
