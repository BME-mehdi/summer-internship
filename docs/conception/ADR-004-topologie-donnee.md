# ADR-004 — La topologie est une donnée, jamais du code

## Statut

`accepté`

## Contexte

Un schéma de machine dessiné à la main dans un outil externe dérive
silencieusement du modèle simulé : les deux finissent par se contredire, et le
schéma devient un mensonge dans le rapport.

## Décision

Toute caractéristique de la machine descriptible comme donnée **DOIT** résider
dans `topologies/*.yaml`, conforme à `topologies/schema_topologie.json`.

Le fichier de topologie **DOIT** servir **simultanément** à :

1. construire la simulation (graphe de composants → réseau MNA) ;
2. dessiner le synoptique (positions graphiques, couches d'affichage).

Il **DOIT NE PAS** exister de schéma dessiné à la main dans un outil externe, ni
d'élément graphique positionné en dur dans le code de l'IHM.

## Conséquences

* Variante `fabius_sans_decouplage.yaml` obtenue par différence minimale, sans
  une ligne de code (test décisif, porte G1.4).
* Basculer sur `circuit_pediatrique.yaml` redessine le synoptique sans code
  (porte G6.1).
* La divergence schéma/modèle devient structurellement impossible (risque R8).

## Alternatives écartées

* **Topologie codée en Python** : rejetée — non déclarative, non diffable par un
  non-programmeur, réintroduit la dérive schéma/modèle.
