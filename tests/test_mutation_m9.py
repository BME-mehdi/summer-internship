"""Campagne de mutation multi-modules et vérification du moteur (§ 5.10, G9.4).

Le test de mutation mesure la **qualité des oracles**, pas celle du code : un
mutant survivant signale un oracle trop faible (ou une équivalence sémantique à
justifier), jamais un bug du code de production. Cette suite applique le moteur à
plusieurs modules du noyau avec des oracles renforcés jusqu'à obtenir un score de
100 % — c'est-à-dire jusqu'à ce que chaque faute injectée soit détectée.

Le score de chaque campagne est **rapporté** (affiché) et **verrouillé** par une
assertion, de sorte qu'un affaiblissement futur d'un oracle fasse échouer la CI.

Choix de conception vérifiés ici :

* les opérateurs situés dans les chaînes et commentaires ne sont pas mutés
  (mutants équivalents) — vérifié explicitement ;
* le chargement d'un module muté n'altère pas le cache d'import réel.
"""

from __future__ import annotations

import math
from pathlib import Path
from types import ModuleType

import numpy as np

from respirateur.gaz.especes import vecteur_zero
from respirateur.references import RACINE_PROJET
from verification.mutation import executer_campagne, generer_mutants

RACINE = Path(__file__).resolve().parent.parent

#: Score de mutation minimal exigé sur les modules ciblés.
SCORE_MINIMAL = 1.0


# ---------------------------------------------------------------------------
# Moteur de mutation lui-même.
# ---------------------------------------------------------------------------
def test_generation_mutants_non_vide() -> None:
    """Le générateur produit au moins un mutant sur un source arithmétique."""
    source = "def f(x):\n    return x + 1\n"
    mutants = generer_mutants(source)
    assert any(m.etiquette.startswith("arith") for m, _ in mutants)


def test_generation_ignore_commentaires() -> None:
    """Les opérateurs situés dans les commentaires ne sont pas mutés."""
    source = "def f(x):\n    return x  # x + 1 dans un commentaire\n"
    assert generer_mutants(source) == []


def test_generation_ignore_docstrings_et_chaines() -> None:
    """Un opérateur dans une docstring ou une chaîne ne crée pas de mutant.

    Sinon la campagne compterait des mutants équivalents (sans effet), ce qui
    fausserait le score à la baisse et masquerait les vrais survivants.
    """
    source = (
        'def f(x):\n'
        '    """Calcule x + 1 et renvoie le message a > b."""\n'
        '    message = "a and b, c or d"\n'
        '    return x\n'
    )
    assert generer_mutants(source) == []


def test_generation_mute_le_code_hors_chaine() -> None:
    """Le code exécutable reste muté même si des chaînes voisines ne le sont pas."""
    source = 'def f(x):\n    """x + 1 en doc."""\n    return x + 1\n'
    mutants = generer_mutants(source)
    assert len(mutants) == 1
    assert mutants[0][0].numero_ligne == 3


def test_chargement_mute_ne_pollue_pas_le_cache() -> None:
    """Charger un module muté ne modifie pas le module réel importé."""
    import respirateur.unites as reel

    avant = reel.cmh2o_vers_pa(10.0)

    def oracle(module: ModuleType) -> None:
        assert module.cmh2o_vers_pa(10.0) > 0.0

    executer_campagne(RACINE / "respirateur" / "unites.py", "unites", oracle)
    assert reel.cmh2o_vers_pa(10.0) == avant


# ---------------------------------------------------------------------------
# Campagne : unites.py (conversions pures).
# ---------------------------------------------------------------------------
def _oracle_unites(module: ModuleType) -> None:
    pa = module.cmh2o_vers_pa(10.0)
    assert abs(module.pa_vers_cmh2o(pa) - 10.0) < 1e-9
    assert pa > 0.0
    assert abs(module.l_vers_m3(1.0) - 1.0e-3) < 1e-15
    assert abs(module.m3_vers_ml(module.ml_vers_m3(500.0)) - 500.0) < 1e-9
    assert abs(module.celsius_vers_kelvin(0.0) - 273.15) < 1e-9
    assert abs(module.kelvin_vers_celsius(310.15) - 37.0) < 1e-9
    assert abs(module.fraction_vers_pourcent(0.21) - 21.0) < 1e-9
    pa_hg = module.mmhg_vers_pa(760.0)
    assert 100000.0 < pa_hg < 102000.0
    assert abs(module.pa_vers_mmhg(pa_hg) - 760.0) < 1e-6
    debit = module.l_par_min_vers_m3_par_s(60.0)
    assert abs(debit - 1.0e-3) < 1e-12
    assert abs(module.m3_par_s_vers_l_par_min(debit) - 60.0) < 1e-6


def test_campagne_mutation_unites() -> None:
    """Conversions : chaque mutation arithmétique est détectée (score 100 %)."""
    resultat = executer_campagne(
        RACINE / "respirateur" / "unites.py", "unites_mute", _oracle_unites
    )
    print("\n" + resultat.rapport())
    assert resultat.total > 0
    assert resultat.score >= SCORE_MINIMAL, resultat.rapport()


# ---------------------------------------------------------------------------
# Campagne : poumon.py (RC + Venegas).
# ---------------------------------------------------------------------------
def _oracle_poumon(m: ModuleType) -> None:
    p = m.PoumonRC(compliance=5e-7, resistance=6e5, volume_repos=1e-4)
    assert abs(p.volume(0.0) - 1e-4) < 1e-15
    assert abs(p.volume(1000.0) - (1e-4 + 5e-7 * 1000.0)) < 1e-18
    assert p.volume(1000.0) > p.volume(0.0)
    assert abs(p.compliance_locale(500.0) - 5e-7) < 1e-18

    v = m.PoumonVenegas(a=1e-4, b=3e-3, c=1000.0, d=300.0, resistance=6e5)
    assert v.volume(-5000.0) < 1e-4 + 1e-6            # asymptote basse -> a
    assert v.volume(6000.0) > 1e-4 + 3e-3 - 1e-6      # asymptote haute -> a+b
    assert abs(v.volume(1000.0) - (1e-4 + 3e-3 / 2)) < 1e-12  # centre exact
    assert v.volume(1200.0) > v.volume(800.0)
    cmax = v.compliance_maximale()
    assert abs(cmax - 3e-3 / (4.0 * 300.0)) < 1e-15
    # Compliance hors centre : distingue b·e de b/e (e ≠ 1) et le carré du dénom.
    e = math.exp(-(700.0 - 1000.0) / 300.0)
    attendu = 3e-3 * e / (300.0 * (1.0 + e) ** 2)
    assert abs(v.compliance_locale(700.0) - attendu) < 1e-15
    assert v.compliance_locale(700.0) < cmax
    assert abs(v.compliance_locale(1000.0) - cmax) < 1e-12
    assert abs(v.point_inflexion_inferieur() - 400.0) < 1e-9    # c - 2d
    assert abs(v.point_inflexion_superieur() - 1600.0) < 1e-9   # c + 2d
    assert isinstance(
        m.creer_poumon({"modele": "rc", "compliance": 5e-7, "resistance": 6e5}), m.PoumonRC
    )
    assert isinstance(
        m.creer_poumon(
            {"modele": "venegas", "a": 0.0, "b": 3e-3, "c": 1e3, "d": 3e2, "resistance": 6e5}
        ),
        m.PoumonVenegas,
    )


def test_campagne_mutation_poumon() -> None:
    """Modèles de poumon : score de mutation 100 % après renforcement des oracles."""
    resultat = executer_campagne(
        RACINE / "respirateur" / "physio" / "poumon.py", "poumon_mute", _oracle_poumon
    )
    print("\n" + resultat.rapport())
    assert resultat.total >= 10
    assert resultat.score >= SCORE_MINIMAL, resultat.rapport()


# ---------------------------------------------------------------------------
# Campagne : transport.py (advection amont + CFL + conservation).
# ---------------------------------------------------------------------------
def _oracle_transport(m: ModuleType) -> None:
    a = vecteur_zero()
    a[0] = 1.0
    b = vecteur_zero()
    b[1] = 1.0

    # Transfert quantitatif, un seul sous-pas.
    v0 = m.VolumeControle("v0", 1e-3, moles=a.copy())
    v1 = m.VolumeControle("v1", 1e-3)
    mt = m.MoteurTransport([v0, v1])
    c = m.Connexion(volume_source=0, volume_dest=1, debit=1e-4)  # v0 -> v1
    assert mt.nombre_sous_pas([c], 0.1) == 1
    tot0 = mt.total_moles_par_espece().copy()
    mt.avancer([c], 0.1)
    tot1 = mt.total_moles_par_espece()
    assert np.allclose(tot0, tot1, atol=1e-12)                 # conservation globale
    # |Q|·(n/V)·dt = 1e-4·(1/1e-3)·0,1 = 1e-2 : fige la formule *dt et *conc.
    assert abs(v1.moles[0] - 1e-2) < 1e-9
    assert abs(v0.moles[0] - (1.0 - 1e-2)) < 1e-9

    # CFL : distingue |Q|·dt/V de |Q|/(dt·V).
    assert mt.nombre_sous_pas([m.Connexion(0, 1, 1e-3)], 0.1) == 1   # 0,1 ≤ 0,25
    assert mt.nombre_sous_pas([m.Connexion(0, 1, 1e-2)], 0.1) > 1    # 1,0 > 0,25

    # Sens négatif + conservation (fige les gardes d'indice).
    v0c = m.VolumeControle("a", 1e-3)
    v1c = m.VolumeControle("b", 1e-3, moles=b.copy())
    mtn = m.MoteurTransport([v0c, v1c])
    tn0 = mtn.total_moles_par_espece().copy()
    mtn.avancer([m.Connexion(0, 1, -1e-4)], 0.1)
    assert np.allclose(tn0, mtn.total_moles_par_espece(), atol=1e-12)
    assert v0c.moles[1] > 0.0 and v1c.moles[1] < 1.0

    # Débit nul : rien ne bouge.
    v0z = m.VolumeControle("a", 1e-3, moles=a.copy())
    v1z = m.VolumeControle("b", 1e-3)
    m.MoteurTransport([v0z, v1z]).avancer([m.Connexion(0, 1, 0.0)], 0.1)
    assert np.allclose(v0z.moles, a) and np.allclose(v1z.moles, 0.0)

    # Concentration et fractions.
    vc = m.VolumeControle("c", 2e-3, moles=a.copy())
    assert abs(vc.concentration()[0] - 1.0 / 2e-3) < 1e-9
    mix = vecteur_zero()
    mix[0] = 3.0
    mix[1] = 1.0
    vf = m.VolumeControle("f", 1e-3, moles=mix)
    fr = vf.fractions()
    assert abs(fr[0] - 0.75) < 1e-12 and abs(fr[1] - 0.25) < 1e-12

    # Frontière : concentration = fractions·n_tot (grande), pas /n_tot.
    fr_o2 = vecteur_zero()
    fr_o2[0] = 1.0
    v0d = m.VolumeControle("d", 1e-3)
    mtf = m.MoteurTransport([v0d], frontieres={-1: m.Frontiere(fractions=fr_o2)})
    mtf.avancer([m.Connexion(volume_source=-1, volume_dest=0, debit=1e-4)], 0.05)
    assert v0d.moles[0] > 1e-5


def test_campagne_mutation_transport() -> None:
    """Transport d'espèces : score de mutation 100 % (conservation, sens, CFL, frontière)."""
    resultat = executer_campagne(
        RACINE / "respirateur" / "gaz" / "transport.py", "transport_mute", _oracle_transport
    )
    print("\n" + resultat.rapport())
    assert resultat.total >= 15
    assert resultat.score >= SCORE_MINIMAL, resultat.rapport()


# ---------------------------------------------------------------------------
# Garde-fous.
# ---------------------------------------------------------------------------
def test_oracle_passe_sur_original() -> None:
    """Chaque oracle doit passer sur le module original (sinon campagne nulle)."""
    from respirateur import unites
    from respirateur.gaz import transport
    from respirateur.physio import poumon

    _oracle_unites(unites)
    _oracle_poumon(poumon)
    _oracle_transport(transport)


def test_racine_projet_coherente() -> None:
    """La racine projet référencée existe et contient le paquet respirateur."""
    assert (RACINE_PROJET / "respirateur").is_dir()
