const etat = { f: 0, i: 0, bot: "F", niveau: "simple", sans: new Set(), survol: null, epingle: null, pas: null, auto: false, lecture: false, vitesse: "6", suite: 0 };
let films = [], F = null;

const FAMILLES = { structure: "Structure", tendance: "Tendance", niveau: "Niveaux", ligne: "Lignes", figure: "Figures", bougie: "Bougies",
  elan: "Élan", volatilite: "Volatilité", volume: "Volume", unites: "Unités", relatif: "Comparaison", autre: "Autres" };
const ETAPES = { tendance: "Tendance", structure: "Structure", niveaux: "Niveaux", figures: "Figures", bougies: "Bougies", elan: "Élan",
  volume: "Volume", unites: "Unités", preuves: "Preuves", confluence: "Confluence", decision: "Décision" };
/* Les trois bots. suit : ce qui décide pour lui, en quelques mots. */
const BOTS = {
  A: { nom: "Suiveur de tendance", court: "Suiveur", suit: "suit la moyenne de 200 jours", regle: "Il achète au-dessus de la moyenne de 200 jours, il vend en dessous. Il mise toute sa part." },
  E: { nom: "Prudent", court: "Prudent", suit: "suit la même moyenne, mise dosée", regle: "Il achète et vend comme le Suiveur de tendance. Il mise moins quand le marché s’agite." },
  F: { nom: "Trader graphique", court: "Trader", suit: "suit la lecture du graphique", regle: "Il achète quand le score atteint +0,25, il vend quand il retombe à 0. Il mise moins quand le marché s’agite." },
};
/* [titre, un bot, plusieurs bots] : le vrai bot, puis le rejeu, ce que ses règles auraient fait. */
const ACTIONS = {
  acheter: [["Achète", "achète", "achètent"], ["Aurait acheté", "aurait acheté", "auraient acheté"]], garder: [["Garde", "garde", "gardent"], ["Aurait gardé", "aurait gardé", "auraient gardé"]],
  alleger: [["Vend une partie", "vend une partie", "vendent une partie"], ["Aurait vendu une partie", "aurait vendu une partie", "auraient vendu une partie"]],
  vendre: [["Vend tout", "vend tout", "vendent tout"], ["Aurait tout vendu", "aurait tout vendu", "auraient tout vendu"]], attendre: [["Attend", "attend", "attendent"], ["Aurait attendu", "aurait attendu", "auraient attendu"]] };
const faire = (d, forme = 0) => ACTIONS[d?.action]?.[d.reel || F.film.exemple ? 0 : 1][forme];
const ORDRES = [{ acheter: "Achat", renforcer: "Renfort", vendre: "Vente", alleger: "Allègement" }, { acheter: "Achat rejoué", renforcer: "Rejeu : monte à", vendre: "Vente rejouée", alleger: "Rejeu : réduit à" }];
const STATUTS = { en_formation: "en formation", confirmee: "confirmé", atteinte: "objectif atteint", annulee: "annulé", expiree: "expiré" };
const VERDICTS = { utile: ["Prouvé", "Cet indice a fait mieux que d’habitude sur le passé."], neutre: ["Pas prouvé", "Pour l’instant, il ne fait pas mieux que d’habitude."],
  trompeur: ["Trompeur", "Le cours a souvent fait l’inverse de ce qu’il annonce."], trop_peu: ["Trop rare pour juger", "Il y a trop peu de cas pour conclure."] };
const NIVEAUX = { calme: "calme", normal: "normal", "agité": "agité" };
const score = v => nombre(v, 2, true);

const puce = bot => el("i", { class: "puce " + bot.toLowerCase(), "aria-hidden": "true" });
/* ---------- Ce qui est montré et éclairé ---------- */
let tous = [], montres = [];
const etapeActive = () => etat.pas === null ? null : Noyau.etapes(F, etat.i)[etat.pas] ?? null;

function lumiere() {
  const id = etat.survol ?? etat.epingle;
  if (id) return { ids: new Set([id]), etape: null, seul: id };
  const e = etapeActive();
  if (!e || e.etape === "decision") return null;
  return { ids: new Set(e.observations), etape: e.etape };
}

/* ---------- La parole du bot ---------- */
/* « Les trois bots attendent. » ou « Prudent garde. Suiveur et Trader attendent. » */
function resumeBots(i) {
  const groupes = new Map();
  for (const bot of Noyau.BOTS) {
    const d = Noyau.decision(F, i, bot), cle = faire(d, 1);
    if (cle) groupes.set(cle, [...groupes.get(cle) ?? [], [bot, d]]);
  }
  const phrases = [...groupes.values()].map(g => (g.length === 3 ? "Les trois bots" : g.map(([b]) => BOTS[b].court).join(" et ")) + " " + faire(g[0][1], g.length > 1 ? 2 : 1) + ".");
  return phrases.join(" ") || null;
}

function parole() {
  const i = etat.i, j = F.jours[i], e = etapeActive(), quand = date(F.t[i], { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  let haut = [F.paire + ", " + quand], titre, bas = [];
  if (etat.suite) {
    const s = Noyau.suite(F, i, etat.suite);
    haut = ["Ce qui s’est vraiment passé après le " + date(F.t[i])];
    titre = s.variation === null ? "Rien encore : c’est le dernier jour connu."
      : !s.complet ? "Il est trop tôt : les " + s.horizon + " jours ne sont pas finis."
      : s.horizon + " jours plus tard, le cours avait " + (s.variation >= 0 ? "monté" : "baissé") + " de " + pct(Math.abs(s.variation), 1) + ".";
    if (s.complet && s.dedans !== null) bas.push(s.dedans ? "Il a fini dans la partie foncée de l’éventail. " : "Il a fini hors de la partie foncée de l’éventail : cela arrive environ 1 fois sur 3. ");
    if (s.complet) bas.push("Un seul cas ne prouve rien.");
    const sorts = s.sorts.filter(o => o.statut !== "expiree");
    if (sorts.length) bas.push(" Ensuite, " + sorts.slice(0, 2).map(o => "«\u00a0" + o.nom + "\u00a0»\u00a0: " + (STATUTS[o.statut] ?? o.statut) + " le " + date(o.t, { day: "numeric", month: "long" })).join(" ; ") + ".");
  } else if (e) {
    haut = ["Étape " + (etat.pas + 1) + " sur " + Noyau.etapes(F, i).length + ". ", phrase(e.question)];
    const [debut, reste] = couper(e.reponse);
    titre = debut || "Rien à signaler.";
    const contexte = { tendance: "phase", structure: "structure" }[e.etape];
    if (e.pese) bas = [el("b", { class: camp(e.sens) }, fleche(e.sens) + " Compte " + score(e.sens * e.pese) + " vers la " + camp(e.sens) + ".")];
    else if (e.etape === "decision") bas = [resumeBots(i) ?? ""];
    else if (!Noyau.RESUMES.has(e.etape)) bas = ["Ne penche d’aucun côté ce jour-là."];
    else if (e.etape === "preuves") bas = ["Trader graphique suit quand même sa lecture. C’est un essai, avec de l’argent fictif."];
    else if (e.etape === "confluence") bas = ["Score du jour : ", el("b", {}, score(Noyau.lecture(F, i)?.score ?? 0)), ". Trader graphique achète à partir de +0,25."];
    if (contexte && j.contexte?.[contexte]) bas.push(" " + phrase(j.contexte[contexte]));
    if (reste) bas.unshift(reste + " ");
  } else if (!j) {
    titre = F.jours.some(Boolean) && i < F.jours.findIndex(Boolean) ? "Le bot n’avait pas encore commencé à lire." : "Le bot n’a rien noté ce jour-là.";
    bas = ["Le graphique montre seulement les cours. Avance dans le temps pour voir le bot raisonner."];
    if (!F.jours.some(Boolean)) bas = ["Ce graphique n’a pas encore été lu par le bot."];
  } else {
    titre = resumeBots(i) ?? "Pas de décision notée ce jour-là.";
    const d = Noyau.decision(F, i, etat.bot);
    if (d?.raison) bas = [el("b", {}, BOTS[etat.bot].nom + " : "), phrase(d.raison)];
  }
  $("quand").replaceChildren(...haut);
  $("pensee").textContent = titre;
  $("raison").replaceChildren(...bas);
}

/* ---------- Les trois bots ---------- */
const mise = part => part === null ? "mise inconnue" : pct(part) + " investi";
const barreMise = part => el("span", { class: "barre", "aria-hidden": "true" }, el("span", { style: "width:" + Math.round((part ?? 0) * 100) + "%" }));
function listerBots() {
  $("bots").replaceChildren(...Noyau.BOTS.map(bot => {
    const d = Noyau.decision(F, etat.i, bot);
    const entree = el("input", { type: "radio", name: "bot", value: bot, onchange: () => { etat.bot = bot; rafraichir(); $("bots").querySelector('[value="' + bot + '"]').focus(); } });
    entree.checked = bot === etat.bot;
    return el("label", { class: "b-" + bot.toLowerCase() }, entree, el("span", { class: "cellule" },
      el("span", { class: "nom" }, puce(bot), el("span", { class: "long" }, BOTS[bot].nom), el("span", { class: "bref" }, BOTS[bot].court)),
      el("span", { class: "fait" }, el("b", {}, faire(d) ?? "Rien de noté"), d ? el("small", {}, " " + (d.part === null ? "" : pct(d.part))) : null),
      barreMise(d?.part), el("small", { class: "suit" }, BOTS[bot].suit)));
  }));
}

/* Où en est ce qui décide pour ce bot : la lecture pour F, l'écart à la moyenne pour A et E. */
function reperesBot(bot) {
  if (bot === "F") {
    const l = Noyau.lecture(F, etat.i);
    if (!l) return null;
    const x = v => 8 + (Math.max(-1, Math.min(1, v)) + 1) * 152;
    return el("svg", { class: "mesure", viewBox: "0 0 320 58", role: "img", "aria-label": "Score " + score(l.score) + " sur une échelle de −1 à +1. Achat à +0,25, vente à 0." },
      el("path", { class: "axe", d: "M8 30H312" }), el("path", { class: "norme", d: "M" + x(0) + " 20V40M" + x(0.25) + " 20V40" }),
      el("text", { x: x(0) - 4, y: 14, "text-anchor": "end" }, "vend à 0"), el("text", { x: x(0.25), y: 14 }, "achète à +0,25"),
      el("circle", { class: "ici f", cx: x(l.score), cy: 30, r: 7 }), el("text", { x: 8, y: 56 }, "−1"), el("text", { x: 312, y: 56, "text-anchor": "end" }, "+1"));
  }
  const m = F.courbes.moyenne_200?.[etat.i];
  if (!fini(m)) return null;
  const e = F.c[etat.i] / m - 1;
  return el("svg", { class: "mesure", viewBox: "0 0 320 58", role: "img", "aria-label": "Le cours est " + pct(Math.abs(e)) + (e >= 0 ? " au-dessus" : " en dessous") + " de sa moyenne de 200 jours." },
    el("path", { class: "axe", d: "M8 30H312" }), el("path", { class: "norme", d: "M160 20V40" }), el("text", { x: 160, y: 14, "text-anchor": "middle" }, "sa moyenne"),
    el("circle", { class: "ici " + bot.toLowerCase(), cx: 160 + Math.max(-0.5, Math.min(0.5, e)) * 304, cy: 30, r: 7 }),
    el("text", { x: 8, y: 56 }, "50 % en dessous"), el("text", { x: 312, y: 56, "text-anchor": "end" }, "50 % au-dessus"));
}
function equipe() {
  $("equipe").replaceChildren(...Noyau.BOTS.map(bot => {
    const d = Noyau.decision(F, etat.i, bot);
    return el("article", {}, el("h3", {}, puce(bot), BOTS[bot].nom), el("p", { class: "regle" }, BOTS[bot].regle),
      el("p", { class: "fort" }, faire(d) ?? "Rien de noté", d ? el("span", {}, ", " + (d.reel && Math.abs(d.tenue - d.part) > 0.005 ? "de " + pct(d.tenue) + " à " + pct(d.part) : mise(d.part))) : null), barreMise(d?.part),
      d && !F.film.exemple ? el("p", { class: "mode" }, d.reel ? "Vrai bot. Il tient " + pct(d.tenue ?? 0) + " à cette clôture, d’après sa base." : "Rejeu : le vrai bot n’existait pas encore.") : null,
      ...Noyau.liste(d?.ordres).map(o => el("p", {}, ORDRES[0][o.action] + " ce jour-là, à " + prix(o.prix) + (o.raison ? " : " + o.raison : "") + ".")),
      d?.rejeu ? el("p", {}, "Le rejeu, parti plus tôt, dit autre chose : il " + ACTIONS[d.rejeu.action][1][1] + ", " + mise(d.rejeu.part_investie) + ". C’est le vrai bot qui est montré.") : null,
      d?.raison ? el("p", {}, phrase(d.raison)) : null, reperesBot(bot),
      d?.change.length ? el("p", { class: "sinon" }, el("b", {}, "Il changerait d’avis si : "), d.change.map(x => phrase(x).replace(/\.$/, "").replace(/^./, c => c.toLowerCase())).join(" ; ") + ".") : null);
  }));
}

/* ---------- Ce que vaut ce jour : rejeu ou réel, données fraîches ou non ---------- */
const donneesFilm = () => F.film.donnees ?? {};
/* Le jour où le modèle a cessé d'apprendre, s'il est passé au jour i. */
function modelePerime(i) { const t = Noyau.ms(donneesFilm().modele_jusqu_au); return fini(t) && F.t[i] >= t ? t : null; }
const enumerer = noms => noms.length > 1 ? noms.slice(0, -1).join(", ") + " et " + noms.at(-1) : noms[0];
function bandeau() {
  const d = donneesFilm(), prudence = " Le bot peut se tromper. Ceci n’est pas un conseil.";
  const reels = Noyau.BOTS.filter(b => Noyau.decision(F, etat.i, b)?.reel), departs = Noyau.BOTS.filter(b => d.departs_reels?.[b]);
  const rejeu = "ce que les règles auraient fait depuis le " + (d.rejeu_depuis ? date(Noyau.ms(d.rejeu_depuis)) : "début") + ".";
  const [titre, texte] = F.film.exemple ? ["Version d’essai, argent fictif.", " Les cours et les indices sont vrais. Les phrases sont provisoires."]
    : !reels.length ? ["Rejeu, argent fictif.", " Ce jour-là, aucun des trois bots ne tournait. La page montre " + rejeu + prudence]
    : reels.length < 3 ? ["Rejeu et réel, argent fictif.", " Vrai bot ce jour-là : " + enumerer(reels.map(b => BOTS[b].nom)) + ". Pour les autres, " + rejeu + prudence]
    : ["Vrais bots, argent fictif.", " Ce jour-là, la page montre ce que chaque bot tient vraiment. Avant leur départ : un rejeu." + prudence];
  $("avis").replaceChildren(el("strong", {}, titre), texte);
  const alertes = [];
  if (d.fraiches === false) alertes.push("Bougies hors ligne depuis le " + instant(d.telechargees_le) + ". Dernière bougie lue : " + date(Noyau.ms(d.derniere_bougie)) + ".");
  if (modelePerime(etat.i)) alertes.push("Modèle de prévision périmé : il n’apprend plus depuis le " + date(modelePerime(etat.i)) + ". Les bots ne s’en servent pas.");
  if (d.bases_illisibles?.length) alertes.push("Base illisible : " + enumerer(d.bases_illisibles.map(b => BOTS[b]?.nom ?? b)) + ". La page montre seulement son rejeu.");
  $("alertes").replaceChildren(...alertes.map(a => el("p", {}, a)));
  $("departs").textContent = departs.length ? "Vrais départs, heure de Paris : " + departs.map(b => BOTS[b].nom + " le " + instant(d.departs_reels[b])).join(" ; ") + "." : "";
}

/* ---------- Les deux lectures, jamais mélangées ---------- */
function deuxLectures() {
  const i = etat.i, l = Noyau.lecture(F, i), p = F.jours[i]?.prevision, m = F.jours[i]?.mouvement;
  const sens = { hausse: 1, baisse: -1 }[l?.avis] ?? 0, mots = { hausse: "Plutôt la hausse", baisse: "Plutôt la baisse", partage: "Pas de camp net" };
  $("verdict-lecture").replaceChildren(...(l ? [...(sens ? [signe(sens), " "] : []), (mots[l.avis] ?? "Lecture du jour") + " : " + score(l.score)] : ["Pas de lecture ce jour-là"]));
  $("qui-suggere").replaceChildren("Score de −1 à +1. Décide seulement pour ", puce("F"), "Trader.");
  const ligne = (titre, fait, ...textes) => el("div", {}, el("dt", {}, titre), el("dd", {}, el("b", {}, fait), ...textes.filter(Boolean).map(t => el("span", {}, ...[t].flat()))));
  const perime = modelePerime(i);
  $("prouve").replaceChildren(
    ...(perime ? [ligne("Modèle", "Périmé depuis le " + date(perime), "Il n’apprend plus rien. Ces chiffres vieillissent.")] : []),
    !fini(p?.proba_hausse) ? ligne("Le sens", "Pas de prévision ce jour-là", "Aucun bot ne s’en sert.")
      : ligne("Le sens", p.bat_la_normale ? "Un peu mieux que d’habitude" : "Personne ne sait",
        Math.round(p.proba_hausse * 100) + " chances sur 100 de monter" + (fini(p.normale) ? ", " + Math.round(p.normale * 100) + " d’habitude" : "") + ". Aucun bot ne s’en sert."),
    !fini(m?.pct) ? ligne("La force", "Pas de prévision ce jour-là")
      : ligne("La force", "Mouvement attendu : " + (NIVEAUX[m.niveau] ? NIVEAUX[m.niveau] + ", " : "") + "±\u00a0" + nombre(m.pct, 1) + " %",
        "En " + (m.horizon_jours ?? 10) + " jours" + (fini(m.annee_pct) ? ". D’habitude, sur un an : ±\u00a0" + nombre(m.annee_pct, 1) + " %." : "."),
        ["Quand le marché s’agite, ", puce("E"), "Prudent et ", puce("F"), "Trader misent moins."]));
}

/* ---------- La balance ---------- */
let posees = new Set();
function dessinerBalance() {
  const fin = etat.pas === null ? Infinity : etat.pas + 1;
  const b = Noyau.balance(F, etat.i, fin), l = lumiere();
  /* Quatre pierres par camp au plus : les plus légères se regroupent, pour que la taille dise encore le poids. */
  const pierres = [1, -1].flatMap(sens => {
    const siennes = b.pierres.filter(p => p.sens === sens);
    if (siennes.length <= 4) return siennes;
    const lourdes = new Set([...siennes].sort((p, q) => Number(q.etape === l?.etape) - Number(p.etape === l?.etape) || q.pese - p.pese).slice(0, 3));
    const reste = siennes.filter(p => !lourdes.has(p));
    return [...siennes.filter(p => lourdes.has(p)), { famille: "reste", nom: reste.length + " autres", sens, pese: reste.reduce((t, p) => t + p.pese, 0), familles: reste.map(p => p.famille) }];
  });
  const total = Math.max(...[1, -1].map(s => pierres.filter(p => p.sens === s).length));
  const place = 104 - total * 17, max = Math.max(b.hausse, b.baisse, 0.35);
  const seule = l?.seul && F.parId.get(l.seul)?.famille;
  const niveau = { "1": 108, "-1": 108 }, nouvelles = new Set();
  const tas = { "1": [], "-1": [] };
  for (const p of pierres) {
    const h = 17 + place * p.pese / max, x = p.sens > 0 ? 202 : 12;
    niveau[p.sens] -= h;
    const cle = p.famille + p.sens;
    nouvelles.add(cle);
    const la = l && (seule ? p.famille === seule || p.familles?.includes(seule) : l.etape === p.etape);
    tas[p.sens].push(el("g", { class: "pierre " + (p.sens > 0 ? "h" : "b") + (posees.has(cle) || etat.lecture ? "" : " tombe") + (la ? " la" : "") },
      el("rect", { x, y: niveau[p.sens], width: 126, height: h, rx: 5 }),
      el("text", { x: x + 9, y: niveau[p.sens] + h / 2 + 4.5 }, p.nom ?? FAMILLES[p.famille] ?? p.famille),
      el("text", { x: x + 117, y: niveau[p.sens] + h / 2 + 4.5, "text-anchor": "end" }, nombre(p.pese, 2))));
  }
  posees = nouvelles;
  $("pile-hausse").replaceChildren(...tas[1]);
  $("pile-baisse").replaceChildren(...tas[-1]);
  $("fleau").style.transform = "rotate(" + (6 * Math.max(-1, Math.min(1, b.penche / 0.5))).toFixed(2) + "deg)";
  $("balance").classList.toggle("eclaire-un", Boolean($("balance").querySelector(".la")));
  const texte = [["baisse", b.baisse], ["hausse", b.hausse]].map(([c, v]) => [c, v ? nombre(v, 2) : b.presque[c] ? "presque rien" : "rien"]);
  for (const [c, v] of texte) $("camp-" + c).replaceChildren(el("span", { class: c }, c === "hausse" ? "▲ Hausse" : "▼ Baisse"), " ", el("small", {}, v));
  $("balance").setAttribute("aria-label", "Balance. " + texte.map(([c, v]) => c + " : " + v).join(". "));
}

/* ---------- Les indices ---------- */

function phrasePreuve(p) {
  if (!p) return "Pas encore vérifié";
  return (VERDICTS[p.verdict]?.[0] ?? "Sans verdict") + (p.n ? ", vu " + nombre(p.n) + " fois" : "");
}

/* Une mesure sur un axe : la fourchette, l'habitude, le point. */
function mesure({ v, normale, bas, haut, min, max, texte, nom }) {
  const x = w => 8 + (Math.max(min, Math.min(max, w)) - min) / (max - min) * 304;
  const colle = fini(normale) && (x(normale) > 250 ? "end" : x(normale) < 60 ? "start" : "middle");
  return el("svg", { class: "mesure", viewBox: "0 0 320 62", role: "img", "aria-label": nom + " " + texte(v) + (fini(normale) ? ", d’habitude " + texte(normale) : "") + (fini(bas) && fini(haut) ? ", sans doute entre " + texte(bas) + " et " + texte(haut) : "") },
    el("path", { class: "axe", d: "M8 32H312" }),
    fini(bas) && fini(haut) ? el("path", { class: "plage", d: "M" + x(bas) + " 32H" + x(haut) }) : null,
    fini(normale) ? el("path", { class: "norme", d: "M" + x(normale) + " 20V44" }) : null,
    fini(normale) ? el("text", { x: x(normale), y: 13, "text-anchor": colle }, "d’habitude " + texte(normale)) : null,
    el("circle", { class: "ici", cx: x(v), cy: 32, r: 7 }),
    el("text", { x: 8, y: 59 }, texte(min)), el("text", { x: 312, y: 59, "text-anchor": "end" }, texte(max)));
}
/* Une part de hausses : l'axe reste autour de la moitié, pour ne pas grossir un petit écart. */
function mesurePart(v, normale, bas, haut, nom) {
  const vals = [v, normale, bas, haut].filter(fini), arrondi = (f, w) => f(w * 10 - (f === Math.ceil ? 1e-9 : -1e-9)) / 10;
  return mesure({ v, normale, bas, haut, nom, texte: pct, min: Math.max(0, Math.min(0.3, ...vals.map(w => arrondi(Math.floor, w)))), max: Math.min(1, Math.max(0.7, ...vals.map(w => arrondi(Math.ceil, w)))) });
}

function detail(o) {
  const connu = TYPES.some(t => t[0] === o.type), p = o.preuve, fin = Noyau.limite(F, o, etat.i), vu = o.vu ?? F.t[etat.i];
  const prixUtiles = [["Confirmé si le cours passe", o.declencheur], ["Il vise", o.objectif], [Noyau.quandFaux(o), fin]].filter(([, v]) => fini(v)).map(([t, v]) => t + " " + prix(v));
  return el("div", { class: "detail" },
    o.constat ? el("p", {}, vu < F.t[etat.i] ? "Le " + date(vu, { day: "numeric", month: "short" }) + "\u00a0: " : "", o.constat) : null,
    prixUtiles.length ? el("p", {}, prixUtiles.join(". ") + ".") : null,
    p && fini(p.hausse_pct) && p.n ? el("p", {}, "Sur le passé, le cours a monté " + pct(p.hausse_pct) + " du temps dans les " + (p.horizon_jours ?? 10) + " jours après cet indice" + (fini(p.normale_pct) ? ", contre " + pct(p.normale_pct) + " d’habitude" : "") + ". " + (VERDICTS[p.verdict]?.[1] ?? "")) : null,
    p && fini(p.hausse_pct) && p.n ? mesurePart(p.hausse_pct, p.normale_pct, ...(Array.isArray(p.ic) && fini(p.normale_pct) ? p.ic.map(v => fini(v) ? p.normale_pct + v : null) : [null, null]), "Hausses après cet indice :") : null,
    el("p", {}, "Vu depuis le " + date(vu) + ". ", connu ? el("a", { href: "#mot-" + o.type, onclick: () => { const f = $("famille-" + o.famille); if (f) { f.open = true; remplir(f); } } }, "C’est quoi ?") : null));
}

/* L'âge d'un indice : son nom dit ce qui est arrivé ce jour-là, pas forcément l'état d'aujourd'hui. */
function age(o) {
  const n = Math.round((F.t[etat.i] - (o.etapes.find(e => e.statut === "confirmee" && e.t <= F.t[etat.i])?.t ?? o.vu)) / 864e5);
  return n < 1 ? "Ce jour-là. " : n === 1 ? "La veille. " : "Il y a " + n + " jours. ";
}
function ligneIndice(o) {
  const ouvert = etat.epingle === o.id;
  return el("li", { class: "indice", "data-id": o.id, onpointerenter: e => e.pointerType === "mouse" && survoler(o.id), onpointerleave: e => e.pointerType === "mouse" && survoler(null) },
    el("button", { type: "button", "aria-expanded": String(ouvert), onclick: () => epingler(o.id) },
      figurine(o.type, o.sens),
      el("span", { class: "nom" }, o.nom),
      el("span", { class: "pese " + camp(o.sens) }, o.poids >= 0.005 ? score(o.sens * o.poids) : ""),
      el("span", { class: "preuve" }, age(o) + (o.statut === "en_formation" ? "En formation, ne compte pas encore. " : "") + phrasePreuve(o.preuve))),
    ouvert ? detail(o) : null);
}

function listerIndices() {
  tous = Noyau.indices(F, etat.i);
  const forts = Noyau.essentiels(tous);
  choix("niveaux", etat.niveau, [["simple", "L’essentiel"], ["complet", "Tout voir (" + tous.length + ")"]], v => { etat.niveau = v; etat.epingle = null; rafraichir(); });
  $("niveaux").hidden = tous.length === 0;
  montres = etat.niveau === "simple" ? forts : tous.filter(o => !etat.sans.has(o.famille));
  if (etat.epingle && !montres.some(o => o.id === etat.epingle)) etat.epingle = null;
  const presentes = [...new Set(tous.map(o => o.famille))].sort((a, b) => Object.keys(FAMILLES).indexOf(a) - Object.keys(FAMILLES).indexOf(b));
  $("familles").hidden = etat.niveau === "simple" || presentes.length < 2;
  $("familles").replaceChildren(...presentes.map(f => el("button", { type: "button", "aria-pressed": String(!etat.sans.has(f)), "data-f": f, onclick: () => {
    etat.sans.has(f) ? etat.sans.delete(f) : etat.sans.add(f); rafraichir(); $("familles").querySelector('[data-f="' + f + '"]')?.focus(); } },
    (FAMILLES[f] ?? f) + " " + tous.filter(o => o.famille === f).length)));
  const groupes = [[-1, "Pour la baisse"], [1, "Pour la hausse"], [0, "Sans direction"]].sort((a, b) => {
    const poids = s => montres.filter(o => o.sens === s).reduce((t, o) => t + o.poids, 0);
    return a[0] === 0 ? 1 : b[0] === 0 ? -1 : poids(b[0]) - poids(a[0]);
  }).map(([s, titre]) => [s, titre, montres.filter(o => o.sens === s)]).filter(([, , l]) => l.length);
  $("indices").replaceChildren(
    ...groupes.flatMap(([s, titre, l]) => [el("p", { class: "camp " + camp(s) }, s ? fleche(s) + " " : "", titre), el("ul", {}, ...l.map(ligneIndice))]),
    ...(montres.length ? [el("p", { class: "note" }, notePreuves())]
      : [el("p", { class: "vide" }, tous.length ? "Toutes les familles sont masquées." : "Il ne remarque rien de spécial ce jour-là.")]));
}

function notePreuves() {
  const a = Noyau.arrete(F, etat.i), comptes = tous.filter(o => o.poids > 0), prouves = comptes.filter(o => o.preuve?.verdict === "utile").length;
  if (!a) return "Aucune étude n’existait encore à cette date.";
  return (prouves ? pluriel(prouves, "indice") + " sur " + comptes.length + (prouves > 1 ? " ont" : " a") + " fait ses preuves" : "Aucun de ces indices n’est prouvé") + ", d’après l’étude connue ce jour-là, arrêtée le " + date(a.t) + ".";
}

function listerEtapes() {
  $("bloc-indices").hidden = etat.pas !== null;
  $("bloc-etapes").hidden = etat.pas === null;
  if (etat.pas === null) { $("etapes").replaceChildren(); return; }
  $("etapes").replaceChildren(...Noyau.etapes(F, etat.i).map((e, k) => el("li", {}, el("button", {
    type: "button", class: k > etat.pas ? "plus-tard" : k === etat.pas ? "ici" : "", "aria-current": k === etat.pas ? "step" : null, onclick: () => allerEtape(k, false) },
    k > etat.pas ? el("span", { class: "fleche" }, "•") : signe(e.sens), el("b", {}, ETAPES[e.etape] ?? e.etape), el("span", {}, couper(e.reponse)[0] || "Rien à signaler.")))));
}

/* ---------- L'avenir ---------- */
function avenir() {
  const j = F.jours[etat.i], p = j?.prevision, m = j?.mouvement;
  if (fini(p?.proba_hausse)) {
    const [a, z] = Array.isArray(p.intervalle) ? p.intervalle : [];
    $("prevision").replaceChildren(
      el("p", { class: "fort" }, p.bat_la_normale ? "La prévision fait un peu mieux que d’habitude." : "Personne ne sait s’il va monter ou baisser."),
      mesurePart(p.proba_hausse, p.normale, a, z, "Probabilité de hausse"),
      el("p", {}, Math.round(p.proba_hausse * 100) + " chances sur 100 que le cours soit plus haut dans " + (p.horizon_jours ?? 10) + " jours." + (fini(p.normale) ? " D’habitude : " + Math.round(p.normale * 100) + "." : "")),
      el("p", {}, p.bat_la_normale ? "Ce n’est pas une certitude." : "Testée sur des années de cours, cette prévision ne fait pas mieux que l’habitude. Les bots ne s’en servent pas."));
  } else $("prevision").replaceChildren(el("p", { class: "vide" }, "Pas de prévision ce jour-là."));
  const e = Noyau.eventail(F, etat.i);
  if (e) {
    const [a, z] = Array.isArray(m.intervalle_pct) ? m.intervalle_pct : [], max = Math.max(20, ...[m.pct, m.annee_pct, z].filter(fini).map(v => Math.ceil(v / 10) * 10));
    $("force").replaceChildren(
      el("p", { class: "fort" }, "Mouvement attendu" + (NIVEAUX[m.niveau] ? " : " + NIVEAUX[m.niveau] : "") + ", environ ±\u00a0" + nombre(m.pct, 1) + " % en " + e.horizon + " jours."),
      mesure({ v: m.pct, normale: m.annee_pct, bas: a, haut: z, min: 0, max, texte: v => nombre(v, v % 1 ? 1 : 0) + " %", nom: "Force attendue :" }),
      el("p", {}, "Environ 2 fois sur 3, le cours finit entre " + prix(e.bas) + " et " + prix(e.haut) + "."),
      el("p", {}, "D’habitude : le milieu de la dernière année. C’est ce que le bot prévoit le mieux. Mais un grand choc reste possible, et la force ne dit pas le sens."));
  } else $("force").replaceChildren(el("p", { class: "vide" }, "Pas de prévision ce jour-là."));
  const sc = Noyau.liste(j?.scenarios);
  $("scenarios").replaceChildren(...(sc.length ? sc.map((s, k) => el("div", { class: "scenario", "data-k": k, onpointerenter: () => viserScenario(k), onpointerleave: () => viserScenario(null) },
    signe(Math.sign(s.sens ?? 0)), el("p", {}, el("b", {}, "Si " + (s.si ?? "…") + ","), " alors " + phrase(s.alors ?? "…").replace(/^./, c => c.toLowerCase()))))
    : [el("p", { class: "vide" }, "Aucun scénario noté ce jour-là.")]));
}
let scenarioVise = null;
function viserScenario(k) {
  scenarioVise = k;
  for (const d of $("scenarios").children) d.classList.toggle("la", d.dataset.k === String(k));
  demander();
}

/* Le lexique complet, par famille. Les dessins d'une famille sont créés à son ouverture. */
function remplir(bloc) {
  const grille = bloc.querySelector(".fiches");
  if (grille.childElementCount) return;
  grille.append(...TYPES.filter(t => t[1] === bloc.dataset.f).map(([type, , nom, sens, texte]) => el("div", { class: "fiche", id: "mot-" + type }, figurine(type, sens),
    el("div", {}, el("h4", {}, nom, sens ? el("span", { class: camp(sens) }, " " + fleche(sens)) : null), el("p", {}, texte)))));
}
function lexique() {
  $("mots-methode").replaceChildren(...MOTS.map(([mot, sens]) => el("div", {}, el("dt", {}, mot), el("dd", {}, sens))));
  $("mots-aide").textContent = TYPES.length + " situations, rangées par famille. ▲ : lue comme un signe de hausse. ▼ : de baisse. Sans flèche : sans direction.";
  $("mots-familles").replaceChildren(...Object.keys(FAMILLES).filter(f => TYPES.some(t => t[1] === f)).map(f => {
    const bloc = el("details", { id: "famille-" + f, "data-f": f }, el("summary", {}, FAMILLES[f], el("small", {}, " " + TYPES.filter(t => t[1] === f).length)), el("div", { class: "fiches" }));
    bloc.addEventListener("toggle", () => remplir(bloc));
    return bloc;
  }));
}

/* ---------- Le graphique ---------- */
const toile = $("toile"), g = toile.getContext("2d");
let L = 0, H = 0, C = {}, prevu = 0, cibles = [], geo = null, souris = null;
const vue = { nb: 130, decal: 0, apres: 24, y0: null, y1: null, nbVu: null, apresVu: 0, decalVu: 0, montree: 0, trace: 1 };
let traceDebut = 0;

function couleurs() {
  const s = getComputedStyle(document.documentElement);
  C = Object.fromEntries(["fond", "feuille", "creux", "trait", "encre", "encre-2", "bot", "bot-voile", "bot-texte", "ref", "gain", "perte", "monte", "descend", "demain", "eventail", "bot-a", "bot-e", "bot-f"].map(k => [k, s.getPropertyValue("--" + k).trim()]));
}
const teinte = s => s > 0 ? C.gain : s < 0 ? C.perte : C["encre-2"];
const etroit = () => L < 560;
const couleurBot = () => C["bot-" + etat.bot.toLowerCase()];

/* Les courbes à montrer : la moyenne de 200 jours toujours, les autres quand un indice en parle. */
const COURBES_DE = [
  [/bollinger|expansion/, { bollinger_haut: "Bande de Bollinger", bollinger_bas: null }], [/supertrend/, { supertrend: "Supertrend" }],
  [/ichimoku_croisement/, { ichimoku_rapide: "Ligne rapide", ichimoku_lente: "Ligne lente" }], [/ichimoku/, { ichimoku_nuage_a: "Nuage", ichimoku_nuage_b: null }],
  [/prix_echange/, { prix_plus_echange: "Prix le plus échangé" }], [/croisement_20|moyennes_alignees|(rebond|rejet)_moyenne/, { moyenne_20: "Moyenne 20 jours", moyenne_50: "Moyenne 50 jours" }],
  [/croisement_(dore|mort)/, { moyenne_50: "Moyenne 50 jours" }],
];
/* Le bas du graphique : le volume, ou l'instrument dont parle l'indice éclairé. bandes : zone teintée, base : ligne. */
const INSTRUMENTS = [
  { motif: /^stochastique/, series: ["stochastique_k", "stochastique_d"], min: 0, max: 100, bandes: [20, 80], titre: "Stochastique : au-dessus de la bande, monté vite ; en dessous, tombé vite" },
  { motif: /^macd/, series: ["macd", "macd_signal"], base: 0, titre: "MACD (trait plein) et sa ligne de signal. Pointillés : zéro" },
  { motif: /^adx/, series: ["adx"], min: 0, base: 25, titre: "ADX : au-dessus des pointillés, la tendance est forte" },
  { motif: /^obv/, series: ["obv"], titre: "OBV : le volume des hausses, moins celui des baisses" },
  { motif: /relati/, series: ["ratio_btc"], titre: "Cours divisé par celui du Bitcoin" },
  { motif: /^rsi|^divergence/, series: ["rsi"], min: 0, max: 100, bandes: [30, 70], titre: "RSI : au-dessus de la bande, monté vite ; en dessous, tombé vite" },
];
function courbesUtiles(l) {
  const vues = { moyenne_200: "Moyenne 200 jours" };
  for (const id of l?.ids ?? []) for (const [motif, noms] of COURBES_DE) if (motif.test(F.parId.get(id)?.type)) Object.assign(vues, noms);
  return Object.entries(vues).filter(([k]) => Array.isArray(F.courbes?.[k])).map(([k, nom]) => ({ k, nom, v: F.courbes[k] }));
}
function instrument(l) {
  const type = l?.seul ? F.parId.get(l.seul)?.type : null;
  const m = INSTRUMENTS.find(m => type ? m.motif.test(type) : l?.etape === "elan" && m.series[0] === "rsi");
  return m && Array.isArray(F.courbes?.[m.series[0]]) ? m : null;
}
function demander() { prevu ||= requestAnimationFrame(t => { prevu = 0; dessiner(t); }); }
const glisse = (a, b) => calme.matches || Math.abs(b - a) < 0.004 * Math.max(1, Math.abs(b)) ? b : a + (b - a) * 0.24;

function dessiner(maintenant = performance.now()) {
  if (!F || !L) return;
  const i = etat.i, l = lumiere(), axe = etroit() ? 54 : 70;
  /* Une forme éclairée plus ancienne que la fenêtre : on élargit pour la voir en entier. */
  let nb = vue.nb;
  if (l && (etat.epingle || l.etape)) {
    const debuts = [...l.ids].map(id => F.parId.get(id)).filter(o => o && Noyau.connue(F, o, i)).map(o => i - Noyau.position(F, Noyau.ms(o.debut ?? o.vu_le) || o.vu));
    nb = Math.max(nb, Math.min(420, Math.max(0, ...debuts) + 12));
  }
  const apres = etat.suite ? Math.max(etat.suite + 4, nb * 0.2) : nb * (etroit() ? 0.24 : 0.22);
  vue.nbVu = vue.nbVu === null ? nb : glisse(vue.nbVu, nb);
  vue.apresVu = glisse(vue.apresVu || apres, apres);
  vue.decalVu = glisse(vue.decalVu, vue.decal);
  vue.montree = etat.suite ? Math.min(etat.suite, calme.matches ? etat.suite : vue.montree + 0.7) : 0;
  vue.trace = calme.matches ? 1 : Math.min(1, (maintenant - traceDebut) / 650);
  const W = L - axe, pas = W / (vue.nbVu + vue.apresVu), base = i - vue.decalVu - vue.nbVu + 0.5;
  const x = j => (j - base) * pas, xi = px => px / pas + base;
  const de = Math.max(0, Math.floor(base)), a = Math.min(Math.ceil(base + W / pas), F.n - 1);
  const S = Noyau.scene(F, i, { de, ids: new Set([...montres.map(o => o.id), ...(l?.ids ?? [])]), eclaires: l?.ids ?? null, suite: Math.floor(vue.montree), bot: etat.bot });
  const fin = Math.min(a, S.fin), bas = H - 24, pied = 62, hautVol = bas - pied, HP = hautVol - 10;

  /* Échelle des prix */
  let min = Infinity, max = -Infinity;
  for (let j = de; j <= fin; j++) { if (F.b[j] < min) min = F.b[j]; if (F.h[j] > max) max = F.h[j]; }
  if (!(max >= min)) { min = F.b[Math.min(i, F.n - 1)]; max = F.h[Math.min(i, F.n - 1)]; }
  const hauteur = Math.max(max - min, max * 0.01), m0 = min - hauteur * 0.3, m1 = max + hauteur * 0.3;
  const garder = v => { if (fini(v) && v >= m0 && v <= m1) { min = Math.min(min, v); max = Math.max(max, v); } };
  for (const s of S.scenarios) { garder(s.niveau); garder(s.objectif); }
  for (const t of [...S.traits.filter(t => l?.ids.has(t.id)), ...S.reperes]) t.points.forEach(p => garder(p[1]));
  const lignes = courbesUtiles(l), ev = S.eventail;
  for (const { v } of lignes) garder(v[Math.min(i, fin)]);
  if (ev && !l) { max = Math.max(max, ev.bord(ev.horizon, 2)); min = Math.min(min, ev.bord(ev.horizon, -2)); }
  const marge = (max - min) * 0.09, y0 = min - marge, y1 = max + marge * 1.4;
  const doux = vue.y0 !== null && !calme.matches;
  vue.y0 = doux ? vue.y0 + (y0 - vue.y0) * 0.26 : y0;
  vue.y1 = doux ? vue.y1 + (y1 - vue.y1) * 0.26 : y1;
  const y = v => 8 + (vue.y1 - v) / (vue.y1 - vue.y0) * (HP - 8);
  const bouge = Math.abs(vue.y0 - y0) + Math.abs(vue.y1 - y1) > (y1 - y0) * 0.002;
  if (!bouge) { vue.y0 = y0; vue.y1 = y1; }
  geo = { x, xi, y, pas, W, HP, hautVol, bas, fin, de };

  const dpr = toile.width / L;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, L, H);
  g.font = "12.5px system-ui, -apple-system, 'Segoe UI', sans-serif";
  g.lineJoin = g.lineCap = "round";
  g.textBaseline = "middle";

  /* Demain : une zone vide, teintée */
  const mots = [];
  const xt = x(i + 0.5);
  if (xt < W) {
    g.fillStyle = C.demain; g.fillRect(xt, 0, W - xt, bas);
    mots.push({ x: xt + 5, y: 15, texte: etat.suite ? "La suite" : "Demain ?", s: 0, demain: true, premier: true, court: true });
    const pc = F.jours[i]?.mouvement?.pct;
    if (S.eventail && !etat.suite) for (const t of ["±\u00a0" + nombre(pc, 1) + " % en " + S.eventail.horizon + " jours", "±\u00a0" + nombre(pc, 1) + " %"]) if (g.measureText(t).width < W - xt - 12) { mots.push({ x: xt + 5, y: 33, texte: t, s: 0, demain: true, premier: true, court: true }); break; }
  }

  /* Grille */
  g.strokeStyle = C.trait; g.lineWidth = 1; g.fillStyle = C["encre-2"];
  const pris = [];
  const pastille = (v, texte, fond, encre) => {
    const yy = Math.min(HP - 2, Math.max(12, y(v)));
    if (pris.some(q => Math.abs(q - yy) < 19)) return;
    pris.push(yy);
    g.fillStyle = fond; g.beginPath(); g.roundRect(W + 3, yy - 9.5, axe - 5, 19, 4); g.fill();
    g.fillStyle = encre; g.textAlign = "left"; g.fillText(texte, W + 8, yy + 0.5);
  };
  pastille(F.c[fin === S.fin && etat.suite ? fin : i], prix(F.c[fin === S.fin && etat.suite ? fin : i]), C.encre, C.feuille);
  for (const s of S.scenarios) if (fini(s.niveau) && s.niveau > vue.y0 && s.niveau < vue.y1) pastille(s.niveau, prix(s.niveau), teinte(s.sens), C.feuille);
  for (const v of Noyau.graduations(vue.y0, vue.y1, etroit() ? 5 : 8)) {
    const yy = y(v);
    if (yy < 8 || yy > HP) continue;
    g.globalAlpha = 0.6; g.beginPath(); g.moveTo(0, yy); g.lineTo(W, yy); g.stroke(); g.globalAlpha = 1;
    if (!pris.some(q => Math.abs(q - yy) < 17)) { g.fillStyle = C["encre-2"]; g.textAlign = "left"; g.fillText(prix(v), W + 8, yy); }
  }
  mois(x, de, Math.min(i, a), W, bas);

  g.save();
  g.beginPath(); g.rect(0, 0, W, bas); g.clip();

  /* Quand le bot choisi avait des cryptos : la hauteur de la bande dit combien. */
  g.fillStyle = couleurBot();
  for (const reel of [false, true]) { g.globalAlpha = reel || F.film.exemple ? 1 : 0.4; investi(g, de, Math.min(i, a), j => x(j - 0.5), HP + 11, part => Math.max(2, 9 * part), reel); }
  g.globalAlpha = 1;

  /* L'éventail : jusqu'où le cours peut aller, d'après la force prévue. */
  if (ev && !l) {
    g.fillStyle = C.eventail;
    for (const k of [2, 1]) {
      g.beginPath(); g.moveTo(x(i), y(F.c[i]));
      for (let n = 1; n <= 20; n++) g.lineTo(x(i + n / 20 * ev.horizon * ev.pas), y(ev.bord(n / 20 * ev.horizon, k)));
      for (let n = 20; n > 0; n--) g.lineTo(x(i + n / 20 * ev.horizon * ev.pas), y(ev.bord(n / 20 * ev.horizon, -k)));
      g.closePath(); g.fill();
    }
  }

  /* Zones sous les bougies, puis bougies, puis lignes */
  const fort = t => !l || l.ids.has(t.id) ? 1 : 0.16;
  for (const t of S.traits) if (t.forme === "zone") {
    const [[xa, pa], [xb, pb]] = t.points, X = x(Math.max(xa, de - 2) - 0.5), Y = y(Math.max(pa, pb)), k = l?.ids.has(t.id) ? vue.trace : 1;
    const w = (x(xb + 0.5) - X) * k, h = Math.max(3, y(Math.min(pa, pb)) - Y);
    g.fillStyle = g.strokeStyle = teinte(t.sens);
    g.globalAlpha = 0.17 * fort(t) * (l?.ids.has(t.id) ? 1.8 : 1); g.fillRect(X, Y, w, h);
    g.globalAlpha = 0.6 * fort(t); g.lineWidth = 1; g.strokeRect(X, Y, w, h); g.globalAlpha = 1;
  }
  bougies(S, l, x, y, pas, de, Math.min(fin, i), 1);
  if (fin > i) bougies(S, null, x, y, pas, i + 1, fin, 1);
  courbes(lignes, l, x, y, de, fin, W, mots);
  volume(l, x, pas, de, fin, bas, pied, W);

  /* Le trait du jour */
  g.strokeStyle = C["encre-2"]; g.lineWidth = 1; g.setLineDash([2, 4]);
  g.beginPath(); g.moveTo(xt, 0); g.lineTo(xt, bas); g.stroke(); g.setLineDash([]);

  /* Le vrai départ du bot choisi : avant ce trait, un rejeu. */
  if (S.depart !== null && x(S.depart + 0.5) > 0) {
    const X = x(S.depart + 0.5);
    g.strokeStyle = couleurBot(); g.lineWidth = 2; g.beginPath(); g.moveTo(X, 0); g.lineTo(X, HP + 11); g.stroke();
    mots.push({ x: X - 5, y: HP - 12, texte: "Début réel", s: null, bot: C.encre, droite: true, premier: true });
  }

  if (!l || etapeActive()?.etape === "decision") scenarios(S, x, y, W, i, mots);
  cibles = [];
  for (const p of S.periodes) {
    const o = F.parId.get(p.id);
    if (o.famille !== "bougie" && S.traits.some(t => t.id === p.id)) continue;
    if (o.famille === "tendance" && lignes.length > 1) continue; /* la moyenne elle-même s'éclaire */
    /* Pas de dessin fourni, ou une simple bougie : on entoure les jours concernés. */
    let hh = -Infinity, bb = Infinity;
    const court = p.a - p.de < 12, d0 = Math.floor(court ? p.de : p.a);
    for (let j = d0; j <= p.a; j++) { hh = Math.max(hh, F.h[j]); bb = Math.min(bb, F.b[j]); }
    const X = x(d0 - 0.75), Y = y(hh) - 7, w = x(p.a + 0.75) - X;
    g.strokeStyle = C.bot; g.lineWidth = 2; g.beginPath(); g.roundRect(X, Y, w, y(bb) + 7 - Y, 5); g.stroke();
    if (!["volume", "elan"].includes(l?.etape) || l.seul) mots.push({ id: p.id, x: X + w / 2, y: Y - 13, texte: o.nom, s: o.sens, fort: true, centre: true });
  }
  for (const t of [...S.traits, ...S.reperes]) if (t.forme !== "zone") trait(t, S.reperes.includes(t), l, fort(t), x, y, mots, W);
  /* Un seul nom par indice, sur son dessin le plus parlant. */
  const nommes = new Map(), importance = { polyligne: 4, zone: 3, demi_droite: 2, segment: 2, point: 1, etiquette: 1 };
  for (const t of S.traits) {
    cibles.push({ id: t.id, forme: t.forme, pts: t.points.map(([a, b]) => [x(a), y(b)]) });
    if ((nommes.get(t.id)?.rang ?? 0) < importance[t.forme]) nommes.set(t.id, { t, rang: importance[t.forme] });
  }
  for (const [id, { t }] of nommes) {
    const o = F.parId.get(id), eclaire = l?.ids.has(id), pts = t.points.map(([a, b]) => [x(a), y(b)]);
    if ((l && !eclaire) || mots.some(m => m.id === id)) continue;
    const mot = { id, texte: eclaire ? o.nom : o.nom.replace(/ \((hausse|baisse)\)$/, ""), s: o.sens, fort: eclaire };
    if (t.forme === "zone") mots.push({ ...mot, vise: [Math.max(8, pts[0][0]) + 4, Math.min(pts[0][1], pts[1][1])], x: Math.max(8, pts[0][0]) + 4, y: Math.min(pts[0][1], pts[1][1]) - 10 });
    else if (t.forme === "polyligne") {
      const vus = pts.filter(p => p[0] > 20), haut = t.sens >= 0 ? vus.reduce((m, p) => p[1] > (m?.[1] ?? -1) ? p : m, null) : vus.reduce((m, p) => p[1] < (m?.[1] ?? 1e9) ? p : m, null);
      if (haut) mots.push({ ...mot, vise: haut, x: haut[0], y: haut[1] + (t.sens >= 0 ? 16 : -16), centre: true });
    } else if (pts.length > 1) {
      const k0 = Math.max(0, (20 - pts[0][0]) / (pts[1][0] - pts[0][0] || 1)), k = k0 + 0.45 * (1 - k0);
      const vise = [0, 1].map(c => pts[0][c] + (pts[1][c] - pts[0][c]) * k);
      mots.push({ ...mot, vise, x: vise[0], y: vise[1] + (t.sens >= 0 ? 15 : -15), centre: true });
    } else {
      const bas = t.sens > 0 || (t.sens === 0 && pts[0][1] > y(F.c[Math.max(0, Math.min(F.n - 1, Math.round(t.points[0][0])))]));
      mots.push({ ...mot, vise: pts[0], x: pts[0][0], y: pts[0][1] + (bas ? 24 : -24), centre: true, tard: true });
    }
  }
  const ordres = [];
  for (const c of S.ordres) if (!l) {
    const achat = c.action === "acheter" || c.action === "renforcer", petit = c.action === "renforcer" || c.action === "alleger", r = petit ? 0.65 : 1;
    const X = x(c.i), Y = achat ? y(F.b[c.i]) + 14 : y(F.h[c.i]) - 14, d = achat ? -1 : 1;
    g.fillStyle = couleurBot(); g.strokeStyle = C.feuille; g.lineWidth = 2;
    g.beginPath(); g.moveTo(X, Y + 7 * d * r); g.lineTo(X - 6 * r, Y - 4 * d * r); g.lineTo(X + 6 * r, Y - 4 * d * r); g.closePath();
    /* Plein : un ordre du vrai bot. Creux : un ordre rejoué. */
    const vrai = c.reel || F.film.exemple;
    g.stroke(); if (vrai) g.fill(); else { g.fillStyle = C.feuille; g.fill(); g.strokeStyle = couleurBot(); g.lineWidth = 1.5; g.stroke(); }
    ordres.push({ x: X - 7, y: Y - 8, w: 14, h: 16 });
    mots.push({ vise: [X, Y - 4 * d], x: X, y: Y - 14 * d, texte: ORDRES[vrai ? 0 : 1][c.action] + (c.part && etat.bot !== "A" ? " " + pct(c.part) : ""), s: null, bot: C.encre, centre: true, court: true, ordre: true, tard: petit, sinon: petit });
  }
  etiquettes(mots, W, HP, xt, obstacles(S, l, lignes, ordres, x, y, pas, de, fin, W, HP));
  if (souris && !etat.lecture) {
    const j = Math.round(xi(souris.x));
    if (j >= de && j <= fin) { g.strokeStyle = C["encre-2"]; g.globalAlpha = 0.5; g.lineWidth = 1; g.beginPath(); g.moveTo(x(j), 0); g.lineTo(x(j), bas); g.stroke(); g.globalAlpha = 1; }
  }
  g.restore();

  if (bouge || vue.nbVu !== nb || vue.apresVu !== apres || vue.decalVu !== vue.decal || vue.trace < 1 || (etat.suite && vue.montree < etat.suite)) demander();
}

/* La bande où le bot choisi est investi, en escalier : un seul tracé par période, sans couture. */
function investi(q, de, a, x, sol, haut, reel) {
  /* Le vrai bot : ce que sa base dit qu'il tient. Le rejeu : ce que ses règles auraient demandé. */
  const part = j => { const d = j < de || j > a ? null : Noyau.decision(F, j, etat.bot); return d && d.reel === reel ? (reel ? d.tenue : d.part) ?? 0 : 0; };
  for (let j = de; j <= a; j++) {
    if (!(part(j) > 0)) continue;
    q.beginPath(); q.moveTo(x(j), sol);
    for (; part(j) > 0; j++) { const y = sol - haut(part(j)); q.lineTo(x(j), y); q.lineTo(Math.max(x(j + 1), x(j) + 1), y); }
    q.lineTo(x(j), sol); q.closePath(); q.fill();
  }
}

function mois(x, de, a, W, bas) {
  g.fillStyle = C["encre-2"]; g.textAlign = "left";
  const px = x(de + 30) - x(de), saut = [1, 2, 3, 6, 12].find(s => s * px * (30 * 864e5 / F.pas) / 30 > 62) ?? 12;
  let dernier = -99;
  for (let j = Math.max(1, de); j <= a; j++) {
    const d = new Date(F.t[j]), m = d.getUTCMonth();
    if (m === new Date(F.t[j - 1]).getUTCMonth() || m % saut) continue;
    const X = x(j);
    if (X < 2 || X - dernier < 50 || X > W - 34) continue;
    dernier = X;
    g.fillText(m === 0 ? String(d.getUTCFullYear()) : date(F.t[j], { month: "short" }), X, bas + 13);
  }
}

function bougies(S, l, x, y, pas, de, a) {
  /* Si une bougie précise est éclairée, les autres s'effacent. */
  const visees = l ? S.periodes.filter(p => F.parId.get(p.id)?.famille === "bougie") : [];
  const base = l ? 0.5 : 1, larg = Math.max(1, Math.min(13, pas * 0.66));
  for (const passe of visees.length ? [0, 1] : [0]) for (const monte of [true, false]) {
    const meches = new Path2D(), corps = new Path2D();
    for (let j = de; j <= a; j++) {
      if (F.c[j] >= F.o[j] !== monte) continue;
      const vise = visees.some(p => j >= p.de - 0.01 && j <= p.a + 0.01);
      if (visees.length && vise !== Boolean(passe)) continue;
      const X = x(j), yh = y(F.h[j]), yb = y(F.b[j]);
      meches.moveTo(X, yh); meches.lineTo(X, Math.max(yb, yh + 1));
      if (pas > 2.6) { const yo = y(F.o[j]), yc = y(F.c[j]); corps.rect(X - larg / 2, Math.min(yo, yc), larg, Math.max(1, Math.abs(yo - yc))); }
    }
    g.globalAlpha = passe ? 1 : base;
    g.strokeStyle = g.fillStyle = monte ? C.monte : C.descend;
    g.lineWidth = pas > 2.6 ? 1.2 : Math.max(0.8, pas * 0.7);
    g.stroke(meches); g.fill(corps);
  }
  g.globalAlpha = 1;
}

function ligneDe(v, x, y, de, a) {
  const p = new Path2D(); let leve = true;
  for (let j = de; j <= a; j++) { if (!fini(v[j])) { leve = true; continue; } p[leve ? "moveTo" : "lineTo"](x(j), y(v[j])); leve = false; }
  return p;
}
function courbes(lignes, l, x, y, de, a, W, mots) {
  const moyenne = l && [...l.ids].some(id => /moyenne|croisement_(dore|mort)/.test(F.parId.get(id)?.type)), etape = l?.etape === "tendance";
  for (const { k, nom, v } of lignes) {
    const longue = k === "moyenne_200", forte = longue ? moyenne || etape : true;
    g.strokeStyle = l && forte ? C.bot : C.ref; g.lineWidth = l && forte ? 2.5 : 1.5; g.globalAlpha = l && !forte ? 0.35 : 1;
    g.setLineDash(longue ? [6, 5] : /signal|lente|_50/.test(k) ? [2, 4] : []);
    g.stroke(ligneDe(v, x, y, de, a)); g.setLineDash([]); g.globalAlpha = 1;
    /* Le nom de la courbe, près du jour affiché, là où l'œil arrive. */
    const j = Math.min(a, etat.i, Math.floor(geo.xi(W - 6)));
    if (nom && fini(v[j]) && (!l || forte)) mots.push({ vise: [x(j) - 4, y(v[j])], x: x(j) - 4, y: y(v[j]) - 13, texte: nom, s: l && forte ? null : 0, bot: C.bot, droite: true, tard: true });
  }
}

/* Le bas du graphique : le volume, ou l'instrument dont le bot parle. */
function volume(l, x, pas, de, a, bas, pied, W) {
  const famille = l?.seul ? F.parId.get(l.seul)?.famille : null, m = instrument(l);
  const vise = l?.etape === "volume" || famille === "volume", haut = bas - pied + 16, dernier = Math.min(a, etat.i);
  g.textAlign = "left"; g.font = "12.5px system-ui, sans-serif";
  if (m) {
    const series = m.series.map(k => F.courbes[k]).filter(Array.isArray);
    let min = m.min ?? Infinity, max = m.max ?? -Infinity;
    for (const v of series) for (let j = de; j <= dernier; j++) if (fini(v[j])) { min = Math.min(min, v[j]); max = Math.max(max, v[j]); }
    if (m.base !== undefined) { min = Math.min(min, m.base); max = Math.max(max, m.base); }
    const y = v => bas - 3 - (v - min) / (max - min || 1) * (bas - haut - 6);
    if (m.bandes) { g.fillStyle = C["bot-voile"]; g.fillRect(0, y(m.bandes[1]), W, y(m.bandes[0]) - y(m.bandes[1])); }
    if (m.base !== undefined) { g.strokeStyle = C.ref; g.lineWidth = 1; g.setLineDash([3, 4]); g.beginPath(); g.moveTo(0, y(m.base)); g.lineTo(W, y(m.base)); g.stroke(); g.setLineDash([]); }
    series.forEach((v, n) => { g.strokeStyle = n ? C.ref : C.bot; g.lineWidth = n ? 1.5 : 2; g.stroke(ligneDe(v, x, y, de, dernier)); });
  } else {
    let max = 0;
    for (let j = de; j <= a; j++) if (F.v[j] > max) max = F.v[j];
    if (max) {
      const larg = Math.max(1, Math.min(13, pas * 0.66));
      for (const monte of [true, false]) {
        const p = new Path2D();
        for (let j = de; j <= a; j++) if (fini(F.v[j]) && F.c[j] >= F.o[j] === monte) { const h = F.v[j] / max * (bas - haut); p.rect(x(j) - larg / 2, bas - h, larg, h); }
        g.fillStyle = monte ? C.monte : C.descend; g.globalAlpha = vise ? 1 : l ? 0.3 : 0.55; g.fill(p);
      }
      g.globalAlpha = 1;
    }
  }
  let titre = m ? m.titre : F.v.some(fini) ? "Volume" : "";
  if (m && g.measureText(titre).width > W - 12) titre = titre.split(" :")[0];
  g.strokeStyle = C.feuille; g.lineWidth = 4; g.strokeText(titre, 6, bas - pied + 9);
  g.fillStyle = m || vise ? C.bot : C["encre-2"]; g.fillText(titre, 6, bas - pied + 9);
}

function partiel(pts, k) {
  if (k >= 1) return pts;
  const longs = pts.slice(1).map((p, n) => Math.hypot(p[0] - pts[n][0], p[1] - pts[n][1]));
  let reste = longs.reduce((a, b) => a + b, 0) * k;
  const r = [pts[0]];
  for (let n = 0; n < longs.length; n++) {
    if (reste >= longs[n]) { r.push(pts[n + 1]); reste -= longs[n]; continue; }
    const f = reste / (longs[n] || 1);
    r.push([pts[n][0] + (pts[n + 1][0] - pts[n][0]) * f, pts[n][1] + (pts[n + 1][1] - pts[n][1]) * f]);
    break;
  }
  return r;
}
function trait(t, repere, l, alpha, x, y, mots, W) {
  const eclaire = l?.ids.has(t.id), pts = t.points.map(([a, b]) => [x(a), y(b)]), c = teinte(t.sens);
  const redite = t.texte && t.texte === F.parId.get(t.id)?.nom;
  g.globalAlpha = alpha; g.strokeStyle = g.fillStyle = c;
  if (t.forme === "point" || t.forme === "etiquette") {
    const [X, Y] = pts[0], bas = Y > y(F.c[Math.max(0, Math.min(F.n - 1, Math.round(t.points[0][0])))]);
    if (t.forme === "point") {
      const decal = t.role === "bougie" ? (bas ? 9 : -9) : 0;
      g.lineWidth = 2; g.fillStyle = decal ? c : C.feuille; g.beginPath(); g.arc(X, Y + decal, eclaire ? 5 : 3.5, 0, 7); g.fill(); g.stroke();
      if (t.texte && eclaire && !redite) mots.push({ x: X, y: Y + (bas ? 22 : -22), texte: t.texte, s: t.sens, centre: true });
    } else {
      if (redite) { g.beginPath(); g.arc(X, Y + (bas ? 9 : -9), eclaire ? 4.5 : 3, 0, 7); g.fill(); }
      else if (t.texte && eclaire) mots.push({ x: X, y: Y + (bas ? 14 : -14), texte: t.texte, s: t.sens, centre: true });
    }
  } else {
    const p = partiel(pts, eclaire ? vue.trace : 1);
    g.lineWidth = repere ? 1.5 : eclaire ? 3 : 2;
    if (repere || t.role === "cou") g.setLineDash([6, 5]);
    g.beginPath(); p.forEach(([X, Y], n) => g[n ? "lineTo" : "moveTo"](X, Y)); g.stroke(); g.setLineDash([]);
    if (eclaire && t.texte && !redite && l.ids.size === 1 && vue.trace >= 1) {
      const X = Math.max(8, Math.min(pts[0][0], W - 130));
      mots.push({ x: X, y: pts.at(-1)[1] + (t.role === "invalidation" && t.sens >= 0 ? 12 : -10), texte: t.texte + (repere ? " " + prix(t.points[0][1]) : ""), s: t.sens });
    }
  }
  g.globalAlpha = 1;
}

/* Ce qu'un nom ne doit pas couvrir, sur une grille de 4 px : les bougies et les ordres d'abord, les lignes ensuite. */
const MAILLE = 4;
function obstacles(S, l, lignes, ordres, x, y, pas, de, fin, W, HP) {
  const nx = Math.ceil(W / MAILLE), ny = Math.ceil(HP / MAILLE), dur = new Uint8Array(nx * ny), trace = new Uint8Array(nx * ny);
  const boite = (q, xa, ya, xb, yb) => {
    const a = Math.max(0, Math.floor(xa / MAILLE)), b = Math.min(nx - 1, Math.floor(xb / MAILLE)), d = Math.min(ny - 1, Math.floor(yb / MAILLE));
    for (let r = Math.max(0, Math.floor(ya / MAILLE)); r <= d; r++) for (let c = a; c <= b; c++) q[r * nx + c] = 1;
  };
  const droite = (a, b, c, d) => {
    const n = Math.min(2000, Math.ceil(Math.max(Math.abs(c - a), Math.abs(d - b)) / 3) || 1);
    for (let k = 0; k <= n; k++) { const X = a + (c - a) * k / n, Y = b + (d - b) * k / n; if (X >= 0 && X < W && Y >= 0 && Y < HP) trace[Math.floor(Y / MAILLE) * nx + Math.floor(X / MAILLE)] = 1; }
  };
  const demi = Math.max(1, Math.min(13, pas * 0.66)) / 2 + 1;
  for (let j = de; j <= fin; j++) boite(dur, x(j) - demi, y(F.h[j]) - 1, x(j) + demi, y(F.b[j]) + 1);
  for (const o of ordres) boite(dur, o.x, o.y, o.x + o.w, o.y + o.h);
  for (const { v } of lignes) for (let j = de + 1; j <= fin; j++) if (fini(v[j]) && fini(v[j - 1])) droite(x(j - 1), y(v[j - 1]), x(j), y(v[j]));
  for (const t of [...S.traits, ...S.reperes]) if (t.forme !== "zone" && (!l || l.ids.has(t.id))) for (let k = 1; k < t.points.length; k++) droite(x(t.points[k - 1][0]), y(t.points[k - 1][1]), x(t.points[k][0]), y(t.points[k][1]));
  if (S.depart !== null) boite(dur, x(S.depart + 0.5) - 1, 0, x(S.depart + 0.5) + 1, HP);
  /* Sommes cumulées : savoir si une boîte est libre coûte quatre lectures. */
  const cumul = q => { const s = new Uint32Array((nx + 1) * (ny + 1)); for (let r = 0; r < ny; r++) for (let c = 0, n = 0; c < nx; c++) { n += q[r * nx + c]; s[(r + 1) * (nx + 1) + c + 1] = s[r * (nx + 1) + c + 1] + n; } return s; };
  const libre = s => (X, Y, w, h) => {
    const a = Math.max(0, Math.floor(X / MAILLE)), b = Math.min(nx, Math.floor((X + w) / MAILLE) + 1), c = Math.max(0, Math.floor(Y / MAILLE)), d = Math.min(ny, Math.floor((Y + h) / MAILLE) + 1);
    return s[d * (nx + 1) + b] - s[c * (nx + 1) + b] - s[d * (nx + 1) + a] + s[c * (nx + 1) + a] === 0;
  };
  return { dur: libre(cumul(dur)), trace: libre(cumul(trace)) };
}
/* Les places à essayer autour d'un dessin, de la plus proche à la plus lointaine. */
const PLACES = [];
for (let dy = -300; dy <= 300; dy += 6) for (let dx = -240; dx <= 240; dx += 12) PLACES.push([dx, dy, Math.hypot(dx * 0.8, dy)]);
PLACES.sort((a, b) => a[2] - b[2]);
/* Un nom long tient sur deux lignes, jamais coupé. */
function enLignes(texte) {
  if (texte.length <= 26) return [texte];
  let k = -1;
  for (let n = texte.indexOf(" "); n >= 0; n = texte.indexOf(" ", n + 1)) if (k < 0 || Math.abs(n - texte.length / 2) < Math.abs(k - texte.length / 2)) k = n;
  return k < 0 ? [texte] : [texte.slice(0, k), texte.slice(k + 1)];
}

/* Chaque nom prend la place libre la plus proche de son dessin. Un trait fin le relie s'il a dû s'éloigner.
   Un nom ne couvre jamais une bougie, un ordre ou un autre nom ; sans place libre près de lui, il reste dans la liste, à côté du graphique. */
let poses = [];
/* Un segment traverse-t-il une boîte ? */
function croise([a, b, c, d], r) {
  let u = 0, v = 1;
  for (const [p, q, min, max] of [[a, c - a, r.x, r.x + r.w], [b, d - b, r.y, r.y + r.h]]) {
    if (!q) { if (p < min || p > max) return false; continue; }
    const s = (min - p) / q, t = (max - p) / q;
    u = Math.max(u, Math.min(s, t)); v = Math.min(v, Math.max(s, t));
  }
  return u <= v;
}
function etiquettes(mots, W, HP, xt, vide) {
  const liens = [];
  poses = [];
  const rang = m => m.premier ? 0 : m.fort ? 1 : m.tard ? 4 : m.ordre ? 2 : 3;
  mots.sort((a, b) => rang(a) - rang(b));
  for (const m of mots) {
    g.font = (m.fort ? "600 13px" : m.tard || m.premier ? "400 12.5px" : "600 12.5px") + " system-ui, -apple-system, 'Segoe UI', sans-serif";
    const textes = enLignes(m.texte), bord = m.fort ? 8 : 2, w = Math.max(...textes.map(t => g.measureText(t).width)) + 2 * bord, h = textes.length * 16 + (m.fort ? 6 : 0);
    const X0 = m.centre ? m.x - w / 2 : m.droite ? m.x - w : m.x;
    if (X0 > W - 12 || X0 + w < 12) continue;
    const gauche = m.demain ? xt + 3 : 4, fin = (m.demain || m.fort || xt < w + 8 ? W : Math.min(W, xt)) - w - 4, loin = m.sinon ? 40 : m.court || m.tard ? 120 : 240, [cx, cy] = m.vise ?? [m.x, m.y];
    /* Le trait qui relie un nom à son dessin, s'il est loin. */
    const lien = (X, Y) => {
      const px = Math.max(X, Math.min(X + w, cx)), py = Math.max(Y, Math.min(Y + h, cy));
      return !m.premier && Math.hypot(px - cx, py - cy) > (m.vise ? 26 : 14) ? [px, py, cx, cy] : null;
    };
    if (fin < gauche) continue;
    const chercher = lignes => {
      for (const [dx, dy, d] of PLACES) {
        if (d > loin) return null;
        const X = Math.max(gauche, Math.min(fin, X0 + dx)), Y = m.y + dy - h / 2;
        if (Y < 3 || Y + h > HP - 2 || !vide.dur(X, Y, w, h) || (lignes && !vide.trace(X, Y, w, h))) continue;
        if (poses.some(r => X < r.x + r.w + 4 && X + w + 4 > r.x && Y < r.y + r.h + 1 && Y + h + 1 > r.y)) continue;
        const trait = lien(X, Y), boite = { x: X, y: Y, w, h };
        if (liens.some(s => croise(s, boite)) || (trait && poses.some(r => croise(trait, r)))) continue;
        return { X, Y, trait };
      }
      return null;
    };
    const place = chercher(true) ?? (m.fort ? chercher(false) : null);
    if (!place) continue;
    const { X, Y, trait } = place, c = m.s === null ? m.bot ?? C.bot : teinte(m.s);
    poses.push({ x: X, y: Y, w, h, texte: m.texte, id: m.id ?? null });
    if (trait) { liens.push(trait); g.strokeStyle = c; g.globalAlpha = 0.7; g.lineWidth = 1; g.beginPath(); g.moveTo(trait[0], trait[1]); g.lineTo(trait[2], trait[3]); g.stroke(); g.globalAlpha = 1; }
    g.textAlign = "left";
    if (m.fort) { g.fillStyle = c; g.beginPath(); g.roundRect(X, Y, w, h, 5); g.fill(); }
    textes.forEach((t, n) => {
      const yt = Y + h / 2 + (n - (textes.length - 1) / 2) * 16 + 0.5;
      if (!m.fort) { g.strokeStyle = C.feuille; g.lineWidth = 4; g.strokeText(t, X + bord, yt); }
      g.fillStyle = m.fort ? C.feuille : c; g.fillText(t, X + bord, yt);
    });
  }
}

/* Les prix à surveiller, à droite de l'éventail. */
function scenarios(S, x, y, W, i, mots) {
  const x0 = x(i) + 5, fin = S.eventail ? x(i + S.eventail.horizon * S.eventail.pas) + 8 : x0, place = W - fin;
  if (W - x0 < 24) return;
  S.scenarios.forEach((s, k) => {
    const vise = scenarioVise === k, c = teinte(s.sens);
    g.globalAlpha = scenarioVise === null || vise ? 1 : 0.25; g.strokeStyle = g.fillStyle = c;
    const yn = y(fini(s.niveau) ? s.niveau : s.objectif), loin = fini(s.niveau) && fini(s.objectif) ? y(s.objectif) : yn - 26 * s.sens, yo = Math.max(10, Math.min(geo.HP - 8, loin));
    g.lineWidth = vise ? 2.5 : 1.5; g.setLineDash([3, 4]); g.beginPath(); g.moveTo(x0, yn); g.lineTo(W, yn); g.stroke(); g.setLineDash([]);
    if (place > 40 && !etat.suite && s.sens) {
      const X = W - 14, d = Math.sign(yo - yn) || -s.sens;
      g.lineWidth = vise ? 3 : 2; g.beginPath(); g.moveTo(X, yn + 3 * d); g.lineTo(X, yo); g.moveTo(X - 5, yo - 6 * d); g.lineTo(X, yo); g.lineTo(X + 5, yo - 6 * d); g.stroke();
      if (place > 96) {
        mots.push({ x: W - 26, y: yn - 11 * s.sens, texte: "Si " + (s.sens > 0 ? "dépassé" : "cassé"), s: s.sens, droite: true, demain: true, court: true });
      }
    }
    g.globalAlpha = 1;
  });
}

/* ---------- La frise : tout le passé, jusqu'au jour affiché ---------- */
let frisePrete = null;
function frise() {
  const c = $("frise"), W = c.clientWidth, h = c.clientHeight;
  if (!W) return;
  const dpr = Math.min(2, devicePixelRatio || 1), q = c.getContext("2d");
  if (c.width !== Math.round(W * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(h * dpr); }
  q.setTransform(dpr, 0, 0, dpr, 0, 0);
  q.clearRect(0, 0, W, h);
  let min = Infinity, max = -Infinity;
  for (let j = 0; j <= etat.i; j++) { min = Math.min(min, F.c[j]); max = Math.max(max, F.c[j]); }
  const x = j => 8 + j / Math.max(1, F.n - 1) * (W - 16), y = v => h - 8 - (v - min) / (max - min || 1) * (h - 16);
  q.fillStyle = couleurBot();
  for (const reel of [false, true]) { q.globalAlpha = reel ? 0.5 : 0.22; investi(q, 0, etat.i, x, h, part => Math.max(4, h * part), reel); }
  q.globalAlpha = 1;
  q.strokeStyle = C["encre-2"]; q.lineWidth = 1.25; q.lineJoin = "round"; q.beginPath();
  for (let j = 0; j <= etat.i; j++) q[j ? "lineTo" : "moveTo"](x(j), y(F.c[j]));
  q.stroke();
}

/* ---------- Lecture au survol ---------- */
function ligneLecture() {
  const j = souris && geo ? Math.max(geo.de, Math.min(geo.fin, Math.round(geo.xi(souris.x)))) : etat.i;
  const v = j > 0 ? F.c[j] / F.c[j - 1] - 1 : null;
  $("lecture").replaceChildren(date(F.t[j]) + " : ", el("b", {}, prix(F.c[j])), v === null ? "" : el("span", { class: camp(v) }, " " + pct(v, 1, true)),
    ...(etroit() ? [] : [", plus haut " + prix(F.h[j]) + ", plus bas " + prix(F.b[j])]));
}

function sous(px, py, rayon) {
  let trouve = null, mieux = rayon;
  for (const c of cibles) {
    let d = Infinity;
    if (c.forme === "zone") {
      const [[a, b], [e, f]] = c.pts;
      if (px >= a - 2 && px <= e + 2 && py >= Math.min(b, f) - 3 && py <= Math.max(b, f) + 3) d = rayon * 0.9;
    } else if (c.pts.length === 1) d = Math.hypot(px - c.pts[0][0], py - c.pts[0][1]) - 4;
    else for (let k = 1; k < c.pts.length; k++) {
      const [a, b] = c.pts[k - 1], [e, f] = c.pts[k], n = (e - a) ** 2 + (f - b) ** 2, u = Math.max(0, Math.min(1, ((px - a) * (e - a) + (py - b) * (f - b)) / (n || 1)));
      d = Math.min(d, Math.hypot(px - a - u * (e - a), py - b - u * (f - b)));
    }
    if (d < mieux) { mieux = d; trouve = c.id; }
  }
  return trouve;
}

function bulle(id) {
  const b = $("bulle"), o = id && souris && F.parId.get(id);
  b.hidden = !o;
  if (!o) return;
  b.replaceChildren(el("b", {}, o.nom), o.constat ?? "");
  const gauche = souris.x > L / 2 ? souris.x - b.offsetWidth - 16 : souris.x + 16;
  b.style.transform = "translate(" + Math.max(6, Math.min(L - b.offsetWidth - 6, gauche)) + "px," + Math.max(6, Math.min(H - b.offsetHeight - 6, souris.y + 16)) + "px)";
}

/* ---------- Gestes ---------- */
function allumer() {
  const l = lumiere();
  for (const li of document.querySelectorAll(".indice")) li.classList.toggle("la", l?.seul === li.dataset.id);
  dessinerBalance();
  demander();
}
function survoler(id) { if (etat.survol !== id) { etat.survol = id; if (id) traceDebut = -1e9; allumer(); } }
function epingler(id) {
  etat.epingle = etat.epingle === id ? null : id;
  traceDebut = performance.now();
  const place = $("bloc-indices").scrollTop;
  listerIndices(); allumer();
  $("bloc-indices").scrollTop = place;
  const li = document.querySelector('.indice[data-id="' + CSS.escape(id) + '"]');
  if (document.activeElement === document.body) li?.querySelector("button").focus({ preventScroll: true });
  return li;
}

/* Fait défiler la liste seule, jamais la page. */
function montrer(li, liste) {
  if (!li || !matchMedia("(min-width: 1081px)").matches) return;
  const a = li.getBoundingClientRect(), b = liste.getBoundingClientRect();
  if (a.top < b.top + 64) liste.scrollTop += a.top - b.top - 64;
  else if (a.bottom > b.bottom) liste.scrollTop += Math.min(a.bottom - b.bottom, a.top - b.top - 64);
}

const doigts = new Map();
let depart = null;
const lieu = e => { const r = toile.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
toile.addEventListener("pointerdown", e => {
  doigts.set(e.pointerId, lieu(e));
  toile.setPointerCapture(e.pointerId);
  const p = [...doigts.values()];
  depart = { x: p[0].x, decal: vue.decal, nb: vue.nb, ecart: p.length > 1 ? Math.abs(p[0].x - p[1].x) : 0, bouge: false };
});
toile.addEventListener("pointermove", e => {
  const p = lieu(e);
  if (doigts.has(e.pointerId)) {
    doigts.set(e.pointerId, p);
    const d = [...doigts.values()];
    if (d.length > 1) { depart.bouge = true; zoomer(depart.nb * depart.ecart / Math.max(20, Math.abs(d[0].x - d[1].x))); return; }
    if (depart && !depart.ecart && Math.abs(p.x - depart.x) > 5) depart.bouge = true;
    if (depart?.bouge && !depart.ecart) {
      deplacer(depart.decal + (p.x - depart.x) / geo.pas); vue.decalVu = vue.decal;
      toile.classList.add("tire"); souris = null; bulle(null); return;
    }
  }
  if (e.pointerType !== "mouse") return;
  souris = p;
  const id = sous(p.x, p.y, 9);
  toile.classList.toggle("sur", Boolean(id));
  survoler(id); bulle(id); ligneLecture(); demander();
});
function lacher(e) {
  const clic = e.type === "pointerup" && depart && !depart.bouge && doigts.size === 1;
  doigts.delete(e.pointerId);
  toile.classList.remove("tire");
  if (!clic) return;
  const p = lieu(e), id = sous(p.x, p.y, e.pointerType === "mouse" ? 9 : 20);
  souris = p;
  if (e.pointerType !== "mouse") { bulle(id); ligneLecture(); }
  if (id && etat.pas === null) {
    const li = epingler(id);
    if (matchMedia("(min-width: 1081px)").matches) montrer(li, $("bloc-indices"));
  } else if (etat.epingle) epingler(etat.epingle);
}
toile.addEventListener("pointerup", lacher);
toile.addEventListener("pointercancel", e => { doigts.delete(e.pointerId); depart = null; });
toile.addEventListener("pointerleave", e => { if (e.pointerType !== "mouse") return; souris = null; survoler(null); bulle(null); ligneLecture(); demander(); });
toile.addEventListener("wheel", e => {
  if (e.ctrlKey || e.metaKey) { e.preventDefault(); zoomer(vue.nb * Math.exp(e.deltaY * 0.004)); }
  else if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) { e.preventDefault(); deplacer(vue.decal - e.deltaX / geo.pas); }
}, { passive: false });
toile.addEventListener("mousedown", e => e.preventDefault());

function zoomer(nb) { vue.nb = Math.max(20, Math.min(F.n + 10, nb)); demander(); }
function deplacer(d) {
  vue.decal = Math.max(-vue.apresVu * 0.5, Math.min(etat.i, d));
  $("recaler").hidden = Math.abs(vue.decal) < 3;
  demander();
}

/* ---------- Le temps ---------- */
function aller(i, { garder = false } = {}) {
  etat.i = Math.max(0, Math.min(F.n - 1, i));
  etat.suite = 0; vue.montree = 0;
  if (!garder) { etat.pas = null; etat.auto = false; }
  if (vue.decal) deplacer(0);
  rafraichir();
}
const ICONES = { lire: "M8 5l11 7-11 7z", pause: "M8 5v14M16 5v14" };
function icone(bouton, nom, texte) {
  bouton.replaceChildren(el("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", ...(nom === "lire" ? { fill: "currentColor" } : { "stroke-width": 3 }) }, el("path", { d: ICONES[nom] })));
  bouton.setAttribute("aria-label", texte); bouton.title = texte;
}
let horloge = 0, dernierPas = 0;
function lecture(oui) {
  if (oui && etat.i >= F.n - 1) aller(Math.max(0, F.n - 1 - 120));
  etat.lecture = oui;
  if (oui) { etat.pas = null; etat.auto = false; etat.epingle = null; }
  $("parole").setAttribute("aria-live", oui ? "off" : "polite");
  cancelAnimationFrame(horloge);
  if (oui) { dernierPas = performance.now(); horloge = requestAnimationFrame(tic); }
  rafraichir();
}
function tic(t) {
  if (!etat.lecture) return;
  const n = Math.floor((t - dernierPas) / 1000 * Number(etat.vitesse));
  if (n > 0) {
    dernierPas = t;
    if (etat.i + n >= F.n - 1) { aller(F.n - 1); lecture(false); return; }
    aller(etat.i + Math.min(n, 5));
  }
  horloge = requestAnimationFrame(tic);
}
function ordre(sens) {
  const c = sens > 0 ? F.ordres[etat.bot].find(c => c.i > etat.i) : F.ordres[etat.bot].findLast(c => c.i < etat.i);
  if (c) aller(c.i);
}
function voirSuite() {
  if (etat.lecture) lecture(false);
  etat.pas = null; etat.auto = false; etat.epingle = null;
  etat.suite = etat.suite ? 0 : 30;
  vue.montree = 0;
  if (vue.decal) deplacer(0);
  rafraichir();
}

/* ---------- Suis son raisonnement ---------- */
let minuterie = 0;
function allerEtape(k, auto = etat.auto) {
  const e = Noyau.etapes(F, etat.i);
  if (!e.length) return;
  if (etat.lecture) lecture(false);
  if (etat.pas === null) posees = new Set();
  etat.suite = 0; etat.survol = etat.epingle = null;
  etat.pas = Math.max(0, Math.min(e.length - 1, k));
  etat.auto = auto && etat.pas < e.length - 1;
  traceDebut = performance.now();
  rafraichir();
  $("voix").classList.remove("change"); void $("voix").offsetWidth; $("voix").classList.add("change");
  montrer($("etapes").children[etat.pas], $("bloc-etapes"));
}
function programmer() {
  clearTimeout(minuterie);
  if (!etat.auto || etat.pas === null) return;
  const e = etapeActive();
  minuterie = setTimeout(() => allerEtape(etat.pas + 1), 2200 + 32 * ((e?.reponse?.length ?? 0) + (e?.question?.length ?? 0)));
}
function quitter() { etat.pas = null; etat.auto = false; posees = new Set(); rafraichir(); $("suivre").focus({ preventScroll: true }); }

/* ---------- Tout remettre à jour ---------- */
function rafraichir() {
  const i = etat.i, n = Noyau.etapes(F, i).length;
  bandeau(); listerIndices(); listerEtapes(); parole(); listerBots(); deuxLectures(); equipe(); dessinerBalance(); avenir(); ligneLecture(); frise();
  $("curseur").value = i;
  $("curseur").setAttribute("aria-valuetext", date(F.t[i]));
  $("date").value = new Date(F.t[i]).toISOString().slice(0, 10);
  icone($("lire"), etat.lecture ? "pause" : "lire", etat.lecture ? "Pause (espace)" : "Lire les jours (espace)");
  icone($("e-pause"), etat.auto ? "pause" : "lire", etat.auto ? "Pause" : etat.pas === n - 1 ? "Recommencer" : "Continuer tout seul");
  $("poste").classList.toggle("suit", etat.pas !== null);
  $("suivre").hidden = etat.pas !== null; $("suivre").disabled = !n;
  $("pas-a-pas").hidden = etat.pas === null;
  $("e-avant").disabled = etat.pas === 0; $("e-apres").disabled = etat.pas === n - 1;
  $("jour-avant").disabled = i === 0; $("jour-apres").disabled = i === F.n - 1;
  $("ordre-avant").disabled = !F.ordres[etat.bot].some(c => c.i < i); $("ordre-apres").disabled = !F.ordres[etat.bot].some(c => c.i > i);
  $("suite").textContent = etat.suite ? "Cacher la suite" : "Voir la suite";
  $("suite").setAttribute("aria-pressed", String(Boolean(etat.suite)));
  $("suite").disabled = i === F.n - 1;
  $("suite").title = i === F.n - 1 ? "C’est le dernier jour connu. Recule d’abord dans le temps." : "";
  toile.setAttribute("aria-label", "Graphique " + F.paire + " au " + date(F.t[i]) + ", cours " + prix(F.c[i]) + ". " + (montres.length ? "Indices dessinés : " + montres.map(o => o.nom).join(", ") + "." : "Aucun indice."));
  if (!etat.lecture) allumer(); else demander();
  programmer();
}

function ouvrir(f) {
  etat.f = f; F = films[f];
  Object.assign(etat, { i: F.n - 1, survol: null, epingle: null, pas: null, auto: false, lecture: false, suite: 0, sans: new Set() });
  Object.assign(vue, { nb: Math.min(F.n, etroit() ? 50 : 110), decal: 0, y0: null, y1: null, nbVu: null, apresVu: 0, decalVu: 0 });
  posees = new Set(); $("recaler").hidden = true;
  const vide = F.n === 0;
  $("contenu").hidden = vide; $("sans-film").hidden = !vide;
  if (vide) return;
  const jour = t => new Date(t).toISOString().slice(0, 10);
  $("curseur").max = F.n - 1; $("date").min = jour(F.t[0]); $("date").max = jour(F.t[F.n - 1]);
  $("aide-graphe").textContent = (matchMedia("(pointer: coarse)").matches ? "Glisse le graphique pour remonter le temps, pince pour zoomer, touche un dessin pour l’expliquer."
    : "Flèches\u00a0: un jour. Espace\u00a0: lecture. Ctrl ou ⌘ et molette\u00a0: zoom. Glisser\u00a0: se déplacer.") + " Bande de couleur sous les cours\u00a0: le bot choisi avait des " + F.paire.split("/")[0] + ". Bande pâle\u00a0: rejeu, il en aurait eu.";
  $("pied").textContent = "Chaque jour montre seulement ce qui était connu à la fin de cette journée, à minuit UTC. « Voir la suite » révèle ce qui s’est passé après."
    + (F.film.genere_le ? " Lecture faite le " + date(Noyau.ms(F.film.genere_le)) + "." : "");
  lexique(); rafraichir();
}

function taille() {
  const c = $("cadre"), l = c.clientWidth, h = c.clientHeight;
  if (!l) return;
  const premier = !L, dpr = Math.min(2.5, devicePixelRatio || 1);
  L = l; H = h; toile.width = Math.round(l * dpr); toile.height = Math.round(h * dpr);
  if (premier) { vue.nb = Math.min(F.n, etroit() ? 50 : 110); vue.nbVu = null; }
  vue.y0 = null;
  dessiner(); frise(); ligneLecture();
}

function brancher() {
  const clic = (id, f) => $(id).addEventListener("click", f);
  clic("suivre", () => { allerEtape(0, !calme.matches); if (!matchMedia("(min-width: 1081px)").matches) $("voix").scrollIntoView({ block: "start" }); $("e-pause").focus({ preventScroll: true }); });
  clic("e-avant", () => allerEtape(etat.pas - 1, false)); clic("e-apres", () => allerEtape(etat.pas + 1, false));
  clic("e-pause", () => { etat.auto = !etat.auto; if (etat.auto) { const k = etat.pas + 1; allerEtape(k < Noyau.etapes(F, etat.i).length ? k : 0, true); } else rafraichir(); }); clic("e-quitter", quitter);
  clic("jour-avant", () => pas(-1)); clic("jour-apres", () => pas(1)); clic("ordre-avant", () => { lecture(false); ordre(-1); }); clic("ordre-apres", () => { lecture(false); ordre(1); });
  clic("lire", () => lecture(!etat.lecture)); clic("suite", voirSuite);
  clic("moins", () => zoomer(vue.nb * 1.5)); clic("plus", () => zoomer(vue.nb / 1.5)); clic("recaler", () => deplacer(0));
  const pas = d => { if (etat.lecture) lecture(false); aller(etat.i + d); };
  choix("vitesses", etat.vitesse, [["2", "Lent"], ["6", "Normal"], ["24", "Rapide"]], v => { etat.vitesse = v; });
  $("curseur").addEventListener("input", e => { if (etat.lecture) lecture(false); aller(Number(e.target.value)); });
  $("date").addEventListener("change", e => {
    const p = Noyau.position(F, Noyau.ms(e.target.value));
    if (fini(p)) { if (etat.lecture) lecture(false); aller(Math.floor(p)); }
  });
  document.addEventListener("keydown", e => {
    if (e.altKey || e.ctrlKey || e.metaKey || !F?.n) return;
    if (e.key === "Escape") { if (etat.pas !== null) quitter(); else if (etat.epingle) epingler(etat.epingle); return; }
    if (e.target.closest("input, select, textarea, summary, a") || (e.key === " " && e.target.closest("button"))) return;
    const f = { ArrowLeft: () => etat.pas === null ? pas(-1) : allerEtape(etat.pas - 1, false), ArrowRight: () => etat.pas === null ? pas(1) : allerEtape(etat.pas + 1, false),
      " ": () => etat.pas === null ? lecture(!etat.lecture) : $("e-pause").click(), "+": () => zoomer(vue.nb / 1.5), "-": () => zoomer(vue.nb * 1.5) }[e.key];
    if (f) { e.preventDefault(); f(); }
  });
  new ResizeObserver(taille).observe($("cadre"));
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { couleurs(); demander(); frise(); });
}

/* Les films sont compressés dans la page. Rien n'est demandé au réseau. */
const pret = (async () => {
  const octets = Uint8Array.from(atob($("donnees").textContent), c => c.charCodeAt(0));
  $("donnees").remove();
  films = (await new Response(new Blob([octets]).stream().pipeThrough(new DecompressionStream("gzip"))).json()).map(Noyau.indexer);
  couleurs();
  if (!films.length) { $("sans-film").hidden = false; $("films").hidden = true; $("avis").textContent = "Simulation, argent fictif."; return; }
  const seule = new Set(films.map(f => f.unite)).size < 2;
  const UNITES = { "1h": "heure", "4h": "4 heures", "1d": "jour", "1w": "semaine" };
  choix("films", "0", films.map((f, k) => [String(k), seule ? f.paire.split("/")[0] : f.paire.split("/")[0] + ", " + (UNITES[f.unite] ?? f.unite)]), v => ouvrir(Number(v)));
  brancher(); ouvrir(0); taille();
})();
