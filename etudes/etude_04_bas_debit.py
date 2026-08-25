"""Étude 04 — Bas débit de gaz frais : consommation, coût, empreinte carbone (M10.5).

Compare trois débits de gaz frais (6 · 1 · 0,5 L·min⁻¹) à concentration expirée
cible identique et rapporte l'agent consommé (mL de liquide), le coût horaire et
l'équivalent CO₂. Illustre le bénéfice du **bas débit** : à concentration égale,
réduire le débit de gaz frais réduit proportionnellement l'agent entraîné.

Exécution : ``python -m etudes.etude_04_bas_debit``.
"""

from __future__ import annotations

from dataclasses import dataclass

from respirateur.dispositif.consommation import ProprietesAgent, bilan_consommation
from respirateur.references import RACINE_PROJET, charger_references
from respirateur.unites import l_par_min_vers_m3_par_s

#: Débits de gaz frais étudiés (L·min⁻¹).
DEBITS_L_MIN: tuple[float, ...] = (6.0, 1.0, 0.5)


@dataclass(frozen=True)
class LigneBasDebit:
    """Résultat pour un débit : consommation, coût, CO₂e sur une heure."""

    debit_l_min: float
    volume_liquide_ml: float
    cout: float
    co2_equivalent_kg: float


def executer(
    agent: str = "sevoflurane",
    concentration_expiree: float = 0.02,
    duree_s: float = 3600.0,
) -> list[LigneBasDebit]:
    """Calcule le bilan horaire pour chaque débit de gaz frais."""
    refs = charger_references(
        RACINE_PROJET / "donnees" / "agents.yaml",
        RACINE_PROJET / "donnees" / "schema_references.json",
    )
    proprietes = ProprietesAgent.depuis_references(agent, refs)
    lignes: list[LigneBasDebit] = []
    for debit_l_min in DEBITS_L_MIN:
        debit = l_par_min_vers_m3_par_s(debit_l_min)
        bilan = bilan_consommation(proprietes, concentration_expiree, debit, duree_s)
        lignes.append(
            LigneBasDebit(
                debit_l_min=debit_l_min,
                volume_liquide_ml=bilan.volume_liquide_ml,
                cout=bilan.cout,
                co2_equivalent_kg=bilan.co2_equivalent_kg,
            )
        )
    return lignes


def main() -> None:
    """Affiche le tableau consommation/coût/CO₂e par débit de gaz frais."""
    print("Étude 04 — Bas débit (sévoflurane, FA-cible 2 %, 1 h)")
    print(
        f"{'débit(L/min)':>13} {'liquide(mL/h)':>14} "
        f"{'coût/h':>10} {'CO2e(kg/h)':>12}"
    )
    for li in executer():
        print(
            f"{li.debit_l_min:>13.1f} {li.volume_liquide_ml:>14.1f} "
            f"{li.cout:>10.2f} {li.co2_equivalent_kg:>12.3f}"
        )
    print(
        "\nAttendu littérature : à concentration expirée égale, le bas débit "
        "réduit proportionnellement l'agent entraîné (accord attendu)."
    )


if __name__ == "__main__":
    main()
