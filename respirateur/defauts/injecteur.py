"""Injecteur de défauts temporel (§ 5.10, M8.2).

L'injecteur programme des défauts dans le temps de simulation : chaque défaut a
un instant de déclenchement et un profil de progression (brutal ou graduel). À
l'activation, l'instant de vérité est enregistré, permettant la mesure ultérieure
de la latence de détection (M8.7).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from respirateur.defauts.catalogue import Defaut


@dataclass
class DefautProgramme:
    """Un défaut programmé avec sa cible résolue au moment de l'activation."""

    defaut: Defaut
    resoudre_cible: Callable[[], Any]
    actif: bool = False


class InjecteurDefauts:
    """Programme, active et réinitialise des défauts au fil du temps (§ 5.10)."""

    def __init__(self) -> None:
        self._programmes: list[DefautProgramme] = []

    @property
    def programmes(self) -> list[DefautProgramme]:
        """Liste des défauts programmés."""
        return list(self._programmes)

    def programmer(
        self, defaut: Defaut, resoudre_cible: Callable[[], Any]
    ) -> None:
        """Programme un défaut ; sa cible est résolue paresseusement à l'activation."""
        self._programmes.append(
            DefautProgramme(defaut=defaut, resoudre_cible=resoudre_cible)
        )

    def activer(self, defaut: Defaut, t: float, cible: Any) -> None:
        """Active immédiatement un défaut sur une cible et enregistre l'instant."""
        defaut.appliquer(cible)
        defaut.marquer_declenchement(t)

    def avancer(self, t: float) -> list[Defaut]:
        """Active tout défaut programmé dont l'instant est atteint ; retourne la liste.

        Le profil de progression graduel est modélisé par une application répétée
        idempotente : ici l'application est faite une fois à l'instant de
        déclenchement (le caractère graduel est porté par le paramètre du défaut).
        """
        declenches: list[Defaut] = []
        for prog in self._programmes:
            if not prog.actif and t >= prog.defaut.instant_declenchement:
                cible = prog.resoudre_cible()
                prog.defaut.appliquer(cible)
                prog.defaut.marquer_declenchement(t)
                prog.actif = True
                declenches.append(prog.defaut)
        return declenches

    def reinitialiser(self) -> None:
        """Retire tous les défauts actifs et réarme l'injecteur."""
        for prog in self._programmes:
            if prog.actif:
                cible = prog.resoudre_cible()
                prog.defaut.retirer(cible)
                prog.actif = False

    def instants_verite(self) -> dict[str, float]:
        """Instants de vérité enregistrés par identifiant de défaut."""
        return {
            prog.defaut.identifiant: prog.defaut.instant_verite
            for prog in self._programmes
            if prog.defaut.instant_verite is not None
        }
