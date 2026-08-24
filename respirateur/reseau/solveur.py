"""Solveur du réseau MNA par Newton-Raphson (ADR-002, § 5.14).

Le solveur assemble le système `A(x)·x = b(x)` à partir de la liste d'éléments,
itère par Newton-Raphson (les éléments non linéaires se relinéarisent autour de
l'itéré courant), et met en cache la factorisation LU tant que la structure
numérique ne change pas.

Critères d'arrêt : norme du résidu **et** norme de l'incrément sous seuils.
La non-convergence lève une erreur explicite (jamais silencieuse, porte G2.6).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from respirateur.reseau.elements import Capacite, Element, SystemeMNA


class NonConvergence(Exception):
    """Levée lorsque Newton-Raphson n'atteint pas les critères d'arrêt."""


@dataclass
class SolutionReseau:
    """Résultat d'un pas de résolution."""

    x: np.ndarray
    nb_iterations: int
    residu: float
    pression_reference: float
    nb_noeuds: int

    def pression(self, noeud: int) -> float:
        """Pression absolue (Pa) au nœud, ou la référence si masse (-1)."""
        if noeud < 0:
            return self.pression_reference
        return float(self.x[noeud])


@dataclass
class SolveurReseau:
    """Solveur Newton-Raphson à factorisation cachée pour un réseau MNA."""

    nb_noeuds: int
    nb_branches: int
    pression_reference: float
    elements: list[Element]
    tol_residu: float = 1.0e-9
    tol_increment: float = 1.0e-9
    max_iterations: int = 50
    # Instrumentation (porte G2.7).
    nb_factorisations: int = field(default=0, init=False)
    _signature_structure: int | None = field(default=None, init=False)
    _lu: spla.SuperLU | None = field(default=None, init=False)

    def _assembler(self, dt: float, x: np.ndarray) -> tuple[sp.csc_matrix, np.ndarray]:
        sys = SystemeMNA(self.nb_noeuds, self.nb_branches, self.pression_reference)
        for element in self.elements:
            element.estampiller(sys, dt, x)
        return sys.matrice(), sys.b

    def _signature(self) -> int:
        """Signature de structure : dépend des valeurs de résistance de valve.

        Ici, on hache l'état ouvert/fermé implicite via les valeurs de
        résistance arrondies en ordre de grandeur, ce qui suffit à détecter un
        changement d'état de valve (ADR-002).
        """
        from respirateur.reseau.elements import Resistance

        cles: list[float] = []
        for e in self.elements:
            if isinstance(e, Resistance):
                cles.append(round(np.log10(max(e.valeur, 1e-300)), 1))
        return hash(tuple(cles))

    def resoudre(self, dt: float, x0: np.ndarray | None = None) -> SolutionReseau:
        """Résout le réseau au pas courant et retourne la solution.

        Met à jour l'état companion des capacités après convergence.
        """
        taille = self.nb_noeuds + self.nb_branches
        x = np.zeros(taille) if x0 is None else x0.astype(float).copy()

        signature = self._signature()
        structure_changee = signature != self._signature_structure

        residu_norme = float("inf")
        iteration = 0
        for iteration in range(1, self.max_iterations + 1):
            a, b = self._assembler(dt, x)
            residu = a @ x - b
            residu_norme = float(np.linalg.norm(residu))

            # (Re)factoriser si la structure a changé ou pas de LU en cache.
            if structure_changee or self._lu is None:
                self._lu = spla.splu(a)
                self.nb_factorisations += 1
                self._signature_structure = signature
                structure_changee = False
            else:
                # La matrice peut varier (orifices) : refactoriser si non linéaire.
                if any(not e.est_lineaire() for e in self.elements):
                    self._lu = spla.splu(a)

            increment = self._lu.solve(-residu)
            x = x + increment
            increment_norme = float(np.linalg.norm(increment))

            if residu_norme <= self.tol_residu and increment_norme <= self.tol_increment:
                break

            if not np.all(np.isfinite(x)):
                raise NonConvergence(
                    f"Divergence numérique à l'itération {iteration} "
                    f"(résidu={residu_norme:.3e})."
                )
        else:
            raise NonConvergence(
                f"Newton-Raphson non convergé après {self.max_iterations} "
                f"itérations (résidu={residu_norme:.3e}, tol={self.tol_residu:.1e})."
            )

        # Mise à jour de l'état companion des capacités.
        for element in self.elements:
            if isinstance(element, Capacite):
                element.mettre_a_jour_avec_reference(x, self.pression_reference)

        return SolutionReseau(
            x=x,
            nb_iterations=iteration,
            residu=residu_norme,
            pression_reference=self.pression_reference,
            nb_noeuds=self.nb_noeuds,
        )
