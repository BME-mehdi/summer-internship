# ADR-007 — Nommage francophone du code

## Statut

`accepté`

## Contexte

Les livrables (code, commentaires, documentation, IHM) sont en français. Un
mélange incohérent français/anglais nuit à la lisibilité et à la relecture par
le commanditaire.

## Décision

Les identifiants (modules, classes, méthodes, variables métier) **DOIVENT** être
en français.

Les symboles mathématiques conventionnels **DOIVENT** être conservés tels
quels : `dt`, `P`, `Q`, `V`, `C`, `R`, `T`, `n`.

Les interfaces de bibliothèques tierces (numpy, scipy, Qt…) restent dans leur
langue d'origine.

Si cette convention dégrade **mesurablement** la lisibilité, l'implémenteur
**DOIT** le signaler explicitement (dans une note ou un ADR de révision) plutôt
que de changer silencieusement de convention (risque R6).

## Conséquences

* Cohérence linguistique de bout en bout.
* Frontière nette avec les API tierces, qui restent reconnaissables.

## Alternatives écartées

* **Code anglophone** : rejeté — contradiction avec la langue des livrables.
