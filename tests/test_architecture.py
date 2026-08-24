"""Test d'architecture — interdiction structurelle DÉCISION → VÉRITÉ (ADR-003, § 5.2).

Ce test analyse l'arbre syntaxique (AST) des importations réelles de chaque
module du noyau et échoue si un module des couches DÉCISION
(`dispositif/controle`, `dispositif/moniteur`, `dispositif/alarmes`,
`dispositif/modes`, `dispositif/ordonnanceur` sauf exceptions déclarées)
importe **directement** un module de la couche VÉRITÉ
(`reseau`, `gaz`, `composants`, `physio`).

Toute information physique atteignant un contrôleur, un moniteur ou une alarme
DOIT transiter par la couche PERCEPTION (`dispositif.capteurs`).

Le graphe § 5.2 autorise `dispositif.ordonnanceur → reseau` (l'ordonnanceur
pilote le simulateur) ; l'ordonnanceur n'est donc pas soumis à l'interdiction.
"""

from __future__ import annotations

import ast
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
NOYAU = RACINE / "respirateur"

#: Modules de la couche DÉCISION soumis à l'interdiction (chemins relatifs).
MODULES_DECISION_INTERDITS = (
    "respirateur/dispositif/controle",
    "respirateur/dispositif/moniteur.py",
    "respirateur/dispositif/alarmes.py",
    "respirateur/dispositif/modes.py",
)

#: Préfixes de modules de la couche VÉRITÉ interdits d'importation directe.
PREFIXES_VERITE_INTERDITS = (
    "respirateur.reseau",
    "respirateur.gaz",
    "respirateur.composants",
    "respirateur.physio",
)


def _modules_decision() -> list[Path]:
    fichiers: list[Path] = []
    for motif in MODULES_DECISION_INTERDITS:
        chemin = RACINE / motif
        if chemin.is_dir():
            fichiers.extend(sorted(chemin.rglob("*.py")))
        elif chemin.is_file():
            fichiers.append(chemin)
    return [f for f in fichiers if f.name != "__init__.py"]


def _importations(fichier: Path) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier))
    noms: set[str] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            for alias in noeud.names:
                noms.add(alias.name)
        elif isinstance(noeud, ast.ImportFrom):
            if noeud.module is not None and noeud.level == 0:
                noms.add(noeud.module)
    return noms


def test_decision_n_importe_pas_verite() -> None:
    """Aucun module de décision n'importe directement la couche vérité."""
    violations: list[str] = []
    for fichier in _modules_decision():
        for nom in _importations(fichier):
            if nom.startswith(PREFIXES_VERITE_INTERDITS):
                rel = fichier.relative_to(RACINE)
                violations.append(f"{rel} importe interdit « {nom} »")
    assert not violations, "Violations d'architecture (§ 5.2) :\n" + "\n".join(violations)


def test_couche_decision_existe_ou_reservee() -> None:
    """Le noyau expose bien le paquet dispositif où vivront les couches."""
    assert (NOYAU / "dispositif").is_dir()
