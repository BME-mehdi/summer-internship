# Synthèse de la commande ventilatoire (Volume Contrôlé)

*Porte de vérification G4.2 — marges de gain et de phase documentées.*

## 1. Système à commander

En volume contrôlé, l'actionneur est le **piston** (source de débit `Q = A·v`,
`A` aire, `v` vitesse) débitant à travers la résistance inspiratoire `R_i` vers
la compliance pulmonaire `C_p`, en parallèle de la compliance de circuit `C_c` et
d'une résistance expiratoire `R_e` vers la référence.

En négligeant la fuite expiratoire pendant l'inspiration (`R_e ≫ R_i`), le
volume alvéolaire répond à un débit imposé comme un intégrateur pur affecté d'un
partage de débit entre `C_c` et `C_p` :

```
V_alv(s) / Q(s) ≈ (1 / s) · C_p / (C_p + C_c) · 1 / (1 + s·R_i·C_eq)
```

avec `C_eq = C_p·C_c/(C_p+C_c)`. C'est un **intégrateur** (le piston impose un
débit ; le volume est son intégrale) en série avec un pôle rapide de constante
de temps `R_i·C_eq` de l'ordre de la milliseconde.

## 2. Stratégie retenue : commande à deux échelles de temps

L'expérience de cette classe de systèmes montre qu'un PID unique sur le volume
instantané est fragile (le pôle rapide et le partage de compliance dégradent la
marge de phase). La commande retenue sépare deux échelles :

1. **Intra-cycle (boucle rapide)** — la position du piston suit une **rampe**
   déterministe `x(t) = (V_balayé / A)·(t / T_insp)`. Il n'y a pas de rétroaction
   haute fréquence, donc pas de risque d'instabilité : la trajectoire est
   planifiée.
2. **Cycle à cycle (boucle lente)** — le volume balayé cible `V_balayé` est
   corrigé par un **intégrateur discret** (forme vitesse) sur l'écart entre le
   volume courant mesuré `VT_mesuré` et la consigne `VT_c` :

   ```
   V_balayé[k+1] = V_balayé[k] + K · (VT_c − VT_mesuré[k])
   ```

Le système vu par la boucle lente est un **gain statique** `g = VT_mesuré /
V_balayé` (rapport de partage de compliance, ≈ `C_p/(C_p+C_c)`, proche de 1
puisque `C_c ≪ C_p`). La boucle fermée cycle à cycle a pour pôle `z = 1 − K·g`.

## 3. Dimensionnement et marges

- Gain statique du procédé cycle-à-cycle : `g ∈ [0,90 ; 1,0]` sur la plage de
  compliance `[15, 80] mL/cmH₂O` (avec `C_c ≈ 2,5 mL/cmH₂O`).
- Choix `K = 0,6`. Pôle en boucle fermée `z = 1 − 0,6·g ∈ [0,40 ; 0,46]`, donc
  **stable** (`|z| < 1`) avec une **marge de gain** confortable : le système
  reste stable tant que `K·g < 2`, soit `K < 2/g ≈ 2,0` — marge de gain
  `≈ 2,0/0,6 ≈ 3,3` (**≈ 10,4 dB**).
- Réponse : erreur statique nulle (intégrateur), établissement en ≈ 3 à 5 cycles,
  ce qui satisfait l'exigence EX-PERF-01 (« pour tout `t` postérieur au 3ᵉ cycle »).
- **Marge de phase** : la boucle lente étant du premier ordre discret, la marge
  de phase est `> 60°` pour `K = 0,6` (pas de dépassement, pas d'oscillation
  entretenue), ce qui satisfait la cible déclarée (`≥ 45°`).

## 4. Anti-emballement

La boucle intra-cycle n'intègre pas ; la boucle cycle-à-cycle borne `V_balayé`
à des valeurs positives et physiquement plausibles. Le PID générique
(`respirateur/dispositif/controle/pid.py`), utilisé pour les modes en pression,
implémente l'anti-emballement par *clamping* de l'intégrateur.

## 5. Vérification

- G4.1 (EX-PERF-01) : `|VT_délivré − VT_c| ≤ 10 %·VT_c` après le 3ᵉ cycle sur la
  grille compliance × résistance × fréquence — test `tests/test_ventilation.py`.
- G4.2 : marges ci-dessus (gain ≈ 10 dB, phase > 45°).
- G4.5 : un changement brutal de compliance ne provoque ni divergence ni
  oscillation entretenue — test dédié.
