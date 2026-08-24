# ADR-008 — Cadences fixes et ordonnanceur multi-tâches

## Statut

`accepté`

## Contexte

Un dispositif médical réel exécute plusieurs tâches à des cadences distinctes.
Simuler tout à une cadence unique masquerait des phénomènes réels : gigue
d'ordonnancement, latence de la logique d'alarme, aliasing du monitorage.

## Décision

Le dispositif simulé **DOIT** exécuter ses tâches à cadences fixes distinctes :

| Tâche | Cadence |
|---|---|
| commande | `1 kHz` |
| monitorage | `100 Hz` |
| logique d'alarme | `8 Hz` |
| affichage | `60 Hz` |

* La gigue d'ordonnancement **DOIT** être mesurée et exposée (porte G5.5).
* Un chien de garde (*watchdog*) **DOIT** être simulé.
* Le pas de simulation physique de référence est `1 ms` (1 kHz), sous-découpé au
  besoin (pas adaptatif, CFL).

## Conséquences

* La latence d'alarme mesurée intègre la cadence d'évaluation à 8 Hz.
* Le monitorage à 100 Hz peut manquer des transitoires rapides — phénomène
  volontairement observable.

## Alternatives écartées

* **Cadence unique** : rejetée — non représentative d'un dispositif réel,
  masque gigue et latence.
