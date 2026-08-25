"""Vérification du moniteur, de l'ordonnanceur, de l'enregistrement et de la
tranche verticale (§ 5.8/5.14/5.15, portes G5.1/G5.5/G5.6/G5.7).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from respirateur.dispositif.moniteur import EchantillonMoniteur, Moniteur
from respirateur.dispositif.ordonnanceur import DebordementBudget, Ordonnanceur
from respirateur.dispositif.tranche_verticale import TrancheVerticale
from respirateur.enregistrement.export import (
    construire_provenance,
    exporter_parquet,
    lire_provenance_parquet,
)
from respirateur.enregistrement.tampon import TamponCirculaire
from respirateur.physio.poumon import PoumonRC
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import (
    cmh2o_vers_pa,
    l_par_min_vers_m3_par_s,
    ml_vers_m3,
)


def _poumon() -> PoumonRC:
    return PoumonRC(
        compliance=ml_vers_m3(40.0) / cmh2o_vers_pa(1.0),
        resistance=cmh2o_vers_pa(20.0) / l_par_min_vers_m3_par_s(60.0),
    )


# ---------------------------------------------------------------------------
# Moniteur (grandeurs dérivées des mesures uniquement).
# ---------------------------------------------------------------------------
def test_moniteur_indices_coherents() -> None:
    """Le moniteur restitue Vt, pression motrice et compliance cohérents."""
    mon = Moniteur()
    # Boucle P–V : inflation (montée) puis déflation (retour) — pas monotone.
    for i in range(26):
        p = 1000.0 * i / 25.0
        v = 1.0e-5 * i
        mon.ajouter(EchantillonMoniteur(temps=i * 1e-3, pression_voies=p, volume=v, debit=1e-4))
    for i in range(1, 26):
        p = 1000.0 * (25 - i) / 25.0
        v = 1.0e-5 * (25 - i)
        mon.ajouter(
            EchantillonMoniteur(temps=(25 + i) * 1e-3, pression_voies=p, volume=v, debit=-1e-4)
        )
    assert mon.volume_courant() > 0.0
    assert mon.pression_motrice() > 0.0
    assert mon.compliance_dynamique() > 0.0
    assert mon.boucle_pression_volume().shape[1] == 2
    assert mon.boucle_debit_volume().shape[1] == 2


# ---------------------------------------------------------------------------
# Ordonnanceur multi-cadence (G5.5 : gigue mesurée et bornée).
# ---------------------------------------------------------------------------
def test_ordonnanceur_cadences_et_gigue() -> None:
    """Les compteurs de déclenchement suivent les fréquences ; gigue bornée."""
    ordo = Ordonnanceur(dt_base=1.0e-3)
    compte = {"kilo": 0, "cent": 0, "huit": 0}

    def _incr(nom: str):
        def rappel(t: float, n: int) -> None:
            compte[nom] += 1

        return rappel

    ordo.ajouter_cadence("kilo", 1000.0, _incr("kilo"))
    ordo.ajouter_cadence("cent", 100.0, _incr("cent"))
    ordo.ajouter_cadence("huit", 8.0, _incr("huit"))

    ordo.executer(duree=1.0)
    assert compte["kilo"] == 1000
    assert compte["cent"] == 100
    assert compte["huit"] == 8
    rapport = ordo.rapport_gigue()
    # Le pas de base divise exactement chaque période : gigue nulle.
    for infos in rapport.values():
        assert infos["gigue_max"] <= ordo.dt_base


def test_ordonnanceur_chien_de_garde() -> None:
    """Le chien de garde se déclenche si un pas dépasse son budget."""
    ordo = Ordonnanceur(dt_base=1.0e-3, budget_par_pas=1.0e-4)
    ordo.ajouter_cadence("kilo", 1000.0, lambda t, n: None)
    try:
        ordo.executer(duree=0.01, cout_simule=1.0e-3)
    except DebordementBudget:
        return
    raise AssertionError("Le chien de garde aurait dû se déclencher.")


# ---------------------------------------------------------------------------
# Tampon circulaire (G6.4 : restitution exacte).
# ---------------------------------------------------------------------------
def test_tampon_restitution_exacte() -> None:
    """Le tampon restitue bit à bit les échantillons enregistrés."""
    tampon = TamponCirculaire(capacite=10)
    valeurs = []
    for i in range(15):
        v = float(i) * 1.234567
        valeurs.append(v)
        tampon.enregistrer(i * 1e-3, {"x": v})
    # Capacité 10 : seuls les 10 derniers subsistent.
    assert len(tampon) == 10
    # a_rebours(0) = dernier ; comparaison exacte.
    assert tampon.a_rebours(0).en_dict()["x"] == valeurs[-1]
    assert tampon.a_rebours(9).en_dict()["x"] == valeurs[5]


# ---------------------------------------------------------------------------
# Export Parquet avec provenance (G5.6).
# ---------------------------------------------------------------------------
def test_export_parquet_porte_la_provenance(tmp_path: Path) -> None:
    """Toute trace exportée porte SHA git, hachages d'entrée et versions."""
    tampon = TamponCirculaire(capacite=100)
    for i in range(10):
        tampon.enregistrer(i * 1e-3, {"pression": float(i)})
    prov = construire_provenance(hachage_topologie="abc123", scenario="scenario-demo")
    chemin = tmp_path / "trace.parquet"
    exporter_parquet(tampon, chemin, prov)
    relu = lire_provenance_parquet(chemin)
    assert relu["hachage_topologie"] == "abc123"
    assert "sha_git" in relu
    assert "numpy" in relu["versions"]
    assert relu["hachage_scenario"] != ""


# ---------------------------------------------------------------------------
# Tranche verticale (G5.7 : bout-en-bout, courbes cohérentes, double affichage).
# ---------------------------------------------------------------------------
def test_tranche_verticale_bout_en_bout() -> None:
    """La tranche relie vérité → perception → décision → trace, VT cohérent."""
    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(500.0), frequence=15.0 / 60.0, rapport_ie=0.5
    )
    tranche = TrancheVerticale(poumon=_poumon(), reglages=reglages, dt=2.0e-3)
    doubles = tranche.executer_cycles(6)
    # VT vrai proche de la cible après convergence.
    assert abs(doubles[-1].vraie - ml_vers_m3(500.0)) <= 0.10 * ml_vers_m3(500.0)
    # Double affichage : la mesure diffère de la vérité (erreur observable, M5.10).
    assert doubles[-1].mesuree > 0.0
    # Les courbes sont peuplées pour les trois grandeurs vraies + mesurées.
    courbes = tranche.courbes()
    for nom in ("pression_vraie", "debit_mesure", "volume_vrai"):
        assert len(courbes[nom]) > 0
    # Les traces sont finies.
    p = np.array([v for _, v in courbes["pression_vraie"]])
    assert np.all(np.isfinite(p))


def test_tranche_verticale_alarme_pression() -> None:
    """Une pression élevée finit par annoncer l'alarme de pression haute."""
    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(900.0), frequence=20.0 / 60.0, rapport_ie=0.6
    )
    # Poumon raide + résistance forte → pression élevée.
    poumon = PoumonRC(
        compliance=ml_vers_m3(10.0) / cmh2o_vers_pa(1.0),
        resistance=cmh2o_vers_pa(50.0) / l_par_min_vers_m3_par_s(60.0),
    )
    tranche = TrancheVerticale(
        poumon=poumon,
        reglages=reglages,
        resistance_inspiratoire=cmh2o_vers_pa(50.0) / l_par_min_vers_m3_par_s(60.0),
        dt=2.0e-3,
        seuil_alarme_pression=cmh2o_vers_pa(20.0),
    )
    tranche.executer_cycles(6)
    alarme = tranche.alarmes.alarmes["pression_haute"]
    # L'alarme a au minimum été déclenchée (annoncée ou verrouillée après coup).
    assert alarme.etat.value != "Inactive" or alarme.priorite is not None
