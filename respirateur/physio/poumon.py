"""Modèles de poumon : RC linéaire et sigmoïde de Venegas (§ 5.9, M4).

Deux variantes sélectionnables par topologie :

* **RC linéaire** — compliance constante, `V = C·P` (relatif), résistance série ;
* **Venegas** — `V(P) = a + b·[1 + e^(−(P−c)/d)]⁻¹`, exposant les points
  d'inflexion inférieur et supérieur (réglage PEEP, surdistension).

Ces modèles appartiennent à la couche **vérité**. Toutes les grandeurs sont en
SI (pression relative en Pa, volume en m³, compliance en m³·Pa⁻¹).
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class PoumonRC:
    """Poumon linéaire résistance-compliance."""

    compliance: float
    resistance: float
    volume_repos: float = 0.0

    def volume(self, pression_relative: float) -> float:
        """Volume gazeux (m³) pour une pression alvéolaire relative donnée."""
        return self.volume_repos + self.compliance * pression_relative

    def compliance_locale(self, pression_relative: float) -> float:
        """Compliance locale `dV/dP` (constante pour le modèle RC)."""
        del pression_relative
        return self.compliance


@dataclass
class PoumonVenegas:
    """Poumon sigmoïde de Venegas.

    `V(P) = a + b·[1 + e^(−(P−c)/d)]⁻¹` ; `a` volume résiduel, `b` capacité
    vitale, `c` pression du point d'inflexion, `d` largeur de la transition.
    """

    a: float
    b: float
    c: float
    d: float
    resistance: float
    compliance_thoracique: float = 0.0

    def volume(self, pression_relative: float) -> float:
        """Volume gazeux (m³) pour une pression relative donnée."""
        return self.a + self.b / (1.0 + math.exp(-(pression_relative - self.c) / self.d))

    def compliance_locale(self, pression_relative: float) -> float:
        """Compliance locale `dV/dP` (m³·Pa⁻¹), maximale au point d'inflexion."""
        e = math.exp(-(pression_relative - self.c) / self.d)
        return self.b * e / (self.d * (1.0 + e) ** 2)

    def point_inflexion_inferieur(self) -> float:
        """Point d'inflexion inférieur (Pw) ≈ `c − 2·d` (coude bas de la sigmoïde)."""
        return self.c - 2.0 * self.d

    def point_inflexion_superieur(self) -> float:
        """Point d'inflexion supérieur ≈ `c + 2·d` (début de surdistension)."""
        return self.c + 2.0 * self.d

    def compliance_maximale(self) -> float:
        """Compliance locale au point d'inflexion central (`P = c`)."""
        return self.b / (4.0 * self.d)


def creer_poumon(parametres: dict[str, float]) -> PoumonRC | PoumonVenegas:
    """Fabrique un poumon depuis les paramètres de topologie.

    `parametres["modele"]` vaut `"rc"` ou `"venegas"`.
    """
    modele = str(parametres.get("modele", "rc"))
    if modele == "rc":
        return PoumonRC(
            compliance=float(parametres["compliance"]),
            resistance=float(parametres["resistance"]),
            volume_repos=float(parametres.get("volume_repos", 0.0)),
        )
    if modele == "venegas":
        return PoumonVenegas(
            a=float(parametres["a"]),
            b=float(parametres["b"]),
            c=float(parametres["c"]),
            d=float(parametres["d"]),
            resistance=float(parametres["resistance"]),
            compliance_thoracique=float(parametres.get("compliance_thoracique", 0.0)),
        )
    raise ValueError(f"Modèle de poumon inconnu : {modele!r}")
