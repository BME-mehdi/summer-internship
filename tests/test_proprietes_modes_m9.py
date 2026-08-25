"""Vérification exhaustive des propriétés P1–P4 des modes (§ 5.11, porte G9.5).

Ces tests démontrent P1–P4 par **énumération exhaustive** du graphe
d'accessibilité, et non par échantillonnage.
"""

from __future__ import annotations

from respirateur.dispositif.modes import EtatMachine
from verification.proprietes_modes import (
    enumerer,
    verifier_p1,
    verifier_p2,
    verifier_p3,
    verifier_p4,
    verifier_toutes,
)


def test_enumeration_close_et_finie() -> None:
    """L'énumération produit un graphe fini et clos (toutes cibles ∈ états)."""
    graphe = enumerer()
    assert graphe.etats
    for t in graphe.transitions:
        assert t.source in graphe.etats
        assert t.cible in graphe.etats


def test_p1_apl_manuelle_jamais_en_ventilation() -> None:
    """P1 — jamais VentilationMecanique ∧ APL manuelle ouverte (exhaustif)."""
    assert verifier_p1(enumerer())


def test_p2_repli_precede_alarme_haute() -> None:
    """P2 — toute transition vers SecuriteRepli porte une alarme haute."""
    assert verifier_p2(enumerer())


def test_p3_repli_atteignable_une_transition() -> None:
    """P3 — SecuriteRepli atteignable en ≤ 1 transition depuis la ventilation."""
    assert verifier_p3(enumerer())


def test_p4_autotest_non_contournable() -> None:
    """P4 — AutoTest ne peut être contourné pour atteindre VentilationMecanique."""
    assert verifier_p4(enumerer())


def test_rapport_toutes_proprietes() -> None:
    """Les quatre propriétés sont démontrées simultanément."""
    rapport = verifier_toutes()
    assert rapport.toutes_verifiees()
    assert rapport.nb_etats > 0
    assert rapport.nb_transitions > 0


def test_ventilation_mecanique_atteignable() -> None:
    """L'espace énuméré contient bien l'état VentilationMecanique (non vide/pertinent)."""
    graphe = enumerer()
    etats_principaux = {e.etat for e in graphe.etats}
    assert EtatMachine.VENTILATION_MECANIQUE in etats_principaux
    assert EtatMachine.SECURITE_REPLI in etats_principaux
