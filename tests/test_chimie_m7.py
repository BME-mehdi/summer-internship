"""Vérification M7 — vaporisateur, absorbeur, pharmacocinétique (portes G7.x).

* G7.1 : courbes FA/FI comparées à des repères publiés, écart chiffré.
* G7.3 : percée de l'absorbeur à une charge cohérente avec la capacité.
* G7.4 : dessiccation → CO (desflurane) ou composé A (sévoflurane), dépendant
  de la composition de l'absorbant.
* G7.5 : effet du second gaz du N₂O mesurable.
* G7.6 : contraste d'altitude chiffré entre les deux vaporisateurs.
"""

from __future__ import annotations

import numpy as np

from bancs.bancs_gaz import banc_absorbeur, banc_vaporisateur
from etudes.etude_altitude import executer as executer_altitude
from respirateur.composants.absorbeur import AbsorbeurChauxSodee, EtatTranche
from respirateur.composants.vaporisateur import (
    VaporisateurByPassVariable,
    VaporisateurInjectionChauffee,
    pression_vapeur_saturante,
)
from respirateur.physio.pharmaco import AgentPharmaco, ModeleEger, simuler_montee_fa_fi
from respirateur.unites import PRESSION_ATMOSPHERIQUE_NORMALE


# ---------------------------------------------------------------------------
# Vaporisateur.
# ---------------------------------------------------------------------------
def test_antoine_sevoflurane_ordre_de_grandeur() -> None:
    """La pression de vapeur du sévoflurane à 20 °C est ~21 kPa (≈157 mmHg)."""
    p = pression_vapeur_saturante("sevoflurane", 293.15)
    assert 18000.0 < p < 25000.0


def test_bypass_preserve_pression_partielle_en_altitude() -> None:
    """By-pass variable : pression partielle préservée, % volumique augmente (M7.2)."""
    vapo = VaporisateurByPassVariable("v", agent="sevoflurane", reglage_cadran=0.02)
    p_mer = PRESSION_ATMOSPHERIQUE_NORMALE
    p_altitude = 70100.0
    pp_mer = vapo.pression_partielle_delivree(p_mer)
    pp_alt = vapo.pression_partielle_delivree(p_altitude)
    conc_mer = vapo.concentration_delivree(p_mer)
    conc_alt = vapo.concentration_delivree(p_altitude)
    # Pression partielle largement préservée (< 5 % d'écart).
    assert abs(pp_alt - pp_mer) / pp_mer < 0.05
    # Fraction volumique nettement augmentée en altitude.
    assert conc_alt > conc_mer * 1.2


def test_injection_correction_altitude() -> None:
    """Injection chauffée : sans correction PP chute ; avec correction PP préservée."""
    inj = VaporisateurInjectionChauffee("i", agent="desflurane", reglage_cadran=0.06)
    p_alt = 70100.0
    inj.correction_altitude_active = False
    pp_sans = inj.pression_partielle_delivree(p_alt)
    inj.correction_altitude_active = True
    pp_avec = inj.pression_partielle_delivree(p_alt)
    pp_mer = VaporisateurInjectionChauffee(
        "i", agent="desflurane", reglage_cadran=0.06
    ).pression_partielle_delivree(PRESSION_ATMOSPHERIQUE_NORMALE)
    # Avec correction, la PP reste proche de celle du niveau de la mer.
    assert abs(pp_avec - pp_mer) / pp_mer < 0.02
    assert pp_sans < pp_avec


def test_vaporisateur_consomme_et_refroidit() -> None:
    """La consommation abaisse le niveau de liquide et refroidit la cuve."""
    vapo = VaporisateurByPassVariable("v", agent="sevoflurane", reglage_cadran=0.03)
    t0 = vapo.variables_observables()["temperature_cuve"]
    v0 = vapo.variables_observables()["volume_liquide"]
    for _ in range(1000):
        vapo.consommer(debit_gaz_frais=5.0e-5, dt=0.1)
    assert vapo.variables_observables()["volume_liquide"] < v0  # type: ignore[operator]
    assert vapo.variables_observables()["temperature_cuve"] < t0  # type: ignore[operator]


def test_banc_vaporisateur_croissant() -> None:
    """La concentration délivrée croît avec le cadran (G7.2)."""
    courbe = banc_vaporisateur()
    for i in range(len(courbe.debits)):
        serie = courbe.concentrations[i]
        assert np.all(np.diff(serie) >= -1e-9)  # monotone croissante


# ---------------------------------------------------------------------------
# Absorbeur.
# ---------------------------------------------------------------------------
def test_absorbeur_percee_coherente_capacite() -> None:
    """G7.3 — la percée survient à une charge proche de la capacité déclarée."""
    courbe = banc_absorbeur(capacite_totale=4.5, co2_par_pas=0.02, nb_pas=400)
    assert not np.isnan(courbe.charge_a_percee)
    # La percée intervient dans un voisinage de la capacité (± 30 %).
    assert 0.7 * 4.5 <= courbe.charge_a_percee <= 1.3 * 4.5


def test_absorbeur_front_progresse() -> None:
    """Le front d'absorption progresse tranche par tranche."""
    absorbeur = AbsorbeurChauxSodee("abs", capacite_totale=4.5, nb_tranches=8)
    front_initial = absorbeur.position_front()
    for _ in range(120):
        absorbeur.absorber(0.02, agent=None, moles_agent=0.0, dt=1.0)
    assert absorbeur.position_front() > front_initial


def test_dessiccation_sevoflurane_produit_compose_a() -> None:
    """G7.4 — absorbant desséché + sévoflurane → composé A (avec hydroxydes forts)."""
    absorbeur = AbsorbeurChauxSodee("abs", fraction_hydroxydes_forts=0.03)
    absorbeur.dessecher(hydratation_cible=0.0)
    for _ in range(100):
        absorbeur.absorber(0.01, agent="sevoflurane", moles_agent=1.0e-3, dt=1.0)
    assert absorbeur.compose_a_total() > 0.0
    assert absorbeur.co_total() == 0.0


def test_dessiccation_desflurane_produit_co() -> None:
    """G7.4 — absorbant desséché + desflurane → CO (avec hydroxydes forts)."""
    absorbeur = AbsorbeurChauxSodee("abs", fraction_hydroxydes_forts=0.03)
    absorbeur.dessecher(hydratation_cible=0.0)
    for _ in range(100):
        absorbeur.absorber(0.01, agent="desflurane", moles_agent=1.0e-3, dt=1.0)
    assert absorbeur.co_total() > 0.0


def test_absorbant_sans_koh_supprime_toxiques() -> None:
    """G7.4 — sans hydroxydes forts, la production toxique s'effondre."""
    absorbeur = AbsorbeurChauxSodee("abs", fraction_hydroxydes_forts=0.0)
    absorbeur.dessecher(hydratation_cible=0.0)
    for _ in range(100):
        absorbeur.absorber(0.01, agent="sevoflurane", moles_agent=1.0e-3, dt=1.0)
    assert absorbeur.compose_a_total() == 0.0


def test_dessiccation_marque_etat_toxique() -> None:
    """L'état ProductionToxique est atteint en présence d'agent (§ 5.13)."""
    absorbeur = AbsorbeurChauxSodee("abs", fraction_hydroxydes_forts=0.03)
    absorbeur.dessecher(hydratation_cible=0.0)
    absorbeur.absorber(0.01, agent="sevoflurane", moles_agent=1.0e-3, dt=1.0)
    etats = {t.etat for t in absorbeur.tranches}
    assert EtatTranche.PRODUCTION_TOXIQUE in etats


# ---------------------------------------------------------------------------
# Pharmacocinétique.
# ---------------------------------------------------------------------------
def _agent_sevo() -> AgentPharmaco:
    return AgentPharmaco("sevoflurane", partage_sang_gaz=0.65, partage_tissu_sang=1.7, mac=0.021)


def _agent_desf() -> AgentPharmaco:
    return AgentPharmaco("desflurane", partage_sang_gaz=0.42, partage_tissu_sang=1.3, mac=0.060)


def test_fa_fi_monte_vers_un() -> None:
    """G7.1 — FA/FI croît de façon monotone vers 1 et reste ≤ 1."""
    modele = ModeleEger(agent=_agent_sevo(), fraction_inspiree=0.02)
    trace = simuler_montee_fa_fi(modele, duree=600.0, dt=1.0)
    fa_fi = trace[:, 1]
    assert fa_fi[0] < fa_fi[-1]
    assert fa_fi[-1] <= 1.0 + 1e-9
    assert fa_fi[-1] > 0.3


def test_agent_moins_soluble_monte_plus_vite() -> None:
    """G7.1 — un agent moins soluble (desflurane) a un FA/FI plus rapide."""
    m_sevo = ModeleEger(agent=_agent_sevo(), fraction_inspiree=0.02)
    m_desf = ModeleEger(agent=_agent_desf(), fraction_inspiree=0.06)
    t_sevo = simuler_montee_fa_fi(m_sevo, duree=120.0, dt=1.0)
    t_desf = simuler_montee_fa_fi(m_desf, duree=120.0, dt=1.0)
    # À 120 s, le desflurane (moins soluble) atteint un FA/FI plus élevé.
    assert t_desf[-1, 1] > t_sevo[-1, 1]


def test_effet_second_gaz_n2o() -> None:
    """G7.5 — la présence de N₂O accélère la montée de FA du second agent."""
    sans = ModeleEger(agent=_agent_sevo(), fraction_inspiree=0.02, fraction_n2o=0.0)
    avec = ModeleEger(agent=_agent_sevo(), fraction_inspiree=0.02, fraction_n2o=0.6)
    fa_sans = simuler_montee_fa_fi(sans, duree=60.0, dt=1.0)[-1, 1]
    fa_avec = simuler_montee_fa_fi(avec, duree=60.0, dt=1.0)[-1, 1]
    assert fa_avec > fa_sans


def test_fraction_mac() -> None:
    """Le rapport à la MAC est cohérent avec la fraction alvéolaire."""
    modele = ModeleEger(agent=_agent_sevo(), fraction_inspiree=0.021)
    simuler_montee_fa_fi(modele, duree=1200.0, dt=1.0)
    # À l'équilibre partiel, la fraction en MAC est de l'ordre de l'unité.
    assert modele.fraction_mac() > 0.3


# ---------------------------------------------------------------------------
# Étude d'altitude (G7.6).
# ---------------------------------------------------------------------------
def test_contraste_altitude_chiffre() -> None:
    """G7.6 — le contraste d'altitude entre les deux vaporisateurs est chiffré."""
    lignes = executer_altitude(cadran=0.02)
    mer = next(li for li in lignes if li.altitude == "niveau_mer")
    haute = next(li for li in lignes if li.altitude == "3000_m")
    # By-pass : PP préservée en altitude.
    assert abs(haute.pp_bypass - mer.pp_bypass) / mer.pp_bypass < 0.05
    # Injection sans correction : PP chute nettement en altitude.
    assert haute.pp_injection_sans_corr < mer.pp_injection_sans_corr * 0.85
    # Injection avec correction : PP restaurée.
    assert haute.pp_injection_avec_corr > haute.pp_injection_sans_corr
