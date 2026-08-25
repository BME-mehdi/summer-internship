"""Bancs d'essai du vaporisateur et de l'absorbeur (§ 5, M7.8).

* :func:`banc_vaporisateur` — concentration délivrée en fonction du réglage de
  cadran, pour plusieurs débits de gaz frais (et pressions ambiantes).
* :func:`banc_absorbeur` — percée en fonction de la charge cumulée de CO₂.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from respirateur.composants.absorbeur import AbsorbeurChauxSodee
from respirateur.composants.vaporisateur import VaporisateurByPassVariable
from respirateur.unites import PRESSION_ATMOSPHERIQUE_NORMALE


@dataclass(frozen=True)
class CourbeVaporisateur:
    """Concentration délivrée vs réglage de cadran, par débit de gaz frais."""

    cadrans: np.ndarray
    concentrations: np.ndarray       # (n_debits, n_cadrans)
    debits: tuple[float, ...]


def banc_vaporisateur(
    agent: str = "sevoflurane",
    cadrans: np.ndarray | None = None,
    debits: tuple[float, ...] = (1.6667e-5, 5.0e-5, 1.6667e-4),
    pression_ambiante: float = PRESSION_ATMOSPHERIQUE_NORMALE,
) -> CourbeVaporisateur:
    """Trace la concentration délivrée en fonction du cadran, par débit."""
    if cadrans is None:
        cadrans = np.linspace(0.002, 0.08, 40)
    concentrations = np.zeros((len(debits), len(cadrans)), dtype=float)
    for j, cadran in enumerate(cadrans):
        for i, _debit in enumerate(debits):
            vapo = VaporisateurByPassVariable(
                "vapo_banc", agent=agent, reglage_cadran=float(cadran)
            )
            concentrations[i, j] = vapo.concentration_delivree(pression_ambiante)
    return CourbeVaporisateur(
        cadrans=np.asarray(cadrans, dtype=float),
        concentrations=concentrations,
        debits=debits,
    )


@dataclass(frozen=True)
class CourbePercee:
    """Fraction de CO₂ traversant l'absorbeur en fonction de la charge cumulée."""

    charge_cumulee: np.ndarray       # mol de CO₂ injectées
    fraction_percee: np.ndarray      # fraction de CO₂ sortant (0..1)
    charge_a_percee: float           # mol à la percée (fraction sortante > 1 %)


def banc_absorbeur(
    capacite_totale: float = 4.5,
    co2_par_pas: float = 0.02,
    nb_pas: int = 400,
) -> CourbePercee:
    """Injecte un CO₂ constant et relève la percée en fonction de la charge."""
    absorbeur = AbsorbeurChauxSodee("abs_banc", capacite_totale=capacite_totale)
    charge = np.zeros(nb_pas, dtype=float)
    fraction = np.zeros(nb_pas, dtype=float)
    cumul = 0.0
    charge_a_percee = float("nan")
    for k in range(nb_pas):
        bilan = absorbeur.absorber(co2_par_pas, agent=None, moles_agent=0.0, dt=1.0)
        cumul += co2_par_pas
        charge[k] = cumul
        fraction[k] = bilan["co2_sortant"] / co2_par_pas if co2_par_pas > 0 else 0.0
        if np.isnan(charge_a_percee) and fraction[k] > 0.01:
            charge_a_percee = cumul
    return CourbePercee(
        charge_cumulee=charge,
        fraction_percee=fraction,
        charge_a_percee=charge_a_percee,
    )
