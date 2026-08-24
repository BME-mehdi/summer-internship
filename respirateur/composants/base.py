"""Contrat abstrait d'un composant physique (§ 5.5, couche vérité).

Tout élément physique de la machine dérive de :class:`Composant`. Le contrat
impératif (§ 5.5) est :

* ``contribuer_reseau`` — estampille la matrice MNA sans muter l'état interne ;
* ``mettre_a_jour_etat`` — appelée après convergence de Newton ;
* ``residu_conservation`` — `entrée − sortie − accumulation` par espèce ;
* ``variante_idealisee`` — composant parfait pour la bissection (§ 5.18) ;
* ``variables_observables`` — état inspectable (M6).

En phase M4, seuls les composants pneumatiques mécaniques utilisent ce contrat ;
la partie gaz est enrichie en M7.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import numpy as np

from respirateur.gaz.especes import NB_ESPECES
from respirateur.reseau.elements import Element


class Composant(ABC):
    """Élément physique nodé de la machine."""

    def __init__(self, identifiant: str, ports: tuple[str, ...]) -> None:
        self.identifiant = identifiant
        self.ports = ports
        self.est_idealise = False
        #: Indices de nœud attribués à chaque port (rempli à l'assemblage).
        self.noeud_par_port: dict[str, int] = {}

    @abstractmethod
    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        """Retourne les éléments réseau à estampiller (sans muter l'état)."""

    def mettre_a_jour_etat(self, dt: float, x: np.ndarray) -> None:
        """Met à jour l'état interne après convergence de Newton.

        Par défaut sans effet ; les composants à état interne surchargent.
        """
        del dt, x

    def residu_conservation(self) -> np.ndarray:
        """Résidu de conservation par espèce (mol) ; ~0 par défaut."""
        return np.zeros(NB_ESPECES, dtype=float)

    def variables_observables(self) -> dict[str, Any]:
        """Dictionnaire des grandeurs inspectables du composant (M6)."""
        return {"identifiant": self.identifiant, "est_idealise": self.est_idealise}

    def variante_idealisee(self) -> Composant:
        """Retourne une variante idéalisée du composant (§ 5.18).

        Par défaut, renvoie le composant lui-même marqué idéalisé ; les
        composants à pertes surchargent cette méthode.
        """
        self.est_idealise = True
        return self
