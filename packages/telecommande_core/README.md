# telecommande_core — README-contrat

Généré par `tools/nouvel_appareil.py telecommande` (gabarit : `packages/theatre_gabarit/README.md`),
écrit au lot L4a-1 (29/11, spec [`docs/spec-L4-telecommande.md`](../../docs/spec-L4-telecommande.md)) ; le
chemin roues est le lot L4b.
Les 8 titres ci-dessous sont vérifiés par `theatre_gabarit.essais.verifier_appareil`.

## Rôle

La télécommande du spectacle : le **fil** de répliques (choix, position, envoyer, couper), les
**ordres** au jeu, **STOP** et **GO**, la **conduite** (L4b : un Twist sur `cmd_vel_remote`, manche armé
depuis l'écran, plafonné par la conf), et un **écran « Régie »** (480 × 320, dessiné
avec Pillow, la maquette `docs/etudes/ux-telecommande/maquette-regie.html`). Elle n'invente rien :
elle affiche ce que le robot dit (`corps/etat`, `rehearsal/state`, `scene/objets`, `catalogue`).

## Machine

Le Pi `c` (écran LCD 3,5" tactile) à terme ; en L4a, seulement en tests et, au lot L4a-2, en sim
(service `telecommande` du compose, pilotes `sim`, le PNG courant de l'écran). Nœud
`/didier/telecommande`, exécutable `telecommande_node`. Packages : `theatre_contrats`,
`theatre_interfaces`, `theatre_gabarit`, `telecommande_core`. `machines/telecommande/machine.yml`
reste celui de l'ANCIENNE télécommande (le Pi `c` la garde jusqu'au premier roulage au sol de la neuve) ;
la machine neuve (`docker/`, `scripts/`, `telecommande.yaml`) est écrite depuis L4a-2 pour la sim, déclarée au déploiement par le lot L4d.

## Topics

Relatifs, sous `/<ROBOT_NAME>/`. L'appareil n'a AUCUN ordre (registre : `ordres: {}`) : il écrit chez
le robot. Le nœud crée lui-même ses éditeurs et abonnements (`ros.py`) ; le gabarit ne sait
que l'état et le diagnostic.

| Topic | Type | Sens | QoS | Constante de `theatre_contrats` |
|---|---|---|---|---|
| `telecommande/etat` | `StringTime` | sortie | latché | `topics.TELECOMMANDE_ETAT` — enveloppe commune : cinq témoins, `liaison`, `manche` (armé), puis `ecran`, `toucher` et `gant` (vrai si la santé du pilote est `ok`, L4d-1c décision 47) |
| `telecommande/sim/toucher` | `StringTime` | entrée (sim) | `volatile(10)` | `topics.TELECOMMANDE_SIM_TOUCHER` — `{"x", "y"}` en pixels. Les trois `sim/*` n'existent qu'avec le pilote `sim` (refusé hors domaine 43) : avec le pilote matériel, aucun abonnement (`abonner_sim`, D42, L5-1b) |
| `telecommande/sim/manche` | `StringTime` | entrée (sim) | `volatile(10)` | `topics.TELECOMMANDE_SIM_MANCHE` — la position du manche d'essai en [-1, 1] : `{"x", "y"}` (boîtier) ou `{"gauche", "droite"}` (faders) ; s'en taire = manche muet |
| `telecommande/sim/figer` | `StringTime` | entrée (sim) | `volatile(10)` | `topics.TELECOMMANDE_SIM_FIGER` — `{"ms"}` (1 à 5 000) : le prochain rendu bloque, comme un framebuffer figé |
| `cmd_vel_remote` | `geometry_msgs/Twist` | sortie, 20 Hz armé | `volatile(10)` | `topics.CMD_VEL_REMOTE` — l'entrée `remote` de `twist_mux` (priorité 100, délai 0,5 s, hors corps sûr ; gravé avec `didier_drive/config/twist_mux.yaml`) |
| `diagnostics` | `DiagnosticArray` | sortie, 1 Hz | fiable, 10 | — statut `telecommande` : ERROR dès qu'une famille n'est pas `ok` (« toucher absent »), par la règle du gabarit |
| `audio`, `animation` | `StringTime` | sortie | `volatile(10)` | `topics.AUDIO`, `ANIMATION` — « Envoyer » (avec `time` = la durée en ms) et « Coupe » |
| `designate` | `StringTime` | sortie | `volatile(10)` | `topics.DESIGNATE` — le topic EXISTANT de la vision (`person_tracker_node`) : `"on"` (C'EST MOI) ou `"off"` (REGARD LIBRE), touches du gant |
| `jeu/console` | `StringTime` | sortie | `volatile(10)` | `topics.JEU_CONSOLE` — les ordres, STOP et GO, payloads de la page scène SANS `presence` (D23) |
| `rehearsal/cmd` | `StringTime` | sortie | `volatile(10)` | `topics.REHEARSAL_CMD` — `"start"` (GO d'une séance en attente ou terminée, T114) |
| `ticket` | `StringTime` | sortie | `volatile(10)` | `topics.TICKET` — « Noter un problème » (tuile Bug, touche du gant) : un texte, que le pont web écrit dans `log/tickets/` (origine `telecommande`) |
| `robot_lights` | `StringTime` | sortie | `volatile(10)` | `topics.ROBOT_LIGHTS` — `{"brightness": x}` de Réglages (T8) : 20 … 100 % = 0,06 … 0,3, le ruban entier (visage et corps) |
| `corps/etat`, `rehearsal/state`, `scene/objets`, `catalogue`, `jeu/intention` | `StringTime` | entrées | latché | `CORPS_ETAT`, `REHEARSAL_STATE`, `SCENE_OBJETS`, `CATALOGUE` (clé `playlists`), `JEU_INTENTION` |
| `roues/battement` | `std_msgs/Empty` | entrée, 5 Hz | best effort, 1 | `topics.ROUES_BATTEMENT` — le signal de vie de la chaîne roues, publié par `twist_deadman` (L4d-1a) : la **liaison** |

**Plus aucun signal de présence** (D23, décision de David du 30/11) : ni `superviseur/battement` (le
corps sûr l'écoute toujours, `exige: false` partout ; personne ne le publie), ni `presence` sur
`jeu/console`. Les fils du catalogue sont décodés par `theatre_contrats.fils` (D27).

## Comportement

Logique pure `telecommande_core/logique.py` (`Telecommande`), horloge en argument, tic à 20 Hz ;
UNE porte d'entrée `action(nom, origine, arg, t_ms)` (`ecran` ou `gant`), un toucher étant traduit par
la table des zones de l'écran **affiché** — la vue du dernier rendu, jamais recalculée à l'instant du
contact (D45, décision 69 : un pied passé de STOP à GO entre l'image et le doigt envoie le STOP visé) ;
écran pas `ok` ou jamais rendu : seul un contact dans la bande du pied agit, et c'est STOP (décision 72,
`ecran.dans_le_pied`, toute la largeur) ; aucun autre toucher n'agit (`ecran.py` dessine sans aucune règle).

1. **Liaison et jeu** (L4d-1a, spec L4 décision 27). La **liaison** se lit sur `roues/battement` (publié à
   5 Hz par le deadman du robot) : `ok` = reçu depuis 1,0 s au plus (`LIAISON_PERIMEE_MS`) ; `perdue` = déjà
   reçu, plus depuis ; `absente` = jamais reçu (un robot déployé sans L4d-1a ne bat pas). **Seule la
   conduite l'exige** (L4d-1c c-2, décision 63) : armer (refus `liaison_perdue` ou `liaison_absente`,
   puis `liaison_faible` s'il y a moins de **trois battements dans la dernière seconde**, décision 62),
   `cmd_vel_remote` et la 8e cause. Envoyer, BUG, C'EST MOI, REGARD LIBRE, luminosité, ordres et GO
   partent toujours (et se perdent sans dommage si le robot n'écoute pas) ; **STOP et Coupe ne sont
   jamais refusés**. Plus de voile (décision 64) : la liaison se lit au point de l'en-tête (vert ou rouge,
   tous les écrans), à la coche « robot » de l'écran Prêt, à la 3e ligne de l'écran Conduire (« liaison
   perdue : pas de conduite », « aucun signal des roues : pas de conduite »), au bandeau et au témoin.
   Le **pied** juge comme la page scène (décision 65, `didier_web/paire_jeu.py`, même table de cas
   testée des deux côtés) : armé « Manuel » ; pas de `corps/etat` frais = « Liaison · aucun retour du
   robot » (bouton STOP) ; puis la séance, le verrou de David, le corps sûr (T59 : « Retenu · corps sûr »,
   fond d'attente, bouton STOP), « Go » s'il roule (« en route ») ou fait un geste (« en plein geste ») ;
   arrêté de lui-même (09/12) « Arrêté · par Didier (lubie) · repart seul dans 4 s », bouton STOP ;
   arrêté sans autre cause « Arrêté · GO le relance ». Le **jeu** se lit sur `corps/etat`
   (périmé à 3 s) : `absent` et séance inconnue = « pas de jeu sur ce robot » (ordres et GO refusés,
   Ordres grisé ; le fil reste disponible) ; `perdu` = ordres et GO refusés (`jeu_perdu`, « le jeu ne
   répond plus »). Armer et Envoyer ne dépendent pas du jeu. Le témoin `liaison` et la coche « robot » de
   l'écran Prêt suivent la liaison ; le verrou de David et la coche « corps sûr » suivent le jeu.
2. **Séance lancée** = `rehearsal/state` à `en_cours`. **Verrou** = la cause de `corps/etat` (STOP
   console, mot d'arrêt, route off), affichée « console · HH:MM ».
3. **Envoyer** : `audio` et `animation` de la réplique, avec `duration` en champ `time` ; la position
   avance ; fin de fil refusée. **Coupe** : `audio` `"stop"` et `animation` `false`.
4. **Ordres** : `{"cmd": …}` (+ `cible` : l'`id` d'un objet de `scene/objets` pour « Va
   là », la cible de `jeu/intention` pour « Ignore »). Refusés, dans cet ordre : pas de jeu, jeu perdu,
   séance pas lancée, STOP actif (la liaison n'y est plus, décision 63).
5. **STOP** (écran ou gant) : `animation` `false`, puis `jeu/console` `{"cmd": "stop"}` — celui de la page
   scène ; toujours possible. Pendant 1 s ensuite, le gant ne fait que STOP, et une touche vue enfoncée pendant ce temps est
   ignorée jusqu'à 1 s après son relâchement (décision 78, `filtre_gant.py`). **Accusé** (T56, décision 76) : le bouton STOP du pied est rouge au repos ;
   touché avec un jeu `ok`, il clignote tant qu'aucune `jeu/intention` reçue après ne dit `verrou` (le
   verrou de David), sans limite (au-delà de 3 s, bandeau « STOP non reçu · retente ») ; accusé, il passe
   gris jusqu'à ce que Didier reparte. Jeu pas `ok` : aucun cycle, il reste rouge, et un cycle en cours
   n'est ni relancé ni fermé. GO ou un nouveau STOP avec un jeu `ok` ferment le cycle. Un verrou de David remplace STOP par GO au pied (décision 65) : le gris ne se voit
   alors pas ; sous le corps sûr (pied « Retenu »), le STOP reste et le gris se voit. **GO** : `rehearsal/cmd` `"start"` si la séance est `attente` ou `terminee`
   (T114 : la même règle que la page scène, `theatre_contrats.seance.LANCEES_PAR_GO`), puis `jeu/console` `{"cmd": "go"}`.
6. **BUG** (L4c, décision 15) : un texte sur `ticket` (d'où, l'onglet, le fil, la prochaine réplique) ;
   part sans liaison (décision 63) et sans jeu (le pont tourne aussi sur le vrai robot). **Catalogue** : un
   fil ou une réplique mal formés sont ignorés et dits (refus `catalogue_mal_forme`) ; jamais une
   exception dans le tic (D27).
7. **Gant** (L4a-2, décidé le 29/11) : **C'EST MOI** publie `designate` `"on"` (le suivi se verrouille sur la
   personne centrée), **REGARD LIBRE** `designate` `"off"` ; ils partent sans liaison ni jeu (décision 63 ;
   le suivi n'en dépend pas) ; le bandeau les dit. **Boutons du gant** (décision 79, 5e ligne de Réglages) :
   la liste des neuf actions et de leur bouton ; toucher une action, puis appuyer sur le bouton du gant (ou
   « Aucun »). La première touche enfoncée est retenue sans agir (ni son rebond, jusqu'à 1 s après le
   relâchement) ; déjà prise, elle change
   d'action et le bandeau le dit. Le bouton de STOP n'est jamais retenu : il fait STOP ; STOP change de
   bouton en DEUX appuis du même (l'ancien sert jusque-là), jamais il n'en est privé. Tout STOP, « Retour » ou
   10 s après l'ouverture (« abandonné, rien de changé ») ferment l'attente ; elle dit un gant débranché. Changer ou libérer un bouton est
   refusé 1 s après l'apparition de la liste ou de l'attente (second contact sur « Retour »). Manche armé,
   l'écran n'est pas atteignable : passer sur Réglages désarme. **Touche collée** (enfoncée depuis 5 s) : dite au
   bandeau tant que ça dure, « bouton N collé » ou « STOP du gant collé : STOP à l'écran » ; en conduite, sur
   la ligne du compte à rebours quand elle est libre.
8. **Réplique en cours** : l'écran Jeu la montre sur **2 lignes** (retour à la ligne au mot) ; au-delà, « … »
   en fin de 2e ligne (un mot plus large qu'une ligne est coupé de même).
9. **Refus** : dits à l'écran (bandeau 2,5 s) et dans l'enveloppe (`refus`, remis à `null` par la
   première action acceptée).
10. **Conduite** (L4b, décisions 17 à 22 bis ; L4d-1a, décisions 27 et 28). **Armer** (onglet Conduire) :
   refusé sans liaison `ok` (perdue ou absente), avec moins de trois battements dans la dernière seconde
   (`liaison_faible`, décision 62 : un Wi-Fi trop faible se voit avant de rouler ; armé, un battement par
   seconde suffit, la 8e cause est inchangée),
   manche muet (aucune position depuis 200 ms), pas au centre (chaque axe dans la zone morte de 10 % ;
   faders : les DEUX au centre — un fader ne revient pas seul, laissé en avant il bloque le
   réarmement), hors de l'onglet Conduire. **Armé** : un Twist par tic (20 Hz), écran « conduite »,
   pied ambre « Manuel », témoin `manche` vrai. Consigne : boîtier, avance = y, droite = x ; faders,
   avance = la moyenne, droite = la demi-différence gauche − droite ; × vitesse manuelle × plafond,
   PUIS bornée au plafond (z positif = vers la gauche, REP 103). **Huit causes de désarmement** :
   « Lâcher », STOP (désarmement EN PREMIER), onglet quitté, 10 s au centre, rendu vieux de plus de
   1 s (écran figé ; un rendu ne compte que si l'écran ET le toucher sont `ok` après lui — L4d-1c
   décision 48 : sans toucher, ni « Lâcher » ni le STOP de l'écran ; un armement accepté alors est défait
   au même tic, avant tout Twist), manche muet depuis 200 ms, **liaison perdue** (L4d-1a ; dite après « écran figé » et
   « manche muet », avant « 10 s au centre »), arrêt du nœud. Chacune : **cinq Twist nuls, puis plus
   rien** (le deadman de 400 ms du robot couvre la suite), et `jeu/console` stop (Didier reste à l'arrêt
   jusqu'à GO ; le STOP envoie le sien). Le Twist part AVANT le rendu : un rendu qui bloque ne retient
   aucune consigne. **Sans homme-mort** (décision 22, limite assumée) : un manche coincé une fois armé
   n'est arrêté que par STOP ou un changement d'onglet ; la télécommande qui tombe, par le deadman et le
   délai du mux ; la radio perdue, par le deadman du robot (400 ms) PUIS la 8e cause : la télécommande
   désarme au plus tard 1,05 s après le dernier battement reçu, et **rien ne réarme seul** au retour du
   lien (David ramène le manche au centre et touche « Armer »). **Limites assumées** (décision 28) : une
   coupure de moins d'une seconde arrête Didier à 400 ms puis le laisse repartir au retour, manche
   encore en main ; un lien coupé dans un seul sens (la télécommande entend le robot, pas l'inverse)
   arrête Didier par le deadman, mais la télécommande reste armée ; `cmd_vel_remote` est fiable,
   profondeur 10 : au retour d'un lien, jusqu'à dix Twist en attente partent d'un coup (après un
   désarmement, les cinq derniers sont les zéros). **Anti-rebond** (relecture adverse de L4b) : pendant 1 s après un
   STOP ou un désarmement, armer et GO sont refusés (« arrêté à l'instant ») — un second contact sur
   Lâcher ou sur le pied STOP ne réarme pas et n'envoie pas GO. Un GO touché à l'écran moins de 1 s après
   l'image où il est apparu (pied passé à GO pour n'importe quelle cause, tuile « lance la séance ») est
   refusé aussi (« GO trop tôt », décision 71) ; le GO du gant n'est pas concerné. Le bouton Armer est dans la colonne
   de gauche, jamais sous Lâcher. Armer ne se fait que depuis l'écran. Une position illisible du manche
   (None, booléen, texte) ne compte pas : il devient muet. Toutes ces durées se mesurent à l'horloge
   MONOTONE du gabarit : un recul de l'heure du PC ne fige aucune cause.
11. **Luminosité du visage** (Réglages, T8) : à chaque appui, `robot_lights` `{"brightness": % × 0,3}`
   (0,3 = le haut de la réglette de l'ancienne télécommande) ; refusée sans liaison. Le robot démarre
   à 0,05 et ne publie pas sa luminosité : l'écran montre « — » tant que rien n'est parti (T14), puis la
   valeur envoyée.
12. **Éteindre la télécommande** (L4d-1c c-3, spec L4 décisions 40, 58 et 73, relecture adverse) : 4e
   ligne de Réglages (en rouge), puis un écran de confirmation, « Retour » et « Éteindre », en BAS du
   corps : sous aucune ligne de Réglages (ni un second contact ni une rafale n'éteignent). « Éteindre »
   est refusé pendant 1 s après l'image qui montre la confirmation (« Éteindre trop tôt », comme GO) ;
   la confirmation se referme seule après 10 s sans contact. `eteindre` n'est acceptée que de l'écran (le gant :
   refusé) ; elle passe **toujours par le STOP d'abord**, manche armé ou non (décision 73 : cinq Twist
   nuls si armé, `animation` false, `jeu/console` stop), puis appelle le pilote `hote`, même juste après
   un STOP. Liaison pas `ok` : on éteint quand même, le bandeau dit « extinction : STOP non confirmé,
   liaison perdue » (ou « absente »). Demande posée : « extinction en cours », Armer et GO refusés
   jusqu'à la mort du nœud. Une demande qui n'a pas pu être posée est un refus
   (« extinction impossible », au bandeau). Sur le Pi, l'unité `didier-extinction.path` de l'hôte voit la
   demande et éteint ; Docker arrête le conteneur par SIGINT (le nœud se met au repos). La rallumer :
   débrancher puis rebrancher son alimentation.
13. **Pas encore** : l'impro (STOP IMPRO sans effet), le pilote série du boîtier à manche (L4d-2).

Réglages (`config/telecommande.yaml`, bornes dures, refus = sortie code 2) : `ecran.png` (le PNG courant,
écrit par le pilote sim), `ecran.fb` (le framebuffer du pilote matériel), `toucher.peripherique` (son
evdev) et `toucher.coins` (les bruts des quatre croix de calibrage, `haut_gauche` … `bas_gauche` : [x, y]
entiers de 0 à 4095, écartés de 1 000 au moins ; obligatoires avec un périphérique) — chemins vides par
défaut, une famille sans chemin est `absent`, la sim les ignore (L4d-1c décision 50) ; `rendu_ms` (100 à 500, défaut 200 : la règle « rendu vieux de 1 s » garde sa
marge), `manche.modele` (`boitier` ou `faders`, défaut `boitier`) et `manche.lineaire_max` (m/s, ]0 ; 0,29],
défaut 0,25) — le **plafond** : rien ne part au-delà. La rotation maximale n'est plus un réglage (D46,
décision 68) : 2 × `lineaire_max` / voie (`contrat.VOIE_M`, 0,58 m, celle de `wheels.py`), pour qu'un
fader au centre laisse sa roue à 0 ; d'où la borne de 0,29 m/s, qui la garde sous le maximum du robot
(`max_angular` 1,0 du pont web). Faders (L4d-1c
c-2, T4) : `manche.port` (le port série, vide = manche `absent` ; modèle `faders` seulement),
`manche.centre` ([gauche, droite], millièmes de la demi-course, -300 à 300) et `manche.zone_morte`
(100 à 400, décision 75), obligatoires avec un port, mesurés par `calibrer.py faders`. `hote.demande` (L4d-1c c-3) : le
fichier que « Éteindre » écrit, dans le dossier de l'hôte monté dans le conteneur (vide par défaut :
`absent`, l'extinction est refusée). Gant (L4d-1c c-4, décision 57) : `gant.port` (vide = gant `absent`)
et `gant.touches` (action -> touche, numéros distincts de 0 à 11), obligatoires ensemble ; `stop` toujours,
`suivant`, `stop_impro`, `c_est_moi`, `regard_libre` (les cinq que relève `calibrer.py gant`), `coupe`,
`haut`, `bas`, `bug` au choix. `gant.memoire` (décision 79 ; vide = rien n'est gardé) : le fichier JSON où
l'écran garde la table qu'il a changée ; il prime d'un bloc sur `gant.touches`. Absent : la table du YAML ;
illisible ou refusé (même règle, `reglages.table_gant`) : la table du YAML aussi, dit au journal et à l'écran (bandeau jusqu'au
premier contact, puis dans la liste).

`ROS_DOMAIN_ID` (environnement) : en 43, la pastille « SIM » est en tête de tous les écrans (décision 80).

## Pilotes

Cinq familles (`pilotes/base.py`) : `ecran`, `toucher`, `gant`, `manche`, `hote`. **`sim`** (domaine 43
seulement) : l'écran écrit le PNG courant (atomique) et peut être figé (`figer(ms)` : le prochain rendu
dort, dans le fil du tic) ; le toucher vient du topic `telecommande/sim/toucher` ; le gant est muet ; le
manche rend les positions reçues sur `telecommande/sim/manche` (des paires, lues selon `manche.modele`) ;
l'hôte note la demande d'extinction (`demandes`), n'éteint rien.
**`materiel`** (`materiel.py` ne fait qu'assembler, un module par famille ; numpy, evdev et pyserial importés À
L'APPEL, jamais au chargement : gravé sur l'arbre syntaxique de tout `pilotes/`). Aucun pilote ne lève
ni ne bloque : une erreur d'accès devient une santé, un périphérique absent ou perdu est rouvert une fois
par seconde, sans redémarrer le nœud.
- **`ecran_fb.py`** (L4d-1c c-1) : `ecran.rendre`, agrandi à la taille du framebuffer (720 × 480 sur le
  Pi `c`), RGB565 petit-boutiste, copié d'un bloc, chaque rendu. Santé `absent` (chemin vide ou
  introuvable), `erreur` (pas 16 bits au rapport 3:2, écriture qui échoue), `ok`. **Ne voit pas** un câble
  HDMI débranché ni une dalle éteinte : le framebuffer existe toujours ; David le voit.
- **`toucher_evdev.py`** (L4d-1c c-1) : un (x, y) par contact, à l'appui (`BTN_TOUCH` 1, puis un
  échantillon par `SYN_REPORT` : le contact est la **médiane des trois derniers, s'ils sont proches**
  — 100 bruts par axe, ≈ 30 ms ; D47, décision 70, c-2 : le premier échantillon d'une dalle résistive
  est le moins sûr, E1 en a vu un tomber sur un autre onglet ; relâché avant, rien ; un appui à moins
  de 60 ms d'un relâchement, heure du noyau, est un rebond ignoré : repli de la décision 53, appliqué
  après E1 ; une heure qui recule n'en est pas un), converti par interpolation bilinéaire sur les quatre coins de `toucher.coins`
  (deux ne suffisent pas : les coins mesurés ne forment pas un rectangle), borné à l'écran. Santé
  `absent` ou `ok`. **Ne voit pas** une dalle qui ne répond plus (T42) : elle n'émet rien, comme un écran
  que personne ne touche.
- **`serie.py`** (L4d-1c c-2) : le lecteur de port série et le manche à faders. Chaque trame valide
  (`R;seq;gauche;droite;00;crc8`, `trames.py`, CRC-8) rend (gauche, droite) en [-1, 1] :
  par fader, la zone morte en BRUT autour du centre (l'unité où `calibrer.py faders` la mesure), puis
  `(|brut − centre| − zone_morte) / (1000 − |centre| − zone_morte)` en millièmes, borné à 1 (le
  centre et la zone morte vivent dans `telecommande.yaml`, pas dans le firmware). `lire()` **vide tout** ce que le noyau
  tient à chaque tic, la trame la plus récente en dernier (sinon le retard s'accumule sans jamais être
  « muet ») ; port muet = liste vide, jamais la dernière position répétée. Lecture à `timeout=0`,
  **ouverture dans un fil à part** (un port USB malade retient `open` : le tic ne l'attend pas), une
  fois par seconde au plus ; rien n'est jamais écrit, jamais à 1 200 bauds. Santé `absent` (pas de
  chemin, port introuvable ou perdu), `erreur` (ouvert, aucune trame valide depuis 1 s), `ok`.
  Débranché armé : « manche muet » désarme à 200 ms ; rebranché : `ok` sans redémarrage, rien ne
  réarme seul. Firmware : `atelier/firmware/faders/` (posé par `poser.sh`).
- **`hote_fichier.py`** (L4d-1c c-3) : « Éteindre » écrit `hote.demande` (`/hote/extinction/demande`,
  soit `/run/didier-extinction/demande` de l'hôte, un tmpfs) ; rend vrai si c'est posé. Santé `absent`
  (pas de chemin), `erreur` (dossier pas monté), `ok`. Aucun autre droit sur l'hôte.
- **`serie.py`, `Gant`** (L4d-1c c-4, décision 57) : même lecteur de port, même module de trames.
  Chaque trame valide (`G;seq;masque;crc8`, 20 Hz, les douze touches BRUTES en trois chiffres
  hexadécimaux) donne l'état des touches ; une action de `gant.touches` par **front montant**, `stop` en
  tête de ce qui arrive au même tic ; la première trame après une ouverture du port ne fait aucun front
  (une touche tenue au branchement n'envoie rien) ; une touche hors table est ignorée. Santé comme le
  manche. Hors du chemin roues : un gant muet ou absent ne désarme pas et n'empêche pas d'armer ; son
  STOP n'est jamais refusé et désarme le manche d'abord ; armer depuis le gant reste refusé. Un STOP lu
  avec d'autres touches au même tic agit SEUL, les autres sont ignorées (décision 78, dans `filtre_gant.py`).
  Le firmware retient tout appui jusqu'à sa trame suivante (décision 77) : une tape sèche part. Firmware :
  `atelier/firmware/gant/` (posé par `poser.sh`).
- **`table_gant.py`** (décision 79) : la table action -> touche, commune au gant série et à celui de sim :
  lue de `gant.memoire` ou du YAML, changée par l'écran (`affecter`), écrite à côté puis renommée. Une
  écriture impossible ne lève pas : la table sert jusqu'au redémarrage, le bandeau le dit.

**Aucun pilote
matériel n'obéit à une entrée d'essai** (D42, spec L4 décision 49) : `test/test_pilotes.py` parcourt
`pilotes/` hors `sim.py` et exige `injecter` et `figer` sans corps, puis, sur le pilote de
`materiel.fabrique`, que `lire()` ne rende que ce que le périphérique a émis et que `figer(5000)` ne
retarde pas `afficher` ; un pilote ajouté y entre seul, son périphérique factice se branche dans la
fixture `materiel_branche`. Polices : Ubuntu Sans et Ubuntu Sans Mono, EMBARQUÉES (`telecommande_core/polices/`, Ubuntu
Font Licence) ; Pillow est épinglé (`Pillow==13.0.0`) parce que les images de référence sont comparées
au pixel près.

## Simuler

Depuis L4a-2 (29/11) : le service `telecommande` du compose de sim (`machines/sim/`, il REMPLACE l'ancien
`controller_node`) ; le PNG courant de l'écran est `$DIDIER_SIM_JOURNAUX/log-telecommande/ecran.png`
(défaut `~/tmp/didier/sim/`), à rouvrir dans un navigateur ; on touche par le topic de sim, par exemple GO
au pied de l'écran :
`ros2 topic pub --once /didier/telecommande/sim/toucher theatre_interfaces/msg/StringTime '{msg: "{\"x\": 418, \"y\": 290}"}'`
(les zones : `ecran.zones`, gravées par `test/test_ecran.py`). Conduire : onglet Conduire (188, 15),
manche tenu au centre sur `telecommande/sim/manche` (à 20 Hz : il est muet au bout de 200 ms), ARMER
(165, 120), puis pousser (`{"x": 0, "y": 1}`), LÂCHER (400, 150). L'épreuve de fumée `telecommande`
(`machines/sim/validate-telecommande.sh`, TC1-TC24, roues en TC8-TC12, page scène en TC15 et TC17, BUG en TC18, liaison perdue et retour du lien en TC19-TC20 (le deadman du robot gelé), un seul écrivain de `cmd_vel_remote` en TC21, la route en TC23-TC24 (T6 : zéro après `route off`, la télécommande écrase la route), arrêt du service en TC22, joué en dernier) fait de même. Sans ROS :
`python3 test/vues.py` regénère les treize images de référence (à relire à l'œil).

## Tester

```bash
cd packages/telecommande_core && ../../.venv/bin/python -m pytest -q -o addopts=
```

Gravé : chaque règle de `logique.py` (valeurs en dur, horloge injectée ; le chemin roues dans
`test/test_roues.py`, chaque règle contrôlée par mutation), les formes exactes des messages comparées à
celles de la page scène, du corps sûr et de l'entrée `remote` du mux, les treize écrans au pixel près et la table
des zones touchables (testée contre ces images), `ros.py` avec un faux rclpy, les pilotes, les réglages,
et la liste EXACTE des gestes du gabarit qui restent (L4d). « Éteindre » (`test/test_eteindre.py`) : la
confirmation, le désarmement AVANT la demande, le pilote `hote`, le même chemin dans `telecommande.yaml`,
le compose et l'unité `.path`, et la commande de l'unité jouée avec un FAUX `systemctl` seul dans le PATH.

## Déployer

Pi `c`, entrée `machines/telecommande/` (L4d-1b) : `cd deploy && ansible-playbook -i hosts deploy-pios.yml
-e target_group=control`, puis `./ecart-pi.sh control` (`docs/operations.md` § « Déployer la
télécommande »). Le pilote `materiel` y dessine dans `/dev/fb0` et lit le toucher depuis L4d-1c c-1 ; le
manche (faders) depuis c-2, dès que `manche.port` et son calibrage sont dans `telecommande.yaml` ; le
gant depuis c-4, dès que `gant.port` et `gant.touches` y sont. Calibrer :
`machines/telecommande/scripts/calibrer.py toucher|faders|gant`
(`docs/operations.md`). L'ancienne télécommande est supprimée depuis L4d-1c c-3 (spec L4 décision 66) ; le repli est la page
scène.
Sur un Pi, le `ros2 launch` est le PID 1 du
conteneur (pas de `pid:` au compose ARM, entrée finie par `exec ros2 launch`, vérifiés par
`verifier_appareil`, T3) : tué, il emporte le nœud, jamais d'orphelin armé.
