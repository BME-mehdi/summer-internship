"""Contrôleur PID avec anti-emballement (§ 5.8, M4).

Conçu (et non réglé à tâtons) selon `docs/conception/synthese-commande.md` :
la fonction de transfert du système commandé est dérivée, les marges de gain et
de phase relevées, puis les gains dimensionnés. Ce module implémente la loi
discrète avec saturation et anti-emballement de l'intégrateur (*clamping*).

Le contrôleur appartient à la couche **décision** : il ne lit jamais la vérité,
seulement une mesure fournie par la couche perception (ADR-003).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ControleurPID:
    """PID discret avec saturation de sortie et anti-emballement."""

    kp: float
    ki: float
    kd: float
    sortie_min: float = float("-inf")
    sortie_max: float = float("inf")
    _integrale: float = field(default=0.0, init=False)
    _erreur_precedente: float = field(default=0.0, init=False)
    _initialise: bool = field(default=False, init=False)

    def reinitialiser(self) -> None:
        """Remet à zéro l'état interne (intégrale, mémoire d'erreur)."""
        self._integrale = 0.0
        self._erreur_precedente = 0.0
        self._initialise = False

    def calculer(self, mesure: float, consigne: float, dt: float) -> float:
        """Calcule la commande pour l'écart consigne − mesure sur le pas `dt`."""
        erreur = consigne - mesure
        if not self._initialise:
            self._erreur_precedente = erreur
            self._initialise = True

        derivee = (erreur - self._erreur_precedente) / dt if dt > 0.0 else 0.0

        # Terme intégral provisoire.
        integrale_essai = self._integrale + erreur * dt
        sortie_brute = self.kp * erreur + self.ki * integrale_essai + self.kd * derivee

        # Anti-emballement par clamping : n'accumuler que si la sortie n'est pas
        # saturée dans le sens qui aggraverait la saturation.
        sortie = min(max(sortie_brute, self.sortie_min), self.sortie_max)
        sature = sortie != sortie_brute
        if not (sature and (erreur * sortie_brute > 0.0)):
            self._integrale = integrale_essai

        self._erreur_precedente = erreur
        return sortie

    @property
    def integrale(self) -> float:
        """Valeur courante de l'intégrateur (diagnostic)."""
        return self._integrale
