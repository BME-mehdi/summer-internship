"""Assemblage d'un solveur MNA à partir d'une liste d'éléments (ADR-002).

En phase M2, l'assemblage travaille directement sur des éléments réseau dont on
connaît les nœuds. Il gère l'allocation déterministe des indices de débit de
branche requis par les sources de pression, et construit le
:class:`respirateur.reseau.solveur.SolveurReseau`.

À partir de M4, les objets `Composant` fourniront leurs éléments via
`contribuer_reseau` ; l'assemblage restera l'unique point d'allocation des
branches, préservant une numérotation reproductible.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from respirateur.reseau.elements import Element, SourcePression
from respirateur.reseau.solveur import SolveurReseau


@dataclass
class Assembleur:
    """Collecte des éléments et alloue les indices de branche déterministes."""

    nb_noeuds: int
    pression_reference: float
    elements: list[Element] = field(default_factory=list)
    _prochaine_branche: int = field(init=False)

    def __post_init__(self) -> None:
        self._prochaine_branche = self.nb_noeuds

    def ajouter(self, element: Element) -> None:
        """Ajoute un élément déjà nodé au système."""
        self.elements.append(element)

    def ajouter_source_pression(
        self, noeud_a: int, noeud_b: int, pression_imposee: float
    ) -> SourcePression:
        """Crée une source de pression en allouant son indice de branche."""
        indice = self._prochaine_branche
        self._prochaine_branche += 1
        source = SourcePression(
            noeud_a=noeud_a,
            noeud_b=noeud_b,
            pression_imposee=pression_imposee,
            indice_branche=indice,
        )
        self.elements.append(source)
        return source

    @property
    def nb_branches(self) -> int:
        """Nombre de débits de branche alloués."""
        return self._prochaine_branche - self.nb_noeuds

    def construire_solveur(self, **kwargs: float) -> SolveurReseau:
        """Construit le solveur Newton-Raphson pour les éléments collectés."""
        return SolveurReseau(
            nb_noeuds=self.nb_noeuds,
            nb_branches=self.nb_branches,
            pression_reference=self.pression_reference,
            elements=self.elements,
            **kwargs,  # type: ignore[arg-type]
        )
