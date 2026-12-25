"""Images de l'étude, pour regarder les résultats à l'œil. Écrites dans etude/images/."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from etude import reglages as r

BLEU, ORANGE, ROUGE = "#257de0", "#f47230", "#dc3c3d"
ENCRE, GRIS, GRILLE, AXE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
NOMS_MODELES = {"regression": "Régression", "arbres": "Arbres boostés"}
plt.rcParams.update(
    {
        "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"],
        "font.size": 11,
        "text.color": ENCRE,
        "axes.labelcolor": GRIS,
        "xtick.color": GRIS,
        "ytick.color": ENCRE,
        "axes.edgecolor": AXE,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "ytick.major.size": 0,
        "grid.color": GRILLE,
        "axes.axisbelow": True,
        "legend.frameon": False,
    }
)
POINTS = FuncFormatter(lambda v, _: f"{v * 100:+.3g}".replace(".", ",") if abs(v) > 1e-9 else "0")
POURCENT = FuncFormatter(lambda v, _: f"{v * 100:.0f} %")


def _finir(fig, nom: str, titre: str, sous_titre: str) -> str:
    hauteur = fig.get_figheight()
    fig.suptitle(
        titre, x=0.02, y=1 - 0.12 / hauteur, ha="left", va="top", fontsize=15, weight="bold"
    )
    fig.text(0.02, 1 - 0.47 / hauteur, sous_titre, ha="left", va="top", color=GRIS)
    r.IMAGES.mkdir(exist_ok=True)
    chemin = r.IMAGES / nom
    fig.savefig(chemin, dpi=130, facecolor="white")
    plt.close(fig)
    return str(chemin)


def _grande(largeur, hauteur, bas=0.75, gauche=0.2, colonnes=1, haut=1.05, **options):
    fig, axes = plt.subplots(1, colonnes, figsize=(largeur, hauteur), **options)
    fig.subplots_adjust(left=gauche, right=0.97, top=1 - haut / hauteur, bottom=bas / hauteur)
    return fig, axes


def univers(lignes: pd.DataFrame, entrees: dict[str, str]) -> str:
    """Quand chaque paire est cotée, et quand elle compte."""
    fin = lignes["date"].max()
    ordre = sorted(entrees, key=lambda s: (entrees[s], s), reverse=True)
    fig, ax = _grande(11, 0.27 * len(ordre) + 2, gauche=0.12)
    for i, s in enumerate(ordre):
        for _, g in lignes[lignes["paire"] == s].groupby("segment"):
            ax.plot([g["date"].iloc[0], g["date"].iloc[-1]], [i, i], color=AXE, lw=2)
            c = g[g["comptee"]]
            if len(c):
                ax.plot([c["date"].iloc[0], c["date"].iloc[-1]], [i, i], color=BLEU, lw=6)
            if g["date"].iloc[-1] < fin:
                ax.plot(g["date"].iloc[-1], i, "X", color=ROUGE, ms=9, mec="white")
    ax.plot([], [], color=BLEU, lw=6, label="comptée")
    ax.plot([], [], color=AXE, lw=2, label="cotée, mais pas encore comptée")
    ax.plot([], [], "X", color=ROUGE, ms=9, mec="white", label="cotation arrêtée")
    ax.set_yticks(range(len(ordre)), [s.removesuffix("USDT") for s in ordre])
    ax.set_ylim(-0.7, len(ordre) - 0.3)
    ax.grid(axis="x")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.35 / (0.27 * len(ordre) + 0.2)), ncol=3)
    return _finir(
        fig,
        "univers.png",
        f"{len(ordre)} paires, mortes comprises",
        "Une paire compte à partir du 1er janvier où son volume l'a fait entrer.",
    )


def preuves(verdicts: pd.DataFrame, unite: str, maximum=40) -> str:
    """Écart à la normale par indice, tous régimes : contrôle avec intervalle, apprentissage."""
    v = verdicts[(verdicts["unite"] == unite) & (verdicts["regime"] == "tous")]
    v = v[v["n_controle"].notna()].sort_values("ecart_controle")
    if len(v) > maximum:  # ceux qui ont assez de cas, puis les plus éloignés de zéro
        v = v[v["verdict"] != "trop_peu"]
        v = v[v["ecart_controle"].abs().rank(ascending=False) <= maximum]
    y = np.arange(len(v))
    fig, ax = _grande(11, 0.42 * len(v) + 2.3, gauche=0.3, bas=1.05)
    ax.axvline(0, color=AXE, lw=1.5)
    ax.hlines(y, v["ic_bas_controle"], v["ic_haut_controle"], color=BLEU, lw=2)
    ax.plot(
        v["ecart_controle"],
        y,
        "o",
        color=BLEU,
        ms=9,
        mec="white",
        label="contrôle 2022-2026, intervalle à 95 %",
    )
    ax.plot(
        v["ecart_app"], y, "D", color=ORANGE, ms=7, mec="white", label="apprentissage 2018-2022"
    )
    fleche = {1: "hausse", -1: "baisse", 0: "sans sens"}
    ax.set_yticks(
        y,
        [
            f"{t.replace('_', ' ').replace('etoile', 'étoile')} ({fleche[s]})"
            for t, s in zip(v["type"], v["sens"], strict=True)
        ],
    )
    droite = max(0.02, v["ic_haut_controle"].max())
    for i, (n, verdict) in enumerate(zip(v["n_controle"], v["verdict"], strict=True)):
        ax.text(
            droite * 1.08,
            i,
            f"{verdict.replace('_', ' ')}, n = {n:.0f}",
            va="center",
            color=GRIS,
            backgroundcolor="white",
        )
    ax.set_xlim(right=droite * 1.6)
    ax.set_ylim(-0.7, len(v) - 0.3)
    ax.xaxis.set_major_formatter(POINTS)
    ax.set_xlabel("Écart à la normale, en points de part de hausses à 10 jours")
    ax.grid(axis="x")
    fig.legend(*ax.get_legend_handles_labels(), loc="lower left", ncol=2, bbox_to_anchor=(0.01, 0))
    return _finir(
        fig,
        f"preuves_{unite}.png",
        f"Valeur de chaque indice, bougies {'jour' if unite == '1d' else '4 h'}",
        "Un trait bleu qui touche zéro : l'écart peut venir du hasard. Entre parenthèses : le sens annoncé.",
    )


def gains(bilans: dict, placebos: dict) -> str:
    """Gain de Brier de chaque modèle contre ses deux références, et placebo."""
    fig, axes = _grande(11, 4.2, bas=1.1, gauche=0.2, colonnes=2, sharey=True, sharex=True)
    fig.subplots_adjust(wspace=0.08)
    modeles = list(bilans)
    for ax, reference, titre in zip(
        axes, ("normale", "generale"), ("Contre la normale", "Contre la part générale"), strict=True
    ):
        ax.axvline(0, color=AXE, lw=1.5)
        for i, m in enumerate(modeles):
            faux = placebos[m][f"gain_contre_{reference}"]
            ax.plot(faux, np.full(len(faux), i - 0.22), "|", color=ORANGE, ms=11, mew=1.5)
            bas, haut = bilans[m][f"gain_contre_{reference}_ic"]
            ax.hlines(i + 0.12, bas, haut, color=BLEU, lw=2)
            ax.plot(
                bilans[m][f"gain_contre_{reference}"], i + 0.12, "o", color=BLEU, ms=9, mec="white"
            )
        ax.set_title(titre, loc="left", fontsize=12)
        ax.grid(axis="x")
        ax.set_ylim(-0.6, len(modeles) - 0.4)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 1000:+.0f}" if v else "0"))
        ax.set_xlabel("Gain de Brier, en millièmes (à droite de 0 = mieux)")
    axes[0].set_yticks(range(len(modeles)), [NOMS_MODELES[m] for m in modeles])
    axes[0].plot([], [], "o-", color=BLEU, label="vrai résultat, intervalle à 95 %")
    axes[0].plot(
        [], [], "|", color=ORANGE, ms=11, mew=1.5, ls="", label="placebo : résultats mélangés"
    )
    fig.legend(
        *axes[0].get_legend_handles_labels(), loc="lower left", ncol=2, bbox_to_anchor=(0.01, 0)
    )
    return _finir(
        fig,
        "gains.png",
        "La confluence fait-elle mieux que la normale ?",
        "Périodes de contrôle, 2022-08 à 2026-11. Oui seulement si le trait bleu est entier à droite de zéro, des deux côtés.",
    )


def force(resume: dict) -> str:
    """Gain du HAR contre ses trois références, puis amplitude réelle selon le rang annoncé."""
    b = resume[r.CIBLE_FORCE]["controle"]
    fig, (gauche, droite) = _grande(11, 4.4, bas=0.9, gauche=0.2, colonnes=2, haut=1.4)
    fig.subplots_adjust(wspace=0.35)
    noms = {"habitude": "Habitude", "volatilite_20": "Volatilité 20 jours", "ewma": "EWMA"}
    for i, m in enumerate(noms):
        gauche.hlines(i, *b["gain_ic"][m], color=BLEU, lw=2)
        gauche.plot(b["gain"][m], i, "o", color=BLEU, ms=9, mec="white")
    gauche.axvline(0, color=AXE, lw=1.5)
    gauche.set_yticks(range(len(noms)), list(noms.values()))
    gauche.set_ylim(-0.6, len(noms) - 0.4)
    gauche.set_title("Gain du modèle contre chaque référence", loc="left", fontsize=12)
    gauche.set_xlabel("Erreur retirée (à droite de 0 = mieux)")
    gauche.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.3g}".replace(".", ",")))
    gauche.grid(axis="x")
    rangs = b["par_rang"]
    for i, q in enumerate(rangs.values()):
        droite.hlines(i, *q["ic"], color=BLEU, lw=2)
        droite.plot(q["fois_l_habitude"], i, "o", color=BLEU, ms=9, mec="white")
    droite.axvline(1, color=AXE, lw=1.5)
    droite.set_yticks(range(len(rangs)), list(rangs))
    droite.set_ylim(-0.6, len(rangs) - 0.4)
    droite.set_title("Mouvement réel, selon le mot annoncé", loc="left", fontsize=12)
    droite.set_xlabel("Nombre de fois l'habitude de la paire")
    droite.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2g}".replace(".", ",")))
    droite.grid(axis="x")
    return _finir(
        fig,
        "force.png",
        "La force du mouvement se prévoit-elle ?",
        "Écart-type des 10 jours suivants, périodes de contrôle 2022-08 à 2026-11. Traits : intervalles à 95 %.",
    )


def calibration(bilans: dict) -> str:
    """Probabilité annoncée contre part de hausses vue, par dixième des prévisions."""
    fig, axes = _grande(
        11, 5.6, gauche=0.08, colonnes=len(bilans), haut=1.35, sharex=True, sharey=True
    )
    for ax, (m, b) in zip(np.atleast_1d(axes), bilans.items(), strict=True):
        annonce = [q["annonce"] for q in b["calibration"]]
        ax.plot([0, 1], [0, 1], color=AXE, lw=1.5, ls="--")
        ax.vlines(
            annonce, *zip(*[q["ic"] for q in b["calibration"]], strict=True), color=BLEU, lw=2
        )
        ax.plot(annonce, [q["vu"] for q in b["calibration"]], "o", color=BLEU, ms=9, mec="white")
        ax.axhline(b["hausses"], color=ORANGE, lw=1.5)
        ax.text(0.745, b["hausses"] + 0.006, "part réelle", color=GRIS, ha="right", fontsize=10)
        ax.set_title(
            f"{NOMS_MODELES[m]} : AUC {b['auc']:.3f}".replace(".", ","), loc="left", fontsize=12
        )
        ax.set_xlabel("Probabilité de hausse annoncée")
        ax.xaxis.set_major_formatter(POURCENT)
        ax.yaxis.set_major_formatter(POURCENT)
        ax.grid()
    vus = [v for b in bilans.values() for q in b["calibration"] for v in q["ic"]]
    axes[0].set_xlim(0.25, 0.75)
    axes[0].set_ylim(min(0.25, *vus) - 0.02, max(0.75, *vus) + 0.02)
    axes[0].set_ylabel("Part de hausses vue")
    return _finir(
        fig,
        "calibration.png",
        "Quand le modèle dit 60 %, est-ce vrai 60 % du temps ?",
        "Périodes de contrôle. Dix groupes de prévisions. Sur la diagonale en tirets : parfaitement calibré.",
    )
