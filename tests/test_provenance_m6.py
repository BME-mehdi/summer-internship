"""Vérification de l'audit de provenance (§ 5.15, porte G6.3).

Le chemin de provenance DOIT se résoudre pour toute grandeur monitorée : clic →
équation, entrées instantanées, emplacement fichier:ligne.
"""

from __future__ import annotations

from respirateur.enregistrement.provenance import (
    RegistreProvenance,
    sha_git,
    tracer,
)


def _compliance_dynamique(vt: float, motrice: float) -> float:
    """Grandeur monitorée avec provenance capturée au site de calcul."""
    valeur = vt / motrice
    prov = tracer(
        grandeur="compliance_dynamique",
        equation="C_dyn = Vt / (P_crete - PEEP)",
        entrees={"vt": vt, "pression_motrice": motrice},
    )
    _REGISTRE.enregistrer(prov)
    return valeur


_REGISTRE = RegistreProvenance()


def test_provenance_se_resout_pour_grandeur_monitoree() -> None:
    """G6.3 — la provenance d'une grandeur monitorée est complète."""
    _compliance_dynamique(vt=5.0e-4, motrice=1500.0)
    prov = _REGISTRE.resoudre("compliance_dynamique")
    assert prov is not None
    assert "Vt" in prov.equation
    assert "vt" in dict(prov.entrees)
    # Emplacement fichier:ligne résolu.
    assert ":" in prov.emplacement()
    assert prov.fichier.endswith(".py")
    assert prov.ligne > 0


def test_provenance_serialisable() -> None:
    """La provenance est sérialisable (pour l'export et l'affichage)."""
    _compliance_dynamique(vt=6.0e-4, motrice=1200.0)
    prov = _REGISTRE.resoudre("compliance_dynamique")
    assert prov is not None
    d = prov.en_dict()
    assert d["grandeur"] == "compliance_dynamique"
    assert "emplacement" in d
    assert "entrees" in d


def test_sha_git_resolu() -> None:
    """Le SHA git du dépôt est résolvable pour l'estampillage des traces."""
    sha = sha_git()
    # Soit un SHA hexadécimal de 40 caractères, soit la valeur dégradée connue.
    assert sha == "inconnu" or (len(sha) == 40 and all(c in "0123456789abcdef" for c in sha))
