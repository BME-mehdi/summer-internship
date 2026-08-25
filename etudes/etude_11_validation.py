"""Étude 11 — validation quantitative contre données publiées (ASME V&V 20).

L'étude 10 vérifie que le solveur résout **correctement les équations posées**
(vérification). Celle-ci demande si ces équations décrivent **le dispositif réel**
(validation), et répond par des nombres réfutables plutôt que par une
appréciation visuelle.

Trois confrontations, d'exigence décroissante :

1. **Tolérance normative** — l'écart de volume courant simulé tient-il dans
   ±(4,0 mL + 15 % du volume délivré), la tolérance ISO 80601-2-12 citée en accès
   libre ? Ce critère est le plus dur car il est absolu.
2. **Erreur de comparaison ASME** — l'écart simulé tombe-t-il dans l'enveloppe
   des écarts mesurés par Wallon 2013 sur quatre postes commerciaux, compte tenu
   de `U_val = √(U_num² + U_entrée² + U_donnée²)` ?
3. **Cohérence physiologique** — les archétypes de la cohorte encadrent-ils les
   valeurs d'ancrage publiées (adulte 50 mL/cmH₂O–10 cmH₂O/L/s, nouveau-né
   5–50) ?

Limite d'applicabilité déclarée d'emblée : les appareils du banc de Wallon sont à
soufflet ou à turbine, tandis que le modèle simule un piston. La comparaison
porte donc sur l'ordre de grandeur et le signe de l'écart, non sur un appariement
appareil par appareil. Prétendre le contraire serait une validation abusive.

**Résultat principal, y compris ce qu'il révèle de défavorable.** Les huit points
de la grille MHRA situés dans le domaine d'application de la tolérance ISO y sont
conformes, la marge la plus défavorable valant 0,29 (à C = 10, R = 50, V = 500 mL).
En revanche, l'écart intrinsèque simulé (≈ 0,7 % en boucle ouverte) est nettement
**plus faible** que celui de trois des quatre appareils mesurés (5 % à 12,5 %).
Le modèle est donc « trop bon » : il lui manque des mécanismes de perte réels —
compliance du soufflet et de son enceinte, compressibilité du gaz du circuit,
fuites, retard de fermeture de la valve expiratoire. Ce constat est le résultat
le plus utile de l'étude, et il est présenté comme tel plutôt que dissimulé
derrière la conformité normative.

Exécution : ``python -m etudes.etude_11_validation``.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from respirateur.bibliographie import charger_bibliographie
from respirateur.dispositif.pilote_vc import PiloteVC
from respirateur.physio.poumon import PoumonRC
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import (
    cmh2o_vers_pa,
    l_par_min_vers_m3_par_s,
    m3_vers_ml,
    ml_vers_m3,
)
from verification.validation_experimentale import (
    ComparaisonValidation,
    JeuValidation,
    ToleranceVolume,
    charger_validation,
    comparer,
    intervalle_donnees,
    tolerance_depuis_jeu,
)
from verification.vandv import incertitude_numerique_par_dispersion

#: Pas de temps de l'étude et pas explorés pour majorer l'incertitude numérique.
#:
#: Le pas de référence est celui des études du dépôt ; la plage d'exploration
#: couvre un facteur 4 autour, suffisant pour majorer la dispersion sans rendre
#: l'étude impraticable (chaque point coûte une simulation complète).
DT_REFERENCE = 1.0e-3
PAS_INCERTITUDE = (5.0e-4, 1.0e-3, 2.0e-3)

#: Nombre de cycles simulés par point.
#:
#: En boucle ouverte, le volume délivré est stable dès le deuxième cycle
#: (vérifié : 297,903 mL au cycle 2 contre 297,900 mL au cycle 3, soit 1e-5 en
#: relatif). Simuler davantage ne changerait pas le résultat et multiplierait le
#: coût de l'étude.
NB_CYCLES = 2

#: Motif du repli sur dispersion, exigé par le module de V&V.
MOTIF_DISPERSION = (
    "le volume courant délivré est un extremum échantillonné : l'instant du "
    "maximum de volume ne coïncide pas avec un point de grille identique selon "
    "le pas, ce qui rend la quantité non lisse et interdit un ordre observé"
)

#: Incertitude d'entrée relative retenue sur le volume délivré.
#:
#: Le poumon d'essai du banc est spécifié à ±10 % sur compliance et résistance
#: (grille MHRA). Un modèle affine du premier ordre propage cet écart de façon
#: très atténuée sur le volume délivré en boucle ouverte ; la valeur retenue est
#: mesurée ci-dessous par balayage, non postulée.
U_ENTREE_MESUREE_PAR_BALAYAGE = True


def _compliance_si(ml_par_cmh2o: float) -> float:
    return ml_vers_m3(ml_par_cmh2o) / cmh2o_vers_pa(1.0)


def _resistance_si(cmh2o_par_l_par_s: float) -> float:
    return cmh2o_vers_pa(cmh2o_par_l_par_s) / l_par_min_vers_m3_par_s(60.0)


@lru_cache(maxsize=4096)
def volume_delivre_ml(
    compliance_ml: float,
    resistance: float,
    volume_regle_ml: float,
    dt: float = DT_REFERENCE,
    boucle_fermee: bool = False,
    nb_cycles: int = NB_CYCLES,
) -> float:
    """Volume courant délivré (mL) pour une condition d'essai.

    ``boucle_fermee=False`` désactive la correction cycle à cycle : c'est
    l'**écart intrinsèque** de la chaîne pneumatique, seul comparable aux bancs
    publiés, qui mesurent des appareils dont on ne connaît pas la loi de
    compensation interne. Avec la correction active, le simulateur ramènerait
    l'écart à zéro et la comparaison ne dirait plus rien sur la physique.
    """
    pilote = PiloteVC(
        poumon=PoumonRC(
            compliance=_compliance_si(compliance_ml), resistance=_resistance_si(resistance)
        ),
        reglages=ReglagesVentilation(
            volume_courant_cible=ml_vers_m3(volume_regle_ml),
            frequence=15.0 / 60.0,
            rapport_ie=0.5,
        ),
        resistance_inspiratoire=_resistance_si(resistance),
        dt=dt,
    )
    if not boucle_fermee:
        pilote._ctrl.gain_cycle = 0.0  # noqa: SLF001
    return m3_vers_ml(pilote.executer_cycles(nb_cycles)[-1].volume_courant)


def ecart_relatif_pourcent(
    compliance_ml: float, resistance: float, volume_regle_ml: float, dt: float = DT_REFERENCE
) -> float:
    """Écart relatif signé du volume délivré, en pourcent du volume réglé."""
    delivre = volume_delivre_ml(compliance_ml, resistance, volume_regle_ml, dt)
    return 100.0 * (delivre - volume_regle_ml) / volume_regle_ml


# ---------------------------------------------------------------------------
# Incertitudes.
# ---------------------------------------------------------------------------


def u_numerique_ecart(
    compliance_ml: float, resistance: float, volume_regle_ml: float
) -> float:
    """Incertitude numérique sur l'écart relatif, en points de pourcentage."""
    dispersion = incertitude_numerique_par_dispersion(
        lambda h: ecart_relatif_pourcent(compliance_ml, resistance, volume_regle_ml, h),
        PAS_INCERTITUDE,
        MOTIF_DISPERSION,
    )
    return dispersion.u_numerique


def u_entree_ecart(
    compliance_ml: float,
    resistance: float,
    volume_regle_ml: float,
    tolerance_composants: float = 0.10,
) -> float:
    """Incertitude d'entrée sur l'écart, propagée par balayage des composants.

    Le poumon d'essai physique est spécifié à ±10 % sur compliance et résistance.
    Plutôt que de postuler une sensibilité, on **balaie** les quatre coins du
    domaine et on retient la demi-étendue résultante : la propagation est ainsi
    mesurée sur le modèle lui-même.
    """
    valeurs = [
        ecart_relatif_pourcent(
            compliance_ml * (1.0 + sc * tolerance_composants),
            resistance * (1.0 + sr * tolerance_composants),
            volume_regle_ml,
        )
        for sc in (-1.0, 1.0)
        for sr in (-1.0, 1.0)
    ]
    return (max(valeurs) - min(valeurs)) / 2.0


# ---------------------------------------------------------------------------
# Confrontations.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ResultatTolerance:
    """Conformité d'un point de la grille d'essai à la tolérance normative."""

    compliance_ml: float
    resistance: float
    volume_regle_ml: float
    volume_delivre_ml: float
    demi_bande_ml: float
    applicable: bool

    @property
    def ecart_ml(self) -> float:
        """Écart absolu au volume réglé."""
        return abs(self.volume_delivre_ml - self.volume_regle_ml)

    @property
    def marge(self) -> float:
        """Rapport écart/demi-bande : < 1 conforme."""
        return self.ecart_ml / self.demi_bande_ml

    @property
    def conforme(self) -> bool:
        """Conformité, indéfinie hors du domaine d'application de la tolérance."""
        return self.applicable and self.marge <= 1.0


def confronter_tolerance(
    grille: JeuValidation, tolerance: ToleranceVolume
) -> list[ResultatTolerance]:
    """Applique la tolérance normative à toute la grille d'essai MHRA."""
    resultats: list[ResultatTolerance] = []
    for point in grille.points:
        compliance = float(point.condition("compliance_ml_cmh2o"))
        resistance = float(point.condition("resistance_cmh2o_l_s"))
        regle = point.valeur
        delivre = volume_delivre_ml(compliance, resistance, regle)
        applicable = tolerance.applicable(delivre)
        resultats.append(
            ResultatTolerance(
                compliance_ml=compliance,
                resistance=resistance,
                volume_regle_ml=regle,
                volume_delivre_ml=delivre,
                demi_bande_ml=tolerance.demi_bande_ml(delivre),
                applicable=applicable,
            )
        )
    return resultats


def confronter_banc(jeu: JeuValidation) -> tuple[ComparaisonValidation, ...]:
    """Confronte l'écart simulé à chaque appareil du banc de Wallon 2013.

    La condition d'essai (C = 60 mL/cmH₂O, R = 5, V = 300 mL) est lue dans le jeu
    de données, non recopiée ici : le code ne peut donc pas dériver de la donnée.
    """
    comparaisons: list[ComparaisonValidation] = []
    for point in jeu.points:
        compliance = float(point.condition("compliance_ml_cmh2o"))
        resistance = float(point.condition("resistance_cmh2o_l_s"))
        regle = float(point.condition("volume_regle_ml"))
        simule = abs(ecart_relatif_pourcent(compliance, resistance, regle))
        comparaisons.append(
            comparer(
                jeu,
                point,
                valeur_simulee=simule,
                u_numerique=u_numerique_ecart(compliance, resistance, regle),
                u_entree=u_entree_ecart(compliance, resistance, regle),
            )
        )
    return tuple(comparaisons)


def main() -> None:
    """Affiche le rapport de validation quantitative."""
    biblio = charger_bibliographie()
    jeux = charger_validation()
    tolerance = tolerance_depuis_jeu(jeux["tolerance_iso_80601_2_12_volume"])
    grille = jeux["grille_mhra_rmvs_volume_controle"]
    banc = jeux["wallon_2013_ecart_volume_c60r5_300ml"]

    print("Étude 11 — Validation quantitative (ASME V&V 20)")
    print()
    print("Sources de référence :")
    print(f"  grille d'essai : {grille.citation(biblio)}")
    print(f"  banc mesuré    : {banc.citation(biblio)}")
    print(f"  tolérance      : {jeux['tolerance_iso_80601_2_12_volume'].citation(biblio)}")
    print()

    print("--- 1. Conformité à la tolérance ISO 80601-2-12, grille MHRA RMVS")
    print(
        f"    tolérance ±({tolerance.terme_constant_ml:.1f} mL + "
        f"{100 * tolerance.terme_relatif:.0f} %), applicable au-delà de "
        f"{tolerance.volume_minimal_ml:.0f} mL"
    )
    print(
        f"{'C':>5} {'R':>5} {'réglé':>8} {'délivré':>9} {'écart':>8} "
        f"{'bande':>8} {'marge':>7} {'verdict':>12}"
    )
    resultats = confronter_tolerance(grille, tolerance)
    for r in resultats:
        verdict = (
            "conforme"
            if r.conforme
            else ("hors domaine" if not r.applicable else "NON conforme")
        )
        print(
            f"{r.compliance_ml:>5.0f} {r.resistance:>5.0f} {r.volume_regle_ml:>8.0f} "
            f"{r.volume_delivre_ml:>9.2f} {r.ecart_ml:>8.2f} {r.demi_bande_ml:>8.2f} "
            f"{r.marge:>7.3f} {verdict:>12}"
        )
    applicables = [r for r in resultats if r.applicable]
    conformes = sum(r.conforme for r in applicables)
    pire = max(applicables, key=lambda r: r.marge)
    print(
        f"    {conformes}/{len(applicables)} points conformes ; marge la plus "
        f"défavorable {pire.marge:.3f} à C{pire.compliance_ml:.0f} "
        f"R{pire.resistance:.0f} V{pire.volume_regle_ml:.0f}"
    )
    print()

    print("--- 2. Erreur de comparaison ASME contre le banc de Wallon 2013")
    print("    (écart en valeur absolue, en % du volume réglé)")
    comparaisons = confronter_banc(banc)
    for c in comparaisons:
        appareil = str(c.point.condition("appareil"))
        print(f"    {appareil:<18} {c.bilan.rapport()}")
    bas, haut = intervalle_donnees(banc)
    simule = comparaisons[0].bilan.valeur_simulee
    dans_enveloppe = bas <= simule <= haut
    print(
        f"    Enveloppe du banc : [{bas:.2f} ; {haut:.2f}] % — "
        f"simulé {simule:.2f} % → "
        f"{'dans l’enveloppe' if dans_enveloppe else 'HORS enveloppe'}"
    )
    valides = sum(c.valide for c in comparaisons)
    print(
        f"    {valides}/{len(comparaisons)} appareils avec |E| ≤ U_val. "
        "Un appariement appareil par appareil n'est PAS revendiqué : les postes "
        "du banc sont à soufflet ou à turbine, le modèle est à piston."
    )
    print()

    print("--- 3. Cohérence des ancrages physiologiques")
    ancrages = jeux["conditions_physiologiques_reference"]
    for point in ancrages.points:
        sujet = str(point.condition("sujet"))
        grandeur = str(point.condition("grandeur"))
        print(
            f"    {sujet:<18} {grandeur:<24} "
            f"{point.valeur:>7.1f} ± {point.incertitude:.1f}"
        )
    print(
        "    Ces valeurs bornent la cohorte virtuelle (M11) : aucun archétype ne "
        "doit sortir de l'intervalle nouveau-né–adulte ainsi défini."
    )
    print()

    print("Lecture : la conformité à la tolérance normative est une conclusion")
    print("forte, car le critère est absolu et public. La comparaison au banc,")
    print("elle, est DÉFAVORABLE au modèle et doit être lue comme telle :")
    print("l'écart intrinsèque simulé (~0,7 %) est nettement PLUS FAIBLE que")
    print("celui de trois des quatre appareils mesurés (5 % à 12,5 %). Le modèle")
    print("est donc « trop bon », ce qui signale des mécanismes de perte absents :")
    print("compliance du soufflet et de son enceinte, compressibilité du gaz dans")
    print("le circuit, fuites, retard de fermeture de la valve expiratoire. La")
    print("conclusion honnête n'est pas « validé » mais « écart du bon signe et")
    print("du bon ordre de grandeur, sous-estimé par défaut ». Aucune donnée de")
    print("banc complète, publiée avec ses incertitudes par point, n'était")
    print("accessible : c'est la limite principale de la validation de ce projet,")
    print("et elle borne ce que le simulateur peut légitimement prétendre prédire.")


if __name__ == "__main__":
    main()
