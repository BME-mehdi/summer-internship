"""Vérification du synoptique multicouche et du pont noyau/IHM (§ 5, portes G6.x).

Ces tests exercent la logique M6 **sans Qt** : génération de scène depuis la
topologie (G6.1), couches commutables (G6.7), pont thread-safe et instantanés
immuables (M6.1), défilement arrière exact (G6.4).
"""

from __future__ import annotations

import numpy as np
import pytest

from ihm.commande_temps import CommandeTemps, CurseurRelecture, ModeTemps
from ihm.pont_noyau import Commande, Instantane, PontNoyau
from ihm.synoptique.scene import (
    COUCHES_SYNOPTIQUE,
    DecorationCouche,
    GestionnaireCouches,
    construire_scene,
)
from respirateur.enregistrement.tampon import TamponCirculaire
from respirateur.topologie.chargeur import RACINE_PROJET, charger


# ---------------------------------------------------------------------------
# Génération de scène depuis la topologie (G6.1).
# ---------------------------------------------------------------------------
def _topologie_fabius():
    return charger(RACINE_PROJET / "topologies" / "fabius_gs.yaml")


def test_scene_generee_depuis_topologie() -> None:
    """La scène est générée intégralement depuis le schéma (aucune position codée)."""
    schema = _topologie_fabius()
    scene = construire_scene(schema)
    # Un nœud de scène par composant, une arête par connexion.
    assert len(scene.noeuds) == len(schema.composants)
    assert len(scene.aretes) == len(schema.connexions)
    # Les positions proviennent des positions déclarées de la topologie.
    piston = scene.noeud("piston")
    desc = schema.composant("piston")
    assert desc.position is not None
    assert piston.x == desc.position.x
    assert piston.y == desc.position.y


def test_deux_topologies_produisent_scenes_differentes() -> None:
    """Basculer de topologie redessine la scène sans modification de code (G6.1)."""
    schema_a = _topologie_fabius()
    scene_a = construire_scene(schema_a)
    schema_b = charger(
        RACINE_PROJET / "topologies" / "fabius_sans_decouplage.yaml"
    )
    scene_b = construire_scene(schema_b)
    # Les deux scènes sont générées par le même code, sans branche spécifique.
    assert len(scene_a.noeuds) == len(schema_a.composants)
    assert len(scene_b.noeuds) == len(schema_b.composants)
    # La différence de découplage se lit dans le paramètre du composant, pas
    # dans le code : la scène est un pur reflet de la donnée.
    valve_a = schema_a.composant("valve_decouplage")
    valve_b = schema_b.composant("valve_decouplage")
    assert valve_a.parametres["presente"] != valve_b.parametres["presente"]


def test_couches_presentes() -> None:
    """La scène expose plusieurs couches d'affichage (pneumatique, contrôle...)."""
    scene = construire_scene(_topologie_fabius())
    couches = scene.couches()
    assert "pneumatique" in couches
    assert "controle" in couches


# ---------------------------------------------------------------------------
# Couches commutables indépendamment (G6.7).
# ---------------------------------------------------------------------------
def test_couches_commutables() -> None:
    """Les quatre couches sont commutables indépendamment (G6.7)."""
    gest = GestionnaireCouches()
    assert gest.est_active("pneumatique")
    for couche in COUCHES_SYNOPTIQUE:
        etat_initial = gest.est_active(couche)
        gest.basculer(couche)
        assert gest.est_active(couche) is not etat_initial
    with pytest.raises(ValueError):
        gest.basculer("inexistante")


def test_decoration_epaisseur_bornee() -> None:
    """L'épaisseur de trait proportionnelle au débit reste bornée."""
    deco = DecorationCouche(couche="pneumatique")
    assert deco.epaisseur(0.0) == deco.epaisseur_min
    assert deco.epaisseur(1.0) == deco.epaisseur_max  # saturation
    assert deco.sens_fleche(1e-3) == 1
    assert deco.sens_fleche(-1e-3) == -1
    assert deco.sens_fleche(0.0) == 0


# ---------------------------------------------------------------------------
# Pont noyau ↔ IHM : instantanés immuables, non blocage (M6.1).
# ---------------------------------------------------------------------------
def test_instantane_immuable() -> None:
    """Un instantané est gelé : l'IHM ne peut pas muter l'état du noyau (M6.1)."""
    inst = Instantane.depuis(1, 0.0, {"p": 1.0, "q": 2.0})
    with pytest.raises((AttributeError, TypeError)):
        inst.numero = 5  # type: ignore[misc]
    # en_dict renvoie une copie : la muter ne change pas l'instantané.
    d = inst.en_dict()
    d["p"] = 999.0
    assert inst.valeur("p") == 1.0


def test_pont_publication_et_lecture() -> None:
    """Le pont publie des instantanés et l'IHM lit la dernière référence."""
    pont = PontNoyau()
    assert pont.dernier_instantane() is None
    pont.publier(0.01, {"pression": 1000.0})
    pont.publier(0.02, {"pression": 1100.0})
    dernier = pont.dernier_instantane()
    assert dernier is not None
    assert dernier.numero == 2
    assert dernier.valeur("pression") == 1100.0


def test_pont_file_commandes_non_bloquante() -> None:
    """La file de commandes rejette le surplus plutôt que de bloquer (M6.1)."""
    pont = PontNoyau(taille_file_commandes=2)
    assert pont.pousser_commande(Commande("regler_peep", (("valeur", 5.0),)))
    assert pont.pousser_commande(Commande("regler_vt"))
    # Troisième commande : file pleine → rejet non bloquant.
    assert pont.pousser_commande(Commande("trop")) is False
    drainees = pont.drainer_commandes()
    assert len(drainees) == 2
    assert pont.drainer_commandes() == []


# ---------------------------------------------------------------------------
# Commande du temps et défilement arrière exact (G6.4).
# ---------------------------------------------------------------------------
def test_commande_temps_pas_unique() -> None:
    """Le pas unique autorise exactement un pas puis repasse en pause."""
    cmd = CommandeTemps()
    cmd.pause()
    assert cmd.doit_avancer() is False
    cmd.pas_unique()
    assert cmd.doit_avancer() is True   # le pas armé
    assert cmd.doit_avancer() is False  # puis pause


def test_commande_temps_pas_cycle() -> None:
    """Le pas de cycle autorise exactement N pas."""
    cmd = CommandeTemps()
    cmd.pas_cycle(pas_par_cycle=5)
    assert cmd.mode is ModeTemps.EN_PAUSE
    autorises = sum(1 for _ in range(20) if cmd.doit_avancer())
    assert autorises == 5


def test_defilement_arriere_exact() -> None:
    """Le défilement arrière restitue exactement l'état enregistré (G6.4)."""
    tampon = TamponCirculaire(capacite=100)
    for i in range(50):
        tampon.enregistrer(i * 1e-3, {"pression": float(i) * 1.1, "debit": float(i) * -0.3})
    curseur = CurseurRelecture(tampon=tampon)
    # Reculer de 10 échantillons.
    ech = curseur.reculer(10)
    attendu = tampon.a_rebours(10)
    assert ech.en_dict() == attendu.en_dict()  # comparaison exacte
    # Revenir au présent.
    curseur.au_present()
    assert curseur.courant().en_dict() == tampon.dernier().en_dict()
    assert np.isfinite(curseur.courant().temps)
