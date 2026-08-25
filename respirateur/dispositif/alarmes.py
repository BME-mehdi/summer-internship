"""Couche DÉCISION — gestion des alarmes (§ 5.12, IEC 60601-1-8, M5).

Ce module implémente le cycle de vie d'une alarme conforme au § 5.12 :
``Inactive → ConditionPresente → Annoncee → (Silencieuse) → ConditionResolue
→ (Verrouillee) → Inactive``, avec priorités (haute/moyenne/basse), latence de
confirmation, silence temporaire **borné**, verrouillage et escalade.

La priorité est une **fonction déterministe** du jeu de conditions présentes
(invariant `A3`). Une condition de *risque immédiat* est toujours annoncée en
priorité haute (invariant `A1`). Depuis l'état silencieux, l'état annoncé est
atteignable par le seul écoulement du temps (invariant `A2`, silence ≤ 120 s).

La logique est **vérifiée par énumération exhaustive** de la machine à états
(``respirateur.dispositif.verif_alarmes``), non par échantillonnage (porte G5.2).

Ce module appartient à la couche DÉCISION : il ne consomme que des mesures et
n'importe aucune couche vérité (ADR-003).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum


class Priorite(IntEnum):
    """Priorité d'alarme (IEC 60601-1-8). Ordre croissant de gravité."""

    BASSE = 1
    MOYENNE = 2
    HAUTE = 3


class Urgence(IntEnum):
    """Degré d'urgence d'une condition, indépendant de son annonce.

    ``RISQUE_IMMEDIAT`` DOIT toujours conduire à une priorité haute (A1).
    """

    CONSCIENCE = 1        # conscience requise → basse
    REPONSE_RAPIDE = 2    # réponse rapide requise → moyenne
    RISQUE_IMMEDIAT = 3   # risque immédiat → haute


class EtatAlarme(Enum):
    """États du cycle de vie d'une alarme (§ 5.12)."""

    INACTIVE = "Inactive"
    CONDITION_PRESENTE = "ConditionPresente"
    ANNONCEE = "Annoncee"
    SILENCIEUSE = "Silencieuse"
    CONDITION_RESOLUE = "ConditionResolue"
    VERROUILLEE = "Verrouillee"


#: Délai de silence maximal autorisé par l'IEC 60601-1-8 (s).
SILENCE_MAX: float = 120.0


def priorite_pour_urgence(urgence: Urgence) -> Priorite:
    """Fonction **déterministe** urgence → priorité (invariants A1, A3).

    Un risque immédiat produit toujours une priorité haute : aucune inversion
    de priorité n'est atteignable (A1).
    """
    if urgence is Urgence.RISQUE_IMMEDIAT:
        return Priorite.HAUTE
    if urgence is Urgence.REPONSE_RAPIDE:
        return Priorite.MOYENNE
    return Priorite.BASSE


@dataclass(frozen=True)
class DefinitionAlarme:
    """Définition statique d'une alarme : identité, urgence, verrouillage."""

    identifiant: str
    urgence: Urgence
    a_verrouillage: bool = False
    latence_confirmation: float = 0.0   # s avant annonce (anti-rebond)


@dataclass
class Alarme:
    """Instance vivante d'une alarme, portant son état et ses horloges.

    L'unique moteur d'évolution est :meth:`avancer`, appelé à chaque pas avec
    l'état courant de la condition (présente ou non) et le pas de temps. Les
    actions opérateur (silence, acquittement) sont des méthodes dédiées.
    """

    definition: DefinitionAlarme
    etat: EtatAlarme = EtatAlarme.INACTIVE
    priorite: Priorite | None = None
    _temps_condition: float = field(default=0.0, init=False)
    _temps_silence: float = field(default=0.0, init=False)

    # ------------------------------------------------------------------
    @property
    def urgence(self) -> Urgence:
        """Urgence de la condition sous-jacente."""
        return self.definition.urgence

    def _annoncer(self) -> None:
        """Passe à l'état annoncé en fixant la priorité déterministe (A1, A3)."""
        self.etat = EtatAlarme.ANNONCEE
        self.priorite = priorite_pour_urgence(self.definition.urgence)

    def avancer(self, condition_presente: bool, dt: float) -> None:
        """Fait évoluer l'alarme d'un pas selon la présence de la condition.

        Implémente exactement la machine à états du § 5.12.
        """
        if self.etat is EtatAlarme.INACTIVE:
            if condition_presente:
                self.etat = EtatAlarme.CONDITION_PRESENTE
                self._temps_condition = 0.0

        elif self.etat is EtatAlarme.CONDITION_PRESENTE:
            if not condition_presente:
                self.etat = EtatAlarme.INACTIVE
            else:
                self._temps_condition += dt
                if self._temps_condition >= self.definition.latence_confirmation:
                    self._annoncer()

        elif self.etat is EtatAlarme.ANNONCEE:
            if not condition_presente:
                self.etat = EtatAlarme.CONDITION_RESOLUE

        elif self.etat is EtatAlarme.SILENCIEUSE:
            self._temps_silence += dt
            if not condition_presente:
                self.etat = EtatAlarme.CONDITION_RESOLUE
            elif self._temps_silence >= SILENCE_MAX:
                # A2 : le silence ne peut pas durer indéfiniment.
                self._annoncer()
                self._temps_silence = 0.0

        elif self.etat is EtatAlarme.CONDITION_RESOLUE:
            if condition_presente:
                # Récidive de la condition : ré-annonce immédiate.
                self._annoncer()
            elif self.definition.a_verrouillage:
                self.etat = EtatAlarme.VERROUILLEE
            else:
                self.etat = EtatAlarme.INACTIVE

        elif self.etat is EtatAlarme.VERROUILLEE:
            # N'évolue que sur acquittement opérateur (cf. acquitter()).
            pass

    def silencer(self) -> bool:
        """Silence l'alarme annoncée (touche silence). Retourne True si accepté."""
        if self.etat is EtatAlarme.ANNONCEE:
            self.etat = EtatAlarme.SILENCIEUSE
            self._temps_silence = 0.0
            return True
        return False

    def acquitter(self) -> bool:
        """Acquitte une alarme verrouillée. Retourne True si accepté."""
        if self.etat is EtatAlarme.VERROUILLEE:
            self.etat = EtatAlarme.INACTIVE
            self.priorite = None
            return True
        return False

    def est_annoncante(self) -> bool:
        """Vrai si l'alarme est actuellement annoncée (audible/visible)."""
        return self.etat is EtatAlarme.ANNONCEE


@dataclass
class GestionnaireAlarmes:
    """Agrège plusieurs alarmes et fournit une vue de priorité globale."""

    alarmes: dict[str, Alarme] = field(default_factory=dict)

    def enregistrer(self, definition: DefinitionAlarme) -> Alarme:
        """Crée et enregistre une alarme depuis sa définition."""
        alarme = Alarme(definition=definition)
        self.alarmes[definition.identifiant] = alarme
        return alarme

    def evaluer(self, conditions: dict[str, bool], dt: float) -> None:
        """Fait avancer toutes les alarmes selon l'état de leurs conditions."""
        for identifiant, alarme in self.alarmes.items():
            alarme.avancer(conditions.get(identifiant, False), dt)

    def priorite_maximale(self) -> Priorite | None:
        """Priorité la plus élevée parmi les alarmes actuellement annoncées."""
        priorites = [
            a.priorite
            for a in self.alarmes.values()
            if a.est_annoncante() and a.priorite is not None
        ]
        return max(priorites) if priorites else None

    def alarmes_annoncees(self) -> list[Alarme]:
        """Liste des alarmes actuellement annoncées, priorité décroissante."""
        annoncees = [a for a in self.alarmes.values() if a.est_annoncante()]
        return sorted(annoncees, key=lambda a: a.priorite or Priorite.BASSE, reverse=True)
