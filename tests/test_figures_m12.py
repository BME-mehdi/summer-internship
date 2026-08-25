"""Vérification du module de figures de publication (M12).

Ces tests garantissent la **cohérence figure ↔ résultat testé** et la
**dégradation propre** en l'absence de matplotlib, sans imposer matplotlib comme
dépendance de la porte de vérification :

* les identifiants et générateurs de figures sont cohérents ;
* si matplotlib est absent, la génération lève un message explicite (jamais un
  ImportError opaque) et ``main()`` ne plante pas ;
* si matplotlib est présent, chaque figure produit bien un PDF et un PNG non
  vides, dans le répertoire versionné du rapport.

Les figures elles-mêmes consomment les fonctions ``executer()`` des études : elles
ne peuvent donc pas diverger des tableaux déterministes déjà testés (G12.1).
"""

from __future__ import annotations

import pytest

from etudes import figures


def test_generateurs_et_formats_coherents() -> None:
    """Les générateurs sont non vides et les formats incluent PDF et PNG."""
    assert figures.GENERATEURS
    assert "pdf" in figures.FORMATS
    assert "png" in figures.FORMATS


def test_degradation_propre_sans_matplotlib(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sans matplotlib, la génération lève un message explicite et main() survit."""
    monkeypatch.setattr(figures, "figures_disponibles", lambda: False)
    with pytest.raises(RuntimeError, match="matplotlib"):
        figures.generer_toutes()
    # main() ne doit pas lever : il informe et retourne.
    figures.main()


@pytest.mark.skipif(not figures.figures_disponibles(), reason="matplotlib non installé")
def test_generation_produit_des_fichiers_non_vides(tmp_path: pytest.TempPathFactory) -> None:
    """Chaque figure produit un PDF et un PNG non vides.

    On redirige la sortie vers un répertoire temporaire pour ne pas dépendre de
    l'état du dépôt ni le modifier pendant les tests.
    """
    import etudes.figures as mod

    destination = tmp_path / "figures"  # type: ignore[operator]
    original = mod.REPERTOIRE_FIGURES
    mod.REPERTOIRE_FIGURES = destination
    try:
        identifiants = mod.generer_toutes()
    finally:
        mod.REPERTOIRE_FIGURES = original

    assert identifiants
    for ident in identifiants:
        for fmt in mod.FORMATS:
            fichier = destination / f"{ident}.{fmt}"
            assert fichier.exists(), f"figure manquante : {fichier}"
            assert fichier.stat().st_size > 1000, f"figure vide : {fichier}"
