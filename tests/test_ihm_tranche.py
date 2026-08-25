"""Vérification sans écran de la première fenêtre IHM (§ 5, M5.9/M5.10, G5.7).

Ces tests exercent la **logique** de la fenêtre (production et conversion des
courbes) sans importer Qt, garantissant que la porte G5.7 est vérifiable en
environnement sans écran.
"""

from __future__ import annotations

import numpy as np

from ihm.application import construire_donnees_courbes, construire_tranche_demo


def test_courbes_cliniques_peuplees() -> None:
    """La fenêtre produit des courbes cohérentes en unités cliniques (G5.7)."""
    donnees = construire_donnees_courbes(nb_cycles=3)
    for cle in (
        "pression_vraie",
        "pression_mesuree",
        "debit_vrai",
        "debit_mesure",
        "volume_vrai",
        "volume_mesure",
    ):
        assert cle in donnees
        assert len(donnees[cle]) > 0
        valeurs = np.array([v for _, v in donnees[cle]])
        assert np.all(np.isfinite(valeurs))


def test_pression_en_cmh2o_ordre_de_grandeur() -> None:
    """La pression convertie est dans un ordre de grandeur clinique (cmH₂O)."""
    donnees = construire_donnees_courbes(nb_cycles=3)
    p = np.array([v for _, v in donnees["pression_vraie"]])
    # Crête de quelques dizaines de cmH₂O, pas des milliers de Pa.
    assert 0.0 <= float(np.max(p)) < 120.0


def test_double_affichage_verite_mesure() -> None:
    """Vérité et mesuré sont deux séries distinctes (erreur observable, M5.10)."""
    tranche = construire_tranche_demo()
    tranche.executer_cycles(3)
    courbes = tranche.courbes()
    vraie = np.array([v for _, v in courbes["pression_vraie"]])
    mesuree = np.array([v for _, v in courbes["pression_mesuree"]])
    assert vraie.shape == mesuree.shape
    # Les capteurs introduisent une différence non nulle sur au moins un point.
    assert float(np.max(np.abs(vraie - mesuree))) > 0.0
