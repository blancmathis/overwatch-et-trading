"""Ce qu'un bot en direct tient vraiment, d'après les ordres de sa base.

La page « Dans la tête du bot » et le carnet lisent la même fonction : ils ne peuvent pas se
contredire. Une journée va de minuit à minuit UTC, et tout est compté à sa clôture.
"""

from types import SimpleNamespace

import pandas as pd
from backtests import CAPITAL, PAIRES, RAISONS_MOTEUR

from analyse import regles

JOUR = pd.Timedelta(days=1)
ARRETS = ("stop_loss", "trailing_stop_loss")  # deux noms de Freqtrade pour la même vente
VENTES_MOTEUR = RAISONS_MOTEUR | {
    "force_exit": "Vente demandée à la main",
    "emergency_exit": "Vente d'urgence",
}


def ordres_du_trade(t, ordres: pd.DataFrame) -> list[SimpleNamespace]:
    """Les ordres exécutés d'un trade. Sans aucun ordre noté, le trade vaut un achat et une vente."""
    siens = ordres[ordres["trade"] == t.id]
    if siens.empty:
        achat = SimpleNamespace(
            achat=1, date=t.open_date, prix=t.open_rate, quantite=t.amount, raison=t.enter_tag
        )
        vente = SimpleNamespace(
            achat=0, date=t.close_date, prix=t.close_rate, quantite=t.amount, raison=t.exit_reason
        )
        siens = [achat] if t.is_open else [achat, vente]
    else:
        faits = siens[(siens["en_cours"] == 0) & (siens["quantite"] > 0)]
        siens = [SimpleNamespace(**o) for o in faits.to_dict("records")]
    for o in siens:
        # Signé : ce que l'ordre a pris ou rendu à l'argent libre, frais compris.
        o.montant = o.quantite * o.prix
        o.frais = o.montant * (t.fee_open if o.achat else t.fee_close)
        o.flux = -(o.montant + o.frais) if o.achat else o.montant - o.frais
    if siens and not t.is_open and not siens[-1].achat:
        siens[-1].raison = t.exit_reason or siens[-1].raison
    return siens


def premier_jour(depart: str) -> pd.Timestamp:
    """La première clôture que le bot a pu lire : la dernière avant son départ."""
    return pd.Timestamp(depart).tz_convert(None).normalize() - JOUR


def _tenu(ordres: list) -> float:
    """Quantité restante. Les poussières d'arrondi valent zéro."""
    achats = sum(o.quantite for o in ordres if o.achat)
    reste = achats - sum(o.quantite for o in ordres if not o.achat)
    return reste if reste > 1e-6 * achats else 0.0


def _stop(t, faits: list, complet: bool) -> float | None:
    """Celui de la base ; pour un jour passé, refait avec les ordres connus ce jour-là."""
    if complet and t.is_open:
        return float(t.stop_loss)
    stop, quantite, moyen = None, 0.0, 0.0
    for o in faits:
        if o.achat:
            moyen = (moyen * quantite + o.montant) / (quantite + o.quantite)
            stop = regles.monter_stop(stop, moyen)
        quantite += o.quantite if o.achat else -o.quantite
    return stop


def a_la_cloture(bot: str, base: dict, paire: str, jour: pd.Timestamp, clotures: dict) -> dict:
    """Part tenue, stop et ordres du bot sur une paire, à la clôture de `jour`.

    `clotures` : par paire, une série indexée par jour, sans fuseau. E et F ont une poche fixe par
    crypto. A partage tout son capital en deux à chaque achat : sa moitié suit son capital.
    """
    fin = jour + JOUR
    flux, valeurs = dict.fromkeys(PAIRES, 0.0), dict.fromkeys(PAIRES, 0.0)
    stop, vendu, du_jour, apres = None, None, [], []
    for t in base["trades"].itertuples():
        tous = ordres_du_trade(t, base["ordres"])
        faits = [o for o in tous if o.date < fin]
        flux[t.pair] += sum(o.flux for o in faits)
        reste = _tenu(faits)
        valeurs[t.pair] += reste * float(clotures[t.pair][jour])
        if t.pair != paire:
            continue
        apres += tous[len(faits) :]
        if reste:
            stop = _stop(t, faits, len(faits) == len(tous))
        for k, o in enumerate(faits):
            if o.date < jour:
                continue
            avant, ensuite = _tenu(faits[:k]), _tenu(faits[: k + 1])
            if o.achat:
                action = "renforcer" if avant else "acheter"
            else:
                action = "alleger" if ensuite else "vendre"
            if o.raison in ARRETS:
                vendu = float(o.prix)
            raison = VENTES_MOTEUR.get(o.raison, o.raison or "")
            du_jour.append({"action": action, "prix": float(o.prix), "raison": raison})
    if bot == "A":
        poche = (CAPITAL + sum(flux.values()) + sum(valeurs.values())) / len(PAIRES)
    else:
        poche = CAPITAL / len(PAIRES) + flux[paire] + valeurs[paire]
    return {
        "part_tenue": regles.part(valeurs[paire], poche) if poche > 0 else 0.0,
        "stop": stop,
        "vendu_au_stop": vendu,
        "ordres": du_jour,
        "ordres_apres": len(apres),
    }


def jours_reels(bot: str, base: dict | None, paire: str, clotures: dict) -> dict[str, dict]:
    """Par date, l'état du bot depuis son vrai départ. Vide s'il n'est pas lancé."""
    if not base or not base["depart"]:
        return {}
    dates = clotures[paire].index
    return {
        f"{jour:%Y-%m-%d}": a_la_cloture(bot, base, paire, jour, clotures)
        for jour in dates[dates >= premier_jour(base["depart"])]
    }
