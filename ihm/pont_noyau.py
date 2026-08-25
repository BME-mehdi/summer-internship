"""Pont noyau ↔ IHM — publication d'instantanés immuables (§ 5.14, M6.1).

Le noyau s'exécute dans un fil dédié et publie des **instantanés immuables** à
60 Hz ; l'IHM pousse ses commandes dans une file. Contraintes impératives
(M6.1) :

* l'IHM **NE DOIT PAS** détenir de référence mutable vers l'état du noyau ;
* l'IHM **NE DOIT PAS** pouvoir bloquer le noyau.

La double contrainte est satisfaite par :

* des instantanés :class:`Instantane` **gelés** (``frozen`` + tuples) — l'IHM ne
  peut rien y muter ;
* une publication par **échange de référence atomique** protégé d'un verrou
  court côté noyau ; l'IHM lit la dernière référence sans jamais bloquer le
  noyau (le verrou n'est jamais tenu pendant un calcul) ;
* une **file de commandes** bornée et non bloquante : si l'IHM sature la file,
  ses commandes sont rejetées plutôt que de bloquer le noyau.

Ce module ne lance pas Qt : il est entièrement testable en threads Python purs.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Instantane:
    """Photographie immuable de l'état publié par le noyau à un instant."""

    numero: int
    temps: float
    grandeurs: tuple[tuple[str, float], ...]

    @classmethod
    def depuis(cls, numero: int, temps: float, grandeurs: dict[str, float]) -> Instantane:
        """Construit un instantané gelé depuis un dictionnaire de grandeurs."""
        return cls(numero=numero, temps=temps, grandeurs=tuple(sorted(grandeurs.items())))

    def valeur(self, nom: str) -> float:
        """Valeur d'une grandeur de l'instantané."""
        for cle, val in self.grandeurs:
            if cle == nom:
                return val
        raise KeyError(nom)

    def en_dict(self) -> dict[str, float]:
        """Copie mutable des grandeurs (l'instantané reste inchangé)."""
        return dict(self.grandeurs)


@dataclass(frozen=True)
class Commande:
    """Commande poussée par l'IHM vers le noyau (ex. changer un réglage)."""

    nom: str
    arguments: tuple[tuple[str, Any], ...] = ()


@dataclass
class PontNoyau:
    """Canal thread-safe entre le noyau (producteur) et l'IHM (consommateur)."""

    taille_file_commandes: int = 256
    _instantane: Instantane | None = field(default=None, init=False)
    _verrou: threading.Lock = field(default_factory=threading.Lock, init=False)
    _numero: int = field(default=0, init=False)
    _commandes: queue.Queue[Commande] = field(init=False)

    def __post_init__(self) -> None:
        self._commandes = queue.Queue(maxsize=self.taille_file_commandes)

    # -- Côté noyau (producteur) ---------------------------------------
    def publier(self, temps: float, grandeurs: dict[str, float]) -> Instantane:
        """Publie un nouvel instantané immuable (appelé par le fil du noyau)."""
        with self._verrou:
            self._numero += 1
            instantane = Instantane.depuis(self._numero, temps, grandeurs)
            self._instantane = instantane
        return instantane

    def drainer_commandes(self) -> list[Commande]:
        """Récupère sans bloquer toutes les commandes en attente (côté noyau)."""
        commandes: list[Commande] = []
        while True:
            try:
                commandes.append(self._commandes.get_nowait())
            except queue.Empty:
                break
        return commandes

    # -- Côté IHM (consommateur) ---------------------------------------
    def dernier_instantane(self) -> Instantane | None:
        """Lit le dernier instantané publié (référence immuable, non bloquant)."""
        with self._verrou:
            return self._instantane

    def pousser_commande(self, commande: Commande) -> bool:
        """Pousse une commande sans bloquer. Retourne False si la file est pleine.

        Le rejet en cas de saturation garantit que l'IHM ne peut jamais bloquer
        le noyau (M6.1).
        """
        try:
            self._commandes.put_nowait(commande)
            return True
        except queue.Full:
            return False


@dataclass
class FilNoyau:
    """Fil dédié exécutant une fonction de pas de noyau et publiant à 60 Hz.

    ``pas`` est appelé avec ``(pont, temps)`` et retourne les grandeurs à
    publier ; il applique aussi les commandes drainées. Le fil s'arrête
    proprement sur :meth:`arreter`.

    ``facteur_temps_reel`` cadence la boucle sur l'horloge murale : ``1.0``
    exécute la simulation en temps réel (indispensable pour une IHM vivante),
    ``0.0`` la fait défiler aussi vite que possible (mode calcul, tests).
    """

    pont: PontNoyau
    pas: Callable[[PontNoyau, float], dict[str, float]]
    dt: float = 1.0e-3
    periode_publication: float = 1.0 / 60.0
    facteur_temps_reel: float = 0.0
    _fil: threading.Thread | None = field(default=None, init=False)
    _arret: threading.Event = field(default_factory=threading.Event, init=False)

    def demarrer(self, duree: float) -> None:
        """Démarre le fil du noyau pour ``duree`` secondes de temps simulé."""
        self._arret.clear()
        self._fil = threading.Thread(target=self._boucle, args=(duree,), daemon=True)
        self._fil.start()

    def _boucle(self, duree: float) -> None:
        t = 0.0
        prochaine_publication = 0.0
        n_pas = int(round(duree / self.dt))
        debut = time.perf_counter()
        for i in range(n_pas):
            if self._arret.is_set():
                break
            grandeurs = self.pas(self.pont, t)
            if t + 1e-12 >= prochaine_publication:
                self.pont.publier(t, grandeurs)
                prochaine_publication += self.periode_publication
            t += self.dt
            if self.facteur_temps_reel > 0.0:
                # Cadence sur l'horloge murale : l'échéance du pas i est
                # calculée depuis le début (pas d'accumulation d'erreur).
                echeance = debut + (i + 1) * self.dt / self.facteur_temps_reel
                retard = echeance - time.perf_counter()
                if retard > 0.0:
                    self._arret.wait(retard)

    def arreter(self) -> None:
        """Demande l'arrêt du fil et attend sa terminaison."""
        self._arret.set()
        if self._fil is not None:
            self._fil.join(timeout=5.0)
