"""Vérification de la machine à états des modes (§ 5.11, base pour M9).

Contrôles élémentaires des transitions et de la propriété P4 (AutoTest ne peut
être contourné). L'énumération exhaustive complète (P1–P4) est réalisée en M9.
"""

from __future__ import annotations

import pytest

from respirateur.dispositif.modes import (
    EtatMachine,
    MachineModes,
    ModeMecanique,
    TransitionInterdite,
)


def test_sequence_nominale() -> None:
    """Mise sous tension → auto-test → veille → ventilation mécanique."""
    m = MachineModes()
    m.transiter(EtatMachine.AUTOTEST)
    m.transiter(EtatMachine.VEILLE)
    assert m.autotest_reussi
    m.transiter(EtatMachine.VENTILATION_MECANIQUE)
    assert m.etat is EtatMachine.VENTILATION_MECANIQUE


def test_p4_autotest_non_contournable() -> None:
    """Sans auto-test réussi, VentilationMecanique est inaccessible (P4)."""
    m = MachineModes()
    m.transiter(EtatMachine.AUTOTEST)
    # Forcer l'échec de l'auto-test.
    m.transiter(EtatMachine.DEFAILLANT)
    with pytest.raises(TransitionInterdite):
        m.transiter(EtatMachine.VENTILATION_MECANIQUE)


def test_transition_interdite() -> None:
    """Une transition non déclarée est refusée."""
    m = MachineModes()
    with pytest.raises(TransitionInterdite):
        m.transiter(EtatMachine.VENTILATION_MECANIQUE)


def test_changement_mode_hors_ventilation_interdit() -> None:
    """Changer de sous-mode hors ventilation mécanique est interdit."""
    m = MachineModes()
    with pytest.raises(TransitionInterdite):
        m.changer_mode_mecanique(ModeMecanique.PRESSION_CONTROLEE)


def test_securite_repli_atteignable() -> None:
    """SecuriteRepli est atteignable depuis la ventilation mécanique (P3, base)."""
    m = MachineModes()
    m.transiter(EtatMachine.AUTOTEST)
    m.transiter(EtatMachine.VEILLE)
    m.transiter(EtatMachine.VENTILATION_MECANIQUE)
    assert EtatMachine.SECURITE_REPLI in m.transitions_possibles()
