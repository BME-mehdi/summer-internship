"""Espèces gazeuses suivies et leur ordre canonique fixe (§ 3.2, ADR-006).

L'ordre canonique **DOIT NE PAS** être modifié : il indexe tous les vecteurs
d'état de composition dans le noyau.
"""

from __future__ import annotations

from enum import IntEnum

import numpy as np


class Espece(IntEnum):
    """Indice canonique d'une espèce dans les vecteurs de composition."""

    O2 = 0
    CO2 = 1
    N2O = 2
    N2 = 3
    H2O = 4
    AGENT = 5


#: Ordre canonique fixe (§ 3.2). Toute modification invaliderait l'état.
ORDRE_CANONIQUE: tuple[str, ...] = ("O2", "CO2", "N2O", "N2", "H2O", "AGENT")

#: Nombre d'espèces suivies.
NB_ESPECES: int = len(ORDRE_CANONIQUE)

#: Masses molaires (kg·mol⁻¹) — valeurs de littérature (statut a_verifier ailleurs).
MASSE_MOLAIRE: dict[str, float] = {
    "O2": 31.998e-3,
    "CO2": 44.010e-3,
    "N2O": 44.013e-3,
    "N2": 28.014e-3,
    "H2O": 18.015e-3,
    "AGENT": 200.0e-3,  # ordre de grandeur d'un halogéné ; surchargé par agent.yaml
}


def indice(nom: str) -> int:
    """Retourne l'indice canonique d'une espèce par son nom."""
    return int(Espece[nom])


def vecteur_zero() -> np.ndarray:
    """Retourne un vecteur de composition nul (NB_ESPECES,)."""
    return np.zeros(NB_ESPECES, dtype=float)


def air_ambiant_fractions() -> np.ndarray:
    """Fractions molaires approximatives de l'air ambiant sec."""
    f = vecteur_zero()
    f[Espece.O2] = 0.2095
    f[Espece.N2] = 0.7905
    return f
