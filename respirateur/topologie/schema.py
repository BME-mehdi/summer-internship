"""Structures de données de la topologie (§ 5.7, ADR-004).

Ces dataclasses représentent une machine décrite comme donnée. Une même
instance de :class:`SchemaTopologie` sert simultanément à construire la
simulation (graphe de composants) et à dessiner le synoptique (positions
graphiques, couches d'affichage).

Le noyau ne dépend d'aucun composant IHM : ce module ne contient que des
structures pures.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PositionGraphique:
    """Position d'un composant dans le synoptique (unités de scène)."""

    x: float
    y: float
    rotation: float = 0.0


@dataclass(frozen=True)
class ReferencePort:
    """Référence « composant.port » utilisée par une connexion."""

    composant: str
    port: str

    def __str__(self) -> str:
        return f"{self.composant}.{self.port}"


@dataclass(frozen=True)
class DescriptionComposant:
    """Description déclarative d'un composant de la machine."""

    identifiant: str
    type: str
    ports: tuple[str, ...]
    parametres: dict[str, Any] = field(default_factory=dict)
    position: PositionGraphique | None = None
    couche_affichage: str = "pneumatique"


@dataclass(frozen=True)
class Connexion:
    """Connexion pneumatique orientée entre deux ports, avec volume mort."""

    origine: ReferencePort
    destination: ReferencePort
    volume_mort: float = 0.0


@dataclass(frozen=True)
class Metadonnees:
    """Métadonnées d'identification de la topologie."""

    nom_machine: str
    version: str
    auteur: str | None = None
    date: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class SchemaTopologie:
    """Description complète et immuable d'une machine (§ 5.7)."""

    metadonnees: Metadonnees
    composants: tuple[DescriptionComposant, ...]
    connexions: tuple[Connexion, ...]

    def composant(self, identifiant: str) -> DescriptionComposant:
        """Retourne la description d'un composant par identifiant."""
        for c in self.composants:
            if c.identifiant == identifiant:
                return c
        raise KeyError(f"Composant inconnu : {identifiant!r}")

    def identifiants(self) -> tuple[str, ...]:
        """Retourne les identifiants de tous les composants."""
        return tuple(c.identifiant for c in self.composants)
