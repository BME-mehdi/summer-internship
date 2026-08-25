"""Mesure de la latence de détection des défauts comme distribution (§ 5.10, M8.7).

Le principe exploite la **répétabilité parfaite** de la simulation : un même
défaut est rejoué ``N`` fois avec des graines de bruit distinctes, produisant une
**distribution** de latences de détection — jamais une valeur unique (G8.5).

Modèle de détection : un défaut fait dériver une grandeur observée depuis sa
ligne de base, selon son profil (brutal ou graduel). Le capteur ajoute quantum,
bruit et retard (réutilisant :class:`ModeleCapteur`). L'alarme se déclenche
lorsque la grandeur **mesurée** franchit son seuil pendant une temporisation de
confirmation. La latence est l'écart entre l'instant de vérité et l'instant
d'annonce.

Un défaut dont l'``alarme_visee`` est ``"aucune"`` est structurellement
**non détectable** par les capteurs standard : sa latence est infinie, fait que
le rapport DOIT énoncer explicitement (M8.5).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from respirateur.defauts.catalogue import Defaut


@dataclass(frozen=True)
class ModeleDetection:
    """Décrit comment un défaut se manifeste sur une grandeur observée."""

    ligne_base: float             # valeur nominale de la grandeur
    amplitude: float              # écart total induit par le défaut (signé)
    seuil_alarme: float           # seuil de déclenchement sur la grandeur
    ecart_type_bruit: float       # bruit capteur (même unité)
    constante_progression: float  # s ; 0 = brutal
    temporisation: float = 2.0    # s de confirmation avant annonce
    detectable: bool = True       # False → alarme_visee == "aucune"

    def grandeur_vraie(self, t_depuis_defaut: float) -> float:
        """Grandeur vraie à ``t`` secondes après le déclenchement du défaut."""
        if self.constante_progression <= 0.0:
            progression = 1.0
        else:
            progression = 1.0 - np.exp(-t_depuis_defaut / self.constante_progression)
        return self.ligne_base + self.amplitude * progression


def mesurer_latence(
    modele: ModeleDetection,
    graine: int,
    dt: float = 0.05,
    duree_max: float = 120.0,
) -> float:
    """Mesure une latence de détection unique pour une graine de bruit.

    Retourne la latence en secondes, ou ``inf`` si le défaut n'est pas détecté
    dans ``duree_max`` (y compris cas structurellement non détectable).
    """
    if not modele.detectable:
        return float("inf")
    rng = np.random.default_rng(graine)
    monte = modele.amplitude >= 0.0
    t = 0.0
    t_franchissement: float | None = None
    n = int(round(duree_max / dt))
    for _ in range(n):
        vraie = modele.grandeur_vraie(t)
        mesuree = vraie + rng.normal(0.0, modele.ecart_type_bruit)
        franchi = mesuree >= modele.seuil_alarme if monte else mesuree <= modele.seuil_alarme
        if franchi:
            if t_franchissement is None:
                t_franchissement = t
            elif t - t_franchissement >= modele.temporisation:
                return t + dt          # instant d'annonce (fin du pas)
        else:
            t_franchissement = None
        t += dt
    return float("inf")


@dataclass(frozen=True)
class DistributionLatence:
    """Distribution de latences d'un défaut (jamais une valeur unique, G8.5)."""

    identifiant: str
    detectable: bool
    n: int
    mediane: float
    minimum: float
    maximum: float
    fraction_detectee: float

    def resume(self) -> str:
        """Résumé lisible : médiane et étendue, ou « non détecté »."""
        if not self.detectable or self.fraction_detectee == 0.0:
            return f"{self.identifiant}: NON DÉTECTÉ par les capteurs standard"
        return (
            f"{self.identifiant}: médiane={self.mediane:.2f} s "
            f"[{self.minimum:.2f}; {self.maximum:.2f}] s, "
            f"détecté {self.fraction_detectee * 100:.0f} %"
        )


def distribution_latence(
    identifiant: str,
    modele: ModeleDetection,
    n: int = 1000,
    graine_base: int = 0,
) -> DistributionLatence:
    """Mesure la distribution de latence sur ``n`` répétitions à graines distinctes."""
    latences = np.array(
        [mesurer_latence(modele, graine=graine_base + k) for k in range(n)]
    )
    finies = latences[np.isfinite(latences)]
    fraction = float(finies.size) / float(n)
    if finies.size == 0:
        return DistributionLatence(
            identifiant=identifiant,
            detectable=modele.detectable,
            n=n,
            mediane=float("inf"),
            minimum=float("inf"),
            maximum=float("inf"),
            fraction_detectee=0.0,
        )
    return DistributionLatence(
        identifiant=identifiant,
        detectable=modele.detectable,
        n=n,
        mediane=float(np.median(finies)),
        minimum=float(np.min(finies)),
        maximum=float(np.max(finies)),
        fraction_detectee=fraction,
    )


#: Modèles de détection par défaut du catalogue (grandeurs en SI, § 5.10).
#: Valeurs de scénario cohérentes avec les signatures de diagnosticabilité.
MODELES_DETECTION: dict[str, ModeleDetection] = {
    "debranchement": ModeleDetection(
        ligne_base=5.0e-4, amplitude=-4.8e-4, seuil_alarme=2.0e-4,
        ecart_type_bruit=1.0e-5, constante_progression=0.0,
    ),
    "coudure_tube": ModeleDetection(
        ligne_base=2.0e3, amplitude=2.0e3, seuil_alarme=3.5e3,
        ecart_type_bruit=50.0, constante_progression=0.0,
    ),
    "fuite_ballonnet": ModeleDetection(
        ligne_base=5.0e-4, amplitude=-2.0e-4, seuil_alarme=3.5e-4,
        ecart_type_bruit=1.0e-5, constante_progression=8.0,
    ),
    "absorbant_epuise": ModeleDetection(
        ligne_base=0.0, amplitude=1.2e3, seuil_alarme=6.0e2,
        ecart_type_bruit=30.0, constante_progression=30.0,
    ),
    "clapet_incompetent": ModeleDetection(
        ligne_base=0.0, amplitude=9.0e2, seuil_alarme=6.0e2,
        ecart_type_bruit=30.0, constante_progression=15.0,
    ),
    "absorbant_desseche": ModeleDetection(
        ligne_base=0.0, amplitude=0.0, seuil_alarme=1.0,
        ecart_type_bruit=0.0, constante_progression=0.0, detectable=False,
    ),
    "valve_decouplage": ModeleDetection(
        ligne_base=5.0e-4, amplitude=-3.5e-4, seuil_alarme=3.0e-4,
        ecart_type_bruit=1.0e-5, constante_progression=0.0,
    ),
    "vaporisateur_ouvert": ModeleDetection(
        ligne_base=0.02, amplitude=0.04, seuil_alarme=0.045,
        ecart_type_bruit=1.0e-3, constante_progression=5.0,
    ),
    "panne_o2": ModeleDetection(
        ligne_base=0.30, amplitude=-0.15, seuil_alarme=0.21,
        ecart_type_bruit=5.0e-3, constante_progression=10.0,
    ),
    "derive_capteur": ModeleDetection(
        ligne_base=0.0, amplitude=0.0, seuil_alarme=1.0,
        ecart_type_bruit=0.0, constante_progression=0.0, detectable=False,
    ),
    "fuite_soufflet": ModeleDetection(
        ligne_base=5.0e-4, amplitude=-2.5e-4, seuil_alarme=3.5e-4,
        ecart_type_bruit=1.0e-5, constante_progression=5.0,
    ),
}


def latence_pour_defaut(defaut: Defaut, n: int = 1000) -> DistributionLatence:
    """Distribution de latence pour un défaut du catalogue, via son modèle."""
    modele = MODELES_DETECTION[defaut.identifiant]
    return distribution_latence(defaut.identifiant, modele, n=n)
