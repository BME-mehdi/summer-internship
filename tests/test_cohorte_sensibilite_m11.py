"""Vérification M11 — cohorte virtuelle et analyse de sensibilité (G11.x).

* G11.1/G11.2 : chaque grandeur d'intérêt possède une bande de confiance.
* G11.3 : classement de Sobol pour au moins deux sorties.
* G11.4 : déterminisme par graine préservé sous exécution parallèle.
* G11.5 : distributions non sourcées marquées `a_verifier`.
"""

from __future__ import annotations

import numpy as np

from respirateur.physio.cohorte import (
    ARCHETYPES,
    echantillonner_patient,
    generer_cohorte,
)
from respirateur.references import charger_references
from verification.sensibilite import (
    Parametre,
    SurrogatProcessusGaussien,
    indices_sobol,
    propager_monte_carlo,
)


# ---------------------------------------------------------------------------
# Cohorte : couverture des archétypes et déterminisme parallèle (M11.1, G11.4).
# ---------------------------------------------------------------------------
def test_cohorte_couvre_les_huit_archetypes() -> None:
    """La cohorte couvre les huit archétypes exigés (M11.1)."""
    attendus = {
        "nouveau_ne", "enfant", "adulte_normal", "adulte_obese",
        "sdra", "bpco", "pneumoperitoine", "bronchospasme",
    }
    assert set(ARCHETYPES) == attendus
    cohorte = generer_cohorte(n_par_archetype=3)
    presents = {p.archetype for p in cohorte}
    assert presents == attendus
    assert len(cohorte) == 8 * 3


def test_patient_parametres_positifs() -> None:
    """Compliance et résistance échantillonnées sont strictement positives."""
    refs = charger_references()
    for archetype in ARCHETYPES:
        p = echantillonner_patient(archetype, 0, refs)
        assert p.compliance > 0.0
        assert p.resistance > 0.0


def test_determinisme_par_graine_independant_de_l_ordre() -> None:
    """G11.4 — un patient donné est identique quels que soient l'ordre et le lot.

    La graine est dérivée de (graine_base, archétype, indice) : générer la
    cohorte deux fois, ou dans des tailles de lot différentes, donne les mêmes
    patients — condition du déterminisme sous parallélisme.
    """
    refs = charger_references()
    c1 = generer_cohorte(n_par_archetype=5, graine_base=42, refs=refs)
    c2 = generer_cohorte(n_par_archetype=5, graine_base=42, refs=refs)
    assert c1 == c2
    # Un patient d'indice 2 est le même qu'on génère 3 ou 10 patients par archétype.
    petit = generer_cohorte(n_par_archetype=3, graine_base=42, refs=refs)
    grand = generer_cohorte(n_par_archetype=10, graine_base=42, refs=refs)

    def patient(cohorte, archetype, indice):
        return next(p for p in cohorte if p.archetype == archetype and p.indice == indice)

    for archetype in ARCHETYPES:
        assert patient(petit, archetype, 2) == patient(grand, archetype, 2)


def test_graines_distinctes_donnent_patients_distincts() -> None:
    """Des graines de base différentes produisent des tirages différents."""
    refs = charger_references()
    a = echantillonner_patient("adulte_normal", 0, refs, graine_base=1)
    b = echantillonner_patient("adulte_normal", 0, refs, graine_base=2)
    assert (a.compliance, a.resistance) != (b.compliance, b.resistance)


def test_cohorte_parallele_deterministe_double_execution() -> None:
    """G11.4 — double exécution parallèle : sorties identiques (déterminisme).

    L'étude 08 exécute la cohorte via ProcessPoolExecutor ; avec des graines
    dérivées par patient, deux exécutions parallèles doivent donner exactement
    les mêmes sorties, et coïncider avec l'exécution série sur un échantillon.
    """
    from etudes.etude_08_cohorte import executer

    def cle(resultats):
        return {
            (r.archetype, r.indice): (
                round(r.vt_delivre_ml, 9),
                round(r.pression_crete_cmh2o, 9),
            )
            for r in resultats
        }

    para1 = cle(executer(n_par_archetype=1, paralleliser=True))
    para2 = cle(executer(n_par_archetype=1, paralleliser=True))
    serie = cle(executer(n_par_archetype=1, paralleliser=False))
    assert para1 == para2          # déterminisme sous parallélisme
    assert para1 == serie          # parallèle ≡ série


# ---------------------------------------------------------------------------
# Distributions non sourcées marquées a_verifier (G11.5).
# ---------------------------------------------------------------------------
def test_distributions_cohorte_marquees_a_verifier() -> None:
    """G11.5 — toute distribution de cohorte non sourcée est marquée a_verifier."""
    refs = charger_references()
    entrees_cohorte = {
        nom: e for nom, e in refs.entrees.items() if nom.startswith("cohorte_")
    }
    assert entrees_cohorte  # elles existent
    for nom, e in entrees_cohorte.items():
        assert e.statut == "a_verifier", f"{nom} devrait être a_verifier"


# ---------------------------------------------------------------------------
# Monte-Carlo : bande de confiance (G11.1/G11.2).
# ---------------------------------------------------------------------------
def test_monte_carlo_bande_de_confiance() -> None:
    """La propagation MC fournit une bande de confiance encadrant la moyenne."""
    params = (Parametre("x", 0.0, 1.0), Parametre("y", 0.0, 1.0))
    res = propager_monte_carlo(lambda p: p["x"] + p["y"], params, n=2048, graine=0)
    bas, haut = res.intervalle_confiance()
    assert bas < res.moyenne < haut
    # Pour x+y uniforme sur [0,1]², moyenne théorique = 1.
    assert abs(res.moyenne - 1.0) < 0.05


def test_monte_carlo_deterministe() -> None:
    """Le Monte-Carlo est reproductible à graine fixée (ADR-005)."""
    params = (Parametre("x", 0.0, 1.0),)
    r1 = propager_monte_carlo(lambda p: p["x"] ** 2, params, n=512, graine=3)
    r2 = propager_monte_carlo(lambda p: p["x"] ** 2, params, n=512, graine=3)
    assert r1.moyenne == r2.moyenne
    assert r1.ic_bas == r2.ic_bas


# ---------------------------------------------------------------------------
# Sobol : hiérarchisation correcte (G11.3).
# ---------------------------------------------------------------------------
def test_sobol_identifie_le_parametre_dominant() -> None:
    """Sur y = 10·x₁ + x₂, Sobol classe x₁ nettement au-dessus de x₂ (G11.3)."""
    params = (Parametre("x1", 0.0, 1.0), Parametre("x2", 0.0, 1.0))
    sobol = indices_sobol(lambda p: 10.0 * p["x1"] + p["x2"], params, n=2048, graine=0)
    classement = sobol.classement_total()
    assert classement[0][0] == "x1"
    assert sobol.total["x1"] > sobol.total["x2"]


def test_sobol_parametre_inerte_est_negligeable() -> None:
    """Un paramètre sans effet a un indice total quasi nul."""
    params = (Parametre("actif", 0.0, 1.0), Parametre("inerte", 0.0, 1.0))
    sobol = indices_sobol(lambda p: p["actif"] ** 2, params, n=2048, graine=1)
    assert sobol.total["inerte"] < 0.05
    assert sobol.total["actif"] > 0.5


def test_sobol_sortie_constante() -> None:
    """Une sortie constante donne des indices nuls, sans division par zéro."""
    params = (Parametre("x", 0.0, 1.0),)
    sobol = indices_sobol(lambda _p: 3.0, params, n=256, graine=0)
    assert sobol.total["x"] == 0.0
    assert sobol.premier_ordre["x"] == 0.0


# ---------------------------------------------------------------------------
# Surrogat par processus gaussien (M11.4).
# ---------------------------------------------------------------------------
def test_surrogat_gp_interpole_les_points_d_appui() -> None:
    """Le GP (bruit faible) reproduit fidèlement les points d'entraînement."""
    params = (Parametre("x", 0.0, 1.0),)
    rng = np.random.default_rng(0)
    xs = rng.random((15, 1))

    def f(v: np.ndarray) -> float:
        return float(np.sin(3.0 * v[0]))

    ys = np.array([f(x) for x in xs])
    gp = SurrogatProcessusGaussien(parametres=params, bruit=1e-8).ajuster(xs, ys)
    moyenne, ecart = gp.predire(xs)
    assert np.allclose(moyenne, ys, atol=1e-3)
    # L'écart-type prédictif aux points d'appui est faible.
    assert np.all(ecart < 0.1)


def test_surrogat_gp_predit_scalaire() -> None:
    """La prédiction scalaire par dictionnaire est cohérente avec la forme vectorielle."""
    params = (Parametre("a", 0.0, 2.0), Parametre("b", -1.0, 1.0))
    rng = np.random.default_rng(1)
    xs = rng.uniform([0.0, -1.0], [2.0, 1.0], size=(20, 2))
    ys = np.array([2.0 * x[0] - x[1] for x in xs])
    gp = SurrogatProcessusGaussien(parametres=params).ajuster(xs, ys)
    pred = gp.predire_scalaire({"a": 1.0, "b": 0.0})
    assert abs(pred - 2.0) < 0.5
