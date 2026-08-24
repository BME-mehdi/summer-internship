# ADR-002 — Résolution du circuit par analyse nodale modifiée (MNA)

## Statut

`accepté`

## Contexte

Le circuit respiratoire d'anesthésie est un réseau d'éléments (résistances,
compliances, sources de débit et de pression, valves) dont la topologie varie
d'une machine à l'autre (découplé/non découplé, adulte/pédiatrique, avec ou sans
ECH). Un code qui traiterait chaque configuration par des branchements logiques
deviendrait rapidement ingérable et non vérifiable, et la loi des nœuds de
Kirchhoff n'y serait satisfaite que par espoir.

## Décision

Le circuit **DOIT** être résolu comme un réseau par analyse nodale modifiée :

* inconnues = pressions aux nœuds (plus courants de branche pour les sources de
  pression) ;
* éléments = résistances, capacités, sources de débit et de pression, orifices ;
* formulation **creuse** (`scipy.sparse`) ;
* capacités discrétisées par **modèle compagnon d'Euler implicite** ;
* non-linéarités (orifices `ΔP = K₁Q + K₂Q|Q|`) traitées par **Newton-Raphson**.

Une valve fermée **DOIT** être représentée par une résistance de l'ordre de
`1e9 Pa·s·m⁻³`. Il **DOIT NE PAS** exister de branchement logique
(`if valve_fermee:`) modifiant la topologie du système à résoudre.

## Conséquences

* La topologie devient une **donnée** (ADR-004) : comparer découplé/non découplé
  ou ajouter un ECH est un changement de fichier, pas de code.
* La conservation (loi des nœuds) est satisfaite par construction.
* Le schéma implicite absorbe la raideur induite par les résistances de valve
  fermée (étude de raideur, porte G2.5).

## Alternatives écartées

* **Intégration explicite d'un système d'EDO câblé à la main** : rejetée —
  instable sur la raideur des valves, non généralisable à la topologie-donnée.
* **Solveur dense** : rejeté — coût mémoire/CPU inutile, le réseau est creux.
