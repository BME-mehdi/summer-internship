"""Étude 08 — Robustesse STL, falsification et mutation (§ 5.10, M9).

Rassemble le rapport M9 :

* robustesse STL de chaque exigence EX-PERF sur le scénario de référence (G9.1) ;
* falsification de chaque exigence sur son espace de recherche, budget consigné,
  issue rapportée : violation ou marge (G9.2) ;
* vérification exhaustive des propriétés P1–P4 des modes (G9.5).

Exécution : ``python -m etudes.etude_08_falsification`` (budgets réduits pour la
démonstration ; le rapport officiel M9 relève les budgets).
"""

from __future__ import annotations

from verification.exigences_stl import EXIGENCES, ParametresScenario
from verification.falsification import EspaceRecherche, falsifier
from verification.proprietes_modes import verifier_toutes

#: Espace de falsification pour EX-PERF-01 : compliance × résistance.
ESPACE_EX01 = EspaceRecherche(
    noms=("compliance_ml", "resistance"),
    bornes_min=(15.0, 5.0),
    bornes_max=(80.0, 50.0),
)


def _robustesse_ex01(params: dict[str, float]) -> float:
    scenario = ParametresScenario(
        compliance_ml=params["compliance_ml"],
        resistance=params["resistance"],
        nb_cycles=4,
    )
    return EXIGENCES["EX-PERF-01"].robustesse(scenario)


def main() -> None:
    """Affiche le rapport de robustesse, de falsification et des propriétés."""
    print("Étude 08 — Robustesse STL des exigences (scénario de référence)")
    params_ref = ParametresScenario(compliance_ml=40.0, resistance=20.0, nb_cycles=4)
    for ident, exigence in EXIGENCES.items():
        rob = exigence.robustesse(params_ref)
        print(f"  {ident:>12} : robustesse = {rob:+.4g}   ({exigence.description})")

    print("\nFalsification (recherche du pire cas, budget = 12)")
    res = falsifier(
        "EX-PERF-01", _robustesse_ex01, ESPACE_EX01, budget=12, graine=0
    )
    print("  " + res.resume())
    print(
        "  (budget réduit pour la démonstration ; le rapport officiel M9 "
        "relève le budget à ≥ 200 et enregistre le journal complet.)"
    )

    print("\nPropriétés P1–P4 des modes (énumération exhaustive)")
    rapport = verifier_toutes()
    print(
        f"  états atteignables = {rapport.nb_etats}, "
        f"transitions = {rapport.nb_transitions}"
    )
    for nom, ok in (
        ("P1", rapport.p1),
        ("P2", rapport.p2),
        ("P3", rapport.p3),
        ("P4", rapport.p4),
    ):
        print(f"  {nom} : {'DÉMONTRÉE' if ok else 'ÉCHOUÉE'}")


if __name__ == "__main__":
    main()
