"""Vaporisateurs d'agent halogéné (§ 5.6/5.9, M7.1/M7.2).

Deux variantes physiquement distinctes :

* :class:`VaporisateurByPassVariable` — une fraction du débit de gaz frais est
  dérivée vers la cuve, s'y sature en vapeur (équation d'Antoine), puis se
  recombine. La pression partielle délivrée dépend de la température de cuve et
  se **préserve** largement en altitude, tandis que le **pourcentage volumique**
  varie (M7.2). L'évaporation refroidit la cuve et consomme le liquide.
* :class:`VaporisateurInjectionChauffee` — chambre régulée en température et en
  pression (type desflurane) ; la correction d'altitude y est **explicite**.

Ces composants relèvent de la couche vérité ; toutes les grandeurs sont SI.
Ils exposent leur état comme observables inspectables (M6.4).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from respirateur.composants.base import Composant
from respirateur.reseau.elements import Element, Resistance
from respirateur.unites import (
    MMHG_VERS_PA,
    PRESSION_ATMOSPHERIQUE_NORMALE,
    R_GAZ_PARFAITS,
    ZERO_CELSIUS_EN_K,
)

#: Coefficients d'Antoine (log10(P[mmHg]) = A − B/(C + T[°C])) — sévoflurane.
#: Ajustés pour reproduire ~157 mmHg à 20 °C (statut a_verifier, agents.yaml).
ANTOINE_SEVOFLURANE: tuple[float, float, float] = (7.2238, 1257.0, 230.0)
#: Coefficients d'Antoine — desflurane (ajustés pour ~669 mmHg à 20 °C).
ANTOINE_DESFLURANE: tuple[float, float, float] = (7.0300, 1113.0, 245.0)

_ANTOINE_PAR_AGENT = {
    "sevoflurane": ANTOINE_SEVOFLURANE,
    "desflurane": ANTOINE_DESFLURANE,
}


def pression_vapeur_saturante(agent: str, temperature_k: float) -> float:
    """Pression de vapeur saturante (Pa) par l'équation d'Antoine.

    L'équation d'Antoine est exprimée en mmHg et °C ; la conversion vers le SI
    est faite ici (frontière interne assumée, facteur détenu par unites.py).
    """
    if agent not in _ANTOINE_PAR_AGENT:
        raise ValueError(f"Agent sans coefficients d'Antoine : {agent!r}")
    a, b, c = _ANTOINE_PAR_AGENT[agent]
    t_celsius = temperature_k - ZERO_CELSIUS_EN_K
    p_mmhg = 10.0 ** (a - b / (c + t_celsius))
    return float(p_mmhg) * MMHG_VERS_PA


@dataclass
class _EtatCuve:
    temperature_k: float
    volume_liquide: float          # m³ de liquide restant
    moles_delivrees: float = 0.0


class VaporisateurByPassVariable(Composant):
    """Vaporisateur à by-pass variable : cadran = fraction dérivée vers la cuve."""

    def __init__(
        self,
        identifiant: str,
        agent: str = "sevoflurane",
        reglage_cadran: float = 0.02,
        temperature_cuve: float = 293.15,
        volume_liquide_initial: float = 2.0e-4,
        masse_molaire_agent: float = 200.05e-3,
        masse_volumique_liquide: float = 1520.0,
        chaleur_vaporisation: float = 32500.0,
        capacite_thermique_cuve: float = 400.0,
        resistance_interne: float = 5.0e4,
    ) -> None:
        super().__init__(identifiant, ports=("entree", "sortie"))
        self.agent = agent
        self.reglage_cadran = reglage_cadran     # fraction volumique cible (0..1)
        self.masse_molaire_agent = masse_molaire_agent
        self.masse_volumique_liquide = masse_volumique_liquide
        self.chaleur_vaporisation = chaleur_vaporisation
        self.capacite_thermique_cuve = capacite_thermique_cuve
        self.resistance_interne = resistance_interne
        self.defaillant = False
        self._etat = _EtatCuve(
            temperature_k=temperature_cuve, volume_liquide=volume_liquide_initial
        )

    # ------------------------------------------------------------------
    def fraction_saturation(self, pression_ambiante: float) -> float:
        """Fraction molaire de saturation dans la cuve `Pvap / Pambiante`."""
        p_vap = pression_vapeur_saturante(self.agent, self._etat.temperature_k)
        return min(p_vap / max(pression_ambiante, 1.0), 1.0)

    def concentration_delivree(
        self, pression_ambiante: float = PRESSION_ATMOSPHERIQUE_NORMALE
    ) -> float:
        """Fraction volumique délivrée en sortie pour le réglage courant.

        Modèle de mélange by-pass : la fraction dérivée vers la cuve en ressort
        saturée ; le splitting ratio est ajusté pour viser ``reglage_cadran`` à
        la pression d'étalonnage (atmosphère normale). En altitude, le splitting
        ratio est mécaniquement figé, donc la **pression partielle** est
        préservée alors que la **fraction volumique** augmente (M7.2).
        """
        if self.defaillant:
            return 0.0
        sat_etalon = self.fraction_saturation(PRESSION_ATMOSPHERIQUE_NORMALE)
        if sat_etalon <= 0.0:
            return 0.0
        # Splitting ratio figé, déterminé à l'étalonnage pour donner le cadran.
        ratio = self.reglage_cadran / sat_etalon
        ratio = min(max(ratio, 0.0), 1.0)
        sat_courante = self.fraction_saturation(pression_ambiante)
        return ratio * sat_courante

    def pression_partielle_delivree(
        self, pression_ambiante: float = PRESSION_ATMOSPHERIQUE_NORMALE
    ) -> float:
        """Pression partielle d'agent délivrée (Pa) = fraction × Pambiante."""
        return self.concentration_delivree(pression_ambiante) * pression_ambiante

    def consommer(self, debit_gaz_frais: float, dt: float) -> float:
        """Consomme le liquide et refroidit la cuve sur un pas ``dt``.

        Retourne les moles d'agent délivrées sur le pas. Le débit de gaz frais
        est en m³·s⁻¹ ; l'évaporation absorbe la chaleur latente et refroidit la
        cuve (dépendance à la température → rétroaction négative).
        """
        if self.defaillant or self._etat.volume_liquide <= 0.0:
            return 0.0
        fraction = self.concentration_delivree(PRESSION_ATMOSPHERIQUE_NORMALE)
        volume_agent_gazeux = fraction * debit_gaz_frais * dt          # m³ vapeur
        # Moles de vapeur via gaz parfait aux conditions de cuve.
        moles = (
            volume_agent_gazeux
            * PRESSION_ATMOSPHERIQUE_NORMALE
            / (R_GAZ_PARFAITS * self._etat.temperature_k)
        )
        volume_liquide_consomme = (
            moles * self.masse_molaire_agent / self.masse_volumique_liquide
        )
        self._etat.volume_liquide = max(
            self._etat.volume_liquide - volume_liquide_consomme, 0.0
        )
        # Refroidissement par évaporation : ΔT = −Q_lat / C_th.
        chaleur = moles * self.chaleur_vaporisation
        self._etat.temperature_k -= chaleur / self.capacite_thermique_cuve
        self._etat.moles_delivrees += moles
        return moles

    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        del dt, x
        a = self.noeud_par_port["entree"]
        b = self.noeud_par_port["sortie"]
        return [Resistance(noeud_a=a, noeud_b=b, valeur=self.resistance_interne)]

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update(
            {
                "agent": self.agent,
                "reglage_cadran": self.reglage_cadran,
                "temperature_cuve": self._etat.temperature_k,
                "volume_liquide": self._etat.volume_liquide,
                "concentration_delivree": self.concentration_delivree(),
                "defaillant": self.defaillant,
            }
        )
        return base

    def variante_idealisee(self) -> VaporisateurByPassVariable:
        """Vaporisateur idéal : cuve isotherme, réserve infinie (§ 5.18)."""
        ideal = _VaporisateurByPassIsotherme(
            self.identifiant,
            agent=self.agent,
            reglage_cadran=self.reglage_cadran,
            temperature_cuve=self._etat.temperature_k,
            volume_liquide_initial=float("inf"),
            masse_molaire_agent=self.masse_molaire_agent,
        )
        ideal.est_idealise = True
        ideal.noeud_par_port = dict(self.noeud_par_port)
        return ideal


class _VaporisateurByPassIsotherme(VaporisateurByPassVariable):
    """Variante idéale : la cuve ne refroidit pas (isotherme)."""

    def consommer(self, debit_gaz_frais: float, dt: float) -> float:
        temperature = self._etat.temperature_k
        moles = super().consommer(debit_gaz_frais, dt)
        self._etat.temperature_k = temperature  # restaurée : isotherme
        self._etat.volume_liquide = float("inf")
        return moles


class VaporisateurInjectionChauffee(Composant):
    """Vaporisateur à injection chauffée (type desflurane) : chambre régulée.

    La chambre est maintenue à température et pression constantes ; la
    concentration délivrée est directement le réglage du cadran, **mais** la
    correction d'altitude est explicite : la fraction volumique doit être
    corrigée pour préserver la pression partielle (M7.2).
    """

    def __init__(
        self,
        identifiant: str,
        agent: str = "desflurane",
        reglage_cadran: float = 0.06,
        temperature_chambre: float = 312.15,      # ~39 °C régulé
        pression_chambre: float = 2.0e5,
        resistance_interne: float = 5.0e4,
    ) -> None:
        super().__init__(identifiant, ports=("entree", "sortie"))
        self.agent = agent
        self.reglage_cadran = reglage_cadran
        self.temperature_chambre = temperature_chambre
        self.pression_chambre = pression_chambre
        self.resistance_interne = resistance_interne
        self.correction_altitude_active = True
        self.defaillant = False

    def concentration_delivree(
        self, pression_ambiante: float = PRESSION_ATMOSPHERIQUE_NORMALE
    ) -> float:
        """Fraction volumique délivrée, avec correction d'altitude explicite.

        Sans correction, la fraction volumique reste égale au cadran mais la
        pression partielle **chute** en altitude — d'où la correction explicite.
        """
        if self.defaillant:
            return 0.0
        if not self.correction_altitude_active:
            return self.reglage_cadran
        # Correction : préserver la pression partielle de l'étalonnage.
        facteur = PRESSION_ATMOSPHERIQUE_NORMALE / max(pression_ambiante, 1.0)
        return min(self.reglage_cadran * facteur, 1.0)

    def pression_partielle_delivree(
        self, pression_ambiante: float = PRESSION_ATMOSPHERIQUE_NORMALE
    ) -> float:
        """Pression partielle d'agent délivrée (Pa)."""
        return self.concentration_delivree(pression_ambiante) * pression_ambiante

    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        del dt, x
        a = self.noeud_par_port["entree"]
        b = self.noeud_par_port["sortie"]
        return [Resistance(noeud_a=a, noeud_b=b, valeur=self.resistance_interne)]

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update(
            {
                "agent": self.agent,
                "reglage_cadran": self.reglage_cadran,
                "temperature_chambre": self.temperature_chambre,
                "correction_altitude_active": self.correction_altitude_active,
                "concentration_delivree": self.concentration_delivree(),
                "defaillant": self.defaillant,
            }
        )
        return base
