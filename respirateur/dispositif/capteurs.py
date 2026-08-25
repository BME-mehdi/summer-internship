"""Couche PERCEPTION — modèles de capteurs (§ 5.8, M5).

Cette couche est la **seule** autorisée à lire la couche vérité (ADR-003,
§ 5.2) : un capteur reçoit une grandeur vraie et en produit une grandeur
*mesurée*, distincte, entachée des imperfections d'un instrument réel.

Chaque capteur modélise explicitement (§ 5.8, instruction M5.1) :

* **quantification** sur ``bits_can`` bits de convertisseur sur ``pleine_echelle`` ;
* **bruit** gaussien d'écart-type déclaré ;
* **dérive** d'offset et de gain (injectable) ;
* **retard de premier ordre** (constante de temps) ;
* **retard de transport pur** (ligne d'aspiration, temps de propagation).

Le déterminisme (ADR-005) est garanti par un générateur aléatoire explicitement
graine : deux exécutions de même graine produisent une trace identique.

Toutes les grandeurs sont en unités SI (ADR-001) ; la conversion clinique
n'intervient qu'à l'affichage.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from respirateur.gaz.especes import Espece


@dataclass
class ModeleCapteur:
    """Modèle générique d'un capteur imparfait (couche perception, § 5.8).

    Le capteur maintient l'état nécessaire au retard de premier ordre (dernière
    sortie filtrée) et au retard de transport (historique horodaté). Les dérives
    sont des grandeurs additives (offset) et multiplicatives (gain) modifiables
    en cours d'exécution par :meth:`injecter_derive`.
    """

    periode_echantillonnage: float = 1.0e-2       # s (100 Hz par défaut)
    bits_can: int = 12
    pleine_echelle: float = 1.0                    # unité SI de la grandeur mesurée
    #: Capteur **bipolaire** : la plage du CAN est [−pleine_echelle, +pleine_echelle]
    #: au lieu de [0, +pleine_echelle]. Indispensable pour toute grandeur signée
    #: (débit patient, qui est négatif à l'expiration) : sans cela, la
    #: quantification écrase la moitié négative du signal.
    bipolaire: bool = False
    ecart_type_bruit: float = 0.0                  # unité SI
    derive_offset: float = 0.0                     # unité SI (biais additif)
    derive_gain: float = 1.0                       # sans dimension (gain multiplicatif)
    constante_temps: float = 0.0                   # s (retard de premier ordre)
    retard_transport: float = 0.0                  # s (retard pur)
    graine: int = 0
    _rng: np.random.Generator = field(init=False, repr=False)
    _sortie_filtree: float | None = field(default=None, init=False, repr=False)
    _t_precedent: float | None = field(default=None, init=False, repr=False)
    _historique: deque[tuple[float, float]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = np.random.default_rng(self.graine)
        self._historique = deque(maxlen=100_000)

    # ------------------------------------------------------------------
    def reinitialiser(self) -> None:
        """Réinitialise l'état interne et le générateur aléatoire."""
        self._rng = np.random.default_rng(self.graine)
        self._sortie_filtree = None
        self._t_precedent = None
        self._historique.clear()

    def injecter_derive(self, taux_gain: float = 0.0, offset: float = 0.0) -> None:
        """Ajoute une dérive de gain (relative) et d'offset (additive).

        ``taux_gain`` est une fraction : ``0.02`` augmente le gain de 2 %.
        """
        self.derive_gain *= 1.0 + taux_gain
        self.derive_offset += offset

    def etalonner(self) -> None:
        """Annule les dérives (remise à l'étalon usine)."""
        self.derive_gain = 1.0
        self.derive_offset = 0.0

    # ------------------------------------------------------------------
    def _quantifier(self, valeur: float) -> float:
        """Quantifie sur ``bits_can`` bits.

        Plage `[0, pleine_echelle]` par défaut ; `[−pleine_echelle,
        +pleine_echelle]` si le capteur est déclaré :attr:`bipolaire` (un bit
        sert alors de signe), ce qui préserve les grandeurs signées.
        """
        if self.bits_can <= 0 or self.pleine_echelle <= 0.0:
            return valeur
        if self.bipolaire:
            niveaux = (1 << (self.bits_can - 1)) - 1
            pas = self.pleine_echelle / niveaux
            borne = float(np.clip(valeur, -self.pleine_echelle, self.pleine_echelle))
        else:
            niveaux = (1 << self.bits_can) - 1
            pas = self.pleine_echelle / niveaux
            borne = float(np.clip(valeur, 0.0, self.pleine_echelle))
        return round(borne / pas) * pas

    def _appliquer_retard_transport(self, t: float, valeur: float) -> float:
        """Retourne la valeur retardée du transport pur (interpolée)."""
        self._historique.append((t, valeur))
        if self.retard_transport <= 0.0:
            return valeur
        t_cible = t - self.retard_transport
        # Recherche linéaire depuis le plus ancien : l'historique est ordonné.
        precedent: tuple[float, float] | None = None
        for horodate, val in self._historique:
            if horodate >= t_cible:
                if precedent is None:
                    return val
                t0, v0 = precedent
                t1, v1 = horodate, val
                if t1 == t0:
                    return v1
                frac = (t_cible - t0) / (t1 - t0)
                return v0 + frac * (v1 - v0)
            precedent = (horodate, val)
        # Pas encore assez d'historique : renvoyer la plus ancienne valeur connue.
        return self._historique[0][1]

    def _appliquer_premier_ordre(self, t: float, valeur: float) -> float:
        """Filtre de premier ordre (retard dynamique de constante ``constante_temps``)."""
        if self.constante_temps <= 0.0:
            self._sortie_filtree = valeur
            self._t_precedent = t
            return valeur
        if self._sortie_filtree is None or self._t_precedent is None:
            self._sortie_filtree = valeur
            self._t_precedent = t
            return valeur
        dt = max(t - self._t_precedent, 0.0)
        alpha = dt / (self.constante_temps + dt) if dt > 0.0 else 0.0
        self._sortie_filtree += alpha * (valeur - self._sortie_filtree)
        self._t_precedent = t
        return self._sortie_filtree

    def mesurer(self, valeur_vraie: float, t: float) -> float:
        """Produit une mesure imparfaite d'une grandeur vraie à l'instant ``t``.

        Ordre de la chaîne d'acquisition : dérive de gain et d'offset → retard de
        transport pur → retard de premier ordre → bruit → quantification.
        """
        etalonnee = self.derive_gain * valeur_vraie + self.derive_offset
        transportee = self._appliquer_retard_transport(t, etalonnee)
        filtree = self._appliquer_premier_ordre(t, transportee)
        bruitee = filtree
        if self.ecart_type_bruit > 0.0:
            bruitee = filtree + float(self._rng.normal(0.0, self.ecart_type_bruit))
        return self._quantifier(bruitee)

    def variables_observables(self) -> dict[str, Any]:
        """État inspectable du capteur (M6)."""
        return {
            "derive_gain": self.derive_gain,
            "derive_offset": self.derive_offset,
            "retard_transport": self.retard_transport,
            "constante_temps": self.constante_temps,
        }


@dataclass
class CapteurPression(ModeleCapteur):
    """Capteur de pression (piézorésistif), rapide et peu bruité."""

    pleine_echelle: float = 1.5e4     # ~150 cmH2O de dynamique
    bits_can: int = 12
    ecart_type_bruit: float = 2.0     # Pa
    constante_temps: float = 5.0e-3   # s


@dataclass
class CapteurDebitFilChaud(ModeleCapteur):
    """Débitmètre à fil chaud : non-linéaire et sensible à la composition.

    La réponse d'un fil chaud dépend de la conductivité thermique du gaz : sous
    N₂O, la mesure est biaisée (point où les machines réelles présentent des
    erreurs mesurables). La non-linéarité de type loi de King est compensée
    (imparfaitement) par :meth:`compenser_non_linearite`.
    """

    pleine_echelle: float = 2.0e-3            # m³·s⁻¹ (~120 L/min)
    bits_can: int = 12
    #: Le débit patient est **signé** (négatif à l'expiration) : le CAN est
    #: bipolaire, sans quoi toute la phase expiratoire serait écrasée à zéro.
    bipolaire: bool = True
    ecart_type_bruit: float = 5.0e-7          # m³·s⁻¹
    constante_temps: float = 4.0e-3           # s
    non_linearite: float = 0.15               # coefficient de courbure de King
    sensibilite_n2o: float = 0.12             # biais relatif à fraction N₂O unitaire

    def compenser_non_linearite(self, mesure: float) -> float:
        """Compense (approximativement) la courbure de la caractéristique."""
        signe = 1.0 if mesure >= 0.0 else -1.0
        m = abs(mesure)
        return signe * m * (1.0 + self.non_linearite * m / self.pleine_echelle)

    def mesurer_avec_composition(
        self, debit_vrai: float, fractions: np.ndarray, t: float
    ) -> float:
        """Mesure sensible à la composition : biais proportionnel à la fraction N₂O."""
        biais = 1.0 + self.sensibilite_n2o * float(fractions[Espece.N2O])
        return self.mesurer(debit_vrai * biais, t)


@dataclass
class CapnographeAspiratif(ModeleCapteur):
    """Capnographe aspiratif (*sidestream*) : retard de transport dominant (M5.2).

    Le gaz est aspiré à ``debit_aspiration`` dans une ligne de prélèvement de
    ``longueur_ligne`` et de section ``section_ligne`` ; le temps de transit qui
    en résulte, additionné du temps de montée de la cellule, forme le retard
    total qui **influence directement la latence d'alarme** mesurée en M8.
    """

    pleine_echelle: float = 1.0e4             # Pa de pression partielle de CO₂
    bits_can: int = 12
    ecart_type_bruit: float = 3.0             # Pa
    debit_aspiration: float = 2.5e-6          # m³·s⁻¹ (~150 mL/min)
    longueur_ligne: float = 2.0               # m
    section_ligne: float = 1.767e-6           # m² (tube de ~1,5 mm de diamètre)
    temps_montee: float = 0.3                 # s (temps de réponse de la cellule)

    def __post_init__(self) -> None:
        # Le retard de transport découle de la physique de la ligne d'aspiration.
        volume_ligne = self.longueur_ligne * self.section_ligne
        transit = volume_ligne / self.debit_aspiration if self.debit_aspiration > 0 else 0.0
        self.retard_transport = transit
        self.constante_temps = self.temps_montee
        super().__post_init__()

    def retard_total(self) -> float:
        """Retard total = transit dans la ligne + temps de montée (s)."""
        return self.retard_transport + self.constante_temps


@dataclass
class AnalyseurAgent(ModeleCapteur):
    """Analyseur d'agent halogéné (infrarouge), avec diaphonie N₂O (§ 5.8)."""

    pleine_echelle: float = 1.0e4             # Pa de pression partielle d'agent
    bits_can: int = 12
    ecart_type_bruit: float = 5.0             # Pa
    temps_reponse: float = 0.2                # s
    diaphonie_n2o: float = 0.03               # biais relatif dû au N₂O

    def __post_init__(self) -> None:
        self.constante_temps = self.temps_reponse
        super().__post_init__()

    def mesurer_avec_diaphonie(
        self, agent_vrai: float, fraction_n2o: float, t: float
    ) -> float:
        """Mesure biaisée par la présence de N₂O (bandes IR chevauchantes)."""
        return self.mesurer(agent_vrai + self.diaphonie_n2o * fraction_n2o * agent_vrai, t)


@dataclass
class CelluleOxygene(ModeleCapteur):
    """Cellule galvanique d'O₂ : réponse lente, vieillissement (§ 5.8)."""

    pleine_echelle: float = 1.0               # fraction molaire d'O₂ (0..1)
    bits_can: int = 10
    ecart_type_bruit: float = 1.0e-3
    temps_reponse: float = 8.0                # s (cellule lente)
    vieillissement: float = 0.0               # perte de gain relative accumulée

    def __post_init__(self) -> None:
        self.constante_temps = self.temps_reponse
        self.derive_gain = 1.0 - self.vieillissement
        super().__post_init__()

    def vieillir(self, perte_relative: float) -> None:
        """Applique une perte de gain de vieillissement (irréversible)."""
        self.vieillissement = min(1.0, self.vieillissement + perte_relative)
        self.derive_gain = 1.0 - self.vieillissement
