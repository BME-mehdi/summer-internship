"""Vérification de la traçabilité des données M7 (§ 3.4, porte G7.2).

Les fichiers ``donnees/agents.yaml`` et ``donnees/absorbants.yaml`` DOIVENT être
conformes au schéma des références : chaque valeur porte source et statut.
"""

from __future__ import annotations

from pathlib import Path

from respirateur.references import CHEMIN_SCHEMA, charger_references

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "donnees"


def test_agents_yaml_conforme() -> None:
    """agents.yaml est conforme au schéma et chaque entrée est tracée."""
    base = charger_references(DONNEES / "agents.yaml", CHEMIN_SCHEMA)
    assert len(base.entrees) > 0
    for entree in base.entrees.values():
        assert entree.source
        assert entree.statut in ("a_verifier", "valide_litterature", "valide_manuel")


def test_absorbants_yaml_conforme() -> None:
    """absorbants.yaml est conforme et distingue les compositions d'absorbant."""
    base = charger_references(DONNEES / "absorbants.yaml", CHEMIN_SCHEMA)
    # L'absorbant sans KOH a une fraction d'hydroxydes forts nulle.
    sans_koh = base.valeur("absorbant_sans_koh_fraction_hydroxydes_forts")
    classique = base.valeur("chaux_sodee_fraction_hydroxydes_forts")
    assert sans_koh == 0.0
    assert classique > 0.0


def test_valeurs_agents_ordre_grandeur() -> None:
    """Les partages sang/gaz respectent l'ordre desflurane < N₂O < sévoflurane."""
    base = charger_references(DONNEES / "agents.yaml", CHEMIN_SCHEMA)
    desf = base.valeur("desflurane_partage_sang_gaz")
    n2o = base.valeur("n2o_partage_sang_gaz")
    sevo = base.valeur("sevoflurane_partage_sang_gaz")
    assert desf < n2o < sevo
