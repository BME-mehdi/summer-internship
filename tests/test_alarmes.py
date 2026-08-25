"""Vérification de la logique d'alarme par énumération exhaustive (§ 5.12, G5.2/G5.3).

Ces tests appellent l'énumération exhaustive (BFS) de la machine à états des
alarmes et démontrent les invariants A1, A2, A3 sur **tous** les états
atteignables — jamais par échantillonnage.
"""

from __future__ import annotations

from respirateur.dispositif.alarmes import (
    Alarme,
    DefinitionAlarme,
    EtatAlarme,
    GestionnaireAlarmes,
    Priorite,
    Urgence,
)
from respirateur.dispositif.verif_alarmes import (
    enumerer_etats_atteignables,
    verifier_a1,
    verifier_a2,
    verifier_a3,
    verifier_invariants_alarmes,
)


def test_enumeration_exhaustive_couvre_les_etats() -> None:
    """L'énumération atteint bien les états clés du cycle de vie."""
    etats = enumerer_etats_atteignables(latence=0.0)
    etats_machine = {e.etat for e in etats}
    assert EtatAlarme.ANNONCEE in etats_machine
    assert EtatAlarme.SILENCIEUSE in etats_machine
    assert EtatAlarme.CONDITION_RESOLUE in etats_machine
    assert EtatAlarme.VERROUILLEE in etats_machine


def test_a1_aucune_inversion_priorite() -> None:
    """A1 — aucun état atteignable ne présente d'inversion de priorité."""
    etats = enumerer_etats_atteignables(latence=0.0)
    assert verifier_a1(etats) == []


def test_a2_pas_de_silence_indefini() -> None:
    """A2 — un silence ne peut pas durer indéfiniment (G5.3)."""
    assert verifier_a2(latence=0.0) is True


def test_a3_priorite_deterministe() -> None:
    """A3 — la priorité est une fonction déterministe et monotone des conditions."""
    assert verifier_a3() is True


def test_rapport_global_satisfait() -> None:
    """Le rapport d'énumération exhaustive satisfait A1, A2, A3 (porte G5.2)."""
    rapport = verifier_invariants_alarmes(latence=0.0)
    assert rapport.tout_satisfait
    assert rapport.nb_etats_atteignables > 0


def test_risque_immediat_toujours_haute() -> None:
    """Une condition de risque immédiat est annoncée en priorité haute (A1)."""
    alarme = Alarme(
        definition=DefinitionAlarme(
            identifiant="hypoxie",
            urgence=Urgence.RISQUE_IMMEDIAT,
            latence_confirmation=0.0,
        )
    )
    alarme.avancer(condition_presente=True, dt=1e-3)  # → ConditionPresente
    alarme.avancer(condition_presente=True, dt=1e-3)  # → Annoncee
    assert alarme.etat is EtatAlarme.ANNONCEE
    assert alarme.priorite is Priorite.HAUTE


def test_verrouillage_requiert_acquittement() -> None:
    """Une alarme à verrouillage reste verrouillée jusqu'à acquittement."""
    alarme = Alarme(
        definition=DefinitionAlarme(
            identifiant="apnee",
            urgence=Urgence.RISQUE_IMMEDIAT,
            a_verrouillage=True,
            latence_confirmation=0.0,
        )
    )
    alarme.avancer(True, 1e-3)
    alarme.avancer(True, 1e-3)   # Annoncee
    alarme.avancer(False, 1e-3)  # ConditionResolue
    alarme.avancer(False, 1e-3)  # Verrouillee
    assert alarme.etat is EtatAlarme.VERROUILLEE
    alarme.avancer(False, 1e-3)  # reste verrouillée
    assert alarme.etat is EtatAlarme.VERROUILLEE
    assert alarme.acquitter()
    assert alarme.etat is EtatAlarme.INACTIVE


def test_gestionnaire_priorite_maximale() -> None:
    """Le gestionnaire remonte la priorité maximale des alarmes annoncées."""
    gest = GestionnaireAlarmes()
    gest.enregistrer(DefinitionAlarme("basse", Urgence.CONSCIENCE, latence_confirmation=0.0))
    gest.enregistrer(
        DefinitionAlarme("haute", Urgence.RISQUE_IMMEDIAT, latence_confirmation=0.0)
    )
    gest.evaluer({"basse": True, "haute": True}, 1e-3)
    gest.evaluer({"basse": True, "haute": True}, 1e-3)
    assert gest.priorite_maximale() is Priorite.HAUTE
    assert gest.alarmes_annoncees()[0].priorite is Priorite.HAUTE
