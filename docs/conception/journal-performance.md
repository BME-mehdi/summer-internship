# Journal de performance du noyau

*Suivi de l'exigence EX-PERF-03 (≥ 1000 pas de 1 ms par seconde CPU, sans écran).*

Mesures effectuées avec BLAS contraint à un seul fil (ADR-005) :
`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1`, en **temps CPU**
(`time.process_time`, non le temps mural), avec phase de chauffe écartée et
répétitions. La conclusion est prise sur le **pire** débit observé, jamais sur la
médiane. La mesure est reproductible par `python -m etudes.etude_12_performance`
et figée par `tests/test_performance.py` (module `verification/performance.py`).

## Campagne de référence

Contexte : Python 3.14.7, numpy 2.5.2, Linux x86_64, BLAS monofil confirmé.

| Cas | Nœuds | Pas | Débit médian (pas/s) | Pire débit (pas/s) | Facteur temps réel | Factorisations LU | EX-PERF-03 |
|---|---|---|---|---|---|---|---|
| RC mono-nœud (référence historique M2) | 1 | 20 000 | ≈ 5 030 | ≈ 5 000 | ×5,0 | 1 | OK |
| **Circuit de ventilation complet** (piston, circuit, poumon, PEEP) | 3 | 20 000 | ≈ 2 695 | ≈ 2 581 | ×2,7 | 60 | **OK** |
| Réseau RC en chaîne (montée en taille) | 40 | 5 000 | ≈ 1 230 | ≈ 1 184 | ×1,2 | 1 | OK |

(Valeurs indicatives, dépendantes de la machine ; l'étude 12 republie le contexte
matériel à chaque exécution. Les ordres de grandeur et le verdict sont stables.)

## Interprétation

- **Le cas qui compte est le circuit complet**, non le réseau mono-nœud de M2.
  Sur ce circuit, le solveur soutient ≈ 2 600 pas de 1 ms par seconde de temps
  CPU au pire, soit un facteur ×2,6 au-dessus du temps réel : EX-PERF-03 est
  satisfaite avec une marge confortable sur le système réellement intégré, et non
  seulement sur un cas d'école.
- **La factorisation LU est réutilisée** : le circuit complet ne refactorise
  qu'aux commutations de valve (≈ 60 fois sur 20 000 pas, soit une par transition
  de phase), et le réseau linéaire une seule fois (porte G2.7). C'est cette
  réutilisation qui rend le débit crédible ; le comptage est vérifié par test.
- **La montée en taille est maîtrisée** : à 40 nœuds, le débit reste au-dessus du
  seuil. La structure creuse (scipy `splu`) évite l'effondrement quadratique sur
  ces tailles ; une extrapolation à un circuit plus détaillé devra néanmoins être
  re-mesurée plutôt que supposée.
- **Marge et repli** : le recours à `numba` ou à une réécriture n'est envisagé que
  si une mesure future le rend nécessaire (risque R2). À ce jour aucune mesure ne
  le justifie.

## Limites de la mesure

- Le débit dépend de la machine ; seuls le verdict (pire débit > seuil) et les
  ordres de grandeur sont transférables. Le contexte matériel est donc publié
  avec chaque campagne.
- Le pas de 1 ms est le pas de référence ; à pas plus fin, le nombre de pas par
  seconde de temps simulé augmente proportionnellement et la marge temps réel
  diminue d'autant. EX-PERF-03 est définie à 1 ms et vérifiée à ce pas.
