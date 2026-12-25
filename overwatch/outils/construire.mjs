// Assemble data/site.json et data/site.js à partir de data/brut (sources) et data/editorial (textes du site).
// Lancer : node outils/construire.mjs
//   --depuis DOSSIER              copie d'abord les textes de la version 2 dans data/editorial/v2
//   --v2 DOSSIER                  lit les textes de la version 2 ailleurs (essais)
//   --sortie DOSSIER              écrit site.json et site.js ailleurs (essais)
//   --donnees DOSSIER             travaille sur une copie de data/ (essais)
//   --strict                      échoue si un texte de la version 2 manque ou ne suit pas le contrat
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { empreinte, lireHeros, lireCarte } from './contrat.mjs';
const option = n => { const i = process.argv.indexOf('--' + n); return i < 0 ? '' : process.argv[i + 1] || ''; }, dossier = d => pathToFileURL(path.resolve(d) + '/');
const racine = option('donnees') ? dossier(option('donnees')) : new URL('../data/', import.meta.url);
const V2 = option('v2') ? dossier(option('v2')) : new URL('editorial/v2/', racine), SORTIE = option('sortie') ? dossier(option('sortie')) : racine;
if (option('depuis')) for (const d of ['heros', 'cartes']) {
  const de = new URL(d + '/', dossier(option('depuis'))), vers = new URL('editorial/v2/' + d + '/', racine); let n = 0;
  if (!fs.existsSync(de)) { console.log('Dossier absent : ' + de.pathname); continue; }
  fs.mkdirSync(vers, { recursive: true });
  for (const f of fs.readdirSync(de).filter(f => f.endsWith('.json'))) {
    try { JSON.parse(fs.readFileSync(new URL(f, de))); } catch (e) { console.log('Non copié, JSON illisible : ' + d + '/' + f); continue; }
    fs.copyFileSync(new URL(f, de), new URL(f, vers)); n++;
  }
  console.log(n + ' textes copiés dans data/editorial/v2/' + d);
}
const remarques = [];
const texteV2 = (d, id, traiter) => {
  const u = new URL(d + '/' + id + '.json', V2); if (!fs.existsSync(u)) return null;
  try { const brut = JSON.parse(fs.readFileSync(u)), { texte, manque } = traiter(brut); if (brut.id !== id) manque.push('id'); if (manque.length) remarques.push(d + '/' + id + ' : ' + manque.join(' ; ')); return { texte, brut }; }
  catch (e) { remarques.push(d + '/' + id + ' : illisible (' + e.message + ')'); return null; }
};
const lire = f => JSON.parse(fs.readFileSync(new URL(f, racine)));
const of = lire('brut/overfast-heroes.json'); let cartes = lire('brut/overfast-maps.json').maps, bz = lire('brut/blizzard-rates.json');
// Un héros sans taux Blizzard (tout juste sorti) attend le relevé suivant.
const absents = of.list.filter(h => !bz.rates['all-maps'].some(x => x.id === h.key)).map(h => h.name); of.list = of.list.filter(h => !absents.includes(h.name));
const wiki = lire('brut/wiki-capacites.json').capacites;
const noms = lire('brut/noms-cartes.json'), ed = lire('editorial/heros.json');
const rangs = lire('brut/blizzard-rangs.json'), empreintesV1 = lire('editorial/empreintes-v1.json');
const parRang = Object.fromEntries(Object.entries(rangs.rangs).map(([r, l]) => [r, Object.fromEntries(l.map(x => [x.id, [x.winrate, x.pickrate, x.banrate]]))]));
const PREFIXE = 'https://blz-contentstack-assets.akamaized.net/v3/assets/blt2477dcaf4ebd440c/', PREFIXE_IMAGE = 'https://blz-contentstack-images.akamaized.net/v3/assets/blt2477dcaf4ebd440c/';
const court = v => v?.link?.mp4 ? [v.link.mp4.replace(PREFIXE, '~'), (v.thumbnail || '').replace(PREFIXE_IMAGE, '~')] : null;

const PAR = { 'allies': 'alliés', 'ally': 'allié', 'self': 'soi', 'instant': 'immédiat', 'instantly': 'immédiat', 'over time': 'sur la durée', 'max': 'max.', 'min': 'min.', 'explosion': 'explosion', 'per volley': 'par salve', 'per shot': 'par tir', 'per round': 'par balle', 'per burst': 'par rafale', 'per pellet': 'par plomb', 'max charge': 'charge max.', 'min charge': 'charge min.', 'direct hit': 'tir direct', 'direct': 'direct', 'splash': 'zone', 'splash, enemy': 'zone', 'explosion, enemy': 'explosion', 'burn, enemy': 'brûlure', 'area of effect': 'zone', 'burning': 'cible en feu', 'zone': 'zone', 'infused': 'imprégné', 'base': 'de base', 'initial target': 'première cible', 'subsequent targets': 'cibles suivantes', 'per drone': 'par drone', 'per ofuda': 'par talisman', 'per pulse, allies': 'par impulsion, alliés', 'per pulse, self': 'par impulsion, soi', 'per swing': 'par coup', 'swing': 'coup', 'overhead strike': 'coup vertical', 'melee': 'mêlée', 'capacity': 'réserve', 'instant, >50% max hp': 'immédiat', 'instant, <50% max hp': 'immédiat, sous 50 % des PV', 'center': 'centre', 'inner sphere': 'centre', 'outer sphere': 'bord', 'wall impact': 'contre un mur', 'pinned to wall': 'contre un mur', 'collision': 'collision', 'landing': 'atterrissage', 'stomp': 'frappe au sol', 'slash': 'frappe', 'impact': 'impact', 'critical': 'cible proche', 'stick': 'collée', 'lift': 'levée', 'slam': 'chute', 'first hit': 'premier coup', 'initial hit': 'premier coup', 'center shot': 'balle centrale', 'inner shockwave': 'centre de l’onde', 'outer shockwave': 'bord de l’onde', 'charge': 'charge', 'arm cannons': 'canons', '1st bounce': '1er rebond', '2nd bounce': '2e rebond', '3rd bounce': '3e rebond', 'destroyed': 'si détruit', 'recalled': 'si rappelé', 'default': 'normal', 'under attack': 'si attaqué', 'in combat': 'en combat', 'per enemy hit': 'par ennemi touché', 'lock on': 'avec verrouillage', 'no lock on': 'sans verrouillage', 'after fireball': 'après la boule de feu', 'no fireball': 'sans boule de feu', 'heavy round': 'tir lourd', 'light round direct hit': 'tir léger', 'sleep max, non-tanks': 'sommeil', 'sleep max, tanks': 'sommeil, tanks', 'stun': 'étourdissement', 'slow': 'ralentissement', 'hinder': 'entrave', 'hinder, non-tanks': 'entrave', 'hinder, tanks': 'entrave, tanks', 'knockdown': 'renversement', 'root': 'immobilisation', 'wound': 'blessure', 'ring': 'anneau', 'speed boost': 'vitesse', 'tree': 'arbre', 'flight': 'vol', 'generator': 'appareil', 'field': 'champ', 'rally': 'ralliement', 'burn': 'brûlure', 'swarm': 'essaim', 'dash': 'ruée', 'cast': 'lancer', 'hot': 'sur la durée', 'dot': 'sur la durée', 'impact stun': 'étourdissement', 'invisibility': 'invisibilité', 'pools': 'flaques', 'trap': 'piège', 'health packs': 'kits de soins', 'health packs & deployables': 'kits de soins', 'charging': 'charge', 'total': 'total', 'pummel': 'coup', 'barrier': 'écran', 'secondary': 'tir secondaire', 'enemies': 'ennemis', 'transformation': 'transformation', 'reveal, heroes': 'révélation', 'targeting': 'visée', 'initial': 'au départ' };
// Traduit une valeur du wiki. On garde les deux premiers segments compris ; un détail non traduit est retiré.
function valeur(brut, max = 2) {
  if (!brut) return null;
  let segs = brut.replace(/;;\s*([^;:]+)/g, ' ($1)').replace(/::/g, ' ; ').split(/\s;\s|\s;|;\s/).map(x => x.trim()).filter(Boolean);
  const out = [];
  segs.forEach((s, i) => {
    let ok = true; const etiq = [];
    s = s.replace(/\(([^()]*(?:\([^()]*\)[^()]*)*)\)?/g, (_, p) => { p = p.trim().toLowerCase(); if (PAR[p]) etiq.push(PAR[p]); else if (!/\d/.test(p)) ok = false; return ' '; });
    s = s.replace(/^[a-z]+=|\[.*$/gi, '').replace(/,? ?up to (\d+)/gi, ', jusqu’à $1').replace(/(\d+)% of (wound )?damage dealt/i, '$1 % des dégâts infligés').replace(/^[A-Z][a-z]+: /, '')
      .replace(/ health per second| per second|\/s\b/gi, ' par_sde').replace(/par_sde per target/i, 'par_sde et par cible').replace(/\bover\b/gi, 'en').replace(/per pulse/i, 'par impulsion').replace(/seconds?|\bsec\b/gi, 's').replace(/(\d)s\b/g, '$1 s').replace(/meters?/gi, 'm').replace(/(\d)m\b/g, '$1 m').replace(/points?/gi, 'points').replace(/par_sde/g, 'par seconde')
      .replace(/ total\b/i, ' au total').replace(/ taken/i, ' subis').replace(/ dealt/i, ' infligés').replace(/received/i, 'reçus').replace(/max HP/i, 'des PV max.').replace(/of current health/i, 'des PV actuels').replace(/(\d)%/g, '$1 %').replace(/[–-](?=\s?\d)/g, m => m).replace(/(\d) ?[–-] ?(\d)/g, '$1 à $2').replace(/(\d)\.(\d)/g, '$1,$2').replace(/\s+/g, ' ').replace(/ ,/g, ',').replace(/^[,:\s]+|[,:\s]+$/g, '');
    if (!/\d/.test(s)) return;
    if (/[a-z]{3,}/i.test(s.replace(/par|seconde|cible|dégâts|infligés|des|jusqu’à|impulsion|total|subis|reçus|points|max|actuels|et|en|au/g, ''))) return;
    if (!ok && (i > 0 || segs.length > 1)) return;
    out.push(s + (etiq.length ? ' (' + etiq.join(', ') + ')' : ''));
  });
  return out.length ? out.slice(0, max).join(' ; ') : null;
}
const STATS = [['damage', 'Dégâts'], ['heal', 'Soins'], ['cooldown', 'Recharge'], ['duration', 'Durée'], ['range', 'Portée'], ['radius', 'Rayon'], ['barrier_health', 'PV de l’écran'], ['overhealth', 'PV temporaires'], ['damage_amp', 'Bonus de dégâts'], ['damage_red', 'Dégâts subis'], ['ammo', 'Munitions'], ['ult_req', 'Charge ultime']];
const chiffres = a => !a ? [] : STATS.map(([c, n]) => [n, valeur(a[c])]).map(([n, v]) => [n, v && (n === 'Dégâts subis' ? v.replace(/ subis/g, '') : n === 'Bonus de dégâts' ? v.replace(/ infligés/g, '').replace(/ subis/g, ' sur la cible') : v)]).filter(x => x[1] && !(x[0] === 'Munitions' && !/^\d+$/.test(x[1]))).filter((x, i, l) => l.findIndex(y => y[0] === x[0]) === i).slice(0, 6);
const net = s => s.replace(/\s+/g, ' ').replace(/Appuyez sur en /, 'Appuyez sur le tir principal en ').replace(/Appuyez sur pour verrouiller, puis sur TIR SECONDAIRE/, 'Maintenez le tir secondaire pour verrouiller, puis relâchez').replace(/vous pouvez utiliser pour repousser/, 'vous pouvez l’utiliser pour repousser').trim();

// Effet d'une carte sur un héros : écart entre son taux sur la carte et son taux sur toutes les cartes, réduit quand il est peu joué.
const glob = Object.fromEntries(bz.rates['all-maps'].map(x => [x.id, x])), r1 = x => +x.toFixed(1), connus = of.list.map(h => h.key);
const bonus = Object.fromEntries(Object.entries(bz.rates).filter(([m]) => m !== 'all-maps').map(([m, l]) => [m, Object.fromEntries(l.filter(x => glob[x.id]).map(x => [x.id, (x.winrate - glob[x.id].winrate) * x.pickrate / (x.pickrate + 4)]))]));
const heros = of.list.map(h => {
  const H = of.heroes[h.key], k = h.key, e = ed[k] || { resume: H.description, usages: [] }, W = wiki[k] || [];
  const v2 = texteV2('heros', k, b => lireHeros(b, H, connus)), marque = empreinte(H);
  return {
    empreinte: marque, perime: v2 && v2.brut.empreinte ? v2.brut.empreinte !== marque : !!empreintesV1[k] && empreintesV1[k] !== marque, ...(v2 ? { v2: v2.texte } : {}),
    rangs: Object.fromEntries(Object.keys(parRang).filter(r => parRang[r][k]).map(r => [r, parRang[r][k]])),
    id: k, nom: H.name.trim(), en: noms.nomsAnglais[k], role: h.role, sous: h.subrole, img: h.portrait, couleur: noms.couleurs[k], pv: H.hitpoints, resume: e.resume,
    stats: { victoire: glob[k].winrate, choix: glob[k].pickrate, bannis: glob[k].banrate },
    capacites: H.abilities.map((a, i) => ({ video: court(a.video), nom: a.name.trim(), icone: a.icon, texte: net(a.description), conseil: H.abilities.length === (ed[k]?.usages.length ?? -1) ? e.usages[i] : '', chiffres: chiffres(W[i]).map(([n, v]) => [n, ['baptiste', 'emre'].includes(k) ? v.replace('par balle', 'par rafale') : v]), ultime: !!W[i] && (W[i].en === 'Lights Out' || !!W[i].ult_req && !/Call Mech/.test(W[i].en) && /ultimate/i.test(W[i].ability_type || 'ultimate')) })),
    atouts: ['minor', 'major'].map(t => ({ rang: t, choix: H.perks[t].map(p => ({ nom: p.name.trim(), texte: net(p.description), icone: p.icon })) })),
    cartes: (l => ({ haut: l.slice(0, 3), bas: l.slice(-3).reverse() }))(Object.keys(bonus).map(m => { const x = bz.rates[m].find(y => y.id === k); return { m, v: x.winrate, e: r1(bonus[m][k]) }; }).sort((a, b) => b.e - a.e)),
  };
});
const MODES = { control: 'Contrôle', escort: 'Escorte', hybrid: 'Hybride', push: 'Avancée', flashpoint: 'Point chaud' };
const listeCartes = cartes.filter(m => bonus[m.key]).map(m => ({ ...(x => x ? { v2: x.texte } : {})(texteV2('cartes', m.key, lireCarte)),
  bonus: Object.fromEntries(Object.entries(bonus[m.key]).map(([h, e]) => [h, +e.toFixed(2)])), taux: Object.fromEntries(bz.rates[m.key].map(x => [x.id, x.winrate])), id: m.key, nom: noms.noms[m.key] || m.name, mode: MODES[m.gamemodes[0]], img: m.screenshot, lieu: m.location }));
const site = { date: of.date, dates: { overfast: of.date, blizzard: rangs.date, wiki: lire('brut/wiki-capacites.json').date }, heros, cartes: listeCartes };
fs.mkdirSync(SORTIE, { recursive: true });
fs.writeFileSync(new URL('site.json', SORTIE), JSON.stringify(site));
fs.writeFileSync(new URL('site.js', SORTIE), 'window.ALBUM=' + JSON.stringify(site).replace(/</g, '\\u003c') + ';\n');
// Contrôles : rien ne doit manquer.
const err = [];
const nouveaux = heros.filter(h => !ed[h.id]).map(h => h.nom); if (nouveaux.length) console.log('Héros sans conseil écrit : ' + nouveaux.join(', '));
if (absents.length) console.log('Héros sans statistiques, laissés de côté : ' + absents.join(', '));
for (const h of heros) {
  if (!ed[h.id]) continue;
  if (!h.capacites.length || h.capacites.some(c => !c.texte || !c.conseil)) err.push(h.id + ' capacités');
  if (h.atouts.some(a => a.choix.length !== 2)) err.push(h.id + ' atouts');
}
for (const c of listeCartes) if (!c.nom || !c.mode || Object.keys(c.bonus).length < heros.length) err.push(c.id + ' carte');
console.log(heros.length + ' héros, ' + listeCartes.length + ' cartes. ' + (err.length ? 'ERREURS : ' + err.join(' ; ') : 'Aucun manque.'));
const faits = heros.filter(h => h.v2).length, lues = listeCartes.filter(c => c.v2).length;
console.log('Textes de la version 2 : ' + faits + ' héros sur ' + heros.length + ', ' + lues + ' cartes sur ' + listeCartes.length + '. Le reste garde les textes de la version 1.');
const vieux = heros.filter(h => h.perime).map(h => h.nom); if (vieux.length) console.log('Textes à relire, le héros a changé : ' + vieux.join(', '));
if (remarques.length) console.log('Hors contrat (la partie est ignorée ou incomplète) :\n  ' + remarques.join('\n  '));
if (err.length || process.argv.includes('--strict') && (remarques.length || faits < heros.length || lues < listeCartes.length)) process.exitCode = 1;
