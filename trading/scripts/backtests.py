"""Lance A, B, C et D sur une période, puis écrit les CSV des trades et le tableau.

Usage : .venv/bin/python scripts/backtests.py etude|finale
La période finale ne se lance qu'une fois : le script refuse si son résultat existe.
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
RESULTATS = RACINE / "resultats"
PERIODES = {"etude": ("2018-04-01", "2022-08-11"), "finale": ("2022-08-12", "2026-12-23")}
VARIANTES = {
    "TendanceA": "A tendance",
    "RegimeB": "B + régime",
    "BougiesC": "C + bougies",
    "FiguresD": "D + figures",
}
PAIRES = ("BTC/USDT", "ETH/USDT")
CAPITAL, COUT, TRADES_MIN = 2000.0, 0.0035, 30
RAISONS_MOTEUR = {
    "stop_loss": "Stop de sécurité -20 %",
    # Même vente : Freqtrade change le mot quand un renfort a remonté le stop.
    "trailing_stop_loss": "Stop de sécurité -20 %",
    "force_exit": "Fin de la période de test",
}


def perte_maximale(valeur: pd.Series) -> float:
    """Plus forte baisse depuis un sommet, en fraction, capital de départ compris."""
    sommet = valeur.cummax().clip(lower=CAPITAL)
    return float((1 - valeur / sommet).max())


def valeur_quotidienne(trades: pd.DataFrame, clotures: pd.DataFrame) -> pd.Series:
    """Valeur du portefeuille à chaque clôture, positions ouvertes comprises."""
    valeur = pd.Series(CAPITAL, index=clotures.index)
    for t in trades.itertuples():
        achat = t.amount * t.open_rate * (1 + COUT)
        vente = t.amount * t.close_rate * (1 - COUT)
        ouvert = (valeur.index >= t.open_date) & (valeur.index < t.close_date)
        valeur[ouvert] += t.amount * clotures.loc[ouvert, t.pair] - achat
        valeur[valeur.index >= t.close_date] += vente - achat
    return valeur


def valeur_reference(ouvertures: pd.DataFrame, clotures: pd.DataFrame) -> pd.Series:
    """Acheter et garder, moitié BTC moitié ETH, frais à l'achat et à la vente."""
    mise = CAPITAL / len(PAIRES)
    quantites = {p: mise / (ouvertures[p].iloc[0] * (1 + COUT)) for p in PAIRES}
    valeur = sum(quantites[p] * clotures[p] for p in PAIRES)
    valeur.iloc[-1] *= 1 - COUT
    return valeur


def reference(ouvertures: pd.DataFrame, clotures: pd.DataFrame) -> tuple[float, float]:
    """Gain net et perte maximale de « acheter et garder »."""
    valeur = valeur_reference(ouvertures, clotures)
    return float(valeur.iloc[-1] - CAPITAL), perte_maximale(valeur)


def table_trades(trades: pd.DataFrame, variante: str, periode: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "variante": variante,
            "periode": periode,
            "paire": trades["pair"],
            "date_entree": trades["open_date"].dt.strftime("%Y-%m-%d"),
            "date_sortie": trades["close_date"].dt.strftime("%Y-%m-%d"),
            "prix_entree": trades["open_rate"],
            "prix_sortie": trades["close_rate"],
            "quantite": trades["amount"],
            "mise_usdt": trades["stake_amount"].round(2),
            "gain_net_usdt": trades["profit_abs"].round(2),
            "gain_net_pct": (trades["profit_ratio"] * 100).round(2),
            "duree_jours": (trades["close_date"] - trades["open_date"]).dt.days,
            "raison_entree": trades["enter_tag"],
            "raison_sortie": trades["exit_reason"].replace(RAISONS_MOTEUR),
        }
    )


def ligne(nom: str, gain: float, perte: float, nombre: str, gagnants: str, avis: str) -> str:
    return (
        f"| {nom} | {gain:+.0f} USDT ({gain / CAPITAL:+.1%}) | -{perte:.1%} "
        f"| {nombre} | {gagnants} | {avis} |"
    )


def main(periode: str) -> None:
    from freqtrade.data.btanalysis import load_backtest_data
    from freqtrade.data.history import load_pair_history

    debut, fin = PERIODES[periode]
    rapport = RESULTATS / f"tableau_{periode}.md"
    if periode == "finale" and rapport.exists():
        sys.exit("Période finale déjà lancée : une seule fois par variante.")
    RESULTATS.mkdir(exist_ok=True)
    export = RACINE / "user_data" / "backtest_results" / periode
    export.mkdir(parents=True, exist_ok=True)
    plage = f"{debut.replace('-', '')}-{fin.replace('-', '')}"
    subprocess.run(
        [str(Path(sys.executable).with_name("freqtrade")), "backtesting"]
        + ["--config", "user_data/config.json", "--userdir", "user_data"]
        + ["--strategy-list", *VARIANTES, "--timerange", plage, "--cache", "none"]
        + ["--export", "trades", "--backtest-directory", str(export)],
        cwd=RACINE,
        check=True,
    )

    donnees = RACINE / "user_data" / "data" / "binance"
    bougies = {p: load_pair_history(p, "1d", donnees).set_index("date")[debut:fin] for p in PAIRES}
    ouvertures = pd.DataFrame({p: b["open"] for p, b in bougies.items()})
    clotures = pd.DataFrame({p: b["close"] for p, b in bougies.items()})
    if clotures.isna().any().any() or str(clotures.index[-1].date()) != fin:
        sys.exit("Données incomplètes sur la période.")

    lignes = [
        f"## {periode.capitalize()} : {debut} → {fin}",
        "",
        "| Variante | Gain net | Perte maximale | Trades | Gagnants | Lecture |",
        "|---|---|---|---|---|---|",
    ]
    for classe, nom in VARIANTES.items():
        trades = load_backtest_data(export, strategy=classe).sort_values(["open_date", "pair"])
        table_trades(trades, nom, periode).to_csv(
            RESULTATS / f"trades_{nom[0]}_{periode}.csv", index=False
        )
        valeur = valeur_quotidienne(trades, clotures)
        gain = float(trades["profit_abs"].sum())
        if abs(valeur.iloc[-1] - CAPITAL - gain) > 1:
            sys.exit(f"{nom} : valeur recalculée différente de Freqtrade.")
        avis = (
            f"moins de {TRADES_MIN} : trop peu"
            if len(trades) < TRADES_MIN
            else f"{TRADES_MIN} ou plus"
        )
        gagnants = f"{(trades['profit_abs'] > 0).mean():.0%}" if len(trades) else "-"
        lignes.append(ligne(nom, gain, perte_maximale(valeur), str(len(trades)), gagnants, avis))
    lignes.append(ligne("Acheter et garder", *reference(ouvertures, clotures), "-", "-", "-"))
    rapport.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(rapport.read_text(encoding="utf-8"))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in PERIODES:
        sys.exit(__doc__)
    main(sys.argv[1])
