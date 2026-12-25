/* Contrôle de la page dans un navigateur sans fenêtre.
   Usage : python -m interface.exemple DOSSIER && python tests/carnet_exemple.py DOSSIER
           && CHROME=... node interface/controle.cjs DOSSIER [CAPTURES]
   PLAYWRIGHT : chemin de playwright-core (par défaut ~/node_modules/playwright-core).
   Avec les vrais films : python -m interface.exemple DOSSIER site/films.json.gz.
   Vérifie : aucun appel réseau, aucune erreur JS, rien du futur au pixel près, aucun nom superposé, vitesse, trois tailles. */
const path = require("node:path"), fs = require("node:fs"), os = require("node:os"), assert = require("node:assert");
const { chromium } = require(process.env.PLAYWRIGHT ?? path.join(os.homedir(), "node_modules/playwright-core"));
const dossier = path.resolve(process.argv[2] ?? "site"), captures = path.resolve(process.argv[3] ?? path.join(dossier, "captures-analyse"));
const TAILLES = { ordinateur: [1440, 900], tablette: [820, 1180], mobile: [390, 844] };

(async () => {
  fs.mkdirSync(captures, { recursive: true });
  const nav = await chromium.launch({ headless: true, executablePath: process.env.CHROME || undefined });
  const fautes = [];
  async function ouvrir(nom, taille = "ordinateur", theme = "light", plus = {}) {
    const [width, height] = TAILLES[taille], tactile = taille !== "ordinateur";
    const c = await nav.newContext({ viewport: { width, height }, colorScheme: theme, locale: "fr-FR", deviceScaleFactor: tactile ? 2 : 1, hasTouch: tactile, isMobile: tactile, ...plus });
    const p = await c.newPage();
    p.on("pageerror", e => fautes.push("JS " + e.stack));
    p.on("console", m => m.type() === "error" && fautes.push("console " + m.text()));
    p.on("request", r => /^(file|data|blob):/.test(r.url()) || fautes.push("réseau " + r.url()));
    const t = Date.now();
    await p.goto("file://" + path.join(dossier, nom + ".html"));
    if (!nom.endsWith("index")) await p.evaluate(() => pret);
    p.ouverture = Date.now() - t;
    return p;
  }
  const pose = p => p.waitForFunction(() => !prevu && !etat.lecture, null, { polling: 60 });
  const photo = async (p, nom, o = {}) => { await pose(p); await p.waitForTimeout(550); await p.screenshot({ path: path.join(captures, nom + ".png"), ...o }); };

  /* La largeur demandée, pas innerWidth : sur mobile, un contenu trop large agrandit innerWidth avec lui. */
  const sansDebord = async (p, taille, nom) => {
    const trop = await p.evaluate(() => document.documentElement.scrollWidth) - TAILLES[taille][0];
    assert.ok(trop <= 0, nom + " déborde de " + trop + " px");
  };

  /* 1. Trois tailles, clair et sombre */
  for (const taille of Object.keys(TAILLES)) for (const theme of ["light", "dark"]) {
    const p = await ouvrir("analyse", taille, theme), nom = taille + (theme === "light" ? "-clair" : "-sombre");
    await sansDebord(p, taille, nom);
    await photo(p, nom); await photo(p, nom + "-entier", { fullPage: true });
    /* Le jour le plus calme et le jour le plus chargé de la dernière année */
    for (const [jour, sens] of [["calme", 1], ["charge", -1]]) {
      await p.evaluate(sens => { const n = i => Noyau.actives(F, i).length; aller([...Array(365).keys()].map(k => F.n - 1 - k).sort((a, b) => sens * (n(a) - n(b)))[0]); }, sens);
      await photo(p, nom + "-" + jour);
    }
    await p.evaluate(() => { for (const d of document.querySelectorAll("details")) d.open = true; });
    await p.waitForTimeout(200);
    assert.equal(await p.evaluate(() => document.querySelectorAll(".fiche .figurine").length), await p.evaluate(() => TYPES.length));
    await sansDebord(p, taille, nom + " lexique");
    assert.ok(await p.evaluate(() => [...document.querySelectorAll("#bots .cellule, #prouve, .trois article, .pierre")].every(e => e.scrollWidth <= e.clientWidth + 1 || !e.clientWidth)), nom + " : un texte sort de sa case");
    await p.click("#suivre"); await p.evaluate(() => allerEtape(2, false)); await photo(p, nom + "-raisonnement");
    await p.context().close();
  }

  /* 2. Rien du futur, au pixel près : film entier au jour i contre film coupé au jour i */
  let compares = 0;
  {
    const p = await ouvrir("analyse-futur", "ordinateur", "light", { reducedMotion: "reduce" });
    const ecarts = await p.evaluate(() => {
      const lire = () => { dessiner(); dessiner(); return { image: toile.toDataURL(), texte: ["parole", "bots", "verdict-lecture", "indices", "etapes", "balance", "prouve", "equipe", "force", "prevision", "scenarios", "lecture"].map(id => $(id).outerHTML).join("\n").replace(/ tombe| class=""/g, "") }; };
      const etats = [() => {}, () => { etat.niveau = "complet"; rafraichir(); }, () => montres[0] && epingler(montres[0].id), ...["A", "E", "F"].map(bot => () => { etat.epingle = null; etat.bot = bot; rafraichir(); }), ...[0, 1, 2, 3, 5, 8, 9, 10].map(k => () => allerEtape(k, false))];
      const voir = (f, i) => { etat.niveau = "simple"; ouvrir(f); aller(i); return etats.map(e => { e(); return lire(); }); };
      const r = [];
      for (let f = 1; f < films.length; f++) {
        const i = films[f].n - 1, a = voir(0, i), b = voir(f, i);
        a.forEach((x, k) => r.push([i, k, x.image === b[k].image, x.texte === b[k].texte]));
      }
      /* Témoin : un jour de plus doit changer l'image, sinon la comparaison ne prouve rien. */
      const i = films[1].n - 1;
      return { r, temoin: voir(0, i)[0].image !== voir(0, i + 1)[0].image };
    });
    compares = ecarts.r.length;
    assert.ok(ecarts.temoin, "la comparaison d'images ne voit rien");
    const mauvais = ecarts.r.filter(x => !x[2] || !x[3]);
    assert.equal(mauvais.length, 0, "film entier et film coupé diffèrent [jour, vue, image, texte] : " + JSON.stringify(mauvais.slice(0, 9)));
    await p.context().close();
  }

  /* 2 bis. Aucun nom sur une bougie, un ordre ou un autre nom, dans « L'essentiel ». Un seul nom par dessin. */
  const etiquetees = {};
  for (const taille of Object.keys(TAILLES)) {
    const p = await ouvrir("analyse", taille, "light", { reducedMotion: "reduce" });
    const r = await p.evaluate(() => {
      const r = { jours: 0, noms: 0, chocs: [], doubles: [] };
      for (let f = 0; f < films.length; f++) {
        ouvrir(f);
        for (let i = F.n - 1; i > 250; i -= 5) for (const bot of ["A", "F"]) {
          etat.bot = bot; aller(i); dessiner(); r.jours++; r.noms += poses.length;
          const { x, y, de, fin, pas, W, HP } = geo, demi = Math.max(1, Math.min(13, pas * 0.66)) / 2;
          const touche = (a, x0, y0, x1, y1) => a.x < x1 && a.x + a.w > x0 && a.y < y1 && a.y + a.h > y0;
          poses.forEach((a, k) => {
            const ou = F.paire + " " + new Date(F.t[i]).toISOString().slice(0, 10) + " " + a.texte;
            if (a.x < 0 || a.y < 0 || a.x + a.w > W || a.y + a.h > HP) r.chocs.push(ou + " / bord");
            for (const b of poses.slice(k + 1)) if (touche(a, b.x, b.y, b.x + b.w, b.y + b.h)) r.chocs.push(ou + " / " + b.texte);
            for (let j = de; j <= fin; j++) if (touche(a, x(j) - demi, y(F.h[j]), x(j) + demi, y(F.b[j]))) { r.chocs.push(ou + " / bougie"); break; }
          });
          const ids = poses.map(a => a.id).filter(Boolean);
          if (new Set(ids).size !== ids.length || poses.some(a => a.texte.includes("…"))) r.doubles.push([F.paire, i]);
        }
      }
      return r;
    });
    assert.deepEqual([r.chocs.slice(0, 9), r.doubles.slice(0, 9)], [[], []], taille + " : noms superposés ou doublés");
    etiquetees[taille] = { jours: r.jours, noms: r.noms };
    await p.context().close();
  }

  /* 3. Cas limites : tout parcourir sans erreur */
  {
    const p = await ouvrir("analyse-cas");
    await photo(p, "cas-vide");
    for (const [k, nom] of [[1, "cas-charge"], [2, "cas-null"]]) {
      await p.click('#films label:nth-child(' + (k + 1) + ')');
      await p.click('#niveaux label:nth-child(2)');
      await photo(p, nom);
    }
    await p.evaluate(() => { for (let i = 0; i < F.n; i++) { aller(i); etat.niveau = i % 2 ? "simple" : "complet"; for (let k = 0; k < 11; k++) { allerEtape(k, false); dessiner(); } voirSuite(); dessiner(); for (const o of [...montres]) { epingler(o.id); dessiner(); } } });
    await p.context().close();
  }

  /* 4. Vitesse : trois ans, 2 paires, 40 observations ; ouverture sur une machine quatre fois plus lente */
  const vitesse = {};
  {
    const mesurer = p => p.evaluate(() => {
      etat.niveau = "complet"; rafraichir(); zoomer(1510); for (let k = 0; k < 80; k++) dessiner();
      const temps = f => { const t = performance.now(); for (let k = 0; k < 40; k++) f(k); return Math.round((performance.now() - t) / 40 * 10) / 10; };
      const image = temps(() => { dessiner(); g.getImageData(0, 0, 1, 1); }), fin = F.n - 1;
      return { image_ms: image, jour_ms: temps(k => { aller(fin - k); dessiner(); }), actives: Noyau.actives(F, fin).length, bougies: F.n };
    });
    let p = await ouvrir("analyse-cas"); await p.evaluate(() => ouvrir(1)); vitesse.charge = await mesurer(p); await p.context().close();
    p = await ouvrir("analyse"); vitesse.exemple = await mesurer(p);
    vitesse.ouverture_ms = p.ouverture;
    const lent = await nav.newContext({ viewport: { width: 1440, height: 900 } }), q = await lent.newPage();
    await (await lent.newCDPSession(q)).send("Emulation.setCPUThrottlingRate", { rate: 4 });
    const t = Date.now(); await q.goto("file://" + path.join(dossier, "analyse.html")); await q.evaluate(() => pret);
    vitesse.ouverture_lente_ms = Date.now() - t; await lent.close();
    assert.ok(vitesse.ouverture_ms < 2000 && vitesse.ouverture_lente_ms < 2000, JSON.stringify(vitesse));
    /* La lecture « Rapide » pendant deux secondes : aucune image perdue de vue. */
    vitesse.lecture = await p.evaluate(() => new Promise(fin => { etat.niveau = "simple"; aller(200); etat.vitesse = "24"; const t = []; lecture(true); const f = u => { t.push(u); if (u - t[0] < 2000) requestAnimationFrame(f); else { lecture(false); const e = t.slice(1).map((v, k) => v - t[k]).sort((a, b) => a - b); fin({ images_par_s: Math.round(1000 * e.length / (t.at(-1) - t[0])), pire_ms: Math.round(e.at(-1)) }); } }; requestAnimationFrame(f); }));
    assert.ok(vitesse.lecture.images_par_s >= 50, JSON.stringify(vitesse));
    assert.ok(vitesse.charge.image_ms < 16 && vitesse.charge.jour_ms < 50, JSON.stringify(vitesse));
    await p.context().close();
  }

  /* 5. La lecture animée, le survol, le clavier, la suite */
  {
    const p = await ouvrir("analyse");
    const jour = d => p.evaluate(d => { etat.niveau = "simple"; aller(Noyau.position(F, Noyau.ms(d))); }, d);
    await jour("2026-08-02"); await p.click('#vitesses label:nth-child(2)'); await p.focus("#toile"); await p.keyboard.press(" ");
    for (let k = 1; k <= 8; k++) { await p.waitForTimeout(700); await p.screenshot({ path: path.join(captures, "lecture-" + k + ".png") }); }
    await p.keyboard.press(" ");
    const avant = await p.evaluate(() => etat.i); await p.keyboard.press("ArrowRight");
    assert.equal(await p.evaluate(() => etat.i), avant + 1);
    await p.click('#bots label:nth-child(2)'); assert.equal(await p.evaluate(() => etat.bot), "E"); await photo(p, "bot-prudent");
    await p.click('#bots label:nth-child(3)');
    /* Le dernier jour où une zone est dessinée */
    await p.evaluate(() => { let i = F.n - 2; while (i && !(aller(i), dessiner(), cibles.some(c => c.forme === "zone" && c.pts[1][0] - Math.max(0, c.pts[0][0]) > 60))) i--; });
    await photo(p, "jour-zone");
    /* Un point de la zone que rien d'autre ne couvre */
    const [x, y] = await p.evaluate(() => { const c = cibles.find(c => c.forme === "zone" && c.pts[1][0] - Math.max(0, c.pts[0][0]) > 60), r = toile.getBoundingClientRect(), Y = (c.pts[0][1] + c.pts[1][1]) / 2;
      for (let X = Math.max(4, c.pts[0][0] + 4); X < c.pts[1][0]; X += 4) if (sous(X, Y, 9) === c.id) return [r.left + X, r.top + Y]; });
    await p.mouse.move(x, y); await photo(p, "survol");
    assert.equal(await p.locator(".indice.la").count(), 1, "le survol du graphique éclaire la liste");
    await p.mouse.click(x, y); await p.mouse.move(5, 5); await photo(p, "indice-ouvert");
    await p.click("#suite"); await p.waitForTimeout(1500); await photo(p, "suite");
    await p.click("#suite"); await p.click("#suivre"); assert.equal(await p.evaluate(() => etat.auto), true);
    await p.click("#e-pause");
    for (let k = 0; k < 11; k++) { await p.evaluate(k => allerEtape(k, false), k); await photo(p, "raisonnement-" + String(k + 1).padStart(2, "0")); }
    await p.keyboard.press("Escape"); assert.equal(await p.evaluate(() => etat.pas), null);
    await p.context().close();
  }
  {
    const p = await ouvrir("analyse", "mobile");
    await p.evaluate(() => document.querySelector(".indice button").scrollIntoView({ block: "end" }));
    await p.tap(".indice button"); await photo(p, "mobile-indice");
    await p.context().close();
  }

  /* 5 bis. Rejeu ou réel, bougies hors ligne, modèle périmé : dit en haut de la page, au bon jour. */
  {
    const p = await ouvrir("analyse");
    const lire = () => p.evaluate(() => ({ avis: $("avis").textContent, alertes: $("alertes").textContent, titre: $("parole").textContent, prouve: $("prouve").textContent }));
    await p.evaluate(() => {
      const film = films[0].film; delete film.exemple;
      film.donnees = { fraiches: false, telechargees_le: "2026-12-24T18:02:00+00:00", derniere_bougie: "2026-12-23", rejeu_depuis: "2022-08-12", departs_reels: {}, bases_illisibles: ["E"], modele_jusqu_au: "2026-11-01", prevision_perimee: true };
      ouvrir(0); aller(F.n - 31); /* les vrais bots sont partis plus tard */
    });
    let vu = await lire();
    assert.match(vu.avis, /^Rejeu, argent fictif\. .*auraient fait depuis le 12 août 2022/);
    assert.match(vu.titre, /aurai(t|ent) /);
    assert.match(vu.alertes, /hors ligne depuis le 24 déc\. 2026 à 19:02/); assert.match(vu.alertes, /périmé : il n’apprend plus depuis le 1er nov\. 2026/); assert.match(vu.alertes, /Base illisible : Prudent/);
    assert.match(vu.prouve, /Périmé depuis le 1er nov\./);
    await photo(p, "alertes");
    await p.evaluate(() => { films[0].film.donnees.fraiches = true; aller(F.n - 1 - 90); }); vu = await lire();
    assert.ok(!/hors ligne|périmé/i.test(vu.alertes + vu.prouve), "un jour d'avant la fin du modèle n'est pas périmé");
    await p.context().close();
  }

  /* 6. Le carnet : trois bots, un seul, aucun ; trois tailles, clair et sombre */
  for (const cas of ["charge", "absent", "vide"]) for (const taille of Object.keys(TAILLES)) for (const theme of ["light", "dark"]) {
    const p = await ouvrir(cas + "/index", taille, theme), nom = "carnet-" + cas + "-" + taille + (theme === "light" ? "-clair" : "-sombre");
    await sansDebord(p, taille, nom);
    await p.evaluate(() => { for (const d of document.querySelectorAll("details")) d.open = true; });
    await sansDebord(p, taille, nom + " ordres ouverts");
    assert.deepEqual(await p.evaluate(() => [...document.querySelectorAll("#vue-direct table")].filter(t => t.getBoundingClientRect().right > t.parentElement.getBoundingClientRect().right + 1).map(t => t.className)), [], nom + " : une table sort de sa colonne");
    await p.screenshot({ path: path.join(captures, nom + ".png"), fullPage: true });
    const vu = await p.evaluate(() => ({ lignes: document.querySelectorAll("#d-ouverts tbody tr, #d-fermes tbody tr").length, courbes: document.querySelectorAll("#d-courbe path.bot").length, onglet: !!document.querySelector('#vues a[href="analyse.html"]') }));
    assert.deepEqual(vu, { charge: { lignes: 6, courbes: 3, onglet: true }, absent: { lignes: 0, courbes: 1, onglet: true }, vide: { lignes: 0, courbes: 0, onglet: false } }[cas], nom);
    await p.click("#vues label:nth-child(2)"); await sansDebord(p, taille, nom + " tests passés");
    await p.context().close();
  }
  {
    /* Le survol lit la courbe, puis aller et retour entre les deux pages */
    const p = await ouvrir("charge/index"), b = await p.locator("#d-courbe").boundingBox();
    await p.mouse.move(b.x + b.width / 2, b.y + 100);
    assert.equal(await p.locator("#d-curseur circle").count(), 4);
    assert.match(await p.locator("#d-lecture time").textContent(), /2026$/);
    await p.screenshot({ path: path.join(captures, "carnet-survol.png") });
    await p.click('#vues a[href="analyse.html"]'); await p.evaluate(() => pret);
    await p.click('nav a[href="index.html#A-etude"]');
    await p.waitForFunction(() => !document.getElementById("vue-tests").hidden);
    await p.context().close();
  }

  await nav.close();
  assert.deepEqual(fautes, []);
  console.log(JSON.stringify({ vues_comparees: compares, etiquettes: etiquetees, vitesse, captures }, null, 1));
})().catch(e => { console.error(e); process.exit(1); });
