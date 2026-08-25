"""Assemblage du mémoire de thèse (§ M12, cible ``make memoire``).

Le mémoire est, comme le rapport, un **artefact de compilation** : il ne duplique
aucun résultat, il les *importe*. Sa valeur ajoutée par rapport à ``rapport.py``
est la **structure académique** attendue d'un mémoire doctoral — résumé, état de
l'art situé, méthode, résultats discutés, menaces à la validité, travaux futurs —
et l'articulation explicite de la crédibilité (ASME V&V 20/40, guide FDA).

Le corps rédigé (sections narratives) vit dans ``docs/rapport/memoire-corps.md`` :
c'est le texte scientifique, versionné et relu. Ce script y insère
automatiquement :

* la table des figures effectivement générées (``etudes/figures.py``) ;
* la bibliographie formatée depuis ``donnees/bibliographie.yaml`` (citations
  vérifiables, DOI ou justification de repli) ;
* un tableau de synthèse des preuves, dérivé de la matrice de traçabilité.

Ainsi le récit ne peut pas prétendre à une figure ou une référence qui n'existe
pas dans le dépôt : la rédaction et les artefacts sont cousus par le script.

Exécution : ``python -m etudes.memoire`` → écrit ``docs/rapport/memoire.md``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from etudes.figures import FORMATS, GENERATEURS
from respirateur.bibliographie import charger_bibliographie
from respirateur.references import RACINE_PROJET

#: Corps narratif du mémoire (rédigé et relu à la main, versionné).
CHEMIN_CORPS = RACINE_PROJET / "docs" / "rapport" / "memoire-corps.md"

#: Répertoire des figures (produites par etudes/figures.py).
REPERTOIRE_FIGURES = RACINE_PROJET / "docs" / "rapport" / "figures"

#: Légendes des figures, par identifiant (dans l'ordre d'apparition du mémoire).
LEGENDES_FIGURES: tuple[tuple[str, str], ...] = (
    (
        "fig-convergence",
        "Convergence de la solution manufacturée : l'erreur de discrétisation "
        "suit une droite de pente 1 en échelle log-log, confirmant l'ordre "
        "théorique du schéma d'Euler implicite. L'indice de convergence de "
        "grille (GCI) fournit l'incertitude numérique U_num.",
    ),
    (
        "fig-vc",
        "Exactitude de la commande en volume contrôlé sur la grille "
        "compliance × résistance. L'écart au volume cible reste très en deçà de "
        "la tolérance de ±10 % sur tout le domaine (EX-PERF-01).",
    ),
    (
        "fig-bas-debit",
        "Bénéfice du bas débit : la consommation d'agent liquide et l'empreinte "
        "carbone équivalente décroissent fortement lorsque le débit de gaz frais "
        "diminue, à concentration expirée maintenue.",
    ),
    (
        "fig-end-tidal",
        "Temps d'atteinte de la concentration expirée cible selon la stratégie "
        "de commande (manuelle, PID, MPC) et le débit de gaz frais. Le MPC "
        "respecte la garde anti-hypoxique sans dégrader le temps d'atteinte.",
    ),
)


def _lire_corps() -> str:
    """Charge le corps narratif rédigé du mémoire."""
    if not CHEMIN_CORPS.exists():
        raise FileNotFoundError(
            f"Corps du mémoire absent : {CHEMIN_CORPS}. Ce fichier rédigé est "
            "requis (le script n'invente pas le texte scientifique)."
        )
    return CHEMIN_CORPS.read_text(encoding="utf-8").rstrip()


def _table_des_figures() -> str:
    """Construit la section « Figures » à partir des figures réellement produites.

    Une figure n'est listée que si son PNG existe : le mémoire ne peut donc pas
    référencer une figure fantôme. Si aucune figure n'a été générée, la section
    l'indique et renvoie aux tableaux déterministes des études.
    """
    lignes = ["## Figures\n"]
    presentes = [
        (ident, legende)
        for ident, legende in LEGENDES_FIGURES
        if (REPERTOIRE_FIGURES / f"{ident}.png").exists()
    ]
    if not presentes:
        lignes.append(
            "*Figures non générées dans cette compilation "
            "(`make figures` requiert matplotlib). Les tableaux déterministes "
            "des études, inclus dans `rapport.md`, en tiennent lieu et portent "
            "les mêmes valeurs.*\n"
        )
        return "\n".join(lignes)
    for i, (ident, legende) in enumerate(presentes, start=1):
        chemin = (REPERTOIRE_FIGURES / f"{ident}.png").relative_to(
            RACINE_PROJET / "docs" / "rapport"
        )
        lignes.append(f"**Figure {i}.** {legende}\n")
        lignes.append(f"![{ident}]({chemin.as_posix()})\n")
    formats = ", ".join(sorted(FORMATS))
    lignes.append(
        f"*Toutes les figures sont générées par `etudes/figures.py` "
        f"(formats : {formats}) à partir des sorties des études — aucune "
        f"retouche manuelle (G12.1). Générateurs disponibles : "
        f"{len(GENERATEURS)}.*\n"
    )
    return "\n".join(lignes)


def _bibliographie() -> str:
    """Construit la section « Références » depuis la bibliographie versionnée."""
    biblio = charger_bibliographie()
    lignes = ["## Références\n"]
    lignes.append(
        f"*{len(biblio.entrees)} références ; {100 * biblio.part_doi:.0f} % "
        "portent un identifiant pérenne vérifiable (DOI). Lorsqu'un DOI n'a pas "
        "pu être vérifié sur une source autoritative, un identifiant plus faible "
        "mais exact (PMID) est conservé plutôt qu'un DOI deviné — voir "
        "`tests/test_bibliographie.py`.*\n"
    )
    for identifiant in sorted(biblio.entrees):
        entree = biblio.entrees[identifiant]
        marque = "" if entree.identifiant_verifie else " *(identifiant de repli)*"
        lignes.append(f"- {entree.citation()}{marque}")
    lignes.append("")
    return "\n".join(lignes)


def _synthese_preuves() -> str:
    """Insère la matrice de traçabilité comme tableau de synthèse des preuves."""
    matrice = (
        RACINE_PROJET / "docs" / "credibilite" / "matrice-tracabilite.md"
    ).read_text(encoding="utf-8")
    # On retire le titre de niveau 1 du document source pour l'imbriquer.
    corps = "\n".join(
        ligne for ligne in matrice.splitlines() if not ligne.startswith("# ")
    )
    return "## Annexe A — Matrice de traçabilité des preuves\n\n" + corps.strip() + "\n"


def assembler() -> str:
    """Construit le mémoire complet à partir du corps rédigé et des artefacts."""
    horodatage = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    parties = [
        _lire_corps(),
        "",
        _table_des_figures(),
        "",
        _bibliographie(),
        "",
        _synthese_preuves(),
        "",
        "---",
        f"*Mémoire compilé le {horodatage} par `python -m etudes.memoire`. "
        "Le corps narratif est dans `docs/rapport/memoire-corps.md` ; figures, "
        "bibliographie et matrice sont insérées automatiquement depuis les "
        "sources vivantes du dépôt.*",
    ]
    return "\n".join(parties) + "\n"


def ecrire(chemin: Path | None = None) -> Path:
    """Génère le mémoire et l'écrit sur disque ; retourne le chemin écrit."""
    destination = chemin or (RACINE_PROJET / "docs" / "rapport" / "memoire.md")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(assembler(), encoding="utf-8")
    return destination


def main() -> None:
    """Point d'entrée ``make memoire``."""
    chemin = ecrire()
    print(f"Mémoire régénéré : {chemin}")


if __name__ == "__main__":
    main()
