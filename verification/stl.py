"""Logique temporelle de signaux (STL) à sémantique de robustesse (§ 5.10, M9.1).

Module **autonome** de Signal Temporal Logic. Chaque formule s'évalue non pas en
un simple verdict booléen mais en une **robustesse** réelle signée : la marge par
laquelle la trace satisfait (valeur positive) ou viole (valeur négative) la
spécification. Cette robustesse est l'objectif que la falsification (M9.4)
cherche à **minimiser** pour découvrir le pire cas.

Une :class:`Trace` associe des noms de signaux à des tableaux de valeurs
échantillonnés sur une base de temps commune. Les formules sont des objets
composables : prédicats, opérateurs booléens (¬, ∧, ∨) et opérateurs temporels
(``toujours``, ``finalement``, ``jusqu_a``), chacun optionnellement borné par un
intervalle temporel ``[a, b]``.

Convention de robustesse (Fainekos & Pappas) :
* prédicat ``signal ≥ seuil`` → robustesse ``valeur − seuil`` ;
* ¬φ → ``−ρ(φ)`` ; φ∧ψ → ``min`` ; φ∨ψ → ``max`` ;
* ``toujours`` → ``min`` sur la fenêtre ; ``finalement`` → ``max`` ;
* ``jusqu_a`` → sémantique standard par sup/min.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Trace:
    """Trace de signaux échantillonnés sur une base de temps commune."""

    temps: np.ndarray                       # (N,) croissant
    signaux: dict[str, np.ndarray]          # nom → (N,)

    def __post_init__(self) -> None:
        n = self.temps.shape[0]
        for nom, valeurs in self.signaux.items():
            if valeurs.shape[0] != n:
                raise ValueError(
                    f"Signal {nom!r} de longueur {valeurs.shape[0]} ≠ {n} (temps)."
                )

    def signal(self, nom: str) -> np.ndarray:
        """Retourne le tableau de valeurs d'un signal nommé."""
        return self.signaux[nom]

    def __len__(self) -> int:
        return int(self.temps.shape[0])


class Formule(ABC):
    """Formule STL évaluable en robustesse point par point."""

    @abstractmethod
    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        """Robustesse à chaque instant de la trace (tableau (N,))."""

    def robustesse(self, trace: Trace) -> float:
        """Robustesse de la trace à son instant initial (marge globale)."""
        return float(self.robustesse_trace(trace)[0])

    def satisfaite(self, trace: Trace) -> bool:
        """Vrai si la robustesse initiale est positive ou nulle."""
        return self.robustesse(trace) >= 0.0


@dataclass(frozen=True)
class Predicat(Formule):
    """Prédicat ``f(signaux) ⋈ 0`` réduit à ``expr(trace) ≥ 0``.

    ``expr`` reçoit la trace et retourne un tableau (N,) dont le signe encode la
    satisfaction : positif = satisfait, sa valeur = marge de robustesse.
    """

    nom: str
    expr: Callable[[Trace], np.ndarray]

    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        return np.asarray(self.expr(trace), dtype=float)


def signal_sup_seuil(nom_signal: str, seuil: float) -> Predicat:
    """Prédicat ``signal ≥ seuil`` → robustesse ``signal − seuil``."""
    return Predicat(
        nom=f"{nom_signal}>={seuil}",
        expr=lambda tr: tr.signal(nom_signal) - seuil,
    )


def signal_inf_seuil(nom_signal: str, seuil: float) -> Predicat:
    """Prédicat ``signal ≤ seuil`` → robustesse ``seuil − signal``."""
    return Predicat(
        nom=f"{nom_signal}<={seuil}",
        expr=lambda tr: seuil - tr.signal(nom_signal),
    )


def ecart_borne(nom_signal: str, cible: float, tolerance: float) -> Predicat:
    """Prédicat ``|signal − cible| ≤ tolerance`` → robustesse signée.

    Robustesse = ``tolerance − |signal − cible|`` : positive dans la bande.
    """
    return Predicat(
        nom=f"|{nom_signal}-{cible}|<={tolerance}",
        expr=lambda tr: tolerance - np.abs(tr.signal(nom_signal) - cible),
    )


@dataclass(frozen=True)
class Negation(Formule):
    """¬φ → robustesse ``−ρ(φ)``."""

    phi: Formule

    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        return -self.phi.robustesse_trace(trace)


@dataclass(frozen=True)
class Conjonction(Formule):
    """φ ∧ ψ → robustesse ``min`` point par point."""

    phi: Formule
    psi: Formule

    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        return np.asarray(
            np.minimum(
                self.phi.robustesse_trace(trace), self.psi.robustesse_trace(trace)
            ),
            dtype=float,
        )


@dataclass(frozen=True)
class Disjonction(Formule):
    """φ ∨ ψ → robustesse ``max`` point par point."""

    phi: Formule
    psi: Formule

    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        return np.asarray(
            np.maximum(
                self.phi.robustesse_trace(trace), self.psi.robustesse_trace(trace)
            ),
            dtype=float,
        )


def _indices_fenetre(
    temps: np.ndarray, i: int, intervalle: tuple[float, float] | None
) -> tuple[int, int]:
    """Retourne (début, fin exclusif) des indices dans [t_i+a, t_i+b]."""
    n = temps.shape[0]
    if intervalle is None:
        return i, n
    a, b = intervalle
    t0 = temps[i]
    debut = i
    while debut < n and temps[debut] < t0 + a:
        debut += 1
    fin = debut
    while fin < n and temps[fin] <= t0 + b:
        fin += 1
    return debut, fin


@dataclass(frozen=True)
class Toujours(Formule):
    """□φ (globalement) → robustesse ``min`` sur la fenêtre future bornée."""

    phi: Formule
    intervalle: tuple[float, float] | None = None

    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        rho = self.phi.robustesse_trace(trace)
        n = len(trace)
        out = np.full(n, np.inf)
        for i in range(n):
            debut, fin = _indices_fenetre(trace.temps, i, self.intervalle)
            out[i] = np.min(rho[debut:fin]) if fin > debut else -np.inf
        return out


@dataclass(frozen=True)
class Finalement(Formule):
    """◇φ (finalement) → robustesse ``max`` sur la fenêtre future bornée."""

    phi: Formule
    intervalle: tuple[float, float] | None = None

    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        rho = self.phi.robustesse_trace(trace)
        n = len(trace)
        out = np.full(n, -np.inf)
        for i in range(n):
            debut, fin = _indices_fenetre(trace.temps, i, self.intervalle)
            out[i] = np.max(rho[debut:fin]) if fin > debut else -np.inf
        return out


@dataclass(frozen=True)
class JusquA(Formule):
    """φ U ψ (jusqu'à) → sémantique de robustesse standard par sup/min."""

    phi: Formule
    psi: Formule
    intervalle: tuple[float, float] | None = None

    def robustesse_trace(self, trace: Trace) -> np.ndarray:
        rho_phi = self.phi.robustesse_trace(trace)
        rho_psi = self.psi.robustesse_trace(trace)
        n = len(trace)
        out = np.full(n, -np.inf)
        for i in range(n):
            debut, fin = _indices_fenetre(trace.temps, i, self.intervalle)
            meilleur = -np.inf
            for j in range(debut, fin):
                # min(ρ(ψ)(j), min_{i≤k≤j} ρ(φ)(k))
                phi_min = np.min(rho_phi[i : j + 1]) if j >= i else np.inf
                meilleur = max(meilleur, min(rho_psi[j], phi_min))
            out[i] = meilleur
        return out
