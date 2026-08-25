"""Vérification M12 — rapport compilé, model card, traçabilité (G12.x).

* G12.1 : aucune figure du rapport n'est produite à la main (toutes issues de
  scripts versionnés de ``etudes/``).
* G12.2 : la matrice de traçabilité est complète ; les exigences non vérifiées
  sont déclarées comme telles.
* G12.4 : la model card énonce le niveau de preuve de chaque affirmation.
* G12.5 : les limitations physiques sont listées explicitement.

Ces tests portent sur la **structure** des artefacts (rapides et déterministes) ;
la génération complète du rapport (qui exécute toutes les études) est couverte
par ``make rapport`` et le journal de reconstruction.
"""

from __future__ import annotations

import re

from etudes import rapport
from respirateur.references import RACINE_PROJET

DOCS = RACINE_PROJET / "docs" / "credibilite"


def _lire(nom: str) -> str:
    return (DOCS / nom).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# G12.1 — figures du rapport toutes issues de scripts versionnés.
# ---------------------------------------------------------------------------
def test_rapport_reference_uniquement_des_scripts() -> None:
    """Chaque figure du rapport nomme un module d'études réel comme source."""
    for _titre, module, _ident in rapport.ETUDES_RAPPORT:
        assert module.__name__.startswith("etudes.")
        assert hasattr(module, "main")


def test_rapport_couvre_les_neuf_etudes() -> None:
    """Le rapport agrège l'ensemble des études (aucune figure manuelle omise)."""
    idents = {ident for _t, _m, ident in rapport.ETUDES_RAPPORT}
    assert len(idents) == len(rapport.ETUDES_RAPPORT)  # identifiants uniques
    assert len(rapport.ETUDES_RAPPORT) >= 9


# ---------------------------------------------------------------------------
# G12.4 — model card : niveau de preuve par affirmation.
# ---------------------------------------------------------------------------
def test_model_card_enonce_niveaux_de_preuve() -> None:
    """La model card cite l'échelle N1–N5 et attribue un niveau aux affirmations."""
    texte = _lire("model-card.md")
    for niveau in ("N1", "N2", "N3", "N4", "N5"):
        assert niveau in texte
    # Le tableau d'affirmations relie chaque ligne à un artefact de preuve.
    assert "Artefact de preuve" in texte
    assert "conditionnel" in texte.lower()   # N3 ISO déclaré conditionnel


def test_model_card_declare_plages_de_validite() -> None:
    """La model card énonce des plages de validité explicites."""
    texte = _lire("model-card.md")
    assert "15" in texte and "80" in texte     # compliance mL/cmH₂O
    assert "0,5" in texte and "6" in texte      # débit gaz frais L/min


# ---------------------------------------------------------------------------
# G12.2 — matrice de traçabilité complète.
# ---------------------------------------------------------------------------
def test_matrice_couvre_toutes_les_exigences_du_cahier() -> None:
    """Chaque identifiant EX-* du cahier des charges figure dans la matrice."""
    cahier = (RACINE_PROJET / "docs" / "cahier-des-charges.md").read_text(encoding="utf-8")
    matrice = _lire("matrice-tracabilite.md")
    identifiants = sorted(set(re.findall(r"EX-[A-Z]+-\d+", cahier)))
    assert identifiants, "aucune exigence trouvée dans le cahier des charges"
    manquants = [ex for ex in identifiants if ex not in matrice]
    assert not manquants, f"exigences absentes de la matrice : {manquants}"


def test_matrice_declare_n3_non_atteint() -> None:
    """Une exigence/niveau non vérifié (N3 ISO) est déclaré, jamais omis (G12.2)."""
    matrice = _lire("matrice-tracabilite.md").lower()
    # Le statut N3 doit être déclaré explicitement, quelle qu'en soit la
    # formulation retenue (conditionnel, non atteint, ou inatteignable).
    assert any(
        marqueur in matrice
        for marqueur in ("conditionnel", "non atteint", "non vérifié", "inatteignable")
    )
    # Et il doit être rattaché au protocole normatif ISO.
    assert "n3" in matrice and "iso" in matrice


# ---------------------------------------------------------------------------
# G12.5 — limitations physiques listées explicitement.
# ---------------------------------------------------------------------------
def test_limitations_physiques_exhaustives() -> None:
    """Les limitations physiques clés sont listées explicitement."""
    texte = _lire("limitations-physiques.md").lower()
    for sujet in ("turbulence", "clapet", "thermi", "condensation", "propriétaire"):
        assert sujet in texte, f"limitation « {sujet} » absente"


def test_limitations_mentionnent_chemin_validation_materielle() -> None:
    """Les travaux futurs documentent la couture de validation matérielle (M12.7)."""
    texte = _lire("limitations-physiques.md").lower()
    assert "validation matérielle" in texte
    assert "rejou" in texte   # rejouées / rejeu des formes d'onde réelles


# ---------------------------------------------------------------------------
# Assemblage du corps du rapport (structure, sans exécuter les études).
# ---------------------------------------------------------------------------
def test_docs_credibilite_references_existent() -> None:
    """Tous les documents de crédibilité référencés par le rapport existent."""
    for _titre, chemin in rapport.DOCS_CREDIBILITE:
        assert (RACINE_PROJET / chemin).is_file(), f"document manquant : {chemin}"
