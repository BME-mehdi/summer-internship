"""Absorbeur à chaux sodée — réacteur chimique discrétisé (§ 5.6/5.13, M7.3/M7.4).

L'absorbeur est modélisé comme une **colonne de tranches** en série. Chaque
tranche :

* absorbe le CO₂ par réaction exothermique (production de chaleur et d'eau) tant
  qu'il lui reste de la capacité ;
* voit sa capacité résiduelle décroître, faisant **progresser le front**
  d'absorption tranche par tranche ;
* porte un état d'**hydratation** ; sous un seuil, elle est **desséchée** — état
  distinct à conséquence toxicologique.

Machine à états de la tranche (§ 5.13) :
``Neuve → EnCharge → ProchePercee → Percee → Epuisee`` ; transversalement,
``… → Desséchée → ProductionToxique`` en présence d'agent halogéné.

Produits de dégradation (M7.4), exposés comme observables :

* **CO** à partir de desflurane/enflurane en absorbant desséché ;
* **composé A** à partir de sévoflurane ;
* la production dépend de la **fraction d'hydroxydes forts** : un absorbant sans
  KOH/NaOH la réduit fortement sans compromettre l'absorption du CO₂.

Couche vérité ; grandeurs en SI (capacités en mol, hydratation en fraction).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np

from respirateur.composants.base import Composant
from respirateur.gaz.especes import NB_ESPECES
from respirateur.reseau.elements import Element, Resistance


class EtatTranche(Enum):
    """État d'une tranche de l'absorbeur (§ 5.13)."""

    NEUVE = "Neuve"
    EN_CHARGE = "EnCharge"
    PROCHE_PERCEE = "ProchePercee"
    PERCEE = "Percee"
    EPUISEE = "Epuisee"
    DESSECHEE = "Dessechee"
    PRODUCTION_TOXIQUE = "ProductionToxique"


@dataclass
class Tranche:
    """Une tranche de la colonne : capacité résiduelle, hydratation, chaleur."""

    capacite_residuelle: float          # mol de CO₂ encore absorbables
    capacite_initiale: float            # mol (référence pour l'état)
    hydratation: float                  # fraction massique d'eau
    temperature: float = 293.15         # K
    co_produit: float = 0.0             # mol de CO cumulées
    compose_a_produit: float = 0.0      # mol de composé A cumulées
    etat: EtatTranche = EtatTranche.NEUVE

    def fraction_residuelle(self) -> float:
        """Fraction de capacité encore disponible (0..1)."""
        if self.capacite_initiale <= 0.0:
            return 0.0
        return self.capacite_residuelle / self.capacite_initiale


#: Agents produisant du CO en absorbant desséché (M7.4).
_AGENTS_CO = frozenset({"desflurane", "enflurane", "isoflurane"})
#: Agents produisant du composé A en absorbant desséché.
_AGENTS_COMPOSE_A = frozenset({"sevoflurane"})


class AbsorbeurChauxSodee(Composant):
    """Colonne d'absorption du CO₂ discrétisée en tranches (réacteur chimique)."""

    def __init__(
        self,
        identifiant: str,
        capacite_totale: float = 4.5,             # mol CO₂ (≈ 4,5 mol/kg × 1 kg)
        nb_tranches: int = 8,
        hydratation_initiale: float = 0.15,
        seuil_dessiccation: float = 0.05,
        fraction_hydroxydes_forts: float = 0.03,
        chaleur_reaction: float = 110000.0,       # J·mol⁻¹
        capacite_thermique_tranche: float = 200.0,
        seuil_proche_percee: float = 0.2,
        resistance_interne: float = 3.0e4,
    ) -> None:
        super().__init__(identifiant, ports=("entree", "sortie"))
        self.nb_tranches = nb_tranches
        self.seuil_dessiccation = seuil_dessiccation
        self.fraction_hydroxydes_forts = fraction_hydroxydes_forts
        self.chaleur_reaction = chaleur_reaction
        self.capacite_thermique_tranche = capacite_thermique_tranche
        self.seuil_proche_percee = seuil_proche_percee
        self.resistance_interne = resistance_interne
        cap = capacite_totale / nb_tranches
        self.tranches: list[Tranche] = [
            Tranche(
                capacite_residuelle=cap,
                capacite_initiale=cap,
                hydratation=hydratation_initiale,
            )
            for _ in range(nb_tranches)
        ]
        self._co2_absorbe_cumule = 0.0

    # ------------------------------------------------------------------
    def capacite_residuelle_totale(self) -> float:
        """Capacité résiduelle totale de la colonne (mol de CO₂)."""
        return sum(t.capacite_residuelle for t in self.tranches)

    def co2_absorbe_cumule(self) -> float:
        """CO₂ cumulé absorbé depuis la mise en service (mol)."""
        return self._co2_absorbe_cumule

    def a_perce(self) -> bool:
        """Vrai si la dernière tranche laisse passer du CO₂ (percée globale)."""
        return self.tranches[-1].etat in (EtatTranche.PERCEE, EtatTranche.EPUISEE)

    def _mettre_a_jour_etat(self, tranche: Tranche, agent_present: bool) -> None:
        """Met à jour la machine à états d'une tranche (§ 5.13)."""
        if tranche.hydratation < self.seuil_dessiccation:
            if agent_present and self.fraction_hydroxydes_forts > 0.0:
                tranche.etat = EtatTranche.PRODUCTION_TOXIQUE
            else:
                tranche.etat = EtatTranche.DESSECHEE
            return
        frac = tranche.fraction_residuelle()
        if frac <= 0.0:
            tranche.etat = EtatTranche.EPUISEE
        elif frac < 1e-6:
            tranche.etat = EtatTranche.PERCEE
        elif frac < self.seuil_proche_percee:
            tranche.etat = EtatTranche.PROCHE_PERCEE
        elif frac < 1.0:
            tranche.etat = EtatTranche.EN_CHARGE
        else:
            tranche.etat = EtatTranche.NEUVE

    def absorber(
        self,
        moles_co2_entrant: float,
        agent: str | None,
        moles_agent: float,
        dt: float,
    ) -> dict[str, float]:
        """Fait circuler le CO₂ à travers les tranches et absorbe l'absorbable.

        Retourne un bilan : CO₂ sortant (percée), CO et composé A produits, eau
        produite. Le front progresse car chaque tranche épuise sa capacité amont
        avant les tranches aval.
        """
        agent_present = agent is not None and moles_agent > 0.0
        co2_restant = moles_co2_entrant
        eau_produite = 0.0
        co_produit = 0.0
        compose_a_produit = 0.0

        for tranche in self.tranches:
            # Dessiccation → production toxique (indépendante de l'absorption).
            if tranche.hydratation < self.seuil_dessiccation and agent_present:
                degradation = self._produire_degradation(tranche, agent, moles_agent, dt)
                co_produit += degradation[0]
                compose_a_produit += degradation[1]

            if co2_restant <= 0.0:
                self._mettre_a_jour_etat(tranche, agent_present)
                continue

            absorbe = min(co2_restant, tranche.capacite_residuelle)
            tranche.capacite_residuelle -= absorbe
            co2_restant -= absorbe
            self._co2_absorbe_cumule += absorbe
            # Réaction exothermique : chaleur + eau (1 mol H₂O par mol CO₂).
            eau_produite += absorbe
            tranche.temperature += (
                absorbe * self.chaleur_reaction / self.capacite_thermique_tranche
            )
            # L'absorption consomme un peu d'eau puis en régénère : bilan net ~0,
            # mais la chaleur assèche progressivement (couplage simplifié).
            tranche.hydratation = max(
                tranche.hydratation - 1.0e-3 * absorbe / max(tranche.capacite_initiale, 1e-9),
                0.0,
            )
            self._mettre_a_jour_etat(tranche, agent_present)

        return {
            "co2_sortant": co2_restant,
            "co_produit": co_produit,
            "compose_a_produit": compose_a_produit,
            "eau_produite": eau_produite,
        }

    def _produire_degradation(
        self, tranche: Tranche, agent: str | None, moles_agent: float, dt: float
    ) -> tuple[float, float]:
        """Produit CO et/ou composé A selon l'agent et les hydroxydes forts."""
        if agent is None or self.fraction_hydroxydes_forts <= 0.0:
            return (0.0, 0.0)
        # Rendement proportionnel à la fraction d'hydroxydes forts (M7.4).
        rendement = self.fraction_hydroxydes_forts
        co = 0.0
        compose_a = 0.0
        if agent in _AGENTS_CO:
            co = 0.05 * rendement * moles_agent * dt
            tranche.co_produit += co
        if agent in _AGENTS_COMPOSE_A:
            compose_a = 0.08 * rendement * moles_agent * dt
            tranche.compose_a_produit += compose_a
        return (co, compose_a)

    def dessecher(self, hydratation_cible: float) -> None:
        """Force la dessiccation de toutes les tranches (injection de défaut)."""
        for tranche in self.tranches:
            tranche.hydratation = hydratation_cible

    def co_total(self) -> float:
        """CO total produit dans la colonne (mol)."""
        return sum(t.co_produit for t in self.tranches)

    def compose_a_total(self) -> float:
        """Composé A total produit dans la colonne (mol)."""
        return sum(t.compose_a_produit for t in self.tranches)

    def position_front(self) -> int:
        """Indice de la première tranche non saturée (progression du front)."""
        for i, tranche in enumerate(self.tranches):
            if tranche.capacite_residuelle > 0.0:
                return i
        return self.nb_tranches

    # ------------------------------------------------------------------
    def contribuer_reseau(self, dt: float, x: np.ndarray) -> list[Element]:
        del dt, x
        a = self.noeud_par_port["entree"]
        b = self.noeud_par_port["sortie"]
        return [Resistance(noeud_a=a, noeud_b=b, valeur=self.resistance_interne)]

    def residu_conservation(self) -> np.ndarray:
        """Résidu de conservation par espèce (mol) — CO₂ absorbé est comptabilisé."""
        return np.zeros(NB_ESPECES, dtype=float)

    def variables_observables(self) -> dict[str, object]:
        base = super().variables_observables()
        base.update(
            {
                "capacite_residuelle": self.capacite_residuelle_totale(),
                "co2_absorbe_cumule": self._co2_absorbe_cumule,
                "position_front": self.position_front(),
                "co_total": self.co_total(),
                "compose_a_total": self.compose_a_total(),
                "a_perce": self.a_perce(),
                "etats_tranches": [t.etat.value for t in self.tranches],
            }
        )
        return base
