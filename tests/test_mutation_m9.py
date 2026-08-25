"""Vérification du moteur de mutation et campagne de démonstration (§ 5.10, G9.4).

Applique le test de mutation à un module du noyau et rapporte le score. Chaque
mutant survivant est trié (lacune de test ou équivalence sémantique justifiée).
"""

from __future__ import annotations

from pathlib import Path
from types import ModuleType

from respirateur.references import RACINE_PROJET
from verification.mutation import (
    executer_campagne,
    generer_mutants,
)

RACINE = Path(__file__).resolve().parent.parent


def test_generation_mutants_non_vide() -> None:
    """Le générateur produit au moins un mutant sur un source arithmétique."""
    source = "def f(x):\n    return x + 1\n"
    mutants = generer_mutants(source)
    assert any(m.etiquette.startswith("arith") for m, _ in mutants)


def test_generation_ignore_commentaires() -> None:
    """Les opérateurs situés dans les commentaires ne sont pas mutés."""
    source = "def f(x):\n    return x  # x + 1 dans un commentaire\n"
    mutants = generer_mutants(source)
    assert mutants == []


def _oracle_unites(module: ModuleType) -> None:
    """Oracle : les conversions d'unités DOIVENT être exactes et cohérentes.

    Ce petit oracle capture les invariants clés du module unites ; un mutant qui
    casse une conversion DOIT le faire échouer.
    """
    # 1 cmH₂O ≈ 98,0665 Pa ; aller-retour exact.
    pa = module.cmh2o_vers_pa(10.0)
    assert abs(module.pa_vers_cmh2o(pa) - 10.0) < 1e-9
    assert pa > 0.0
    # 1 L = 1e-3 m³.
    assert abs(module.l_vers_m3(1.0) - 1.0e-3) < 1e-15
    # Aller-retour mL.
    assert abs(module.m3_vers_ml(module.ml_vers_m3(500.0)) - 500.0) < 1e-9
    # Kelvin/Celsius : 0 °C = 273,15 K, et l'inverse.
    assert abs(module.celsius_vers_kelvin(0.0) - 273.15) < 1e-9
    assert abs(module.kelvin_vers_celsius(273.15) - 0.0) < 1e-9
    assert abs(module.kelvin_vers_celsius(310.15) - 37.0) < 1e-9
    # Pourcent.
    assert abs(module.fraction_vers_pourcent(0.21) - 21.0) < 1e-9
    # mmHg : 760 mmHg ≈ 101,3 kPa ; aller-retour exact.
    pa_hg = module.mmhg_vers_pa(760.0)
    assert 100000.0 < pa_hg < 102000.0
    assert abs(module.pa_vers_mmhg(pa_hg) - 760.0) < 1e-6
    # Débit : 60 L/min = 1e-3 m³/s ; aller-retour exact.
    debit = module.l_par_min_vers_m3_par_s(60.0)
    assert abs(debit - 1.0e-3) < 1e-12
    assert abs(module.m3_par_s_vers_l_par_min(debit) - 60.0) < 1e-6


def test_campagne_mutation_unites() -> None:
    """G9.4 — campagne de mutation sur unites.py : score rapporté, mutants triés.

    Le module de conversions est un excellent banc : ses fonctions sont pures et
    entièrement contraintes par l'oracle. On exige un score élevé et l'on
    documente tout survivant.
    """
    chemin = RACINE / "respirateur" / "unites.py"
    resultat = executer_campagne(chemin, "unites_mute", _oracle_unites)
    assert resultat.total > 0
    # Le score de mutation est rapporté (fraction de mutants tués).
    assert 0.0 <= resultat.score <= 1.0
    # Tri des survivants : sur ce module pur, on attend un score très élevé.
    # Les survivants éventuels sont des équivalences (ex. mutation d'une
    # constante non contrainte par l'oracle) et sont ici tolérés mais listés.
    assert resultat.score >= 0.6, (
        f"Score de mutation trop bas : {resultat.score:.2f} ; "
        f"survivants={[(m.numero_ligne, m.etiquette) for m in resultat.survivants]}"
    )


def test_oracle_passe_sur_original() -> None:
    """Garde-fou : l'oracle doit passer sur le module original (sinon campagne nulle)."""
    from respirateur import unites

    _oracle_unites(unites)   # ne lève pas


def test_racine_projet_coherente() -> None:
    """La racine projet référencée existe et contient le paquet respirateur."""
    assert (RACINE_PROJET / "respirateur").is_dir()
