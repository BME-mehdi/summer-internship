"""Étude 06 — Tableau de résultats des défauts (§ 5.10, M8.9).

Produit le tableau unique : défaut, signature attendue, alarme visée,
distribution de latence de détection (médiane et étendue). Boucle la boucle
STPA : chaque scénario de perte est injecté et sa détection rapportée (M8.5).

Exécution : ``python -m etudes.etude_06_defauts`` (réduit à N=200 par défaut
pour rester rapide ; le rapport officiel M8 utilise N=1000).
"""

from __future__ import annotations

from dataclasses import dataclass

from respirateur.defauts.catalogue import CATALOGUE, instancier
from verification.latence_detection import DistributionLatence, latence_pour_defaut


@dataclass(frozen=True)
class LigneResultatDefaut:
    """Une ligne du tableau de résultats des défauts (M8.9)."""

    identifiant: str
    scenario_stpa: str
    alarme_visee: str
    sens: str
    distribution: DistributionLatence


def executer(n: int = 200) -> list[LigneResultatDefaut]:
    """Injecte chaque défaut du catalogue et mesure sa détection."""
    lignes: list[LigneResultatDefaut] = []
    for entree in CATALOGUE:
        defaut = instancier(entree)
        signature = defaut.signature_attendue()
        distribution = latence_pour_defaut(defaut, n=n)
        lignes.append(
            LigneResultatDefaut(
                identifiant=defaut.identifiant,
                scenario_stpa=defaut.scenario_stpa_associe(),
                alarme_visee=signature.alarme_visee,
                sens=signature.sens_evolution,
                distribution=distribution,
            )
        )
    return lignes


def main() -> None:
    """Affiche le tableau de résultats des défauts (G8.1, G8.5)."""
    print("Étude 06 — Tableau de résultats des défauts (latence, N=200)")
    print(
        f"{'défaut':>20} {'STPA':>7} {'alarme':>20} "
        f"{'médiane(s)':>11} {'étendue(s)':>18} {'détecté%':>9}"
    )
    for li in executer():
        d = li.distribution
        if d.fraction_detectee == 0.0:
            mediane = "  ∞"
            etendue = "  non détecté"
            pct = "0"
        else:
            mediane = f"{d.mediane:.2f}"
            etendue = f"[{d.minimum:.2f}; {d.maximum:.2f}]"
            pct = f"{d.fraction_detectee * 100:.0f}"
        print(
            f"{li.identifiant:>20} {li.scenario_stpa:>7} {li.alarme_visee:>20} "
            f"{mediane:>11} {etendue:>18} {pct:>9}"
        )


if __name__ == "__main__":
    main()
