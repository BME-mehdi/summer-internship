"""Vérification de l'inspecteur générique de composants (§ 5, porte G6.5).

Chaque type de composant possède un inspecteur affichant sa table de ports, ses
variables d'état et son **résidu de conservation**.
"""

from __future__ import annotations

import numpy as np

from ihm.inspecteurs.inspecteur import Inspecteur
from respirateur.composants.clapet import ClapetUnidirectionnel
from respirateur.composants.piston import EntrainementPiston


def test_inspecteur_table_ports() -> None:
    """L'inspecteur produit une table de ports en unités cliniques."""
    piston = EntrainementPiston("piston", course_max=0.1, aire=8e-3)
    piston.noeud_par_port = {"entree": 0, "sortie": 1}
    insp = Inspecteur(composant=piston)
    x = np.array([101325.0 + 500.0, 101325.0 + 300.0])
    lignes = insp.table_ports(x, pression_reference=101325.0, debits={"sortie": 1e-3})
    assert len(lignes) == 2
    # La pression relative du port entrée est ~500 Pa → ~5,1 cmH2O.
    entree = next(li for li in lignes if li.port == "entree")
    assert 4.0 < entree.pression_cmh2o < 6.0


def test_inspecteur_residu_conservation() -> None:
    """L'inspecteur expose le résidu de conservation (G6.5)."""
    clapet = ClapetUnidirectionnel("c", pression_ouverture=20.0, resistance_ouvert=5e4)
    insp = Inspecteur(composant=clapet)
    residu = insp.residu_conservation()
    assert residu.shape[0] > 0
    assert insp.residu_conservation_max() >= 0.0


def test_inspecteur_edition_parametre() -> None:
    """L'inspecteur édite un paramètre du composant en cours d'exécution."""
    clapet = ClapetUnidirectionnel("c", pression_ouverture=20.0, resistance_ouvert=5e4)
    insp = Inspecteur(composant=clapet)
    assert insp.editer_parametre("pression_ouverture", 30.0)
    assert clapet.pression_ouverture == 30.0
    assert insp.editer_parametre("inexistant", 1.0) is False


def test_inspecteur_bascule_defaut_local() -> None:
    """La bascule de défaut de l'inspecteur ne touche que son composant."""
    clapet = ClapetUnidirectionnel(
        "c", pression_ouverture=20.0, resistance_ouvert=5e4, competent=True
    )
    insp = Inspecteur(composant=clapet)
    insp.basculer_defaut(True, fuite_retrograde=0.5, competent=False)
    assert clapet.competent is False
    assert clapet.fuite_retrograde == 0.5
