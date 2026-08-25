"""Bibliographie citable et vérification de la traçabilité des constantes.

Ce module lit ``donnees/bibliographie.yaml``, le valide contre
``donnees/schema_bibliographie.json``, et surtout **vérifie que la chaîne de
traçabilité est complète** : toute constante physique déclarée validée doit
renvoyer à une entrée bibliographique existante, munie d'un identifiant pérenne.

C'est la différence entre « une source est mentionnée en prose » et « la valeur
est traçable » : une chaîne de caractères libre ne peut pas être vérifiée
automatiquement, une clé bibliographique si.

Règle de cohérence appliquée, dérivée de la nature des sources :

* ``valide_litterature`` exige au moins une source de nature ``primaire`` ou
  ``revue`` — une notice de fabricant ne fonde pas une validation littérature ;
* ``valide_manuel`` exige au moins une source ``monographie_fabricant``,
  ``norme`` ou ``rapport_organisme`` ;
* ``a_verifier`` n'exige rien, mais toute référence citée doit exister.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from respirateur.references import BaseReferences, ErreurReferences

RACINE_PROJET = Path(__file__).resolve().parent.parent
CHEMIN_BIBLIOGRAPHIE = RACINE_PROJET / "donnees" / "bibliographie.yaml"
CHEMIN_SCHEMA_BIBLIOGRAPHIE = RACINE_PROJET / "donnees" / "schema_bibliographie.json"

#: Natures de source admises pour un statut `valide_litterature`.
#:
#: ``norme`` y figure délibérément : une grandeur **définie** par un organisme de
#: normalisation (l'atmosphère normale à 101 325 Pa exactement, CGPM 1954) n'est
#: pas une source plus faible qu'une mesure primaire — elle est la définition
#: même, et une « mesure » de cette valeur n'aurait pas de sens.
NATURES_LITTERATURE = frozenset({"primaire", "revue", "norme"})

#: Natures de source admises pour un statut `valide_manuel`.
NATURES_MANUEL = frozenset(
    {"monographie_fabricant", "norme", "rapport_organisme", "ouvrage"}
)


@dataclass(frozen=True)
class EntreeBibliographie:
    """Une référence bibliographique munie d'un identifiant pérenne."""

    cle: str
    auteurs: str
    titre: str
    annee: int
    nature: str
    publication: str | None = None
    volume: str | None = None
    pages: str | None = None
    doi: str | None = None
    pmid: str | None = None
    isbn: str | None = None
    url: str | None = None
    commentaire: str | None = None

    @property
    def identifiant(self) -> str:
        """Identifiant pérenne le plus fort disponible, préfixé par son type."""
        if self.doi:
            return f"doi:{self.doi}"
        if self.pmid:
            return f"PMID:{self.pmid}"
        if self.isbn:
            return f"ISBN:{self.isbn}"
        if self.url:
            return self.url
        raise ErreurReferences(  # pragma: no cover - interdit par le schéma
            f"Référence {self.cle!r} sans identifiant pérenne."
        )

    @property
    def identifiant_verifie(self) -> bool:
        """Vrai si l'identifiant est un DOI (le seul directement résoluble).

        Les entrées repliées sur un PMID sont signalées comme telles dans le
        rapport : le projet préfère un identifiant plus faible mais exact à un
        DOI deviné.
        """
        return self.doi is not None

    def citation(self) -> str:
        """Citation formatée sur une ligne, style thèse."""
        morceaux = [f"{self.auteurs}. « {self.titre} »."]
        if self.publication:
            morceaux.append(f"*{self.publication}*")
        if self.volume:
            morceaux.append(self.volume)
        if self.pages:
            morceaux.append(f"p. {self.pages}")
        morceaux.append(f"{self.annee}.")
        morceaux.append(self.identifiant)
        return " ".join(morceaux)


@dataclass(frozen=True)
class Bibliographie:
    """Ensemble des références chargées et validées."""

    entrees: dict[str, EntreeBibliographie]

    def entree(self, cle: str) -> EntreeBibliographie:
        """Retourne une référence, ou lève si la clé est inconnue."""
        try:
            return self.entrees[cle]
        except KeyError as exc:
            raise ErreurReferences(f"Référence bibliographique inconnue : {cle!r}") from exc

    def natures(self, cles: tuple[str, ...]) -> set[str]:
        """Natures des sources désignées par ``cles``."""
        return {self.entree(cle).nature for cle in cles}

    def par_nature(self, nature: str) -> list[EntreeBibliographie]:
        """Références d'une nature donnée, triées par clé."""
        return sorted(
            (e for e in self.entrees.values() if e.nature == nature),
            key=lambda e: e.cle,
        )

    @property
    def part_doi(self) -> float:
        """Proportion de références munies d'un DOI résoluble."""
        if not self.entrees:
            return 0.0
        return sum(e.identifiant_verifie for e in self.entrees.values()) / len(self.entrees)


def charger_bibliographie(
    chemin: Path = CHEMIN_BIBLIOGRAPHIE,
    chemin_schema: Path = CHEMIN_SCHEMA_BIBLIOGRAPHIE,
) -> Bibliographie:
    """Charge et valide la bibliographie du projet."""
    if not chemin.exists():
        raise ErreurReferences(f"Bibliographie absente : {chemin}")
    donnees: dict[str, Any] = yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}
    schema = json.loads(chemin_schema.read_text(encoding="utf-8"))
    validateur = jsonschema.Draft7Validator(schema)
    erreurs = sorted(validateur.iter_errors(donnees), key=lambda e: list(e.path))
    if erreurs:
        details = "\n".join(
            f"  - « {'/'.join(str(p) for p in err.path) or '<racine>'} » : {err.message}"
            for err in erreurs
        )
        raise ErreurReferences("Bibliographie non conforme au schéma :\n" + details)
    return Bibliographie(
        entrees={
            cle: EntreeBibliographie(cle=cle, **champs) for cle, champs in donnees.items()
        }
    )


# ---------------------------------------------------------------------------
# Vérification de la chaîne de traçabilité.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DefautTracabilite:
    """Un manquement à la traçabilité d'une constante."""

    parametre: str
    statut: str
    probleme: str

    def __str__(self) -> str:
        return f"{self.parametre} [{self.statut}] : {self.probleme}"


def verifier_tracabilite(
    base: BaseReferences, biblio: Bibliographie
) -> list[DefautTracabilite]:
    """Contrôle que chaque constante validée cite une source de nature adéquate.

    Retourne la liste des défauts (vide si la chaîne est complète). On retourne
    une liste plutôt que de lever, afin qu'un rapport puisse énumérer **tous**
    les manquements d'un coup au lieu du premier rencontré.
    """
    defauts: list[DefautTracabilite] = []
    for nom, entree in sorted(base.entrees.items()):
        cles = entree.references
        # Toute clé citée doit exister, quel que soit le statut.
        inconnues = [cle for cle in cles if cle not in biblio.entrees]
        if inconnues:
            defauts.append(
                DefautTracabilite(
                    nom, entree.statut, f"références inexistantes : {', '.join(inconnues)}"
                )
            )
            continue

        if entree.statut == "a_verifier":
            continue

        if not cles:
            defauts.append(
                DefautTracabilite(nom, entree.statut, "aucune référence bibliographique")
            )
            continue

        natures = biblio.natures(cles)
        if entree.statut == "valide_litterature" and not (natures & NATURES_LITTERATURE):
            defauts.append(
                DefautTracabilite(
                    nom,
                    entree.statut,
                    f"aucune source primaire ni revue (natures : {sorted(natures)})",
                )
            )
        elif entree.statut == "valide_manuel" and not (natures & NATURES_MANUEL):
            defauts.append(
                DefautTracabilite(
                    nom,
                    entree.statut,
                    f"aucune source fabricant/norme (natures : {sorted(natures)})",
                )
            )
    return defauts


def rapport_tracabilite(base: BaseReferences, biblio: Bibliographie) -> str:
    """Synthèse chiffrée de la traçabilité paramétrique."""
    total = len(base.entrees)
    par_statut: dict[str, int] = {}
    for entree in base.entrees.values():
        par_statut[entree.statut] = par_statut.get(entree.statut, 0) + 1
    citantes = sum(1 for e in base.entrees.values() if e.references)
    defauts = verifier_tracabilite(base, biblio)

    lignes = [
        f"Constantes déclarées        : {total}",
        f"  valide_litterature       : {par_statut.get('valide_litterature', 0)}",
        f"  valide_manuel            : {par_statut.get('valide_manuel', 0)}",
        f"  a_verifier               : {par_statut.get('a_verifier', 0)}",
        f"Constantes citant une réf. : {citantes} ({100 * citantes / total:.0f} %)",
        f"Références bibliographiques: {len(biblio.entrees)} "
        f"(DOI résoluble : {100 * biblio.part_doi:.0f} %)",
        f"Défauts de traçabilité     : {len(defauts)}",
    ]
    lignes.extend(f"  - {d}" for d in defauts)
    return "\n".join(lignes)
