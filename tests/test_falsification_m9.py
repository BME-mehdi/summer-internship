"""Vérification de la falsification par recherche du pire cas (§ 5.10, porte G9.2).

Teste l'infrastructure de falsification : recherche du pire cas, rapport de
violation ou de marge, budget consigné, déterminisme. Le **moteur** est testé sur
des objectifs synthétiques bon marché (rapides et exactement contrôlés) ; un test
d'intégration bref confirme le branchement au simulateur réel.
"""

from __future__ import annotations

import numpy as np

from verification.exigences_stl import EXIGENCES, ParametresScenario
from verification.falsification import (
    EspaceRecherche,
    ResultatFalsification,
    falsifier,
)


def _espace_2d() -> EspaceRecherche:
    return EspaceRecherche(
        noms=("a", "b"), bornes_min=(-5.0, -5.0), bornes_max=(5.0, 5.0)
    )


def _objectif_quadratique(params: dict[str, float]) -> float:
    """Robustesse synthétique : paraboloïde décalé, minimum positif atteignable."""
    return (params["a"] - 1.0) ** 2 + (params["b"] + 2.0) ** 2 + 0.5


def test_falsification_rapporte_budget_et_pire_cas() -> None:
    """G9.2 — la falsification consigne budget, évaluations et pire cas."""
    res = falsifier(
        "SYNTH", _objectif_quadratique, _espace_2d(), budget=80, graine=0, forcer_repli=True
    )
    assert isinstance(res, ResultatFalsification)
    assert res.budget == 80
    assert 0 < res.evaluations <= 80
    assert set(res.parametres_pire_cas) == {"a", "b"}
    assert np.isfinite(res.robustesse_min)
    assert ("VIOLATION" in res.resume()) or ("marge" in res.resume())


def test_falsification_pire_cas_borne() -> None:
    """Le pire cas trouvé reste dans les bornes de l'espace de recherche."""
    res = falsifier(
        "SYNTH", _objectif_quadratique, _espace_2d(), budget=60, forcer_repli=True
    )
    assert -5.0 <= res.parametres_pire_cas["a"] <= 5.0
    assert -5.0 <= res.parametres_pire_cas["b"] <= 5.0


def test_falsification_pire_est_min_robustesse() -> None:
    """Le pire cas a une robustesse ≤ robustesse du point central (recherche du min)."""
    espace = _espace_2d()
    rob_centre = _objectif_quadratique(espace.vers_dict(espace.centre()))
    res = falsifier(
        "SYNTH", _objectif_quadratique, espace, budget=100, forcer_repli=True
    )
    assert res.robustesse_min <= rob_centre + 1e-9


def test_falsification_deterministe() -> None:
    """Une graine fixée donne un résultat reproductible (ADR-005)."""
    espace = _espace_2d()
    r1 = falsifier("SYNTH", _objectif_quadratique, espace, budget=50, graine=5, forcer_repli=True)
    r2 = falsifier("SYNTH", _objectif_quadratique, espace, budget=50, graine=5, forcer_repli=True)
    assert r1.robustesse_min == r2.robustesse_min
    assert r1.parametres_pire_cas == r2.parametres_pire_cas


def test_falsification_detecte_violation() -> None:
    """Sur un objectif qui devient négatif, la violation est signalée (G9.2)."""
    espace = EspaceRecherche(noms=("x",), bornes_min=(-10.0,), bornes_max=(10.0,))
    res = falsifier("SYNTH", lambda p: p["x"], espace, budget=80, forcer_repli=True)
    assert res.violation_trouvee
    assert res.robustesse_min < 0.0


def test_falsification_marge_sans_violation() -> None:
    """Un objectif strictement positif est rapporté comme marge, sans violation."""
    espace = _espace_2d()
    res = falsifier(
        "SYNTH", _objectif_quadratique, espace, budget=120, forcer_repli=True
    )
    # Le minimum du paraboloïde décalé est 0,5 > 0 : marge, pas de violation.
    assert not res.violation_trouvee
    assert res.robustesse_min >= 0.5 - 1e-6
    assert "marge" in res.resume()


def test_falsification_integration_simulateur() -> None:
    """Intégration brève : la falsification se branche au simulateur réel (EX-PERF-01).

    Budget minimal et scénario grossier pour rester rapide ; on vérifie seulement
    que le pilote produit une robustesse finie et un pire cas dans les bornes.
    """
    espace = EspaceRecherche(
        noms=("compliance_ml", "resistance"),
        bornes_min=(15.0, 5.0),
        bornes_max=(80.0, 50.0),
    )

    def robustesse(params: dict[str, float]) -> float:
        scenario = ParametresScenario(
            compliance_ml=params["compliance_ml"],
            resistance=params["resistance"],
            nb_cycles=4,
        )
        return EXIGENCES["EX-PERF-01"].robustesse(scenario)

    res = falsifier("EX-PERF-01", robustesse, espace, budget=3, graine=0, forcer_repli=True)
    assert np.isfinite(res.robustesse_min)
    assert 15.0 <= res.parametres_pire_cas["compliance_ml"] <= 80.0
