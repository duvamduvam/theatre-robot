# Étude UX de la télécommande — étape 1 : usages, inventaire, trois options à cliquer

*Écrite le 29/11/2026 (Fable). **Rien n'est acté** : cette étape se valide en séance, en cliquant
[`ux-telecommande/maquette-regie.html`](ux-telecommande/maquette-regie.html) (un fichier, aucun réseau,
double-clic). Elle précède la spec du lot L4 (télécommande neuve,
[`etude-architecture-globale.md`](../etude-architecture-globale.md) §6).*

Demande d'origine (15/11) : une étude interactive, avec des propositions à valider, « le bon
moment pour revoir le fonctionnement dans son ensemble ». C'est la troisième des trois interfaces
de [`chantiers.md`](../chantiers.md) : la télécommande de **contrôle direct**, qui n'édite rien.

## 0. Ce qui est déjà décidé, et que cette étude ne rouvre pas

| Décision | Source |
|---|---|
| Boîtier RP2040 en série USB, pas de HID ; manche + **homme-mort sur un bouton séparé** + 4 touches = navigation (haut, bas, valider, retour) | [`etude-telecommande-usb.md`](../etude-telecommande-usb.md) §4.2-4.4 |
| **Le menu est inerte tant que l'homme-mort est tenu** ; la conduite ne passe ni par le menu ni par l'hôte | idem §4.4, §4.7 |
| Le menu vit côté hôte ; OLED du boîtier mis de côté (01/11) | idem §4.6 |
| Deux modes nommés, état visible : **MANUEL** (Twist direct, homme-mort tenu) et **CONSOLE** (ordres macro + battement de cœur ; télécommande muette > 1 s = zéro et verrou) | [`etude-autonomie-improvisation.md`](../etude-autonomie-improvisation.md) §8 |
| Un cœur sans écran (`ui_state` latché, `ui_action`), des afficheurs interchangeables ; panneau dans la page scène ; **une action venue du web ne touche jamais les roues par le menu** | [`architecture-ui-telecommande.html`](../architecture-ui-telecommande.html) |
| STOP de David = verrou « console », levé seulement par un GO console ; STOP et GO restent deux boutons | [`spec-S1-ordres-propositions.md`](../spec-S1-ordres-propositions.md) R3, [`spec-refonte-page-scene.md`](../spec-refonte-page-scene.md) |
| STOP IMPRO = un bouton du gant, distinct du STOP des roues et du bouton de désignation | [`etude-improvisation.md`](etude-improvisation.md) §4 |
| Désignation « c'est moi » par un bouton du gant | [`etude-identification-acteur.md`](../etude-identification-acteur.md) |
| La télécommande n'édite rien : on édite à travers le robot | `etude-architecture-globale.md` §5 |

**Révisé par David le 29/11 (tout tactile)** : l'écran est tactile, donc la navigation, STOP et GO
sont **sur l'écran** ; STOP est aussi au gant. Le boîtier ne porte plus que le manche et
l'homme-mort. Les 4 touches de navigation de la première ligne du tableau (décision du 14/09) et
les boutons STOP / GO dédiés du boîtier (question 2) sont abandonnés : « un matériel spécial pour
des boutons qu'on peut avoir sur l'écran ? ».

**Homme-mort abandonné par David le 29/11** (« je ne vais pas appuyer en permanence sur un
bouton ») : il n'aurait été tenu que pendant la conduite au manche, je recommandais de le garder en
gâchette, David a choisi une **touche « Armer le manche » sur l'écran**. Cela remplace les deux
premières lignes du tableau (décisions du 14/09). Pour que le manche armé ne traîne pas, la
maquette propose trois désarmements automatiques : STOP, un changement d'onglet, 10 s manche au
centre. **À traiter par la spec L4, chaîne d'arrêt, relecture adverse avant le terrain** : manche
coincé ou accroché une fois armé, télécommande qui tombe, refus d'armer si le manche n'est pas au
centre, battement de cœur, coup-de-poing W1 comme seul arrêt matériel.

État du matériel au 29/11 : le gant n'est pas en service et rien n'est fabriqué côté boîtier. Tout
ce qui suit est donc de la conception ; aucune cote, aucun essai en main.

## 1. Les usages réels

Trois personnages : **David** (acteur et régisseur, seul), **Didier**, et, en télé-présence
seulement, le **référent** au téléphone ([`etude-interface-web.md`](../etude-interface-web.md) §2).

| Situation | Où est David | Ses mains | Ses yeux | Ce qu'il fait | Avec quoi |
|---|---|---|---|---|---|
| **Scène**, spectacle écrit | en jeu, à côté de Didier | prises par le jeu, gants enfilés | sur le public et sur Didier | lance la réplique suivante, coupe une animation | le gant, à l'aveugle |
| **Rue**, déambulation | marche près de Didier ; il reste « la protection contre le vide » (un lidar 2D ne voit ni bordure ni marche) | une main sur le boîtier quand il conduit, libres sinon | sur le sol et les passants | conduit par moments (MANUEL), laisse jouer (CONSOLE), arrête, coupe l'impro, se désigne | boîtier + gant ; l'écran en coup d'œil |
| **Avant de jouer** | debout, télécommande en main | libres | sur l'écran | vérifie que tout répond, choisit le fil | l'écran de la télécommande |
| **Répétition** (sim, atelier) | assis au PC | clavier, souris | sur la page scène | tout, et il regarde ce que la télécommande croit | page scène + son panneau « Télécommande » |

Trois conséquences :

1. **En jeu, l'écran ne se lit pas : il se consulte.** Tout ce qui sert pendant le jeu doit être une
   touche physique dont le sens ne change jamais. L'écran sert avant (« est-ce que tout est
   prêt ? ») et répond pendant à une seule question : « pourquoi il ne bouge pas ? ». C'était le
   défaut 5 de la séance du 08/11 ([`seances/2026-11-08-a1-casque.md`](../seances/2026-11-08-a1-casque.md)) :
   le STOP tenait le corps et rien ne le montrait.
2. **Le geste le plus fréquent est aussi le plus simple** : aujourd'hui, une touche du gant
   (« pl next ») fait avancer la liste des répliques. Tout le reste est rare.
3. **La répétition n'a pas besoin de la télécommande en main** : le panneau de la page scène joue
   le même cœur. C'est ce qui permet de valider cette étude, puis L4, sans matériel.

*Hypothèses à confirmer en séance* : où l'écran est porté pendant le jeu (question 5), et le
fait que David ne conduit jamais pendant une réplique écrite.

## 2. Inventaire chiffré de l'ancienne télécommande

Relevé dans `legacy/dadou_control_ros/` le 29/11 (`buttons/button_config.py`, `gui/small_gui.py`,
`gui/windows/small/*`, `control_config.py`, `json/playlists/`). **C'est une lecture du code** :
aucun journal d'usage n'existe, donc « ce qui sert » est déduit du code et des décisions, puis
soumis à David (questions 3 et 4).

### 2.1 Ce qu'il y a

| Quoi | Nombre | Détail |
|---|---|---|
| Périphériques | **11** | 10 séries USB (5 boutons de couleur, `buttons`, 2 gants, manche, faders) + 1 manette |
| Touches des gants | **24** | 22 affectées, 2 vides (depuis le 07/11) |
| Touches de la manette | **15** + 4 axes | toutes affectées ; **12 doublent une fonction du gant**, 3 lui sont propres (suis-moi, stop suivi, regard libre) |
| Fonctions distinctes sur des touches | **26** | 22 du gant + « réplique suivante » (mode playlist) + 3 de la manette |
| Contrôles à l'écran (`SmallGui`) | **35 à 38** | barre : 4 (P, K, C, M) ; playlist : 4 + la liste ; grille : 12 ; réglages : 9 ; modes : 6 ou 9 |
| Fils de répliques (« playlists ») | **7** fichiers, **228** lignes | 4 fichiers atteignables depuis l'écran (89 lignes), 3 inatteignables (139 lignes) |
| Fenêtres de l'ancien éditeur (`NormalGui`) | **7** | jamais lancées : `main_gui.py` n'ouvre que `SmallGui` ou l'écran LCD |
| Page scène, pour comparaison | **41** boutons, 4 listes, 9 champs | « un cockpit d'une trentaine de boutons » le 08/11 |

### 2.2 Ce qui ne marche pas, ou ne dit pas ce qu'il fait

- **L'écran « K » (grille des touches) ne peut plus s'ouvrir** : `SmallControl.create_grid` lit
  `items[key][NAME]` et deux touches valent `0` depuis le 07/11. Lu dans le code, pas exécuté.
- **9 cases « VIDE »** dans les grilles de modes (7 + 2) : un clic y demande un mode ou une playlist qui
  n'existe pas.
- **4 des 5 boutons de couleur sont muets** : leur type `button` n'est lu par aucune boucle
  (`check_inputs` ne lit que `input_key`, manche et faders).
- **Des libellés contredisent la commande** : sur la manette, « larm down » lève le bras et deux
  touches s'appellent « neck left » ; au gant, « leye » commande l'œil droit et « reye » le gauche.
- **Se désigner se fait au gant, relâcher à la manette** (commentaire du code : « bancal en jeu »).
- **Les roues sont sur 4 touches du gant, sans homme-mort** : incompatible avec le MANUEL décidé.
- **Un seul fil conducteur passe par l'écran** : les entrées sont lues dans la boucle Tk ; un écran
  figé fige la conduite (constat de `architecture-ui-telecommande.html` §1).

### 2.3 Ce qui sert, par famille, et ce que L4 en fait

| Famille | Commandes aujourd'hui | Proposition pour L4 |
|---|---|---|
| Répliques | suivante (gant), envoyer, stop, choisir le fil | **gardé** : 1 touche du gant ; le fil se choisit à l'écran, hors jeu |
| Roues par touches | 4 (gant) + 4 (manette) | **supprimé** : manche + homme-mort, Twist direct (décidé) |
| Regard | c'est moi (gant), regard libre (manette) | **gardé**, les deux au gant |
| Animations | bug, bug1, stop | « bug » devient les bugs joués du répertoire, coupés par STOP IMPRO (décidé) ; « stop » (couper la réplique en cours) : 5e touche possible (question 3) |
| Membres à la main | bras 4, cou 2, yeux 4 (gant) + 4 (manette) | **hors du jeu** : à l'atelier seulement (question 4) |
| Voix et klaxon | voix robot, voix off, mute, klaxon (relais) | **à trancher** (question 4) |
| Suivi aux roues | suis-moi, stop suivi (manette) | hors L4 : SIM-ONLY, reviendra comme ordre console |
| Réglages | vitesse, luminosité, tête au repos, « random » | vitesse et luminosité à l'écran, hors jeu ; « random » devient Impro ON/OFF |
| Système | exit, reload, shutdown, reboot, reload USB | 2 lignes de réglages : relire l'USB, éteindre (avec confirmation) |
| **Nouveau** (n'existait pas) | — | STOP, GO, 5 ordres console (Va là, Joue avec lui, Ignore, Reviens, Plus lent), STOP IMPRO, homme-mort, battement, état du corps |

Bilan : de 26 fonctions sur touches et 35 contrôles d'écran, on passe à **4 touches de gant, 3
gestes de boîtier (STOP, GO, homme-mort) et 6 tuiles**. Ce qui disparaît du jeu n'est pas perdu :
c'est sur la page scène ou dans les réglages.

## 3. Principes

1. **Les gestes de sécurité ne sont jamais dans un menu.** STOP et GO
   sont sur l'écran, au pied, toujours au même endroit quel que soit l'onglet ; STOP est aussi une
   touche du gant, qui agit même si l'écran est figé (révision du 29/11).
2. **Le manche n'agit que sur l'écran Conduire, une fois armé** (révision du 29/11, à la place du
   menu inerte homme-mort tenu). Quitter cet écran désarme.
3. **Une touche de jeu ne change jamais de sens.** Les deux seuls modes sont MANUEL et CONSOLE,
   et c'est un geste tenu qui les sépare, pas un écran.
4. **Au plus 6 actions par écran.** L'écran de la télécommande est un **LCD SPI 3,5" ILI9486,
   480 × 320, tactile (stylet)** (David, 29/11). Cela fait environ 74 × 49 mm, calculés depuis la
   diagonale, soit 6,5 px/mm. Une ligne de 40 px fait 6 mm, en caractères de 20 px (3 mm). La
   première version supposait le LCD 2,4" (320 × 240) d'après la bibliothèque
   `LCD_2inch4.py` de l'ancien dépôt : c'était faux. Les maquettes ont été refaites pixel pour
   pixel le 29/11, avec une case « taille réelle ». Le tactile au stylet ne sert pas en jeu, car
   le gant et les touches suffisent. Avec 4
   touches et une liste qui boucle, toute action est à 3 déplacements au plus.
5. **Deux boutons pour deux sens opposés, jamais une bascule** quand un corps de 50 kg en dépend
   (STOP / GO ; c'est moi / regard libre).
6. **L'écran montre l'état reçu du robot**, pas le dernier bouton pressé : mode, liaison, verrou,
   état du corps (`corps/etat`, lot S2a). Une commande refusée dit pourquoi, là où on regarde.
7. **Sans liaison, l'écran le dit en entier** et aucune commande ne fait semblant de partir.
8. **Les mêmes mots que la page scène** : STOP, GO, Va là, Joue avec lui, Ignore, Reviens, Plus lent.
9. **Les libellés viennent du robot** (catalogue reçu), jamais d'une table en dur : un libellé qui
   contredit sa commande (§2.2) devient impossible à écrire, et un test le grave.
10. **La télécommande n'édite rien** (décidé) et se règle hors jeu.
11. **Le retour visuel principal, ce sont les deux gros boutons STOP et GO eux-mêmes** (David, séance
    du 29/11) : celui qui est en vigueur est allumé plein, l'autre éteint, et l'état « séance pas
    lancée » se lit au même endroit, pas sur un troisième bouton à part. Vécu le 29/11 : trois
    « stops » signalés n'en étaient pas ; la séance n'avait jamais été lancée, et rien ne le
    montrait là où David regardait. Sous le bouton allumé : qui l'a posé et quand.

## 4. Trois architectures d'interaction

Les trois partagent le socle décidé (§0) : le même boîtier, le même gant, l'écran CONDUITE dès que
l'homme-mort est tenu, le pied d'écran rouge sous STOP, le voile « liaison perdue ». Elles ne
diffèrent que par **ce que l'écran montre quand on ne conduit pas**.

| | **A — Le fil** | **B — Le poste de jeu** | **C — Le moniteur** |
|---|---|---|---|
| Idée | l'écran est la liste des répliques ; « retour » ouvre les ordres et les réglages | un écran par situation : PRÊT avant, JEU (6 tuiles) pendant, CONDUITE homme-mort tenu | le menu proposé le 14/09 : une ligne par élément, qui le tient, à quelle valeur |
| Réplique suivante | 1 appui (gant) | 1 appui (gant) | 1 appui (gant) |
| « Va là : le banc » | 3 appuis | **2 appuis** | 5 appuis |
| Cou à +30° | absent (page scène) | absent (page scène) | 3 appuis |
| « Pourquoi il ne bouge pas ? » | pied d'écran | pied d'écran, et écran PRÊT avant de jouer | pied d'écran |
| Pour | le plus proche d'aujourd'hui ; parfait pour un spectacle écrit | suit les deux modes décidés ; les ordres console sont à plat, comme sur la page scène ; l'oubli « séance pas lancée » se voit avant de jouer | donne « tous les éléments » et l'arbitrage des actionneurs en direct : un vrai outil de diagnostic |
| Contre | la rue et l'impro passent au second plan, derrière « retour » ; aucun contrôle avant de jouer | 6 tuiles, pas une de plus : le reste est sur la page scène | lent et fait pour être lu : inutilisable en jeu ; invite à piloter des membres à la main devant le public |
| À coder en plus du socle | une liste | une grille, un écran PRÊT | une liste, un écran d'édition, la prise de main par élément |

Les maquettes de ces trois options, jugées ratées par David le 29/11, sont retirées : voir §4 bis.

### Recommandation

**B, le poste de jeu**, avec deux emprunts : la touche « suivant » du gant et la ligne « suivant :
… » viennent de A ; le moniteur de C est gardé **hors jeu**, dans les réglages, comme outil
d'atelier (il répond à la demande du 14/09, « qu'est-ce qui est actionné, avec quelle valeur », sans
se trouver sous le pouce en scène). B est la seule option où l'écran dit avant de jouer ce qui
manque, et où les ordres de la rue sont à 2 appuis. Son coût est assumé : la télécommande ne
commande plus chaque membre ; la page scène le fait.

## 4 bis. Design : repartir de l'ancienne, trois directions (29/11)

Retour de David sur les maquettes : « c'est moche, je ne retrouve pas mes écrans d'avant ; repars
de ce qui existait, améliore le design ; il faut que ce soit classe ». Les maquettes du §4 avaient
été dessinées sans regarder l'ancienne interface.

**L'existant, capturé** : le vrai `SmallGui` lancé sous un écran virtuel 480 × 320
([`ancien/capture.py`](ux-telecommande/ancien/capture.py)).

![Les écrans de l'ancienne télécommande](ux-telecommande/ancien/planche.png)

Ce qu'on en garde : la liste à gauche et les gros boutons tactiles à droite, les onglets en haut,
le gras italique, les couleurs bordeaux, orange, bleu pétrole et violet. Ce qu'on corrige : l'écran
K plante depuis le 07/11 (touches vidées), la liste et « down » sont rognés, rien ne dit l'état du
robot, la barre P K C M prend un quart de l'écran sans montrer l'onglet courant, Shutdown et
Reboot sont sans confirmation à côté des réglages, il reste des boutons « VIDE ».

**Trois directions**, sur les quatre mêmes écrans ([`design.html`](ux-telecommande/design.html)) :
A « Régie » (pupitre de théâtre, noir et ambre), B « Affiche » (crème, encre, italique gras et
aplats : l'héritage de l'ancienne), C « Néon » (le monde du visage LED). Dans les trois, le rouge
ne sert qu'à STOP et l'état STOP / GO est en pied d'écran. Je recommandais B (fond clair, plein
jour). **David a choisi A, « Régie », le 29/11.**

![A — Régie](ux-telecommande/design-A.png)
![B — Affiche](ux-telecommande/design-B.png)
![C — Néon](ux-telecommande/design-C.png)

**La maquette à cliquer, en « Régie »** : [`maquette-regie.html`](ux-telecommande/maquette-regie.html).
Quatre onglets : **Conduire** (armer le manche, le lâcher), **Jeu** (le fil, comme l'ancien écran P : réplique en cours, Envoyer, Coupe, ▲ ▼),
**Ordres** (six tuiles, « Va là » ouvre la liste des cibles), **Réglages** (fil, vitesse,
luminosité, impro, extinction avec confirmation). C'est l'organisation B du §4 avec le
fil de A en premier onglet. Tout se touche : le pied de l'écran est la paire STOP / GO (on y lit
l'état, on y appuie pour le changer).
Points à juger sur le vrai écran : la lisibilité des gris en plein jour, la taille des cibles au
doigt.

![Les neuf écrans de la maquette Régie](ux-telecommande/regie-planche.png)

## 5. Le lien avec la page scène

Le panneau « Télécommande » de la maquette montre trois choses, déjà prévues le 01/11 :

- **le miroir** de l'écran que David a dans la main (même `ui_state`) ;
- **les 4 touches**, cliquables : une action cliquée entre par la même porte que la touche physique,
  marquée `origine: web` ; « Conduire d'ici » est **refusé** (les roues web passent par
  `cmd_vel_web`, priorité 50, jamais par ce panneau) ;
- **le journal des actions** reçues par le cœur, avec leur origine et les refus.

Le STOP et le GO de la page scène et ceux du boîtier posent et lèvent le **même** verrou, et
s'affichent de la même façon (principe 11) : sur la page scène, ce sont les deux gros boutons qui
disent l'état, pas un texte ailleurs. La page
scène garde ce que la télécommande abandonne (membres, visage, édition).

## 6. Hors de cette étape

- L'arrêt d'urgence matériel (coup-de-poing sans fil, W1) : le STOP du boîtier est un ordre
  logiciel, il ne le remplace pas.
- La sémantique exacte du STOP pendant la conduite manuelle et le battement de cœur : chaîne
  d'arrêt, donc spec L4 (Opus au minimum, relecture adverse avant le terrain).
- Le choix pygame ou `cog`, la tenue en mémoire, le contenu final de l'écran du gant : essais sur
  la vraie carte, décidés le 01/11.
- Le retour haptique : `circuit_py/vibrator.py` existe dans l'ancien gant ; une vibration à
  chaque commande partie serait l'accusé de réception sans écran. À vérifier sur le matériel.

## 7. Questions pour David (à trancher en cliquant)

| # | Question | Recommandé | Comment l'essayer |
|---|---|---|---|
| 1 | Quelle organisation de l'écran : A, B ou C ? | **B**, avec le moniteur de C rangé dans les réglages | les 5 essais de chaque onglet ; comparer le compteur d'appuis |
| 2 | STOP et GO sur deux boutons dédiés du boîtier (gros rouge, petit vert), en plus des 4 touches ? | **oui** : jamais dans le menu ; l'OLED mis de côté a libéré deux broches du XIAO | appuyer STOP depuis n'importe quel écran, homme-mort tenu compris |
| 3 | Le gant réduit en jeu à 4 touches fixes : SUIVANT, STOP IMPRO, C'EST MOI, REGARD LIBRE ? | **oui** ; les roues quittent le gant (manche + homme-mort) ; une 5e touche COUPE (arrêter la réplique en cours) si tu t'en sers aujourd'hui | essai 1 de chaque onglet, sans regarder l'écran |
| 4 | Les commandes à la main (bras, cou, yeux), la voix au micro, le mute et le klaxon : lesquelles servent encore en jeu ? | **aucune au gant par défaut** ; membres à l'atelier (moniteur), voix et klaxon ajoutés au gant seulement s'ils servent dans un spectacle | onglet C, essai 2 : est-ce un geste de scène ? |
| 5 | Où est l'écran pendant le jeu, et l'écran PRÊT doit-il bloquer ? | écran **consulté, pas lu** (poignet ou ceinture) ; PRÊT bloque seulement si le robot ne répond pas | onglet B : couper la liaison, puis ↩ jusqu'à PRÊT |
| 6 | Quand tu relâches l'homme-mort après avoir conduit, Didier reprend-il son jeu tout seul ? | **non** : il reste à l'arrêt jusqu'à GO (explicite, pas malin) — la maquette montre la version la plus simple, où il reprend | tenir l'homme-mort, conduire aux flèches, relâcher |

| 7 | « Séance pas lancée » : un état de la paire STOP / GO (GO lance la séance si elle ne l'est pas), ou un bouton Séance à part comme aujourd'hui ? | **un état de la paire** : GO éteint et marqué « séance pas lancée », un appui sur GO la lance ; plus de bouton Séance séparé | page scène de la maquette : partir séance pas lancée, appuyer GO |

### Réponses de David (29/11, séance sim)

| # | Réponse |
|---|---|
| 1 | Les premières maquettes sont rejetées (mauvais écran, puis « moche, je ne retrouve pas mes écrans d'avant »). Après les trois directions du §4 bis : **design A « Régie »**, organisation en trois onglets Jeu / Ordres / Réglages. |
| 2 | D'abord oui, puis **révisé le même jour : tout tactile**. STOP et GO sont au pied de l'écran, STOP aussi au gant ; aucun bouton dédié sur le boîtier, et plus de touches de navigation. |
| 3 | **Oui**, avec une touche **BUG** en plus : elle marque l'instant dans le journal de la séance, pour retrouver un défaut après coup. Les autres touches, David verra plus tard. |
| 4 | **Rien au gant pour l'instant** ; à revoir plus tard. |
| 5 | Écran **au poignet**. Le blocage par PRÊT n'est pas encore tranché : retenu par défaut, le blocage seulement quand le robot ne répond pas. |
| 6 | **Oui** : après la conduite, Didier reste à l'arrêt jusqu'à GO. Révisé le même jour : plus d'homme-mort, la conduite s'arme et se lâche par une touche de l'écran (onglet Conduire). |
| 7 | **Oui** : « séance pas lancée » est un état de la paire STOP / GO, et GO la lance. Plus de bouton Séance séparé. |

**Étude close le 29/11** (« ok go » de David sur la maquette Régie tout tactile). Deux écrans
sont volontairement laissés hors de L4, parce que David les a remis à plus tard (réponse 4) : le
moniteur des membres à l'atelier, et un écran au gant. La suite est la spec de L4.
