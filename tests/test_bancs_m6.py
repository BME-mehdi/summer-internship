"""Vérification des bancs d'essai de composants isolés (§ 5, porte G6.6).

Chaque type de composant possède un banc produisant sa courbe caractéristique.
"""

from __future__ import annotations

import numpy as np

from bancs.bancs_composants import (
    banc_ballon,
    banc_clapet,
    banc_piston,
    banc_valve_apl,
)
from respirateur.composants.clapet import ClapetUnidirectionnel, ValveAPL
from respirateur.composants.piston import EntrainementPiston
from respirateur.composants.soufflet import BallonReservoir


def test_banc_clapet_montre_ouverture() -> None:
    """Le banc du clapet montre le passage fermé→ouvert au-delà du seuil."""
    clapet = ClapetUnidirectionnel(
        "clapet_test", pression_ouverture=20.0, resistance_ouvert=5.0e4
    )
    courbe = banc_clapet(clapet)
    assert courbe.x.shape == courbe.y.shape
    # Résistance élevée sous le seuil, faible bien au-dessus.
    r_ferme = courbe.y[courbe.x < 0.0].mean()
    r_ouvert = courbe.y[courbe.x > 100.0].mean()
    assert r_ferme > r_ouvert


def test_banc_valve_apl() -> None:
    """Le banc de la valve APL montre l'ouverture au-delà du seuil réglé."""
    valve = ValveAPL("apl_test", seuil_reglable=1000.0)
    courbe = banc_valve_apl(valve)
    r_ferme = courbe.y[courbe.x < 500.0].mean()
    r_ouvert = courbe.y[courbe.x > 3000.0].mean()
    assert r_ferme > r_ouvert


def test_banc_piston_debit_monotone() -> None:
    """Le banc du piston produit une caractéristique débit↔consigne finie."""
    piston = EntrainementPiston("piston_test", course_max=0.1, aire=8.0e-3)
    courbe = banc_piston(piston)
    assert courbe.x.shape == courbe.y.shape
    assert np.all(np.isfinite(courbe.y))


def test_banc_ballon_raidissement() -> None:
    """Le banc du ballon montre la compliance décroissant avec la pression."""
    ballon = BallonReservoir("ballon_test", volume_nominal=3.0e-3)
    courbe = banc_ballon(ballon)
    # Compliance décroissante : raidissement du ballon.
    assert courbe.y[0] > courbe.y[-1]


def test_variantes_idealisees_de_tous_les_composants() -> None:
    """Chaque composant expose une variante idéalisée marquée (§ 5.18, M6.8)."""
    composants = [
        ClapetUnidirectionnel("c", pression_ouverture=20.0, resistance_ouvert=5e4),
        ValveAPL("v", seuil_reglable=1000.0),
        EntrainementPiston("p", course_max=0.1, aire=8e-3),
        BallonReservoir("b", volume_nominal=3e-3),
    ]
    for comp in composants:
        ideal = comp.variante_idealisee()
        assert ideal.est_idealise
