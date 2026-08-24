"""Chargement d'une topologie depuis un fichier YAML (§ 5.7, ADR-004).

Le chargeur lit un fichier `topologies/*.yaml`, le valide contre le schéma JSON
`topologies/schema_topologie.json`, construit les dataclasses de
:mod:`respirateur.topologie.schema`, puis exécute la validation sémantique
(:class:`respirateur.topologie.validateur.ValidateurTopologie`).

Aucune ligne de code spécifique à une machine donnée ne doit exister ici : le
même chargeur traite `fabius_gs.yaml` et `fabius_sans_decouplage.yaml`
(porte G1.4).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from respirateur.topologie.schema import (
    Connexion,
    DescriptionComposant,
    Metadonnees,
    PositionGraphique,
    ReferencePort,
    SchemaTopologie,
)
from respirateur.topologie.validateur import ValidateurTopologie

RACINE_PROJET = Path(__file__).resolve().parent.parent.parent
CHEMIN_SCHEMA_JSON = RACINE_PROJET / "topologies" / "schema_topologie.json"


class ErreurChargementTopologie(Exception):
    """Levée lorsqu'un fichier de topologie est absent ou non conforme au schéma."""


def _charger_schema_json(chemin: Path = CHEMIN_SCHEMA_JSON) -> dict[str, Any]:
    schema: dict[str, Any] = json.loads(chemin.read_text(encoding="utf-8"))
    return schema


def _reference(brut: dict[str, Any]) -> ReferencePort:
    return ReferencePort(composant=brut["composant"], port=brut["port"])


def _position(brut: dict[str, Any] | None) -> PositionGraphique | None:
    if brut is None:
        return None
    return PositionGraphique(
        x=float(brut["x"]),
        y=float(brut["y"]),
        rotation=float(brut.get("rotation", 0.0)),
    )


def construire_depuis_dict(donnees: dict[str, Any]) -> SchemaTopologie:
    """Construit une :class:`SchemaTopologie` à partir d'un dictionnaire brut.

    N'exécute pas la validation sémantique (déléguée à :func:`charger`).
    """
    meta_brut = donnees["metadonnees"]
    metadonnees = Metadonnees(
        nom_machine=meta_brut["nom_machine"],
        version=meta_brut["version"],
        auteur=meta_brut.get("auteur"),
        date=meta_brut.get("date"),
        description=meta_brut.get("description"),
    )
    composants = tuple(
        DescriptionComposant(
            identifiant=c["identifiant"],
            type=c["type"],
            ports=tuple(c["ports"]),
            parametres=dict(c.get("parametres", {})),
            position=_position(c.get("position")),
            couche_affichage=c.get("couche_affichage", "pneumatique"),
        )
        for c in donnees["composants"]
    )
    connexions = tuple(
        Connexion(
            origine=_reference(cx["origine"]),
            destination=_reference(cx["destination"]),
            volume_mort=float(cx.get("volume_mort", 0.0)),
        )
        for cx in donnees["connexions"]
    )
    return SchemaTopologie(
        metadonnees=metadonnees, composants=composants, connexions=connexions
    )


def valider_schema_json(donnees: dict[str, Any]) -> None:
    """Valide un dictionnaire brut contre le schéma JSON structurel.

    Lève :class:`ErreurChargementTopologie` en cas de non-conformité.
    """
    schema = _charger_schema_json()
    validateur = jsonschema.Draft7Validator(schema)
    erreurs = sorted(validateur.iter_errors(donnees), key=lambda e: list(e.path))
    if erreurs:
        details = "\n".join(
            f"  - « {'/'.join(str(p) for p in err.path) or '<racine>'} » : {err.message}"
            for err in erreurs
        )
        raise ErreurChargementTopologie(
            "Topologie non conforme au schéma JSON :\n" + details
        )


class ChargeurTopologie:
    """Charge et valide une topologie depuis un chemin de fichier YAML."""

    def charger(self, chemin: Path) -> SchemaTopologie:
        """Charge, valide (schéma JSON puis sémantique) et retourne la topologie."""
        if not chemin.exists():
            raise ErreurChargementTopologie(f"Fichier de topologie absent : {chemin}")
        donnees = yaml.safe_load(chemin.read_text(encoding="utf-8"))
        if not isinstance(donnees, dict):
            raise ErreurChargementTopologie(
                f"Contenu de topologie invalide (dictionnaire attendu) : {chemin}"
            )
        valider_schema_json(donnees)
        schema = construire_depuis_dict(donnees)
        ValidateurTopologie(schema).valider_ou_lever()
        return schema


def charger(chemin: Path) -> SchemaTopologie:
    """Raccourci fonctionnel : charge et valide une topologie."""
    return ChargeurTopologie().charger(chemin)


def hachage_fichier(chemin: Path) -> str:
    """Retourne le SHA-256 hexadécimal d'un fichier (métadonnées de provenance, ADR-005)."""
    return hashlib.sha256(chemin.read_bytes()).hexdigest()
