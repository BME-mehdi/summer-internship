"""Vérification du solveur réseau MNA (portes G2.1–G2.7).

* G2.1 : expiration passive = `P₀·e^(−t/RC)` (tolérance déclarée).
* G2.2 : inflation à débit constant = rampe + saut résistif.
* G2.3 : ordre de convergence attendu (Euler implicite → ordre 1).
* G2.4 : accord avec `scipy.integrate.solve_ivp` (méthode raide BDF).
* G2.6 : la non-convergence lève une erreur explicite.
* G2.7 : la factorisation n'est refaite que sur changement de structure.
"""

from __future__ import annotations

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from respirateur.reseau.assemblage import Assembleur
from respirateur.reseau.elements import MASSE, Capacite, Resistance, SourceDebit
from respirateur.reseau.solveur import NonConvergence, SolveurReseau
from verification import analytique

P_ATM = 101325.0
R = 6.0e5          # Pa·s·m⁻³
C = 5.0e-7         # m³·Pa⁻¹  → τ = 0,3 s
P0_REL = 1500.0    # Pa relatif


def _solveur_expiration(dt_capacite_p0: float) -> tuple[SolveurReseau, Capacite]:
    """Réseau : capacité (nœud 0 → masse) déchargée via résistance vers masse."""
    cap = Capacite(noeud_a=0, noeud_b=MASSE, compliance=C, delta_p_precedent=dt_capacite_p0)
    res = Resistance(noeud_a=0, noeud_b=MASSE, valeur=R)
    solveur = SolveurReseau(
        nb_noeuds=1,
        nb_branches=0,
        pression_reference=P_ATM,
        elements=[cap, res],
    )
    return solveur, cap


def test_g21_expiration_passive() -> None:
    """La décharge simulée suit P₀·e^(−t/RC) (tolérance 1 %)."""
    dt = 1.0e-3
    solveur, _cap = _solveur_expiration(P0_REL)
    x = np.array([P_ATM + P0_REL])
    duree = 0.6
    n = int(round(duree / dt))
    erreurs = []
    for k in range(1, n + 1):
        sol = solveur.resoudre(dt, x)
        x = sol.x
        t = k * dt
        p_rel = sol.pression(0) - P_ATM
        attendu = analytique.expiration_passive(P0_REL, t, R, C)
        erreurs.append(abs(p_rel - attendu))
    # Erreur relative maximale (par rapport à P0) sous 1 %.
    assert max(erreurs) / P0_REL < 0.01


def test_g22_inflation_debit_constant() -> None:
    """Inflation d'un poumon RC (R série + C) à débit constant."""
    dt = 1.0e-4
    debit = 5.0e-4  # m³·s⁻¹
    # Nœud 0 = entrée (source de débit), nœud 1 = pression alvéolaire.
    # Source de débit injecte en 0 ; résistance 0-1 ; capacité 1-masse.
    cap = Capacite(noeud_a=1, noeud_b=MASSE, compliance=C, delta_p_precedent=0.0)
    res = Resistance(noeud_a=0, noeud_b=1, valeur=R)
    src = SourceDebit(noeud_a=MASSE, noeud_b=0, debit_impose=debit)
    solveur = SolveurReseau(
        nb_noeuds=2, nb_branches=0, pression_reference=P_ATM, elements=[src, res, cap]
    )
    x = np.array([P_ATM, P_ATM])
    duree = 0.2
    n = int(round(duree / dt))
    for _k in range(1, n + 1):
        sol = solveur.resoudre(dt, x)
        x = sol.x
    t = n * dt
    p_entree_rel = sol.pression(0) - P_ATM
    attendu = analytique.inflation_debit_constant(debit, t, R, C)
    assert p_entree_rel == pytest.approx(attendu, rel=0.02)


def test_g23_ordre_convergence() -> None:
    """L'erreur décroît avec dt à l'ordre ~1 (Euler implicite)."""
    duree = 0.3
    erreurs = []
    pas = [4e-3, 2e-3, 1e-3, 5e-4, 2.5e-4]
    for dt in pas:
        solveur, _cap = _solveur_expiration(P0_REL)
        x = np.array([P_ATM + P0_REL])
        n = int(round(duree / dt))
        for _ in range(n):
            sol = solveur.resoudre(dt, x)
            x = sol.x
        p_rel = sol.pression(0) - P_ATM
        attendu = analytique.expiration_passive(P0_REL, duree, R, C)
        erreurs.append(abs(p_rel - attendu))
    # Pente en log-log entre l'erreur et dt.
    ordre = np.polyfit(np.log(pas), np.log(erreurs), 1)[0]
    assert 0.8 < ordre < 1.3


def test_g24_accord_inter_solveur() -> None:
    """La boucle à pas fixe concorde avec solve_ivp (BDF, raide)."""
    dt = 2.5e-4
    duree = 0.3
    solveur, _cap = _solveur_expiration(P0_REL)
    x = np.array([P_ATM + P0_REL])
    n = int(round(duree / dt))
    for _ in range(n):
        sol = solveur.resoudre(dt, x)
        x = sol.x
    p_fixe = sol.pression(0) - P_ATM

    def edo(_t: float, y: np.ndarray) -> list[float]:
        return [-y[0] / (R * C)]

    ref = solve_ivp(edo, (0.0, duree), [P0_REL], method="BDF", rtol=1e-9, atol=1e-9)
    p_ref = float(ref.y[0, -1])
    assert p_fixe == pytest.approx(p_ref, rel=0.02)


def test_g26_non_convergence_explicite() -> None:
    """Un budget d'itérations nul provoque une NonConvergence explicite."""
    solveur, _cap = _solveur_expiration(P0_REL)
    solveur.max_iterations = 0
    with pytest.raises(NonConvergence):
        solveur.resoudre(1.0e-3, np.array([P_ATM + P0_REL]))


def test_g27_factorisation_cachee() -> None:
    """La factorisation n'est refaite qu'une fois pour un réseau linéaire stable."""
    solveur, _cap = _solveur_expiration(P0_REL)
    x = np.array([P_ATM + P0_REL])
    for _ in range(100):
        sol = solveur.resoudre(1.0e-3, x)
        x = sol.x
    # Réseau linéaire, structure constante : une seule factorisation.
    assert solveur.nb_factorisations == 1


def test_assembleur_source_pression() -> None:
    """L'assembleur alloue une branche par source de pression et résout."""
    asm = Assembleur(nb_noeuds=1, pression_reference=P_ATM)
    asm.ajouter(Resistance(noeud_a=0, noeud_b=MASSE, valeur=R))
    asm.ajouter_source_pression(noeud_a=0, noeud_b=MASSE, pression_imposee=1000.0)
    assert asm.nb_branches == 1
    solveur = asm.construire_solveur()
    sol = solveur.resoudre(1.0e-3, np.zeros(2))
    # La source impose P(0) − P_atm = 1000 Pa.
    assert sol.pression(0) - P_ATM == pytest.approx(1000.0, rel=1e-6)
