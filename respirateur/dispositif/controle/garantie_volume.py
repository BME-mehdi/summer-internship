"""Garantie de volume : adaptation cycle à cycle de la pression (§ 5.8, M10.1).

Le mode « pression contrôlée à volume garanti » (PC-VG) ajuste, d'un cycle au
suivant, la **pression de consigne** pour atteindre un volume courant cible, tout
en restant sous une pression de crête maximale. C'est une commande adaptative
lente (une correction par cycle) superposée à une commande rapide en pression.

Loi d'adaptation : à partir du volume mesuré au cycle précédent et de la
compliance apparente ``C = VT / P_motrice``, la pression de consigne du cycle
suivant est estimée par ``P = VT_cible / C``, saturée par les bornes de sécurité.
Un facteur d'amortissement évite les oscillations cycle à cycle.

Ce contrôleur appartient à la couche **décision** : il ne consomme que des
mesures (ADR-003).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GarantieVolume:
    """Adapte la pression de consigne cycle à cycle pour garantir le volume.

    Bornes de sécurité :
    * ``pression_max`` — jamais dépassée (protection barotraumatisme) ;
    * ``pression_min`` — plancher (maintien d'un minimum de ventilation).
    """

    volume_cible: float                       # m³
    pression_initiale: float                  # Pa (motrice, au-dessus de la PEEP)
    pression_min: float = 100.0               # Pa
    pression_max: float = 3.5e3               # Pa (~35 cmH₂O)
    amortissement: float = 0.5                # 0..1 : fraction de la correction appliquée
    _pression_consigne: float = field(init=False)
    _compliance_estimee: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self._pression_consigne = self._saturer(self.pression_initiale)

    def _saturer(self, p: float) -> float:
        return min(max(p, self.pression_min), self.pression_max)

    @property
    def pression_consigne(self) -> float:
        """Pression motrice de consigne pour le cycle courant (Pa)."""
        return self._pression_consigne

    @property
    def compliance_estimee(self) -> float | None:
        """Compliance apparente estimée au dernier cycle (m³·Pa⁻¹), ou None."""
        return self._compliance_estimee

    def observer_cycle(self, volume_mesure: float, pression_motrice_mesuree: float) -> float:
        """Met à jour la consigne à partir du cycle précédent ; retourne la nouvelle.

        Estime la compliance apparente puis vise ``volume_cible``. La correction
        est amortie pour la stabilité. La consigne reste dans les bornes de
        sécurité (jamais > ``pression_max``).
        """
        if pression_motrice_mesuree > 1e-9 and volume_mesure > 0.0:
            self._compliance_estimee = volume_mesure / pression_motrice_mesuree

        if self._compliance_estimee and self._compliance_estimee > 1e-12:
            pression_visee = self.volume_cible / self._compliance_estimee
        else:
            pression_visee = self._pression_consigne

        # Correction amortie autour de la consigne courante.
        correction = self.amortissement * (pression_visee - self._pression_consigne)
        self._pression_consigne = self._saturer(self._pression_consigne + correction)
        return self._pression_consigne

    def volume_limite_par_securite(self) -> bool:
        """Vrai si la garantie de volume est bridée par la pression max.

        Signale que le volume cible n'a pas pu être atteint sans dépasser la
        borne de pression : information de sécurité à remonter à l'opérateur.
        """
        return self._pression_consigne >= self.pression_max - 1e-9
