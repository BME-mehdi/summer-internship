# Journal de reconstruction reproductible

*Ce journal documente une **reconstruction complète depuis un dépôt vierge**
(§ M12.6, G12.3) : cloner, installer, vérifier, exécuter les études, assembler le
rapport. Il atteste que toutes les figures et tous les résultats sont régénérés à
l'identique, sans artefact copié à la main.*

## Procédure de reconstruction

```bash
# 1. Cloner le dépôt vierge
git clone <URL-du-dépôt> respirateur-anesthesie
cd respirateur-anesthesie

# 2. Installer l'environnement (versions épinglées, uv.lock)
uv sync --extra verif           # base + vérification (ruff, mypy, pytest, hypothesis)
#   pour les études complètes (falsification CMA-ES, tracés) :
uv sync --extra verif --extra etudes
#   pour la fenêtre interactive (Qt) :
uv sync --extra verif --extra ihm

# 3. Porte de vérification principale
make verifier                   # lint (ruff) + typage (mypy --strict) + tests (pytest)

# 4. Études scriptées, sans écran, déterministes
make etudes                     # exécute etudes/ (03, altitude, 04–09, falsification)

# 5. Rapport (artefact de compilation du dépôt)
make rapport                    # régénère docs/rapport/rapport.md depuis les études

# 6. (optionnel) Fenêtre interactive — exige un affichage
make demo                       # courbes temps réel, synoptique, commande du temps

# 7. (optionnel) Test de mutation du noyau
make mutation                   # nécessite le groupe verif (mutmut) ; sinon
                                # verification/mutation.py fournit un moteur autonome
                                # exercé par tests/test_mutation_m9.py
```

Note : le groupe `verif` déclare désormais explicitement `ruff`, `mypy` et les
stubs de types (`types-PyYAML`, `types-jsonschema`). Sans eux, `make verifier`
échouait sur un dépôt fraîchement cloné alors que la porte était réputée verte —
un défaut de reproductibilité corrigé.

L'IHM est vérifiable **sans écran** : toute la logique de la fenêtre vit dans
`ihm.application.ModeleFenetre` et est exercée par `tests/test_ihm_interactive.py`
(pause, pas unique, pas de cycle, défilement arrière, couches, immuabilité des
instantanés). Un contrôle de fumée Qt est possible sans affichage réel via
`QT_QPA_PLATFORM=offscreen`.

## Déterminisme et reproductibilité

- **Versions épinglées** : toutes les dépendances sont figées exactement dans
  `pyproject.toml` et `uv.lock` (ADR-005). Aucune contrainte de version ouverte.
- **Graine et parallélisme** : le déterminisme par graine est préservé sous
  exécution parallèle (EX-VERIF-06). L'étude de cohorte (`etude_08_cohorte.py`)
  dérive une graine stable par patient à partir d'un hachage SHA-256, si bien que
  l'exécution `ProcessPoolExecutor` reproduit exactement l'exécution série —
  vérifié par `tests/test_cohorte_sensibilite_m11.py::test_cohorte_parallele_deterministe_double_execution`.
- **BLAS mono-fil** pour les mesures de performance :
  `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1` (cf.
  `docs/conception/journal-performance.md`).

## Figures : aucune produite à la main (G12.1)

Toutes les figures du rapport sont les **sorties de scripts versionnés** de
`etudes/`. Le rapport (`etudes/rapport.py`) exécute chaque étude à la génération
et capture sa sortie ; il n'existe aucune figure copiée-collée. La correspondance
figure → script est vérifiée par `tests/test_rapport_m12.py`.

## État de la dernière reconstruction

| Étape | Commande | Résultat attendu |
|---|---|---|
| Vérification | `make verifier` | ruff OK · mypy `Success` (respirateur) · pytest tout vert |
| Études | `make etudes` | tableaux déterministes des études 03–09 + altitude + falsification |
| Rapport | `make rapport` | `docs/rapport/rapport.md` régénéré, 9 études agrégées |

## Rendu PDF (installation tardive, M12.5)

Le rendu du rapport en PDF (`pandoc` + distribution TeX minimale) exige une
installation **système** qui, conformément au plan, DOIT être demandée au
commanditaire au moment de cette phase et n'est pas anticipée. Une fois
l'outillage disponible :

```bash
pandoc docs/rapport/rapport.md -o docs/rapport/rapport.pdf \
    --pdf-engine=xelatex -V lang=fr
```

Le rapport Markdown restant l'artefact de compilation canonique, la conversion
PDF est un post-traitement pur, sans effet sur les résultats.
