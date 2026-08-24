# ADR-006 — Transport des espèces par volumes finis amont

## Statut

`accepté`

## Contexte

Le circuit fermé d'anesthésie fait recirculer les gaz. Il faut suivre six
espèces à travers un réseau de volumes. Un schéma numérique inadéquat produirait
des concentrations négatives ou un capnogramme carré non physique.

## Décision

Après résolution des débits par le solveur réseau, les espèces **DOIVENT** être
advectées par **flux amont** (*upwind*) entre volumes supposés parfaitement
mélangés, avec sous-pas respectant la **condition CFL** calculée à partir des
débits résolus.

L'espace mort **DOIT** être modélisé comme une **chaîne de petits volumes en
série** ; le nombre de volumes est un paramètre de topologie, jamais une
constante de code. C'est cette chaîne qui produit une forme de capnogramme
réaliste (phases espace mort / montée / plateau) plutôt qu'un signal carré.

## Conséquences

* Positivité des moles garantie sous CFL (invariant peu coûteux, permanent).
* Capnogramme aux phases attendues (porte G3.5).
* Conservation par espèce vérifiable (résidu `entrée − sortie − accumulation`).

## Alternatives écartées

* **Schéma centré** : rejeté — oscille et produit des concentrations négatives.
* **Volume unique par compartiment sans chaîne** : rejeté — capnogramme carré.
