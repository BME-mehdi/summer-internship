# ADR-001 — Unités internes strictement SI

## Statut

`accepté`

## Contexte

Cette classe de modèles (pneumatique + chimie molaire de l'absorbeur) mêle des
grandeurs dont les unités cliniques usuelles diffèrent de plusieurs ordres de
grandeur : `cmH₂O` contre `Pa`, `mL` contre `L` contre `m³`, `L·min⁻¹` contre
`m³·s⁻¹`. La confusion d'unités est la première cause de résultats faux mais
plausibles : un facteur 1000 sur un volume ne fait pas planter le programme, il
produit une courbe crédible et fausse.

## Décision

Le noyau **DOIT** manipuler exclusivement des unités SI :

| Grandeur | Unité SI |
|---|---|
| pression | `Pa` |
| volume | `m³` |
| débit | `m³·s⁻¹` |
| temps | `s` |
| température | `K` |
| quantité de matière | `mol` |
| masse | `kg` |
| énergie | `J` |

La conversion vers les unités cliniques (`cmH₂O`, `mL`, `L·min⁻¹`, `%`, `°C`,
`mmHg`) **DOIT** se produire uniquement aux frontières d'affichage et d'export.

Le module `respirateur/unites.py` **DOIT** détenir l'ensemble des facteurs de
conversion. Aucun autre module **NE DOIT** coder en dur un facteur de conversion.

## Conséquences

* Toute équation physique du noyau est dimensionnellement homogène en SI.
* Les frontières IHM/export deviennent les seuls lieux de conversion, donc les
  seuls points à auditer pour une erreur d'unité.
* Le test `tests/test_unites.py` verrouille les facteurs par non-régression
  (`1 cmH₂O = 98,0665 Pa`) et par aller-retour.

## Alternatives écartées

* **Unités cliniques internes** : rejetée — chimie molaire non homogène, risque
  d'erreur maximal.
* **Bibliothèque d'unités typées (`pint`)** : rejetée à ce stade — surcoût de
  performance à 1 kHz et dépendance supplémentaire ; la discipline SI + module
  unique de conversion suffit.
