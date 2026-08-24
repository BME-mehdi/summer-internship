"""Humidité : pression de vapeur de l'eau, condensation, ECH (§ M3).

Grandeurs en SI. L'humidité relative est sans dimension (0..1).
"""

from __future__ import annotations

import math


def pression_vapeur_saturante_eau(temperature: float) -> float:
    """Pression de vapeur saturante de l'eau (Pa) — formule de Magnus (T en K).

    Valide autour des températures physiologiques (0–50 °C).
    """
    t_celsius = temperature - 273.15
    # Magnus : Psat(hPa) = 6,112·exp(17,62·t/(243,12+t)), t en °C.
    p_hpa = 6.112 * math.exp(17.62 * t_celsius / (243.12 + t_celsius))
    return p_hpa * 100.0  # hPa → Pa


def humidite_absolue(humidite_relative: float, temperature: float) -> float:
    """Pression partielle de vapeur d'eau (Pa) pour une humidité relative donnée."""
    return humidite_relative * pression_vapeur_saturante_eau(temperature)


def condensation_moles(
    moles_eau: float,
    volume: float,
    temperature: float,
) -> float:
    """Moles d'eau condensées si la vapeur dépasse la saturation.

    Retourne la quantité (mol) à retirer de la phase vapeur ; 0 si sous-saturé.
    """
    from respirateur.gaz.melange import moles_gaz_parfait

    p_sat = pression_vapeur_saturante_eau(temperature)
    moles_sat = moles_gaz_parfait(volume, p_sat, temperature)
    exces = moles_eau - moles_sat
    return max(exces, 0.0)


def rendement_ech(
    efficacite_hygrometrique: float,
    humidite_entree: float,
    humidite_expiree: float,
) -> float:
    """Humidité restituée par un échangeur de chaleur et d'humidité (ECH).

    Interpolation linéaire par l'efficacité entre l'humidité d'entrée et
    l'humidité expirée conservée.
    """
    return humidite_entree + efficacite_hygrometrique * (humidite_expiree - humidite_entree)
