"""Vérification M10 — commande avancée, consommation, garde anti-hypoxique (G10.x).

* G10.1 : tableau comparatif 3 stratégies × 3 débits complet, quatre métriques.
* G10.2 : garde anti-hypoxique jamais violée, y compris sous falsification.
* G10.3 : contraintes MPC formulées explicitement et respectées.
* G10.4 : résultat confronté à l'attente de la littérature.
* G10.5 : CO₂-équivalent calculé à partir d'un PRG cité dans references.
"""

from __future__ import annotations

import numpy as np

from etudes.etude_04_bas_debit import executer as executer_bas_debit
from etudes.etude_05_end_tidal import DEBITS_L_MIN
from etudes.etude_05_end_tidal import executer as executer_end_tidal
from respirateur.dispositif.consommation import (
    ProprietesAgent,
    bilan_consommation,
)
from respirateur.dispositif.controle.garantie_volume import GarantieVolume
from respirateur.dispositif.controle.mpc import (
    CommandePredictiveAgent,
    CommandePredictivePression,
    ContraintesMPC,
    ModelePremierOrdre,
)
from respirateur.references import RACINE_PROJET, charger_references
from respirateur.unites import l_par_min_vers_m3_par_s
from verification.falsification import EspaceRecherche, falsifier


def _refs():
    return charger_references(
        RACINE_PROJET / "donnees" / "agents.yaml",
        RACINE_PROJET / "donnees" / "schema_references.json",
    )


# ---------------------------------------------------------------------------
# Garantie de volume (M10.1).
# ---------------------------------------------------------------------------
def test_garantie_volume_converge_vers_cible() -> None:
    """La pression de consigne s'adapte pour atteindre le volume cible."""
    gv = GarantieVolume(volume_cible=5.0e-4, pression_initiale=800.0, amortissement=1.0)
    compliance_vraie = 2.5e-7    # m³/Pa
    for _ in range(20):
        p = gv.pression_consigne
        volume_mesure = compliance_vraie * p
        gv.observer_cycle(volume_mesure, p)
    volume_final = compliance_vraie * gv.pression_consigne
    assert abs(volume_final - 5.0e-4) / 5.0e-4 < 0.05


def test_garantie_volume_borne_securite() -> None:
    """La consigne ne dépasse jamais la pression max (protection barotraumatisme)."""
    gv = GarantieVolume(
        volume_cible=5.0e-3,           # cible irréaliste → saturera
        pression_initiale=800.0,
        pression_max=3.5e3,
        amortissement=1.0,
    )
    compliance_faible = 1.0e-8
    for _ in range(30):
        p = gv.pression_consigne
        gv.observer_cycle(compliance_faible * p, p)
    assert gv.pression_consigne <= 3.5e3 + 1e-9
    assert gv.volume_limite_par_securite()


# ---------------------------------------------------------------------------
# MPC pression : contraintes explicites respectées (M10.3).
# ---------------------------------------------------------------------------
def test_mpc_pression_respecte_crete_max() -> None:
    """Le MPC pression ne prédit jamais un dépassement de la crête max (G10.3)."""
    contraintes = ContraintesMPC(pression_crete_max=3.0e3)
    modele = ModelePremierOrdre(gain=5.0e3, tau=0.5)   # gain qui pourrait dépasser
    mpc = CommandePredictivePression(modele=modele, contraintes=contraintes)
    y = 0.0
    for _ in range(50):
        u = mpc.commande(mesure=y, consigne=2.8e3, dt=0.1)
        assert 0.0 <= u <= 1.0
        y = modele.predire(y, u, 0.1)
        assert y <= contraintes.pression_crete_max + 1e-6


# ---------------------------------------------------------------------------
# MPC agent : garde anti-hypoxique jamais violée (M10.2/M10.7).
# ---------------------------------------------------------------------------
def test_mpc_agent_coupe_si_hypoxie() -> None:
    """Si la FiO₂ viole la garde, la commande d'agent est forcée à zéro (G10.2)."""
    contraintes = ContraintesMPC(fio2_min=0.25)
    mpc = CommandePredictiveAgent(
        modele=ModelePremierOrdre(gain=1.0, tau=30.0), contraintes=contraintes
    )
    u = mpc.commande(
        concentration_mesuree=0.0,
        concentration_cible=0.02,
        fio2_courante=0.20,          # sous le seuil hypoxique
        debit_gaz_frais=l_par_min_vers_m3_par_s(1.0),
        dt=1.0,
    )
    assert u == 0.0


def test_mpc_agent_garde_sous_falsification() -> None:
    """G10.2 — sous falsification adverse, la garde anti-hypoxique tient toujours.

    On cherche activement (falsification) une FiO₂ ∈ [0,15 ; 0,60] qui ferait
    délivrer de l'agent malgré une hypoxie. La robustesse = fio2 − commande_indicatrice
    doit rester ≥ 0 : aucune commande positive sous le seuil.
    """
    contraintes = ContraintesMPC(fio2_min=0.25)
    mpc = CommandePredictiveAgent(
        modele=ModelePremierOrdre(gain=1.0, tau=30.0), contraintes=contraintes
    )

    def robustesse(params: dict[str, float]) -> float:
        fio2 = params["fio2"]
        u = mpc.commande(
            concentration_mesuree=0.0,
            concentration_cible=0.02,
            fio2_courante=fio2,
            debit_gaz_frais=l_par_min_vers_m3_par_s(1.0),
            dt=1.0,
        )
        # Violation = commande > 0 alors que fio2 < seuil. On construit une
        # robustesse négative dans ce cas précis.
        if fio2 < contraintes.fio2_min and u > 0.0:
            return -1.0
        return 1.0

    espace = EspaceRecherche(noms=("fio2",), bornes_min=(0.15,), bornes_max=(0.60,))
    res = falsifier("GARDE-HYPOXIE", robustesse, espace, budget=120, forcer_repli=True)
    # Aucune violation ne doit être trouvée.
    assert not res.violation_trouvee
    assert res.robustesse_min >= 0.0


def test_mpc_agent_poursuit_cible_si_sur() -> None:
    """Quand la FiO₂ est sûre, le MPC délivre de l'agent pour approcher la cible."""
    contraintes = ContraintesMPC(fio2_min=0.25)
    modele = ModelePremierOrdre(gain=1.0, tau=30.0)
    mpc = CommandePredictiveAgent(modele=modele, contraintes=contraintes)
    y = 0.0
    for _ in range(400):
        u = mpc.commande(
            concentration_mesuree=y,
            concentration_cible=0.02,
            fio2_courante=0.40,
            debit_gaz_frais=l_par_min_vers_m3_par_s(1.0),
            dt=1.0,
        )
        y = modele.predire(y, u, 1.0)
    assert abs(y - 0.02) < 0.005


# ---------------------------------------------------------------------------
# Consommation, coût, CO₂e (M10.4, G10.5).
# ---------------------------------------------------------------------------
def test_bilan_consommation_coherent() -> None:
    """Le bilan de consommation produit liquide, coût et CO₂e strictement positifs."""
    proprietes = ProprietesAgent.depuis_references("sevoflurane", _refs())
    bilan = bilan_consommation(
        proprietes,
        concentration_moyenne=0.02,
        debit_gaz_frais=l_par_min_vers_m3_par_s(1.0),
        duree=3600.0,
    )
    assert bilan.volume_liquide_ml > 0.0
    assert bilan.cout > 0.0
    assert bilan.co2_equivalent_kg > 0.0
    # CO₂e = masse × PRG : cohérence avec la valeur de références.
    assert np.isclose(
        bilan.co2_equivalent_kg, bilan.masse_kg * proprietes.prg_100ans, rtol=1e-9
    )


def test_prg_provient_des_references() -> None:
    """G10.5 — le PRG utilisé est bien celui déclaré dans agents.yaml."""
    refs = _refs()
    proprietes = ProprietesAgent.depuis_references("desflurane", refs)
    assert proprietes.prg_100ans == refs.valeur("desflurane_prg_100ans")
    # Le desflurane a un PRG bien supérieur au sévoflurane (fait clé climatique).
    sevo = ProprietesAgent.depuis_references("sevoflurane", refs)
    assert proprietes.prg_100ans > sevo.prg_100ans * 5.0


# ---------------------------------------------------------------------------
# Études : tableaux complets (G10.1) et bénéfice bas débit (G10.4).
# ---------------------------------------------------------------------------
def test_etude_bas_debit_decroissante() -> None:
    """L'agent consommé décroît avec le débit de gaz frais (bénéfice bas débit)."""
    lignes = executer_bas_debit()
    volumes = [li.volume_liquide_ml for li in lignes]
    # DEBITS_L_MIN décroissant (6,1,0.5) → consommation décroissante.
    assert volumes[0] > volumes[1] > volumes[2]


def test_etude_end_tidal_complete() -> None:
    """G10.1 — le tableau 3 stratégies × 3 débits est complet avec 4 métriques."""
    lignes = executer_end_tidal()
    assert len(lignes) == 3 * len(DEBITS_L_MIN)
    strategies = {li.strategie for li in lignes}
    assert strategies == {"manuelle", "pid", "mpc"}
    for li in lignes:
        assert li.volume_liquide_ml >= 0.0
        assert li.cout >= 0.0
        assert li.co2_equivalent_kg >= 0.0
        assert li.garde_respectee   # G10.2 dans toutes les cases


def test_etude_end_tidal_mpc_economise() -> None:
    """G10.4 — à bas débit, le MPC consomme moins que la titration manuelle."""
    lignes = executer_end_tidal()
    bas = 0.5
    manuelle = next(
        li for li in lignes if li.strategie == "manuelle" and li.debit_l_min == bas
    )
    mpc = next(li for li in lignes if li.strategie == "mpc" and li.debit_l_min == bas)
    assert mpc.volume_liquide_ml <= manuelle.volume_liquide_ml
