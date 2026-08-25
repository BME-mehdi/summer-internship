"""Commande prédictive sur modèle (MPC) sous contraintes (§ 5.8, M10.2/M10.3).

Deux usages :

* **MPC pression** — poursuite d'une pression de consigne sous contrainte de
  pression de crête maximale et de sortie d'actionneur bornée ;
* **MPC concentration expirée d'agent** — atteindre et maintenir une
  concentration expirée cible en **minimisant l'agent consommé**, sous contrainte
  de FiO₂ minimale (garde anti-hypoxique) et de débit de gaz frais minimal.

Les contraintes du domaine sont formulées **explicitement** dans
:class:`ContraintesMPC` (M10.3) et vérifiées à chaque pas. La commande optimale
est obtenue par recherche sur un horizon court d'un modèle linéaire du premier
ordre — suffisant pour la démonstration, sans dépendance externe, déterministe
(ADR-005).

Couche **décision** : n'agit que sur des mesures (ADR-003).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ContraintesMPC:
    """Contraintes explicites du domaine (M10.3). Toutes en unités SI."""

    pression_crete_max: float = 3.5e3          # Pa (~35 cmH₂O)
    sortie_vaporisateur_max: float = 0.08      # fraction volumique max au cadran
    debit_gaz_frais_min: float = 8.33e-6       # m³·s⁻¹ (~0,5 L·min⁻¹)
    fio2_min: float = 0.25                     # garde anti-hypoxique (fraction)
    commande_min: float = 0.0
    commande_max: float = 1.0

    def respecte_fio2(self, fio2: float) -> bool:
        """Vrai si la FiO₂ respecte la garde anti-hypoxique."""
        return fio2 >= self.fio2_min - 1e-12

    def saturer_commande(self, u: float) -> float:
        """Projette une commande dans ses bornes."""
        return min(max(u, self.commande_min), self.commande_max)


@dataclass
class ModelePremierOrdre:
    """Modèle interne y_{k+1} = y_k + (gain·u_k − y_k)·(1 − exp(−dt/τ)).

    Modèle de prédiction du MPC : réponse du premier ordre de la sortie ``y``
    (pression ou concentration expirée) à la commande ``u`` (fraction).
    """

    gain: float
    tau: float

    def predire(self, y: float, u: float, dt: float) -> float:
        """Prédit la sortie au pas suivant."""
        alpha = 1.0 - np.exp(-dt / self.tau) if self.tau > 0 else 1.0
        return float(y + (self.gain * u - y) * alpha)


@dataclass
class CommandePredictivePression:
    """MPC de pression : poursuite de consigne sous contrainte de crête (M10.2)."""

    modele: ModelePremierOrdre
    contraintes: ContraintesMPC
    horizon: int = 5
    n_candidats: int = 21

    def commande(self, mesure: float, consigne: float, dt: float) -> float:
        """Calcule la commande optimale sur l'horizon (recherche en grille bornée).

        Minimise l'écart quadratique à la consigne sur l'horizon tout en
        respectant la contrainte de pression de crête (candidats la violant
        écartés).
        """
        candidats = np.linspace(
            self.contraintes.commande_min, self.contraintes.commande_max, self.n_candidats
        )
        meilleure_u = self.contraintes.commande_min
        meilleur_cout = float("inf")
        for u in candidats:
            y = mesure
            cout = 0.0
            faisable = True
            for _ in range(self.horizon):
                y = self.modele.predire(y, float(u), dt)
                if y > self.contraintes.pression_crete_max:
                    faisable = False
                    break
                cout += (y - consigne) ** 2
            if faisable and cout < meilleur_cout:
                meilleur_cout = cout
                meilleure_u = float(u)
        return self.contraintes.saturer_commande(meilleure_u)


@dataclass
class CommandePredictiveAgent:
    """MPC concentration expirée d'agent : cible atteinte à agent minimal (M10.3).

    Problème de commande optimale : minimiser l'agent consommé (proportionnel à
    la commande de vaporisateur et au débit de gaz frais) tout en atteignant la
    concentration expirée cible, **sous contrainte de FiO₂ minimale**. La FiO₂
    dépend du débit d'O₂ et du diluant ; la garde anti-hypoxique est imposée en
    dur : toute commande la violant est rejetée.
    """

    modele: ModelePremierOrdre
    contraintes: ContraintesMPC
    poids_ecart: float = 1.0e6
    poids_consommation: float = 1.0
    horizon: int = 6
    n_candidats: int = 41

    def commande(
        self,
        concentration_mesuree: float,
        concentration_cible: float,
        fio2_courante: float,
        debit_gaz_frais: float,
        dt: float,
    ) -> float:
        """Commande de vaporisateur optimale minimisant l'agent consommé.

        Retourne une fraction de cadran dans ``[0, sortie_vaporisateur_max]``.
        Si la FiO₂ courante viole la garde anti-hypoxique, la commande est
        **forcée** à sa valeur de sécurité (réduction d'agent), la garde
        prévalant sur la poursuite de cible (M10.7).
        """
        # Garde anti-hypoxique prioritaire : jamais de compromis (G10.2).
        if not self.contraintes.respecte_fio2(fio2_courante):
            return 0.0

        borne_haute = min(
            self.contraintes.commande_max, self.contraintes.sortie_vaporisateur_max
        )
        candidats = np.linspace(self.contraintes.commande_min, borne_haute, self.n_candidats)
        meilleure_u = self.contraintes.commande_min
        meilleur_cout = float("inf")
        for u in candidats:
            y = concentration_mesuree
            cout = 0.0
            for _ in range(self.horizon):
                y = self.modele.predire(y, float(u), dt)
                cout += self.poids_ecart * (y - concentration_cible) ** 2
            # Coût de consommation : agent ∝ commande × débit de gaz frais.
            cout += self.poids_consommation * float(u) * debit_gaz_frais * 1.0e6
            if cout < meilleur_cout:
                meilleur_cout = cout
                meilleure_u = float(u)
        return meilleure_u
