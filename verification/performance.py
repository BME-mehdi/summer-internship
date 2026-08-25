"""Mesure reproductible du débit du solveur — EX-PERF-03 (niveau doctoral).

L'exigence EX-PERF-03 impose au moins 1000 pas de 1 ms par seconde de temps CPU,
sans écran, sur le cas de référence. Une telle affirmation ne vaut que si elle est
**mesurée par un script versionné**, et non consignée à la main dans un journal :
c'est l'objet de ce module.

Précautions méthodologiques (faute de quoi le chiffre publié ne signifie rien) :

* **temps CPU** (``time.process_time``) et non temps mural, afin que la mesure ne
  dépende pas de la charge de la machine ; le temps mural est rapporté à côté
  pour rendre visible tout écart (préemption, gel) ;
* **BLAS contraint à un fil** — recommandé par ADR-005 ; le module vérifie et
  **rapporte** l'état des variables d'environnement au lieu de le supposer ;
* **répétitions** avec médiane et écart, jamais une mesure unique : un unique
  chronométrage n'est pas un résultat ;
* **phase de chauffe** écartée du calcul (première factorisation LU, caches,
  compilation JIT éventuelle) ;
* **comptage des factorisations** LU : le débit n'est crédible que si la
  factorisation est effectivement réutilisée (porte G2.7).

Toutes les grandeurs de temps sont en secondes ; les débits en pas·s⁻¹.
"""

from __future__ import annotations

import os
import platform
import statistics
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from respirateur.dispositif.modes import PhaseCycle
from respirateur.physio.poumon import PoumonRC
from respirateur.reseau.elements import MASSE, Capacite, Resistance, SourceDebit
from respirateur.reseau.solveur import SolveurReseau
from respirateur.simulateur import ReglagesVentilation, SimulateurVentilation
from respirateur.unites import cmh2o_vers_pa, l_par_min_vers_m3_par_s, ml_vers_m3

#: Variables d'environnement qui contraignent les bibliothèques BLAS à un fil.
VARIABLES_BLAS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)

#: Seuil de l'exigence EX-PERF-03 (pas de 1 ms par seconde de temps CPU).
SEUIL_EX_PERF_03 = 1000.0


@dataclass(frozen=True)
class EnvironnementMesure:
    """Contexte d'exécution accompagnant toute mesure de performance.

    Publier un débit sans son contexte le rend inexploitable : la même mesure sur
    une autre machine, ou avec un BLAS multifil, n'est pas comparable.
    """

    python: str
    plateforme: str
    processeur: str
    numpy: str
    blas_monofil: bool
    variables_blas: tuple[tuple[str, str], ...]

    @classmethod
    def capturer(cls) -> EnvironnementMesure:
        """Photographie l'environnement d'exécution courant."""
        variables = tuple(
            (nom, os.environ.get(nom, "(non défini)")) for nom in VARIABLES_BLAS
        )
        monofil = all(os.environ.get(nom) == "1" for nom in VARIABLES_BLAS[:3])
        return cls(
            python=sys.version.split()[0],
            plateforme=platform.platform(),
            processeur=platform.processor() or platform.machine(),
            numpy=np.__version__,
            blas_monofil=monofil,
            variables_blas=variables,
        )

    def rapport(self) -> str:
        """Description textuelle du contexte de mesure."""
        etat = "oui" if self.blas_monofil else "NON (mesure non conforme ADR-005)"
        lignes = [
            f"Python {self.python} · numpy {self.numpy}",
            f"Plateforme : {self.plateforme}",
            f"Processeur : {self.processeur}",
            f"BLAS monofil : {etat}",
        ]
        return "\n".join(lignes)


@dataclass(frozen=True)
class MesurePerformance:
    """Résultat d'une campagne de mesure de débit, avec dispersion."""

    cas: str
    nb_pas: int
    nb_noeuds: int
    debits: tuple[float, ...]          # pas·s⁻¹ (temps CPU), une par répétition
    debits_muraux: tuple[float, ...]   # pas·s⁻¹ (temps mural)
    nb_factorisations: int
    environnement: EnvironnementMesure

    @property
    def debit_median(self) -> float:
        """Débit médian en pas par seconde de temps **CPU**."""
        return statistics.median(self.debits)

    @property
    def debit_min(self) -> float:
        """Débit le plus défavorable observé (le seul honnête pour conclure)."""
        return min(self.debits)

    @property
    def dispersion_relative(self) -> float:
        """Étendue relative `(max − min)/médiane` — mesure la fiabilité du chiffre."""
        if self.debit_median == 0.0:
            return float("inf")
        return (max(self.debits) - min(self.debits)) / self.debit_median

    @property
    def facteur_temps_reel(self) -> float:
        """Rapport au temps réel pour des pas de 1 ms (débit / 1000)."""
        return self.debit_median / 1000.0

    @property
    def satisfait_ex_perf_03(self) -> bool:
        """Vrai si **le pire** débit observé dépasse le seuil de l'exigence.

        On conclut sur le minimum, non sur la médiane : une exigence de débit
        soutenu qui ne tiendrait qu'en moyenne ne serait pas satisfaite.
        """
        return self.debit_min >= SEUIL_EX_PERF_03

    def rapport(self) -> str:
        """Ligne de synthèse pour le journal de performance."""
        return (
            f"{self.cas:<44} {self.nb_noeuds:>4} {self.nb_pas:>8} "
            f"{self.debit_median:>12.0f} {self.debit_min:>12.0f} "
            f"{self.facteur_temps_reel:>9.1f}× {self.nb_factorisations:>7} "
            f"{'OK' if self.satisfait_ex_perf_03 else 'ÉCHEC':>7}"
        )


def mesurer(
    cas: str,
    boucle: Callable[[int], int],
    nb_pas: int,
    nb_noeuds: int,
    factorisations: Callable[[], int],
    repetitions: int = 5,
    chauffe: int = 1,
) -> MesurePerformance:
    """Chronomètre ``boucle`` sur ``nb_pas`` pas, ``repetitions`` fois.

    ``boucle`` reçoit le nombre de pas et retourne le nombre de pas réellement
    exécutés (contrôle anti-optimisation). Les ``chauffe`` premières exécutions
    sont écartées.
    """
    for _ in range(chauffe):
        boucle(nb_pas)

    debits: list[float] = []
    muraux: list[float] = []
    for _ in range(repetitions):
        t_cpu = time.process_time()
        t_mur = time.perf_counter()
        effectues = boucle(nb_pas)
        duree_cpu = time.process_time() - t_cpu
        duree_mur = time.perf_counter() - t_mur
        if effectues != nb_pas:
            raise RuntimeError(
                f"Boucle de mesure incohérente : {effectues} pas exécutés "
                f"au lieu de {nb_pas}."
            )
        debits.append(nb_pas / duree_cpu if duree_cpu > 0 else float("inf"))
        muraux.append(nb_pas / duree_mur if duree_mur > 0 else float("inf"))

    return MesurePerformance(
        cas=cas,
        nb_pas=nb_pas,
        nb_noeuds=nb_noeuds,
        debits=tuple(debits),
        debits_muraux=tuple(muraux),
        nb_factorisations=factorisations(),
        environnement=EnvironnementMesure.capturer(),
    )


# ---------------------------------------------------------------------------
# Cas de mesure.
# ---------------------------------------------------------------------------


def cas_rc_mono_noeud(nb_pas: int = 20_000, repetitions: int = 5) -> MesurePerformance:
    """Cas historique M2 : décharge RC à un nœud (référence du journal)."""
    capacite = Capacite(noeud_a=0, noeud_b=MASSE, compliance=5.0e-7)
    solveur = SolveurReseau(
        nb_noeuds=1,
        nb_branches=0,
        pression_reference=101325.0,
        elements=[
            Resistance(noeud_a=0, noeud_b=MASSE, valeur=6.0e5),
            capacite,
        ],
    )

    def boucle(n: int) -> int:
        x = np.array([101325.0 + 1.0e3])
        capacite.delta_p_precedent = 1.0e3
        for _ in range(n):
            x = solveur.resoudre(1.0e-3, x).x
        return n

    return mesurer(
        "RC mono-nœud (M2, référence historique)",
        boucle,
        nb_pas,
        nb_noeuds=1,
        factorisations=lambda: solveur.nb_factorisations,
        repetitions=repetitions,
    )


def cas_circuit_ventilation(
    nb_pas: int = 20_000, repetitions: int = 5
) -> MesurePerformance:
    """Cas du **circuit complet de ventilation** (piston, circuit, poumon, PEEP).

    C'est le cas qui compte : le journal M2 ne mesurait qu'un réseau à un nœud,
    et rien ne garantissait que la marge subsiste sur le réseau réellement
    intégré. Ce cas commute la valve expiratoire à chaque phase, donc il exerce
    aussi la refactorisation LU aux transitions.
    """
    poumon = PoumonRC(
        compliance=ml_vers_m3(50.0) / cmh2o_vers_pa(1.0),
        resistance=cmh2o_vers_pa(10.0) / l_par_min_vers_m3_par_s(60.0),
    )
    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(500.0), frequence=15.0 / 60.0, rapport_ie=0.5
    )
    simulateur = SimulateurVentilation(poumon=poumon, reglages=reglages)

    def boucle(n: int) -> int:
        # 4 s de cycle à 1 ms → 2000 pas d'inspiration puis 2000 d'expiration.
        for i in range(n):
            phase_inspiratoire = (i % 4000) < 2000
            simulateur.definir_phase(
                PhaseCycle.INSPIRATION if phase_inspiratoire else PhaseCycle.EXPIRATION
            )
            fraction = (i % 2000) / 2000.0
            simulateur.avancer(1.0e-3, 0.06 * fraction if phase_inspiratoire else 0.0)
        return n

    return mesurer(
        "Circuit de ventilation complet (piston+circuit+poumon+PEEP)",
        boucle,
        nb_pas,
        nb_noeuds=3,
        factorisations=lambda: simulateur._solveur.nb_factorisations,  # noqa: SLF001
        repetitions=repetitions,
    )


def cas_reseau_maille(
    nb_noeuds: int = 40, nb_pas: int = 5_000, repetitions: int = 3
) -> MesurePerformance:
    """Réseau RC en chaîne de ``nb_noeuds`` nœuds — test de montée en taille.

    Sert à vérifier que le coût reste dominé par la structure creuse et non par
    une dégradation quadratique : c'est la question qu'un jury posera avant
    d'accepter une extrapolation à un circuit plus détaillé.
    """
    elements: list[Resistance | Capacite | SourceDebit] = [
        SourceDebit(noeud_a=MASSE, noeud_b=0, debit_impose=1.0e-5)
    ]
    for i in range(nb_noeuds):
        elements.append(Capacite(noeud_a=i, noeud_b=MASSE, compliance=5.0e-8))
        if i + 1 < nb_noeuds:
            elements.append(Resistance(noeud_a=i, noeud_b=i + 1, valeur=1.0e5))
    elements.append(Resistance(noeud_a=nb_noeuds - 1, noeud_b=MASSE, valeur=6.0e5))
    solveur = SolveurReseau(
        nb_noeuds=nb_noeuds,
        nb_branches=0,
        pression_reference=101325.0,
        elements=list(elements),
    )

    def boucle(n: int) -> int:
        x = np.full(nb_noeuds, 101325.0)
        for _ in range(n):
            x = solveur.resoudre(1.0e-3, x).x
        return n

    return mesurer(
        f"Réseau RC en chaîne ({nb_noeuds} nœuds)",
        boucle,
        nb_pas,
        nb_noeuds=nb_noeuds,
        factorisations=lambda: solveur.nb_factorisations,
        repetitions=repetitions,
    )


def campagne(rapide: bool = False) -> list[MesurePerformance]:
    """Campagne complète de mesure (les trois cas)."""
    if rapide:
        return [
            cas_rc_mono_noeud(nb_pas=2_000, repetitions=2),
            cas_circuit_ventilation(nb_pas=2_000, repetitions=2),
            cas_reseau_maille(nb_noeuds=20, nb_pas=500, repetitions=2),
        ]
    return [
        cas_rc_mono_noeud(),
        cas_circuit_ventilation(),
        cas_reseau_maille(),
    ]


def rapport_campagne(mesures: list[MesurePerformance]) -> str:
    """Tableau de synthèse d'une campagne, avec en-tête de contexte."""
    lignes = [
        mesures[0].environnement.rapport(),
        "",
        f"{'cas':<44} {'nœuds':>4} {'pas':>8} {'médiane':>12} "
        f"{'pire':>12} {'temps réel':>10} {'LU':>7} {'EX-PERF-03':>7}",
    ]
    lignes.extend(m.rapport() for m in mesures)
    lignes.append("")
    lignes.append(
        f"Seuil EX-PERF-03 : {SEUIL_EX_PERF_03:.0f} pas·s⁻¹ (temps CPU) ; "
        "conclusion prise sur le pire débit observé."
    )
    return "\n".join(lignes)
