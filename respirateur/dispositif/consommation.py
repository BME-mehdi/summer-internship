"""Consommation d'agent, coût et empreinte carbone (§ 5.9, M10.4).

Convertit un débit d'agent halogéné délivré en :

* **volume de liquide consommé** (mL) — via masse molaire et masse volumique du
  liquide ;
* **coût** — via le coût unitaire du liquide ;
* **équivalent CO₂ émis** (kg CO₂e) — via le potentiel de réchauffement global
  (PRG/GWP) de l'agent, cité dans ``references.yaml`` (G10.5).

Toutes les valeurs paramétriques proviennent de ``donnees/agents.yaml`` (tracées,
avec incertitude et source). Grandeurs internes en SI ; conversions aux
frontières uniquement.
"""

from __future__ import annotations

from dataclasses import dataclass

from respirateur.references import BaseReferences
from respirateur.unites import (
    PRESSION_ATMOSPHERIQUE_NORMALE,
    R_GAZ_PARFAITS,
    ZERO_CELSIUS_EN_K,
)

#: Volume molaire d'un gaz parfait à 20 °C et 1 atm (m³·mol⁻¹).
VOLUME_MOLAIRE_20C: float = (
    R_GAZ_PARFAITS * (ZERO_CELSIUS_EN_K + 20.0) / PRESSION_ATMOSPHERIQUE_NORMALE
)


@dataclass(frozen=True)
class ProprietesAgent:
    """Propriétés d'un agent nécessaires au calcul de consommation (SI + coût)."""

    nom: str
    masse_molaire: float          # kg·mol⁻¹
    masse_volumique_liquide: float  # kg·m⁻³
    cout_par_ml: float            # unité monétaire·mL⁻¹
    prg_100ans: float             # kg CO₂e·kg⁻¹

    @classmethod
    def depuis_references(cls, nom: str, refs: BaseReferences) -> ProprietesAgent:
        """Construit les propriétés depuis la base de références tracée."""
        return cls(
            nom=nom,
            masse_molaire=refs.valeur(f"{nom}_masse_molaire"),
            masse_volumique_liquide=refs.valeur(f"{nom}_masse_volumique_liquide"),
            cout_par_ml=refs.valeur(f"{nom}_cout_par_ml"),
            prg_100ans=refs.valeur(f"{nom}_prg_100ans"),
        )


@dataclass(frozen=True)
class BilanConsommation:
    """Bilan de consommation d'un épisode : liquide, coût, CO₂-équivalent."""

    moles_delivrees: float
    volume_liquide_ml: float
    masse_kg: float
    cout: float
    co2_equivalent_kg: float


def volume_gazeux_vers_moles(volume_gazeux: float) -> float:
    """Convertit un volume gazeux d'agent (m³, CNTP 20 °C) en moles."""
    return volume_gazeux / VOLUME_MOLAIRE_20C


def bilan_consommation(
    proprietes: ProprietesAgent,
    concentration_moyenne: float,
    debit_gaz_frais: float,
    duree: float,
) -> BilanConsommation:
    """Calcule le bilan de consommation d'agent sur une durée.

    L'agent est entraîné par le débit de gaz frais à la concentration volumique
    délivrée moyenne : ``V_agent_gazeux = concentration · débit · durée``.

    * ``concentration_moyenne`` : fraction volumique délivrée (sans dimension) ;
    * ``debit_gaz_frais`` : m³·s⁻¹ ; ``duree`` : s.
    """
    volume_agent_gazeux = concentration_moyenne * debit_gaz_frais * duree
    moles = volume_gazeux_vers_moles(volume_agent_gazeux)
    masse = moles * proprietes.masse_molaire
    volume_liquide_m3 = masse / proprietes.masse_volumique_liquide
    volume_liquide_ml = volume_liquide_m3 * 1.0e6
    cout = volume_liquide_ml * proprietes.cout_par_ml
    co2e = masse * proprietes.prg_100ans
    return BilanConsommation(
        moles_delivrees=moles,
        volume_liquide_ml=volume_liquide_ml,
        masse_kg=masse,
        cout=cout,
        co2_equivalent_kg=co2e,
    )
