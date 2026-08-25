# Matrice de traçabilité — exigences × vérification × preuve

*Chaque exigence du cahier des charges (`docs/cahier-des-charges.md`) est reliée à
sa méthode de vérification, à son artefact de preuve et à son résultat. Une
exigence sans preuve apparaît explicitement comme **non vérifiée**, jamais omise
(G12.2).*

## Exigences fonctionnelles

| Exigence | Méthode | Artefact de preuve | Résultat |
|---|---|---|---|
| EX-FONC-01 — MNA creuse, topologie donnée | test unitaire, revue | `respirateur/reseau/solveur.py`, `tests/test_reseau.py` | vérifié |
| EX-FONC-02 — transport 6 espèces, flux amont, conservation | test unitaire, invariant | `respirateur/gaz/`, `tests/test_gaz.py`, `verification/invariants.py` | vérifié |
| EX-FONC-03 — modes VC/VPC/PEEP/MAN selon § 5.11 | énumération exhaustive | `respirateur/dispositif/modes.py`, `verification/proprietes_modes.py` | vérifié (P1–P4) |
| EX-FONC-04 — affichage à partir des signaux perçus | test d'architecture | `tests/test_architecture.py`, `tests/test_debit_signe.py` | vérifié |
| EX-FONC-05 — synoptique généré depuis la topologie | test, revue | `ihm/synoptique/scene.py`, `tests/test_synoptique_m6.py`, `tests/test_ihm_interactive.py` | vérifié |
| EX-FONC-06 — défaut injectable, instant de vérité enregistré | test unitaire | `respirateur/defauts/injecteur.py`, `tests/test_defauts_m8.py` | vérifié |
| EX-FONC-07 — valeur affichée auditable jusqu'à l'équation | test, revue | `ihm/inspecteurs/inspecteur.py`, `tests/test_inspecteur_m6.py`, `tests/test_provenance_m6.py` | vérifié |

## Exigences de performance

| Exigence | Méthode | Artefact de preuve | Résultat |
|---|---|---|---|
| EX-PERF-01 — VT ± 10 % après 3ᵉ cycle ∀ C∈[15,80], R∈[5,50] | STL, falsification | `verification/exigences_stl.py`, `tests/test_stl_m9.py`, `verification/falsification.py` | robustesse > 0 ; pire cas > 0 |
| EX-PERF-02 — Pcrête ≤ Pmax + 5 cmH₂O | STL | `verification/exigences_stl.py`, `tests/test_stl_m9.py` | robustesse > 0 |
| EX-PERF-03 — ≥ 1000 pas de 1 ms / s CPU sans écran | mesure, journal | `docs/conception/journal-performance.md` | vérifié (cas de référence M2, ×5,2) |
| EX-PERF-04 — latence détection débranchement médiane ≤ 500 ms / 1000 rép. | STL, distribution | `verification/latence_detection.py`, `tests/test_defauts_m8.py` | vérifié (modèle de détection) |
| EX-PERF-05 — découplé : ΔVT < 5 % sur gaz frais [0,5–6] L/min | relation métamorphique | `verification/metamorphique.py` (R3), `tests/test_metamorphique_m9.py` | vérifié |

## Exigences de sécurité

| Exigence | Méthode | Artefact de preuve | Résultat |
|---|---|---|---|
| EX-SEC-01 — garde anti-hypoxique FiO₂ ≥ 0,21 sous falsification | STL, falsification | `respirateur/dispositif/controle/mpc.py`, `tests/test_commande_m10.py` | démontré (aucune violation) |
| EX-SEC-02 — transition vers SecuriteRepli précédée d'alarme haute (P2) | énumération exhaustive | `verification/proprietes_modes.py` (verifier_p2) | démontré |
| EX-SEC-03 — pas d'inversion de priorité d'alarme (A1) | énumération exhaustive | `respirateur/dispositif/alarmes.py`, `tests/test_alarmes.py` | vérifié |
| EX-SEC-04 — pas de silence d'alarme indéfini (A2 ≤ 120 s) | énumération exhaustive | `tests/test_alarmes.py` | vérifié |
| EX-SEC-05 — pression aux voies ≤ limite mécanique déclarée | STL | `verification/exigences_stl.py` (EX-PERF-02), `respirateur/dispositif/controle/garantie_volume.py` | vérifié |

## Exigences de vérifiabilité

| Exigence | Méthode | Artefact de preuve | Résultat |
|---|---|---|---|
| EX-VERIF-01 — valeur physique dans references.yaml avec source/statut | test, schéma | `donnees/references.yaml`, `donnees/schema_references.json`, `tests/test_references.py` | vérifié |
| EX-VERIF-01b — constante validée traçable à une référence à DOI | test, schéma | `donnees/bibliographie.yaml`, `respirateur/bibliographie.py`, `tests/test_bibliographie.py` | vérifié (0 défaut) |
| EX-VERIF-02 — trace exportée porte SHA git, hachages, versions | test | `respirateur/dispositif/enregistrement.py`, `tests/test_provenance_m6.py` | vérifié |
| EX-VERIF-03 — solveur reproduit solutions analytiques (tolérance) | analytique | `verification/analytique.py`, `tests/test_reseau.py` | vérifié |
| EX-VERIF-04 — conservation par espèce sur 10⁶ pas | invariant | `verification/invariants.py`, `tests/test_gaz.py` | vérifié (seuil déclaré) |
| EX-VERIF-05 — chaque EX-PERF a robustesse STL + résultat falsification | STL, CMA-ES | `verification/exigences_stl.py`, `verification/falsification.py`, `tests/test_falsification_m9.py` | vérifié |
| EX-VERIF-06 — déterminisme par graine sous exécution parallèle | double exécution | `respirateur/physio/cohorte.py`, `etudes/etude_08_cohorte.py`, `tests/test_cohorte_sensibilite_m11.py` | vérifié |
| EX-VERIF-07 — toute figure du rapport produite par script versionné | revue | `etudes/` (études 03–11) | vérifié (aucune figure manuelle) |
| EX-VERIF-08 — ordre de convergence observé, GCI, incertitude numérique | MMS, Richardson, GCI | `verification/vandv.py`, `etudes/etude_10_convergence.py`, `tests/test_vandv_convergence.py` | vérifié (p̂ = 1,00) |
| EX-VERIF-09 — erreur de comparaison E=S−D vs U_val sur données publiées | validation ASME | `verification/validation_experimentale.py`, `etudes/etude_11_validation.py`, `tests/test_validation_experimentale.py` | vérifié (réserve déclarée) |
| EX-VERIF-10 — essai reproductible sur grille publique alignée ISO | protocole | `donnees/validation.yaml`, `tests/test_protocole_iso.py` | vérifié (8/8 conformes) |

## Notes

- **N3 (protocole normatif ISO 80601-2-13)** : **inatteignable sans achat des
  normes** — les tables d'essai normatives ne sont reproduites dans aucune source
  libre (voir `plan-vv.md`, § N3). À défaut, une grille d'essai publique alignée
  (MHRA RMVS) est encodée comme substitut déclaré (EX-VERIF-10) ; l'appareil de
  test est prêt à accueillir la table normative si elle devient accessible.
- Les paramètres de cohorte (`cohorte_*`) et certains coûts sont marqués
  `a_verifier` dans `references.yaml` (G11.5) : leur incertitude est déclarée et
  n'affecte pas la structure du code.
- **CMA-ES** : la falsification utilise CMA-ES si le groupe `etudes` est installé,
  sinon un recuit simulé de repli déterministe équivalent en interface.
