"""Vérification de la couche perception — capteurs (§ 5.8, portes G5.4).

Contrôles : quantification bornée, déterminisme par graine, retard de transport
mesurable, dérive de capteur produisant une erreur d'affichage **quantifiée**
(G5.4), sensibilité du débitmètre à la composition (N₂O).
"""

from __future__ import annotations

import numpy as np

from respirateur.dispositif.capteurs import (
    AnalyseurAgent,
    CapnographeAspiratif,
    CapteurDebitFilChaud,
    CapteurPression,
    CelluleOxygene,
    ModeleCapteur,
)
from respirateur.gaz.especes import Espece, vecteur_zero


def test_quantification_bornee() -> None:
    """La quantification est bornée par la pleine échelle et le pas du CAN."""
    capteur = ModeleCapteur(bits_can=8, pleine_echelle=100.0, ecart_type_bruit=0.0)
    mesure = capteur.mesurer(50.0, 0.0)
    pas = 100.0 / (2**8 - 1)
    # La mesure quantifiée est un multiple entier du pas.
    assert abs(round(mesure / pas) * pas - mesure) < 1e-9
    # Saturation à la pleine échelle.
    assert capteur.mesurer(1e6, 0.01) <= 100.0 + 1e-9


def test_determinisme_par_graine() -> None:
    """Deux capteurs de même graine produisent une trace identique (ADR-005)."""
    a = CapteurPression(graine=7, ecart_type_bruit=10.0)
    b = CapteurPression(graine=7, ecart_type_bruit=10.0)
    t = 0.0
    for _ in range(200):
        t += 0.01
        assert a.mesurer(1000.0, t) == b.mesurer(1000.0, t)


def test_retard_transport_capnographe() -> None:
    """Le capnographe aspiratif a un retard total = transit + montée, positif."""
    capno = CapnographeAspiratif()
    assert capno.retard_transport > 0.0
    assert capno.retard_total() > capno.retard_transport
    # Un échelon n'atteint pas immédiatement la sortie (retard pur).
    t = 0.0
    capno.mesurer(0.0, t)
    reponse_immediate = capno.mesurer(5000.0, capno.retard_transport / 4.0)
    assert reponse_immediate < 5000.0


def test_derive_produit_erreur_quantifiee() -> None:
    """G5.4 — une dérive injectée produit une erreur d'affichage quantifiée."""
    capteur = CapteurPression(ecart_type_bruit=0.0, bits_can=16, constante_temps=0.0)
    vrai = 2000.0
    sans_derive = capteur.mesurer(vrai, 0.0)
    capteur.injecter_derive(taux_gain=0.10, offset=50.0)
    avec_derive = capteur.mesurer(vrai, 0.01)
    erreur = avec_derive - sans_derive
    # Erreur attendue = gain·vrai + offset - vrai ≈ 0,10·2000 + 50 = 250 Pa.
    assert abs(erreur - 250.0) < 5.0


def test_etalonnage_annule_derive() -> None:
    """L'étalonnage remet gain et offset à l'étalon usine."""
    capteur = CapteurPression(ecart_type_bruit=0.0, bits_can=16)
    capteur.injecter_derive(taux_gain=0.2, offset=100.0)
    capteur.etalonner()
    assert capteur.derive_gain == 1.0
    assert capteur.derive_offset == 0.0


def test_debitmetre_sensible_au_n2o() -> None:
    """Le débitmètre à fil chaud est biaisé par la présence de N₂O."""
    capteur = CapteurDebitFilChaud(ecart_type_bruit=0.0, bits_can=16, constante_temps=0.0)
    fractions = vecteur_zero()
    fractions[Espece.N2O] = 1.0
    q = 1.0e-3
    sans = capteur.mesurer(q, 0.0)
    capteur2 = CapteurDebitFilChaud(ecart_type_bruit=0.0, bits_can=16, constante_temps=0.0)
    avec = capteur2.mesurer_avec_composition(q, fractions, 0.0)
    assert avec > sans


def test_cellule_oxygene_vieillit() -> None:
    """Le vieillissement de la cellule d'O₂ réduit son gain."""
    cellule = CelluleOxygene()
    gain_initial = cellule.derive_gain
    cellule.vieillir(0.05)
    assert cellule.derive_gain < gain_initial


def test_analyseur_agent_diaphonie() -> None:
    """La diaphonie N₂O biaise l'analyseur d'agent à la hausse."""
    analyseur = AnalyseurAgent(ecart_type_bruit=0.0, bits_can=16, temps_reponse=0.0)
    sans = analyseur.mesurer(3000.0, 0.0)
    analyseur2 = AnalyseurAgent(ecart_type_bruit=0.0, bits_can=16, temps_reponse=0.0)
    avec = analyseur2.mesurer_avec_diaphonie(3000.0, fraction_n2o=0.6, t=0.0)
    assert avec > sans


def test_retard_premier_ordre_converge() -> None:
    """Un filtre de premier ordre converge vers l'échelon à l'infini."""
    capteur = ModeleCapteur(
        bits_can=0, pleine_echelle=0.0, ecart_type_bruit=0.0, constante_temps=0.1
    )
    t = 0.0
    sortie = 0.0
    for _ in range(2000):
        t += 0.01
        sortie = capteur.mesurer(1.0, t)
    assert np.isclose(sortie, 1.0, atol=1e-3)
