"""Test de mutation autonome du noyau (§ 5.10, M9.6/M9.7).

Le test de mutation mesure la **qualité de la suite de tests** elle-même :
on injecte de petites fautes (mutants) dans le code du noyau et l'on vérifie que
la suite de tests les **détecte** (mutant « tué »). Un mutant survivant révèle
soit une lacune de test, soit une équivalence sémantique à justifier (M9.7).

Ce module fournit un moteur de mutation **sans dépendance externe** (le paquet
``mutmut`` du groupe ``verif`` n'étant pas requis pour exécuter la démonstration).
Il applique des mutations textuelles simples sur une copie du fichier source,
recharge le module muté, et exécute un **oracle** — une fonction de test rapide
qui doit échouer sur le mutant.

Les opérateurs de mutation implémentés (classiques) :

* échange arithmétique (``+`` ↔ ``-``, ``*`` ↔ ``/``) ;
* inversion de comparaison (``<`` ↔ ``>=``, ``<=`` ↔ ``>``) ;
* négation booléenne (``and`` ↔ ``or``) ;
* remplacement de constante (``0`` ↔ ``1``).

Le moteur est déterministe (ADR-005) : mêmes mutants, même ordre.
"""

from __future__ import annotations

import importlib
import importlib.util
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

#: Opérateurs de mutation : (motif, remplacement, étiquette).
OPERATEURS: tuple[tuple[str, str, str], ...] = (
    (" + ", " - ", "arith:+->-"),
    (" - ", " + ", "arith:->+"),
    (" * ", " / ", "arith:*->/"),
    (" < ", " >= ", "cmp:<->>="),
    (" <= ", " > ", "cmp:<=->>"),
    (" > ", " <= ", "cmp:>-><="),
    (" >= ", " < ", "cmp:>=-><"),
    (" and ", " or ", "bool:and->or"),
    (" or ", " and ", "bool:or->and"),
)


@dataclass(frozen=True)
class Mutant:
    """Un mutant : ligne modifiée et étiquette d'opérateur."""

    numero_ligne: int
    etiquette: str
    ligne_originale: str
    ligne_mutee: str


@dataclass(frozen=True)
class ResultatMutation:
    """Résultat d'une campagne de mutation sur un module."""

    module: str
    total: int
    tues: int
    survivants: list[Mutant]

    @property
    def score(self) -> float:
        """Score de mutation : fraction de mutants tués (0..1)."""
        if self.total == 0:
            return 1.0
        return self.tues / self.total


def generer_mutants(source: str) -> list[tuple[Mutant, str]]:
    """Génère les mutants d'un source ; retourne (mutant, source_muté).

    Un seul remplacement par mutant (première occurrence sur la ligne), pour
    isoler l'effet de chaque mutation.
    """
    lignes = source.splitlines(keepends=True)
    mutants: list[tuple[Mutant, str]] = []
    for i, ligne in enumerate(lignes):
        code = ligne.split("#", 1)[0]  # ignorer les commentaires
        if not code.strip() or code.lstrip().startswith(('"', "'")):
            continue
        for motif, remplacement, etiquette in OPERATEURS:
            if motif in code:
                ligne_mutee = ligne.replace(motif, remplacement, 1)
                mut_lignes = list(lignes)
                mut_lignes[i] = ligne_mutee
                mutants.append(
                    (
                        Mutant(
                            numero_ligne=i + 1,
                            etiquette=etiquette,
                            ligne_originale=ligne.strip(),
                            ligne_mutee=ligne_mutee.strip(),
                        ),
                        "".join(mut_lignes),
                    )
                )
    return mutants


def _charger_module_depuis_source(nom: str, source: str, chemin: Path) -> ModuleType:
    """Charge un module à partir d'un source en mémoire (isolé du cache)."""
    spec = importlib.util.spec_from_loader(nom, loader=None, origin=str(chemin))
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    exec(compile(source, str(chemin), "exec"), module.__dict__)
    return module


def executer_campagne(
    chemin_module: Path,
    nom_symbolique: str,
    oracle: Callable[[ModuleType], None],
) -> ResultatMutation:
    """Exécute une campagne de mutation sur un module via un oracle.

    ``oracle`` reçoit le module (original ou muté) et DOIT lever une
    :class:`AssertionError` (ou toute exception) lorsque le comportement est
    incorrect. Un mutant est **tué** si l'oracle échoue sur lui ; il **survit**
    si l'oracle passe malgré la mutation.
    """
    source = chemin_module.read_text(encoding="utf-8")
    # Sanity : l'oracle DOIT passer sur le module original.
    original = _charger_module_depuis_source(nom_symbolique, source, chemin_module)
    oracle(original)

    mutants = generer_mutants(source)
    tues = 0
    survivants: list[Mutant] = []
    for mutant, source_mute in mutants:
        try:
            module_mute = _charger_module_depuis_source(
                nom_symbolique, source_mute, chemin_module
            )
            oracle(module_mute)
        except Exception:  # noqa: BLE001 - toute exception = mutant tué
            tues += 1
        else:
            survivants.append(mutant)
    return ResultatMutation(
        module=nom_symbolique,
        total=len(mutants),
        tues=tues,
        survivants=survivants,
    )
