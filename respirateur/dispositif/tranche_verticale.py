"""Première tranche verticale démontrable (§ 5, instruction M5.9, M5.10).

Cette tranche relie de bout en bout, **sans écran**, toutes les couches de M5 :

    VÉRITÉ (SimulateurVentilation)
        → PERCEPTION (capteurs de pression / débit / volume)
        → DÉCISION (Moniteur, GestionnaireAlarmes)
        → ENREGISTREMENT (tampon circulaire)

Elle produit, pour au moins trois grandeurs, un **double affichage
vérité/mesuré** (instruction M5.10) rendant l'erreur d'instrument observable
plutôt que supposée, et alimente les courbes pression/débit/volume de la
première fenêtre (l'IHM Qt les consomme telles quelles en M6).

Ce module orchestre le noyau : comme l'ordonnanceur, il est autorisé à lire la
couche vérité (§ 5.2). La conversion clinique reste à la frontière d'affichage.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from respirateur.dispositif.alarmes import (
    DefinitionAlarme,
    GestionnaireAlarmes,
    Urgence,
)
from respirateur.dispositif.capteurs import (
    CapteurDebitFilChaud,
    CapteurPression,
)
from respirateur.dispositif.controle.volume_controle import ControleurVolumeCourant
from respirateur.dispositif.modes import PhaseCycle
from respirateur.dispositif.moniteur import EchantillonMoniteur, Moniteur
from respirateur.enregistrement.tampon import TamponCirculaire
from respirateur.physio.poumon import PoumonRC, PoumonVenegas
from respirateur.simulateur import ReglagesVentilation, SimulateurVentilation
from respirateur.unites import cmh2o_vers_pa


@dataclass
class DoubleGrandeur:
    """Couple (valeur vraie, valeur mesurée) d'une grandeur, avec écart."""

    vraie: float
    mesuree: float

    @property
    def erreur(self) -> float:
        """Écart signé mesuré − vrai (unité SI de la grandeur)."""
        return self.mesuree - self.vraie


@dataclass
class TrancheVerticale:
    """Orchestrateur bout-en-bout vérité → perception → décision → trace."""

    poumon: PoumonRC | PoumonVenegas
    reglages: ReglagesVentilation
    resistance_inspiratoire: float = 6.0e5
    dt: float = 1.0e-3
    seuil_alarme_pression: float = field(default_factory=lambda: cmh2o_vers_pa(40.0))

    _sim: SimulateurVentilation = field(init=False)
    _ctrl: ControleurVolumeCourant = field(init=False)
    _capteur_pression: CapteurPression = field(init=False)
    _capteur_debit: CapteurDebitFilChaud = field(init=False)
    _moniteur: Moniteur = field(init=False)
    _alarmes: GestionnaireAlarmes = field(init=False)
    _tampon: TamponCirculaire = field(init=False)
    _volume_mesure: float = field(default=0.0, init=False)
    _t_cycle: float = field(default=0.0, init=False)

    def __post_init__(self) -> None:
        self._sim = SimulateurVentilation(
            poumon=self.poumon,
            reglages=self.reglages,
            resistance_inspiratoire=self.resistance_inspiratoire,
        )
        self._ctrl = ControleurVolumeCourant(
            aire_piston=self._sim.piston.aire,
            volume_courant_cible=self.reglages.volume_courant_cible,
        )
        self._capteur_pression = CapteurPression(periode_echantillonnage=self.dt)
        self._capteur_debit = CapteurDebitFilChaud(periode_echantillonnage=self.dt)
        self._moniteur = Moniteur()
        self._tampon = TamponCirculaire(capacite=200_000)
        self._alarmes = GestionnaireAlarmes()
        self._alarmes.enregistrer(
            DefinitionAlarme(
                identifiant="pression_haute",
                urgence=Urgence.RISQUE_IMMEDIAT,
                a_verrouillage=True,
                latence_confirmation=0.05,
            )
        )

    # ------------------------------------------------------------------
    @property
    def moniteur(self) -> Moniteur:
        """Moniteur (grandeurs dérivées des mesures)."""
        return self._moniteur

    @property
    def alarmes(self) -> GestionnaireAlarmes:
        """Gestionnaire d'alarmes courant."""
        return self._alarmes

    @property
    def tampon(self) -> TamponCirculaire:
        """Tampon circulaire des traces."""
        return self._tampon

    def executer_cycles(self, nb_cycles: int) -> list[DoubleGrandeur]:
        """Exécute ``nb_cycles`` cycles, renvoie le VT vrai/mesuré par cycle."""
        periode = 1.0 / self.reglages.frequence
        n_pas = int(round(periode / self.dt))
        double_vt: list[DoubleGrandeur] = []

        for _ in range(nb_cycles):
            self._moniteur.reinitialiser()
            vt_vrai_min = self._sim._volume_pulmonaire  # noqa: SLF001
            vt_vrai_max = vt_vrai_min
            self._t_cycle = 0.0
            for _pas in range(n_pas):
                grandeurs = self.avancer_un_pas()
                vt_vrai_max = max(vt_vrai_max, grandeurs["volume_vrai"])
                vt_vrai_min = min(vt_vrai_min, grandeurs["volume_vrai"])

            vt_vrai = vt_vrai_max - vt_vrai_min
            vt_mesure = self._moniteur.volume_courant()
            self.corriger_cycle(vt_vrai)
            double_vt.append(DoubleGrandeur(vraie=vt_vrai, mesuree=vt_mesure))
        return double_vt

    # ------------------------------------------------------------------
    def pas_par_cycle(self) -> int:
        """Nombre de pas de base contenus dans un cycle respiratoire."""
        return int(round((1.0 / self.reglages.frequence) / self.dt))

    def corriger_cycle(self, vt_vrai: float) -> None:
        """Applique la correction cycle à cycle du contrôleur de volume.

        Exposée pour l'exécution **interactive** (l'IHM avance pas à pas et
        déclenche elle-même la frontière de cycle) ; ``executer_cycles`` fait le
        même appel, de sorte que les deux modes restent équivalents.
        """
        self._ctrl.corriger_cycle(vt_vrai)
        self._moniteur.reinitialiser()

    def avancer_un_pas(self) -> dict[str, float]:
        """Avance la tranche d'**un seul pas** et renvoie les grandeurs du pas.

        Cette méthode est le point d'entrée de l'exécution interactive (M6) : la
        boucle du fil de noyau l'appelle pas à pas, ce qui rend possibles la
        pause, le pas unique et le pas de cycle sans dupliquer la physique.
        :meth:`executer_cycles` s'appuie sur elle, de sorte que les deux modes
        d'exécution partagent exactement le même chemin de code.

        La correction cycle à cycle du contrôleur reste du ressort de
        :meth:`executer_cycles` (ou de l'appelant interactif) : elle est
        déclenchée à la frontière de cycle, pas à chaque pas.
        """
        periode = 1.0 / self.reglages.frequence
        t_insp = periode * self.reglages.rapport_ie
        en_inspiration = self._t_cycle < t_insp
        self._sim.definir_phase(
            PhaseCycle.INSPIRATION if en_inspiration else PhaseCycle.EXPIRATION
        )
        fraction = self._t_cycle / t_insp if t_insp > 0 else 1.0
        consigne = self._ctrl.consigne_position(fraction, en_inspiration)
        etat = self._sim.avancer(self.dt, consigne)
        t = etat.temps

        # PERCEPTION : la vérité traverse les capteurs (seule flèche permise).
        p_mesuree = self._capteur_pression.mesurer(etat.pression_voies, t)
        q_mesure = self._capteur_debit.mesurer(etat.debit, t)
        # Volume mesuré : intégration du débit **signé** mesuré, comme une
        # machine réelle. Le débit patient étant négatif à l'expiration,
        # l'intégrale redescend d'elle-même : aucune remise à zéro par phase
        # n'est nécessaire (et n'en imposer aucune évite de masquer une dérive
        # du capteur). Le volume reste borné à ≥ 0.
        self._volume_mesure = max(self._volume_mesure + q_mesure * self.dt, 0.0)

        # DÉCISION : moniteur et alarmes ne voient que le mesuré.
        self._moniteur.ajouter(
            EchantillonMoniteur(
                temps=t,
                pression_voies=p_mesuree,
                debit=q_mesure,
                volume=self._volume_mesure,
            )
        )
        self._alarmes.evaluer(
            {"pression_haute": p_mesuree > self.seuil_alarme_pression}, self.dt
        )

        grandeurs = {
            "pression_vraie": etat.pression_voies,
            "pression_mesuree": p_mesuree,
            "debit_vrai": etat.debit,
            "debit_mesure": q_mesure,
            "volume_vrai": etat.volume_pulmonaire,
            "volume_mesure": self._volume_mesure,
        }
        # ENREGISTREMENT : trace vérité + mesuré côte à côte (M5.10).
        self._tampon.enregistrer(t, grandeurs)

        self._t_cycle += self.dt
        if self._t_cycle >= periode - 1.0e-12:
            self._t_cycle = 0.0
        return grandeurs

    def courbes(self) -> dict[str, list[tuple[float, float]]]:
        """Séries temporelles pour la première fenêtre (pression/débit/volume)."""
        return {
            nom: self._tampon.series(nom)
            for nom in (
                "pression_vraie",
                "pression_mesuree",
                "debit_vrai",
                "debit_mesure",
                "volume_vrai",
                "volume_mesure",
            )
        }
