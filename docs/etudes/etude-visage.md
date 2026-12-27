# Étude — le visage de Didier (dessin, animation, lumière, matériel)

**Statut : DÉCIDÉ le 22/11/2026 (David) — les 4 questions du §8 tranchées : pupille mobile, cyan, `default` = repos néon, feu vert V0 bis puis V1. Premier geste fait le même jour : lot « V1-images » (§10).** Demande de
David : « une étude complète sur le design du visage, avec des propositions ».
Modèle : Fable 5.2 (étude), trois agents de recherche web, une relecture contradictoire
(20 constats dont 2 bloquants, tous intégrés ; cette version est la réécriture).

Les planches sortent de [`visage/maquette_visage.py`](visage/maquette_visage.py), une maquette
qui dessine au format réel des matrices (yeux 8×8, bouche 24×16). Ce n'est pas du code de robot.

## 0. En bref

Le visage actuel n'a pas un problème de dessin, il a un problème de **vie** et de **cohérence** :

- les expressions récentes (famille « néon ») sont bien dessinées et se lisent de loin ;
- mais le visage est un **diaporama** : rien ne se combine (regard, clignement, émotion et
  parole sont figés ensemble dans chaque animation), il ne cligne que dans 2 expressions sur
  27, la bouche qui parle tourne en boucle de 800 ms sans lien avec la voix, et on passe d'une
  émotion à l'autre par un saut ;
- deux personnages cohabitent : l'anneau jaune de 2023 et le néon de 2026. **Après chaque
  réplique, la conversation renvoie le visage sur l'ancien** (elle envoie `stop`, qui affiche
  `default`) ;
- la luminosité est réglée à 5 %. Personne n'a mesuré ce que ça donne dehors, de jour, là où
  Didier doit jouer fin février.

| | Proposition | Coût | Ce que ça change |
|---|---|---|---|
| **P1** | **Visage paramétrique** : une expression = une dizaine de nombres au lieu d'un jeu d'images ; transitions glissées | logiciel ; dessin en sim, **cadence à valider sur le Pi** | émotion, regard, clignement et parole se combinent |
| **P2** | **Vie au repos et bouche qui suit la voix** ; un état « écoute » | logiciel | Didier a l'air vivant même immobile ; le passant sait quand parler |
| **P3** | **Charte** : un personnage, une couleur d'identité, des règles de trait | décision de David | fin des deux visages |
| **P4** | **Lumière de jour** : mesurer d'abord, puis limiter le courant et nommer deux réglages | une séance au banc + logiciel | la seule inconnue qui peut rendre le visage invisible en rue |
| **P5** | Diffuseur à face noire | à n'ouvrir que si la mesure condamne le blanc | contraste au soleil, mais très gourmand en courant |

Écarté pour février : changer de matériel (§6). La raison est le calendrier, le courant et la
mécanique à refaire — pas la lisibilité, que je n'ai pas pu établir.

**Mon avis** : P1 + P2 sont le vrai sujet. Deux préalables sur du matériel réel passent avant
tout code : combien d'affichages par seconde le ruban supporte (§5, P1), et ce que donne le
visage de jour (lot V0). **V0 touche au rail 5 V du Pi qui pilote les roues : il ne se fait que
roues neutralisées** (§7). Quatre questions pour David au §8.

![Le vocabulaire proposé](visage/proposition-vocabulaire.png)

Animation de dix secondes (repos qui cligne et regarde, écoute, réfléchit, parle, joie) :
[`visage/vie-du-visage.gif`](visage/vie-du-visage.gif). La bouche y suit un volume simulé.

Les étiquettes des planches sont accentuées pour la lecture ; dans le robot les noms restent
ceux d'aujourd'hui, sans accent (§5, P1).

## 1. Ce que le visage doit faire

1. **Dire où en est la conversation.** Un passant doit savoir sans explication si Didier
   l'écoute, réfléchit ou parle. Le visage a `reflechit` et `parle`, pas d'« écoute ».
   (L'anneau de LED du micro ReSpeaker peut aussi montrer d'où vient la voix ;
   `hardware/overview.md` demande déjà qu'il ne contredise pas le visage.)
2. **Porter le personnage.** Didier est « amoureux de tout », a des lubies, et ses bugs sont
   de la matière de jeu : émerveillement, tendresse et malice plus souvent que colère.
3. **Faire des numéros.** Cœur arc-en-ciel, cerveau, lèvres, personnages : des gags ponctuels.

Contrainte de scène : public à 3-15 m, de jour, souvent de côté.

## 2. L'existant

### 2.1 Matériel

| Élément | Constat | Source |
|---|---|---|
| Yeux | deux matrices WS2812 8×8, chacune dans une nacelle de 100 mm sur une tige ; un servo par nacelle, qui tourne **de gauche à droite seulement** | `gaze_control.py`, photo `eye-motor.jpg`, STL `plans/tete/eyes` |
| Bouche | six matrices 8×8 = 24×16, sur un cylindre à pans qui tourne avec le cou | `image_mapping.py`, plan de refonte |
| Pans de la bouche | trois panneaux de 8 colonnes ; les pans de côté font environ 49° avec celui de face. **Vu de face, seules les 8 colonnes du centre sont de face** | STL `plans/tete/mouth`, photo `mouth.jpg` |
| Pas des LED | 8,1 mm en largeur, 8,35 mm en hauteur sur la bouche (arrondi à 8,4 dans les calculs) ; **non relevé pour les yeux** | grilles STL de la bouche |
| Diffuseur de la bouche | plastique blanc imprimé avec grille : pixels carrés nets | photo `mouth.jpg` |
| Diffuseur des yeux | face blanche épaisse, **sans grille visible** : pixels probablement plus flous | photo `eye-motor.jpg` |
| Ruban | 1000 LED déclarées sur un seul GPIO du Pi 4 : visage 0-511, corps 513-673 | `robot_config.py` |
| Luminosité | 0,05 (5 %), **un seul réglage pour tout le ruban**, non conservé au redémarrage | `lights.py`, `interfaces.md` |
| Alimentation | les LED sont sur le même 5 V que le Pi 4 de contrôle | `hardware/overview.md` |

Les cotes viennent des modèles 3D, pas d'une mesure sur le robot.

La bouche est donc un **bandeau enroulé** : un spectateur de côté voit « son » pan de face.
C'est un atout pour la rue et une règle de dessin : l'essentiel au centre, les côtés prolongent.

⚠️ Dans la sim, l'URDF fait pivoter les nacelles en tangage et les rattache au torse : l'aperçu
des yeux orientables y est faux. À corriger avant de juger un « regard qui suit » en sim.

### 2.2 Catalogue

37 expressions dans `data/json/expressions.json`, dont 10 mires ; 127 PNG (dont 124 au premier
niveau : 44 yeux, 80 bouches), 15 qu'aucune expression n'utilise.

- **2023, « anneau jaune »** : `default`, `speak`, `voila`, `bored`, `upgrade`… Œil = anneau
  à trou carré, bouche = trait ou rectangle rayé. C'est l'expression **par défaut**.
- **2026, « néon »** : `repos neon`, `joie`, `colere`, `tristesse`, `surprise`, `reflechit`,
  `parle`, `amour neon`. Mieux dessinée, une couleur par émotion.

La conversation envoie les émotions de la seconde famille (`performance.py` : `happy` → `joie`,
`disgust` → `glitch total`…), mais son retour au calme passe par `stop`, que `Face` traduit en
`default`. **Le visage change de personnage à chaque fin de réplique.**

Autre chemin à connaître : « parle » passe aussi par le sujet `animation`, dont la séquence
`sequences/didier/parle.json` remue au hasard les servos des yeux, le cou et les bras.

Depuis T198 (26/12), la bouche a son propre sujet, `bouche` (écrit par `chat_node`) : `Face` joue la
bouche de « parle » tant que le son de sa voix joue (le lecteur audio le dit), même si une séquence tient `animation`. Yeux et corps
restent à l'expression en cours ; une expression qui parle déjà garde sa bouche.

![Avant / après](visage/avant-apres.png)

### 2.3 Moteur

`Face` (`didier_core/actions/face.py`) joue trois pistes d'images clés (œil gauche, œil droit,
bouche). Pas d'interpolation, pas de calques.

1. **Rien ne se combine.** Le regard existe (le trou de l'œil se décale dans une douzaine
   d'expressions) mais il est figé dans chaque animation : on ne peut pas le commander, ni
   l'ajouter à une émotion. Même chose pour le clignement.
2. **Peu de vie au repos.** `default` décale sa bouche de 3 LED et ses yeux d'un cran, sur un
   cycle de 5 s. Deux expressions clignent (`repos neon`, `repos glitch`).
3. **La parole est une boucle** de quatre bouches en 800 ms. La clé `follow audio` est admise
   dans les données, aucun comportement n'y est attaché.
4. **Les changements sont des sauts.**

Ce moteur est sain (testé, rechargement à chaud, aperçu sim). Il est fait pour des numéros
dessinés, pas pour un visage vivant.

### 2.4 Le ruban est partagé, et lent

Trouvé à la relecture, décisif pour la suite :

- chaque affichage (`show()`) émet les 1000 LED et **bloque environ 31 ms**
  (`fast_neopixel.py` : attente de fin de trame indispensable, incident du 13/07) ;
- le corps anime déjà le même ruban environ 10 fois par seconde (`chase me`) ;
- visage et corps sont traités l'un après l'autre dans le même nœud, toutes les 50 ms.

Un visage redessiné 20 fois par seconde **en plus** du corps demanderait jusqu'à deux affichages
de 31 ms par tranche de 50 ms : ça ne tient pas. La sim ne le verra jamais (son ruban est factice).

### 2.5 Lumière et courant

Calculé sur les PNG : pour chaque piste, l'image la plus chargée, à 20 mA par canal de couleur
à pleine puissance (valeur de fiche technique, non vérifiée sur ces matrices). C'est un pire cas.

| Expression | LED allumées | Courant à 100 % | à 5 % |
|---|---|---|---|
| `default` | 92 | 3,2 A | 0,16 A |
| `repos neon` | 124 | 4,3 A | 0,21 A |
| `tristesse` | 111 | 2,6 A | 0,13 A |
| `joie` | 146 | 5,7 A | 0,28 A |
| `colere` | 186 | 7,4 A | 0,37 A |
| `amour neon` | 291 | 10,0 A | 0,50 A |

Non comptés : le ruban du corps (160 LED) et le courant de repos des 1000 LED éteintes, inconnu
et à mesurer.

Le 5 V de ces LED est celui du Pi 4 de contrôle. `hardware/overview.md` est explicite : une
chute de ce rail redémarre le Pi 4, donc le nœud des roues, alors que la carte servo garde sa
dernière consigne — **les roues continueraient de tourner**, et le garde-fou matériel n'existe
pas encore. Le fusible de 10 A prévu (plan de refonte, D8) n'est pas posé, et ne protégerait
pas de ça. **Monter la luminosité du visage est donc une question de sécurité des roues**, pas
seulement de fusible.

Enfin, la lumière perçue dépend surtout du **vert** (luminance = 0,21 R + 0,72 V + 0,07 B).
`tristesse` est en bleu presque pur (0, 80, 255) : la moins lumineuse du catalogue.

## 3. Ce que dit la recherche

Rapports bruts dans [`visage/sources/`](visage/sources/). « Lu » = page ouverte par l'agent ;
« non vérifié » = vu dans un résumé de moteur de recherche. Les citations sont des paraphrases
d'agent, à rouvrir avant de les reprendre ailleurs.

**Quels traits comptent** (Kalegina et al., HRI 2018, lu : 17 visages d'écran, 50 participants,
images fixes) :

- retirer la **bouche** ou les **pupilles** rend le visage nettement moins sympathique et moins
  digne de confiance (« yeux morts », « robot sans âme », « surveillance ») ;
- des **paupières** dessinées qui coupent le haut de l'œil donnent un air « sournois » ;
- sourcils : plus mûr, plus intelligent ; joues : plus enfantin, plus féminin ;
- aucun ajout ne rend le visage plus aimé que le visage de base.
- Limite dite par les auteurs : images fixes ; un œil sans pupille qui cligne pourrait ne pas
  paraître « sans âme ».

**L'école inverse.** Cozmo (Anki) a des yeux sans pupille : d'après son cofondateur, les
pupilles le rendaient trop humain, et les animateurs ont retravaillé taille et proportion des
yeux (The Robot Report 2016, lu ; le retrait des pupilles lui-même est décrit par une page non
ouverte). Anki compense par l'animation : 536 animations selon son décompte (TechCrunch 2016,
lu). Son successeur Vector pilote ses yeux par **quelques paramètres interpolés** et environ
deux douzaines de préréglages, estimation de l'auteur d'une documentation communautaire (lue).
C'est l'architecture de P1.

**Yeux seuls ou visage entier** (Mishra et al. 2024, lu ; chiffres agrégés sur un visage humain
et deux visages de robot projetés) : 64 % d'émotions reconnues avec le visage complet, 51 % avec
les yeux seuls. La bouche aide surtout pour la joie, la tristesse et le neutre. Peur et surprise
se confondent, dégoût et colère aussi.

**Couleur et lumière** (Feldmaier et al. 2016, lu, 47 LED) : un affichage lumineux transmet
bien l'énergie (calme ou agité), mal le plaisir. La couleur seule est subjective et culturelle.

**Rythmes** (non vérifiés, points de départ) : 17 clignements par minute au repos, 26 en
parlant (Bentivoglio 1997) ; durée d'un clignement de 100 à 400 ms selon des sources qui se
contredisent ; un robot qui détourne le regard par moments paraît réfléchir (Andrist et al.
2014, résumé lu, sans chiffres).

**Bouche** (non vérifié, et mesuré sur des têtes 3D réalistes, pas sur des personnages
stylisés) : une bouche qui articule trop est préférée à une qui articule trop peu, et une
intensité juste compte plus qu'une synchronisation exacte. Un projet de visage à matrices LED
(ProtOpenSource, lu) se contente de 5 états de bouche avec un micro.

**Bibliothèque** : FluxGarage RoboEyes (lu, GPL-3.0) fait des yeux en rectangles arrondis avec
humeurs, clignement et regard, pour petits écrans Arduino. Non réutilisable ici (C++ pour
microcontrôleur, licence, pas de bouche), mais le modèle est le même.

**Ce que la recherche ne dit pas** : rien sur des yeux en matrice 8×8, rien sur la lisibilité
d'un visage LED à 10 m en plein jour. Les principes de masque et de marionnette n'ont pas été
sourcés : je ne les invoque pas.

## 4. Lisibilité : distance, jour

### 4.1 Distance

Géométrie seule, avec le pas de la bouche :

| Distance | Une LED (8,4 mm) | Une matrice d'œil (≈ 67 mm) | La bouche (134 mm de haut) |
|---|---|---|---|
| 3 m | 9,6′ | 1,3° | 2,6° |
| 8 m | 3,6′ | 29′ | 58′ |
| 15 m | 1,9′ | 15′ | 31′ |

(′ = minute d'arc.) Je n'ai **pas de seuil perceptif sourcé** pour dire à quelle distance un
détail cesse de se lire. Les règles de fabricants d'afficheurs vont de 7,7 m (Daktronics,
« distance optimale », lu) à 25 m (non vérifié) pour ce pas, et se contredisent. Seule une photo
à distance tranchera.

![Taille apparente](visage/lisibilite-distance.png)

Ce que cette planche montre honnêtement : **à 15 m, les dessins actuels de la famille néon se
lisent aussi bien que les miens**. Le gain de la proposition n'est pas dans l'image fixe.

### 4.2 Jour

Lu : un écran d'intérieur fait 350 à 500 cd/m², un affichage côté rue en demande 8 à 12 fois
plus (Samsung). Aucune mesure publiée de la luminance d'une matrice WS2812 n'a été trouvée.

Ordre de grandeur calculé, **hypothèse et non mesure** : avec les intensités de fiche technique
(vert 1,1 à 1,4 cd, bleu 0,2 à 0,4 cd à 20 mA, non vérifié) rapportées à une case de 8,4 mm, une
zone cyan ferait 18 000 à 25 000 cd/m² à 100 % avant diffuseur, donc environ 1 000 à 5 %. La
perte du diffuseur blanc imprimé est inconnue. Si l'ordre de grandeur est bon, 5 % est un
réglage d'intérieur, et il faudrait monter nettement pour la rue.

Le diffuseur blanc renvoie la lumière ambiante : au soleil le « noir » du visage devient gris
clair. Un diffuseur à face noire corrige ça (argument de vendeur, Adafruit, lu), mais les
plaques de ce type ne laisseraient passer que 13 à 18 % de la lumière (non vérifié). Avec le
calcul ci-dessus cela donne 2 400 à 4 600 cd/m² **à 100 %** : le bas de la cible, à un courant
que le rail ne peut pas fournir aujourd'hui.

## 5. Propositions

### P1 — Visage paramétrique

Une expression devient un réglage d'une dizaine de nombres :

- **œil** : largeur, hauteur, arrondi, paupière du haut (ouverture, pente), paupière du bas
  (ouverture, bombé), pupille (taille, position), couleur ;
- **bouche** : largeur, courbure, ouverture, arrondi en « o », couleur.

1. **Calques.** Expression de fond + regard + clignement + ouverture de bouche s'additionnent.
2. **Transitions.** Passer de « repos » à « joie » = faire glisser les nombres en 250 ms.
3. **Quart de pixel.** Un bord qui tombe au milieu d'une LED l'allume à moitié :

![Regard au quart de pixel](visage/regard-sous-pixel.png)

   Deux réserves : à 5 % il ne reste qu'une douzaine de niveaux par couleur, les demi-teintes
   s'écrasent ; et le diffuseur des yeux, sans grille, floute peut-être déjà tout. À voir sur
   le robot.

**Pupille ou œil plein ?**

![Deux grammaires d'œil](visage/grammaires-oeil.png)

Je recommande **l'œil plein avec une pupille sombre mobile**, qui disparaît quand les paupières
se ferment beaucoup (joie, colère, dodo). La recherche sur les visages d'écran pénalise l'absence
de pupille ; la pupille donne un regard vers le haut et le bas et des micro-mouvements que les
servos des nacelles ne font pas ; c'est la continuité de l'anneau actuel. Paupières **ouvertes au
repos**. Cozmo prouve que l'œil plein marche aussi, avec beaucoup d'animation : c'est un choix
de personnage, donc de David.

**Contrats — ce qui ne doit pas bouger :**

- les noms restent en minuscules sans accent (règle `MOTIF_NOM_ENTREE` de `theatre_contrats`) et
  **les noms existants sont gardés** : `joie`, `colere`, `tristesse`, `surprise`, `reflechit`,
  `parle`, `amour neon`, `repos neon`. Nouveaux : `ecoute`, `emerveille`, `malice`, `dodo` ;
- les préréglages vivent **dans `expressions.json`** (une entrée à paramètres au lieu de pistes
  d'images), sinon ils disparaissent de la télécommande et de la page scène, qui construisent
  leur catalogue sur ce fichier ;
- `default` devient le repos néon : c'est ce qui supprime le changement de personnage en fin de
  réplique, sans toucher à la conversation ;
- `glitch total` (réponse à `disgust`) reste un numéro dessiné : un bug joué, c'est le personnage.

**Préalable sur le Pi, avant la spec** : mesurer la cadence réelle du ruban, puis passer à
**un seul affichage par tranche de 50 ms, commun au visage et au corps**. Piste de gain à
vérifier : déclarer 674 LED au lieu de 1000 (le dernier indice utilisé est 673) raccourcit
chaque trame d'un tiers.

**Ce que P1 supprime, à terme** : les PNG des expressions remplacées, après validation de chaque
remplaçante par David. Le lecteur d'images clés reste pour les numéros et les mires.

### P2 — Vie au repos, bouche qui suit la voix

Sur les expressions paramétriques seulement (jamais sur une mire ni un numéro) :

- **clignement** : toutes les 3 à 4 s au repos, plus souvent en parlant ; fermeture vive,
  réouverture plus lente ;
- **petits déplacements du regard** toutes les 1 à 2 s ;
- **regard qui suit** : quand le suivi a une cible, la pupille part vers elle avant la nacelle,
  plus lente (choix de mise en scène, non sourcé). Suppose de régler d'abord le conflit avec la
  séquence `parle.json`, qui agite les nacelles au hasard ;
- **respiration** : variation lente et faible de l'intensité **des pixels du visage**, pas du
  réglage de luminosité du ruban, qui est commun au corps et à la télécommande.

**Bouche**, en deux marches :

1. **syllabes simulées** : tant que l'état est `parle`, l'ouverture suit un rythme irrégulier
   de 3 à 5 battements par seconde. Aucun lien avec le son, et déjà mieux qu'une boucle ;
2. **volume réel** : la machine qui joue la voix publie son volume, le visage ouvre en
   proportion. Le son part du Pi vision, le visage est sur le Pi robot : retard à caler. À
   n'ouvrir que si la marche 1 ne suffit pas.

**États de conversation** : `ecoute` (yeux agrandis, bouche petite, vert), `reflechit` (regard
en haut de côté, un œil plus petit, ambre), `parle` (cyan, bouche active). L'ajout de `ecoute`
touche `didier_vision`.

### P3 — Charte

1. **Un seul personnage** : mêmes yeux, même bouche partout.
2. **Une couleur d'identité : le cyan.** Déjà celle de `repos neon` et `parle`, complémentaire
   de l'orange du corps, et riche en vert.
3. **La couleur est un accent, pas le message.** L'émotion se lit en forme ; la couleur
   confirme. Accents : rose (amour), rouge (colère), bleu clair (triste), blanc chaud
   (émerveillé), vert (écoute), ambre (réflexion).
4. **Toute couleur contient du vert.** Le « triste » passe de (0, 80, 255) à (70, 150, 255).
5. **Trait de 2 LED au moins**, formes pleines plutôt que contours : une marge de prudence pour
   la distance et le jour, à confirmer par la mesure.
6. **La bouche occupe la largeur** : 16 à 22 colonnes sur 24 pour les expressions courantes (David, 22/11 : « la largeur possible de la bouche est moins utilisée » ; remplace la règle des 12 colonnes du centre). Les pans de côté prolongent le dessin.
7. **Budget de lumière** : une expression de fond sous 160 LED allumées. Les douze proposées
   font 40 à 160 LED, soit 0,8 à 4,8 A à 100 %, contre 2,6 à 10 A aujourd'hui.
8. **Les numéros restent des numéros**, appelés exprès.

Émotions : repos, joie, émerveillé, amour, triste, colère, surprise, malice, dodo, plus les
trois états de conversation. Pas de peur ni de dégoût dessinés à part.

### P4 — Lumière de jour

1. **Mesurer** (lot V0), roues neutralisées.
2. **Limiteur de courant** : avant chaque affichage, estimer le courant de l'image (visage **et**
   corps) et réduire l'intensité des pixels si elle dépasse le budget. Budget = une valeur du
   cahier de câblage, fixée avec la refonte électrique. Sans limiteur, pas de montée de luminosité.
3. **Deux réglages nommés**, « intérieur » et « rue de jour », **conservés au redémarrage**
   (aujourd'hui la luminosité retombe à 5 %).

### P5 — Diffuseur à face noire

D'après le calcul du §4.2, il demanderait presque toute la puissance des LED. **Je ne le propose
donc pas en l'état.** À rouvrir seulement si V0 montre que le blanc ne passe pas de jour, et
après la refonte électrique (rail des LED séparé de celui du Pi). Repère de prix lu : 5,95 $ la
plaque 260 × 130 mm chez Adafruit (réf. 4749, en rupture le 22/11).

## 6. Matériel plus fin : pas pour février

![Même dessin, pas deux fois plus fin](visage/resolution-double.png)

À pas deux fois plus fin les courbes sont plus douces ; de près c'est nettement plus joli. Je ne
sais pas dire à partir de quelle distance la différence cesse de compter.

| Option | Pour | Contre | Prix lu |
|---|---|---|---|
| WS2812 au pas de 4 mm | même pilotage, même logiciel | **aucune référence trouvée** (la 16×16 flexible d'Adafruit fait 160 mm, donc un pas de 10 mm, plus gros que l'actuel) ; 4 fois plus de LED, de courant et de temps de trame | — |
| Panneaux HUB75 64×32 P3 | très fin, bon marché | modèles d'intérieur, luminance non lue ; nappe de données parallèle **à travers le cou qui tourne** ; autre bibliothèque de pilotage | 22,99 à 25,99 $ (Waveshare), 44,95 $ (Adafruit 2279) |
| Écrans ronds pour les yeux | yeux réalistes | 33 mm de diamètre ; luminance non lue ; **change le personnage** | 16,20 £ (non vérifié) |

Verdict : **non pour février**, pour trois raisons qui ne dépendent pas de la perception : le
calendrier (cap fiabilité et autonomie), le rail 5 V qui ne supporte déjà pas l'existant à
pleine puissance, et la mécanique à refaire (nacelles, cylindre, passage du cou). Le visage
paramétrique se dessine tel quel sur une matrice plus fine le jour où on en voudra.

Écartés aussi : sourcils mécaniques (un servo de plus près du public) ; reprendre RoboEyes.

## 7. Plan

| Lot | Contenu | Où | Vérification | Modèle |
|---|---|---|---|---|
| **V0** | Mesure de jour, **roues neutralisées** (voir ci-dessous) | robot ou banc témoin, dehors | photos + tableau dans cette étude | Opus |
| **V0 bis** | Cadence réelle du ruban : durée d'un affichage, effet de 674 LED au lieu de 1000, un seul affichage par tranche | Pi 4, banc | chiffres dans cette étude | Opus |
| **V1** | Spec, puis module pur de rendu paramétrique + préréglages dans `expressions.json`, branché sous `Face` ; `default` = repos néon | `didier_core`, sim | tests à valeur gravée ; aperçu `face_sim_node` ; planche validée par David | spec Fable, code Opus |
| **V2** | Vie au repos, transitions, syllabes simulées, état `ecoute` | `didier_core`, `didier_vision`, sim puis Pi | épreuve sim : un état par tour de parole ; **nombre d'affichages par seconde tenu sur le Pi, corps animé** | Opus |
| **V3** | Limiteur de courant, réglages nommés et conservés | `didier_core` | test : aucune image au-dessus du budget ; mesure réelle | Opus |
| **V5** | Retrait des expressions remplacées et des PNG inutilisés | `data/`, tests | suites `didier_core` vertes : `test_visuels_png.py` et `test_rechargement.py` gravent des noms de PNG, dont des orphelins, à mettre à jour dans le même lot | Opus |

**Protocole V0, sécurité d'abord.** Le rail des LED est celui du Pi qui commande les roues.

- puissance moteurs coupée ou roues hors sol, règles de `CLAUDE.md` (racine) ;
- paliers 5, 10, 15, 20, 30 %, en commençant par l'expression la moins chargée ; pas de
  `colere` (son éclair fait un saut de courant) ni de `amour neon` au-dessus de 20 % ;
- à chaque palier : courant du rail 5 V, tension aux bornes du Pi, `vcgencmd get_throttled` ;
  **arrêt au premier signe de sous-tension** ;
- relever aussi le courant ruban éteint ;
- photos à 3, 8 et 15 m, à l'ombre et au soleil, exposition manuelle (l'auto-exposition a déjà
  trompé une calibration) ; même protocole pour la bouche et pour un œil.

V1 peut s'écrire sans attendre V0. V0 bis passe **avant la spec V1** ; V0 avant V3. La sim doit
marcher à la fin de chaque lot.

À surveiller : les séquences enregistrées appellent des expressions par leur nom (aucun nom ne
disparaît sans remplaçant) ; l'arbitrage visage/tête (`etude-arbitrage-actionneurs.md`) reste la
règle — la vie au repos est un calque du visage, pas une source de plus.

## 8. Questions pour David

1. **Pupille** : œil plein avec pupille mobile (ma recommandation), ou œil plein sans pupille ?
2. **Couleur** : cyan comme couleur de Didier, les autres en accents ?
3. **L'ancien visage jaune** : `default` devient le repos néon ?
4. **Feu vert** pour V0 bis puis V1, et une date pour V0 ?

## 9. Limites

- Aucune mesure sur le robot : ni luminance, ni courant, ni cadence, ni lisibilité de jour.
- Pas de seuil de lisibilité sourcé : toutes les affirmations de distance sont géométriques.
- La maquette juge la forme, pas le diffuseur, le halo des LED la nuit ni le soleil ; ses
  proportions ne sont pas celles du robot (yeux bien plus écartés et plus hauts).
- Le pas et le diffuseur des yeux n'ont pas été relevés.
- Les rythmes (clignement, parole) viennent de résumés non ouverts.
- Les dessins sont un point de départ réglable : c'est David qui dira si « malice » ou
  « triste » sont justes.

## 10. Lot V1-images (22/11) — le nouveau visage en images, sans changer le moteur

En attendant le moteur paramétrique, le visage v2 est posé **dans les données** :
[`visage/generer_visuels.py`](visage/generer_visuels.py) dessine chaque image avec la maquette et
réécrit les pistes de 13 expressions dans `data/json/expressions.json`. Rejouable à l'identique.

- **Remplacées, noms gardés** : `default` (devient le repos cyan : fin du visage jaune après
  chaque réplique), `repos neon`, `joie`, `colere`, `tristesse`, `surprise`, `reflechit`,
  `parle`, `amour neon`. Conversation, télécommande, séquences et page scène inchangées.
- **Nouvelles** : `ecoute`, `emerveille`, `malice`, `dodo` — branchées sur rien pour l'instant.
- **Clignements** : repos (simple puis double), tristesse (lent), écoute ; l'œil fermé est un
  trait de 2 LED, jamais du noir.
- **Images** : 89 PNG `v2-*` ajoutés ; les anciens restent (retrait = V5).
- **Supprime** : rien.

Planche image par image : [`visage/planche-v2.png`](visage/planche-v2.png).

## 11. Glitchs et micro-bugs (22/11, proposé — demande de David)

David : « étudie des glitchs LED également, des micro-bugs, ça rend pas mal, et ça alimente mon
scénario ». Maquette : [`visage/maquette_glitchs.py`](visage/maquette_glitchs.py).

![Catalogue des micro-bugs](visage/glitchs-catalogue.png)

Animation de 14 s — la tension monte, les micro-bugs se rapprochent, le bug éclate, Didier se
remet : [`visage/glitchs-tension.gif`](visage/glitchs-tension.gif) (la barre orange est la tension).

### 11.1 Trois échelles, trois rôles

| Échelle | Durée | Ce que c'est | Qui décide |
|---|---|---|---|
| **Micro-bug** | 50 à 300 ms, une zone, quelques LED | une **texture** : l'expression reste lisible, ce n'est pas un événement | personne : tiré au hasard, à un rythme fixé par la tension |
| **Accroc** | 0,3 à 1 s, visible de loin | un **signe** : dérive de couleur, œil en retard, gel | une séquence, la conversation ou le sélecteur, à l'unité |
| **Bug joué** | 3 à 15 s | une **scène** : le catalogue de [`etude-improvisation.md`](etude-improvisation.md) §2 | le sélecteur, avec annonce, veto et plafonds |

Les micro-bugs ne remplacent donc pas les bugs joués : ils les **préparent** et les **prolongent**.

### 11.2 Le catalogue

Onze effets, tous des calques : ils abîment l'image en cours, quelle que soit l'expression.

| Effet | Portée | Sens possible |
|---|---|---|
| pixel chaud, pixel mort, neige | de près (une LED) | usure, fatigue, parasites |
| ligne décalée, saut, bloc | de près à moyen | déchirure, sursaut, mémoire qui se mélange |
| balayage | de près | vieil écran |
| couleurs séparées | de loin | surcharge, émotion trop forte |
| baisse (un œil ou la bouche faiblit) | de loin | il s'éteint, il faiblit |
| dérive de couleur | de loin | « ce n'est plus tout à fait lui » |
| œil en retard | de loin | un œil qui cligne seul : fatigue, ou clin d'œil raté |

Réserve honnête : les effets à une LED ne se lisent que de près (une LED à 15 m fait 1,9′). En
rue ils seront vus par le premier cercle, à 3-5 m — là où se joue la rencontre. Pour porter loin,
ce sont les quatre derniers qui comptent.

### 11.3 Ce que ça apporte au scénario

1. **Un thermomètre.** Une grandeur interne, la **tension** (0 à 1), règle la fréquence des
   micro-bugs : un toutes les 8 à 12 s au calme (réglage de David du 22/11 : « un peu plus
   prononcé au calme »), plusieurs par seconde quand ça chauffe. Ce qui
   la fait monter est un choix d'écriture : émotion trop forte (amoureux → surchauffe), durée de
   jeu, contradiction, foule. Le public voit Didier « monter » avant qu'il ne dise rien.
2. **L'annonce du bug, dans la fiction.** L'étude improvisation impose 2 s d'annonce avant tout
   bug joué, pour que David puisse refuser. Une rafale de micro-bugs **est** cette annonce :
   David la voit sur le visage sans regarder la télécommande, et le public la reçoit comme un
   présage.
3. **La retombée.** Après un bug, des micro-bugs de plus en plus rares : « il se remet ». Un bug
   n'est plus un interrupteur, il a une queue.
4. ~~Le lapsus~~ (un éclair d'une autre émotion) : **écarté par David le 22/11**, « trop
   compliqué à comprendre » ; à reconsidérer plus tard.
5. **Une signature par état**, au lieu du hasard pur : amoureux → pixels roses qui débordent ;
   triste → pixels morts, baisse ; en colère → lignes déchirées ; fatigué → œil en retard.
6. **Les vraies défaillances dans la même langue** — **retenu par David le 22/11, à condition
   qu'il puisse faire la différence, et en incluant les animations LED du corps** (§11.7).

### 11.4 Garde-fous

- **Photosensibilité.** Règle WCAG 2.3.1 (page du W3C lue le 22/11) : pas plus de **trois flashs
  par seconde**, un flash étant un aller-retour de luminance d'au moins 10 % ; l'exception ne vaut
  que sous un quart d'un champ de vision de 10°. Or un enfant à 1 m voit la bouche sous environ
  11° × 8° : de près, le visage **est** ce champ. Donc : jamais plus de 3 changements pleine zone
  par seconde, jamais de flash en rouge saturé, et un micro-bug touche une seule zone et moins
  d'un dixième de ses LED. À vérifier à cette aune : la boucle `glitch total` actuelle (4 images
  pleine face par seconde).
- **L'état de conversation reste lisible** : pas de micro-bug pendant la demi-seconde qui suit un
  passage écoute / réflexion / parole ; un micro-bug dure 6 images au plus.
- **Jamais sur une mire** de calibration ni sur un numéro dessiné.
- **STOP IMPRO et « stop » mettent la tension à zéro**, comme pour les bugs joués.
- **Joué ou réel ?** Chaque micro-bug est tiré d'une graine et écrit au journal avec sa cause. Un
  défaut d'affichage qui n'est pas au journal est une vraie panne (il y en a eu une, le 13/07).
- **Courant** : au plus quelques LED blanches en plus ; couvert par le limiteur de P4.
- **Cadence** : un micro-bug ajoute des affichages du ruban ; il passe par l'affichage unique par
  tranche de 50 ms (lot V0 bis).

### 11.5 Réalisation

Le calque travaille sur l'image de chaque zone juste avant son envoi au ruban : il marche avec le
moteur d'images **actuel**, sans attendre le visage paramétrique.

| Lot | Contenu | Vérification |
|---|---|---|
| **G0** | module pur des 12 effets + tirage à graine dans `didier_core`, branché sous `Face` ; sujets relatifs `face_tension` (0 à 1, latché, périmé) et `face_glitch` (un accroc à l'unité) | tests à valeur gravée (graine fixe → image attendue) ; aperçu sim ; règle des 3 flashs testée |
| **G1** | le sélecteur publie la tension ; l'annonce d'un bug joué devient une rafale ; retombée | épreuve IMPRO : rafale vue avant chaque bug non ordonné, tension nulle après STOP IMPRO |
| **G2** | signatures par émotion, signatures des défaillances réelles avec la marque réservée (§11.7), calque étendu au ruban du corps | visuel de David en sim, puis sur le robot |

À terme les boucles dessinées `repos glitch`, `fuzz` et `glitch total` laissent la place au calque
(lot V5) ; rien n'est supprimé avant.

### 11.6 Décisions de David (22/11)

1. Au calme : **un peu plus prononcé** — un micro-bug toutes les 8 à 12 s.
2. Lapsus : **non pour l'instant**, trop difficile à comprendre ; peut-être plus tard.
3. Vraies pannes dans la langue des glitchs : **oui**, s'il peut faire la différence, et **le
   ruban du corps en fait partie**.

### 11.7 Joué ou réel : comment David fait la différence

David bouge pendant le jeu (22/11) : un témoin fixe ne marche pas. La différence doit se lire **de
partout, sur le visage et sur le ruban du corps**.

Résultat complet, 31 s — calme, montée, bug joué, retombée, puis une vraie panne de réseau et son
retour : [`visage/glitchs-resultat.gif`](visage/glitchs-resultat.gif).

**La marque de panne réelle**, réservée, jamais utilisée par le jeu :

- **visage** : les coins de la bouche s'allument en ambre (deux sont sur les pans de côté, donc
  visibles de profil) et le coin haut de chaque œil aussi. Ces six LED sont **toujours éteintes**
  dans toutes les expressions (les formes ont des coins arrondis) : allumées, elles ne peuvent
  vouloir dire qu'une chose ;
- **corps** : **tout le ruban d'un coup** bat en ambre, « toc-toc… pause », toutes les 2 s. Il
  fait le tour du torse, donc se voit de dos. Aucune animation du corps ne s'allume entière en
  même temps.

Pour le public, ce sont des pixels de plus et un corps qui palpite. Toi, tu sais.

| | Bug joué, micro-bug | Vraie panne |
|---|---|---|
| **Marque** (coins ambre + corps toc-toc) | **jamais** | **toujours**, tant que la panne dure |
| Allure | **scintille** : des éclats qui vont et viennent | **s'installe et tient** : une signature fixe |
| Montée | précédé de micro-bugs de plus en plus serrés | arrive d'un coup |
| Durée | 15 s au plus | tant que la panne dure, puis retour net |
| Coulisses | « BUG JOUÉ : … » | « PANNE : réseau » |

**Pourquoi c'est sûr** : la marque est dessinée **par-dessus tout le reste**, par un seul module
qui n'écoute que la détection des pannes. Le répertoire, la conversation et le sélecteur ne
peuvent pas l'allumer. Deux tests le gravent : aucune image du dossier ne contient de LED allumée
aux six coins réservés, et aucune animation du corps n'allume tout le ruban en même temps.

**Le ruban du corps** suit les règles du visage : un micro-bug sur trois y fait sauter
l'animation ; un bug joué l'emballe (couleurs au hasard, segments qui sautent) ; une panne réelle
y pose sa couleur et sa vitesse, plus la marque.

Signatures de départ, à affiner avec David au visuel :

| Panne réelle | Visage | Corps |
|---|---|---|
| réseau perdu (la tête ne répond plus) | glisse au violet et y reste | animation ralentie, violette |
| oreille en panne (micro, reconnaissance vocale) | les yeux faiblissent | animation pâlie |
| batterie basse | pixels morts de plus en plus nombreux | le ruban s'éteint par un bout |

Photosensibilité : 2 battements toutes les 2 s, sous la règle des 3 flashs par seconde.

## 12. Un tout cohérent : les numéros, les pictogrammes, le corps (27/11, proposé)

David (27/11) : reprendre **toutes** les animations dans le nouveau dessin ; les numéros peuvent
être totalement décalés, mais il faut une cohérence générale — Scooby-Doo l'a amusé, sans avoir
de sens. Recherche : [`visage/sources/brut-symboles-bd-et-gags-robots.md`](visage/sources/brut-symboles-bd-et-gags-robots.md).
Dessins : [`visage/pictos.py`](visage/pictos.py).

![Propositions de pictogrammes](visage/pictos-propositions.png)

### 12.1 La règle de cohérence

**Tout ce qui s'affiche sur Didier vient de l'un de ses trois mondes**, et de rien d'autre :

| Monde | Ce que c'est | D'où ça sort |
|---|---|---|
| **Lui** | ses émotions, et les symboles de bande dessinée qui les grossissent : yeux en spirale, en croix, en étoile, en cœur, note de musique, ampoule, zzz, gros mot en signes | la grammaire du manga et de la BD (lue : spirale = vertige, croix = K.O., étoiles = émerveillement, cœurs = coup de foudre) — comprise sans un mot, de loin |
| **Sa machine** | Didier est une âme hébergée par une start-up d'éternité en faillite : mise à jour 3/47, « 404 », réseau perdu, batterie, sablier, envoi dans le nuage, l'âme qui s'échappe | l'univers des séquences existantes (`appel-eternel-life`, `upload-cerveau`, `access-internet`) et les bugs joués |
| **Sa quête** | il cherche un endroit et les passants savent où : boussole affolée, flèches, porte, mode ange, mode diable, oui / non | le spectacle ; **la flèche montre la direction que le passant vient d'indiquer** |

Un gag « décalé » est le bienvenu s'il entre dans un de ces mondes. Scooby-Doo n'entre dans aucun.

**Le dessin** suit la charte du §5 (P3) : trait néon de 2 LED, une couleur par image (deux au
plus), fond noir. Les yeux restent les yeux de Didier, ou deviennent **un symbole** (jamais une
image). La bouche sert d'écran aux pictogrammes et aux mots courts (police de 3 × 5 LED : 6
caractères, ou 3 en grand).

Ce que la recherche ajoute et que je retiens : les petits robots les plus attachants ne le sont
pas par leurs émotions de base mais par leurs **petites faiblesses** (le faux rhume d'EMO est cité
comme son moment le plus touchant) et par leurs **réactions à ce qu'on leur fait** (caresse,
approche). Pour Didier : rougir quand on s'approche, éternuer en glitch. À garder pour plus tard,
ça demande du code.

### 12.2 Ce que devient chaque ancienne expression

Les noms restent (47 séquences et les touches de la télécommande les appellent).

| Nom actuel | Aujourd'hui | Devient | Monde |
|---|---|---|---|
| `speak`, `speak loop` | bouche rayée jaune | le « parle » v2 | lui |
| `voila` | idem | « des étoiles plein les yeux » | lui |
| `bored` | idem | « ennui » (yeux mi-clos, regard de côté) | lui |
| `default red`, `speak red`, `repos braise` | yeux rouges | **mode diable**, au repos et parlant (yeux à cornes) | quête |
| `sexy` | lèvres réalistes | « bisou » (lèvres au trait, yeux en cœur) | lui |
| `love` | cœur arc-en-ciel | « grand amour » (un cœur qui bat sur toute la bouche) | lui |
| `brain` (séquence `upload-cerveau`) | cerveau rose | « envoi dans le nuage » (l'âme monte), yeux à auréole | machine |
| `upgrade` | losange violet | « mise à jour 3/47 », la barre avance | machine |
| `internet` | globe bleu | « il cherche le réseau » | machine |
| `warning` | rond violet | triangle « attention », yeux en point d'exclamation | machine |
| `scooby-doo` | trois personnages | **à décider** : je propose « l'âme s'échappe » (le fantôme) — c'est le seul lien qui reste avec Scooby-Doo, et il entre dans la machine | machine |
| `fuzz`, `repos glitch`, `glitch total` | bruit dessiné | images tirées du calque de glitchs (§11), sous la règle des 3 flashs | machine |
| `off` | noir | inchangé | — |

Nouvelles, sans touche pour l'instant : `etourdi`, `ko`, `idee`, `chante`, `gros mot`, `404`,
`batterie`, `patientez`, `boussole`, `fleche gauche / droite / haut`, `porte`, `ange`, `oui`, `non`.

### 12.3 Le corps — cyan, et toujours en mouvement

**Correction du 27/11** : la proposition disait « le corps reste orange ». C'était une erreur de
ma part : l'orange est la **peinture** de la carrosserie ; le ruban de LED du corps est **déjà
cyan** (`chase me`). Le corps garde donc le cyan, la couleur de Didier ; la carrosserie orange
fait le contraste, et l'ambre des vraies pannes (§11.7) ressort d'autant mieux.

David (27/11) : « il faut que ça puisse bouger, c'est tout l'intérêt des LED RGB ». **Aucune
animation du répertoire n'est plus fixe** ; tout est fait en données, avec les mouvements que
le moteur sait déjà faire (chenillard, comète, pulsation, scintillement, arc-en-ciel).
Aperçu (approché) : [`visage/corps-animations.gif`](visage/corps-animations.gif).

| Animation du corps | Avant | Maintenant | Monde |
|---|---|---|---|
| `default`, `default dark` | chenillard cyan / violet | inchangé | lui |
| `speak` | pulsation bleue | pulsation **cyan** | lui |
| `scan`, `transfer` | arc-en-ciel puis vert / rouge | **comète cyan** puis scintillement / pulsation cyan | machine |
| `comet` | appelée par 2 séquences, **jamais définie** | comète cyan | machine |
| `devil` | rouge **fixe** | pulsation rouge puis chenillard rouge | quête |
| `amour` *(nouveau)* | — | scintillement puis pulsation roses | lui |
| `colere` *(nouveau)* | — | scintillement puis pulsation rouges | lui |
| `ange` *(nouveau)* | — | scintillement or | quête |
| `dodo` *(nouveau)* | — | pulsation bleue | lui |
| `fete` *(nouveau)* | — | comète, chenillard et scintillement arc-en-ciel | lui |
| `trip`, `color cycle`, `heidi` | arc-en-ciel | inchangés : ce sont des fêtes | lui |
| `test`, `test2` | essais | inchangés, hors répertoire | — |

Règle : l'arc-en-ciel est réservé à la fête, l'ambre aux vraies pannes, le rouge au diable et à
la colère, l'or à l'ange, le rose à l'amour, le cyan à Didier et à sa machine.

⚠️ Deux séquences de l'ancien spectacle (`eternel-show/seq1.json`, `seq2.json`) appellent les
lumières `tata` et `tutu`, qui n'existent nulle part : le robot les ignore (erreur au journal).
Non corrigé, faute de savoir ce qu'elles devaient être.

### 12.4 Décisions de David (27/11)

1. Les trois mondes : **oui**, c'est la cohérence voulue.
2. `scooby-doo` → le fantôme, **à juger sur le résultat**.
3. Tous les pictogrammes gardés (« le design est cohérent ») ; à voir à l'usage.
4. Le corps doit **bouger** (voir §12.3, et la correction cyan).

Appliqué le 27/11 (branche `visage-coherent`) : **59 expressions** au dessin v2 — les 18
anciennes migrées sous leur nom, 28 nouvelles — et 12 animations du corps. Oui / non sont un
**✓ vert** et un **✗ rouge** plutôt que des mots (lisibles de loin, sans langue ; le « N » à
3 LED de large se lisait « H »). Planche de contrôle, image par image :
[`visage/planche-complete.png`](visage/planche-complete.png) (`planche_expressions.py`).

### 12.5 Comment ils sortent

David (27/11) : « à l'usage ce n'est pas clair comment ils peuvent sortir ». Aujourd'hui, une
expression peut être déclenchée par cinq chemins ; seuls les deux premiers marchent déjà pour
les nouvelles :

| Chemin | Qui décide | Les nouvelles expressions | État |
|---|---|---|---|
| **Page scène** (liste des expressions) | toi, à la main | toutes, dès le déploiement : la liste est lue dans `expressions.json` | **marche** |
| **Séquences** (`data/json/sequences`) | toi, à l'écriture | toutes ; les 47 séquences existantes prennent le nouveau dessin sans rien changer | **marche** |
| **Conversation** : l'émotion que donne le LLM à chaque réplique, et les didascalies (`*rit*`, `*soupire*`) | Didier | aujourd'hui 6 émotions seulement (joie, colère, tristesse, surprise, amour, dégoût) ; il faudra ajouter au vocabulaire du LLM : `chante`, `idee`, `hein`, `etourdi`, `ennui`, `bisou`, `boussole`, `fleche …`, `oui`, `non`, `ange`, `diable`… | **à faire**, dans le lot de l'assainissement qui touche à la bouche et au corps (S2-S3), pas en parallèle |
| **Événements réels** : batterie, réseau, oreille | la détection des pannes | `batterie`, `pas de reseau`, `cherche reseau`, `patientez` + la marque ambre (§11.7) | **à faire** (lot G2) |
| **Télécommande** (touches E0-E9, G1) | toi, en jeu | les touches existantes jouent les anciens noms, donc le nouveau dessin ; affecter des touches aux nouvelles relève de l'étude UX de la télécommande | **plus tard** |

Le chemin qui compte le plus pour l'impro est le troisième : c'est le LLM qui choisira, au fil
de la conversation, « hein ? », « une idée ! » ou « c'est par là ». La flèche, en particulier,
n'a de sens que si elle suit la direction que le passant vient de donner.

### 12.6 Le corps suit l'émotion (27/11)

David (27/11) : « ajuste les LED du corps en fonction des émotions ». Jusqu'ici la conversation
n'envoyait que le visage : le corps restait sur son chenillard quoi que Didier ressente.

**Règle**, écrite une seule fois dans `theatre_contrats/lumiere_visage.py` et appliquée à
l'identique par le robot (`lights_node`) et par l'aperçu de la page scène :

1. une **commande explicite** du corps (séquence, page, télécommande) garde la main jusqu'à ce
   qu'elle revienne au repos ; elle rend ensuite le corps au visage en cours ;
2. sinon le corps prend la lumière **liée à l'expression** : le champ `corps` de
   `expressions.json` (contrôlé par le contrat : il doit nommer une entrée de `robot_lights.json`) ;
3. une expression sans `corps` rend le corps au repos s'il était tenu par le visage. Les glitchs
   et l'écran noir n'en ont pas : les bugs joués posent leurs propres lumières.

Les lumières liées **bouclent toutes** : une lumière courte (`speak` dure 500 ms) se serait éteinte
pendant que Didier parle encore. D'où six entrées dédiées : `joie` (scintillement et chenillard
cyan), `parle` (pulsation cyan), `ecoute` (pulsation verte), `surprise` (scintillement cyan),
`triste` (pulsation bleue), `alerte` (scintillement rouge).

| Expressions | Corps |
|---|---|
| repos, malice | `default` (chenillard cyan) |
| joie, étoiles, chante, oui | `joie` |
| parle (et `speak`) · écoute · réfléchit | `parle` · `ecoute` · `comet` |
| colère, gros mot, non | `colere` |
| tristesse, K.O., batterie | `triste` |
| surprise, étourdi, hein, émerveillé | `surprise` |
| amour, bisou, grand amour | `amour` |
| dodo, zzz, ennui | `dodo` |
| idée, ange, porte, nuage, fantôme | `ange` (scintillement or) |
| mise à jour, cherche réseau, patientez, boussole, flèches | `comet` (la machine travaille) |
| 404, pas de réseau, attention | `alerte` |
| diable (et `default red`, `speak red`, `repos braise`) | `devil` |

La table vit dans `generer_visuels.py` (`CORPS`), source unique ; aperçu des animations :
[`visage/corps-animations.gif`](visage/corps-animations.gif).

Tests : l'arbitre (10 cas), le contrat (corps connu / inconnu), le visage (champ et compteur),
l'aperçu sur les vraies données (suivre, priorité de la commande, fin d'une expression non
bouclée). Contrôle : supprimer la priorité de la commande explicite fait rougir 3 tests.
