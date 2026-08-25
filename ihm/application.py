"""Première fenêtre IHM — tranche verticale démontrable (§ 5, M5.9).

Cette fenêtre affiche les courbes pression/débit/volume produites par la
:class:`respirateur.dispositif.tranche_verticale.TrancheVerticale`, en **double
tracé vérité/mesuré** (M5.10), plus un synoptique minimal à trois composants.

Elle dépend de PySide6 + pyqtgraph, installés par le groupe optionnel ``ihm``
(``uv sync --extra ihm``). Pour permettre l'exécution **sans écran** des portes
de vérification, l'import de Qt est isolé : le module se charge toujours, et
:func:`construire_donnees_courbes` — la logique testable — n'exige jamais Qt.

Lancement : ``python -m ihm.application`` (ou ``make demo``).
"""

from __future__ import annotations

import sys

from respirateur.dispositif.tranche_verticale import TrancheVerticale
from respirateur.physio.poumon import PoumonRC
from respirateur.simulateur import ReglagesVentilation
from respirateur.unites import (
    cmh2o_vers_pa,
    l_par_min_vers_m3_par_s,
    m3_par_s_vers_l_par_min,
    m3_vers_ml,
    ml_vers_m3,
    pa_vers_cmh2o,
)


def construire_tranche_demo() -> TrancheVerticale:
    """Construit la tranche verticale de démonstration (poumon adulte nominal)."""
    poumon = PoumonRC(
        compliance=ml_vers_m3(50.0) / cmh2o_vers_pa(1.0),
        resistance=cmh2o_vers_pa(10.0) / l_par_min_vers_m3_par_s(60.0),
    )
    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(500.0), frequence=15.0 / 60.0, rapport_ie=0.5
    )
    return TrancheVerticale(poumon=poumon, reglages=reglages, dt=2.0e-3)


def construire_donnees_courbes(nb_cycles: int = 6) -> dict[str, list[tuple[float, float]]]:
    """Exécute la tranche et renvoie les courbes en **unités cliniques**.

    Cette fonction est la logique testable de la fenêtre : elle n'exige aucun
    composant Qt. Les pressions sont en cmH₂O, les débits en L·min⁻¹, les
    volumes en mL — conversion à la frontière d'affichage (ADR-001).
    """
    tranche = construire_tranche_demo()
    tranche.executer_cycles(nb_cycles)
    brutes = tranche.courbes()
    converties: dict[str, list[tuple[float, float]]] = {}
    for nom, serie in brutes.items():
        if nom.startswith("pression"):
            converties[nom] = [(t, pa_vers_cmh2o(v)) for t, v in serie]
        elif nom.startswith("debit"):
            converties[nom] = [(t, m3_par_s_vers_l_par_min(v)) for t, v in serie]
        else:  # volume
            converties[nom] = [(t, m3_vers_ml(v)) for t, v in serie]
    return converties


def lancer() -> int:
    """Lance la fenêtre Qt. Retourne un code de sortie.

    Si PySide6/pyqtgraph sont absents, affiche un message explicite et renvoie
    un code non nul, sans lever — l'IHM est optionnelle (groupe ``ihm``).
    """
    try:
        import pyqtgraph as pg  # type: ignore[import-untyped]
        from PySide6 import QtWidgets  # type: ignore[import-not-found]
    except ImportError:
        print(
            "IHM indisponible : installez le groupe « ihm » "
            "(uv sync --extra ihm) pour lancer la fenêtre.",
            file=sys.stderr,
        )
        return 2

    donnees = construire_donnees_courbes()
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)

    fenetre = QtWidgets.QMainWindow()
    fenetre.setWindowTitle("Poste d'anesthésie virtuel — tranche verticale (M5)")
    central = QtWidgets.QWidget()
    disposition = QtWidgets.QVBoxLayout(central)

    specifications = (
        ("Pression (cmH₂O)", "pression_vraie", "pression_mesuree"),
        ("Débit (L·min⁻¹)", "debit_vrai", "debit_mesure"),
        ("Volume (mL)", "volume_vrai", "volume_mesure"),
    )
    for titre, cle_vraie, cle_mesuree in specifications:
        graphique = pg.PlotWidget(title=titre)
        for cle, couleur, nom in (
            (cle_vraie, (0, 160, 0), "vérité"),
            (cle_mesuree, (200, 80, 0), "mesuré"),
        ):
            serie = donnees[cle]
            graphique.plot(
                [t for t, _ in serie],
                [v for _, v in serie],
                pen=pg.mkPen(couleur, width=2),
                name=nom,
            )
        graphique.addLegend()
        disposition.addWidget(graphique)

    fenetre.setCentralWidget(central)
    fenetre.resize(900, 700)
    fenetre.show()
    return int(app.exec())


def main() -> None:
    """Point d'entrée ``python -m ihm.application``."""
    raise SystemExit(lancer())


if __name__ == "__main__":
    main()
