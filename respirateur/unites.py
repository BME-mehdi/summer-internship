"""Facteurs et fonctions de conversion d'unités (ADR-001).

Ce module est le **détenteur unique** de tout facteur de conversion du projet.
Aucun autre module du noyau ne DOIT coder en dur un facteur de conversion :
il DOIT importer les constantes ou fonctions définies ici.

Convention interne stricte (ADR-001) — le noyau manipule exclusivement le SI :

* pression        : pascal            (Pa)
* volume          : mètre cube        (m³)
* débit           : mètre cube/s      (m³·s⁻¹)
* temps           : seconde           (s)
* température     : kelvin            (K)
* quantité        : mole              (mol)
* masse           : kilogramme        (kg)
* énergie         : joule             (J)

La conversion vers les unités cliniques (cmH₂O, mL, L·min⁻¹, %, °C, mmHg)
DOIT se produire uniquement aux frontières d'affichage et d'export.
"""

from __future__ import annotations

# --------------------------------------------------------------------------
# Constantes physiques de référence servant à définir les facteurs.
# --------------------------------------------------------------------------
#: Accélération de la pesanteur normale (m·s⁻²), CGPM 1901.
G_NORMALE: float = 9.80665
#: Masse volumique de l'eau utilisée pour la définition du cmH₂O à 4 °C (kg·m⁻³).
RHO_EAU_4C: float = 999.972
#: Masse volumique du mercure à 0 °C (kg·m⁻³), pour la définition du mmHg.
RHO_MERCURE_0C: float = 13595.1
#: Pression atmosphérique normale (Pa).
PRESSION_ATMOSPHERIQUE_NORMALE: float = 101325.0
#: Zéro Celsius en kelvin.
ZERO_CELSIUS_EN_K: float = 273.15
#: Constante des gaz parfaits (J·mol⁻¹·K⁻¹), CODATA.
R_GAZ_PARFAITS: float = 8.314462618

# --------------------------------------------------------------------------
# Facteurs de conversion « unité clinique → SI ».
# Chaque facteur multiplie une valeur clinique pour obtenir la valeur SI.
# --------------------------------------------------------------------------
#: 1 cmH₂O = ρ_eau · g · 0,01 m  ≈ 98,0665 Pa (valeur conventionnelle exacte).
CMH2O_VERS_PA: float = 98.0665
#: 1 mmHg = ρ_Hg · g · 0,001 m  ≈ 133,322 Pa.
MMHG_VERS_PA: float = RHO_MERCURE_0C * G_NORMALE * 1.0e-3
#: 1 mbar = 100 Pa.
MBAR_VERS_PA: float = 100.0
#: 1 kPa = 1000 Pa.
KPA_VERS_PA: float = 1000.0
#: 1 mL = 1e-6 m³.
ML_VERS_M3: float = 1.0e-6
#: 1 L = 1e-3 m³.
L_VERS_M3: float = 1.0e-3
#: 1 L·min⁻¹ = 1e-3 / 60 m³·s⁻¹.
L_PAR_MIN_VERS_M3_PAR_S: float = 1.0e-3 / 60.0
#: 1 mL·s⁻¹ = 1e-6 m³·s⁻¹.
ML_PAR_S_VERS_M3_PAR_S: float = 1.0e-6

# --------------------------------------------------------------------------
# Fonctions de conversion bidirectionnelles.
# Nommage : <grandeur>_<origine>_vers_<cible>.
# --------------------------------------------------------------------------


def cmh2o_vers_pa(valeur: float) -> float:
    """Convertit une pression exprimée en cmH₂O vers des pascals."""
    return valeur * CMH2O_VERS_PA


def pa_vers_cmh2o(valeur: float) -> float:
    """Convertit une pression exprimée en pascals vers des cmH₂O."""
    return valeur / CMH2O_VERS_PA


def mmhg_vers_pa(valeur: float) -> float:
    """Convertit une pression exprimée en mmHg vers des pascals."""
    return valeur * MMHG_VERS_PA


def pa_vers_mmhg(valeur: float) -> float:
    """Convertit une pression exprimée en pascals vers des mmHg."""
    return valeur / MMHG_VERS_PA


def ml_vers_m3(valeur: float) -> float:
    """Convertit un volume exprimé en millilitres vers des mètres cubes."""
    return valeur * ML_VERS_M3


def m3_vers_ml(valeur: float) -> float:
    """Convertit un volume exprimé en mètres cubes vers des millilitres."""
    return valeur / ML_VERS_M3


def l_vers_m3(valeur: float) -> float:
    """Convertit un volume exprimé en litres vers des mètres cubes."""
    return valeur * L_VERS_M3


def m3_vers_l(valeur: float) -> float:
    """Convertit un volume exprimé en mètres cubes vers des litres."""
    return valeur / L_VERS_M3


def l_par_min_vers_m3_par_s(valeur: float) -> float:
    """Convertit un débit exprimé en L·min⁻¹ vers des m³·s⁻¹."""
    return valeur * L_PAR_MIN_VERS_M3_PAR_S


def m3_par_s_vers_l_par_min(valeur: float) -> float:
    """Convertit un débit exprimé en m³·s⁻¹ vers des L·min⁻¹."""
    return valeur / L_PAR_MIN_VERS_M3_PAR_S


def celsius_vers_kelvin(valeur: float) -> float:
    """Convertit une température exprimée en °C vers des kelvins."""
    return valeur + ZERO_CELSIUS_EN_K


def kelvin_vers_celsius(valeur: float) -> float:
    """Convertit une température exprimée en kelvins vers des °C."""
    return valeur - ZERO_CELSIUS_EN_K


def fraction_vers_pourcent(valeur: float) -> float:
    """Convertit une fraction (0..1) vers un pourcentage (0..100)."""
    return valeur * 100.0


def pourcent_vers_fraction(valeur: float) -> float:
    """Convertit un pourcentage (0..100) vers une fraction (0..1)."""
    return valeur / 100.0
