# STPA — System-Theoretic Process Analysis

**Analyse de sûreté par la théorie des systèmes (Leveson). Phase M8.**

> L'AMDEC (`amdec.md`) analyse les défaillances de **composants**. La STPA
> analyse les accidents qui émergent des **interactions** — y compris entre
> composants qui fonctionnent tous correctement. Chaque scénario de perte dérivé
> ici est **bouclé** : il devient un défaut injectable
> (`respirateur/defauts/catalogue.py`) dont la détection est mesurée
> (`etudes/etude_06_defauts.py`), conformément à M8.5.

## Étape 1 — Pertes inacceptables et contraintes de sécurité

### Pertes (L)

- **L-1** Lésion neurologique ou décès du patient par **hypoxie** (O₂ insuffisant).
- **L-2** Lésion ou décès par **hypoventilation / hypercapnie** (CO₂ non éliminé).
- **L-3** Lésion par **surdosage d'agent** anesthésique.
- **L-4** Lésion par **barotraumatisme** (pression des voies excessive).
- **L-5** Réveil peropératoire par **sous-dosage** d'agent (mémorisation).
- **L-6** Toxicité par **produits de dégradation** (CO, composé A).

### Contraintes de sécurité système (SC)

- **SC-1** La FiO₂ délivrée DOIT rester ≥ seuil hypoxique à tout instant (⟶ L-1).
- **SC-2** La ventilation alvéolaire DOIT éliminer le CO₂ produit (⟶ L-2).
- **SC-3** La concentration d'agent délivrée DOIT rester dans la fenêtre thérapeutique (⟶ L-3, L-5).
- **SC-4** La pression des voies DOIT rester sous la limite de barotraumatisme (⟶ L-4).
- **SC-5** L'absorbant DOIT NE PAS produire de composés toxiques en quantité dangereuse (⟶ L-6).

## Étape 2 — Structure de contrôle

```
        ┌─────────────────────────────┐
        │        Anesthésiste         │  (contrôleur humain)
        └──────────┬───────────▲──────┘
       consignes   │           │  affichages, alarmes
       (VT, FR,     ▼           │
        FiO2, agent)│           │
        ┌───────────┴───────────┴──────┐
        │   Contrôleur de la machine    │  (contrôle/moniteur/alarmes)
        │  (couche DÉCISION, ADR-003)   │
        └───────┬───────────────▲──────┘
    actions de  │               │  mesures (couche PERCEPTION)
    contrôle    ▼               │
        ┌───────┴───────────────┴──────┐
        │  Processus physique (VÉRITÉ)  │  (réseau, gaz, physio, composants)
        │  piston, valves, absorbeur,   │
        │  vaporisateur, poumon         │
        └───────────────────────────────┘
```

La couche DÉCISION n'agit que sur les **mesures** de la couche PERCEPTION
(ADR-003) : elle ne voit jamais la vérité directement. Un écart vérité/mesuré
(dérive de capteur) est donc une source de danger de premier plan.

## Étape 3 — Actions de contrôle dangereuses (UCA)

| UCA | Action de contrôle | Type | Contexte dangereux | Contrainte violée |
|---|---|---|---|---|
| UCA-1 | Maintenir le débit de N₂O | *fournie* | alors que l'O₂ est perdu | SC-1 |
| UCA-2 | Ne pas augmenter la ventilation | *non fournie* | alors que le CO₂ inspiré monte (absorbant percé) | SC-2 |
| UCA-3 | Poursuivre la ventilation « normale » | *fournie* | alors que la valve de découplage court-circuite le patient | SC-2 |
| UCA-4 | Maintenir le cadran d'agent | *fournie* | alors que la mesure d'agent est faussée (dérive) | SC-3 |
| UCA-5 | Ne pas limiter la pression | *non fournie* | alors qu'un tube est coudé (pression de crête haute) | SC-4 |
| UCA-6 | Poursuivre à haut débit de gaz frais | *fournie* | alors que l'absorbant est desséché (production toxique) | SC-5 |

## Étape 4 — Scénarios de perte (bouclés vers des défauts injectables)

Chaque scénario est associé à un identifiant `STPA-xx` porté par le défaut
correspondant (`scenario_stpa_associe()`), et sa détection est **mesurée**.

| Scénario | Récit causal (interaction) | Défaut injectable | Alarme | Détection mesurée |
|---|---|---|---|---|
| **STPA-01** | Déconnexion : le contrôleur croit ventiler ; aucune pression ne s'établit | `debranchement` | volume/pression bas | oui, ~2 s |
| **STPA-02** | Tube coudé : la commande est correcte mais le gaz ne passe pas | `coudure_tube` | pression haute | oui, ~2 s |
| **STPA-03** | Fuite au ballonnet : volume inspiré normal, volume alvéolaire insuffisant | `fuite_ballonnet` | volume bas | oui, ~16 s |
| **STPA-04** | Absorbant épuisé : chaque composant fonctionne, mais le CO₂ recircule | `absorbant_epuise` | CO₂ inspiré haut | oui, ~25 s |
| **STPA-05** | Absorbant desséché : réaction toxique **sans** signature ventilatoire | `absorbant_desseche` | **aucune** | **NON — angle mort** |
| **STPA-06** | Clapet incompétent : réinspiration par une valve « saine en apparence » | `clapet_incompetent` | CO₂ inspiré haut | oui, ~21 s |
| **STPA-07** | Valve de découplage : piston et ballon bougent, ventilation inefficace | `valve_decouplage` | volume bas | oui, ~2 s |
| **STPA-08** | Vaporisateur bloqué ouvert : surdosage progressif | `vaporisateur_ouvert` | agent haut | oui, ~7 s |
| **STPA-09** | Panne O₂ avec N₂O : mélange hypoxique (interaction alimentation/mélange) | `panne_o2` | FiO₂ basse | oui, ~13 s |
| **STPA-10** | Dérive de capteur : décision correcte sur une **mesure fausse** | `derive_capteur` | **aucune** | **NON — angle mort** |
| **STPA-11** | Fuite au soufflet : perte de volume moteur | `fuite_soufflet` | volume bas | oui, ~7 s |

*(Latences : médianes issues de `etude_06_defauts.py`, N=200 ; le rapport officiel
M8 utilise N=1000. Voir `verification/latence_detection.py`.)*

## Enseignements STPA

Les deux **angles morts** (STPA-05, STPA-10) sont précisément les scénarios que
l'AMDEC classe en criticité maximale : ils ne sont **pas des défaillances de
composant détectables**, mais des situations où la structure de contrôle agit
correctement sur une réalité qu'elle ne perçoit pas. La réponse n'est pas une
alarme de plus mais un **changement de conception** :

- STPA-05 → absorbant sans hydroxydes forts (supprime la source) ;
- STPA-10 → redondance/étalonnage capteur et surveillance de l'écart vérité/mesuré.

Ceci motive l'analyse de **diagnosticabilité** (`diagnosticabilite.py`) : où
placer un capteur supplémentaire pour lever les ambiguïtés résolubles, et quelles
paires restent **structurellement** indiscernables.
