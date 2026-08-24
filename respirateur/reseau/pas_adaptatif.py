"""Contrôle du sous-découpage adaptatif du pas de temps (§ M2, instr. 5).

Le pas de référence est 1 ms (1 kHz, ADR-008). Lorsque la variation d'état
excède un seuil, le pas est sous-découpé en sous-pas plus fins, puis restauré.

Ce module fournit une politique simple et déterministe : il propose une liste de
sous-pas dont la somme vaut exactement `dt`, en fonction d'une estimation de
variation relative fournie par l'appelant.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PolitiquePasAdaptatif:
    """Décide du sous-découpage d'un pas selon la variation observée."""

    variation_max: float = 0.05
    facteur_min: int = 1
    facteur_max: int = 64

    def nombre_sous_pas(self, variation_relative: float) -> int:
        """Nombre de sous-pas (puissance de 2) pour borner la variation.

        Doublage tant que la variation dépasse le seuil, borné par
        `facteur_max`.
        """
        n = self.facteur_min
        v = abs(variation_relative)
        while v > self.variation_max and n < self.facteur_max:
            n *= 2
            v /= 2.0
        return n

    def sous_pas(self, dt: float, variation_relative: float) -> list[float]:
        """Retourne une liste de sous-pas dont la somme vaut exactement `dt`."""
        n = self.nombre_sous_pas(variation_relative)
        pas = dt / n
        return [pas] * n
