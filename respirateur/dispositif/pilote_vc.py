"""Pilote de cycles ventilatoires en Volume Contrôlé (M4).

Assemble :class:`SimulateurVentilation` et
:class:`ControleurVolumeCourant` pour exécuter des cycles respiratoires
complets et mesurer le volume courant délivré. Utilisé par les études et les
tests de la porte G4.1 (EX-PERF-01).

Le « volume courant délivré » est mesuré comme l'excursion de volume pulmonaire
entre le début de l'inspiration et la fin du plateau/inspiration.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from respirateur.dispositif.controle.volume_controle import ControleurVolumeCourant
from respirateur.dispositif.modes import PhaseCycle
from respirateur.physio.poumon import PoumonRC, PoumonVenegas
from respirateur.simulateur import ReglagesVentilation, SimulateurVentilation


@dataclass
class ResultatCycle:
    """Résumé d'un cycle : volume courant délivré et pression de crête."""

    volume_courant: float       # m³
    pression_crete: float       # Pa relatif
    peep_mesuree: float         # Pa relatif


@dataclass
class PiloteVC:
    """Exécute des cycles VC et mesure le volume délivré."""

    poumon: PoumonRC | PoumonVenegas
    reglages: ReglagesVentilation
    resistance_inspiratoire: float = 6.0e5
    resistance_expiratoire: float = 6.0e5
    compliance_circuit: float = 2.5e-9
    dt: float = 1.0e-3
    _sim: SimulateurVentilation = field(init=False)
    _ctrl: ControleurVolumeCourant = field(init=False)

    def __post_init__(self) -> None:
        self._sim = SimulateurVentilation(
            poumon=self.poumon,
            reglages=self.reglages,
            resistance_inspiratoire=self.resistance_inspiratoire,
            resistance_expiratoire=self.resistance_expiratoire,
            compliance_circuit=self.compliance_circuit,
        )
        self._ctrl = ControleurVolumeCourant(
            aire_piston=self._sim.piston.aire,
            volume_courant_cible=self.reglages.volume_courant_cible,
        )

    def executer_cycles(self, nb_cycles: int) -> list[ResultatCycle]:
        """Exécute `nb_cycles` cycles et retourne le résumé de chacun."""
        periode = 1.0 / self.reglages.frequence
        t_insp = periode * self.reglages.rapport_ie
        resultats: list[ResultatCycle] = []

        for _ in range(nb_cycles):
            volume_min = self._sim._volume_pulmonaire  # noqa: SLF001
            volume_max = volume_min
            pression_crete = float("-inf")
            t_cycle = 0.0
            n_pas = int(round(periode / self.dt))
            for _pas in range(n_pas):
                en_inspiration = t_cycle < t_insp
                self._sim.definir_phase(
                    PhaseCycle.INSPIRATION if en_inspiration else PhaseCycle.EXPIRATION
                )
                fraction = t_cycle / t_insp if t_insp > 0 else 1.0
                consigne = self._ctrl.consigne_position(fraction, en_inspiration)
                etat = self._sim.avancer(self.dt, consigne)
                volume_max = max(volume_max, etat.volume_pulmonaire)
                volume_min = min(volume_min, etat.volume_pulmonaire)
                pression_crete = max(pression_crete, etat.pression_voies)
                t_cycle += self.dt
            vt = volume_max - volume_min
            self._ctrl.corriger_cycle(vt)
            resultats.append(
                ResultatCycle(
                    volume_courant=vt,
                    pression_crete=pression_crete,
                    peep_mesuree=self._sim._volume_pulmonaire,  # noqa: SLF001
                )
            )
        return resultats
