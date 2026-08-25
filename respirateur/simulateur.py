"""Orchestrateur de simulation ventilatoire (§ 5.14, M4).

Modèle vertical vérifiable de la phase M4 :

* nœud 0 = voies aériennes proximales (sortie du piston / circuit) ;
* nœud 1 = alvéole.

Le **piston** (source de débit asservie) chasse le gaz à travers la résistance
inspiratoire `R_i` vers la compliance pulmonaire `C_p` ; une compliance de
circuit `C_c` est en parallèle au nœud 0. La branche expiratoire est une
**valve** (résistance) reliant le nœud 0 à une source de pression de valeur PEEP :
fermée en inspiration, ouverte en expiration. Aucune modification de topologie
(ADR-002) : seules les valeurs de résistance changent, ce qui déclenche une
refactorisation LU uniquement aux transitions de phase (porte G2.7).

Le solveur est **persistant** : la factorisation est réutilisée tant que la
structure numérique ne change pas, ce qui rend le modèle rapide (ADR-002).

Couche vérité ; grandeurs en SI.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from respirateur.composants.piston import EntrainementPiston
from respirateur.dispositif.modes import PhaseCycle
from respirateur.physio.poumon import PoumonRC, PoumonVenegas
from respirateur.reseau.elements import (
    MASSE,
    Capacite,
    Resistance,
    SourceDebit,
    SourcePression,
)
from respirateur.reseau.solveur import SolveurReseau

#: Résistance d'une branche expiratoire fermée (Pa·s·m⁻³).
_R_FERMEE = 1.0e9


@dataclass
class ReglagesVentilation:
    """Consignes de ventilation en volume contrôlé (unités SI)."""

    volume_courant_cible: float          # m³
    frequence: float                     # cycles·s⁻¹ (Hz)
    rapport_ie: float = 0.5              # fraction inspiratoire du cycle
    peep: float = 0.0                    # Pa (pression relative)


@dataclass
class EtatVentilation:
    """État instantané publié à chaque pas.

    Le champ :attr:`debit` est le **débit patient** — celui qu'un capteur de
    débit placé à la pièce en Y mesurerait : positif à l'insufflation, **négatif
    à l'expiration**. Il est calculé à partir de la solution du réseau
    (`(P_voies − P_alv)/R_i`), et non de la consigne d'actionneur, de sorte que
    l'expiration passive apparaît bien dans la forme d'onde.

    Les débits d'actionneur et de branche expiratoire sont exposés séparément
    pour l'inspection et le transport de gaz.
    """

    temps: float
    phase: PhaseCycle
    pression_alveolaire: float           # Pa relatif
    pression_voies: float                # Pa relatif
    volume_pulmonaire: float             # m³ au-dessus du repos
    debit: float                         # m³·s⁻¹ — débit patient (signé)
    position_piston: float               # m
    debit_piston: float = 0.0            # m³·s⁻¹ — débit imposé par le piston
    debit_expiratoire: float = 0.0       # m³·s⁻¹ — débit dans la branche expiratoire


class SimulateurVentilation:
    """Modèle piston → circuit → poumon commandé en volume contrôlé."""

    def __init__(
        self,
        poumon: PoumonRC | PoumonVenegas,
        reglages: ReglagesVentilation,
        resistance_inspiratoire: float = 6.0e5,
        resistance_expiratoire: float = 6.0e5,
        compliance_circuit: float = 2.5e-9,
        pression_reference: float = 101325.0,
    ) -> None:
        self.poumon = poumon
        self.reglages = reglages
        self.r_insp = resistance_inspiratoire
        self.r_exp = resistance_expiratoire
        self.compliance_circuit = compliance_circuit
        self.p_ref = pression_reference

        self.piston = EntrainementPiston(
            "piston", course_max=0.12, aire=8.0e-3, compliance_interne=0.0
        )
        self.piston.noeud_par_port = {"entree": MASSE, "sortie": 0}

        # Compliance pulmonaire figée pour le solveur (RC constante ; Venegas
        # relinéarisé aux transitions de phase pour préserver le cache LU).
        c_p = self.poumon.compliance_locale(0.0)
        # Éléments persistants (mutés en place, jamais recréés).
        self._src_piston = SourceDebit(noeud_a=MASSE, noeud_b=0, debit_impose=0.0)
        self._r_i = Resistance(noeud_a=0, noeud_b=1, valeur=self.r_insp)
        self._c_c = Capacite(noeud_a=0, noeud_b=MASSE, compliance=compliance_circuit)
        self._c_p = Capacite(noeud_a=1, noeud_b=MASSE, compliance=c_p)
        # Branche expiratoire : résistance vers un nœud PEEP (nœud 2), lui-même
        # fixé à la pression PEEP par une source de pression.
        self._r_e = Resistance(noeud_a=0, noeud_b=2, valeur=_R_FERMEE)
        elements = [self._src_piston, self._r_i, self._c_c, self._c_p, self._r_e]

        self._solveur = SolveurReseau(
            nb_noeuds=3,
            nb_branches=1,
            pression_reference=self.p_ref,
            elements=elements,
        )
        # Source de pression PEEP entre nœud 2 et la référence.
        self._src_peep = SourcePression(
            noeud_a=2,
            noeud_b=MASSE,
            pression_imposee=reglages.peep,
            indice_branche=3,
        )
        elements.append(self._src_peep)

        self.temps = 0.0
        self._volume_pulmonaire = 0.0
        self._x = np.array([self.p_ref, self.p_ref, self.p_ref + reglages.peep, 0.0])
        self._phase = PhaseCycle.EXPIRATION

    # ------------------------------------------------------------------
    def phase_courante(self) -> PhaseCycle:
        """Phase du cycle à l'instant courant."""
        return self._phase

    def definir_phase(self, phase: PhaseCycle) -> None:
        """Positionne la phase ; ouvre/ferme la branche expiratoire."""
        self._phase = phase
        if phase is PhaseCycle.EXPIRATION:
            self._r_e.valeur = self.r_exp
        else:
            self._r_e.valeur = _R_FERMEE

    def avancer(self, dt: float, consigne_position: float) -> EtatVentilation:
        """Avance la simulation d'un pas, avec une consigne de position piston."""
        en_inspiration = self._phase is not PhaseCycle.EXPIRATION
        debit = self.piston.servo_position(consigne_position, dt) if en_inspiration else 0.0
        if not en_inspiration:
            # Le piston se rétracte librement en expiration (pas de débit imposé).
            self.piston.servo_position(0.0, dt)
        self._src_piston.debit_impose = debit

        # Relinéariser la compliance pulmonaire (Venegas) sans changer la structure.
        p_alv_rel = self._x[1] - self.p_ref
        self._c_p.compliance = self.poumon.compliance_locale(p_alv_rel)

        sol = self._solveur.resoudre(dt, self._x)
        self._x = sol.x
        self.temps += dt

        p_voies_abs = sol.pression(0)
        p_alv_abs = sol.pression(1)
        p_alv_rel = p_alv_abs - self.p_ref
        repos = self.poumon.volume_repos if isinstance(self.poumon, PoumonRC) else self.poumon.a
        self._volume_pulmonaire = self.poumon.volume(p_alv_rel) - repos

        # Débit **patient** : celui qui traverse la résistance inspiratoire vers
        # l'alvéole. Positif à l'insufflation, négatif à l'expiration passive —
        # c'est la grandeur qu'un capteur à la pièce en Y mesure réellement.
        debit_patient = (p_voies_abs - p_alv_abs) / self._r_i.valeur
        # Débit de la branche expiratoire (vers le nœud PEEP) : nul quand fermée.
        debit_expiratoire = (p_voies_abs - sol.pression(2)) / self._r_e.valeur

        return EtatVentilation(
            temps=self.temps,
            phase=self._phase,
            pression_alveolaire=p_alv_rel,
            pression_voies=p_voies_abs - self.p_ref,
            volume_pulmonaire=self._volume_pulmonaire,
            debit=debit_patient,
            position_piston=self.piston.position,
            debit_piston=debit,
            debit_expiratoire=debit_expiratoire,
        )
