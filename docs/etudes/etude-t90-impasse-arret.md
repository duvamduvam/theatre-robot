# Étude T90 — Didier doit pouvoir manœuvrer près des choses (06/12/2026)

Ticket [T90](../tickets.md), séance du 06/12 ([note](../seances/2026-12-06-seance-bugs.md)).
Étude écrite en Fable 5.2, sans code. Statut : **décisions de David le 06/12 (§2) ; 12 s pour un
pivot pur acceptées le 06/12 (§8, point 1) ; lot T90-a écrit le 07/12 (branche `securite-t90a`)**.
Reste à décider : l'ouverture des pivots en public (§8, point 2).

## 0. Résumé en cinq lignes

1. Didier s'arrête de lui-même à 55-60 cm d'un obstacle (mesurés depuis l'avant de sa
   caisse). Aujourd'hui, une fois là, il ne peut plus rien faire, même pas tourner.
2. Décidé le 06/12 : **il doit pouvoir pivoter et se retourner près des choses.** Il ne
   recule pas : derrière, il ne voit rien.
3. La règle proposée : **un pivot lent sur place est permis tant que rien de ce que le
   lidar voit n'est dans le cercle que sa caisse balaie en tournant** (70 cm autour de
   l'essieu, soit 50 cm de vide pile devant). Il garde donc ses 55-60 cm, sans s'arrêter
   plus loin.
4. Si quelque chose entre dans ce cercle, il ne tourne pas : c'est presque toujours
   quelqu'un qui s'est approché. Au bout de 10 s il dit qu'il est coincé.
5. Limite à connaître : en tournant, sa flèche arrière passe par les côtés, qu'il ne voit
   pas. Là, c'est toi qui veilles, télécommande et STOP en main ; lui tourne lentement.

## 1. Ce qui se passe, relu dans le code

- **Le piège est dans la construction.** Toute avance vers un obstacle finit au même
  endroit : le corps sûr ralentit à 1,20 m, coupe à 0,60 m (`zones.py`), et ne relâche qu'à
  0,65 m vus trois fois de suite. Didier s'arrête donc toujours juste *à l'intérieur* de la
  zone ARRET (0,55-0,60 m). Dans cette zone, `filtre.py` (étape 3) met zéro sur tout,
  rotation comprise. Le recul est refusé par ailleurs (`recul_aveugle`).
- **Le garage du 22/11** (`standoff_pour`) ne protège que « va voir X ». « Avance »,
  « approche-toi » et la route n'ont pas cette retenue : c'est par là que le cas est revenu.
- **Ce que le lidar voit** (calculé avec `couverture.py`, pose face avant, masque
  `[90, 270]`) : `avant` vrai, `arriere` faux, `flanc_g` faux, `flanc_d` faux.
- **Ce qu'il ne voit pas** : il n'a qu'une nappe, à 25 cm du sol, précise à ± 3 cm (spec A0
  §1). Invisibles : le plateau d'une table qui déborde de ses pieds, un objet couché ou une
  bordure sous 25 cm, ce qui est plus haut (guidon, bras tendu), une flaque (T93), une
  vitre, le vide. Et tout ce qui est sur les flancs et derrière.

## 2. Décisions du 06/12

| # | Sujet | Décidé le 06/12 |
|---|---|---|
| 1 | S'arrêter de lui-même à 80 cm (première version de cette étude) | **Refusé** : trop loin, pénible en pratique. Remplacé par la règle de pivot du §4 |
| 2 | Pivoter près d'un obstacle | **Didier doit pouvoir pivoter et se retourner près des choses ; il ne recule pas, il faut donc qu'il manœuvre.** Cette décision **remplace celle du 02/11** sur ce point (« rotation seulement si rien à moins de 0,6 m sur tout le tour, sinon gel »). Le reste du 02/11 tient : arrêt à 60 cm, filtre avant le mux, verrous |
| 3 | Pivots autonomes sur le vrai robot | **Ouverts à la maison après le premier roulage au sol**, 0,3 rad/s (`angulaire_aveugle_autorise` vrai à la maison, comme prévu le 18/11) |
| 4 | Durée d'un pivot | La durée bornée de 4 s couperait un demi-tour : à corriger (§6) |
| 5 | « Je suis coincé » | **10 s, et les deux textes du §7, validés** |
| 6 | Le cadre du risque | **Didier n'est jamais seul : tu veilles, à côté de lui, avec la télécommande et le STOP.** C'est le cadre du 02/11 (marge d'erreur de décision large, aucune sur le contact). Le corps sûr protège du contact rapide et des personnes ; il n'a pas à rendre Didier infaillible à lui seul |

Restent exclus : **le recul** (l'arrière n'est pas vu) et les options de recul « par où il
est venu » (mémoire de trajectoire sans odométrie : usine à gaz, et fausse dès que
quelqu'un le suit).

## 3. Les distances, concrètement

**D'où se mesurent les 60 cm ?** Du **bord de la caisse**, pas du centre ni du lidar
(`geometrie.distance_caisse`). 60 cm, c'est 60 cm de vide entre l'avant de la caisse et
l'objet. La caisse du calcul est un rectangle un peu plus grand que le robot (face avant à
30 cm du centre, 27,5 dans le modèle 3D) : le vide réel est de 60 à 62 cm. Vu du centre du
robot, cela fait 90 cm ; le lidar, lui, dépasse de 3 cm et lit 57.

**Ce qui est physique.** Didier pivote autour de l'essieu des roues motrices, à 20 cm
derrière sa face avant. Son point le plus éloigné de l'essieu est le bout de la flèche
arrière : 65 cm (`rayon_balayage`, cote estimée). Dans un demi-tour, cette flèche passe
devant et atteint 65 − 20 = **45 cm devant la face avant**. C'est la seule limite
physique. Et elle est simple : tourner sur place ne change pas la distance d'un objet à
l'essieu, donc un objet à plus de 65 cm de l'essieu n'est jamais touché, quel que soit
l'angle du pivot.

| Où est l'objet | Vide nécessaire entre caisse et objet pour tourner librement |
|---|---|
| pile devant | **45 cm** (le pire cas : l'essieu est près de l'avant) |
| en diagonale d'un coin avant | 20 cm |
| sur un flanc, à hauteur de l'essieu | 25 cm (mais le flanc n'est pas vu) |

**Ce qui n'est qu'une marge réglable.**

| Marge | Valeur | Statut |
|---|---|---|
| garde autour du cercle balayé | 5 cm | réglable (`GARDE_PIVOT_M`, déjà dans le code) ; elle couvre la précision du lidar (± 3 cm), rien de plus |
| arrêt de l'avance à 60 cm | 60 cm | borne dure du 02/11, non touchée : elle couvre la distance d'arrêt, ce qui bouge et ce que la nappe ne voit pas |

**La marge d'approche, en chiffres.** Didier s'arrête à **55-60 cm entre la caisse et
l'objet**, comme aujourd'hui, et de là il peut tourner (il lui faut 50). C'est la plus
petite marge possible sans toucher à l'arrêt à 60 cm. Le plancher physique, avec cette
flèche, est de 50 cm : on n'y descendrait qu'en baissant la borne de 60, ce que je ne
propose pas avant d'avoir mesuré la distance d'arrêt au sol.

## 4. La règle de pivot

**En une phrase.** Un pivot sur place, lent, est permis si aucun point vu par le lidar
n'est dans le **cercle de pivot** : le disque centré sur l'essieu, de rayon
`rayon_balayage` + garde (65 + 5 = **70 cm**). Sinon, zéro.

Pour un pivot pur, ce test **remplace** celui de la zone ARRET. Pour tout le reste (avancer,
tourner en avançant), rien ne change : zéro à moins de 60 cm.

| Condition | Valeur | Pourquoi |
|---|---|---|
| rotation pure demandée (v = 0) | — | le filtre ne transforme jamais un arc en pivot (règle gravée de la courbure) |
| cercle de pivot libre de tout point vu | 70 cm autour de l'essieu | la caisse ne touche rien de ce qu'elle voit, sur tout le tour |
| un point y entre : zéro tout de suite | un point, un balayage | même sévérité que l'entrée en ARRET ; reprise après 3 balayages libres |
| vitesse en zone ARRET | 0,3 rad/s au plus, sim comprise | 20 cm/s au bout de la flèche ; la sim répète ce que fera le vrai robot. Lot T90-a (relecture Fable C4, 07/12) : un pivot commencé en ARRET garde ce plafond jusqu'à sa fin (sortie qui n'est plus un pivot pur, ou arrêt), même si l'obstacle sort du champ et que la zone repasse LIBRE |
| pivots autorisés sur cette machine | `angulaire_aveugle_autorise` | inchangé : sim, et maison après le premier roulage. Aucun réglage nouveau pour ouvrir ou fermer |
| état ARME, pas de pause de durée | — | inchangé |

**Permissive pour les objets, prudente pour les personnes : comment, sans rien ajouter.**
Le lidar ne sait pas distinguer une table d'une jambe, et je ne propose aucun mécanisme
pour le lui faire deviner. La règle sépare les deux cas par construction :

| | Ce que fait la règle | Ce qui le garantit |
|---|---|---|
| **Meubles, objets** | le maximum physique : il tourne dès que la caisse passe. En dessous de 65 cm de l'essieu, ce n'est plus une marge, c'est le robot qui touche | la seule marge est la garde de 5 cm ; aucune retenue dans le jeu, aucune zone de plus |
| **Personnes** | lenteur (20 cm/s au bout de la flèche), et arrêt au premier point qui entre dans le cercle, sur un seul balayage | un meuble n'entre pas dans le cercle, une personne si : ce qui *arrive* près de lui l'arrête toujours |
| **Ce que ni l'un ni l'autre ne couvre** | les flancs et l'arrière pendant le pivot | toi (§5) |

- **Aucun chiffre nouveau** : c'est l'invariant du pivot de la spec (§4.1), appliqué au
  point réellement mesuré au lieu de son pire cas.
- **Elle suffit toujours quand c'est lui qui s'est approché.** Arrêté par sa propre avance,
  tout ce qu'il voit est à 55 cm ou plus de sa caisse, donc à 75 cm ou plus de l'essieu :
  le cercle est libre, il peut toujours se retourner.
- **La garde reste à 5 cm.** L'élargir pour couvrir les orteils (15 cm) le coincerait une
  fois sur deux devant un simple meuble, pour un cas que tu surveilles et qui se joue à
  20 cm/s. Ce serait de la prudence au mauvais endroit.

**« Pivoter du côté où le coin s'éloigne » : écarté, voici pourquoi.** Chez Didier, ce qui
touche n'est pas un coin avant (ils ne balaient que 25 cm devant la face) mais la flèche
arrière, qui revient par le côté opposé quel que soit le sens choisi. Selon le sens, elle
arrive sur l'objet après 150° ou après 210° : on gagne de l'angle, pas de la sûreté. Pour
s'arrêter avant, il faudrait savoir de combien on a tourné (pas d'odométrie) ou se
souvenir de l'objet une fois sorti du champ (mémoire dans le filtre). Le lidar, lui, ne
regarde jamais du côté de la flèche. Cercle occupé : il ne tourne pas, et il le dit.

## 5. Le risque, dit honnêtement

**Le cadre (décidé le 06/12, dans la ligne du 02/11).** Didier n'est jamais seul : tu es à
côté de lui, télécommande et STOP en main. Tu rattrapes ses erreurs de *décision* ; le
corps sûr, lui, ne laisse aucune marge sur le *contact* rapide et sur les personnes qu'il
peut voir. Il n'a pas à être infaillible à lui seul, et cette étude ne lui demande pas de
l'être.

| Situation | Ce que fait le corps sûr | Ce qui reste, et qui le tient |
|---|---|---|
| **Un meuble devant** | il tourne si la caisse passe ; garé à 55 cm, la flèche passe à 10 cm, à ± 3 cm près | un plateau de table qui déborde de plus de 10 cm à la hauteur de la flèche est frôlé ou poussé, à 20 cm/s : gênant, pas grave |
| **Une personne devant** | à 25 cm du sol il voit les tibias d'un adulte, les jambes d'un enfant debout (une dizaine de points par jambe à 70 cm, un seul suffit) : zéro dès qu'elle entre dans le cercle | il ne voit pas les pieds (10 à 15 cm plus près que le tibia), un bébé à quatre pattes, un animal couché, une main ou un buste penchés : contact lent possible, **toi** |
| **Une personne sur le côté ou derrière** | rien : le lidar ne voit pas les flancs. Sa seule protection est la lenteur | **toi**. Le cas sérieux n'est pas le choc à 20 cm/s mais un enfant pris entre la flèche et un mur |

Ce dernier cas est le seul où un humain peut être touché sans que le robot le sache. Deux
conséquences, et pas davantage :

- **la vitesse de pivot ne se négocie pas** : 0,3 rad/s au plus près d'un obstacle, borne
  dure ;
- **la force de la flèche à cette vitesse se mesure** avant d'ouvrir les pivots (cote 9
  du §8) : c'est elle qui dit si « pris contre un mur » est un inconfort ou une blessure.

**En public.** Avec toi à côté, les flancs sont ta zone : c'est déjà ce que dit ta réponse
du 18/11. Le cadre rend donc le pivot en rue acceptable dans son principe. L'ouvrir reste
un geste daté dans le fichier du robot, à faire avant la rue et pas avant W1 (le STOP
matériel), sur lequel ce cadre repose.

## 6. La durée d'un pivot sur le vrai robot

Les 4 s existent parce que, sans odométrie, un mouvement qui dure est un mouvement dont on
ne connaît pas la longueur : 4 s à 0,25 m/s, c'est 1 m au plus. Un pivot pur ne déplace pas
le robot ; ce qu'il faut borner, c'est l'angle. Un demi-tour à 0,3 rad/s dure 10,5 s : avec
4 s, il serait coupé tous les 70°.

**Proposition minimale** : un réglage, `duree.duree_max_pivot_s` = **12 s** sur le robot
(un demi-tour et son arrêt), appliqué tant que la sortie est une rotation pure ; dès qu'une
vitesse d'avance sort, les 4 s s'appliquent. Borne dure à 15 s : jamais beaucoup plus d'un
demi-tour d'un seul geste. Modifie `garde.py`, `reglages.py`, le fichier du robot et la
spec §5.5 ; la sim garde sa durée non bornée.

Écarté : découper le demi-tour en tranches de 4 s côté jeu (12,5 s saccadées, une règle de
plus dans le jeu) ; tourner plus vite (0,3 rad/s est la vitesse décidée).

## 7. Ce que la bouche dit (lien avec T91) — décidé le 06/12

Aujourd'hui l'état du corps dit, en zone ARRET : « Tu ne peux pas avancer : ta sécurité te
retient. Tu repars dès qu'elle te laisse. » C'est faux devant un meuble. Avec la règle du
§4, trois situations :

| Situation | Ce que la bouche reçoit | Exemple |
|---|---|---|
| retenu devant, cercle libre | « Tu ne peux pas avancer, quelque chose est trop près devant. Tu peux te tourner. » | « Bon. Demi-tour. » |
| cercle occupé depuis moins de 10 s | « Quelque chose est trop près de toi. Tu attends que ça s'écarte. » | « Oh, pardon. Après vous. » |
| cercle occupé depuis 10 s ou plus | « Tu es coincé : quelque chose tout près de toi ne bouge pas. Tu ne peux ni avancer, ni tourner, ni reculer. Demande à David de te dégager. Ne promets aucun mouvement. » | « Je suis collé à cette table. David, tu me sors de là ? » |

La première ligne est ajoutée par la règle de pivot ; les deux autres sont les textes
validés. Un ordre de roues impossible est **refusé tout de suite** par le sélecteur, au
lieu d'être accepté puis de caler 2 s plus tard. T91 (S4) garantit que tout refus atteint
la bouche ; la réplique n'annonce jamais un geste qui n'a pas lieu (T92). T95 (« regarde
X » derrière lui) suit la même règle, sans rien ajouter.

## 8. Ce qui reste à décider

1. **Accordes-tu 12 s aux pivots purs sur le vrai robot** (au lieu de 4 s) ? Sans réponse :
   4 s, donc un demi-tour en trois morceaux.
2. **Avant la rue, pas maintenant** : dater dans le fichier du robot l'ouverture des pivots
   en public, flancs sous ta veille (§5), une fois W1 en place.

**Préalable sur le vrai robot, sans décision à prendre** : la règle repose sur un rayon de
65 cm *estimé*. Si les coins arrière de la caisse sont pleins, il vaut 78 cm : il faudrait
63 cm de vide pile devant, plus que la zone d'arrêt, et le pivot près d'un objet n'aurait
plus lieu d'être (la configuration actuelle serait d'ailleurs refusée, relecture du 19/11,
point 1). Les cotes mesurées entrent dans `machines/robot/corps_sur.yaml` **avant**
d'ouvrir les pivots à la maison. À mesurer en A0-7 :

1. de l'essieu à la face avant (20 cm estimés) ;
2. de l'essieu au bout de la flèche arrière, et la largeur de la flèche à cet endroit ;
3. de l'essieu à chaque coin arrière réel de la caisse (plein ou échancré ?) ;
4. la largeur hors tout, roues comprises ;
5. tout ce qui dépasse du rectangle à n'importe quelle hauteur : bras tendus, tête, câbles ;
6. la position du lidar par rapport à la face avant et à l'axe, et la hauteur de sa nappe ;
7. la hauteur de la flèche (passe-t-elle sous un plateau de table basse ?) ;
8. au sol, le centre réel du pivot : marquer l'essieu, faire un tour à 0,3 rad/s, mesurer
   de combien il s'est déplacé ; et l'angle encore parcouru après l'ordre d'arrêt.

9. la force au bout de la flèche, robot calé, pivot demandé à 0,3 rad/s (un pèse-personne
   tenu contre la flèche suffit).

Les cotes 1 à 4 étaient déjà prévues ; 5, 7, 8 et 9 sont ajoutées par cette étude.

## 9. Le lot proposé, et comment on le vérifie

**T90-a — le cercle de pivot.** Modèle **Opus** (roues : jamais Sonnet ni Haiku),
**relecture adverse Fable** avant fusion. Durée estimée : une journée d'agent, une à deux
heures de relecture, une fumée de nuit. Avant T95.

**Ce que le lot modifie** : spec A0 §5.1 (ligne ARRET), §5.3 (étape 3) et §5.5 ;
`geometrie.py` (distance à l'essieu), `balayage.py` (point vu le plus proche de l'essieu),
`filtre.py`, `moteur.py` (le zéro anticipé part aussi quand le cercle se remplit pendant un
pivot), `garde.py` et `reglages.py` (durée de pivot, plafond de 0,3 rad/s en borne dure),
les trois `corps_sur.yaml`, l'état publié (cercle libre ou non), `corps_etat.py` (les
trois textes), le sélecteur (refus d'emblée). **Ce qu'il supprime** : le gel de la rotation
en zone ARRET quand le cercle est libre. **Ce qu'il ne touche pas** : l'arrêt de l'avance à
60 cm, le refus du recul, les verrous, la télécommande.

| Niveau | Quoi | Attendu, gravé en dur |
|---|---|---|
| Tests du corps sûr | cercle de pivot | objet pile devant à 0,55 m de la caisse (0,75 de l'essieu), pivot pur : passe, plafonné à 0,3 ; à 0,49 m (0,69) : zéro ; à 0,50 m (0,70) : passe ; arc (v et ω) à 0,55 m : zéro sur les deux ; avance à 0,55 m : zéro ; recul : zéro partout |
| Tests du corps sûr | entrée pendant le pivot | un point à 0,60 de l'essieu sur un balayage : zéro anticipé sur les canaux actifs ; reprise au 3e balayage libre, pas au 2e |
| Tests du corps sûr | durée de pivot | pivot pur de 11 s : passe ; de 13 s : pause ; avance de 5 s : pause, comme aujourd'hui |
| Tests des configurations | les trois fichiers | robot : pivots fermés tant que `angulaire_aveugle_autorise` est faux, durée de pivot 12 s ; sim : ouverts, 0,3 rad/s en zone ARRET ; plafond au-dessus de 0,3 refusé au chargement |
| Tests du sélecteur et de l'état du corps | refus d'emblée, trois textes | avance demandée à 0,55 m : refusée, cause `corps_sur_zone`, aucun ordre publié ; pivot demandé, cercle libre : accepté ; cercle occupé 9 s : « attends » ; 10 s : « coincé » |
| Mutation | chaque règle retirée une à une | au moins un test rougit : cercle ignoré, garde à zéro, distance prise à la caisse au lieu de l'essieu, arc accepté, plafond de 0,3 ignoré, durée de pivot appliquée à l'avance |
| Fumée, phase `corps_sur` | **CS14, trois verdicts** (25 → 28) | a. obstacle à 0,55 m, pivot pur demandé 3 s : `cmd_vel` angulaire entre 0,25 et 0,30, linéaire nul. b. obstacle à 0,40 m : `cmd_vel` nul. c. configuration du robot : nul dans les deux cas |
| Fumée, phase conversation | **l'impasse de la table basse rejouée : il s'en sort seul** | « approche-toi de la table » (arrêt à 0,55-0,60 m), puis « fais demi-tour » : cap tourné de 180° ± 15°, distance vraie de la caisse à la table jamais sous 5 cm, aucune issue « stalled » ; puis la route reprend et il s'éloigne de 1 m au moins, sans geste de David |
| Protocole caméra hors sol (spec A0 §10.2, avec A0-7) | trois gestes ajoutés, roues levées, filmés | pivots ouverts pour l'essai : carton à 0,55 m devant, pivot demandé : les roues tournent en sens opposés, lentement ; carton à 0,40 m : immobiles ; sans carton, pivot demandé 15 s : arrêt à 12 s |

Documentation dans le même lot : spec A0, README de `didier_corps_sur` (point 7 clos,
renvoi ici), étude autonomie-improvisation (§3.2 : renvoi à la décision du 06/12),
`docs/tickets.md`, `docs/chantiers.md`.
