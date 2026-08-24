"""Vérification du module d'unités (porte G0.2).

Ce test DOIT être écrit avant tout module consommant les unités (M0, instr. 5).
Il contient :

* un cas de non-régression numérique sur une valeur de référence connue
  (1 cmH₂O = 98,0665 Pa) ;
* des cas de vérification croisée (aller-retour de conversion).
"""

from __future__ import annotations

import math

import pytest

from respirateur import unites


def test_reference_cmh2o_pascal() -> None:
    """Non-régression : 1 cmH₂O vaut exactement 98,0665 Pa (valeur conventionnelle)."""
    assert unites.cmh2o_vers_pa(1.0) == pytest.approx(98.0665, rel=0, abs=1e-9)


def test_reference_zero_celsius() -> None:
    """Non-régression : 0 °C vaut 273,15 K."""
    assert unites.celsius_vers_kelvin(0.0) == pytest.approx(273.15, abs=1e-12)


@pytest.mark.parametrize(
    ("aller", "retour", "valeur"),
    [
        (unites.cmh2o_vers_pa, unites.pa_vers_cmh2o, 42.0),
        (unites.mmhg_vers_pa, unites.pa_vers_mmhg, 760.0),
        (unites.ml_vers_m3, unites.m3_vers_ml, 500.0),
        (unites.l_vers_m3, unites.m3_vers_l, 3.0),
        (unites.l_par_min_vers_m3_par_s, unites.m3_par_s_vers_l_par_min, 6.0),
        (unites.celsius_vers_kelvin, unites.kelvin_vers_celsius, 37.0),
        (unites.fraction_vers_pourcent, unites.pourcent_vers_fraction, 0.21),
    ],
)
def test_aller_retour(aller, retour, valeur) -> None:  # type: ignore[no-untyped-def]
    """Toute conversion suivie de son inverse restitue la valeur d'origine."""
    assert retour(aller(valeur)) == pytest.approx(valeur, rel=1e-12)


def test_coherence_mmhg_physique() -> None:
    """Le facteur mmHg→Pa est cohérent avec ρ_Hg·g·1 mm (± 0,01 %)."""
    attendu = unites.RHO_MERCURE_0C * unites.G_NORMALE * 1.0e-3
    assert unites.MMHG_VERS_PA == pytest.approx(attendu, rel=1e-9)
    assert math.isclose(unites.mmhg_vers_pa(1.0), 133.322, rel_tol=1e-4)


def test_debit_l_min() -> None:
    """6 L·min⁻¹ = 1e-4 m³·s⁻¹."""
    assert unites.l_par_min_vers_m3_par_s(6.0) == pytest.approx(1.0e-4, rel=1e-12)
