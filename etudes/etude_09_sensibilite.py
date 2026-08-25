"""Étude 09 — Analyse de sensibilité du volume délivré et de l'agent (§ 5.10, M11).

Hiérarchise les paramètres qui gouvernent réellement deux sorties d'intérêt
(G11.3) :

1. le **volume courant délivré** en ventilation VC ;
2. la **cinétique de l'agent** (rapport FA/FI atteint à horizon fixe).

Méthode (M11.4) : un plan d'expérience alimente un **surrogat par processus
gaussien**, puis les indices de Sobol et la propagation Monte-Carlo sont calculés
sur le surrogat — bien moins coûteux que le modèle direct. Chaque sortie est
rapportée avec **bande de confiance** (G11.1/G11.2) et un **classement de Sobol**.

Exécution : ``python -m etudes.etude_09_sensibilite``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from respirateur.dispositif.pilote_vc import PiloteVC
from respirateur.physio.pharmaco import AgentPharmaco, ModeleEger, simuler_montee_fa_fi
from respirateur.physio.poumon import PoumonRC
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import cmh2o_vers_pa, l_par_min_vers_m3_par_s, m3_vers_ml, ml_vers_m3
from verification.sensibilite import (
    IndicesSobol,
    Parametre,
    ResultatMonteCarlo,
    SurrogatProcessusGaussien,
    indices_sobol,
    propager_monte_carlo,
)

#: Paramètres incertains gouvernant le volume délivré (plages du cahier des charges).
PARAMS_VOLUME: tuple[Parametre, ...] = (
    Parametre("compliance_ml", 15.0, 80.0),      # mL/cmH₂O
    Parametre("resistance", 5.0, 50.0),          # cmH₂O/L/s
    Parametre("fuite", 0.0, 5.0e-9),             # conductance de fuite (m³·s⁻¹·Pa⁻¹)
)

#: Paramètres incertains gouvernant la cinétique de l'agent.
PARAMS_AGENT: tuple[Parametre, ...] = (
    Parametre("debit_gaz_frais", 0.5, 6.0),      # L/min
    Parametre("ventilation_alveolaire", 2.0, 6.0),  # L/min
    Parametre("solubilite", 0.4, 1.4),           # coefficient sang/gaz
)


def _compliance_si(ml_par_cmh2o: float) -> float:
    return ml_vers_m3(ml_par_cmh2o) / cmh2o_vers_pa(1.0)


def _resistance_si(cmh2o_par_l_par_s: float) -> float:
    return cmh2o_vers_pa(cmh2o_par_l_par_s) / l_par_min_vers_m3_par_s(60.0)


def sortie_volume(point: dict[str, float]) -> float:
    """Volume courant délivré (mL) au dernier cycle, avec fuite du circuit."""
    poumon = PoumonRC(
        compliance=_compliance_si(point["compliance_ml"]),
        resistance=_resistance_si(point["resistance"]),
    )
    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(500.0),
        frequence=15.0 / 60.0,
        rapport_ie=0.5,
    )
    # La fuite augmente la compliance apparente du circuit (perte de volume).
    compliance_circuit = 2.5e-9 + point["fuite"] * 1.0e2
    pilote = PiloteVC(
        poumon=poumon,
        reglages=reglages,
        resistance_inspiratoire=_resistance_si(point["resistance"]),
        compliance_circuit=compliance_circuit,
        dt=2.0e-3,
    )
    cycles = pilote.executer_cycles(5)
    return m3_vers_ml(cycles[-1].volume_courant)


def sortie_agent(point: dict[str, float]) -> float:
    """Rapport FA/FI atteint à horizon fixe (cinétique de montée de l'agent)."""
    agent = AgentPharmaco(
        nom="parametrique",
        partage_sang_gaz=point["solubilite"],
        partage_tissu_sang=1.2,
        mac=0.02,
    )
    modele = ModeleEger(
        agent=agent,
        ventilation_alveolaire=l_par_min_vers_m3_par_s(point["ventilation_alveolaire"]),
        debit_cardiaque=l_par_min_vers_m3_par_s(point["debit_gaz_frais"] + 2.0),
    )
    trajectoire = simuler_montee_fa_fi(modele, duree=300.0, dt=1.0)
    return float(trajectoire[-1, 1])


@dataclass(frozen=True)
class RapportSensibilite:
    """Rapport pour une sortie : Monte-Carlo (bande) + Sobol (classement)."""

    sortie: str
    monte_carlo: ResultatMonteCarlo
    sobol: IndicesSobol


def _construire_surrogat(
    fonction: Callable[[dict[str, float]], float],
    parametres: Sequence[Parametre],
    n_plan: int,
    graine: int,
) -> SurrogatProcessusGaussien:
    """Ajuste un surrogat GP sur un plan d'expérience aléatoire."""
    rng = np.random.default_rng(graine)
    u = rng.random((n_plan, len(parametres)))
    points = np.empty((n_plan, len(parametres)))
    valeurs = np.empty(n_plan)
    for i in range(n_plan):
        pt = {p.nom: float(parametres[j].echantillonner(u[i, j]))
              for j, p in enumerate(parametres)}
        points[i] = [pt[p.nom] for p in parametres]
        valeurs[i] = fonction(pt)
    return SurrogatProcessusGaussien(parametres=parametres).ajuster(points, valeurs)


def analyser(
    sortie: str,
    fonction: Callable[[dict[str, float]], float],
    parametres: Sequence[Parametre],
    n_plan: int = 40,
    n_mc: int = 1024,
    n_sobol: int = 512,
    graine: int = 0,
) -> RapportSensibilite:
    """Analyse une sortie : surrogat GP puis Monte-Carlo et Sobol sur le surrogat."""
    surrogat = _construire_surrogat(fonction, parametres, n_plan, graine)
    predire = surrogat.predire_scalaire
    mc = propager_monte_carlo(predire, parametres, n=n_mc, graine=graine + 1)
    sobol = indices_sobol(predire, parametres, n=n_sobol, graine=graine + 2)
    return RapportSensibilite(sortie=sortie, monte_carlo=mc, sobol=sobol)


def executer() -> list[RapportSensibilite]:
    """Analyse les deux sorties d'intérêt (volume délivré, cinétique agent)."""
    return [
        analyser("volume délivré (mL)", sortie_volume, PARAMS_VOLUME),
        analyser("cinétique agent (FA/FI)", sortie_agent, PARAMS_AGENT),
    ]


def main() -> None:
    """Affiche pour chaque sortie la bande de confiance et le classement de Sobol."""
    print("Étude 09 — Sensibilité (surrogat GP + Sobol + Monte-Carlo)")
    for rapport in executer():
        mc = rapport.monte_carlo
        bas, haut = mc.intervalle_confiance()
        print(f"\nSortie : {rapport.sortie}")
        print(
            f"  moyenne = {mc.moyenne:.3g}  IC95 = [{bas:.3g}, {haut:.3g}]  "
            f"(σ = {mc.ecart_type:.3g})"
        )
        print("  classement de Sobol (indice total, influence décroissante) :")
        for nom, s_ti in rapport.sobol.classement_total():
            s_i = rapport.sobol.premier_ordre[nom]
            print(f"    {nom:>24} : S_T = {s_ti:.3f}   S_1 = {s_i:.3f}")
    print(
        "\n[G11.3] Classement publié pour deux sorties : il indique où "
        "l'obtention de données réelles aurait le plus de valeur."
    )


if __name__ == "__main__":
    main()
