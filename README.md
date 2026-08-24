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
make verifier      # lint + typage + tests
```

## Structure

* `respirateur/` — noyau (aucune dépendance IHM) ; couches vérité / perception /
  décision (ADR-003).
* `ihm/` — présentation PySide6 + pyqtgraph.
* `topologies/` — la machine décrite comme donnée (ADR-004).
* `donnees/` — paramètres tracés avec incertitude et citation (§ 3.4).
* `verification/`, `etudes/`, `bancs/` — preuve, études scriptées, bancs d'essai.
* `docs/` — cahier des charges, ADR, crédibilité, sécurité, rapport.

Les décisions techniques verrouillées sont documentées dans
`docs/conception/ADR-001..008`.
