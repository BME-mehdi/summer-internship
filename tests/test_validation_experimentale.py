"""Validation quantitative contre données publiées (niveau de preuve N2).

Ces tests garantissent que la validation reste **réfutable** :

* les données de référence sont chargées d'un fichier versionné, conformes à leur
  schéma, et chaque point porte une incertitude expérimentale ;
* la tolérance normative provient du fichier de données, jamais du code, et son
  domaine d'application est respecté (aucun verdict hors domaine) ;
* les mécanismes qui pourraient rendre la validation complaisante sont vérifiés
  absents : un écart trop grand ÉCHOUE, un point hors domaine LÈVE, un jeu sans
  incertitude est refusé par le schéma ;
* la conclusion défavorable établie par l'étude 11 — le modèle sous-estime les
  pertes réelles — est figée par un test, afin qu'une régression favorable ne
  puisse pas être adoptée silencieusement.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from respirateur.bibliographie import charger_bibliographie
from respirateur.references import ErreurReferences
from verification.validation_experimentale import (
    JeuValidation,
    PointValidation,
    ToleranceVolume,
    charger_validation,
    comparer,
    intervalle_donnees,
    tolerance_depuis_jeu,
)


@pytest.fixture(scope="module")
def jeux() -> dict[str, JeuValidation]:
    return charger_validation()


@pytest.fixture(scope="module")
def tolerance(jeux: dict[str, JeuValidation]) -> ToleranceVolume:
    return tolerance_depuis_jeu(jeux["tolerance_iso_80601_2_12_volume"])


# ---------------------------------------------------------------------------
# Intégrité des jeux de données.
# ---------------------------------------------------------------------------
def test_jeux_du_depot_sont_valides(jeux: dict[str, JeuValidation]) -> None:
    """Les jeux de validation du dépôt chargent et se valident."""
    assert "wallon_2013_ecart_volume_c60r5_300ml" in jeux
    assert "grille_mhra_rmvs_volume_controle" in jeux


def test_chaque_jeu_cite_une_reference_existante(jeux: dict[str, JeuValidation]) -> None:
    """Toute donnée de validation renvoie à une publication de la bibliographie."""
    biblio = charger_bibliographie()
    for jeu in jeux.values():
        entree = biblio.entree(jeu.reference)
        assert entree.identifiant


def test_mode_d_extraction_est_declare(jeux: dict[str, JeuValidation]) -> None:
    """Chaque jeu déclare comment ses valeurs ont été extraites de la source.

    Une lecture graphique n'a pas la même fiabilité qu'un chiffre cité : le
    distinguer est une exigence de méthode, pas un ornement.
    """
    for jeu in jeux.values():
        assert jeu.extraction in ("texte", "tableau", "figure")
        assert jeu.extraction_fiable, f"{jeu.nom} : extraction depuis figure"


def test_les_mesures_portent_une_incertitude(jeux: dict[str, JeuValidation]) -> None:
    """Tout point de mesure (par opposition à un critère) porte `U_donnée > 0`."""
    banc = jeux["wallon_2013_ecart_volume_c60r5_300ml"]
    for point in banc.points:
        assert point.incertitude > 0.0


def test_condition_absente_leve_explicitement(jeux: dict[str, JeuValidation]) -> None:
    """Lire une condition inexistante lève, au lieu de retourner une valeur par défaut."""
    point = jeux["wallon_2013_ecart_volume_c60r5_300ml"].points[0]
    with pytest.raises(ErreurReferences, match="absente"):
        point.condition("condition_inexistante")


def test_schema_refuse_un_point_sans_incertitude(tmp_path: Path) -> None:
    """Le schéma impose l'incertitude : sans elle, `E` ne serait pas interprétable."""
    from verification.validation_experimentale import CHEMIN_SCHEMA_VALIDATION

    fichier = tmp_path / "mauvais.yaml"
    fichier.write_text(
        "jeu_x:\n"
        '  grandeur: "Une grandeur"\n'
        '  unite: "mL"\n'
        "  reference: wallon_2013_banc_ventilateurs\n"
        "  extraction: texte\n"
        "  points:\n"
        "    - conditions: {a: 1}\n"
        "      valeur: 1.0\n",
        encoding="utf-8",
    )
    with pytest.raises(ErreurReferences, match="incertitude"):
        charger_validation(fichier, CHEMIN_SCHEMA_VALIDATION)


# ---------------------------------------------------------------------------
# Tolérance normative.
# ---------------------------------------------------------------------------
def test_tolerance_lue_dans_les_donnees(tolerance: ToleranceVolume) -> None:
    """Les coefficients ±(4,0 mL + 15 %) viennent du fichier, non du code."""
    assert tolerance.terme_constant_ml == 4.0
    assert tolerance.terme_relatif == pytest.approx(0.15)
    assert tolerance.volume_minimal_ml == 50.0


def test_demi_bande_suit_la_formule(tolerance: ToleranceVolume) -> None:
    """La demi-bande vaut `4 + 0,15·V`."""
    assert tolerance.demi_bande_ml(500.0) == pytest.approx(79.0)
    assert tolerance.demi_bande_ml(300.0) == pytest.approx(49.0)


def test_domaine_d_application_respecte(tolerance: ToleranceVolume) -> None:
    """Sous 50 mL, aucun verdict n'est rendu : la tolérance lève."""
    assert not tolerance.applicable(30.0)
    with pytest.raises(ValueError, match="non applicable"):
        tolerance.conforme(30.0, 30.0)


def test_tolerance_rejette_un_ecart_trop_grand(tolerance: ToleranceVolume) -> None:
    """Un écart supérieur à la bande est déclaré non conforme, sans indulgence.

    La bande se calcule sur le volume **délivré**, non sur le réglage : à
    430 mL délivrés elle vaut 4 + 0,15·430 = 68,5 mL, donc un écart de 70 mL
    échoue de justesse. Ce détail de définition est vérifié explicitement, car
    l'appliquer au volume réglé donnerait 79 mL et laisserait passer le point.
    """
    assert tolerance.demi_bande_ml(430.0) == pytest.approx(68.5)
    assert not tolerance.conforme(430.0, 500.0)      # écart 70 > 68,5
    assert tolerance.conforme(435.0, 500.0)          # écart 65 < 69,25
    assert not tolerance.conforme(300.0, 500.0)      # écart 200 ≫ bande
    assert tolerance.marge_relative(300.0, 500.0) > 1.0


def test_terme_de_tolerance_manquant_leve(tmp_path: Path) -> None:
    """Un jeu de tolérance incomplet lève au lieu de produire un critère partiel."""
    jeu = JeuValidation(
        nom="t",
        grandeur="Tolérance incomplète",
        unite="mL",
        reference="iso_80601_2_12_2020",
        extraction="texte",
        points=(PointValidation(conditions={"terme": "constant_ml"}, valeur=4.0, incertitude=0.0),),
    )
    with pytest.raises(ErreurReferences, match="manquant"):
        tolerance_depuis_jeu(jeu)


# ---------------------------------------------------------------------------
# Erreur de comparaison ASME.
# ---------------------------------------------------------------------------
def test_comparaison_compose_les_trois_incertitudes(
    jeux: dict[str, JeuValidation],
) -> None:
    """`U_donnée` vient du point, `U_num` et `U_entrée` sont fournies séparément."""
    jeu = jeux["wallon_2013_ecart_volume_c60r5_300ml"]
    point = jeu.points[0]
    comparaison = comparer(jeu, point, valeur_simulee=0.7, u_numerique=0.05, u_entree=0.07)
    assert comparaison.bilan.u_donnee == point.incertitude
    assert comparaison.bilan.u_numerique == 0.05
    assert comparaison.bilan.erreur_comparaison == pytest.approx(0.7 - point.valeur)


def test_comparaison_echoue_quand_l_ecart_domine(jeux: dict[str, JeuValidation]) -> None:
    """Un écart bien supérieur aux incertitudes est déclaré NON validé.

    Sans ce test, rien ne garantirait que la validation puisse échouer.
    """
    jeu = jeux["wallon_2013_ecart_volume_c60r5_300ml"]
    point = next(p for p in jeu.points if p.valeur == 12.5)
    comparaison = comparer(jeu, point, valeur_simulee=0.7, u_numerique=0.05, u_entree=0.07)
    assert not comparaison.valide
    assert "NON validé" in comparaison.bilan.rapport()


def test_enveloppe_des_donnees_couvre_les_incertitudes(
    jeux: dict[str, JeuValidation],
) -> None:
    """L'enveloppe du banc est `[min − U ; max + U]`."""
    bas, haut = intervalle_donnees(jeux["wallon_2013_ecart_volume_c60r5_300ml"])
    assert bas == pytest.approx(-1.0)
    assert haut == pytest.approx(13.5)


# ---------------------------------------------------------------------------
# Résultats de l'étude 11 — y compris le constat défavorable.
# ---------------------------------------------------------------------------
def test_grille_mhra_entierement_conforme_dans_son_domaine() -> None:
    """Les points de la grille MHRA soumis à la tolérance ISO y sont conformes."""
    from etudes.etude_11_validation import confronter_tolerance

    jeux_locaux = charger_validation()
    tol = tolerance_depuis_jeu(jeux_locaux["tolerance_iso_80601_2_12_volume"])
    resultats = confronter_tolerance(jeux_locaux["grille_mhra_rmvs_volume_controle"], tol)
    applicables = [r for r in resultats if r.applicable]
    assert len(applicables) >= 8
    assert all(r.conforme for r in applicables)


def test_marge_la_plus_defavorable_reste_sous_un_tiers_de_bande() -> None:
    """La marge la plus défavorable est connue et surveillée (≈ 0,29).

    Ce test fige la performance : une dégradation future serait détectée, et une
    amélioration inattendue devra être expliquée.
    """
    from etudes.etude_11_validation import confronter_tolerance

    jeux_locaux = charger_validation()
    tol = tolerance_depuis_jeu(jeux_locaux["tolerance_iso_80601_2_12_volume"])
    resultats = confronter_tolerance(jeux_locaux["grille_mhra_rmvs_volume_controle"], tol)
    pire = max((r for r in resultats if r.applicable), key=lambda r: r.marge)
    assert 0.20 < pire.marge < 0.40


def test_ecart_croit_quand_la_compliance_diminue() -> None:
    """L'écart de volume croît quand le poumon devient raide — tendance physique.

    C'est la propriété qualitative que Wallon 2013 et Chen 2024 observent tous
    deux : la validation ne porte pas seulement sur des valeurs, mais sur la
    bonne monotonie de la réponse.
    """
    from etudes.etude_11_validation import ecart_relatif_pourcent

    souple = abs(ecart_relatif_pourcent(50.0, 5.0, 500.0))
    raide = abs(ecart_relatif_pourcent(10.0, 5.0, 500.0))
    assert raide > souple


def test_ecart_croit_avec_la_resistance() -> None:
    """L'écart croît aussi avec la résistance, à compliance égale."""
    from etudes.etude_11_validation import ecart_relatif_pourcent

    faible = abs(ecart_relatif_pourcent(20.0, 5.0, 500.0))
    forte = abs(ecart_relatif_pourcent(20.0, 20.0, 500.0))
    assert forte > faible


def test_le_volume_delivre_est_toujours_inferieur_au_reglage() -> None:
    """Le modèle sous-délivre systématiquement : signe conforme aux bancs publiés.

    Les pertes (compliance de circuit, résistance) ne peuvent pas produire un
    volume supérieur au réglage ; un écart positif signalerait une erreur de
    signe dans la chaîne.
    """
    from etudes.etude_11_validation import volume_delivre_ml

    for compliance, resistance, regle in (
        (50.0, 5.0, 500.0),
        (20.0, 20.0, 500.0),
        (10.0, 50.0, 500.0),
        (50.0, 5.0, 300.0),
    ):
        assert volume_delivre_ml(compliance, resistance, regle) < regle


def test_le_modele_sous_estime_les_pertes_du_banc() -> None:
    """Constat DÉFAVORABLE figé : l'écart simulé est plus faible que le banc.

    Trois des quatre appareils de Wallon 2013 s'écartent de 5 % à 12,5 %, alors
    que le modèle ne s'écarte que d'environ 0,7 %. Il manque donc des mécanismes
    de perte (compliance du soufflet, compressibilité, fuites). Ce test existe
    pour que ce constat ne puisse pas être perdu de vue : si une modification
    future rapprochait le modèle du banc, il échouerait et forcerait une mise à
    jour explicite de la discussion.
    """
    from etudes.etude_11_validation import ecart_relatif_pourcent

    simule = abs(ecart_relatif_pourcent(60.0, 5.0, 300.0))
    jeux_locaux = charger_validation()
    mesures = [p.valeur for p in jeux_locaux["wallon_2013_ecart_volume_c60r5_300ml"].points]
    assert simule < max(mesures)
    assert sum(1 for m in mesures if m > simule) >= 3


def test_incertitude_numerique_reste_negligeable_devant_la_donnee() -> None:
    """`U_num` est petite devant `U_donnée` : l'incertitude vient de la mesure.

    C'est la conclusion opérationnelle du bilan ASME : raffiner davantage le pas
    de temps n'améliorerait pas la validation ; il faudrait de meilleures données.
    """
    from etudes.etude_11_validation import u_entree_ecart, u_numerique_ecart

    u_num = u_numerique_ecart(60.0, 5.0, 300.0)
    u_ent = u_entree_ecart(60.0, 5.0, 300.0)
    jeux_locaux = charger_validation()
    u_donnee = jeux_locaux["wallon_2013_ecart_volume_c60r5_300ml"].points[0].incertitude
    assert u_num < u_donnee
    assert u_ent < u_donnee


def test_les_ancrages_physiologiques_encadrent_la_cohorte(
    jeux: dict[str, JeuValidation],
) -> None:
    """Les compliances de la cohorte virtuelle tiennent dans l'intervalle publié."""
    ancrages = jeux["conditions_physiologiques_reference"]
    compliances = [
        p.valeur
        for p in ancrages.points
        if str(p.condition("grandeur")) == "compliance_ml_cmh2o"
    ]
    assert min(compliances) == pytest.approx(5.0)
    assert max(compliances) == pytest.approx(50.0)
