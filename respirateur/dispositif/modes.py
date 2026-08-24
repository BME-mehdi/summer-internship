"""Machine à états des modes ventilatoires (§ 5.11, M4).

Cette machine à états est **vérifiée par énumération exhaustive** en phase M9
(propriétés P1–P4). Elle est ici implémentée comme une structure explicite
d'états et de transitions, sans effet de bord physique : la couche décision la
consulte pour savoir quelle phase du cycle est active.

États principaux (§ 5.11) : HorsTension, AutoTest, Veille, ManuelSpontane,
VentilationMecanique, SecuriteRepli, Defaillant. Les sous-états de la
ventilation mécanique (VC, VPC, VPC-VG, VACI, AI, CPAP) et leurs phases
(inspiration/plateau/expiration) sont modélisés.

Ce module appartient à la couche DÉCISION : il n'importe aucune couche vérité.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class EtatMachine(Enum):
    """États principaux de la machine à états des modes."""

    HORS_TENSION = "HorsTension"
    AUTOTEST = "AutoTest"
    DEFAILLANT = "Defaillant"
    VEILLE = "Veille"
    MANUEL_SPONTANE = "ManuelSpontane"
    VENTILATION_MECANIQUE = "VentilationMecanique"
    SECURITE_REPLI = "SecuriteRepli"


class ModeMecanique(Enum):
    """Sous-modes de la ventilation mécanique."""

    VOLUME_CONTROLE = "VolumeControle"
    PRESSION_CONTROLEE = "PressionControlee"
    PRESSION_CONTROLEE_VG = "PressionControleeVolumeGaranti"
    VACI = "VACI"
    AIDE_INSPIRATOIRE = "AideInspiratoire"
    CPAP = "CPAP"


class PhaseCycle(Enum):
    """Phase du cycle respiratoire."""

    INSPIRATION = "Inspiration"
    PLATEAU = "Plateau"
    EXPIRATION = "Expiration"


class TransitionInterdite(Exception):
    """Levée lorsqu'une transition non autorisée est demandée."""


#: Transitions autorisées entre états principaux (§ 5.11).
_TRANSITIONS: dict[EtatMachine, frozenset[EtatMachine]] = {
    EtatMachine.HORS_TENSION: frozenset({EtatMachine.AUTOTEST}),
    EtatMachine.AUTOTEST: frozenset({EtatMachine.DEFAILLANT, EtatMachine.VEILLE}),
    EtatMachine.DEFAILLANT: frozenset({EtatMachine.HORS_TENSION}),
    EtatMachine.VEILLE: frozenset(
        {EtatMachine.MANUEL_SPONTANE, EtatMachine.VENTILATION_MECANIQUE}
    ),
    EtatMachine.MANUEL_SPONTANE: frozenset(
        {
            EtatMachine.VENTILATION_MECANIQUE,
            EtatMachine.VEILLE,
        }
    ),
    EtatMachine.VENTILATION_MECANIQUE: frozenset(
        {
            EtatMachine.MANUEL_SPONTANE,
            EtatMachine.VEILLE,
            EtatMachine.SECURITE_REPLI,
        }
    ),
    EtatMachine.SECURITE_REPLI: frozenset({EtatMachine.VEILLE}),
}


@dataclass
class MachineModes:
    """Machine à états des modes ventilatoires (couche décision)."""

    etat: EtatMachine = EtatMachine.HORS_TENSION
    mode_mecanique: ModeMecanique = ModeMecanique.VOLUME_CONTROLE
    phase: PhaseCycle = PhaseCycle.EXPIRATION
    autotest_reussi: bool = field(default=False)

    def transitions_possibles(self) -> frozenset[EtatMachine]:
        """Ensemble des états atteignables depuis l'état courant."""
        return _TRANSITIONS.get(self.etat, frozenset())

    def transiter(self, cible: EtatMachine) -> None:
        """Effectue une transition d'état, ou lève si elle est interdite.

        Contrainte P4 : `VentilationMecanique` n'est atteignable qu'après un
        auto-test réussi.
        """
        if cible not in self.transitions_possibles():
            raise TransitionInterdite(
                f"Transition interdite : {self.etat.value} → {cible.value}"
            )
        if cible is EtatMachine.VEILLE and self.etat is EtatMachine.AUTOTEST:
            self.autotest_reussi = True
        if cible is EtatMachine.VENTILATION_MECANIQUE and not self.autotest_reussi:
            raise TransitionInterdite(
                "AutoTest non réussi : VentilationMecanique inaccessible (P4)."
            )
        self.etat = cible

    def changer_mode_mecanique(self, mode: ModeMecanique) -> None:
        """Change le sous-mode mécanique (uniquement en ventilation mécanique)."""
        if self.etat is not EtatMachine.VENTILATION_MECANIQUE:
            raise TransitionInterdite(
                "Changement de mode hors VentilationMecanique interdit."
            )
        self.mode_mecanique = mode

    def avancer_phase(self, phase: PhaseCycle) -> None:
        """Positionne la phase courante du cycle respiratoire."""
        self.phase = phase
