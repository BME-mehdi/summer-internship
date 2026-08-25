"""Commande du temps de simulation (§ 5, M6.5).

Fournit le contrôle interactif du temps, **sans écran** (logique testable) :

* **pause** / reprise ;
* **pas unique** (un pas de base) ;
* **pas d'un cycle** respiratoire complet ;
* **défilement arrière** dans le tampon circulaire (restitution exacte, G6.4).

Le module ne pilote pas directement le noyau : il expose un état de commande que
la boucle du noyau (ou l'ordonnanceur) consulte, et un curseur de relecture
adossé au :class:`TamponCirculaire`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from respirateur.enregistrement.tampon import Echantillon, TamponCirculaire


class ModeTemps(Enum):
    """Mode courant de la commande de temps."""

    EN_MARCHE = "en_marche"
    EN_PAUSE = "en_pause"


@dataclass
class CommandeTemps:
    """État de commande du temps consulté par la boucle du noyau."""

    mode: ModeTemps = ModeTemps.EN_MARCHE
    _pas_unique_arme: bool = field(default=False, init=False)
    _pas_restants_cycle: int = field(default=0, init=False)

    def pause(self) -> None:
        """Met la simulation en pause."""
        self.mode = ModeTemps.EN_PAUSE

    def reprendre(self) -> None:
        """Reprend la simulation en marche continue."""
        self.mode = ModeTemps.EN_MARCHE
        self._pas_unique_arme = False
        self._pas_restants_cycle = 0

    def pas_unique(self) -> None:
        """Arme l'exécution d'un unique pas de base (reste en pause ensuite)."""
        self.mode = ModeTemps.EN_PAUSE
        self._pas_unique_arme = True

    def pas_cycle(self, pas_par_cycle: int) -> None:
        """Arme l'exécution d'un cycle respiratoire complet, puis pause."""
        if pas_par_cycle <= 0:
            raise ValueError("pas_par_cycle doit être strictement positif.")
        self.mode = ModeTemps.EN_PAUSE
        self._pas_restants_cycle = pas_par_cycle

    def doit_avancer(self) -> bool:
        """Consulté à chaque pas : True si le noyau doit exécuter ce pas.

        Consomme les jetons « pas unique » / « pas de cycle ». En marche
        continue, renvoie toujours True.
        """
        if self.mode is ModeTemps.EN_MARCHE:
            return True
        if self._pas_unique_arme:
            self._pas_unique_arme = False
            return True
        if self._pas_restants_cycle > 0:
            self._pas_restants_cycle -= 1
            return True
        return False


@dataclass
class CurseurRelecture:
    """Curseur de défilement arrière dans un tampon circulaire (G6.4)."""

    tampon: TamponCirculaire
    _decalage: int = field(default=0, init=False)

    def reculer(self, n: int = 1) -> Echantillon:
        """Recule le curseur de ``n`` échantillons et retourne l'échantillon visé."""
        self._decalage = min(self._decalage + n, max(len(self.tampon) - 1, 0))
        return self.tampon.a_rebours(self._decalage)

    def avancer(self, n: int = 1) -> Echantillon:
        """Avance le curseur (vers le présent) de ``n`` échantillons."""
        self._decalage = max(self._decalage - n, 0)
        return self.tampon.a_rebours(self._decalage)

    def au_present(self) -> None:
        """Ramène le curseur sur le dernier échantillon (le présent)."""
        self._decalage = 0

    def courant(self) -> Echantillon:
        """Échantillon actuellement pointé par le curseur."""
        return self.tampon.a_rebours(self._decalage)

    @property
    def decalage(self) -> int:
        """Position du curseur (0 = présent, croissant vers le passé)."""
        return self._decalage
