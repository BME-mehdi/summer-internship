"""Étude 12 — mesure reproductible du débit du solveur (EX-PERF-03).

L'exigence EX-PERF-03 impose au moins 1000 pas de 1 ms par seconde de temps CPU,
sans écran. Le journal historique ne mesurait qu'un réseau à un nœud (phase M2) ;
cette étude **re-mesure sur le circuit de ventilation complet** — le cas qui
compte réellement — et sur un réseau maillé, pour établir la marge sur ce que le
simulateur intègre effectivement.

La méthode (temps CPU, répétitions, chauffe écartée, comptage des factorisations
LU, contexte matériel publié) est dans :mod:`verification.performance`.

Exécution : ``python -m etudes.etude_12_performance``.
Pour une exécution rapide (intégration continue) : ``--rapide``.
"""

from __future__ import annotations

import sys

from verification.performance import campagne, rapport_campagne


def main() -> None:
    """Affiche le rapport de la campagne de performance."""
    rapide = "--rapide" in sys.argv
    print("Étude 12 — Débit du solveur (EX-PERF-03)")
    if rapide:
        print("(mode rapide : peu de pas, indicatif — la mesure officielle est complète)")
    print()
    print(rapport_campagne(campagne(rapide=rapide)))
    print()
    print("Lecture : la marge est mesurée sur le CIRCUIT COMPLET (piston, circuit,")
    print("poumon, PEEP), pas seulement sur le réseau mono-nœud de la phase M2. La")
    print("conclusion EX-PERF-03 est prise sur le pire débit observé, non sur la")
    print("médiane : une exigence de débit soutenu ne se satisfait pas en moyenne.")


if __name__ == "__main__":
    main()
