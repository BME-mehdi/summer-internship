"""Éléments du réseau et système d'analyse nodale modifiée (MNA, ADR-002).

Analogie électrique du circuit pneumatique :

* pression `P` (Pa)      ↔ potentiel de nœud (tension) ;
* débit `Q` (m³·s⁻¹)     ↔ courant de branche ;
* résistance `R`         ↔ résistance (`ΔP = R·Q`) ;
* compliance `C`         ↔ capacité (`Q = C·dP/dt`) ;
* source de débit        ↔ source de courant ;
* source de pression     ↔ source de tension.

Le système MNA a pour inconnues les pressions aux nœuds **et** les débits de
branche des sources de pression. Un nœud d'indice :data:`MASSE` est la référence
(atmosphère), à pression absolue connue ; les termes le concernant passent au
second membre.

Chaque élément expose :meth:`Element.estampiller` (contribution à la matrice et
au second membre) et, s'il est non linéaire, se linéarise autour de l'itéré
courant fourni (companion de Newton).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

#: Indice conventionnel du nœud de référence (atmosphère).
MASSE: int = -1


@dataclass
class SystemeMNA:
    """Système linéaire creux `A·x = b` en cours d'assemblage.

    Les `nb_noeuds` premières inconnues sont les pressions de nœud ; les
    `nb_branches` suivantes sont les débits de branche des sources de pression.
    """

    nb_noeuds: int
    nb_branches: int
    pression_reference: float
    _lignes: list[int] = field(default_factory=list)
    _colonnes: list[int] = field(default_factory=list)
    _valeurs: list[float] = field(default_factory=list)
    b: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        self.b = np.zeros(self.taille, dtype=float)

    @property
    def taille(self) -> int:
        """Dimension totale du système."""
        return self.nb_noeuds + self.nb_branches

    def ajouter_a(self, i: int, j: int, valeur: float) -> None:
        """Ajoute `valeur` à l'élément (i, j) de la matrice (nœud MASSE ignoré)."""
        if i == MASSE or j == MASSE:
            return
        self._lignes.append(i)
        self._colonnes.append(j)
        self._valeurs.append(valeur)

    def ajouter_b(self, i: int, valeur: float) -> None:
        """Ajoute `valeur` au second membre à la ligne i (nœud MASSE ignoré)."""
        if i == MASSE:
            return
        self.b[i] += valeur

    def matrice(self) -> sp.csc_matrix:
        """Assemble et retourne la matrice creuse au format CSC."""
        if not self._valeurs:
            return sp.csc_matrix((self.taille, self.taille), dtype=float)
        a = sp.coo_matrix(
            (self._valeurs, (self._lignes, self._colonnes)),
            shape=(self.taille, self.taille),
            dtype=float,
        )
        return a.tocsc()


class Element:
    """Contrat abstrait d'un élément stampable du réseau MNA."""

    def est_lineaire(self) -> bool:
        """Retourne True si l'élément ne dépend pas de l'itéré (linéaire)."""
        return True

    def estampiller(self, sys: SystemeMNA, dt: float, x: np.ndarray) -> None:
        """Contribue à la matrice `A` et au second membre `b` du système.

        `x` est l'itéré courant (pressions + débits de branche) ; les éléments
        linéaires l'ignorent.
        """
        raise NotImplementedError

    def mettre_a_jour(self, dt: float, x: np.ndarray) -> None:
        """Met à jour l'état interne après convergence (ex. capacité).

        `x` est l'itéré convergé ; certaines implémentations ont aussi besoin
        de la pression de référence, mémorisée à la construction.
        """


def _pression_ref(x: np.ndarray, noeud: int, reference: float) -> float:
    """Pression au nœud, ou la référence si c'est la masse."""
    if noeud == MASSE:
        return reference
    return float(x[noeud])


def _pression(sys: SystemeMNA, x: np.ndarray, noeud: int) -> float:
    """Pression au nœud donné, ou la référence si c'est la masse."""
    if noeud == MASSE:
        return sys.pression_reference
    return float(x[noeud])


@dataclass
class Resistance(Element):
    """Résistance linéaire entre deux nœuds : `ΔP = R·Q`."""

    noeud_a: int
    noeud_b: int
    valeur: float

    def estampiller(self, sys: SystemeMNA, dt: float, x: np.ndarray) -> None:
        g = 1.0 / self.valeur
        a, b = self.noeud_a, self.noeud_b
        sys.ajouter_a(a, a, g)
        sys.ajouter_a(b, b, g)
        sys.ajouter_a(a, b, -g)
        sys.ajouter_a(b, a, -g)
        # Termes de référence portés au second membre.
        if b == MASSE:
            sys.ajouter_b(a, g * sys.pression_reference)
        if a == MASSE:
            sys.ajouter_b(b, g * sys.pression_reference)


@dataclass
class Capacite(Element):
    """Compliance discrétisée par modèle compagnon d'Euler implicite.

    `Q = C·dΔP/dt`, avec `ΔP = P_a − P_b`. Companion : conductance `C/dt` en
    parallèle d'une source de courant proportionnelle à la valeur précédente.
    """

    noeud_a: int
    noeud_b: int
    compliance: float
    delta_p_precedent: float = 0.0

    def estampiller(self, sys: SystemeMNA, dt: float, x: np.ndarray) -> None:
        g = self.compliance / dt
        a, b = self.noeud_a, self.noeud_b
        sys.ajouter_a(a, a, g)
        sys.ajouter_a(b, b, g)
        sys.ajouter_a(a, b, -g)
        sys.ajouter_a(b, a, -g)
        # Source companion : g · ΔP_précédent, injectée de b vers a.
        i_eq = g * self.delta_p_precedent
        sys.ajouter_b(a, i_eq)
        sys.ajouter_b(b, -i_eq)
        # Contribution de la référence.
        if b == MASSE:
            sys.ajouter_b(a, g * sys.pression_reference)
        if a == MASSE:
            sys.ajouter_b(b, g * sys.pression_reference)

    def mettre_a_jour_avec_reference(self, x: np.ndarray, reference: float) -> None:
        """Mémorise `ΔP = P_a − P_b` convergé pour le pas suivant."""
        pa = _pression_ref(x, self.noeud_a, reference)
        pb = _pression_ref(x, self.noeud_b, reference)
        self.delta_p_precedent = pa - pb


@dataclass
class SourceDebit(Element):
    """Source de débit imposée `Q` de `noeud_a` vers `noeud_b`."""

    noeud_a: int
    noeud_b: int
    debit_impose: float

    def estampiller(self, sys: SystemeMNA, dt: float, x: np.ndarray) -> None:
        # Le débit quitte a et entre en b.
        sys.ajouter_b(self.noeud_a, -self.debit_impose)
        sys.ajouter_b(self.noeud_b, self.debit_impose)


@dataclass
class SourcePression(Element):
    """Source de pression imposée `ΔP = P_a − P_b`, via un débit de branche.

    `indice_branche` est l'indice global (≥ nb_noeuds) du débit de branche.
    """

    noeud_a: int
    noeud_b: int
    pression_imposee: float
    indice_branche: int

    def estampiller(self, sys: SystemeMNA, dt: float, x: np.ndarray) -> None:
        k = self.indice_branche
        a, b = self.noeud_a, self.noeud_b
        # Couplage débit de branche ↔ pressions de nœud.
        sys.ajouter_a(a, k, 1.0)
        sys.ajouter_a(b, k, -1.0)
        sys.ajouter_a(k, a, 1.0)
        sys.ajouter_a(k, b, -1.0)
        # Équation de contrainte : P_a − P_b = ΔP imposé.
        sys.ajouter_b(k, self.pression_imposee)
        if a == MASSE:
            sys.ajouter_b(k, -sys.pression_reference)
        if b == MASSE:
            sys.ajouter_b(k, sys.pression_reference)


@dataclass
class Orifice(Element):
    """Orifice non linéaire : `ΔP = K₁·Q + K₂·Q·|Q|`.

    Linéarisé autour de l'itéré de Newton par companion de Norton : conductance
    tangente `g = dQ/dΔP` et source de courant équivalente.
    """

    noeud_a: int
    noeud_b: int
    k1: float
    k2: float

    def est_lineaire(self) -> bool:
        return self.k2 == 0.0

    def _debit(self, delta_p: float) -> float:
        """Inverse la loi `ΔP(Q)` pour obtenir `Q(ΔP)` (branche monotone)."""
        if self.k2 == 0.0:
            return delta_p / self.k1
        # Résolution de K₂·Q·|Q| + K₁·Q − ΔP = 0 pour Q, signe de ΔP.
        signe = 1.0 if delta_p >= 0.0 else -1.0
        d = abs(delta_p)
        # Q ≥ 0 : K₂ Q² + K₁ Q − d = 0.
        discriminant = self.k1 * self.k1 + 4.0 * self.k2 * d
        q = (-self.k1 + math.sqrt(discriminant)) / (2.0 * self.k2)
        return signe * q

    def estampiller(self, sys: SystemeMNA, dt: float, x: np.ndarray) -> None:
        delta_p = _pression(sys, x, self.noeud_a) - _pression(sys, x, self.noeud_b)
        q = self._debit(delta_p)
        # Conductance tangente g = dQ/dΔP = 1/(K₁ + 2·K₂·|Q|).
        g = 1.0 / (self.k1 + 2.0 * self.k2 * abs(q))
        i_eq = q - g * delta_p  # source de Norton équivalente
        a, b = self.noeud_a, self.noeud_b
        sys.ajouter_a(a, a, g)
        sys.ajouter_a(b, b, g)
        sys.ajouter_a(a, b, -g)
        sys.ajouter_a(b, a, -g)
        # Le courant équivalent quitte a et entre en b.
        sys.ajouter_b(a, -i_eq)
        sys.ajouter_b(b, i_eq)
        if b == MASSE:
            sys.ajouter_b(a, g * sys.pression_reference)
        if a == MASSE:
            sys.ajouter_b(b, g * sys.pression_reference)
