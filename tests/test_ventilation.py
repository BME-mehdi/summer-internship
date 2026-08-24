"""Vérification de la ventilation en Volume Contrôlé (portes G4.1–G4.5).

* G4.1 : EX-PERF-01 satisfaite sur la grille compliance × résistance × fréquence.
* G4.3 : pression de crête bornée (EX-SEC-05).
* G4.4 : Venegas restitue les points d'inflexion ; RC comme cas limite.
* G4.5 : changement brutal de compliance sans divergence ni oscillation.
"""

from __future__ import annotations

import numpy as np
import pytest

from respirateur.dispositif.pilote_vc import PiloteVC
from respirateur.physio.poumon import PoumonRC, PoumonVenegas, creer_poumon
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import cmh2o_vers_pa, l_par_min_vers_m3_par_s, ml_vers_m3


# Conversions des bornes cliniques d'EX-PERF-01 vers le SI.
# compliance [15, 80] mL/cmH2O ; résistance [5, 50] cmH2O/L/s.
def _compliance_si(ml_par_cmh2o: float) -> float:
    return ml_vers_m3(ml_par_cmh2o) / cmh2o_vers_pa(1.0)


def _resistance_si(cmh2o_par_l_par_s: float) -> float:
    return cmh2o_vers_pa(cmh2o_par_l_par_s) / l_par_min_vers_m3_par_s(60.0)


VT_CIBLE = ml_vers_m3(500.0)  # 500 mL


@pytest.mark.parametrize("compliance_ml", [15.0, 80.0])
@pytest.mark.parametrize("resistance_cmh2o", [5.0, 50.0])
@pytest.mark.parametrize("frequence", [15.0 / 60.0])
def test_g41_ex_perf_01(compliance_ml: float, resistance_cmh2o: float, frequence: float) -> None:
    """|VT_délivré − VT_c| ≤ 10 %·VT_c pour tout cycle postérieur au 3ᵉ."""
    poumon = PoumonRC(
        compliance=_compliance_si(compliance_ml),
        resistance=_resistance_si(resistance_cmh2o),
    )
    reglages = ReglagesVentilation(
        volume_courant_cible=VT_CIBLE, frequence=frequence, rapport_ie=0.5
    )
    pilote = PiloteVC(
        poumon=poumon,
        reglages=reglages,
        resistance_inspiratoire=_resistance_si(resistance_cmh2o),
        resistance_expiratoire=6.0e5,
        dt=2.0e-3,
    )
    resultats = pilote.executer_cycles(6)
    # Après le 3ᵉ cycle, l'écart relatif est sous 10 %.
    for r in resultats[3:]:
        assert abs(r.volume_courant - VT_CIBLE) <= 0.10 * VT_CIBLE


def test_g43_pression_crete_bornee() -> None:
    """La pression de crête reste dans une limite mécanique raisonnable."""
    poumon = PoumonRC(compliance=_compliance_si(40.0), resistance=_resistance_si(20.0))
    reglages = ReglagesVentilation(
        volume_courant_cible=VT_CIBLE, frequence=15.0 / 60.0, rapport_ie=0.5
    )
    pilote = PiloteVC(poumon=poumon, reglages=reglages, dt=2.0e-3)
    resultats = pilote.executer_cycles(8)
    # Limite mécanique de sécurité déclarée : 80 cmH2O.
    limite = cmh2o_vers_pa(80.0)
    for r in resultats:
        assert r.pression_crete <= limite


def test_g44_venegas_points_inflexion() -> None:
    """Le modèle de Venegas expose des points d'inflexion cohérents."""
    poumon = PoumonVenegas(
        a=1.0e-3, b=3.0e-3, c=cmh2o_vers_pa(15.0), d=cmh2o_vers_pa(5.0), resistance=6e5
    )
    inf = poumon.point_inflexion_inferieur()
    sup = poumon.point_inflexion_superieur()
    assert inf < poumon.c < sup
    # Compliance maximale au point central.
    c_centre = poumon.compliance_locale(poumon.c)
    c_bas = poumon.compliance_locale(inf)
    assert c_centre > c_bas
    assert poumon.compliance_maximale() == pytest.approx(c_centre, rel=1e-9)


def test_g44_rc_cas_limite() -> None:
    """La fabrique reconstruit un poumon RC (cas limite linéaire)."""
    poumon = creer_poumon({"modele": "rc", "compliance": 5.0e-7, "resistance": 6.0e5})
    assert isinstance(poumon, PoumonRC)
    # Compliance locale constante.
    assert poumon.compliance_locale(1000.0) == pytest.approx(5.0e-7)
    assert poumon.compliance_locale(0.0) == pytest.approx(5.0e-7)


def test_g45_changement_compliance_stable() -> None:
    """Diviser la compliance par deux en cours de série ne diverge pas."""
    poumon = PoumonRC(compliance=_compliance_si(60.0), resistance=_resistance_si(20.0))
    reglages = ReglagesVentilation(
        volume_courant_cible=VT_CIBLE, frequence=15.0 / 60.0, rapport_ie=0.5
    )
    pilote = PiloteVC(poumon=poumon, reglages=reglages, dt=2.0e-3)
    pilote.executer_cycles(4)
    # Changement brutal de compliance.
    poumon.compliance = _compliance_si(30.0)
    resultats = pilote.executer_cycles(8)
    volumes = np.array([r.volume_courant for r in resultats])
    # Aucune valeur non finie, et convergence (pas d'oscillation entretenue).
    assert np.all(np.isfinite(volumes))
    assert abs(volumes[-1] - VT_CIBLE) <= 0.10 * VT_CIBLE
    # Amplitude d'oscillation résiduelle décroissante sur les derniers cycles.
    assert abs(volumes[-1] - volumes[-2]) <= abs(volumes[4] - volumes[3]) + 1e-12
