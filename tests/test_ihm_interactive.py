"""Vérification sans écran de la fenêtre interactive (M6.1/M6.3/M6.4/M6.5).

La fenêtre Qt n'est qu'une vue : toute sa logique vit dans
:class:`~ihm.application.ModeleFenetre`, donc ces tests exercent l'interactivité
complète **sans importer Qt** ni ouvrir d'écran :

* pause / reprise / pas unique / pas de cycle (M6.5) ;
* défilement arrière dans le tampon circulaire (G6.4) ;
* commutation des couches du synoptique (M6.3, G6.7) ;
* synoptique **généré depuis la topologie**, aucune position en dur (G6.1) ;
* le noyau publie des instantanés immuables et l'IHM ne le bloque jamais (M6.1) ;
* équivalence stricte entre l'exécution interactive pas à pas et l'exécution
  scriptée ``executer_cycles`` (le mode interactif ne doit pas dériver).
"""

from __future__ import annotations

import numpy as np
import pytest

from ihm.application import (
    FENETRE_AFFICHAGE,
    PANNEAUX,
    ModeleFenetre,
    construire_tranche_demo,
    convertir_clinique,
)
from ihm.pont_noyau import Commande
from ihm.synoptique.scene import COUCHES_SYNOPTIQUE


def _avancer(modele: ModeleFenetre, n: int) -> None:
    """Avance le modèle de ``n`` pas comme le ferait le fil du noyau."""
    for _ in range(n):
        modele.pas_noyau(modele.pont, 0.0)


# ---------------------------------------------------------------------------
# Conversion à la frontière d'affichage (ADR-001).
# ---------------------------------------------------------------------------
def test_conversion_clinique_par_prefixe() -> None:
    """Chaque famille de grandeur est convertie dans son unité clinique."""
    assert convertir_clinique("pression_vraie", 98.0665) == pytest.approx(1.0)
    assert convertir_clinique("volume_mesure", 1.0e-6) == pytest.approx(1.0)
    assert convertir_clinique("debit_vrai", 1.0e-3) == pytest.approx(60.0)
    # Une grandeur inconnue reste inchangée (pas de conversion silencieuse).
    assert convertir_clinique("inconnue", 42.0) == 42.0


# ---------------------------------------------------------------------------
# M6.5 — commande du temps.
# ---------------------------------------------------------------------------
def test_pause_gele_la_simulation() -> None:
    """En pause, le noyau n'enregistre plus aucun échantillon."""
    modele = ModeleFenetre()
    _avancer(modele, 50)
    modele.appliquer_commande(Commande(nom="pause"))
    avant = len(modele.tranche.tampon)
    _avancer(modele, 20)
    assert len(modele.tranche.tampon) == avant


def test_pas_unique_avance_d_un_seul_pas() -> None:
    """Le pas unique avance d'exactement un pas, puis repasse en pause."""
    modele = ModeleFenetre()
    modele.appliquer_commande(Commande(nom="pause"))
    _avancer(modele, 5)
    avant = len(modele.tranche.tampon)
    modele.appliquer_commande(Commande(nom="pas_unique"))
    _avancer(modele, 5)
    assert len(modele.tranche.tampon) == avant + 1


def test_pas_cycle_avance_d_un_cycle_complet() -> None:
    """Le pas de cycle avance d'exactement un cycle respiratoire."""
    modele = ModeleFenetre()
    modele.appliquer_commande(Commande(nom="pause"))
    avant = len(modele.tranche.tampon)
    modele.appliquer_commande(Commande(nom="pas_cycle"))
    n = modele.tranche.pas_par_cycle()
    _avancer(modele, n + 10)
    assert len(modele.tranche.tampon) == avant + n


def test_reprendre_relance_la_marche_continue() -> None:
    """La reprise réarme la marche continue après une pause."""
    modele = ModeleFenetre()
    modele.appliquer_commande(Commande(nom="pause"))
    modele.appliquer_commande(Commande(nom="reprendre"))
    _avancer(modele, 30)
    assert len(modele.tranche.tampon) == 30


# ---------------------------------------------------------------------------
# G6.4 — défilement arrière.
# ---------------------------------------------------------------------------
def test_defilement_arriere_restitue_l_historique() -> None:
    """Reculer le curseur restitue exactement un échantillon passé (G6.4)."""
    modele = ModeleFenetre()
    _avancer(modele, 300)
    attendu = modele.tranche.tampon.a_rebours(100).en_dict()
    modele.appliquer_commande(Commande(nom="reculer", arguments=(("n", 100),)))
    assert modele.curseur.decalage == 100
    obtenu = modele.echantillon_relecture()
    # Restitution exacte, à la seule conversion clinique près.
    for nom, valeur in attendu.items():
        assert obtenu[nom] == pytest.approx(convertir_clinique(nom, valeur))


def test_retour_au_present() -> None:
    """La commande « présent » ramène le curseur sur le dernier échantillon."""
    modele = ModeleFenetre()
    _avancer(modele, 200)
    modele.appliquer_commande(Commande(nom="reculer", arguments=(("n", 50),)))
    modele.appliquer_commande(Commande(nom="avancer", arguments=(("n", 10),)))
    assert modele.curseur.decalage == 40
    modele.appliquer_commande(Commande(nom="au_present"))
    assert modele.curseur.decalage == 0


# ---------------------------------------------------------------------------
# M6.2/M6.3 — synoptique généré, couches commutables.
# ---------------------------------------------------------------------------
def test_synoptique_genere_depuis_la_topologie() -> None:
    """La scène provient de la topologie : composants et arêtes non vides (G6.1)."""
    modele = ModeleFenetre()
    assert len(modele.scene.noeuds) > 10
    assert len(modele.scene.aretes) > 0
    # Les couches déclarées sont un sous-ensemble des couches du synoptique.
    assert modele.scene.couches() <= set(COUCHES_SYNOPTIQUE)


def test_bascule_de_couche_depuis_l_ihm() -> None:
    """Une commande d'IHM active/désactive une couche du synoptique (G6.7)."""
    modele = ModeleFenetre()
    assert modele.couches.est_active("pneumatique")
    modele.appliquer_commande(
        Commande(nom="basculer_couche", arguments=(("couche", "surete"),))
    )
    assert modele.couches.est_active("surete")
    modele.appliquer_commande(
        Commande(nom="basculer_couche", arguments=(("couche", "surete"),))
    )
    assert not modele.couches.est_active("surete")


def test_inspection_d_un_composant_du_synoptique() -> None:
    """Tout composant de la scène est inspectable (ports, type, couche — M6.4)."""
    modele = ModeleFenetre()
    identifiant = modele.scene.noeuds[0].identifiant
    vue = modele.inspecter(identifiant)
    assert vue["identifiant"] == identifiant
    assert vue["type"]
    assert vue["couche"] in COUCHES_SYNOPTIQUE
    assert isinstance(vue["ports"], list)


def test_commande_inconnue_est_rejetee() -> None:
    """Une commande non reconnue est signalée, jamais appliquée silencieusement."""
    modele = ModeleFenetre()
    assert modele.appliquer_commande(Commande(nom="commande_inexistante")) is False


# ---------------------------------------------------------------------------
# M6.1 — pont noyau/IHM.
# ---------------------------------------------------------------------------
def test_instantanes_publies_sont_immuables() -> None:
    """L'IHM lit un instantané gelé : elle ne peut pas muter l'état du noyau."""
    modele = ModeleFenetre()
    _avancer(modele, 10)
    dernier = modele.tranche.tampon.dernier()
    assert dernier is not None
    instantane = modele.pont.publier(dernier.temps, dernier.en_dict())
    # `en_dict` retourne une copie : la muter ne change pas l'instantané.
    copie = instantane.en_dict()
    copie["pression_vraie"] = 1.0e9
    assert instantane.valeur("pression_vraie") != 1.0e9
    with pytest.raises(AttributeError):
        instantane.temps = 0.0  # type: ignore[misc]


def test_file_de_commandes_ne_bloque_jamais_le_noyau() -> None:
    """Une file saturée rejette les commandes au lieu de bloquer (M6.1)."""
    modele = ModeleFenetre()
    acceptees = sum(
        modele.pont.pousser_commande(Commande(nom="pause")) for _ in range(1000)
    )
    # Une partie est rejetée (file bornée), sans exception ni blocage.
    assert 0 < acceptees <= modele.pont.taille_file_commandes


def test_series_affichees_sont_bornees_par_la_fenetre_glissante() -> None:
    """Les séries tracées ne croissent pas indéfiniment (fenêtre glissante)."""
    modele = ModeleFenetre()
    for _ in range(4000):
        modele.pas_noyau(modele.pont, 0.0)
        dernier = modele.tranche.tampon.dernier()
        assert dernier is not None
        modele.pont.publier(dernier.temps, dernier.en_dict())
        modele.rafraichir_series()
    for _titre, cle_vraie, _cle_mesuree in PANNEAUX:
        serie = modele.series[cle_vraie]
        assert serie
        etendue = serie[-1][0] - serie[0][0]
        assert etendue <= FENETRE_AFFICHAGE + 1.0e-9


def test_texte_etat_resume_la_situation() -> None:
    """La ligne d'état mentionne le temps, le mode et la position du curseur."""
    modele = ModeleFenetre()
    _avancer(modele, 100)
    texte = modele.texte_etat()
    assert "en marche" in texte
    assert "présent" in texte
    modele.appliquer_commande(Commande(nom="pause"))
    assert "en pause" in modele.texte_etat()


# ---------------------------------------------------------------------------
# Équivalence interactif ↔ scripté.
# ---------------------------------------------------------------------------
def test_interactif_equivaut_a_executer_cycles() -> None:
    """Le mode interactif pas à pas reproduit exactement ``executer_cycles``.

    Les deux chemins partagent ``avancer_un_pas`` et appliquent la même
    correction cycle à cycle ; leurs traces doivent donc coïncider bit à bit.
    """
    nb_cycles = 3
    scripte = construire_tranche_demo()
    scripte.executer_cycles(nb_cycles)
    attendu = np.array([v for _, v in scripte.courbes()["volume_vrai"]])

    modele = ModeleFenetre()
    _avancer(modele, nb_cycles * modele.tranche.pas_par_cycle())
    obtenu = np.array([v for _, v in modele.tranche.courbes()["volume_vrai"]])

    assert obtenu.shape == attendu.shape
    np.testing.assert_allclose(obtenu, attendu, rtol=0.0, atol=0.0)
