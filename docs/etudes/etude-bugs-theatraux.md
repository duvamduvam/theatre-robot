# Bugs théâtraux : tout le corps et du son

*Étude du 25/12/2026 (Fable), demandée par David après la séance interactive du 25/12 : « un bug ne
peut pas être uniquement dans les LED, il faut du mouvement et du son ». Elle complète
[`etude-improvisation.md`](etude-improvisation.md) §2 (catalogue) et ne re-tranche ni le
déclenchement ([`../spec-I3-scenariste.md`](../spec-I3-scenariste.md)) ni la règle « pannes
théâtrales pour le jeu, pannes techniques pour les tests » ([`../operations.md`](../operations.md)).*

## 0. Réponse courte

> **Révisée le 26/12 après la séance de David : lire d'abord le §11.** Il remplace le §4 (les roues
> entrent dans les bugs), le §5 (catalogue), la borne de 15 s et « aucune réplique dans un bug ».

- Les six bugs joués d'aujourd'hui sont des effets de visage. **Aucun ne bouge le cou ni les bras,
  trois sur six sont muets, et en sim aucun son ne sort.** Un passant à cinq mètres, ou de dos, ne
  voit rien.
- La décision existait : le 09/12, David a demandé les bugs du corps entier en sim. Elle n'a pas
  été appliquée ; cette étude la rend obligatoire par le contrat des données.
- **Règle proposée : un bug théâtral porte toujours un mouvement, un son et de la lumière.** Un
  fichier qui n'a pas les trois est refusé au chargement.
- Huit bugs réécrits sur cette règle (§5), avec le cou, les bras et les yeux. **Pas de roues dans
  ce premier jeu** ; un bug à roues est possible plus tard, par le régisseur et sous le corps sûr,
  jamais par la piste `wheels` d'une séquence (§4). C'est la question 1 pour David.
- Deux préalables de sim : entendre le son des séquences, et voir le corps bouger sur la page (§6).

## 1. Ce qui existe, relevé le 25/12

| Bug joué (`data/json/sequences/bugs-joues/`) | Visage | Lumières | Yeux | Cou | Bras | Son |
|---|---|---|---|---|---|---|
| `glitch_visage` (3 s) | oui | oui | non | non | non | non |
| `ecran_noir` (4 s) | oui | oui | non | non | non | non |
| `lumieres_folles` (5 s) | oui | oui | oui | non | non | non |
| `begaiement` (4 s) | oui | oui | non | non | non | 2,2 s |
| `mise_a_jour` (8 s) | oui | oui | non | non | non | 2,8 s |
| `faux_redemarrage` (12 s) | oui | oui | non | non | non | 3,8 s |

À côté, les bugs du spectacle écrits par David (`sequences/bugs/bug1` à `bug5`, `breakdown`,
`crasy-move`) : une réplique enregistrée, les deux bras et les yeux qui s'agitent, le cou, les
roues, trente secondes. **C'est cela qu'il appelle un bug** ; les six bugs joués en sont loin.

Autres faits :
- Le journal de l'étude improvisation (lot I0) note qu'aucun son de séquence n'est audible en sim
  (`audio_node` sans carte son). À la séance du 25/12, seule la voix de la conversation sortait.
- Le cou et les bras existent en sim (articulations `neck`, `left_arm`, `right_arm` de l'URDF,
  pilotées par `servos_sim_node`). Les expressions d'ennui (`little-neck`, `little-move`) les
  bougent déjà toutes les neuf secondes.
- Le contrat (`theatre_contrats/bugs_joues.py`) connaît deux classes : V (visage, son, lumières,
  yeux) et M (cou ou bras). Rien n'y exige un mouvement ni un son.
- Sur le vrai robot, la classe M attend le protocole caméra hors sol (décision du 17/11, lot I5).
  Le Pi du robot est hors du robot jusqu'au nouveau circuit : tout ce qui suit se joue en sim.

## 2. La règle

Un bug théâtral se lit **sans voir le visage** : de dos, de loin, en plein soleil.

| Canal | Obligatoire | Pourquoi |
|---|---|---|
| Mouvement (cou ou bras, les yeux en plus) | oui | c'est ce qui se voit à dix mètres et de tous les côtés |
| Son (bruit ou voix de Didier) | oui | c'est ce qui fait tourner la tête du public avant qu'il regarde |
| Lumière (rubans du corps, visage) | oui | elle dit « c'est joué » et porte la couleur du bug |

Chaque bug suit trois temps, comme les micro-bugs du visage (étude visage §11) : **l'accroc**
(un demi-temps où l'on sent que ça cloche), **la crise**, **la retombée** (il se remet, et il est
un peu changé). La retombée ramène toujours le cou au centre, les bras au repos, le visage et les
lumières à `default`.

Ce catalogue reste un **vocabulaire**, pas un texte : le scénariste choisit le mot sur l'instant
(décision du 08/12). Aucune réplique n'est écrite pour « après le bug ».

## 3. Les moyens du corps

| Organe | Ce qu'il sait faire | Limite retenue |
|---|---|---|
| Cou | tourner à gauche et à droite ; positions données ou mode aléatoire | 30° de chaque côté (course utile 36°) |
| Bras gauche et droit | lever et baisser, chacun sur un axe ; positions ou aléatoire | toute la course en sim ; à borner au protocole caméra pour le vrai robot |
| Yeux | bouger, loucher, s'affoler | aucune |
| Visage et rubans | toutes les expressions et animations existantes | trois flashs par seconde au plus (étude visage §11) |
| Son | fichiers wav des audios privés | 4 s d'affilée au plus, voir ci-dessous |
| Roues | rien dans ce jeu | voir §4 |

**Le son.** Pendant qu'un son joue, le micro est fermé : un « stop » dit à ce moment n'est pas
entendu. La borne de 4 s d'affilée reste donc ; un bug long alterne sons courts et silences d'au
moins une seconde. Les sons sont fabriqués, jamais enregistrés : bruits de synthèse
(`didier_jeu/tools/sons_bugs_joues.py`) et courtes phrases dites par la voix de Didier (Piper,
voix de femme, décision du 01/11 : plus la voix de David). Un bug se joue quand la bouche se tait ;
la porte « parole » du sélecteur le garantit déjà.

## 4. Les roues dans un bug

| Option | Contenu | Avis |
|---|---|---|
| A. Pas de roues | cou, bras, yeux, son, lumière ; jouable à l'arrêt comme en marche lente | **retenue pour ce jeu** |
| B. Roues par le régisseur | le bug demande au régisseur un geste borné qui existe (un quart de tour à gauche puis à droite : « il cherche », « il sursaute ») ; refusé comme tout geste si le corps sûr, David ou le bord du chemin disent non ; seulement à l'arrêt | possible ensuite, **lot de sécurité à part** (spec Fable, code Opus, relecture adverse) |
| C. Piste `wheels` de la séquence, comme `bug1` à `bug5` | consignes directes aux roues pendant la séquence | **écartée** : cette voie passe devant le suivi, sans corps sûr ni surveillance, et elle recule sans capteur arrière |

L'option B ne recule jamais (le régisseur refuse toute marche arrière) et ne pivote pas quand un
obstacle est dans la zone d'arrêt (le corps sûr coupe aussi la rotation). Un bug à roues peut donc
être refusé : il doit rester bon sans elles.

## 5. Le catalogue réécrit

Durées de 4 à 12 s, 15 s au plus (borne inchangée). Sons de 3 s au plus chacun.

| id | Ce que le public voit et entend | Cou | Bras | Yeux | Son | Visage et rubans |
|---|---|---|---|---|---|---|
| `tic` (ex `glitch_visage`, 4 s) | un coup de tête sec sur le côté, deux fois, le bras droit sursaute | deux à-coups à droite, retour | droit : sursaut haut, retombe | suivent le cou | « bzzt » court à chaque coup | visage déchiré, rubans en éclair |
| `coupure` (ex `ecran_noir`, 6 s) | il s'éteint : les bras tombent, la tête part lentement de côté ; puis il sursaute, bras en l'air | dérive lente à gauche, retour sec | tombent, puis jaillissent | fermés puis grands ouverts | sifflement descendant, puis un « hein ? » | noir, puis surprise |
| `court_circuit` (ex `lumieres_folles`, 6 s) | tout s'agite en désordre, puis se calme d'un coup | aléatoire | aléatoires, désaccordés | affolés | crépitement en trois salves | alerte, rubans emballés |
| `begaiement` (5 s) | il bute sur une syllabe ; la tête et un bras répètent le même petit geste avec elle | petit à-coup à chaque syllabe | droit : même amorce de geste, répétée | fixes | la syllabe en boucle (existant) | bouche saccadée |
| `mise_a_jour` (9 s) | il se met au garde-à-vous ; la tête avance par crans comme une barre de progression | sept crans de gauche à droite, retour | figés à mi-hauteur, relâchés à la fin | fixes | « mise à jour, trois sur quarante-sept », un bip par cran | visage « mise à jour », rubans qui défilent |
| `faux_redemarrage` (12 s) | noir, bras tombés ; au démarrage il essaie ses moteurs un par un | gauche, droite, centre | gauche seul, droit seul, les deux | un œil, l'autre | son de démarrage, puis un bip par organe essayé | noir, démarrage, retour |
| `tete_figee` (6 s) | la tête reste bloquée de côté, les bras tirent pour la décoincer, elle revient d'un coup | tenu à 30°, retour sec | trois efforts des deux bras | regardent du côté opposé | grincement, puis « clac » | visage gelé |
| `bras_en_greve` (8 s) | un bras retombe et ne répond plus ; il le regarde, l'autre bras le désigne | tourne vers le bras tombé | gauche tombé, droit levé vers lui | vers le bras | « clonk », puis un soupir | tristesse |

Les deux derniers viennent de pannes vraiment vécues (visage figé du 13/07, bras muet), comme le
voulait l'étude improvisation. David trie les huit à la vue et à l'oreille, en séance.

## 6. Voir et entendre en sim : deux préalables

1. **Le son des séquences sort sur le casque ou les enceintes du PC**, par la même sortie que la
   voix, et se tait en séance muette. Aujourd'hui il ne sort pas.
2. **Le corps se voit sur la page scène.** La caméra de Didier ne montre pas son propre cou ni ses
   bras. À vérifier dans le lot : qu'une vue de l'extérieur les montre bien bouger ; sinon
   l'ajouter. Tant que ce point n'est pas vérifié, je ne peux pas promettre que David verra le
   mouvement.

**Constats de l'essai en sim du 25/12** : les sons de `begaiement` et de `mise_a_jour` s'entendent
à la sortie du casque ; un bug a été lancé par Didier seul puis fini. Les bras se voient très bien
sur « Extérieur » (de dos), mais la tête, cylindrique et masquée par la colonne, n'y montre rien :
une rotation du cou de près de 150° est invisible. Une vue **de face** a donc été ajoutée à la même
tuile (bouton De dos / De face, `docs/operations.md`). Son cadrage est vérifié par projection
calculée ; elle n'a **pas encore été vue en sim**.

## 7. Ce qui change dans le contrat

| Règle | Aujourd'hui | Proposé |
|---|---|---|
| Canaux | aucun n'est exigé | une piste de mouvement non vide (`neck`, `left_arm` ou `right_arm`), un son, une lumière : sinon fichier refusé |
| Classes V et M | V = sans cou ni bras | la classe V disparaît : tout bug bouge. Reste une seule marque, « vrai robot : après le protocole caméra » |
| Retour au repos | visage et lumières | plus : cou au centre et bras au repos, à la fin **et à toute coupure** |
| Amplitude du cou | non bornée | 30° de chaque côté, mode aléatoire compris |
| Roues, relais, 15 s, 4 s de son | inchangés | inchangés |

## 8. Validation des bugs en sim

Demandée par David le 25/12. Deux étages : la machine vérifie que le bug fait ce que son fichier
dit, David juge s'il est bon. L'un ne remplace jamais l'autre.

**Étage 1, automatique : épreuve `bugs` de la fumée** (`machines/sim/validate-bugs.sh`, entrée
`bugs` de `machines/sim/fumee/plan.toml`). Chaque bug est joué pour de vrai dans la sim, et la
mesure se prend sur le corps simulé, pas sur les ordres envoyés :

| # | Verdict | Vert si |
|---|---|---|
| B1 | il bouge | l'articulation du cou ou d'un bras parcourt au moins 10° (`joint_states`) |
| B2 | il fait du bruit | chacun de ses sons est réellement lancé, sans erreur, et dure 4 s au plus d'affilée |
| B3 | il s'éclaire | visage et rubans affichent autre chose que `default` pendant le bug |
| B4 | il ne roule pas | aucune vitesse non nulle envoyée aux roues, position du robot inchangée |
| B5 | il finit bien | durée tenue à 1 s près, puis cou au centre, bras au repos, visage et rubans à `default` |
| B6 | il se coupe | « stop » au milieu : tout revient au repos en moins de 1 s |
| B7 | il part seul | impro allumée, Didier arrêté et silencieux : un bug sort sans qu'on le demande, annoncé 2 s avant ; aucun pendant un verrou « stop », aucun impro éteinte (son état au démarrage) |

B1 à B6 se jouent pour chacun des huit bugs, B7 une seule fois. Un bug dont le fichier change
repasse l'épreuve.

**Étage 2, David : garder ou refaire, sur la page scène.** Sous chaque bouton du panneau « Bugs
joués », qui existe déjà : **Garder** et **À refaire**, avec une note libre. L'avis va dans le
registre des validations de sim (`data/json/validations-sim.json`), attaché à l'empreinte du
fichier comme la validation à l'œil des roues : si le bug est modifié, l'avis tombe et le bug est
à revoir.

| Avis de David | Didier le joue seul en sim | Sur le vrai robot |
|---|---|---|
| pas encore vu | oui, pour que David le découvre | non |
| garder | oui | oui, après le protocole caméra hors sol |
| à refaire | non | non |

Limite : l'épreuve vérifie que le son est lancé, pas qu'il s'entend dans la pièce. Cela, c'est
David qui le juge.

## 9. Lots

| Lot | Contenu | Modèle | État |
|---|---|---|---|
| B0 | déclenchement : Didier joue un bug de lui-même à l'arrêt, l'annonce, le coupe sur stop, et sait qu'il l'a joué | Opus, relecture Fable | en cours le 25/12 |
| B1 | son des séquences audible en sim ; vue du corps sur la page vérifiée ou ajoutée | Sonnet, Opus | son entendu le 25/12 (`begaiement`, `mise_a_jour`) ; bras vus de dos, tête invisible de dos ; vue de face vue en sim le 25/12 (une seule caméra rendue, facteur temps réel 1,0) ; servos de la sim bornés en vitesse : le cou montait à 85° pour 30° demandés |
| B2a | préalables de sécurité de B2 : un seul « stop » coupe vraiment le son, en moins d'une demi-seconde ; une séquence remplacée rend son, cou et bras ; aucun bug seul si le robot bouge ou si sa vitesse n'est pas mesurée | Opus | **fait le 25/12**, stop mesuré en sim : son coupé en 0,4 à 0,5 s ; à écouter sur le Pi (T179) |
| B2 | contrat du §7 ; les huit séquences ; les sons fabriqués | Sonnet | **fait le 25/12** : les huit joués en sim, vus de face, sons mesurés, robot immobile ; à juger par David (B3) |
| B2 bis | validation du §8 : épreuve `bugs` de la fumée, boutons Garder et À refaire, registre, sélecteur qui saute les bugs à refaire | Sonnet (épreuve), Opus (page, registre, sélecteur) | **fait le 25/12** : épreuve 49 verdicts sur 49 en sim, avis de David essayés sur la page |
| B3 | séance avec David : il trie les huit, règle fréquence et annonce | — | après B0 à B2 bis |
| B4 | un bug à roues par le régisseur (option B du §4) | spec Fable, code Opus, relecture adverse | seulement si David le demande |

## 10. Questions pour David

1. **Roues.** D'accord pour un premier jeu sans roues, et un bug à roues ensuite, par le régisseur
   seulement ? Avis : oui.
2. **Voix.** D'accord pour de courtes phrases dites par la voix de Didier dans un bug (« mise à
   jour, trois sur quarante-sept », « hein ? »), en plus des bruits ? Avis : oui.
3. **Bugs en marche.** Les veux-tu aussi quand Didier roule sur sa route (sans roues, le corps
   bouge pendant qu'il avance), ou seulement à l'arrêt ? Avis : à l'arrêt d'abord, la marche
   ensuite si les huit plaisent.

## 11. Révision du 26/12 : des scènes, avec les roues

Séance de David du 26/12 ([note](../seances/2026-12-26-seance-bugs.md)). Verdict : « tout est à
revoir, l'impact visuel doit être le plus important possible ».

### 11.1 Ce que David a dit, et ce qui change

| Remarque | Avant | Maintenant |
|---|---|---|
| « Il faut absolument inclure les roues, sinon ça ne rend pas grand-chose » | pas de roues (§4, option A) | **tout bug bouge les roues** |
| « Une coupure, et les roues continuent ? » | un bug lancé en marche laissait Didier rouler | **un bug commence par arrêter Didier net** ; l'arrêt fait partie du jeu |
| « Les bugs doivent être scénarisés : Didier décrit son problème, exagère » | bruits, deux phrases enregistrées, rien d'autre (§2) | **un bug est une petite scène** : Didier en parle pendant qu'il le vit |
| « Bras en grève : on va éviter le salut nazi » | un bras tendu levé, tenu 3,5 s | **jamais un bras seul tendu et tenu levé** (règle de contrat, §11.4) |
| « Le côté plat du bras est à la verticale » (sim) | pale large vue de face | pale le long du flanc, comme sur le robot (corrigé le 26/12) |

### 11.2 La scène d'un bug

Quatre temps, de 12 à 30 s (la borne de 15 s tombe ; les bugs du spectacle de David durent 30 s) :

1. **L'arrêt.** S'il roulait, Didier pile. C'est l'accroc : le public voit que quelque chose lâche.
2. **La crise.** Roues, cou, bras, yeux, son, lumière. Le corps entier, visible de dos et de loin.
3. **Il le dit.** Pendant la crise, Didier décrit ce qui lui arrive et en rajoute. La phrase n'est
   pas écrite d'avance (décision du 08/12) : chaque bug porte une **consigne de jeu** (champ
   `direction`, qui existe déjà), la bouche invente sur l'instant. Exemple pour `tete_figee` : « ta
   tête est coincée de côté, tu forces, tu paniques, tu accuses le vent ».
4. **La retombée.** Il se remet, revient face à sa route, et repart comme après tout arrêt qu'il a
   décidé lui-même.

### 11.3 Les roues : par où, et jusqu'où

La piste `wheels` d'une séquence ne va plus droit aux moteurs depuis le lot L5-1 : elle passe par
le corps sûr puis par l'arbitre des vitesses, sous la télécommande, le pilotage web et la route. Le
§4 l'écartait pour une raison qui n'est plus vraie. C'est le chemin des bugs du spectacle de David
(`bug2`, `upgrade`) ; les bugs joués le prennent, avec des bornes en plus.

| Règle | Valeur | Qui la tient |
|---|---|---|
| Pivots sur place seulement : roue gauche = − roue droite | ni avance ni recul dans ce jeu | contrat (fichier refusé sinon) |
| Consigne de roue | 0,29 au plus, soit 57° par seconde : c'est ce que le corps sûr laisse passer en sim ; au-delà il rabote en silence et l'angle écrit ne serait plus l'angle joué | contrat |
| Dernière image des roues | zéro | contrat |
| Rotation d'un seul tenant | un tour au plus | contrat (durée × consigne) |
| Avant un bug en marche, Didier quitte sa route par une halte, pas par un « stop » | voir « Halte » ci-dessous | sélecteur (demande), régisseur (arbitre), pilote de route (exécute) |
| Arrêt d'urgence, corps sûr verrouillé | les roues ne tournent pas, ou le bug ne part pas | corps sûr, inchangé |
| Obstacle ou personne dans la zone d'arrêt | le corps sûr décide : pivot refusé si le cercle de pivot est touché, sinon ralenti à 0,3 rad/s (17° par seconde) ; l'angle joué est alors plus petit que l'angle écrit | corps sûr, inchangé |
| « Stop », de n'importe qui | séquence coupée, roues à zéro en moins d'une demi-seconde | chaîne d'arrêt existante, à mesurer avec les roues |
| Télécommande | passe devant le bug | arbitre des vitesses, inchangé |

Un bug doit rester lisible si le corps sûr retient les roues : cou, bras et parole le portent alors.

**Halte (tranché le 26/12, après le lot B5b).** Sous un « stop », la route reste allumée à vitesse
nulle et son pilote envoie un zéro à chaque tick, au-dessus des roues d'une séquence : c'est voulu,
un arrêt posé ne doit jamais ouvrir les roues à une animation. Un bug lancé après un « stop » jouerait
donc sans roues ; depuis T238 (29/12), il est refusé tant que Didier n'est pas reparti. Trois voies ont été pesées :

| Voie | Avis |
|---|---|
| Le pilote de route se tait pendant un bug | écartée : elle perce la règle ci-dessus dans le nœud qui produit les vitesses, et il faudrait lui apprendre ce qu'est un bug |
| Le régisseur éteint la route puis la rallume | écartée : un « off » envoyé par lui ressemble à un « Route OFF » de David, dans une logique de reprise déjà relue trois fois |
| Les pivots du bug passent par le régisseur | écartée : ils ne seraient plus calés sur le cou, les bras et les sons de la séquence |
| **Didier quitte sa route par une manœuvre, comme pour une lubie** | **retenue** |

Une lubie n'arrête déjà pas Didier par un « stop » : elle demande un pivot au régisseur. À la fin de
ce pivot, la route est quittée, son pilote se tait, et un « go » la relance par un chemin existant.
Le bug fait pareil avec une manœuvre vide, la **halte** : zéro franc, route quittée, état « arrivé »
tout de suite, sans attendre l'odométrie. Le régisseur ne l'accepte que de Didier, et seulement
quand la route roule. La reprise est celle d'après une lubie.

Ce qui retient les roues ensuite ne change pas : corps sûr, arbitre des vitesses (une demi-seconde
sans consigne), homme-mort. Si le pilote de route redémarre pendant le bug, il renaît éteint.

**Relecture adverse du lot B5b (26/12) : non fusionnable, corrigé en deux lots.** Trois défauts
bloquants, tous en sim : couper la route en plein bug de la page libérait ses roues ; un fichier
aux images serrées passait le contrat et jouait près de cinq tours ; le champ `time` du message
étirait un bug hors contrat. Le contrat juge désormais ce qui est joué : images espacées d'au
moins 100 ms, cap cumulé à un tour au plus du départ, zéro final 200 ms avant la fin, aucune roue
la première seconde. Toute commande de route de David coupe le bug. En sim, le lidar ne voit pas
derrière : un pivot y part sans voir l'arrière, comme pour tout pivot du régisseur.

Cas laissés tels quels, en connaissance de cause :

- Bug lancé de la page pendant un geste (« aller voir ») : le geste est suspendu, le bug joue AVEC
  ses roues, une fois arrêté. Écrit d'abord « sans roues », à tort : le pilote de route ne tient un zéro que
  sur sa route ; un geste abandonné, il se tait, comme route éteinte (mesuré en fumée le 26/12).

**Après un STOP de David, ou curseur de vitesse à 0 : aucun bug**, même cliqué par lui, jusqu'à son
GO (ou jusqu'à ce que le curseur remonte). Une Route OFF seule coupe le bug en cours, mais
n'empêche pas d'en lancer un ensuite : route éteinte, il est au repos.

**Sélecteur relancé (T194, 26/12).** Tué puis relancé, il oubliait ce STOP et ce curseur : route quittée, un bug
cliqué ensuite pivotait. L'état latché du régisseur les lui redit : au premier état lu, un arrêt posé vaut un STOP
de David (l'état ne dit pas qui l'a posé : sens sûr), un curseur à 0 bloque jusqu'à ce qu'il remonte. En mode dégradé
(relais stop / go seul), les deux mêmes règles coupent un bug vu en scène ; la route qui conduit (`on`, `goto`) aussi
(T243) : personne n'y demande la halte, il jouerait sans ses roues, en avançant. Route éteinte ou manœuvre
finie (`arrived`), il joue. Au bout de l'itinéraire la route reste `on` : coupé aussi, dans le doute.

**Route OFF, pilote de route mort (T195, 26/12).** Le sélecteur n'apprenait la Route OFF que par la cause publiée
par le pilote de route : mort, l'ordre était perdu et le bug pivotait jusqu'à sa fin. Il lit maintenant l'ordre
lui-même. Un « off » sur `route` vient toujours de David ; la halte et l'abandon d'un geste passent par `route_goto`
(gravé par un test) :

| Émetteur de « off » sur `route` | Auteur |
|---|---|
| Page scène, bouton Route OFF | David |
| STOP de la régie (`stop_all_commands`) | David |
| Régisseur, `_redire_off` : le « off » de David croisé avec notre « on », redit une fois | David |
| Bancs de simulation (`machines/sim/`) | jouent David |

**Fichier hors contrat (T196, 26/12).** Un fichier posé à la main dans `bugs-joues/` n'était jugé par personne avant
de jouer. `animations_node` rejuge maintenant le type, la durée, les roues, le relais, le cou et les bras au moment de jouer, avec les
règles du contrat ; hors contrat, ou rangé hors du dossier, il refuse et la séquence en cours continue. Et le sélecteur relit son inventaire quand un
fichier du dossier a changé, pour surveiller aussi un bug ajouté ou modifié en marche. Un fichier
refusé pour son seul son ou sa lumière est joué si on le demande par son nom : le sélecteur ne le propose pas, mais il
surveille et coupe tous les noms du dossier.

**Vrai robot.** Le lidar ne voit que l'avant : le corps sûr y refuse aujourd'hui tout pivot. Les
bugs y joueront donc d'abord sans roues, jusqu'à la couverture des flancs. S'ajoutent la validation
à l'œil de chaque piste de roues (registre), le protocole caméra hors sol et l'étalonnage des bras
(T181).

Avance et recul (le « va-et-vient » de `breakdown`) : pas dans ce jeu. Le recul n'a pas de capteur,
l'avance demande de connaître le bord du chemin. À rouvrir après la séance, si les pivots ne
suffisent pas.

### 11.4 Le catalogue, refait

Quatre d'entre eux sont écrits geste par geste dans
[`etude-choregraphies.md`](etude-choregraphies.md). Les huit noms restent ; tout le reste change. Les avis « garder » et « à refaire » tombent d'eux-mêmes
(ils sont attachés au fichier).

| id | Ce que le public voit | Roues | Consigne de jeu pour la bouche |
|---|---|---|---|
| `coupure` (16 s) | il pile, noir complet, les bras tombent, la tête pend ; quatre secondes de rien ; il se rallume en sursaut et cherche où il est | à la reprise : quart de tour à gauche, demi-tour à droite, retour | il a eu un trou noir, il ne sait plus où il est ni depuis quand, il soupçonne qu'on l'a débranché exprès |
| `court_circuit` (23 s) | il part en vrille : un tour sur lui-même, bras désaccordés, lumières emballées, puis l'autre sens | un tour à gauche, un tour à droite | ses roues ne lui obéissent plus, il crie qu'on l'arrête, il a le tournis |
| `tete_figee` (20 s) | la tête se bloque de côté ; pour regarder devant, il tourne tout le corps, la tête reste de travers, il insiste | trois pivots du côté opposé à la tête, puis retour d'un coup avec elle | sa tête est coincée, il force, il accuse le vent ou un passant |
| `bras_en_greve` (15 s) | un bras pend, mort ; il secoue tout son corps pour le réveiller, l'autre bras s'agite | secousses sèches gauche-droite, six fois | son bras gauche fait grève, il négocie avec lui, il menace de le remplacer |
| `mise_a_jour` (20 s) | garde-à-vous ; il fait un tour complet par crans, un bip par cran, comme une barre de progression | huit crans de 30°, trois faux départs, puis 120° d'un trait | il annonce sa mise à jour, supplie qu'on ne l'éteigne pas, se plaint qu'elle tombe toujours mal |
| `faux_redemarrage` (25 s) | noir, puis il essaie ses moteurs un par un : bras, cou, roue gauche, roue droite | deux petits pivots, un par roue | il fait l'appel de ses pièces à voix haute, s'étonne de celles qui répondent |
| `begaiement` (12 s) | il bute sur une syllabe, et tout le corps bute avec : même à-coup de roues, de tête et de bras | petits à-coups du même côté, puis retour | (la syllabe en boucle, puis) il s'excuse, vexé, et prétend que c'était voulu |
| `tic` (12 s) | un sursaut de tout le corps, trois fois, de plus en plus fort | pivot sec de 20°, 40°, 60° et retour | il fait comme si de rien n'était, de moins en moins crédible |

Règle des bras, pour le contrat : jamais un bras **seul** levé au-dessus de l'horizontale et tenu
plus d'une demi-seconde. Un bras levé bouge, ou les deux le sont.

### 11.5 La parole pendant le bug

- Chaque bug dit l'instant de la scène où la voix doit commencer (`direction_ms`) ; la consigne part
  à la bouche deux secondes avant, le temps de la réponse du modèle, et la phrase tombe dans la crise.
- Pendant le bug, la séquence garde le corps ; la voix passe par-dessus (c'est déjà le cas : la
  bouche parle, son animation de parole est retenue).
- Les bruits de la séquence se placent à l'arrêt et à la retombée, pas sous la voix.
- Si la bouche est coupée, en panne ou trop lente, le bug se joue quand même, muet de paroles : les
  bruits restent.
- La borne « 4 s de son d'affilée » ne vaut que pour les bruits de la séquence. Pendant que Didier
  parle, un « stop » est entendu par l'écoute de garde, comme dans toute réplique.

### 11.6 La validation (remplace les lignes B4 et B7 du §8)

| # | Verdict | Vert si |
|---|---|---|
| B4 | les roues jouent, bornées | il tourne d'au moins 20°, son essieu ne s'éloigne pas de plus de 0,15 m, finit à 20° au plus de son cap de départ (modulo 360° ; `mise_a_jour`, un tour sans retour : 10 % de ce tour, le corps simulé glisse de 6 à 8 %), vitesse nulle à la fin |
| B6 | il se coupe | « stop » au milieu : roues à zéro en moins de 0,5 s, le reste au repos en moins de 1 s |
| B7 | il part seul, même en marche | interrupteur allumé, Didier sur sa route : il s'arrête, joue, repart seul ; rien sous un verrou « stop » ni interrupteur éteint |
| B8 | il pile | lancé pendant qu'il roule : vitesse nulle en moins de 1 s, avant le premier pivot |
| B9 | il en parle | la consigne du bug arrive à la bouche (vérifié sur le message, pas sur la phrase dite) |
| B10 | il ne force pas | un obstacle dans le cercle de pivot : aucune rotation, le bug va au bout sans roues ; un obstacle dans la zone d'arrêt mais hors du cercle : rotation à 0,3 rad/s au plus (cette seconde moitié n'est pas éprouvée) |

Ajouté par la relecture de sécurité, mesuré sur `cmd_vel` et sur la vitesse vraie, bug lancé de la
page : route « on » (R1) et « off » (R2) : pivots purs ; pendant un geste (R3) : arrêté, puis pivots purs ; Route
OFF (R4) ou curseur à 0 (R5) en plein pivot : zéro en moins de 0,5 s jusqu'à la fin prévue ; sous un
« stop » (R6) : aucune rotation. L'épreuve est refaite (lot B5e) ; détail dans
[`../operations.md`](../operations.md).

### 11.7 Lots

| Lot | Contenu | Modèle |
|---|---|---|
| B5a | bras de la sim dans le bon sens | fait le 26/12 |
| B5b | **[sécurité]** roues dans le contrat (§11.3), arrêt de la route par le sélecteur avant tout bug, bug en marche, coupure mesurée avec les roues | Opus, relecture adverse Fable |
| B5c | les huit séquences et leurs bruits (§11.4), règle des bras, durée jusqu'à 30 s | Sonnet |
| B5d | consigne de jeu envoyée à la bouche (§11.5) | Opus |
| B5e | épreuve `bugs` refaite (§11.6) | codé le 26/12, à passer en sim |
| B6 | séance avec David | — |

### 11.8 Couper la parole à Didier

Demande de David le 26/12 : pouvoir parler pendant que Didier parle. Aujourd'hui, pendant une
réplique, seule l'écoute de garde tourne : elle ne retient que les mots d'arrêt, tout le reste est
jeté.

- **Au casque (sim)** : faisable tout de suite. Le micro n'entend pas Didier ; une phrase de David
  peut couper la réplique et devenir le tour suivant.
- **Sur le robot** : le corps de Didier est l'enceinte, le micro l'entend plus fort que David.
  Il faut que la carte micro retire la voix de Didier de ce qu'elle capte. Elle a cette fonction ;
  elle n'a jamais été mesurée ici. Sans elle, Didier se couperait lui-même la parole.

Ticket T188 : lot « casque » d'abord, mesure sur la carte micro au prochain essai du Pi.

**Lot « casque » codé le 26/12** (`ai/ecoute_garde.py`, « COUPER LA PAROLE »), actif avec
`CHAT_MICRO_CONFIANCE` seulement, donc en simulation. Dès deux mots de David, Didier se tait, attend
la fin de la phrase et y répond en sachant qu'il a été coupé. Un mot seul (« oui ») ne le coupe pas.
Les mots d'arrêt passent d'abord. Un geste pas encore parti de la réplique coupée ne part pas ; une
route en cours continue. Il faut un vrai casque : avec les haut-parleurs du PC, Didier s'entend (un
filtre écarte les phrases faites de ses propres mots, sans garantie).

## 12. Qui arrête une séquence (constat du 28/12, T177)

| Source | Chemin jusqu'à la séquence |
|---|---|
| `e_stop` (aucun éditeur à ce jour, W1) | avant T177 : roues seules (verrou du mux, corps sûr) ; depuis : `animations_node` et `servo_node` l'écoutent |
| `corps_sur/etat` verrouillé | roues coupées par le corps sûr ; séquence coupée par le sélecteur seul, et seulement un bug joué ; le sélecteur ne tourne qu'en simulation |
| STOP de la page, STOP de la télécommande | `animation=false` directement à `animations_node`, sans le sélecteur |

Sous `e_stop`, les servos restent où ils sont, bras compris ; « stop » ne les ramène au repos qu'une fois
l'arrêt levé. En simulation, la séquence est coupée mais les servos simulés reviennent au repos.
