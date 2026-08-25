# Poste de travail d'anesthésie virtuel

Simulateur logiciel — noyau physique, dispositif embarqué simulé, synoptique
dynamique — pour la conception et la simulation d'un respirateur d'anesthésie
(machine de référence : Dräger Fabius GS, hypothèse de travail corrigible dans
`topologies/fabius_gs.yaml`).

**Logiciel pur — aucune boucle matérielle.** Voir `docs/credibilite/` pour le
contexte d'usage, le hors périmètre et le plan de vérification/validation.

## Démarrage

```bash
uv venv --python 3.14
uv pip install -e ".[verif]"
make verifier      # lint + typage strict + tests (porte principale)
```

## Cibles

```bash
make verifier   # ruff + mypy --strict + pytest sur tout le code source
make etudes     # exécute les études scriptées (sans écran)
make figures    # figures de publication PDF+PNG (nécessite matplotlib)
make rapport    # assemble docs/rapport/rapport.md depuis les études
make memoire    # assemble docs/rapport/memoire.md (corps + figures + biblio)
make mutation   # test de mutation du noyau
make demo       # IHM interactive (nécessite le groupe ihm)
```

## Crédibilité (vérification & validation)

La preuve est traitée comme l'objet principal, selon ASME V&V 20/40 et les guides
FDA (2016, 2023) :

* **Vérification numérique (N1)** — solutions manufacturées, ordre de convergence
  observé, extrapolation de Richardson, indice de convergence de grille (GCI) :
  `verification/vandv.py`, `etudes/etude_10_convergence.py`.
* **Validation quantitative (N2)** — erreur de comparaison `E = S − D` opposée à
  `U_val`, contre bancs publiés (Wallon 2013, grille MHRA, tolérance ISO
  80601-2-12) : `verification/validation_experimentale.py`,
  `etudes/etude_11_validation.py`, `donnees/validation.yaml`.
* **Protocole d'essai (N3)** — grille publique alignée ISO comme substitut
  déclaré ; N3 normatif documenté comme inatteignable faute d'accès aux normes :
  `tests/test_protocole_iso.py`, `docs/credibilite/plan-vv.md`.
* **Propriétés formelles et mutation (N4)** — STL, falsification, score de
  mutation : `verification/{stl,falsification,mutation}.py`.
* **Bibliographie traçable** — chaque constante validée cite une référence à DOI
  vérifié (ou identifiant de repli justifié) : `donnees/bibliographie.yaml`,
  `respirateur/bibliographie.py`.

## Structure

* `respirateur/` — noyau (aucune dépendance IHM) ; couches vérité / perception /
  décision (ADR-003).
* `ihm/` — présentation PySide6 + pyqtgraph.
* `topologies/` — la machine décrite comme donnée (ADR-004).
* `donnees/` — paramètres tracés avec incertitude et citation (§ 3.4).
* `verification/`, `etudes/`, `bancs/` — preuve, études scriptées, bancs d'essai.
* `docs/` — cahier des charges, ADR, crédibilité, sécurité, rapport, mémoire.

Les décisions techniques verrouillées sont documentées dans
`docs/conception/ADR-001..008`.
