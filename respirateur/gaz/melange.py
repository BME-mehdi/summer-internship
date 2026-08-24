"""Mélanges gazeux : conversions moles ↔ fractions, masse molaire moyenne (§ M3).

Toutes les grandeurs sont en SI : moles (mol), fractions (sans dimension),
masse molaire (kg·mol⁻¹).
"""

from __future__ import annotations

import numpy as np

from respirateur.gaz.especes import MASSE_MOLAIRE, NB_ESPECES, ORDRE_CANONIQUE

#: Vecteur des masses molaires dans l'ordre canonique.
_MASSES = np.array([MASSE_MOLAIRE[nom] for nom in ORDRE_CANONIQUE], dtype=float)

#: Tolérance sur la somme des fractions molaires (doit valoir 1).
TOLERANCE_SOMME_FRACTIONS: float = 1.0e-9


def total_moles(moles: np.ndarray) -> float:
    """Somme des moles de toutes les espèces."""
    return float(np.sum(moles))


def fractions_molaires(moles: np.ndarray) -> np.ndarray:
    """Fractions molaires à partir d'un vecteur de moles.

    Retourne un vecteur nul si le total est nul (compartiment vide).
    """
    total = total_moles(moles)
    if total <= 0.0:
        return np.zeros(NB_ESPECES, dtype=float)
    return moles / total


def moles_depuis_fractions(fractions: np.ndarray, total: float) -> np.ndarray:
    """Vecteur de moles à partir de fractions molaires et d'un total."""
    return fractions * total


def masse_molaire_moyenne(fractions: np.ndarray) -> float:
    """Masse molaire moyenne (kg·mol⁻¹) d'un mélange donné par ses fractions."""
    return float(np.dot(fractions, _MASSES))


def somme_fractions_valide(fractions: np.ndarray) -> bool:
    """Vrai si la somme des fractions vaut 1 à la tolérance déclarée.

    Un vecteur nul (compartiment vide) est accepté comme cas dégénéré.
    """
    s = float(np.sum(fractions))
    return s == 0.0 or abs(s - 1.0) <= TOLERANCE_SOMME_FRACTIONS


def moles_gaz_parfait(volume: float, pression: float, temperature: float) -> float:
    """Quantité totale de matière (mol) d'un gaz parfait : `n = PV/RT`."""
    from respirateur.unites import R_GAZ_PARFAITS

    return pression * volume / (R_GAZ_PARFAITS * temperature)
