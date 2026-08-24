"""Vérification du transport des espèces et du bilan de matière (portes G3.1–G3.6).

* G3.1 : conservation par espèce sur un grand nombre de pas (boucle fermée).
* G3.2 : lavage d'un compartiment unique conforme à `τ = V/Q̇`.
* G3.3 : somme des fractions = 1 vérifiée en continu.
* G3.4 : aucune mole négative, même sous débit inversé.
* G3.5 : le capnogramme présente les phases attendues (chaîne d'espace mort).
* G3.6 : le résidu de conservation est ~nul.
"""

from __future__ import annotations

import numpy as np
import pytest

from respirateur.gaz.especes import NB_ESPECES, Espece, air_ambiant_fractions
from respirateur.gaz.melange import moles_gaz_parfait
from respirateur.gaz.transport import (
    Connexion,
    Frontiere,
    MoteurTransport,
    VolumeControle,
)
from verification import analytique
from verification.invariants import (
    NiveauInvariants,
    SurveillantInvariants,
    residu_conservation_espece,
)

P_ATM = 101325.0
T = 293.15


def _volume_plein(ident: str, volume: float, fractions: np.ndarray) -> VolumeControle:
    n_tot = moles_gaz_parfait(volume, P_ATM, T)
    return VolumeControle(ident, volume, moles=fractions * n_tot, temperature=T)


def test_g32_lavage_compartiment() -> None:
    """Lavage d'un compartiment unique : f(t) suit τ = V/Q̇."""
    volume = 1.0e-3         # 1 L
    debit = 5.0e-4          # 0,5 L/s → τ = 2 s
    # Compartiment initialement O2 pur, alimenté par une frontière N2 pur.
    f0 = np.zeros(NB_ESPECES)
    f0[Espece.O2] = 1.0
    f_alim = np.zeros(NB_ESPECES)
    f_alim[Espece.N2] = 1.0

    vol = _volume_plein("c", volume, f0)
    moteur = MoteurTransport(
        volumes=[vol],
        frontieres={-1: Frontiere(f_alim, T), -2: Frontiere(f0, T)},
        fraction_cfl=0.1,
    )
    # Entrée depuis frontière -1 vers volume 0 ; sortie du volume 0 vers puits -2.
    connexions = [
        Connexion(volume_source=-1, volume_dest=0, debit=debit),
        Connexion(volume_source=0, volume_dest=-2, debit=debit),
    ]
    dt = 1.0e-3
    duree = 4.0
    n = int(round(duree / dt))
    for _ in range(n):
        moteur.avancer(connexions, dt)
    f_o2 = vol.fractions()[Espece.O2]
    attendu = analytique.lavage_compartiment(1.0, 0.0, duree, volume, debit)
    assert f_o2 == pytest.approx(attendu, abs=0.02)


def test_g31_g36_conservation_boucle_fermee() -> None:
    """Boucle fermée de 3 volumes : conservation par espèce sur de nombreux pas."""
    volume = 5.0e-4
    f = air_ambiant_fractions()
    volumes = [_volume_plein(f"v{i}", volume, f) for i in range(3)]
    moteur = MoteurTransport(volumes=volumes, fraction_cfl=0.2)
    debit = 3.0e-4
    connexions = [
        Connexion(0, 1, debit),
        Connexion(1, 2, debit),
        Connexion(2, 0, debit),
    ]
    total_initial = moteur.total_moles_par_espece().copy()
    dt = 1.0e-3
    for _ in range(20000):
        moteur.avancer(connexions, dt)
    total_final = moteur.total_moles_par_espece()
    # G3.1/G3.6 : dérive de matière par espèce négligeable (boucle fermée).
    residu = residu_conservation_espece(
        total_initial, total_final, np.zeros(NB_ESPECES), np.zeros(NB_ESPECES)
    )
    assert float(np.max(np.abs(residu))) / float(np.sum(total_initial)) < 1.0e-12


def test_g33_g34_invariants_continus() -> None:
    """Somme des fractions = 1 et positivité maintenues, même débit inversé."""
    volume = 5.0e-4
    f = air_ambiant_fractions()
    volumes = [_volume_plein(f"v{i}", volume, f) for i in range(2)]
    moteur = MoteurTransport(volumes=volumes, fraction_cfl=0.2)
    surveillant = SurveillantInvariants(niveau=NiveauInvariants.COMPLET)
    dt = 1.0e-3
    for k in range(2000):
        # Débit alternant de signe pour éprouver la robustesse.
        debit = 3.0e-4 * (1.0 if (k // 100) % 2 == 0 else -1.0)
        moteur.avancer([Connexion(0, 1, debit)], dt)
        for vol in volumes:
            surveillant.verifier_volume(vol.moles, vol.fractions())


def test_g35_forme_capnogramme() -> None:
    """La chaîne d'espace mort produit un capnogramme progressif, non carré."""
    # Espace mort = chaîne de 5 volumes initialement sans CO2, poumon riche en CO2.
    volume = 3.0e-5
    f_frais = air_ambiant_fractions()
    f_alveolaire = np.zeros(NB_ESPECES)
    f_alveolaire[Espece.CO2] = 0.055
    f_alveolaire[Espece.O2] = 0.14
    f_alveolaire[Espece.N2] = 0.805

    chaine = [_volume_plein(f"dm{i}", volume, f_frais) for i in range(5)]
    moteur = MoteurTransport(
        volumes=chaine,
        frontieres={-1: Frontiere(f_alveolaire, T), -2: Frontiere(f_frais, T)},
        fraction_cfl=0.1,
    )
    debit = 5.0e-4
    # Expiration : gaz alvéolaire pousse à travers la chaîne vers le capteur
    # (dernier volume), qui se vide vers un puits (-2) — lavage complet.
    connexions = (
        [Connexion(-1, 0, debit)]
        + [Connexion(i, i + 1, debit) for i in range(4)]
        + [Connexion(4, -2, debit)]
    )
    dt = 1.0e-3
    trace_co2 = []
    for _ in range(600):
        moteur.avancer(connexions, dt)
        trace_co2.append(chaine[-1].fractions()[Espece.CO2])
    trace = np.array(trace_co2)
    # Phase I (espace mort) : CO2 quasi nul au début.
    assert trace[0] < 0.005
    # Phase III (plateau) : CO2 proche de l'alvéolaire à la fin.
    assert trace[-1] > 0.045
    # Montée progressive (phase II) : la trace est monotone croissante et non carrée.
    assert np.all(np.diff(trace) >= -1.0e-9)
    # Non carré : au moins plusieurs échantillons dans la zone de transition.
    en_transition = np.sum((trace > 0.005) & (trace < 0.045))
    assert en_transition >= 3
