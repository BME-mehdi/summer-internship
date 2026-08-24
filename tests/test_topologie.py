"""Vérification du chargement et de la validation des topologies (portes G1.3, G1.4).

* Les topologies de référence se chargent et se valident.
* `fabius_sans_decouplage.yaml` se charge sans aucune ligne de code dédiée,
  par le même chargeur (test décisif d'ADR-004).
* Les trois topologies malformées sont rejetées avec un message nommant
  l'erreur exacte.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from respirateur.topologie.chargeur import (
    ChargeurTopologie,
    ErreurChargementTopologie,
    charger,
)
from respirateur.topologie.validateur import ErreurValidationTopologie

RACINE = Path(__file__).resolve().parent.parent
TOPOLOGIES = RACINE / "topologies"
INVALIDES = Path(__file__).resolve().parent / "donnees" / "topologies_invalides"


def test_fabius_gs_charge_et_valide() -> None:
    """La topologie de référence se charge et se valide."""
    schema = charger(TOPOLOGIES / "fabius_gs.yaml")
    assert schema.metadonnees.nom_machine == "Dräger Fabius GS"
    assert "piston" in schema.identifiants()
    assert "valve_decouplage" in schema.identifiants()


def test_variante_sans_decouplage_meme_chargeur() -> None:
    """La variante se charge par le MÊME chargeur, sans code dédié (G1.4)."""
    chargeur = ChargeurTopologie()
    ref = chargeur.charger(TOPOLOGIES / "fabius_gs.yaml")
    variante = chargeur.charger(TOPOLOGIES / "fabius_sans_decouplage.yaml")
    # Différence minimale : seul le paramètre `presente` de la valve change.
    assert ref.composant("valve_decouplage").parametres["presente"] is True
    assert variante.composant("valve_decouplage").parametres["presente"] is False
    # Toute la structure (composants, connexions) est identique.
    assert ref.identifiants() == variante.identifiants()
    assert len(ref.connexions) == len(variante.connexions)


@pytest.mark.parametrize(
    ("fichier", "motif"),
    [
        ("port_inexistant.yaml", "port"),
        ("identifiant_duplique.yaml", "dupliqué"),
        ("graphe_non_connexe.yaml", "connexe"),
    ],
)
def test_topologies_malformees_rejetees(fichier: str, motif: str) -> None:
    """Chaque topologie malformée est rejetée avec un message nommant l'erreur."""
    with pytest.raises((ErreurChargementTopologie, ErreurValidationTopologie)) as exc:
        charger(INVALIDES / fichier)
    assert motif.lower() in str(exc.value).lower()
