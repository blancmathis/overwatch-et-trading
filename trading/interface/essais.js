/* La page « À toi d'abord ». Le serveur (essais/) ne donne l'analyse qu'après la réponse, et la suite qu'après l'analyse. */
const PAIRES = [["BTC/USDT", "BTC"], ["ETH/USDT", "ETH"]];
const DUREES = [["1m", "1 min"], ["15m", "15 min"], ["1h", "1 h"], ["4h", "4 h"], ["1d", "1 jour"]];
const DIX = { "1m": "10 minutes", "15m": "2 h 30", "1h": "10 heures", "4h": "40 heures", "1d": "10 jours" };
const PAS = { "1m": 6e4, "15m": 9e5, "1h": 36e5, "4h": 144e5, "1d": 864e5 };
const DIRECTIONS = { monte: ["Ça monte", 1], baisse: ["Ça baisse", -1], pas_clair: ["Pas clair", 0] };
const AVIS_BOT = { hausse: ["Ça monte", 1], baisse: ["Ça baisse", -1], partage: ["Pas clair", 0] };
const JUGE = { juste: "juste", faux: "faux", nul: "ni juste ni faux", sans_avis: "pas de pari" };
const ISSUES = { monte: "a monté", baisse: "a baissé", pas_bouge: "n’a pas vraiment bougé" };
const MARCHE = ["Regarde", "À toi", "Le bot répond", "La suite"];
const TRACES = { ferme: "M5 5l14 14M19 5 5 19", oui: "m4 12 5 6L20 6", non: "M6 6l12 12M18 6 6 18", rien: "M7 12h10" };
const picto = (nom, classe) => el("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", class: classe }, el("path", { d: TRACES[nom] }));
const bouton = (texte, classe, clic, plus = {}) => el("button", { type: "button", class: classe, onclick: clic, ...plus }, texte);
const etroit = () => L < 560;
/* Un prix comme « 111 920 » ne se coupe pas en fin de ligne. */
const dire = t => phrase(t).replace(/(\d) (?=\d{3}(?!\d))/g, "$1\u202f");

const etat = { mode: "direct", paire: "BTC/USDT", unite: "15m", etape: 1, essai: null, reponse: {}, q: 0, analyse: null, suite: null, lu: null, occupe: false };
/* Ce que le graphique montre. n0 : nombre de bougies connues à l'instant choisi. */
const K = { b: [], t: null, enCours: null, n0: 0, montrees: 0 };

/* ---------- Parler au serveur ---------- */
async function demander(chemin, corps) {
  let r, contenu;
  try {
    r = await fetch(chemin, corps === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corps) });
    contenu = await r.json();
  } catch { throw new Error("Le serveur de la page ne répond pas. Relance scripts/a_toi.py, puis réessaie."); }
  if (!r.ok) throw new Error(contenu.erreur ?? "Le serveur a refusé.");
  return contenu;
}
function erreur(message) { $("erreur").hidden = !message; $("erreur").textContent = message ? phrase(message) : ""; }
/* Une seule demande à la fois : deux touches rapides n'ouvrent pas deux essais. */
async function faire(action) {
  if (etat.occupe) return;
  etat.occupe = true; $("poste").setAttribute("aria-busy", "true"); erreur("");
  try { await action(); } catch (e) { erreur(e.message); }
  etat.occupe = false; $("poste").removeAttribute("aria-busy");
}

/* ---------- Le temps ---------- */
const jourSeul = () => etat.unite === "1d";
const quandCourt = t => jourSeul() ? date(t, { day: "numeric", month: "short" }) : date(t, { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris" });
const quandLong = t => jourSeul() ? date(t) : date(t, { day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Paris" }) + " à " + date(t, { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris" });
const nomDuree = u => DUREES.find(d => d[0] === u)?.[1] ?? u;
const marche = () => etat.paire.split("/")[0] + ", bougies de " + nomDuree(etat.unite);

/* ---------- Étape 1 : regarder ---------- */
let minuterie = 0;
function arreter() { clearTimeout(minuterie); minuterie = 0; }
function poser(d) {
  K.b = d.bougies; K.t = d.temps ?? null; K.enCours = d.en_cours; K.n0 = K.montrees = d.bougies.length;
}
async function suivreDirect() {
  arreter();
  const pour = etat.paire + etat.unite, ici = () => etat.etape === 1 && etat.mode === "direct" && pour === etat.paire + etat.unite;
  if (!document.hidden) {
    try {
      const d = await demander("/api/cours?paire=" + encodeURIComponent(etat.paire) + "&unite=" + etat.unite);
      if (!ici()) return;
      poser(d); erreur(""); dessinerBientot(); ligneLecture();
    } catch (e) { if (!ici()) return; erreur(e.message); }
  }
  if (ici()) minuterie = setTimeout(suivreDirect, 3000);
}
function vider() { Object.assign(K, { b: [], t: null, enCours: null, n0: 0, montrees: 0 }); vue.decal = 0; }
function nouveau() {
  arreter(); history.replaceState(null, "", location.pathname);
  Object.assign(etat, { etape: 1, essai: null, reponse: {}, q: 0, analyse: null, suite: null, lu: null });
  vider(); erreur(""); afficher(); dessinerBientot();
  if (etat.mode === "surprise") faire(ouvrir);
  cahier();
}
async function ouvrir() {
  const e = await demander("/api/essais", { mode: etat.mode, paire: etat.paire, unite: etat.unite });
  arreter(); prendre(e);
}
/* Un essai rendu par le serveur, neuf ou repris du carnet. */
function prendre(e, repris = false) {
  Object.assign(etat, { essai: e.id, mode: e.mode, paire: e.paire, unite: e.unite, analyse: e.analyse ?? null, reponse: e.reponse ?? {}, q: 0, suite: null, lu: null });
  vue.decal = 0; poser(e);
  history.replaceState(null, "", "#" + e.id);
  const pas = { ouvert: e.mode === "direct" || repris ? 2 : 1, repondu: 2, analyse: 3, termine: 4 }[e.etape];
  etat.fige = e.etape !== "ouvert";
  if (pas === 4) recevoirSuite(e, false);
  aller(pas);
}
function aller(etape) {
  etat.etape = etape; afficher(); dessinerBientot(); ligneLecture();
  if (etape > 1) {
    const petit = innerWidth <= 1080;
    (etape === 2 && petit ? $("cadre") : petit ? $("marche") : $("voix")).scrollIntoView({ block: etape === 2 && petit ? "start" : "nearest", behavior: calme.matches ? "auto" : "smooth" });
    $("pensee").focus({ preventScroll: true });
  }
}

/* ---------- Étape 2 : les questions ---------- */
const schema = (texte, trait, repere) => el("figure", {}, el("svg", { class: "figurine", viewBox: "0 0 64 40", "aria-hidden": "true" },
  repere ? el("path", { class: "rep", d: repere }) : null, el("path", { d: trait })), el("figcaption", {}, texte));
const QUESTIONS = [
  { cle: "tendance", titre: "Où va la courbe, dans l’ensemble ?", choix: [["monte", "Elle monte"], ["baisse", "Elle baisse"], ["plate", "Elle est plate"]],
    schemas: [["Creux de plus en plus hauts : elle monte", "M3 36 16 20 26 28 40 10 48 18 61 4", "M3 39 61 21"], ["Sommets de plus en plus bas : elle baisse", "M3 4 16 20 26 12 40 30 48 22 61 36", "M3 1 61 25"], ["Même hauteur : elle est plate", "M3 28 13 12 23 28 33 12 43 28 53 12 61 24", "M3 9H61M3 31H61"]],
    aide: ["Regarde tout le graphique, pas seulement la fin. Le bouton − montre plus de bougies.", "Suis les creux, puis les sommets. Demande-toi s’ils montent, s’ils descendent, ou s’ils restent à la même hauteur."] },
  { cle: "niveaux", titre: "À quels prix a-t-elle rebondi ou bloqué ?", pose: true,
    schemas: [["Plancher : elle rebondit dessus", "M3 6 14 31 25 12 36 31 48 10 61 18", "M3 34H61"], ["Plafond : elle bloque dessous", "M3 34 14 9 25 28 36 9 48 30 61 22", "M3 6H61"]],
    aide: ["Cherche les endroits où le cours a fait demi-tour au moins deux fois, presque au même prix.", "C’est une zone, pas un prix exact. Deux ou trois lignes utiles valent mieux que huit."] },
  { cle: "figures", titre: "Reconnais-tu une figure ou une bougie ?", plusieurs: true, aucun: "Je n’en vois pas",
    choix: [["double_creux", "Double creux", "double_creux", 1], ["double_sommet", "Double sommet", "double_sommet", -1], ["tete_epaules", "Tête et épaules", "tete_epaules", -1], ["triangle", "Triangle ou biseau", "triangle_symetrique", 0], ["couloir", "Couloir à plat", "rectangle", 0], ["drapeau", "Drapeau", "drapeau_haussier", 1], ["tasse", "Tasse avec anse", "tasse", 1], ["bougie_hausse", "Bougie de hausse", "avalement_haussier", 1], ["bougie_baisse", "Bougie de baisse", "avalement_baissier", -1]],
    aide: ["Relie du regard les derniers sommets, puis les derniers creux. Quelle forme dessinent-ils ?", "Pour une bougie, regarde les deux ou trois dernières. Un grand corps ou une longue mèche dit qui a poussé le plus fort.", "S’il faut forcer pour voir la forme, elle n’y est sans doute pas."] },
  { cle: "elan", titre: "Le mouvement récent pousse-t-il ?", choix: [["haut", "Oui, vers le haut"], ["bas", "Oui, vers le bas"], ["neutre", "Pas vraiment"]],
    schemas: [["Il pousse : la pente reste raide", "M3 36 18 30 32 19 46 9 61 2"], ["Il s’essouffle : la pente s’aplatit", "M3 36 18 18 32 10 46 7 61 6"]],
    aide: ["Compare les 10 à 15 dernières bougies. Les grands corps vont-ils surtout du même côté ?", "Des corps de plus en plus petits, ou mélangés, montrent un élan qui faiblit."] },
  { cle: "volume", titre: "Et le volume de la dernière bougie finie ?", choix: [["fort", "Plus fort que d’habitude"], ["normal", "Comme d’habitude"], ["faible", "Plus faible que d’habitude"]],
    aide: ["Le volume, ce sont les barres du bas : combien a été échangé.", "Compare la dernière barre finie aux 20 barres d’avant. Un mouvement avec beaucoup de volume est suivi par plus de monde."] },
  { cle: "direction", titre: "Alors, à ton avis, la suite ?", choix: [["monte", "Ça monte"], ["baisse", "Ça baisse"], ["pas_clair", "Pas clair"]],
    aide: ["Relis tes réponses. Vont-elles dans le même sens, ou se contredisent-elles ?", "« Pas clair » est une vraie réponse. Un bon lecteur la donne souvent."] },
  { cle: "action", titre: "Tu fais quoi ?", choix: [["acheter", "J’achète"], ["attendre", "J’attends"], ["vendre", "Je vends"]],
    aide: ["Avoir une idée ne suffit pas. Le prix est-il bon maintenant, ou le cours est-il juste sous un plafond ?", "Attendre est aussi une décision."] },
  { cle: "faux", titre: "À quel prix aurais-tu tort ?", pose: true, un: true,
    schemas: [["Idée de hausse : sous le plancher", "M3 8 14 27 25 12 36 27 47 14", "M3 32H61"], ["Idée de baisse : au-dessus du plafond", "M3 32 14 13 25 28 36 13 47 26", "M3 8H61"]],
    aide: ["Cherche le prix qui casserait ton idée. S’il est touché, tu changes d’avis au lieu d’espérer.", "Laisse un peu de place : trop près, un petit mouvement normal suffit à le toucher."] },
  { cle: "note", titre: "Une remarque à garder ?", note: true },
];
const question = () => etat.etape === 2 && !etat.fige ? QUESTIONS[etat.q] : null;
function avancer(d) { etat.q = Math.max(0, Math.min(QUESTIONS.length - 1, etat.q + d)); panneau(); dessinerBientot(); $("panneau").scrollTop = 0; $("t-question")?.focus({ preventScroll: true }); }
function repondre(cle, valeur, suite = true) { etat.reponse[cle] = valeur; if (suite) avancer(1); else { panneau(); dessinerBientot(); } }
function poserLigne(p) {
  const q = question(), r = etat.reponse;
  if (!q?.pose || !(p > 0)) return;
  p = p >= 1000 ? Math.round(p) : Number(p.toPrecision(6));
  if (q.un) r.faux = p;
  else { r.niveaux ??= []; if (r.niveaux.length >= 8) return erreur("Huit lignes, c’est le maximum. Retires-en une."); if (!r.niveaux.includes(p)) r.niveaux.push(p); }
  erreur(""); panneau(); dessinerBientot();
}
function formulaire(q) {
  const r = etat.reponse, v = r[q.cle], nsp = (texte = "Je ne sais pas") => bouton(texte, "doute", () => repondre(q.cle, q.choix && !q.plusieurs ? "nsp" : null), { "aria-pressed": v === "nsp" || (v === null) ? "true" : "false" });
  if (q.note) {
    const zone = el("textarea", { id: "note", maxlength: 1000, "aria-labelledby": "t-question", placeholder: "Ce que tu veux relire plus tard. Tu peux laisser vide.", oninput: e => { r.note = e.target.value; } });
    zone.value = r.note ?? ""; return [zone];
  }
  if (q.pose) {
    const lignes = q.un ? (fini(v) ? [v] : []) : v ?? [];
    const retirer = p => { if (q.un) delete r.faux; else { r.niveaux = lignes.filter(x => x !== p); if (!r.niveaux.length) delete r.niveaux; } panneau(); dessinerBientot(); };
    const main = el("input", { type: "text", inputmode: "decimal", "aria-label": "Prix", placeholder: "Ou écris un prix" });
    return [el("p", { class: "consigne" }, q.un ? "Touche le graphique pour placer le prix. Touche ailleurs pour le déplacer." : "Touche le graphique : une ligne se pose à cette hauteur."),
      lignes.length ? el("div", { class: "poses" }, ...[...lignes].sort((a, b) => b - a).map(p => el("button", { type: "button", onclick: () => retirer(p), "aria-label": "Retirer la ligne à " + prix(p) }, prix(p), picto("ferme")))) : null,
      el("form", { class: "a-la-main", onsubmit: e => { e.preventDefault(); const p = Number(main.value.replace(/[\s  ]/g, "").replace(",", ".")); if (p > 0 && p < 1e9) poserLigne(p); else erreur("Écris un prix, par exemple " + prix(K.b[K.n0 - 1][3]) + "."); } }, main, el("button", { type: "submit", class: "second" }, "Poser")),
      el("div", { class: "reponses deux" }, q.un ? null : bouton("Je n’en vois pas", "doute", () => repondre(q.cle, []), { "aria-pressed": String(Array.isArray(v) && !v.length) }), nsp())];
  }
  if (q.plusieurs) {
    const pris = v ?? [];
    return [el("p", { class: "consigne" }, "Tu peux en choisir plusieurs."),
      el("div", { class: "reponses deux" }, ...q.choix.map(([c, nom, type, sens]) => el("button", { type: "button", "aria-pressed": String(pris.includes(c)), onclick: () => { const n = pris.includes(c) ? pris.filter(x => x !== c) : [...pris, c]; if (n.length) r[q.cle] = n; else delete r[q.cle]; panneau(c); } , "data-c": c }, figurine(type, sens), nom)),
        bouton(q.aucun, "doute", () => repondre(q.cle, []), { "aria-pressed": String(Array.isArray(v) && !v.length) }), nsp())];
  }
  return [el("div", { class: "reponses" }, ...q.choix.map(([c, nom]) => bouton(nom, null, () => repondre(q.cle, c), { "aria-pressed": String(v === c) })), q.cle === "direction" ? null : nsp())];
}
function panneauQuestion() {
  const q = QUESTIONS[etat.q], pret = !!etat.reponse.direction, dernier = etat.q === QUESTIONS.length - 1;
  const ouverte = etat.aide === q.cle;
  const vues = q.aide ? el("details", { open: ouverte, ontoggle: e => { etat.aide = e.target.open ? q.cle : null; } }, el("summary", {}, "Comment regarder ça ?"),
    el("div", { class: "methode-aide" }, q.schemas ? el("div", { class: "schemas" }, ...q.schemas.map(s => schema(...s))) : null, ...q.aide.map(t => el("p", {}, t)))) : null;
  return [el("div", { class: "question" },
    el("div", {}, el("p", { class: "rang" }, "Question " + (etat.q + 1) + " sur " + QUESTIONS.length), el("h2", { id: "t-question", tabindex: "-1" }, q.titre)),
    ...formulaire(q), vues,
    el("div", { class: "avance" }, bouton("Retour", "texte", () => avancer(-1), { disabled: etat.q === 0 }), dernier ? null : bouton(q.cle in etat.reponse ? "Suivant" : "Passer", "second", () => avancer(1)))),
    el("div", { class: "appel" }, bouton("Voir l’analyse du bot", "principal", () => faire(envoyer), { id: "voir-bot", disabled: !pret }),
      el("p", {}, pret ? "Après ce bouton, ta réponse ne change plus." : "Ce bouton s’ouvre quand tu as choisi la suite : ça monte, ça baisse ou pas clair."))];
}
async function envoyer() {
  if (!etat.fige) {
    const e = await demander("/api/essais/" + etat.essai + "/reponse", etat.reponse);
    etat.reponse = e.reponse; etat.fige = true; afficher();
  }
  etat.analyse = (await demander("/api/essais/" + etat.essai + "/analyse", {})).analyse;
  aller(3);
}

/* ---------- Étape 3 : le bot répond ---------- */
const avecSens = ([texte, s], classe = "fort") => el("p", { class: classe }, signe(s), " " + texte);
function panneauFace() {
  const a = etat.analyse;
  return [el("div", { class: "face" },
    el("div", {}, el("p", {}, "Toi"), avecSens(DIRECTIONS[etat.reponse.direction])),
    el("div", { class: "bot" }, el("p", {}, "Le bot"), avecSens(AVIS_BOT[a.avis]))),
    el("div", { class: "points" }, ...a.points.map(p => {
      const etatPoint = p.accord === true ? ["oui", "d’accord"] : p.accord === false ? ["non", "pas d’accord"] : ["rien", "pas de comparaison"];
      return el("details", { class: "point" }, el("summary", {}, picto(etatPoint[0], "marque " + etatPoint[0]),
        el("h3", {}, p.nom, el("span", {}, " : " + etatPoint[1])),
        el("span", {}, el("span", { class: "qui" }, "Toi"), dire(p.toi)), el("span", {}, el("span", { class: "qui" }, "Le bot"), dire(p.bot))),
        p.detail ? el("p", {}, dire(p.detail)) : null);
    }))];
}
const eclairer = ids => { const cle = ids.join(); etat.lu = etat.lu?.join() === cle ? null : ids; reflexions(); dessinerBientot(); if (etat.lu && innerWidth <= 1080) $("cadre").scrollIntoView({ block: "nearest" }); };
function eclairable(contenu, ids) {
  const connus = ids.filter(id => etat.analyse.indices.some(i => i.id === id && i.dessin.length));
  return connus.length ? el("button", { type: "button", "aria-pressed": String(etat.lu?.join() === connus.join()), onclick: () => eclairer(connus) }, ...contenu) : el("p", {}, ...contenu);
}
function reflexions() {
  const a = etat.analyse, bloc = $("reflexions");
  bloc.hidden = !a || etat.etape < 3;
  if (bloc.hidden) return;
  const vus = (liste, rien) => liste.length ? el("ul", { class: "vus" }, ...liste.map(x => el("li", {}, eclairable([dire(x.texte)], x.id ? [x.id] : [])))) : el("p", { class: "rien" }, rien);
  const c = a.chances, part = v => nombre(v * 100) + " fois sur 100";
  const foyer = document.activeElement?.closest?.("#reflexions li") ? [...bloc.querySelectorAll("button")].indexOf(document.activeElement) : -1;
  bloc.replaceChildren(
    el("div", {}, el("h2", {}, "Tu l’as vu, pas lui"), vus(a.toi_seul, "Rien de plus que lui."), el("h2", {}, "Il l’a vu, pas toi"), vus(a.bot_seul, "Rien de plus que toi.")),
    el("div", {}, el("h2", {}, "Ses réflexions"), el("ol", { class: "pensees" }, ...a.etapes.map(e => el("li", {}, eclairable([el("b", {}, dire(e.question)), dire(e.reponse)], e.indices))))),
    el("div", {}, el("h2", {}, "Ses « si… alors… »"),
      a.scenarios.length ? el("div", {}, ...a.scenarios.map(s => el("div", { class: "scenario" }, signe(s.sens), el("p", {}, el("b", {}, dire("Si " + s.si).replace(/\.$/, "")), ", alors " + dire(s.alors).replace(/^./, l => l.toLowerCase()))))) : el("p", { class: "rien" }, "Aucun prix suivi de près."),
      c ? el("div", { class: "prouve" }, el("h3", {}, "Ce que dit l’étude du passé"),
        el("p", {}, "D’habitude, ce cours est plus haut 10 jours plus tard " + part(c.normale) + ". Pour ce moment, le calcul donne " + nombre(c.hausse * 100) + "."),
        el("p", {}, c.bat_la_normale ? "Sur le passé, ce calcul a fait un peu mieux que l’habitude." : "Sur le passé, ce calcul n’a pas fait mieux que l’habitude. Il ne dit donc pas où ça va."),
        fini(c.mouvement_pct) ? el("p", {}, "Taille normale d’un mouvement en 10 jours : environ " + nombre(c.mouvement_pct) + " %, vers le haut ou vers le bas.") : null,
        c.perime ? el("p", {}, "Ce calcul est trop ancien pour ce moment. Il faut le refaire.") : null) : null));
  if (foyer >= 0) bloc.querySelectorAll("button")[foyer]?.focus({ preventScroll: true });
}

/* ---------- Étape 4 : la suite ---------- */
let revele = 0;
function recevoirSuite(s, anime) {
  etat.suite = s; K.b = [...K.b.slice(0, K.n0), ...s.suite.bougies]; K.t = [...s.temps, ...s.suite.temps]; K.enCours = null;
  const fin = () => { K.montrees = K.b.length; K.enCours = s.suite.en_cours; dessinerBientot(); };
  cancelAnimationFrame(revele);
  if (!anime || calme.matches) return fin();
  const depart = performance.now(), avant = K.montrees;
  const pas = t => { K.montrees = Math.min(K.b.length, avant + Math.floor((t - depart) / 70)); dessinerBientot(); if (K.montrees < K.b.length) revele = requestAnimationFrame(pas); else fin(); };
  revele = requestAnimationFrame(pas);
}
async function voirSuite(anime = true) {
  const s = await demander("/api/essais/" + etat.essai + "/suite", {}), deja = etat.etape === 4;
  recevoirSuite(s, anime && !deja);
  if (deja) { afficher(); dessinerBientot(); } else { vue.decal = 0; aller(4); }
  cahier();
}
/* Le direct : la page attend les bougies suivantes sans qu'on la relance. */
function attendre() {
  arreter();
  if (etat.etape !== 4 || etat.suite?.resultat) return;
  minuterie = setTimeout(async () => { const id = etat.essai; if (!document.hidden) await faire(() => id === etat.essai ? voirSuite(false) : null); attendre(); }, etat.unite === "1m" ? 10000 : 60000);
}
function panneauResultat() {
  const s = etat.suite, r = s.resultat, a = etat.analyse;
  const regle = el("p", { class: "regle" }, "La règle, fixée d’avance : on compare le prix " + s.horizon + " bougies plus tard, soit " + DIX[etat.unite] + ". S’il a bougé de moins d’une bougie normale (" + prix(a.atr) + "), il n’a pas vraiment bougé.");
  const lignes = [["Toi", ...DIRECTIONS[etat.reponse.direction], r?.toi], ["Le bot", ...AVIS_BOT[a.avis], r?.bot]];
  return [el("h2", { style: "margin-bottom:14px" }, r ? "Le résultat" : "Le pari en cours"),
    el("dl", { class: "verdicts" }, ...lignes.map(([qui, dit, sens, juge]) => el("div", {}, el("dt", {}, qui), el("dd", {}, signe(sens), " " + dit + (juge ? " : " + JUGE[juge] : "")))),
      el("div", {}, el("dt", {}, "Prix au moment choisi"), el("dd", {}, prix(a.prix))),
      r ? el("div", {}, el("dt", {}, "Prix " + s.horizon + " bougies plus tard"), el("dd", { class: r.issue === "pas_bouge" ? "" : camp(r.variation) }, prix(r.arrivee) + " (" + pct(r.variation, 2, true) + ")")) : null),
    regle, etat.reponse.note ? el("p", { class: "regle" }, "Ta remarque : " + etat.reponse.note) : null];
}

/* ---------- Le carnet ---------- */
async function cahier() {
  let c;
  try { c = await demander("/api/carnet"); } catch { return; }
  const vus = c.essais.filter(e => e.etape !== "ouvert"), b = c.bilan;
  $("cahier").hidden = !vus.length || etat.etape === 2;
  $("bilan").replaceChildren(el("p", {}, phrase(b.verdict)), c.sans_reseau ? el("p", {}, "Des résultats manquent encore : les cours ne répondent pas.") : "",
    b.juges ? el("dl", { class: "comptes" }, ...[["Toi", b.justes, b.juges], ["Toujours hausse", b.toujours_hausse, b.juges], ["Le bot", b.bot_justes, b.bot_juges]].map(([qui, n, sur]) => el("div", {}, el("dt", {}, qui), el("dd", {}, sur ? n + " juste" + (n > 1 ? "s" : "") + " sur " + sur : "pas encore jugé")))) : "");
  const petit = (haut, bas) => el("span", {}, haut, el("small", {}, bas));
  $("essais").replaceChildren(...vus.map(e => {
    const quand = e.instant ? (e.unite === "1d" ? date(e.instant - 864e5) : date(e.instant, { day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Paris" }) + ", " + date(e.instant, { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris" })) : "date cachée";
    const r = e.resultat, fin = r ? petit("Le cours " + ISSUES[r.issue], "Toi : " + JUGE[r.toi] + ". Le bot : " + JUGE[r.bot] + ".") : petit(e.etape === "termine" ? "Résultat à venir" : "À finir", e.etape === "termine" ? "Il faut encore des bougies." : "Reprends où tu en étais.");
    return el("button", { type: "button", class: "essai", onclick: () => faire(async () => { prendre(await demander("/api/essais/" + e.id), true); $("poste").scrollIntoView({ behavior: calme.matches ? "auto" : "smooth" }); }) },
      petit(e.paire.split("/")[0] + ", " + nomDuree(e.unite), e.mode === "direct" ? "En direct" : "Moment surprise"), el("span", {}, quand),
      petit(DIRECTIONS[e.direction][0], "Toi"), petit(e.bot ? AVIS_BOT[e.bot][0] : "Pas encore vu", "Le bot"), fin, e.note ? el("span", { class: "note" }, "« " + e.note + " »") : null);
  }));
}

/* ---------- Ce que la page dit ---------- */
function reglages() {
  const groupe = (id, titre) => el("fieldset", {}, el("legend", {}, titre), el("div", { class: "options", id }));
  $("panneau").replaceChildren(el("div", { class: "reglages" }, groupe("mode", "Le moment"), groupe("paire", "La monnaie"), groupe("unite", "Une bougie dure")),
    el("p", {}, etat.mode === "direct" ? "La courbe bouge toute seule. La dernière bougie n’est pas finie : elle peut encore changer." : "Un moment pris au hasard dans le passé. Sa date et sa suite restent cachées jusqu’à la fin."));
  const change = cle => v => { etat[cle] = v; nouveau(); $(cle).querySelector("input:checked").focus({ preventScroll: true }); };
  choix("mode", etat.mode, [["direct", "En direct"], ["surprise", "Moment surprise"]], change("mode"));
  choix("paire", etat.paire, PAIRES, change("paire"));
  choix("unite", etat.unite, DUREES, change("unite"));
}
function panneau(foyer) {
  toile.classList.toggle("pose", !!question()?.pose);
  if (etat.etape === 1) return reglages();
  $("panneau").replaceChildren(...(etat.etape === 2 ? etat.fige ? [el("div", { class: "appel", style: "margin:0;border:0;padding:0" }, bouton("Voir l’analyse du bot", "principal", () => faire(envoyer)), el("p", {}, "Ta réponse est enregistrée. Elle ne change plus."))] : panneauQuestion() : etat.etape === 3 ? panneauFace() : panneauResultat()).filter(Boolean));
  if (foyer) $("panneau").querySelector('[data-c="' + foyer + '"]')?.focus({ preventScroll: true });
}
function parole() {
  const s = etat.mode === "surprise", p = [];
  if (etat.etape === 1) return s
    ? [marche() + ", moment surprise", "Regarde bien ce moment.", "Prends ton temps. Le bot ne dit rien avant toi.", [["Je donne mon avis", "principal", () => { if (etat.essai) aller(2); }], ["Un autre moment", "second", () => { if (!etat.occupe) nouveau(); }]]]
    : [marche() + ", en direct", "Regarde la courbe bouger.", "Quand tu veux la lire, appuie sur Stop. Le bot ne dit rien avant toi.", [["Stop, je lis ici", "principal", () => faire(ouvrir)]]];
  const recommencer = ["Nouvel essai", "second", nouveau];
  if (etat.etape === 2) return [marche() + (s ? ", moment surprise" : ", arrêté"), "À toi. Que vois-tu ?", "Le bot attend. Son analyse ne part qu’après ta réponse.", [["Abandonner", "texte", nouveau]]];
  if (etat.etape === 3) {
    const comptes = etat.analyse.points.filter(x => x.accord !== null), oui = comptes.filter(x => x.accord).length;
    return [marche() + (s ? ", moment surprise" : ""), comptes.length ? "D’accord sur " + oui + " point" + (oui > 1 ? "s" : "") + " sur " + comptes.length + "." : "Voici ce que le bot voit.",
      dire(etat.analyse.phrase) + " Il lit le graphique, il ne connaît pas la suite.", [["Voir la suite", "principal", () => faire(voirSuite)]]];
  }
  const r = etat.suite.resultat, fin = etat.suite.temps.at(-1) + PAS[etat.unite], moment = quandLong(jourSeul() ? etat.suite.temps.at(-1) : fin);
  return [marche() + ", " + (s ? "c’était le " : "arrêté le ") + moment, r ? "Le cours " + ISSUES[r.issue] + "." : "Pas encore de résultat.",
    r ? "Dix bougies plus tard : " + pct(r.variation, 2, true) + ". Toi : " + JUGE[r.toi] + ". Le bot : " + JUGE[r.bot] + "." : "Il faut 10 bougies finies. Le résultat arrive le " + date(etat.suite.pret_a, { day: "numeric", month: "short", timeZone: "Europe/Paris" }) + " à " + date(etat.suite.pret_a, { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris" }) + ". L’essai est gardé dans ton carnet.",
    [[recommencer[0], "principal", nouveau]]];
}
function afficher() {
  $("marche").replaceChildren(...MARCHE.map((nom, k) => el("li", { class: k + 1 < etat.etape ? "fait" : null, "aria-current": k + 1 === etat.etape ? "step" : null }, k + 1 + ". " + nom)));
  const [quand, titre, raison, boutons] = parole();
  $("quand").textContent = quand; $("pensee").textContent = titre; $("raison").textContent = raison.replace(/ ([:%])/g, "\u00a0$1").replace("Le bot\u00a0:", "Le\u00a0bot\u00a0:");
  $("commandes").replaceChildren(...boutons.map(([t, c, f]) => bouton(t, c, f)));
  $("legende").hidden = etat.etape < 3;
  $("cahier").hidden = etat.etape === 2 || !$("essais").childElementCount;
  panneau(); reflexions(); attendre();
  if (etat.etape === 1 && etat.mode === "direct") suivreDirect();
}

/* ---------- Le graphique ---------- */
const toile = $("toile"), g = toile.getContext("2d");
let L = 0, H = 0, C = {}, prevu = 0, geo = null, souris = null;
const vue = { nb: 110, decal: 0 };
function couleurs() {
  const s = getComputedStyle(document.documentElement);
  C = Object.fromEntries(["feuille", "creux", "trait", "encre", "encre-2", "bot", "bot-voile", "bot-texte", "ref", "gain", "perte", "monte", "descend"].map(k => [k, s.getPropertyValue("--" + k).trim()]));
}
function dessinerBientot() { prevu ||= requestAnimationFrame(() => { prevu = 0; dessiner(); }); }

function dessiner() {
  const dpr = toile.width / L || 1;
  g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, L, H);
  g.font = "12.5px system-ui, sans-serif"; g.textBaseline = "middle"; g.lineJoin = "round";
  geo = null;
  const visibles = K.b.slice(0, K.montrees), n = visibles.length + (K.enCours ? 1 : 0);
  if (!n) { g.fillStyle = C["encre-2"]; g.textAlign = "center"; g.fillText("Les cours arrivent…", L / 2, H / 2); return; }
  const tout = K.enCours ? [...visibles, K.enCours] : visibles;
  const axe = etroit() ? 58 : 74, W = L - axe, bas = H - 24, pied = 58, sol = bas - pied - 8;
  /* La place de la suite reste vide jusqu'à l'étape 4 : le graphique ne saute pas quand elle arrive. */
  const place = etat.etape >= 3 ? Math.max(12, K.b.length - K.n0 + 2) : 3;
  const fin = K.n0 + (etat.etape >= 3 ? place : K.enCours ? 1 + place : place) - vue.decal, pas = W / vue.nb, de0 = fin - vue.nb;
  const x = i => (i - de0 + 0.5) * pas, de = Math.max(0, Math.floor(de0)), a = Math.min(n - 1, Math.ceil(fin));
  let min = Infinity, max = -Infinity;
  for (let i = de; i <= a; i++) { min = Math.min(min, tout[i][2]); max = Math.max(max, tout[i][1]); }
  if (!(max > min)) { min = tout[a][3] * 0.99; max = tout[a][3] * 1.01; }
  /* Les lignes posées restent visibles si elles sont près de ce qui est affiché. */
  const miennes = etat.reponse.niveaux ?? [], faux = etat.reponse.faux, large = (max - min) * 0.4, m0 = min, m1 = max;
  for (const p of [...miennes, fini(faux) ? faux : NaN]) if (p > m0 - large && p < m1 + large) { min = Math.min(min, p); max = Math.max(max, p); }
  const marge = (max - min) * 0.07; min -= marge; max += marge;
  const y = p => 8 + (max - p) / (max - min) * (sol - 8);
  geo = { x, y, W, sol, tout, i: X => Math.round(X / pas + de0 - 0.5), prix: Y => max - (Y - 8) / (sol - 8) * (max - min), pas };
  const pastilles = [];

  /* L'axe des prix */
  g.lineWidth = 1; g.textAlign = "left";
  const grad = Noyau.graduations(min, max, Math.max(3, Math.round(sol / 55)));
  g.strokeStyle = C.trait; g.beginPath(); for (const p of grad) { g.moveTo(0, y(p)); g.lineTo(W, y(p)); } g.globalAlpha = 0.55; g.stroke(); g.globalAlpha = 1;
  axeTemps(x, de, Math.min(a, K.n0 + place), W, bas);

  g.save(); g.beginPath(); g.rect(0, 0, W, bas); g.clip();
  if (etat.etape === 4) zoneCalme(x, y, sol, pas);
  const mots = [];
  if (etat.etape >= 3) { g.save(); g.beginPath(); g.rect(0, 0, W, sol + 4); g.clip(); traitsBot(x, y, de, mots); g.restore(); }
  bougies(tout, x, y, pas, de, a, mots);
  volumes(tout, x, pas, de, a, bas, pied);
  /* Mes lignes */
  g.strokeStyle = C.encre; g.lineWidth = 2;
  for (const p of miennes) { g.globalAlpha = etat.lu ? 0.35 : 1; g.beginPath(); g.moveTo(0, y(p)); g.lineTo(W, y(p)); g.stroke(); pastilles.push([p, C.encre, C.feuille, 2]); }
  if (fini(faux)) { g.setLineDash([3, 5]); g.beginPath(); g.moveTo(0, y(faux)); g.lineTo(W, y(faux)); g.stroke(); g.setLineDash([]); mots.unshift({ x: 8, y: y(faux) + 12, texte: "J’ai tort ici", c: C.encre }); pastilles.push([faux, C.encre, C.feuille, 2]); }
  g.globalAlpha = 1;
  etiquettes(mots, W, sol);
  if (souris && souris.x < W && souris.y < sol) {
    g.strokeStyle = C["encre-2"]; g.lineWidth = 1; g.setLineDash([2, 4]); g.beginPath(); g.moveTo(0, souris.y); g.lineTo(W, souris.y); g.moveTo(x(geo.i(souris.x)), 0); g.lineTo(x(geo.i(souris.x)), bas); g.stroke(); g.setLineDash([]);
  }
  g.restore();

  const ferme = tout[etat.etape === 3 ? K.n0 - 1 : n - 1][3];
  pastilles.push([ferme, C["encre-2"], C.feuille, 1]);
  if (souris && souris.x < W && souris.y < sol) pastilles.push([geo.prix(souris.y), C.bot, C["bot-texte"], 3]);
  axePrix(grad, pastilles, y, W, axe, sol);
}

function axePrix(grad, pastilles, y, W, axe, sol) {
  const prises = [];
  for (const [p, fond, encre] of pastilles.sort((a, b) => b[3] - a[3])) {
    const Y = y(p);
    if (Y < 4 || Y > sol + 6 || prises.some(q => Math.abs(q - Y) < 19)) continue;
    prises.push(Y); g.fillStyle = fond; g.beginPath(); g.roundRect(W + 2, Y - 10, axe - 4, 20, 5); g.fill();
    g.fillStyle = encre; g.textAlign = "left"; g.fillText(prix(p), W + 7, Y);
  }
  g.fillStyle = C["encre-2"];
  for (const p of grad) if (!prises.some(q => Math.abs(q - y(p)) < 18)) g.fillText(prix(p), W + 7, y(p));
}
/* Sans date, l'axe compte les bougies jusqu'au moment choisi. */
function axeTemps(x, de, a, W, bas) {
  g.fillStyle = C["encre-2"]; g.textAlign = "center";
  const px = x(1) - x(0), saut = [5, 10, 20, 25, 50, 100].find(s => s * px > (etroit() ? 74 : 96)) ?? 100;
  let bord = -99;
  for (let i = K.n0 - 1 - Math.floor((K.n0 - 1 - de) / saut) * saut; i <= a; i += saut) {
    const avant = K.n0 - 1 - i, texte = K.t ? (fini(K.t[i]) ? quandCourt(K.t[i]) : "") : avant ? "−" + avant : "ici";
    const l = g.measureText(texte).width / 2, X = Math.min(x(i), W - l - 4);
    if (!texte || X - l < Math.max(2, bord)) continue;
    g.fillText(texte, X, bas + 13); bord = X + l + 10;
  }
}
function bougies(tout, x, y, pas, de, a, mots) {
  const l = Math.max(1, Math.min(13, pas * 0.66)), enCours = K.enCours ? tout.length - 1 : -1;
  for (let i = de; i <= a; i++) {
    const [o, h, b, c] = tout[i], monte = c >= o, X = x(i), haut = y(Math.max(o, c)), taille = Math.max(1, Math.abs(y(o) - y(c)));
    g.strokeStyle = g.fillStyle = monte ? C.monte : C.descend; g.lineWidth = Math.min(1.5, Math.max(1, pas * 0.2));
    g.globalAlpha = etat.lu ? 0.6 : 1;
    if (i === enCours) {
      g.setLineDash([2, 2]); g.beginPath(); g.moveTo(X, y(h)); g.lineTo(X, y(b)); g.stroke(); g.strokeRect(X - l / 2, haut, l, taille); g.setLineDash([]);
      mots.unshift({ x: X - 26, y: y(Math.max(...tout.slice(-8).map(v => v[1]))) - 12, texte: "en cours", c: C["encre-2"] });
    } else { g.beginPath(); g.moveTo(X, y(h)); g.lineTo(X, y(b)); g.stroke(); g.fillRect(X - l / 2, haut, l, taille); }
  }
  g.globalAlpha = 1;
}
function volumes(tout, x, pas, de, a, bas, pied) {
  let max = 0; for (let i = de; i <= a; i++) max = Math.max(max, tout[i][4]);
  const l = Math.max(1, Math.min(13, pas * 0.66)), vise = question()?.cle === "volume";
  for (let i = de; i <= a && max; i++) { const h = tout[i][4] / max * (pied - 14); g.fillStyle = tout[i][3] >= tout[i][0] ? C.monte : C.descend; g.globalAlpha = vise ? 1 : 0.55; g.fillRect(x(i) - l / 2, bas - h, l, h); }
  g.globalAlpha = 1; g.textAlign = "left"; g.strokeStyle = C.feuille; g.lineWidth = 4; g.strokeText("Volume", 6, bas - pied + 7); g.fillStyle = C["encre-2"]; g.fillText("Volume", 6, bas - pied + 7);
}
/* Le nom d'une ligne se pose là où elle entre dans le cadre. Hors du cadre : pas de nom. */
function premierVisible(pts) {
  for (let k = 1; k < pts.length; k++) for (let j = 0; j <= 40; j++) {
    const [X, Y] = [0, 1].map(d => pts[k - 1][d] + (pts[k][d] - pts[k - 1][d]) * j / 40);
    if (X >= 0 && X <= geo.W && Y >= 0 && Y <= geo.sol) return [X, Y];
  }
  return null;
}
function traitsBot(x, y, de, mots) {
  const an = etat.analyse, lu = etat.lu, bord = etat.etape === 4 ? K.b.length : K.n0;
  g.strokeStyle = C.ref; g.lineWidth = 1.5; g.setLineDash([6, 5]); g.globalAlpha = lu ? 0.4 : 1; g.beginPath();
  let leve = true, dernier = null;
  an.moyenne_200.forEach((v, i) => { if (!fini(v)) { leve = true; return; } g[leve ? "moveTo" : "lineTo"](x(i), y(v)); leve = false; if (i >= de) dernier ??= [Math.max(x(i), 8), y(v)]; });
  g.stroke(); g.setLineDash([]); g.globalAlpha = 1;
  if (dernier && !lu) mots.push({ x: dernier[0], y: dernier[1] - 12, texte: "Moyenne de 200 " + (jourSeul() ? "jours" : "bougies"), c: C["encre-2"], tard: true });
  for (const o of an.indices) {
    const eclaire = lu?.includes(o.id);
    if (lu ? !eclaire : !o.office) continue;
    g.strokeStyle = g.fillStyle = C.bot;
    let place = null;
    for (const t of o.dessin) {
      const pts = t.points.map(([i, p]) => [x(i), y(p)]);
      if (t.forme === "zone") {
        const [x0, x1] = [Math.max(0, Math.min(pts[0][0], pts[1][0])), x(bord) ], y0 = Math.min(pts[0][1], pts[1][1]), h = Math.max(3, Math.abs(pts[0][1] - pts[1][1]));
        g.globalAlpha = eclaire ? 0.3 : 0.17; g.fillRect(x0, y0, x1 - x0, h); g.globalAlpha = 1;
        place ??= [Math.max(8, x0 + 4), o.type === "support" ? y0 + h + 10 : y0 - 10];
      } else if (t.forme === "point" || t.forme === "etiquette") {
        const [X, Y] = pts[0]; g.lineWidth = 2; g.beginPath(); g.arc(X, Y, eclaire ? 6 : 4, 0, 7); g.stroke();
        place ??= [X + 8, Y - 14];
      } else {
        g.lineWidth = eclaire ? 3 : 2; if (t.role === "cou" || /declencheur|invalidation|objectif/.test(t.role ?? "")) g.setLineDash([6, 5]);
        g.beginPath(); pts.forEach(([X, Y], k) => g[k ? "lineTo" : "moveTo"](X, Y)); g.stroke(); g.setLineDash([]);
        const vu = premierVisible(pts); if (vu) place ??= [Math.max(8, vu[0]), vu[1] - 12];
      }
    }
    if (place && place[1] > -12 && place[1] < geo.sol + 12 && !mots.some(m => m.texte === o.nom)) mots.push({ x: place[0], y: place[1], texte: o.nom, c: C.bot });
  }
}
/* Entre ces deux prix, le cours « n'a pas vraiment bougé ». Le trait : la dixième bougie. */
function zoneCalme(x, y, sol) {
  const { prix: p, atr } = etat.analyse, h = etat.suite.horizon, x0 = x(K.n0 - 0.5), x1 = x(K.n0 - 1 + h);
  g.fillStyle = C.creux; g.fillRect(x0, y(p + atr), x1 - x0, y(p - atr) - y(p + atr));
  g.strokeStyle = C["encre-2"]; g.lineWidth = 1; g.beginPath(); g.moveTo(x0, 0); g.lineTo(x0, sol); g.stroke();
  g.setLineDash([3, 4]); g.beginPath(); g.moveTo(x1, 0); g.lineTo(x1, sol); g.stroke(); g.setLineDash([]);
  g.fillStyle = C["encre-2"]; g.textAlign = "right"; g.fillText("ton moment", x0 - 5, sol - 8); g.textAlign = "left";
  const mot = h + "e bougie", X = Math.min(x1 + 5, geo.W - g.measureText(mot).width - 4);
  g.strokeStyle = C.feuille; g.lineWidth = 5; g.strokeText(mot, X, 12); g.fillText(mot, X, 12);
}
function etiquettes(mots, W, sol) {
  const prises = []; g.textAlign = "left"; g.font = "600 12.5px system-ui, sans-serif";
  const rang = m => m.tard ? 1 : 0;
  for (const m of mots.sort((a, b) => rang(a) - rang(b))) {
    const l = g.measureText(m.texte).width, X = Math.max(6, Math.min(m.x, W - l - 6));
    const libre = [0, 16, -16, 32, -32, 48, -48].map(d => m.y + d).find(Y => Y > 9 && Y < sol - 4 && !prises.some(([a, b, c]) => X < b + 8 && X + l > a - 8 && Math.abs(Y - c) < 16));
    if (libre === undefined) continue;
    prises.push([X, X + l, libre]); g.strokeStyle = C.feuille; g.lineWidth = 5; g.strokeText(m.texte, X, libre); g.fillStyle = m.c; g.fillText(m.texte, X, libre);
  }
  g.font = "12.5px system-ui, sans-serif";
}

/* ---------- Les gestes ---------- */
function ligneLecture() {
  const n = K.montrees + (K.enCours ? 1 : 0), i = geo && souris ? Math.max(0, Math.min(n - 1, geo.i(souris.x))) : n - 1;
  const b = i >= 0 ? (i < K.montrees ? K.b[i] : K.enCours) : null;
  if (!b) { $("lecture").textContent = ""; return; }
  const quand = i >= K.montrees ? "Bougie en cours" : K.t && fini(K.t[i]) ? quandLong(K.t[i]) : i === K.n0 - 1 ? "Dernière bougie" : "Il y a " + pluriel(K.n0 - 1 - i, "bougie");
  $("lecture").replaceChildren(el("b", {}, quand), etroit() ? "  ferme à " + prix(b[3]) : "  ouvre " + prix(b[0]) + ", haut " + prix(b[1]) + ", bas " + prix(b[2]) + ", ferme " + prix(b[3]));
}
function bouger(d) {
  vue.decal = Math.max(0, Math.min(Math.max(0, K.n0 - vue.nb + 6), vue.decal + d));
  $("recaler").hidden = vue.decal < 1; dessinerBientot();
}
function zoomer(f) { vue.nb = Math.round(Math.max(24, Math.min(320, vue.nb * f))); bouger(0); }
const lieu = e => { const r = toile.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
let tire = null;
toile.addEventListener("pointerdown", e => { tire = { ...lieu(e), x0: lieu(e).x, loin: false }; if (e.pointerType === "mouse") toile.setPointerCapture(e.pointerId); });
toile.addEventListener("pointermove", e => {
  souris = lieu(e);
  if (tire) {
    if (Math.abs(souris.x - tire.x0) > 6) tire.loin = true;
    if (tire.loin && geo) { bouger((souris.x - tire.x) / geo.pas); tire.x = souris.x; toile.classList.add("tire"); }
  }
  ligneLecture(); dessinerBientot();
});
toile.addEventListener("pointerup", e => {
  const p = lieu(e);
  if (tire && !tire.loin && Math.abs(p.y - tire.y) < 8 && geo && p.x < geo.W && p.y < geo.sol) poserLigne(geo.prix(p.y));
  tire = null; toile.classList.remove("tire"); if (e.pointerType !== "mouse") souris = null; dessinerBientot();
});
const partir = () => { tire = null; souris = null; toile.classList.remove("tire"); ligneLecture(); dessinerBientot(); };
toile.addEventListener("pointercancel", partir);
toile.addEventListener("pointerleave", partir);
toile.addEventListener("wheel", e => { if (Math.abs(e.deltaX) > Math.abs(e.deltaY) && geo) { e.preventDefault(); bouger(-e.deltaX / geo.pas); } else if (e.ctrlKey) { e.preventDefault(); zoomer(e.deltaY > 0 ? 1.08 : 0.93); } }, { passive: false });
toile.addEventListener("keydown", e => {
  const f = { ArrowLeft: () => bouger(5), ArrowRight: () => bouger(-5), "+": () => zoomer(0.75), "-": () => zoomer(1.33) }[e.key];
  if (f) { e.preventDefault(); f(); }
});
$("moins").addEventListener("click", () => zoomer(1.4));
$("plus").addEventListener("click", () => zoomer(0.7));
$("recaler").addEventListener("click", () => bouger(-1e9));

function taille() {
  const c = $("cadre"), l = c.clientWidth, h = c.clientHeight;
  if (!l) return;
  const premier = !L, dpr = Math.min(2.5, devicePixelRatio || 1);
  L = l; H = h; toile.width = Math.round(l * dpr); toile.height = Math.round(h * dpr);
  if (premier) vue.nb = etroit() ? 60 : 120;
  dessiner(); ligneLecture();
}
couleurs();
toile.setAttribute("aria-label", "Graphique en bougies, avec le volume en bas");
$("aide-graphe").textContent = "Glisse pour remonter le temps. Les boutons − et + changent le nombre de bougies.";
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { couleurs(); dessinerBientot(); });
new ResizeObserver(taille).observe($("cadre"));
afficher(); taille(); cahier();
if (/^#[\w-]+$/.test(location.hash) && location.hash !== "#poste") faire(async () => {
  try { prendre(await demander("/api/essais/" + location.hash.slice(1)), true); } catch (e) { nouveau(); throw e; }
});
