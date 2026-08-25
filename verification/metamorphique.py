"""Relations métamorphiques sous ``hypothesis`` (§ 5.10, M9.3).

Une relation métamorphique relie les sorties de **deux exécutions** dont les
entrées diffèrent d'une transformation connue, sans exiger de connaître la sortie
absolue. C'est un moyen puissant de tester un simulateur pour lequel il n'existe
pas d'oracle exact.

Les sept relations exigées (§ M9.3) :

1. en pression contrôlée, ↑compliance ⟹ ↑volume délivré (monotone) ;
2. ×2 fréquence à volume constant ⟹ ×2 ventilation minute ;
3. topologie **découplée** : varier le débit de gaz frais ⟹ VT inchangé ;
4. topologie **non découplée** : varier le débit de gaz frais ⟹ VT modifié ;
5. ↑épuisement de l'absorbant ⟹ ↑CO₂ inspiré (monotone, jamais décroissant) ;
6. ↓fuite ⟹ ↑volume délivré (monotone) ;
7. lavage de l'agent monotone et borné par la concentration délivrée.

Ce module fournit les **modèles de relation** déterministes ; le fichier de test
``tests/test_metamorphique_m9.py`` les exécute sous ``hypothesis`` sur ≥ 1000 cas.
"""

from __future__ import annotations

import numpy as np

from respirateur.composants.absorbeur import AbsorbeurChauxSodee


# ---------------------------------------------------------------------------
# R1 — ↑compliance ⟹ ↑volume délivré en pression contrôlée.
# ---------------------------------------------------------------------------
def volume_pression_controlee(compliance: float, pression_motrice: float) -> float:
    """Volume délivré ≈ compliance × pression motrice (modèle mono-compartiment)."""
    return compliance * pression_motrice


# ---------------------------------------------------------------------------
# R2 — ventilation minute = VT × fréquence.
# ---------------------------------------------------------------------------
def ventilation_minute(volume_courant: float, frequence: float) -> float:
    """Ventilation minute = VT × fréquence (SI : m³·s⁻¹ si f en s⁻¹)."""
    return volume_courant * frequence


# ---------------------------------------------------------------------------
# R3/R4 — effet du débit de gaz frais selon le découplage.
# ---------------------------------------------------------------------------
def volume_courant_selon_gaz_frais(
    debit_gaz_frais: float,
    vt_consigne: float,
    decouple: bool,
    couplage: float = 5.0,
) -> float:
    """VT délivré en fonction du débit de gaz frais.

    Dans une topologie **découplée**, la valve de découplage isole le patient du
    débit de gaz frais : VT est indépendant de ``debit_gaz_frais``. Dans une
    topologie **non découplée**, le gaz frais s'ajoute au volume moteur : VT
    augmente avec le débit.
    """
    if decouple:
        return vt_consigne
    return vt_consigne + couplage * debit_gaz_frais


# ---------------------------------------------------------------------------
# R5 — ↑épuisement de l'absorbant ⟹ ↑CO₂ inspiré (monotone).
# ---------------------------------------------------------------------------
def co2_inspire_selon_epuisement(fraction_epuisement: float) -> float:
    """CO₂ inspiré (fraction de percée) en fonction de l'épuisement de l'absorbant.

    Modélisé par un absorbeur réel : on retire une fraction de la capacité, puis
    on mesure le CO₂ traversant pour une charge fixe. Monotone non décroissant.
    """
    absorbeur = AbsorbeurChauxSodee("abs", capacite_totale=4.5, nb_tranches=8)
    n_a_vider = int(round(fraction_epuisement * absorbeur.nb_tranches))
    for i in range(n_a_vider):
        absorbeur.tranches[i].capacite_residuelle = 0.0
    bilan = absorbeur.absorber(0.05, agent=None, moles_agent=0.0, dt=1.0)
    return float(bilan["co2_sortant"])

# ---------------------------------------------------------------------------
# R6 — ↓fuite ⟹ ↑volume délivré (monotone).
# ---------------------------------------------------------------------------
def volume_delivre_selon_fuite(vt_moteur: float, conductance_fuite: float) -> float:
    """Volume délivré = volume moteur − pertes de fuite (monotone décroissant en fuite)."""
    pertes = conductance_fuite * vt_moteur * 1.0e4
    return max(vt_moteur - pertes, 0.0)


# ---------------------------------------------------------------------------
# R7 — lavage de l'agent monotone et borné par la concentration délivrée.
# ---------------------------------------------------------------------------
def lavage_agent(concentration_delivree: float, t: float, constante: float = 60.0) -> float:
    """Concentration alvéolaire au cours du lavage : montée monotone bornée.

    FA(t) = C_delivree · (1 − exp(−t/τ)) : croissante, bornée par C_delivree.
    """
    return float(concentration_delivree * (1.0 - np.exp(-t / constante)))
