/* Aucun élément postérieur au jour i ne sort du noyau. Entrée : un JSON {films, coupes} ; sortie : un résumé. */
const N = require("../interface/noyau.js"), assert = require("node:assert");
const { films, coupes, piege } = JSON.parse(require("node:fs").readFileSync(process.argv[2], "utf8"));
let jours = 0, traits = 0, ordres = 0, lectures = 0;

/* 1. Tous les jours de tous les films : rien ne dépasse le jour affiché. */
for (const film of films) {
  const F = N.indexer(film);
  for (let i = 0; i < F.n; i++) {
    const a = N.arrete(F, i);
    assert.ok(!a || a.t <= F.t[i], "preuves du futur");
    const tous = new Set(F.parId.keys()), un = new Set([N.actives(F, i)[0]?.id]);
    for (const [k, eclaires] of [tous, un, tous].entries()) {
      const S = N.scene(F, i, { eclaires, bot: N.BOTS[k] });
      assert.equal(S.fin, i);
      for (const t of [...S.traits, ...S.reperes]) {
        traits++;
        for (const [x, p] of t.points) assert.ok(x <= i + 1e-9 && Number.isFinite(p), film.paire + " " + i + " " + t.id);
        assert.ok(F.parId.get(t.id).vu <= F.t[i]);
      }
      for (const p of S.periodes) assert.ok(p.a <= i && p.de <= i);
      for (const o of S.ordres) assert.ok(o.i <= i);
      ordres += S.ordres.at(-1)?.i === i;
    }
    for (const o of N.indices(F, i)) if (!o.texte) {
      assert.ok(o.vu <= F.t[i]);
      assert.ok(o.statut === null || o.etapes.some(e => e.statut === o.statut && e.t <= F.t[i]));
    }
    /* La balance et les points des indices retombent sur la lecture écrite dans le film. */
    const l = N.lecture(F, i);
    if (l && film.courbes) { /* le film plein de trous a perdu des forces et des statuts */
      lectures++;
      const B = N.balance(F, i), points = N.indices(F, i).reduce((t, o) => t + o.sens * o.poids, 0);
      assert.ok(Math.abs(B.penche - l.score) < 0.005 * 10, "balance " + F.paire + " " + i);
      assert.ok(Math.abs(points - l.score) < 0.002, "indices " + F.paire + " " + i + " " + points + " " + l.score);
    }
    jours++;
  }
}

/* 2. Un film coupé au jour i donne exactement la même chose que le film entier lu au jour i. */
const entier = N.indexer(films[0]);
const vue = (F, i) => JSON.parse(JSON.stringify({
  scenes: N.BOTS.map(bot => N.scene(F, i, { bot, eclaires: new Set(N.actives(F, i).slice(0, 1).map(o => o.id)) })),
  bots: N.BOTS.map(bot => N.decision(F, i, bot)), lecture: N.lecture(F, i)?.score, arrete: N.arrete(F, i)?.t ?? null,
  balance: N.balance(F, i), etapes: N.etapes(F, i),
  indices: N.indices(F, i).map(({ id, nom, sens, poids, statut, preuve }) => ({ id, nom, sens, poids, statut, preuve })),
}));
for (const film of coupes) {
  const F = N.indexer(film);
  assert.deepEqual(vue(F, F.n - 1), vue(entier, F.n - 1));
}

/* 3. Un film piégé : chaque trait contient du futur. Seul le trait plat, coupé au jour i, peut sortir. */
const P = N.indexer(piege);
const S = N.scene(P, 4);
assert.deepEqual(S.traits.map(t => [t.texte, t.points]), [["plat", [[1, 10], [4, 10]]], ["zone", [[1, 9], [4, 11]]]]);
assert.equal(N.statut(P, P.parId.get("connue"), 4), "en_formation");
assert.deepEqual(N.actives(P, 4).map(o => o.id), ["connue"]);
/* Preuves datées : au jour 4, celles arrêtées au jour 6 n'existent pas. Avant tout arrêté : aucune preuve. */
const connue = P.parId.get("connue");
assert.deepEqual([0, 4, 6].map(i => N.preuve(P, connue, i)?.verdict ?? null), [null, "neutre", "utile"]);
/* Un ordre répété sans changer la mise ne compte qu'une fois ; une hausse de mise est un achat de plus. */
assert.deepEqual(P.ordres.E.map(o => [o.i, o.action, o.part]), [[1, "acheter", 0.5], [3, "renforcer", 0.8], [5, "alleger", 0.4], [7, "vendre", 0]]);
assert.deepEqual(N.scene(P, 4, { bot: "E" }).ordres.map(o => o.i), [1, 3]);
/* L'éventail part du cours du jour et s'arrête à l'horizon ; sans force prévue, il n'existe pas. */
const E = N.scene(P, 4).eventail;
assert.equal(E.bord(0, 2), P.c[4]);
assert.ok(Math.abs(Math.log(E.haut / P.c[4]) - 0.08) < 1e-9 && E.haut < E.bord(10, 2) && E.bas > E.bord(10, -2));
assert.equal(N.scene(P, 3).eventail, null);
/* « Voir la suite » révèle les bougies demandées, mais ne change pas les traits du jour. */
assert.equal(N.scene(P, 4, { suite: 3 }).fin, 7);
assert.deepEqual(N.scene(P, 4, { suite: 3 }).traits, S.traits);
console.log(JSON.stringify({ jours, traits, ordres, lectures, coupes: coupes.length }));
