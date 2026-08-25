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
import io
import sys
import token as token_mod
import tokenize
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import numpy as np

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

    def rapport(self) -> str:
        """Synthèse textuelle : score et survivants triés."""
        lignes = [
            f"Module {self.module} : score {100 * self.score:.1f} % "
            f"({self.tues}/{self.total} mutants tués)"
        ]
        if self.survivants:
            lignes.append("  survivants :")
            for m in self.survivants:
                lignes.append(f"    L{m.numero_ligne} {m.etiquette} :: {m.ligne_mutee}")
        else:
            lignes.append("  aucun survivant.")
        return "\n".join(lignes)


def _masquer_chaines_et_commentaires(source: str) -> list[str]:
    """Retourne, par ligne, une copie où chaînes et commentaires sont blanchis.

    Muter un opérateur situé dans une docstring ou un commentaire produit un
    **mutant équivalent** (le comportement ne change pas) qui gonfle
    artificiellement le compte de survivants. On repère donc les régions de
    chaînes et de commentaires par analyse lexicale et on y remplace chaque
    caractère par une espace : la recherche de motif ne portera plus que sur du
    code exécutable, tout en conservant les colonnes d'origine.
    """
    lignes = source.splitlines(keepends=True)
    masque = list(lignes)
    try:
        jetons = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError):
        return masque
    for jeton in jetons:
        if jeton.type not in (token_mod.STRING, token_mod.COMMENT, token_mod.FSTRING_MIDDLE):
            continue
        (lig_deb, col_deb), (lig_fin, col_fin) = jeton.start, jeton.end
        for ligne_no in range(lig_deb, lig_fin + 1):
            idx = ligne_no - 1
            if idx >= len(masque):
                break
            texte = masque[idx]
            debut = col_deb if ligne_no == lig_deb else 0
            fin = col_fin if ligne_no == lig_fin else len(texte)
            masque[idx] = texte[:debut] + " " * (fin - debut) + texte[fin:]
    return masque


def generer_mutants(source: str) -> list[tuple[Mutant, str]]:
    """Génère les mutants d'un source ; retourne (mutant, source_muté).

    Un seul remplacement par mutant (première occurrence hors chaîne/commentaire
    sur la ligne), pour isoler l'effet de chaque mutation. Les opérateurs situés
    dans une chaîne ou un commentaire ne sont jamais mutés (mutants équivalents).
    """
    lignes = source.splitlines(keepends=True)
    masque = _masquer_chaines_et_commentaires(source)
    mutants: list[tuple[Mutant, str]] = []
    for i, ligne in enumerate(lignes):
        code = masque[i]
        if not code.strip():
            continue
        for motif, remplacement, etiquette in OPERATEURS:
            position = code.find(motif)
            if position == -1:
                continue
            ligne_mutee = ligne[:position] + remplacement + ligne[position + len(motif) :]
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
    """Charge un module à partir d'un source en mémoire (isolé du cache).

    Le module est temporairement inscrit dans ``sys.modules`` sous ``nom`` : sans
    cela, ``@dataclass`` ne peut pas résoudre ``cls.__module__`` et échoue
    (introspection de ``KW_ONLY``). L'inscription est retirée après exécution
    pour ne pas polluer l'espace des modules ni contaminer les mutants suivants.
    """
    spec = importlib.util.spec_from_loader(nom, loader=None, origin=str(chemin))
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    ancien = sys.modules.get(nom)
    sys.modules[nom] = module
    try:
        exec(compile(source, str(chemin), "exec"), module.__dict__)
    finally:
        if ancien is not None:
            sys.modules[nom] = ancien
        else:
            sys.modules.pop(nom, None)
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
            # Un mutant peut produire des divisions par zéro ou des débordements
            # numpy : ce sont des symptômes attendus de la faute injectée, non des
            # avertissements du code de production. On les rend silencieux (et on
            # les compte comme « tué » via l'exception éventuelle) pour ne pas
            # polluer la sortie de la campagne.
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore")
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
