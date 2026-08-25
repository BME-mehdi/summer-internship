# Model card — Poste de travail d'anesthésie virtuel

*Ce document est lu en premier par tout évaluateur, avec
`docs/credibilite/contexte-usage.md`. Il énonce le contexte d'usage, les plages
de validité, les simplifications connues, et le **niveau de preuve par
affirmation** selon l'échelle de crédibilité du § 5.19 (voir aussi
`docs/credibilite/plan-vv.md`).*

## 1. Identification

| Champ | Valeur |
|---|---|
| Nom | `respirateur-anesthesie` — simulateur logiciel de poste d'anesthésie |
| Machine de référence | Dräger Fabius GS (piston, découplage du gaz frais, compensation de compliance) — configurable en un seul fichier (`donnees/topologies/*.yaml`, Q1) |
| Nature | Simulateur **purement logiciel**, sans matériel ni données propriétaires |
| Unités internes | SI strict (Pa, m³, m³·s⁻¹, s, K, mol) — ADR-001 |
| Déterminisme | Par graine, préservé sous parallélisme — ADR-005, EX-VERIF-06 |

## 2. Usage prévu et hors périmètre

Usage prévu (cf. `contexte-usage.md`) : exploration de conception, vérification
d'algorithmes de commande, analyse de signatures de défaillance, enseignement.

Le simulateur **DOIT NE PAS** être présenté comme apte à prédire le comportement
d'un patient réel identifié, se substituer à un essai sur banc ou clinique,
justifier une décision clinique, ou appuyer un dossier de certification.

## 3. Plages de validité

| Grandeur | Plage validée | Hors plage |
|---|---|---|
| Compliance pulmonaire | `15 – 80 mL/cmH₂O` (EX-PERF-01) | extrapolation non garantie |
| Résistance des voies | `5 – 50 cmH₂O/L/s` (EX-PERF-01) | extrapolation non garantie |
| Débit de gaz frais | `0,5 – 6 L/min` (EX-PERF-05, études 04/05) | — |
| Pression aux voies | ≤ limite mécanique déclarée (EX-SEC-05) | jamais dépassée par conception |
| Cohorte virtuelle | 8 archétypes (nouveau-né → bronchospasme) | paramètres `a_verifier` (G11.5) |

## 4. Simplifications connues

Voir `docs/credibilite/limitations-physiques.md` pour la liste exhaustive. En
résumé : écoulement supposé laminaire (turbulence non modélisée), dynamique des
clapets simplifiée, effets thermiques partiels, condensation approchée, pas de
validation contre données propriétaires (Fabius, Q2).

## 5. Niveau de preuve par affirmation

Échelle (§ 5.19) : **N1** vérification du code · **N2** validation littérature ·
**N3** protocole normatif (conditionnel, Q3) · **N4** propriétés formelles ·
**N5** validité apparente (preuve la plus faible, jamais seule).

| Affirmation | Niveau | Artefact de preuve | Statut |
|---|---|---|---|
| Le solveur MNA reproduit les solutions analytiques de référence | N1 | `verification/analytique.py`, `tests/test_reseau.py` | vérifié |
| L'ordre de convergence observé du schéma est confirmé (MMS, Richardson, GCI) | N1 | `verification/vandv.py`, `etudes/etude_10_convergence.py`, `tests/test_vandv_convergence.py` | vérifié (p̂ = 1,00) |
| La conservation de matière par espèce tient sur le long terme | N1 | `verification/invariants.py`, `tests/test_gaz.py` | vérifié |
| Le débit patient affiché est signé (expiration négative) et le volume mesuré ne dérive pas | N1 | `respirateur/simulateur.py`, `tests/test_debit_signe.py` | vérifié |
| Le débit ≥ 1000 pas/s CPU sans écran (EX-PERF-03) | N1 | `docs/conception/journal-performance.md`, `etudes/etude_12_performance.py`, `tests/test_performance.py` | vérifié (circuit complet, ×2,6 au pire) |
| L'exactitude du volume courant est confrontée à des bancs publiés (E vs U_val) | N2 | `verification/validation_experimentale.py`, `etudes/etude_11_validation.py` | validé, réserve déclarée (le modèle sous-estime les pertes du banc) |
| La cinétique FA/FI suit le modèle d'Eger et l'effet du second gaz | N2 | `respirateur/physio/pharmaco.py`, `tests/test_chimie_m7.py` | validé littérature |
| Les pressions de vapeur saturante suivent Antoine (sévo/desflurane) | N2 | `respirateur/composants/vaporisateur.py`, `tests/test_chimie_m7.py` | validé littérature |
| La capacité de la chaux sodée et la dessiccation (CO / composé A) | N2 | `respirateur/composants/absorbeur.py`, `donnees/absorbants.yaml` | validé littérature |
| VT délivré à ± 10 % après le 3ᵉ cycle (EX-PERF-01) | N4 | `verification/exigences_stl.py`, `tests/test_stl_m9.py` | robustesse > 0 |
| Pression de crête ≤ P_max + 5 cmH₂O (EX-PERF-02) | N4 | `verification/exigences_stl.py` | robustesse > 0 |
| Sept relations métamorphiques du simulateur | N4 | `verification/metamorphique.py`, `tests/test_metamorphique_m9.py` | ≥ 1050 cas |
| Falsification adverse des exigences EX-PERF | N4 | `verification/falsification.py` | pire cas rapporté |
| Score de mutation du noyau | N4 | `verification/mutation.py`, `tests/test_mutation_m9.py` | 100 % sur unites/poumon/transport (38 mutants tués) |
| Propriétés P1–P4 de la machine à états | N4 | `verification/proprietes_modes.py` | exhaustif, démontré |
| Garde anti-hypoxique jamais violée, y compris sous falsification (EX-SEC-01) | N4 | `tests/test_commande_m10.py` | démontré |
| Bénéfice bas débit / contrôle end-tidal | N2+N4 | `etudes/etude_04_bas_debit.py`, `etudes/etude_05_end_tidal.py` | accord littérature |
| Classement de sensibilité (Sobol) des paramètres | N1+N4 | `verification/sensibilite.py`, `etudes/etude_09_sensibilite.py` | publié, 2 sorties |
| Conformité au protocole ISO 80601-2-13 | N3 | `donnees/validation.yaml`, `tests/test_protocole_iso.py` | **substitut déclaré** : grille publique MHRA alignée ISO (8/8 conformes) ; N3 normatif **inatteignable** sans achat des normes |
| Réalisme perçu par un expert | N5 | revue humaine | non sollicité — ne porte aucune conclusion seul |

## 6. Empreinte environnementale (M10)

Les équivalents CO₂ (M10.4) sont calculés à partir des potentiels de
réchauffement global (PRG100) déclarés et **cités** dans `donnees/agents.yaml`
(sévoflurane, desflurane, N₂O). Les coûts unitaires du liquide sont marqués
`a_verifier` (dépendants du marché).

## 7. Reproductibilité

`make verifier` (ruff + mypy strict + pytest) et `make etudes` régénèrent
l'intégralité des résultats depuis le dépôt. Le journal de reconstruction
(`docs/credibilite/journal-reconstruction.md`) documente une reconstruction
complète depuis un dépôt vierge.
