# Contexte d'usage (*context of use*)

Ce document reprend et fige les § 1.2 à 1.5 du plan d'implémentation. Il est
lu en premier par tout évaluateur, avec la *model card* (§ M12).

## Question d'intérêt

Dans un système à circuit fermé/semi-fermé d'anesthésie, comment l'architecture
pneumatique (découplage du gaz frais, compensation de compliance), la loi de
commande du ventilateur et le débit de gaz frais déterminent-ils conjointement
le volume courant réellement délivré, la cinétique de l'agent halogéné et la
détectabilité des défaillances ?

## Usages prévus

1. **Exploration de conception** — comparer des architectures pneumatiques et
   quantifier leurs écarts.
2. **Vérification d'algorithmes de commande** — évaluer des lois de contrôle en
   volume, en pression et en concentration expirée.
3. **Analyse de signatures de défaillance** — caractériser forme d'onde, alarme
   déclenchée et latence de détection de chaque défaut injecté.
4. **Enseignement** — rendre observable ce qu'aucun capteur physique ne mesure.

## Hors périmètre (déclaration explicite)

Le simulateur **DOIT NE PAS** être présenté comme apte à :

- prédire le comportement d'un patient réel identifié ;
- se substituer à un essai sur banc, à un essai clinique ou à une évaluation de
  conformité ;
- justifier une décision clinique, un réglage thérapeutique ou une posologie ;
- appuyer un dossier de certification d'un dispositif médical.

## Risque de modèle (ASME V&V 40)

Selon la grille ASME V&V 40 (influence du modèle × conséquence de la décision),
le risque de modèle est qualifié de **faible à modéré** : aucune décision
clinique ne repose sur le modèle, mais des conclusions d'ingénierie en
découlent. Le niveau de preuve exigé est calibré en conséquence : vérification
numérique rigoureuse obligatoire, validation contre données publiées obligatoire,
validation contre données propriétaires non exigible.

## Justification de la démarche sans matériel

| Capacité | Exploitation obligatoire |
|---|---|
| **Observabilité totale** (mesurer là où aucun capteur ne tient) | Phases M6, M8 |
| **Répétabilité parfaite** (rejouer un défaut 1000 fois → distribution de latence) | Phases M8, M11 |
| **Exploration sûre d'états dangereux** (hypoxie, chaux desséchée, débranchement) | Phase M8 |
