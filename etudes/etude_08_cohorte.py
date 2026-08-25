"""Étude 08 — Essai in silico sur cohorte virtuelle (§ 5.9, M11.3/M11.5).

Exécute le scénario VC de référence sur l'ensemble de la cohorte virtuelle, **sans
écran et plus vite que le temps réel**, en parallélisant sur les cœurs
disponibles. Le déterminisme par graine est préservé malgré la parallélisation
(chaque patient porte sa propre graine dérivée — G11.4).

Toute grandeur d'intérêt est rapportée avec une **bande de confiance** (aucune
estimation ponctuelle seule — G11.1/G11.2). Les distributions paramétriques non
sourcées sont marquées ``a_verifier`` et **signalées comme telles** ici (G11.5).

Exécution : ``python -m etudes.etude_08_cohorte``.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np

from respirateur.dispositif.pilote_vc import PiloteVC
from respirateur.physio.cohorte import ARCHETYPES, Patient, generer_cohorte
from respirateur.references import charger_references
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import ml_vers_m3

VT_CIBLE_ML = 500.0
FREQUENCE_MIN = 15.0
NB_CYCLES = 6


@dataclass(frozen=True)
class ResultatPatient:
    """Résultat d'un patient : VT délivré et pression de crête au dernier cycle."""

    archetype: str
    indice: int
    vt_delivre_ml: float
    pression_crete_cmh2o: float


def _simuler_patient(patient: Patient) -> ResultatPatient:
    """Simule le scénario VC de référence pour un patient (fonction picklable)."""
    from respirateur.unites import pa_vers_cmh2o

    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(VT_CIBLE_ML),
        frequence=FREQUENCE_MIN / 60.0,
        rapport_ie=0.5,
    )
    pilote = PiloteVC(
        poumon=patient.poumon(),
        reglages=reglages,
        resistance_inspiratoire=patient.resistance,
        dt=2.0e-3,
    )
    cycles = pilote.executer_cycles(NB_CYCLES)
    dernier = cycles[-1]
    from respirateur.unites import m3_vers_ml

    return ResultatPatient(
        archetype=patient.archetype,
        indice=patient.indice,
        vt_delivre_ml=m3_vers_ml(dernier.volume_courant),
        pression_crete_cmh2o=pa_vers_cmh2o(dernier.pression_crete),
    )


def executer(
    n_par_archetype: int = 6,
    graine_base: int = 0,
    paralleliser: bool = True,
) -> list[ResultatPatient]:
    """Exécute la cohorte, en parallèle par défaut, de façon déterministe."""
    refs = charger_references()
    cohorte = generer_cohorte(n_par_archetype, graine_base, refs)
    if paralleliser and len(cohorte) > 1:
        with ProcessPoolExecutor() as executeur:
            resultats = list(executeur.map(_simuler_patient, cohorte))
    else:
        resultats = [_simuler_patient(p) for p in cohorte]
    return resultats


def _bande(valeurs: list[float]) -> tuple[float, float, float]:
    """Retourne (médiane, percentile 2,5 %, percentile 97,5 %)."""
    arr = np.asarray(valeurs)
    return (
        float(np.median(arr)),
        float(np.percentile(arr, 2.5)),
        float(np.percentile(arr, 97.5)),
    )


def main() -> None:
    """Affiche, par archétype, VT et crête avec bande de confiance (G11.2)."""
    resultats = executer()
    refs = charger_references()
    print("Étude 08 — Cohorte virtuelle (scénario VC, VT-cible 500 mL)")
    print(
        f"{'archétype':>30} {'VT médian (IC95) mL':>26} "
        f"{'crête médiane (IC95) cmH₂O':>30}"
    )
    for cle, libelle in ARCHETYPES.items():
        sous = [r for r in resultats if r.archetype == cle]
        vt_med, vt_bas, vt_haut = _bande([r.vt_delivre_ml for r in sous])
        p_med, p_bas, p_haut = _bande([r.pression_crete_cmh2o for r in sous])
        print(
            f"{libelle:>30} "
            f"{vt_med:>8.0f} [{vt_bas:.0f}, {vt_haut:.0f}] "
            f"{p_med:>14.1f} [{p_bas:.1f}, {p_haut:.1f}]"
        )

    # G11.5 : signaler explicitement les distributions non sourcées.
    a_verifier = sorted(
        nom for nom, e in refs.entrees.items()
        if nom.startswith("cohorte_") and e.statut == "a_verifier"
    )
    print(
        f"\n[G11.5] {len(a_verifier)} distributions de cohorte sont marquées "
        f"`a_verifier` (ordres de grandeur cliniques, non sourcés par archétype) :"
    )
    print("        " + ", ".join(sorted(ARCHETYPES.values())))
    print(
        "        L'obtention de valeurs sourcées (manuel technique, littérature "
        "par archétype) améliorerait ces plages sans toucher au code."
    )


if __name__ == "__main__":
    main()
