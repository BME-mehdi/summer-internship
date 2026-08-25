"""Catalogue des défauts injectables (§ 5.10, M8.1).

Chaque défaut déclare **avant exécution** sa signature attendue (forme d'onde,
alarme visée) et le scénario STPA associé, condition du bouclage de la boucle
d'analyse de sûreté (M8.5). Un défaut s'applique à un composant cible ou modifie
un paramètre global de scénario ; l'application est réversible (réinitialisation).

Ce module appartient à la couche vérité/scénario : il agit sur les composants
physiques. Grandeurs en SI.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class DescriptionSignature:
    """Signature attendue d'un défaut, déclarée avant exécution (M8.1)."""

    grandeurs_affectees: tuple[str, ...]
    sens_evolution: str            # "hausse", "baisse", "disparition", "oscillation"
    alarme_visee: str
    description: str


class Defaut(ABC):
    """Défaut abstrait applicable à un composant ou au scénario (§ 5.10)."""

    def __init__(
        self,
        identifiant: str,
        composant_cible: str,
        instant_declenchement: float = 0.0,
        profil_progression: float = 0.0,   # 0 = brutal ; >0 = constante de temps (s)
    ) -> None:
        self.identifiant = identifiant
        self.composant_cible = composant_cible
        self.instant_declenchement = instant_declenchement
        self.profil_progression = profil_progression
        self._actif = False
        self._instant_verite: float | None = None

    @abstractmethod
    def appliquer(self, cible: Any) -> None:
        """Applique le défaut à la cible (composant ou contexte de scénario)."""

    @abstractmethod
    def retirer(self, cible: Any) -> None:
        """Restaure l'état nominal de la cible (réinitialisation)."""

    @abstractmethod
    def signature_attendue(self) -> DescriptionSignature:
        """Signature attendue, déclarée avant exécution (M8.1)."""

    @abstractmethod
    def scenario_stpa_associe(self) -> str:
        """Identifiant du scénario de perte STPA associé (M8.5)."""

    def marquer_declenchement(self, instant_verite: float) -> None:
        """Enregistre l'instant de vérité du déclenchement (M8.2)."""
        self._actif = True
        self._instant_verite = instant_verite

    @property
    def instant_verite(self) -> float | None:
        """Instant réel de déclenchement enregistré, ou None si inactif."""
        return self._instant_verite


# ---------------------------------------------------------------------------
# Défauts concrets de la hiérarchie du § 5.10.
# ---------------------------------------------------------------------------
class DefautDebranchement(Defaut):
    """Débranchement du circuit patient : chute de pression et de volume."""

    def appliquer(self, cible: Any) -> None:
        # Le composant (pièce Y / tuyau) devient une grande fuite vers l'atmosphère.
        cible.fuite_atmosphere = True

    def retirer(self, cible: Any) -> None:
        cible.fuite_atmosphere = False

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("pression_voies", "volume_courant", "co2_expire"),
            sens_evolution="disparition",
            alarme_visee="volume_courant_bas",
            description="Chute simultanée de pression, de volume et de CO₂ expiré.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-01"


class DefautCoudureTube(Defaut):
    """Coudure d'un tube : résistance très élevée sur une branche."""

    def __init__(self, *args: Any, resistance_coude: float = 5.0e7, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.resistance_coude = resistance_coude
        self._resistance_nominale: float | None = None

    def appliquer(self, cible: Any) -> None:
        if hasattr(cible, "resistance_interne"):
            self._resistance_nominale = cible.resistance_interne
            cible.resistance_interne = self.resistance_coude

    def retirer(self, cible: Any) -> None:
        if self._resistance_nominale is not None:
            cible.resistance_interne = self._resistance_nominale

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("pression_voies", "volume_courant"),
            sens_evolution="hausse",
            alarme_visee="pression_haute",
            description="Pression de crête élevée, volume délivré réduit.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-02"


class DefautFuiteBallonnet(Defaut):
    """Fuite au ballonnet de sonde : perte de volume proportionnelle."""

    def __init__(self, *args: Any, conductance_fuite: float = 2.0e-8, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.conductance_fuite = conductance_fuite

    def appliquer(self, cible: Any) -> None:
        cible.conductance_fuite = self.conductance_fuite

    def retirer(self, cible: Any) -> None:
        cible.conductance_fuite = 0.0

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("volume_courant", "pression_voies"),
            sens_evolution="baisse",
            alarme_visee="volume_courant_bas",
            description="Volume expiré < volume inspiré, PEEP difficile à tenir.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-03"


class DefautAbsorbantEpuise(Defaut):
    """Absorbant épuisé : réinspiration de CO₂ (percée)."""

    def appliquer(self, cible: Any) -> None:
        if hasattr(cible, "tranches"):
            for tranche in cible.tranches:
                tranche.capacite_residuelle = 0.0

    def retirer(self, cible: Any) -> None:
        if hasattr(cible, "tranches"):
            for tranche in cible.tranches:
                tranche.capacite_residuelle = tranche.capacite_initiale

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("co2_inspire",),
            sens_evolution="hausse",
            alarme_visee="co2_inspire_haut",
            description="Élévation de la ligne de base du CO₂ inspiré.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-04"


class DefautAbsorbantDesseche(Defaut):
    """Absorbant desséché : production de CO / composé A en présence d'agent."""

    def __init__(self, *args: Any, hydratation_cible: float = 0.0, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.hydratation_cible = hydratation_cible

    def appliquer(self, cible: Any) -> None:
        if hasattr(cible, "dessecher"):
            cible.dessecher(self.hydratation_cible)

    def retirer(self, cible: Any) -> None:
        if hasattr(cible, "tranches"):
            for tranche in cible.tranches:
                tranche.hydratation = 0.15

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("co_inspire", "compose_a"),
            sens_evolution="hausse",
            alarme_visee="aucune",   # non détecté par les capteurs usuels !
            description="Production toxique sans signature ventilatoire directe.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-05"


class DefautClapetIncompetent(Defaut):
    """Clapet incompétent : réinspiration par fuite rétrograde."""

    def __init__(self, *args: Any, fuite_retrograde: float = 0.5, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fuite_retrograde = fuite_retrograde

    def appliquer(self, cible: Any) -> None:
        cible.competent = False
        cible.fuite_retrograde = self.fuite_retrograde

    def retirer(self, cible: Any) -> None:
        cible.competent = True
        cible.fuite_retrograde = 0.0

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("co2_inspire",),
            sens_evolution="hausse",
            alarme_visee="co2_inspire_haut",
            description="Réinspiration de CO₂ par incompétence de clapet.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-06"


class DefautValveDecouplage(Defaut):
    """Valve de découplage défaillante : mouvement conservé sans ventilation efficace.

    Cas documenté (G8.6) : le piston et le ballon bougent normalement, mais le
    gaz frais court-circuite le patient → ventilation alvéolaire inefficace sans
    signe mécanique évident.
    """

    def appliquer(self, cible: Any) -> None:
        cible.defaillante = True

    def retirer(self, cible: Any) -> None:
        cible.defaillante = False

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("volume_courant_alveolaire", "co2_expire"),
            sens_evolution="baisse",
            alarme_visee="volume_courant_bas",
            description="Mouvement de piston/ballon conservé, ventilation inefficace.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-07"


class DefautVaporisateurOuvert(Defaut):
    """Vaporisateur bloqué grand ouvert : surdosage d'agent."""

    def __init__(self, *args: Any, cadran_bloque: float = 0.08, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.cadran_bloque = cadran_bloque
        self._cadran_nominal: float | None = None

    def appliquer(self, cible: Any) -> None:
        if hasattr(cible, "reglage_cadran"):
            self._cadran_nominal = cible.reglage_cadran
            cible.reglage_cadran = self.cadran_bloque

    def retirer(self, cible: Any) -> None:
        if self._cadran_nominal is not None:
            cible.reglage_cadran = self._cadran_nominal

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("agent_expire",),
            sens_evolution="hausse",
            alarme_visee="agent_haut",
            description="Concentration d'agent expiré au-delà du seuil.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-08"


class DefautPanneO2AvecN2O(Defaut):
    """Panne d'alimentation O₂ avec N₂O maintenu : mélange hypoxique."""

    def appliquer(self, cible: Any) -> None:
        cible.debit_consigne = 0.0

    def retirer(self, cible: Any) -> None:
        cible.debit_consigne = 1.6667e-05

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("fio2",),
            sens_evolution="baisse",
            alarme_visee="fio2_basse",
            description="Chute de la FiO₂ sous le seuil hypoxique.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-09"


class DefautDeriveCapteur(Defaut):
    """Dérive d'un capteur : erreur d'affichage sans anomalie physique réelle."""

    def __init__(
        self, *args: Any, taux_gain: float = 0.2, offset: float = 0.0, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.taux_gain = taux_gain
        self.offset = offset

    def appliquer(self, cible: Any) -> None:
        if hasattr(cible, "injecter_derive"):
            cible.injecter_derive(taux_gain=self.taux_gain, offset=self.offset)

    def retirer(self, cible: Any) -> None:
        if hasattr(cible, "etalonner"):
            cible.etalonner()

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("mesure_affectee",),
            sens_evolution="hausse",
            alarme_visee="aucune",
            description="Écart vérité/mesuré ; pas d'anomalie physique réelle.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-10"


class DefautFuiteSoufflet(Defaut):
    """Fuite au soufflet/piston : perte de volume moteur."""

    def __init__(self, *args: Any, fuite: float = 5.0e-8, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fuite = fuite

    def appliquer(self, cible: Any) -> None:
        cible.fuite = self.fuite

    def retirer(self, cible: Any) -> None:
        cible.fuite = 0.0

    def signature_attendue(self) -> DescriptionSignature:
        return DescriptionSignature(
            grandeurs_affectees=("volume_courant",),
            sens_evolution="baisse",
            alarme_visee="volume_courant_bas",
            description="Volume délivré réduit par fuite du gaz moteur.",
        )

    def scenario_stpa_associe(self) -> str:
        return "STPA-11"


@dataclass
class EntreeCatalogue:
    """Une entrée du catalogue : fabrique de défaut et métadonnées."""

    identifiant: str
    classe: type[Defaut]
    composant_cible: str
    description: str


#: Catalogue complet des défauts de la hiérarchie du § 5.10 (M8.1).
CATALOGUE: tuple[EntreeCatalogue, ...] = (
    EntreeCatalogue("debranchement", DefautDebranchement, "piece_y", "Débranchement patient"),
    EntreeCatalogue("coudure_tube", DefautCoudureTube, "tuyau_inspiratoire", "Coudure de tube"),
    EntreeCatalogue("fuite_ballonnet", DefautFuiteBallonnet, "poumon", "Fuite au ballonnet"),
    EntreeCatalogue("absorbant_epuise", DefautAbsorbantEpuise, "absorbeur", "Absorbant épuisé"),
    EntreeCatalogue(
        "absorbant_desseche", DefautAbsorbantDesseche, "absorbeur", "Absorbant desséché"
    ),
    EntreeCatalogue(
        "clapet_incompetent", DefautClapetIncompetent, "clapet_expiratoire", "Clapet incompétent"
    ),
    EntreeCatalogue(
        "valve_decouplage", DefautValveDecouplage, "valve_decouplage", "Valve de découplage"
    ),
    EntreeCatalogue(
        "vaporisateur_ouvert", DefautVaporisateurOuvert, "vaporisateur", "Vaporisateur ouvert"
    ),
    EntreeCatalogue("panne_o2", DefautPanneO2AvecN2O, "debitmetre_o2", "Panne O₂ avec N₂O"),
    EntreeCatalogue(
        "derive_capteur", DefautDeriveCapteur, "capteur_pression", "Dérive de capteur"
    ),
    EntreeCatalogue("fuite_soufflet", DefautFuiteSoufflet, "piston", "Fuite au soufflet"),
)


def instancier(entree: EntreeCatalogue, **kwargs: Any) -> Defaut:
    """Instancie un défaut du catalogue avec sa cible déclarée."""
    return entree.classe(
        identifiant=entree.identifiant,
        composant_cible=entree.composant_cible,
        **kwargs,
    )


def catalogue_par_identifiant() -> dict[str, EntreeCatalogue]:
    """Index du catalogue par identifiant de défaut."""
    return {e.identifiant: e for e in CATALOGUE}


# `field` ré-exporté pour d'éventuelles extensions dataclass des défauts.
__all__ = [
    "CATALOGUE",
    "Defaut",
    "DescriptionSignature",
    "EntreeCatalogue",
    "catalogue_par_identifiant",
    "instancier",
    "field",
]
