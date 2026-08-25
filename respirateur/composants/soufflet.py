"""Soufflet et ballon réservoir (§ 5.6, M4).

* Le **soufflet** est un réservoir à volume borné entraîné par un gaz moteur.
* Le **ballon** est un réservoir souple à compliance non linéaire (raidissement
  au-delà du volume nominal), présent sur la branche manuelle.

Représentés dans le réseau par une capacité (compliance) reliée à la référence.
Couche vérité ; grandeurs en SI.
"""

from __future__ import annotations

import numpy as np

from respirateur.composants.base import Composant
from respirateur.reseau.elements import MASSE, Capacite, Element


class Soufflet(Composant):
    """Réservoir à soufflet de volume borné, à compliance quasi constante."""

    def __init__(
        self,
        identifiant: str,
        volume_max: float,
        compliance: float = 5.0e-8,
        ascendant: bool = True,
        fuite: float = 0.0,
    ) -> None:
        super().__init__(identifiant, ports=("entree",))
        self.volume_max = volume_max
        self.compliance = compliance
        self.ascendant = ascendant
        self.fuite = fuite
        self.volume = 0.0

    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        del dt, x
        a = self.noeud_par_port["entree"]
        return [Capacite(noeud_a=a, noeud_b=MASSE, compliance=self.compliance)]

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update({"volume": self.volume, "ascendant": self.ascendant})
        return base

    def variante_idealisee(self) -> Soufflet:
        """Soufflet idéal : sans fuite (§ 5.18)."""
        ideal = Soufflet(
            self.identifiant,
            volume_max=self.volume_max,
            compliance=self.compliance,
            ascendant=self.ascendant,
            fuite=0.0,
        )
        ideal.est_idealise = True
        ideal.noeud_par_port = dict(self.noeud_par_port)
        return ideal


class BallonReservoir(Composant):
    """Ballon souple à compliance non linéaire (raidissement en surpression)."""

    def __init__(
        self,
        identifiant: str,
        volume_nominal: float,
        compliance_non_lineaire: float = 1.0e-8,
    ) -> None:
        super().__init__(identifiant, ports=("entree",))
        self.volume_nominal = volume_nominal
        self.compliance_non_lineaire = compliance_non_lineaire
        self.volume = 0.0
        self._pression_precedente = 0.0

    def compliance_locale(self, pression_relative: float) -> float:
        """Compliance décroissant avec la pression (raidissement du ballon)."""
        # Compliance de base atténuée quand la pression monte.
        facteur = 1.0 / (1.0 + max(pression_relative, 0.0) / 2000.0)
        return self.compliance_non_lineaire * facteur

    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        del dt
        a = self.noeud_par_port["entree"]
        p_rel = float(x[a]) if 0 <= a < len(x) else 0.0
        c = self.compliance_locale(p_rel)
        return [Capacite(noeud_a=a, noeud_b=MASSE, compliance=c)]

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update({"volume": self.volume, "volume_nominal": self.volume_nominal})
        return base

    def variante_idealisee(self) -> BallonReservoir:
        """Ballon idéal : compliance linéaire (raidissement neutralisé, § 5.18)."""
        ideal = _BallonReservoirIdeal(
            self.identifiant,
            volume_nominal=self.volume_nominal,
            compliance_non_lineaire=self.compliance_non_lineaire,
        )
        ideal.est_idealise = True
        ideal.noeud_par_port = dict(self.noeud_par_port)
        return ideal


class _BallonReservoirIdeal(BallonReservoir):
    """Variante idéale du ballon : compliance constante (pas de raidissement)."""

    def compliance_locale(self, pression_relative: float) -> float:
        """Compliance constante, indépendante de la pression (§ 5.18)."""
        del pression_relative
        return self.compliance_non_lineaire
