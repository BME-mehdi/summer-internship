"""Validation quantitative contre données publiées — ASME V&V 20 (niveau N2).

Ce module transforme « les courbes se ressemblent » en un énoncé chiffré et
réfutable. Il charge ``donnees/validation.yaml`` (mesures publiées, avec leur
incertitude expérimentale et leur source), calcule l'erreur de comparaison
``E = S − D`` et la confronte à l'incertitude de validation ``U_val``.

Trois précautions déterminent la valeur scientifique du résultat :

1. **La donnée précède la simulation.** Les valeurs de référence sont figées dans
   un fichier versionné, extrait de publications, avant tout calcul. On ne peut
   donc pas ajuster la cible après avoir vu le résultat.
2. **L'applicabilité est déclarée, pas supposée.** Un banc mesurant des postes à
   soufflet ne valide pas terme à terme un modèle de piston : le domaine de
   comparaison (ordre de grandeur, signe, monotonie) est explicité par jeu de
   données, conformément à l'esprit d'ASME V&V 40.
3. **Un échec reste un échec.** Aucun mécanisme n'élargit `U_val` pour faire
   passer un point ; `U_num` vient de l'étude de convergence et `U_donnée` de la
   publication.

Un critère d'acceptation **normatif** (tolérance ISO) est traité séparément de
l'erreur de comparaison : le premier dit « le dispositif serait-il conforme ? »,
la seconde dit « le modèle reproduit-il la mesure ? ». Les confondre est une
erreur de méthode courante que ce module rend impossible par construction.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from respirateur.bibliographie import Bibliographie
from respirateur.references import ErreurReferences
from verification.vandv import BilanIncertitude

RACINE_PROJET = Path(__file__).resolve().parent.parent
CHEMIN_VALIDATION = RACINE_PROJET / "donnees" / "validation.yaml"
CHEMIN_SCHEMA_VALIDATION = RACINE_PROJET / "donnees" / "schema_validation.json"


@dataclass(frozen=True)
class PointValidation:
    """Une mesure publiée : conditions, valeur et incertitude expérimentale."""

    conditions: dict[str, float | str]
    valeur: float
    incertitude: float
    commentaire: str | None = None

    def condition(self, nom: str) -> float | str:
        """Valeur d'une condition expérimentale, ou lève si absente."""
        try:
            return self.conditions[nom]
        except KeyError as exc:
            raise ErreurReferences(
                f"Condition {nom!r} absente du point de validation."
            ) from exc

    def etiquette(self) -> str:
        """Description compacte des conditions, pour les tableaux."""
        return " ".join(f"{k}={v}" for k, v in sorted(self.conditions.items()))


@dataclass(frozen=True)
class JeuValidation:
    """Un jeu de mesures publiées portant sur une même grandeur."""

    nom: str
    grandeur: str
    unite: str
    reference: str
    extraction: str
    points: tuple[PointValidation, ...]
    commentaire: str | None = None

    @property
    def extraction_fiable(self) -> bool:
        """Faux si les valeurs proviennent d'une lecture graphique.

        Une extraction depuis une figure ajoute une incertitude de lecture que le
        présent module ne peut pas quantifier : le jeu reste utilisable, mais la
        mention doit apparaître dans le rapport.
        """
        return self.extraction in ("texte", "tableau")

    def citation(self, biblio: Bibliographie) -> str:
        """Citation complète de la publication source."""
        return biblio.entree(self.reference).citation()


def charger_validation(
    chemin: Path = CHEMIN_VALIDATION,
    chemin_schema: Path = CHEMIN_SCHEMA_VALIDATION,
) -> dict[str, JeuValidation]:
    """Charge et valide les jeux de données de validation."""
    if not chemin.exists():
        raise ErreurReferences(f"Jeux de validation absents : {chemin}")
    donnees: dict[str, Any] = yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}
    schema = json.loads(chemin_schema.read_text(encoding="utf-8"))
    validateur = jsonschema.Draft7Validator(schema)
    erreurs = sorted(validateur.iter_errors(donnees), key=lambda e: list(e.path))
    if erreurs:
        details = "\n".join(
            f"  - « {'/'.join(str(p) for p in err.path) or '<racine>'} » : {err.message}"
            for err in erreurs
        )
        raise ErreurReferences("Jeux de validation non conformes au schéma :\n" + details)

    jeux: dict[str, JeuValidation] = {}
    for nom, champs in donnees.items():
        points = tuple(
            PointValidation(
                conditions=dict(p["conditions"]),
                valeur=float(p["valeur"]),
                incertitude=float(p["incertitude"]),
                commentaire=p.get("commentaire"),
            )
            for p in champs["points"]
        )
        jeux[nom] = JeuValidation(
            nom=nom,
            grandeur=champs["grandeur"],
            unite=champs["unite"],
            reference=champs["reference"],
            extraction=champs["extraction"],
            points=points,
            commentaire=champs.get("commentaire"),
        )
    return jeux


# ---------------------------------------------------------------------------
# Tolérance normative (critère d'acceptation).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ToleranceVolume:
    """Tolérance d'exactitude du volume courant, forme `±(a + b·V)`.

    Reprend la formulation citée en accès libre pour ISO 80601-2-12 :
    ±(4,0 mL + 15 % du volume expiré), applicable au-delà de 50 mL.
    """

    terme_constant_ml: float
    terme_relatif: float
    volume_minimal_ml: float

    def applicable(self, volume_ml: float) -> bool:
        """Vrai si la tolérance s'applique à ce volume."""
        return volume_ml > self.volume_minimal_ml

    def demi_bande_ml(self, volume_ml: float) -> float:
        """Demi-largeur de la bande admissible, en mL."""
        return self.terme_constant_ml + self.terme_relatif * abs(volume_ml)

    def conforme(self, volume_delivre_ml: float, volume_regle_ml: float) -> bool:
        """Vrai si l'écart tient dans la tolérance.

        Lève si la tolérance ne s'applique pas au volume considéré : retourner
        « conforme » hors du domaine d'application serait une conclusion
        inventée.
        """
        if not self.applicable(volume_delivre_ml):
            raise ValueError(
                f"Tolérance non applicable sous {self.volume_minimal_ml} mL "
                f"(volume délivré {volume_delivre_ml} mL) : aucun critère "
                "normatif public ne couvre ce point."
            )
        ecart = abs(volume_delivre_ml - volume_regle_ml)
        return ecart <= self.demi_bande_ml(volume_delivre_ml)

    def marge_relative(self, volume_delivre_ml: float, volume_regle_ml: float) -> float:
        """Rapport `écart / demi-bande` : < 1 conforme, > 1 non conforme."""
        ecart = abs(volume_delivre_ml - volume_regle_ml)
        return ecart / self.demi_bande_ml(volume_delivre_ml)


def tolerance_depuis_jeu(jeu: JeuValidation) -> ToleranceVolume:
    """Construit la tolérance depuis le jeu de données versionné.

    Les coefficients ne sont pas écrits dans le code : ils viennent du fichier de
    données, comme toute autre valeur numérique traçable (ADR-001, § 3.4).
    """
    termes = {str(p.condition("terme")): p.valeur for p in jeu.points}
    try:
        return ToleranceVolume(
            terme_constant_ml=termes["constant_ml"],
            terme_relatif=termes["proportionnel_pourcent"] / 100.0,
            volume_minimal_ml=termes["volume_minimal_applicable_ml"],
        )
    except KeyError as exc:
        raise ErreurReferences(f"Terme de tolérance manquant : {exc}") from exc


# ---------------------------------------------------------------------------
# Confrontation simulation / mesure.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ComparaisonValidation:
    """Confrontation d'une valeur simulée à un point de mesure publié."""

    jeu: str
    point: PointValidation
    bilan: BilanIncertitude

    @property
    def valide(self) -> bool:
        """Vrai si `|E| ≤ U_val`."""
        return self.bilan.valide

    def rapport(self) -> str:
        """Ligne de tableau pour le rapport de validation."""
        return f"{self.point.etiquette():<62} {self.bilan.rapport()}"


def comparer(
    jeu: JeuValidation,
    point: PointValidation,
    valeur_simulee: float,
    u_numerique: float,
    u_entree: float,
) -> ComparaisonValidation:
    """Construit la comparaison ASME d'un point, `U_donnée` venant du jeu."""
    return ComparaisonValidation(
        jeu=jeu.nom,
        point=point,
        bilan=BilanIncertitude(
            valeur_simulee=valeur_simulee,
            valeur_donnee=point.valeur,
            u_numerique=u_numerique,
            u_entree=u_entree,
            u_donnee=point.incertitude,
        ),
    )


def intervalle_donnees(jeu: JeuValidation) -> tuple[float, float]:
    """Enveloppe `[min − U, max + U]` des mesures d'un jeu.

    Utile lorsque l'appariement point par point n'est pas défendable (dispositifs
    d'architecture différente) : on vérifie alors que la simulation tombe dans
    l'enveloppe de ce qui a été mesuré, ce qui est une affirmation plus faible
    mais honnête.
    """
    bas = min(p.valeur - p.incertitude for p in jeu.points)
    haut = max(p.valeur + p.incertitude for p in jeu.points)
    return (bas, haut)
