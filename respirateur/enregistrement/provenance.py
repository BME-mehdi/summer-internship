"""Enregistrement — provenance et traçabilité d'une grandeur (§ 5.15, M5).

Pour toute grandeur affichée, l'IHM (M6) DOIT pouvoir remonter à :

* l'**équation** qui l'a produite ;
* ses **entrées instantanées** ;
* l'emplacement **fichier:ligne** du calcul.

Ce module fournit la structure :class:`Provenance` qui porte ces informations,
ainsi qu'un décorateur/utilitaire capturant automatiquement le site d'appel.

Il fournit aussi :func:`sha_git`, qui lit le SHA du dépôt pour l'estampiller
dans les exports (ADR-005, porte G5.6), sans dépendance à un binaire git : la
référence ``HEAD`` est résolue directement dans ``.git``.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RACINE_PROJET = Path(__file__).resolve().parent.parent.parent


@dataclass(frozen=True)
class Provenance:
    """Traçabilité complète d'une grandeur calculée (§ 5.15)."""

    grandeur: str
    equation: str
    entrees: tuple[tuple[str, float], ...]
    fichier: str
    ligne: int

    def emplacement(self) -> str:
        """Renvoie l'emplacement ``fichier:ligne`` du calcul."""
        return f"{self.fichier}:{self.ligne}"

    def en_dict(self) -> dict[str, Any]:
        """Représentation sérialisable de la provenance."""
        return {
            "grandeur": self.grandeur,
            "equation": self.equation,
            "entrees": dict(self.entrees),
            "emplacement": self.emplacement(),
        }


def tracer(
    grandeur: str,
    equation: str,
    entrees: dict[str, float],
    profondeur: int = 1,
) -> Provenance:
    """Capture la provenance d'une grandeur au site d'appel.

    ``profondeur`` indique de combien de cadres remonter pour désigner le code
    « utilisateur » qui a produit la grandeur (1 = l'appelant direct).
    """
    cadre = inspect.stack()[profondeur]
    try:
        chemin = Path(cadre.filename)
        try:
            fichier = str(chemin.relative_to(RACINE_PROJET))
        except ValueError:
            fichier = chemin.name
        return Provenance(
            grandeur=grandeur,
            equation=equation,
            entrees=tuple(sorted(entrees.items())),
            fichier=fichier,
            ligne=cadre.lineno,
        )
    finally:
        del cadre


@dataclass
class RegistreProvenance:
    """Collecte les provenances des grandeurs publiées durant une exécution."""

    _entrees: dict[str, Provenance] = field(default_factory=dict)

    def enregistrer(self, provenance: Provenance) -> None:
        """Mémorise la provenance d'une grandeur (écrase la précédente)."""
        self._entrees[provenance.grandeur] = provenance

    def resoudre(self, grandeur: str) -> Provenance | None:
        """Retourne la provenance d'une grandeur, ou None si inconnue."""
        return self._entrees.get(grandeur)

    def grandeurs(self) -> list[str]:
        """Liste des grandeurs tracées."""
        return sorted(self._entrees)


def sha_git(racine: Path = RACINE_PROJET) -> str:
    """Résout le SHA de ``HEAD`` en lisant ``.git`` (sans binaire git).

    Retourne ``"inconnu"`` si le dépôt n'est pas résolvable (ADR-005 : la
    provenance reste renseignée, même dégradée).
    """
    git = racine / ".git"
    try:
        tete = (git / "HEAD").read_text(encoding="utf-8").strip()
        if tete.startswith("ref:"):
            ref = tete.split(":", 1)[1].strip()
            chemin_ref = git / ref
            if chemin_ref.exists():
                return chemin_ref.read_text(encoding="utf-8").strip()
            # Référence empaquetée.
            packed = git / "packed-refs"
            if packed.exists():
                for ligne in packed.read_text(encoding="utf-8").splitlines():
                    if ligne.endswith(ref):
                        return ligne.split()[0]
            return "inconnu"
        return tete  # HEAD détachée : SHA direct.
    except OSError:
        return "inconnu"
