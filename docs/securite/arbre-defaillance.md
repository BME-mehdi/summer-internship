# Arbre de défaillance — Événement redouté : délivrance d'un mélange hypoxique

**Fault Tree Analysis (FTA). Phase M8.6. Événement sommet : L-1 (hypoxie).**

> L'événement redouté est **« le patient reçoit un mélange gazeux dont la FiO₂
> est inférieure au seuil hypoxique »**. L'arbre décompose cet événement en
> combinaisons de causes élémentaires reliées par des portes logiques.
> Convention : **OU** = une seule cause suffit ; **ET** = toutes les causes
> requises simultanément.

## Structure de l'arbre

```
                 ┌─────────────────────────────────────────┐
                 │  ÉR : FiO2 délivrée < seuil hypoxique     │
                 └────────────────────┬──────────────────────┘
                                      │  OU
        ┌─────────────────────────────┼─────────────────────────────┐
        │                             │                             │
 ┌──────┴───────┐            ┌────────┴─────────┐          ┌────────┴────────┐
 │ E1 : Apport   │            │ E2 : Excès de     │          │ E3 : Hypoxie non │
 │ d'O2 insuffis.│            │ diluant (N2O)     │          │ détectée à temps │
 └──────┬───────┘            └────────┬─────────┘          └────────┬────────┘
        │  OU                          │  ET                         │  ET
   ┌────┴────┐                ┌────────┴────────┐          ┌─────────┴─────────┐
   │         │                │                 │          │                   │
┌──┴──┐  ┌───┴───┐       ┌────┴────┐      ┌─────┴────┐  ┌───┴────┐        ┌─────┴─────┐
│B1   │  │B2     │       │B3       │      │B4        │  │B5      │        │B6         │
│Panne│  │Débit- │       │N2O      │      │Absence   │  │Cellule │        │Alarme     │
│source│ │mètre O2│      │maintenu │      │verrou.   │  │O2 en   │        │FiO2       │
│O2   │  │bloqué  │       │élevé    │      │hypoxique │  │dérive  │        │inhibée/   │
│     │  │bas     │       │         │      │          │  │(non    │        │ignorée    │
│     │  │        │       │         │      │          │  │étalon.)│        │           │
└─────┘  └────────┘       └─────────┘      └──────────┘  └────────┘        └───────────┘
```

## Événements de base et rattachement au modèle

| Code | Événement de base | Défaut injectable / mécanisme | Type |
|---|---|---|---|
| B1 | Panne d'alimentation en O₂ | `panne_o2` (STPA-09) | défaillance matérielle |
| B2 | Débitmètre O₂ bloqué en position basse | variation paramètre `debit_consigne` | défaillance matérielle |
| B3 | Débit de N₂O maintenu élevé | consigne opérateur / UCA-1 | erreur de commande |
| B4 | Absence ou inhibition du verrouillage hypoxique | choix de conception / mode dégradé | défaut de conception |
| B5 | Cellule O₂ en dérive (mesure surestimée) | `derive_capteur` (STPA-10) | défaillance latente |
| B6 | Alarme FiO₂ inhibée ou ignorée | silence prolongé (`SILENCE_MAX`) / facteur humain | facteur organisationnel |

## Coupes minimales (chemins critiques)

Une **coupe minimale** est un ensemble minimal d'événements de base dont
l'occurrence simultanée provoque l'événement redouté.

- **CM-1 = {B1}** (via E1) — la seule panne d'O₂ suffit **si** le verrouillage
  hypoxique est absent ; sinon, elle est stoppée. La robustesse dépend donc de B4.
- **CM-2 = {B2}** (via E1) — idem, débitmètre bloqué bas.
- **CM-3 = {B3, B4}** (via E2) — excès de N₂O **et** verrouillage absent.
- **CM-4 = {B5, B6}** (via E3) — dérive de cellule O₂ **et** alarme inhibée :
  hypoxie réelle, non mesurée, non annoncée. **C'est la coupe la plus
  dangereuse** car aucune barrière technique active ne subsiste.

## Barrières et hiérarchie de maîtrise

| Barrière | Événements couverts | Type | Limite |
|---|---|---|---|
| Verrouillage hypoxique O₂/N₂O | B3 (empêche E2) | prévention | inopérant si B4 |
| Cellule O₂ + alarme FiO₂ basse | E1, E2 (détection) | détection | inopérante si B5 **et** B6 |
| Redondance/étalonnage de la cellule | B5 | prévention (latent) | procédurale |
| Limitation du silence d'alarme (`SILENCE_MAX = 120 s`) | B6 | atténuation | ne couvre pas l'inhibition physique |

## Enseignement

L'arbre confirme le résultat de la STPA : la coupe minimale **CM-4 = {B5, B6}**
n'implique **aucune** défaillance d'un composant pneumatique. Elle naît d'une
mesure fausse acceptée par une chaîne de décision correcte, alarme rendue
silencieuse. Cette coupe justifie le traitement de la **dérive de capteur** comme
risque de premier ordre (AMDEC C = 60) et la surveillance de l'écart
vérité/mesuré offerte par l'architecture à trois couches (ADR-003).
