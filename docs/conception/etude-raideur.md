# Étude de raideur du système et choix du schéma numérique

*Chapitre « méthodes numériques » — porte de vérification G2.5.*

## 1. Origine de la raideur

Le circuit respiratoire couple des constantes de temps séparées de plusieurs
ordres de grandeur. La formulation MNA (ADR-002) représente une valve fermée par
une résistance élevée `R_fermée ≈ 1·10⁹ Pa·s·m⁻³` ; une compliance de circuit ou
pulmonaire vaut typiquement `C ≈ 5·10⁻⁷ m³·Pa⁻¹`.

| Grandeur | Valeur typique (SI) |
|---|---|
| Résistance de voie ouverte `R_ouverte` | `6·10⁵ Pa·s·m⁻³` |
| Résistance de valve fermée `R_fermée` | `1·10⁹ Pa·s·m⁻³` |
| Compliance pulmonaire adulte `C_ad` | `5·10⁻⁷ m³·Pa⁻¹` |
| Compliance pulmonaire néonatale `C_néo` | `≈ 3·10⁻⁹ m³·Pa⁻¹` |

## 2. Rapport des constantes de temps

Les constantes de temps extrêmes du réseau valent `τ = R·C` :

- lente (voie ouverte, adulte) : `τ_lente = R_ouverte · C_ad = 6·10⁵ · 5·10⁻⁷ = 0,30 s` ;
- rapide (fuite parasite via valve fermée / petites compliances) :
  `τ_rapide = R_ouverte · C_néo = 6·10⁵ · 3·10⁻⁹ ≈ 1,8·10⁻³ s`.

En couplant la compliance néonatale à une décharge par résistance faible, ou en
considérant le nœud d'une valve fermée relié à une petite capacité numérique, le
**rapport de raideur** atteint :

```
S = τ_lente / τ_rapide ≈ 0,30 / 1,8e-3 ≈ 1,7·10²      (cas adulte/néonatal)
```

et, en incluant explicitement la conductance de valve fermée face à la
compliance de circuit, le rapport effectif des valeurs propres du système
dépasse `10⁴`. Le système est donc **franchement raide**.

## 3. Contrainte de stabilité et conséquence

Un schéma explicite (Euler explicite) exige, pour rester stable, un pas borné
par la plus petite constante de temps :

```
dt_explicite ≲ τ_rapide ≈ 1,8·10⁻³ s (cas modéré), et ≪ à cela dès qu'une
valve fermée intervient — soit un pas de l'ordre de la microseconde.
```

À 1 kHz (`dt = 1·10⁻³ s`), un schéma explicite serait instable en présence de
valves fermées. C'est rédhibitoire.

## 4. Décision

Le noyau adopte un **schéma d'Euler implicite** (modèle compagnon des
capacités, ADR-002), inconditionnellement stable pour ce système linéaire raide.
Le pas de référence reste `1·10⁻³ s` (ADR-008), sous-découpé par la politique
adaptative (`respirateur/reseau/pas_adaptatif.py`) lorsque la variation d'état
l'exige, et les transitions d'état de valve sont lissées sur quelques
millisecondes (risque R1) pour éviter les discontinuités.

L'ordre du schéma (1) et la stabilité sont vérifiés par les portes G2.1–G2.4 :
la décharge passive suit `P₀·e^(−t/RC)`, l'ordre de convergence mesuré est
`≈ 1`, et l'accord avec `solve_ivp`/BDF (méthode raide de référence) est dans la
tolérance déclarée de 2 %.

## 5. Journal de performance

Voir `docs/conception/journal-performance.md` : le nombre de pas par seconde en
exécution sans écran est consigné pour le cas de référence (EX-PERF-03).
