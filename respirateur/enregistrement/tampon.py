"""Enregistrement — tampon circulaire de traces (§ 5.15, M5).

Le tampon circulaire conserve les derniers ``capacite`` échantillons de la
simulation, condition nécessaire au **défilement arrière** de l'IHM (M6, porte
G6.4). Il restitue exactement les échantillons enregistrés (comparaison bit à
bit), donc il stocke des copies immuables.

Grandeurs en SI ; aucune conversion clinique ici.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Echantillon:
    """Un échantillon horodaté immuable : dictionnaire figé de grandeurs SI."""

    temps: float
    grandeurs: tuple[tuple[str, float], ...]

    @classmethod
    def depuis_dict(cls, temps: float, grandeurs: dict[str, float]) -> Echantillon:
        """Construit un échantillon immuable depuis un dictionnaire de grandeurs."""
        return cls(temps=temps, grandeurs=tuple(sorted(grandeurs.items())))

    def en_dict(self) -> dict[str, float]:
        """Restitue le dictionnaire de grandeurs (copie)."""
        return dict(self.grandeurs)


@dataclass
class TamponCirculaire:
    """Tampon circulaire de capacité fixe, restituant l'ordre chronologique."""

    capacite: int = 60_000
    _tampon: deque[Echantillon] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.capacite <= 0:
            raise ValueError("La capacité du tampon doit être strictement positive.")
        self._tampon = deque(maxlen=self.capacite)

    def enregistrer(self, temps: float, grandeurs: dict[str, float]) -> None:
        """Ajoute un échantillon ; évince le plus ancien si le tampon est plein."""
        self._tampon.append(Echantillon.depuis_dict(temps, grandeurs))

    def __len__(self) -> int:
        return len(self._tampon)

    def dernier(self) -> Echantillon | None:
        """Dernier échantillon enregistré, ou None si vide."""
        return self._tampon[-1] if self._tampon else None

    def a_rebours(self, indice: int) -> Echantillon:
        """Échantillon à ``indice`` positions avant le dernier (0 = dernier)."""
        if indice < 0 or indice >= len(self._tampon):
            raise IndexError("Indice de défilement arrière hors du tampon.")
        return self._tampon[len(self._tampon) - 1 - indice]

    def tous(self) -> list[Echantillon]:
        """Liste chronologique de tous les échantillons conservés."""
        return list(self._tampon)

    def series(self, nom: str) -> list[tuple[float, float]]:
        """Série temporelle ``(temps, valeur)`` d'une grandeur nommée."""
        serie: list[tuple[float, float]] = []
        for ech in self._tampon:
            d = ech.en_dict()
            if nom in d:
                serie.append((ech.temps, d[nom]))
        return serie

    def instantanes(self) -> list[dict[str, Any]]:
        """Liste de dictionnaires ``{temps, **grandeurs}`` pour export."""
        lignes: list[dict[str, Any]] = []
        for ech in self._tampon:
            ligne: dict[str, Any] = {"temps": ech.temps}
            ligne.update(ech.en_dict())
            lignes.append(ligne)
        return lignes
