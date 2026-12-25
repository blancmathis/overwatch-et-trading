"""Planche d'images : un vrai cas dessiné par type, pour juger à l'œil.

uv run --frozen --with matplotlib python -m analyse.planche [types ou familles...]
Lit analyse/data/*.feather (voir README du dossier) et écrit analyse/data/planche/. Hors Git.
"""

import argparse
import re
from pathlib import Path

import pandas as pd

from .base import REGISTRE, SANS_FIN, Donnees
from .film import observer

DOSSIER = Path(__file__).parent / "data"
HAUSSE, BAISSE, TRAIT = "#1a9a6c", "#d2493f", "#2458c5"
COULEURS = {
    "support": HAUSSE,
    "creux": HAUSSE,
    "resistance": BAISSE,
    "sommet": BAISSE,
    "contour": "#8a5cd6",
    "structure": "#8a5cd6",
    "cou": "#d98200",
    "fibonacci": "#d98200",
    "resserrement": "#888888",
}


def dessiner(ax, d: Donnees, o, titre: str) -> None:
    fin = min(o.fin, d.n - 1) if o.fin < SANS_FIN else d.n - 1
    marge = max(12, (min(fin, o.vu + 60) - o.debut) // 4)
    depart = min([o.debut, *(int(i) for z in o.dessins for i, _ in z.points)])
    a, b = max(0, depart - marge), min(d.n, min(fin, o.vu + 60) + marge)
    x = range(a, b)
    couleurs = [HAUSSE if d.c[t] >= d.o[t] else BAISSE for t in x]
    ax.vlines(x, d.l[a:b], d.h[a:b], color=couleurs, lw=0.7, alpha=0.8)
    largeur = max(1.0, 330 / (b - a))
    ax.vlines(x, d.o[a:b], d.c[a:b], color=couleurs, lw=largeur, alpha=0.8)
    limites = ax.get_ylim()
    for t, statut in o.etapes:
        if t < b:
            ax.axvline(t, color="#999999", lw=0.8, ls="--")
            ax.text(t, 0.01, statut, rotation=90, fontsize=6, transform=ax.get_xaxis_transform())
    for nom, y, c in (
        ("déclencheur", o.declencheur, "#d98200"),
        ("invalidation", o.invalidation, BAISSE),
        ("objectif", o.objectif, HAUSSE),
    ):
        if y is not None:
            ax.hlines(y, o.vu, b, color=c, lw=0.9, ls=":")
            ax.text(b, y, nom, fontsize=6, color=c, ha="right", va="bottom")
    for z in o.dessins:
        c = COULEURS.get(z.role, TRAIT)
        xs, ys = [p[0] for p in z.points], [p[1] for p in z.points]
        if z.forme in ("segment", "polyligne"):
            ax.plot(xs, ys, color=c, lw=1.5)
        elif z.forme == "demi_droite":
            pente = (ys[1] - ys[0]) / (xs[1] - xs[0])
            ax.plot([xs[0], b], [ys[0], ys[0] + pente * (b - xs[0])], color=c, lw=1.5)
        elif z.forme == "zone":
            ax.fill_between([xs[0], xs[1]], ys[0], ys[1], color=c, alpha=0.25, lw=0)
            if z.role in ("support", "resistance"):
                ax.fill_between([xs[1], fin], ys[0], ys[1], color=c, alpha=0.12, lw=0)
        else:
            ax.plot(xs, ys, "o", color=c, ms=4)
        if z.texte:
            ax.annotate(
                z.texte,
                (xs[-1], ys[-1]),
                fontsize=7,
                color=c,
                xytext=(2, 4),
                textcoords="offset points",
            )
    bas, haut = d.l[a:b].min(), d.h[a:b].max()
    if o.objectif is not None:
        bas, haut = min(bas, o.objectif), max(haut, o.objectif)
    ax.set_ylim(min(limites[0], bas), max(limites[1], haut))
    ax.set_xlim(a - 1, b + 1)
    marques = range(a, b, max(1, (b - a) // 4))
    ax.set_xticks(list(marques), [d.jour(t)[:10] for t in marques], fontsize=6)
    ax.tick_params(axis="y", labelsize=6)
    ax.set_title(
        f"{titre} — {o.type}, force {o.force:.2f}\n{o.constat}", fontsize=7, loc="left", wrap=True
    )


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    options = argparse.ArgumentParser()
    options.add_argument("cibles", nargs="*", default=["figure", "ligne", "niveau", "structure"])
    options.add_argument("--unite", default="1d")
    options.add_argument("--paires", nargs="+", default=["BTC", "ETH", "SOL"])
    options.add_argument(
        "--rang", type=int, default=0, help="0 : le cas le plus fort, 1 : le suivant"
    )
    options.add_argument("--dpi", type=int, default=100)
    options.add_argument("--sortie", type=Path, default=DOSSIER / "planche")
    o_ = options.parse_args()

    def lire(paire):
        return pd.read_feather(DOSSIER / f"{paire}_USDT-{o_.unite}.feather")

    reference = lire("BTC")
    cas = []
    for paire in o_.paires:
        d = Donnees(lire(paire), reference)
        cas += [(o, d, paire) for o in observer(d)]
    types = [k for k, t in REGISTRE.items() if k in o_.cibles or t.famille in o_.cibles]
    images = []
    for type_ in types:
        siens = [x for x in cas if x[0].type == type_]
        # Les cas confirmés d'abord, puis les plus nets.
        siens.sort(key=lambda x: (x[0].etape("confirmee") is None, -x[0].force, x[0].vu, x[2]))
        if len(siens) > o_.rang:
            images.append(siens[o_.rang])
        else:
            print("aucun cas réel :", type_)
    o_.sortie.mkdir(parents=True, exist_ok=True)
    nom = re.sub(r"\W+", "-", "-".join(o_.cibles))[:60]
    for page in range(0, len(images), 6):
        figure, axes = plt.subplots(3, 2, figsize=(16, 15), constrained_layout=True)
        for ax, (o, d, paire) in zip(axes.flat, images[page : page + 6], strict=False):
            dessiner(ax, d, o, f"{paire} {o_.unite}")
        for ax in axes.flat[len(images[page : page + 6]) :]:
            ax.axis("off")
        chemin = o_.sortie / f"{nom}-{o_.unite}-r{o_.rang}-{page // 6 + 1:02d}.png"
        figure.savefig(chemin, dpi=o_.dpi)
        plt.close(figure)
        print(chemin)


if __name__ == "__main__":
    main()
