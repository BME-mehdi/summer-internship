"""Étude d'altitude — contraste entre les deux types de vaporisateur (M7.2/M7.6).

Même cadran, physique différente, modes de défaillance opposés :

* **by-pass variable** — le splitting ratio est mécanique et figé ; en altitude,
  la **pression partielle** délivrée est largement **préservée**, tandis que le
  **pourcentage volumique** augmente ;
* **injection chauffée** — la fraction volumique reste au cadran sauf correction
  explicite ; sans correction, la **pression partielle chute** en altitude.

L'étude chiffre ce contraste (porte G7.6). Exécution :
``python -m etudes.etude_altitude``.
"""

from __future__ import annotations

from dataclasses import dataclass

from respirateur.composants.vaporisateur import (
    VaporisateurByPassVariable,
    VaporisateurInjectionChauffee,
)
from respirateur.unites import PRESSION_ATMOSPHERIQUE_NORMALE

#: Pressions ambiantes : niveau de la mer, ~1500 m, ~3000 m (Pa).
PRESSIONS_ALTITUDE: tuple[tuple[str, float], ...] = (
    ("niveau_mer", PRESSION_ATMOSPHERIQUE_NORMALE),
    ("1500_m", 84300.0),
    ("3000_m", 70100.0),
)


@dataclass(frozen=True)
class LigneAltitude:
    """Résultat à une altitude : concentration et pression partielle par type."""

    altitude: str
    pression_ambiante: float
    conc_bypass: float
    pp_bypass: float
    conc_injection_sans_corr: float
    pp_injection_sans_corr: float
    conc_injection_avec_corr: float
    pp_injection_avec_corr: float


def executer(cadran: float = 0.02) -> list[LigneAltitude]:
    """Calcule le contraste d'altitude pour les deux vaporisateurs."""
    resultats: list[LigneAltitude] = []
    for nom, p in PRESSIONS_ALTITUDE:
        bypass = VaporisateurByPassVariable(
            "bypass", agent="sevoflurane", reglage_cadran=cadran
        )
        inj_sans = VaporisateurInjectionChauffee(
            "inj", agent="desflurane", reglage_cadran=cadran
        )
        inj_sans.correction_altitude_active = False
        inj_avec = VaporisateurInjectionChauffee(
            "inj", agent="desflurane", reglage_cadran=cadran
        )
        resultats.append(
            LigneAltitude(
                altitude=nom,
                pression_ambiante=p,
                conc_bypass=bypass.concentration_delivree(p),
                pp_bypass=bypass.pression_partielle_delivree(p),
                conc_injection_sans_corr=inj_sans.concentration_delivree(p),
                pp_injection_sans_corr=inj_sans.pression_partielle_delivree(p),
                conc_injection_avec_corr=inj_avec.concentration_delivree(p),
                pp_injection_avec_corr=inj_avec.pression_partielle_delivree(p),
            )
        )
    return resultats


def main() -> None:
    """Affiche le tableau de contraste d'altitude (G7.6)."""
    print("Étude altitude — contraste vaporisateurs (cadran = 2 %)")
    print(
        f"{'altitude':>12} {'P_amb(kPa)':>11} "
        f"{'bypass%':>9} {'bypass_pp(Pa)':>14} "
        f"{'inj_sans%':>10} {'inj_sans_pp':>12} "
        f"{'inj_corr%':>10} {'inj_corr_pp':>12}"
    )
    for r in executer():
        print(
            f"{r.altitude:>12} {r.pression_ambiante / 1000:>11.1f} "
            f"{r.conc_bypass * 100:>9.2f} {r.pp_bypass:>14.1f} "
            f"{r.conc_injection_sans_corr * 100:>10.2f} {r.pp_injection_sans_corr:>12.1f} "
            f"{r.conc_injection_avec_corr * 100:>10.2f} {r.pp_injection_avec_corr:>12.1f}"
        )


if __name__ == "__main__":
    main()
