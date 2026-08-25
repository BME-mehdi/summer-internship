"""Cohorte virtuelle de patients (§ 5.9, M11.1).

Génère une cohorte d'archétypes physiologiques à partir des distributions
paramétriques **déclarées dans ``donnees/references.yaml``** (jamais en dur —
ADR-001). Chaque archétype fixe une moyenne et une incertitude de compliance et
de résistance respiratoires ; l'échantillonnage tire des patients individuels
autour de ces moyennes.

Le déterminisme par graine est garanti : un même ``(archetype, graine, indice)``
produit toujours le même patient, indépendamment de l'ordre ou du parallélisme
d'exécution (ADR-005, G11.4). C'est obtenu en dérivant une graine par patient à
partir d'un hachage stable, sans état global partagé.

Archétypes couverts (M11.1) : nouveau-né, enfant, adulte normal, adulte obèse,
SDRA, BPCO, pneumopéritoine laparoscopique, bronchospasme.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np

from respirateur.physio.poumon import PoumonRC
from respirateur.references import BaseReferences, charger_references

#: Archétypes de la cohorte : clé interne → libellé lisible.
ARCHETYPES: dict[str, str] = {
    "nouveau_ne": "nouveau-né",
    "enfant": "enfant",
    "adulte_normal": "adulte normal",
    "adulte_obese": "adulte obèse",
    "sdra": "SDRA",
    "bpco": "BPCO",
    "pneumoperitoine": "pneumopéritoine laparoscopique",
    "bronchospasme": "bronchospasme",
}


@dataclass(frozen=True)
class Patient:
    """Un patient virtuel : archétype et paramètres respiratoires SI."""

    archetype: str
    indice: int
    compliance: float          # m³·Pa⁻¹
    resistance: float          # Pa·s·m⁻³

    def poumon(self) -> PoumonRC:
        """Instancie le modèle de poumon RC correspondant."""
        return PoumonRC(compliance=self.compliance, resistance=self.resistance)


def _graine_patient(graine_base: int, archetype: str, indice: int) -> int:
    """Dérive une graine stable et indépendante par patient (déterminisme parallèle).

    Le hachage SHA-256 de ``(graine_base, archetype, indice)`` donne une graine
    reproductible quel que soit l'ordre d'évaluation — condition de G11.4.
    """
    cle = f"{graine_base}:{archetype}:{indice}".encode()
    digest = hashlib.sha256(cle).digest()
    return int.from_bytes(digest[:8], "big")


def _moyenne_ecart(
    refs: BaseReferences, archetype: str
) -> tuple[float, float, float, float]:
    """Retourne (compliance μ, compliance σ, résistance μ, résistance σ)."""
    ec = refs.entree(f"cohorte_{archetype}_compliance")
    er = refs.entree(f"cohorte_{archetype}_resistance")
    return ec.valeur, ec.incertitude, er.valeur, er.incertitude


def echantillonner_patient(
    archetype: str,
    indice: int,
    refs: BaseReferences,
    graine_base: int = 0,
) -> Patient:
    """Échantillonne un patient d'un archétype (compliance/résistance tirées).

    Les tirages sont normaux, tronqués à des valeurs strictement positives
    physiquement plausibles (au moins 10 % de la moyenne).
    """
    c_mu, c_sigma, r_mu, r_sigma = _moyenne_ecart(refs, archetype)
    rng = np.random.default_rng(_graine_patient(graine_base, archetype, indice))
    compliance = float(max(rng.normal(c_mu, c_sigma), 0.1 * c_mu))
    resistance = float(max(rng.normal(r_mu, r_sigma), 0.1 * r_mu))
    return Patient(
        archetype=archetype,
        indice=indice,
        compliance=compliance,
        resistance=resistance,
    )


def generer_cohorte(
    n_par_archetype: int = 10,
    graine_base: int = 0,
    refs: BaseReferences | None = None,
) -> list[Patient]:
    """Génère la cohorte complète (``n_par_archetype`` patients par archétype).

    L'ordre de sortie est déterministe (archétypes dans l'ordre de ``ARCHETYPES``,
    indices croissants). Grâce aux graines dérivées, un patient donné est
    identique quel que soit le parallélisme d'exécution.
    """
    base = refs if refs is not None else charger_references()
    cohorte: list[Patient] = []
    for archetype in ARCHETYPES:
        for indice in range(n_par_archetype):
            cohorte.append(
                echantillonner_patient(archetype, indice, base, graine_base)
            )
    return cohorte
