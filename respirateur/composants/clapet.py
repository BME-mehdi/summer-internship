"""Clapets unidirectionnels et valve APL (§ 5.6, M4).

Un clapet est représenté (ADR-002) par une **résistance variable** : faible
lorsqu'il est ouvert (sens passant + ΔP > seuil), très élevée lorsqu'il est
fermé. Aucune modification de topologie : seule la valeur de résistance change,
lissée sur quelques millisecondes pour éviter les discontinuités (risque R1).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from respirateur.composants.base import Composant
from respirateur.reseau.elements import Element, Resistance

#: Résistance d'une voie fermée (Pa·s·m⁻³), ADR-002.
RESISTANCE_FERMEE: float = 1.0e9


@dataclass
class _EtatClapet:
    resistance_courante: float = RESISTANCE_FERMEE


class ClapetUnidirectionnel(Composant):
    """Clapet passant dans un seul sens au-delà d'une pression d'ouverture."""

    def __init__(
        self,
        identifiant: str,
        pression_ouverture: float,
        resistance_ouvert: float,
        sens: str = "inspiratoire",
        fuite_retrograde: float = 0.0,
        competent: bool = True,
        constante_lissage: float = 2.0e-3,
    ) -> None:
        super().__init__(identifiant, ports=("entree", "sortie"))
        self.pression_ouverture = pression_ouverture
        self.resistance_ouvert = resistance_ouvert
        self.sens = sens
        self.fuite_retrograde = fuite_retrograde
        self.competent = competent
        self.constante_lissage = constante_lissage
        self._etat = _EtatClapet()

    def _resistance_cible(self, delta_p: float) -> float:
        """Résistance visée selon le sens passant et la pression d'ouverture."""
        passant = delta_p > self.pression_ouverture
        if passant:
            return self.resistance_ouvert
        # Fermé : fuite rétrograde éventuelle (clapet incompétent).
        if not self.competent and self.fuite_retrograde > 0.0:
            return self.resistance_ouvert / max(self.fuite_retrograde, 1.0e-6)
        return RESISTANCE_FERMEE

    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        a = self.noeud_par_port["entree"]
        b = self.noeud_par_port["sortie"]
        pa = self._pression(x, a)
        pb = self._pression(x, b)
        cible = self._resistance_cible(pa - pb)
        # Lissage exponentiel de la transition de résistance.
        alpha = min(dt / self.constante_lissage, 1.0)
        r = self._etat.resistance_courante
        r = r + alpha * (cible - r)
        self._etat.resistance_courante = r
        return [Resistance(noeud_a=a, noeud_b=b, valeur=r)]

    def _pression(self, x: np.ndarray, noeud: int) -> float:
        if noeud < 0 or noeud >= len(x):
            return 0.0
        return float(x[noeud])

    def etat_ouvert(self) -> bool:
        """Vrai si le clapet est actuellement en position passante."""
        return self._etat.resistance_courante < RESISTANCE_FERMEE / 100.0

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update(
            {
                "resistance_courante": self._etat.resistance_courante,
                "ouvert": self.etat_ouvert(),
                "competent": self.competent,
            }
        )
        return base

    def variante_idealisee(self) -> ClapetUnidirectionnel:
        """Clapet idéal : sans fuite rétrograde, compétent."""
        ideal = ClapetUnidirectionnel(
            self.identifiant,
            self.pression_ouverture,
            self.resistance_ouvert,
            self.sens,
            fuite_retrograde=0.0,
            competent=True,
            constante_lissage=self.constante_lissage,
        )
        ideal.est_idealise = True
        ideal.noeud_par_port = dict(self.noeud_par_port)
        return ideal


class ValveAPL(Composant):
    """Valve de limitation de pression réglable (*Adjustable Pressure Limiting*)."""

    def __init__(
        self,
        identifiant: str,
        seuil_reglable: float,
        mode_manuel: bool = False,
        resistance_ouverte: float = 5.0e5,
        constante_lissage: float = 2.0e-3,
    ) -> None:
        super().__init__(identifiant, ports=("entree", "sortie"))
        self.seuil_reglable = seuil_reglable
        self.mode_manuel = mode_manuel
        self.resistance_ouverte = resistance_ouverte
        self.constante_lissage = constante_lissage
        self._resistance_courante = RESISTANCE_FERMEE

    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        a = self.noeud_par_port["entree"]
        b = self.noeud_par_port["sortie"]
        pa = float(x[a]) if 0 <= a < len(x) else 0.0
        pb = float(x[b]) if 0 <= b < len(x) else 0.0
        cible = (
            self.resistance_ouverte
            if (pa - pb) > self.seuil_reglable
            else RESISTANCE_FERMEE
        )
        alpha = min(dt / self.constante_lissage, 1.0)
        self._resistance_courante += alpha * (cible - self._resistance_courante)
        return [Resistance(noeud_a=a, noeud_b=b, valeur=self._resistance_courante)]

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update(
            {"seuil_reglable": self.seuil_reglable, "mode_manuel": self.mode_manuel}
        )
        return base

    def variante_idealisee(self) -> ValveAPL:
        """Valve APL idéale : transition instantanée (lissage nul, § 5.18)."""
        ideal = ValveAPL(
            self.identifiant,
            seuil_reglable=self.seuil_reglable,
            mode_manuel=self.mode_manuel,
            resistance_ouverte=self.resistance_ouverte,
            constante_lissage=1.0e-9,
        )
        ideal.est_idealise = True
        ideal.noeud_par_port = dict(self.noeud_par_port)
        return ideal
