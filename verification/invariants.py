"""Invariants de vérification à deux niveaux (§ M3, ADR-006).

* Invariants **peu coûteux** (permanents) : somme des fractions = 1, positivité
  des moles.
* Invariants **coûteux** (mode débogage) : conservation globale par espèce,
  clôture volumique.

Ce module fournit des fonctions pures évaluant ces invariants, plus un
:class:`SurveillantInvariants` réglable par niveau.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np

from respirateur.gaz.melange import TOLERANCE_SOMME_FRACTIONS, somme_fractions_valide


class NiveauInvariants(Enum):
    """Niveau d'activation des invariants."""

    PEU_COUTEUX = "peu_couteux"
    COMPLET = "complet"


class ViolationInvariant(Exception):
    """Levée lorsqu'un invariant est violé au-delà de la tolérance."""


def positivite_moles(moles: np.ndarray, tolerance: float = 1.0e-15) -> bool:
    """Vrai si toutes les moles sont non négatives (à la tolérance près)."""
    return bool(np.all(moles >= -tolerance))


def somme_fractions(fractions: np.ndarray) -> bool:
    """Vrai si la somme des fractions vaut 1 (ou 0 pour un volume vide)."""
    return somme_fractions_valide(fractions)


def residu_conservation_espece(
    moles_initiales: np.ndarray,
    moles_finales: np.ndarray,
    entrees: np.ndarray,
    sorties: np.ndarray,
) -> np.ndarray:
    """Résidu `entrée − sortie − accumulation` par espèce (mol).

    Doit valoir ~0 à la précision numérique pour un système conservatif.
    """
    accumulation = moles_finales - moles_initiales
    return np.asarray(entrees - sorties - accumulation, dtype=float)


@dataclass
class SurveillantInvariants:
    """Surveille les invariants au niveau choisi et lève en cas de violation."""

    niveau: NiveauInvariants = NiveauInvariants.PEU_COUTEUX
    tolerance_moles: float = 1.0e-15
    tolerance_conservation: float = 1.0e-12

    def verifier_volume(self, moles: np.ndarray, fractions: np.ndarray) -> None:
        """Vérifie les invariants peu coûteux d'un volume."""
        if not positivite_moles(moles, self.tolerance_moles):
            raise ViolationInvariant(
                f"Moles négatives détectées : min={float(np.min(moles)):.3e}"
            )
        if not somme_fractions(fractions):
            s = float(np.sum(fractions))
            raise ViolationInvariant(
                f"Somme des fractions ≠ 1 : {s:.12f} "
                f"(tol {TOLERANCE_SOMME_FRACTIONS:.1e})"
            )

    def verifier_conservation(
        self,
        moles_initiales: np.ndarray,
        moles_finales: np.ndarray,
        entrees: np.ndarray,
        sorties: np.ndarray,
    ) -> np.ndarray:
        """Vérifie la conservation par espèce (invariant coûteux, mode complet)."""
        residu = residu_conservation_espece(
            moles_initiales, moles_finales, entrees, sorties
        )
        if self.niveau is NiveauInvariants.COMPLET:
            ampleur = float(np.max(np.abs(residu)))
            if ampleur > self.tolerance_conservation:
                raise ViolationInvariant(
                    f"Non-conservation par espèce : résidu max={ampleur:.3e} "
                    f"(tol {self.tolerance_conservation:.1e})"
                )
        return residu
