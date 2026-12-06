# Étude T90 — Didier coincé dans sa propre zone d'arrêt (06/12/2026)

Ticket [T90](../tickets.md), séance du 06/12 ([note](../seances/2026-12-06-seance-bugs.md)).
Étude écrite en Fable 5.2, sans code. Statut : **quatre réponses de David le 06/12 (§5),
deux décisions restent à prendre (§9)**.

## 0. Résumé en cinq lignes

1. Didier s'arrête de lui-même à 60 cm d'un obstacle (mesurés depuis l'avant de sa caisse).
   Une fois là, sa sécurité lui interdit tout, même de tourner : il ne sort plus seul.
2. Ce qui empêche *physiquement* de tourner, c'est sa flèche arrière : dans un demi-tour
   elle vient passer devant. Il lui faut **45 cm de vide devant la caisse**, 50 avec la garde.
3. Je propose donc qu'il **reste à 55-60 cm comme aujourd'hui** (les 80 cm sont
   abandonnés) et qu'un **pivot lent sur place** soit permis quand rien de vu n'est dans le
   cercle que sa caisse balaie. D'abord en sim ; sur le vrai robot après les cotes mesurées.
4. **Pas de recul** : derrière, il ne voit rien. S'il est vraiment coincé, il le dit au
   bout de 10 s et demande ton aide (décidé le 06/12).
5. Pour un demi-tour sur le vrai robot, il faut aussi allonger la durée permise d'un pivot
   (4 s aujourd'hui, un demi-tour en prend 10,5).

## 1. Ce qui se passe, relu dans le code

- **Le piège est dans la construction, pas dans un réglage.** Toute avance vers un obstacle
  finit au même endroit : le corps sûr ralentit à 1,20 m, coupe à 0,60 m (`zones.py`), et ne
  relâche qu'à 0,65 m vus trois fois de suite. Didier s'arrête donc toujours juste *à
  l'intérieur* de la zone ARRET (0,55-0,60 m). Dans cette zone, `filtre.py` (étape 3) met
  zéro sur tout, rotation comprise. Le recul est refusé par ailleurs (`recul_aveugle`).
- **Le garage du 22/11** (`standoff_pour`) ne protège que « va voir X ». « Avance »,
  « approche-toi » et la route n'ont pas cette retenue : c'est par là que le cas est revenu.
- **Ce que le lidar voit** (calculé avec `couverture.py`, pose face avant, masque
  `[90, 270]`) : `avant` vrai, `arriere` faux, `flanc_g` faux, `flanc_d` faux. Un ARRET
  vient donc toujours de quelque chose **devant**.
- **Ce que le lidar ne voit pas** : il n'a qu'une nappe, à 25 cm du sol. Invisibles : le
  plateau d'une table qui déborde de ses pieds, un objet couché ou une bordure sous 25 cm,
  ce qui est plus haut (guidon, bras tendu), une flaque (T93), une vitre, le vide. Et tout
  ce qui est sur les flancs et derrière. Sa précision annoncée est de ± 3 cm (spec A0 §1).

## 2. Les options de départ

| # | Option | Sûreté | Coût | Ce qu'elle supprime ou modifie |
|---|---|---|---|---|
| A | **Le jeu s'arrête avant la zone** (à 80 cm dans la première version de l'étude) ; un pivot pur passe | Aucune règle de sécurité touchée | Petit, côté régisseur | Didier n'approche plus aussi près. **Refusée à 80 cm le 06/12** ; plancher réel 70-75 cm (§6) |
| B | **Pivot lent permis en ARRET** quand la caisse peut tourner sans rien toucher de ce qu'elle voit | Une règle de sécurité s'assouplit ; instruite au §7 | Moyen : corps sûr, tests gravés, mutants, épreuves, relecture adverse | **Amende la décision du 02/11** (« rotation seulement si rien à moins de 0,6 m sur tout le tour, sinon gel ») et la ligne ARRET de la spec §5.1 |
| C | **Petit recul lent à l'aveugle** | **Non.** L'arrière n'est pas vu ; c'est ta place et celle des enfants qui suivent ; un trottoir derrière = chute ; pas d'odométrie pour borner la distance | Petit | **Contredit** « refus de tout mouvement vers ce que le lidar ne voit pas » (spec §2, §5.2) et « pas de recul autonome » (18/11) |
| D | **Recul « par où il est venu »**, sur la mémoire de ce qu'il a vu en arrivant | Fausse dès que quelqu'un le suit, et c'est le cas normal en rue | Gros : mémoire de trajectoire, odométrie absente. Usine à gaz | Même contradiction que C |
| E | **Sortie sur ton ordre seulement** | Sûre : c'est l'existant, la télécommande ne passe pas par le filtre | Nul | Rien |

C et D restent écartées. E reste la sortie de dernier recours.

## 3. Ce que la bouche dit (lien avec T91) — décidé le 06/12

Aujourd'hui l'état du corps dit, en zone ARRET : « Tu ne peux pas avancer : ta sécurité te
retient. Tu repars dès qu'elle te laisse. » C'est faux devant un meuble. Deux cas, sur un
seul fait nouveau (« retenu depuis N secondes sans pouvoir ni avancer ni tourner ») :

| Cas | Ce que la bouche reçoit | Exemple de réplique |
|---|---|---|
| depuis moins de 10 s | « Quelque chose est trop près devant toi. Tu attends que ça s'écarte. » | « Oh, pardon. Après vous. » |
| depuis 10 s ou plus | « Tu es coincé : quelque chose à moins de 60 cm devant toi ne bouge pas. Tu ne peux ni avancer, ni tourner, ni reculer. Demande à David de te dégager. Ne promets aucun mouvement. » | « Je suis collé à cette table. David, tu me sors de là ? » |

Un ordre de roues impossible est **refusé tout de suite** par le sélecteur (il connaît déjà
la zone, `corps_etat.CorpsSur.retient`), au lieu d'être accepté puis de caler 2 s plus tard.
T91 (S4) garantit que tout refus atteint la bouche ; la réplique n'annonce jamais un geste (T92).

## 4. Pourquoi Didier ne peut-il pas faire demi-tour ? (réponse simple)

Aujourd'hui, quatre choses l'en empêchent, dans cet ordre :

1. **Près d'un obstacle, tout est coupé.** À moins de 60 cm, la sécurité ne fait pas de
   différence entre avancer et tourner. C'est le sujet de cette étude (§7).
2. **Sur le vrai robot, tourner seul est fermé** par un réglage
   (`angulaire_aveugle_autorise` faux). Raison : en tournant, sa flèche arrière balaie les
   côtés, qu'il ne voit pas. **Décidé le 06/12 : on l'ouvre à la maison après le premier
   roulage au sol**, à 0,3 rad/s (soit 20 cm/s au bout de la flèche), comme prévu le 18/11.
3. **Un mouvement seul dure 4 s au plus** sur le vrai robot (il n'a pas d'odométrie : on
   borne le temps faute de pouvoir borner la distance). Un demi-tour à 0,3 rad/s dure
   10,5 s : il serait coupé à 70°, pause d'une seconde, et ainsi de suite (§8).
4. **Le jeu ne tourne pas encore sur le vrai robot** (chantier 10), et il n'a jamais roulé.

Ce qu'il faut pour un demi-tour sûr : rien de vu dans le cercle balayé par la caisse (§6),
personne sur les côtés (donc à la maison seulement, tant que le lidar ne voit que devant),
une vitesse lente, et une durée de pivot qui laisse finir le geste.

## 5. Décisions du 06/12

| # | Sujet | Décidé le 06/12 |
|---|---|---|
| 1 | S'arrêter à 80 cm | **Refusé pour l'instant** : trop loin, pénible en pratique. Repris au §6 |
| 2 | Pivot lent entre 50 et 60 cm (option B) | **À instruire dès maintenant**, sans attendre A0-8. Fait au §7 |
| 3 | Pivots autonomes sur le vrai robot | **Ouverts à la maison après le premier roulage au sol**, 0,3 rad/s. La durée bornée de 4 s est à corriger pour les pivots (§8) |
| 4 | « Je suis coincé » | **10 s, et les deux textes du §3, validés** |

## 6. Les distances, concrètement

**D'où se mesurent 60 et 80 cm ?** Du **bord de la caisse**, pas du centre ni du lidar
(`geometrie.distance_caisse`). 60 cm, c'est 60 cm de vide entre l'avant de la caisse et
l'objet. La caisse du calcul est un rectangle un peu plus grand que le robot (face avant à
30 cm du centre, 27,5 dans le modèle 3D) : le vide réel est donc de 60 à 62 cm. Vu du
centre du robot, cela fait 90 cm ; le lidar, lui, dépasse de 3 cm et lit 57.

**Ce qui est physique.** Didier pivote autour de l'essieu des roues motrices, qui est à
20 cm derrière sa face avant. Son point le plus éloigné de l'essieu est le bout de la
flèche arrière : 65 cm (`rayon_balayage`, cote estimée). Dans un demi-tour, cette flèche
passe devant et atteint 65 − 20 = **45 cm devant la face avant**. C'est la seule limite
physique : un objet à plus de 65 cm de l'essieu n'est jamais touché, quel que soit l'angle
du pivot, parce que tourner sur place ne change pas la distance d'un objet à l'essieu.

| Où est l'objet | Vide nécessaire entre caisse et objet pour un tour complet |
|---|---|
| pile devant | **45 cm** (le pire cas : l'essieu est près de l'avant) |
| en diagonale d'un coin avant | 20 cm |
| sur un flanc, à hauteur de l'essieu | 25 cm (mais le flanc n'est pas vu) |

Un objet pile devant gêne donc *plus* qu'un objet au coin, à l'inverse de l'intuition. Les
coins avant, eux, ne balaient que 25 cm devant la face : un quart de tour passerait à
30 cm d'un mur, mais il faudrait savoir de combien on a tourné, et le robot n'a pas
d'odométrie. Je ne le propose pas.

**Ce qui n'est qu'une marge réglable.**

| Marge | Valeur | Statut |
|---|---|---|
| garde autour du cercle balayé | 5 cm | réglable (`GARDE_PIVOT_M`) ; à confronter aux ± 3 cm du lidar et au pivot réel |
| arrêt à 60 cm | 60 cm | **borne dure décidée le 02/11**, pas re-tranchée ici. Elle couvre la distance d'arrêt, ce qui bouge et ce que la nappe ne voit pas |
| retenue du jeu | 20 cm dans ma première version | c'était mon ajout, et il était large |

**Comment s'arrêter plus près sans impasse.**

- *Sans toucher à la sécurité* : la retenue du jeu peut descendre à **70 cm**, 75 si la sim
  montre des entrées en ARRET (arrondi de 5 cm de l'état publié, retard de la chaîne, ± 3 cm
  du lidar). Pas mieux : en dessous, il retombe dans le piège.
- *Avec le pivot du §7* : plus aucune retenue. Il s'arrête où il s'arrête déjà, à
  **55-60 cm**, et il peut tourner puisque 55 > 50.
- *Cotes réelles (A0-7)* : si la flèche mesure moins de 65 cm depuis l'essieu, le seuil du
  pivot baisse d'autant. Cela ne rapproche pas l'arrêt (toujours 60), mais donne de l'air.
- *Petit capteur arrière (ToF ou ultrason)* : il rendrait possible un court recul **vu**.
  Ce serait une nouveauté matérielle (support, câblage, pilote, masque) et une nouvelle
  règle, car aujourd'hui la zone ARRET coupe aussi le recul. Un tel capteur ne voit pas une
  marche derrière lui. Prix : non relevé. Je ne le propose pas pour T90 : le pivot suffit.
- *Descendre sous 60 cm* : seulement en baissant la borne du 02/11. Pas avant d'avoir
  mesuré la distance d'arrêt au sol.

**Ma recommandation, en chiffres : 55 à 60 cm entre la caisse et l'objet** (ce que tu as vu
en séance), pivot permis à partir de **50 cm pile devant**. Si le pivot du §7 est refusé :
70 cm, avec repli à 75.

## 7. Le pivot en zone d'arrêt (option B), instruit

**La règle, en une phrase.** Un pivot pur et lent est permis si aucun point vu par le lidar
n'est dans le **cercle de pivot** : le disque centré sur l'essieu, de rayon
`rayon_balayage` + garde (65 + 5 = 70 cm). Pile devant, cela donne 50 cm de vide.

C'est l'invariant du pivot déjà dans la spec (§4.1), appliqué au vrai point mesuré au lieu
de son pire cas. Aucun chiffre nouveau.

**Les conditions, toutes nécessaires.**

| Condition | Pourquoi |
|---|---|
| rotation pure demandée (v = 0) | le filtre ne transforme jamais un arc en pivot (règle gravée de la courbure) |
| état ARME, pas de pause de durée | inchangé |
| pivots aveugles autorisés sur cette machine, et avant vu | inchangé : sim et maison seulement |
| vitesse plafonnée à `w_max_aveugle` (0,3 rad/s au réel) | 20 cm/s au bout de la flèche |
| un point entre dans le cercle pendant le pivot : zéro tout de suite, un seul balayage suffit | même sévérité que l'entrée en ARRET |
| un réglage `pivot_en_arret_autorise`, **faux par défaut** et faux sur le robot | même mécanisme que `angulaire_aveugle_autorise` : l'ouvrir est une décision datée dans le fichier |

**Ce que la règle ne couvre pas, à accepter en connaissance de cause.**

- **La flèche tourne toujours dans le noir.** Elle balaie d'abord un quart de tour jamais
  vu, puis une zone vue au départ mais plus regardée. C'est déjà vrai de tout pivot à la
  maison ; la nouveauté, c'est qu'on le fait en sachant qu'un objet est tout près.
- **Le lidar ne distingue pas une table d'un enfant.** Un objet immobile reste hors du
  cercle. Quelqu'un qui s'approche par le côté pendant le pivot n'est pas vu.
- **Marge mince** : garé à 55 cm, la flèche passe à 10 cm de l'objet, à ± 3 cm près, et
  moins encore si le plateau d'une table déborde de ses pieds.
- **Pas en rue** : les pivots aveugles y restent fermés.

**Ce que la règle modifie.** Spec A0 §5.1 (ligne ARRET) et §5.3 (étape 3), `filtre.py`,
`balayage.py` (distance à l'essieu du point le plus proche), `geometrie.py`, `moteur.py`
(le zéro anticipé doit partir aussi quand le cercle se remplit), `reglages.py`, les trois
`corps_sur.yaml`, l'état publié. Elle **amende la phrase du 02/11** sur la rotation : c'est
à toi de le dire (§9). Elle ne touche ni la marge de 60 cm, ni l'avance, ni le recul.

**Ce que les cotes d'A0-7 trancheront.** Avec 65 cm de rayon, la règle tient. Si les coins
arrière de la caisse sont pleins, le rayon est de 78 cm, le seuil pile devant monte à
63 cm : il dépasse la zone d'arrêt, le pivot en ARRET n'a plus de sens, et la configuration
actuelle serait de toute façon refusée (relecture du 19/11, point 1). À mesurer :

1. de l'essieu à la face avant (20 cm estimés) ;
2. de l'essieu au bout de la flèche arrière, et la largeur de la flèche à cet endroit ;
3. de l'essieu à chaque coin arrière réel de la caisse (plein ou échancré ?) ;
4. la largeur hors tout, roues comprises ;
5. tout ce qui dépasse du rectangle à n'importe quelle hauteur : bras tendus, tête, câbles ;
6. la position du lidar par rapport à la face avant et à l'axe, et la hauteur de sa nappe ;
7. la hauteur de la flèche (passe-t-elle sous un plateau de table basse ?) ;
8. au sol, le centre réel du pivot : marquer l'essieu, faire un tour à 0,3 rad/s, mesurer
   de combien il s'est déplacé ; et l'angle encore parcouru après l'ordre d'arrêt.

Les cotes 1 à 4 étaient déjà prévues en A0-7 ; 5, 7 et 8 sont ajoutées par cette étude.

**Mon avis.** La règle est défendable **en sim tout de suite** (les cotes du modèle y sont
connues) et **à la maison après A0-7 et le premier roulage**, aux mêmes conditions que les
pivots ordinaires. Pas en rue. Elle est plus petite que la retenue du jeu, qu'elle remplace.

## 8. La durée d'un pivot sur le vrai robot

Les 4 s existent parce que, sans odométrie, un mouvement qui dure est un mouvement dont on
ne connaît pas la longueur : 4 s à 0,25 m/s, c'est 1 m au plus. Un pivot pur ne déplace pas
le robot ; ce qu'il faut borner, c'est l'angle.

**Proposition minimale** : un réglage de plus, `duree.duree_max_pivot_s` = **12 s** sur le
robot (un demi-tour de 10,5 s et son arrêt), appliqué tant que la sortie est une rotation
pure ; dès qu'une vitesse d'avance sort, les 4 s s'appliquent. Borne dure à 15 s : jamais
plus d'un demi-tour d'un seul geste. Modifie `garde.py`, `reglages.py`, le fichier du robot
et la spec §5.5 ; la sim n'est pas touchée (durée non bornée).

Écarté : découper le demi-tour en trois tranches de 4 s côté jeu (aucun code de sécurité,
mais 12,5 s saccadées, et une règle de plus dans le jeu) ; tourner plus vite (le plafond
de 0,3 rad/s est une décision du 18/11).

## 9. Ce qui reste à décider

1. **Ouvre-t-on le pivot du §7 en sim maintenant**, réglage fermé par défaut et sur le
   robot ? Cela amende la décision du 02/11 sur la rotation près d'un obstacle. Sans
   réponse : non, et le jeu retient l'avance à 70 cm (repli 75).
2. **Accordes-tu 12 s aux pivots purs sur le vrai robot** (au lieu de 4 s) ? Sans réponse :
   4 s, donc pas de demi-tour d'un seul geste.

L'ouverture du pivot en ARRET **sur le vrai robot** n'est pas demandée aujourd'hui : elle
se décidera sur les cotes d'A0-7 et le premier roulage, avec la relecture A0-8.

## 10. Le lot proposé, et comment on le vérifie

**T90-a — pivot dans le cercle libre, et la bouche qui dit vrai.** Modèle **Opus** (roues :
jamais Sonnet ni Haiku), **relecture adverse Fable** avant fusion. Durée estimée : une
journée d'agent, une à deux heures de relecture, une fumée de nuit. Avant T95, qui suit la
même règle sans rien ajouter. Si la décision 1 est « non », le lot se réduit au jeu
(retenue à 70 cm, refus d'emblée, textes) : une demi-journée, aucun fichier du corps sûr.

| Niveau | Quoi | Attendu, gravé en dur |
|---|---|---|
| Tests du corps sûr | cercle de pivot | objet pile devant à 0,55 m de la caisse, pivot pur : passe, plafonné ; à 0,45 m : zéro ; arc (v et ω) à 0,55 m : zéro sur les deux ; avance à 0,55 m : zéro ; réglage fermé : zéro partout en ARRET, comme aujourd'hui |
| Tests du corps sûr | durée de pivot | pivot pur de 11 s : passe ; de 13 s : pause ; avance de 5 s : pause, comme aujourd'hui |
| Tests des configurations | les trois fichiers | robot : pivot en ARRET fermé ; sim : ouvert ; défaut du package : fermé |
| Tests du sélecteur et de l'état du corps | refus d'emblée, deux textes | ordre impossible refusé, cause `corps_sur_zone`, aucun ordre publié ; 9 s : « attends » ; 10 s : « coincé » |
| Mutation | chaque règle retirée une à une | au moins un test rougit : cercle ignoré, garde à zéro, arc accepté, réglage ignoré, durée de pivot appliquée à l'avance |
| Fumée, phase `corps_sur` | **CS14, trois verdicts** (25 → 28) | a. obstacle à 0,55 m, pivot pur 3 s : `cmd_vel` angulaire non nul et plafonné, linéaire nul. b. obstacle à 0,40 m : `cmd_vel` nul. c. configuration du robot : nul dans les deux cas |
| Fumée, phase conversation | **l'impasse du 06/12 rejouée** | « approche-toi de la table », puis « fais demi-tour » : cap tourné de 180° ± 15°, distance vraie à la table jamais sous 5 cm, aucune issue « stalled » |
| Protocole caméra hors sol (spec A0 §10.2, avec A0-7) | deux gestes ajoutés, roues levées, filmés | carton à 0,55 m devant, demande de pivot : roues immobiles (pivot en ARRET fermé sur le robot) ; sans carton, pivot demandé 15 s : arrêt à 12 s |

Documentation dans le même lot : spec A0 (§5.1, §5.3, §5.5), README de `didier_corps_sur`
(point 7 clos, renvoi ici), `docs/tickets.md`, `docs/chantiers.md`.
