"""Vérification numérique formelle — ASME V&V 20 (niveau doctoral).

Ces tests ne se contentent pas d'observer que « l'erreur diminue » : ils
établissent l'appareil quantitatif qu'un jury exige.

* la solution manufacturée est **exacte** (dérivée et terme source vérifiés
  indépendamment par différences finies) — sans quoi tout le reste mesurerait
  l'erreur de la référence et non celle du solveur ;
* l'ordre de convergence observé est estimé par **deux** méthodes indépendantes
  et confronté à l'ordre théorique du schéma (Euler implicite, ordre 1) ;
* l'extrapolation de Richardson est vérifiée **plus précise** que le maillage le
  plus fin, ce qui est le seul test qui la valide vraiment ;
* le GCI fournit une incertitude numérique encadrant la solution extrapolée ;
* les garde-fous méthodologiques échouent bruyamment : rapport de raffinement
  non constant, convergence non monotone, moins de trois maillages ;
* l'erreur de comparaison ASME `E = S − D` est confrontée à `U_val` décomposée
  terme par terme, et non à une tolérance choisie après coup.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from verification.vandv import (
    C_MMS,
    CAS_MMS_REFERENCE,
    DUREE_MMS,
    R_MMS,
    BilanIncertitude,
    SolutionManufacturee,
    erreurs_mms,
    etudier_convergence,
    extrapolation_richardson,
    indice_convergence_grille,
    ordre_par_regression,
    ordre_trois_maillages,
    resoudre_mms,
)

#: Séquence de maillages à rapport de raffinement constant r = 2, du fin au grossier.
PAS = (2.5e-4, 5.0e-4, 1.0e-3, 2.0e-3)


def _calcul(h: float) -> float:
    return resoudre_mms(CAS_MMS_REFERENCE, R_MMS, C_MMS, h, DUREE_MMS)


# ---------------------------------------------------------------------------
# La solution manufacturée est-elle correcte ? (Sinon tout le reste est vain.)
# ---------------------------------------------------------------------------
def test_derivee_manufacturee_coherente_avec_differences_finies() -> None:
    """La dérivée analytique de `P*` concorde avec une dérivée numérique centrée."""
    h = 1.0e-7
    for t in (0.0, 0.13, 0.37, 0.5):
        numerique = (CAS_MMS_REFERENCE.pression(t + h) - CAS_MMS_REFERENCE.pression(t - h)) / (
            2.0 * h
        )
        assert CAS_MMS_REFERENCE.derivee(t) == pytest.approx(numerique, rel=1.0e-6)


def test_terme_source_satisfait_l_equation_gouvernante() -> None:
    """`Q_source` rend bien `P*` solution exacte de `C·dP/dt + (P−P_réf)/R = Q`."""
    for t in (0.05, 0.25, 0.45):
        q = CAS_MMS_REFERENCE.terme_source(t, R_MMS, C_MMS)
        residu = (
            C_MMS * CAS_MMS_REFERENCE.derivee(t)
            + (CAS_MMS_REFERENCE.pression(t) - CAS_MMS_REFERENCE.pression_reference) / R_MMS
            - q
        )
        assert abs(residu) < 1.0e-18


def test_solution_manufacturee_non_degeneree() -> None:
    """`P*` n'est pas affine en `t` : le schéma ne peut pas l'intégrer exactement.

    Une solution affine serait reproduite exactement par Euler implicite ;
    l'erreur serait nulle à tout pas et le test d'ordre, vide de sens.
    """
    seconde_derivee = (
        CAS_MMS_REFERENCE.pression(0.2 + 1.0e-4)
        - 2.0 * CAS_MMS_REFERENCE.pression(0.2)
        + CAS_MMS_REFERENCE.pression(0.2 - 1.0e-4)
    ) / 1.0e-8
    assert abs(seconde_derivee) > 1.0


# ---------------------------------------------------------------------------
# Ordre de convergence observé.
# ---------------------------------------------------------------------------
def test_ordre_observe_egale_ordre_theorique() -> None:
    """L'ordre observé vaut 1 (Euler implicite), par les deux estimateurs."""
    etude = etudier_convergence(
        _calcul,
        PAS,
        valeur_exacte=CAS_MMS_REFERENCE.pression(DUREE_MMS),
        ordre_theorique=1.0,
    )
    assert etude.ordre_regression == pytest.approx(1.0, abs=0.05)
    assert etude.ordre_trois_maillages == pytest.approx(1.0, abs=0.05)
    assert etude.regime_asymptotique


def test_les_deux_estimateurs_d_ordre_concordent() -> None:
    """Régression et formule à trois maillages s'accordent (régime asymptotique)."""
    etude = etudier_convergence(_calcul, PAS, ordre_theorique=1.0)
    assert abs(etude.ordre_regression - etude.ordre_trois_maillages) < 0.05


def test_erreur_decroit_proportionnellement_au_pas() -> None:
    """Halver le pas halve l'erreur (signature d'un schéma d'ordre 1)."""
    _valeurs, erreurs = erreurs_mms(CAS_MMS_REFERENCE, R_MMS, C_MMS, PAS, DUREE_MMS)
    for i in range(len(erreurs) - 1):
        assert erreurs[i + 1] / erreurs[i] == pytest.approx(2.0, rel=0.05)


def test_ordre_par_regression_sur_donnees_synthetiques() -> None:
    """Sur une loi `e = K·h²` exacte, l'estimateur retrouve l'ordre 2."""
    pas = np.array([1.0e-3, 2.0e-3, 4.0e-3, 8.0e-3])
    erreurs = 3.0 * pas**2
    assert ordre_par_regression(pas, erreurs) == pytest.approx(2.0, abs=1.0e-9)


def test_ordre_trois_maillages_sur_donnees_synthetiques() -> None:
    """Sur une séquence construite d'ordre 2 connu, la formule retrouve 2."""
    exact, k, r, p = 10.0, 0.5, 2.0, 2.0
    f1 = exact + k * 1.0**p
    f2 = exact + k * (r * 1.0) ** p
    f3 = exact + k * (r * r * 1.0) ** p
    assert ordre_trois_maillages(f1, f2, f3, r) == pytest.approx(p, rel=1.0e-9)


# ---------------------------------------------------------------------------
# Richardson et GCI.
# ---------------------------------------------------------------------------
def test_richardson_plus_precis_que_le_maillage_fin() -> None:
    """L'extrapolation bat le maillage le plus fin — seul test qui la valide.

    Sur le cas de référence, le gain observé est de plus de deux ordres de
    grandeur : c'est ce qui justifie de publier la valeur extrapolée plutôt que
    la valeur la plus fine.
    """
    exact = CAS_MMS_REFERENCE.pression(DUREE_MMS)
    etude = etudier_convergence(_calcul, PAS, valeur_exacte=exact, ordre_theorique=1.0)
    erreur_extrapolee = abs(etude.gci.valeur_extrapolee - exact)
    assert erreur_extrapolee < etude.erreurs[0] / 100.0


def test_richardson_exact_sur_sequence_construite() -> None:
    """Sur une séquence d'erreur purement en `h^p`, Richardson retrouve l'exact."""
    exact, k, r, p = 7.5, 0.25, 2.0, 1.0
    f1 = exact + k * 1.0**p
    f2 = exact + k * r**p
    assert extrapolation_richardson(f1, f2, r, p) == pytest.approx(exact, rel=1.0e-12)


def test_gci_encadre_la_valeur_extrapolee() -> None:
    """La bande d'incertitude numérique du maillage fin contient l'extrapolée."""
    etude = etudier_convergence(_calcul, PAS, ordre_theorique=1.0)
    bas, haut = etude.gci.bande(etude.valeurs[0])
    assert bas <= etude.gci.valeur_extrapolee <= haut


def test_gci_decroit_avec_le_raffinement() -> None:
    """Raffiner réduit l'incertitude numérique déclarée."""
    grossier = indice_convergence_grille(
        _calcul(1.0e-3), _calcul(2.0e-3), 2.0, 1.0
    )
    fin = indice_convergence_grille(_calcul(2.5e-4), _calcul(5.0e-4), 2.0, 1.0)
    assert fin.gci < grossier.gci


def test_facteur_securite_est_declare_et_agit() -> None:
    """Le facteur de sécurité est explicite et proportionne le GCI."""
    a = indice_convergence_grille(_calcul(2.5e-4), _calcul(5.0e-4), 2.0, 1.0, 1.25)
    b = indice_convergence_grille(_calcul(2.5e-4), _calcul(5.0e-4), 2.0, 1.0, 3.0)
    assert a.facteur_securite == 1.25
    assert b.gci == pytest.approx(a.gci * 3.0 / 1.25, rel=1.0e-9)


# ---------------------------------------------------------------------------
# Garde-fous méthodologiques : ils DOIVENT échouer bruyamment.
# ---------------------------------------------------------------------------
def test_refuse_moins_de_trois_maillages() -> None:
    """Deux maillages ne permettent pas d'estimer un ordre : refus explicite."""
    with pytest.raises(ValueError, match="trois maillages"):
        etudier_convergence(_calcul, (1.0e-3, 2.0e-3))


def test_refuse_rapport_de_raffinement_non_constant() -> None:
    """Un rapport de raffinement variable invalide l'ordre observé : refus."""
    with pytest.raises(ValueError, match="non constant"):
        etudier_convergence(_calcul, (2.5e-4, 5.0e-4, 1.5e-3))


def test_refuse_convergence_non_monotone() -> None:
    """Une séquence non monotone signale la sortie du régime asymptotique."""
    with pytest.raises(ValueError, match="non monotone"):
        # f2 encadré par f1 et f3 → rapport négatif.
        ordre_trois_maillages(1.0, 2.0, 1.5, 2.0)


def test_refuse_difference_nulle_entre_maillages() -> None:
    """Deux maillages identiques rendent l'ordre indéterminé : refus explicite."""
    with pytest.raises(ValueError, match="Différence nulle"):
        ordre_trois_maillages(1.0, 1.0, 2.0, 2.0)


# ---------------------------------------------------------------------------
# Robustesse : la méthode tient sur un autre cas manufacturé.
# ---------------------------------------------------------------------------
def test_ordre_tenu_sur_un_second_cas_manufacture() -> None:
    """L'ordre 1 est retrouvé sur une solution manufacturée différente.

    Un seul cas pourrait réussir par coïncidence de paramètres ; un second cas,
    d'amortissement et de pulsation distincts, écarte cette objection.
    """
    autre = SolutionManufacturee(
        amplitude=2.5e3,
        tau_amortissement=0.2,
        pulsation=4.0 * math.pi,
        pression_reference=101325.0,
    )
    etude = etudier_convergence(
        lambda h: resoudre_mms(autre, R_MMS, C_MMS, h, 0.3),
        PAS,
        valeur_exacte=autre.pression(0.3),
        ordre_theorique=1.0,
    )
    assert etude.ordre_regression == pytest.approx(1.0, abs=0.10)
    assert etude.regime_asymptotique


def test_rapport_textuel_contient_les_grandeurs_exigees() -> None:
    """Le rapport publie ordre, GCI, facteur de sécurité et valeur extrapolée."""
    etude = etudier_convergence(_calcul, PAS, ordre_theorique=1.0)
    texte = etude.rapport()
    for attendu in ("ordre théorique", "ordre observé", "GCI", "extrapolée", "asymptotique"):
        assert attendu in texte


# ---------------------------------------------------------------------------
# Séparation des incertitudes (ASME V&V 20 § 2).
# ---------------------------------------------------------------------------
def test_erreur_comparaison_et_incertitude_composee() -> None:
    """`E = S − D` et `U_val` est la somme quadratique des trois termes."""
    bilan = BilanIncertitude(
        valeur_simulee=0.52,
        valeur_donnee=0.50,
        u_numerique=0.005,
        u_entree=0.03,
        u_donnee=0.02,
    )
    assert bilan.erreur_comparaison == pytest.approx(0.02)
    assert bilan.u_validation == pytest.approx(
        math.sqrt(0.005**2 + 0.03**2 + 0.02**2)
    )
    assert bilan.valide


def test_non_valide_quand_l_erreur_depasse_l_incertitude() -> None:
    """Une erreur supérieure à `U_val` est déclarée NON validée, sans indulgence."""
    bilan = BilanIncertitude(
        valeur_simulee=0.70,
        valeur_donnee=0.50,
        u_numerique=0.005,
        u_entree=0.01,
        u_donnee=0.01,
    )
    assert not bilan.valide
    assert "NON validé" in bilan.rapport()


def test_part_numerique_oriente_l_effort() -> None:
    """La part numérique dans `U_val²` indique où l'incertitude domine."""
    domine_numerique = BilanIncertitude(0.5, 0.5, 0.10, 0.01, 0.01)
    domine_parametrique = BilanIncertitude(0.5, 0.5, 0.001, 0.10, 0.05)
    assert domine_numerique.part_numerique > 0.9
    assert domine_parametrique.part_numerique < 0.01


def test_incertitude_numerique_issue_du_gci_est_utilisable_dans_le_bilan() -> None:
    """Le GCI alimente directement `U_num` : la chaîne est bouclée.

    C'est l'articulation exigée par ASME V&V 20 : l'incertitude numérique n'est
    pas devinée, elle vient de l'étude de convergence.
    """
    etude = etudier_convergence(_calcul, PAS, ordre_theorique=1.0)
    valeur = etude.valeurs[0]
    u_num = abs(valeur) * etude.gci.gci
    bilan = BilanIncertitude(
        valeur_simulee=valeur,
        valeur_donnee=CAS_MMS_REFERENCE.pression(DUREE_MMS),
        u_numerique=u_num,
        u_entree=0.0,
        u_donnee=0.0,
    )
    # L'erreur de discrétisation résiduelle est couverte par le GCI.
    assert bilan.valide
    assert bilan.part_numerique == pytest.approx(1.0)
