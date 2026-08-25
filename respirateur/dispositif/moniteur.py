"""Couche DÉCISION — moniteur des grandeurs ventilatoires (§ 5.8, M5).

Le moniteur calcule les grandeurs cliniques dérivées **exclusivement** à partir
des signaux *perçus* (mesurés), jamais de la vérité (ADR-003, porte G5.1). Il
ne consomme donc que des ``float`` fournis par la couche perception, agrégés
dans un :class:`EchantillonMoniteur`.

Grandeurs produites (§ 5.8, instruction M5.4) : compliance dynamique, résistance
inspiratoire, pression motrice, puissance mécanique, PEEP intrinsèque, et les
boucles pression-volume et débit-volume.

Toutes les grandeurs internes sont en SI (ADR-001).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class EchantillonMoniteur:
    """Un échantillon horodaté de signaux **mesurés** (unités SI)."""

    temps: float
    pression_voies: float        # Pa relatif (mesuré)
    debit: float                 # m³·s⁻¹ (mesuré)
    volume: float                # m³ au-dessus du repos (mesuré/intégré)


@dataclass
class Moniteur:
    """Calcule les indices ventilatoires à partir des signaux perçus.

    Le moniteur accumule les échantillons d'un cycle, puis restitue les indices
    à la clôture du cycle. La séparation vérité/perception est structurelle : ce
    module n'importe aucune couche vérité.
    """

    _echantillons: list[EchantillonMoniteur] = field(default_factory=list)

    def reinitialiser(self) -> None:
        """Vide le tampon d'échantillons (nouveau cycle)."""
        self._echantillons.clear()

    def ajouter(self, echantillon: EchantillonMoniteur) -> None:
        """Ajoute un échantillon mesuré au cycle courant."""
        self._echantillons.append(echantillon)

    # ------------------------------------------------------------------
    @property
    def nb_echantillons(self) -> int:
        """Nombre d'échantillons accumulés."""
        return len(self._echantillons)

    def pression_crete(self) -> float:
        """Pression de crête mesurée (Pa relatif)."""
        return max((e.pression_voies for e in self._echantillons), default=0.0)

    def peep(self) -> float:
        """PEEP mesurée : pression en fin d'expiration (dernier échantillon)."""
        if not self._echantillons:
            return 0.0
        return self._echantillons[-1].pression_voies

    def volume_courant(self) -> float:
        """Volume courant mesuré : excursion de volume sur le cycle (m³)."""
        if not self._echantillons:
            return 0.0
        volumes = [e.volume for e in self._echantillons]
        return max(volumes) - min(volumes)

    def compliance_dynamique(self) -> float:
        """Compliance dynamique `Vt / (Pcrête − PEEP)` (m³·Pa⁻¹).

        Approximation clinique usuelle ; requiert une pression motrice positive.
        """
        motrice = self.pression_motrice()
        if motrice <= 0.0:
            return float("nan")
        return self.volume_courant() / motrice

    def pression_motrice(self) -> float:
        """Pression motrice `Pcrête − PEEP` (Pa)."""
        return self.pression_crete() - self.peep()

    def resistance_inspiratoire(self) -> float:
        """Résistance inspiratoire estimée `ΔP / Q̇` au débit de pointe (Pa·s·m⁻³).

        Estimée sur l'échantillon de débit inspiratoire maximal, en rapportant
        l'écart de pression au débit correspondant.
        """
        insp = [e for e in self._echantillons if e.debit > 0.0]
        if not insp:
            return float("nan")
        pic = max(insp, key=lambda e: e.debit)
        if pic.debit <= 0.0:
            return float("nan")
        return (pic.pression_voies - self.peep()) / pic.debit

    def puissance_mecanique(self) -> float:
        """Puissance mécanique du cycle `∮ P dV / T` (W).

        Intégrale de la pression sur le volume (aire de la boucle P–V),
        rapportée à la durée du cycle. Utilise la règle des trapèzes.
        """
        if len(self._echantillons) < 2:
            return 0.0
        p = np.array([e.pression_voies for e in self._echantillons])
        v = np.array([e.volume for e in self._echantillons])
        # Travail sur le cycle = ∮ P dV (aire algébrique de la boucle).
        travail = float(abs(np.trapezoid(p, v)))
        duree = self._echantillons[-1].temps - self._echantillons[0].temps
        if duree <= 0.0:
            return 0.0
        return travail / duree

    def peep_intrinseque(self) -> float:
        """PEEP intrinsèque : surpression de fin d'expiration au-delà de la PEEP réglée.

        Estimée comme l'écart entre la pression minimale observée en fin de
        cycle et zéro (référence de PEEP externe nulle par défaut).
        """
        if not self._echantillons:
            return 0.0
        fin_expiration = self._echantillons[len(self._echantillons) // 2 :]
        return min((e.pression_voies for e in fin_expiration), default=0.0)

    def boucle_pression_volume(self) -> np.ndarray:
        """Boucle pression-volume : tableau `(n, 2)` colonnes (pression, volume)."""
        if not self._echantillons:
            return np.zeros((0, 2), dtype=float)
        return np.array(
            [[e.pression_voies, e.volume] for e in self._echantillons], dtype=float
        )

    def boucle_debit_volume(self) -> np.ndarray:
        """Boucle débit-volume : tableau `(n, 2)` colonnes (débit, volume)."""
        if not self._echantillons:
            return np.zeros((0, 2), dtype=float)
        return np.array(
            [[e.debit, e.volume] for e in self._echantillons], dtype=float
        )
