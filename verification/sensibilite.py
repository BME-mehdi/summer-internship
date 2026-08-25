"""Analyse de sensibilité : Monte-Carlo, Sobol, surrogat gaussien (§ 5.10, M11.4).

Trois briques, sans dépendance externe lourde (ni SALib ni scikit-learn, absents
de l'environnement) :

1. **Propagation Monte-Carlo** de l'incertitude des paramètres vers une sortie,
   avec **bande de confiance** (percentiles) — jamais d'estimation ponctuelle
   seule (G11.1/G11.2).
2. **Indices de Sobol** (premier ordre `S_i` et total `S_Ti`) par l'estimateur de
   Saltelli, hiérarchisant les paramètres qui gouvernent une sortie (G11.3).
3. **Surrogat par processus gaussien** (noyau RBF, régression exacte) pour
   remplacer un modèle coûteux et rendre l'analyse abordable (M11.4).

Déterminisme par graine garanti (ADR-005).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Parametre:
    """Un paramètre incertain : nom et bornes uniformes [min, max]."""

    nom: str
    minimum: float
    maximum: float

    def echantillonner(self, u: np.ndarray) -> np.ndarray:
        """Transforme des tirages uniformes [0,1] en valeurs du paramètre."""
        return self.minimum + u * (self.maximum - self.minimum)


@dataclass(frozen=True)
class ResultatMonteCarlo:
    """Résultat d'une propagation Monte-Carlo, avec bande de confiance."""

    echantillons: np.ndarray
    moyenne: float
    ecart_type: float
    ic_bas: float                # percentile 2,5 %
    ic_haut: float               # percentile 97,5 %

    def intervalle_confiance(self) -> tuple[float, float]:
        """Bande de confiance à 95 % (percentiles 2,5 % et 97,5 %)."""
        return self.ic_bas, self.ic_haut


def propager_monte_carlo(
    fonction: Callable[[dict[str, float]], float],
    parametres: Sequence[Parametre],
    n: int = 512,
    graine: int = 0,
) -> ResultatMonteCarlo:
    """Propage l'incertitude des paramètres vers la sortie par Monte-Carlo.

    Retourne la distribution complète et sa bande de confiance à 95 %.
    """
    rng = np.random.default_rng(graine)
    u = rng.random((n, len(parametres)))
    sorties = np.empty(n)
    for i in range(n):
        point = {p.nom: float(parametres[j].echantillonner(u[i, j]))
                 for j, p in enumerate(parametres)}
        sorties[i] = fonction(point)
    return ResultatMonteCarlo(
        echantillons=sorties,
        moyenne=float(np.mean(sorties)),
        ecart_type=float(np.std(sorties, ddof=1)),
        ic_bas=float(np.percentile(sorties, 2.5)),
        ic_haut=float(np.percentile(sorties, 97.5)),
    )


@dataclass(frozen=True)
class IndicesSobol:
    """Indices de Sobol par paramètre : premier ordre et total."""

    noms: tuple[str, ...]
    premier_ordre: dict[str, float]
    total: dict[str, float]

    def classement_total(self) -> list[tuple[str, float]]:
        """Paramètres triés par indice total décroissant (les plus influents d'abord)."""
        return sorted(self.total.items(), key=lambda kv: kv[1], reverse=True)


def indices_sobol(
    fonction: Callable[[dict[str, float]], float],
    parametres: Sequence[Parametre],
    n: int = 256,
    graine: int = 0,
) -> IndicesSobol:
    """Estime les indices de Sobol S_i et S_Ti par la méthode de Saltelli.

    Deux matrices indépendantes A et B sont tirées ; pour chaque paramètre i, une
    matrice AB_i reprend A avec la colonne i issue de B. Les estimateurs de
    Jansen/Saltelli fournissent S_i (premier ordre) et S_Ti (total).
    """
    d = len(parametres)
    rng = np.random.default_rng(graine)
    ua = rng.random((n, d))
    ub = rng.random((n, d))

    def evaluer(u: np.ndarray) -> np.ndarray:
        y = np.empty(u.shape[0])
        for i in range(u.shape[0]):
            point = {p.nom: float(parametres[j].echantillonner(u[i, j]))
                     for j, p in enumerate(parametres)}
            y[i] = fonction(point)
        return y

    ya = evaluer(ua)
    yb = evaluer(ub)
    var_totale = float(np.var(np.concatenate([ya, yb]), ddof=1))

    premier: dict[str, float] = {}
    total: dict[str, float] = {}
    if var_totale <= 1e-30:
        # Sortie constante : sensibilités nulles, bien définies.
        for p in parametres:
            premier[p.nom] = 0.0
            total[p.nom] = 0.0
        return IndicesSobol(tuple(p.nom for p in parametres), premier, total)

    for i, p in enumerate(parametres):
        uab = ua.copy()
        uab[:, i] = ub[:, i]
        yab = evaluer(uab)
        # Estimateur premier ordre (Saltelli 2010).
        s_i = float(np.mean(yb * (yab - ya)) / var_totale)
        # Estimateur total (Jansen).
        s_ti = float(0.5 * np.mean((ya - yab) ** 2) / var_totale)
        premier[p.nom] = max(s_i, 0.0)
        total[p.nom] = max(s_ti, 0.0)
    return IndicesSobol(tuple(p.nom for p in parametres), premier, total)


@dataclass
class SurrogatProcessusGaussien:
    """Surrogat par processus gaussien à noyau RBF (régression exacte).

    ``y ~ GP(0, k)`` avec ``k(x,x') = σ_f²·exp(−‖x−x'‖²/(2ℓ²))`` et bruit ``σ_n²``.
    Les entrées sont normalisées par leurs bornes. La prédiction fournit moyenne
    **et écart-type** (l'incertitude du surrogat lui-même), sans dépendance externe.
    """

    parametres: Sequence[Parametre]
    longueur: float = 0.3
    variance_signal: float = 1.0
    bruit: float = 1e-6
    _x: np.ndarray = None  # type: ignore[assignment]
    _alpha: np.ndarray = None  # type: ignore[assignment]
    _l_chol: np.ndarray = None  # type: ignore[assignment]
    _y_moyenne: float = 0.0

    def _normaliser(self, points: np.ndarray) -> np.ndarray:
        bornes_min = np.array([p.minimum for p in self.parametres])
        bornes_max = np.array([p.maximum for p in self.parametres])
        etendue = np.where(bornes_max > bornes_min, bornes_max - bornes_min, 1.0)
        return np.asarray((points - bornes_min) / etendue, dtype=float)

    def _noyau(self, xa: np.ndarray, xb: np.ndarray) -> np.ndarray:
        d2 = (
            np.sum(xa**2, axis=1)[:, None]
            + np.sum(xb**2, axis=1)[None, :]
            - 2.0 * xa @ xb.T
        )
        d2 = np.maximum(d2, 0.0)
        noyau = self.variance_signal * np.exp(-d2 / (2.0 * self.longueur**2))
        return np.asarray(noyau, dtype=float)

    def ajuster(self, points: np.ndarray, valeurs: np.ndarray) -> SurrogatProcessusGaussien:
        """Entraîne le GP sur un plan d'expérience (points × valeurs)."""
        x = self._normaliser(np.asarray(points, dtype=float))
        y = np.asarray(valeurs, dtype=float)
        self._y_moyenne = float(np.mean(y))
        yc = y - self._y_moyenne
        k = self._noyau(x, x) + self.bruit * np.eye(len(x))
        self._l_chol = np.linalg.cholesky(k)
        self._alpha = np.linalg.solve(
            self._l_chol.T, np.linalg.solve(self._l_chol, yc)
        )
        self._x = x
        return self

    def predire(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Prédit moyenne et écart-type du GP aux points demandés."""
        xs = self._normaliser(np.atleast_2d(np.asarray(points, dtype=float)))
        k_s = self._noyau(xs, self._x)
        moyenne = k_s @ self._alpha + self._y_moyenne
        v = np.linalg.solve(self._l_chol, k_s.T)
        var = self.variance_signal - np.sum(v**2, axis=0)
        ecart = np.sqrt(np.maximum(var, 0.0))
        return moyenne, ecart

    def predire_scalaire(self, point: dict[str, float]) -> float:
        """Prédit la moyenne pour un point donné en dictionnaire (usage Sobol)."""
        vecteur = np.array([[point[p.nom] for p in self.parametres]])
        moyenne, _ = self.predire(vecteur)
        return float(moyenne[0])
