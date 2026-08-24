# ADR-005 — Déterminisme et reproductibilité

## Statut

`accepté`

## Contexte

Une conclusion d'ingénierie tirée d'une simulation n'a de valeur que si elle est
reproductible. Toute dépendance à l'horloge murale, au nombre de fils BLAS ou à
une version flottante d'une bibliothèque brise la reproductibilité.

## Décision

* Le noyau **DOIT NE PAS** lire d'horloge murale ni appeler `sleep`. L'IHM
  demande au noyau d'avancer ; le noyau n'attend jamais.
* Chaque scénario **DOIT** porter une graine aléatoire explicite.
* Les traces de référence (*golden traces*) **DOIVENT** être produites avec les
  bibliothèques BLAS contraintes à un seul fil d'exécution.
* Chaque fichier de sortie **DOIT** porter dans ses métadonnées : le SHA git du
  dépôt, le hachage du fichier de topologie, le hachage du scénario, la version
  des dépendances.
* Les versions de dépendances **DOIVENT** être épinglées exactement dans
  `pyproject.toml` (aucune contrainte ouverte).

## Conséquences

* Double exécution ⇒ trace identique (porte G11.4, vérifiée par comparaison).
* Le voyage temporel (défilement arrière, G6.4) restitue exactement l'état.
* La reconstruction depuis un dépôt vierge régénère les résultats (G12.3).

## Alternatives écartées

* **Graines implicites / temps système** : rejeté — reproductibilité perdue.
