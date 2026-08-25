"""Pharmacocinétique des agents halogénés — modèle d'Eger (§ 5.9, M7.5).

Modèle multicompartimental simplifié inspiré d'Eger reliant la fraction
inspirée (FI) à la fraction alvéolaire (FA) puis aux tissus, via les
coefficients de partage sang/gaz (λ_b/g) et tissu/sang. Il reproduit :

* la **cinétique FA/FI** (montée d'autant plus rapide que la solubilité est
  faible) ;
* l'**effet de concentration** (une FI élevée accélère la montée de FA) ;
* l'**effet du second gaz** du N₂O (l'absorption massive de N₂O concentre le
  second agent et accélère sa montée).

Ce module appartient à la couche vérité (physiologie). Grandeurs : fractions
molaires (sans dimension), temps en s, volumes en m³, débits en m³·s⁻¹.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class AgentPharmaco:
    """Propriétés pharmacocinétiques d'un agent (issues de agents.yaml)."""

    nom: str
    partage_sang_gaz: float
    partage_tissu_sang: float
    mac: float


@dataclass
class Compartiment:
    """Un compartiment tissulaire : volume, débit sanguin, concentration."""

    nom: str
    volume: float                # m³
    debit_sanguin: float         # m³·s⁻¹
    concentration: float = 0.0   # fraction (équivalent gazeux)


@dataclass
class ModeleEger:
    """Modèle multicompartimental FA/FI d'un agent, avec effets N₂O.

    Le poumon est un compartiment alvéolaire de volume ``volume_alveolaire``
    ventilé à ``ventilation_alveolaire`` (m³·s⁻¹) et perfusé au débit cardiaque
    ``debit_cardiaque``. Les compartiments tissulaires (VRG, muscle, graisse)
    captent l'agent selon leur partage et leur perfusion.
    """

    agent: AgentPharmaco
    volume_alveolaire: float = 2.5e-3
    ventilation_alveolaire: float = 6.6e-5      # ~4 L/min
    debit_cardiaque: float = 8.3e-5             # ~5 L/min
    fraction_inspiree: float = 0.02
    fraction_alveolaire: float = field(default=0.0, init=False)
    compartiments: list[Compartiment] = field(default_factory=list)
    #: Fraction alvéolaire de N₂O (pour l'effet du second gaz).
    fraction_n2o: float = 0.0
    partage_n2o: float = 0.47

    def __post_init__(self) -> None:
        if not self.compartiments:
            # Groupe richement vascularisé, muscle, graisse (ordres de grandeur).
            self.compartiments = [
                Compartiment("vrg", volume=6.0e-3, debit_sanguin=6.2e-5),
                Compartiment("muscle", volume=3.3e-2, debit_sanguin=1.6e-5),
                Compartiment("graisse", volume=1.4e-2, debit_sanguin=4.0e-6),
            ]

    def avancer(self, dt: float) -> float:
        """Avance la pharmacocinétique d'un pas ``dt`` ; retourne FA courante.

        Bilan alvéolaire : apport ventilatoire (FI − FA)·V̇ moins captation
        sanguine λ·Q̇·(FA − Cveineuse). L'effet du second gaz est modélisé par
        un terme de concentration proportionnel à l'absorption de N₂O.
        """
        fa = self.fraction_alveolaire
        # Captation sanguine vers les tissus.
        c_veineuse = self._concentration_veineuse_mixte()
        captation = (
            self.agent.partage_sang_gaz
            * self.debit_cardiaque
            * (fa - c_veineuse)
        )
        apport = self.ventilation_alveolaire * (self.fraction_inspiree - fa)

        # Effet du second gaz : l'absorption de N₂O réduit le volume gazeux
        # alvéolaire et concentre l'agent (terme positif proportionnel).
        absorption_n2o = self.partage_n2o * self.debit_cardiaque * self.fraction_n2o
        effet_second_gaz = absorption_n2o * fa / max(self.volume_alveolaire, 1e-9)

        d_fa = (apport - captation) / self.volume_alveolaire + effet_second_gaz
        fa = max(fa + d_fa * dt, 0.0)
        self.fraction_alveolaire = fa

        # Mise à jour des compartiments tissulaires.
        for comp in self.compartiments:
            flux = (
                self.agent.partage_sang_gaz
                * comp.debit_sanguin
                * (fa - comp.concentration)
            )
            capacite = comp.volume * self.agent.partage_tissu_sang
            comp.concentration = max(
                comp.concentration + flux * dt / max(capacite, 1e-12), 0.0
            )
        return fa

    def _concentration_veineuse_mixte(self) -> float:
        """Concentration veineuse mixte de retour (moyenne pondérée par perfusion)."""
        debit_total = sum(c.debit_sanguin for c in self.compartiments)
        if debit_total <= 0.0:
            return 0.0
        return sum(c.debit_sanguin * c.concentration for c in self.compartiments) / debit_total

    def rapport_fa_fi(self) -> float:
        """Rapport FA/FI courant (0..1, tend vers 1 à l'équilibre)."""
        if self.fraction_inspiree <= 0.0:
            return 0.0
        return self.fraction_alveolaire / self.fraction_inspiree

    def fraction_mac(self) -> float:
        """Fraction alvéolaire exprimée en multiples de la MAC."""
        if self.agent.mac <= 0.0:
            return 0.0
        return self.fraction_alveolaire / self.agent.mac


def simuler_montee_fa_fi(
    modele: ModeleEger, duree: float, dt: float = 1.0
) -> np.ndarray:
    """Simule la montée FA/FI sur ``duree`` (s) ; retourne le tableau (t, FA/FI)."""
    n = int(round(duree / dt))
    sortie = np.zeros((n, 2), dtype=float)
    for i in range(n):
        modele.avancer(dt)
        sortie[i, 0] = (i + 1) * dt
        sortie[i, 1] = modele.rapport_fa_fi()
    return sortie
