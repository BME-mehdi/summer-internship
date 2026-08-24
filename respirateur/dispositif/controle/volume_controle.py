"""Contrôleur du mode Volume Contrôlé (VC) — commande de la course du piston.

Stratégie **conçue** (voir `docs/conception/synthese-commande.md`) :

* dans le cycle, la position du piston suit une **rampe** proportionnelle au
  temps inspiratoire écoulé, d'amplitude `volume_balaye / aire` ;
* d'un cycle à l'autre, le volume balayé est corrigé par un intégrateur discret
  (forme vitesse) sur l'écart entre le volume courant **mesuré** délivré et la
  consigne — c'est un asservissement à erreur statique nulle, robuste aux pertes
  par compliance de circuit et par résistance expiratoire.

Ce module appartient à la couche DÉCISION : il ne reçoit que des grandeurs
mesurées (des floats), jamais la vérité (ADR-003).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ControleurVolumeCourant:
    """Génère la consigne de position du piston pour délivrer un VT cible."""

    aire_piston: float
    volume_courant_cible: float
    gain_cycle: float = 0.6
    _volume_balaye: float = field(default=0.0, init=False)
    _initialise: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        # Estimation initiale : volume balayé = VT cible (avant correction).
        self._volume_balaye = self.volume_courant_cible

    def consigne_position(self, fraction_inspiratoire: float, en_inspiration: bool) -> float:
        """Position visée du piston (m) selon la phase du cycle.

        `fraction_inspiratoire` ∈ [0, 1] est l'avancement dans le temps
        inspiratoire ; en expiration le piston se rétracte (position 0).
        """
        if not en_inspiration:
            return 0.0
        f = min(max(fraction_inspiratoire, 0.0), 1.0)
        return self._volume_balaye / self.aire_piston * f

    def corriger_cycle(self, volume_courant_mesure: float) -> None:
        """Corrige le volume balayé cible d'après le VT mesuré au cycle précédent."""
        erreur = self.volume_courant_cible - volume_courant_mesure
        self._volume_balaye += self.gain_cycle * erreur
        # Borne physique : volume balayé positif.
        self._volume_balaye = max(self._volume_balaye, 0.0)
        self._initialise = True

    @property
    def volume_balaye(self) -> float:
        """Volume balayé cible courant (m³)."""
        return self._volume_balaye
