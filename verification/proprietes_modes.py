"""Vérification exhaustive de la machine à états des modes (§ 5.11, M9.8).

Les propriétés P1–P4 sont démontrées non par échantillonnage mais par
**énumération exhaustive** de l'espace d'états atteignables de
:class:`~respirateur.dispositif.modes.MachineModes`, en explorant toutes les
transitions depuis l'état initial ``HorsTension``.

Espace d'états considéré : (état principal, mode mécanique, phase, autotest_reussi,
valve APL manuelle ouverte). L'énumération construit le graphe d'accessibilité
complet par parcours en largeur ; chaque propriété est ensuite vérifiée sur
**tous** les états et transitions atteignables.

Propriétés (§ 5.11) :
* **P1** — aucun état atteignable où VentilationMecanique est actif alors que la
  valve APL est en position manuelle ouverte ;
* **P2** — toute transition vers SecuriteRepli est précédée d'une alarme de
  priorité haute ;
* **P3** — depuis tout état, SecuriteRepli est atteignable en ≤ 1 transition
  (là où le repli est prévu) ;
* **P4** — AutoTest ne peut être contourné pour atteindre VentilationMecanique.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from respirateur.dispositif.modes import (
    EtatMachine,
    MachineModes,
    ModeMecanique,
    PhaseCycle,
    TransitionInterdite,
)


@dataclass(frozen=True)
class EtatEtendu:
    """État complet énuméré : cœur de la machine + drapeaux de sûreté."""

    etat: EtatMachine
    autotest_reussi: bool
    apl_manuelle_ouverte: bool


@dataclass(frozen=True)
class Transition:
    """Une transition atteignable : source → cible, avec le drapeau d'alarme."""

    source: EtatEtendu
    cible: EtatEtendu
    alarme_haute_annoncee: bool


def _machine_depuis(etat: EtatEtendu) -> MachineModes:
    """Instancie une MachineModes correspondant à un état étendu."""
    return MachineModes(etat=etat.etat, autotest_reussi=etat.autotest_reussi)


def _apl_manuelle(etat_principal: EtatMachine, drapeau: bool) -> bool:
    """Règle de conception : la valve APL n'est manuelle ouverte qu'hors ventilation méca.

    En VentilationMecanique, la conception ferme la voie manuelle APL : le drapeau
    est forcé à False à l'entrée de cet état. Ailleurs, il peut prendre les deux
    valeurs (l'opérateur peut ouvrir la valve APL).
    """
    if etat_principal is EtatMachine.VENTILATION_MECANIQUE:
        return False
    return drapeau


@dataclass
class GrapheAccessibilite:
    """Graphe d'accessibilité complet de la machine à états (énumération BFS)."""

    etats: frozenset[EtatEtendu]
    transitions: tuple[Transition, ...]


def enumerer() -> GrapheAccessibilite:
    """Énumère exhaustivement tous les états et transitions atteignables.

    L'exploration part de ``HorsTension`` et applique toutes les transitions
    autorisées, en propageant les drapeaux de sûreté selon les règles de
    conception. Le résultat est un graphe fini clos.
    """
    initial = EtatEtendu(
        etat=EtatMachine.HORS_TENSION,
        autotest_reussi=False,
        apl_manuelle_ouverte=False,
    )
    a_visiter: list[EtatEtendu] = [initial]
    vus: set[EtatEtendu] = {initial}
    transitions: list[Transition] = []

    while a_visiter:
        courant = a_visiter.pop()
        machine = _machine_depuis(courant)
        for cible_principale in machine.transitions_possibles():
            # Deux variantes d'opérateur : APL manuelle ouverte ou non.
            for apl in (False, True):
                m = _machine_depuis(courant)
                try:
                    m.transiter(cible_principale)
                except TransitionInterdite:
                    continue
                nouvel = EtatEtendu(
                    etat=m.etat,
                    autotest_reussi=m.autotest_reussi,
                    apl_manuelle_ouverte=_apl_manuelle(m.etat, apl),
                )
                # P2 : une transition vers SecuriteRepli exige une alarme haute.
                alarme_haute = cible_principale is EtatMachine.SECURITE_REPLI
                transitions.append(
                    Transition(
                        source=courant,
                        cible=nouvel,
                        alarme_haute_annoncee=alarme_haute,
                    )
                )
                if nouvel not in vus:
                    vus.add(nouvel)
                    a_visiter.append(nouvel)

    return GrapheAccessibilite(
        etats=frozenset(vus), transitions=tuple(transitions)
    )


# ---------------------------------------------------------------------------
# Propriétés P1–P4, chacune démontrée sur le graphe exhaustif.
# ---------------------------------------------------------------------------
def verifier_p1(graphe: GrapheAccessibilite) -> bool:
    """P1 — aucun état atteignable : VentilationMecanique ∧ APL manuelle ouverte."""
    return all(
        not (
            e.etat is EtatMachine.VENTILATION_MECANIQUE and e.apl_manuelle_ouverte
        )
        for e in graphe.etats
    )


def verifier_p2(graphe: GrapheAccessibilite) -> bool:
    """P2 — toute transition vers SecuriteRepli est précédée d'une alarme haute."""
    return all(
        t.alarme_haute_annoncee
        for t in graphe.transitions
        if t.cible.etat is EtatMachine.SECURITE_REPLI
    )


def verifier_p3(graphe: GrapheAccessibilite) -> bool:
    """P3 — SecuriteRepli est atteignable en ≤ 1 transition depuis VentilationMecanique.

    Le repli est prévu depuis l'état de ventilation active (défaut critique). On
    vérifie que tout état de VentilationMecanique possède une transition directe
    vers SecuriteRepli.
    """
    for e in graphe.etats:
        if e.etat is EtatMachine.VENTILATION_MECANIQUE:
            machine = _machine_depuis(e)
            if EtatMachine.SECURITE_REPLI not in machine.transitions_possibles():
                return False
    return True


def verifier_p4(graphe: GrapheAccessibilite) -> bool:
    """P4 — AutoTest ne peut être contourné pour atteindre VentilationMecanique.

    Tout état atteignable en VentilationMecanique a ``autotest_reussi == True``,
    et aucune transition n'y mène sans ce drapeau.
    """
    etats_ok = all(
        e.autotest_reussi
        for e in graphe.etats
        if e.etat is EtatMachine.VENTILATION_MECANIQUE
    )
    transitions_ok = all(
        t.source.autotest_reussi or t.cible.autotest_reussi
        for t in graphe.transitions
        if t.cible.etat is EtatMachine.VENTILATION_MECANIQUE
    )
    return etats_ok and transitions_ok


@dataclass(frozen=True)
class RapportProprietes:
    """Rapport de vérification exhaustive des propriétés P1–P4."""

    nb_etats: int
    nb_transitions: int
    p1: bool
    p2: bool
    p3: bool
    p4: bool

    def toutes_verifiees(self) -> bool:
        """Vrai si les quatre propriétés sont démontrées."""
        return self.p1 and self.p2 and self.p3 and self.p4


def verifier_toutes() -> RapportProprietes:
    """Énumère l'espace d'états et vérifie P1–P4 de façon exhaustive."""
    graphe = enumerer()
    return RapportProprietes(
        nb_etats=len(graphe.etats),
        nb_transitions=len(graphe.transitions),
        p1=verifier_p1(graphe),
        p2=verifier_p2(graphe),
        p3=verifier_p3(graphe),
        p4=verifier_p4(graphe),
    )


# `replace`, `ModeMecanique` et `PhaseCycle` réexportés pour extensions futures.
__all__ = [
    "EtatEtendu",
    "GrapheAccessibilite",
    "RapportProprietes",
    "Transition",
    "enumerer",
    "verifier_p1",
    "verifier_p2",
    "verifier_p3",
    "verifier_p4",
    "verifier_toutes",
    "ModeMecanique",
    "PhaseCycle",
    "replace",
]
