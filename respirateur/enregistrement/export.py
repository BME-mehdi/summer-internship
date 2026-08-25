"""Enregistrement — export de traces avec métadonnées de provenance (§ 5.15, M5).

Toute trace exportée DOIT porter (porte G5.6) :

* le **SHA git** du dépôt ;
* les **hachages** du fichier de topologie et du scénario ;
* les **versions** des dépendances déterminantes.

L'export utilise le format **Parquet** (colonnes efficaces) via ``pyarrow`` ;
les métadonnées de provenance sont écrites dans les métadonnées de schéma du
fichier Parquet, donc indissociables des données.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from respirateur.enregistrement.provenance import sha_git
from respirateur.enregistrement.tampon import TamponCirculaire

#: Dépendances dont la version est estampillée dans chaque trace (ADR-005).
_DEPENDANCES_TRACEES = ("numpy", "scipy", "pyarrow", "pyyaml", "jsonschema")


def _versions_dependances() -> dict[str, str]:
    """Versions installées des dépendances tracées."""
    versions: dict[str, str] = {}
    for nom in _DEPENDANCES_TRACEES:
        try:
            versions[nom] = metadata.version(nom)
        except metadata.PackageNotFoundError:  # pragma: no cover
            versions[nom] = "absent"
    return versions


def _hachage_texte(texte: str) -> str:
    """SHA-256 hexadécimal d'un texte (topologie ou scénario en mémoire)."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class MetadonneesProvenance:
    """Bloc de provenance attaché à toute trace exportée (porte G5.6)."""

    sha_git: str
    hachage_topologie: str
    hachage_scenario: str
    versions: dict[str, str]

    def en_dict(self) -> dict[str, Any]:
        """Représentation sérialisable du bloc de provenance."""
        return {
            "sha_git": self.sha_git,
            "hachage_topologie": self.hachage_topologie,
            "hachage_scenario": self.hachage_scenario,
            "versions": self.versions,
        }


def construire_provenance(
    hachage_topologie: str,
    scenario: str = "",
    racine: Path | None = None,
) -> MetadonneesProvenance:
    """Assemble le bloc de provenance d'une exécution."""
    return MetadonneesProvenance(
        sha_git=sha_git(racine) if racine is not None else sha_git(),
        hachage_topologie=hachage_topologie,
        hachage_scenario=_hachage_texte(scenario),
        versions=_versions_dependances(),
    )


def _table_depuis_tampon(tampon: TamponCirculaire) -> pa.Table:
    """Construit une table Arrow colonne par colonne depuis le tampon."""
    lignes = tampon.instantanes()
    if not lignes:
        return pa.table({"temps": pa.array([], type=pa.float64())})
    colonnes: dict[str, list[float]] = {}
    for ligne in lignes:
        for cle, valeur in ligne.items():
            colonnes.setdefault(cle, []).append(float(valeur))
    return pa.table(colonnes)


def exporter_parquet(
    tampon: TamponCirculaire,
    chemin: Path,
    provenance: MetadonneesProvenance,
) -> None:
    """Exporte le tampon en Parquet, provenance incluse dans les métadonnées.

    Les métadonnées de provenance sont stockées dans le schéma Parquet sous la
    clé binaire ``b"provenance"`` (JSON UTF-8).
    """
    table = _table_depuis_tampon(tampon)
    meta_existantes = table.schema.metadata or {}
    meta = dict(meta_existantes)
    meta[b"provenance"] = json.dumps(provenance.en_dict()).encode("utf-8")
    table = table.replace_schema_metadata(meta)
    pq.write_table(table, chemin)


def lire_provenance_parquet(chemin: Path) -> dict[str, Any]:
    """Relit le bloc de provenance d'un fichier Parquet exporté."""
    schema = pq.read_schema(chemin)
    brut = (schema.metadata or {}).get(b"provenance")
    if brut is None:
        raise KeyError(f"Aucune provenance dans {chemin}")
    donnees: dict[str, Any] = json.loads(brut.decode("utf-8"))
    return donnees
