"""Rejoue A, E et F sur les deux périodes déjà vues, puis écrit resultats_nuit/.

Usage : .venv/bin/python scripts/backtests_nuit.py
Règles : resultats_nuit/REGLES.md, écrites avant le premier lancement. Rien ne se règle ici.
"""

import json
import subprocess
import sys

import pandas as pd
from backtests import (
    CAPITAL,
    COUT,
    PAIRES,
    PERIODES,
    RACINE,
    RAISONS_MOTEUR,
    perte_maximale,
    valeur_reference,
)

SORTIE = RACINE / "resultats_nuit"
BOTS = {"TendanceA": "A", "PrudentE": "E", "TraderF": "F"}
NOMS = {"A": "A Suiveur de tendance", "E": "E Prudent", "F": "F Trader graphique"}
PREMIERE_BOUGIE = "2017-08-17"
CONFIG = ["user_data/config.json"]
POCHES = [*CONFIG, "user_data/config_poches.json"]


def lancer(classes: list[str], configs: list[str], periode: str) -> pd.DataFrame:
    """Les ordres de Freqtrade, une ligne par ordre exécuté."""
    from freqtrade.data.btanalysis import load_backtest_data

    debut, fin = PERIODES[periode]
    dossier = RACINE / "user_data" / "backtest_results" / f"nuit_{periode}_{'_'.join(classes)}"
    dossier.mkdir(parents=True, exist_ok=True)
    # Tout l'historique avant la période, comme en direct : le score en dépend.
    chauffe = (pd.Timestamp(debut) - pd.Timestamp(PREMIERE_BOUGIE)).days
    (dossier / "chauffe.json").write_text(json.dumps({"startup_candle_count": chauffe}))
    options = [x for c in [*configs, str(dossier / "chauffe.json")] for x in ("--config", c)]
    subprocess.run(
        [str(RACINE / ".venv/bin/freqtrade"), "backtesting", *options, "--userdir", "user_data"]
        + ["--strategy-list", *classes, "--cache", "none", "--export", "trades"]
        + ["--timerange", f"{debut.replace('-', '')}-{fin.replace('-', '')}"]
        + ["--backtest-directory", str(dossier)],
        cwd=RACINE,
        check=True,
    )
    lignes = []
    for classe in classes:
        trades = load_backtest_data(dossier, strategy=classe)
        for numero, t in enumerate(trades.sort_values(["open_date", "pair"]).itertuples(), 1):
            quantite = 0.0
            for k, o in enumerate(t.orders):
                achat, dernier = o["ft_is_entry"], k == len(t.orders) - 1
                quantite += o["amount"] if achat else -o["amount"]
                action = "acheter" if achat else "vendre" if dernier else "alleger"
                raison = t.enter_tag if k == 0 else t.exit_reason if dernier else o["ft_order_tag"]
                lignes.append(
                    {
                        "bot": BOTS[classe],
                        "periode": periode,
                        "trade": numero,
                        "paire": t.pair,
                        "date": pd.Timestamp(o["order_filled_timestamp"], unit="ms").date(),
                        "action": action,
                        "prix": o["safe_price"],
                        "quantite": o["amount"],
                        "quantite_apres": 0.0 if action == "vendre" else quantite,
                        "montant_usdt": round(o["amount"] * o["safe_price"], 2),
                        "raison": RAISONS_MOTEUR.get(raison, raison),
                    }
                )
        total = valeur_quotidienne(pd.DataFrame(lignes).query("bot == @BOTS[@classe]"), periode)
        if abs(total.iloc[-1] - CAPITAL - trades["profit_abs"].sum()) > 1:
            sys.exit(f"{classe} : valeur recalculée différente de Freqtrade.")
    return pd.DataFrame(lignes)


def bougies(periode: str) -> dict[str, pd.DataFrame]:
    from freqtrade.data.history import load_pair_history

    debut, fin = PERIODES[periode]
    dossier = RACINE / "user_data" / "data" / "binance"
    tables = {p: load_pair_history(p, "1d", dossier).set_index("date")[debut:fin] for p in PAIRES}
    for p, b in tables.items():
        if len(b) != len(pd.date_range(debut, fin)):
            sys.exit(f"{p} : bougies incomplètes.")
    return tables


def valeur_quotidienne(ordres: pd.DataFrame, periode: str) -> pd.Series:
    """Argent libre plus positions, à chaque clôture. Frais comptés à chaque ordre."""
    tables = bougies(periode)
    valeur = pd.Series(CAPITAL, index=tables[PAIRES[0]].index)
    for o in ordres.itertuples():
        s = 1 if o.action == "acheter" else -1
        depuis = valeur.index >= pd.Timestamp(o.date, tz="UTC")
        montant = o.prix * o.quantite
        valeur[depuis] += (
            s * o.quantite * tables[o.paire]["close"][depuis] - s * montant - COUT * montant
        )
    return valeur


def mesures(valeur: pd.Series) -> dict:
    final, jours = valeur.iloc[-1] / CAPITAL, len(valeur)
    annuel, perte = final ** (365.25 / jours) - 1, perte_maximale(valeur)
    return {"final": final, "annuel": annuel, "perte": perte, "rapport": annuel / perte}


def tableau(periode: str, ordres: pd.DataFrame) -> tuple[list[str], dict]:
    debut, fin = PERIODES[periode]
    tables = bougies(periode)
    prix = [pd.DataFrame({p: b[k] for p, b in tables.items()}) for k in ("open", "close")]
    resultats = {b: mesures(valeur_quotidienne(ordres[ordres["bot"] == b], periode)) for b in NOMS}
    garder = mesures(valeur_reference(*prix))
    lignes = [
        f"## {debut} → {fin} (période déjà vue)",
        "",
        "| Bot | Gain net | Gain par an | Perte maximale | Rapport | Trades | Ordres |",
        "|---|---|---|---|---|---|---|",
    ]
    for b, m in [*resultats.items(), (None, garder)]:
        siens = ordres[ordres["bot"] == b]
        compte = f"{siens['trade'].nunique()} | {len(siens)}" if b else "- | -"
        lignes.append(
            f"| {NOMS.get(b, 'Acheter et garder')} | {CAPITAL * (m['final'] - 1):+.0f} USDT "
            f"({m['final'] - 1:+.1%}) | {m['annuel']:+.1%} | -{m['perte']:.1%} "
            f"| {m['rapport']:.2f} | {compte} |"
        )
    return [*lignes, ""], resultats


def verdict(bot: str, resultats: dict[str, dict]) -> str:
    """Critère fixé avant : perte plus faible et rapport plus élevé que A, sur les deux périodes."""
    manques = []
    for periode, r in resultats.items():
        if r[bot]["perte"] >= r["A"]["perte"]:
            manques.append(f"perte maximale pas plus faible ({periode})")
        if r[bot]["rapport"] <= r["A"]["rapport"]:
            manques.append(f"rapport pas plus élevé ({periode})")
    if manques:
        return f"- {NOMS[bot]} : **pas meilleur que A**. {' ; '.join(manques).capitalize()}."
    return f"- {NOMS[bot]} : **meilleur que A** selon le critère, sur des périodes déjà vues."


def main() -> None:
    rapport, resultats = ["# A, E et F sur le passé", ""], {}
    rapport += [
        "Périodes déjà vues : ces chiffres ne prouvent rien. Le vrai test est la simulation en direct.",
        "Règles fixées avant : [REGLES.md](REGLES.md). Frais de 0,35 % par ordre compris.",
        "",
    ]
    for periode in PERIODES:
        ordres = pd.concat(
            [
                lancer(["TendanceA"], CONFIG, periode),
                lancer(["PrudentE", "TraderF"], POCHES, periode),
            ],
            ignore_index=True,
        )
        for bot, siens in ordres.groupby("bot"):
            siens.to_csv(SORTIE / f"ordres_{bot}_{periode}.csv", index=False)
        lignes, resultats[periode] = tableau(periode, ordres)
        rapport += lignes
    rapport += ["## Critère", "", *(verdict(b, resultats) for b in ("E", "F"))]
    (SORTIE / "TABLEAU.md").write_text("\n".join(rapport) + "\n", encoding="utf-8")
    print("\n".join(rapport))


if __name__ == "__main__":
    main()
