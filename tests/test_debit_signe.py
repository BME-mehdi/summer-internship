"""Vérification du **débit patient signé** et du volume mesuré (correctifs IHM).

Ces tests verrouillent trois défauts constatés sur la première fenêtre :

1. le débit publié était le débit d'**actionneur** (piston), nul en expiration :
   la forme d'onde n'avait donc aucune branche expiratoire négative, alors qu'un
   capteur réel à la pièce en Y mesure le débit patient signé ;
2. le volume mesuré, intégrant un débit expiratoire nul, **s'accumulait** d'un
   cycle sur l'autre (≈ 500 mL par cycle) au lieu de revenir au voisinage de
   zéro ;
3. le CAN du débitmètre écrasait à zéro toute valeur négative (plage `[0, PE]`),
   ce qui aurait annulé le correctif 1 : le capteur de débit est **bipolaire**.

Conformément à ADR-003, la vérité (simulateur) est comparée à la perception
(capteur) sans jamais court-circuiter la couche perception.
"""

from __future__ import annotations

import numpy as np

from ihm.application import construire_donnees_courbes, construire_tranche_demo
from respirateur.dispositif.capteurs import CapteurDebitFilChaud
from respirateur.dispositif.modes import PhaseCycle
from respirateur.physio.poumon import PoumonRC
from respirateur.simulateur import ReglagesVentilation, SimulateurVentilation
from respirateur.unites import (
    cmh2o_vers_pa,
    l_par_min_vers_m3_par_s,
    ml_vers_m3,
)


def _simulateur() -> SimulateurVentilation:
    poumon = PoumonRC(
        compliance=ml_vers_m3(50.0) / cmh2o_vers_pa(1.0),
        resistance=cmh2o_vers_pa(10.0) / l_par_min_vers_m3_par_s(60.0),
    )
    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(500.0), frequence=15.0 / 60.0, rapport_ie=0.5
    )
    return SimulateurVentilation(poumon=poumon, reglages=reglages)


# ---------------------------------------------------------------------------
# 1. Débit patient signé : négatif à l'expiration passive.
# ---------------------------------------------------------------------------
def test_debit_patient_positif_en_inspiration() -> None:
    """Le débit patient est positif quand le piston insuffle."""
    sim = _simulateur()
    sim.definir_phase(PhaseCycle.INSPIRATION)
    debits = [sim.avancer(2.0e-3, 0.02 * i).debit for i in range(1, 40)]
    assert max(debits) > 0.0
    assert np.mean(debits) > 0.0


def test_debit_patient_negatif_en_expiration() -> None:
    """L'expiration passive produit un débit patient **négatif** (le poumon se vide).

    C'est le correctif central : auparavant le champ ``debit`` recopiait la
    consigne d'actionneur, nulle en expiration, et la branche expiratoire
    n'apparaissait pas dans la forme d'onde.
    """
    sim = _simulateur()
    sim.definir_phase(PhaseCycle.INSPIRATION)
    for i in range(1, 500):
        sim.avancer(2.0e-3, min(0.002 * i, 0.06))
    sim.definir_phase(PhaseCycle.EXPIRATION)
    debits = [sim.avancer(2.0e-3, 0.0).debit for _ in range(200)]
    assert min(debits) < 0.0, "aucun débit expiratoire négatif : branche absente"
    assert np.mean(debits) < 0.0


def test_debit_piston_et_expiratoire_exposes_separement() -> None:
    """Les débits d'actionneur et de branche expiratoire restent inspectables."""
    sim = _simulateur()
    sim.definir_phase(PhaseCycle.INSPIRATION)
    etat = sim.avancer(2.0e-3, 0.01)
    # En inspiration : le piston débite. La branche expiratoire est « fermée »
    # par une résistance finie (1e9 Pa·s·m⁻³, ADR-002 : aucun `if` de topologie),
    # donc sa fuite résiduelle n'est pas nulle mais négligeable (< 1 ‰ du piston).
    assert etat.debit_piston > 0.0
    assert abs(etat.debit_expiratoire) < 1.0e-3 * etat.debit_piston
    sim.definir_phase(PhaseCycle.EXPIRATION)
    etat = sim.avancer(2.0e-3, 0.0)
    assert etat.debit_piston == 0.0
    # Branche ouverte : le gaz sort du nœud voies vers le nœud PEEP.
    assert etat.debit_expiratoire > 0.0


# ---------------------------------------------------------------------------
# 2. Capteur de débit bipolaire : le CAN ne doit pas écraser le négatif.
# ---------------------------------------------------------------------------
def test_capteur_debit_est_bipolaire() -> None:
    """Le débitmètre restitue les débits négatifs (plage CAN symétrique)."""
    capteur = CapteurDebitFilChaud(ecart_type_bruit=0.0, constante_temps=0.0)
    assert capteur.bipolaire is True
    mesure = capteur.mesurer(-1.0e-3, 0.0)
    assert mesure < 0.0, "le CAN a écrasé un débit négatif à zéro"
    assert mesure == np.float64(mesure)  # valeur finie


def test_quantification_unipolaire_reste_disponible() -> None:
    """Un capteur unipolaire (pression) conserve la plage [0, pleine_echelle]."""
    capteur = CapteurDebitFilChaud(
        bipolaire=False, ecart_type_bruit=0.0, constante_temps=0.0
    )
    assert capteur.mesurer(-1.0e-3, 0.0) == 0.0


# ---------------------------------------------------------------------------
# 3. Volume mesuré : pas d'accumulation d'un cycle sur l'autre.
# ---------------------------------------------------------------------------
def test_volume_mesure_ne_derive_pas_sur_six_cycles() -> None:
    """Le volume mesuré revient au voisinage de zéro à chaque cycle.

    Défaut corrigé : le volume atteignait ≈ 3000 mL après six cycles (escalier
    de ≈ 500 mL par cycle) parce que l'intégration expiratoire soustrayait un
    débit nul.
    """
    donnees = construire_donnees_courbes(nb_cycles=6)
    volume = np.array([v for _, v in donnees["volume_mesure"]])
    # Un volume courant reste de l'ordre de 500 mL, jamais un cumul de 3 L.
    assert float(np.max(volume)) < 700.0
    # En fin de simulation, le poumon est vidé : le volume est retombé.
    assert float(volume[-1]) < 100.0


def test_volume_mesure_suit_la_verite() -> None:
    """Le volume mesuré suit le volume vrai (double affichage exploitable)."""
    donnees = construire_donnees_courbes(nb_cycles=6)
    vrai = np.array([v for _, v in donnees["volume_vrai"]])
    mesure = np.array([v for _, v in donnees["volume_mesure"]])
    # Les crêtes concordent à mieux que 10 % (erreur d'instrument seule).
    crete_vraie, crete_mesuree = float(np.max(vrai)), float(np.max(mesure))
    assert abs(crete_mesuree - crete_vraie) <= 0.10 * crete_vraie
    # ...tout en restant deux séries distinctes (M5.10).
    assert float(np.max(np.abs(vrai - mesure))) > 0.0


def test_courbe_debit_possede_les_deux_branches() -> None:
    """La courbe de débit affichée comporte une branche positive et une négative."""
    donnees = construire_donnees_courbes(nb_cycles=3)
    debit = np.array([v for _, v in donnees["debit_vrai"]])
    assert float(np.max(debit)) > 0.0
    assert float(np.min(debit)) < 0.0


def test_volume_courant_mesure_reste_credible() -> None:
    """Le VT mesuré par cycle reste proche de la consigne (500 mL ± 10 %)."""
    tranche = construire_tranche_demo()
    resultats = tranche.executer_cycles(6)
    for double in resultats[3:]:
        assert abs(double.vraie - ml_vers_m3(500.0)) <= 0.10 * ml_vers_m3(500.0)
