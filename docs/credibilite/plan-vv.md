# Plan de vérification et de validation (V&V)

Ce plan décline l'échelle de crédibilité (§ 5.19 du plan) en activités datées et
tracées. Chaque niveau produit un artefact de preuve archivé dans le dépôt.

## Échelle de crédibilité

| Niveau | Nature | Activités | Phase | Statut |
|---|---|---|---|---|
| **N1 — Vérification du code** | solutions analytiques, ordre de convergence, invariants continus, accord inter-solveur | `verification/analytique.py`, `verification/invariants.py` | M2, M3 | en cours |
| **N2 — Validation littérature** | cinétique sévoflurane, coefficients de partage, capacité chaux sodée | comparaison FA/FI, courbes vaporisateur | M7 | planifié |
| **N3 — Protocole normatif** | conditions d'essai ISO 80601-2-13 encodées en tests | tests de protocole | M8+ | **conditionnel** (accès norme, Q3) |
| **N4 — Propriétés formelles** | relations métamorphiques, robustesse STL, falsification, score de mutation | `verification/stl.py`, `metamorphique.py`, `falsification.py` | M9 | planifié |
| **N5 — Validité apparente** | revue par un expert | relecture | M12 | preuve la plus faible |

## Règles

- Le niveau **N5** est explicitement étiqueté comme la preuve la plus faible et
  **ne DOIT jamais** porter seul une conclusion (risque R9).
- Le niveau **N3** est déclaré **conditionnel** à l'accès aux normes ISO
  80601-2-13:2022 et ISO 5356-1 (Q3, R4). Les niveaux N1, N2 et N4 restent
  atteignables sans la norme et suffisent au contexte d'usage déclaré.

## Traçabilité

Chaque exigence du cahier des charges est reliée à sa méthode de vérification et
à son artefact de preuve dans `docs/credibilite/matrice-tracabilite.md`
(complétée en M12). Une exigence sans preuve apparaît explicitement comme non
vérifiée, jamais omise.
