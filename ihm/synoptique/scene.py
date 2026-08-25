"""Modèle de scène du synoptique — **généré depuis la topologie** (§ 5.7, M6.2).

Ce module produit un modèle de scène **indépendant de Qt** : la vue Qt
(``ihm/synoptique/vue_qt.py``) le consomme pour peupler une ``QGraphicsScene``,
mais toute la logique de génération — position des composants, tracé des arêtes,
attribution des couches — vit ici et est testable sans écran.

Exigence structurelle (porte G6.1) : le modèle est construit **uniquement** à
partir d'une :class:`SchemaTopologie`. Aucune position n'est codée en dur ;
changer de topologie régénère intégralement la scène sans modifier le code.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from respirateur.topologie.schema import SchemaTopologie


@dataclass(frozen=True)
class NoeudScene:
    """Un composant placé dans la scène (position issue de la topologie)."""

    identifiant: str
    type: str
    x: float
    y: float
    rotation: float
    couche: str
    ports: tuple[str, ...]


@dataclass(frozen=True)
class AreteScene:
    """Une connexion tracée entre deux ports placés."""

    origine_composant: str
    origine_port: str
    destination_composant: str
    destination_port: str
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True)
class ModeleScene:
    """Modèle complet de la scène : nœuds et arêtes, prêt pour le rendu Qt."""

    noeuds: tuple[NoeudScene, ...]
    aretes: tuple[AreteScene, ...]

    def noeud(self, identifiant: str) -> NoeudScene:
        """Retourne le nœud de scène d'un composant."""
        for n in self.noeuds:
            if n.identifiant == identifiant:
                return n
        raise KeyError(f"Composant absent de la scène : {identifiant!r}")

    def couches(self) -> frozenset[str]:
        """Ensemble des couches d'affichage présentes dans la scène."""
        return frozenset(n.couche for n in self.noeuds)

    def noeuds_de_couche(self, couche: str) -> tuple[NoeudScene, ...]:
        """Nœuds appartenant à une couche d'affichage donnée."""
        return tuple(n for n in self.noeuds if n.couche == couche)


def construire_scene(schema: SchemaTopologie) -> ModeleScene:
    """Génère le modèle de scène depuis une topologie validée (G6.1).

    La position de chaque composant provient de sa :class:`PositionGraphique`
    déclarée ; un composant sans position est placé à l'origine (0, 0) avec un
    décalage déterministe par indice pour rester lisible.
    """
    noeuds: list[NoeudScene] = []
    coord: dict[str, tuple[float, float]] = {}
    for i, comp in enumerate(schema.composants):
        if comp.position is not None:
            x, y, rot = comp.position.x, comp.position.y, comp.position.rotation
        else:
            x, y, rot = float(i * 50), 0.0, 0.0
        coord[comp.identifiant] = (x, y)
        noeuds.append(
            NoeudScene(
                identifiant=comp.identifiant,
                type=comp.type,
                x=x,
                y=y,
                rotation=rot,
                couche=comp.couche_affichage,
                ports=comp.ports,
            )
        )

    aretes: list[AreteScene] = []
    for cx in schema.connexions:
        x1, y1 = coord.get(cx.origine.composant, (0.0, 0.0))
        x2, y2 = coord.get(cx.destination.composant, (0.0, 0.0))
        aretes.append(
            AreteScene(
                origine_composant=cx.origine.composant,
                origine_port=cx.origine.port,
                destination_composant=cx.destination.composant,
                destination_port=cx.destination.port,
                x1=x1,
                y1=y1,
                x2=x2,
                y2=y2,
            )
        )

    return ModeleScene(noeuds=tuple(noeuds), aretes=tuple(aretes))


@dataclass
class DecorationCouche:
    """Décoration dynamique d'une arête selon la couche active (M6.3).

    Le rendu Qt lit ces attributs (épaisseur ∝ débit, couleur ∝ composition,
    etc.) sans recalculer : la logique d'échelle est ici, testable.
    """

    couche: str
    epaisseur_par_debit: float = 4.0e3     # px par (m³·s⁻¹)
    epaisseur_min: float = 0.5
    epaisseur_max: float = 8.0

    def epaisseur(self, debit: float) -> float:
        """Épaisseur de trait (px) proportionnelle au débit, bornée."""
        e = self.epaisseur_min + abs(debit) * self.epaisseur_par_debit
        return min(max(e, self.epaisseur_min), self.epaisseur_max)

    def sens_fleche(self, debit: float) -> int:
        """Sens de l'écoulement : +1 (origine→destination), −1, ou 0 (nul)."""
        if debit > 0.0:
            return 1
        if debit < 0.0:
            return -1
        return 0


#: Les quatre couches commutables du synoptique (§ 5.2, M6.3).
COUCHES_SYNOPTIQUE: tuple[str, ...] = ("pneumatique", "controle", "information", "surete")


@dataclass
class GestionnaireCouches:
    """Active/désactive indépendamment les quatre couches (G6.7)."""

    actives: set[str] = field(default_factory=lambda: {"pneumatique"})

    def basculer(self, couche: str) -> None:
        """Active la couche si inactive, la désactive sinon."""
        if couche not in COUCHES_SYNOPTIQUE:
            raise ValueError(f"Couche inconnue : {couche!r}")
        if couche in self.actives:
            self.actives.discard(couche)
        else:
            self.actives.add(couche)

    def est_active(self, couche: str) -> bool:
        """Vrai si la couche est actuellement affichée."""
        return couche in self.actives
