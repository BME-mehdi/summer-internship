# Cahier des charges — Poste de travail d'anesthésie virtuel

**Version 1.0 — français, exigences numérotées.**

Ce document est normatif. Chaque exigence porte un identifiant, un énoncé, une
méthode de vérification et une phase propriétaire (§ 6 du plan). Les exigences de
performance sont rédigées sous une forme directement transposable en logique
temporelle de signaux (STL).

---

## 1. Contexte d'usage

Le simulateur reproduit le comportement pneumatique, gazeux et de commande d'un
respirateur d'anesthésie à circuit fermé/semi-fermé (référence : Dräger Fabius
GS, hypothèse de travail). Il est **logiciel pur**, sans boucle matérielle.

Quatre usages, et uniquement ceux-ci (§ 1.2 du plan) :

1. exploration de conception d'architectures pneumatiques ;
2. vérification d'algorithmes de commande (volume, pression, concentration) ;
3. analyse de signatures de défaillance (forme d'onde, alarme, latence) ;
4. enseignement (rendre observable l'inobservable).

## 2. Périmètre

Sont modélisés : le réseau pneumatique (MNA), le transport des six espèces
gazeuses, le piston et les modes ventilatoires, la couche de perception
(capteurs), le monitorage, les alarmes, le vaporisateur, la chimie de
l'absorbeur, la pharmacocinétique, les défauts et l'analyse de sûreté.

## 3. Hors périmètre (déclaration explicite)

Le simulateur **DOIT NE PAS** être présenté comme apte à : prédire un patient
réel identifié ; se substituer à un essai sur banc, clinique ou de conformité ;
justifier une décision clinique, un réglage thérapeutique ou une posologie ;
appuyer un dossier de certification. (§ 1.3 du plan.)

## 4. Exigences fonctionnelles

| ID | Énoncé | Vérification | Phase |
|---|---|---|---|
| EX-FONC-01 | Le noyau DOIT résoudre le circuit par analyse nodale modifiée creuse, la topologie étant une donnée. | test unitaire, revue | M2 |
| EX-FONC-02 | Le noyau DOIT transporter six espèces `[O2, CO2, N2O, N2, H2O, AGENT]` par flux amont, avec conservation de matière. | test unitaire, invariant | M3 |
| EX-FONC-03 | Le dispositif DOIT fournir les modes VC, VPC, PEEP et MAN/SPONT selon la machine à états § 5.11. | énumération exhaustive | M4, M9 |
| EX-FONC-04 | Toute grandeur affichée DOIT être calculée à partir des signaux perçus, jamais de la vérité. | test d'architecture | M0, M5 |
| EX-FONC-05 | Le synoptique DOIT être généré depuis la topologie, sans élément graphique en dur. | test, revue | M6 |
| EX-FONC-06 | Tout défaut du catalogue DOIT être injectable avec un instant de vérité enregistré. | test unitaire | M8 |
| EX-FONC-07 | Toute valeur affichée DOIT être auditable jusqu'à l'équation qui l'a produite. | test, revue | M6 |

## 5. Exigences de performance

Rédigées quantitativement, avec plages de validité explicites (§ 3, plan).

| ID | Énoncé | Vérification | Phase |
|---|---|---|---|
| EX-PERF-01 | Pour tout `t` postérieur au 3ᵉ cycle, `|VT_délivré(t) − VT_consigne| ≤ 0,10 · VT_consigne`, pour toute compliance dans `[15, 80] mL/cmH₂O` et toute résistance dans `[5, 50] cmH₂O/L/s`. | STL, falsification | M4, M9 |
| EX-PERF-02 | En régime établi, la pression de crête ne DOIT jamais dépasser `P_max_consigne + 5 cmH₂O`. | STL | M4 |
| EX-PERF-03 | Le solveur DOIT soutenir au moins `1000` pas de 1 ms par seconde de temps CPU en exécution sans écran sur le cas de référence. | mesure, journal | M2 |
| EX-PERF-04 | La latence de détection d'un débranchement DOIT avoir une médiane `≤ 500 ms` sur 1000 répétitions. | STL, distribution | M8 |
| EX-PERF-05 | En topologie découplée, une variation du débit de gaz frais dans `[0,5, 6] L/min` DOIT modifier `VT_délivré` de moins de `5 %`. | relation métamorphique | M9 |

## 6. Exigences de sécurité

| ID | Énoncé | Vérification | Phase |
|---|---|---|---|
| EX-SEC-01 | La garde anti-hypoxique DOIT garantir `FiO₂ ≥ 0,21` en toute circonstance de commande, y compris sous falsification adverse. | STL, falsification | M7, M10 |
| EX-SEC-02 | Toute transition vers `SecuriteRepli` DOIT être précédée d'une alarme de priorité haute (propriété P2). | énumération exhaustive | M9 |
| EX-SEC-03 | La logique d'alarme DOIT NE PAS présenter d'inversion de priorité (invariant A1). | énumération exhaustive | M5, M9 |
| EX-SEC-04 | Aucune alarme silencieuse ne DOIT rester silencieuse indéfiniment (invariant A2, silence ≤ 120 s). | énumération exhaustive | M5 |
| EX-SEC-05 | La pression aux voies aériennes ne DOIT jamais dépasser la limite mécanique de sécurité déclarée. | STL | M4 |

## 7. Exigences de vérifiabilité

| ID | Énoncé | Vérification | Phase |
|---|---|---|---|
| EX-VERIF-01 | Toute valeur physique du noyau DOIT figurer dans `references.yaml` avec source et statut. | test, schéma | M0 |
| EX-VERIF-02 | Toute trace exportée DOIT porter SHA git, hachages de topologie/scénario et versions de dépendances. | test | M5 |
| EX-VERIF-03 | Le solveur DOIT reproduire les solutions analytiques de référence dans une tolérance déclarée. | analytique | M2 |
| EX-VERIF-04 | La conservation par espèce DOIT tenir sur `10⁶` pas dans le seuil déclaré. | invariant | M3 |
| EX-VERIF-05 | Chaque exigence EX-PERF DOIT posséder une valeur de robustesse STL et un résultat de falsification. | STL, CMA-ES | M9 |
| EX-VERIF-06 | Le déterminisme par graine DOIT être préservé sous exécution parallèle. | double exécution | M11 |
| EX-VERIF-07 | Toute figure du rapport DOIT être produite par un script versionné. | revue | M12 |

## 8. Annexe normative — schéma de topologie

Le schéma normatif est `topologies/schema_topologie.json` (ADR-004). Il définit
les composants (identifiant, type, paramètres SI, ports, position graphique,
couche d'affichage), les connexions (port origine, port destination, volume
mort) et les métadonnées (nom machine, version, auteur, date). Les contraintes
sémantiques (unicité des identifiants, existence des ports, absence de port
orphelin, connexité) sont vérifiées par `respirateur/topologie/validateur.py`.
