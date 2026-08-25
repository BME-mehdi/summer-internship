"""Mesure du débit du solveur — EX-PERF-03 (niveau doctoral).

Ces tests garantissent que l'affirmation de performance est **honnête et
reproductible**, non un chiffre isolé :

* le débit est mesuré sur le circuit de ventilation complet, pas seulement sur
  le réseau mono-nœud historique ;
* la conclusion est prise sur le **pire** débit observé, jamais sur la médiane ;
* la mesure est stable (dispersion bornée) et le contexte matériel est publié ;
* la réutilisation de la factorisation LU (porte G2.7) est effective, faute de
  quoi le débit ne serait pas crédible ;
* le coût croît de façon maîtrisée avec la taille du réseau (pas d'explosion
  quadratique inattendue).

Les tests emploient de petits comptes de pas pour rester rapides ; la campagne
officielle (étude 12) utilise des comptes bien plus grands.
"""

from __future__ import annotations

import pytest

from verification.performance import (
    SEUIL_EX_PERF_03,
    EnvironnementMesure,
    cas_circuit_ventilation,
    cas_rc_mono_noeud,
    cas_reseau_maille,
)


def test_circuit_complet_satisfait_ex_perf_03() -> None:
    """Le circuit de ventilation complet dépasse 1000 pas/s, même au pire.

    C'est la mesure qui compte : le journal M2 ne testait qu'un nœud, ce qui ne
    garantissait rien sur le réseau réellement intégré.
    """
    mesure = cas_circuit_ventilation(nb_pas=3_000, repetitions=3)
    assert mesure.satisfait_ex_perf_03, (
        f"pire débit {mesure.debit_min:.0f} pas/s < seuil {SEUIL_EX_PERF_03:.0f}"
    )
    assert mesure.debit_min >= SEUIL_EX_PERF_03


def test_conclusion_prise_sur_le_pire_cas() -> None:
    """`satisfait_ex_perf_03` s'appuie sur le débit minimal, non sur la médiane."""
    mesure = cas_rc_mono_noeud(nb_pas=2_000, repetitions=3)
    assert mesure.debit_min <= mesure.debit_median
    # La propriété de conformité doit refléter le minimum.
    assert mesure.satisfait_ex_perf_03 == (mesure.debit_min >= SEUIL_EX_PERF_03)


def test_mesure_est_stable() -> None:
    """La dispersion relative reste modérée : le chiffre publié est fiable.

    Une dispersion élevée signalerait une mesure polluée (préemption, gel) et
    interdirait de conclure.
    """
    mesure = cas_rc_mono_noeud(nb_pas=3_000, repetitions=4)
    assert mesure.dispersion_relative < 0.5


def test_factorisation_lu_reutilisee_sur_reseau_lineaire() -> None:
    """Un réseau linéaire à structure fixe ne refactorise qu'une fois (G2.7)."""
    mesure = cas_rc_mono_noeud(nb_pas=2_000, repetitions=2)
    assert mesure.nb_factorisations == 1


def test_circuit_refactorise_aux_commutations_de_valve() -> None:
    """Le circuit complet refactorise aux transitions de phase, pas à chaque pas.

    La valve expiratoire commute une fois par phase ; le nombre de
    factorisations doit donc être de l'ordre du nombre de phases, très inférieur
    au nombre de pas.
    """
    nb_pas = 4_000
    mesure = cas_circuit_ventilation(nb_pas=nb_pas, repetitions=1)
    assert mesure.nb_factorisations < nb_pas / 10


def test_cout_croit_de_facon_maitrisee_avec_la_taille() -> None:
    """Le débit décroît en agrandissant le réseau, mais reste au-dessus du seuil.

    Vérifie qu'il n'y a pas d'effondrement : un solveur creux bien exploité ne
    doit pas s'effondrer quadratiquement sur ces tailles modestes.
    """
    petit = cas_reseau_maille(nb_noeuds=10, nb_pas=500, repetitions=2)
    grand = cas_reseau_maille(nb_noeuds=40, nb_pas=500, repetitions=2)
    assert petit.debit_median > grand.debit_median
    assert grand.debit_min >= SEUIL_EX_PERF_03


def test_contexte_de_mesure_est_publie() -> None:
    """L'environnement (Python, numpy, BLAS) accompagne toute mesure."""
    env = EnvironnementMesure.capturer()
    rapport = env.rapport()
    assert "Python" in rapport
    assert "BLAS monofil" in rapport


def test_facteur_temps_reel_coherent() -> None:
    """Le facteur temps réel est le débit rapporté à 1000 pas/s."""
    mesure = cas_rc_mono_noeud(nb_pas=2_000, repetitions=2)
    assert mesure.facteur_temps_reel == pytest.approx(mesure.debit_median / 1000.0)


def test_boucle_incoherente_est_detectee() -> None:
    """Une boucle qui n'exécute pas le compte annoncé lève (anti-triche)."""
    from verification.performance import mesurer

    with pytest.raises(RuntimeError, match="incohérente"):
        mesurer(
            "faux",
            boucle=lambda n: n - 1,  # exécute un pas de moins qu'annoncé
            nb_pas=100,
            nb_noeuds=1,
            factorisations=lambda: 0,
            repetitions=1,
            chauffe=0,
        )
