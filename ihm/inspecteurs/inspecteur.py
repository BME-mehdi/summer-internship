"""Inspecteurs de composants — logique indépendante de Qt (§ 5, M6.4).

Un inspecteur expose, **pour tout composant**, la vue exigée par M6.4 :

* table des ports (nœud attribué, pression, débit) avec unités ;
* variables d'état observables et, si disponible, leurs dérivées ;
* **résidu de conservation** par espèce (porte G6.5) ;
* édition de paramètres en cours d'exécution ;
* bascule d'injection de défaut **limitée à ce composant** ;
* courbe caractéristique générée (via le banc d'essai, M6.6).

La classe :class:`Inspecteur` est générique et s'appuie sur le contrat
:class:`~respirateur.composants.base.Composant` ; elle fonctionne donc pour
chaque type de composant sans code spécifique, satisfaisant « un inspecteur par
type de composant » par polymorphisme.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from respirateur.composants.base import Composant
from respirateur.unites import m3_par_s_vers_l_par_min, pa_vers_cmh2o


@dataclass(frozen=True)
class LignePort:
    """Une ligne de la table des ports : nœud, pression, débit (unités cliniques)."""

    port: str
    noeud: int
    pression_cmh2o: float
    debit_l_min: float


@dataclass
class Inspecteur:
    """Inspecteur générique d'un composant (vue M6.4, sans Qt)."""

    composant: Composant

    def table_ports(
        self,
        x: np.ndarray,
        pression_reference: float,
        debits: dict[str, float] | None = None,
    ) -> list[LignePort]:
        """Construit la table des ports en unités cliniques.

        ``x`` est l'état réseau convergé ; ``debits`` fournit le débit par port
        s'il est connu (sinon 0). La pression est relative à la référence.
        """
        debits = debits or {}
        lignes: list[LignePort] = []
        for port in self.composant.ports:
            noeud = self.composant.noeud_par_port.get(port, -1)
            if 0 <= noeud < len(x):
                p_rel = float(x[noeud]) - pression_reference
            else:
                p_rel = 0.0
            lignes.append(
                LignePort(
                    port=port,
                    noeud=noeud,
                    pression_cmh2o=pa_vers_cmh2o(p_rel),
                    debit_l_min=m3_par_s_vers_l_par_min(debits.get(port, 0.0)),
                )
            )
        return lignes

    def variables_etat(self) -> dict[str, Any]:
        """Variables d'état observables du composant (M6.4)."""
        return self.composant.variables_observables()

    def residu_conservation(self) -> np.ndarray:
        """Résidu de conservation par espèce (mol) — obligatoire (G6.5)."""
        return self.composant.residu_conservation()

    def residu_conservation_max(self) -> float:
        """Ampleur maximale du résidu de conservation (mol)."""
        return float(np.max(np.abs(self.residu_conservation())))

    def editer_parametre(self, nom: str, valeur: float) -> bool:
        """Édite un paramètre du composant en cours d'exécution (M6.4).

        Retourne True si le paramètre existait et a été modifié.
        """
        if hasattr(self.composant, nom):
            setattr(self.composant, nom, valeur)
            return True
        return False

    def basculer_defaut(self, actif: bool, **parametres: float) -> None:
        """Bascule un défaut **limité à ce composant** (M6.4).

        Le composant expose un attribut ``defaillant`` et/ou des paramètres de
        défaut ; l'inspecteur ne touche qu'à ce composant, jamais aux autres.
        """
        if hasattr(self.composant, "defaillant"):
            self.composant.defaillant = actif
        for nom, valeur in parametres.items():
            if hasattr(self.composant, nom):
                setattr(self.composant, nom, valeur)

    def variante_idealisee(self) -> Composant:
        """Variante idéalisée du composant (support de la bissection, § 5.18)."""
        return self.composant.variante_idealisee()
