"""Tests de protocole d'essai — grille MHRA RMVS alignée sur ISO 80601-2-12.

Ces tests encodent une **procédure d'essai reproductible** : pour chaque point de
la grille compliance/résistance/volume publiée par le MHRA, le volume courant
délivré par le simulateur est confronté à la tolérance d'exactitude ISO citée en
accès libre (±(4,0 mL + 15 %) au-delà de 50 mL).

Portée et limite (voir `docs/credibilite/plan-vv.md`, § N3) :

* ce n'est **pas** un essai de conformité normative — les tables normatives
  d'ISO 80601-2-13 sont payantes et n'ont pas pu être encodées ;
* c'est un **substitut déclaré**, fondé sur un document réglementaire public
  (MHRA RMVS) dont la grille est décrite comme alignée sur ISO 80601-2-12 ;
* la conclusion est donc « le modèle satisfait un critère d'exactitude public sur
  une grille d'essai publique », et rien de plus.

Le résultat est figé ici pour qu'une régression de la commande soit détectée.
"""

from __future__ import annotations

import pytest

from etudes.etude_11_validation import ResultatTolerance, confronter_tolerance
from verification.validation_experimentale import (
    ToleranceVolume,
    charger_validation,
    tolerance_depuis_jeu,
)


@pytest.fixture(scope="module")
def contexte() -> tuple[ToleranceVolume, list[ResultatTolerance]]:
    jeux = charger_validation()
    tolerance = tolerance_depuis_jeu(jeux["tolerance_iso_80601_2_12_volume"])
    resultats = confronter_tolerance(jeux["grille_mhra_rmvs_volume_controle"], tolerance)
    return tolerance, resultats


def test_tous_les_points_du_domaine_sont_conformes(
    contexte: tuple[ToleranceVolume, list[ResultatTolerance]],
) -> None:
    """Chaque point d'essai ≥ 50 mL respecte la tolérance ISO 80601-2-12."""
    _tolerance, resultats = contexte
    applicables = [r for r in resultats if r.applicable]
    assert applicables, "aucun point applicable : grille d'essai vide ?"
    for r in applicables:
        assert r.conforme, (
            f"C{r.compliance_ml:.0f} R{r.resistance:.0f} V{r.volume_regle_ml:.0f} : "
            f"écart {r.ecart_ml:.2f} mL > bande {r.demi_bande_ml:.2f} mL "
            f"(marge {r.marge:.3f})"
        )


def test_points_sous_50ml_sont_hors_domaine(
    contexte: tuple[ToleranceVolume, list[ResultatTolerance]],
) -> None:
    """Les points < 50 mL sont marqués hors domaine, sans verdict de conformité.

    Rendre un verdict « conforme » là où aucun critère normatif public ne
    s'applique serait une conclusion inventée.
    """
    _tolerance, resultats = contexte
    hors_domaine = [r for r in resultats if not r.applicable]
    assert hors_domaine, "la grille doit contenir des points de petit volume"
    for r in hors_domaine:
        assert r.volume_delivre_ml <= 50.0


def test_condition_la_plus_exigeante_est_le_poumon_raide(
    contexte: tuple[ToleranceVolume, list[ResultatTolerance]],
) -> None:
    """La marge la plus défavorable correspond au poumon le plus raide et résistant.

    C'est la tendance physique attendue et observée dans la littérature (Chen
    2024) : plus le poumon est raide et résistant, plus les pertes de la chaîne
    pneumatique pèsent relativement sur le volume délivré.
    """
    _tolerance, resultats = contexte
    applicables = [r for r in resultats if r.applicable]
    pire = max(applicables, key=lambda r: r.marge)
    assert pire.compliance_ml == pytest.approx(10.0)
    assert pire.resistance == pytest.approx(50.0)


def test_marge_defavorable_reste_largement_sous_la_bande(
    contexte: tuple[ToleranceVolume, list[ResultatTolerance]],
) -> None:
    """La marge la plus défavorable reste bien inférieure à 1 (≈ 0,29).

    Fige la performance : toute dérive future de la commande au-delà de cette
    marge fera échouer l'essai et exigera une explication.
    """
    _tolerance, resultats = contexte
    applicables = [r for r in resultats if r.applicable]
    pire = max(applicables, key=lambda r: r.marge)
    assert pire.marge < 0.40


def test_tolerance_provient_du_fichier_de_donnees(
    contexte: tuple[ToleranceVolume, list[ResultatTolerance]],
) -> None:
    """Les coefficients de tolérance sont versionnés, non codés en dur."""
    tolerance, _resultats = contexte
    assert tolerance.terme_constant_ml == 4.0
    assert tolerance.terme_relatif == pytest.approx(0.15)
    assert tolerance.volume_minimal_ml == 50.0
