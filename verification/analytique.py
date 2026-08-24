"""Solutions analytiques fermées de référence (verification niveau N1, § M2).

Ces fonctions fournissent les solutions exactes contre lesquelles le solveur
réseau est confronté (portes G2.1, G2.2). Toutes les grandeurs sont en SI.
"""

from __future__ import annotations

import math


def expiration_passive(p0: float, t: float, resistance: float, compliance: float) -> float:
    """Décharge passive d'une compliance à travers une résistance.

    `P(t) = P₀·e^(−t/RC)` (pression relative, référence nulle).
    """
    tau = resistance * compliance
    return p0 * math.exp(-t / tau)


def inflation_debit_constant(
    debit: float, t: float, resistance: float, compliance: float
) -> float:
    """Inflation à débit constant d'un poumon RC linéaire (pression relative).

    `P(t) = Q·R + Q·t/C` — saut résistif immédiat + rampe capacitive.
    """
    return debit * resistance + debit * t / compliance


def constante_temps(resistance: float, compliance: float) -> float:
    """Constante de temps `τ = R·C` d'un compartiment unique (s)."""
    return resistance * compliance


def lavage_compartiment(
    fraction_initiale: float,
    fraction_alimentation: float,
    t: float,
    volume: float,
    debit: float,
) -> float:
    """Lavage exponentiel d'un compartiment unique parfaitement mélangé.

    `f(t) = f_alim + (f₀ − f_alim)·e^(−t/τ)`, avec `τ = V/Q̇`.
    """
    tau = volume / debit
    return fraction_alimentation + (fraction_initiale - fraction_alimentation) * math.exp(
        -t / tau
    )
