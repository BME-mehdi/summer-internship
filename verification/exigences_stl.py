"""Encodage STL des exigences de performance EX-PERF (§ 5.10, M9.2).

Chaque exigence du cahier des charges est traduite en formule STL, indexée par
son identifiant d'exigence (clé de traçabilité). Une formule est accompagnée
d'un **constructeur de trace de référence** permettant de calculer sa robustesse
sur le scénario nominal (G9.1) et de servir de cible à la falsification (G9.2).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from respirateur.dispositif.pilote_vc import PiloteVC
from respirateur.physio.poumon import PoumonRC
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import (
    cmh2o_vers_pa,
    l_par_min_vers_m3_par_s,
    ml_vers_m3,
)
from verification.stl import (
    Formule,
    Toujours,
    Trace,
    ecart_borne,
    signal_inf_seuil,
)


def _compliance_si(ml_par_cmh2o: float) -> float:
    return ml_vers_m3(ml_par_cmh2o) / cmh2o_vers_pa(1.0)


def _resistance_si(cmh2o_par_l_par_s: float) -> float:
    return cmh2o_vers_pa(cmh2o_par_l_par_s) / l_par_min_vers_m3_par_s(60.0)


@dataclass
class ParametresScenario:
    """Paramètres d'un scénario ventilatoire (espace de falsification)."""

    compliance_ml: float = 40.0        # mL/cmH₂O, dans [15, 80]
    resistance: float = 20.0           # cmH₂O/L/s, dans [5, 50]
    vt_cible_ml: float = 500.0
    frequence_min: float = 15.0        # cycles/min
    nb_cycles: int = 6


def trace_vc(params: ParametresScenario) -> Trace:
    """Simule un scénario VC et produit une trace STL (VT par cycle, pression)."""
    vt_cible = ml_vers_m3(params.vt_cible_ml)
    poumon = PoumonRC(
        compliance=_compliance_si(params.compliance_ml),
        resistance=_resistance_si(params.resistance),
    )
    reglages = ReglagesVentilation(
        volume_courant_cible=vt_cible,
        frequence=params.frequence_min / 60.0,
        rapport_ie=0.5,
    )
    pilote = PiloteVC(
        poumon=poumon,
        reglages=reglages,
        resistance_inspiratoire=_resistance_si(params.resistance),
        dt=2.0e-3,
    )
    cycles = pilote.executer_cycles(params.nb_cycles)
    temps = np.arange(len(cycles), dtype=float)          # 1 point par cycle
    vt = np.array([c.volume_courant for c in cycles], dtype=float)
    crete = np.array([c.pression_crete for c in cycles], dtype=float)
    return Trace(temps=temps, signaux={"vt": vt, "pression_crete": crete})


# ---------------------------------------------------------------------------
# EX-PERF-01 : |VT − consigne| ≤ 10 % consigne après le 3ᵉ cycle.
# ---------------------------------------------------------------------------
def formule_ex_perf_01(params: ParametresScenario) -> Formule:
    """□_[3,∞) |VT − VT_cible| ≤ 0,10·VT_cible (après le 3ᵉ cycle)."""
    vt_cible = ml_vers_m3(params.vt_cible_ml)
    tol = 0.10 * vt_cible
    # Fenêtre temporelle : à partir du cycle d'indice 3 (temps ≥ 3).
    return Toujours(ecart_borne("vt", vt_cible, tol), intervalle=(3.0, 1e9))


# ---------------------------------------------------------------------------
# EX-PERF-02 : pression de crête ≤ P_max + 5 cmH₂O.
# ---------------------------------------------------------------------------
def formule_ex_perf_02(pression_max_cmh2o: float = 40.0) -> Formule:
    """□ pression_crete ≤ (P_max + 5) cmH₂O."""
    seuil = cmh2o_vers_pa(pression_max_cmh2o + 5.0)
    return Toujours(signal_inf_seuil("pression_crete", seuil))


@dataclass(frozen=True)
class ExigenceSTL:
    """Une exigence de performance encodée en STL, tracée par identifiant."""

    identifiant: str
    description: str
    construire_formule: Callable[[ParametresScenario], Formule]

    def robustesse(self, params: ParametresScenario) -> float:
        """Robustesse de l'exigence sur un scénario donné."""
        trace = trace_vc(params)
        return self.construire_formule(params).robustesse(trace)


#: Registre des exigences STL traçables (clé = identifiant EX-PERF).
EXIGENCES: dict[str, ExigenceSTL] = {
    "EX-PERF-01": ExigenceSTL(
        identifiant="EX-PERF-01",
        description="|VT − consigne| ≤ 10 % après le 3ᵉ cycle, ∀ C∈[15,80], R∈[5,50].",
        construire_formule=formule_ex_perf_01,
    ),
    "EX-PERF-02": ExigenceSTL(
        identifiant="EX-PERF-02",
        description="Pression de crête ≤ P_max + 5 cmH₂O en régime établi.",
        construire_formule=lambda _p: formule_ex_perf_02(),
    ),
}
