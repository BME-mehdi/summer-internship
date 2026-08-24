"""Étude 03 — Vérification de la commande en volume contrôlé (EX-PERF-01).

Exécute une grille compliance × résistance et rapporte le volume courant
délivré au régime établi. Ce script produit les données de la figure associée
(générée en M12 ; ici, sortie tabulaire déterministe).

Exécution : `python -m etudes.etude_03_commande`.
"""

from __future__ import annotations

from respirateur.dispositif.pilote_vc import PiloteVC
from respirateur.physio.poumon import PoumonRC
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import (
    cmh2o_vers_pa,
    l_par_min_vers_m3_par_s,
    m3_vers_ml,
    ml_vers_m3,
)


def _compliance_si(ml_par_cmh2o: float) -> float:
    return ml_vers_m3(ml_par_cmh2o) / cmh2o_vers_pa(1.0)


def _resistance_si(cmh2o_par_l_par_s: float) -> float:
    return cmh2o_vers_pa(cmh2o_par_l_par_s) / l_par_min_vers_m3_par_s(60.0)


def executer() -> list[dict[str, float]]:
    """Exécute la grille et retourne les résultats au régime établi."""
    vt_cible = ml_vers_m3(500.0)
    resultats: list[dict[str, float]] = []
    for compliance_ml in (15.0, 40.0, 80.0):
        for resistance in (5.0, 20.0, 50.0):
            poumon = PoumonRC(
                compliance=_compliance_si(compliance_ml),
                resistance=_resistance_si(resistance),
            )
            reglages = ReglagesVentilation(
                volume_courant_cible=vt_cible, frequence=15.0 / 60.0, rapport_ie=0.5
            )
            pilote = PiloteVC(
                poumon=poumon,
                reglages=reglages,
                resistance_inspiratoire=_resistance_si(resistance),
                dt=2.0e-3,
            )
            cycles = pilote.executer_cycles(6)
            vt_final = cycles[-1].volume_courant
            resultats.append(
                {
                    "compliance_ml_cmh2o": compliance_ml,
                    "resistance_cmh2o_l_s": resistance,
                    "vt_delivre_ml": m3_vers_ml(vt_final),
                    "ecart_relatif": abs(vt_final - vt_cible) / vt_cible,
                }
            )
    return resultats


def main() -> None:
    """Affiche le tableau de résultats de l'étude."""
    print("Étude 03 — Commande VC (VT cible = 500 mL)")
    print(f"{'C(mL/cmH2O)':>12} {'R(cmH2O/L/s)':>14} {'VT(mL)':>10} {'écart%':>8}")
    for r in executer():
        print(
            f"{r['compliance_ml_cmh2o']:>12.0f} {r['resistance_cmh2o_l_s']:>14.0f} "
            f"{r['vt_delivre_ml']:>10.1f} {r['ecart_relatif'] * 100:>8.2f}"
        )


if __name__ == "__main__":
    main()
