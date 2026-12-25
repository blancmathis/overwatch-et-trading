(() => {
'use strict';
const A = window.ALBUM, M = MOTEUR.creer(A), { K, LIMITES, RANGS, plat, liste } = MOTEUR, { H, C } = M;
const $ = (s, z = document) => z.querySelector(s), $$ = (s, z = document) => [...z.querySelectorAll(s)], main = $('#contenu');
const ROLES = { tank: ['Tanks', 'Tank'], damage: ['Dégâts', 'Dégâts'], support: ['Soutiens', 'Soutien'] };
const SOUS = { flanker: 'attaque par les flancs', sharpshooter: 'spécialiste en précision', specialist: 'spécialiste', recon: 'reconnaissance', medic: 'secouriste', tactician: 'tactique', survivor: 'survie', stalwart: 'indéfectible', initiator: 'engagement', bruiser: 'colosse' };
const MODES = {
  'Contrôle': 'Un seul point au centre, en deux manches gagnantes.', 'Escorte': 'Une équipe pousse un convoi, l’autre le bloque.', 'Hybride': 'Un point à prendre, puis un convoi à pousser.',
  'Avancée': 'Les deux équipes se disputent un robot qui pousse une barricade.', 'Point chaud': 'Cinq points s’activent l’un après l’autre sur une grande carte.',
};
const PARTS = [['forme', 'Forme'], ['carte', 'Carte']];
const nomRang = Object.fromEntries(RANGS), COURTS = { bronze: 'Br.', argent: 'Ar.', or: 'Or', platine: 'Pl.', emeraude: 'Ém.', diamant: 'Di.', maitre: 'Ma.', 'grand-maitre': 'GM' };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const insecable = s => s.replace(/ ([?!:;»%])/g, '\u00a0$1').replace(/« /g, '«\u00a0').replace(/(\d) (m|s|PV|points?)(?![\wé])/g, '$1\u00a0$2');
const poser = (z, html) => { z.innerHTML = insecable(html); };
const nb = (x, signe) => (signe && x > 0 ? '+' : '') + (Math.abs(x) < .05 ? 0 : x).toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).replace('-', '−');
const pts = x => nb(x, true) + (Math.abs(x) >= 2 ? ' points' : ' point');
const sens = x => x >= .05 ? 'g' : x <= -.05 ? 'p' : 'z';
const score = x => '<span class="score ' + sens(x) + '">' + nb(x, true) + '</span>';
const lien = (id, s) => '#/heros/' + id + (s ? '/' + s : '');
const parNom = (a, b) => a.nom.localeCompare(b.nom, 'fr');
const HEROS = [...A.heros].sort(parNom);
const quand = d => new Date(d + 'T12:00:00').toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
const lireMemoire = (c, d) => { try { return JSON.parse(localStorage.getItem('album-' + c)) ?? d; } catch { return d; } };
const garder = (c, v) => { try { localStorage.setItem('album-' + c, JSON.stringify(v)); } catch { /* navigation privée : on continue sans mémoire */ } };
const surCouleur = hex => { const v = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(c => c <= .03928 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4); const L = .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; return (L + .05) / (.0176 + .05) > 1.05 / (L + .05) ? '#231f4e' : '#ffffff'; };
$('#pied-date').textContent = 'Données relevées le ' + quand(A.dates.blizzard) + '. Les avis et conseils sont ceux du site.';
let minuteur, dit = 0; const annoncer = t => { const z = $('#annonce'); dit = Date.now(); z.textContent = t; z.classList.add('vu'); clearTimeout(minuteur); minuteur = setTimeout(() => z.classList.remove('vu'), 3200); };
// Image absente (hors ligne) : la vignette montre l'initiale du héros.
document.addEventListener('error', e => { const i = e.target; if (i.tagName !== 'IMG' || !i.parentElement) return; if (i.parentElement.classList.contains('image')) i.parentElement.dataset.lettre = i.dataset.l || '?'; i.remove(); }, true);

/* ---------- Mes héros ---------- */
let favoris = lireMemoire('favoris', []); favoris = Array.isArray(favoris) ? favoris.filter(id => H[id]) : [];
const etoile = h => { const oui = favoris.includes(h.id); return '<button type="button" class="etoile" data-etoile="' + h.id + '" aria-pressed="' + oui + '" aria-label="' + esc(h.nom) + ' dans mes héros" title="Mes héros"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.800l2.800 6 6.500.800-4.800 4.500 1.300 6.500-5.800-3.300-5.800 3.300 1.300-6.500L2.700 9.600l6.500-.800z"/></svg></button>'; };

/* ---------- Pièces communes ---------- */
const image = h => '<span class="image"><img src="' + h.img + '" alt="" loading="lazy" width="256" height="256" data-l="' + esc(h.nom[0]) + '"></span>';
const vignette = (h, { mini, extra = '', href = lien(h.id) } = {}) => '<a class="vignette' + (mini ? ' mini' : '') + '" style="--c:' + h.couleur + '" href="' + href + '"' + (mini ? ' tabindex="-1" aria-hidden="true"' : '') + '>' + image(h) + '<span class="nom">' + esc(h.nom) + extra + '</span></a>';
const lienHeros = id => '<a href="' + lien(id) + '">' + esc(H[id].nom) + '</a>';
const optionsRang = r => RANGS.map(([k, n]) => '<option value="' + k + '"' + (k === r ? ' selected' : '') + '>' + n + '</option>').join('');
const optionsCarte = (id, tout) => '<option value="">' + tout + '</option>' + Object.keys(MODES).map(m => '<optgroup label="' + m + '">' + A.cartes.filter(c => c.mode === m).sort(parNom).map(c => '<option value="' + c.id + '"' + (c.id === id ? ' selected' : '') + '>' + esc(c.nom) + '</option>').join('') + '</optgroup>').join('');
const optionsHeros = (id, tout) => (tout ? '<option value="">' + tout + '</option>' : '') + Object.keys(ROLES).map(r => '<optgroup label="' + ROLES[r][0] + '">' + HEROS.filter(h => h.role === r).map(h => '<option value="' + h.id + '"' + (h.id === id ? ' selected' : '') + '>' + esc(h.nom) + '</option>').join('') + '</optgroup>').join('');
const segments = (nom, l, v, etiquette) => '<div class="segments" role="group" aria-label="' + etiquette + '">' + l.map(([k, n]) => '<button type="button" data-' + nom + '="' + k + '" aria-pressed="' + (k === v) + '">' + n + '</button>').join('') + '</div>';

/* ---------- Le match ---------- */
const EXEMPLE = 'carte=kings-row&rang=or&role=soutien&avec=reinhardt,cassidy&contre=winston,genji,tracer,ana,kiriko';
let match = null, exemple = false, alertes = [], attente = [], mesHeros = lireMemoire('filtre', false), ouvert = '', posé = '';
const reglages = () => { const r = lireMemoire('reglages', {}); return M.normaliser({ rang: r?.rang, role: r?.role }).etat; };
const adresse = () => { const q = M.ecrireEtat(match); return '#/' + (q ? '?' + q : '?vide'); };
function sauver() { try { history.replaceState(null, '', adresse()); } catch { /* certains navigateurs refusent en file:// */ } garder('reglages', { rang: match.rang, role: match.role }); }
function changer(e, neuf = '') { match = e; exemple = false; alertes = []; posé = neuf; ouvert = ''; sauver(); dessinerMatch(); }
// Premier geste de l'utilisateur : l'exemple s'efface, il ne se mélange pas au vrai match.
const base = () => exemple ? reglages() : match;

function pageMatch(q) {
  if (q) { const l = M.lireEtat(q); match = l.etat; alertes = l.alertes; exemple = false; if (alertes.length) sauver(); }
  else if (!match || exemple) { match = M.lireEtat(EXEMPLE).etat; exemple = true; alertes = []; }
  else { alertes = []; sauver(); }
  attente = []; ouvert = ''; posé = '';
  poser(main, '<section class="match" aria-labelledby="t"><div class="match-tete"><h1 id="t">Qui jouer ce match ?</h1><div class="reglages">' +
    '<label class="champ">Carte <select id="m-carte"></select></label><label class="champ">Rang <select id="m-rang"></select></label><div class="champ"><span id="l-role">Mon rôle</span><div class="segments" role="group" aria-labelledby="l-role" id="m-role"></div></div></div></div>' +
    '<div class="camps">' + [['contre', 'En face', 'winston gen tra'], ['avec', 'Mon équipe', 'moi ana, rein cass']].map(([k, n, p]) => '<section class="camp" data-camp="' + k + '" aria-labelledby="c-' + k + '"><div class="camp-tete"><h2 id="c-' + k + '">' + n + '</h2><div class="saisie"><input type="text" data-saisie="' + k + '" aria-label="' + n + ', écrire les noms" aria-describedby="a-' + k + '" placeholder="' + p + '" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="done"><button type="button" data-placer="' + k + '">Placer</button><div class="apercu" id="a-' + k + '" hidden></div></div></div><div class="rang5"></div></section>').join('') + '</div>' +
    '<div class="match-bas"></div></section><div class="reponse" id="reponse"><section class="conseils" aria-label="Conseil"></section><aside class="lecture" aria-label="Lecture des équipes"></aside></div><a class="barre" href="#reponse" hidden></a>');
  dessinerMatch(); suivreReponse();
}
const caseVide = (camp, role, nom) => '<button type="button" class="vide" data-ouvrir="' + camp + '" data-role="' + (role || '') + '" aria-label="' + (camp === 'moi' ? 'Choisir mon héros' : 'Ajouter ' + (camp === 'contre' ? 'en face' : 'dans mon équipe') + (role ? ', ' + ROLES[role][1] : '')) + '"><span aria-hidden="true">+</span>' + nom + '</button>';
const casePleine = (camp, id) => '<button type="button" class="vignette posee' + (posé.split(',').includes(id) ? ' colle' : '') + '" style="--c:' + H[id].couleur + '" data-retirer="' + id + '" data-de="' + camp + '" aria-label="Retirer ' + esc(H[id].nom) + '">' + image(H[id]) + '<span class="nom">' + esc(H[id].nom) + '</span>' + (camp === 'moi' ? '<span class="moi">Moi</span>' : '') + '</button>';
function cases(camp) {
  const l = M.ordre(match[camp]), out = [];
  if (camp === 'avec') out.push(match.moi ? casePleine('moi', match.moi) : caseVide('moi', match.role, 'Moi'));
  if (camp === 'avec' && !match.role) { l.forEach(id => out.push(casePleine(camp, id))); while (out.length < 5) out.push(caseVide(camp, '', 'Allié')); return out.join(''); }
  for (const r of Object.keys(LIMITES)) { const n = LIMITES[r] - (camp === 'avec' && match.role === r ? 1 : 0), ici = l.filter(id => H[id].role === r); for (let i = 0; i < n; i++) out.push(ici[i] ? casePleine(camp, ici[i]) : caseVide(camp, r, ROLES[r][1])); }
  return out.join('');
}
function dessinerMatch() {
  const z = $('.match', main); if (!z) return;
  $('#m-carte').innerHTML = optionsCarte(match.carte, 'Pas encore connue'); $('#m-rang').innerHTML = optionsRang(match.rang);
  $('#m-role').innerHTML = Object.keys(ROLES).map(r => '<button type="button" data-mrole="' + r + '" aria-pressed="' + (match.role === r) + '">' + ROLES[r][1] + '</button>').join('');
  $$('.camp', z).forEach(c => { poser($('.rang5', c), cases(c.dataset.camp)); });
  const q = attente[0];
  poser($('.match-bas', z), (q ? '<p class="question" role="alert"><b>' + esc(H[q.id].nom) + ' remplace qui ?</b> ' + q.choix.map(x => '<button type="button" class="bouton" data-remplace="' + x + '">' + esc(H[x].nom) + '</button>').join('') + '<button type="button" class="lien" data-remplace="">Personne</button></p>' : '') +
    (alertes.length ? '<p class="alerte" role="alert">Le lien était abîmé. ' + esc(alertes.slice(0, 3).join(' ')) + ' Le reste a été gardé.</p>' : '') +
    (exemple ? '<p class="exemple"><b>Ceci est un exemple.</b> Place un héros ou choisis ta carte pour commencer ton match.</p>' : '') +
    '<div class="gestes"><button type="button" class="bouton" data-copier>Copier le lien</button><button type="button" class="lien" data-vider>Vider le match</button><label class="coche"><input type="checkbox" id="m-mes"' + (mesHeros ? ' checked' : '') + '> Seulement mes héros' + (favoris.length ? ' (' + favoris.length + ')' : '') + '</label></div>');
  dessinerReponse();
}
const barre = v => { const l = Math.min(50, Math.abs(v) / 4 * 50); return '<span class="barre-part" aria-hidden="true"><i class="' + sens(v) + '" style="width:' + l + '%"></i></span>'; };
const parts = s => '<dl class="parts">' + PARTS.map(([k, n]) => '<div><dt>' + n + '</dt><dd>' + barre(s.parts[k]) + '<span>' + nb(s.parts[k], true) + '</span></dd></div>').join('') + '</dl>';
const phrase = r => esc(r.texte);
function planMatch(id) {
  const h = H[id], e = h.v2?.essentiel, l = M.ordre(match.contre);
  return '<div class="plan">' + (e ? '<p><b>Ton plan :</b> ' + esc(e.plan) + '</p><p><b>L’erreur à éviter :</b> ' + esc(e.erreur) + '</p>' : '<p>' + esc(h.resume) + '</p>') +
    (l.length ? '<ul class="face-a-face">' + l.map(x => { const t = conseilDuel(id, x); return '<li>' + vignette(H[x], { mini: true }) + '<div><a href="#/duel/' + id + '/' + x + '">' + esc(H[x].nom) + '</a>' + (t ? '<p>' + (t.intro ? '<b>' + t.intro + '</b> ' : '') + esc(t.texte) + '</p>' : '') + '</div></li>'; }).join('') + '</ul>' : '') +
    '<p><a href="' + lien(id) + '">Ouvrir la fiche de ' + esc(h.nom) + '</a></p></div>';
}
// Ce qu'on peut dire à a pour jouer contre b, sans rien inventer.
function conseilDuel(a, b) {
  const t = H[a].v2?.duels?.[b]; if (t) return { texte: t };
  const c = H[b].v2?.contre?.[0]; if (c) return { intro: 'En général :', texte: c };
  return null;
}
function dessinerReponse() {
  const z = $('.conseils', main), lec = M.lecture(match), dansRole = favoris.filter(id => !match.role || H[id].role === match.role);
  const filtre = mesHeros && dansRole.length ? { seulement: favoris } : {}, tous = M.classer(match, filtre), l = tous.slice(0, 5), v = M.verdict(match, filtre);
  let tete, resume, suite = '';
  if (v) {
    const m = H[match.moi].nom, b = v.mieux && H[v.mieux.id].nom;
    if (!v.mieux || v.gain <= 0) { tete = '<h2>Garde ' + esc(m) + '.</h2><p>' + (v.mieux ? 'C’est le meilleur score ici. Le suivant est ' + esc(b) + ' (' + pts(v.gain) + ').' : 'Aucun autre de tes héros ne joue ce rôle.') + '</p>'; }
    else if (v.garder) tete = '<h2>Garde ' + esc(m) + '.</h2><p>' + esc(b) + ' ferait ' + pts(v.gain) + '. C’est trop peu : en changeant, tu perds ta charge d’ultime.</p>';
    else tete = '<h2>Passe sur ' + esc(b) + '.</h2><p>Gain estimé : <b>' + pts(v.gain) + '</b> par rapport à ' + esc(m) + '. ' + phrase(M.raison(v.mieux, match)) + '</p><p><button type="button" class="bouton" data-prendre="' + v.mieux.id + '">Prendre ' + esc(b) + '</button></p>';
    resume = v.garder ? 'Garde ' + m : 'Passe sur ' + b + ' (' + nb(v.gain, true) + ')';
    tete = '<div class="verdict ' + (v.garder ? 'reste' : 'change') + '">' + vignette(H[v.garder ? match.moi : v.mieux.id]) + '<div>' + tete + '</div></div>';
    const plan = '<section class="ton-match"><h3>' + (v.garder ? 'Ton match avec ' : 'Si tu gardes ') + esc(m) + ' <span class="total">' + score(v.moi.total) + '</span></h3>' + parts(v.moi) + planMatch(match.moi) + '</section>'; if (v.garder) tete += plan; else suite = plan;
  } else {
    const rien = M.estVide({ ...match, rang: 'tous', role: '' });
    tete = '<h2>' + (l.length ? (rien ? 'Les plus en forme' : 'Prends ' + esc(H[l[0].id].nom) + '.') : 'Aucun héros possible') + '</h2><p>' + (rien ? 'Choisis ta carte et ton rang : le score devient plus précis. Place les ennemis : l’album te dit comment jouer contre eux.' : !match.role ? 'Choisis ton rôle pour ne voir que tes héros possibles.' : 'Les cinq meilleurs scores en ' + ROLES[match.role][1].toLowerCase() + ', en points de victoire estimés.') + (l[1] && l[0].total - l[1].total < 1 && !rien ? ' Moins d’un point sépare les premiers : prends celui que tu maîtrises.' : '') + (l[0]?.devant ? ' ' + esc(H[l[0].devant].nom) + ' a un score un peu plus haut, mais ' + esc(H[l[0].id].nom) + ' ' + esc(liste(M.utile(l[0].id, match))) + '.' : '') + '</p>';
    resume = l.length ? '1. ' + H[l[0].id].nom + ' (' + nb(l[0].total, true) + ')' : '';
  }
  const note = mesHeros && !dansRole.length ? '<p class="alerte">' + (favoris.length ? 'Aucun de tes héros ne joue ce rôle. Voici tous les héros.' : 'Tu n’as pas encore de héros. Touche l’étoile sur une fiche ou dans la liste des héros.') + '</p>' : '';
  poser(z, tete + note + (v ? '<h3 class="autres">Les cinq meilleurs scores</h3>' : '') + '<ol class="choix">' + l.map((s, i) => {
    const h = H[s.id], r = M.raison(s, match), c = M.utile(s.id, match), moi = s.id === match.moi, o = ouvert === s.id;
    return '<li class="' + (i ? '' : 'premier') + (moi ? ' actuel' : '') + '">' + vignette(h, { mini: true }) + '<div class="qui"><a href="' + lien(h.id) + '">' + esc(h.nom) + '</a>' + (moi ? ' <span class="moi">Moi</span>' : '') + '<span class="total">' + score(s.total) + '</span></div>' + parts(s) +
      '<p class="raison">' + phrase(r) + (c.length ? ' <span class="comble">Utile ici : ' + esc(liste(c)) + '.</span>' : '') + '</p>' +
      '<div class="gestes">' + (moi ? '' : '<button type="button" data-prendre="' + h.id + '">Prendre</button>') + '<button type="button" data-detail="' + h.id + '" aria-expanded="' + o + '">' + (o ? 'Fermer' : 'Comment jouer') + '</button></div>' + (o ? planMatch(h.id) : '') + '</li>';
  }).join('') + '</ol><p class="note">Score : points de victoire estimés, pas une chance de gagner. Il ne compte ni les ennemis ni les alliés placés. <a href="#/methode">Voir la formule</a></p>' + suite);
  const b = $('.barre', main); b.textContent = resume; b.classList.toggle('vide-barre', !resume);
  dessinerLecture(lec);
}
function dessinerLecture(l) {
  const ban = M.bannir(match, { favoris }), equipe = [match.moi, ...match.avec].filter(Boolean);
  const constats = x => '<ul class="constats">' + x.map(d => '<li><b>' + esc(d.fait) + '</b> ' + esc(d.faire) + '</li>').join('') + '</ul>';
  const contexte = 'Les héros souvent joués qui gagnent le plus' + (match.rang === 'tous' ? '' : ' à ton rang') + (match.carte ? ' et sur ta carte' : '') + '.';
  poser($('.lecture', main), '<section class="ban"><h2>À bannir</h2><p class="note">' + contexte + '</p><ul>' + ban.map(b => '<li>' + vignette(H[b.id], { mini: true }) + '<div>' + lienHeros(b.id) + '<p>' + 'Joué par ' + Math.round(b.presence) + ' % des équipes quand il n’est pas banni. ' + nb(b.victoire) + ' % de victoires.</p></div></li>').join('') + '</ul>' + (ban.length ? '' : '<p>Aucun héros souvent joué ne gagne nettement plus que les autres.</p>') + '</section>' +
    (match.contre.length ? '<section><h2>Ce qu’ils peuvent faire</h2>' + (l.dangers.length ? constats(l.dangers) : '<p>Rien de particulier avec les héros placés.</p>') + '</section>' : '') +
    (equipe.length > 1 ? '<section><h2>Ton équipe</h2>' + (l.manques.length ? constats(l.manques) : '<p>' + (equipe.length < 3 ? 'Place au moins trois héros pour voir ce qui manque.' : 'Aucun manque important.') + '</p>') + '</section>' : '') +
    (l.inconnus.length && (match.contre.length || equipe.length > 1) ? '<p class="note">Lecture partielle : ' + (l.inconnus.length > 3 ? l.inconnus.length + ' héros n’ont pas encore d’étiquettes.' : liste(l.inconnus.map(x => esc(H[x].nom))) + (l.inconnus.length > 1 ? ' n’ont' : ' n’a') + ' pas encore d’étiquettes.') + '</p>' : ''));
}
let veille; function suivreReponse() { veille?.disconnect(); const b = $('.barre', main); if (!window.IntersectionObserver) return; veille = new IntersectionObserver(([x]) => { b.hidden = x.isIntersecting || x.boundingClientRect.top < 0; }, { rootMargin: '0px 0px -120px' }); veille.observe($('#reponse')); }

/* Saisie rapide */
function lireSaisie(t) { let moi = false; const out = []; for (const morceau of t.split(/(\bmoi\b)/i)) { if (/^moi$/i.test(morceau)) { moi = true; continue; } for (const x of M.analyser(morceau)) { out.push({ ...x, moi }); moi = false; } } return out; }
function apercu(i) {
  const z = $('.apercu', i.parentElement), l = lireSaisie(i.value); z.hidden = !l.length; if (!l.length) return;
  poser(z, l.map(x => x.id ? '<span class="trouve">' + (x.moi ? 'Moi : ' : '') + '<b>' + esc(H[x.id].nom) + '</b>' + (x.autres.length ? ' ou ' + x.autres.slice(0, 3).map(a => '<button type="button" data-plutot="' + a + '" data-mot="' + esc(x.mot) + '">' + esc(H[a].nom) + '</button>').join(' ') : '') + '</span>' : '<span class="inconnu">« ' + esc(x.mot) + ' » : aucun héros</span>').join('') + '<span class="aide">Entrée pour placer</span>');
}
function placer(camp, l) {
  let e = base(); const neufs = [], dits = []; attente = [];
  for (const x of l) {
    if (!x.id) { dits.push('« ' + x.mot + ' » inconnu'); continue; }
    const ou = x.moi && camp === 'avec' ? 'moi' : camp, r = M.ajouter(e, ou, x.id);
    if (r.statut === 'plein') attente.push({ id: x.id, camp: ou, choix: r.remplacables });
    else if (r.statut === 'mien') dits.push(H[x.id].nom + ' : tu joues déjà ce rôle');
    else if (r.statut === 'deja') dits.push(H[x.id].nom + ' est déjà là');
    else { e = r.etat; neufs.push(x.id); if (r.parti) dits.push(H[x.id].nom + ' remplace ' + H[r.parti].nom); }
  }
  const q = attente; changer(e, neufs.join(',')); attente = q; if (q.length) dessinerMatch();
  annoncer(dits.length ? dits.join('. ') + '.' : neufs.length ? liste(neufs.map(x => H[x].nom)) + (neufs.length > 1 ? ' placés.' : ' placé.') : '');
}
function validerSaisie(i) { const l = lireSaisie(i.value); if (!l.length) return; i.value = ''; $('.apercu', i.parentElement).hidden = true; placer(i.dataset.saisie, l); }

/* Choix au pouce */
const dlg = $('#choix'), filtre = $('#choix-filtre'); let campChoisi = 'contre', roleChoisi = '';
function ouvrirChoix(camp, role) { campChoisi = camp; roleChoisi = role; filtre.value = ''; dessinerChoix(); dlg.showModal(); if (matchMedia('(pointer:fine)').matches) filtre.focus(); else $('[data-fermer]', dlg).focus(); if (role) $('[data-groupe="' + role + '"]', dlg)?.scrollIntoView({ block: 'nearest' }); }
function dessinerChoix() {
  const e = base(), pris = campChoisi === 'moi' ? [e.moi] : e[campChoisi], q = filtre.value.trim(), ok = q ? M.chercher(q).filter(x => x.n < 4).map(x => x.id) : null, max = campChoisi === 'contre' ? 5 : 4;
  $('#choix-titre').textContent = campChoisi === 'moi' ? 'Mon héros' : (campChoisi === 'contre' ? 'En face' : 'Mon équipe') + ' : ' + pris.length + ' sur ' + max;
  const roles = Object.keys(ROLES).sort((a, b) => (b === roleChoisi) - (a === roleChoisi)).filter(r => campChoisi !== 'moi' || !roleChoisi || r === roleChoisi);
  poser($('#choix-liste'), roles.map(r => { const l = HEROS.filter(h => h.role === r && (!ok || ok.includes(h.id)) && !(campChoisi === 'avec' && h.id === e.moi)); return l.length ? '<section data-groupe="' + r + '"><h3>' + ROLES[r][0] + '</h3><div class="grille petite">' + l.map(h => '<button type="button" class="vignette" style="--c:' + h.couleur + '" data-choisir="' + h.id + '" aria-pressed="' + pris.includes(h.id) + '">' + image(h) + '<span class="nom">' + esc(h.nom) + '</span></button>').join('') + '</div></section>' : ''; }).join('') || '<p>Aucun héros ne porte ce nom.</p>');
}
function choisir(id) {
  const e = base(), camp = campChoisi;
  if (camp === 'moi') { dlg.close(); placer('avec', [{ id, moi: true }]); return; }
  if (e[camp].includes(id)) changer({ ...e, [camp]: e[camp].filter(x => x !== id) });
  else { placer(camp, [{ id }]); if (attente.length || match[camp].length >= (camp === 'contre' ? 5 : 4)) { dlg.close(); return; } }
  dessinerChoix(); $('[data-choisir="' + id + '"]', dlg)?.focus({ preventScroll: true });
}
filtre.addEventListener('input', dessinerChoix);
filtre.addEventListener('keydown', e => { if (e.key !== 'Enter') return; e.preventDefault(); const l = M.analyser(filtre.value).filter(x => x.id); if (l.length) { filtre.value = ''; choisir(l[0].id); if (dlg.open) filtre.focus(); } });

/* ---------- Héros : liste et classement ---------- */
const TRIS = { nom: 'Nom', victoire: 'Victoire', choix: 'Sélection', bannis: 'Bannissement' };
function pageHeros(p) {
  const f = { vue: p.get('vue') === 'classement' ? 'classement' : 'grille', rang: nomRang[p.get('rang')] ? p.get('rang') : 'tous', tri: TRIS[p.get('tri')] ? p.get('tri') : '', role: ROLES[p.get('role')] ? p.get('role') : '', mes: p.get('mes') === '1' };
  if (!f.tri) f.tri = f.vue === 'grille' ? 'nom' : 'victoire';
  poser(main, '<div class="page-tete"><h1>Les ' + A.heros.length + ' héros</h1></div><div class="outils">' + segments('vue', [['grille', 'Album'], ['classement', 'Classement']], f.vue, 'Affichage') + segments('role', [['', 'Tous'], ...Object.entries(ROLES).map(([k, v]) => [k, v[0]])], f.role, 'Rôle') + '<label class="champ">Rang <select name="rang">' + optionsRang(f.rang) + '</select></label><label class="champ">Trier par <select name="tri">' + Object.entries(TRIS).map(([k, n]) => '<option value="' + k + '"' + (k === f.tri ? ' selected' : '') + '>' + n + '</option>').join('') + '</select></label><label class="coche"><input type="checkbox" name="mes"' + (f.mes ? ' checked' : '') + '> Mes héros</label></div><div id="album"></div>');
  const dessiner = () => {
    const val = h => M.taux(h.id, f.rang), l = HEROS.filter(h => (!f.role || h.role === f.role) && (!f.mes || favoris.includes(h.id))); if (f.tri !== 'nom') l.sort((a, b) => val(b)[f.tri] - val(a)[f.tri]);
    const ecart = h => f.rang === 'tous' ? '' : score(val(h).victoire - M.taux(h.id).victoire), cle = f.tri === 'nom' ? 'victoire' : f.tri, unite = { victoire: 'de victoires', choix: 'de sélection', bannis: 'de bannissement' }[cle];
    const legende = '<p class="note legende">Sous chaque nom : taux ' + unite + ', ' + (f.rang === 'tous' ? 'tous les rangs' : nomRang[f.rang]) + (f.rang === 'tous' ? '. Choisis un rang pour voir l’écart.' : cle === 'victoire' ? ', puis écart avec tous les rangs.' : '.') + '</p>';
    poser($('#album'), !l.length ? '<p class="rien">' + (f.mes && !favoris.length ? 'Tu n’as pas encore de héros. Touche une étoile pour en ajouter un.' : 'Aucun de tes héros ne joue ce rôle.') + '</p>' : f.vue === 'grille'
      ? legende + Object.keys(ROLES).map(r => { const m = l.filter(h => h.role === r); return m.length ? '<section class="page-role" style="--fond:var(--' + r + ')"><header><h2>' + ROLES[r][0] + '</h2><p>' + m.length + ' héros</p></header><div class="grille">' + m.map(h => '<div class="case">' + vignette(h, { extra: '<span class="taux-mini">' + nb(val(h)[cle]) + ' %' + (cle === 'victoire' ? ' ' + ecart(h) : '') + '</span>' }) + etoile(h) + '</div>').join('') + '</div></section>' : ''; }).join('')
      : '<div class="bloc"><p class="note">Source : Blizzard, Europe, PC, classé, ' + quand(A.dates.blizzard) + '.' + (f.rang === 'tous' ? ' Choisis un rang pour voir l’écart avec la moyenne de tous les rangs.' : ' L’écart compare ce rang à tous les rangs.') + '</p><table class="classement" data-tri="' + f.tri + '"><thead><tr><th scope="col"><span class="cache">Place</span></th><th scope="col">Héros</th>' + ['victoire', 'choix', 'bannis'].map(t => '<th scope="col"' + (f.tri === t ? ' aria-sort="descending"' : '') + '><button type="button" data-tri="' + t + '">' + { victoire: 'Victoire', choix: 'Sélection', bannis: 'Bannis' }[t] + '</button></th>').join('') + (f.rang === 'tous' ? '' : '<th scope="col">Écart</th>') + '<th scope="col"><span class="cache">Mes héros</span></th></tr></thead><tbody>' + l.map((h, i) => { const t = val(h); return '<tr><td class="place">' + (i + 1) + '</td><th scope="row">' + vignette(h, { mini: true }) + '<span>' + lienHeros(h.id) + '<small>' + ROLES[h.role][1] + '</small></span></th><td>' + nb(t.victoire) + ' %</td><td>' + nb(t.choix) + ' %</td><td>' + nb(t.bannis) + ' %</td>' + (f.rang === 'tous' ? '' : '<td>' + ecart(h) + '</td>') + '<td>' + etoile(h) + '</td></tr>'; }).join('') + '</tbody></table></div>');
  };
  const maj = () => { const q = Object.entries({ vue: f.vue === 'grille' ? '' : f.vue, rang: f.rang === 'tous' ? '' : f.rang, tri: f.tri === (f.vue === 'grille' ? 'nom' : 'victoire') ? '' : f.tri, role: f.role, mes: f.mes ? '1' : '' }).filter(x => x[1]).map(x => x.join('=')).join('&'); ecrireAdresse('#/heros' + (q ? '?' + q : '')); dessiner(); };
  dessiner();
  main.firstElementChild.nextElementSibling.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const k = 'vue' in b.dataset ? 'vue' : 'role'; f[k] = b.dataset[k]; if (k === 'vue') { f.tri = f.vue === 'grille' ? 'nom' : 'victoire'; $('[name=tri]', main).value = f.tri; } $$('button', b.parentElement).forEach(x => x.setAttribute('aria-pressed', x === b)); maj(); });
  $('.outils', main).addEventListener('change', e => { const x = e.target; f[x.name] = x.type === 'checkbox' ? x.checked : x.value; maj(); });
  $('#album').addEventListener('click', e => { const b = e.target.closest('[data-tri]'); if (b) { f.tri = b.dataset.tri; $('[name=tri]', main).value = f.tri; maj(); $('[data-tri="' + f.tri + '"]', main)?.focus(); } });
}
const ecrireAdresse = h => { try { history.replaceState(null, '', h); } catch { /* sans effet : la page reste utilisable */ } };

/* ---------- Cartes ---------- */
function pageCartes() {
  poser(main, '<div class="page-tete"><h1>Choisis une carte</h1><p class="intro">Chaque page montre comment lire la carte, puis les héros à y prendre.</p></div>' +
    Object.entries(MODES).map(([m, t]) => '<section class="bloc serre"><h2>' + m + '</h2><p class="intro">' + t + '</p><div class="cartes">' + A.cartes.filter(c => c.mode === m).sort(parNom).map(c => '<a class="carte" href="#/cartes/' + c.id + '"><img src="' + c.img + '" alt="" loading="lazy" width="640" height="360"><span>' + esc(c.nom) + '</span></a>').join('') + '</div></section>').join(''));
}
function pageCarte(c) {
  const v = c.v2;
  poser(main, '<div class="carte-tete" style="background-image:url(\'' + c.img + '\')"><div><h1>' + esc(c.nom) + '</h1><p>' + c.mode + '. ' + MODES[c.mode] + '</p></div></div><div class="outils"><label class="champ">Changer de carte <select id="autre-carte">' + optionsCarte(c.id, 'Toutes les cartes') + '</select></label><a class="bouton" href="#/?carte=' + c.id + '">Préparer un match ici</a></div>' +
    (v?.lecture || v?.conseils ? '<section class="bloc lire-carte"><div><h2>Lire la carte</h2>' + (v.lecture ? '<p class="grand">' + esc(v.lecture) + '</p>' : '') + '</div>' + (v.conseils ? '<ul class="conseils-liste">' + v.conseils.map(x => '<li>' + esc(x) + '</li>').join('') + '</ul>' : '') + (v.source ? '<p class="note">Appui factuel : <a href="' + esc(v.source) + '">' + esc(new URL(v.source).host) + '</a>. Les conseils sont ceux du site.</p>' : '') + '</section>' : '') +
    '<section class="bloc"><h2>Les héros à prendre ici</h2><p class="intro">Classés avec leur forme et l’effet de cette carte. Le deuxième chiffre compare la carte à leurs autres cartes. Source : Blizzard.</p><div class="par-role">' + Object.keys(ROLES).map(r => '<div style="--fond:var(--' + r + ')"><h3>' + ROLES[r][0] + '</h3><ul>' + M.classer({ ...M.vide(), carte: c.id, role: r }).slice(0, 5).map(s => '<li>' + vignette(H[s.id], { mini: true }) + '<div>' + lienHeros(s.id) + '<p>' + nb(c.taux[s.id]) + ' % de victoires, ' + score(c.bonus[s.id]) + '</p></div></li>').join('') + '</ul></div>').join('') + '</div></section>');
  $('#autre-carte').addEventListener('change', e => { location.hash = e.target.value ? '#/cartes/' + e.target.value : '#/cartes'; });
}

/* ---------- Fiche ---------- */
const parNomId = (a, b) => parNom(H[a], H[b]);
const ligneDuel = (h, x) => '<li class="duel">' + vignette(H[x], { mini: true, href: '#/duel/' + h.id + '/' + x }) + '<div><a href="#/duel/' + h.id + '/' + x + '">' + esc(H[x].nom) + '</a><p>' + esc(h.v2.duels[x]) + '</p></div></li>';
function fiche(h, ancre) {
  const v = h.v2 || {}, s = h.stats;
  const lieu = x => '<li><a href="#/cartes/' + x.m + '">' + esc(C[x.m].nom) + '</a><span>' + nb(x.v) + ' % ' + score(x.e) + '</span></li>';
  const icones = Object.fromEntries(h.capacites.map(c => [plat(c.nom), c.icone])), secs = [];
  const sec = (id, nom, html, cls = '', st = '') => { secs.push([id, nom]); return '<section class="bloc ' + cls + '" id="' + id + '"' + (st ? ' style="' + st + '"' : '') + '>' + html + '</section>'; };
  const corps =
    (v.essentiel ? sec('essentiel', 'Essentiel', '<h2>L’essentiel</h2><div class="trois"><div><h3>Ton plan</h3><p>' + esc(v.essentiel.plan) + '</p></div><div><h3>Ta force</h3><p>' + esc(v.essentiel.force) + '</p></div><div class="erreur"><h3>L’erreur à éviter</h3><p>' + esc(v.essentiel.erreur) + '</p></div></div>') : '') +
    sec('capacites', 'Capacités', '<h2>Ses capacités</h2><p class="intro">Les textes viennent du site officiel, les chiffres du <a href="https://overwatch.fandom.com">wiki Overwatch</a> (CC BY-SA 3.0), les conseils de l’album.</p><div class="capacites">' + h.capacites.map((c, i) => { const w = v.capacites?.[i]; return '<article class="capacite' + (c.ultime ? ' ultime' : '') + '" id="c-' + i + '"><div class="icone"><img src="' + c.icone + '" alt="" loading="lazy"></div><div><h3>' + esc(c.nom) + (c.ultime ? ' (ultime)' : '') + '</h3><p>' + esc(c.texte) + '</p>' + (c.chiffres.length ? '<dl>' + c.chiffres.map(([n, x]) => '<div><dt>' + n + '</dt><dd>' + esc(x) + '</dd></div>').join('') + '</dl>' : '') + (c.video ? '<div class="video"><button type="button" class="lire" data-video="' + h.id + ',' + i + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4l13 8-13 8z"/></svg><span>Vidéo officielle<span class="cache"> de ' + esc(c.nom) + '</span></span> <small>(environ 12 Mo)</small></button></div>' : '') + '</div>' + (w || c.conseil ? '<div class="conseil"><p><b>Comment l’utiliser</b>' + esc(w?.usage || c.conseil) + '</p>' + (w ? '<p class="faute"><b>À ne pas faire</b>' + esc(w.erreur) + '</p>' : '') + '</div>' : '') + '</article>'; }).join('') + '</div>') +
    (v.enchainements ? sec('enchainements', 'Enchaînements', '<h2>Enchaînements</h2><div class="suites">' + v.enchainements.map(x => '<article><h3>' + esc(x.nom) + '</h3><ol>' + x.etapes.map(n => '<li>' + (icones[plat(n)] ? '<span class="icone"><img src="' + icones[plat(n)] + '" alt="" loading="lazy"></span>' : '<span class="icone coup" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 9h3V6h3v3h1V5h3v4h1V6h3v8l-3 5H8l-3-4z"/></svg></span>') + '<span>' + esc(n) + '</span></li>').join('') + '</ol><p>' + esc(x.but) + '</p></article>').join('') + '</div>') : '') +
    (v.jeu ? sec('jeu', 'Plan de jeu', '<h2>Plan de jeu</h2><div class="trois"><div><h3>Où te placer</h3><p>' + esc(v.jeu.placement) + '</p></div><div><h3>Qui viser</h3><p>' + esc(v.jeu.cibles) + '</p></div><div><h3>Quand lancer l’ultime</h3><p>' + esc(v.jeu.ultime) + '</p></div></div>') : '') +
    sec('atouts', 'Atouts', '<h2>Ses atouts</h2><p class="intro">Tu choisis un atout mineur, puis un majeur, pendant la partie. L’album dit quand chacun sert, sans désigner de favori.</p><div class="atouts">' + h.atouts.map(a => '<div><h3>Atout ' + (a.rang === 'minor' ? 'mineur' : 'majeur') + '</h3><div class="paire">' + a.choix.map((x, i) => { const w = v.atouts?.[a.rang]?.[i]; return '<div class="atout"><div class="icone"><img src="' + x.icone + '" alt="" loading="lazy"></div><div class="corps"><h4>' + esc(x.nom) + '</h4><p>' + esc(x.texte) + '</p>' + (w ? '<p class="pourquoi"><b>Conseil :</b> ' + esc(w) + '</p>' : '') + '</div></div>'; }).join('') + '</div></div>').join('') + '</div>', 'colore', '--fond:var(--' + h.role + ')') +
    (v.duels ? sec('duels', 'Duels', '<h2>Conseils par adversaire</h2><p class="intro">Quelques adversaires, par ordre alphabétique. Ce n’est pas un classement. Touche un nom pour voir les deux côtés.</p><ul class="duels">' + Object.keys(v.duels).sort(parNomId).map(x => ligneDuel(h, x)).join('') + '</ul><p class="suite"><a href="#/duels?heros=' + h.id + '">Choisir un autre adversaire</a></p>') : '') +
    (v.contre ? sec('contre', 'Jouer contre', '<h2>Jouer contre ' + esc(h.nom) + '</h2><ul class="conseils-liste">' + v.contre.map(x => '<li>' + esc(x) + '</li>').join('') + '</ul>') : '') +
    sec('lieux', 'Cartes', '<h2>Où jouer ' + esc(h.nom) + '</h2><p class="intro">Taux de victoire officiel sur la carte, et écart avec sa moyenne.</p><div class="lieux"><div><h3>Ses meilleures cartes</h3><ul>' + h.cartes.haut.map(lieu).join('') + '</ul></div><div><h3>Ses cartes difficiles</h3><ul>' + h.cartes.bas.map(lieu).join('') + '</ul></div></div>') +
    sec('rangs', 'Rangs', '<h2>Taux de victoire par rang</h2><p class="intro">' + phraseRangs(h) + '</p><div class="courbe" data-courbe="' + h.id + '"></div><details><summary>Voir les chiffres</summary><table class="table-rangs"><thead><tr><th scope="col">Rang</th><th scope="col">Victoire</th><th scope="col">Sélection</th><th scope="col">Bannis</th></tr></thead><tbody>' + RANGS.map(([r, n]) => { const t = h.rangs[r]; return '<tr><th scope="row">' + n + '</th>' + (t ? t.map(x => '<td>' + nb(x) + ' %</td>').join('') : '<td colspan="3">Pas de relevé</td>') + '</tr>'; }).join('') + '</tbody></table></details>', 'clair');
  poser(main, '<div class="fiche-tete" style="--c:' + h.couleur + ';--sur:' + surCouleur(h.couleur) + '"><div class="vignette">' + image(h) + '<span class="nom">' + etoile(h) + '</span></div><div><h1>' + esc(h.nom) + '</h1><p class="role">' + ROLES[h.role][1] + ', ' + (SOUS[h.sous] || h.sous) + '. ' + h.pv.total + ' PV' + (h.pv.armor || h.pv.shields ? ' (' + [h.pv.health && h.pv.health + ' de santé', h.pv.armor && h.pv.armor + ' d’armure', h.pv.shields && h.pv.shields + ' de bouclier'].filter(Boolean).join(', ') + ')' : '') + '.' + (plat(h.nom) !== plat(h.en) ? ' En anglais : ' + esc(h.en) + '.' : '') + '</p>' +
    (v.difficulte ? '<p class="difficulte"><b>' + ['', 'Facile', 'Moyen', 'Difficile'][v.difficulte.note] + '.</b> ' + esc(v.difficulte.raison) + '</p>' : '') + '<p class="resume">' + esc(h.resume) + '</p><p class="taux">En classé en Europe : <b>' + nb(s.victoire) + ' %</b> de victoires, présence dans <b>' + nb(s.choix) + ' %</b> des équipes, banni dans <b>' + nb(s.bannis) + ' %</b> des parties.</p><p class="vers"><button type="button" data-jouer="' + h.id + '">Jouer ' + esc(h.nom) + '</button><button type="button" data-affronter="' + h.id + '">' + esc(h.nom) + ' est en face</button></p></div></div>' +
    (h.perime ? '<p class="alerte bandeau" role="note"><b>Ce héros a changé depuis nos conseils.</b> Les textes officiels sont à jour, les conseils sont à relire.</p>' : '') + '<nav class="sommaire" aria-label="Dans cette fiche">' + secs.map(([id, n]) => '<button type="button" class="lien" data-vers="' + id + '">' + n + '</button>').join('') + '</nav>' + corps);
  dessinerCourbes(); if (ancre) document.getElementById(ancre)?.scrollIntoView();
}
function phraseRangs(h) {
  const l = RANGS.slice(1).filter(([r]) => h.rangs[r]).map(([r, n]) => [n, h.rangs[r][0]]); if (l.length < 2) return 'Pas assez de relevés.';
  const haut = l.reduce((a, b) => b[1] > a[1] ? b : a), bas = l.reduce((a, b) => b[1] < a[1] ? b : a);
  return haut[1] - bas[1] < 1.5 ? 'Son résultat change peu d’un rang à l’autre.' : 'Son meilleur rang est ' + haut[0] + ' (' + nb(haut[1]) + ' %). Son rang le plus difficile est ' + bas[0] + ' (' + nb(bas[1]) + ' %).';
}
// Une seule série : pas de légende, la ligne des 50 % est nommée sur le graphique.
function dessinerCourbes() {
  $$('[data-courbe]', main).forEach(z => {
    const h = H[z.dataset.courbe], w = Math.max(280, z.clientWidth), ht = 250, g = { h: 26, b: 34, g: 44, d: 26 }, R = RANGS.slice(1), vals = R.map(([r]) => h.rangs[r]?.[0]).filter(Number.isFinite); if (!vals.length) return;
    let bas = Math.floor(Math.min(...vals, 50) - 1), haut = Math.ceil(Math.max(...vals, 50) + 1); const pas = haut - bas > 10 ? 4 : 2; bas = Math.floor(bas / pas) * pas; haut = Math.ceil(haut / pas) * pas;
    const x = i => g.g + 20 + (w - g.g - g.d - 20) * i / (R.length - 1), y = v => g.h + (ht - g.h - g.b) * (haut - v) / (haut - bas), P = R.map(([r, n], i) => ({ r, n, i, t: h.rangs[r] })), ok = P.filter(p => p.t), max = ok.reduce((a, b) => b.t[0] > a.t[0] ? b : a), min = ok.reduce((a, b) => b.t[0] < a.t[0] ? b : a);
    let d = ''; P.forEach((p, i) => { if (p.t) d += (P[i - 1]?.t ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p.t[0]).toFixed(1); });
    let s = '<svg viewBox="0 0 ' + w + ' ' + ht + '" width="' + w + '" height="' + ht + '" role="group" aria-label="Taux de victoire de ' + esc(h.nom) + ' par rang">';
    for (let v = bas; v <= haut; v += pas) s += '<line class="' + (v === 50 ? 'ligne50' : 'grille-l') + '" x1="' + g.g + '" x2="' + (w - g.d) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text class="axe" x="' + (g.g - 8) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + v + ' %</text>';
    s += '<path class="trace" d="' + d + '"/>' + ok.map(p => '<circle class="point" cx="' + x(p.i) + '" cy="' + y(p.t[0]) + '" r="4.500"/>').join('');
    for (const p of new Set([max, min])) s += '<text class="valeur" x="' + x(p.i) + '" y="' + (p === max ? y(p.t[0]) - 11 : y(p.t[0]) + 20) + '" text-anchor="middle">' + nb(p.t[0]) + '</text>';
    s += P.map(p => '<text class="axe" x="' + x(p.i) + '" y="' + (ht - 10) + '" text-anchor="middle">' + (w < 620 ? COURTS[p.r] : p.r === 'grand-maitre' ? 'GM et +' : p.n) + '</text>').join('') + '<line class="reticule" y1="' + g.h + '" y2="' + (ht - g.b) + '" hidden/>';
    const L = (w - g.g - g.d - 20) / (R.length - 1); s += ok.map(p => '<rect class="zone" tabindex="0" role="img" data-x="' + x(p.i) + '" data-bulle="' + nb(p.t[0]) + ' %|' + p.n + ' : sélection ' + nb(p.t[1]) + ' %, bannis ' + nb(p.t[2]) + ' %" aria-label="' + p.n + ' : ' + nb(p.t[0]) + ' % de victoires" x="' + (x(p.i) - L / 2) + '" y="' + g.h + '" width="' + L + '" height="' + (ht - g.h - g.b) + '"/>').join('');
    poser(z, s + '</svg>');
  });
}
let largeur = innerWidth; addEventListener('resize', () => { if (innerWidth !== largeur) { largeur = innerWidth; dessinerCourbes(); } });

/* ---------- Bulle au survol et au clavier ---------- */
const bulle = $('#bulle');
function montrer(c) { const [v, t] = c.dataset.bulle.split('|'); bulle.textContent = ''; const b = document.createElement('b'); b.textContent = insecable(v); bulle.append(b, insecable(t)); bulle.hidden = false; const r = c.getBoundingClientRect(), w = bulle.offsetWidth, hh = bulle.offsetHeight; bulle.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + 'px'; bulle.style.top = (r.top - hh - 8 > 0 ? r.top - hh - 8 : Math.min(innerHeight - hh - 8, r.bottom + 8)) + 'px'; const l = c.closest('svg')?.querySelector('.reticule'); if (l) { l.removeAttribute('hidden'); l.setAttribute('x1', c.dataset.x); l.setAttribute('x2', c.dataset.x); } }
function cacher() { bulle.hidden = true; $$('.reticule').forEach(l => l.setAttribute('hidden', '')); }
for (const t of ['pointerover', 'focusin']) main.addEventListener(t, e => { const c = e.target.closest?.('[data-bulle]'); c ? montrer(c) : cacher(); });
main.addEventListener('pointerleave', cacher); addEventListener('scroll', cacher, { passive: true, capture: true });

/* ---------- Duels ---------- */
const choixDuel = (a, b) => '<div class="outils"><label class="champ">Héros <select name="a">' + optionsHeros(a, a ? '' : 'Choisir') + '</select></label><label class="champ">Contre <select name="b">' + optionsHeros(b, b ? '' : 'Choisir') + '</select></label>' + (a && b ? '<button type="button" class="bouton" data-inverser>Inverser</button>' : '') + '</div>';
function brancherDuel() { const z = $('.outils', main); z.addEventListener('change', () => { const a = $('[name=a]', z).value, b = $('[name=b]', z).value; if (a && b) location.hash = '#/duel/' + a + '/' + b; else if (a) location.hash = '#/duels?heros=' + a; }); $('[data-inverser]', z)?.addEventListener('click', () => { location.hash = '#/duel/' + $('[name=b]', z).value + '/' + $('[name=a]', z).value; }); }
function pageDuel(a, b) {
  const rang = lireMemoire('reglages', {})?.rang, r = nomRang[rang] ? rang : 'tous';
  const dire = a === b ? 'C’est le même héros des deux côtés.' : 'Quoi faire de chaque côté.';
  const cote = (x, y) => {
    const w = x.v2?.duels?.[y.id], c = y.v2?.contre;
    return '<section style="--c:' + x.couleur + '"><h2>Tu joues ' + esc(x.nom) + '</h2>' + (w ? '<p class="dits">' + esc(w) + '</p>' : '<p>L’album n’a pas de conseil écrit pour cette paire.' + (c ? ' Voici comment jouer contre ' + esc(y.nom) + ' en général.' : '') + '</p>') +
      (c ? (w ? '<h3>Contre ' + esc(y.nom) + ', en général</h3>' : '') + '<ul class="conseils-liste">' + c.map(z => '<li>' + esc(z) + '</li>').join('') + '</ul>' : '') + '</section>';
  };
  const T = x => M.taux(x.id, r), lignes = [['Points de vie', a.pv.total, b.pv.total, x => x], ['Victoire', T(a).victoire, T(b).victoire, x => nb(x) + ' %'], ['Sélection', T(a).choix, T(b).choix, x => nb(x) + ' %'], ['Bannissement', T(a).bannis, T(b).bannis, x => nb(x) + ' %']];
  if (a.v2?.difficulte && b.v2?.difficulte) lignes.push(['Difficulté', a.v2.difficulte.note, b.v2.difficulte.note, x => ['', 'Facile', 'Moyen', 'Difficile'][x]]);
  poser(main, '<div class="duel-tete"><div class="cote" style="--c:' + a.couleur + '">' + vignette(a) + '</div><div class="centre"><h1>' + esc(a.nom) + ' contre ' + esc(b.nom) + '</h1><p class="grand">' + esc(dire) + '</p>' + '</div><div class="cote" style="--c:' + b.couleur + '">' + vignette(b) + '</div></div>' + choixDuel(a.id, b.id) +
    '<div class="bloc deux-cotes">' + cote(a, b) + (a === b ? '' : cote(b, a)) + '</div><section class="bloc clair"><h2>Les chiffres</h2><table class="compare"><thead><tr><th scope="col"><span class="cache">Mesure</span></th><th scope="col">' + esc(a.nom) + '</th><th scope="col">' + esc(b.nom) + '</th></tr></thead><tbody>' + lignes.map(([n, x, y, f]) => '<tr><th scope="row">' + n + '</th><td' + (x > y && n === 'Victoire' ? ' class="plus"' : '') + '>' + f(x) + '</td><td' + (y > x && n === 'Victoire' ? ' class="plus"' : '') + '>' + f(y) + '</td></tr>').join('') + '</tbody></table><p class="note">Taux : Blizzard, ' + nomRang[r].toLowerCase() + ', Europe, PC.</p><p class="suite"><a href="' + lien(a.id) + '">Fiche de ' + esc(a.nom) + '</a> <a href="' + lien(b.id) + '">Fiche de ' + esc(b.nom) + '</a> <a href="#/duels?heros=' + a.id + '">Un autre adversaire pour ' + esc(a.nom) + '</a></p></section>');
  brancherDuel();
}
function pageDuels(p) {
  const h = H[p.get('heros')] || H[favoris[0]] || H.ana;
  poser(main, '<div class="page-tete"><h1>Préparer un duel</h1><p class="intro">Choisis ton héros, puis son adversaire. L’album donne les conseils des deux côtés.</p></div>' + choixDuel(h.id, '') +
    (h.v2?.duels ? '<section class="bloc"><h2>' + esc(h.nom) + ' : conseils par adversaire</h2><p class="intro">Par ordre alphabétique. Ce n’est pas un classement.</p><ul class="duels">' + Object.keys(h.v2.duels).sort(parNomId).map(x => ligneDuel(h, x)).join('') + '</ul></section>' : '') +
    '<section class="bloc clair"><h2>Tous les adversaires</h2>' + Object.keys(ROLES).map(r => '<h3 class="autres">' + ROLES[r][0] + '</h3><div class="grille petite">' + HEROS.filter(x => x.role === r && x !== h).map(x => vignette(x, { href: '#/duel/' + h.id + '/' + x.id })).join('') + '</div>').join('') + '</section>');
  brancherDuel();
}

/* ---------- Sources et méthode ---------- */
function pageMethode() {
  const fr = x => x.toLocaleString('fr-FR'), nbV2 = A.heros.filter(h => h.v2).length, vieux = A.heros.filter(h => h.perime);
  poser(main, '<div class="page-tete"><h1>Sources et méthode</h1><p class="intro">Chaque chiffre dit d’où il vient. Voici comment l’album les relève et les additionne.</p></div><section class="bloc prose"><h2>Le score d’un héros</h2><p>Le score est une estimation en points de victoire. Il additionne deux parts, arrondies à 0,1. Ce n’est pas une chance de gagner.</p>' +
    '<ol class="formule"><li><b>Forme</b> = ' + fr(K.forme) + ' × (taux de victoire du héros à ton rang − moyenne de tous les héros à ce rang)</li><li><b>Carte</b> = (taux sur la carte − taux sur toutes les cartes) × sélection ÷ (sélection + 4)</li></ol>' +
    '<p>Le score ne compte ni les ennemis ni les alliés placés. L’album en parle avec des mots : conseils écrits, dangers et manques.</p>' +
    '<h3>Pourquoi la moitié de la forme</h3><p>Un héros rare est souvent joué par des spécialistes. Son taux mesure aussi leur niveau. L’album garde donc la moitié de l’écart. C’est un choix du site.</p><p>Quand un héros est peu joué à ton rang, son taux se rapproche de celui de tous les rangs : poids du rang = sélection ÷ (sélection + ' + fr(K.lissage) + ').</p>' +
    '<h3>Garder ou changer</h3><p>L’album conseille de changer à partir de ' + fr(K.seuil) + ' points de gain. En dessous, l’écart est petit, et changer fait perdre la charge d’ultime. Ce seuil est un choix du site.</p><h3>À score presque égal</h3><p>Quand moins de ' + fr(K.proche) + ' point sépare les premiers, l’album met d’abord le héros le plus utile face aux ennemis placés. Exemple : il peut toucher un héros volant, et aucun allié ne le peut. C’est un choix du site.</p>' +
    '<h3>Dangers et manques</h3><p>Chaque héros porte des étiquettes tirées de ses capacités : vol, écran, contrôle, soin. L’album compare les étiquettes des deux équipes. Il n’y a pas de chiffre dans cette lecture.</p>' +
    '<h3>Qui bannir</h3><p>Valeur = présence du héros à ton rang × (forme + carte). La présence est corrigée des parties où il est banni. L’album écarte les héros déjà placés, tes héros étoilés et le héros qu’il te conseille en premier.</p>' +
    '<h2>Sources</h2><ul class="sources"><li><a href="https://overfast-api.tekrop.fr">OverFast API</a>, relevé du ' + quand(A.dates.overfast) + ' : héros, textes français des capacités et des atouts, images, vidéos. Cette API lit les pages publiques de Blizzard.</li><li><a href="https://overwatch.blizzard.com/fr-fr/rates/">Statistiques de Blizzard</a>, relevé du ' + quand(A.dates.blizzard) + ' : victoire, sélection et bannissement, par carte et par rang. Réglages : PC, Europe, classé avec rôles.</li><li><a href="https://overwatch.fandom.com">Wiki Overwatch</a> sur Fandom, relevé du ' + quand(A.dates.wiki) + ' : chiffres des capacités, triés et traduits par l’album. Textes sous licence <a href="https://creativecommons.org/licenses/by-sa/3.0/deed.fr">CC BY-SA 3.0</a> ; les chiffres repris ici gardent cette licence. Certains peuvent dater d’avant le dernier équilibrage.</li><li><a href="https://overwatchmaps.gg">overwatchmaps.gg</a> et le wiki Overwatch : description des cartes. Chaque carte donne son lien.</li></ul>' +
    '<p>Cette version publique ne contient ni notes de duel, ni synergies, ni atouts les plus choisis : Counterwatch réserve ses données à un usage personnel, et OWPerks refuse les relevés automatiques.</p>' +
    '<h2>Ce que l’album écrit lui-même</h2><p>Les plans, conseils, erreurs à éviter, conseils par adversaire, étiquettes et niveaux de difficulté sont des avis du site. Blizzard ne les a ni écrits ni validés.</p><p>Chaque texte porte l’empreinte de la version du héros qu’il commente. Si le héros change, sa fiche le signale. ' + (vieux.length ? 'À relire aujourd’hui : ' + esc(liste(vieux.map(h => h.nom))) + '.' : 'Aucun héros n’a changé depuis les conseils.') + (nbV2 < A.heros.length ? ' Fiches détaillées : ' + nbV2 + ' sur ' + A.heros.length + '. Les autres gardent les textes courts.' : '') + '</p>' +
    '<h2>Limites</h2><ul class="sources"><li>Le score ne sait pas qui bat qui. Lis les conseils par adversaire.</li><li>L’effet d’une carte est mesuré sur tous les rangs.</li><li>Ta maîtrise d’un héros compte plus que tous ces écarts.</li></ul>' +
    '<h2>Mentions</h2><p>Site de fans, non affilié à Blizzard Entertainment et non approuvé par lui. L’album n’envoie rien sur toi : tes héros et ton rang restent dans ton navigateur. Les images et les vidéos viennent des serveurs de Blizzard et d’OverFast API. Polices : Dela Gothic One et Atkinson Hyperlegible Next, sous licence SIL Open Font.</p></section>');
}

/* ---------- Recherche globale ---------- */
const dq = $('#recherche'), champQ = $('#q-globale'), resQ = $('#q-resultats'); let actif = 0;
const INDEX = [...A.heros.map(h => ({ t: h.nom, d: ROLES[h.role][1] + (plat(h.en) !== plat(h.nom) ? ', ' + h.en : ''), g: 'Héros', u: lien(h.id), k: [plat(h.nom), plat(h.en)], h: h.id })), ...A.cartes.map(c => ({ t: c.nom, d: c.mode, g: 'Cartes', u: '#/cartes/' + c.id, k: [plat(c.nom), plat(c.id)] })), ...A.heros.flatMap(h => h.capacites.map((c, i) => ({ t: c.nom, d: h.nom, g: 'Capacités', u: lien(h.id, 'c-' + i), k: [plat(c.nom)], i: c.icone }))), ...A.heros.flatMap(h => h.atouts.flatMap(a => a.choix.map(c => ({ t: c.nom, d: h.nom + ', atout ' + (a.rang === 'minor' ? 'mineur' : 'majeur'), g: 'Atouts', u: lien(h.id, 'atouts'), k: [plat(c.nom)], i: c.icone }))))];
function chercherTout() {
  const q = plat(champQ.value), out = [];
  if (q) { const parHeros = Object.fromEntries(M.chercher(champQ.value).map(x => [x.id, x.n])); for (const x of INDEX) { const n = x.h ? parHeros[x.h] ?? 9 : x.k.some(k => k.startsWith(q)) ? 1 : q.length > 1 && x.k.some(k => k.includes(q)) ? 3 : 9; if (n < 9) out.push({ ...x, n }); } }
  const g = {}; out.sort((a, b) => a.n - b.n).forEach(x => (g[x.g] = g[x.g] || []).length < 6 && g[x.g].push(x)); let i = 0; actif = 0;
  poser(resQ, q ? Object.entries(g).map(([n, l]) => '<div role="group" aria-label="' + n + '"><h3>' + n + '</h3>' + l.map(x => '<a role="option" id="r-' + i + '" aria-selected="' + !i++ + '" href="' + x.u + '"><span class="r-img"' + (x.h ? ' style="background:' + H[x.h].couleur + '"' : '') + '>' + (x.h || x.i ? '<img src="' + (x.h ? H[x.h].img : x.i) + '" alt="">' : '') + '</span><b>' + esc(x.t) + '</b><span>' + esc(x.d) + '</span></a>').join('') + '</div>').join('') || '<p>Rien ne porte ce nom. Essaie le nom français ou anglais, par exemple « Fatale » ou « Widowmaker ».</p>' : '<p>Exemples : fatale, grenade biotique, king’s row.</p>');
  champQ.setAttribute('aria-activedescendant', i ? 'r-0' : '');
}
const ouvrirRecherche = () => { if (dlg.open) return; champQ.value = ''; chercherTout(); if (!dq.open) dq.showModal(); champQ.focus(); };
champQ.addEventListener('input', chercherTout);
champQ.addEventListener('keydown', e => { const l = $$('[role=option]', resQ); if (e.key === 'Enter') { e.preventDefault(); if (l[actif]) { dq.close(); location.hash = l[actif].getAttribute('href'); } } if (!['ArrowDown', 'ArrowUp'].includes(e.key) || !l.length) return; e.preventDefault(); actif = (actif + (e.key === 'ArrowDown' ? 1 : -1) + l.length) % l.length; l.forEach((x, i) => x.setAttribute('aria-selected', i === actif)); l[actif].scrollIntoView({ block: 'nearest' }); champQ.setAttribute('aria-activedescendant', 'r-' + actif); });
resQ.addEventListener('click', e => { if (e.target.closest('a')) dq.close(); });
$('#ouvrir-recherche').addEventListener('click', ouvrirRecherche);
addEventListener('keydown', e => { if (e.key === '/' && !e.ctrlKey && !e.metaKey && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement?.tagName)) { e.preventDefault(); ouvrirRecherche(); } });
for (const d of [dlg, dq]) d.addEventListener('click', e => { if (e.target === d || e.target.closest('[data-fermer]')) d.close(); });

/* ---------- Gestes communs ---------- */
document.addEventListener('click', async e => {
  const b = e.target.closest('button, a.barre'); if (!b) return; const d = b.dataset;
  if (b.matches('a.barre')) { e.preventDefault(); $('#reponse').scrollIntoView(); }
  else if (d.etoile) { const oui = !favoris.includes(d.etoile); favoris = oui ? [...favoris, d.etoile] : favoris.filter(x => x !== d.etoile); garder('favoris', favoris); $$('[data-etoile="' + d.etoile + '"]').forEach(x => x.setAttribute('aria-pressed', oui)); annoncer(H[d.etoile].nom + (oui ? ' est dans mes héros.' : ' n’est plus dans mes héros.')); }
  else if (d.vers) document.getElementById(d.vers)?.scrollIntoView();
  else if (d.video) { const [id, i] = d.video.split(','), [mp4, img] = H[id].capacites[i].video, P = 'https://blz-contentstack-'; const v = document.createElement('video'); Object.assign(v, { controls: true, autoplay: true, muted: true, loop: true, playsInline: true }); v.setAttribute('aria-label', 'Vidéo officielle : ' + H[id].capacites[i].nom); if (img) v.poster = img.replace('~', P + 'images.akamaized.net/v3/assets/blt2477dcaf4ebd440c/'); v.src = mp4.replace('~', P + 'assets.akamaized.net/v3/assets/blt2477dcaf4ebd440c/'); v.addEventListener('error', () => { const p = document.createElement('p'); p.className = 'note'; p.textContent = 'La vidéo ne répond pas. Vérifie ta connexion, puis recharge la page.'; v.replaceWith(p); }); b.parentElement.replaceChildren(v); v.focus(); }
  else if (d.jouer || d.affronter) { const r = M.ajouter(!match || exemple ? reglages() : match, d.jouer ? 'moi' : 'contre', d.jouer || d.affronter); const e0 = !match || exemple ? reglages() : match; exemple = false; if (r.statut === 'plein') { match = e0; location.hash = adresse(); setTimeout(() => { attente = [{ id: d.jouer || d.affronter, camp: d.jouer ? 'moi' : 'contre', choix: r.remplacables }]; dessinerMatch(); }, 60); } else { match = r.etat; location.hash = adresse(); } }
  else if ('mrole' in d) { const e0 = base(), role = e0.role === d.mrole && !e0.moi ? '' : d.mrole, n = M.normaliser({ ...e0, role, moi: e0.moi && H[e0.moi].role === role ? e0.moi : '' }); changer(n.etat); if (n.alertes.length) annoncer(n.alertes.join(' ')); $('[data-mrole="' + d.mrole + '"]').focus(); }
  else if (d.placer) validerSaisie($('[data-saisie="' + d.placer + '"]'));
  else if (d.plutot) { const i = $('input', b.closest('.saisie')); i.value = i.value.replace(d.mot, () => H[d.plutot].en.replace(/[:.]/g, '')); apercu(i); i.focus(); }
  else if (d.ouvrir) ouvrirChoix(d.ouvrir, d.role);
  else if (d.choisir) choisir(d.choisir);
  else if (d.retirer) { const e0 = base(); if (exemple) { changer(e0); annoncer('Exemple effacé. À toi.'); } else changer(d.de === 'moi' ? { ...e0, moi: '' } : { ...e0, [d.de]: e0[d.de].filter(x => x !== d.retirer) }); $('.camp[data-camp="' + (d.de === 'contre' ? 'contre' : 'avec') + '"] .vide', main)?.focus({ preventScroll: true }); }
  else if ('remplace' in d) { const q = attente.shift(), reste = attente; if (d.remplace) { const r = M.ajouter(match, q.camp, q.id, d.remplace); changer(r.etat, q.id); } attente = reste; dessinerMatch(); }
  else if (d.prendre) { const r = M.ajouter(match, 'moi', d.prendre); if (exemple) { match = r.etat; posé = d.prendre; ouvert = ''; dessinerMatch(); } else changer(r.etat, d.prendre); annoncer('Tu joues ' + H[d.prendre].nom + '.'); $('.verdict', main)?.scrollIntoView({ block: 'nearest' }); }
  else if (d.detail) { ouvert = ouvert === d.detail ? '' : d.detail; dessinerReponse(); $('[data-detail="' + d.detail + '"]', main)?.focus({ preventScroll: true }); }
  else if ('vider' in d) { const r = reglages(); attente = []; changer({ ...M.vide(), rang: exemple ? r.rang : match.rang, role: exemple ? r.role : match.role }); annoncer('Match vidé. Ton rang et ton rôle sont gardés.'); }
  else if ('copier' in d) { const u = location.href.split('#')[0] + adresse(); let ok = false; try { await navigator.clipboard.writeText(u); ok = true; } catch { const t = document.createElement('textarea'); t.value = u; t.style.position = 'fixed'; t.style.opacity = 0; document.body.append(t); t.select(); try { ok = document.execCommand('copy'); } catch { ok = false; } t.remove(); } annoncer(ok ? 'Lien copié.' : 'Copie refusée. Le lien est dans la barre d’adresse.'); if (!ok) sauver(); }
});
main.addEventListener('input', e => { if (e.target.dataset.saisie) apercu(e.target); });
main.addEventListener('keydown', e => { if (!e.target.dataset?.saisie) return; if (e.key === 'Enter') { e.preventDefault(); validerSaisie(e.target); } if (e.key === 'Escape') { e.target.value = ''; apercu(e.target); } });
main.addEventListener('change', e => { const x = e.target; if (x.id === 'm-carte') changer({ ...base(), carte: x.value }); else if (x.id === 'm-rang') changer({ ...base(), rang: x.value }); else if (x.id === 'm-mes') { mesHeros = x.checked; garder('filtre', mesHeros); dessinerMatch(); $('#m-mes').focus(); } });

/* ---------- Thème ---------- */
const sombre = () => (document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme:dark)').matches ? 'sombre' : 'clair')) === 'sombre';
$('#theme').addEventListener('click', () => { const t = sombre() ? 'clair' : 'sombre'; document.documentElement.dataset.theme = t; try { localStorage.setItem('album-theme', t); } catch { /* sans mémoire */ } annoncer('Thème ' + t + '.'); });

/* ---------- Navigation ---------- */
let premier = true;
function aller() {
  if (Date.now() - dit > 600) $('#annonce').classList.remove('vu');  // un message ancien ne suit pas sur la page suivante
  if (dlg.open) dlg.close(); if (dq.open) dq.close(); cacher(); veille?.disconnect(); main.onchange = main.onkeydown = null;
  const [chemin, q = ''] = location.hash.replace(/^#\/?/, '').split(/\?(.*)/s), [p = '', id = '', id2 = ''] = chemin.split('/'), P = new URLSearchParams(q), a = Object.hasOwn(H, id) && H[id], b = Object.hasOwn(H, id2) && H[id2];
  let nav = 'match', titre = 'Qui jouer ce match ?';
  if (p === 'heros' && a) { fiche(a, id2); nav = 'heros'; titre = a.nom + ' : capacités, atouts et conseils'; }
  else if (p === 'heros') { pageHeros(P); nav = 'heros'; titre = 'Héros'; }
  else if (p === 'duel' && a && b) { pageDuel(a, b); nav = 'duels'; titre = a.nom + ' contre ' + b.nom; }
  else if (p === 'duel' || p === 'duels') { pageDuels(P); nav = 'duels'; titre = 'Préparer un duel'; }
  else if (p === 'cartes' && Object.hasOwn(C, id)) { pageCarte(C[id]); nav = 'cartes'; titre = C[id].nom; }
  else if (p === 'cartes') { pageCartes(); nav = 'cartes'; titre = 'Cartes'; }
  else if (p === 'methode' || p === 'sources') { pageMethode(); nav = ''; titre = 'Sources et méthode'; }
  else pageMatch(q);
  document.title = titre + ' | L’Album des héros';
  $$('[data-nav]').forEach(x => x.dataset.nav === nav ? x.setAttribute('aria-current', 'page') : x.removeAttribute('aria-current'));
  if (!premier) { if (!(p === 'heros' && id2)) scrollTo({ top: 0, behavior: 'instant' }); main.focus({ preventScroll: true }); }
  premier = false;
}
$('.saut').addEventListener('click', e => { e.preventDefault(); main.focus(); });
addEventListener('hashchange', aller);
aller();
})();
