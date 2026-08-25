"""Vérification du module STL et des exigences encodées (§ 5.10, portes G9.1).

Teste la sémantique de robustesse (signée) et la robustesse des exigences
EX-PERF sur le scénario de référence (G9.1).
"""

from __future__ import annotations

import numpy as np

from verification.exigences_stl import EXIGENCES, ParametresScenario, trace_vc
from verification.stl import (
    Conjonction,
    Finalement,
    Negation,
    Toujours,
    Trace,
    ecart_borne,
    signal_inf_seuil,
    signal_sup_seuil,
)


def _trace_constante(valeur: float, n: int = 10) -> Trace:
    return Trace(temps=np.arange(n, dtype=float), signaux={"x": np.full(n, valeur)})


# ---------------------------------------------------------------------------
# Sémantique de robustesse.
# ---------------------------------------------------------------------------
def test_predicat_robustesse_signee() -> None:
    """Le prédicat renvoie une robustesse = marge signée, pas un booléen."""
    tr = _trace_constante(5.0)
    phi = signal_sup_seuil("x", 3.0)
    assert phi.robustesse(tr) == 2.0   # 5 − 3
    assert phi.satisfaite(tr)
    psi = signal_sup_seuil("x", 8.0)
    assert psi.robustesse(tr) == -3.0  # 5 − 8
    assert not psi.satisfaite(tr)


def test_negation_inverse_robustesse() -> None:
    """¬φ inverse le signe de la robustesse."""
    tr = _trace_constante(5.0)
    phi = signal_sup_seuil("x", 3.0)
    assert Negation(phi).robustesse(tr) == -2.0


def test_conjonction_est_min() -> None:
    """φ ∧ ψ prend le minimum des robustesses."""
    tr = _trace_constante(5.0)
    phi = signal_sup_seuil("x", 3.0)   # +2
    psi = signal_inf_seuil("x", 6.0)   # +1
    assert Conjonction(phi, psi).robustesse(tr) == 1.0


def test_toujours_est_min_sur_fenetre() -> None:
    """□ prend le minimum sur la fenêtre ; une baisse ponctuelle domine."""
    x = np.array([5.0, 5.0, 1.0, 5.0, 5.0])
    tr = Trace(temps=np.arange(5, dtype=float), signaux={"x": x})
    phi = Toujours(signal_sup_seuil("x", 2.0))
    # Minimum de (x−2) = 1−2 = −1 → violation globale.
    assert phi.robustesse(tr) == -1.0


def test_finalement_est_max_sur_fenetre() -> None:
    """◇ prend le maximum sur la fenêtre."""
    x = np.array([0.0, 0.0, 9.0, 0.0])
    tr = Trace(temps=np.arange(4, dtype=float), signaux={"x": x})
    phi = Finalement(signal_sup_seuil("x", 3.0))
    assert phi.robustesse(tr) == 6.0   # max(x−3) = 9−3


def test_toujours_borne_temporelle() -> None:
    """□_[a,b] ne regarde que la fenêtre temporelle indiquée."""
    x = np.array([1.0, 5.0, 5.0, 5.0])   # x[0] bas mais hors fenêtre [1,3]
    tr = Trace(temps=np.arange(4, dtype=float), signaux={"x": x})
    phi = Toujours(signal_sup_seuil("x", 2.0), intervalle=(1.0, 3.0))
    assert phi.robustesse(tr) == 3.0   # min sur t∈[1,3] = 5−2


def test_ecart_borne() -> None:
    """|x − cible| ≤ tol : robustesse positive dans la bande, négative dehors."""
    assert ecart_borne("x", 5.0, 1.0).robustesse(_trace_constante(5.3)) > 0.0
    assert ecart_borne("x", 5.0, 1.0).robustesse(_trace_constante(7.0)) < 0.0


# ---------------------------------------------------------------------------
# Exigences EX-PERF sur le scénario de référence (G9.1).
# ---------------------------------------------------------------------------
def test_ex_perf_01_robustesse_reference() -> None:
    """G9.1 — EX-PERF-01 possède une robustesse (positive) sur le cas de référence."""
    params = ParametresScenario(compliance_ml=40.0, resistance=20.0)
    rob = EXIGENCES["EX-PERF-01"].robustesse(params)
    assert np.isfinite(rob)
    assert rob > 0.0   # la commande VC respecte les 10 % au nominal


def test_ex_perf_02_robustesse_reference() -> None:
    """G9.1 — EX-PERF-02 possède une robustesse sur le cas de référence."""
    params = ParametresScenario(compliance_ml=40.0, resistance=20.0)
    rob = EXIGENCES["EX-PERF-02"].robustesse(params)
    assert np.isfinite(rob)


def test_toutes_exigences_ont_robustesse() -> None:
    """Chaque exigence enregistrée produit une robustesse finie (traçabilité)."""
    params = ParametresScenario()
    for ident, exigence in EXIGENCES.items():
        assert exigence.identifiant == ident
        assert np.isfinite(exigence.robustesse(params))


def test_trace_vc_forme() -> None:
    """La trace VC a un point par cycle et les signaux attendus."""
    tr = trace_vc(ParametresScenario(nb_cycles=6))
    assert len(tr) == 6
    assert "vt" in tr.signaux
    assert "pression_crete" in tr.signaux
