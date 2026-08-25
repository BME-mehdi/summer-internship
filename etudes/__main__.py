"""Point d'entrée des études scriptées sans écran (``python -m etudes``).

Exécute successivement les études déterministes du projet et affiche leurs
tableaux de résultats. Chaque étude reste exécutable individuellement
(``python -m etudes.etude_XX``).
"""

from __future__ import annotations

from etudes import (
    etude_03_commande,
    etude_04_bas_debit,
    etude_05_end_tidal,
    etude_06_defauts,
    etude_07_diagnosticabilite,
    etude_08_falsification,
    etude_altitude,
)


def main() -> None:
    """Exécute la suite d'études scriptées."""
    etude_03_commande.main()
    print()
    etude_altitude.main()
    print()
    etude_04_bas_debit.main()
    print()
    etude_05_end_tidal.main()
    print()
    etude_06_defauts.main()
    print()
    etude_07_diagnosticabilite.main()
    print()
    etude_08_falsification.main()


if __name__ == "__main__":
    main()
