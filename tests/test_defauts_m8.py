"""Vérification M8 — défauts, diagnosticabilité, latences (portes G8.x).

* G8.1 : le tableau de résultats couvre tous les défauts du catalogue.
* G8.2 : chaque scénario STPA est injecté et sa détection rapportée.
* G8.3 : la matrice de diagnosticabilité identifie ≥ 1 paire aliasée.
* G8.4 : un placement de capteur minimal lève l'ambiguïté résoluble.
* G8.5 : les latences sont des distributions (médiane + étendue).
* G8.6 : la valve de découplage reproduit le cas documenté.
"""

from __future__ import annotations

from etudes.etude_06_defauts import executer as executer_defauts
from respirateur.composants.absorbeur import AbsorbeurChauxSodee
from respirateur.composants.clapet import ClapetUnidirectionnel
from respirateur.defauts.catalogue import (
    CATALOGUE,
    DefautValveDecouplage,
    catalogue_par_identifiant,
    instancier,
)
from respirateur.defauts.injecteur import InjecteurDefauts
from verification.diagnosticabilite import (
    CAPTEURS_BASE,
    AnalyseDiagnosticabilite,
)
from verification.latence_detection import distribution_latence, latence_pour_defaut


# ---------------------------------------------------------------------------
# Catalogue et signatures déclarées avant exécution (M8.1).
# ---------------------------------------------------------------------------
def test_catalogue_complet_signatures_declarees() -> None:
    """Chaque défaut déclare sa signature et son scénario STPA (M8.1)."""
    assert len(CATALOGUE) >= 11
    for entree in CATALOGUE:
        defaut = instancier(entree)
        sig = defaut.signature_attendue()
        assert sig.grandeurs_affectees
        assert defaut.scenario_stpa_associe().startswith("STPA-")


def test_scenarios_stpa_uniques() -> None:
    """Les identifiants de scénario STPA sont distincts (bouclage 1-à-1, M8.5)."""
    scenarios = [instancier(e).scenario_stpa_associe() for e in CATALOGUE]
    assert len(scenarios) == len(set(scenarios))


# ---------------------------------------------------------------------------
# Injecteur : application/réinitialisation, instant de vérité (M8.2).
# ---------------------------------------------------------------------------
def test_injecteur_active_et_reinitialise() -> None:
    """L'injecteur applique un défaut à son instant puis le retire (M8.2)."""
    absorbeur = AbsorbeurChauxSodee("abs")
    entree = catalogue_par_identifiant()["absorbant_epuise"]
    defaut = instancier(entree, instant_declenchement=5.0)
    injecteur = InjecteurDefauts()
    injecteur.programmer(defaut, resoudre_cible=lambda: absorbeur)

    assert injecteur.avancer(1.0) == []                # pas encore l'heure
    assert absorbeur.capacite_residuelle_totale() > 0.0
    declenches = injecteur.avancer(5.0)                # déclenchement
    assert defaut in declenches
    assert absorbeur.capacite_residuelle_totale() == 0.0
    assert injecteur.instants_verite()["absorbant_epuise"] == 5.0

    injecteur.reinitialiser()
    assert absorbeur.capacite_residuelle_totale() > 0.0


def test_clapet_incompetent_modifie_composant() -> None:
    """Le défaut de clapet incompétent modifie l'état du composant ciblé."""
    clapet = ClapetUnidirectionnel("c", pression_ouverture=20.0, resistance_ouvert=5e4)
    entree = catalogue_par_identifiant()["clapet_incompetent"]
    defaut = instancier(entree)
    defaut.appliquer(clapet)
    assert clapet.competent is False
    defaut.retirer(clapet)
    assert clapet.competent is True


# ---------------------------------------------------------------------------
# Latences comme distributions (M8.5, M8.7).
# ---------------------------------------------------------------------------
def test_latence_est_distribution() -> None:
    """La latence est rapportée comme distribution, jamais valeur unique (G8.5)."""
    entree = catalogue_par_identifiant()["fuite_ballonnet"]
    defaut = instancier(entree)
    dist = latence_pour_defaut(defaut, n=200)
    assert dist.n == 200
    assert dist.minimum <= dist.mediane <= dist.maximum
    # Le bruit produit une vraie dispersion (min < max).
    assert dist.minimum < dist.maximum


def test_defauts_non_detectables_latence_infinie() -> None:
    """Les défauts sans alarme visée sont rapportés non détectés (honnêteté)."""
    for ident in ("absorbant_desseche", "derive_capteur"):
        defaut = instancier(catalogue_par_identifiant()[ident])
        dist = latence_pour_defaut(defaut, n=50)
        assert dist.fraction_detectee == 0.0
        assert "NON DÉTECTÉ" in dist.resume()


def test_repetabilite_parfaite() -> None:
    """La même graine donne exactement la même latence (répétabilité, M8.7)."""
    from verification.latence_detection import MODELES_DETECTION, mesurer_latence

    modele = MODELES_DETECTION["absorbant_epuise"]
    l1 = mesurer_latence(modele, graine=42)
    l2 = mesurer_latence(modele, graine=42)
    assert l1 == l2


def test_distribution_deterministe_globale() -> None:
    """La distribution complète est déterministe pour une graine de base fixée."""
    from verification.latence_detection import MODELES_DETECTION

    m = MODELES_DETECTION["panne_o2"]
    d1 = distribution_latence("panne_o2", m, n=100, graine_base=7)
    d2 = distribution_latence("panne_o2", m, n=100, graine_base=7)
    assert d1 == d2


# ---------------------------------------------------------------------------
# Tableau de résultats complet (G8.1) et bouclage STPA (G8.2).
# ---------------------------------------------------------------------------
def test_tableau_resultats_complet() -> None:
    """G8.1 — le tableau couvre tous les défauts du catalogue."""
    lignes = executer_defauts(n=50)
    assert len(lignes) == len(CATALOGUE)
    idents = {li.identifiant for li in lignes}
    assert idents == {e.identifiant for e in CATALOGUE}


def test_chaque_scenario_stpa_rapporte() -> None:
    """G8.2 — chaque scénario STPA a une détection rapportée (oui/non)."""
    lignes = executer_defauts(n=50)
    for li in lignes:
        assert li.scenario_stpa.startswith("STPA-")
        # Détecté (fraction > 0) OU explicitement non détecté (alarme « aucune »).
        detecte = li.distribution.fraction_detectee > 0.0
        non_detecte = li.alarme_visee == "aucune"
        assert detecte or non_detecte


# ---------------------------------------------------------------------------
# Diagnosticabilité (G8.3, G8.4).
# ---------------------------------------------------------------------------
def test_matrice_identifie_paire_aliasee() -> None:
    """G8.3 — la matrice identifie au moins une paire aliasée sous capteurs de base."""
    analyse = AnalyseDiagnosticabilite(observations=CAPTEURS_BASE)
    paires = analyse.detecter_aliasing()
    assert len(paires) >= 1


def test_placement_capteur_leve_ambiguite() -> None:
    """G8.4 — un ajout minimal de capteur lève les paires résolubles."""
    analyse = AnalyseDiagnosticabilite(observations=CAPTEURS_BASE)
    ajout = analyse.placement_capteur_minimal()
    assert ajout  # non vide : il reste des paires résolubles
    etendu = AnalyseDiagnosticabilite(observations=CAPTEURS_BASE + tuple(ajout))
    irreductibles = set(analyse.paires_irreductibles())
    restantes = set(etendu.detecter_aliasing()) - irreductibles
    assert restantes == set()  # toutes les paires résolubles sont levées


def test_paires_irreductibles_signalees() -> None:
    """Les paires structurellement indiscernables sont signalées (honnêteté)."""
    analyse = AnalyseDiagnosticabilite(observations=CAPTEURS_BASE)
    irreductibles = analyse.paires_irreductibles()
    # absorbant_epuise et clapet_incompetent ont la même signature partout.
    assert ("absorbant_epuise", "clapet_incompetent") in irreductibles


# ---------------------------------------------------------------------------
# Cas documenté de la valve de découplage (G8.6).
# ---------------------------------------------------------------------------
def test_valve_decouplage_cas_documente() -> None:
    """G8.6 — valve défaillante : mouvement conservé, ventilation inefficace."""
    defaut = DefautValveDecouplage(
        identifiant="valve_decouplage", composant_cible="valve_decouplage"
    )
    sig = defaut.signature_attendue()
    # La signature décrit précisément le cas : volume alvéolaire ↓, mécanique OK.
    assert "volume_courant_alveolaire" in sig.grandeurs_affectees
    assert "ventilation inefficace" in sig.description.lower()
    assert sig.sens_evolution == "baisse"
