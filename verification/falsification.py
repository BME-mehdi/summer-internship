"""Falsification par recherche du pire cas (§ 5.10, M9.4/M9.5).

La falsification explore l'espace des paramètres et scénarios pour **minimiser
la robustesse STL** d'une exigence : elle cherche activement le pire cas, et si
possible une violation (robustesse < 0). Le résultat est rapporté dans les deux
cas : violation trouvée (analysée) ou pire cas sans violation (rapporté comme
marge résiduelle).

Deux optimiseurs sont disponibles :

* **CMA-ES** (`cma`) lorsqu'il est installé (groupe ``etudes``) — stratégie
  d'évolution recommandée par le plan ;
* un **recuit simulé** de repli, sans dépendance, sinon.

Le budget d'évaluations est **déclaré** et consigné dans le résultat (G9.2).
L'optimisation est déterministe pour une graine donnée (ADR-005).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

#: Disponibilité de CMA-ES (groupe etudes). Sinon repli recuit simulé.
try:  # pragma: no cover - dépend de l'environnement
    import cma  # type: ignore[import-not-found]

    CMA_DISPONIBLE = True
except ImportError:  # pragma: no cover
    CMA_DISPONIBLE = False


@dataclass(frozen=True)
class EspaceRecherche:
    """Bornes de l'espace de recherche : noms et intervalles des paramètres."""

    noms: tuple[str, ...]
    bornes_min: tuple[float, ...]
    bornes_max: tuple[float, ...]

    def clip(self, x: np.ndarray) -> np.ndarray:
        """Projette un vecteur dans les bornes."""
        return np.asarray(np.clip(x, self.bornes_min, self.bornes_max), dtype=float)

    def centre(self) -> np.ndarray:
        """Centre de l'espace (point de départ)."""
        milieu = (np.asarray(self.bornes_min) + np.asarray(self.bornes_max)) / 2.0
        return np.asarray(milieu, dtype=float)

    def echelle(self) -> np.ndarray:
        """Demi-étendue par dimension (pour l'échelle de recherche)."""
        demi = (np.asarray(self.bornes_max) - np.asarray(self.bornes_min)) / 2.0
        return np.asarray(demi, dtype=float)

    def vers_dict(self, x: np.ndarray) -> dict[str, float]:
        """Traduit un vecteur en dictionnaire nom → valeur."""
        return {nom: float(v) for nom, v in zip(self.noms, x, strict=False)}


@dataclass
class ResultatFalsification:
    """Résultat d'une falsification : pire cas trouvé et son statut."""

    identifiant_exigence: str
    optimiseur: str
    budget: int
    evaluations: int
    robustesse_min: float
    parametres_pire_cas: dict[str, float]
    violation_trouvee: bool

    def resume(self) -> str:
        """Résumé lisible : violation ou marge résiduelle."""
        if self.violation_trouvee:
            return (
                f"{self.identifiant_exigence} : VIOLATION trouvée "
                f"(robustesse={self.robustesse_min:.4g}) "
                f"au point {self.parametres_pire_cas} "
                f"[{self.optimiseur}, {self.evaluations}/{self.budget} éval.]"
            )
        return (
            f"{self.identifiant_exigence} : aucune violation ; "
            f"marge minimale={self.robustesse_min:.4g} "
            f"au pire cas {self.parametres_pire_cas} "
            f"[{self.optimiseur}, {self.evaluations}/{self.budget} éval.]"
        )


def _recuit_simule(
    objectif: Callable[[np.ndarray], float],
    espace: EspaceRecherche,
    budget: int,
    graine: int,
) -> tuple[float, np.ndarray, int]:
    """Recuit simulé de repli : minimise l'objectif dans les bornes."""
    rng = np.random.default_rng(graine)
    x = espace.centre()
    meilleur_x = x.copy()
    f = objectif(x)
    meilleur_f = f
    echelle = espace.echelle()
    evaluations = 1
    for k in range(budget - 1):
        temperature = max(1.0 - k / budget, 1e-3)
        candidat = espace.clip(x + rng.normal(0.0, 0.3, size=x.shape) * echelle * temperature)
        fc = objectif(candidat)
        evaluations += 1
        if fc < f or rng.random() < np.exp(-(fc - f) / (temperature + 1e-9)):
            x, f = candidat, fc
        if fc < meilleur_f:
            meilleur_f, meilleur_x = fc, candidat.copy()
    return meilleur_f, meilleur_x, evaluations


def _cma_es(
    objectif: Callable[[np.ndarray], float],
    espace: EspaceRecherche,
    budget: int,
    graine: int,
) -> tuple[float, np.ndarray, int]:  # pragma: no cover - exécuté seulement si cma installé
    """Optimisation CMA-ES dans les bornes de l'espace de recherche."""
    x0 = espace.centre()
    sigma0 = float(np.mean(espace.echelle())) / 2.0
    es = cma.CMAEvolutionStrategy(
        list(x0),
        sigma0,
        {
            "bounds": [list(espace.bornes_min), list(espace.bornes_max)],
            "maxfevals": budget,
            "seed": graine,
            "verbose": -9,
        },
    )
    evaluations = 0
    meilleur_f = float("inf")
    meilleur_x = x0
    while not es.stop() and evaluations < budget:
        solutions = es.ask()
        valeurs = [objectif(np.asarray(s)) for s in solutions]
        evaluations += len(solutions)
        es.tell(solutions, valeurs)
        if min(valeurs) < meilleur_f:
            meilleur_f = min(valeurs)
            meilleur_x = np.asarray(solutions[int(np.argmin(valeurs))])
    return meilleur_f, meilleur_x, evaluations


def falsifier(
    identifiant_exigence: str,
    robustesse_de: Callable[[dict[str, float]], float],
    espace: EspaceRecherche,
    budget: int = 200,
    graine: int = 0,
    forcer_repli: bool = False,
) -> ResultatFalsification:
    """Cherche le pire cas minimisant la robustesse d'une exigence.

    ``robustesse_de`` prend un dictionnaire de paramètres et retourne la
    robustesse STL. La falsification minimise cette valeur ; une robustesse
    négative est une **violation**.
    """
    def objectif(x: np.ndarray) -> float:
        return robustesse_de(espace.vers_dict(x))

    utiliser_cma = CMA_DISPONIBLE and not forcer_repli
    if utiliser_cma:  # pragma: no cover - dépend de l'environnement
        f_min, x_min, evals = _cma_es(objectif, espace, budget, graine)
        optimiseur = "CMA-ES"
    else:
        f_min, x_min, evals = _recuit_simule(objectif, espace, budget, graine)
        optimiseur = "recuit_simule"

    return ResultatFalsification(
        identifiant_exigence=identifiant_exigence,
        optimiseur=optimiseur,
        budget=budget,
        evaluations=evals,
        robustesse_min=float(f_min),
        parametres_pire_cas=espace.vers_dict(x_min),
        violation_trouvee=bool(f_min < 0.0),
    )
