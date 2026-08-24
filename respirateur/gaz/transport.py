"""Transport des espèces par volumes finis amont (upwind), avec CFL (ADR-006).

Modèle : un réseau de **volumes de contrôle** parfaitement mélangés, reliés par
des **connexions** portant un débit volumique (m³·s⁻¹) issu du solveur réseau.
Les espèces sont advectées par flux amont : le flux d'une espèce sur une
connexion vaut `Q · c_amont`, où `c_amont` est la concentration molaire
(mol·m⁻³) du volume situé en amont selon le signe de `Q`.

Le pas est sous-découpé pour respecter la condition CFL : aucun volume ne doit
échanger, en un sous-pas, plus qu'une fraction de son contenu.

Ce schéma garantit la positivité des moles et la conservation globale (le flux
sortant d'un volume est exactement le flux entrant du volume voisin).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from respirateur.gaz.especes import NB_ESPECES, vecteur_zero


@dataclass
class VolumeControle:
    """Volume parfaitement mélangé, siège d'un vecteur de moles par espèce."""

    identifiant: str
    volume: float
    moles: np.ndarray = field(default_factory=vecteur_zero)
    temperature: float = 293.15

    def total_moles(self) -> float:
        """Somme des moles de toutes les espèces."""
        return float(np.sum(self.moles))

    def concentration(self) -> np.ndarray:
        """Concentration molaire (mol·m⁻³) par espèce."""
        if self.volume <= 0.0:
            return vecteur_zero()
        return self.moles / self.volume

    def fractions(self) -> np.ndarray:
        """Fractions molaires par espèce."""
        total = self.total_moles()
        if total <= 0.0:
            return vecteur_zero()
        return self.moles / total


@dataclass
class Connexion:
    """Connexion advective orientée `amont_defaut → aval_defaut`.

    `debit` (m³·s⁻¹) est algébrique : positif = de `amont_defaut` vers
    `aval_defaut`. Un volume d'indice négatif désigne une frontière (source ou
    puits) de composition imposée.
    """

    volume_source: int
    volume_dest: int
    debit: float


@dataclass
class Frontiere:
    """Composition imposée d'une frontière (source de gaz frais, atmosphère)."""

    fractions: np.ndarray
    temperature: float = 293.15


class MoteurTransport:
    """Advecte les espèces entre volumes de contrôle par flux amont + CFL."""

    def __init__(
        self,
        volumes: list[VolumeControle],
        frontieres: dict[int, Frontiere] | None = None,
        fraction_cfl: float = 0.25,
    ) -> None:
        self.volumes = volumes
        self.frontieres = frontieres or {}
        self.fraction_cfl = fraction_cfl

    def _concentration_amont(
        self, connexion: Connexion, sens_positif: bool
    ) -> tuple[np.ndarray, float]:
        """Concentration molaire (mol·m⁻³) et température du volume amont."""
        idx = connexion.volume_source if sens_positif else connexion.volume_dest
        if idx < 0:
            frontiere = self.frontieres[idx]
            # Concentration d'une frontière : gaz parfait à P atmosphérique.
            from respirateur.gaz.melange import moles_gaz_parfait
            from respirateur.unites import PRESSION_ATMOSPHERIQUE_NORMALE

            n_tot = moles_gaz_parfait(
                1.0, PRESSION_ATMOSPHERIQUE_NORMALE, frontiere.temperature
            )
            return frontiere.fractions * n_tot, frontiere.temperature
        vol = self.volumes[idx]
        return vol.concentration(), vol.temperature

    def nombre_sous_pas(self, connexions: list[Connexion], dt: float) -> int:
        """Nombre de sous-pas (≥1) respectant la condition CFL."""
        n = 1
        for c in connexions:
            for idx in (c.volume_source, c.volume_dest):
                if idx < 0:
                    continue
                vol = self.volumes[idx]
                if vol.volume <= 0.0:
                    continue
                # Fraction du volume échangée en un pas complet.
                courant = abs(c.debit) * dt / vol.volume
                if courant > self.fraction_cfl:
                    besoin = int(np.ceil(courant / self.fraction_cfl))
                    n = max(n, besoin)
        return n

    def avancer(self, connexions: list[Connexion], dt: float) -> None:
        """Advecte les espèces sur `dt`, sous-découpé selon la CFL."""
        n = self.nombre_sous_pas(connexions, dt)
        sous_dt = dt / n
        for _ in range(n):
            self._sous_pas(connexions, sous_dt)

    def _sous_pas(self, connexions: list[Connexion], dt: float) -> None:
        flux = [vecteur_zero() for _ in self.volumes]
        for c in connexions:
            if c.debit == 0.0:
                continue
            sens_positif = c.debit > 0.0
            concentration, _temp = self._concentration_amont(c, sens_positif)
            # Débit molaire par espèce = |Q| · concentration amont.
            debit_molaire = abs(c.debit) * concentration
            transfert = debit_molaire * dt  # moles échangées sur ce sous-pas
            if sens_positif:
                if c.volume_source >= 0:
                    flux[c.volume_source] -= transfert
                if c.volume_dest >= 0:
                    flux[c.volume_dest] += transfert
            else:
                if c.volume_dest >= 0:
                    flux[c.volume_dest] -= transfert
                if c.volume_source >= 0:
                    flux[c.volume_source] += transfert
        for i, vol in enumerate(self.volumes):
            vol.moles = np.maximum(vol.moles + flux[i], 0.0)

    def total_moles_par_espece(self) -> np.ndarray:
        """Total de moles par espèce sur l'ensemble des volumes internes."""
        total = np.zeros(NB_ESPECES, dtype=float)
        for vol in self.volumes:
            total += vol.moles
        return total
