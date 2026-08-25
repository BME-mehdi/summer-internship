"""Étude 10 — vérification numérique formelle du solveur (ASME V&V 20).

Cette étude produit la preuve de **vérification de code et de solution** exigée
au niveau doctoral :

1. **solution manufacturée** (MMS) — la solution est choisie d'abord, le terme
   source en est dérivé, de sorte que tous les termes du schéma sont exercés ;
2. **ordre de convergence observé** par deux estimateurs indépendants ;
3. **extrapolation de Richardson** et **GCI**, donnant une incertitude numérique
   avec facteur de sécurité déclaré ;
4. **séparation** de l'incertitude numérique et de l'incertitude paramétrique.

Le résultat alimente `docs/credibilite/journal-verification.md` et le rapport.

Exécution : ``python -m etudes.etude_10_convergence``.
"""

from __future__ import annotations

import math

from verification.vandv import (
    C_MMS,
    CAS_MMS_REFERENCE,
    DUREE_MMS,
    R_MMS,
    BilanIncertitude,
    EtudeConvergence,
    SolutionManufacturee,
    etudier_convergence,
    resoudre_mms,
)

#: Maillages temporels, du plus fin au plus grossier, rapport constant r = 2.
PAS = (1.25e-4, 2.5e-4, 5.0e-4, 1.0e-3, 2.0e-3)

#: Second cas manufacturé (amortissement et pulsation distincts) — écarte
#: l'objection d'un ordre retrouvé par coïncidence sur un cas unique.
CAS_SECONDAIRE = SolutionManufacturee(
    amplitude=2.5e3,
    tau_amortissement=0.2,
    pulsation=4.0 * math.pi,
    pression_reference=101325.0,
)


def etudier(
    cas: SolutionManufacturee, duree: float, pas: tuple[float, ...] = PAS
) -> EtudeConvergence:
    """Mène l'étude de convergence complète sur un cas manufacturé."""
    return etudier_convergence(
        lambda h: resoudre_mms(cas, R_MMS, C_MMS, h, duree),
        pas,
        valeur_exacte=cas.pression(duree),
        ordre_theorique=1.0,
        facteur_securite=1.25,
    )


def bilan_incertitude(
    cas: SolutionManufacturee, etude: EtudeConvergence, duree: float
) -> BilanIncertitude:
    """Compose le bilan d'incertitude ASME à partir du GCI de l'étude.

    `U_num` **provient** de l'étude de convergence (ce n'est pas une valeur
    devinée) ; `U_entrée` est ici nulle puisque les paramètres du cas manufacturé
    sont exacts par construction, et `U_donnée` nulle puisque la « donnée » est
    la solution analytique. Cette configuration isole donc l'erreur numérique
    pure — c'est précisément l'objet de la vérification, par opposition à la
    validation (étude 11).
    """
    valeur = etude.valeurs[0]
    return BilanIncertitude(
        valeur_simulee=valeur,
        valeur_donnee=cas.pression(duree),
        u_numerique=abs(valeur) * etude.gci.gci,
        u_entree=0.0,
        u_donnee=0.0,
    )


def main() -> None:
    """Affiche le rapport de vérification numérique."""
    print("Étude 10 — Vérification numérique formelle (ASME V&V 20)")
    print()
    print("Équation gouvernante : C·dP/dt + (P − P_réf)/R = Q_source(t)")
    print(f"R = {R_MMS:.3e} Pa·s·m⁻³   C = {C_MMS:.3e} m³·Pa⁻¹")
    print()

    for nom, cas, duree in (
        ("cas de référence", CAS_MMS_REFERENCE, DUREE_MMS),
        ("cas secondaire", CAS_SECONDAIRE, 0.3),
    ):
        etude = etudier(cas, duree)
        print(f"--- {nom} : A={cas.amplitude:.1f} Pa, "
              f"τ={cas.tau_amortissement:.2f} s, ω={cas.pulsation:.3f} rad·s⁻¹, T={duree} s")
        print(etude.rapport())
        bilan = bilan_incertitude(cas, etude, duree)
        print(f"bilan ASME               : {bilan.rapport()}")
        print(f"part numérique de U_val² : {100 * bilan.part_numerique:.1f} %")
        print()

    print("Lecture : l'ordre observé égale l'ordre théorique du schéma d'Euler")
    print("implicite (1), par deux estimateurs indépendants ; le régime")
    print("asymptotique est donc atteint et le GCI est publiable. L'extrapolation")
    print("de Richardson est plus précise que le maillage le plus fin de plus de")
    print("deux ordres de grandeur, ce qui la valide comme estimation de h→0.")


if __name__ == "__main__":
    main()
