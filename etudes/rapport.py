"""Assemblage du rapport final (§ M12.1/M12.5, cible ``make rapport``).

Le rapport est un **artefact de compilation** du dépôt, non un document parallèle
qui dérive (G12.1) : ce script régénère le corps du rapport français à partir des
sources vivantes — études scriptées (dont les tableaux tiennent lieu de figures,
toutes produites par du code versionné) et documents de crédibilité.

Le rendu final en PDF (pandoc + distribution TeX) exige une installation système
qui, conformément au plan (M12.5), **DOIT être demandée au commanditaire** au
moment de cette phase et n'est pas anticipée ici. Ce script produit donc le
**rapport Markdown** reproductible ; la conversion PDF est un post-traitement
optionnel documenté dans le journal de reconstruction.

Exécution : ``python -m etudes.rapport`` → écrit ``docs/rapport/rapport.md``.
"""

from __future__ import annotations

import io
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

from etudes import (
    etude_03_commande,
    etude_04_bas_debit,
    etude_05_end_tidal,
    etude_06_defauts,
    etude_07_diagnosticabilite,
    etude_08_cohorte,
    etude_09_sensibilite,
    etude_10_convergence,
    etude_11_validation,
    etude_12_performance,
    etude_altitude,
    etude_falsification,
)
from respirateur.references import RACINE_PROJET

#: Études incluses dans le rapport : (titre de section, module, identifiant figure).
ETUDES_RAPPORT = (
    ("Vérification numérique ASME V&V 20 (MMS, ordre, GCI)", etude_10_convergence, "fig-convergence"),  # noqa: E501
    ("Commande en volume contrôlé (EX-PERF-01/02)", etude_03_commande, "fig-vc"),
    ("Validation quantitative contre bancs publiés (E vs U_val)", etude_11_validation, "fig-validation"),  # noqa: E501
    ("Effet de l'altitude sur le vaporisateur", etude_altitude, "fig-altitude"),
    ("Bas débit : consommation, coût, empreinte carbone", etude_04_bas_debit, "fig-bas-debit"),
    ("Contrôle de la concentration expirée (3×3)", etude_05_end_tidal, "fig-end-tidal"),
    ("Signatures de défauts", etude_06_defauts, "fig-defauts"),
    ("Diagnosticabilité et placement de capteur", etude_07_diagnosticabilite, "fig-diag"),
    ("Robustesse STL, falsification, propriétés P1–P4", etude_falsification, "fig-stl"),
    ("Essai in silico sur cohorte virtuelle", etude_08_cohorte, "fig-cohorte"),
    ("Analyse de sensibilité (Sobol, surrogat GP)", etude_09_sensibilite, "fig-sensibilite"),
    ("Débit du solveur sur circuit complet (EX-PERF-03)", etude_12_performance, "fig-performance"),
)

#: Documents de crédibilité inclus par référence (chemins relatifs au dépôt).
DOCS_CREDIBILITE = (
    ("Contexte d'usage", "docs/credibilite/contexte-usage.md"),
    ("Model card", "docs/credibilite/model-card.md"),
    ("Matrice de traçabilité", "docs/credibilite/matrice-tracabilite.md"),
    ("Limitations physiques", "docs/credibilite/limitations-physiques.md"),
    ("Plan de V&V", "docs/credibilite/plan-vv.md"),
)


def _capturer(etude: ModuleType) -> str:
    """Exécute ``etude.main()`` et capture sa sortie texte (figure du rapport)."""
    tampon = io.StringIO()
    with redirect_stdout(tampon):
        etude.main()
    return tampon.getvalue().rstrip()


def _figure_markdown(ident: str) -> str | None:
    """Retourne l'inclusion Markdown de la figure PNG si elle a été générée.

    Le rapport reste valide sans figures (les tableaux déterministes en tiennent
    lieu) : l'image n'est incluse que si `make figures` l'a produite. Le rapport
    ne dépend donc pas de matplotlib, mais l'enrichit lorsqu'il est disponible.
    """
    chemin = RACINE_PROJET / "docs" / "rapport" / "figures" / f"{ident}.png"
    if not chemin.exists():
        return None
    relatif = chemin.relative_to(RACINE_PROJET / "docs" / "rapport")
    return f"![{ident}]({relatif.as_posix()})\n"


def assembler() -> str:
    """Construit le corps Markdown du rapport à partir des sources vivantes."""
    horodatage = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    parties: list[str] = []
    parties.append("# Rapport — Poste de travail d'anesthésie virtuel\n")
    parties.append(
        f"*Rapport généré automatiquement le {horodatage} par "
        "`python -m etudes.rapport`. Toutes les figures ci-dessous sont des "
        "sorties de scripts versionnés (aucune figure produite à la main — "
        "G12.1). Ne pas éditer à la main : régénérer.*\n"
    )

    parties.append("## Documents de crédibilité\n")
    parties.append(
        "Ces documents font partie intégrante du rapport et sont maintenus "
        "séparément dans `docs/credibilite/` :\n"
    )
    for titre, chemin in DOCS_CREDIBILITE:
        parties.append(f"- **{titre}** — `{chemin}`")
    parties.append("")

    parties.append("## Résultats des études\n")
    parties.append(
        "Chaque étude est exécutée à la génération du rapport ; sa sortie "
        "constitue la figure correspondante (tableau déterministe).\n"
    )
    for i, (titre, module, ident) in enumerate(ETUDES_RAPPORT, start=1):
        parties.append(f"### {i}. {titre}\n")
        parties.append(f"*Figure `{ident}` — source : `{module.__name__}`*\n")
        image = _figure_markdown(ident)
        if image:
            parties.append(image)
        parties.append("```")
        parties.append(_capturer(module))
        parties.append("```\n")

    parties.append("## Reproductibilité\n")
    parties.append(
        "`make verifier` (ruff + mypy strict + pytest) et `make etudes` "
        "régénèrent l'intégralité des résultats. Le journal de reconstruction "
        "(`docs/credibilite/journal-reconstruction.md`) documente une "
        "reconstruction depuis un dépôt vierge.\n"
    )
    return "\n".join(parties) + "\n"


def ecrire(chemin: Path | None = None) -> Path:
    """Génère le rapport et l'écrit sur disque ; retourne le chemin écrit."""
    destination = chemin or (RACINE_PROJET / "docs" / "rapport" / "rapport.md")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(assembler(), encoding="utf-8")
    return destination


def main() -> None:
    """Point d'entrée ``make rapport`` : régénère le rapport Markdown."""
    chemin = ecrire()
    print(f"Rapport régénéré : {chemin}")
    print(
        "Rendu PDF (pandoc + TeX) : installation système à demander au "
        "commanditaire (M12.5) ; non anticipée."
    )


if __name__ == "__main__":
    main()
