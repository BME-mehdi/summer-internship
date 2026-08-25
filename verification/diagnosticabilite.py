"""Analyse de diagnosticabilité des défauts (§ 5.10, M8.8).

Construit la **matrice de signatures** défaut × observation, identifie les
paires de défauts **structurellement indiscernables** (aliasées) sous un jeu de
capteurs donné, et résout le problème inverse de conception : quel ajout
**minimal** d'observation rend ces paires isolables.

La signature d'un défaut est le vecteur des sens d'évolution qu'il induit sur un
ensemble d'observations candidates : ``+1`` (hausse), ``-1`` (baisse), ``0``
(inchangé). Deux défauts sont aliasés si leurs signatures coïncident sur le jeu
d'observations **disponibles**.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np

#: Observations candidates (couche perception). L'ordre fixe indexe les colonnes.
OBSERVATIONS_CANDIDATES: tuple[str, ...] = (
    "pression_voies",       # capteur de pression des voies
    "volume_courant",       # volume expiré mesuré
    "co2_inspire",          # capnographie, ligne de base
    "co2_expire",           # capnographie, plateau
    "fio2",                 # cellule O₂
    "agent_expire",         # analyseur d'agent
    "co_inspire",           # (non instrumenté en standard)
    "debit_moteur",         # débit du gaz moteur (piston)
)

#: Signature de référence de chaque défaut : sens d'évolution par observation.
#: Convention : +1 hausse, -1 baisse, 0 inchangé.
SIGNATURES: dict[str, dict[str, int]] = {
    "debranchement": {
        "pression_voies": -1, "volume_courant": -1, "co2_expire": -1, "co2_inspire": 0,
        "fio2": 0, "agent_expire": -1, "co_inspire": 0, "debit_moteur": 0,
    },
    "coudure_tube": {
        "pression_voies": +1, "volume_courant": -1, "co2_expire": -1, "co2_inspire": 0,
        "fio2": 0, "agent_expire": 0, "co_inspire": 0, "debit_moteur": 0,
    },
    "fuite_ballonnet": {
        "pression_voies": -1, "volume_courant": -1, "co2_expire": -1, "co2_inspire": 0,
        "fio2": 0, "agent_expire": 0, "co_inspire": 0, "debit_moteur": 0,
    },
    "absorbant_epuise": {
        "pression_voies": 0, "volume_courant": 0, "co2_expire": 0, "co2_inspire": +1,
        "fio2": 0, "agent_expire": 0, "co_inspire": 0, "debit_moteur": 0,
    },
    "clapet_incompetent": {
        "pression_voies": 0, "volume_courant": 0, "co2_expire": 0, "co2_inspire": +1,
        "fio2": 0, "agent_expire": 0, "co_inspire": 0, "debit_moteur": 0,
    },
    "absorbant_desseche": {
        "pression_voies": 0, "volume_courant": 0, "co2_expire": 0, "co2_inspire": 0,
        "fio2": 0, "agent_expire": 0, "co_inspire": +1, "debit_moteur": 0,
    },
    "valve_decouplage": {
        "pression_voies": 0, "volume_courant": -1, "co2_expire": -1, "co2_inspire": 0,
        "fio2": 0, "agent_expire": 0, "co_inspire": 0, "debit_moteur": 0,
    },
    "vaporisateur_ouvert": {
        "pression_voies": 0, "volume_courant": 0, "co2_expire": 0, "co2_inspire": 0,
        "fio2": 0, "agent_expire": +1, "co_inspire": 0, "debit_moteur": 0,
    },
    "panne_o2": {
        "pression_voies": 0, "volume_courant": 0, "co2_expire": 0, "co2_inspire": 0,
        "fio2": -1, "agent_expire": 0, "co_inspire": 0, "debit_moteur": 0,
    },
    "fuite_soufflet": {
        "pression_voies": 0, "volume_courant": -1, "co2_expire": -1, "co2_inspire": 0,
        "fio2": 0, "agent_expire": 0, "co_inspire": 0, "debit_moteur": -1,
    },
}

#: Jeu de capteurs de base (§ 5.10) : sans capteur de CO inspiré ni débit moteur.
CAPTEURS_BASE: tuple[str, ...] = (
    "pression_voies", "volume_courant", "co2_inspire", "co2_expire", "fio2", "agent_expire",
)


@dataclass
class ResultatDiagnosticabilite:
    """Résultat d'une analyse : matrice, paires aliasées, capteurs utilisés."""

    defauts: tuple[str, ...]
    observations: tuple[str, ...]
    matrice: np.ndarray                        # (n_defauts, n_observations)
    paires_aliasees: list[tuple[str, str]]


class AnalyseDiagnosticabilite:
    """Analyse de diagnosticabilité paramétrée par le jeu de capteurs disponible."""

    def __init__(
        self,
        signatures: dict[str, dict[str, int]] | None = None,
        observations: tuple[str, ...] = CAPTEURS_BASE,
    ) -> None:
        self.signatures = signatures if signatures is not None else SIGNATURES
        self.observations = observations

    def construire_matrice(self) -> np.ndarray:
        """Construit la matrice de signatures défaut × observation."""
        defauts = tuple(self.signatures.keys())
        mat = np.zeros((len(defauts), len(self.observations)), dtype=int)
        for i, defaut in enumerate(defauts):
            for j, obs in enumerate(self.observations):
                mat[i, j] = self.signatures[defaut].get(obs, 0)
        return mat

    def detecter_aliasing(self) -> list[tuple[str, str]]:
        """Identifie les paires de défauts à signature identique (aliasées)."""
        defauts = tuple(self.signatures.keys())
        mat = self.construire_matrice()
        paires: list[tuple[str, str]] = []
        for (i, di), (j, dj) in combinations(enumerate(defauts), 2):
            if np.array_equal(mat[i], mat[j]):
                paires.append((di, dj))
        return paires

    def analyser(self) -> ResultatDiagnosticabilite:
        """Produit le résultat complet de diagnosticabilité."""
        return ResultatDiagnosticabilite(
            defauts=tuple(self.signatures.keys()),
            observations=self.observations,
            matrice=self.construire_matrice(),
            paires_aliasees=self.detecter_aliasing(),
        )

    def paires_irreductibles(self) -> list[tuple[str, str]]:
        """Paires aliasées même sous **toutes** les observations candidates.

        Ces paires sont structurellement indiscernables par les grandeurs
        instrumentables du modèle : aucun ajout de capteur ne les sépare. Elles
        DOIVENT être signalées comme telles (honnêteté du modèle).
        """
        etendu = AnalyseDiagnosticabilite(self.signatures, OBSERVATIONS_CANDIDATES)
        return etendu.detecter_aliasing()

    def placement_capteur_minimal(self) -> list[str]:
        """Résout le problème inverse : capteurs à ajouter pour lever l'aliasing.

        Recherche le plus petit sous-ensemble d'observations candidates non
        encore disponibles dont l'ajout lève **toutes les paires résolubles**
        (celles qui ne sont pas irréductibles). Retourne une liste vide s'il n'y
        a rien à lever.
        """
        aliasees_base = set(self.detecter_aliasing())
        irreductibles = set(self.paires_irreductibles())
        resolubles = aliasees_base - irreductibles
        if not resolubles:
            return []
        candidats = [o for o in OBSERVATIONS_CANDIDATES if o not in self.observations]
        for taille in range(1, len(candidats) + 1):
            for ajout in combinations(candidats, taille):
                obs_etendu = self.observations + ajout
                analyse = AnalyseDiagnosticabilite(self.signatures, obs_etendu)
                restantes = set(analyse.detecter_aliasing()) - irreductibles
                if not restantes:
                    return list(ajout)
        return candidats


def rapport_diagnosticabilite() -> str:
    """Produit un rapport texte de la diagnosticabilité sous capteurs de base."""
    analyse = AnalyseDiagnosticabilite()
    res = analyse.analyser()
    lignes = ["Matrice de diagnosticabilité (capteurs de base)", ""]
    entete = "défaut".ljust(22) + " ".join(o[:6].rjust(7) for o in res.observations)
    lignes.append(entete)
    for i, defaut in enumerate(res.defauts):
        cellules = " ".join(f"{v:+d}".rjust(7) for v in res.matrice[i])
        lignes.append(defaut.ljust(22) + cellules)
    lignes.append("")
    lignes.append(f"Paires aliasées (capteurs de base) : {res.paires_aliasees}")
    irreductibles = analyse.paires_irreductibles()
    lignes.append(f"Paires irréductibles (aucun capteur ne les sépare) : {irreductibles}")
    lignes.append(
        f"Capteur(s) minimal(aux) à ajouter (paires résolubles) : "
        f"{analyse.placement_capteur_minimal()}"
    )
    return "\n".join(lignes)
