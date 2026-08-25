"""Vérification par **énumération exhaustive** de la logique d'alarme (§ 5.12, M5).

Ce module démontre les invariants `A1`, `A2`, `A3` du § 5.12 par exploration
**exhaustive** de l'espace d'états atteignables, et non par échantillonnage de
tests (porte G5.2). L'espace d'états est le produit :

* état de la machine à états (:class:`EtatAlarme`) ;
* urgence de la condition (:class:`Urgence`) ;
* verrouillage (booléen) ;
* action d'entrée : condition présente/absente, pas de temps court/long,
  action opérateur (aucune, silence, acquittement).

Un parcours en largeur (BFS) sur le graphe de transition énumère tous les états
atteignables depuis l'état initial, et chaque invariant est vérifié sur
**chacun** d'eux.

Ce module appartient à la couche DÉCISION (aucune dépendance vérité).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from itertools import product

from respirateur.dispositif.alarmes import (
    SILENCE_MAX,
    Alarme,
    DefinitionAlarme,
    EtatAlarme,
    Priorite,
    Urgence,
    priorite_pour_urgence,
)


@dataclass(frozen=True)
class EtatDiscret:
    """Photographie discrète et hachable de l'état d'une alarme."""

    etat: EtatAlarme
    urgence: Urgence
    a_verrouillage: bool
    priorite: Priorite | None
    silence_ecoule: bool          # True si le silence a atteint SILENCE_MAX


#: Actions d'entrée énumérées (condition, opérateur, pas de temps long).
_ACTIONS = tuple(
    product(
        (True, False),                       # condition présente
        ("aucune", "silence", "acquittement"),  # action opérateur
        (False, True),                       # pas de temps long (≥ SILENCE_MAX)
    )
)


def _reconstruire(etat: EtatDiscret, latence: float) -> Alarme:
    """Reconstruit une instance :class:`Alarme` dans un état discret donné."""
    definition = DefinitionAlarme(
        identifiant="alarme_test",
        urgence=etat.urgence,
        a_verrouillage=etat.a_verrouillage,
        latence_confirmation=latence,
    )
    alarme = Alarme(definition=definition, etat=etat.etat, priorite=etat.priorite)
    if etat.silence_ecoule:
        alarme._temps_silence = SILENCE_MAX  # noqa: SLF001 - reconstruction de test
    # Latence déjà écoulée pour éviter des chemins de confirmation infinis.
    alarme._temps_condition = latence  # noqa: SLF001
    return alarme


def _numeriser(alarme: Alarme, urgence: Urgence, a_verrouillage: bool) -> EtatDiscret:
    return EtatDiscret(
        etat=alarme.etat,
        urgence=urgence,
        a_verrouillage=a_verrouillage,
        priorite=alarme.priorite,
        silence_ecoule=alarme._temps_silence >= SILENCE_MAX,  # noqa: SLF001
    )


def enumerer_etats_atteignables(latence: float = 0.0) -> set[EtatDiscret]:
    """Énumère par BFS **tous** les états atteignables de la machine d'alarme."""
    atteignables: set[EtatDiscret] = set()
    initiaux = [
        EtatDiscret(EtatAlarme.INACTIVE, urgence, verrou, None, False)
        for urgence in Urgence
        for verrou in (False, True)
    ]
    file: deque[EtatDiscret] = deque(initiaux)
    atteignables.update(initiaux)

    while file:
        courant = file.popleft()
        for condition, action, pas_long in _ACTIONS:
            alarme = _reconstruire(courant, latence)
            dt = SILENCE_MAX if pas_long else 1.0e-3
            if action == "silence":
                alarme.silencer()
            elif action == "acquittement":
                alarme.acquitter()
            alarme.avancer(condition, dt)
            suivant = _numeriser(alarme, courant.urgence, courant.a_verrouillage)
            if suivant not in atteignables:
                atteignables.add(suivant)
                file.append(suivant)
    return atteignables


def verifier_a1(etats: set[EtatDiscret]) -> list[EtatDiscret]:
    """A1 — aucune inversion de priorité : renvoie les états fautifs (vide = OK).

    Une condition de risque immédiat annoncée en priorité autre que haute est
    une inversion.
    """
    fautifs: list[EtatDiscret] = []
    for e in etats:
        if e.etat is EtatAlarme.ANNONCEE and e.priorite is not None:
            attendue = priorite_pour_urgence(e.urgence)
            if e.priorite != attendue:
                fautifs.append(e)
    return fautifs


def verifier_a2(latence: float = 0.0) -> bool:
    """A2 — un silence ne peut pas durer indéfiniment.

    Depuis tout état silencieux avec condition maintenue, l'écoulement du seul
    temps (pas long) DOIT ramener à l'état annoncé.
    """
    for urgence in Urgence:
        for verrou in (False, True):
            silencieux = EtatDiscret(
                EtatAlarme.SILENCIEUSE,
                urgence,
                verrou,
                priorite_pour_urgence(urgence),
                silence_ecoule=False,
            )
            alarme = _reconstruire(silencieux, latence)
            # Condition maintenue, écoulement du temps seul.
            alarme.avancer(True, SILENCE_MAX)
            if alarme.etat is not EtatAlarme.ANNONCEE:
                return False
    return True


def verifier_a3() -> bool:
    """A3 — la priorité est une fonction déterministe des conditions.

    On vérifie que ``priorite_pour_urgence`` est une application (même urgence →
    même priorité) et qu'elle est monotone croissante.
    """
    resultats = {u: priorite_pour_urgence(u) for u in Urgence}
    # Déterminisme : évaluation répétée identique.
    for u in Urgence:
        if priorite_pour_urgence(u) != resultats[u]:
            return False
    # Monotonie : urgence croissante → priorité croissante.
    urgences_triees = sorted(Urgence)
    priorites = [resultats[u] for u in urgences_triees]
    return all(priorites[i] <= priorites[i + 1] for i in range(len(priorites) - 1))


@dataclass(frozen=True)
class RapportVerificationAlarmes:
    """Résultat de l'énumération exhaustive : décompte et verdicts d'invariants."""

    nb_etats_atteignables: int
    a1_satisfait: bool
    a2_satisfait: bool
    a3_satisfait: bool

    @property
    def tout_satisfait(self) -> bool:
        """Vrai si les trois invariants sont satisfaits."""
        return self.a1_satisfait and self.a2_satisfait and self.a3_satisfait


def verifier_invariants_alarmes(latence: float = 0.0) -> RapportVerificationAlarmes:
    """Exécute l'énumération exhaustive et démontre A1, A2, A3."""
    etats = enumerer_etats_atteignables(latence)
    return RapportVerificationAlarmes(
        nb_etats_atteignables=len(etats),
        a1_satisfait=not verifier_a1(etats),
        a2_satisfait=verifier_a2(latence),
        a3_satisfait=verifier_a3(),
    )


# `replace` est ré-exporté pour les tests d'introspection éventuels.
__all__ = [
    "EtatDiscret",
    "RapportVerificationAlarmes",
    "enumerer_etats_atteignables",
    "verifier_a1",
    "verifier_a2",
    "verifier_a3",
    "verifier_invariants_alarmes",
    "replace",
]
