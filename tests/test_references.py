"""Validation de la base de références paramétriques (porte G0.4).

Vérifie qu'une entrée dépourvue de champ `source` ou `statut` fait échouer
la validation, et que la base réelle du dépôt est conforme.
"""

from __future__ import annotations

import pytest

from respirateur.references import (
    ErreurReferences,
    charger_references,
    charger_schema,
    valider_dictionnaire,
)


def test_base_reelle_conforme() -> None:
    """La base donnees/references.yaml du dépôt est valide."""
    base = charger_references()
    assert "pression_atmospherique_reference" in base.entrees
    assert base.valeur("pression_atmospherique_reference") == pytest.approx(101325.0)


def test_entree_sans_source_rejetee() -> None:
    """Une entrée sans champ `source` fait échouer la validation (G0.4)."""
    schema = charger_schema()
    fautif = {
        "parametre_x": {
            "valeur": 1.0,
            "statut": "a_verifier",
            # champ `source` volontairement absent
        }
    }
    with pytest.raises(ErreurReferences):
        valider_dictionnaire(fautif, schema)


def test_entree_sans_statut_rejetee() -> None:
    """Une entrée sans champ `statut` fait échouer la validation."""
    schema = charger_schema()
    fautif = {
        "parametre_y": {
            "valeur": 1.0,
            "source": "quelque part",
            # champ `statut` volontairement absent
        }
    }
    with pytest.raises(ErreurReferences):
        valider_dictionnaire(fautif, schema)


def test_statut_invalide_rejete() -> None:
    """Un statut hors énumération est rejeté."""
    schema = charger_schema()
    fautif = {
        "parametre_z": {
            "valeur": 1.0,
            "source": "réf.",
            "statut": "peut_etre",
        }
    }
    with pytest.raises(ErreurReferences):
        valider_dictionnaire(fautif, schema)
