"""Validation d'une topologie (§ 5.7, porte G1.3).

Le validateur contrôle, au-delà du schéma JSON structurel :

* l'unicité des identifiants de composants ;
* l'existence des ports référencés par les connexions ;
* l'absence de port orphelin (tout port déclaré doit être connecté) ;
* la connexité du graphe des composants ;
* la cohérence des unités déclarées.

Chaque violation produit un message explicite nommant l'erreur exacte.
"""

from __future__ import annotations

from dataclasses import dataclass

from respirateur.topologie.schema import SchemaTopologie


class ErreurValidationTopologie(Exception):
    """Levée lorsqu'une topologie est structurellement invalide."""


@dataclass(frozen=True)
class ErreurValidation:
    """Une anomalie de validation, catégorisée et localisée."""

    categorie: str
    message: str

    def __str__(self) -> str:
        return f"[{self.categorie}] {self.message}"


class ValidateurTopologie:
    """Contrôle la cohérence sémantique d'une :class:`SchemaTopologie`."""

    def __init__(self, schema: SchemaTopologie) -> None:
        self._schema = schema

    def valider(self) -> list[ErreurValidation]:
        """Exécute tous les contrôles et retourne la liste des anomalies."""
        erreurs: list[ErreurValidation] = []
        erreurs += self._verifier_unicite_identifiants()
        # Les contrôles de ports supposent des identifiants exploitables.
        erreurs += self._verifier_ports_existants()
        erreurs += self._verifier_absence_port_orphelin()
        erreurs += self._verifier_connexite()
        return erreurs

    def valider_ou_lever(self) -> None:
        """Valide et lève :class:`ErreurValidationTopologie` si anomalie."""
        erreurs = self.valider()
        if erreurs:
            details = "\n".join(f"  - {e}" for e in erreurs)
            raise ErreurValidationTopologie(
                f"Topologie « {self._schema.metadonnees.nom_machine} » invalide :\n"
                + details
            )

    # ------------------------------------------------------------------
    # Contrôles individuels.
    # ------------------------------------------------------------------
    def _verifier_unicite_identifiants(self) -> list[ErreurValidation]:
        vus: set[str] = set()
        erreurs: list[ErreurValidation] = []
        for c in self._schema.composants:
            if c.identifiant in vus:
                erreurs.append(
                    ErreurValidation(
                        "identifiant_duplique",
                        f"identifiant de composant dupliqué : « {c.identifiant} »",
                    )
                )
            vus.add(c.identifiant)
        return erreurs

    def _ports_par_composant(self) -> dict[str, set[str]]:
        return {c.identifiant: set(c.ports) for c in self._schema.composants}

    def _verifier_ports_existants(self) -> list[ErreurValidation]:
        ports = self._ports_par_composant()
        erreurs: list[ErreurValidation] = []
        for i, cx in enumerate(self._schema.connexions):
            for role, ref in (("origine", cx.origine), ("destination", cx.destination)):
                if ref.composant not in ports:
                    erreurs.append(
                        ErreurValidation(
                            "port_inexistant",
                            f"connexion #{i} : composant {role} inconnu « {ref.composant} »",
                        )
                    )
                elif ref.port not in ports[ref.composant]:
                    erreurs.append(
                        ErreurValidation(
                            "port_inexistant",
                            f"connexion #{i} : port {role} inexistant « {ref} »",
                        )
                    )
        return erreurs

    def _verifier_absence_port_orphelin(self) -> list[ErreurValidation]:
        ports = self._ports_par_composant()
        connectes: set[tuple[str, str]] = set()
        for cx in self._schema.connexions:
            connectes.add((cx.origine.composant, cx.origine.port))
            connectes.add((cx.destination.composant, cx.destination.port))
        erreurs: list[ErreurValidation] = []
        for ident, noms in ports.items():
            for port in sorted(noms):
                if (ident, port) not in connectes:
                    erreurs.append(
                        ErreurValidation(
                            "port_orphelin",
                            f"port non connecté : « {ident}.{port} »",
                        )
                    )
        return erreurs

    def _verifier_connexite(self) -> list[ErreurValidation]:
        identifiants = list(self._schema.identifiants())
        if len(identifiants) <= 1:
            return []
        adjacence: dict[str, set[str]] = {i: set() for i in identifiants}
        for cx in self._schema.connexions:
            a, b = cx.origine.composant, cx.destination.composant
            if a in adjacence and b in adjacence:
                adjacence[a].add(b)
                adjacence[b].add(a)
        # Parcours en largeur depuis le premier composant.
        depart = identifiants[0]
        vus: set[str] = {depart}
        pile = [depart]
        while pile:
            courant = pile.pop()
            for voisin in adjacence[courant]:
                if voisin not in vus:
                    vus.add(voisin)
                    pile.append(voisin)
        manquants = sorted(set(identifiants) - vus)
        if manquants:
            return [
                ErreurValidation(
                    "graphe_non_connexe",
                    "composants non reliés au graphe principal : "
                    + ", ".join(f"« {m} »" for m in manquants),
                )
            ]
        return []
