"""Chargement et validation de la base de références paramétriques (§ 3.4).

Ce module lit `donnees/references.yaml`, le valide contre
`donnees/schema_references.json`, et expose les valeurs en unités SI.

Il appartient à l'infrastructure (aucune dépendance IHM) et sert de source
unique aux valeurs numériques physiques du noyau (ADR-001 : aucune valeur
physique en dur dans le code).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jsonschema
import yaml

RACINE_PROJET = Path(__file__).resolve().parent.parent
CHEMIN_REFERENCES = RACINE_PROJET / "donnees" / "references.yaml"
CHEMIN_SCHEMA = RACINE_PROJET / "donnees" / "schema_references.json"


class ErreurReferences(Exception):
    """Levée lorsqu'une base de références est absente ou non conforme."""


@dataclass(frozen=True)
class EntreeReference:
    """Une entrée paramétrique traçable, en unités SI."""

    nom: str
    valeur: float
    source: str
    statut: str
    incertitude: float = 0.0
    distribution: str = "deterministe"
    unite: str | None = None
    commentaire: str | None = None
    references: tuple[str, ...] = ()
    """Clés de ``donnees/bibliographie.yaml`` justifiant la valeur.

    Le champ ``source`` reste une phrase lisible ; ``references`` en est la
    contrepartie **vérifiable par machine** (voir
    :func:`respirateur.bibliographie.verifier_tracabilite`).
    """


@dataclass(frozen=True)
class BaseReferences:
    """Ensemble des entrées paramétriques chargées et validées."""

    entrees: dict[str, EntreeReference]

    def valeur(self, nom: str) -> float:
        """Retourne la valeur SI d'un paramètre, ou lève si absent."""
        try:
            return self.entrees[nom].valeur
        except KeyError as exc:  # pragma: no cover - chemin d'erreur simple
            raise ErreurReferences(f"Paramètre inconnu : {nom!r}") from exc

    def entree(self, nom: str) -> EntreeReference:
        """Retourne l'entrée complète d'un paramètre, ou lève si absente."""
        try:
            return self.entrees[nom]
        except KeyError as exc:  # pragma: no cover
            raise ErreurReferences(f"Paramètre inconnu : {nom!r}") from exc


def charger_schema(chemin: Path = CHEMIN_SCHEMA) -> dict[str, Any]:
    """Charge le schéma JSON de validation des références."""
    schema: dict[str, Any] = json.loads(chemin.read_text(encoding="utf-8"))
    return schema


def charger_references(
    chemin: Path = CHEMIN_REFERENCES,
    chemin_schema: Path = CHEMIN_SCHEMA,
) -> BaseReferences:
    """Charge et valide la base de références.

    Lève :class:`ErreurReferences` si le fichier est absent, illisible, ou
    non conforme au schéma (par ex. entrée dépourvue de `source` ou `statut`).
    """
    if not chemin.exists():
        raise ErreurReferences(f"Fichier de références absent : {chemin}")
    donnees = yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}
    schema = charger_schema(chemin_schema)
    valider_dictionnaire(donnees, schema)
    entrees = {
        nom: EntreeReference(
            nom=nom,
            valeur=float(champ["valeur"]),
            source=str(champ["source"]),
            statut=str(champ["statut"]),
            incertitude=float(champ.get("incertitude", 0.0)),
            distribution=str(champ.get("distribution", "deterministe")),
            unite=champ.get("unite"),
            commentaire=champ.get("commentaire"),
            references=tuple(champ.get("references", ())),
        )
        for nom, champ in donnees.items()
    }
    return BaseReferences(entrees=entrees)


def valider_dictionnaire(donnees: dict[str, Any], schema: dict[str, Any]) -> None:
    """Valide un dictionnaire de références déjà chargé contre le schéma.

    Lève :class:`ErreurReferences` en cas de non-conformité, avec un message
    nommant l'entrée et le champ fautifs.
    """
    validateur = jsonschema.Draft7Validator(schema)
    erreurs = sorted(validateur.iter_errors(donnees), key=lambda e: list(e.path))
    if erreurs:
        details = "\n".join(
            f"  - entrée « {'/'.join(str(p) for p in err.path) or '<racine>'} » : {err.message}"
            for err in erreurs
        )
        raise ErreurReferences("Références non conformes au schéma :\n" + details)
