"""Vérification numérique formelle selon ASME V&V 20 (niveau N1, degré doctoral).

Ce module apporte ce qui manquait à une vérification de niveau thèse : non pas
« l'erreur diminue quand le pas diminue », mais l'appareil quantitatif complet.

* **Solutions manufacturées** (*Method of Manufactured Solutions*, MMS) — on
  choisit d'abord la solution, puis on dérive le terme source qui la rend exacte
  pour l'équation gouvernante. Contrairement à une solution analytique fermée,
  la MMS exerce **tous** les termes du schéma, y compris ceux qu'une solution
  particulière annule par chance (Roache 1998, § 3.11).
* **Ordre de convergence observé** `p̂`, estimé de deux façons indépendantes :
  régression log-log sur toute la séquence de maillages, et formule à trois
  maillages de Roache. Un désaccord entre les deux signale que l'on n'est pas
  dans le régime asymptotique.
* **Extrapolation de Richardson** vers la valeur `h → 0`.
* **Indice de convergence de grille** (*Grid Convergence Index*, GCI) fournissant
  une **incertitude numérique** avec facteur de sécurité déclaré.
* **Séparation des incertitudes** — numérique (discrétisation, itération) contre
  paramétrique (méconnaissance des entrées) : ASME V&V 20 exige que l'erreur de
  comparaison `E = S − D` soit confrontée à `U_val` composée terme par terme, et
  non à une tolérance choisie après coup.

L'équation gouvernante du cas de référence est celle du compartiment RC unique
noyé dans le solveur MNA :

    C · dP/dt + (P − P_réf)/R = Q_source(t)

Toutes les grandeurs sont en SI (ADR-001).

Références
----------
* P. J. Roache, *Verification and Validation in Computational Science and
  Engineering*, Hermosa, 1998.
* ASME V&V 20-2009, *Standard for Verification and Validation in Computational
  Fluid Dynamics and Heat Transfer*.
* C. J. Roy, « Review of code and solution verification procedures »,
  *Journal of Computational Physics*, 205(1), 2005. doi:10.1016/j.jcp.2004.10.036
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from respirateur.reseau.elements import MASSE, Capacite, Resistance, SourceDebit
from respirateur.reseau.solveur import SolveurReseau

# ---------------------------------------------------------------------------
# Solutions manufacturées.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SolutionManufacturee:
    """Solution choisie *a priori*, avec le terme source qui la rend exacte.

    La solution retenue est une oscillation amortie

        P*(t) = P_réf + A · e^(−t/τ_a) · cos(ω t)

    délibérément **hors** de l'espace des solutions exactes du schéma d'Euler
    implicite (une solution affine en `t` serait intégrée exactement et rendrait
    le test d'ordre dégénéré : l'erreur serait nulle quel que soit le pas, ce qui
    ressemblerait à un succès tout en ne vérifiant rien).
    """

    amplitude: float                 # A (Pa)
    tau_amortissement: float         # τ_a (s)
    pulsation: float                 # ω (rad·s⁻¹)
    pression_reference: float        # P_réf (Pa)

    def pression(self, t: float) -> float:
        """Pression manufacturée absolue `P*(t)` (Pa)."""
        return self.pression_reference + self.amplitude * math.exp(
            -t / self.tau_amortissement
        ) * math.cos(self.pulsation * t)

    def derivee(self, t: float) -> float:
        """Dérivée exacte `dP*/dt` (Pa·s⁻¹), obtenue analytiquement."""
        enveloppe = self.amplitude * math.exp(-t / self.tau_amortissement)
        return -enveloppe * (
            math.cos(self.pulsation * t) / self.tau_amortissement
            + self.pulsation * math.sin(self.pulsation * t)
        )

    def terme_source(self, t: float, resistance: float, compliance: float) -> float:
        """Terme source `Q_source(t)` rendant `P*` solution exacte (m³·s⁻¹).

        Obtenu en substituant `P*` dans l'équation gouvernante :
        `Q = C·dP*/dt + (P* − P_réf)/R`.
        """
        ecart = self.pression(t) - self.pression_reference
        return compliance * self.derivee(t) + ecart / resistance


def resoudre_mms(
    solution: SolutionManufacturee,
    resistance: float,
    compliance: float,
    dt: float,
    duree: float,
) -> float:
    """Intègre le réseau MNA avec le terme source manufacturé ; renvoie `P(T)`.

    Le terme source est évalué à l'instant **final** du pas, cohéremment avec
    l'implicitation d'Euler du modèle compagnon des capacités : évaluer au début
    du pas dégraderait l'ordre observé et ferait échouer la vérification pour une
    raison qui ne serait pas un défaut du solveur.
    """
    source = SourceDebit(noeud_a=MASSE, noeud_b=0, debit_impose=0.0)
    capacite = Capacite(noeud_a=0, noeud_b=MASSE, compliance=compliance)
    solveur = SolveurReseau(
        nb_noeuds=1,
        nb_branches=0,
        pression_reference=solution.pression_reference,
        elements=[
            source,
            Resistance(noeud_a=0, noeud_b=MASSE, valeur=resistance),
            capacite,
        ],
    )
    # Condition initiale exacte : P(0) = P*(0), et état companion cohérent.
    x = np.array([solution.pression(0.0)])
    capacite.delta_p_precedent = x[0] - solution.pression_reference

    n_pas = int(round(duree / dt))
    for k in range(n_pas):
        t_suivant = (k + 1) * dt
        source.debit_impose = solution.terme_source(t_suivant, resistance, compliance)
        x = solveur.resoudre(dt, x).x
    return float(x[0])


def erreurs_mms(
    solution: SolutionManufacturee,
    resistance: float,
    compliance: float,
    pas: tuple[float, ...],
    duree: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Renvoie ``(valeurs, erreurs_absolues)`` pour une séquence de pas."""
    exact = solution.pression(duree)
    valeurs = np.array(
        [resoudre_mms(solution, resistance, compliance, dt, duree) for dt in pas]
    )
    return valeurs, np.abs(valeurs - exact)


# ---------------------------------------------------------------------------
# Ordre observé, Richardson, GCI.
# ---------------------------------------------------------------------------


def ordre_par_regression(pas: np.ndarray, erreurs: np.ndarray) -> float:
    """Ordre observé `p̂` par régression log-log sur toute la séquence.

    Utilise l'ensemble des maillages : robuste au bruit, mais masque une sortie
    du régime asymptotique (à croiser avec :func:`ordre_trois_maillages`).
    """
    pente = np.polyfit(np.log(np.asarray(pas)), np.log(np.asarray(erreurs)), 1)[0]
    return float(pente)


def ordre_trois_maillages(f_fin: float, f_moyen: float, f_grossier: float, r: float) -> float:
    """Ordre observé par la formule de Roache à trois maillages.

    `p = ln((f₃ − f₂)/(f₂ − f₁)) / ln(r)`, où `f₁` est la solution la plus fine
    et `r` le rapport de raffinement constant. N'exige **aucune** connaissance de
    la solution exacte : applicable là où il n'existe pas de solution de
    référence, ce qui est le cas général en validation.
    """
    numerateur = f_grossier - f_moyen
    denominateur = f_moyen - f_fin
    if denominateur == 0.0:
        raise ValueError("Différence nulle entre maillages : ordre indéterminé.")
    rapport = numerateur / denominateur
    if rapport <= 0.0:
        raise ValueError(
            "Convergence non monotone (rapport négatif) : le régime asymptotique "
            "n'est pas atteint ; l'ordre observé n'a pas de sens ici."
        )
    return float(math.log(rapport) / math.log(r))


def extrapolation_richardson(f_fin: float, f_moyen: float, r: float, ordre: float) -> float:
    """Valeur extrapolée à `h → 0` (estimation de la solution exacte).

    `f_h→0 ≈ f₁ + (f₁ − f₂)/(r^p − 1)`.
    """
    return float(f_fin + (f_fin - f_moyen) / (r**ordre - 1.0))


@dataclass(frozen=True)
class IndiceConvergenceGrille:
    """Indice de convergence de grille (GCI) — incertitude **numérique** déclarée."""

    gci: float                      # fraction (0,05 = 5 %)
    erreur_relative: float          # ε = (f₂ − f₁)/f₁
    ordre: float                    # p̂ utilisé
    facteur_securite: float         # Fs déclaré
    valeur_extrapolee: float        # f_{h→0}

    def bande(self, valeur: float) -> tuple[float, float]:
        """Intervalle `[f·(1−GCI), f·(1+GCI)]` autour d'une valeur."""
        marge = abs(valeur) * self.gci
        return (valeur - marge, valeur + marge)


def indice_convergence_grille(
    f_fin: float,
    f_moyen: float,
    r: float,
    ordre: float,
    facteur_securite: float = 1.25,
) -> IndiceConvergenceGrille:
    """Calcule le GCI du maillage fin (Roache 1998).

    `GCI = Fs · |ε| / (r^p − 1)`, avec `Fs = 1,25` lorsque l'ordre est estimé sur
    **trois** maillages ou plus (Fs = 3 pour deux maillages seulement — un choix
    de `Fs` non déclaré est une faute de méthode).

    Un ordre observé négatif ou nul est refusé : la formule produirait alors un
    GCI négatif, c'est-à-dire une « incertitude » négative, qui n'a aucun sens.
    Un tel ordre signale que la quantité d'intérêt n'est pas dans le régime
    asymptotique — souvent parce qu'elle n'est pas une fonctionnelle régulière de
    la solution (un extremum échantillonné, par exemple).
    """
    if f_fin == 0.0:
        raise ValueError("Valeur fine nulle : erreur relative indéfinie.")
    if ordre <= 0.0:
        raise ValueError(
            f"Ordre observé non positif ({ordre:.3f}) : l'erreur ne décroît pas "
            "avec le raffinement, aucun GCI n'est définissable. La quantité "
            "d'intérêt n'est probablement pas une fonctionnelle régulière de la "
            "solution discrète."
        )
    epsilon = (f_moyen - f_fin) / f_fin
    gci = facteur_securite * abs(epsilon) / (r**ordre - 1.0)
    return IndiceConvergenceGrille(
        gci=float(gci),
        erreur_relative=float(epsilon),
        ordre=float(ordre),
        facteur_securite=facteur_securite,
        valeur_extrapolee=extrapolation_richardson(f_fin, f_moyen, r, ordre),
    )


# ---------------------------------------------------------------------------
# Étude de convergence complète.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EtudeConvergence:
    """Résultat complet d'une étude de convergence systématique."""

    pas: tuple[float, ...]
    valeurs: tuple[float, ...]
    erreurs: tuple[float, ...]
    ordre_regression: float
    ordre_trois_maillages: float
    gci: IndiceConvergenceGrille
    ordre_theorique: float

    @property
    def regime_asymptotique(self) -> bool:
        """Vrai si les deux estimateurs d'ordre s'accordent avec la théorie.

        Critère déclaré : les deux estimateurs à ±30 % de l'ordre théorique. Un
        écart signale qu'il faut raffiner davantage avant de publier un GCI.
        """
        tolerance = 0.3 * self.ordre_theorique
        return (
            abs(self.ordre_regression - self.ordre_theorique) <= tolerance
            and abs(self.ordre_trois_maillages - self.ordre_theorique) <= tolerance
        )

    def rapport(self) -> str:
        """Tableau textuel du résultat (pour le journal de vérification)."""
        lignes = [
            "Étude de convergence (ASME V&V 20)",
            f"{'dt (s)':>12} {'valeur':>16} {'erreur':>14} {'ordre local':>12}",
        ]
        for i, (h, v, e) in enumerate(zip(self.pas, self.valeurs, self.erreurs, strict=True)):
            if i == 0 or self.erreurs[i - 1] <= 0.0 or e <= 0.0:
                local = " " * 12
            else:
                # ``pas`` va du plus fin au plus grossier : l'ordre local entre
                # deux maillages consécutifs est ln(e_grossier/e_fin) / ln(r).
                rapport_h = h / self.pas[i - 1]
                rapport_e = e / self.erreurs[i - 1]
                local = f"{math.log(rapport_e) / math.log(rapport_h):12.3f}"
            lignes.append(f"{h:12.2e} {v:16.9f} {e:14.3e} {local}")
        lignes.append(f"ordre théorique          : {self.ordre_theorique:.2f}")
        lignes.append(f"ordre observé (régression): {self.ordre_regression:.3f}")
        lignes.append(f"ordre observé (3 grilles) : {self.ordre_trois_maillages:.3f}")
        lignes.append(f"régime asymptotique      : {'oui' if self.regime_asymptotique else 'non'}")
        lignes.append(
            f"GCI (Fs={self.gci.facteur_securite:.2f})          : "
            f"{100 * self.gci.gci:.4f} %"
        )
        lignes.append(f"valeur extrapolée h→0    : {self.gci.valeur_extrapolee:.9f}")
        return "\n".join(lignes)


def etudier_convergence(
    calcul: Callable[[float], float],
    pas: tuple[float, ...],
    valeur_exacte: float | None = None,
    ordre_theorique: float = 1.0,
    facteur_securite: float = 1.25,
) -> EtudeConvergence:
    """Étude de convergence systématique d'une quantité d'intérêt scalaire.

    ``pas`` DOIT être ordonné du plus fin au plus grossier avec un rapport de
    raffinement constant (exigence d'ASME V&V 20 pour que l'ordre observé et le
    GCI soient définis). Si ``valeur_exacte`` est fournie, les erreurs sont
    absolues ; sinon la valeur extrapolée de Richardson en tient lieu, ce qui
    permet de traiter les cas sans solution de référence.

    Lève :class:`ValueError` si la séquence ne converge pas de façon monotone :
    publier un GCI hors régime asymptotique serait une incertitude fictive. Les
    quantités concernées relèvent alors de
    :func:`incertitude_numerique_par_dispersion`.
    """
    if len(pas) < 3:
        raise ValueError("Au moins trois maillages sont requis (ASME V&V 20).")
    rapports = [pas[i + 1] / pas[i] for i in range(len(pas) - 1)]
    if max(rapports) - min(rapports) > 1.0e-9:
        raise ValueError(
            f"Rapport de raffinement non constant : {rapports} — l'ordre observé "
            "ne serait pas défini."
        )
    r = rapports[0]

    valeurs = [calcul(h) for h in pas]
    ordre_3 = ordre_trois_maillages(valeurs[0], valeurs[1], valeurs[2], r)
    gci = indice_convergence_grille(
        valeurs[0], valeurs[1], r, ordre_3, facteur_securite=facteur_securite
    )
    reference = valeur_exacte if valeur_exacte is not None else gci.valeur_extrapolee
    erreurs = [abs(v - reference) for v in valeurs]
    ordre_reg = ordre_par_regression(np.array(pas), np.array(erreurs))

    return EtudeConvergence(
        pas=tuple(pas),
        valeurs=tuple(valeurs),
        erreurs=tuple(erreurs),
        ordre_regression=ordre_reg,
        ordre_trois_maillages=ordre_3,
        gci=gci,
        ordre_theorique=ordre_theorique,
    )


@dataclass(frozen=True)
class IncertitudeParDispersion:
    """Incertitude numérique majorée par la dispersion sur une plage de pas.

    Toute quantité d'intérêt n'est pas une fonctionnelle régulière de la solution
    discrète. Le volume courant délivré, par exemple, est un **extremum
    échantillonné** : l'instant du maximum de volume ne tombe pas sur le même
    point selon le pas, ce qui ajoute une composante non lisse et détruit la
    convergence monotone que le GCI présuppose.

    Dans ce cas, plutôt que de publier un GCI invalide ou de taire l'incertitude,
    on majore `U_num` par la demi-étendue des valeurs obtenues sur la plage de
    pas explorée. C'est une borne **conservative** et déclarée : elle ne prétend
    pas être une estimation d'ordre, seulement un majorant honnête.
    """

    pas: tuple[float, ...]
    valeurs: tuple[float, ...]
    motif: str

    @property
    def valeur_retenue(self) -> float:
        """Valeur au pas le plus fin (la meilleure disponible)."""
        return self.valeurs[0]

    @property
    def u_numerique(self) -> float:
        """Demi-étendue des valeurs : majorant de l'erreur de discrétisation."""
        return (max(self.valeurs) - min(self.valeurs)) / 2.0

    @property
    def u_relative(self) -> float:
        """Incertitude numérique relative à la valeur retenue."""
        if self.valeur_retenue == 0.0:
            return float("inf")
        return self.u_numerique / abs(self.valeur_retenue)

    def rapport(self) -> str:
        """Ligne de synthèse pour le journal de vérification."""
        return (
            f"U_num par dispersion = {self.u_numerique:.4g} "
            f"({100 * self.u_relative:.3f} % de {self.valeur_retenue:.6g}) "
            f"sur dt ∈ [{min(self.pas):.1e}, {max(self.pas):.1e}] — {self.motif}"
        )


def incertitude_numerique_par_dispersion(
    calcul: Callable[[float], float], pas: tuple[float, ...], motif: str
) -> IncertitudeParDispersion:
    """Majore `U_num` par la dispersion sur ``pas``, en déclarant le ``motif``.

    À n'employer que lorsque :func:`etudier_convergence` refuse la séquence : le
    ``motif`` doit expliquer pourquoi la quantité n'admet pas d'ordre observé,
    sans quoi ce repli deviendrait un moyen commode d'éviter la vérification.
    """
    if len(pas) < 2:
        raise ValueError("Au moins deux pas sont requis pour une dispersion.")
    if not motif.strip():
        raise ValueError(
            "Le motif du repli sur dispersion est obligatoire : un repli non "
            "justifié masquerait un défaut de convergence."
        )
    return IncertitudeParDispersion(
        pas=tuple(pas), valeurs=tuple(calcul(h) for h in pas), motif=motif
    )


# ---------------------------------------------------------------------------
# Séparation des incertitudes (ASME V&V 20, § 2).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BilanIncertitude:
    """Décomposition de l'incertitude de validation, terme par terme.

    ASME V&V 20 compare l'**erreur de comparaison** `E = S − D` (simulation moins
    donnée) à l'incertitude de validation

        U_val = √(U_num² + U_entrée² + U_donnée²)

    Confondre ces termes — ou n'en déclarer aucun — est le défaut classique d'une
    « validation » qui se contente d'observer que les courbes se ressemblent.
    """

    valeur_simulee: float           # S
    valeur_donnee: float            # D
    u_numerique: float              # U_num (discrétisation, itération)
    u_entree: float                 # U_entrée (paramètres mal connus)
    u_donnee: float                 # U_donnée (incertitude expérimentale)

    @property
    def erreur_comparaison(self) -> float:
        """Erreur de comparaison `E = S − D`."""
        return self.valeur_simulee - self.valeur_donnee

    @property
    def u_validation(self) -> float:
        """Incertitude de validation `U_val` (somme quadratique)."""
        return math.sqrt(self.u_numerique**2 + self.u_entree**2 + self.u_donnee**2)

    @property
    def valide(self) -> bool:
        """Vrai si `|E| ≤ U_val` : le modèle est validé **à ce niveau de bruit**.

        Une conclusion positive signifie seulement que l'erreur de modèle est
        noyée dans l'incertitude ; elle ne prouve pas que le modèle est juste,
        et cette nuance DOIT accompagner le résultat.
        """
        return abs(self.erreur_comparaison) <= self.u_validation

    @property
    def part_numerique(self) -> float:
        """Part de `U_num²` dans `U_val²` — indique où investir l'effort."""
        total = self.u_validation**2
        return float(self.u_numerique**2 / total) if total > 0 else 0.0

    def rapport(self) -> str:
        """Ligne de synthèse pour le journal de validation."""
        return (
            f"S={self.valeur_simulee:.6g} D={self.valeur_donnee:.6g} "
            f"E={self.erreur_comparaison:+.3g} U_val={self.u_validation:.3g} "
            f"(num {self.u_numerique:.3g} / entrée {self.u_entree:.3g} / "
            f"donnée {self.u_donnee:.3g}) → "
            f"{'validé' if self.valide else 'NON validé'}"
        )


#: Cas de référence documenté du projet pour la vérification MMS.
CAS_MMS_REFERENCE = SolutionManufacturee(
    amplitude=1.0e3,             # 1 kPa ≈ 10 cmH₂O
    tau_amortissement=0.5,       # s
    pulsation=2.0 * math.pi,     # 1 Hz
    pression_reference=101325.0,
)

#: Paramètres RC du cas de référence (ordre de grandeur respiratoire).
R_MMS = 6.0e5      # Pa·s·m⁻³
C_MMS = 5.0e-7     # m³·Pa⁻¹
DUREE_MMS = 0.5    # s
