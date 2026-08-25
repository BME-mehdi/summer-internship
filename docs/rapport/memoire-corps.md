# Simulation crédible d'un poste de travail d'anesthésie : architecture pneumatique, commande et vérification formelle

*Mémoire — corps narratif. Ce fichier est rédigé et relu à la main ; les figures,
la bibliographie et la matrice de traçabilité y sont insérées automatiquement par
`python -m etudes.memoire`. Il ne doit contenir aucun résultat recopié à la main :
les chiffres cités renvoient aux études scriptées et à leurs tests.*

## Résumé

Ce travail présente un simulateur logiciel de poste de travail d'anesthésie —
prenant pour référence le Dräger Fabius GS — conçu non comme une démonstration
visuelle mais comme un **modèle de calcul dont la crédibilité est établie de façon
traçable**. Le cœur du simulateur résout un réseau pneumatique par analyse nodale
modifiée creuse, transporte six espèces gazeuses par volumes finis amont, et
intègre une pharmacocinétique d'agent halogéné, le tout en unités SI strictes et
de façon déterministe par graine. La contribution méthodologique tient moins à un
composant physique nouveau qu'à la **discipline de preuve** appliquée : ordre de
convergence observé sur solutions manufacturées (ASME V&V 20), incertitude
numérique quantifiée par indice de convergence de grille, confrontation
quantitative à des bancs publiés avec erreur de comparaison `E = S − D` opposée à
une incertitude de validation composée `U_val`, propriétés temporelles vérifiées
par logique STL et falsification adverse, et qualité de la suite de tests mesurée
par score de mutation. Chaque affirmation du mémoire porte un niveau de preuve
explicite (N1–N5) et un artefact vérifiable. Les limites sont déclarées plutôt que
dissimulées : en particulier, la comparaison au banc de Wallon (2013) montre que
le modèle **sous-estime** les pertes d'un ventilateur réel, et le niveau de preuve
normatif le plus élevé (protocole ISO 80601-2-13) reste **inatteignable** faute
d'accès public aux tables d'essai. Le simulateur atteint un débit de calcul de
l'ordre de 2 600 pas de 1 ms par seconde de temps CPU sur le circuit complet, soit
un fonctionnement plus rapide que le temps réel, tout en conservant la
reproductibilité bit-à-bit exigée d'un instrument de recherche.

## 1. Introduction

L'anesthésie générale repose sur un dispositif — le poste de travail — dont le
comportement couple une mécanique des fluides (circuit respiratoire, valves,
soufflet ou piston), une thermochimie (vaporisation d'agent halogéné, absorption
du CO₂ par la chaux sodée) et une commande temps réel (ventilation en volume, en
pression, asservissement de la concentration expirée). Ce couplage rend
l'observation directe difficile : aucun capteur ne mesure simultanément toutes les
grandeurs internes, et l'expérimentation sur banc reste coûteuse et partielle.

Un simulateur *in silico* offre une alternative, à condition qu'on puisse lui
faire confiance. Or la littérature de simulation biomédicale souffre d'un défaut
récurrent : des modèles élaborés y sont présentés avec, pour toute validation, une
superposition visuelle de courbes. Le présent travail prend le parti inverse :
**la crédibilité est l'objet d'étude principal**, le modèle physique n'étant que
le support sur lequel on l'exerce. La question d'intérêt (*context of use*) est
figée dès la conception : comment l'architecture pneumatique, la loi de commande
et le débit de gaz frais déterminent-ils conjointement le volume délivré, la
cinétique de l'agent et la détectabilité des défauts ?

La contribution est triple : (i) une architecture de simulation où l'unité, la
topologie et la provenance de chaque constante sont vérifiées par la machine ;
(ii) une chaîne de vérification et de validation alignée sur ASME V&V 20 et V&V 40
et sur les guides FDA de 2016 et 2023, exécutée à chaque intégration ; (iii) une
déclaration honnête et testée des limites, y compris celles qui sont défavorables
au modèle.

## 2. État de l'art

**Moteurs de simulation physiologique ouverts.** Le moteur Pulse (Kitware) modélise
un circuit d'anesthésie semi-fermé et l'administration d'agent, et Webb *et al.*
(2022) y décrivent un ventilateur mécanique dynamique pour la simulation temps
réel. Ces travaux visent d'abord la fidélité physiologique pour la formation ; le
présent simulateur vise au contraire le **dispositif** et sa vérifiabilité, avec
une topologie déclarée en données et une commande évaluée comme un objet
d'ingénierie.

**Pharmacocinétique et bas débit.** Les modèles de captation d'agent halogéné
descendent d'Eger ; Kennedy *et al.* (2002) en ont démontré la valeur prédictive
prospective, et Coetzee & Stewart (2002) ont montré que le débit de gaz frais
n'explique pas seul la consommation. Ces résultats fixent les attentes qualitatives
auxquelles l'étude 04 (bas débit) et l'étude 05 (concentration expirée) sont
confrontées.

**Bancs d'essai de ventilateurs.** Wallon *et al.* (2013) quantifient l'écart de
volume délivré de quatre postes d'anesthésie commerciaux en conditions
compliance/résistance contrôlées ; Chen *et al.* (2024) étendent la matrice
d'essai et citent explicitement la tolérance normative. Ces deux jeux, en accès
libre, constituent les points de validation quantitative du présent travail.

**Cadres de crédibilité.** ASME V&V 20 établit la séparation entre erreur de
vérification et incertitude de validation ; ASME V&V 40, appliqué au dispositif
médical, gradue l'exigence de preuve selon le risque, et le guide FDA de 2023 en
reprend les concepts sous une forme librement accessible. Morrison *et al.* (2019)
en donnent une application canonique. Ce sont ces cadres — et non une pratique *ad
hoc* — qui structurent la partie vérification.

**Positionnement.** Le terme de « jumeau numérique », dont Gonsard *et al.* (2024)
rappellent la définition en médecine respiratoire, n'est **pas** revendiqué ici :
le simulateur n'est pas couplé en ligne à un patient identifié. Il se situe dans la
catégorie plus modeste, mais mieux définie, du modèle de dispositif vérifié pour
un contexte d'usage déclaré.

## 3. Méthode

### 3.1 Architecture et invariants

Le noyau est organisé en trois couches strictement séparées — **vérité** (l'état
physique réel), **perception** (ce que les capteurs simulés mesurent, bruit et
quantification compris) et **décision** (la commande, qui ne voit que la
perception). Cette séparation, imposée par une décision d'architecture (ADR-003) et
vérifiée par test, interdit à la commande de « tricher » en lisant l'état vrai —
faute méthodologique qui invaliderait toute évaluation de loi de contrôle.

Trois autres invariants sont vérifiés en continu : les unités sont SI en interne,
la conversion n'ayant lieu qu'à la frontière d'affichage (ADR-001) ; la topologie
du réseau est une **donnée**, non du code, de sorte qu'aucun branchement
conditionnel ne dépend de la structure du circuit (ADR-002/004) ; l'exécution est
déterministe par graine, BLAS contraint à un fil, dépendances épinglées (ADR-005).

### 3.2 Solveur et transport

Le réseau pneumatique est résolu par analyse nodale modifiée creuse (scipy),
Newton-Raphson sur les éléments non linéaires, valve fermée représentée par une
résistance élevée finie plutôt que par un test de topologie. Le transport des six
espèces (`O₂, CO₂, N₂O, N₂, H₂O, agent`) se fait par flux amont avec sous-découpage
CFL, ce qui garantit la positivité des moles et la conservation globale exacte.

### 3.3 Vérification numérique (N1)

La vérification de code emploie la **méthode des solutions manufacturées** : une
solution analytique (oscillation amortie) est imposée à l'équation gouvernante, le
terme source correspondant est dérivé, et l'on mesure la décroissance de l'erreur
avec le pas. Deux estimateurs indépendants — régression log-log et formule de
Roache à trois maillages — donnent l'ordre observé. L'extrapolation de Richardson
et l'indice de convergence de grille (GCI, facteur de sécurité 1,25) fournissent
l'incertitude numérique `U_num`. Une garde méthodologique refuse de publier un GCI
pour une quantité qui n'est pas dans le régime asymptotique : ainsi le volume
courant délivré, qui est un extremum échantillonné, voit son `U_num` majoré par la
dispersion sur une plage de pas, avec motif déclaré, au lieu d'un ordre fallacieux.

### 3.4 Validation quantitative (N2)

La validation confronte la simulation à des mesures publiées via l'erreur de
comparaison `E = S − D`, opposée à l'incertitude de validation
`U_val = √(U_num² + U_entrée² + U_donnée²)`. Les données de référence, leur
incertitude et leur source sont figées dans un fichier versionné **avant** tout
calcul, ce qui interdit l'ajustement rétrospectif de la cible. Le critère
d'acceptation **normatif** (tolérance ISO) est traité séparément de l'erreur de
comparaison : confondre « le dispositif serait-il conforme ? » et « le modèle
reproduit-il la mesure ? » est une faute que le code rend impossible par
construction.

### 3.5 Propriétés formelles et qualité des tests (N4)

Les exigences temporelles (volume délivré à ±10 % après le troisième cycle,
pression de crête bornée, garde anti-hypoxique) sont exprimées en logique
temporelle de signal, dont la robustesse quantitative est **minimisée** par
recherche adverse (falsification). Les propriétés de la machine à états d'alarmes
sont vérifiées par énumération exhaustive. Enfin, la qualité de la suite de tests
elle-même est mesurée par **mutation** : de petites fautes sont injectées dans le
code et l'on vérifie que les tests les détectent.

## 4. Résultats

Les figures et tableaux ci-dessous sont tous produits par des scripts versionnés
(section *Figures* et `rapport.md`). On en retient les points saillants.

**Vérification.** L'ordre de convergence observé est de 1,00 par les deux
estimateurs, en accord avec le schéma d'Euler implicite ; l'extrapolation de
Richardson améliore le maillage le plus fin de plus de deux ordres de grandeur, et
le GCI sur le cas de référence est de l'ordre de 10⁻³ %. La vérification de code
est donc concluante.

**Commande.** Sur la grille compliance × résistance, l'écart au volume cible reste
inférieur à 0,15 % en boucle fermée, très en deçà de la tolérance de ±10 %
(EX-PERF-01). Les huit points de la grille d'essai publique (MHRA, alignée
ISO 80601-2-12) situés dans le domaine d'application de la tolérance y sont
conformes, la marge la plus défavorable valant 0,29.

**Validation.** C'est ici que le modèle révèle sa limite la plus instructive : en
boucle ouverte, son écart intrinsèque de volume (~0,7 %) est **plus faible** que
celui de trois des quatre postes commerciaux mesurés par Wallon (5 % à 12,5 %). Le
modèle est « trop bon », signe qu'il lui manque des mécanismes de perte réels
(compliance du soufflet, compressibilité du gaz, fuites). Ce constat est figé par
un test, afin qu'une amélioration future ne l'efface pas silencieusement.

**Performance.** Sur le circuit complet, le solveur soutient environ 2 600 pas de
1 ms par seconde de temps CPU au pire, soit ×2,6 le temps réel, grâce à la
réutilisation de la factorisation LU aux seules commutations de valve (EX-PERF-03).

**Qualité des tests.** Après renforcement des oracles, le score de mutation atteint
100 % sur les modules de conversion, de poumon et de transport (38 mutants injectés,
tous détectés).

## 5. Discussion

Le résultat le plus utile de ce travail n'est pas la conformité à une tolérance,
mais l'**écart de validation défavorable**. Qu'un modèle mécaniste soigné
sous-estime les pertes d'un dispositif réel est attendu : les mécanismes absents
(compliance des enceintes, compressibilité, retard des valves) dissipent tous du
volume. L'intérêt méthodologique est de l'avoir mesuré, déclaré et verrouillé par
un test, plutôt que masqué. Cela transforme une faiblesse en programme de travail :
les prochains raffinements ont une cible chiffrée.

La séparation stricte entre erreur de comparaison et critère normatif clarifie une
confusion fréquente. Le simulateur peut être « conforme » à une tolérance de
dispositif tout en s'écartant de la mesure d'un dispositif particulier : ce sont
deux affirmations distinctes, et les mélanger produirait un satisfecit trompeur.

Enfin, l'exigence de traçabilité — chaque constante validée doit citer une
référence de nature adéquate, chaque figure doit provenir d'un script — a un coût
d'ingénierie réel mais rend le travail **auditable**. C'est la condition pour qu'un
tiers puisse rejouer et réfuter, ce qui est le propre d'un résultat scientifique.

## 6. Menaces à la validité

**Validité interne.** Le principal risque est l'auto-confirmation : ajuster un
paramètre jusqu'à retrouver une valeur attendue. Il est contré en figeant les
données de référence avant calcul, en mesurant les incertitudes plutôt que de les
postuler, et en exigeant qu'un test de validation *puisse* échouer (plusieurs le
font délibérément sur des écarts fabriqués). La qualité des oracles est elle-même
contrôlée par mutation.

**Validité externe.** Les bancs publics disponibles portent sur des ventilateurs à
soufflet ou à turbine, alors que la référence est un piston : la comparaison n'est
défendable qu'en ordre de grandeur et en signe, jamais appareil par appareil. Les
paramètres de cohorte sont des ordres de grandeur de littérature, non des données
propriétaires du constructeur. La portée des conclusions est donc bornée au
contexte d'usage déclaré.

**Validité de conclusion.** Le débit de calcul dépend de la machine ; seuls le
verdict (pire débit supérieur au seuil) et les ordres de grandeur sont
transférables, et le contexte matériel est publié à chaque mesure. Le pas de
référence (1 ms) est celui auquel l'exigence est définie.

**Menace normative (N3).** Le niveau de preuve le plus élevé — reproduire les
tables d'essai normatives d'ISO 80601-2-13 — est **inatteignable** sans achat des
normes, dont les grilles ne figurent dans aucune source publique. Un substitut
public et déclaré (grille MHRA) est employé, sans être présenté comme une preuve de
conformité.

## 7. Travaux futurs

Trois directions découlent directement des limites mesurées. D'abord, **ajouter les
mécanismes de perte** manquants (compliance du soufflet et de son enceinte,
compressibilité du circuit, modèle de fuite), avec pour cible chiffrée le
rapprochement de l'écart de Wallon. Ensuite, ouvrir le **chemin de validation
matérielle** déjà conçu : le pont noyau/IHM et le format de trace horodatée
permettent de rejouer des formes d'onde enregistrées sur une machine réelle et de
les confronter au modèle dans la même interface. Enfin, si un accès aux normes
devient possible, **substituer la table normative** à la grille MHRA dans l'appareil
d'essai déjà en place, ce qui ferait passer le protocole du niveau de substitut
déclaré au niveau normatif.

## 8. Conclusion

Ce travail montre qu'un simulateur de poste d'anesthésie peut être traité comme un
**instrument de recherche crédible** dès lors que sa vérification numérique, sa
validation quantitative, ses propriétés formelles et la qualité de ses tests sont
établies par des artefacts exécutables et versionnés, et que ses limites — y
compris défavorables — sont déclarées et testées. La méthode importe ici davantage
que le modèle : elle est transférable à tout simulateur de dispositif dont on veut
qu'il supporte une conclusion, et non seulement qu'il illustre une intuition.
