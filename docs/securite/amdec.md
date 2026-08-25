# AMDEC — Analyse des Modes de Défaillance, de leurs Effets et de leur Criticité

**Référentiel : ISO 14971 (gestion du risque des dispositifs médicaux). Phase M8.**

> Cette AMDEC porte sur le **simulateur logiciel** de respirateur d'anesthésie.
> Elle analyse les modes de défaillance des composants **modélisés**, tels
> qu'ils sont injectables par `respirateur/defauts/catalogue.py`. Chaque défaut
> déclare sa signature attendue *avant* exécution ; la colonne « détection » est
> **mesurée** par simulation (`etudes/etude_06_defauts.py`), non postulée.

## Échelles

- **Gravité (G)** 1–5 : 1 négligeable, 3 réversible avec intervention, 5 décès/lésion irréversible.
- **Occurrence (O)** 1–5 : 1 très rare, 5 fréquent (en usage clinique réel).
- **Détection (D)** 1–5 : 1 détection immédiate et fiable, 5 non détectable par l'instrumentation standard.
- **Criticité (C) = G × O × D**.

La colonne « détection » est cotée d'après la **distribution de latence mesurée**
(médiane) et le fait que le défaut soit ou non couvert par une alarme
(`alarme_visee`). Un défaut `alarme_visee == "aucune"` reçoit **D = 5**.

## Tableau AMDEC

| ID défaut | Composant | Mode de défaillance | Cause | Effet local | Effet système | Détection (moyen · latence médiane) | G | O | D | C | Mesure de maîtrise |
|---|---|---|---|---|---|---|---|---|---|---|---|
| debranchement | Pièce Y / circuit patient | Ouverture du circuit à l'atmosphère | Déconnexion accidentelle, traction | Chute de pression et de débit | Arrêt de la ventilation alvéolaire | Alarme volume/pression bas · ~2 s | 5 | 4 | 1 | 20 | Alarme pression basse + débit, seuil bas ventilation minute |
| coudure_tube | Tube inspiratoire | Occlusion partielle/totale | Écrasement, coudure | Résistance très élevée | Pression de crête haute, volume réduit | Alarme pression haute · ~2 s | 4 | 3 | 1 | 12 | Alarme pression haute, limitation de pression |
| fuite_ballonnet | Interface patient | Fuite proportionnelle | Ballonnet dégonflé/percé | Perte de volume expiré | Hypoventilation, PEEP instable | Alarme volume bas · ~16 s | 4 | 3 | 2 | 24 | Comparaison volume inspiré/expiré, alarme volume bas |
| absorbant_epuise | Absorbeur CO₂ | Capacité épuisée (percée) | Usure normale non surveillée | Réinspiration de CO₂ | Hypercapnie progressive | Alarme CO₂ inspiré haut · ~25 s | 3 | 4 | 2 | 24 | Capnographie ligne de base, alarme CO₂ inspiré |
| absorbant_desseche | Absorbeur CO₂ | Dessiccation + agent | Débit de gaz frais élevé prolongé | Production CO / composé A | **Toxicité sans signe ventilatoire** | **Aucune** (non instrumenté) · ∞ | 5 | 2 | 5 | 50 | Procédure : remplacement absorbant, absorbant sans KOH/NaOH |
| clapet_incompetent | Clapet expiratoire | Fuite rétrograde | Corps étranger, usure | Réinspiration | Hypercapnie | Alarme CO₂ inspiré haut · ~21 s | 3 | 3 | 3 | 27 | Capnographie, contrôle pré-usage des clapets |
| valve_decouplage | Valve de découplage | Défaillance (cas documenté) | Blocage mécanique | Court-circuit du gaz frais | **Mouvement conservé, ventilation inefficace** | Alarme volume bas · ~2 s | 5 | 2 | 3 | 30 | Alarme volume expiré, capnographie |
| vaporisateur_ouvert | Vaporisateur | Blocage grand ouvert | Défaut mécanique du cadran | Surdosage d'agent | Surdosage anesthésique | Alarme agent haut · ~7 s | 4 | 2 | 2 | 16 | Analyseur d'agent, alarme concentration haute |
| panne_o2 | Alimentation O₂ (+ N₂O) | Perte d'O₂, N₂O maintenu | Panne d'alimentation, erreur de mélange | Chute de FiO₂ | **Mélange hypoxique** | Alarme FiO₂ basse · ~13 s | 5 | 2 | 2 | 20 | Cellule O₂, verrouillage hypoxique, alarme FiO₂ |
| derive_capteur | Capteur (pression/O₂…) | Dérive de gain/offset | Vieillissement, défaut d'étalonnage | Mesure erronée | **Décision faussée, pas d'anomalie physique** | **Aucune** (auto-diagnostic limité) · ∞ | 4 | 3 | 5 | 60 | Étalonnage périodique, redondance, contrôle vérité/mesuré |
| fuite_soufflet | Piston / soufflet | Fuite du gaz moteur | Usure du joint | Perte de volume moteur | Hypoventilation | Alarme volume bas · ~7 s | 4 | 2 | 2 | 16 | Alarme volume, contrôle pré-usage d'étanchéité |

## Enseignements

Les criticités les plus élevées ne sont **pas** les défauts les plus
spectaculaires mais les moins détectables :

1. **derive_capteur (C = 60)** et **absorbant_desseche (C = 50)** dominent parce
   qu'ils sont **structurellement non détectables** par l'instrumentation
   standard (D = 5). Ils illustrent la limite de l'approche par alarme : ce que
   l'on ne mesure pas, on ne peut pas détecter. La maîtrise est **procédurale**
   (étalonnage, remplacement d'absorbant) ou passe par un **changement de
   conception** (absorbant sans hydroxydes forts, redondance capteur).
2. Les défauts à conséquence grave mais bien instrumentés (débranchement, panne
   O₂) sont maîtrisés à faible criticité **grâce aux alarmes**, dont la latence
   est ici **mesurée** et non supposée.

Cette AMDEC est **complétée** par l'analyse STPA (`stpa.md`), qui traite ce que
l'AMDEC ne peut structurellement pas voir : les accidents nés d'**interactions**
entre composants non défaillants.
