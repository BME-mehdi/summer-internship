"""Étude 07 — Diagnosticabilité et placement minimal de capteur (§ 5.10, M8.8).

Construit la matrice de signatures défaut × observation sous le jeu de capteurs
de base, identifie les paires structurellement indiscernables (aliasées), et
propose l'ajout **minimal** d'observation qui les rend isolables (G8.3, G8.4).

Exécution : ``python -m etudes.etude_07_diagnosticabilite``.
"""

from __future__ import annotations

from verification.diagnosticabilite import (
    AnalyseDiagnosticabilite,
    rapport_diagnosticabilite,
)


def main() -> None:
    """Affiche le rapport de diagnosticabilité et la démonstration de levée."""
    print(rapport_diagnosticabilite())
    print()
    analyse = AnalyseDiagnosticabilite()
    ajout = analyse.placement_capteur_minimal()
    if ajout:
        etendu = AnalyseDiagnosticabilite(observations=analyse.observations + tuple(ajout))
        irreductibles = analyse.paires_irreductibles()
        restantes = [p for p in etendu.detecter_aliasing() if p not in irreductibles]
        print(
            f"Démonstration : après ajout de {ajout}, "
            f"paires résolubles restantes = {restantes} "
            f"(irréductibles conservées : {irreductibles})"
        )


if __name__ == "__main__":
    main()
