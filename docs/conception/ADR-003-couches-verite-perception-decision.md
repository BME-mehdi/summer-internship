# ADR-003 — Séparation vérité / perception / décision

## Statut

`accepté`

## Contexte

Un simulateur de *dispositif* diffère d'un simple script de physique : la
machine ne connaît pas la réalité, elle connaît ce que ses capteurs lui
rapportent. Confondre les deux rend malhonnête toute mesure de latence d'alarme
et impossible toute étude de l'effet d'une dérive de capteur.

## Décision

Trois couches distinctes **DOIVENT** exister, avec des droits d'accès stricts :

| Couche | Contenu | Accès autorisé |
|---|---|---|
| **Vérité** (`reseau`, `gaz`, `composants`, `physio`) | pression réelle, CO₂ alvéolaire réel, volume réellement délivré | lue par la couche perception uniquement |
| **Perception** (`dispositif/capteurs`) | quantification CAN, bruit, dérive d'offset et de gain, retard de transport, temps de montée | lue par la couche décision |
| **Décision** (`dispositif/controle`, `moniteur`, `alarmes`, `modes`) | lois de commande, calculs affichés, logique d'alarme | **NE DOIT JAMAIS** accéder à la couche vérité |

Cette interdiction **DOIT** être vérifiée automatiquement par
`tests/test_architecture.py`, qui analyse l'AST des importations et échoue sur
toute flèche non autorisée (§ 5.2).

L'ordonnanceur (`dispositif/ordonnanceur`) est l'exception explicite : il pilote
le simulateur (couche vérité) car il orchestre l'avancée du temps, sans lire de
grandeur physique pour décider.

## Conséquences

* La latence d'alarme mesurée est honnête : elle inclut retard de transport,
  filtrage et latence de confirmation.
* L'effet d'une dérive de capteur devient quantifiable (double affichage
  vérité/mesuré).
* L'architecture est exécutable : une importation interdite casse la CI.

## Alternatives écartées

* **Accès direct des contrôleurs à la vérité** : rejeté — rend le simulateur
  optimiste et non représentatif d'un dispositif réel.
