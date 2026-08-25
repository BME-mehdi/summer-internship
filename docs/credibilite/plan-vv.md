# Plan de vérification et de validation (V&V)

Ce plan décline l'échelle de crédibilité (§ 5.19 du plan) en activités datées et
tracées. Chaque niveau produit un artefact de preuve archivé dans le dépôt. Le
cadre méthodologique est celui d'ASME V&V 20-2009 (erreurs de vérification et
d'incertitude de validation) et d'ASME V&V 40-2018 (crédibilité proportionnée au
risque, reprise par le guide FDA de 2023).

## Échelle de crédibilité

| Niveau | Nature | Activités | Phase | Statut |
|---|---|---|---|---|
| **N1 — Vérification du code** | solutions analytiques, solutions manufacturées (MMS), ordre de convergence observé, Richardson + GCI, invariants continus, accord inter-solveur | `verification/analytique.py`, `verification/vandv.py`, `verification/invariants.py`, `etudes/etude_10_convergence.py` | M2, M3, doctorat | **vérifié** |
| **N2 — Validation littérature** | cinétique sévoflurane, coefficients de partage, empreinte, exactitude du volume vs bancs publiés, erreur de comparaison `E = S − D` vs `U_val` | `verification/validation_experimentale.py`, `etudes/etude_11_validation.py`, `donnees/validation.yaml`, `donnees/bibliographie.yaml` | M7, doctorat | **vérifié (avec réserve déclarée)** |
| **N3 — Protocole normatif** | conditions d'essai ISO 80601-2-13 encodées en tests | tests de protocole | M8+ | **inatteignable en l'état** (voir § N3) |
| **N4 — Propriétés formelles** | relations métamorphiques, robustesse STL, falsification, score de mutation | `verification/stl.py`, `metamorphique.py`, `falsification.py`, `mutation.py` | M9 | **vérifié** |
| **N5 — Validité apparente** | revue par un expert | relecture | M12 | preuve la plus faible |

## Règles

- Le niveau **N5** est explicitement étiqueté comme la preuve la plus faible et
  **ne DOIT jamais** porter seul une conclusion (risque R9).
- Toute constante physique portant un statut `valide_litterature` ou
  `valide_manuel` **DOIT** citer une entrée de `donnees/bibliographie.yaml` de
  nature adéquate ; le contrôle est automatisé
  (`respirateur/bibliographie.py`, `tests/test_bibliographie.py`).
- Toute conclusion de validation **DOIT** distinguer l'erreur de comparaison
  `E = S − D` (le modèle reproduit-il la mesure ?) du critère d'acceptation
  normatif (le dispositif serait-il conforme ?). Les confondre est interdit par
  construction dans `verification/validation_experimentale.py`.

## N1 — Vérification numérique : ce qui est établi

- **Solutions manufacturées.** Une solution oscillante amortie est imposée à
  l'équation gouvernante `C·dP/dt + (P − P_réf)/R = Q(t)` ; le terme source est
  dérivé analytiquement et vérifié par différences finies. Elle exerce tous les
  termes du schéma d'Euler implicite.
- **Ordre observé.** Deux estimateurs indépendants (régression log-log et formule
  de Roache à trois maillages) donnent `p̂ = 1,00`, en accord avec l'ordre
  théorique du schéma. Le régime asymptotique est donc atteint.
- **Richardson + GCI.** L'extrapolation est plus précise que le maillage le plus
  fin de plus de deux ordres de grandeur ; le GCI (Fs = 1,25) fournit une
  incertitude numérique de l'ordre de 10⁻³ % sur le cas de référence.
- **Quantités non lisses.** Le volume courant délivré est un extremum
  échantillonné : il n'admet pas d'ordre observé. Pour lui, l'incertitude
  numérique est majorée par la dispersion sur une plage de pas, avec motif
  déclaré (`incertitude_numerique_par_dispersion`).

## N2 — Validation : portée et réserve

- **Conclusion forte (critère absolu).** Les huit points de la grille MHRA situés
  dans le domaine d'application de la tolérance ISO 80601-2-12 y sont conformes,
  la marge la plus défavorable valant 0,29.
- **Conclusion faible et défavorable (comparaison au réel).** L'écart intrinsèque
  simulé (≈ 0,7 %) est plus **faible** que celui de trois des quatre postes
  mesurés par Wallon 2013 (5 % à 12,5 %). Le modèle sous-estime donc les pertes
  réelles (compliance du soufflet, compressibilité du gaz, fuites). Ce constat
  est figé par un test (`test_le_modele_sous_estime_les_pertes_du_banc`).
- **Réserve d'applicabilité (V&V 40).** Les postes du banc sont à soufflet ou à
  turbine, le modèle est à piston : aucun appariement appareil par appareil n'est
  revendiqué, seulement l'ordre de grandeur et le signe de l'écart.

## N3 — Pourquoi le protocole normatif reste inatteignable

Le niveau N3 exigerait de reproduire les conditions d'essai **normatives** d'ISO
80601-2-13:2022. Après recherche documentaire (résultats archivés dans la
bibliographie), le constat est le suivant, séparant strictement le vérifié du
non vérifiable :

- **Ce qui est public** : l'édition (2ᵉ, avril 2022), le titre et le domaine
  d'application d'ISO 80601-2-13, confirmés par la base des normes reconnues de la
  FDA et la page ISO (`iso_80601_2_13_2022`). Pour le ventilateur de réanimation
  voisin (ISO 80601-2-12), la **tolérance d'exactitude du volume** est citée mot
  pour mot par deux articles en accès libre : ±(4,0 mL + 15 % du volume expiré au
  raccord patient) au-delà de 50 mL, et PEP à ±2 cmH₂O.
- **Ce qui est inaccessible** : les **tables d'essai normatives** — la grille
  compliance/résistance du poumon d'essai (table 201.102) et les clauses de
  tolérance de volume propres à 80601-2-13 — ne sont reproduites dans **aucune**
  source librement accessible (résumé, prévisualisation ou article citant). Seuls
  le domaine d'application et l'avant-propos sont publics. La norme est vendue par
  l'ISO/BSI/ANSI (≈ 200 CHF et plus).
- **Conclusion** : N3 au sens strict est **inatteignable sans achat des normes**.
  Ce n'est pas un manque d'effort de vérification, mais une barrière d'accès
  documentaire, et elle est déclarée comme telle.

**Ce que le projet fait à la place, et qui en tient lieu de façon transparente** :
il encode la grille d'essai **MHRA RMVS** (`grille_mhra_rmvs_volume_controle`),
document réglementaire britannique librement accessible dont la grille
compliance/résistance/volume est décrite comme alignée sur ISO 80601-2-12. Le
MHRA précise lui-même que ce document ne constitue pas une démonstration complète
de conformité ISO ; le projet l'emploie donc comme **substitut d'essai
reproductible et déclaré**, jamais comme preuve de conformité normative. La
comparaison croisée avec les bancs publiés (Wallon 2013, Chen 2024) complète ce
substitut. Le jour où les normes seraient acquises, seule la table de conditions
changerait : l'appareil de test (`etude_11_validation.py`) est déjà en place.

De même, aucune **dimension de raccord** ISO 5356-1 n'est modélisée : les familles
de tailles (8,5/11,5/15/22/23/30 mm) sont publiques, mais les diamètres, la
conicité et les tolérances ne figurent dans aucun extrait gratuit. La conicité
« 1:40 » souvent citée n'a pas pu être vérifiée sur une source autoritative et
n'est donc pas utilisée.

## Traçabilité

Chaque exigence du cahier des charges est reliée à sa méthode de vérification et
à son artefact de preuve dans `docs/credibilite/matrice-tracabilite.md`. Une
exigence sans preuve apparaît explicitement comme non vérifiée, jamais omise.
