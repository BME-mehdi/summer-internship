"""Entraînement par piston à servo-position (§ 5.6, M4).

Le piston déplace un volume de gaz par translation d'un cylindre. En commande,
c'est un actionneur : une consigne de position (m) est asservie avec limites de
vitesse et d'accélération, produisant un débit `Q = aire · vitesse` imposé au
circuit. Il est représenté dans le réseau MNA par une **source de débit** entre
son port d'entrée et son port de sortie.

Le piston possède une compliance interne (gaz comprimé dans le cylindre)
modélisée par une capacité en parallèle. Couche vérité ; grandeurs en SI.
"""

from __future__ import annotations

import numpy as np

from respirateur.composants.base import Composant
from respirateur.reseau.elements import Capacite, Element, SourceDebit


class EntrainementPiston(Composant):
    """Piston asservi en position, source de débit pour le circuit."""

    def __init__(
        self,
        identifiant: str,
        course_max: float,
        aire: float,
        compliance_interne: float = 1.0e-9,
        vitesse_max: float = 2.0,
    ) -> None:
        super().__init__(identifiant, ports=("entree", "sortie"))
        self.course_max = course_max
        self.aire = aire
        self.compliance_interne = compliance_interne
        self.vitesse_max = vitesse_max
        self.position = 0.0
        self.vitesse = 0.0
        self._consigne_position = 0.0
        self._debit_courant = 0.0

    def servo_position(self, consigne: float, dt: float) -> float:
        """Asservit la position vers la consigne, retourne le débit produit (m³·s⁻¹).

        Simple asservissement proportionnel borné en vitesse. Le débit est
        `aire · vitesse`, positif lorsque le piston chasse le gaz (inspiration).
        """
        self._consigne_position = float(np.clip(consigne, 0.0, self.course_max))
        erreur = self._consigne_position - self.position
        # Vitesse proportionnelle à l'erreur, saturée.
        vitesse_visee = float(np.clip(erreur / dt, -self.vitesse_max, self.vitesse_max))
        self.vitesse = vitesse_visee
        self.position += self.vitesse * dt
        self.position = float(np.clip(self.position, 0.0, self.course_max))
        self._debit_courant = self.aire * self.vitesse
        return self._debit_courant

    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        del dt, x
        a = self.noeud_par_port["entree"]
        b = self.noeud_par_port["sortie"]
        # Le débit va de l'entrée (retour) vers la sortie (vers le patient).
        elements: list[Element] = [
            SourceDebit(noeud_a=a, noeud_b=b, debit_impose=self._debit_courant)
        ]
        if self.compliance_interne > 0.0:
            elements.append(
                Capacite(noeud_a=b, noeud_b=a, compliance=self.compliance_interne)
            )
        return elements

    def volume_deplace(self) -> float:
        """Volume actuellement déplacé par le piston (m³)."""
        return self.aire * self.position

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update(
            {
                "position": self.position,
                "vitesse": self.vitesse,
                "debit": self._debit_courant,
                "volume_deplace": self.volume_deplace(),
            }
        )
        return base

    def variante_idealisee(self) -> EntrainementPiston:
        """Piston idéal : sans compliance interne, sans limite de vitesse (§ 5.18).

        Support de la bissection d'idéalisation : un piston parfait impose
        exactement le débit commandé.
        """
        ideal = EntrainementPiston(
            self.identifiant,
            course_max=self.course_max,
            aire=self.aire,
            compliance_interne=0.0,
            vitesse_max=float("inf"),
        )
        ideal.est_idealise = True
        ideal.noeud_par_port = dict(self.noeud_par_port)
        return ideal
