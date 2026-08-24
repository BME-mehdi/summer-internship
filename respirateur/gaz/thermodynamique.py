"""Thermodynamique : pression de vapeur saturante (Antoine), enthalpie (§ M3).

Toutes les grandeurs sont en SI. L'équation d'Antoine est utilisée sous la forme
`log10(P/Pa) = A − B/(C + T/K)` avec des coefficients propres à chaque agent
(fournis en M7 via `donnees/agents.yaml`).
"""

from __future__ import annotations

import numpy as np


def pression_vapeur_antoine(coeffs: tuple[float, float, float], temperature: float) -> float:
    """Pression de vapeur saturante (Pa) par l'équation d'Antoine.

    `log10(P) = A − B/(C + T)`, coefficients calibrés pour P en Pa et T en K.
    """
    a, b, c = coeffs
    return float(10.0 ** (a - b / (c + temperature)))


def enthalpie_sensible(masse: float, capacite_massique: float, delta_t: float) -> float:
    """Variation d'enthalpie sensible `ΔH = m·c·ΔT` (J)."""
    return masse * capacite_massique * delta_t


def energie_vaporisation(moles: float, enthalpie_molaire: float) -> float:
    """Énergie absorbée par vaporisation `E = n·ΔH_vap` (J)."""
    return moles * enthalpie_molaire


def clamp_positive(valeur: np.ndarray) -> np.ndarray:
    """Force la positivité (garde-fou numérique de composition)."""
    resultat: np.ndarray = np.maximum(valeur, 0.0)
    return resultat
