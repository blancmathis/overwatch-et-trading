/* Logique pure, sans accès à la page : ce que le bot savait au jour i, et rien d'autre.
   Tout ce que la page dessine ou écrit sur un jour passe par ces fonctions. Testé avec node. */
const Noyau = (() => {
  const FINIS = new Set(["atteinte", "annulee", "expiree"]);
  const RESUMES = new Set(["preuves", "confluence", "decision"]); /* ces étapes résument les autres */
  const ETAPE_DE = { tendance: "tendance", structure: "structure", niveau: "niveaux", ligne: "niveaux", figure: "figures", bougie: "bougies",
    elan: "elan", volatilite: "elan", volume: "volume", unites: "unites", relatif: "unites" };
  const TOTAL_POIDS = 18; /* somme des poids de toutes les familles, voir T-014 */
  const BOTS = ["A", "E", "F"], ORDRES = new Set(["acheter", "vendre", "alleger"]);
  const liste = v => Array.isArray(v) ? v.filter(x => x !== null && x !== undefined) : [];
  const fini = Number.isFinite;

  function ms(date) {
    if (typeof date !== "string") return NaN;
    return Date.parse(date.includes("T") && !/(Z|[+-]\d\d:?\d\d)$/.test(date) ? date + "Z" : date);
  }

  /* Prépare un film une seule fois. */
  function indexer(film) {
    const bougies = liste(film.bougies).filter(b => fini(ms(b[0])) && fini(b[4]));
    const t = bougies.map(b => ms(b[0])), n = t.length;
    const pas = n > 1 ? (t[n - 1] - t[0]) / (n - 1) : 864e5;
    const col = k => bougies.map(b => fini(b[k]) ? b[k] : k < 5 ? b[4] : null);
    const F = { film, n, t, pas, paire: film.paire ?? "?", unite: film.unite ?? "1d",
      o: col(1), h: col(2), b: col(3), c: col(4), v: col(5), courbes: film.courbes ?? {},
      arretes: liste(film.preuves_datees).map(p => ({ t: ms(p.arrete), preuves: p.preuves ?? {} })).filter(p => fini(p.t)).sort((a, b) => a.t - b.t),
      parId: new Map(), jours: new Array(n).fill(null) };
    for (const o of liste(film.observations)) {
      const vu = ms(o.vu_le);
      if (!o.id || !fini(vu)) continue; /* sans date de vue, on ne peut pas prouver qu'elle était connue */
      F.parId.set(o.id, { ...o, vu, sens: Math.sign(o.sens ?? 0), force: fini(o.force) ? o.force : null, famille: o.famille ?? "autre",
        nom: o.nom ?? String(o.type ?? "indice").replaceAll("_", " ").replace(/^./, c => c.toUpperCase()), dessin: liste(o.dessin),
        etapes: liste(o.etapes).map(e => ({ t: ms(e.date), statut: e.statut })).filter(e => fini(e.t)).sort((a, b) => a.t - b.t) });
    }
    for (const j of liste(film.jours)) {
      const i = position(F, ms(j.date));
      if (Number.isInteger(i) && i >= 0 && i < n) F.jours[i] = j;
    }
    F.depart = Object.fromEntries(BOTS.map(bot => { const i = F.jours.findIndex(j => j?.decisions?.[bot]?.reel); return [bot, i < 0 ? null : i]; }));
    F.ordres = Object.fromEntries(BOTS.map(bot => [bot, F.jours.flatMap((j, i) => {
      /* Dès son vrai départ, seuls les ordres de sa base comptent, le jour où ils ont été passés. */
      if (F.depart[bot] !== null && i >= F.depart[bot]) return liste(j?.decisions?.[bot]?.ordres).map(o => ({ i, action: o.action, part: null, reel: true }));
      const d = decision(F, i, bot), avant = i ? decision(F, i - 1, bot)?.part ?? 0 : 0;
      /* Le même ordre répété sans que la mise change n'est pas un nouvel ordre. */
      if (!d || !ORDRES.has(d.action) || (d.part !== null && Math.abs(d.part - avant) < 1e-6)) return [];
      return [{ i, action: d.action === "acheter" && avant > 0 ? "renforcer" : d.action, part: d.part, reel: false }];
    })]));
    return F;
  }

  /* Ce qu'un bot décide au jour i, ou null. La part va de 0 à 1. */
  function decision(F, i, bot) {
    const j = F.jours[i], d = j?.decisions?.[bot] ?? (bot === "F" ? j?.decision : null);
    return d ? { ...d, part: fini(d.part_investie) ? Math.max(0, Math.min(1, d.part_investie)) : null, tenue: fini(d.part_tenue) ? d.part_tenue : null, reel: d.reel === true, change: liste(d.change_avis_si) } : null;
  }

  /* Date → position sur l'axe, entière sur une bougie, fractionnaire entre deux. */
  function position(F, t) {
    const T = F.t, n = F.n;
    if (!n || !fini(t)) return NaN;
    if (t <= T[0]) return (t - T[0]) / F.pas;
    if (t >= T[n - 1]) return n - 1 + (t - T[n - 1]) / F.pas;
    let a = 0, b = n - 1;
    while (b - a > 1) { const m = (a + b) >> 1; if (T[m] <= t) a = m; else b = m; }
    return a + (t - T[a]) / (T[b] - T[a]);
  }

  /* Dernier statut connu au jour i. Jamais o.issue ni o.fin : ils viennent parfois du futur. */
  function statut(F, o, i) {
    let s = null;
    for (const e of o.etapes) if (e.t <= F.t[i]) s = e.statut;
    return s;
  }
  const connue = (F, o, i) => o.vu <= F.t[i];
  const vivante = (F, o, i) => connue(F, o, i) && !FINIS.has(statut(F, o, i));

  function actives(F, i) {
    const ids = F.jours[i]?.actives;
    if (Array.isArray(ids)) return [...new Set(ids)].map(id => F.parId.get(id)).filter(o => o && connue(F, o, i));
    return F.jours[i] ? [...F.parId.values()].filter(o => vivante(F, o, i)) : [];
  }

  /* Le dernier arrêté connu au jour i, jamais un plus récent. */
  const arrete = (F, i) => F.arretes.findLast(p => p.t <= F.t[i]) ?? null;
  function preuve(F, o, i) {
    const regime = F.jours[i]?.contexte?.regime, preuves = arrete(F, i)?.preuves;
    for (const portee of preuves ? [regime, "tous"] : []) {
      const p = portee && preuves[o.type + "|" + portee];
      if (p && fini(p.n) && p.verdict) return { ...p, portee };
    }
    return null;
  }

  /* Ce que le graphique suggère : une part signée par famille. Leur somme est le score. */
  function lecture(F, i) {
    const l = F.jours[i]?.lecture;
    if (!l || !fini(l.score)) return null;
    const familles = Object.entries(l.familles ?? {}).filter(([f, s]) => fini(s) && fini(l.poids?.[f]));
    const somme = familles.reduce((t, [f, s]) => t + s * l.poids[f], 0), k = somme * l.score > 0 ? l.score / somme : 1 / TOTAL_POIDS;
    return { score: l.score, avis: l.avis ?? null, phrase: l.phrase ?? null, k, parts: new Map(familles.map(([f, s]) => [f, s * l.poids[f] * k])), poids: l.poids ?? {} };
  }

  function etapes(F, i) {
    const l = lecture(F, i);
    return liste(F.jours[i]?.raisonnement).filter(e => e.etape).map(e => {
      const net = l ? [...l.parts].filter(([f]) => ETAPE_DE[f] === e.etape).reduce((t, [, p]) => t + p, 0) : 0, pese = Math.abs(net) < 0.005 ? 0 : Math.abs(net);
      return { ...e, sens: RESUMES.has(e.etape) || !l ? Math.sign(e.sens ?? 0) : pese ? Math.sign(net) : 0, pese, observations: liste(e.observations) };
    });
  }

  /* Le poids d'un indice : sa part dans le score, avec la règle de lecture (sens × force, par famille). */
  function indices(F, i) {
    const vives = actives(F, i), poids = new Map(), l = lecture(F, i);
    for (const f of l?.parts.keys() ?? []) {
      const siens = vives.filter(o => o.famille === f && o.sens && statut(F, o, i) === "confirmee");
      const total = siens.reduce((s, o) => s + (o.force ?? 0), 0);
      for (const o of siens) if (total) poids.set(o.id, (o.force ?? 0) / total * Math.min(1, total) * l.poids[f] * l.k);
    }
    return vives.map(o => ({ ...o, poids: poids.get(o.id) ?? 0, preuve: preuve(F, o, i), statut: statut(F, o, i) }))
      .sort((a, b) => b.poids - a.poids || (b.force ?? 0) - (a.force ?? 0));
  }

  /* 3 à 5 indices : les plus lourds, avec au moins une voix de chaque camp. */
  function essentiels(tous, max = 5) {
    const choisis = tous.slice(0, max);
    for (const sens of [1, -1]) {
      if (choisis.some(o => o.sens === sens)) continue;
      const autre = tous.find(o => o.sens === sens);
      if (autre) { if (choisis.length >= max) choisis.pop(); choisis.push(autre); }
    }
    return choisis;
  }

  /* jusqua : nombre d'étapes du raisonnement déjà lues. À la fin, la différence des deux plateaux est le score. */
  function balance(F, i, jusqua = Infinity) {
    const lues = jusqua === Infinity ? null : new Set(etapes(F, i).slice(0, jusqua).map(e => e.etape));
    const pierres = [...lecture(F, i)?.parts ?? []].filter(([f, p]) => Math.abs(p) >= 0.005 && (!lues || lues.has(ETAPE_DE[f])))
      .map(([famille, p]) => ({ famille, etape: ETAPE_DE[famille], sens: Math.sign(p), pese: Math.abs(p) }));
    const somme = s => pierres.filter(e => e.sens === s).reduce((t, e) => t + e.pese, 0);
    /* Des indices dans un camp qui ne pèse presque rien : « presque rien », pas « rien ». */
    const presque = s => !somme(s) && indices(F, i).some(o => o.sens === s && o.poids > 0 && (!lues || lues.has(ETAPE_DE[o.famille])));
    return { pierres, hausse: somme(1), baisse: somme(-1), penche: somme(1) - somme(-1), presque: { hausse: presque(1), baisse: presque(-1) } };
  }

  /* Où le cours peut finir, d'après la force prévue. Largeur 1 : environ 2 cas sur 3. Largeur 2 : environ 9 sur 10. */
  function eventail(F, i) {
    const m = F.jours[i]?.mouvement, h = m?.horizon_jours ?? 10;
    if (!fini(m?.pct) || !(m.pct > 0) || !fini(F.c[i])) return null;
    const bord = (jours, k) => F.c[i] * Math.exp(k * m.pct / 100 * Math.sqrt(jours / h));
    return { horizon: h, pas: 864e5 / F.pas, bord, bas: bord(h, -1), haut: bord(h, 1) };
  }

  /* Traits d'une observation, coupés au jour i. */
  function traits(F, o, i) {
    const T = F.t[i], res = [], dure = o.famille === "niveau" && vivante(F, o, i);
    for (const d of o.dessin) {
      const depuis = d.depuis ? ms(d.depuis) : o.vu;
      if (!(Math.max(depuis, o.vu) <= T)) continue;
      const pts = liste(d.points).map(p => ({ t: ms(p[0]), x: position(F, ms(p[0])), p: p[1] })).filter(p => fini(p.t) && fini(p.p));
      if (!pts.length) continue;
      const base = { id: o.id, sens: o.sens, forme: d.forme, role: d.role ?? null, texte: d.texte ?? null };
      const garder = points => res.push({ ...base, points: points.map(q => [q.x, q.p]) });
      const [a, z] = [pts[0], pts.at(-1)];
      const plat = pts.length > 1 && a.p === z.p;
      if (d.forme === "point" || d.forme === "etiquette") { if (a.t <= T) garder([a]); }
      else if (d.forme === "zone") {
        if (pts.length < 2 || a.t > T) continue;
        garder([a, { x: dure ? i : Math.min(z.x, i), p: z.p }]);
      } else if (d.forme === "segment") {
        /* un trait oblique qui finit plus tard dirait déjà où va le cours : on attend */
        if (pts.length < 2 || a.t > T || (z.t > T && !plat)) continue;
        garder([a, { x: dure && plat ? i : Math.min(z.x, i), p: z.p }]);
      } else if (d.forme === "demi_droite") {
        if (a.t > T || (z.t > T && !plat)) continue;
        const pente = pts.length < 2 || z.x === a.x ? 0 : (z.p - a.p) / (z.x - a.x);
        garder([a, { x: i, p: a.p + pente * (i - a.x) }]);
      } else if (d.forme === "polyligne") {
        const connus = pts.filter(p => p.t <= T);
        if (connus.length > 1) garder(connus);
      }
    }
    return res;
  }

  /* Le prix de clôture qui annule une observation. Une zone tient jusqu'à son bord plus une demi-ATR du jour. */
  function limite(F, o, i) {
    const zone = /^(support|resistance)$/.test(o.type ?? "") && o.dessin.find(d => d.forme === "zone"), atr = F.courbes.atr?.[i];
    const bords = zone ? liste(zone.points).map(p => p[1]).filter(fini) : [];
    if (bords.length !== 2 || !fini(atr)) return fini(o.invalidation) ? o.invalidation : null;
    return o.sens > 0 ? Math.min(...bords) - 0.5 * atr : Math.max(...bords) + 0.5 * atr;
  }
  const quandFaux = o => o.sens < 0 ? "Ne tient plus au-dessus de" : "Ne tient plus sous";

  /* Prix qui comptent pour une observation : montrés seulement quand elle est éclairée. */
  function reperes(F, o, i) {
    if (!connue(F, o, i)) return [];
    const x = position(F, o.vu);
    return [["declencheur", "Confirmé à", o.declencheur], ["invalidation", quandFaux(o), limite(F, o, i)], ["objectif", "Vise", o.objectif]]
      .filter(([, , p]) => fini(p)).map(([role, texte, p]) => ({ id: o.id, sens: o.sens, forme: "segment", role, texte, points: [[x, p], [i, p]] }));
  }

  /* Tout ce qui peut être dessiné au jour i. suite = nombre de bougies révélées par « Voir la suite ». */
  function scene(F, i, { de = 0, ids = null, eclaires = null, suite = 0, bot = "F" } = {}) {
    const fin = Math.min(F.n - 1, i + suite);
    const vives = actives(F, i), montrees = vives.filter(o => !ids || ids.has(o.id));
    const j = F.jours[i], prix = F.c[i];
    return {
      i, de: Math.max(0, de), fin,
      traits: montrees.flatMap(o => traits(F, o, i)),
      reperes: montrees.filter(o => eclaires?.size === 1 && eclaires.has(o.id)).flatMap(o => reperes(F, o, i)),
      periodes: montrees.filter(o => eclaires?.has(o.id)).map(o => ({ id: o.id, de: Math.max(0, position(F, ms(o.debut ?? o.vu_le) || o.vu)), a: Math.min(i, position(F, o.vu)) })),
      ordres: F.ordres[bot].filter(c => c.i <= i && c.i >= de),
      depart: F.depart[bot] !== null && F.depart[bot] <= i ? F.depart[bot] : null,
      eventail: eventail(F, i),
      scenarios: liste(j?.scenarios).filter(s => fini(s.niveau) || fini(s.objectif)).map(s => ({ ...s, sens: Math.sign(s.sens ?? 0), depart: prix })),
    };
  }

  /* Ce qui s'est passé ensuite. Appelé seulement après « Voir la suite ». */
  function suite(F, i, nombre) {
    const horizon = F.jours[i]?.mouvement?.horizon_jours ?? F.jours[i]?.prevision?.horizon_jours ?? 10, e = eventail(F, i);
    const h = Math.min(F.n - 1, position(F, F.t[i] + horizon * 864e5) | 0), limite = F.t[Math.min(F.n - 1, i + nombre)];
    return {
      horizon, complet: F.t[h] - F.t[i] >= horizon * 864e5 - F.pas / 2, variation: h > i ? F.c[h] / F.c[i] - 1 : null, date: F.t[h],
      dedans: e && h > i ? F.c[h] >= e.bas && F.c[h] <= e.haut : null,
      sorts: actives(F, i).flatMap(o => {
        const e = o.etapes.filter(e => e.t > F.t[i] && e.t <= limite && e.statut !== "en_formation").at(-1);
        return e ? [{ id: o.id, nom: o.nom, statut: e.statut, t: e.t }] : [];
      }),
    };
  }

  function graduations(min, max, nombre) {
    if (!(max > min)) return [min];
    const brut = (max - min) / nombre, p = 10 ** Math.floor(Math.log10(brut));
    const pas = [1, 2, 2.5, 5, 10].map(m => m * p).find(v => v >= brut);
    const r = [];
    for (let v = Math.ceil(min / pas) * pas; v <= max + pas * 1e-9; v += pas) r.push(v);
    return r;
  }

  return { FINIS, RESUMES, BOTS, liste, ms, indexer, position, statut, connue, vivante, actives, arrete, preuve, decision, lecture, etapes, indices, essentiels, balance, eventail, traits, limite, quandFaux, reperes, scene, suite, graduations };
})();
if (typeof module !== "undefined") module.exports = Noyau;
