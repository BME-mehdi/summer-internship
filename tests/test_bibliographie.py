"""Traçabilité bibliographique des constantes physiques (niveau de preuve N2).

Une valeur numérique physique n'a de valeur scientifique que si l'on peut
remonter à la mesure qui la fonde. Ces tests contrôlent la chaîne complète :

* la bibliographie est conforme au schéma et **chaque** référence porte un
  identifiant pérenne (DOI, PMID ou ISBN) ;
* aucun identifiant n'est syntaxiquement invraisemblable (un DOI mal formé
  signalerait une invention) ;
* toute constante déclarée validée cite une référence **existante** et de nature
  **adéquate** : une notice de fabricant ne peut pas fonder un statut
  « validé littérature » ;
* les fichiers de données du dépôt passent ce contrôle sans aucun défaut ;
* les mécanismes de détection échouent bien lorsqu'on leur soumet une chaîne
  rompue (sinon le contrôle ne prouverait rien).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from respirateur.bibliographie import (
    NATURES_LITTERATURE,
    NATURES_MANUEL,
    Bibliographie,
    EntreeBibliographie,
    charger_bibliographie,
    rapport_tracabilite,
    verifier_tracabilite,
)
from respirateur.references import (
    CHEMIN_SCHEMA,
    BaseReferences,
    EntreeReference,
    ErreurReferences,
    charger_references,
)

DONNEES = Path(__file__).resolve().parent.parent / "donnees"

#: Fichiers de constantes soumis au contrôle de traçabilité.
FICHIERS_CONSTANTES = ("references.yaml", "agents.yaml", "absorbants.yaml")

MOTIF_DOI = re.compile(r"^10\.[0-9]{4,9}/[-._;()/:a-zA-Z0-9]+$")


@pytest.fixture(scope="module")
def biblio() -> Bibliographie:
    return charger_bibliographie()


# ---------------------------------------------------------------------------
# Intégrité de la bibliographie elle-même.
# ---------------------------------------------------------------------------
def test_bibliographie_du_depot_est_valide(biblio: Bibliographie) -> None:
    """La bibliographie du dépôt charge et se valide contre son schéma."""
    assert len(biblio.entrees) >= 25


def test_chaque_reference_porte_un_identifiant_perenne(biblio: Bibliographie) -> None:
    """Aucune référence sans DOI, PMID, ISBN ou URL institutionnelle."""
    for entree in biblio.entrees.values():
        assert entree.identifiant, entree.cle


def test_les_doi_sont_syntaxiquement_valides(biblio: Bibliographie) -> None:
    """Tout DOI présent respecte la syntaxe `10.NNNN/...`.

    Un DOI mal formé est le symptôme le plus probable d'un identifiant inventé.
    """
    for entree in biblio.entrees.values():
        if entree.doi is not None:
            assert MOTIF_DOI.match(entree.doi), f"{entree.cle} : DOI douteux {entree.doi!r}"


def test_les_pmid_sont_numeriques(biblio: Bibliographie) -> None:
    """Tout PMID est une suite de chiffres (pas un DOI déguisé)."""
    for entree in biblio.entrees.values():
        if entree.pmid is not None:
            assert entree.pmid.isdigit(), entree.cle


def test_les_replis_sur_pmid_sont_justifies(biblio: Bibliographie) -> None:
    """Une entrée sans DOI porte un commentaire expliquant le repli.

    Le projet préfère un identifiant plus faible mais exact à un DOI deviné ;
    cette préférence doit être **documentée entrée par entrée**, sinon elle
    ressemble à une négligence.
    """
    for entree in biblio.entrees.values():
        if entree.doi is None and entree.pmid is not None:
            assert entree.commentaire, f"{entree.cle} : repli sur PMID non justifié"


def test_natures_declarees_sont_toutes_connues(biblio: Bibliographie) -> None:
    """Chaque nature appartient à l'énumération du schéma."""
    connues = NATURES_LITTERATURE | NATURES_MANUEL | {"monographie_fabricant"}
    for entree in biblio.entrees.values():
        assert entree.nature in connues, f"{entree.cle} : nature {entree.nature!r}"


def test_bibliographie_contient_des_sources_primaires(biblio: Bibliographie) -> None:
    """La majorité des références sont des mesures primaires, non des revues."""
    primaires = len(biblio.par_nature("primaire"))
    assert primaires >= 15
    assert primaires / len(biblio.entrees) > 0.5


def test_citation_formatee_est_exploitable(biblio: Bibliographie) -> None:
    """Chaque citation formatée porte auteurs, titre, année et identifiant."""
    entree = biblio.entree("ryan_nielsen_2010_prg")
    citation = entree.citation()
    assert "Ryan SM" in citation
    assert "2010" in citation
    assert "doi:10.1213/ANE.0b013e3181e058d7" in citation


def test_reference_inconnue_leve_explicitement(biblio: Bibliographie) -> None:
    """Demander une clé absente lève une erreur nommant la clé."""
    with pytest.raises(ErreurReferences, match="inconnue"):
        biblio.entree("cle_qui_n_existe_pas")


# ---------------------------------------------------------------------------
# Chaîne de traçabilité des constantes du dépôt.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("fichier", FICHIERS_CONSTANTES)
def test_aucun_defaut_de_tracabilite(fichier: str, biblio: Bibliographie) -> None:
    """Aucun fichier de constantes ne présente de défaut de traçabilité."""
    base = charger_references(DONNEES / fichier, CHEMIN_SCHEMA)
    defauts = verifier_tracabilite(base, biblio)
    assert defauts == [], "\n".join(str(d) for d in defauts)


@pytest.mark.parametrize("fichier", FICHIERS_CONSTANTES)
def test_toute_constante_validee_cite_une_reference(
    fichier: str, biblio: Bibliographie
) -> None:
    """Un statut validé sans clé bibliographique est impossible (schéma + code)."""
    base = charger_references(DONNEES / fichier, CHEMIN_SCHEMA)
    for nom, entree in base.entrees.items():
        if entree.statut != "a_verifier":
            assert entree.references, nom


def test_les_valeurs_pharmacologiques_cles_sont_tracees(biblio: Bibliographie) -> None:
    """Les constantes qui portent les conclusions cliniques citent du primaire.

    Ce sont les valeurs dont dépendent les études de cinétique et d'empreinte
    carbone : si elles n'étaient pas tracées, les résultats correspondants ne
    seraient pas publiables.
    """
    base = charger_references(DONNEES / "agents.yaml", CHEMIN_SCHEMA)
    critiques = (
        "sevoflurane_partage_sang_gaz",
        "desflurane_partage_sang_gaz",
        "sevoflurane_mac",
        "desflurane_mac",
        "n2o_mac",
        "sevoflurane_prg_100ans",
        "desflurane_prg_100ans",
        "sevoflurane_masse_volumique_liquide",
        "desflurane_masse_volumique_liquide",
    )
    for nom in critiques:
        entree = base.entrees[nom]
        assert entree.statut == "valide_litterature", nom
        natures = biblio.natures(entree.references)
        assert natures & {"primaire", "revue"}, f"{nom} : {sorted(natures)}"


def test_le_desaccord_de_litterature_est_declare(biblio: Bibliographie) -> None:
    """Le coefficient sang/gaz cite les valeurs historiques ET la remesure 2015.

    Esper 2015 donne 0,74 (sévo) et 0,57 (des), sensiblement au-dessus des
    valeurs retenues. Citer les deux est la seule façon honnête de présenter une
    constante dont la littérature n'est pas unanime.
    """
    base = charger_references(DONNEES / "agents.yaml", CHEMIN_SCHEMA)
    for nom in ("sevoflurane_partage_sang_gaz", "desflurane_partage_sang_gaz"):
        assert "esper_2015_partage" in base.entrees[nom].references, nom
    assert "sensiblement au-dessus" in (
        biblio.entree("esper_2015_partage").commentaire or ""
    )


def test_la_generation_de_rapport_giec_est_precisee(biblio: Bibliographie) -> None:
    """Le PRG du N₂O cite explicitement AR5 : sans quoi 265/273/298 est ambigu."""
    entree = biblio.entree("giec_ar5_2013")
    assert "AR5" in entree.titre or "AR5" in (entree.commentaire or "")
    assert "273" in (entree.commentaire or "")


def test_rapport_de_tracabilite_est_chiffre(biblio: Bibliographie) -> None:
    """Le rapport publie des comptes, non une appréciation qualitative."""
    base = charger_references(DONNEES / "agents.yaml", CHEMIN_SCHEMA)
    texte = rapport_tracabilite(base, biblio)
    assert "Défauts de traçabilité     : 0" in texte
    assert "DOI résoluble" in texte


# ---------------------------------------------------------------------------
# Le contrôle détecte-t-il vraiment une chaîne rompue ?
# ---------------------------------------------------------------------------
def _base(nom: str, statut: str, refs: tuple[str, ...]) -> BaseReferences:
    return BaseReferences(
        entrees={
            nom: EntreeReference(
                nom=nom, valeur=1.0, source="x", statut=statut, references=refs
            )
        }
    )


def test_detecte_une_reference_inexistante(biblio: Bibliographie) -> None:
    """Citer une clé absente de la bibliographie est un défaut détecté."""
    defauts = verifier_tracabilite(
        _base("bidon", "valide_litterature", ("reference_fantome",)), biblio
    )
    assert len(defauts) == 1
    assert "inexistantes" in defauts[0].probleme


def test_detecte_une_notice_fabricant_presentee_comme_litterature(
    biblio: Bibliographie,
) -> None:
    """Une monographie fabricant ne peut pas fonder `valide_litterature`."""
    defauts = verifier_tracabilite(
        _base("bidon", "valide_litterature", ("monographie_sevoflurane",)), biblio
    )
    assert len(defauts) == 1
    assert "primaire" in defauts[0].probleme


def test_detecte_un_statut_manuel_sans_source_fabricant(biblio: Bibliographie) -> None:
    """Un statut `valide_manuel` exige une source fabricant, norme ou ouvrage."""
    defauts = verifier_tracabilite(
        _base("bidon", "valide_manuel", ("ryan_nielsen_2010_prg",)), biblio
    )
    assert len(defauts) == 1
    assert "fabricant" in defauts[0].probleme


def test_a_verifier_n_exige_pas_de_reference(biblio: Bibliographie) -> None:
    """Une valeur honnêtement marquée `a_verifier` n'est pas un défaut."""
    assert verifier_tracabilite(_base("bidon", "a_verifier", ()), biblio) == []


def test_a_verifier_avec_reference_fantome_reste_un_defaut(biblio: Bibliographie) -> None:
    """Même `a_verifier` ne peut pas citer une référence qui n'existe pas."""
    defauts = verifier_tracabilite(_base("bidon", "a_verifier", ("fantome",)), biblio)
    assert len(defauts) == 1


def test_schema_refuse_un_statut_valide_sans_references(tmp_path: Path) -> None:
    """Le schéma lui-même interdit un statut validé sans clé bibliographique.

    Le contrôle est donc doublé : structurel (schéma JSON) et sémantique (code).
    """
    fichier = tmp_path / "mauvais.yaml"
    fichier.write_text(
        "constante_x:\n"
        "  valeur: 1.0\n"
        '  source: "affirmation en prose sans référence"\n'
        "  statut: valide_litterature\n",
        encoding="utf-8",
    )
    with pytest.raises(ErreurReferences, match="references"):
        charger_references(fichier, CHEMIN_SCHEMA)


def test_schema_refuse_un_doi_malforme(tmp_path: Path) -> None:
    """Un DOI ne respectant pas `10.NNNN/...` est rejeté par le schéma."""
    from respirateur.bibliographie import CHEMIN_SCHEMA_BIBLIOGRAPHIE

    fichier = tmp_path / "biblio.yaml"
    fichier.write_text(
        "entree_x:\n"
        '  auteurs: "Untel A"\n'
        '  titre: "Un titre suffisamment long"\n'
        "  annee: 2020\n"
        "  nature: primaire\n"
        '  doi: "pas-un-doi"\n',
        encoding="utf-8",
    )
    with pytest.raises(ErreurReferences, match="non conforme"):
        charger_bibliographie(fichier, CHEMIN_SCHEMA_BIBLIOGRAPHIE)


def test_identifiant_verifie_distingue_doi_et_repli() -> None:
    """`identifiant_verifie` est vrai pour un DOI, faux pour un repli PMID."""
    avec_doi = EntreeBibliographie(
        cle="a", auteurs="X", titre="Titre long", annee=2000, nature="primaire", doi="10.1000/x"
    )
    avec_pmid = EntreeBibliographie(
        cle="b", auteurs="Y", titre="Titre long", annee=1990, nature="primaire", pmid="123456"
    )
    assert avec_doi.identifiant_verifie
    assert not avec_pmid.identifiant_verifie
    assert avec_pmid.identifiant == "PMID:123456"
