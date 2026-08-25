"""Bancs d'essai de composants isolés (§ 5, M6.7).

Un banc d'essai exécute un **composant seul** contre des entrées synthétiques et
génère sa **courbe caractéristique** — l'équivalent logiciel de l'essai d'une
pièce détachée sur banc. Chaque banc est déterministe (ADR-005) et sans écran.

La courbe caractéristique d'un composant résistif est sa relation débit↔ΔP ;
celle d'un clapet, l'ouverture/fermeture selon ΔP ; celle d'une capacité, la
relation volume↔pression.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from respirateur.composants.clapet import ClapetUnidirectionnel, ValveAPL
from respirateur.composants.piston import EntrainementPiston
from respirateur.composants.soufflet import BallonReservoir
from respirateur.reseau.elements import Resistance


@dataclass(frozen=True)
class CourbeCaracteristique:
    """Courbe caractéristique d'un composant : abscisses, ordonnées, libellés."""

    nom_composant: str
    grandeur_x: str
    grandeur_y: str
    x: np.ndarray
    y: np.ndarray


def banc_clapet(
    clapet: ClapetUnidirectionnel,
    delta_p: np.ndarray | None = None,
    dt: float = 1.0e-3,
) -> CourbeCaracteristique:
    """Trace la caractéristique résistance↔ΔP d'un clapet unidirectionnel.

    Le clapet est stimulé par un balayage de ΔP ; on relève la résistance de la
    branche produite (ouvert/fermé), rendant visible la pression d'ouverture.
    """
    if delta_p is None:
        delta_p = np.linspace(-50.0, 200.0, 251)
    clapet.noeud_par_port = {"entree": 0, "sortie": 1}
    resistances: list[float] = []
    for dp in delta_p:
        x = np.array([dp, 0.0])  # p_entree − p_sortie = dp
        # Laisser le lissage converger vers l'état stationnaire.
        element: Resistance | None = None
        for _ in range(50):
            elements = clapet.contribuer_reseau(dt, x)
            element = elements[0]  # type: ignore[assignment]
        assert isinstance(element, Resistance)
        resistances.append(element.valeur)
    return CourbeCaracteristique(
        nom_composant=clapet.identifiant,
        grandeur_x="delta_p_Pa",
        grandeur_y="resistance_Pa_s_m3",
        x=np.asarray(delta_p, dtype=float),
        y=np.asarray(resistances, dtype=float),
    )


def banc_valve_apl(
    valve: ValveAPL,
    delta_p: np.ndarray | None = None,
    dt: float = 1.0e-3,
) -> CourbeCaracteristique:
    """Trace la caractéristique résistance↔ΔP d'une valve APL (seuil réglable)."""
    if delta_p is None:
        delta_p = np.linspace(0.0, 5000.0, 251)
    valve.noeud_par_port = {"entree": 0, "sortie": 1}
    resistances: list[float] = []
    for dp in delta_p:
        x = np.array([dp, 0.0])
        element: Resistance | None = None
        for _ in range(50):
            elements = valve.contribuer_reseau(dt, x)
            element = elements[0]  # type: ignore[assignment]
        assert isinstance(element, Resistance)
        resistances.append(element.valeur)
    return CourbeCaracteristique(
        nom_composant=valve.identifiant,
        grandeur_x="delta_p_Pa",
        grandeur_y="resistance_Pa_s_m3",
        x=np.asarray(delta_p, dtype=float),
        y=np.asarray(resistances, dtype=float),
    )


def banc_piston(
    piston: EntrainementPiston,
    consignes: np.ndarray | None = None,
    dt: float = 1.0e-3,
) -> CourbeCaracteristique:
    """Trace la caractéristique débit↔consigne de position d'un piston."""
    if consignes is None:
        consignes = np.linspace(0.0, piston.course_max, 100)
    debits: list[float] = []
    for c in consignes:
        debits.append(piston.servo_position(float(c), dt))
    return CourbeCaracteristique(
        nom_composant=piston.identifiant,
        grandeur_x="consigne_position_m",
        grandeur_y="debit_m3_s",
        x=np.asarray(consignes, dtype=float),
        y=np.asarray(debits, dtype=float),
    )


def banc_ballon(
    ballon: BallonReservoir,
    pressions: np.ndarray | None = None,
) -> CourbeCaracteristique:
    """Trace la caractéristique compliance↔pression d'un ballon (raidissement)."""
    if pressions is None:
        pressions = np.linspace(0.0, 5000.0, 251)
    compliances = np.array([ballon.compliance_locale(float(p)) for p in pressions])
    return CourbeCaracteristique(
        nom_composant=ballon.identifiant,
        grandeur_x="pression_Pa",
        grandeur_y="compliance_m3_Pa",
        x=np.asarray(pressions, dtype=float),
        y=compliances,
    )
