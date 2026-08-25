"""Relations métamorphiques sous ``hypothesis`` (§ 5.10, M9.3, porte G9.3).

Les sept relations exigées sont vérifiées sur des cas générés. Chaque test porte
``@settings(max_examples=…)`` pour totaliser **≥ 1000 cas générés** sur
l'ensemble des relations (G9.3).
"""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from verification.metamorphique import (
    co2_inspire_selon_epuisement,
    lavage_agent,
    ventilation_minute,
    volume_courant_selon_gaz_frais,
    volume_delivre_selon_fuite,
    volume_pression_controlee,
)

# ≥ 1000 cas au total : 150 × 7 relations = 1050 (G9.3).
PARAMS = settings(max_examples=150, deadline=None)


# ---------------------------------------------------------------------------
# R1 — ↑compliance ⟹ ↑volume délivré (pression contrôlée), monotone.
# ---------------------------------------------------------------------------
@PARAMS
@given(
    c1=st.floats(1.0e-9, 5.0e-8),
    delta=st.floats(1.0e-10, 2.0e-8),
    pmot=st.floats(500.0, 3000.0),
)
def test_r1_compliance_monotone(c1: float, delta: float, pmot: float) -> None:
    v1 = volume_pression_controlee(c1, pmot)
    v2 = volume_pression_controlee(c1 + delta, pmot)
    assert v2 >= v1


# ---------------------------------------------------------------------------
# R2 — ×2 fréquence à VT constant ⟹ ×2 ventilation minute.
# ---------------------------------------------------------------------------
@PARAMS
@given(vt=st.floats(1.0e-4, 8.0e-4), f=st.floats(0.1, 1.0))
def test_r2_frequence_double(vt: float, f: float) -> None:
    vm1 = ventilation_minute(vt, f)
    vm2 = ventilation_minute(vt, 2.0 * f)
    assert np.isclose(vm2, 2.0 * vm1, rtol=1e-9)


# ---------------------------------------------------------------------------
# R3 — topologie découplée : varier le gaz frais ⟹ VT inchangé.
# ---------------------------------------------------------------------------
@PARAMS
@given(
    q1=st.floats(0.5, 6.0),
    q2=st.floats(0.5, 6.0),
    vt=st.floats(1.0e-4, 8.0e-4),
)
def test_r3_decouple_invariant(q1: float, q2: float, vt: float) -> None:
    v1 = volume_courant_selon_gaz_frais(q1, vt, decouple=True)
    v2 = volume_courant_selon_gaz_frais(q2, vt, decouple=True)
    assert np.isclose(v1, v2, rtol=1e-12)


# ---------------------------------------------------------------------------
# R4 — topologie non découplée : varier le gaz frais ⟹ VT modifié.
# ---------------------------------------------------------------------------
@PARAMS
@given(
    q1=st.floats(0.5, 6.0),
    dq=st.floats(0.1, 5.0),
    vt=st.floats(1.0e-4, 8.0e-4),
)
def test_r4_non_decouple_varie(q1: float, dq: float, vt: float) -> None:
    v1 = volume_courant_selon_gaz_frais(q1, vt, decouple=False)
    v2 = volume_courant_selon_gaz_frais(q1 + dq, vt, decouple=False)
    assert v2 > v1   # strictement : le gaz frais s'ajoute


# ---------------------------------------------------------------------------
# R5 — ↑épuisement de l'absorbant ⟹ ↑CO₂ inspiré, jamais décroissant.
# ---------------------------------------------------------------------------
@PARAMS
@given(f1=st.floats(0.0, 1.0), df=st.floats(0.0, 1.0))
def test_r5_epuisement_monotone(f1: float, df: float) -> None:
    f2 = min(f1 + df, 1.0)
    co2_1 = co2_inspire_selon_epuisement(f1)
    co2_2 = co2_inspire_selon_epuisement(f2)
    assert co2_2 >= co2_1 - 1e-12   # non décroissant


# ---------------------------------------------------------------------------
# R6 — ↓fuite ⟹ ↑volume délivré, monotone.
# ---------------------------------------------------------------------------
@PARAMS
@given(
    vt=st.floats(1.0e-4, 8.0e-4),
    fuite=st.floats(0.0, 5.0e-8),
    reduction=st.floats(0.0, 5.0e-8),
)
def test_r6_fuite_reduite_augmente_volume(vt: float, fuite: float, reduction: float) -> None:
    fuite_reduite = max(fuite - reduction, 0.0)
    v_avec = volume_delivre_selon_fuite(vt, fuite)
    v_reduit = volume_delivre_selon_fuite(vt, fuite_reduite)
    assert v_reduit >= v_avec


# ---------------------------------------------------------------------------
# R7 — lavage de l'agent : monotone croissant et borné par la concentration.
# ---------------------------------------------------------------------------
@PARAMS
@given(
    conc=st.floats(0.005, 0.08),
    t1=st.floats(0.0, 300.0),
    dt=st.floats(0.0, 300.0),
)
def test_r7_lavage_monotone_borne(conc: float, t1: float, dt: float) -> None:
    fa1 = lavage_agent(conc, t1)
    fa2 = lavage_agent(conc, t1 + dt)
    assert fa2 >= fa1 - 1e-12          # monotone croissant
    assert fa2 <= conc + 1e-12         # borné par la concentration délivrée
