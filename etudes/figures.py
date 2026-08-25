"""Génération des figures de qualité publication (M12, cible ``make figures``).

Ce module transforme les sorties **déjà calculées** par les études en figures
vectorielles (PDF + PNG) de qualité publication. Il ne recalcule aucune physique :
il consomme les fonctions ``executer()`` des études, de sorte qu'une figure ne peut
pas diverger du résultat testé (principe G12.1 — aucune figure produite à la main).

Dépendance optionnelle **matplotlib** (groupe ``etudes``). Le module se dégrade
proprement : si matplotlib n'est pas installé, :func:`figures_disponibles` renvoie
``False`` et :func:`generer_toutes` lève un message explicite au lieu d'un
``ImportError`` opaque. Le rapport et la porte de vérification n'en dépendent donc
pas.

Style : police sérif, taille de figure et DPI fixes, grille légère, palette sobre
et cohérente — reproductible d'une exécution à l'autre (ADR-005).

Exécution : ``python -m etudes.figures`` → écrit dans ``docs/rapport/figures/``.
"""

from __future__ import annotations

from pathlib import Path

from etudes import (
    etude_03_commande,
    etude_04_bas_debit,
    etude_05_end_tidal,
    etude_10_convergence,
)
from respirateur.references import RACINE_PROJET

#: Répertoire de sortie des figures (versionné avec le rapport).
REPERTOIRE_FIGURES = RACINE_PROJET / "docs" / "rapport" / "figures"

#: Formats produits : PDF (vectoriel, publication) et PNG (aperçu, GUI).
FORMATS = ("pdf", "png")


def figures_disponibles() -> bool:
    """Vrai si matplotlib est installé (dépendance optionnelle du groupe etudes)."""
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return False
    return True


def _style() -> None:
    """Applique un style de publication reproductible."""
    import matplotlib as mpl

    # Backend non interactif : la génération de figures ne dépend d'aucun serveur
    # graphique (exécutable en CI et hors session X).
    mpl.use("Agg")

    mpl.rcParams.update(
        {
            "figure.figsize": (6.2, 4.0),
            "figure.dpi": 120,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "font.family": "serif",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "axes.grid": True,
            "grid.alpha": 0.3,
            "grid.linewidth": 0.5,
            "legend.frameon": False,
            "legend.fontsize": 9,
            "lines.linewidth": 1.6,
            "lines.markersize": 5,
            "axes.prop_cycle": mpl.cycler(  # type: ignore[attr-defined]
                color=["#1b4965", "#c1121f", "#457b9d", "#e09f3e", "#2a9d8f", "#6a4c93"]
            ),
        }
    )


def _sauver(fig: object, nom: str) -> list[Path]:
    """Sauvegarde une figure dans tous les formats ; retourne les chemins écrits."""
    import warnings

    import numpy as np

    REPERTOIRE_FIGURES.mkdir(parents=True, exist_ok=True)
    ecrits: list[Path] = []
    # Le rendu d'axes jumeaux peut produire un avertissement numpy bénin
    # (produit matriciel sur une transformation non encore finalisée) ; il est
    # silencieux ici pour ne pas polluer la sortie, sans masquer d'erreur réelle.
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for fmt in FORMATS:
            chemin = REPERTOIRE_FIGURES / f"{nom}.{fmt}"
            fig.savefig(chemin)  # type: ignore[attr-defined]
            ecrits.append(chemin)
    return ecrits


# ---------------------------------------------------------------------------
# Figures individuelles. Chaque fonction consomme une étude et retourne le nom.
# ---------------------------------------------------------------------------
def figure_commande_vc() -> str:
    """fig-vc — exactitude du volume courant sur la grille compliance × résistance."""
    import matplotlib.pyplot as plt

    resultats = etude_03_commande.executer()
    compliances = sorted({r["compliance_ml_cmh2o"] for r in resultats})
    resistances = sorted({r["resistance_cmh2o_l_s"] for r in resultats})

    fig, ax = plt.subplots()
    for resistance in resistances:
        points = [r for r in resultats if r["resistance_cmh2o_l_s"] == resistance]
        xs = [r["compliance_ml_cmh2o"] for r in points]
        ys = [100.0 * r["ecart_relatif"] for r in points]
        ordre = sorted(zip(xs, ys, strict=True))
        ax.plot(
            [c for c, _ in ordre],
            [e for _, e in ordre],
            marker="o",
            label=f"R = {resistance:.0f} cmH₂O·L⁻¹·s",
        )
    ax.axhline(10.0, color="#c1121f", linestyle="--", linewidth=1.0, label="tolérance ± 10 %")
    ax.set_xlabel("Compliance (mL·cmH₂O⁻¹)")
    ax.set_ylabel("Écart relatif du volume courant (%)")
    ax.set_title("Exactitude de la commande en volume contrôlé (EX-PERF-01)")
    ax.set_xticks(compliances)
    ax.legend()
    _sauver(fig, "fig-vc")
    plt.close(fig)
    return "fig-vc"


def figure_bas_debit() -> str:
    """fig-bas-debit — consommation, coût et empreinte selon le débit de gaz frais."""
    import matplotlib.pyplot as plt

    lignes = etude_04_bas_debit.executer()
    debits = [f"{ligne.debit_l_min:g}" for ligne in lignes]
    volumes = [ligne.volume_liquide_ml for ligne in lignes]
    co2 = [ligne.co2_equivalent_kg for ligne in lignes]

    fig, ax1 = plt.subplots()
    x = range(len(debits))
    barres = ax1.bar(
        [i - 0.2 for i in x], volumes, width=0.4, color="#1b4965", label="volume liquide (mL·h⁻¹)"
    )
    ax1.set_xlabel("Débit de gaz frais (L·min⁻¹)")
    ax1.set_ylabel("Agent liquide consommé (mL·h⁻¹)", color="#1b4965")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(debits)
    ax1.bar_label(barres, fmt="%.1f", padding=2, fontsize=8)

    ax2 = ax1.twinx()
    ax2.plot(list(x), co2, marker="s", color="#c1121f", label="CO₂e (kg·h⁻¹)")
    ax2.set_ylabel("Équivalent CO₂ (kg·h⁻¹)", color="#c1121f")
    ax2.grid(False)

    ax1.set_title("Bénéfice du bas débit : consommation et empreinte carbone")
    _sauver(fig, "fig-bas-debit")
    plt.close(fig)
    return "fig-bas-debit"


def figure_end_tidal() -> str:
    """fig-end-tidal — temps d'atteinte de la cible selon stratégie et débit."""
    import matplotlib.pyplot as plt

    lignes = etude_05_end_tidal.executer()
    strategies = ["manuelle", "pid", "mpc"]
    debits = sorted({ligne.debit_l_min for ligne in lignes})

    fig, ax = plt.subplots()
    largeur = 0.25
    for i, strategie in enumerate(strategies):
        temps = [
            next(
                x.temps_atteinte_s
                for x in lignes
                if x.strategie == strategie and x.debit_l_min == d
            )
            for d in debits
        ]
        positions = [j + (i - 1) * largeur for j in range(len(debits))]
        ax.bar(positions, temps, width=largeur, label=strategie.upper())
    ax.set_xlabel("Débit de gaz frais (L·min⁻¹)")
    ax.set_ylabel("Temps d'atteinte de la cible (s)")
    ax.set_title("Contrôle de la concentration expirée : stratégies × débits")
    ax.set_xticks(range(len(debits)))
    ax.set_xticklabels([f"{d:g}" for d in debits])
    ax.legend(title="stratégie")
    _sauver(fig, "fig-end-tidal")
    plt.close(fig)
    return "fig-end-tidal"


def figure_convergence() -> str:
    """fig-convergence — erreur de discrétisation vs pas, pente = ordre observé."""
    import matplotlib.pyplot as plt

    from verification.vandv import CAS_MMS_REFERENCE, DUREE_MMS

    etude = etude_10_convergence.etudier(CAS_MMS_REFERENCE, DUREE_MMS)
    pas = list(etude.pas)
    erreurs = list(etude.erreurs)

    fig, ax = plt.subplots()
    ax.loglog(pas, erreurs, marker="o", label="erreur observée")
    # Droite de pente 1 (ordre théorique) ancrée sur le point le plus fin.
    ancrage = erreurs[0] / pas[0]
    pente1 = [ancrage * h for h in pas]
    ax.loglog(pas, pente1, linestyle="--", color="#c1121f", label="pente 1 (théorique)")
    ax.set_xlabel("Pas de temps Δt (s)")
    ax.set_ylabel("Erreur de discrétisation |S − S_exact|")
    ax.set_title(
        f"Convergence MMS — ordre observé {etude.ordre_regression:.3f} "
        f"(GCI {100 * etude.gci.gci:.4f} %)"
    )
    ax.legend()
    _sauver(fig, "fig-convergence")
    plt.close(fig)
    return "fig-convergence"


#: Générateurs de figures, dans l'ordre du rapport.
GENERATEURS = (
    figure_commande_vc,
    figure_bas_debit,
    figure_end_tidal,
    figure_convergence,
)


def generer_toutes() -> list[str]:
    """Génère toutes les figures ; retourne les identifiants produits.

    Lève :class:`RuntimeError` explicite si matplotlib n'est pas installé, plutôt
    qu'un ``ImportError`` opaque : la génération de figures est un post-traitement
    optionnel, non une dépendance de la porte de vérification.
    """
    if not figures_disponibles():
        raise RuntimeError(
            "matplotlib n'est pas installé (groupe optionnel « etudes »). "
            "Installer avec « uv pip install matplotlib==3.10.0 » ou "
            "« uv sync --extra etudes », puis relancer « make figures »."
        )
    _style()
    return [generer() for generer in GENERATEURS]


def main() -> None:
    """Point d'entrée ``make figures``."""
    if not figures_disponibles():
        print(
            "matplotlib absent : figures non générées. Le rapport reste "
            "valide (les tableaux déterministes des études en tiennent lieu). "
            "Pour les figures : « uv pip install matplotlib==3.10.0 »."
        )
        return
    identifiants = generer_toutes()
    print(f"{len(identifiants)} figures générées dans {REPERTOIRE_FIGURES} :")
    for ident in identifiants:
        formats = ", ".join(f"{ident}.{fmt}" for fmt in FORMATS)
        print(f"  - {formats}")


if __name__ == "__main__":
    main()
