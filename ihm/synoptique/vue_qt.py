"""Vue Qt du synoptique multicouche (§ 5, M6.2/M6.3).

Cette vue consomme le :class:`~ihm.synoptique.scene.ModeleScene` (généré depuis
la topologie) pour peupler une ``QGraphicsScene``. **Toute** la logique de
génération vit dans ``scene.py`` (testable sans écran) ; ce module ne fait que
le rendu et l'interaction Qt.

Qt est optionnel (groupe ``ihm``). L'import est isolé : la fonction
:func:`construire_scene_qt` lève un :class:`ImportError` explicite si Qt manque,
mais l'import du module lui-même n'échoue jamais.
"""

from __future__ import annotations

from typing import Any

from ihm.synoptique.scene import DecorationCouche, GestionnaireCouches, ModeleScene


def construire_scene_qt(
    modele: ModeleScene,
    gestionnaire: GestionnaireCouches | None = None,
) -> Any:
    """Construit une ``QGraphicsScene`` Qt à partir du modèle de scène.

    Chaque nœud devient un rectangle étiqueté à sa position déclarée ; chaque
    arête, une ligne reliant les nœuds. Seules les couches actives sont
    peuplées. Nécessite le groupe ``ihm``.
    """
    try:
        from PySide6 import QtGui, QtWidgets  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - dépend du groupe ihm
        raise ImportError(
            "PySide6 requis pour la vue Qt (installez le groupe « ihm »)."
        ) from exc

    gestionnaire = gestionnaire or GestionnaireCouches()
    scene = QtWidgets.QGraphicsScene()

    positions = {n.identifiant: (n.x, n.y) for n in modele.noeuds}

    for arete in modele.aretes:
        x1, y1 = positions.get(arete.origine_composant, (0.0, 0.0))
        x2, y2 = positions.get(arete.destination_composant, (0.0, 0.0))
        ligne = scene.addLine(x1, y1, x2, y2)
        ligne.setZValue(-1.0)

    for noeud in modele.noeuds:
        if not gestionnaire.est_active(noeud.couche):
            continue
        rect = scene.addRect(noeud.x - 15, noeud.y - 10, 30, 20)
        texte = scene.addText(noeud.identifiant)
        texte.setPos(noeud.x - 15, noeud.y + 10)
        texte.setDefaultTextColor(QtGui.QColor(20, 20, 20))
        rect.setToolTip(f"{noeud.identifiant} ({noeud.type})")

    return scene


def appliquer_decoration_debit(
    ligne: Any,
    debit: float,
    decoration: DecorationCouche,
) -> None:
    """Applique l'épaisseur ∝ débit à une ligne Qt (couche pneumatique)."""
    from PySide6 import QtCore, QtGui  # type: ignore[import-not-found]

    stylo = QtGui.QPen(QtGui.QColor(30, 90, 200))
    stylo.setWidthF(decoration.epaisseur(debit))
    stylo.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
    ligne.setPen(stylo)
