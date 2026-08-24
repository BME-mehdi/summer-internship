# Journal de performance du noyau

*Suivi de l'exigence EX-PERF-03 (≥ 1000 pas de 1 ms par seconde CPU, sans écran).*

Mesures effectuées avec BLAS contraint à un seul fil (ADR-005) :
`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1`.

| Date | Cas de référence | Pas | Débit (pas/s) | Facteur temps réel | Factorisations |
|---|---|---|---|---|---|
| M2 | Décharge RC mono-nœud (1 nœud, Euler implicite, LU cachée) | 20 000 | ≈ 5 200 | ×5,2 | 1 |

Interprétation : sur le cas de référence de la phase M2, le solveur soutient
largement plus de 1000 pas de 1 ms par seconde de temps CPU, avec une unique
factorisation LU réutilisée (porte G2.7). La marge sera réévaluée à mesure que la
taille du réseau croît (circuit complet en M4+) ; le recours à `numba` n'est
envisagé que si une mesure le rend nécessaire (risque R2).
