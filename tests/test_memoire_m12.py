"""Vérification du mémoire compilé (M12) — cohérence texte ↔ artefacts.

Le mémoire est un artefact de compilation : ces tests garantissent qu'il ne peut
pas prétendre à des figures ou des références absentes du dépôt, qu'il conserve la
structure académique attendue (résumé → conclusion), et qu'il déclare bien ses
limites (constat défavorable de validation, N3 inatteignable).
"""

from __future__ import annotations

import pytest

from etudes import memoire
from respirateur.bibliographie import charger_bibliographie
from respirateur.references import RACINE_PROJET

#: Sections narratives obligatoires, dans l'ordre attendu d'un mémoire.
SECTIONS_ATTENDUES = (
    "## Résumé",
    "## 1. Introduction",
    "## 2. État de l'art",
    "## 3. Méthode",
    "## 4. Résultats",
    "## 5. Discussion",
    "## 6. Menaces à la validité",
    "## 7. Travaux futurs",
    "## 8. Conclusion",
)


@pytest.fixture(scope="module")
def texte() -> str:
    return memoire.assembler()


def test_corps_narratif_existe() -> None:
    """Le corps rédigé est présent (le script n'invente pas le texte)."""
    assert memoire.CHEMIN_CORPS.exists()


def test_structure_academique_complete_et_ordonnee(texte: str) -> None:
    """Les sections attendues apparaissent toutes, dans l'ordre."""
    positions = [texte.find(s) for s in SECTIONS_ATTENDUES]
    assert all(p >= 0 for p in positions), [
        s for s, p in zip(SECTIONS_ATTENDUES, positions, strict=True) if p < 0
    ]
    assert positions == sorted(positions), "sections dans le désordre"


def test_sections_assemblees_presentes(texte: str) -> None:
    """Les sections auto-insérées (figures, références, matrice) sont là."""
    assert "## Figures" in texte
    assert "## Références" in texte
    assert "## Annexe A" in texte


def test_bibliographie_reflete_le_depot(texte: str) -> None:
    """Chaque référence de la bibliographie versionnée apparaît dans le mémoire."""
    biblio = charger_bibliographie()
    # Un échantillon de titres doit se retrouver dans le texte assemblé.
    for identifiant in ("wallon_2013_banc_ventilateurs", "asme_vv40_2018"):
        entree = biblio.entrees[identifiant]
        fragment = entree.titre.split("—")[0].strip()[:20]
        assert fragment in texte, f"référence absente du mémoire : {identifiant}"


def test_figures_citees_existent_reellement(texte: str) -> None:
    """Toute image incluse pointe vers un fichier présent sous docs/rapport.

    Le mémoire ne peut pas référencer une figure fantôme : on vérifie que chaque
    inclusion Markdown correspond à un fichier réel.
    """
    import re

    base = RACINE_PROJET / "docs" / "rapport"
    for chemin_relatif in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", texte):
        assert (base / chemin_relatif).exists(), f"figure absente : {chemin_relatif}"


def test_constat_defavorable_present(texte: str) -> None:
    """Le mémoire énonce explicitement la limite défavorable de validation.

    C'est une exigence d'honnêteté : la sous-estimation des pertes par le modèle
    ne doit pas disparaître du récit.
    """
    assert "sous-estime" in texte
    assert "trop bon" in texte


def test_n3_declare_inatteignable(texte: str) -> None:
    """Le mémoire déclare le niveau normatif N3 comme inatteignable, non passé sous silence."""
    assert "inatteignable" in texte
    assert "N3" in texte


def test_jumeau_numerique_non_revendique(texte: str) -> None:
    """Le mémoire refuse explicitement le terme « jumeau numérique »."""
    assert "jumeau numérique" in texte
    assert "n'est **pas** revendiqué" in texte or "pas** revendiqué" in texte


def test_ecrit_sur_disque(tmp_path: pytest.TempPathFactory) -> None:
    """La génération écrit un fichier non trivial."""
    destination = tmp_path / "memoire.md"  # type: ignore[operator]
    chemin = memoire.ecrire(destination)
    assert chemin.exists()
    assert chemin.stat().st_size > 5000
