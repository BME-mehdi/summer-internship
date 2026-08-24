"""Construction du graphe de composants et attribution des nœuds (§ 5.7).

Le :class:`ConstructeurGraphe` transforme une :class:`SchemaTopologie` validée
en :class:`GrapheComposants`, structure exploitée par l'assemblage MNA (M2).

L'attribution des nœuds est **déterministe et reproductible** (ADR-005) : deux
ports connectés partagent le même nœud électrique ; la numérotation suit
l'ordre d'apparition des connexions dans le fichier de topologie.

Ce module appartient à l'infrastructure/topologie ; il ne fabrique pas encore
les objets `Composant` physiques (introduits en M2+), il fournit la structure
de connectivité (fusion de ports en nœuds).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from respirateur.topologie.schema import SchemaTopologie


@dataclass
class GrapheComposants:
    """Connectivité d'une machine : ports fusionnés en nœuds électriques.

    Attributs :
        noeud_par_port : (identifiant_composant, port) -> index de nœud
        ports_par_noeud : index de nœud -> liste des ports rattachés
        aretes : liste des connexions (origine, destination) sous forme de ports
    """

    noeud_par_port: dict[tuple[str, str], int] = field(default_factory=dict)
    ports_par_noeud: dict[int, list[tuple[str, str]]] = field(default_factory=dict)
    aretes: list[tuple[tuple[str, str], tuple[str, str]]] = field(default_factory=list)

    @property
    def nb_noeuds(self) -> int:
        """Nombre de nœuds électriques distincts."""
        return len(self.ports_par_noeud)

    def noeud(self, composant: str, port: str) -> int:
        """Retourne l'index de nœud d'un port donné."""
        return self.noeud_par_port[(composant, port)]

    def voisins(self, composant: str) -> list[str]:
        """Retourne les identifiants de composants adjacents (via une connexion)."""
        resultat: set[str] = set()
        for (a_comp, _a_port), (b_comp, _b_port) in self.aretes:
            if a_comp == composant:
                resultat.add(b_comp)
            elif b_comp == composant:
                resultat.add(a_comp)
        return sorted(resultat)


class ConstructeurGraphe:
    """Construit un :class:`GrapheComposants` depuis une topologie validée."""

    def construire(self, schema: SchemaTopologie) -> GrapheComposants:
        """Fusionne les ports connectés en nœuds et numérote de façon déterministe."""
        graphe = GrapheComposants()

        # Union-find sur les ports pour fusionner ceux qui sont connectés.
        parent: dict[tuple[str, str], tuple[str, str]] = {}

        def racine(p: tuple[str, str]) -> tuple[str, str]:
            parent.setdefault(p, p)
            while parent[p] != p:
                parent[p] = parent[parent[p]]
                p = parent[p]
            return p

        def unir(a: tuple[str, str], b: tuple[str, str]) -> None:
            ra, rb = racine(a), racine(b)
            if ra != rb:
                parent[rb] = ra

        # Enregistrer tous les ports comme composantes isolées au départ.
        for comp in schema.composants:
            for port in comp.ports:
                parent.setdefault((comp.identifiant, port), (comp.identifiant, port))

        # Fusionner selon les connexions ; ignorer les boucles triviales.
        for cx in schema.connexions:
            origine = (cx.origine.composant, cx.origine.port)
            destination = (cx.destination.composant, cx.destination.port)
            graphe.aretes.append((origine, destination))
            if origine != destination:
                unir(origine, destination)

        # Attribuer un index de nœud déterministe : ordre d'apparition des ports.
        index_par_racine: dict[tuple[str, str], int] = {}
        prochain = 0
        for comp in schema.composants:
            for port in comp.ports:
                r = racine((comp.identifiant, port))
                if r not in index_par_racine:
                    index_par_racine[r] = prochain
                    prochain += 1
                idx = index_par_racine[r]
                graphe.noeud_par_port[(comp.identifiant, port)] = idx
                graphe.ports_par_noeud.setdefault(idx, []).append(
                    (comp.identifiant, port)
                )

        return graphe
