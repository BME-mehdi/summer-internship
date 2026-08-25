# Limitations physiques du modèle

*Liste explicite des simplifications physiques du simulateur (G12.5). Chaque
limitation est déclarée sans détour : elle borne l'interprétation des résultats
et oriente les travaux futurs. Aucune de ces limitations n'invalide le contexte
d'usage déclaré (`contexte-usage.md`), mais toutes DOIVENT être connues de
l'évaluateur.*

## 1. Écoulement laminaire — turbulence non modélisée

Les résistances pneumatiques sont traitées comme laminaires (chute de pression
linéaire ou quadratique aux orifices), sans modèle de turbulence. Aux débits
élevés et dans les coudes réels, la turbulence induit des pertes de charge
supplémentaires non capturées. Conséquence : les pressions de crête aux très
hauts débits sont potentiellement sous-estimées.

## 2. Dynamique des clapets simplifiée

Les clapets (unidirectionnels, APL) sont modélisés par une résistance commutée
(ouverte / quasi fermée ≈ 1e9 Pa·s·m⁻³) avec une transition lissée, sans inertie
de membrane, sans rebond ni hystérésis mécanique fine. Les phénomènes
transitoires d'ouverture/fermeture (claquement, oscillation) ne sont pas
reproduits. Conséquence : la forme d'onde très fine autour des commutations de
valve est idéalisée.

Corollaire quantitatif : une branche « fermée » conserve une conductance
résiduelle de 1e−9 m³·s⁻¹·Pa⁻¹. Sous une différence de pression de 30 cmH₂O, la
fuite parasite est d'environ 3 µL·s⁻¹, soit ~1 ‰ du débit inspiratoire de
pointe — négligeable, mais **non nulle** ; c'est le prix d'une topologie fixe
sans `if` (ADR-002), et il est déclaré ici plutôt que masqué par un seuil.

## 3. Effets thermiques partiels

La température est traitée de façon simplifiée : le vaporisateur par by-pass
variable est modélisé comme isotherme compensé, et l'injection chauffée à
température fixe. Les gradients thermiques transitoires du circuit, l'inertie
thermique de l'absorbeur (réaction exothermique de la chaux sodée) et le
refroidissement par détente ne sont modélisés que partiellement. Conséquence :
les cinétiques dépendantes de la température sont approchées.

## 4. Condensation et humidité approchées

L'eau (`H2O`) figure parmi les six espèces transportées, mais la condensation,
l'humidification active et la « pluie » dans les tuyaux sont approchées (pas de
modèle de changement de phase distribué). Conséquence : le bilan hydrique fin et
l'effet de l'humidité sur les mesures de fraction gazeuse sont indicatifs.

## 5. Modèle pulmonaire à compartiment unique dominant

Le poumon est un compartiment RC linéaire ou une sigmoïde de Venegas
mono-compartimentale. L'hétérogénéité régionale (rapports ventilation/perfusion
distribués, recrutement/dérecrutement dynamique, pendelluft) n'est pas
représentée. Conséquence : les phénomènes multi-compartimentaux (SDRA
hétérogène) sont simplifiés à un comportement effectif.

## 6. Pharmacocinétique à compartiments agrégés

Le modèle d'Eger utilisé (alvéolaire + VRG + muscle + graisse) emploie des
volumes et débits d'ordre de grandeur ; il capture la montée FA/FI et l'effet du
second gaz, mais non la variabilité inter-individuelle fine ni la
biotransformation hépatique. Conséquence : les cinétiques sont représentatives
d'un patient « moyen » par archétype, pas d'un individu.

## 7. Paramètres non validés contre données propriétaires

Aucune donnée propriétaire du constructeur (manuel technique/service Fabius, Q2)
n'a été utilisée. Les paramètres internes de la machine et les distributions de
cohorte sont des ordres de grandeur de littérature, tracés dans
`references.yaml` avec le statut `a_verifier` le cas échéant. Conséquence : le
**niveau 3** de l'échelle de crédibilité (protocole normatif ISO 80601-2-13,
Q3) n'est **pas atteint** ; il est déclaré conditionnel, non omis.

## 8. Absence de validation matérielle

Le simulateur n'a pas été confronté à des formes d'onde enregistrées sur une
machine réelle. La couture d'entrée/sortie conçue en M5 (le pont noyau/IHM et le
format de trace horodatée) constitue le **chemin de validation matérielle** : si
de telles formes d'onde deviennent disponibles, elles pourront être rejouées
dans la même interface et comparées au modèle (cf. « travaux futurs » du
rapport). Concevoir cette couture aujourd'hui ne coûte rien ; la rétro-adapter
coûterait cher.
