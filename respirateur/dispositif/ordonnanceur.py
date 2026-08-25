"""Couche DÉCISION/infrastructure — ordonnanceur multi-cadence (§ 5.14, ADR-008, M5).

L'ordonnanceur pilote le simulateur à cadences fixes emboîtées (ADR-008) :

* **1 kHz** — pas physique du noyau (réseau + gaz) ;
* **100 Hz** — acquisition des capteurs et monitorage ;
* **60 Hz** — publication d'instantanés vers l'IHM ;
* **8 Hz** — évaluation des alarmes et journalisation lente.

Il **mesure la gigue** (écart entre l'instant théorique et l'instant réel de
déclenchement de chaque tâche) et anime un **chien de garde** simulé qui se
déclenche si un pas dépasse son budget temporel.

Le graphe § 5.2 autorise ``dispositif.ordonnanceur → reseau`` : l'ordonnanceur
pilote le simulateur, il n'est donc pas soumis à l'interdiction décision→vérité.
Le temps est **simulé** (déterministe, ADR-005) : aucune horloge murale n'est
lue dans le noyau.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np


class DebordementBudget(Exception):
    """Levée (chien de garde) lorsqu'un pas dépasse son budget temporel."""


@dataclass
class Cadence:
    """Une tâche périodique : fréquence, rappel, et statistiques de gigue."""

    nom: str
    frequence: float                         # Hz
    rappel: Callable[[float, int], None]
    _prochain_declenchement: float = field(default=0.0, init=False)
    _compteur: int = field(default=0, init=False)
    _gigues: list[float] = field(default_factory=list, init=False)

    @property
    def periode(self) -> float:
        """Période de la cadence (s)."""
        return 1.0 / self.frequence

    def gigue_max(self) -> float:
        """Gigue maximale observée (s)."""
        return max((abs(g) for g in self._gigues), default=0.0)

    def gigue_rms(self) -> float:
        """Gigue quadratique moyenne (s)."""
        if not self._gigues:
            return 0.0
        return float(np.sqrt(np.mean(np.square(self._gigues))))


@dataclass
class Ordonnanceur:
    """Ordonnanceur à temps simulé, multi-cadence, avec mesure de gigue.

    Le pas de base ``dt_base`` DOIT diviser toutes les périodes. À chaque pas de
    base, l'ordonnanceur déclenche les cadences dont l'instant théorique est
    atteint, mesure la gigue et surveille le budget par le chien de garde.
    """

    dt_base: float = 1.0e-3                   # s (1 kHz)
    budget_par_pas: float = float("inf")      # s — coût simulé max avant chien de garde
    _cadences: list[Cadence] = field(default_factory=list, init=False)
    _temps: float = field(default=0.0, init=False)
    _n_pas: int = field(default=0, init=False)
    watchdog_arme: bool = field(default=True)

    def ajouter_cadence(
        self, nom: str, frequence: float, rappel: Callable[[float, int], None]
    ) -> Cadence:
        """Enregistre une tâche périodique."""
        cadence = Cadence(nom=nom, frequence=frequence, rappel=rappel)
        self._cadences.append(cadence)
        return cadence

    @property
    def temps(self) -> float:
        """Temps simulé courant (s)."""
        return self._temps

    def executer(self, duree: float, cout_simule: float = 0.0) -> None:
        """Exécute l'ordonnanceur pendant ``duree`` (s) de temps simulé.

        ``cout_simule`` est le temps d'exécution simulé d'un pas de base ; s'il
        dépasse ``budget_par_pas`` et que le chien de garde est armé, une
        :class:`DebordementBudget` est levée (défaut d'ordonnancement).
        """
        n_pas = int(round(duree / self.dt_base))
        for _ in range(n_pas):
            if self.watchdog_arme and cout_simule > self.budget_par_pas:
                raise DebordementBudget(
                    f"Chien de garde : pas #{self._n_pas} coûte {cout_simule:.3e} s "
                    f"> budget {self.budget_par_pas:.3e} s."
                )
            for cadence in self._cadences:
                if self._temps + 1e-12 >= cadence._prochain_declenchement:  # noqa: SLF001
                    gigue = self._temps - cadence._prochain_declenchement  # noqa: SLF001
                    cadence._gigues.append(gigue)  # noqa: SLF001
                    cadence.rappel(self._temps, cadence._compteur)  # noqa: SLF001
                    cadence._compteur += 1  # noqa: SLF001
                    cadence._prochain_declenchement += cadence.periode  # noqa: SLF001
            self._temps += self.dt_base
            self._n_pas += 1

    def rapport_gigue(self) -> dict[str, dict[str, float]]:
        """Rapport de gigue par cadence : max et RMS (s)."""
        return {
            c.nom: {
                "gigue_max": c.gigue_max(),
                "gigue_rms": c.gigue_rms(),
                "declenchements": float(c._compteur),  # noqa: SLF001
            }
            for c in self._cadences
        }
