# Chantiers — tableau de bord

*Le point d'entrée du pilotage : statut, prochaine action et verrous de chaque
chantier. Créé le 2026-07-12 en dégraissant CLAUDE.md (qui était devenu un
journal de bord illisible).*

## En cours (02/12)

- `legacy/` soldé (05/12) : ne reste que des README d'archive (et `ARCHITECTURE.md` de la vision) ; `makefile` et `deploy-disk-pios.yml` supprimés (aucun usage).

- **L5** (ménage, plan : [revue 3 §7](revues/2026-12-01-revue-3.md)) : L5-0 fusionné (#102). L5-1 la chaîne roues fusionné (#104, 01/12) : horloge monotone hors sim (T18), génération 1 des roues supprimée (D13), tests de `didier_drive` chez lui (D5) sur un rclpy factice partagé (D36). **L5-1b** (revue 4), branche `l5-1b` : script de PWM direct supprimé (T30), PWM des roues gravé et roue à 0 = PWM 0 (T31), entrées d'essai de la télécommande en sim seulement (D42), `use_sim_time` refusé hors du domaine 43 (T33), liste du premier roulage réécrite (D39) ; après fusion, redéploiement du robot, **avant** le protocole caméra. **L5-2a** écrit (05/12), branche `l5-2a` : noms de la séance, de `designate`, de `roues/battement` et ordres de `jeu/console` au contrat seul (D4, part), `qos.latched()` partout (D16), table « STOP ou GO allumé » dans `corps_etat` (D37) ; la garde du domaine 43 (D12) attend David (lectures divergentes, voir le ticket). **L5-2b** écrit (05/12), branche `l5-2b` (sur `l5-2a`) : `chat_move` et POI au contrat (`theatre_contrats.chat_move`, `topics`), journal de diagnostic dans `theatre_contrats.journal` (2 arêtes DETTE vers `didier_core` retirées) ; restent `didier_jeu` → `didier_rehearsal` (noms `route_*` et `check_domain`) ; `didier_rehearsal` → `didier_corps_sur` gardée, voulue (ticket D4). D12 tranché et fait : le domaine ROS se lit partout par `theatre_contrats.domaine` (une seule règle, « converti en nombre »). **L5-6** écrit (05/12), branche `l5-6` (sur `l5-2b`) : sono à l'horloge monotone (T5), trois rôles Ansible morts supprimés, restes de D14 ; T6 réglé depuis par `l5-t59` (script supprimé, vérifications versées dans le plan). **L5-4a** écrit (05/12), branche `l5-4a` (sur `l5-2b`) : les 10 fichiers de test de `didier_web` (535 tests) quittent le cœur pour `packages/didier_web/test/` (D5, part `didier_web`), nouvelle suite CI `didier_web` ; **L5-4b** écrit (05/12), branche `l5-4b` (sur `l5-4a`) : 22 fichiers de test de `didier_rehearsal` (640 tests) quittent le cœur pour `packages/didier_rehearsal/test/` (D5, part `didier_rehearsal`), nouvelle suite CI `didier_rehearsal`, aucune arête nouvelle ; reste (L5-4c) dépendances « chemin » (T15), listes gravées (D6), D28. **D6** écrit (05/12), branche `l5-d6` : les services de la sim et les épreuves du plan gravés une fois (`didier_core/test/unit/parc_sim.py`), 22 listes de 5 fichiers du cœur en dérivent, `LISTES_A_ETENDRE` 51 → 31 lignes (12 → 11 fichiers), valeurs de sécurité toujours gravées à part ; aucun comportement ne change. **L5-4c**, branche `l5-4c` : D28 fait, `verifier_appareil` refuse une publication (`PUBLIES`) hors du préfixe de l'appareil sauf exception gravée avec sa raison. **L5-5a** écrit (05/12), branche `l5-5a` (sur `l5-4b`) : `audio_node` et `system_node` en nœud mince + module pur partagé `nodes/message_action.py` (D13, D15 part), topics/QoS/nom/cadence identiques, 3 fichiers de test ; `SubscriberNode` ne sert plus que `relays_node` (reste de L5-5) ; déploiement hors robot sur le Pi robot à faire. **L5-5b** écrit (05/12), branche `l5-5b` (sur `l5-5a`) : `relays_node` en nœud mince sur `message_action` (D13, D15 part), topic `relay`, QoS, nom `relay_node`, cadence identiques, `RelaysManager` (PCF8574) non touché, `test_relays_node.py` ; `SubscriberNode` (`abstract_subscriber.py`), sans importeur, supprimé ; déploiement hors robot sur le Pi robot à faire. **L5-5c** écrit (05/12), branche `l5-5c` (sur `l5-5b`) : `servo_node` construit son message d'action par `message_action` au lieu de le recopier (D13, D15 part), nom, paramètres, topic, QoS, cadence et `Servo` identiques, `actions/servo.py` non touché, `test_servo_node.py` (ANIMATION et DURATION du deadman servo gravées au nœud), le rclpy factice sert les paramètres typés ; déploiement hors robot sur le Pi robot à faire. **L5-5d** écrit (05/12), branche `l5-5d` (sur `l5-5c`) : code mort supprimé après preuve « aucun importeur » (D15 part) — `lcd/` et `fonts/` de `dadou_utils_ros` (2 009 lignes), `didier_core/db/` (187), `test/sandbox` et `test/without-ros` du cœur (44 fichiers, 2 040 lignes Python), et de `dadou_utils_ros` le sous-paquet `com/`, `static_value`, `utils/thread_with_exception`, `utils/thread_with_trace`, `utils/shutdown_restart` (594 lignes) ; aucun comportement du robot ne change ; le reste de la lib est importé et reste (`singleton`, `audios/`, `files/`, `logging_conf`, `misc`, `utils/status`, `time_utils`, `utils_static`). **L5-5e** écrit (05/12), branche `l5-5e` (sur `l5-5d`) : le shim `utils_static` (L1a) est supprimé (D13/D15) — 41 instructions d'import (38 fichiers, dont 30 dans le cœur) réécrites en imports directs du contrat (`theatre_contrats.organs|topics|keys`), clés non contrat rangées chez leurs lecteurs (`didier_core/robot_static.py`, nouveau `dadou_utils_ros/constantes.py`), 11 constantes sans lecteur ou en double supprimées, fichier effacé des Pi (`chemins_retires_l5`) ; la carte perd 4 arêtes (`dadou_utils_ros`, `didier_vision`, `didier_bringup` → … en code, `didier_web` → `dadou_utils_ros` en test), aucune n'est ajoutée ; aucun comportement ne change (AST hors imports identique). Reste à trancher par David : `ORANGE`/`RPI_TYPE`, lues par le seul test de contrat. **L5-3** écrit (05/12), branche `l5-3` (sur `l5-5e`) : un seul chemin de décision (D8, décidé le 05/12) — plus de mode sans sélecteur, le régisseur écoute toujours `jeu/chat_move` ; le sélecteur part de `didier_jeu/launch/jeu.launch.py`, qui inclut `rehearsal.launch.py`, seul point d'entrée de la répétition (fumée, séance, scripts) ; cycle de lancement `didier_jeu` ↔ `didier_rehearsal` cassé, la carte n'a plus de cycle ; clé `jeu` retirée du plan de fumée. Suite : T55 (lubies de scénario toujours sautées, V-R3 à reprendre). Relecture adverse reprise (05/12) : le régisseur écoute `jeu/chat_move` et saute les lubies du scénario PAR DÉFAUT (plus de remap ni de `jeu` dans le launch), garde anti-contournement étendue à tout le dépôt (`ros2 run`, `Node` du régisseur, conditions), TC23-TC24 rendent la sim en `finally`, V-R2 ne compte que le STOP de David, la fumée attend `jeu_node` ; ticket T56 (fenêtre sans relais si `jeu_node` meurt) ; **T56 écrit** (05/12, branche `l5-t56`) : l'accusé du STOP par la couleur du bouton (rouge, clignote, gris), télécommande et page scène, spec L4 décision 76 ; **T59 écrit** (06/12, branche `l5-t59`) : sous le corps sûr, pied « Retenu · corps sûr » (bouton STOP) et paire éteinte « retenu (corps sûr) », plus « en route ». T6 sur la même branche (décidé le 05/12) : `validate-rehearsal-route.sh` supprimé, ses deux vérifications absentes du plan versées dans l'épreuve `telecommande` (TC23 zéro ≤ 700 ms après `route off`, TC24 la télécommande écrase la route ; attendu 24). **L5-3b** écrit (05/12), branche `l5-3b` (sur `l5-7c`) : T55 tranché (décidé le 05/12, option A « pour l'instant ») — les 30 lubies écrites de `chantiers.yaml` sont supprimées avec leur code (type `lubie`, déclencheurs `t: poi` et tirage `p`, paramètre `jeu`, fermeture au fader ou à la voix, saut de la lubie de l'objet visé), le sélecteur est le seul à produire des écarts ; V-R3 garde départ, POI, arrivée, bugs et pannes chat (attendu 21 → 12) ; textes `lubie`/`fermeture` des POI gardés, plus lus ; `director_node.py` 1 128 → 1 022 lignes. Ticket T57 (le va-et-vient du fader de V-R3 fausse la mesure). **L5-4d** écrit (05/12), branche `l5-4d` : cinq des six copies du rclpy factice (D36) rejoignent le factice partagé, la sixième (`test_bibliotheque`) reste (ticket D36). **L5-7a** écrit (05/12), branche `l5-7a` (sur `l5-4d`) : `web_bridge_node.py` découpé (D11, part) — envoi WebSocket, handlers des messages (STOP compris), relais audio et routes de lecture sortis tels quels dans quatre modules sans rclpy (`diffusion_ws`, `commandes_ws`, `relais_audio`, `api_lecture`), 1 085 → 720 lignes, plafond retiré du cliquet ; aucun comportement ne change ; fumée et déploiement hors robot à faire. **L5-7b** écrit (05/12), branche `l5-7b` (sur `l5-7a`) : `director.py` découpé (D11, part) — arbitrage des gestes et relance après kill sortis tels quels dans `decisions_gestes` et `relance_route` (purs, ré-exportés), 1 309 → 824 lignes, plafond retiré ; `director_node.py` inchangé (1 128, décision à prendre) ; aucun comportement ne change ; fumée et déploiement hors robot à faire. **L5-7c** écrit (05/12), branche `l5-7c` (sur `l5-7b`) : `scene.js` découpé (D11, part) en onze scripts classiques (`scene.js` + dix `scene_*.js`, une portée globale, `scene_demarrage.js` en dernier), blocs copiés tels quels (gros STOP compris), 1 907 → 339 lignes, plafond retiré ; aucun comportement ne change ; page pas encore ouverte dans un navigateur, fumée et déploiement hors robot à faire. **L5 T15** (05/12) : `banc_pointage.py` sorti de `didier_vision` vers `atelier/outils/` (outil d'assemblage, 2 arêtes « chemin » retirées) ; reste `essais.py` (D6). **L5-5f** (05/12), branche `l5-d15m` : `Misc` ramenée à ses 4 méthodes appelées (15 méthodes mortes supprimées, preuve au ticket D15), `FilesUtils` et `AbstractJsonManager` allégés.
- **L4d-1b** attend le matériel. Porte D30 : la fumée complète de `main` du 30/11 au soir (`0ed368a`, `~/tmp/didier/fumee-brut/2026-11-30-1918/resultat.json`) est VERTE, 14 épreuves dont `pannes` 12/12 et `telecommande` 22/22 : `pannes` est rejouée ; redéploiement hors robot **fait le 01/12** (`ecart-pi.sh robot` vert, `roues/battement` mesuré à 4,999 Hz en domaine 42) : **porte D30 levée**. Le Pi robot (.131) reste hors du robot jusqu'au nouveau circuit. **L4d-1b commencé le 01/12 (branche `l4d1b`)** : Pi `c` relevé (écran Waveshare « 3.5inch HDMI LCD » : image en HDMI, toucher XPT2046 sur le GPIO ; gant Pico, faders RP2040-Zero, anciens firmwares copiés), inventaire, `machine.yml` neuf, `config-hote` étendu (`nom_hote`, `config_txt`), compose ARM par classes de périphériques, règle udev, HDMI forcé en 480 × 320 (`cmdline_txt`) et toucher `ads7846` (PENIRQ GPIO25), script d'essai d'écran sur `fb0`, T4 décidé (centre calibré) ; reste le déploiement, l'essai d'écran et ses mesures, puis les pilotes et firmwares. **02/12 : #106 fusionnée** (machine, déploiement, essai d'écran sur le KeDei KD0350AV02, Pi 4 Rev 1.5) ; ce qu'elle n'a pas livré porte un nom, L4d-1c (D43).
- **L4d-1c — pilotes matériels de la télécommande** : **spec écrite le 02/12** ([spec L4 §13](spec-L4-telecommande.md)). Aujourd'hui les quatre familles du pilote `materiel` sont `absent` : aucune télécommande physique en marche. Cinq sous-lots, une porte chacun : **c-0** préalables sans matériel (test d'`injecter` vide D42, calcul de `cmdline.txt` D40, redémarrage dû visible D41) — **écrit le 02/12, branche `l4d1c-0`** (filtre `calculer_cmdline` gravé sur les neuf cas, volet (e) d'`ecart-pi.sh`, annonce en dernière ligne, paragraphe « Repli » corrigé) ; reste sa porte (fumée ciblée, déploiement, rouge puis vert d'`ecart-pi.sh control` sur le Pi) ; copie de secours de `cmdline.txt` à nom fixe sur la FAT (`cmdline.txt.precedent`, décision 61 amendée) ; **c-1** écran (framebuffer) et toucher (evdev, calibrage sur quatre coins) — **écrit le 02/12, branche `l4d1c-1`** (pilotes `ecran_fb` et `toucher_evdev`, trois témoins de santé, écran ou toucher en panne = « écran figé », `calibrer.py toucher`, `essai_ecran.py` retiré, mesures dans `operations.md`, 27 mutants rouges) ; reste sa porte (fumée ciblée, déploiement, E1 avec David) ; **c-2** faders (firmware à 50 Hz, pilote série, centre calibré T4, relecture adverse Fable) — **écrit le 02/12, branche `l4d1c-2`** (T45 image reconstruite quand sa recette change, pilote `serie.py` qui vide le port et s'ouvre hors du tic, firmware et `boot.py` non posés, `calibrer.py faders`, D46 rotation dérivée de la voie, D45 toucher jugé sur l'écran affiché, D47 médiane de trois échantillons, T22 trois battements pour armer, D34 seule la conduite exige la liaison, voile supprimé, journal de E2) ; reste sa porte (relecture adverse Fable, fumée ciblée `telecommande` et `corps_sur`, déploiement des trois Pi — chacun reconstruit son image une fois —, pose du firmware et E2 avec David) ; **c-3** « Éteindre », T3 mesuré, documentation, suppression de l'ancienne télécommande — **écrit le 03/12, branche `l4d1c-3`** (partie de `l4d1c-2`) : écran de confirmation, `eteindre` qui désarme d'abord, pilote `hote`, unités `didier-extinction.path`/`.service` (le service copié sans jamais être démarré, `unites_systemd_declenchees` de `config-hote`), outil `atelier/outils/compter_nuls.py` et déroulé E3 ; `legacy/dadou_control_ros/`, sa suite de CI et la copie « projet » de `synchronise` supprimés ; **FAIT : fusionné le 03/12 (#115), E3 passé, trois Pi déployés sur `main` (aucun écart), Éteindre revérifié le 04/12 sur l'écran corrigé** (boutons en bas, refus « trop tôt » à 0,9 s, confirmation refermée seule après 10 s, `{"cmd": "stop"}` reçu par le robot) ; **c-4** gant — **écrit le 04/12, branche `l4d1c-4`** (trame `G;seq;masque;crc8` dans `trames.py`, découpage et CRC partagés avec celle du boîtier ; pilote `Gant` dans `serie.py`, même lecteur et même santé que le manche : une action par front montant, `stop` en tête, première trame sans front, touche hors table ignorée ; `AbsentMateriel` supprimé, plus aucune famille sans pilote ; `gant.port` et `gant.touches` dans les réglages, port vide jusqu'au relevé ; `calibrer.py gant` ; firmware `atelier/firmware/gant/` — `code.py` à 20 Hz sur le clavier de l'ancien, vibreur local, `boot.py` des faders (T26), `poser.sh` — non posé ; déroulé E4 dans `operations.md` ; 16 mutants rouges) ; relecture adverse Fable faite le 04/12, décisions 76 (le firmware retient tout appui jusqu'à la trame suivante : plus de STOP bref perdu) et 77 (un STOP efface les autres touches du même tic) écrites, `code.py` joué sur l'hôte par les tests, `calibrer.py gant` qui attend une trame valide, 27 mutants rouges ; fumée ciblée verte, PR #118 ; **E4 commencé le 04/12, arrêté sur panne du gant** (firmware posé, trames à 20 Hz, LED qui flashe à l'appui ajoutée à la demande de David ; STOP, C'EST MOI, REGARD LIBRE reçus par le robot depuis le gant ; trois touches muettes et deux intermittentes T53, télécommande redémarrée sur un faux contact T52 ; table des touches provisoire) ; reste E4 sur un gant réparé ou remplacé (recherche de boutons au doigt en cours) puis **E2 à rejouer avant C1** (`serie.py`, sur le chemin roues, a changé après E2). Trois questions répondues le 02/12 (§13.11) : trois battements pour armer (T22) ; seule la conduite exige le battement, les autres envois partent toujours (D34) ; ancienne télécommande supprimée à la fin de c-3. Le protocole caméra C1 à C4 vient après, quand le Pi robot est remonté sur le robot.
- Avant le premier roulage au sol : la liste unique de [`operations.md`](operations.md) (§ « Avant le premier roulage au sol »).

## Ordre de travail (décidé le 25/11, à tenir)

Règle posée par David le 25/11 : **la fiabilité et la réutilisabilité d'abord**. Une idée
nouvelle en séance est notée ici et rangée dans un lot, puis on revient au lot en cours (sauf
défaut de fiabilité). Avant de coder un morceau, on vérifie qu'aucun paquet ROS ou outil
standard ne le fait déjà (essai borné, verdict écrit).

1. **F4** — fumée sur GitHub Actions (correctif de build à fusionner) ; étude fumée §8 bis. **F2 (début), 28/11** : fumée GitHub AUTOMATIQUE à chaque PR vers main, programme F1 `--famille logique` (namespace, catalogue, parle, machines, audio) sans porte rtf — runners à RTF 0,68-0,76 ; le comportement reste sur le PC (branche `f2-gh-logique`). **F2 (suite), 28/11, branche `f2-nuit`** : V-R2 (`pannes`) au plan ; la minuterie de nuit lance le programme F1 (`python3 -m fumee --minuterie`, « due ? » sur origin/main à jour, plages, rappel et notification repris) — à réinstaller (`installer-fumee.sh`) depuis le checkout de main après fusion. V-R2 fiabilisé (start et route en boucle fermée : un « start » perdu avait rendu 4/12). **Fumée complète du programme sur `795a16f` : VERTE, 16/16 épreuves (pannes 12/12, conversation 19/19), RTF 0,913, 64 min, 79 °C au plus.** **Fin de F2, 29/11, branche `f2-fin`** : choix des épreuves par chemins touchés (`[selection]` du plan : neutres, banc → tout, chemin inconnu → tout) ; **tranché : une fumée partielle est toujours un essai, seule une fumée complète de origin/main fait référence** ; statut `fumee-locale` sur la PR (verdict, comptes, durée ; en file hors ligne) ; file d'attente (une fumée à la fois, les suivantes attendent leur tour) ; pages hors de `docs/fumee` quand le checkout n'est pas sur `main` (pollution du 28/11). Après fusion : remettre le worktree de la minuterie sur origin/main. **F3 (ménage) fait le 29/11, branche `f3-menage`** : `fumee.sh` (1 180 lignes) supprimé avec ses tests de comparaison, `fumee_page.py` réduit à ce que le programme utilise, `--et-dodo` disparu (une ligne pour David seul dans `operations.md`), pages de fumée : ÉPREUVES et VÉRIFICATIONS d'une épreuve distinguées. Suite : F4 bis.
2. **F1** — le programme de fumée (`docs/spec-F1-programme-fumee.md`). 28/11 : profil d'énergie « auto » (`balanced`, `performance` seulement à partir de 78 °C, retour sous 70 °C, `--profil`), branche `f1-profil-auto`. **06/12, branche `l5-fumee-chaleur`** : pauses de chaleur (départ sous 70 °C, entre deux épreuves au-dessus de 80 °C sim arrêtée jusqu'à 70 °C, rejeu sous 70 °C, attentes plafonnées à 20 min), chaque décision au journal, bilan thermique hors verdict (page, `resultat.json`, `historique.jsonl`) ; **06/12, branche `fumee-chaleur-2`, régime sobre** (décision de David : prévenir plutôt que réagir) : relevé toutes les secondes (T76), `balanced` fixe (réglage « auto » supprimé), courbe forte des ventilateurs pendant la fumée, rendue à l'identique sur toute sortie ; plafond CPU mesuré (T75) : aucun ajouté.
3. **Fin de phrase** — **FAIT le 26/11** (#46) : vérifié en séance par David (casque allumé après le démarrage, aucune phrase coupée à 12 s, stop immédiat).
4. **S1** — ordres et propositions : **FUSIONNÉ le 26/11** (PR #47) après trois relectures Fable, une fumée ciblée verte et l'essai de David (`docs/seances/2026-11-26-seance-s1.md`).
5. **Essais de réutilisation** — **TRANCHÉS le 27/11** : A0-1 (`nav2_collision_monitor`) **sauté par David le 18/11** (spec A0 §13, réponse 2 ; remis ici par erreur le 25/11) ; `ros2 bag record` ne remplace pas `capture_topics.py` pour les épreuves (pas de sentinelle `PRET`, pas de lecture en direct), il reste le choix de la boîte noire du robot (étude standards §5.4).
6. **S2** — le corps raconte : **spec écrite le 27/11** ([`spec-S2-le-corps-raconte.md`](spec-S2-le-corps-raconte.md)) : un seul état `corps/etat` écrit par le sélecteur ; la bouche demande, attend la réponse du corps, puis parle ; « se tourner vers un objet » et finir face à l'objet. Lots S2a (contrat) → S2b (bouche, banc de cohérence < 2/60) → S2c (orientation). **S2a FUSIONNÉ le 27/11** (PR #51) : module pur `theatre_contrats/corps_etat.py` (11 phrases gravées), écrivain dans le sélecteur, réponse à toute demande de David (nouveau code `corps_sur`, genre du verrou), ligne « Corps : … » de la page scène, événement `corps_etat` du journal ; fumée ciblée verte (A1 17/17, objets 13/13). **S2b FUSIONNÉ le 28/11** (PR #53) : « demander d'abord, parler ensuite » — appel 1 `GESTE {json}` en première ligne et rien d'autre, demande au corps, réponse en ≤ 0,5 s, puis appel 2 qui écrit la réplique en CONNAISSANT la réponse (5 refus gravés, rejoués en personnage). Le mensonge du 26/11 (« je fonce vers la grue » sur un GO refusé) est structurellement impossible. Latence du tour SANS geste inchangée. Garde : le geste ne part jamais deux fois (le JSON de fin de l'appel 2 ne peut pas le reporter ; le « stop » n'est jamais avalé). Fumée ciblée verte : **conversation 19/19**, a1 17/17, objets 13/13. **S2c en cours (branche `s2c-orientation`, 28/11, PR ouverte, pas fusionnée)** : « se tourner vers un objet » (`tourner_vers` : le LLM nomme, la régie CALCULE l'angle ; jamais sur un cap inventé — pose ou quaternion abîmés → `no_pose`, objet à < 0,3 m → `trop_pres`) ; « finir face à l'objet » était déjà fait (`goto.py`, phase FACE) ; le banc mal cadré venait de la **lubie**, qui ne tournait que la tête : son arrêt EST désormais un pivot du corps vers l'objet. Relecture adverse du 28/11 corrigée dans le même lot : la première version (« stop » puis pivot « sur place ») ne tournait PAS (pivot retenu à facteur 0) et laissait Didier planté à la reprise — régime « sur place » supprimé, repli sur « stop » si le pivot est refusé ou sans réponse, la reprise d'une lubie attend la fin du pivot. 2e relecture (Fable, aucun bloquant) : le pivot passe par les gardes d'un déplacement (superviseur, fatigue) ; un « go » reçu pendant le pivot (David, ou reprise en course avec l'arrivée) est retenu par la régie et rejoint à l'issue. Épreuve A1 : verdict « S2c pivot de lubie » ajouté (**18** contrôles). **Reste** : fumée ciblée A1 + objets + chantiers sur la branche (sim prise par une fumée le 28/11), épreuve sim « écart d'orientation < 10° sur 3 objets » (§6), position réelle par rapport aux objets (« la flaque est derrière moi » était faux), puis rejouer le banc de cohérence (objectif < 2 mensonges sur 60, contre 10 aujourd'hui).
7. **S3** — restes : **page scène FAITE le 28/11** (branche `s3-page-scene`) : le contrôle **Séance** (Démarrer / Finir + badge) vit dans le **bandeau**, visible sans défiler sur PC et téléphone (séance du 26/11 : « il faut scroller tout en bas ») ; **Réarmer** dit pourquoi il est inactif — « prends la main d'abord pour réarmer » sans la main, « rien à réarmer : … » hors VERROU — sous le bouton et dans son title (séance du 24/11, point 7). Règle inchangée : main ET VERROU côté page, refus du pont sans la main, du nœud tant que la cause est là. Reste : vu par David en séance. **Visage temps 1 : couvert par la PR #52, à fusionner.**
8. **Migration** — **TERMINÉE le 06/12** (#147, pile L5 #119 → #146 fusionnée, fumée complète verte sur 40fbc3d, Pi robot et vision déployés). **Nouveautés, construites sur la version migrée** (décidé le 06/12 : elles ne font pas partie de la migration) : L4d-1c (pilotes matériels de la télécommande, essai E4 avec la bague) et L4d-2 (boîtier joystick PS/PSP), spec [`spec-L4-telecommande.md`](spec-L4-telecommande.md) ; L2c-L2e ; déploiement du Pi de la sono ([`operations.md` § « Déployer la sono »](operations.md)). Avant 8 bis : sécurité — T61-T62 (deadman ROS et local, roue seule) faits (branche `securite-deadman`), T63-T72 (survivants de mutation), T60 étape 2, lot chaleur de la fumée (T75, T76).
8 bis. **Analyse adverse externe** (David, 29/11 ; **reportée à fin décembre**, décidé le 06/12 ; relecteurs retenus : GPT-6.2 Sol en principal, Kimi K3.1 Pro en chasseur de bugs) — dès la migration du dépôt terminée (après L5), une relecture adverse du dépôt entier par un modèle d'OpenAI (« Sol », nom donné par David, à confirmer au lancement) : regard non anthropique sur l'architecture, la maintenabilité et la cohérence. Le dépôt est public, rien de privé n'y est envoyé (aucun secret, rien de la mission salariée). Chaque dette trouvée est rangée dans un lot ; elle complète la revue Fable d'avant L5 (`docs/revues/`), elle ne la remplace pas.
9. **S4** — le régisseur LLM (étude d'assainissement §7 : « le régisseur décide, la bouche raconte »). **Étude écrite le 07/12, à valider par David** : [`etudes/etude-s4-regisseur-bouche.md`](etudes/etude-s4-regisseur-bouche.md) (outils de la bouche, cahier d'épreuves E1-E7 de la séance du 06/12, lots S4-0 à S4-d, cinq questions). **S4-0 fait le 08/12** (banc, §3.4 « Résultat ») : forme B « tout par outil » retenue, Sonnet 5.5 sans réflexion sur la réponse 2 des tours avec geste, secours en parole seule au départ de S4-a, pas d'« annoncer puis se reprendre » (re-tranché le 08/12 au soir : accepté comme ressort comique, « j'y vais… ah non », à concevoir en S4-b, T103). **S4-a fait le 08/12** (branche `s4-a-bouche-outils`, commits locaux, relecture adverse Fable à faire avant fusion) : la bouche demande ses gestes par OUTILS (`didier_vision/ai/outils.py`), un par réponse, et parle par `dire` ; le geste part au corps avant toute parole et sa réponse (`theatre_contrats.reponse_corps`) est le résultat de l'outil ; Sonnet 5.5 sans réflexion raconte après la réponse du corps ; secours OpenRouter en parole seule ; tout le protocole `GESTE` et ses rattrapages supprimés (`geste_dabord.py`, le juge par motifs de `raccord`, `conversation.py` 2 498 → 1 953 lignes). Banc de cohérence rejoué sur le code de prod : 1 promesse sur **30 répliques jugées** (et non « sur 60 » : les 30 autres tours sont des gestes muets ; « j'arrive » sur « viens par ici », E2), 4 « je vois » pour la flaque connue par la carte (E4, S4-c) ; brut [`seances/bancs/2026-12-08-s4-a-coherence.json`](seances/bancs/2026-12-08-s4-a-coherence.json). **Corrections de la relecture Fable (09/12, commits locaux)** : B1 le secours n'accepte en retour que les outils qui LUI ont été envoyés (`dire` seul : un `avancer` désobéissant est ignoré) ; C2 une question n'est plus une demande de geste (les questions du cahier rendaient `tourner_vers` 6 fois sur 6 ; rejeu : 1 promesse sur 36 jugées, 2 « je vois », 0 geste inattendu) ; C3 la réponse du corps est appariée à SA demande ; C5 aucun geste en tour spontané (garde dans `_faire_geste`) ; C1 vitesse rejouée sur le code de prod (tour sans geste 0,89 s médian / 1,35 s pire, **2,5 s de silence médian, 3,5 s au pire** pour un tour avec geste joué d'un bout à l'autre) ; C9 tests (stop vocal entre le geste et la réponse du corps, réponse du jeu seule à la bouche, tout stop ferme la tâche, A3 juge aussi le texte) ; C7 code mort retiré (`interactions.py`, `tts.py`, `emotion_parser.py`, `AI_INSTRUCTIONS`). Étude §3.4 « Rejeu sur le code de prod », brut [`seances/bancs/2026-12-09-s4-a-relecture.json`](seances/bancs/2026-12-09-s4-a-relecture.json). Tickets S4-b : T100 (regard de côté écrasé par « devant », « regarde-moi »), T101 (« viens par ici »), T102 (OpenRouter seul), T103 (annoncer puis se reprendre). Épreuve `conversation` : verdicts sur les faits, scène E (« approche-toi un peu » → `avancer`), 22 verdicts ; fumée ciblée du 08/12 (b94880c5) rouge 0/22 par une erreur du script de verdicts (`NOMS_TABLE` emporté, corrigé en f3b2d844 avec un test), ses verdicts rejoués sur les mêmes captures : 22/22 — à refumer sur le sommet de la branche (après les corrections du 09/12, A3 juge aussi le texte de la réplique). **S4-b fait le 09/12** (branche `s4-b-corps-dit-vrai`, empilée sur S4-a, commits locaux, aucune sim jouée) : le sélecteur seul auteur du regard demandé et il répond (`didier_jeu/regard.py`, T100), objet derrière lui → pivot aux règles T90-a (T95), regard au-dessus du dodelinement de « parle » gardé (T94) ; la fin du geste lue dans `corps/etat` et un abandon dit une fois (T91) ; T97 (cible pas tout contre refusée d'emblée en ARRET, de tout côté), T98 (hystérésis du cercle de pivot, corps sûr), T105 (numéro de demande), T106 ; T77 trouvé et corrigé (reprise jetée par l'état « goto » périmé). **Relecture adverse Fable du 09/12 corrigée** (commits locaux) : B1 « parle » posait mal son échéance et le suivi se rallumait contre le dodelinement ; C1 la reprise après un geste cède à un ordre de déplacement, « goto » attendu 2 s au plus ; C2 le pivot d'un regard noté dès la réponse du jeu ; C3 gardes du pivot testées ; T97 refusé de tout côté (la zone ARRET ne dépend pas du cap) ; fenêtre du regard sur le retour du cou, second regard sans « stop » ; phrases du regard (caméra sur le buste). Mineurs restants : T107-T110 (S4-c). **Décisions du 09/12** (étude §9) : T98 gardé, E5 → action « s'arrêter » du régisseur (T111, S4-d), « regarde-moi » validé. Restent à trancher : T101, T103 ; puis épreuves E1, E3, E6, `conversation`, `a1`, `corps_sur`, `objets`. **S4-c en cours le 09/12** (branche `s4-c-je-sais-je-vois`, empilée sur S4-b, commits locaux, aucune sim jouée) : « tu vois » réservé à ce que la caméra a reconnu (`Objet.vu_de_ses_yeux`), le reste du champ dit « d'après ta carte » (T93 ; banc ciblé : « voit » à tort 6/10 avant, 1/15 après ; reste le tour spontané qui personnifie la flaque, T112 en S4-d) ; la flaque du monde `chantiers` se lit comme une flaque (« flaque d'eau » 8/8 au banc de vision, contour irrégulier) et le plot comme un cône (plus pointé pour « bagues géantes »), sans collision nouvelle ni écho du lidar (T96, vérifié en sim le 09/12). **S4-d fait le 09/12** (branche `s4-d-regisseur`, empilée sur S4-c, commits locaux, aucune sim jouée) : le régisseur rend un formulaire fermé (`action` : parler, s_arreter, rien ; `objet` du tableau), le filtre `raccord.geste_impossible` est supprimé ; règles 2c et 3c et **fermeture des directions** (numérotées, jouées, périmées ou remplacées, les six dernières données au régisseur, une direction déjà donnée jamais rouverte : `reflection_policy.MemoireDirections`) ; **T111** : « s_arreter » proposée sur `jeu/proposition`, relayée par le sélecteur en « stop » d'origine « didier » seulement si la route roule (un arrêt, jamais un départ) ; **T112** : la direction porte « vu » ou « carte » pour son objet. Banc (`tools/banc_s4_d.py`, 140 appels) : 13 redites sur 18 directions sans la mémoire, **3 sur 9** avec, aucun texte identique ni objet ressassé ; cohérence rejouée : 1 promesse sur 36 répliques jugées (E7). À trancher : 2c « il se tourne » (pivot : roues), T101, T103 (étude §8) ; T113 noté. **Séance sim du 09/12 NON propre** ([note](seances/2026-12-09-seance-s4.md) : jouée sans séance lancée, mot « carte », visage noir) ; **corrigé le soir** (commits locaux) : GO de la page lance la séance (T39), paire GO / STOP fidèle, `off`/`fuzz` plus jamais repos, plus de « carte » (banc : « voir » à tort 0/10 avec le texte renforcé), régisseur qui ne fait plus parler David, aucune demande au régisseur en tour spontané, tic mécanique retiré ; restes en T114. **Approche par étapes, 10/12** (T115, décision du 09/12 au soir, commits locaux, aucune sim jouée) : un objet connu au-delà de 10 m n'est plus refusé, Didier y va par `aller_voir` successifs d'au plus 10 m, tableau relu à chaque arrêt (5 étapes, 300 s, 1 m de progrès au moins), coupés par tout stop ; la bouche dit « c'est loin, j'y vais par étapes » ; relecture adverse Fable faite et corrigée le 10/12 (abandon d'étape qui ferme la tâche de la bouche, plafond 40 m, aucune reprise automatique après une suite : David dit go), épreuve `objets` E2 réécrite au nouveau contrat. **S4-e, 11/12** (branche `s4-e-coherence`, commits locaux, aucune sim jouée ; étude §9 « Corrections S4-e ») : la ligne de l'objet croisé n'interdit plus au régisseur de l'arrêter (E5 au banc : `s_arreter` 0/3 → 2/3), les exemples d'opinions du socle ne sont plus des choses de la rue (T113, « gravier et pigeons ») ; T112 sans objet en prod ; reste le relais par le régisseur d'une chose que Didier dit voir (T113). À jouer en sim : E5 et l’épreuve « pas deux fois la même direction » (à écrire pour la fumée, mesurées au banc seulement), `a1`, `objets`, `conversation` (`theatre_contrats` touché : une fumée de branche joue tout le plan). **S4-g, 15/12** (branche `s4-g-rattrapage`, [`spec-S4-g-rattrapage.md`](spec-S4-g-rattrapage.md), commits locaux, aucun appel LLM réel ni sim) : Didier se RATTRAPE quand il a dit faux (T103) ; g-0 banc tenu, **g-1** fait (contrat `chat_dementi`, vérificateur de répliques dans `reflection_node`, ligne démentie marquée « (FAUX : …) » pour le metteur en scène, T113 en partie), **g-2** fait (tour de rattrapage de la bouche, `dire` seul, gardes 0,5 s / 20 s / 6 s / David a parlé), péremption comptée depuis la fin de la réplique, **g-3 : pas d'épreuve de fumée** (la tête CONV n'a pas de micro : ni continuation, ni tour spontané, ni rattrapage n'y sont servis) ; couverture = tests unitaires des gardes + banc g-0, preuve de bout en bout à faire en séance sim avec micro. Rangé ici le 29/11 (décisions de David) : **la bouche passe à l'appel d'outil du LLM** (gestes en blocs structurés) à la place du protocole texte `GESTE`, ce qui **supprime** ses rattrapages (filtres, relance de l'appel 2, repli, geste tardif #78) — étude courte en Fable d'abord (streaming, latence, fournisseur de secours) ; la **direction** des points 2 (s'arrêter / loin) et 3 (objet neuf, insister, ne pas ressasser) des propositions de parole ; la **fermeture des missions** de la réflexion (« pancarte violette » ressassée). Règle : aucun rattrapage de l'écart du LLM par du code (CLAUDE.md). **T101** (15/12, branche `t101-david-sim`, [spec](spec-T101-partenaire-sim.md)) : le partenaire de scène en sim — cylindre vert aux flèches de la page scène, objet `partenaire` au tableau, « viens par ici » = `aller_voir` sans changer la chaîne ; épreuve `objets` 16 -> 19 (E5) ; banc de la bouche à rejouer (crédit API épuisé le 15/12), puis séance avec David ; position par la caméra sur le vrai robot : hors lot.

10. **Le jeu sur le vrai robot** — rangé le 29/11 (David : « il faut que ce soit prévu, mais
    c'est vraiment pas la prio, je ne joue pas bientôt »). Aujourd'hui `didier_jeu` (sélecteur,
    verrou console, ordres) et `didier_rehearsal` (séance) ne tournent qu'en domaine 43 : sur le
    vrai Didier, STOP, GO et les ordres de la télécommande n'ont pas d'effet de jeu (spec L4 §0,
    fait 3). Porter le déroulement du spectacle sur le robot vient après S4 et après le premier
    roulage au sol (refonte électrique, conversation matériel).

**Impro dégelée par David le 28/12 : liberté d'action, Didier COMPOSE ses gestes, en marche aussi** ([révision de la spec](spec-I3-scenariste.md), lots L1 à L6 ; L1 STOP IMPRO fait le 28/12 en tests purs, essai en sim à faire : éteint au démarrage, un seul interrupteur sur la page scène, il ne touche pas aux roues ; reste : T174 ; L2a geste composé fait le 29/12 en tests purs : contrat `theatre_contrats.geste_libre` et lecture par `animations_node`, simulation seulement ; un client web peut en envoyer un par la commande `animation` ; relecture adverse passée et corrigée le 29/12 ; **L2b fait le 30/12 en tests purs** : le sélecteur accepte ou refuse (« jouer » de `jeu/proposition`), joue, coupe et répond par `corps/etat.jeu`, règles dans `didier_jeu/geste.py` ; restent T251 et T252 ; **L3 fait le 30/12 en tests purs** : le scénariste compose son geste à l'arrêt (palette `jeu/repertoire`, `AttenteJeu`), le corps joue d'abord et la bouche ne parle qu'une fois le geste fini ; reste le banc `tools/banc_i3.py` à rejouer avec le vrai LLM, puis l'essai en sim ; **L4a fait le 30/12 en tests purs** : le geste sans pivot se joue en roulant, ou sous un arrêt que Didier s'est donné (spec R3 ter) ; banc et essai en sim faits le 30/12, verts ; **L4b codé le 30/12 en tests purs** : il s'arrête pour pivoter, puis reprend sa route (spec R3 quater) ; relecture adverse du 30/12, lot B corrigé en tests purs (verrou de la Route OFF T261, reprise après une Route ON en retard T262) ; restent la relecture adverse (celle de L4a comprise si elle n’est pas close), le banc en marche rejoué et l'essai en sim ; **L4c codé le 30/12 en tests purs** : le scénariste peut proposer d'aller voir un objet ou quelqu'un (spec R3 quinquies, règles dans `didier_jeu/trajet.py`) ; restent la relecture adverse, le banc rejoué avec le vrai LLM et l'essai en sim). Restent gelés jusqu'à deux séances sim propres : bugs joués v2, visage temps 2, L2c. Impro réorientée le 08/12 : le scénariste invente sur l'instant (I3 au cœur, I1-I2 réduits au cadre, plus de lubies écrites) — encadré en tête de [`etudes/etude-improvisation.md`](etudes/etude-improvisation.md). **Forme d'I3 conçue le 17/12, à valider par David** : [`spec-I3-scenariste.md`](spec-I3-scenariste.md) — le scénariste propose un geste du corps (`jouer`) dans l'appel de réflexion existant, le sélecteur joue ou refuse tout de suite, `corps/etat` le dit, la parole vient après ; lots I3-0 (banc, **fait le 17/12**, T141-T144 réglés en L3) → I1a → I1b → I2 → I3a → I3b → I3c → I3d (retrait des lubies), prêts pour le dégel.
**25/12, I1b réduit** (demande de David, sorti du gel) : Didier joue seul ses 6 bugs théâtraux, à l'arrêt, annoncés 2 s et coupés par tout stop, ordre ou parole, si l'impro est allumée (bouton IMPRO de la page, éteint au démarrage) ; il le sait (`corps/etat`, `jeu`). Tests purs seulement, essai en sim à faire ; reste d'I1b : T174.

**État au 31/12, après la séance de 0 h 35.** Fait : textes de l'IA sortis du code et raccourcis, Didier parle de ce que
sa caméra voit, lubies inventées à chaque démarrage. Verdict : la folie ne s'entend pas encore. Ordre de la suite :

1. T297 : il dit et joue ses idées au lieu de les laisser se périmer.
2. T298 : casser la recette unique (contrôleur, ticket, amende).
3. T299 : le micro, presque tous les sons restent sans texte.
4. Nouvelle séance avec David, quand la différence se lit dans les dialogues du banc.
5. T295 et T296 : fusionner la pile, une seule version sur le PC et les Pi. Pi vision à jour ; le Pi robot attend la
   validation des roues de deux danses, le Pi télécommande attend d'être rallumé.

**Tester au fur et à mesure (David, 26/11).** Chaque lot se termine par un essai que David peut
faire en dix minutes (séance sim courte, une consigne écrite). Ses retours sont notés et rangés
dans un lot ; l'ordre ci-dessus peut être revu **après le ménage (L5)**, sur la base de ces essais.
Quand David donne une indication, l'agent lui dit dans quel lot elle est rangée et quand elle
viendra.

**Convention de tenue** (pour que ça ne se re-dégrade pas) :
- **Tout ce qui est ouvert** (dette, retour de séance, défaut vu en route) est une ligne de
  [`tickets.md`](tickets.md), avec son lot — le seul endroit (30/11).
- Chaque lot terminé met à jour **sa ligne** du tableau et **sa section** ici —
  pas CLAUDE.md (qui ne garde que les règles, commandes et priorités de tête).
- Le détail des décisions vit dans le **doc du chantier** (`etude-*.md`) ;
  ici, l'état et la prochaine action ; dans les **commits**, l'historique.
- Un chantier clos passe dans sa section avec la mention CLOS + date, et sort
  du tableau au bout d'un moment.

> ## 🔥 BLOCAGE ACTIF — le Pi 4 a fumé le 2026-09-12, cause NON identifiée
>
> David a vu fumer le **Pi 4 du robot** vers 22h45. La carte a été sortie du robot et
> réalimentée sur secteur indépendant ; **le reste du robot est hors tension**.
>
> **La carte passe tous les tests** (`throttled=0x0` y compris après 60 s à 4 cœurs
> pleins, 1800 MHz tenus, aucune erreur kernel, 29 min stables) — ce qui **innocente le
> chemin d'alimentation du SoC** mais n'explique pas la fumée. Suspects restants :
> périphérie (USB, Ethernet, **connecteur GPIO / 5 V**, donc l'interface robot).
>
> **Tant que la brûlure n'est pas localisée et le rail 5 V du robot mesuré
> (`firmware/pico_test_5v`), ne rien réalimenter et ne recoupler aucun Pi.** Cela gèle de
> fait tout travail sur le robot réel (chantiers 0 et 1).
>
> **Point du 2026-11-04** : le rail 5 V tient 5,04 V au PCA9685, sans Pi. Fil rouge des ASME
> coupé (il alimentait le rail depuis le 12 V). Fiche du bras gauche déformée par la chaleur.
> Le gel reste en place : inspection du Pi 4, fiche et masse de puissance du bras gauche,
> liaison des masses. Détail : `incidents/2026-11-03-led-5v-allumee-convertisseur-debranche.md`.
> Pi de 4 Go : 8 flashs verts sur le rail avec HAT, mais sain sur bonne alimentation sans HAT. Pi de 2 Go installé et stable. HAT et rail sous charge à éclaircir.
>
> Post-mortem complet, relevés et pièges de diagnostic : **`incidents/2026-09-12-fumee-rpi4.md`**
> (⚠️ y lire le piège `fake-hwclock` : sans RTC, `uptime`, `who -b` et `docker ps` se
> contredisent après une coupure — seul `/proc/uptime` dit vrai).

## Cap du 18/11 au ~18/01 (décidé avec David)

**Deux mois de travail SOLIDE vers un Didier fiable, autonome et jouable, avec entraînement en
sim pendant ce temps.** Filtre de chaque lot ou étude : rend-il Didier plus fiable, plus autonome
(moins de bugs et de manipulation à gérer en jeu) ou plus jouable ? Sinon, il attend.

1. **Logiciel (temps d'agent)** : tableau des objets O0-O1 (`etudes/etude-objets-vus-et-carte.md`)
   → **lot « texte raccord avec l'action »** (séance du 18/11, ligne du tableau ci-dessous ; (1) et (2) codés le 19-20/11, branche `texte-raccord`) → étude improvisation (bugs joués sur le vrai robot, lubies ; **écrite le 21/11, validée le 22/11**, `etudes/etude-improvisation.md`, **I0 fait le 22/11**, I1-I3 avant L2c, I4 après) → L2c (page de contrôle sur
   laquelle David s'entraîne) ; fumées vertes à chaque fusion.
2. **Une séance en sim par semaine avec David**, même courte : entraînement de jeu, et c'est là
   que les vrais défauts apparaissent (séance du 15/11).
3. **Robot réel, à petits pas et petit budget** : ronflement audio, protocole caméra, mesures
   électriques — étapes de 30 min au plus, préparées à l'avance.

En attente tant que le cap n'est pas atteint : éditeur en pistes, danse, L2d,
L2e, études UX autres que la télécommande, lots O2-O4.

## Vue d'ensemble

| Chantier | Statut | Prochaine action | Verrou / condition |
|---|---|---|---|
| **0. Conversation (chat_node V2)** | code COMPLET, validé sim ; jamais testé matériel ; **gate « source audio vivante » FAIT le 30/08** (dernier verrou de code levé — 198 tests vision) ; ⚠️ **NOUVEAU VERROU, ÉLECTRIQUE : ronflement secteur du Pi 5** (plancher −21,5 dBFS, l'entrée écrête ; un humain à 3 m est 11 dB SOUS le bruit) | **1) alimenter le Pi 5 sur batterie** (source confirmée le 30/08) — **EN COURS depuis le 12/09 : 2× Mean Well SD-50B-5 voulus (24 V batterie → 5 V 10 A) — ⛔ LIVRÉS EN SD-50C-24 (36-72 V → 24 V, constaté le 04/10) : NE PAS CÂBLER, retourner et recommander en B-5 ; en attendant, le `SD-50B-5` du stock (`t0532`, étiquette à relire) peut servir au Pi 5**, support imprimé à dessiner, cotes et pièges dans `docs/hardware/alim-5v-pi.md` ; **les 2 sont affectés (1 par Pi) → prévoir un 3e en rechange APRÈS le test, mais lire d'abord l'étiquette du `SD-50B-5` du stock (`t0532`)** — §8 ; ⚠️ le bénéfice n'existe que **chargeur secteur débranché** — puis **2)** protocole physique complet + les 2 cas que seul le réel tranche : David au HF pendant l'écoute, humain à 3 m toujours entendu | **ronflement d'abord — rien d'audio n'est mesurable avant** ; rebuild image ARM vision ; Pi 5 sur alim 27 W |
| **Suivi de personne (roues)** | ÉTUDE ÉCRITE le 14/09 — [`etude-suivi-personne.md`](etude-suivi-personne.md), **le seul chantier qui n'en avait pas** (construit d'un bloc le 11/07, 20 lignes de statut, hypothèses jamais écrites). Découverte centrale : **l'occlusion PARTIELLE est le mode dangereux** — la totale coupe la détection et le deadman arrête, la partielle laisse la détection vivante avec une boîte rétrécie, donc `follow_control` conclut « il s'éloigne » et **AVANCE**. Biais structurel : plus il y a de monde, plus Didier avance. Chiffré : `target_height=0,55` ⇒ **2,7 m** de distance de confort (jamais écrit avant) | **S0** : limite de vraisemblance ASYMÉTRIQUE (§4) — la hauteur qui monte passe libre, celle qui chute est bridée au plausible (−56 %/s max pour un humain à 1,5 m/s ; une occlusion fait des centaines de %/s : un ordre de grandeur les sépare). Logique pure, zéro capteur, zéro CPU | S0-S1 au banc, robot immobilisé. ⚠️ Rempart, **pas** une perception : ça empêche d'accélérer vers un obstacle invisible, ça ne le rend pas visible. Le suivi au sol en public reste suspendu à la perception d'obstacle (lidar, S3) et au `direction_sign` roues jamais tranché en réel |
| **Identification de l'acteur (regard)** | ÉTUDE ÉCRITE le 14/09 — [`etude-identification-acteur.md`](etude-identification-acteur.md), **rien d'acté, à valider par David**. Né du constat que `TargetPicker` choisit sur `score × aire` : en rue, Didier fixe **la personne la plus proche**, pas David — et ce ratage a lieu **déjà**, avec le gaze seul, roues à l'arrêt. Faciale et marqueurs **éliminés par la géométrie** (IPD 8,4 px à 3 m ; il faudrait un marqueur d'~1 m à 5 m). ⭐ La question de David « un moyen depuis la télécommande ? » a relégué les 4 pistes matérielles : le gant est **déjà** une carte RP2040 et `IHR` est un bouton câblé à commande **vide** | **I0** : bouton `IHR` → topic `designate` (une ligne de config, rien à fabriquer, a de la valeur seul) ; puis I1 signature de couleur en module pur | **aucun** pour I0-I2 (banc, robot immobilisé) ; l'essai réel attend le retour du robot. ⚠️ Ne débloque **PAS** les roues en rue : l'identité rend le comportement juste, pas sûr (occlusion → la boîte rétrécit → il ACCÉLÈRE vers l'obstacle) |
| **Refonte électrique (cartes, étages plexi, câblage)** | PLAN POSÉ le 05/11 ; **étape 1 commencée : tour filmé du robot → [`hardware/releve-2026-11-05.md`](hardware/releve-2026-11-05.md)** (doc conforme à 5 corrections près ; **erreur trouvée ET corrigée sur la carte Sécurité : supports de l'isolateur I²C à 10,16 mm au lieu de 12,70, SDA/SCL inversés (tous contrôles à 0 après correction ; ⚠️ Gerber du panier JLCPCB à remplacer par `fab/carrier-l.zip`)** ; PCA9685 listé = shield ; fiches vertes levées : 5,08, réutilisables ; **pistes 10 A de la carte Puissance élargies le 05/11 : 35 trajets mesurés, 0 sous son exigence, 1 oz, aucune pastille déplacée** ; restent fusibles amont au coffre 15 A / 10 A et cavaliers JP1, JP3 à 3 A max ; **12 V = SD-50B-12, 4,2 A seulement : bras à séparer du 12 V de la sécurité (D10), courant d'un bras à mesurer** ; **Gerber du panier périmés pour Sécurité ET Puissance**) ; **passe AVANT le test au sol (décision de David)** — [`hardware/plan-refonte-electrique.md`](hardware/plan-refonte-electrique.md) ; 5 cartes au panier JLCPCB, commande suspendue ; **ÉTAPE 2 ÉCRITE le 06/11 → [`hardware/etude-interieur-etages-cablage.md`](hardware/etude-interieur-etages-cablage.md)** (David : tout l'intérieur, **octogone** — pas hexagone, 5 pans, étages **coulissants** par la porte audio, câbles tête → roues ; cahier de câblage 74 fils + contrôle, masse en étoile proposée, modèle OpenSCAD des plaques) | **mesures M1-M13 de l'étude §7** (sur quoi s'appuie la plaque : pan 130 utile contre plaque 212 ?), gabarit carton, plaque d'essai ; puis étape 0 | protocole caméra L1 avant tout démontage  **08/11 : règle 6 « maintenable seul, sans démonter » (plan §2 bis, grille de gestes), interrupteurs d'isolement proposés (§2 ter, à décider), points de mesure à ajouter aux cartes, étude du corps AVANT corrections PCB (bord/forme des connecteurs). Commande AliExpress + SD-150B-12 PASSÉES.**  **Semaine du 10/11 : ÉTUDE COMPLÈTE de l'intérieur (étude §0 bis) — « carte de visite », visuels de toute l'orga (éclaté 3D, vue par niveau, façade), LED de contrôle par rail, étages PMMA 5 mm à la CNC (D2 re-décidé) ; préalable = mesures M1-M13, feuille à imprimer d'abord.** |
| **Servos ASME des bras et du cou en 24 V : réglages** | ✅ 24 V validé au banc le 08/11 (un ASME, RP2040 en PPM) ; **réglages À FAIRE** | régler molettes de vitesse et de plage, puis `RAMP_SPEED` et le regard — liste dans [§ ASME en 24 V](#asme-en-24-v--réglages-à-refaire-sur-le-robot) | après le passage des ASME sur la barre 24 V moteurs (refonte) ; bras libres, vitesse réduite d'abord |
| **1. Test scénique au sol** | ⛔ **APRÈS la refonte électrique (David, 05/11)** ; À FAIRE — première fois que cmd_vel roule au sol ; ⚠️ **lire d'abord « DANGER ACTIF — les 2 boutons du dos »** : le bouton « stop » ÉTEINT LE PI, donc **provoque un emballement** au lieu d'arrêter ; ⚠️ **03/09 : le robot est EN PIÈCES** (disque d'odométrie déposé, pignons/jantes/chaîne démontés, panneaux de torse retirés — `robot-embarque.md` §1.1) | **remonter et revérifier d'abord**, puis étiqueter les 2 boutons, puis séquence de spectacle complète, télécommande en main | — (c'est LUI le verrou des autres) ; **quelqu'un à portée de la coupure générale** |
| ⚠️ **Boutons du dos (stop/reset)** | **DANGER ACTIF découvert 30/08** — « stop » = `shutdown -h`, « reset » = `reboot` : aucun n'arrête les roues, les deux tuent le rempart logiciel | **étiqueter physiquement (coût nul)** puis réaffecter D16 → vrai `e_stop` (le verrou `twist_mux.yaml:39` n'attend qu'un publieur), D20 → extinction sur appui long | chemin roues ⇒ spec + protocole caméra + revue Opus |
| Interface web / télé-présence | W0 + console + W3-sim FAITS ; bringup réel actif (sans drive) ; ⚠️ **13/09 : un seul RJ45 branchable sur le RUT955** (support trop serré) → la 2ᵉ Pi n'est pas câblable, contrairement à ce qu'affirme `overview.md` | W1 : source e_stop + coup-de-poing sans fil | roues web réel ⟸ test scénique (1) + protocole caméra dédié ; **2 Pi en RJ45 ⟸ nouveau support routeur** (mesures d'atelier) |
| Éditeur de séquences en pistes (façon montage vidéo/son) | **ÉTUDE ÉCRITE le 13/11, rien d'acté** — [`etudes/etude-editeur-pistes.md`](etudes/etude-editeur-pistes.md) : page `/montage` du pont web, état à l'instant t calculé en rejouant à blanc les primitives du lecteur (une image clé de servo est une cible émise, pas un point à interpoler), Gazebo en rendu (téléportation sondée le 13/11), chorégraphies par partition en temps musicaux + profil de retards par machine, réglage filmé qui corrige le profil ; roues dansées hors plan (chantier roues séparé) ; écriture par `data_edit` seulement | décisions de David : 4 questions au §12 de l'étude ; puis lot E0 (sondes) | L1d-2 et L1d-3 terminés |
| Audios privés (sons hors du dépôt public) | **FAIT le 14/11 sur la branche `audios-prives` (à fusionner)** : les 254 audios sont dans `~/Nextcloud/dev/didier/medias-prives/audios/`, le dépôt ne garde que le manifeste `data/json/audios-prives.json` (sim montée en lecture seule, Pi robot copié et vérifié par Ansible et `ecart-pi.sh` volet d) — [`operations.md` § « Audios privés »](operations.md) | David : sort des 139 audios de `legacy/dadou_control_ros/medias/audios/` (télécommande, mêmes chansons du commerce) et de l'image ARM du Hub construite avec les audios | `test_audios_prives.py` reste rouge tant que la copie de la télécommande est suivie |
| Télédiagnostic par agent IA | plan décidé ; étape 1 « trousse d'atelier » FAITE | étape 2 : boîte noire rosbag + bouton START | étape 3 ⟸ RAM du Pi 4 à relever (`ssh r 'cat /proc/meminfo'`) |
| Conversation en déambulation (intention + contenu) | plan DÉCIDÉ (grillé 12/07) ; D0 outillage + personas commutables FAITS 13/07 ; **13/09 : PREMIÈRE VRAIE CONVERSATION D'ATELIER** (banc PC, ReSpeaker du robot) — 4 défauts corrigés le jour même (redites = répliques stockées en `role=system` donc rejouées comme consignes ; bouche qui continuait après la réplique ; bips à −7 dBFS ; aucune observabilité → vumètre web `diag_port`) ; **08/11 : DÉFAUT TROUVÉ en séance A1 — le gate C4 fermait le micro sur TOUT geste (15/18 séquences `eternel-show` sont muettes, le sélecteur en joue une toutes les 3-10 s → « 1 phrase sur 10 »). SPEC FERMÉE [`etude-declenchement-conversation.md` §10.10](etude-declenchement-conversation.md) : topic additif `animation_audio_state` (robot), C4 sur le son seulement (tête), ordre de déploiement indifférent ; micro du casque M50 atténué ×0,075 sur le banc (plus de blocage « niveau »). **RÉGLÉ AUTREMENT le 08/11 (David : « c'est moi qui parle, pas besoin d'une usine à gaz ») : micro de CONFIANCE `CHAT_MICRO_CONFIANCE=true` sur le banc (domaine 43) → gate non construit ; sur le robot = futur bouton « c'est moi » de la télécommande. Le §10.10 reste EN VEILLE pour les passants (micro du châssis)** | ⚠️ **écrire `docs/etude-interaction.md`** (demandé par David) — le plan de juillet ne parle QUE du passant, **David n'y existe pas** alors qu'il est déjà une source de parole (ventriloquie HF) ; en attente de ses réponses dramaturgie | D1+ ⟸ protocole physique chat_node V2 (0) ; D6 ⟸ verrous roues ; ⚠️ 3 manques de fond relevés le 13/09 : sessions par rencontre §5.2 JAMAIS implémentées (une seule session par démarrage de node), `{"name"}` demandé au LLM mais jamais consommé, `EnergyVad` intenable en rue |
| **Rythme de la déambulation (chemin ↔ arrêts, jeux)** | GRILLÉ le 31/10 avec David — [`etude-interaction.md` §10](etude-interaction.md) : « le but n'est pas l'arrivée mais le chemin » ; arrêts par David (stop, 2 expressions secrètes relance/arrêt, hors dépôt) ou par Didier (1 lubie / 2 min, réclamée, refusable) ; relance autonome après 90 s de silence, seulement après SES arrêts ; 1er jeu « Va voir le… » (aller, pivoter face à l'objet, demi-tour si dépassé — SIM-ONLY) | §10.7 dans l'ordre : écoute garde « stop » (en revue 31/10) → mots secrets → lubies bornées → relance 90 s → « Va voir » sans pivot puis avec | pivot/demi-tour = chemin roues (sim + revue) ; réel ⟸ odométrie |
| **Niveaux de réflexion (parole réflexe ↔ caméra, mouvement, instructions)** | ÉTUDE ÉCRITE le 23/10 — [`etude-niveaux-reflexion.md`](etude-niveaux-reflexion.md), **4 décisions de David le 23/10 (§10)** : tour spontané OUI, images vers le cloud OUI, mots-clés pour l'urgence SEULEMENT, deux niveaux plutôt qu'un gros modèle (Sonnet écarté pour la parole). Sa remarque — « il faut que l'histoire avance » — fait de la boucle 2 le **gardien du fil dramatique** (§3 bis) : elle fusionne avec I0 (état de mission). Question de David : parler du tac au tac ET analyser caméra/mouvement/instructions. Réponse : 3 boucles qui ne s'attendent jamais (réflexes déterministes / parole Haiku 5.5 réflexion coupée / réflexion avec image, asynchrone) reliées par un **tableau de situation** latché et périmé, relu à chaque tour comme `extra_system`. Mesuré : image = +1 s au 1er mot, réflexion = 3-6 s ; Sonnet 5.5 `low` aussi rapide que Haiku mais réflexion non coupable. ⚠️ découverte : le « stop » vocal passe par le LLM en FIN de réplique (~5-7 s) | **CODE FAIT le 23/10** (vision 640f270, spec [`spec-metteur-en-scene.md`](spec-metteur-en-scene.md)) : arrêt d'urgence vocal avant LLM, tableau de situation, `reflection_node` (mission I0, Haiku 5.5 / Sonnet 5.5 sur demande), tours spontanés, clé `reflechir` ; un seul interrupteur `CHAT_REFLEXION` (vrai par défaut sur le banc PC). Banc réel + test de fumée ROS OK ; revue adversariale (1 bloquant : un tour spontané pouvait lever l'arrêt vocal par « go ») corrigée. **STT distant FAIT le 23/10** (vision f048938 : Voxtral via OpenRouter, repli auto sur whisper local — demandé par David : « être compris correctement »). **Suite = séance de répétition avec David** (qualité de jeu, fréquence des relances, sens gauche/droite de la caméra, **STT sur sa voix NORMALE** — le banc n'avait que sa voix de ventriloque) | aucun pour la sim ; rien ne lève les verrous roues |
| **Tête : Claude en direct (API Anthropic) + épreuve CONV** | **FAIT le 16-17/11 sur la branche `tete-anthropic` (non fusionnée, rien déployé)** — décision de David du 16/11 : la bouche et la réflexion appellent Claude Haiku 5.5 par l'API Anthropic avec sa clé, OpenRouter en secours automatique (avant le 1er mot) et pour Voxtral ; premier mot médian 0,62 → 0,53 s. Épreuve de conversation scriptée CONV (`validate-conversation.sh`, 13 contrôles sur faits observables) DANS la fumée complète, facultative sans clé. Trouvé en route : Didier promettait un tour impossible (« je fais le tour de l'éléphant ») → prompt corrigé (0/10 promesses au banc). **Deux rouges de fumée du 16-17/11 élucidés** : 23:30 = défaut de MESURE de `fumee.sh` (`docker logs | grep -q` sous pipefail : SIGPIPE dès que le journal vision dépasse ~64 Ko — gonflé par chat_node sans micro —, colcon compté 3/4 pendant 600 s ; reproduit 0/20, corrigé et gravé) ; 00:19 = PC éteint au bouton pendant la relance A1 (logind « Power key pressed » 00:39:18), pas une régression ; la page le dit désormais. Puis DEUX fumées complètes vertes consécutives : 17/11 07:29 et 08:09 (RTF 0,998 / 0,999, CONV 13/13 les deux fois). Trouvé aussi le 17/11 : les essais de `test_fumee.py` écrivaient de fausses fumées rouges dans le brut RÉEL `~/tmp/didier/fumee-brut` (46 dossiers aux sha inexistants, supprimés) → `FUMEE_BRUT` isolé dans les essais. | fusion (David) ; **déploiement Pi vision** (secret `secrets.env`, image avec `anthropic`, compose ARM qui monte le secret — liste dans `operations.md` § tête Anthropic) ; chat_node sans micro réessaie toutes les 0,5 s avec 3 lignes de journal (≈ 50 Mo/jour si le micro manque sur le Pi) : à brider (journal une fois par série), pas fait | CONV dépend du LLM pour A3 (aucune promesse) et B1 (clé `aller_voir`) : un rouge sur ces deux-là se relit d'abord dans `chat_transcript` des captures avant d'accuser autre chose |
| Voix de Didier (ventriloquie ↔ synthèse) | OUVERT 26/08 ; cadre + état de l'art posés, **arbitrage artistique suspendu** ; **26/08 : « l'effet robot » de prod est un ÉCRÊTEUR DUR à ±3000 (−20,8 dBFS) — facteur de crête 13,5 dB → 3,1 dB, confirmé à l'oreille** (étude §2) **V3 palier minimal FAIT 26/08** (5,2 min en personnage au SM58, pupitre `essais/voix/enregistre.py`) ; **CLONAGE FAIT le jour même** (accès HF gated OK, 3 états de voix bancés : réf 15 s int8 = RTF 0,43 et 6/6 au contrôle ASR ; réf 60 s moins stable ; ⚠️ le clonage coûte ×1,6 en RTF → Pi probablement > temps réel, à mesurer) ; **montage alternance David-réel/machine-clonée PRÊT** (`sorties/alternance-david-machine.wav`) | ✅ **VERDICT DAVID 26/08 : « oui, c'est bien ma voix »** (prouvé sur un texte INÉDIT de 99 s) → branche synthèse clonée VIABLE. **Mais : c'est sa voix NORMALE, pas la ventriloquie** — F0 clone 136,8 Hz vs référence 134,5 Hz, le clone est FIDÈLE, c'est la PRISE qui n'était pas en ventriloquie → **V3 bis : réenregistrer la référence en voix de personnage** (la ventriloquie est une technique vocale, donc elle appartient au corpus — pas un filtre à mettre en aval : §3 corrigé). Volume inégal = dynamique naturelle reproduite (clone 13,8 dB d'écart, l'humain 16,2) → remède AVAL `nivelle.py` (13,8 → 1,4 dB), à intégrer à la diffusion vision | **V3 bis (référence en ventriloquie, 60 s)**, puis **V0** banc octaver et V0b-Pi (avec état CLONÉ, pas Estelle). ⚠️ **03/09 : l'« octaver » est en fait un `TC HELICON` à molette `GENDER`** (référence lue, modèle exact non lisible — `robot-embarque.md` §1.3) : un processeur de FORMANTS, pas un doubleur d'octave, ce que le §3 de l'étude suppose. Préalables gratuits au banc V0 : lire le modèle et **photographier la position de toutes les molettes AVANT d'y toucher** (l'appareil est posé en vrac, non fixé) | V0/V0b en atelier ; **Kyutai sur ARM = inconnue qui décide de la forme du chantier** ; ne pas lancer l'enregistrement long avant V0b ; ⚠️ **le seuil d'écrêtage est ABSOLU : changer de TTS change la voix en silence** — relever le niveau d'entrée de l'effet à chaque bascule |
| Suivi de personne (roues) | validé sim 5/5, déployé, **SIM-ONLY** | — (attend ses verrous) | test scénique (1) PUIS protocole caméra (`direction_sign` inconnu) |
| Gaze V1 + arbitrage actionneurs | validé RÉEL 12/07 ; arbitrage déployé sur les 2 Pi | vérif visuelle : gaze ON pendant une séquence (la tête ne doit plus trembler) | — |
| Odométrie des roues (encodeurs) | **01/11 : indicateur de batterie proposé sur la carte (étude §6 ter, rien d'acté) — branche A0 = Bluetooth du BMS lu par le Pi (zéro matériel, à essayer en premier ; Victron écarté : muet hors secteur), A = Daly par 2 PC817 (lecture seule, liste blanche), branche B = tension côté puissance ; vérifs de David ce soir (cellules en série, réf BMS + port UART libre, masse du 12 V)** ; **disque IMPRIMÉ et monté le 19/08** (plaqué contre la couronne, rondelles — vigilances fluage/faux-rond au README plans) ; support capteurs : **v4 MORTE AU MONTAGE 19/08** (le palier occupe le volume), **direction v5 = pince sur la vis de suspension du palier** (double écrou, hors chemin d'effort) ; capteurs LJ12A3 reçus ; **02/09 : les 2 disques sont GARNIS de leurs 10 cibles** — montage conforme (sens, noyage, écrous non nylstop) **SAUF le métal : têtes marquées `A2-70` = INOX**, le piège du §« quatrième piège » | ~~① mesurer la portée~~ **FAIT 05/10 : inox ~1 mm, acier ~3 mm → rééquiper les 20 cibles en M8×16 tête H PLEINE acier zingué** (obligatoire) ; **①bis mesurer le faux-rond axial du disque** → décide l'entrefer (~1,5 mm si faux-rond ≤ 0,5 mm, sinon capteur M18 avant d'imprimer le berceau v5 — **2 × LJ18A3-8-Z/BX REÇUS 17/10 → berceau v5.1 REDESSINÉ en M18 le 17/10** (`patte-capteur.scad`, rendus `berceau-v5.1-m18-*`), disque 10 cibles CONSERVÉ sur décision de David malgré 3 gardes-fous du disque tombés en M18 (passés en avertissement) → **test banc AVANT impression** : `Z/BX` lu + LED externe (NPN), portée sur tête M8 acier (fixe `ENTREFER`, provisoire 4), LED qui s'éteint franchement entre deux têtes sur un tour (sinon 7 cibles) ; cotes catalogue du M18 à confirmer au pied à coulisse (bloc F de MESURES.md : corps 68, écrous minces 4 / 24 sur plats)) ; puis **berceau v5 DESSINÉ 20/08** (palier KP004, bloc E rempli) + **firmware Pico ÉCRIT et testé 20/08** (`firmware/pico_odometry/`, 35 tests) → valider `E4_VIS_DISQUE` (hyp. 25 mm, réglet — **disques en main, c'est le moment**) + vue de montage, **imprimer x2** ; côté élec : **décisions 02/09 actées ET plan de plaque REDESSINÉ/REVÉRIFIÉ** (RP2040-Zero, 1 JST-XH 4 pts/roue, 12 V dispo en bas, fixation sur le coffre des alims) → plan d'atelier `docs/pictures/odometrie/2026-09-02-implantation-stripboard-rp2040-zero.png` (plaque 26x29, ~66x74 mm), reste à **souder** (67 coupures, 10 straps) puis banc d'établi. **26/09 : « une carte du commerce ne fait-elle pas déjà ça ? » INSTRUIT** (étude §6 bis, 5 axes de recherche) → **rien à acheter** : le besoin (capteur industriel 12 V NPN + isolation galvanique + quadrature basse résolution) tombe dans un trou entre la robotique de loisir (jamais isolée, 12 V/3 A) et l'automatisme (196-336 €, souvent PNP, Modbus). Seule piste gardée en réserve pour l'étape 5 : **RoboClaw 2x30A, 152,50 € TTC Botland**, qui remplacerait le Cytron ET fermerait la boucle de vitesse en matériel — mais c'est le CHEMIN ROUES, et ses entrées encodeur ne sont pas isolées (les optos restent). **Le plan de la carte ne change pas.** La piste RoboClaw est instruite à part dans [`etude-driver-roues-asservi.md`](etude-driver-roues-asservi.md) — **ouverte le 26/09** : 1 RoboClaw 2x30A (152,50 € TTC) remplacerait les **2** Cytron MDS40B (88,30 € pièce, donc 176,60 €), supprimerait PCA9685 + ISO1540 + I²C du chemin roues, et apporterait **timeout et E-Stop MATÉRIELS** (la 1ʳᵉ réponse au « si `wheels_node` meurt, rien n'arrête les roues »). ⚠️ **Deux verrous** : (a) **le dimensionnement est devenu un arbitrage de PRIX** — le 2x30A à 152,50 € ne pèse que **60 g** pour 30/60 A (moins que l'existant : objection de David, fondée, et le 2x45A ne pèse que 2 g de plus), tandis que le **2x60A** a un **dissipateur d'usine, 300 g, 60/120 A** (au-dessus de l'existant), est **plus compact que les 2 Cytron réunies**, et coûte **250,86 € TTC franco** (RobotShop EU, relevé par David) — soit **~74 € de plus** que les 176,60 € du remplacement à l'identique, pas le double ; (b) **aucun driver ROS 2 n'a de plugin Gazebo**, donc « simulation d'abord » n'a pas de réponse évidente. ⚠️ L'USB **peut** piloter (Pololu) mais le fabricant le déconseille en milieu bruité (« *will likely disconnect and not automatically recover* »). 🔴 **COMPARATIF SÉRIEUX FAIT le 26/09 (§9 bis) → RECOMMANDATION RÉVISÉE : NE PAS CHANGER MAINTENANT.** Trois arguments pro-RoboClaw sont TOMBÉS à la lecture du manuel Cytron : (a) le **ronflement 60 Hz n'existe pas** — le Cytron FILTRE le PWM en tension et commute à 16 kHz régénérés (correction reportée dans `etude-chemin-commande-roues.md` §2.1) ; (b) le **PID 300 Hz est inutilisable au régime de jeu** (~10 impulsions/s à 0,2 m/s, soit ~29 cycles PID sur une mesure périmée) ; (c) le **Cytron tient MIEUX la chaleur** (dérating progressif, 35 A encore à >110 °C, ne coupe jamais — le RoboClaw tombe à 0 A à 100 °C). Et il est moins cher : **75 € pièce** chez Opencircuit (NL), donc **150 € les deux contre 250,86 €**. Ce qui RESTE au RoboClaw : timeout + E-Stop matériels, télémétrie (le Cytron est en **écriture seule**, aucun retour), encombrement (258 cm³ contre ~844), odométrie intégrée. ⚠️ **Découverte indépendante de toute décision** : le mode PWM du Cytron FILTRE l'entrée en tension et **aucune plage de fréquence n'est documentée** — à 60 Hz l'ondulation résiduelle pourrait faire trembler la consigne (ce qui expliquerait le `FREQUENCY = 500` mort dans `wheels.py`). **À écouter au test scénique.** ⭐ **La SEULE action à faire maintenant : au routage de la bande sécurité, sortir la bascule 74HC74 sur un CAVALIER 2 positions** (`OE` du PCA9685 **ou** connecteur E-Stop externe) — coût : un cavalier et deux pastilles ; bénéfice : la carte reste valable quel que soit le driver choisi plus tard. Pour mémoire (§6 quinquies) : architecture A en cible, C pour le banc, SI le RoboClaw est retenu un jour. 3 architectures instruites (§6 bis) : A = Packet Serial TTL (le plus propre, sort l'I²C du chemin roues, mais **oblige à refondre la chaîne de sécurité**) · B = USB seul (risque d'arrêt en plein jeu) · **C = mode RC piloté par le PCA9685 existant + USB en LECTURE SEULE** — 🟢 **chaîne de sécurité INCHANGÉE**, `RC Timeout` **100 ms matériel** (vs 400 ms logiciel), `Safe Start`, bridage de vitesse en dur, et les défauts §2.1 (ronflement 60 Hz) et §2.2 (DIR détourné) tombent d'eux-mêmes ; coût : ~164 niveaux de consigne au lieu de 4096, et `MCU Mode` OBLIGATOIRE (sinon auto-calibration de la plage en cours de spectacle). **Verrou de C à lever en 10 min sur banc : les compteurs d'encodeurs sont-ils lisibles par USB en mode RC ?** ⚠️ Et en mode RC **il n'y a PAS d'entrée E-Stop** (réservée au mode série) : l'arrêt passe par la coupure du `OE` → `RC Timeout`, donc `Idle Mode = Braking` devient une **condition de sécurité**, pas un réglage de confort. Brochage : odométrie sur **`EN1`/`EN2`** (pas sur S1-S5), **12 V capteurs toujours depuis le rail du robot** (le RoboClaw ne sort que du 5 V), carte optos **inchangée** sauf le rappel qui vise le 5 V au lieu du 3,3 V — et le RP2040-Zero devient inutile. Une **batterie logique séparée** est exigée sous forte charge dans tous les cas. **Pourquoi A en cible** : l'USB est un port d'ATELIER selon le concepteur (« *should be used for configuration and debugging* ») — or en mode RC c'est le SEUL chemin qui remonte les compteurs, donc un USB intermittent = **odométrie intermittente**, soit exactement ce qu'on cherche à obtenir. A porte commande ET lecture sur un seul lien fiable, et son E-Stop `S3 (Latching)` **freine** là où le `OE` coupe le PWM. ⭐ **Le moment est le bon et ne se représentera pas : la bande sécurité est PLACÉE MAIS PAS ROUTÉE** — changer le point d'accrochage maintenant coûte un dessin, après gravure il coûte une carte. Variante de la carte optos (RP2040 supprimé, rappel vers le 5 V, sortie vers EN1/EN2) proposée en §6 quater — **conditionnelle, le plan officiel ne change pas**. **Prochaine action gratuite : pince ampèremétrique sur un fil moteur PENDANT le test scénique au sol** — le courant réel des moteurs n'a jamais été mesuré | ⚠️ **03/09 : un disque garni de ses 10 cibles est DÉPOSÉ AU SOL** (`robot-embarque.md` §1.2, repère `t0169` — motif inconnu, à demander à David ; s'il est déposé pour ①, la pièce est en main, autant mesurer maintenant). ⚠️ **La transmission est par CHAÎNE à rouleaux + pignon** (jamais documentée ; une courroie crantée est vue ailleurs) → **compter les dents pignon moteur ET pignon roue** : sans le rapport de réduction, la conversion cibles → mètres est fausse. **cibles inox = ~1 mm mesuré (05/10) → remplacement acier ; acier = ~3 mm seulement → entrefer 2,5 à revoir** ; E4 hypothèse ; `PAL_BOSS_R` (21) non coté ; ~~12 V dispo en bas ?~~ OUI (02/09) ; sens de comptage à MESURER (protocole caméra) ; restent `ROUE_D` (hyp. 250) et entraxe roues (C2) |
| Chaîne de sécurité matérielle (main-carrier) | schéma révisé 14/07 ; **contrat figé en tests sur la branche `chaine-securite`** ; ⚠️ **le robot tourne sur STRIPBOARD DIY — watchdog, `OE` et coup-de-poing PHYSIQUEMENT INEXISTANTS** : aujourd'hui, si `wheels_node` meurt, **rien n'arrête les roues** (seul arrêt = coupure générale à la main) ; **chiffré le 26/09** — [`hardware/cout-cartes.md`](hardware/cout-cartes.md) : ≈ 110-150 € les 2 PCB nus (les 2 cartes dépassent 100×100, donc hors tarif forfaitaire) + ≈ 81 € de composants vérifiés, une quarantaine de références restant non chiffrées ; **26/09 : étude du passage sous 100×100** — [`hardware/etude-cartes-100x100.md`](hardware/etude-cartes-100x100.md) : 128,6 cm² d'encombrement réel (ombres des modules comprises) → **2 cartes** (sans le 2ᵉ PCA9685 ni la cascade PCF, 56/55 % d'occupation) ou **3 cartes** (tout gardé) ; nappe inter-cartes fail-safe net par net ; PCB 41 + ~80 $ → 20 $ ; **TRANCHÉ par David le 26/09 : 3 cartes (tout gardé), EMPILÉES — ordre M bas / L milieu / P haut, +5V des modules via L, R10 sur M** (étude §8) ; **BASCULE FAITE le 27/09** (dépôt `didier/pcb`, `kicad/`) : **les 4 cartes 100×100 sont prêtes à fabriquer** — ERC 0, DRC 0/0, silk 0, pile cohérente (`check_stack.py`), Gerber dans `kicad/fab/*.zip` ; P posée **tournée de 180°** (erreur d'alignement des nappes trouvée et corrigée), PTC de tête de nappe ajoutés par la revue de sûreté — [`etude-cartes-100x100.md`](hardware/etude-cartes-100x100.md) §10 | avant commande : cotes RCA + transfo, brochage G5V-2, entraxe HW-171, choix des 2 PTC, courant de la bobine 40 A ; devis réels LUS le 04/11 ([`cout-cartes.md`](hardware/cout-cartes.md) : JLCPCB 30-43 $ les 4 × 5 hors TVA/douane, Aisler ≈ 257 € TTC) ; reste à voir le total du panier JLCPCB (compte requis) ; **geste gratuit : mesurer au réglet le pas d'un bornier vert du stock** | carte non fabriquée ; si empilé : hauteur du PCA9685 enfiché et filetage des entretoises à mesurer |
| **Architecture des actionneurs (bras, cou, yeux)** | **ANALYSE FAITE le 26/09** — [`etude-architecture-actionneurs.md`](etude-architecture-actionneurs.md). Verdict : l'architecture **est sérieuse** (rampe au `dt` réel, anti-spam I²C, deadman servo, 38 tests) — elle n'est pas à refaire, elle est **à instrumenter**. 3 faiblesses : boucle **ouverte de bout en bout** (aucune lecture de position/courant/couple/T°, donc **aucune détection de blocage** sur des bras annoncés à 380 kg·cm ≈ 37 N·m, près du public) ; 6 nœuds écrivent sur la même puce avec une **adresse 0x40 implicite** ; **aucune limite d'angle par servo**. | ✅ **① FAIT le 26/09 — et ça a révélé un ACTIF DORMANT** : `ASME-MR` = **Magnetic Encoding Series**, servo **POSITIONNEL** 360° à **capteur magnétique 12 bits** qui sait *« return angle information »*. La doc disait « continuous-rotation » : FAUX, corrigé dans `overview.md`. ⭐ **Donc le retour de position EXISTE DÉJÀ dans le matériel** — la boucle ouverte n'est pas une fatalité, c'est un câble qu'on n'a pas branché. **A′ = brancher et lire ce retour** (0 € si le câble est là) devient prioritaire sur l'achat d'un INA219 : consigne vs position réelle = détection de blocage gratuite. ⚠️ 3 points à lever **sur le robot, donc après le dégel** : modèle exact (`ASME-MR` ou `ASME-MRB` ?), le 2ᵉ connecteur visible sur la photo est-il raccordé, et quel protocole. ② adresses I²C explicites (2 lignes, **avant** la séparation 0x40/0x41) ③ limites d'angle par servo + test ④ mesure du courant servos (INA219 ~3 €) = le seul point de **sécurité** | aucun — ①②③ se font robot en pièces et ne touchent pas au chemin roues |
| Chemin de commande roues (PWM moteur) | **INSTRUIT et TRANCHÉ 30/08** — le Pico ne commandera pas ; le gain visé est déjà couvert par la chaîne de sécurité | réserver + documenter 4 GPIO sur la carte odométrie (gratuit) ; adresses I²C explicites | ⟸ routage de la bande sécurité (le vrai verrou) |
| **Télécommande USB RP2040** | ÉTUDE ÉCRITE le 14/09 — [`etude-telecommande-usb.md`](etude-telecommande-usb.md), rien de fabriqué. Née de 4 photos d'atelier d'un module joystick **`HW-504`** (réf lue ; ⚠️ `R5` NON peuplée ⇒ `SW` flottant ⇒ pull-up interne obligatoire ; ⚠️ la broche marquée `+5V` doit être alimentée en **3,3 V**, sinon les ADC du RP2040 prennent 5 V pour un max absolu de 3,63 V). Destination **double** : télécommande Pi 4 **et** simulation, **tout en série USB CDC**. ⚠️ **2 décisions RENVERSÉES le soir même du 14/09, par David** : (1) le **HID est écarté** — il ne servait qu'à piloter la sim sans code, ne servait PAS le menu, et portait la seule inconnue bloquante (aucun exemple officiel de HID+CDC sur RP2040, endpoints non chiffrés) ; (2) **le menu ne vit PAS dans le firmware mais CÔTÉ HÔTE** — « contrôler tous les éléments » implique un catalogue (animations, visages, lumières) qui vit côté robot ; le RP2040 devient un **terminal générique** qui affiche ce qu'on lui envoie, donc son firmware ne change plus quand le spectacle change. **OLED identifié** par photo : I²C 4 broches, pont d'adresse `0x78`/`0x7A` ⇒ 0x3C/0x3D. Carte : **XIAO RP2040** (USB-C, 4 ADC, en stock) — mais **11 broches seulement**, décompte sans marge. ⭐ **Le seul chantier qui avance sans le robot** (banc + sim), donc utile pendant le gel du Pi 4 **T1 FAIT le 14/09** (`302ef28`) : `firmware/remote_usb/remote_protocol.py` + `test_remote_protocol.py`, **678 tests** verts. Revue adversariale passée, 4 défauts réels corrigés — dont **le CRC que rien ne figeait** : muter le polynôme laissait les 63 tests verts (tout était recalculé avec la fonction testée), or le décodeur hôte s'écrira dans `dadou_control_ros`, **dépôt frère sans code partagé**, d'après le README → une dérive aurait refusé 100 % des trames, CI verte. Vecteurs gravés, vérifié par mutation. ⭐ **Le même trou était dans `test_odom_protocol.py`, protocole DÉJÀ EN SERVICE** — vecteur gravé là aussi. **Suite = T2** : `code.py`/`boot.py` (broches, ADC, pull-up du `SW`, émission 50 Hz) — demande la carte en main et le joystick câblé à l'air | **aucun** — le chantier n'a plus d'inconnue bloquante depuis l'abandon du HID. ⚠️ Le jour où il commande des roues RÉELLES il entre dans le chemin roues ⇒ sim + protocole caméra + revue Opus. **Reste ouvert** : `SW` du joystick câblé ou non (il coûte la dernière voie analogique), SSD1306 vs SH1106 (au 1ᵉʳ affichage), dalle OLED peut-être décollée, nb exact de XIAO |
| Étude « ce que Didier voit ↔ ce qu'il sait du lieu » ([`etudes/etude-objets-vus-et-carte.md`](etudes/etude-objets-vus-et-carte.md)) | **O0-O1 CODÉS le 18/11 sur la branche `o0-o1-objets`** (contrat `scene/objets`, écrivain `didier_perception`, quatre lecteurs ; épreuve `validate-objets.sh` + phase `objets` de la fumée). **Revue adverse du 19/11 : 6 défauts corrigés** — distance d'arrêt selon la TAILLE de l'objet (`emprise_m` au tableau, `director.standoff_pour` : banc 2,1 m du centre au lieu de 1,5 qui le touchait, 2,5 m si taille inconnue ; E1d rouge en cas de contact) ; décodeur sans OverflowError (nombre absurde = défaut sûr, compté, journalisé) ; péremption commune 3 s chez les quatre lecteurs (`objets.PEREMPTION_S` ; le sélecteur gardait un azimut figé) ; « sans tableau, la régie juge » remplacé par « jamais reçu = muet = vide » côté bouche ; la garde de la bouche dans le contrat (`objets.garde_geste`), éprouvée en sim (E2e, 13 verdicts) ; seuil de fusion documenté sur le code (emprise + 1 m, strict). Reste : fusion dans `main` (PR) après les deux fumées vertes de branche. Étude **ÉCRITE le 17-18/11 (Fable) : 8 questions pour David au §13** (décisions de David du 18/11 reprises par O0-O1). Verdict : un seul tableau des objets (`scene/objets`, un écrivain, lu par la bouche, la réflexion, le sélecteur et la régie) alimenté d'abord par la carte — ce qui règle la panne du 15/11 en sim sans appel réseau —, puis par la caméra pour la rue (inventaire « que vois-tu ? » d'abord, jamais de désignation par nom non recoupée : Gemini désigne un sosie 9 à 29 % du temps quand l'objet est absent). Banc mesuré (744 appels, 1,05 $, `atelier/outils/banc_pointage.py`) : bon objet 94-100 %, azimut à 0,2°, distance projetée à 0,13-0,16 m jusqu'à 12 m robot à plat mais 5 m d'erreur à 15-25 m pour 1,6° d'inclinaison ignorée → un objet vu est d'abord une direction. Lots O0-O4 (≈ 25 h Opus, O0-O1 avant L2c) ; voie (c) écartée. Demande d'origine — **décidée le 16/11 (David).** Constat de la séance du 15/11 : la tête parle de ce qu'elle voit à la caméra (« le banc à gauche »), la régie déplace vers un nom de la liste des POI (le seul `banc`, à 22 m) — deux sources de vérité sur où sont les choses ; les garde-fous posés le 15/11 (objets proches avec distance/côté, refus > 10 m, tours possibles) sont des rustines. Voies à comparer, mesurées en sim (caméra Gazebo) : (a) la carte seule, mieux exposée à la tête ; (b) un modèle vision qui rend un POINT/une boîte de l'objet dont Didier parle, projeté sur la carte par la pose caméra + odométrie — banc de 2-3 modèles via OpenRouter (clé existante) : `google/gemini-3.7-flash`, `google/gemini-3.5-flash` (base de Gemini Robotics-ER 2), `qwen/qwen3-vl-30b-a3b-instruct` ; critères : précision du point, latence, coût par appel ; Gemini Robotics-ER 2 (API Google seulement, pas sur OpenRouter au 16/11) seulement si les généralistes échouent ; (c) détecteur à vocabulaire ouvert local sur le PC. Veille du 16/11 : modèles monde-action (Runway Praxis-1, NVIDIA GR00T 2) écartés pour Didier (manipulation, gros GPU, boîte noire sur les roues) ; cartes sémantiques 3D plus tard (exigent la profondeur : lidar) | conception Fable ; aucun changement du chemin roues (la projection donne une CIBLE, le chemin roues existant décide) | après le lot fiabilité des épreuves, AVANT L2c |
| **Lot « texte raccord avec l'action »** (séance du 18/11) | **(1) et (2) CODÉS le 19-20/11 sur la branche `texte-raccord`** (tests qui rejouent la lettre sur le banc ; épreuve CONV étendue, phase D, 19 verdicts). **(1) Fiabilité** : la continuation dit si le geste a échoué (`MoveTask.pop_suite`) ; une réplique sans geste ferme alors la tâche « échec : geste refusé », jamais « fini » (`close_without_gesture`) ; la réplique qui suit un refus est CONTRÔLÉE avant d'être dite (`conversation._controlled_reply`, `didier_vision/ai/raccord.py`) : générée hors historique, rejetée si elle prétend avoir vu, trouvé ou fait la chose (ou l'annonce : motifs gravés, dont « je vois bien une enveloppe »), régénérée avec une correction, 2 essais au plus, puis repli sûr « Non, je n'ai pas pu : je n'ai pas bougé d'ici. » (aussi sur panne LLM) ; le metteur en scène ne décrit plus que ce que Didier peut faire (règle du prompt + `parse_reflection` jette toute direction « cherche / va voir / lit / prend / ouvre… », `raccord.geste_impossible`, et ne relance rien). **(2) « Regarde ça »** = `"marche": "pause"` de la bouche (+ regard, devant à défaut ; préséance stop > pause > gestes > go ; jamais en tour spontané) → chat_move `"pause"` → le sélecteur relaie `stop` sans verrou puis `go` après `reprise.apres_regard_s` = 6 s s'il était en marche (mêmes annulations que la reprise après geste) ; régisseur seul et relais dégradé : un `stop`. Banc réel Haiku 5.5 (19/11, 6 essais) : 6/6 « pause » sur la phrase de la séance. Reste : fusion (PR). Vécu à 21:35 : David « il y a une lettre sur le banc, tu pourrais regarder » → la bouche demande « aller voir banc » → refusé (trop_loin : le seul banc du monde est à 20 m) → Didier répond « Je vois bien une enveloppe posée dessus » malgré la consigne « ne prétends JAMAIS l'avoir fait », la tâche est close « fini », le metteur en scène enchaîne « cherche la lettre », « lit l'enveloppe » — et le corps continue sa route. Trois points : **(1) fiabilité** : tâche au geste refusé close en ÉCHEC (jamais « fini ») ; après un refus, réplique contrôlée par le code (prétend avoir vu/fait → rejetée, régénérée) ; le metteur en scène ne décrit plus de gestes qu'il ne peut pas déclencher. **(2) « regarde ça » = s'arrêter et regarder** : objet proche ou imaginaire (offre d'impro, « oui, et ») → stop + regard (gestes existants), puis reprise ; jamais « aller voir » un objet connu lointain. **(3) metteur en scène branché sur le corps** via le sélecteur (scénariste-marionnettiste) : c'est le fond de l'étude improvisation, pas de ce lot | (1) et (2) : Opus, tests qui rejouent le cas de l'enveloppe ; (3) : dans l'étude improvisation | aucun : sim seulement, pas les roues réelles |
| **Étude d'assainissement (qui décide du corps et de la parole)** ([`etudes/etude-assainissement.md`](etudes/etude-assainissement.md)) | **ÉCRITE le 24/11, questions du §8 RÉPONDUES par David le 24/11 (§8.1 : refus joués et dits, reprise 10-40 s selon l’humeur, séance gardée mais dite et symétrique)**, après la séance sim du 24/11 (14 problèmes). Constat : l'usine à gaz est localisée au droit d'arrêter et de relancer la marche (10 façons d'arrêter, 9 de repartir, 5 acteurs) ; la décision du 02/11 « un seul décideur » n'a jamais été appliquée à la marche (relais sans arbitrage) ; personne ne possède l'état du corps. Remède : David ordonne, les autres proposent ; une seule règle de reprise ; un seul état `corps/etat` écrit par le sélecteur | **S0 FAIT le 25/11** (micro diagnostiqué, fumée verte, phrase transcrite) ; ordre décidé le 25/11 : étude fumée F0 → F1, puis **S1** (ordres et propositions ; **codé 25-26/11** avec les règles R1-R6 de la relecture adverse, [`spec-S1-ordres-propositions.md`](spec-S1-ordres-propositions.md) §7 ; tests unitaires verts ; **reste : rejouer en sim A1, CONV, OBJ et la fumée Chantiers**) → **S2** (le corps raconte) → **S3** (restes ; page scène faite le 28/11, visage temps 1 dans la PR #52) | **gèle** l'impro I1-I5, les bugs joués v2 et le visage temps 2 jusqu'à deux séances sim propres ; le cap devient ce critère, plus une date |
| **Étude fumée (un programme de fumée digne de ce nom)** ([`etudes/etude-fumee.md`](etudes/etude-fumee.md)) | **ÉCRITE et VALIDÉE le 25/11** (§8.1 : F0 et F1 avant S1, statut sur la PR, une fumée complète la nuit, sinon rejeu ciblé) : `fumee.sh` fait 1 250 lignes, la minuterie ne tourne plus (checkout hors `main`), 10 scripts jetables la contournent, et le 25/11 quatre fumées rouges sur quatre venaient du banc (chaleur, course d'une épreuve). Cible : programme Python, plan déclaratif, trois verdicts (vert, rouge, invalide), épreuves indépendantes, rejeu de ce qu'un lot touche, statut sur la PR, caméras de Gazebo sur la carte graphique | **F0 MESURÉ le 25/11** (carte graphique sans gain ; fumée GitHub verte le 22/11, correctif à fusionner) → **F4 FAIT le 26/11** (PR #44, fumée GitHub 13/13) → **F1 CODÉ et ESSAYÉ le 26/11** (PR #45 : vraie fumée complète, 13/14 identiques à fumee.sh, A1 T4 = défaut du sélecteur rangé dans S1 ; `--reprendre` vérifié) → F2 → F3 → **F2** (au service des lots) → **F3 FAIT le 29/11** (ménage) → **F4** (hors du PC, si F0 le permet) | F0 et F1 recommandés avant la reprise de S1 |
| Étude « improvisation en vrai » ([`etudes/etude-improvisation.md`](etudes/etude-improvisation.md)) | **17/12 : forme d'I3 conçue** ([`spec-I3-scenariste.md`](spec-I3-scenariste.md), à valider par David ; elle remplace le champ `jouer` limité au répertoire et met à jour les lots, étude §7) ; **lot I3-0 fait le 17/12 (forme « répertoire », remplacée le 30/12 par le geste composé du lot L3)** : variante « jeu » du prompt du scénariste (prompt sans jeu identique à l'octet, gravé), section « Ce que ton corps sait jouer maintenant », `ACTION_JOUER`, `geste`, lecture stricte (`jouer` illisible = « rien », direction fermée ; mutation vérifiée), banc `tools/banc_i3.py` joué par OpenRouter ([`seances/bancs/2026-12-17-i3-0-*.json`](seances/bancs/)) ; texte réglé en trois passes, toutes les portes vertes sauf **la variété, marginale** (32 % et 41 % sur deux rejeux du texte gravé, porte ≤ 40 %) — détail en §6.2 de la spec, à relire en Fable avant I3b. — **22/11 : réponses de David au §9** (bugs, impro OFF par défaut et annonce de 2 s : à tester en sim ; téléphone inutile ; STOP IMPRO physique = **bouton du gant**, la page scène le remplace en attendant ; le « stop » vocal coupe le bug + 10 s de calme). **LOT I0 FAIT le 22/11 (branche `impro-i0`)** : contrat `theatre_contrats.impro` (`jeu/impro`, `jeu/impro_state`, `jeu/proposition`, `jeu/repertoire`) et `theatre_contrats.bugs_joues` (ni roues ni relais, ≤ 15 s, sons ≤ 4 s lus au manifeste, repos du visage et des lumières rétabli — appliqué aussi par le contrat des données) ; **6 bugs de classe V** dans `data/json/sequences/bugs-joues/`, rejoués en sim (registre) ; 3 sons de synthèse dans les audios privés (`bugs-joues/*.wav`) ; page scène : groupe **« Bugs joués »** (un bouton par bug, « Couper ») et **aperçu des bandes LED** sous le visage (rendu simple, le ruban virtuel fidèle reste en L2c). **Visuel de David FAIT le 06/12** ([`seances/2026-12-06-seance-bugs.md`](seances/2026-12-06-seance-bugs.md)) : 5 bugs gardés, faux redémarrage à retoucher (noir initial 3,6 s → 1,5 s) en I1 ; I1 reste gelé jusqu'à deux séances sim propres (même séance : 7 répliques qui racontent un acte non fait, T91-T96 pour S4). — Avant : **ÉCRITE le 21/11 (Fable).** Recommandé : un bug joué = une séquence du répertoire (dossier `bugs-joues/`, ≤ 15 s, ni `wheels` ni `relay`, rétablie à la fin et à toute coupure), catalogue de départ de 8 (6 visage/son/lumières, 2 cou/bras après protocole caméra) — les 5 séquences `bugs/` existantes ont toutes une piste roues, inutilisables ; le metteur en scène devient scénariste par un champ `jouer` de son JSON (aucun appel LLM de plus) publié sur `jeu/proposition` : un identifiant du répertoire que le sélecteur pèse comme une offre (valeur 0,6) et peut refuser, liste fermée servie par `jeu/repertoire` ; sans réseau le sélecteur joue seul par l'ennui ; **STOP IMPRO** = `jeu/impro` (volatile) + `jeu/impro_state` (latché), OFF au démarrage et sans battement de superviseur depuis 3 s, coupe dans le sélecteur (branche `impro_coupee`) et dans la réflexion, jamais les roues ; Coulisses : bloc « Didier s'apprête à… » (annonce de 2 s, « pas maintenant », marqueur BUG JOUÉ) ; épreuve de fumée `IMPRO`, 15 verdicts. **Lots I0 → I1 → I2 → I3 → (L2c) → I4, puis I5 robot remonté** (≈ 29 h Opus + 2 h Fable ; I3 réalise le lot A3 pour le répertoire sans roues ; I4 = sélecteur sur le vrai robot en mode `roues: false`). Supprime (I3) : la lecture par mots-clés du tableau de situation dans le sélecteur. Suite : réponses de David, puis I0. — Historique : **18/11, précisé par David : Didier doit JOUER de lui-même** (« sinon ce n'est toujours qu'une vague marionnette ») — le metteur en scène devient scénariste (choisit bugs joués, lubies, actions dans le répertoire ; le sélecteur exécute, le corps sûr reste) ; condition : un **STOP IMPRO** sur la page scène ET la télécommande (coupe toute initiative, distinct du STOP roues) ; David est toujours à côté. **DÉCIDÉE le 17/11 (David OK)** — cible = BUGS JOUÉS SUR LE VRAI ROBOT (distincts des pannes injectées SIM-ONLY : on joue un bug, on ne casse rien de réel) ; vérifiés en sim par une épreuve de fumée (chaque bug démarre/finit/rétablit, AUCUN cmd_vel pendant un bug, stop/arrêt d'urgence gagnent, fréquence bornée), puis visuel David (page scène, aperçu visage), puis protocole caméra hors sol pour ceux qui bougent cou/bras. — **18/11 : panneau « Coulisses » FAIT sur la page scène** (re-décision de David : il VOIT le metteur en scène — situation, parole spontanée, mission — et le régisseur — `rehearsal/journal`, bugs en évidence ; repliable, état mémorisé, pour s'entraîner à l'aveugle ; [`etude-repetition-simulee.md`](etude-repetition-simulee.md) §13.1) — but de David : improviser avec Didier (petits délires, bugs, lubies sur des objets). Tout existe en SIM (30 lubies sur POI + sélecteur de jeu, 20 pannes injectées SIM-ONLY + persona mauvaisefoi, metteur en scène intérieur) ; manque pour la rue : (1) lubies déclenchées par les objets VUS (dépend de l'étude précédente) ; (2) « bugs joués » sûrs sur le vrai robot (voix qui bégaie, tête figée, faux redémarrage sonore, lumières), choisis par le sélecteur, JAMAIS les roues — un bug joué, pas provoqué ; (3) bouton du gant pour lancer/couper un délire | conception Fable, sur les décisions du 02/11 (`etude-autonomie` / autonomie-improvisation), sans les re-trancher | après l'étude « ce que Didier voit ↔ ce qu'il sait du lieu » |
| Bugs théâtraux : tout le corps et du son ([`etudes/etude-bugs-theatraux.md`](etudes/etude-bugs-theatraux.md)) | **26/12 : À REFAIRE après la séance de David** (roues obligatoires, bug qui arrête Didier, scènes parlées : étude §11, lots B5a à B5e, T186 à T189) ; **B5b codé le 26/12, à voir en sim** (roues au contrat, Didier s'arrête avant tout bug ; roues encore à zéro si la route est « on », T186). Avant : ÉTUDE ÉCRITE le 25/12** (demande de David) : un bug porte toujours mouvement, son et lumière ; huit bugs réécrits avec cou, bras et yeux ; pas de roues dans ce premier jeu ; **B5c (26/12) : quatre partitions écrites (`coupure`, `court_circuit`, `tete_figee`, `mise_a_jour`), 13 bruits, règle des bras au contrat ; B5d (26/12) : Didier décrit six des huit bugs pendant qu'ils jouent, pas encore entendu en sim (T187) ; pas joué en sim, tests `didier_jeu/test_bug.py` à regraver sur les nouvelles durées** | B0 déclenchement (en cours), B1 son et vue du corps en sim, B2 contrat et séquences, B2 bis validation en sim (épreuve automatique + Garder / À refaire sur la page), B3 séance avec David | trois réponses de David (étude §10) |
| Études UX interactives (3 chantiers séparés) | **Télécommande : étape 1 TRANCHÉE par David le 29/11** — [`etudes/etude-ux-telecommande.md`](etudes/etude-ux-telecommande.md) : 7 questions répondues (§7), écran réel 3,5" 480 × 320, design **« Régie »** choisi parmi trois directions repartant des captures de l'ancienne interface (§4 bis), maquette cliquable [`etudes/ux-telecommande/maquette-regie.html`](etudes/ux-telecommande/maquette-regie.html) **validée par David, tout tactile** (navigation, STOP, GO et armement du manche sur l'écran ; STOP aussi au gant ; ni touches de navigation ni homme-mort) ; **spec L4 proposée le 29/11** : [`spec-L4-telecommande.md`](spec-L4-telecommande.md) (un paquet `telecommande_core` sur le gabarit, afficheur Pillow sur le framebuffer sans bureau, Twist direct armé depuis l'écran, sous-lots L4a → L4d ; réponses de David le 29/11, spec FERMÉE, L4a en cours). Les deux autres études : rien d'écrit. — **DEMANDÉES par David les 15-16/11** — « je ne suis pas un spécialiste UX, j'ai fait comme j'ai pu, on peut faire beaucoup mieux ». **Quatre usages, trois interfaces** (16/11) : (1) **page de contrôle** = la page scène, servie par le robot, UNE seule page pour la sim (répétition, commandes SIM-ONLY visibles en domaine 43 seulement) ET le contrôle COMPLET à distance du vrai Didier depuis un PC (chantier interface web, W2-W5) — David : la nuance a du sens, la conciliation des deux usages se verra au fur et à mesure ; (2) **éditeur en pistes** `/montage`, sur le PC contre la sim (étude `etudes/etude-editeur-pistes.md`) — maquettes AVANT le lot E3 ; (3) **télécommande de contrôle direct**, petit écran du Pi + boutons + gants, sur scène : n'édite RIEN (pas une cible d'édition), étude avant la spec de L4. Forme commune : 2-3 designs en maquettes HTML cliquables, présentés à David, retenus/rejetés/mélangés en séance, codés ensuite seulement | conception Fable ; reprend les décisions déjà prises (télécommande USB, UI sans X11, étude interface web) | page de contrôle : quand on voudra ; éditeur : avant E3 ; télécommande : L2 et L3 terminés |
| **Architecture globale multi-dépôts (cœur / lib / appareils / sim)** | **ÉTAPE 2 DÉCIDÉE le 01/11 au soir** (`/grill-me`, 9 axes, chaque arbitrage de David sur faits vérifiés) — [`etude-architecture-globale.md`](etude-architecture-globale.md) §5 ; **lots L0-L5 posés (§6)**. Décisions, à NE PAS re-trancher : `dadou_web` SUPPRIMÉ ; sono + DoubleLights **réécrits depuis le gabarit** (sono archivée sur GitHub public `dadou_sceno_ros`, audios hors dépôt) ; cible 2028+ = Didier autonomes partageant un état → seule garantie prise = **un nom par robot** (namespace, topics absolus interdits) ; **le robot publie, on édite À TRAVERS le robot** (la télécommande était l'éditeur : 8 modules écrivent du JSON, 71 copies divergentes, ~~~29 séquences n'existent que sur la télécommande~~ **fausse alerte corrigée le 02/11 : elles sont dans `eternel-show/` au bon format**) ; **mono-dépôt `theatre-robot`** (historiques conservés par `git subtree`), **génération 2 partout** + package `theatre_contrats`, rangement **`packages/` à plat + `machines/<hôte>/`**, noms `didier_*` / `<appareil>_*` / `theatre_*` ; télécommande **réécrite de zéro** (entrées/cœur/affichage), **Twist direct dès sa naissance** (sim + protocole caméra avant service, ancienne = repli documenté) ; sim = pilote matériel interchangeable + état publié rendu page scène, **un conteneur par machine, mêmes Dockerfiles que l'ARM** ; déploiement = rsync du sous-ensemble + sha publié, Ansible épuré (6 rôles orphelins + Jenkins/Sonar/`ci` supprimés) ; doc = vivante / `docs/etudes/` gelées / README-contrat par package, un seul CLAUDE.md ; CI = tests + build colcon + séance sim de fumée. David : valide chaque étape, tests physiques, compose en parallèle, ne code pas | **L0 FAIT le 02/11** : 6 dépôts propres et poussés (94 commits cœur, 31 vision…), secrets purgés des historiques publics, sono archivée, mono-dépôt **`theatre-robot`** créé (GitHub public duvamduvam/theatre-robot ; `dadou` refusé par David : « tu aurais pu trouver un meilleur nom ») avec les 4 historiques (`git subtree`, 1 628 commits) côte à côte dans `legacy/`, arborescence cible posée (README par dossier) et **validée sur pièce par David**, **V-R3 Chantiers rejoué depuis `legacy/` : 21 OK / 0 KO**, tests du cœur verts, Ansible `local_projects_dir` → `theatre-robot/legacy`. Fausse alerte « 29 séquences perdues » corrigée (elles sont dans `eternel-show/`). **L1a FAIT le 02/11 (à valider par David)** : `packages/theatre_contrats` (topics relatifs, clés, 10 organes, codec StringTime strict/tolérant/nu, QoS ; comptage AST `tools/inventaire.py` : 94 constantes, 74 importées, 3 mortes supprimées), `utils_static.py` = shim, 15 décodeurs sur le codec sans changement de comportement (tests d'équivalence), topics `vision/person*`/`vision/status` relatifs, `robot_interfaces` en copie unique `packages/robot_interfaces` ; **V-R3 21 OK / 0 KO**, sim `stage` + `parle` OK. ⚠️ **VERROU DÉPLOIEMENT** : **Verrous de déploiement de L1a (revue du 02/11)** : (a) Ansible — corrigé le 02/11 : la synchro de `conf/ros2_dependencies/` est désormais conditionnelle (vision et télécommande n'en ont plus) et `packages/` est rsyncé vers `ros2_ws/src/` ; (b) le nouveau code n'entre en service sur un Pi qu'après un `colcon build` complet — poser la sentinelle (`robot/change`, `vision/CHANGE`, télécommande) au déploiement, sinon l'ancien code installé continue de tourner en silence ; (c) **aucune image ARM ni aucun `colcon build` ARM n'a été exécuté** (seule la sim x86 l'a été) : le `CMakeLists.txt` de `robot_interfaces` (bloc numpy facultatif) et les `COPY --from=` des Dockerfiles ARM se vérifient au premier déploiement, robot d'abord, vision et télécommande ensuite. | **L1b FAIT EN SIM le 04/11 (branche `l1-namespace-catalogue`, non déployé)** : tous les nœuds sous `/<ROBOT_NAME>/` (défaut `/didier/`) — 7 launch en `GroupAction` + `PushRosNamespace` absolu, `ROBOT_NAME` dans les 7 compose, bridge gz relatif sauf `/clock` `/tf`, scripts CLI préfixés `$NS`, télécommande en `__ns`. Preuves : `test_namespace_contract.py` (16 tests, 9 mutations rougissent) ; `validate-namespace.sh` 5/5 avec `didier2` puis `didier` ; **V-R3 21 OK / 0 KO**, **A1 14 OK / 0 KO**, `parle` joué. Trouvé en route : twist_mux namespacé ne chargeait plus `twist_mux.yaml` (ni entrées ni verrou `e_stop`) → drive.launch passe le même fichier en dictionnaire ; `servos_sim_node`/`leds_sim_node` publiaient en absolu → relatifs. ⚠️ **VERROU DÉPLOIEMENT L1b** : les topics roues ont changé de nom (`/didier/cmd_vel`, `/didier/wheels`, `/didier/e_stop`) → **protocole caméra à la prochaine séance robot**, `validate-cmdvel-protocol.sh` (déjà préfixé) à rejouer roues hors sol ; robot, vision ET télécommande déployés ENSEMBLE (même `ROBOT_NAME`) ; `launch_cmd` d'Ansible (`hosts`) sans `__ns` pour la télécommande (rôles `download-install-*`) — à trancher. **L1c FAIT EN SIM le 04/11 (branche `l1-namespace-catalogue`, non déployé)** : `catalogue_node` publie `catalogue` (6 familles, `visuals` ajoutée) et `deploy_sha` (latchés, republication seulement si changé), badge version sur la console et la page scène (`-dirty` en alerte), test gravé télécommande `test_buttons_vs_catalogue.py` (a trouvé 3 boutons en défaut, en `xfail` strict, à trancher par David : audio `ca-va` introuvable, audio `street/promotion-vie-eternelle.mp3` non référencé, animation `crazy` ≠ `crasy-move`), `validate-catalogue.sh` 4 OK / 0 KO, `validate-namespace.sh` 5 OK / 0 KO. ⚠️ **VERROU L1c** : la **L1b+L1c DÉPLOYÉS le 04/11 au soir sur les deux Pi HORS ROBOT** (branche `l1-namespace-catalogue`, sha 26f3d54, aucun actionneur) : 16 nœuds sous `/didier/`, sha publié = branche, catalogue 6 familles, mux chargé avec verrou e_stop, vision vue du robot — procédure et pièges dans operations.md §« Premier déploiement d'une branche ». **Verrou restant avant fusion dans main : protocole caméra roues hors sol (`validate-cmdvel-protocol.sh`) une fois le Pi remonté dans le robot** ; 3 boutons télécommande à trancher (xfail gravés). **Suite = L1d** (édition à travers le robot) ; **L1e-1 FAIT le 06/11 (branche `l1-namespace-catalogue`, sim + tests hôte verts, rien déployé)** : les 6 packages ROS du robot (alors nommés `robot_*` : bringup/description/drive/rehearsal/sim/web) sont dans `packages/` du mono-dépôt SANS renommage (renommage = L1e-2), compose/Dockerfiles PC et ARM suivent, Ansible pousse une liste `packages` PAR MACHINE (hôte robot = les 8 qu'il reçoit déjà ; piège : `packages:` des gants était une liste apt, renommée `apt_packages`), test gravé `test_arborescence.py` ; le prochain déploiement sur un Pi devra poser la sentinelle `colcon build` (les chemins ARM ne sont pas vérifiés sur matériel) | la sim ne doit jamais s'arrêter de marcher ; chemin roues intouché sauf L4 (protocole caméra) ; anciens dépôts archivés sur GitHub, jamais supprimés ; absorbe « UI télécommande » (ligne suivante) et « diagnostic utils partagé » | **L1e-1 FAIT le 06/11** (6 packages ament dans `packages/`, sans renommage ; Ansible = liste de packages PAR MACHINE) — **porte V-R3 FRANCHIE le 06/11 au soir : 21/21** après élucidation (Gazebo à 0,49 du temps réel → caméras sim à 5 Hz = 0,88 ; captures CLI sans type vides → type explicite + reliable sur le latché ; voir operations.md §« V-R3 : pourquoi il a baissé »). **L1e-2 FAIT le 07/11 (même branche, rien déployé)** : les 6 renommés `didier_*` (bringup/description/drive/rehearsal/sim/web ; module `didier_sim_lib`) — topics, nœuds, exécutables, fichiers inchangés, `robot_description` reste le paramètre/topic URDF standard ; Ansible efface des Pi les anciens `robot_*` (`packages_retires`, avant la copie) ; `test_arborescence.py` étendu (mutations rouges). Portes : pytest verts, namespace 5/5, catalogue 4/4, V-R3 21/21, A1 14/14, `parle` jouée, `--syntax-check` OK. Reste : premier déploiement Pi (nettoyage jamais exécuté ; robot = protocole caméra d'abord) ; suite = L1e-3 (conception séparée).** **FUSIONNÉ dans main le 07/11 (décision de David ; tag de retour `avant-fusion-l1-2026-11-07`)** : L1b, L1c, L1e-1, L1e-2, V-R3 fiabilisé, 3 boutons tranchés. ⛔ **VERROU : protocole caméra roues hors sol (`validate-cmdvel-protocol.sh`, topics `/didier/…`) OBLIGATOIRE avant tout usage au sol, et AUCUN déploiement sur un robot aux roues câblées avant ce protocole** — fusion acceptée parce que le robot est en pièces jusqu'à la refonte électrique. Suite : L1e-3 (spec fermée ; **3a FAIT et fusionné 07/11**, **3b FAIT et fusionné 07/11**), **lot F fumée nocturne** (décidé 07/11, spec-L1 §Lot F : script + minuterie, zéro token, si commit + 1 passe/semaine) entre 3b et 3c, puis 3c, 3d, L1e-4, L1d. **L1e-3a FAIT le 07/11 (branche `l1e-3`, base main d88beda, non fusionné, rien déployé)** : `dadou_utils_ros` est le package `packages/dadou_utils_ros` (git mv, les 3 symlinks supprimés, `find_packages(include=…)` dans les 3 `setup.py`, conftest + compose/Dockerfiles en contexte nommé, Ansible `packages_default` + `chemins_retires_lib`) ; `test_arborescence.py` étendu. Portes : pytest 5 suites + lib verts, sim namespace 5/5, catalogue 4/4, `parle` jouée, `--syntax-check` OK. **L1e-3b FAIT, FUSIONNÉ dans main et DÉPLOYÉ sur les 2 Pi hors robot le 07/11** : les messages sont le package `packages/theatre_interfaces` (git mv, `package.xml` + `project(theatre_interfaces)`, imports Python des 3 dépôts legacy et des packages `didier_*` — `wheels_bridge` : l'import seul —, modules factices des tests, `<depend>`, scripts CLI `validate-*.sh`/`pub.sh`, compose/Dockerfiles en contexte nommé, Ansible `packages_default` + liste de l'hôte robot, ancien nom ajouté à `packages_retires`) ; noms de messages inchangés ; `test_arborescence.py` étendu (nom, `project()`, `StringTime` généré, liste des retirés gravée à 7, garde-fou « aucun fichier de code ou de conf ne cite l'ancien nom », vérifié par mutation). Portes : pytest robot 1566 (1563 + 3 neufs), télécommande 46, vision 991, contrats 28, jeu 97, lib 11 ; sim reconstruite (RTF 0,99) : namespace 5/5, catalogue 4/4, **A1 14/14**, `parle` jouée (`animation_state` "" → "parle" → "") ; `--syntax-check` OK. ⚠️ Au déploiement : recréer les conteneurs (nouveau montage), pas `restart`. Au déploiement, l'image ARM du robot (04/11) embarquait encore les anciens `robot_*` : reconstruite sur le Pi le 07/11, 10 packages compilés, aucun ancien nom. **Lot « Ansible nickel » FAIT le 07/11 au soir (branche `l1e-3`, déployé sur les 2 Pi hors robot)** (réinstallation rapide = consigne de David) : un Pi se déploie en UNE commande sans geste manuel (`deploy-pios.yml` : utilisateur/clé/IP dans `hosts`, chown, sentinelle, secrets depuis `~/.config/didier/`, alias `didier.local`, `/etc/asound.conf`, recréation + contrôle des nœuds qui fait échouer) ; détection d'écart `ecart-pi.sh` (`--check` + inventaire gravé `attendu/`). Portes : 2e passage = sentinelle + recréation seulement, `--check` 0 changement, `~/ros2_ws` de la vision effacé puis restauré par la seule commande (secret identique), écart provoqué (`sl`) rouge puis vert. Reste : images ARM sur le Hub, reflash des deux cartes + image `dd`, outils d'atelier de la vision à trier avec David — `docs/ansible-ecarts.md` (racine), mode d'emploi operations.md §« Déployer / réinstaller un Pi ». **Lot F FAIT le 07/11 (branche `l1e-3`)** : `conf/scripts/fumee.sh` (+ `fumee_page.py`, minuterie systemd utilisateur `conf/systemd/`, pages `docs/fumee/`) — due = commit dans main après la dernière page verte ou 7 jours, essai toutes les 30 min, reporté si PC occupé / RTF < 0,8 / sim de quelqu'un, `--et-dodo` ; mode d'emploi dans operations.md §« Fumée automatique ». Porte : fumée complète jouée verte (35 min, RTF 0,979, 5/5, 4/4, 3/3, 21/21, 14/14), rouge provoquée (RTF forcé) correctement signalée, `--si-due` vérifié dans les deux sens, tests hôte gravés + mutations. ⚠️ Incident : un essai `--et-dodo` sans `FUMEE_DRY_POWEROFF` a éteint le PC (page de la verte perdue) → garde-fou « terminal interactif exigé ». La première page réelle viendra de la minuterie. **L1e-3c FAIT le 08/11 (branche `l1e-3`, non fusionné, DÉPLOYÉ sur le Pi robot hors robot)** : le cœur `robot` est le package `packages/didier_core` (git mv du module sans `tests/` ni `change` ; tests dans `test/` ; `setup.py`/`package.xml`/`setup.cfg`/`resource` sortis de `conf/ros2/`) ; exécutables, nœuds, topics inchangés ; `from robot.` → `from didier_core.`, `package="robot"` des launch et `ros2 run robot` → `didier_core` ; seule logique changée : `robot_config.py` lit la racine des données dans `DIDIER_DATA_DIR` (défaut `/home/ros2_ws/src/robot/`, valeur gravée) ; sentinelle `packages/didier_core/change` gitignorée ; Ansible : `didier_core` dans la liste de l'hôte robot, `chemins_retires_robot` (conditionnelle, avant la copie — étendue en cours de déploiement aux restes de `conf/ros2/` et `conf/ros2_dependencies/` : `src/robot/` n'étant plus un package, colcon y descend et les recompilait), rsync des packages en `--omit-dir-times`. Portes : pytest didier_core 1619 (1605 + 14 neufs), télécommande 46, vision 991, contrats 28, jeu 97, lib 11 ; mutations 16/16 + 3/3 ; sim reconstruite (RTF 0,97) : namespace 5/5, catalogue 4/4, `parle` 3/3, **V-R3 21/21**, **A1 14/14** (rejouée seule : la 2ᵉ sim de la fumée n'a publié aucun `cmd_vel` en 15 min, A1 7/14 — raté de séquencement, pas du lot) ; Pi robot : image ARM reconstruite et poussée sur le Hub, `restarts=0`, plus aucun package `robot` dans `src/` ni `install/`, 17 nœuds sous `/didier/`, mux remote 100 + e_stop 255, catalogue 6 familles, `ecart-pi.sh robot` VERT ; vision redéployée, `ecart-pi.sh vision` VERT ; `--syntax-check` OK. ⚠️ Tant que la branche n'est pas fusionnée, ne PAS déployer le robot depuis main (il remettrait `src/robot/{setup.py,package.xml}`). Suite : fusion → 3d. **3d FAIT, FUSIONNÉ et DÉPLOYÉ hors robot le 08/11** (moitié Ansible faite par l'orchestrateur : hôte vision `packages` + sentinelle `src/didier_vision/change` + `chemins_retires_vision` ; image vision reconstruite et publiée ; nouveau : le rôle `conteneur` vide build/ et install/ quand l'image change ; `ecart-pi.sh` VERT sur les 2 Pi) : la vision `vision` est le package `packages/didier_vision` (git mv du module sans `tests/` ni `change`, tests dans `test/`, `setup.py`/`package.xml`/`setup.cfg`/`resource`/`launch/` sortis de `conf/ros2/`) ; exécutables, nœuds, topics inchangés ; `from vision.` → `from didier_vision.` partout, `package="vision"` du launch, logger `didier_vision` ; `vision_config` lit `DIDIER_VISION_DATA_DIR` (défaut `/home/ros2_ws/src/vision/`, `REPO_ROOT` → `DATA_DIR`, test à valeurs gravées) ; compose ARM/x86, Dockerfile, `build-x86.sh`, `launch-ros-in-docker.sh` (sentinelle `src/didier_vision/change`, gitignorée) ; `test_arborescence.py` étendu (7 tests + 1 en `xfail strict`), mutations rouges. Portes : pytest vision 991 → 995 (+4 `test_didier_vision_data_dir.py`), core 1619, télécommande 46, contrats 28, jeu 97, lib 11. **RESTE (zone Déploiement, feu vert de David attendu)** : `hosts` (vision : `packages` += `didier_vision`, `sentinelle_build: src/didier_vision/change`, `launch_cmd`), `chemins_retires_vision` + nettoyage conditionnel avant la copie, tâche rsync de `conf/ros2/` (n'existe plus pour la vision), exclusion `--exclude=/*/change` déjà générique ; banc x86 + sim domaine 43 ; déploiement Pi vision, voix au bon chemin, `ecart-pi.sh vision`, push du Hub. ⚠️ Ne PAS déployer la vision depuis cette branche avant cette moitié (la sentinelle posée par Ansible ne serait plus lue). **L1e-4a FAIT le 08/11 sur `l1e-3` (à fusionner)** : Ansible = `deploy/` à la racine (ex `legacy/dadou_utils_ros/ansible/`), `vars/main.yml` à un seul `dirname` ; ménage §5.8 (5 rôles orphelins, Jenkins/Sonar, playbooks CI/test, groupe `integration`, `ansible/legacy/`, `legacy/dadou_utils_ros/jenkins/`) ; porte : `--syntax-check` ×2, core 1645 (+6 gravés, mutations rouges), déploiement des 2 Pi depuis `deploy/` (RECAP 0 failed, `running` restarts=0), `ecart-pi.sh` VERT ×2 sans regraver. Suite : 4b `data/`. **L1e-4b FAIT, fusionné et déployé le 11/11** (données du robot dans `data/`). **L1e-4c FAIT sur la branche `l1e-4c` le 11/11 (à fusionner)** : la conf des machines est `machines/robot/`, `machines/vision/`, la sim, la fumée et les bancs PC `machines/sim/` ; `deploy/hosts` = inventaire seul, contenu de chaque machine dans `machines/<machine>/machine.yml` (`include_vars`) ; chemins Pi et conteneur inchangés ; secret de la vision exclu de l'image par `Dockerfile-arm.dockerignore` (vérifié) ; images ARM robot et vision reconstruites et poussées, 17 nœuds, catalogue 6 familles. À la fusion : `machines/sim/installer-fumee.sh` depuis main. **L1e-4e fait sur la branche `l1e-4e` le 11/11 (à fusionner, porte Pi en attente)** : la doc de `legacy/dadou_robot_ros/docs/` est `docs/` (ce tableau de bord = `docs/chantiers.md`), essais et firmwares sont `atelier/`, outillage mort supprimé (`legacy/dadou_robot_ros/ci*`, `legacy/dadou_utils_ros/{conf,docs,scripts}`), venvs `.venv` racine + `packages/didier_vision/.venv`, `requirements-test.txt` à la racine, test des liens Markdown morts ; les anciens `CLAUDE.md` sont archivés dans `docs/archives/claude-md/` (règles vivantes : `CLAUDE.md` racine) ; `legacy/dadou_vision_ros/ARCHITECTURE.md` reste. **L1d : conception FERMÉE le 12/11** ([spec L1, « L1d — conception détaillée »](spec-L1-contrats-donnees.md)) — deux topics `data_edit`/`data_edit_result`, drapeau `DATA_EDIT` OFF par défaut, journal des éditions + refus de déployer tant qu'elles ne sont pas rapatriées dans `data/` ; **amendée le 12/11 au soir (réponses de David)** : séquences, expressions, lumières et envoi d'image ; roues non gelées mais bornées par le contrat (consigne ≤ 0.89, tenue ≤ 60 s, durée ≤ 300 s, arrêt final) ; porte sim avant tout déploiement (rejeu automatique de ce qui a changé, validation à l'œil des roues, registre `data/json/validations-sim.json`, roues non validées jamais jouées sur le robot) ; rien de codé, cinq sous-étapes L1d-1 à L1d-5 (≈ 14 h), activation sur le robot = décision de David. **L1d-1 FAIT le 12/11 (branche `l1d`, non fusionnée, rien déployé)** : contrat `theatre_contrats/donnees.py` (bornes roues comprises) lu par les tests de `data/` et par l'écrivain `data_edit_node` (désactivé par défaut), journal des éditions, rechargement à chaud ; `seq1` et `iloveyou2` reçoivent l'arrêt final ; `validate-data-edit.sh` 12/12 (aussi dans la fumée) ; **mesuré : une piste roues ne joue qu'une impulsion de 0,41 s en mode `cmd_vel`** (non corrigé, chemin roues intouché). Suite : L1d-2 (porte sim). **L2 (sim multi-conteneurs) : spec FERMÉE écrite le 13/11** — [`spec-L2-sim-multi-conteneurs.md`](spec-L2-sim-multi-conteneurs.md) : 4 conteneurs (monde, robot, vision, télécommande) sur les Dockerfiles des Pi, vrai bringup en sim, 5 sous-étapes L2a à L2e (≈ 30-40 h), 3 questions pour David en fin de spec (défauts appliqués). **L2a FAITE le 14/11 (branche `l2`, non fusionnée)** : un Dockerfile par machine (`machines/<machine>/docker/Dockerfile`, Pi et PC), secret de la vision à trois verrous prouvés au secret factice sur PC et Pi vision, audios privés exclus de l'image robot, `docker/` supprimé ; 6 portes vertes (fumée RTF 1,00, Pi déployés, `ecart-pi.sh` vert ×2, images republiées) — détail [`ansible-ecarts.md`](ansible-ecarts.md) § L2a. ⚠️ L'ancienne image robot du Hub (11/11) contient 254 audios : ancien digest à traiter (David). Suite : L2b. **L2b PRÊTE le 16/11 (branche `l2`, non fusionnée ; fusion et Pi : orchestrateur avec David)** : `machines/sim/docker-compose.yml`, 4 conteneurs (`monde` = Gazebo + matériel simulé + épreuves ; `robot` = LE Dockerfile du Pi et le VRAI `robot_app.launch.py`, chaîne roues en `use_sim_time` par héritage ; `vision` ; `telecommande` legacy), domaine 43 en littéral et relu dans chacun, `validate-machines.sh` (5), ancienne sim mono-conteneur supprimée. Décisions du 15/11 : nom `animations_node` du vrai bringup dans les épreuves ; 8e argument `exiger_validation_roues` de `robot_app.launch.py`, VRAI par défaut, mis à faux par la seule entrée sim (ignoré hors 43). Porte : **deux fumées complètes vertes de suite le 16/11** (15:11 RTF 1,005, 67 min dont reconstruction à froid ; 16:19 RTF 0,968, 37 min) — 5, 4, 3, 13, machines 5, 21, 14 ; dernière fumée mono-conteneur : RTF 0,998 (14/11 18:00). V-R1 6/6, V-R2 8/8 à la main ; Pi robot redéployé hors robot le 15/11 (17 nœuds, barrière vraie en 42, `ecart-pi.sh` vert). Préconditions d'épreuves corrigées après mesure (découverte DDS à 4 conteneurs : `catalogue` --spin-time 3 ratait le nœud 4 fois sur 30, puis 8/8 démarrages verts ; `edition` attend l'appariement d'`animation`). Reste : la séance « Chantiers » de David (`machines/sim/seance-chantiers.sh`), les lignes de sim des CLAUDE.md, les commentaires `docker-compose-x86.yml` de `didier_vision` (L2c). **L1d-3 FAIT le 13/11 (branche `l1d`, non fusionnée, rien déployé)** : éditeur de la page scène (« Éditer les données » : séquences, expressions, lumières, briques, envoi d'image PNG, Rejouer ; en sim états de porte et « Valider les roues pour le robot »), pont = types WebSocket `data_edit` / `valider_roues` + `GET /api/data` ; vérifié dans un navigateur sur la sim (15/15, captures hors dépôt). **David valide ce mode d'édition** (essai de l'éditeur dans la page scène, sim) avant toute activation sur le robot ; L1d-4 a été fait avant, sans risque puisque l'édition reste éteinte partout. **L1d-4 FAIT le 13/11 (branche `l1d`, non fusionnée ; déployé sur les deux Pi hors robot, `edition_donnees` faux)** : `deploy/rapatrier-editions.yml` (par entrée pour les fichiers à entrées, sans commit), deux gardes en tête du rôle `synchronise` (éditions non rapatriées, échappatoire `ecraser_editions` ; porte sim, sans échappatoire), volet (c) d'`ecart-pi.sh`, `DATA_EDIT` du compose ARM ; épreuve sur le Pi faite. ⚠️ Une image CRÉÉE sur le robot ne se rapatrie pas tant que `test_visuels_png.py` grave le compte 127. **L1d-5 FAIT le 13/11 (branche `l1d`, non fusionnée)** : 61 JSON de `legacy/dadou_control_ros/json/` supprimés (`git rm`, restent dans l'historique ; aucun n'était lu par `SmallGui`), les 10 lus (3 à la racine + 7 playlists) restent jusqu'à L4, liste gravée par `test_json_restants.py`.
| **Fiabilité des épreuves (sim)** | **FAIT le 16/11 sur la branche `fiabilite-epreuves` (non fusionnée)** — règle de David : « une épreuve rouge = un vrai défaut de Didier, jamais un raté de mesure ». Plus aucune mesure par `ros2 topic echo` dans les épreuves : enregistreur rclpy `machines/sim/capture_topics.py` + `captures.sh` (PRÊT avant l'épreuve, QoS explicites, JSONL vidé à chaque ligne, FIN à l'arrêt ; enregistreur mort = « mesure invalide », code 2, jamais un rouge de Didier) dans V-R3, V-R2, V-R1 et `validate-catalogue`. Défauts L2b corrigés : cœurs réservés déplacent CHAQUE FIL, verrou de fumée plus gardé par le `sleep` orphelin (refus explicite au lieu d'une sortie muette), Dockerfile robot : dépendances avant data/ et sources. Journaux hors git et Nextcloud (décision de David, 16/11) : sim dans `~/tmp/didier/sim/`, brut des fumées dans `~/tmp/didier/fumee-brut/` (vert purgé à 30 j, rouge gardé jusqu'au marqueur `TRAITE`), `docs/fumee/historique.jsonl` permanent (amorcé avec 32 fumées), journaux bruts retirés de l'index git. **Vérifié : 3 fumées vertes de suite** (20:19 RTF 0,998 ; 20:58 enchaînée sans attente, RTF 0,998 ; 21:35 sur le lot final, RTF 0,995 sous `xz -T32`, V-R3 presque entière sous charge, A1 sans) — toutes 5/4/3/13/5/21/14. Détail : `operations.md` § Journaux de la sim, § Mesures des épreuves, § Fumée | fusion (David) ; puis réinstaller la minuterie depuis main ; déploiement des Pi (Dockerfile robot réordonné, contenu identique) | après fusion, une sim lancée depuis un ancien checkout recréerait `machines/sim/workspace/` (ignoré) |
| **Fiabilité : rechargement d'édition, verrou de la minuterie, ménage SHM de la sim** | **FAIT et FUSIONNÉ le 18/11 (PR #3, ab57969), Pi robot déployé.** Rouge de la fumée de main du 18/11 00:00 (`edition` 12/13, contrôle 3 : cou 0,5 au lieu de 0,37) = **VRAI DÉFAUT DU ROBOT** : le play est arrivé à animations_node 1 ms AVANT le verdict `data_edit_result` qui déclenchait le rechargement (`robot.log` : 00:03:56,799 puis ,800) — deux topics de deux émetteurs, aucun ordre garanti, et l'exécuteur sert `animation` d'abord. Le robot pouvait jouer la version périmée d'une séquence qu'on venait d'éditer. Reproduit sur sim épinglée comme la fumée : **5/100** retouches jouées périmées. Correction : rechargement au JEU par signature disque (inode, mtime_ns, taille) pour séquences, expressions, lumières et briques (images : verdict seulement) — **0/100** après, 10/10 épreuves `edition` complètes ; 13 tests à valeurs gravées, mutants rouges. Minuterie de fumée : lit enfin `~/tmp/didier/sim-occupee` (report en `--si-due`, refus à la main sauf `--forcer-verrou`, péremption 6 h, la fumée pose et retire « fumee <heure> »), 14 tests. **Trouvé en vérifiant (fumées de branche 00:51 et 01:04 rouges au démarrage)** : un port SHM Fast DDS de 0 octet laissé dans `/dev/shm` de l'hôte (`ipc: host`) par un `docker compose down` bloquait SANS FIN, dans `rmw_create_node`, le nœud du robot qui tirait ce port — un nœud manquant différent à chaque démarrage (pile gdb : boost `priv_open_or_create`) ; `fastdds shm clean` ne le voit pas. Ménage `machines/sim/menage-shm.sh` en tête des entrées monde et robot ; preuve : 5/5 démarrages bloqués avant, 4/4 poison retiré, 3/3 poison reposé exprès. Détail : `operations.md` § retoucher une séquence, § Fumée, § Mémoire partagée Fast DDS | fusion (David) ; puis réinstaller la minuterie depuis main | images éditées : course résiduelle (verdict seul), à traiter si un rouge la montre ; **robot réel** : SHM privée au conteneur (pas d'`ipc: host`), vérifier si elle survit à un `restart` |
| **Fiabilité : son du banc + Didier figé hors séance (18/11)** | **Son : FAIT le 18/11** — `audio_banc.py choisir auto`, lancé par `seance-chantiers.sh` : essaie les casques appairés, écoute chaque micro 2 s, écarte les muets, choisit ReSpeaker > casque > USB > micro interne, l'affiche (⚠️ si le micro du PC peut entendre Didier). Cause : le M50 codé en dur était éteint, PipeWire retombait EN SILENCE sur le micro du PC (écho de Didier transcrit par l'écoute garde, tours vides de ~15 s) puis, une fois la Scarlett branchée, sur un micro MUET. Voxtral mesuré à ~1 s : pas en cause. **Figé : À TRANCHER.** Séance jamais démarrée (Route ON seulement) : le jeu ARRÊTE Didier (lubie) et l'envoie « aller voir » hors séance, mais son « go » de reprise et celui de la voix sont refusés `hors_seance` (règle VoiceMove) et jamais renvoyés → Didier reste « arrivé » indéfiniment ; débloqué à la main (start + route on). | Choisir : (a) le jeu ne touche pas au corps hors séance (cohérent avec la règle) ou (b) la reprise du jeu passe par `route on` quand la route était ON ; reco (a). Plafond 12 s du VAD et coupure non journalisés : à journaliser. | — |
| **Fiabilité : « GESTE » prononcé (fumée de main du 28/11)** | **FAIT le 28/11 sur la branche `geste-fuite`.** CONV A et B : Didier disait « GESTE » et rien d'autre. Cause : l'appel 2 (S2b) porte le même prompt (gabarit GESTE compris) et la même demande, le LLM recommençait par `GESTE {…}` et ce flux n'était pas filtré ; la ligne GESTE illisible de l'appel 1 était, elle, rejouée comme réplique. Désormais `geste_dabord.filtre_lignes_geste` retire toute ligne du protocole des flux dits (appel 1 et 2), une barrière refuse toute phrase GESTE au parseur, une ligne illisible fait taire le tour sans geste, la consigne de l'appel 2 interdit la ligne GESTE. Au passage : un geste refusé par le tableau des objets (l'éléphant) n'était pas donné à l'appel 2 (0,5 s perdues et « ton corps n'a pas répondu ») — il l'est, avec sa raison | fusion (PR) ; fumée conversation | — |
| **Fiabilité : le corps regarde au « regarde ça » (fumée de main du 28/11)** | **FAIT le 28/11 sur la branche `pause-regard`.** CONV D4 rouge : à la pause de David (« il y a une lettre sur le banc »), le sélecteur arrêtait Didier sans publier de `look` ; le seul regard venait de la bouche 3,1 s plus tard, au gré du LLM (D4 vert ou rouge selon lui). Désormais `selecteur.pause_regard` publie `look` devant (angle 0, `durees_s.regarder` = 3 s) dans le même tick que le stop, en marche, déjà arrêté ou hors route ; contrat `pause`, règles S1 et fenêtre D4 inchangés (`test_pause_le_corps_regarde_dans_le_meme_tick`, mutant rouge) | fusion (PR) ; viser l'objet nommé demande que la pause en porte un (contrat inchangé ici) | — |
| **Réglages de parole, partie cohérence (28/11)** | **FAIT le 28-29/11 sur la branche `parole-coherence` (PR #72, brouillon).** Défauts relevés à la fumée conversation du 28/11 (scène D) et à la lecture du prompt : (1) le prompt montrait encore les gestes dans le JSON de fin — exemples et consignes alignés sur la ligne `GESTE` ; (3) un refus était dit deux fois (appel 2 puis continuation de MoveTask) — l'appel 2 est la seule source ; (4) la pause « regarde » ne nommait pas l'objet — champ `objet` (contrat `CHAT_MOVE_PAUSE_OBJET`), le sélecteur regarde son azimut, devant sinon. **Non fait, à trancher** : (2) le JSON de fin lit encore les clés de mouvement, trois chemins vivants en dépendent (spec S2 §3, « Précisions du 28/11 »). **Décisions de jeu pour David** (ton « cucul », « même loin, il s'arrête et regarde », objet neuf / insister / ressasser) : variantes dans [`propositions-parole-2026-11.md`](propositions-parole-2026-11.md), à choisir en séance. | sim seule ; aucun chemin roues touché |
| **Réglages de parole, suite (29/11)** | **Branche `reglages-parole`.** Retours de la séance sim de David du 29/11 rangés ici (le reste : étude UX / L4 et S4, cf. ci-dessous). (1) **l'état du corps à chaque réplique** : les consignes de cohérence (spec S2 §4) renvoient à « Ton corps », qui n'était donné qu'à l'appel 2 — Didier inventait ses gestes (« je contourne », « j'ai bien tourné ») ; (2) la bouche ne refuse plus un geste d'elle-même (« trop collé aux obstacles ») : la garde du tableau des objets répond ; (3) ton du naïf **1a** (choix de David) ; (4) état « hors séance » vrai (« tu ne bouges que si David te le demande ») ; (5) un geste que la route roule encore n'est plus déclaré fini par le sélecteur (tour de 130 s coupé à 70 s). **Rangés ailleurs, décision de David du 29/11** : points 2 (s'arrêter / loin) et 3 (neuf / ressasser) des propositions = **direction**, donc **S4** (régisseur), comme la mission « pancarte » ressassée par la réflexion ; retour visuel des gros STOP / GO = **étude UX (#76) puis L4** ; geste « va derrière et regarde », animations du visage plus longues, lubies = **après la migration**. | sim seule ; attente du sélecteur seulement, aucune trajectoire |
| **Fiabilité : Didier muet après une pause acceptée (fumée de main du 29/11 03:51)** | **FAIT le 29/11 sur la branche `pause-parle`.** CONV D1 et D6 rouges : « il y a une lettre sur le banc, tu pourrais regarder ? » -> pause acceptée par le jeu, corps tourné vers le banc, **0 réplique** (verte à 02:07 sur le même code de la bouche : variabilité du LLM sur un chemin latent). Cause probable (la sortie du LLM n'est pas dans le brut : le nœud chat n'écrit que sur la sortie docker) : l'appel 2 n'a rendu que des lignes GESTE, retirées par `filtre_lignes_geste`, et le tour se fermait en silence sans un mot au journal. Même silence, non détecté par l'épreuve, sur « Va voir la table basse » de cette fumée. Désormais : un tour de geste dont l'appel 2 ne dit rien le **journalise toujours** (`warning`) ; une **pause acceptée** dit `geste_dabord.REPLI_PAUSE` (« Je regarde… », vrai par construction, une intention et jamais un résultat) ; refus, corps muet et autres gestes : silence tracé ; une panne de l'appel 2 (réponse vide) termine le flux au lieu d'abandonner le tour. **À trancher** : un repli pour les autres gestes acceptés (aller_voir…), l'historique qui garde une réponse « GESTE seul » de l'appel 2 et la demande de David en double, une épreuve B qui exige une réplique. | fusion (PR) ; fumée conversation | — |
| **Fiabilité : historique de l'appel 2 (suite du 29/11 03:51)** | **FAIT le 29/11 sur la branche `appel2-historique`.** Cause du muet **PROUVÉE** par le journal du nœud chat (il était dans `conteneur-fin.tar.gz`, l'archive portant le nom de l'épreuve suivante) : sur la table basse puis sur la lettre, l'appel 2 a recommencé par une ligne GESTE. Historique corrigé : la demande de David n'y entre qu'une fois (l'appel 2 ne la renvoie plus, `suite_du_tour`), aucune ligne GESTE n'y entre comme réplique de Didier ; un tour de geste muet y laisse une note « (tu as demandé : …) ». Fumée de branche 07:43 rouge en B6 malgré l'historique propre : l'appel 2 recommençait encore par GESTE. Tranché par la coordination : la consigne de l'appel 2 part en DERNIER message (tour utilisateur), et un appel 2 muet est relancé UNE fois avec une consigne renforcée, puis repli (pause) ou silence journalisé. La fumée nomme ses archives d'après les épreuves servies ; l'épreuve conversation gagne B6 (Didier répond à « va voir la table basse »), **20 contrôles**. | fusion (PR) ; fumée conversation | — |
| **Sécurité roues (sim) : relance sous un arrêt (relecture adverse du 28/11)** | **FAIT le 28/11 sur la branche `relance-sous-arret`, défaut antérieur aux derniers lots.** Séance « chantiers », route ON, gros STOP de David (arrêt `david`, route tenue « on » à 0) ; la panne `reboot` (`reenable: true`) tuait route_driver, la relance s'armait sur la route latchée « on », route_driver renaissait à la vitesse de son launch (0,5) et le régisseur renvoyait « on » sans republier le 0 : **Didier roulait sous le verrou de David, sans GO** (même fin si le STOP tombe pendant la mort de route_driver). Désormais `director.vitesse_tenue` (0 sous tout arrêt vocal, quelle que soit son origine, ou une lubie stop ; sinon la panne `speed`, sinon la vitesse en vigueur) : tant qu'elle est nulle, aucun « on » ne part (`ReenablePolicy.hold` : la relance reste armée sans expirer, journal `route_reenable_held`, et part à la levée — le GO de David ; la salve vocale ne part pas non plus) ; à la renaissance (cause « boot ») et au premier « on » qui suit, la vitesse tenue est republiée si elle diffère de celle du launch (`route_speed_retablie` ; ferme aussi le fader à 0,2 perdu au reboot). **Relecture adverse de la PR #68 (28/11)** : une manœuvre acceptée, la fin de séance ou un « on » venu d'ailleurs annulent la relance (`route_reenable_cancelled` ; `route_reenable` seulement pour un « on » envoyé) ; rétablissement à chaque état jusqu'au premier « on » ou « goto » ; sous une panne `speed`, min(panne, fader). `test_relance_sous_arret.py` (21 tests, 13 mutants rouges) ; V-R2 (`validate-rehearsal-faults.sh`) joue le STOP avant le reboot de la démo, puis le GO — **joué en sim le 28/11 par F1 (essai local, V-R2 ajouté au plan d'une branche jamais poussée) : pannes 12/12, chantiers 21/21, a1 18/18, verdict vert** | fusion (PR #68) après relecture ; **V-R2 au plan de fumée : FAIT le 28/11 (F2, branche `f2-nuit`)** : épreuve `pannes` (12) après `corps_sur`, sur sa sim (scénario `demo`) ; phase de `fumee.sh`, page, tests regravés (7 démarrages de sim) ; V-R3 n'a pas de verdict : sa boucle de fader (0,9/1,0 toutes les 3 s) lèverait l'arrêt | — |
| **Sécurité roues : manœuvrer près des choses (T90, impasse en zone ARRET)** | **Étude du 06/12, décisions de David le jour même** — [`etudes/etude-t90-impasse-arret.md`](etudes/etude-t90-impasse-arret.md). **Décidé le 06/12** : Didier doit pouvoir pivoter et se retourner près des choses (remplace sur ce point la décision du 02/11), il ne recule pas ; arrêt à 80 cm refusé ; « je suis coincé » après 10 s ; pivots autonomes ouverts sur le vrai robot à la maison après le premier roulage (0,3 rad/s). Règle proposée : pivot pur lent permis si aucun point vu n'est dans le cercle de pivot (70 cm autour de l'essieu, soit 50 cm de vide pile devant) ; Didier reste à 55-60 cm de l'objet ; cadre : David veille toujours (télécommande, STOP), les flancs pendant un pivot sont sa zone. | **12 s pour un pivot pur : accepté par David le 06/12.** **Lot T90-a ÉCRIT le 07/12** (branche `securite-t90a`, PR à relire) : cercle de pivot dans le corps sûr, durée de pivot 12 s, trois textes de la bouche, refus d'emblée au sélecteur, CS14-CS15 écrites (non jouées). Reste : relecture adverse Fable, fumée ciblée `corps_sur` (29), puis protocole caméra hors sol avant le sol ; ouverture des pivots en public, à dater avant la rue | T95 ⟸ T90-a ; pivots sur le vrai robot ⟸ cotes et force de la flèche mesurées (A0-7, liste étendue au §8) et premier roulage ; pivots en public ⟸ W1 |
| **Sécurité roues (sim) : suite de la relance sous arrêt (#68)** | **FAIT le 28/11 sur la branche `suite-relance`.** B2 (une manœuvre acceptée annule la relance retenue) gravé pour les quatre autres gestes (tourner, avancer, tour_de, tourner_vers), plus seulement « aller voir ». Geste reçu entre le kill de route_driver et sa renaissance (cause `boot`) : REFUSÉ `corps_indisponible` (journal, réponse au chat, phrase de la bouche dans `move_task`, `geste_dabord` et `corps_etat`), la relance et l'arrêt vocal restent tels quels — avant, il était journalisé `accepted`, partait dans le vide et annulait la relance (Didier planté, la bouche annonçait le geste). 11 tests, 5 mutants rouges | relecture et fusion ; pas joué en sim (logique du nœud seulement) | — |
| **Autonomie et improvisation (pourquoi et quand Didier agit)** | **DÉCIDÉ le 02/11** — [`etude-autonomie-improvisation.md`](etude-autonomie-improvisation.md) : étude du 01/11 (4 collectes web, relecture adversariale, 7 bloquants repris) puis **10 questions tranchées par David** (§8, toutes dans le sens recommandé) : s'insère sans bousculer les priorités 0-1 ni L0-L5 (sim tout de suite, maison après le premier roulage au sol, rue après L0-L2) ; W1 avant la rue, odométrie avant A4 ; mouvement autonome seulement si **télécommande présente** (battement de cœur) ; **lidar 2D 360° sur le Pi 4** ; règles du 31/10 gardées avec « réclame ET amorce » ; **un seul décideur du corps = le sélecteur** (bouche et metteur en scène déposent des intentions) ; sélecteur **hybride py_trees + score** ; télécommande L4 = **deux modes MANUEL (Twist) / CONSOLE (macro)** ; désigner « lui/là » par la voix + le regard de Didier ; **13/09 re-tranché** : « un instrument qui joue seul dans le cadre que David a écrit ». Cadre de David : destination + obstacles-partenaires, télécommande macro, travail = timing (§4.2 : mission / pulsions / offres / sélecteur / exécution), marge d'erreur de DÉCISION large (il est derrière), aucune sur le CONTACT ; **08/11 : 1re partie A1 au casque = « pas jouable » — 11 défauts consignés dans [`seances/2026-11-08-a1-casque.md`](seances/2026-11-08-a1-casque.md) (3 réglés : clés du banc, micro fermé sur les gestes, voix trop forte) ; bloquants ouverts : la bouche invente l'espace, annonce un départ corps verrouillé, page scène = cockpit de ~30 boutons** ; **ÉTUDE « interaction en mouvement » ÉCRITE 08/11 (Fable) : [`etude-interaction-en-mouvement.md`](etude-interaction-en-mouvement.md) — le corps publie déjà tout (verrou, séance, pose, objets), la bouche ne lit rien ; 5 points à trancher, lot M6 « le corps raconte » proposé (Opus ~2 h)** | **Lots actés (§9)** : A-préalables (W1, battement de cœur, premier roulage au sol, calibration PWM) → **A0 corps sûr** (lidar Pi 4 + `didier_corps_sur` + lidar simulé ; porte : obstacle 0,5 m → zéro < 200 ms 20/20 y compris sur `moon-walk` ; protocole caméra + épreuve d'obstacle) → A+ timing/regard → A1 répertoire + sélecteur (sim, perception scriptée) → A2 perception → A3 metteur en scène → A4 rue (après odométrie). **A1 : PORTE TECHNIQUE PASSÉE en sim le 02/11** (spec `theatre-robot/docs/spec-A1-selecteur-de-jeu.md`, décisions §8 ; décision de David : A1 avant L1b) — `packages/didier_jeu` (arbre py_trees + score, 69 tests gravés + mutations), `jeu:=true` (régisseur remappé sur `jeu/chat_move`), scénario vide `jeu-a1`, panneau « Jeu » de la page scène, `rehearsal/objects` porte `x`/`y` ; `validate-jeu-a1.sh` **13 OK / 0 KO** (T1-T7, 15 min, 91 décisions, 6 arrêts de Didier, réaction 0,34-0,44 s, stop relayé en 1 ms) ; V-R3 sans `jeu` 21/21. **Reste : la relecture du journal par David** (spec §6 — séance du 02/11 : `20261102-185738_49404_jeu.jsonl`, copie hors conteneur dans `/tmp/a1-seance-20261102/` à mettre à l'abri), puis réglage au réel à l'arrêt. **A0 : SPEC ÉCRITE le 18/11 (Fable) — [`spec-A0-corps-sur.md`](spec-A0-corps-sur.md)** ; **19/11 (branche `a0-sim-filtre`, pas encore fusionnée) : A0-3 FAIT** (`packages/didier_corps_sur`, logique pure, 141 tests gravés, 11 mutants, septième suite de la CI) **et A0-2 FAIT en sim** (lidar C1 simulé publie `scan` à 10 Hz / 500 rayons, pont séparé `pont_lidar`, obstacle + `passant_sim_node` dans `stage` ; logique pure branchée sur le vrai `scan` : obstacle à 0,5 m → ARRET au balayage suivant (50-100 ms), 0,9 m → ralenti 0,15, passant à 1 et 1,5 m/s arrêté puis relâché, flanc et arrière masqués comme prévu ; **RTF : coût du lidar sous le bruit, 0,996 avec contre 0,991 sans → échelon 1 retenu** ; table de couverture 25 cm / 45 cm dans `hardware/overview.md` : les deux ne voient que l'AVANT, 25 cm reste le défaut ; points ouverts de la relecture d'A0-3 dans `packages/didier_corps_sur/README.md` : coins à 0,78 m contre `rayon_balayage` 0,65, masque `[90, 270]` provisoire — cotes et masques réels en A0-7). **A0-4 FAIT en sim le 20/11 (branche `a0-4`, pas encore fusionnée)** : nœud `corps_sur` EN LIGNE devant `twist_mux` (lancé par `drive.launch.py`, sans relance ; le mux lit `cmd_vel_*_sur`, la télécommande reste brute), contrats de topics, configurations `machines/sim` et `machines/robot`, **`validate-corps-sur.sh` 25/25** (porte de l'étude : obstacle à 0,5 m → zéro en 112-133 ms au pire sur 40 essais, à 20 et 5 Hz) et phase `corps_sur` de la fumée (rouge bloquant) ; mutant 12 (zéro anticipé supprimé) tué EN SIM par CS2d (13/20 sous 200 ms, max 301 ms) ; points ouverts de sécurité dans `packages/didier_corps_sur/README.md` § « A0-4 » (verrou `e_stop` : zéro en ≈ 0,43 s par le deadman, le mux ne publie pas de zéro ; un nœud figé > 0,30 s se verrouille seul). **21/11 : la fumée exige le corps sûr DU BRINGUP armé** avant chaque épreuve qui roule (`machines/sim/corps_sur_bringup.py`) ; un réarmement refusé ne tue plus le nœud. **Fumée de branche 2026-11-21-1929 ROUGE en V-R3 (19/21)**, sans pause thermique : le corps sûr du bringup s'est verrouillé seul (`capteur_perdu`) 5 min après le départ de la route, puis Didier est resté arrêté. C'est le point ouvert 2 (nœud figé, d'où un verrou) ; **il bloque une fumée verte, décision de David attendue** (README du package, point 2). Tout le reste est vert : edition 13/13, CS 25/25. **21/11 soir, option (b) décidée** : la sim est allégée sans toucher à la règle. `/clock` est décimé à 200 Hz par `relais_horloge` (C++), et Fast DDS passe en **UDP seul** : en mémoire partagée, des abonnés rclpy se figeaient 0,33 à 0,43 s, ce qui était la vraie cause des verrous spontanés. **Fumée 2026-11-21-2149 sur c8bd606 : tout vert sauf CONV (17/19)** : edition 13, CS 25, V-R3 21/21, A1 14, OBJ 13, aucun verrou spontané. CONV A3 juge le contenu d'une réplique du LLM. CONV D5 vient du corps sûr : après « va voir la table basse », Didier est garé à 0,55 m de la table, dans la zone ARRET, et ne peut plus reprendre la route seul. **Décision attendue** : où `aller_voir` s'arrête-t-il face à la marge de 0,60 m, ou comment sortir d'une zone ARRET ? Voir le README du package, point 7. **22/11 : le garage est décidé et fait** (`standoff_pour` + garde du corps sûr lue dans ses réglages : table 2,1 m, banc 2,5 m, E1d vu à 2,79 m en sim). **Fumée 2026-11-22-0123 sur 38cb978 : tout vert sauf CONV D5 (18/19)**, sans pause thermique : CS 25, V-R3 21, A1 14, OBJ 13. Didier se gare bien hors de la bande d'arrêt, mais la REPRISE (`RouteFollower.rejoin()`, en diagonale vers (20 ; 0)) frôle le coin de la table et entre en ARRET à 0,6 m. **22/11 : reprise décidée et faite** (ea08d43) : après un aller_voir, `rejoin()` rejoint d'abord la projection sur le segment courant, puis le waypoint. Sur la table basse (`test_route_reprise.py`), le centre de Didier reste à au moins 1,43 m de la table (0,63 avant) et la caisse ne frôle plus la bande ARRET. **Fumée de branche verte à faire sur ea08d43** : la fumée 2026-11-22-0515 a été faussée par le passage du PC sur batterie (profil Quiet à 05:24, en pleine épreuve CS), et les deux suivantes ont été refusées pour un RTF de 0,70-0,72. A3 (motif sur une question) n'est pas revenu en 3 rejeux. ⚠️ Prochain déploiement du Pi robot : le package y part (`machine.yml`), et sans lidar AUCUNE piste roues de séquence ne tourne (spec §14). **23/11 : LIDAR LIVRÉ, A0-6 FAIT** (branche `a0-6`) : banc gestes 1-2 sur le Pi 4 hors robot ([`seances/2026-11-23-banc-lidar.md`](seances/2026-11-23-banc-lidar.md) : `sllidar_ros2` compile sous Jazzy ARM en 48 s, 9,98 Hz, 720 rayons, 87 % de points finis, pilote 6,4 % d'un cœur, alim sans chute) ; pilote compilé dans l'image (`/opt/lidar_ws`, commit épinglé), `lidar_node` dans `robot_app.launch.py` (`/dev/didier-lidar`, respawn 5 s, `lidar_materiel:=false` en sim), règle udev par numéro de série posée par Ansible, scripts `rearmer-corps-sur.sh` et `relancer-lidar.sh` ; image sans pilote = bringup intact (vérifié) ; **dans le vrai bringup** : corps sûr ARME seul en 2,2 s, preuve à blanc 1 202 sorties `_sur` toutes nulles, `ecart-pi.sh robot` VERT, image poussée ; **2 points ouverts** : CPU pilote 4,5 % + corps sûr 17,6 % (> 15 % visés) et gels d'abonnés de 425 ms vus par la CLI sur le Pi ; **mesurés le soir même** : 10 min sans aucun gel (max 109 ms, abonné dans le conteneur ; seul `capteur_perdu` en 2 h 40 = celui provoqué), logique du corps sûr 3,6 ms par balayage sur le Pi (le reste = rclpy) → budget CPU à re-trancher en A0-8, gels à revoir en charge. `protocole-corps-sur.sh` (§10.2) reporté à A0-9 (il suppose A0-8). **24/11 : sim à 720 rayons FAITE** (branche `sim-lidar-720`, le message du pilote réel) : RTF 0,996 contre 0,995, CS 25/25 (fumée 2026-11-24-1104 ; A1 rouge par deux pauses thermiques ; fumée 2026-11-24-1930 de la branche ENTIÈREMENT VERTE, CONV 19/19 après correction des fenêtres D3/D5). **Reste : A0-7 avec David, A0-8 Fable.** **Séance sim du 24/11 au soir : 14 problèmes consignés** ([`seances/2026-11-24-seance-sim-a05.md`](seances/2026-11-24-seance-sim-a05.md)) : la bouche ment sur un geste bloqué, le jeu accepte un déplacement corps verrouillé, hors séance le jeu arrête mais ne relance pas, 90 s d'attente après la parole, bugs joués sans mouvement ni effets du visage §11, bouton Réarmer muet sans la main, micro muet, visage migré en v2 à 13/41 seulement, la bouche annonce des départs que le corps ne fait pas et clôt seule une lubie en plein jeu ; initiative spontanée du banc saluée par David ; l'objet croisé (flaque) n'atteint pas la bouche ; consignes de David : objet NEUF, insister pour donner du jeu, ne pas ressasser ; temps de réponse très bon ; la bouche s'arrête de son propre chef et clôt des ordres de David, parle d'un plan passé au lieu du lieu réel → **racine commune : la bouche décide et raconte sans voir le corps, lot M6 en premier**. **24/11 : A0-5 FAIT** (branche `a0-5`) : groupe « Corps sûr » de la page scène, robot ET sim — badge armé / démarrage / VERROU / pause + cause, zone · obstacle le plus proche · régions vues, bouton **Réarmer** (type WS `corps_sur_rearmer` → `std_msgs/Empty` sur `corps_sur/rearmer` par un publisher dédié hors whitelist, avoir la main, actif seulement en VERROU, refus du nœud dit par la page) ; **prouvé sur le Pi 4 hors robot à travers le VPN** : pilote tué → la page lit `VERROU capteur_perdu` → Réarmer → ARME. Porte de la spec restante : « vu par David en séance sim ». Contenu de la spec, fermée : filtre en ligne AVANT le mux sur les trois canaux autonomes (`cmd_vel_anim|follow|web` → `…_sur`), logique pure + nœud mince, verrous capteur/superviseur/e_stop, refus de tout mouvement vers ce que le lidar ne voit pas, lidar simulé `gpu_lidar` (RTF à mesurer en tête d'A0-2 : la sim était prise le 18/11), 25 verdicts de fumée (`validate-corps-sur.sh`), banc puis protocole hors sol puis sol à la maison ; **10 sous-lots, 31 h d'agent dont 2 h de relecture adverse Fable avant tout roulage** ; A0-1 à A0-6 (22,5 h) faisables avant la livraison. **Lidar COMMANDÉ par David : SLAMTEC RPLIDAR C1** (UART 3,3 V à 460 800 bauds, 5 V, 800 mA au démarrage, 8-12 Hz, 0,72°, 0,05-12 m, 40 000 lux annoncés — fiche lue le 18/11), **livraison estimée fin novembre - début décembre** ; pilote à compiler depuis les sources (`sllidar_ros2` : le binaire Jazzy `rplidar_ros` 2.1.0 ne porte pas le C1). **3 questions pour David (spec §13), RÉPONDUES le 18/11** : face avant (25 cm caisse par défaut, 45 cm porte en repli), essai Nav2 sauté, A0-2/A0-3 lancés en parallèle d'O0-O1. ⚠️ Incohérence relevée : `hardware/overview.md` § lidar et la ligne « Détection d'obstacle » plus bas disent « arc avant suffisant, 360° inutile » ; la décision du 02/11 (arrêt sur 360°) prime, correction au sous-lot A0-7 | chemin roues touché en A0 = exception nommée à « intouché avant L4 », sim + protocole caméra étendu ; robot en pièces ; 15/29 séquences à piste roues → enveloppe sur TOUTES les entrées autonomes ; chiffres de timing = réglages de départ, aucun sourcé |
| **UI télécommande sans X11 (remplace tkinter)** | ⤴ **ABSORBÉ le 01/11 dans « Architecture globale »** (on ne tranche pas l'UI avant l'architecture). PROPOSÉ le 01/11, **rien d'acté ni de codé**. Revue du code tkinter de `dadou_control_ros` : les entrées (gamepad, gants, sliders) sont lues dans les `after()` Tk et la boucle Tk est pilotée par un timer ROS 10 Hz → **les roues dépendent de l'écran** (un `sleep`/chargement GUI fige la conduite ; deadman 400 ms rattrape). Architecture proposée, tout sur le Pi télécommande : `controller_inputs_node` headless (RP2040, gamepad, gants, sliders → ROS) + `controller_core` Python pur (menus/playlist/MODE, menu inerte si homme-mort tenu) + afficheurs : HDMI/DSI **tactile** en pygame SDL2 kmsdrm sans X11, LCD SPI 2,4" (boutons), vue web plus tard. **Objectif ajouté le 01/11 : afficher la télécommande dans la page scène** (`didier_web/static/scene.html`) → frontière headless/GUI = **topics ROS** : le cœur publie `remote/ui_state` (JSON du menu, latché) et écoute `remote/ui_action` ; écran du Pi et panneau web sont deux afficheurs du même état, le web_bridge n'ajoute que ces 2 topics à sa whitelist ; en sim le cœur tourne dans le conteneur sim (menu testable sans matériel). **Règle : une action d'origine web ne touche jamais les roues via le menu** (MODE, vitesse route) — roues web = `cmd_vel_web` prio 50 uniquement. Web SUR l'écran du Pi écarté (cage + Chromium plus lourd que X11+Tk). **Précisé le 01/11 : la Pi Zero 2 W est pour un DEUXIÈME GANT** (petit écran discret, moins d'info), le Pi 4 reste la télécommande principale → un cœur par appareil, espaces de noms séparés (`remote/…`, `glove2/…`) ; « moins d'info » = filtrage dans l'afficheur, pas dans le cœur. **Afficheur : essai comparatif pygame (SDL2 kmsdrm) vs WPE WebKit `cog` (navigateur DRM sans X11) décidé** — critères : RAM mesurée et réactivité du toucher sur la vraie carte ; si `cog` tient sur la Zero 2 W il gagne (une seule interface HTML pour le Pi et la page scène) | **Mesure RAM FAITE le 01/11** sur `control` (Pi 4, Pi OS trixie, 192.168.1.25, alias `c`) : conteneur télécommande **113 Mo PSS** (controller_node 99 Mo RSS avec tkinter) ; dockerd+containerd ~150 Mo RSS ; bureau labwc+Xwayland+panneau+portails **~490 Mo RSS** (tkinter s'affiche via Xwayland, pas de X11 pur) ; total 552/3795 Mo. ⚠️ `docker stats` affiche 0 o : comptabilité mémoire cgroup coupée sur le noyau Pi → sommer le PSS des PID de `docker top`. **Zero 2 W du gant installée le 01/11** (hôte `gr`, 192.168.1.123, Pi OS Lite trixie 64 bits) : **415 Mo visibles, 144 Mo utilisés au repos** (l'estimation de 80 Mo était fausse). Verdict : bureau IMPOSSIBLE ; sans bureau AVEC Docker ≈ 407/415 Mo (à la limite, sans marge) ; sans Docker ≈ 257 Mo → **Docker sur le gant penche vers NON**, à confirmer en mesurant le vrai node du gant. Schémas du plan : [`architecture-ui-telecommande.html`](architecture-ui-telecommande.html). Suite : lot 1 = extraction du node d'entrées | lot 1 = **chemin roues** → sim puis protocole caméra ; gant Zero 2 W : 512 Mo pour Docker+ROS 2 non mesuré, **Wi-Fi 2,4 GHz seul** (salle pleine = bande saturée, à tester en salle), 1 seul USB OTG (hub) ; pygame kmsdrm DANS Docker non vérifié |
| **Danse en cadence (chanson + gestes à la con)** | **26/12 : quatre numéros écrits** ([`etudes/etude-choregraphies-musicales.md`](etudes/etude-choregraphies-musicales.md)), à trier par David ; le code vient après la séance des bugs refaits. ÉTUDE ÉCRITE le 01/10 — [`etude-danse.md`](etude-danse.md), **rien d'acté**. Verdict : faisable, le lecteur de séquences fait déjà 80 % du travail ; ce qui manque = grille de beats précalculée (librosa : 3 chansons du corpus mesurées, 96-161 BPM, écart-type inter-beat 16-25 ms), écriture des figures **en temps musicaux** + compilateur vers le JSON existant (zéro changement embarqué), et **deux retards à mesurer** (démarrage du son — `playsound` dans un `Process`, aucun horodatage — et parcours des servos). ⚠️ Bras ASME annoncés **1 s/60° à 12 V** : le tempo se joue au cou, aux yeux et au visage, les bras marquent la mesure | **D0** outillage PC (`extract_beats.py`, `compile_dance.py`, tests à valeurs gravées, WAV) puis **D1** première danse en sim avec banc de calage automatique (`check-dance-timing.py`, vrai code) — les deux **sans le robot** | D2 (mesure du retard son, gigue, tension rail servo) ⟸ dégel du Pi 4 ; D4 déambulation ⟸ test scénique (1) ; ⚠️ **le cas visé est « danser EN SUIVANT »** (précisé par David le soir même, étude §7 bis) : le mux ne superpose pas, la cadence des roues se compose DANS `follow_control` (modulation bornée ≤ suivi, freeze sur le temps fort), l'odométrie calibre le retard roues mais ne résout que la MESURE (80-300 ms/impulsion), pas le temps → hérite de TOUS les verrous du suivi au sol ; une piste `wheels` de séquence ne sert qu'aux danses à l'arrêt |
| **Visage (dessin, animation, lumière)** | ÉTUDE ÉCRITE le 22/11 — [`etude-visage.md`](etudes/etude-visage.md), **§8 TRANCHÉ par David le 22/11** (pupille mobile, cyan, fin du visage jaune, feu vert V0 bis/V1) ; **lot V1-images FAIT le 22/11** : 13 expressions redessinées dans les données (noms gardés, 4 nouvelles), bouche pleine largeur ; **rejoué en sim (13 OK) et DÉPLOYÉ sur le Pi du robot le 22/11** (écart vert, `default` chargé sans erreur ; visuel sur les LED à faire par David). **Glitchs et micro-bugs : étude §11 proposée le 22/11** (11 effets en calque, tension, annonce des bugs joués, règle des 3 flashs) ; **décidé le 22/11** : calme un peu plus prononcé (1 micro-bug / 8-12 s), pas de lapsus, vraies pannes en glitch avec une **marque réservée visible de partout** (6 coins ambre du visage + tout le ruban du corps en « toc-toc… pause ») — David bouge, pas de LED fixe (§11.7). Verdict : le dessin « néon » est bon, ce qui manque c'est la vie et la cohérence (rien ne se combine, 2 expressions sur 27 clignent, bouche en boucle de 800 ms, et la conversation renvoie sur l'ancien visage jaune après chaque réplique). Proposé : visage **paramétrique** à calques (une expression = dix nombres), vie au repos, état « écoute », charte à une couleur. Matériel plus fin écarté pour février. Découvertes de la relecture : un affichage du ruban bloque ~31 ms et le corps l'anime déjà ~10 fois/s ; **les LED sont sur le 5 V du Pi des roues** **27/11 — tout cohérent (§12)** : règle des trois mondes (lui, sa machine, sa quête) validée par David ; 59 expressions au dessin v2 (18 anciennes migrées sous leur nom, 28 nouvelles : symboles de BD, pictos machine et quête, ✓/✗), corps cyan et toujours en mouvement (12 animations) ; branche `visage-coherent` (PR #52) ; le corps suit l'émotion (champ `corps`, §12.6) ; rejeu sim 75/75 ; **déployé sur le Pi du robot le 28/11** (par le VPN, MTU 1280), lien vérifié dans le LOGICIEL du Pi (journal : visage « joie » → corps « joie » en 0,1 s) ; le Pi n'est branché à aucune LED en ce moment (robot en pièces) : **rien n'a été vu sur des LED**. | **V0 bis** : cadence réelle du ruban sur le Pi (avant toute spec), puis V1 (spec + rendu en sim) ; **V0** : mesure de jour | ⚠️ V0 monte la luminosité sur le rail du Pi 4 de contrôle : **roues neutralisées**, paliers et `get_throttled` (protocole §7) |
| **Banc témoin (démo + vérif sur matériel réel)** | ANALYSE ÉCRITE le 07/11 — [`etude-banc-temoin.md`](etudes/etude-banc-temoin.md), **rien d'acté**. Question de David : mini-robot pas cher pour la démo, ou carte I²C pour la CI ? Verdict : mini-robot roulant REPORTÉ à l'arrivée du lidar (aucun Pi libre, rien ne se transfère à Didier) ; carte I²C « décorative » non ; **banc témoin** oui = Pi du robot (prêté pendant la refonte) + PCA9685 de rechange + matrice WS2812 + 74AHCT125, AUCUN moteur, tout du stock, zéro achat ; test phare = deadman roues mesuré sur le vrai PWM | décision de David ; si oui : B0 câblage (David ~1 h) → B1 `banc-temoin.sh` (Opus, après lot F) → B2 Pico témoin | ne remplace PAS le protocole caméra roues hors sol ; jamais de driver ni moteur sur le banc |
| **Répétition simulée (rue + bugs + casque)** | ÉTUDE ÉCRITE le 07/10 — [`etude-repetition-simulee.md`](etude-repetition-simulee.md), **rien d'acté**. Demande de David : s'entraîner dans une ville simulée où Didier le suit, où les bugs tombent et où commence « la mauvaise foi », au casque Bluetooth. Verdict : les deux tiers existent (banc PC du 13/09 = vrai `chat_node` + vrai `person_tracker` + casque BT via PipeWire, corps Gazebo) ; manquent **une rue** (`stage.sdf` est un plancher nu), **un David virtuel vu par la vraie perception** (le tracker ne lit que `/dev/video0` → param `camera_topic`), **un régisseur de pannes** sim-only à deux canaux (technique : kill/drop/delay/bruit à l'EXTÉRIEUR du code de prod ; joué : instruction persona) dont David ignore le tirage, et le **persona mauvaise foi**. C'est le verrou de sortie de la phase C d'`etude-interaction.md` (« une déambulation se joue de bout en bout en sim avec David »). ⚠️ La sim entraîne le DUO et le réflexe « panne = jeu », pas le triangle avec de vrais passants (un passant LLM serait complaisant : 54 % des saluts de robot restent sans réponse en vrai) **VARIANTE RETENUE le 07/10 (§12)** : Didier **chemine seul** dans la rue (suiveur d'itinéraire sim-only sur le créneau prio 20 du mux, suivi de personne OFF), la perception regarde la **webcam réelle** (David devant l'écran), points d'intérêt → événements → instruction de jeu. R0/avatar passent en OPTION. **R1 CODE FAIT le 07/10** (`didier_rehearsal` + `rue.sdf` + vérité terrain gz, 30 tests gravés) ; **vérifié en sim** : trajet complet 0 → 59,6 m en 150 s, 9 POI enter/exit dans l'ordre, `finished` ; **protocole `validate-rehearsal-route.sh` : 6/6 le 2026-10-08** (départ 8,2 m en 20 s, télécommande prio 100 écrase, POI enter/exit, arrivée x = 59,5, « finished », zéro franc < 700 ms après `route off`) ; ⚠️ découverte : `/odom` DiffDrive ne voit pas une téléportation → le cheminement lit `/ground_truth/odom`. **profil fader télécommande FAIT le 08/10** (`dadou_control_ros` : `SLIDERS_PROFILE=repetition`, 13 tests gravés) → **R1 CLOS**. **R2 canal technique FAIT le 07-08/10** : régisseur (`director`, scénario YAML validé + graine → timeline déterministe, exclusion par cible, abort), relais de pannes sur `cmd_vel_follow` (drop/delay/freeze/zero, **chien de garde** : régisseur muet > 1 s → passant), pause/kill en liste blanche (jamais la chaîne de sécurité), `kill` de route_driver = respawn 5 s + `route on` (le reboot-prétexte), journal JSONL (`robot/diagnostic/journal.py`, format boîte noire) ; **V-R2 8/8** (chien de garde vérifié en gelant le régisseur pendant un `zero` : Didier repart < 2,5 s). 60 tests gravés R1+R2. **Revue adversariale FAITE le 08/10** : 4 invariants faux corrigés le jour même (relance après kill conditionnée à l'état route + à l'ordre de David, gardien SIGCONT détaché pour les pauses, durée max dans le relais, t_wall strict au journal) + garde-fou `ROS_DOMAIN_ID=43` dans les 3 nodes (refus vérifié en conteneur) + 9 trous de mutation fermés ; **V-R2 rejoué 8/8 après corrections**. **Démo du 08/10** (séance complète regardée en direct par David dans la fenêtre Gazebo, `docs/pictures/repetition-simulee/`) : a révélé un **vrai défaut** — la relance après reboot reposait sur un `route on` unique, perdu pendant la découverte DDS → corrigé en **boucle fermée** (état latché `route_state` publié par route_driver, ré-essai 1 s, `route_reenable` journalisé seulement à la confirmation ; vu en sim : 2 messages perdus, le 3e passe, Didier finit la rue). Outils de débrief embryonnaires : `conf/scripts/rehearsal/` (capture caméra + trajectoire, carte de séance). **R3 « Chantiers » FAIT le 14/10** (monde Nefs → Titan grise, 20 bugs + 30 lubies, persona mauvaisefoi, page scène `/scene`, V-R3 technique — détail §Répétition simulée ci-dessous). **I1 « mouvement à la voix » CODE FAIT le 22/10** (§13.11 : clé `marche` go/stop → `rehearsal/chat_move` → régisseur seul, par `route`/`route_speed`, jamais contre un `off` de David — cause latchée `route_state_cause` publiée par route_driver ; revue adversariale corrigée le 22/10 ; tests gravés + mutations dans les deux dépôts) — **à vérifier en sim**. **Corps qui suit la conversation (31/10-01/11, `spec-aller-voir.md`)** : M1 « aller voir » (manœuvre bornée), M2 gestes chiffrés (regarder tête PROD, tourner/avancer sim), **M3 « faire le tour de X » (01/11 : orbite sur la géométrie de collision SDF, 13 POI avec tour, vérifié en sim : tour complet des poubelles 14,9 m)**, **M4 tâche en cours (01/11 : une demande humaine enchaîne ses gestes d'elle-même jusqu'à « c'est fini » ; vérifié en sim)**. Bouche = GPT-6.1 Sol à l'essai (banc des modèles : `etude-niveaux-reflexion.md` §11). Reste : suites de gestes plus riches, image jointe à la bouche, prompt (vieux bloc GPT photo/nom). Suite = **V-R3 séance** avec David (+ vérif I1), puis I0, vitesse au **fader du boîtier déjà en stock** (profil « répétition » de la télécommande) + **vraie télécommande en `ROS_DOMAIN_ID=43` [DÉCIDÉ 07/10]** — ⚠️ avant le retour du robot : bandeau SIM/RÉEL sur la GUI de la télécommande, bascule explicite (une télécommande oubliée en 42 atteindrait le vrai Didier), R2 régisseur technique, R3 personnage (dépend d'I0), R4 enregistrement/débrief, R5 passant (optionnel) | **aucun côté robot** — tout se fait pendant le gel du Pi 4, domaine 43, zéro code de pannes dans le bringup. arbitrages §8 (2 tranchés le 07/10) ; voix §10 sans re-trancher V0 ; **§11 architecture + tests** : carte prod/sim-only (`robot_health` latché, presets voix, persona, journal = boîte noire → PROD ; `didier_rehearsal` autonome → SIM-ONLY, test anti-fuite), tests à valeurs gravées + mutation, vérifs V-R0…R3 rejouables |
| **Standards de la robotique (ROS toujours le bon choix ?)** | **DÉCIDÉ le 11/11** — [`etude-standards-robotique.md`](etudes/etude-standards-robotique.md) §0 : recommandations acceptées par David. ROS + Jazzy confirmés (fin de support mai 2029) ; `ros2_control` écarté pour les roues (**l'étape 5 devient « contrat `odom`/TF + briques Nav2 choisies »**) ; Nav2 par morceaux. **FAIT le 11/11 : CI à la racine** (`.github/workflows/tests.yml`, six suites ; sept depuis A0-3, 19/11) et règle « physique = typé » dans `theatre_contrats`. **Lyrical + Zenoh : banc d'essai réversible, après L5 ET la refonte électrique** | analyse de risques d'une page (séance avec David) ; puis, à leur lot : boîte noire `rosbag2` MCAP, essai du moniteur de collision Nav2 (A0), actions ROS pour les déplacements (A2) | **pas d'assurance à ce jour** : responsabilité civile couvrant le robot = préalable à la première sortie publique roues actives |
| **Refonte de la page scène (`/scene`)** | ✅ **FAITE le 12/11** (S1 → S5, spec Fable [`spec-refonte-page-scene.md`](spec-refonte-page-scene.md), code Opus) — demande de David : la page était illisible (2 000 px de haut, 16 pastilles sans hiérarchie, STOP noyé). Désormais un poste de jeu sans défilement : « Préparer » (rail) / vues + Jeu / conversation ; vue principale au choix (clic sur une vignette, mémorisé) ; ON/OFF segmentés sur l'état réel ; STOP rouge à place fixe (collé en bas sur téléphone) ; erreurs en compteur dans le bandeau ; styles dans `scene.css`, régie inchangée. Vérifié en sim : 1600×1000, 1280×800, 1024×768 sans défilement, téléphone 390×844, main prise (route ON/OFF suivie par le segment), console sans erreur. Captures `docs/pictures/page-scene/` | **David joue une séance avec** et dit ce qui gêne encore ; la console de régie (`/`) attend le même traitement (autre lot, rien de décidé) | **aucun** — statique du pont web |
| Pistes en veille | — | voir §Pistes en veille | — |

## ASME en 24 V — réglages à refaire sur le robot

Constat du 08/11 (David, au banc) : un ASME-MR tourne en 24 V et devient nettement plus
dynamique. La notice donne environ deux fois la vitesse du 12 V (0,5 s/60° au lieu de 1 s), pour
plus de 300 kg·cm. Tous les réglages faits en 12 V sont donc à reprendre, dans cet ordre :

1. **Molettes de la carte de chaque ASME** (bras gauche, bras droit, cou) : vitesse au plus bas
   avant la première mise sous 24 V, puis remontée par petits pas. La plage d'angle se règle
   ensuite pour ne jamais atteindre une butée mécanique. La troisième molette n'est pas
   identifiée : photo de la carte à faire, ne pas y toucher d'ici là.
2. **`RAMP_SPEED`** (`robot/actions/servo.py`, aujourd'hui 160, calé en 12 V) : c'est désormais
   une limite de sécurité, pas un simple confort. À reprendre bras par bras, roues hors sol.
3. **Regard du cou** (amorti 0,15 / 1,5, validé en réel le 12/07 en 12 V) : à revalider, le cou
   répondant plus vite il peut osciller.
4. **Positions extrêmes des séquences** : rejouer les animations à vitesse réduite et vérifier
   qu'aucun geste ne cogne la structure ou le tambour de la bouche.

Conditions : bras libres de leur course, mains hors du chemin, une personne à la coupure. Les
ASME passent sur la barre 24 V moteurs, après le relais : l'arrêt d'urgence les coupe enfin.
Fil rouge du connecteur 3 points toujours en l'air (sortie 5 V).


## 0. Conversation — protocole physique chat_node V2

Le code est COMPLET et commité (nuit du 10 au 11/07 : ~15 commits sur les
3 dépôts, validé en sim — bras+yeux bougent sur l'animation « parle », vu par
David dans Gazebo). Côté vision : chat_node (`chat_enabled:=true`, défaut
false), pipeline VAD→whisper→OpenRouter→piper→mixette, didascalies/émotions →
topics face+animation. Côté robot : fix MODE (dadou_utils_ros 5aefdf1 — le
mode random servo était mort depuis sept. 2025), expression « parle »,
séquence didier/parle.json.

### Banc PC mis en place le 2026-09-13 (Didier immobilisé, en attendant les SD-50B-5 — commande livrée en C-24, à refaire)

Perception + conversation avec le VRAI code du Pi 5 sur le PC (webcam +
Scarlett, conteneur vision x86 : `dadou_vision_ros/conf/docker/x86/`, le
Dockerfile-arm réutilisé tel quel), corps = Didier de Gazebo (domaine 43),
aperçu web du visage LED sur :8766 (nouveau `face_sim_node`, FACE=true —
les didascalies deviennent enfin visibles en sim). Mode d'emploi complet :
`docs/operations.md` §Banc PC. **Ce banc ne remplace PAS le protocole
physique** (seuils audio absolus, propres à chaque machine) : il sert à
travailler contenu et comportement (personas, didascalies, suivi) pendant
l'immobilisation. Découverte au passage : le build compose x86 de vision
casse sur le symlink `dadou_utils_ros` (« too many links ») → script
`build-x86.sh` (tar -h déréférencé), le Pi n'est pas concerné (rsync
matérialise le dossier).

### ⚠️ VERROU ÉLECTRIQUE découvert le 30/08 — le ronflement vient de l'alim du Pi 5

Constaté par David (« il y a un souffle super fort »), mesuré dans la foulée avec
le code de prod, et **tranché par David en trente secondes** : Pi 5 basculé sur
**batterie** → le bruit disparaît. C'était le test 2 que
`hardware/overview.md` §Audio chain noise prescrivait ; il est **positif**.

Ce n'était d'ailleurs pas un souffle mais un **ronflement secteur** : raie
dominante à **150 Hz** (3ᵉ harmonique du 50 Hz), rapport aigus/graves 0,04.

Pourquoi ça bloque le chantier, et pas seulement pour le confort :
plancher à **−21,5 dBFS** avec l'entrée qui **écrête**, alors qu'un humain à 3 m
mesure −32,4 → **la personne venue parler est 11 dB SOUS le bruit**. Whisper n'a
rien à transcrire, le seuil de la VAD (calibré UNE fois au démarrage) s'accroche
au ronflement, et le gate du 30/08 bloquerait 100 % des trames. **Le gate n'est
pas en cause : c'est l'état électrique.**

⚠️ **Piège de méthode payé au passage : couper n'est pas débrancher.** Mettre la
sortie du Pi en sourdine dans ALSA n'a retiré que **4,5 dB** — ce qui innocentait
presque le Pi, à tort. Une sourdine coupe le *signal* ; elle laisse la **masse**
passer par le blindage du câble, et c'est là que tout se joue.

**Suite** : Pi 5 sur la batterie du robot (DC-DC 5 V/5 A, il veut 27 W) — c'est
de toute façon l'état d'exploitation d'un robot mobile ; transformateur
d'isolement 1:1 pour les séances d'établi qui restent sur secteur ; et **jamais**
supprimer la terre de l'ampli pour tuer le ronflement. Détail, chiffres et
étage de gain à corriger ensuite : `hardware/overview.md` §Audio chain noise.

### 30/08, 23h25 — PREMIÈRE exécution du gate sur matériel : écourtée par l'alim

Déploiement complet fait (rsync Ansible groupe `vision`, sentinelle
`vision/CHANGE`, rebuild colcon vérifié pièce par pièce dans l'install space),
`chat_node` lancé à la main, ampli au niveau de jeu. **Le gate tourne.**

Ce qu'on a appris, et qui est acquis :

- **il fonctionne et il est LISIBLE** — les transitions journalisées donnent
  niveau, crête et cause à chaque bascule. L'exigence d'observabilité du §10.7
  a payé dès la première minute : sans elle, ce test ne disait rien ;
- il bloque sur la cause `niveau`, avec des valeurs **2963 à 4067** pour un
  seuil à 2800 : il *frôle*, il ne dépasse pas franchement ;
- les crêtes (8 000 à 16 000) restent **loin** de l'écrêtage (32 000) : la sono
  ne sature pas, contrairement à l'état sur secteur ;
- les tours finissent en `STT inexploitable : ''`.

⚠️ **INCONCLUSIF sur la seule question qui comptait**, et il faut le dire :
impossible de trancher entre « le gate bloque la voix de David » (le prix
documenté du seuil, §10.4) et « le plancher ampli allumé est trop haut ». La
mesure de silence qui aurait départagé les deux n'a pas pu être prise — **le
Pi 5 s'est éteint avant**.

### ⚠️ Les deux contraintes d'alimentation se CONTREDISENT — c'est ça, le vrai verrou

- **sur secteur** : ronflement à −21,5 dBFS, entrée qui écrête → le micro est
  inutilisable, la conversation est impossible ;
- **sur la batterie utilisée le 30/08** : ronflement réglé (−45,8 dBFS, 24 dB
  gagnés), mais le Pi 5 **tombe sous la charge** whisper + piper. Le drapeau
  `throttled=0x50000` (sous-tension déjà survenue) avait été relevé **avant**
  le test : l'avertissement était là, la chute l'a confirmé.

Il faut donc une source qui satisfasse les deux à la fois : **27 W tenus en
charge ET aucune référence secteur**. Deux pistes, dans cet ordre —
**DC-DC 5 V/5 A depuis la batterie du robot** (c'est l'état d'exploitation
normal d'un robot mobile, et ça règle le sujet définitivement), ou à défaut une
**batterie USB-C PD annoncée ≥ 30 W** pour les essais d'établi.

⚠️ Corollaire de méthode : **toute mesure audio doit être refaite dans l'état
d'alimentation définitif.** Les seuils du gate sont absolus ; ils ne veulent
rien dire tant que la source d'alimentation bouge.

**À faire sur le vrai matériel** : rebuild image ARM vision (voix piper +
whisper préchargés), Pi 5 avec ALIM 27 W (crash constaté sur USB-C PC),
sentinelles robot/change + vision/CHANGE, dérouler une conversation complète
au casque, vérifier gestes/bouche/arrêts propres (caméra à l'appui). Vérifier
aussi le gate d'arbitrage en conversation réelle (voir chantier gaze).

## 1. Test scénique en conditions réelles

Roues AU SOL, télécommande physique en main (boutons, slider, gants), une
séquence de spectacle complète — **première fois que le mode cmd_vel roule au
sol**. Vérifier aussi le sens de rotation gauche/droite (le protocole roues
hors sol ne l'a validé qu'en marche avant symétrique).

C'est le verrou de : roues web au réel (chantier web), suivi de personne au
réel.

### À TESTER — les deux boutons ajoutés le 2026-09-14

Code écrit et testé au banc (`designate` côté vision, `follow` côté
télécommande). **Rien n'a jamais été pressé sur le vrai gant.** Trois étages,
dans cet ordre — le premier ne touche aucun actionneur et peut se faire dès le
retour du robot.

**Étage 1 — « c'est moi » (IHR), roues à l'arrêt, zéro risque**

1. **La trame passe-t-elle ?** `ros2 topic echo designate` pendant que David
   appuie. ⚠️ C'est LE point à vérifier en premier : `PUBLISHER_LIST` est un
   filtre **silencieux** — un bouton mal câblé ne fait rien, sans erreur.
   Vérifier aussi que le gant physique envoie bien la touche `m` (IHR).
2. **IHR ne fait rien d'autre.** Le libellé "Inclino" était mort, mais
   c'est à confirmer sur le gant 9DOF réel : aucun effet parasite à l'appui.
3. **Le cas qui motive tout** : quelqu'un se met **plus près** que David.
   Sans appui, Didier doit regarder l'intrus (comportement actuel) ; David
   appuie, le regard passe sur lui **et y reste**. C'est la contre-preuve.
4. **Sortie et retour au même endroit** → ré-acquisition sans rien toucher.
5. **Retour par un autre côté** → PAS de ré-acquisition (regard au centre),
   David ré-appuie. C'est le comportement voulu, pas une panne.
6. **Pendant une séquence d'animation** : l'arbitrage doit toujours primer
   (le gaze se tait), l'appui ne doit pas le contourner.
7. **« Regard libre » (MODE, gamepad)** : relâche la désignation, Didier
   revient au regard libre (la personne la plus proche). ⚠️ **Ergonomie à
   arbitrer** : on arme au GANT et on relâche à la MANETTE, faute de second
   bouton libre sur le gant. À juger en jeu — si c'est bancal, il faudra
   libérer une touche du gant en déplaçant une autre fonction.

**Étage 2 — « suis-moi » (START/SELECT), roues HORS SOL, protocole caméra**

8. START → le suivi s'active (log `follow ON`) ; SELECT → **arrêt franc**,
   quel que soit l'état précédent. Tester SELECT alors que le suivi est déjà
   off (doit être inoffensif).
9. **`direction_sign` du suiveur** : jamais tranché en réel — même dette que
   le gaze avant le 12/07. David à droite ⇒ le robot doit tourner **vers** lui.
10. La télécommande écrase le suivi en plein mouvement (priorité 100 > 20),
    et le suivi ne reprend qu'au relâchement.
11. Kill de la chaîne en plein suivi → arrêt local (deadman 400 ms).

**Étage 3 — au sol, avec le reste de cette section**

12. Suivi réel, David marchant, **personne d'autre dans la pièce**.
13. **Le mode dangereux de [`etude-suivi-personne.md`](etude-suivi-personne.md)
    §3** : un complice masque les jambes de David. Aujourd'hui Didier doit
    **avancer** (c'est le défaut à constater, roues hors sol d'abord). C'est la
    mesure qui justifiera le correctif S0.

## Odométrie des roues

Plan : [`etude-odometrie.md`](etude-odometrie.md) (décidé 2026-07-14 — ne pas
re-trancher §3 à §6 ; inconnues §7).

**Le trou** : les roues n'ont AUCUN retour de rotation. Le moteur est un MY1016Z
**à balais** (la fiche matériel disait « brushless » — faux, corrigé le 14/07),
donc pas de capteurs Hall à dériver, et le SmartDrive40 n'expose aucune sortie
tachy. Conséquence : `/cmd_vel` est en **boucle ouverte** (des m/s qui sont du
PWM déguisé), et il n'y a pas de TF `odom` → `base_link`. C'est le verrou de
`ros2_control` ET de nav2. Ni le lidar ni la caméra ne le comblent.

**La solution retenue** : roue phonique lue par la FACE avec deux capteurs
inductifs `LJ12A3-4-Z/BX` (M12, NPN, 12 V) par roue → quadrature → PC817 → Pico
(PIO) → **USB** → nœud ROS.

⚠️ **Renversé le 20/08 (David)** : la carte va **en bas, près des roues**, et c'est
le câble **USB** qui remonte au Pi. Le §6 plaçait la carte côté Pi avec un lien
UART, pour ne pas faire porter la distance à un fil logique 3,3 V nu — juste, mais
l'USB est une paire différentielle blindée, bien plus robuste que ce fil, et on
raccourcit en prime les câbles capteurs. Le Nano (stock de David) a été écarté pour
UNE raison : les clones CH340 n'ont pas de numéro de série, donc pas de règle udev
stable. Conditions gravées : **bridage du câble USB à moins de 5 cm de la prise**,
**boîte imprimée fermée**, **les 4 PC817 restent**. Inconnue : 12 V dispo en bas ?

**Firmware ÉCRIT et testé le 20/08** : `firmware/pico_odometry/` (MicroPython).
Coupure de conception : `odom_protocol.py` (décodage quadrature + CRC + trames)
tourne à l'identique sur le Pico, dans le futur nœud ROS et dans **35 tests hôte** ;
`main.py` ne garde que le PIO. Écrire le décodeur en C aurait imposé de l'écrire
deux fois — le moyen canonique d'inverser un signe sans le voir.

**Fixation du disque — la COIFFE, confirmée le 17/08 au soir.** Une variante
« sandwich boulonné sur la couronne » a été explorée les 16 et 17/08 puis RANGÉE
(`../plans/odometrie/variante-sandwich-couronne/`, avec son NOTE.md) : le cercle des vis
mesuré à Ø 77 mettait la visserie trop près des cibles, on tombait à 8 cibles / 24,5 mm/front,
sous le seuil de 22 que l'étude §7 juge inasservissable. La coiffe donne 19,6 et elle est
déjà imprimée. **Le détour n'a pas été perdu** : il a produit 4 cotes MESURÉES qui renforcent
la coiffe — couronne 6 mm, chaîne 16 mm hors-tout (donc débord réel **5 mm**, contre 6
supposés « optimistes »), et surtout **obstacle carter à ~66 mm et non 63** (disque Ø 113
présenté : **≥ 10 mm d'air** relevés contre 6,5 au modèle). Les deux hypothèses les plus
inquiétantes du chantier étaient donc **pessimistes**.
⚠️ **Et une erreur trouvée au passage, qui vaut pour la coiffe aussi — la quadrature.** Toute
la doc prescrivait « capteur B réglé 7 mm plus bas que A » : FAUX, les capteurs étant
diamétralement opposés, ça donne un déphasage **rigoureusement nul** (les deux LED basculent
ensemble, plus de sens de rotation, et rien ne casse). Il faut les décaler **du même côté** de
l'axe, de `R·sin(pas/8)` chacun = **3,45 mm**. Corrigé dans `patte-capteur.scad`.

*(Le détail de la variante sandwich — pourquoi elle était séduisante, pourquoi elle
a échoué, et comment la réveiller — est dans son `NOTE.md`. Ne pas le recopier ici.)*

**16/08 — le disque Ø 155 CONTREDIT PAR LE RÉEL, redimensionné Ø 113.** Le premier jeu
imprimé (gabarit → jupe → disque, PETG) butait sur le **carter du réducteur** — jamais
mesuré — et la chaîne traverse son plan (photos de la collision :
`../plans/odometrie/photos/`). Cote relevée : axe → obstacle = **63 mm** (`OBSTACLE_R`).
Recalé le jour même : **10 cibles à R = 44, Ø 113 × 12, 19,6 mm/front** (M8/clé de 13
conservé : cible ≥ 3×Sn = 12 mm), garde-fou 5b désormais purement radial, et **empreinte
hexa des deux côtés** (tête indexée = cibles au même profil, serrage sans clé à tenir).
Le gabarit a rendu son verdict au passage : `JEU_HEX` 0.4 trop libre → **0.25**, à
revalider par le gabarit avant tout disque. Tout est régénéré, asserts verts.

**16/08 soir — fixation capteurs en v4 (montage de David, qui a retoqué mes v3.x
deux fois avec raison)** : **4 pattes identiques** (2/roue) vissées sous la caisse,
un capteur **de chaque côté du palier, à hauteur d'axe** — là il y a 30 mm de place,
donc **montage classique, un écrou M12 de chaque côté du voile** (les v3.x à 6 H
reposaient sur une erreur de signe : l'axe est 30 mm SOUS la caisse). On ne touche
plus aux boulons du palier, **la tôle pliée et son plan papier restent SANS OBJET**.
⚠️ La **quadrature est un réglage vertical** : capteur B 7 mm plus bas que A (un
quart de pas), calé aux LED — lumière verticale ±8 mm prévue pour. Détail : étude
§3 ter, rendus dans le dépôt plans (odometrie/rendus/).

**16/08 soir aussi — les capteurs LJ12A3 SONT ARRIVÉS** (photo : 2 écrous +
rondelle livrés avec) → **l'étape 1 (banc d'établi) est débloquée**. Et la
**couronne est déposée** : au réglet ~130-135 mm hors-tout, l'étude disait
« Ø 110 mesuré » → à re-mesurer posée à plat (gardes chaîne à recaler ; le disque
Ø 113 n'est pas concerné, son plafond est l'obstacle mesuré à 63 mm).

**Pièces dessinées** (`../plans/odometrie/`, dépôt plans) : roue phonique `disque-phonique.scad`
(coiffe, porte-cibles PETG + **10** têtes de vis M8 en acier ZINGUÉ — l'inductif ne voit que le
métal, et surtout PAS l'inox), pattes capteurs sous caisse (v4), et le banc d'établi. Géométrie
sous `assert()` : une cote fausse refuse de compiler.

~~Plan papier 1:1 du support tôle — fait le 15/08~~ — **SANS OBJET depuis la v3** (plus de
tôle). L'outillage reste dans le dépôt plans pour mémoire : `plan-decoupe-metal.py` savait
sortir une A4 1:1 auto-vérifiée, la méthode resservira si une pièce métal revient.

**Prochaine action — étape 1, sans robot, zéro risque** : commander les capteurs
(~15 €, cf. §9 — ⚠️ variante **NPN**, jamais PNP), imprimer le banc, passer la
réglette à la main devant les deux capteurs. Ça valide détection, entrefer, logique
inversée, quadrature et **le sens** (aller-retour), et tout le firmware Pico + le
nœud ROS se déboguent là.

**En parallèle, les mesures au pied à coulisse** (§7). Les six cotes bloquantes ont été
levées le 14/07 (dont la garde axe → châssis, 30 mm, qui plafonnait le rayon du disque).
Il reste **trois cotes de palier** — `D_BOULON`, `PAL_ENTRAXE`, `PAL_AXE_SEM` — qui ne
bloquent que la **tôle** : `D_BOULON` place les trous, et fausse de 3 mm elle rend la pièce
bonne à jeter. Le gabarit papier est fait pour ça : on le présente sur le robot avant de
toucher au métal.

Puis : étape 2 carte à trous au brochage définitif → étape 3 robot **roues hors
sol** + protocole caméra (on mesurera enfin la vraie vitesse pour un PWM donné,
première mesure objective du chemin roues) → étape 4 seulement, le PCB KiCad.

**Carte électronique FAITE et vérifiée** (14/07) :
`~/Nextcloud/dev/didier/pcb/kicad/wheel-odometry/` — schéma (ERC 0 violation,
netlist contrôlée), PCB placé, et **implantation stripboard vérifiée PAR
PROGRAMME**, net par net, contre la netlist. Lien vers le Pi en **UART**
(J6 : 5V/TX/RX/GND), pas USB — le micro-USB est le point faible d'une machine
qui part en tournée.

⚠️ **L'I²C est INTERDIT sur ce chantier.** `wheels_node.stop()` écrit le PWM par
le bus I²C : un esclave qui fige le bus empêcherait le robot de freiner (le
PCA9685 garderait sa dernière consigne = emballement). Raisonnement complet dans
l'étude — ne pas re-trancher.

**Verrous** : (a) les 5 cotes du §7, dont la **bloquante** — la garde axe →
châssis, qui plafonne le rayon du disque donc la résolution ; (b) **quel UART
côté Pi** : le primaire (GPIO14/15) est pris par la console et le Bluetooth, et
les GPIO libres sur la carte principale restent à vérifier.

**Aval** : `ros2_control` / `diff_drive_controller`, EKF (encodeurs + IMU pour
le yaw), nav2. Le BNO055 existe déjà dans le code (`robot/move/bno_055_extended.py`)
mais n'est appelé nulle part en prod — vérifier s'il est encore sur le robot.

## ⚠️ DANGER ACTIF — les 2 boutons du dos font l'INVERSE de ce qu'on croit (30/08)

**Découvert le 30/08 sur une remarque de David** (« j'ai deux boutons derrière, un
stop et un reset de Pi, il faudrait peut-être réaffecter les fonctions » — son
intuition était juste, la réalité est pire).

Ce que font vraiment les deux boutons (`dadou_utils_ros/utils/status.py`,
`Status.check_button` → `os.system`) :

| Bouton | GPIO | Commande réelle | Effet sur les roues |
|---|---|---|---|
| « **stop** » | `D16` (`SHUTDOWN_PIN`) | `sudo shutdown now -h` | **AUCUN — et pire** |
| « reset » | `D20` (`RESTART_PIN`) | `sudo reboot` | **AUCUN — et pire** |

`system_node` est bien lancé (`robot_app.launch.py:61-64`) : les deux boutons sont
**actifs sur le robot**. Appui maintenu 1 s (double lecture anti-rebond).

> ### ⚠️ Le bouton « stop » est un DÉCLENCHEUR D'EMBALLEMENT
> Il éteint le Pi → `wheels_node` meurt → le PCA9685 **garde sa dernière consigne**
> → **les roues continuent, et il ne reste plus aucun logiciel pour les arrêter.**
> Le bouton fait l'inverse de ce que son nom promet, et c'est le geste réflexe de
> quiconque panique. Idem pour « reset ».

**Règle d'exploitation, applicable TOUT DE SUITE, avant tout essai roues au sol
(donc avant le chantier 1)** :

- ❌ **NE JAMAIS appuyer sur « stop » ni « reset » pendant que les roues tournent.**
- ✅ Le seul arrêt réel aujourd'hui est la **coupure générale d'alimentation**.
- ✅ **Étiqueter physiquement les deux boutons** (« ARRÊT PI — PAS un arrêt d'urgence »)
  tant que la réaffectation n'est pas faite. Coût nul, supprime le piège immédiatement.

**Réaffectation proposée** (non tranchée — voir l'étude, chemin roues donc spec +
protocole caméra + revue Opus obligatoires) :

- **D16 (« stop ») → VRAI arrêt d'urgence** : coupure PWM roues immédiate **et**
  publication du verrou `e_stop` — qui est déclaré dans `twist_mux.yaml:39` et
  **n'attend qu'un publieur depuis le 11/07**. Ce bouton comblerait donc d'un coup
  le trou `e_stop` documenté, et supprimerait le piège. ⚠️ Un organe d'arrêt
  d'urgence ne doit JAMAIS être ambigu : pas d'appui court/long sur celui-là.
- **D20 (« reset ») → extinction propre du Pi sur appui LONG (3 s)** — il faut
  garder un moyen d'éteindre proprement (corruption de carte SD sinon). Le *reboot*
  disparaît : c'est le moins utile des trois, et il se fait en `ssh`.

⚠️ **Ça reste du logiciel** : si `system_node` meurt, le bouton ne répond plus. Ce
n'est donc PAS un substitut au coup-de-poing catégorie 0 de la carte main-carrier
ci-dessous — c'est une **mesure intérimaire**, qui a le mérite de transformer un
piège actif en garde-fou utile en attendant la carte.

### ✅ VÉRIFIÉ SUR LE ROBOT RÉEL le 30/08 — le diagnostic est confirmé

Fait sur Didier allumé, à la demande de David. **Le code déployé est identique au
dépôt** (`install/robot/lib/python3.12/site-packages/dadou_utils_ros/utils/status.py`) :
`SHUTDOWN_CMD = 'sudo shutdown now -h'`, `RESTART_CMD = 'sudo reboot'`,
`check_button` avec son `time.sleep(1)`. Le diagnostic ne vaut donc pas seulement
« dans le dépôt », il vaut sur la machine qui tourne.

**Câblage confirmé — la config dit vrai** (`pinctrl`, lecture des registres) :

| Bouton physique | Broche mesurée | Repos | Config |
|---|---|---|---|
| « stop » | **GPIO16** ✅ | `ip pu hi` | `robot_config.py:85` |
| « reset » | **GPIO20** ✅ | `ip pu hi` | `robot_config.py:86` |
| (LED d'état) | GPIO12 | `op`, alterne 2 Hz | `robot_config.py:87` |

Rappel vers le haut actif, l'appui tire à la masse — conforme à `Pull.UP` +
`if not button.value`.

⚠️ **Ce que la mesure a démontré, chiffres à l'appui.** Durées d'appui relevées :
**~3 s** et **~2 s** sur GPIO16, **~7 s** sur GPIO20 — toutes **au-dessus du seuil
de 1 s** de `check_button`. Autrement dit, ce seul test aurait **éteint le Pi deux
fois et l'aurait redémarré une fois** si `system_node` n'avait pas été arrêté au
préalable. Roues tournantes, chacun de ces appuis aurait produit l'emballement
décrit plus haut. Ce n'est plus une déduction : c'est mesuré.

**Recette de test SANS RISQUE, réutilisable** (l'improvisation ici coûte un Pi
éteint, voire pire) :

1. `pkill -f system_node` **dans le conteneur** → les 2 boutons deviennent inertes
   (aucun `respawn` au launch, `robot_app.launch.py:61-65`). ⚠️ `pkill -f` matche
   sa propre ligne de commande et se tue lui-même : vérifier la mort du nœud
   séparément, avec `ps aux | grep "[s]ystem_node"`.
2. Observer avec **`sudo pinctrl get 16,20`** *sur l'hôte* : Blinka attaque les
   registres en direct, la ligne n'est donc pas réclamée côté noyau et une lecture
   extérieure n'entre en conflit avec rien. (Format piégeux : `$5` porte la valeur
   pour une **entrée**, mais `$6` pour une **sortie** — un champ de plus.)
3. Relancer ensuite : `ros2 run didier_core system_node --ros-args -r __node:=system_node` (package `robot` avant L1e-3c)
   en `docker exec -d`, puis **confirmer par la LED GPIO12 qui doit ré-alterner** —
   sans quoi on croit avoir remis le nœud alors qu'il a échoué au démarrage.

### Spec de réaffectation — FERMÉE le 30/08 (choix de David)

Boutons **atteignables à la main sans se pencher** (confirmé par David) : D16 est donc
un arrêt d'urgence réellement utilisable, pas un simple garde-fou de maintenance.

| Geste | Effet |
|---|---|
| **D16, appui court** | **ARRÊT D'URGENCE**, latché. Jamais d'appui long/court sur cet organe : un arrêt d'urgence n'est **jamais** ambigu. |
| **D20, appui court** (< 1 s) | **Réarmement** — geste explicite et *distinct* de l'arrêt. |
| **D20, appui long** (≥ 3 s) | Extinction propre du Pi (`shutdown now -h`). |
| ~~reboot~~ | **Supprimé** — le moins utile des trois, se fait en `ssh`. |

**Chemin de l'arrêt (deux voies, volontairement redondantes)** :

1. `system_node` publie `std_msgs/Bool(True)` sur `e_stop`, **latché
   `TRANSIENT_LOCAL` des DEUX côtés** (leçon déjà payée sur `animation_state` :
   un abonné qui démarre après le publieur rate un verrou non latché) → `twist_mux`
   applique son verrou priorité 255.
2. **`wheels_node` s'abonne AUSSI à `e_stop` en direct** → `wheels.stop()` immédiat,
   et refuse toute consigne tant que le verrou est actif. C'est la voie courte : elle
   ne dépend d'aucune sémantique de `twist_mux`.

⚠️ **Interdit de réutiliser `Status.check_button` tel quel** : il contient un
`time.sleep(1)` **bloquant** (double lecture anti-rebond). Sur un arrêt d'urgence, 1 s
= ~1 m parcouru à 1 m/s, et le tick 20 Hz de `system_node` est gelé pendant ce temps.
D16 doit déclencher sur le **premier front stable** (anti-rebond 2 ticks = 100 ms max).

**⚠️ Le contrat de RÉARMEMENT est déjà écrit et testé** — le reprendre à l'identique
depuis la branche `chaine-securite` (`test_safety_chain.py`), c'est le danger n°1 :

- `test_rearmement_sans_remise_a_zero_rejoue_l_ancien_pwm` → **remettre les registres
  PWM à zéro AVANT de lever le verrou**, sinon le robot rejoue l'ancienne consigne et
  **redémarre d'un coup** au réarmement ;
- `test_relacher_le_coup_de_poing_ne_rearme_pas` → **relâcher D16 ne réarme JAMAIS**.
- Conséquence rassurante : un réarmement accidentel seul ne produit aucun mouvement
  (pas de consigne = deadman = arrêt). C'est ce qui rend acceptable le court/long sur
  D20 — l'ambiguïté est sur le bouton *non* urgent, jamais sur l'arrêt.

**À VÉRIFIER EN SIM AVANT TOUT** (deux polarités, exactement le genre d'erreur
silencieuse qui a déjà coûté cher à ce projet) :

1. **Polarité du verrou `twist_mux`** : est-ce bien `true` = bloqué ?
2. **Comportement d'un verrou périmé** : avec `timeout: 0.0` le verrou ne périme
   jamais (voulu). Mais vérifier qu'un `e_stop` jamais publié = robot libre — c'est
   le mode de défaillance connu (`system_node` mort = bouton muet), à assumer
   explicitement, pas à découvrir.

**Point d'attention d'implémentation** : `SHUTDOWN_PIN`/`RESTART_PIN` sont des clés de
config définies **dans les deux dépôts** (`robot/robot_static.py:113` et
`dadou_utils_ros/utils_static.py`) — les chaînes doivent rester identiques. Renommer
en `E_STOP_PIN` impose donc de toucher **les deux dépôts dans le même lot** (la lib
partagée n'a pas de versionnage — cf. chantier « diagnostic utils partagé »).

**Gate obligatoire** : chemin roues ⇒ sim d'abord, **puis protocole caméra roues hors
sol** (`conf/scripts/validate-cmdvel-protocol.sh`), et revue Opus minimum. Le nouveau
protocole doit ajouter : appui D16 en plein mouvement → arrêt ; relâcher D16 → **pas**
de redémarrage ; D20 court → réarmement **sans à-coup**.

### Coup-de-poing déporté sur la paroi bois — contraintes d'achat (30/08)

David juge les boutons du dos **peu accessibles** et veut un coup-de-poing sur une
**paroi de bois de 18 mm**. Contraintes relevées, valables quel que soit le modèle :

⚠️ **18 mm est TROP ÉPAIS pour un bouton 22 mm standard** — ils admettent typiquement
**1 à 6 mm** de paroi (conçus pour de la tôle d'armoire). Deux issues : un **boîtier
en saillie** qui se visse *sur* la paroi et ignore l'épaisseur (recommandé : aucun
usinage, et c'est la forme la plus trouvable à l'aveugle sur un plateau), ou un
**lamage Forstner par l'arrière** (Ø 30-35, prof. ~13 mm) ne laissant que 5 mm au
droit du bouton, plus l'encoche anti-rotation.

**Exigences non négociables** : contact **NF** (jamais NO), **à accrochage avec
déverrouillage par rotation**, et **2 contacts** (1 NO + 1 NF, type `LA38-11ZS` ou
`XB2-BS542`) pour servir la chaîne de puissance ET la lecture GPIO `ESTOP_SENSE`
sans racheter le bouton. ⚠️ Le piège est **dans le sélecteur**, jamais dans le titre :
« Latching/**Self-reset** » — le *self-reset* est momentané, inutilisable. Même
mécanique que le piège NPN/PNP de l'étude odométrie.

⚠️⚠️ **LE CONTACT NF INVERSE LA LOGIQUE DU CODE — à ne pas rater.** Les boutons
actuels sont momentanés : repos = haut, appui = bas (`Pull.UP` + `if not
button.value`). Avec un **NF** câblé entre GPIO et masse c'est l'exact inverse :
**repos = BAS** (contact fermé), **appui OU FIL COUPÉ = HAUT**. Le code devra donc
tester `if button.value`. C'est ce qui rend le montage *fail-safe* — un fil arraché
provoque un arrêt au lieu de rendre le bouton muet — et c'est exactement le type
d'inversion silencieuse qui a déjà coûté cher à ce projet (cf. le déphasage nul des
capteurs d'odométrie). **Un test doit verrouiller cette polarité.**

⚠️ **Le bouton ne doit JAMAIS couper le courant moteur en direct** (~20 A, et le
continu arce bien plus que l'alternatif) : il commande la **bobine du contacteur
40 A** de la chaîne main-carrier, câblée de sorte que **perdre la bobine = couper**.

### SPEC FERMÉE — arbitrée par David le 30/08 (accessibilité confirmée)

David a tranché : **D16 → vrai `e_stop`, D20 → extinction sur appui long, reboot
supprimé**. Et il confirme que les deux boutons sont **atteignables à la main sans se
pencher** — donc D16 est un arrêt d'urgence *réellement utilisable*, pas un simple
garde-fou de maintenance.

**Faits établis qui contraignent la conception** (vérifiés le 30/08) :

- `Status` n'est utilisé **nulle part ailleurs** (ni dans `dadou_control_ros`) :
  modifier la lib partagée ne casse rien d'autre. *Vérifier à nouveau avant de
  toucher — la lib n'a pas de versionnage.*
- `Status.process()` est appelé au tick global **20 Hz** (`TICK_PERIOD_S = 0.05`) :
  latence de détection 50 ms, acceptable pour un e-stop.
- ⚠️ `Status.check_button` contient **`time.sleep(1)` bloquant** (double lecture
  anti-rebond). **Interdit sur le chemin e-stop** : 1 s = ~1 m parcouru à 1 m/s, et
  ça gèle `system_node` pendant ce temps. D16 doit déclencher sur **2 ticks
  consécutifs (~100 ms)**, sans `sleep`.
- `twist_mux.yaml:38-42` : verrou `e_stop`, **`timeout: 0.0`** (n'expire jamais) et
  `priority: 255`. Sémantique déjà latchée côté mux — le publieur doit s'y conformer.

**Contrat à respecter — repris tel quel de la branche `chaine-securite`** (c'est le
même danger, donc la même règle ; les tests existants en sont la spec) :

1. `test_relacher_le_coup_de_poing_ne_rearme_pas` → **relâcher D16 ne réarme JAMAIS.**
   Le réarmement est un **geste explicite et distinct**.
2. `test_rearmement_sans_remise_a_zero_rejoue_l_ancien_pwm` → ⚠️ **le piège mortel** :
   réarmer sans remettre les registres à zéro fait **rejouer l'ancien PWM** — le robot
   repart d'un coup, tout seul. Donc **remise à zéro AVANT tout réarmement.**

**Affectation retenue** :

| Geste | Effet |
|---|---|
| **D16 appui court** | `e_stop` **LATCHÉ** : `wheels.stop()` immédiat (registres à zéro) **+** publication `e_stop=True`. Jamais d'appui court/long sur cet organe. |
| **D16 relâché** | **rien** (contrat 1) |
| **D20 appui court** | **réarmement explicite** : registres à zéro d'abord (contrat 2), puis `e_stop=False` |
| **D20 appui long 3 s** | extinction propre du Pi (`shutdown -h`) |
| ~~reboot~~ | **supprimé** — se fait en `ssh` |

*Pourquoi le réarmement va sur D20 et pas sur D16* : un arrêt d'urgence ne doit jamais
être ambigu. On met donc la distinction court/long sur le bouton **non** urgent. Et un
réarmement accidentel seul ne produit **aucun mouvement** (registres à zéro + deadman :
sans nouvelle consigne, rien ne bouge).

**Chemin de coupure — deux voies, volontairement redondantes** :
`wheels_node` s'abonne à `e_stop` **directement** (`stop()` + refus des `cmd_vel` tant
que latché), *en plus* du verrou `twist_mux`. La voie directe ne dépend pas du mux ;
le mux protège les autres sources. ⚠️ **`TRANSIENT_LOCAL` des deux côtés** — leçon déjà
payée sur `animation_state` : sans ça, un nœud qui démarre après l'appui ne voit pas
l'e-stop et croit la voie libre.

**Validation obligatoire avant le sol** : tests unitaires (dont les 2 contrats
ci-dessus), puis **simulation**, puis **protocole caméra roues hors sol** — c'est le
chemin roues. Revue Opus minimum. Instantané commité avant de commencer.

## Chaîne de sécurité matérielle (carte main-carrier)

**Le trou (découvert 14/07)** : l'arrêt d'urgence de Didier est 100 % logiciel.
`wheels_node.stop()` écrit le PWM **par le bus I²C** — si le bus se fige ou si
le node meurt, le PCA9685 garde sa dernière consigne et les roues continuent,
pendant que le deadman 400 ms croit avoir freiné. Le protocole caméra du 04/07
a validé la mort de la chaîne *amont*, jamais celle de `wheels_node` lui-même.

**La parade (schéma main-carrier révisé 14/07, commit KiCad 4484d54)** :
watchdog matériel 74HC123 (250 ms, réarmé par un battement GPIO26 émis
seulement APRÈS chaque écriture I²C réussie) → ET par diodes avec la boucle
coup-de-poing → bascule D 74HC74 à `/CLR` dominant (maintenir ARM ne réarme
pas) → OE du PCA9685 roues. Coup-de-poing = catégorie 0 (relais 40 A,
purement électromécanique). Les deux PCA9685 sont séparés (roues 0x40,
servos 0x41 à venir) pour que couper les roues ne fige plus le visage.

**Contrat figé en tests — branche `chaine-securite`** (la carte n'existe pas
encore ; `main` reste le reflet du robot réel) : modèle exécutable de la carte
(`robot/tests/unit/safety_chain_model.py`) branché sur le **vrai** code
`Wheels`, 11 tests (`test_safety_chain.py`) couvrant mort du node, bus figé,
`/CLR` dominant, coup-de-poing, et LE piège du réarmement : sans remise à zéro
des registres, ARM rejoue l'ancien PWM. Les helpers `drive()`/`try_stop()` du
fichier de tests SONT la spec du futur node. Merger la branche quand la carte
sera fabriquée et le node écrit.

**Verrous** : bande sécurité du PCB placée mais **pas routée** (122 chevelus,
volontaire) ; encombrement 195×150 mm à confirmer dans le coffret avant
Gerbers ; le node (battement + `/e_stop` depuis ESTOP_SENSE GPIO23) n'existe
pas — volontaire aussi, les tests d'abord.

## Chemin de commande des roues (PWM moteur)

Étude : [`etude-chemin-commande-roues.md`](etude-chemin-commande-roues.md)
(**tranché le 2026-08-30 — ne pas re-trancher**). Pendant « commande » de
l'étude odométrie, qui ne traite que la « mesure ».

**Question de David** : puisqu'on ajoute un RP2040 pour l'odométrie, faut-il y
mettre aussi la commande des roues (l'I²C n'ayant « pas de vrai timing ») ?

**Réponse : non** — mais pas par dogme. Le bénéfice visé est **déjà obtenu** par
la chaîne de sécurité ci-dessus : le watchdog 74HC123 → `OE` agit *sous* le
logiciel ET *sous* l'I²C, ce qu'aucun firmware ne peut faire. Il ne resterait au
Pico que la boucle de vitesse locale — sujet de l'étape 5 (nav2), pas
d'aujourd'hui. *(11/11 : l'étape 5 est reformulée — contrat `odom`/TF conforme + briques
Nav2 choisies, **sans `ros2_control`** ; étude standards §5.2.)* Le GPIO du Pi est exclu séparément : il percerait l'**ISO1540**,
la seule barrière galvanique protégeant le SoC du domaine actionneurs.

**Ce que le relevé de code du 30/08 a établi** :

- ⚠️ **Roues et servos sont sur la MÊME puce PCA9685** (canaux 0-3 / 4-15 ;
  `PCA9685(i2c)` et `ServoKit(channels=16)` sans adresse → 0x40 tous les deux).
  Donc **une seule fréquence PWM**, et elle se joue à une course au démarrage
  entre **six** processus : `wheels_node` (60 Hz) et les **cinq** `servo_node`
  du launch (50 Hz chacun). Personne ne l'a décidée, et on ne peut pas la monter
  sans dégrader les servos. `FREQUENCY = 500` (`wheels.py:34`) n'est branché
  nulle part — c'est une trace, pas du code mort.
- ✅ **Effet de cette course : BÉNIGNE.** Une première rédaction du 30/08 en
  faisait un « danger opérationnel » à soupçonner devant une dérive des roues :
  ⚠️ **c'était faux et c'était une fausse piste de diagnostic**, corrigée le
  jour même après lecture du code de la lib. `reset()` n'efface pas les
  registres de consigne ; le setter de fréquence endort la puce ~5 ms
  (imperceptible sur 50 kg) ; et surtout **à rapport cyclique égal la tension
  moyenne est la même à 50 ou 60 Hz**, donc la vitesse ne change pas. À
  corriger par propreté, pas par urgence — détail et preuves dans l'étude §2.1.
- ⚠️ **Il n'y a PAS de problème de « timing I²C »** (la question d'origine) : la
  PCA9685 est un générateur PWM **matériel**, la forme d'onde est propre quoi
  que fasse Linux ; l'I²C ne porte que les changements de consigne, à 20 Hz, ce
  qui suffit. Le seul vrai point de qualité est la **fréquence porteuse**
  (60 Hz = ronflement et couple pulsé sur un moteur à balais) — **jamais
  constaté ni écouté sur Didier : à vérifier à l'oreille, roues hors sol.**
- ✅ **La séparation 0x40/0x41 prévue par la chaîne de sécurité règle ça
  gratuitement** (chaque puce retrouve sa fréquence). Bénéfice non répertorié :
  à exploiter délibérément au câblage — lire la fiche du SmartDrive40, puis
  **protocole caméra** (c'est le chemin roues).

**Prochaine action** (gratuite, sans attendre le test au sol) : réserver 4 GPIO
(2 PWM + 2 DIR) sur le Pico et les documenter dans le `DESIGN.md` de la carte
odométrie — **sans router d'étage de sortie** : une sortie de commande qui ne
passerait pas par `OE`/`/CLR` contournerait le watchdog.

## Interface web / télé-présence

Plan : [`etude-interface-web.md`](etude-interface-web.md) (décidé 2026-07-11 —
ne pas re-trancher, inconnues §9).

**STOP de la console (28/11, branche `stop-roues`)** : arrêt général, roues d'abord (décision de
David du 28/11, « on stop tout mais on commence bien par les roues ») — Twist nul, puis Route OFF,
stop du sélecteur et fin de séance (répétition), `animation=false`, les autres organes, les
appareils ; le gros STOP du panneau « Jeu » (`scene_stop`) : Twist nul, `animation=false`, stop du
sélecteur, GO relance ; chaque envoi isolé, l'ack dit les ratés (détail : `docs/interfaces.md`). **Deux trous connus, pas corrigés** :
sur le vrai robot le Twist web est inerte (`drive_enabled` faux), le STOP de la page n'y arrête donc
pas les roues ; le suivi de personne (`cmd_vel_follow`) n'est arrêté par aucun STOP de la page
(**corrigé en sim le 29/12** : `follow off` est dans les deux STOP ; sur le vrai robot il n'est pas lancé).

FAIT : **W0** vérifiée en sim le 11/07 (package `didier_web` autonome — node
rclpy+aiohttp, whitelist sans roues/e_stop, session exclusive + heartbeat, UI
vanilla — 511 tests, protocole WS validé de bout en bout, `WEB=true` port
8765 ; 8088 = Superset sur le PC de dev). **Console + W3-sim** le même jour :
console de régie (vidéo + pad + recherche), caméra gz → MJPEG `/video`,
pilotage pad/manette → `cmd_vel_web` (twist_mux prio 50, plafond dur 0,5 m/s
backend, zéro unique à l'arrêt — vérifié e2e jusqu'à `/cmd_vel`) ;
`WEB_DRIVE=true` requis (défaut false) + chaîne roues à la main
(docs/operations.md). **Bringup robot câblé** (web_bridge dans
robot_app.launch.py, contenus/supervision seulement — drive non passé donc
false) ; image ARM rebuildée (python3-aiohttp + python3-pil). **Console
enrichie le 12/07 (déployé + vérifié)** : alias mDNS `didier.local` (service
`avahi-alias-didier`, source `conf/systemd/`, install docs/operations.md —
`/etc/avahi/hosts` ne publie PAS sur le réseau) + toggle **Parole IA** (topic
`chat` en whitelist technique, ON/OFF → chat_node du Pi vision, même contrat
que `gaze`).

**Suite : W1** (source e_stop + coup-de-poing sans fil). Le passage des roues
web au ROBOT RÉEL reste conditionné au test scénique au sol (chantier 1) et à
un protocole caméra dédié.

### ⚠️ Verrou matériel découvert le 2026-09-13 : un seul RJ45 branchable

Le routeur embarqué est un **Teltonika RUT955** (modèle confirmé sur pièce ce
jour-là ; le relevé filmé du 03/09 n'avait lu que `RUT9…`). Son support actuel
est si serré qu'**un seul câble RJ45 peut être branché** — le câble jaune sort
du port en coude forcé, et David signale qu'il lui en faut **deux, pour la
deuxième Pi**.

Ça contredit une prémisse écrite : `hardware/overview.md` affirme que « les
deux Pi sont en RJ45 sur le routeur embarqué une fois correctement câblées » —
argument qui a servi à écarter l'objection « la vision est derrière le Wi-Fi »
pour le lidar 3D et la caméra de profondeur. **Le raisonnement reste valable,
mais sa prémisse n'est pas encore vraie sur le robot.**

Traitement : support imprimé de remplacement, étude et cotes dans
~/Nextcloud/dev/didier/plans/supports/support-teltonika-rut955/ (hors dépôt).
Plan constructeur officiel archivé, orientation retenue « comme aujourd'hui
mais mieux dégagé ». **Bloqué sur des mesures d'atelier** : enveloppe
disponible, support de fixation, dégagement devant la face avant — et
l'identification d'un boîtier noir `9-30 VDC` à bornier vert, vu à côté du
routeur et rattaché à aucun document.

## Télédiagnostic par agent IA

Plan : [`etude-telediagnostic.md`](etude-telediagnostic.md) (**décidé, grillé
le 2026-07-12** — ne pas re-trancher, décisions §8 : hybride embarqué host Pi
+ PC atelier, Opus sur abonnement, START télécommande → topic `incident`,
boîte noire segments SD 30 j sans caméra, remédiations autonomes encadrées).

FAIT : **étape 1 « trousse d'atelier »** le 12/07 —
`conf/scripts/collect-incident.sh` (host du Pi, best-effort, testé de bout en
bout contre la sim ; piège corrigé : `ros2 node list` vide au premier appel du
daemon → retente), skill `/diag` (`.claude/skills/diag/SKILL.md`), journal
[`incidents/`](incidents/README.md) (post-mortem obligatoire). Part avec le
rsync habituel, rien à déployer. **Utilisable dès maintenant** : panne →
`ssh r '~/ros2_ws/src/*/conf/scripts/collect-incident.sh'` → session Claude
+ `/diag`.

**Suite : étape 2 « boîte noire + bouton »** (§9 du plan) : enregistreur
rosbag par segments SD 60 s + purge 30 j dans le bringup, topic `incident`,
bouton START télécommande (libre — GPIO D21 + manette USB ; côté
dadou_control_ros : l'ajouter à `PUBLISHER_LIST`) + boutons logiciels,
marqueur `INCIDENT` dans robot.log, endpoints `/api/logs` + `/health` sur le
pont web, topic santé publié par system_node. Validation en sim d'abord.
**Préalables de l'étape 3 (agent embarqué)** : RAM du Pi 4
(`ssh r 'cat /proc/meminfo'` — non documentée nulle part), charge d'une
investigation vs tick 20 Hz, santé/espace SD, 4G partagé en salle.

## Conversation en déambulation (intention de communiquer + contenu)

Plan : [`etude-declenchement-conversation.md`](etude-declenchement-conversation.md)
(**DÉCIDÉ, grillé le 2026-07-12** — ne pas re-trancher, décisions §5, points
ouverts §8). Périmètre élargi au grill : déclenchement + contenu + robustesse
rue.

Décisions clés : opérateur à vue, robot peut rouler → **regard généreux en
roulant, micro seulement à l'arrêt** (gate `/cmd_vel`) ; ENGAGED = personne
en zone sociale ET (arrêt ≥ 3 s OU parole détectée) — le bruit sans personne
ne déclenche plus jamais ; sessions (clôture silence 12 s / perte 3 s,
cooldown 45 s) ; **réactif d'abord** (invitation par le corps : regard +
expressions + gimmick sonore + animation « invite », rejet encaissé en jeu) ;
persona à créer de zéro (atelier d'écriture, garde-fous = confiance au modèle
pour l'instant, répliques courtes et relanceuses) ; micro U20 et CPU Pi 5
mesurés avant tout achat (soupape whisper API) ; latence < 2 s au premier
son ; corpus complet type tournage (affichage + bouton garder/effacer,
effacement par défaut). Abordage mobile, proactif verbal et mémoire des gens
en D6, derrière les verrous roues.

**D0 outillage FAIT le 13/07** (dadou_vision_ros 53c6d13, 162 tests) : topic
`chat_state` latché (listening/thinking/speaking/off), rejeu VAD de prod sur
wav (`vad_replay`), scripts `enregistre-rue.sh` / `mesure-cpu-conversation.sh`
/ `calibre-distance.sh`. **Atelier persona FAIT le 13/07** (partie écriture +
commutation) : 3 personnalités commutables à tester — « bougon » (défaut) /
« naif » / « vantard » — socle + textes dans `vision/ai/personas.py` (repo
public, tranché §8), commutation à chaud topic `persona` (nouvelle session de
conversation à chaque bascule), sélecteur sur la console web.

### 2026-09-13 — première vraie conversation d'atelier, et ce qu'elle a révélé

Séance sur le banc PC (ReSpeaker du robot branché sur le PC, corps en sim).
David a conversé pour de bon avec Didier. Quatre défauts corrigés le jour
même (dépôt vision : 0b5e41f, 386d585) :

- **les redites** — `add_system_text()` stockait les répliques de Didier avec
  `role="system"` : elles arrivaient au LLM comme des CONSIGNES, qu'il
  ré-exécutait mot pour mot. Corrigé (`assistant` + requalification des
  entrées héritées à la lecture) ;
- **la bouche continuait après la réplique** — `speaking_stop()` coupe
  l'animation mais pas le visage, et l'expression « parle » est en
  `loop: true` ; rattrapage `idle()` ajouté (même trou que celui corrigé le
  12/07 sur les tours abandonnés) ;
- **bips trop forts** (14000 ≈ −7 dBFS) → 5000, et rendus réglables ;
- **aucune observabilité en direct** → vumètre web (`diag_port`, OFF par
  défaut) : niveau en dBFS, seuils VAD et gate tracés, témoin d'écrêtage,
  latences par étape du dernier tour.

**Découvertes à traiter — deux contrats MORTS et un manque de fond :**

1. ⚠️ **La synchronisation labiale n'existe pas.** Pendant la parole, le
   visage joue l'expression `parle` : une boucle fermée de 800 ms, sans
   aucun lien avec l'audio. Quatre expressions portent encore
   `"follow audio": true` (`speak`, `speak red`, `speak loop`, `sexy`) mais
   **aucun code ne lit ce drapeau** — vestige de l'ancienne base. Piste si
   on l'ouvre : piper rend le PCM AVANT lecture, on peut piloter l'ouverture
   de bouche sur son enveloppe. David a choisi le 13/09 de ne recaler que la
   FIN, pas d'ouvrir ce chantier.
2. ⚠️ **Le nom de l'interlocuteur est demandé mais jamais retenu.** Le prompt
   ordonne d'émettre `{"name": …}`, `NAME_KEY` existe dans le parseur, mais
   **rien ne le consomme** en V2. Le prénom ne survit que dans la fenêtre
   glissante.
3. ⚠️ **`history_limit = 12` messages (6 échanges)** — valeur par défaut du
   constructeur de `StreamingBrain`, jamais exposée en config. D'où « il
   repart du début » (constaté par David). Mais le vrai manque n'est pas ce
   nombre : **les sessions par rencontre décidées au §5.2 ne sont pas
   implémentées** — `chat_node` ouvre UNE session au démarrage du node. En
   déambulation, une mémoire continue unique mélangerait les passants.
4. ⚠️ **La fin de phrase ne tiendra pas en rue** (soulevé par David, et il a
   raison) : `EnergyVad` calibre son seuil UNE fois sur la médiane des
   1000 premières ms. Ça peine déjà en atelier calme. Leviers, dont deux
   déjà payés : la **DoA du ReSpeaker** croisée avec l'azimut caméra
   (inexploitée), une **VAD neuronale** type Silero, et **l'opérateur**.

**⇒ Chantier ouvert : PLAN D'INTERACTION** — [`etude-interaction.md`](etude-interaction.md),
**écrite le 13/09, en attente de la démolition de David** (rien n'y est
tranché sauf ses réponses de séance). Elle se place AU-DESSUS des deux études
existantes et part du **dossier de création du spectacle** (hors dépôt,
Nextcloud `créa/théâtre/spectacles/paradise-quest/`), pas du code : le
spectacle précède le robot conversationnel.

Le renversement qu'elle acte : **Didier n'est pas un robot autonome, c'est
l'instrument de jeu de David** (« tout ce projet est un prétexte pour que je
joue, moi »). Le cahier des charges de l'IA RÉTRÉCIT — détecter qu'on a
répondu plutôt que comprendre finement, faire avancer une mission écrite
plutôt que décider, être pilotable en jeu plutôt qu'autonome, tenir cinq
cases plutôt que deux heures de conversation.

Trois trouvailles qui viennent du dossier de création et changent la
faisabilité :
- la règle du **« oui, et »** (toute réponse d'un passant devient une avancée)
  est une **tolérance aux erreurs de compréhension** : un robot qui entend de
  travers est le numéro, pas la panne. La barre technique baisse d'un cran ;
- les **cinq critères** donnent les raisons concrètes d'avancer — la
  perception visuelle n'est PAS structurante, c'est un bonus ;
- les **cinq séquences écrites** sont l'interface de pilotage : reprendre la
  main = faire avancer la mission, en jeu, sans sortir du personnage.

⚠️ **Convergence à ne pas manquer** : le §7.2 du dossier de création (27/08)
exige un coup-de-poing physique atteignable par David comme condition
d'assurabilité d'une date — exactement le trou que le tableau de bord a
établi le 30/08 de son côté (`e_stop` sans publieur, boutons du dos
dangereux, carte non fabriquée). **Aucune déambulation publique avant que ce
point soit fermé**, et c'est antérieur à tout le chantier interaction.

**Plan d'implémentation en 4 phases** (§9 de l'étude), chacune avec son verrou
de sortie, sur le principe **mesurer avant de construire** :
**A** corpus de rue + rejeu chiffré (verrou : on sait de combien c'est mauvais,
en nombres) → **B** détection de VOIX au lieu de niveau (verrou : amélioration
mesurée sur le corpus) → **C** interaction I0 état de mission + jauge LED,
I1 déclenchement en jeu, I2 mémoire des guides, I4 garde-fous (verrou : une
déambulation jouée de bout en bout en sim) → **D** le réel.
**A, B et C se font entièrement sur le banc PC** : l'immobilisation du robot
ne bloque rien de ce qui reste à décider.

### Détection de parole — le point dur, instruit le 13/09

⚠️ **`EnergyVad` ne mesure QUE du volume** : seuil = plancher calibré UNE fois
au démarrage × 1,3, fin de phrase = 600 ms de silence continu. Deux
défaillances certaines en rue : un seuil figé devient faux dès qu'on change de
rue, et « 600 ms de silence » n'arrive jamais — donc la fin de phrase n'arrive
jamais. Ça peine déjà en atelier calme.

Remplacement par une **VAD neuronale** (§6 bis de l'étude, candidats sourcés
le 13/09) : **Silero par défaut** (MIT, ONNX, chemin ARM documenté) contre
**TEN** en challenger, départagés sur NOTRE corpus. Découverte qui rend ça
quasi gratuit : **onnxruntime 1.30.0 est DÉJÀ dans l'image vision** (apporté
par piper) — aucune dépendance nouvelle. Pièges notés : bloc d'entrée fixe
(512 éch. pour Silero contre nos trames de 480 → ré-assembleur à tester à
part, erreur silencieuse sinon) et versions à figer.

⚠️ **Correction de David** : la direction d'arrivée du son est un **bonus de
confiance, JAMAIS un veto** — le faisceau se verrouille sur la source
dominante, pas sur la parole. En filtre, elle fabriquerait une régression
déguisée en amélioration. Et le **socle plastique** dégrade probablement la
discrimination spatiale : à mesurer par le corpus, pas à débattre.

**MICRO CHANGÉ le 26/08** : le ReSpeaker XVF3800 est reçu et **testé au banc
sur le Pi 5** — driverless, 16 kHz natif, 21 dB de SNR à 3 m sur le robot au
repos, `faster-whisper base` transcrit à RTF 0,39, **et la DoA fonctionne**
(`xvf_host` installé dans `~/xvf_host/` sur le Pi vision, build `rpi_64bit`).
Détail et pièges dans `hardware/overview.md` §Microphone.

Ce que ça change pour D0 :
- **FAIT le 26/08** : l'alias `casque_mic` d'`/etc/asound.conf` pointe sur
  `CARD=Array` (nom d'alias conservé = contrat avec `vision_config.py`, donc
  aucun code touché et `dadou_vision_ros` reste gelé), vérifié DEPUIS le
  conteneur. Alias `webcam_mic` ajouté pour garder l'ancienne captation
  disponible en comparaison A/B. Mode d'emploi et piège du bind-mount :
  `operations.md` ;
- toute mesure D0 doit **nommer le modèle Whisper utilisé** — sur la prise à
  3 m, `base` était le maillon faible, pas le micro ;
- la DoA ouvre le recoupement micro × caméra pour l'attribution du locuteur :
  prendre la valeur 1 (faisceau focalisé), **jamais la valeur 2 qui est une
  constante à 90°**, et amortir la valeur 3 (bruitée). L'azimut absolu n'aura
  de sens qu'une fois la carte fixée (offset de montage à relever).

**Support 3D — étude faite le 27/08, dessin EN ATTENTE de 8 cotes.**
`plans/supports/support-respeaker-xvf3800/README.md` (hors dépôt, Nextcloud).
Trois pièces, berceau/platine séparés. Deux résultats à ne pas redécouvrir :
le **silentbloc caoutchouc amplifierait** le bruit des servos (f0 = 159 Hz sur
30 g → +4,7 dB à 200 Hz) — mousse souple + lest, f0 = 33 Hz ; et le **câble USB
tendu court-circuite le découplage** en silence.

**Emplacement arrêté : à plat sous l'arceau d'acier en T qui enjambe la tête.**
Une première idée (verticale sur le torse) a été écartée, et le pourquoi sert :
une antenne **plane** ne résout une direction que **dans son plan** — à la
verticale, l'azimut mêle gauche/droite et hauteur, il est **indéterminé pile en
face** et ambigu avant/arrière. Pas « moins précis » : faux tout en ayant l'air
juste, comme la `value 2` constante à 90°. L'arceau lève les deux conditions
d'un coup (antenne **horizontale**, repère **fixe** — c'est la tête qui pivote
dessous) : **la DoA est préservée**, et l'anneau LED redevient un signal honnête.
En prime : rien sous la carte (air libre 360°, les ports bottom-firing sont
servis sans rien faire), câble qui ne traverse aucune articulation, point le plus
éloigné des moteurs de roues. **Risque créé** : les servos des yeux sont sur la
même barre d'acier — brider au sommet, à mi-chemin des deux, et trancher par la
mesure.

Montage **SUR le dessus de la traverse** : l'axe de la tête occupe le dessous, et
le dessus ne coûte rien en hauteur (les yeux dépassent déjà de ~15 cm, l'empilage
fait ~40 mm). Capuchon anti-pluie obligatoire, transformé en **lanterne** (fente
360°). À contrôler : que le cercle des ports acoustiques soit plus large que la
semelle du T, sinon la barre bouche un micro.

**Prochaine action : David relève les 8 cotes de la carte + le profil du T +
le dépassement des yeux au-dessus de la traverse, avec photos quadrillées.**

⚠️ Trouvé le 26/08 : **la webcam du Pi 5 était débranchée** sans que rien ne
le signale — gaze, suivi de personne ET micro de conversation à terre en même
temps. Rebranchée le jour même. À retenir pour la boîte noire du
télédiagnostic : un contrôle « caméras/micros présents » coûte zéro.

**ÉCHO MESURÉ le 26/08, ampli branché — le half-duplex devient LE verrou.**
Didier a joué sa propre voix dans sa sono pendant que le micro écoutait, à
volume MODÉRÉ (donc tous les chiffres sont des planchers) : silence −60,0 dBFS,
Didier qui parle **−10,4 dBFS**, soit +49,5 dB — et **22 dB AU-DESSUS d'un
humain à 3 m** (−32,4). L'entrée micro **écrête** (crête −0,0 dBFS, 65
échantillons saturés), ce qui achève l'espoir d'un AEC utile : un AEC exige un
chemin linéaire. Et **Whisper a transcrit Didier lui-même** (7 segments) : le
mode de panne du 11/07 n'est plus une hypothèse, il est reproductible à la
demande. Détail : `hardware/overview.md` §Echo. Ce qui était alors la prochaine
action — implémenter le gate half-duplex, sans matériel, en écoutant « une
source audio est vivante » et non « piper joue » (le récepteur HF de
l'interprète sort par le même châssis) — **est fait, cf. juste dessous**.

✅ **FAIT le 30/08** (dadou_vision_ros `9f2dd02`, spec fermée
[`etude-declenchement-conversation.md`](etude-declenchement-conversation.md)
§10). Le relevé de code avait d'abord corrigé le diagnostic : un demi-gate
existait déjà (`mic.stop()` avant de parler + purge du ring buffer, verrouillés
par `test_mic.py:175`) — le lot était donc un **élargissement**, pas une
implémentation depuis zéro.

Nouveau : `vision/audio/live_audio_gate.py` (stdlib pur, horloge injectée) qui
bloque sur **niveau**, sur **écrêtage** (indépendamment du niveau) et sur
**séquence de spectacle**, avec maintien de 1 s ; plus la **queue acoustique**
armée avant chaque redémarrage du micro. Le gate est **en amont de la VAD** —
non négociable : la calibration de la VAD est à usage unique, une sono vivante
pendant sa fenêtre empoisonnerait son seuil à vie et rendrait Didier sourd sans
rien signaler. 198 tests (176 avant), `gate=None` = comportement historique
inchangé, donc lot réversible.

⚠️ **Un défaut de la SPEC rattrapé à la revue, à retenir** : la formule
prescrite pour le canal « spectacle » bloquait aussi quand le topic n'avait
**jamais** été reçu (`None`) — Pi robot éteint = Didier sourd définitivement et
en silence. Corrigé dans `arbitration.show_audio_live()`. Règle qui survit :
**ne jamais déduire un état actif de l'absence d'information.**

**Reste hors code**, pour le protocole physique : les deux cas que seul le réel
tranche — David parle au HF pendant que le micro écoute (doit bloquer), et un
humain à 3 m reste entendu (ne doit pas bloquer). Le seuil est adossé aux
mesures du 26/08 : **à recalibrer si le gain micro change**.

**Suite : la campagne D0** (robot allumé : mesure CPU en conversation,
enregistrements rue à rejouer, calibration distance) et la **validation des
textes par David** ;
reste D3 : bouton télécommande, multi-langues, chrono latence. Verrou de
D1+ : protocole physique chat_node V2 (chantier 0). Réussite finale = grille
chiffrée du test rue D5 (§7 du plan).

## Voix de Didier (continuité ventriloquie ↔ synthèse)

Plan : [`etude-voix-didier.md`](etude-voix-didier.md) (ouvert 2026-08-26).

Problème : l'IA arrive dans les réponses, mais la voix de la ventriloquie et
celle de piper n'ont rien à voir — le personnage tombe à chaque alternance.

Constat qui structure tout (câblage relevé 26/08) : **« la voix de Didier » =
la voix de David + l'octaver**, et le **Pi ne passe pas par l'octaver** (il
entre en direct dans la mixette). D'où le principe directeur (§3, ne pas
re-trancher) : **cloner avant les filtres, unifier après** — la continuité
vient du dernier étage commun, pas du clonage.

**Suite = deux lots parallèles et indépendants :**

- **V0 — banc d'écoute**, en atelier sans modification permanente (sortie Pi →
  octaver via un pad, 6 phrases, écoute en aveugle, **test en alternance** : la
  rupture ne s'entend qu'en juxtaposition). C'est V0 qui débloque
  l'**arbitrage artistique du §5, volontairement suspendu** : cloner la voix de
  David (A) ou pousser la robotisation jusqu'à rendre la source indifférente (B).
- **V0b — Kyutai Pocket TTS tourne-t-il sur le Pi 5 ?** L'inconnue la plus
  rentable du chantier (état de l'art du 26/08) : MIT, français natif, clonage
  **zero-shot depuis ~10 s** — mais aucune mesure sur ARM n'existe. S'il passe,
  il supprime le corpus d'une heure, le GPU loué et le fine-tune. Mesurer dans
  l'ordre : tourne sur ARM ? RTF sur Pi chargé ? tenue sur un énoncé de 30 s ?

Ensuite V1 câblage permanent (aiguillage A/B sur le relais existant), V2
accordage (voix piper la plus proche + pré-transposition F0), V3 enregistrement
**au dimensionnement conditionnel à V0b**, V4 fine-tune piper (filet de
sécurité, MIT, donne le timbre pas le jeu).

Deux garde-fous de séquencement :
- **Ne rien engager en clonage avant V0** — l'octaver écrase peut-être assez
  pour que l'écart résiduel ne s'entende pas.
- **Ne pas faire enregistrer 1-3 h à David avant V0b** — 10 s pourraient
  suffire. Seul le palier minimal (quelques minutes **en personnage**) est utile
  dans tous les cas.

Deux points structurants consignés dans l'étude, à ne pas perdre : l'octaver
unifie le **timbre mais pas la prosodie** (donc la garantie s'amincit sur les
énoncés longs, exactement là où on en a besoin), et **le corpus est le plafond
du clone** — enregistrer en lisant proprement donne un clone plat à vie ; il
faut jouer, pas lire.

## Rendu des enceintes (acoustique)

Ouvert le 2026-11-06. Étude : [`hardware/etude-acoustique.md`](hardware/etude-acoustique.md).
**Fait le 06/11** : ampli identifié (Focal Impulse 4.320, sur la SD-50B-12), 10″ central
= caisson LD Systems 4 Ω bridgé sur 3/4. **Défaut principal trouvé et corrigé :** le 10″
recevait toute la voix (`X-OVER MODE` = FULL) → passé en LPF, avec le passe-haut 75 Hz
sur les ICU. Écoute après correction : « ça a l'air mieux ». **Suite** : réglage des 4 potentiomètres
(procédure §6.4) **une seule fois, APRÈS la pose de la SD-150B-12** (décision de David) ; ~~grille du 10″~~ (écarté : déco, design gardé) ; étanchéité du torse ; SD-150B-12
audio (refonte électrique) ; alimentation propre de la mixette (bruit sur le 5 V du
convertisseur, à enregistrer dans 3 cas ; **en attente d'un connecteur USB commandé par
David le 06/11**).

## Suivi de personne aux roues

**29/12, branche `robot-suiveur` ([`spec-suiveur-sim.md`](spec-suiveur-sim.md), sim seulement)** : « Suis-moi » sur la page scène, personnage au clavier vu de Didier, jamais suivi et route ensemble, tout STOP coupe ; il se tourne vers David et ne suit que lui (§3 bis, par sa position, connue en sim seulement). Essais en sim réussis et première séance avec David le 29/12 (T242 corrigé ; T241 codé, à voir en sim). Vrai robot : relecture adverse et protocole caméra d'abord.
Le soir, branche `suis-moi-voix` (T230) : « suis-moi » et « ne me suis plus » dits ou tapés font comme le bouton ; deux
relectures adverses, vu en sim au clavier, reste à le dire au micro.

CODE COMPLET, VALIDÉ EN SIM 5/5 (11/07 soir) : chaîne `/vision/person_box`
(Pi vision : azimut + HAUTEUR de silhouette = proxy de distance monoculaire,
cf. dadou_vision_ros) → `person_follower` (logique pure
`robot/move/follow_control.py` testée : deadzones, plafonds durs ABS 0,5/1,0
bornant même les paramètres, slew, zéro franc sur perte de cible < 600 ms et
sur OFF, marche arrière interdite par défaut) → `cmd_vel_follow` → twist_mux
**prio 20** (remote 100 > web 50 > follow 20 > anim 10, contrat gelé
re-testé). Toggle topic `follow` "on"/"off", **OFF par défaut**, lancé À LA
MAIN (par `complement_sim.launch.py` en sim depuis le 29/12), PAS dans le bringup. Validé sim : T1 désactivé=zéro mouvement,
T2 avance+rotation vers la personne (odom confirme le déplacement gz), T3 la
télécommande écrase et le suivi reprend, T4 perte=zéro franc puis silence,
T5 OFF=zéro unique. Code DÉPLOYÉ sur les Pi au déploiement complet du 12/07
(rsync Ansible + sentinelles).

**SIM-ONLY** : usage réel conditionné au test scénique au sol (chantier 1)
PUIS protocole caméra roues hors sol (`direction_sign` azimut→rotation
inconnu, comme l'était celui du gaze).

## Gaze V1 (cou + yeux) + arbitrage actionneurs

> ⚠️ **RECTIFICATIF 2026-09-14 — l'argument ci-dessous est FAUX.** David a établi que la
> caméra est **fixe sur le buste** (support devant la bouche) : elle ne tourne pas avec le
> cou. Il n'y a donc **aucune boucle fermée** et rien d'auto-validant. Ce que le protocole du
> 12/07 a réellement validé, c'est ce que David a **vu** en scène — ce qui suffit pour le
> signe, mais pas pour le gain. Conséquences consignées dans le code le même jour :
> `gaze_control.py` (le `gain=20` n'est pas « conservateur », c'est **l'étalonnage** azimut→
> angle réel, et il tombe juste : ±37° pour un champ caméra de ±38,5° — **ne pas le monter**)
> et `gaze_follower_node.py` (justification de `direction_sign` réécrite).
> **Bonne nouvelle en contrepartie** : l'azimut est déjà dans le repère du châssis, donc
> `person_follower` le consomme brut, sans transformation — le suivi roues est géométriquement
> sain. C'est un acquis à ne pas casser en motorisant un jour le support caméra.

**Gaze : PROTOCOLE CAMÉRA FAIT ET VALIDÉ le 12/07** sur le vrai robot, David
en scène. Résultats gravés en défauts du node : cou `direction_sign=+1`
(~~boucle fermée AUTO-VALIDANTE : la caméra est sur la tête, l'azimut converge
vers 0 — un mauvais signe aurait divergé en butée~~ — voir rectificatif ci-dessus),
amorti `ema_alpha=0.15` /
`slew_max=1.5` (les valeurs initiales 0.4/3.0 oscillaient : retard de phase
EMA×2 + slew + rampe servo), YEUX ajoutés (2e instance de GazeControl,
gain 49 = plein débattement 1-99 comme les séquences, `eye_direction_sign=-1`
— montage MIROIR du cou, validé visuellement). Toujours lancé À LA MAIN (pas
dans didier_bringup), toggle topic `gaze` "on"/"off".

**Arbitrage amont FAIT le 12/07** (lots A+B de
[`etude-arbitrage-actionneurs.md`](etude-arbitrage-actionneurs.md), contrat +
validation §8) : `animations_node` publie l'état latché `animation_state`
(nom ou "", time=remaining_ms, TRANSIENT_LOCAL des DEUX côtés — un abonné
volatile raterait le latch), le gaze et le chat (Pi vision, module pur
`vision/ai/arbitration.py`) se TAISENT quand une séquence a la main, avec
PÉREMPTION façon deadman (remaining+2 s) si animations_node meurt en pleine
séquence. Chat : rattrapage idle() après abandon STT (fini le visage coincé
sur « reflechit ») + stop ciblé (fini le stop GLOBAL qui tuait la séquence en
cours). Validé en sim 5/5 (latch, silence pendant séquence — contre-preuve
sans piste neck —, reprise, redémarrage en cours de séquence, péremption sur
kill). **DÉPLOYÉ ET VÉRIFIÉ sur les deux Pi le 12/07** : contrat joué en réel
("" latché au repos → "parle" time=4999 pendant une séquence de 5 s → "" au
retour), module arbitration + câblage péremption confirmés dans l'install du
Pi vision. Arbitrage aval par source différé (étude §5.3).

**Reste** : vérif VISUELLE comportementale à la prochaine session robot —
gaze ON pendant une séquence (la tête ne doit plus trembler), et le gate chat
en conversation réelle (avec le chantier 0).

## Danse en cadence (chanson + gestes à la con)

**Ouvert le 01/10/2026** sur une question de David (« faire danser Didier en déambulation,
chorégraphie pas forcément parfaite mais le tempo est crucial pour l'effet comique »).
Étude complète (code, docs, web) : [`etude-danse.md`](etude-danse.md). **Rien d'acté** :
les 5 questions du §6 attendent David.

Ce que l'étude établit :
- Le moteur existe (`Track` + `animations_node` + tick 20 Hz + arbitrage `animation_state`).
  Une danse = une séquence JSON ordinaire **compilée sur PC** à partir de figures écrites
  en mesures/temps et d'une grille de beats librosa. Aucun changement embarqué au lot 1.
- Le calage tient sous ±40 ms **si le démarrage du son est répétable** — et ça, personne
  ne l'a jamais mesuré (`SoundObject.play` = `default_timer()` avant le fork du
  `Process`, puis `playsound`/GStreamer). C'est la mesure qui décide (lot D2, après dégel).
- Les bras sont lents (ASME 380 kg·cm : 1 s/60° à 12 V, 0,5 s/60° à 24 V — tension du
  rail à relever) : ~30° par temps à 120 BPM. Le rythme = cou + yeux + flash visage
  (métronome visible) ; les bras tombent sur le temps fort. Anticipation calculée par le
  compilateur pour que le servo ARRIVE sur le temps.
- **Le cas visé (précisé par David le soir même) : danser EN SUIVANT** — suivi de personne
  + odométrie en service, roues comprises (étude §7 bis). `twist_mux` ne superpose pas deux
  sources (follow 20 > anim 10) : la cadence des roues se compose **dans** `follow_control`
  (zigzag borné, gain linéaire ≤ 1, freeze sur le temps fort), invariants gravés en tests.
  L'odométrie calibre le retard roues et contrôle l'amplitude, mais 10 cibles/tour = 80 à
  300 ms entre impulsions à 0,25 m/s : boucle par MESURE, pas par temps. Hérite de tous les
  verrous du suivi au sol. Se développe en sim dès maintenant (lot D4).
- Une piste `wheels` de séquence (prio 10) ne passe jamais pendant le suivi ou la conduite,
  et passerait au moment où ils se taisent : elle ne sert qu'aux danses **à l'arrêt** (D5).
  Amplitude des bras plafonnée, mesure de courant servos avant un essai long,
  `time.monotonic()` avant le réel.
- Droits : SACEM par l'organisateur (relevé de programme), droits voisins non tranchés
  pour la rue, pas de « synchro » hors audiovisuel — rien de bloquant techniquement.

**Suite** : D0 + D1 (PC + sim, sans robot — l'un des rares chantiers qui avance pendant
le gel) ; D4 danse en suivi en sim ; D2 mesures réelles au dégel ; réel après le test
scénique et les verrous du suivi.

## Répétition simulée — la rue, les bugs, le casque

**Étude écrite le 2026-10-07** : [`etude-repetition-simulee.md`](etude-repetition-simulee.md),
PROPOSITION, rien d'acté. Née de la demande de David du 07/10 (s'entraîner dans un
environnement urbain simulé, bugs déclenchés, histoire de la mauvaise foi, casque
Bluetooth) et de la séance d'intention des 30/09–01/10 dont elle ne cite que les
conclusions publiables (première marche = trajet vers le Hangar à Bananes, bugs =
routines de sécurité, Didier amoureux de tout, triangle, boss débordé).

Ce qui est ferme :
- **Le banc PC du 13/09 est la base** (vrai code Pi 5 sur le PC, casque BT déjà via
  PipeWire, corps Gazebo, domaine 43). Il manque la rue, le David virtuel, le régisseur
  de pannes, le persona mauvaise foi, l'enregistrement.
- **Gazebo Harmonic** (recherche du 07/10) : les `<actor>` sont visibles par la caméra
  RGB mais **sans physique ni pilotage dynamique documenté** → David = un **modèle
  piloté** à silhouette humaine (stick gauche), les acteurs servent de passants
  scriptés. **Aucun monde urbain prêt** pour Harmonic (citysim disparu, collection
  GPL-3.0 à ne pas embarquer) : la rue se construit à la main.
- **Le catalogue des erreurs** (étude §2) relie chaque panne réelle vécue (deadman, saut
  de cible, visage figé, servo mort, STT « Astérix », latence, reboot 40 s, sourd à
  3 m, bordure, manette) à son injection sim et à sa version jouée. Deux fusions à
  retenir : **le saut de cible EST la lubie**, **le reboot EST le prétexte B5** (EMI).
- `ros2_fault_injection` (MIT, Jazzy, 09/2026) existe pour Twist/Odometry ; nos types
  (PointStamped, StringTime, Image) demandent un relais maison ; kill via docker comme
  le télédiagnostic.

**Lot R3 « Chantiers » — FAIT le 14/10** (spec §13 de l'étude, implémentation
déléguée Opus/Sonnet sur spec fermée) : monde `chantiers.sdf` (Nefs → Mail des
Chantiers → quai des Antilles → **grue Titan grise**, 1 247 m réels compressés à
~145 m, Loire à droite, Hangar à Bananes à gauche — ⚠️ le relevé web a renversé
l'hypothèse : la grise est à la pointe ouest, la jaune au parc), **30 objets =
30 lubies** (POI à champ `lubie`, déclencheur `t: poi` tiré à la graine avec
`p: 0.4`, type `lubie` = consigne sur `chat_instruction` + `route_speed 0` →
Didier s'arrête devant l'objet, fermeture au fader/page ou à l'expiration),
**20 bugs réels** à `t: random` (dont 5 **pannes de conversation** publiées sur
`rehearsal/chat_fault` et exécutées par chat_node : latence Pi, contresens STT,
sourd, muet, hallucination whisper), persona **`mauvaisefoi`** (dépôt vision),
topics de régie du chat (`chat_text` clavier, `chat_instruction`,
`chat_transcript`), **page scène** `/scene` du pont web (caméra + visage LED +
conversation en direct + clavier + route/vitesse/séance si `REHEARSAL=true`).
Vérif : `validate-rehearsal-chantiers.sh` (V-R3 technique) + tests gravés dans
les deux dépôts. Textes (lubies, persona) = brouillons à valider par David.

**Revue adversariale (Opus) FAITE le 14/10**, corrigée le jour même : STOP
avant START n'annule plus la séance et START après la fin la rejoue (reset,
même graine) ; **fermeture d'une lubie au fader** = fin immédiate de la lubie
(vitesse externe ≠ de plus de 0,05 → `fault_stop closed_by: fader`, consigne
levée, cible `speed` libérée — sinon le final Titan pouvait sauter) ; la
vitesse rendue après une panne est **la dernière vitesse externe** (fader ou
page), plus un `restore` qui doublait la vitesse ; phantom = cible propre,
sans `pass` ; POI franchi avant START journalisé `poi_enter_ignored` (le
script et la page doivent envoyer START avant `route on`) ; tests du NODE
régisseur avec rclpy factice + noms de topics gravés côté vision (9 mutations
qui passaient inaperçues). Vérifié dans la sim : page `/scene` + vidéo +
visage servis, **bout en bout** texte tapé → persona mauvaisefoi → réplique
au transcript en 1,6 s (image vision rebâtie : il lui manquait `aiohttp`).

**Points ouverts, connus et acceptés (14/10)** :
- ⚠️ **Le CLI `ros2` perd des messages sur le PC de dev** (découverte DDS,
  erreurs multicast avec ~50 conteneurs) : la page et la télécommande
  (publieurs longue durée) passent, `ros2 topic pub -1` non — V-R3 envoie
  des salves et juge par l'effet (cf. operations.md).
- Si le **boîtier de faders ré-émet `route_speed` en continu**, il écrase
  l'arrêt de chaque lubie côté route_driver (dernier message gagne) : à
  vérifier à la première séance avec la vraie télécommande ; la page n'envoie
  qu'au changement.
- `chat_instruction` est **un seul emplacement** partagé page/régisseur : la
  fin d'une lubie (`""`) efface une consigne posée à la main ; péremption
  120 s silencieuse.
- `kill route_driver` pendant une lubie : il renaît à la vitesse du launch
  (0,5) → Didier roule pendant que la consigne le dit arrêté.
- La **page diag de chat_node** (`diag_port`, OFF par défaut) montre le vrai
  texte STT sous `garble`/`deaf` : ne pas l'ouvrir pendant une séance.
- `MicCapture` n'est pas sûr entre threads (course préexistante sur le
  toggle OFF ; le callback `chat_text` ne touche plus au micro).
- Le `feed` (transcript) est diffusé aux clients non authentifiés, comme
  `state` ; sans enjeu en sim.

Prochaine action : **V-R3 séance** (David au casque, page scène, persona
mauvaisefoi — textes des lubies et du persona à valider) et **vérification
en sim d'I1** (mouvement à la voix, CODE FAIT le 22/10 + revue adversariale
corrigée le même jour — cause latchée `route_state_cause`, « stop » toujours
republié, garde domaine 43 côté vision ; étude §13.11, limites listées là) ; puis **I0** (`etude-interaction` §9 : état de
mission).

**15/11 — Didier ne ment plus sur ses gestes** (branche `l2`, séance « fais le
tour de l'éléphant ») : un geste refusé par le régisseur (`no_tour`…), jeté par
le sélecteur de jeu ou resté sans réponse (borne 8 s) revient au chat comme
fin de geste ÉCHOUÉE, dite en personnage (`rehearsal/chat_move_reply`,
[`spec-aller-voir.md` §9.6](spec-aller-voir.md)). Le prompt dit aussi de
quels objets on peut faire le tour. Cause du « il y réfléchit » sans suite :
l'offre de la bouche mourait en silence, bloquée par l'arrêt de Didier de
120 s. Celui-ci était compté même pour un geste REFUSÉ (désormais rendu) et
pour un geste réussi juste avant. **TRANCHÉ par David le 15/11** : une demande de geste de la bouche n'est plus
un « arrêt de Didier » de 120 s (spec A1 §9), donc une tâche enchaîne ses
gestes. Restent la fatigue et le réfractaire « deplacement » de 10 s.
Vérification en sim à faire.
Verrous : aucun côté robot. Les verrous roues (test scénique, W1,
coup-de-poing) ne bougent pas : la sim ne qualifie rien côté sécurité.

### Onglet « Audio » de la page scène — CODE FAIT le 22/11 (branche `onglet-audio`)

Demande de David en séance : « je ne sais jamais si je suis branché et si le son entre et sort ».
Verdict 🟢/🟠/🔴 dans le bandeau et l'onglet « Audio » (micro et sortie réels, vumètre, « Didier
m'entend », « Didier parle », Tester le son, Re-détecter sans relancer la séance). Veille HÔTE
`machines/sim/banc-vision/audio_veille.py` (réutilise `audio_banc.py`), relayée par le pont
(`GET /api/audio`, sim seulement) — architecture : `packages/didier_web/README.md` § onglet Audio.
Tests gravés + mutations. **Essai de David en séance (22/11, 19h56) : défaut trouvé** — M50
connecté mais micro interne muet choisi (micro du casque écarté au silence) ; corrigé le soir même
(choix + verdict « casque connecté mais son micro n'est pas utilisé »), épreuve de fumée AU (10
contrôles, fausse veille). **Reste : revérifier avec le M50 ALLUMÉ** (verdict vert, vumètre sur la
voix, bip entendu) — il était éteint pendant la vérification de l'agent.

## Pistes en veille (pas urgentes, pas oubliées)

- **CAMÉRA DE PROFONDEUR — avis du 2026-11-11, rien d'acté.** Utile pour **mesurer** la
  distance des personnes (aujourd'hui estimée par la hauteur de boîte, fragile en occlusion
  partielle : `etude-suivi-personne.md`), séparer les personnes en foule, et voir **marches
  et bordures** si elle est inclinée vers le sol (le lidar 2D ne les voit pas). **Ne remplace
  PAS le lidar** : champ ~70-90° devant, la zone d'arrêt exige 360°. Côté Pi : RealSense /
  Orbbec envoient du brut à traiter (lourd, Pi 5 déjà chargé — charge **non mesurée** ;
  RealSense « Docker-only » sur la nouvelle distro, veille du 11/11) → déconseillé ;
  **OAK-D (Luxonis)** calcule profondeur ET détection sur la caméra, le Pi ne reçoit que
  « personne à X m, Y° » → seule option qui colle (Lite : 269 $ lus le 01/11 ; sans
  projecteur IR, faible dans le noir — à vérifier pour les salles sombres). **Déclencheur** :
  après lidar + A1, si la distance des personnes s'avère le maillon faible ; mesurer d'abord
  la charge CPU du Pi 5.

- **TRONC ARTICULÉ (tangage + roulis ±10-15°) — étude du 2026-10-25, rien d'acté** :
  [`etude-tronc.md`](etude-tronc.md). Recommandation : cardan + **2 vérins 24 V à
  potentiomètre, autobloquants** (100 € pièce, 300 N à 40 mm/s, lus le 25/10), commandés par
  le MDDS30 de rechange + un RP2040 ; ressorts de centrage en appoint ; respiration par un
  servo à part sur le PCA9685. Écartés : essuie-glaces (jeu, prix), servos et moteurs sans
  balais (réversibles : le buste tombe à la coupure), câbles/colonne souple (aucune preuve
  à 10-20 kg), pneumatique. **Cible = la v2 (concept triangle)** : ses 3 ancrages de
  vérins sous le cardan sont motorisés (3 vérins 100 mm à 110 €, étage élastique en série,
  ancrage bas z445→z468), schéma `pictures/tronc-v2-verins.svg`. ⚠️ Rouvre la décision
  « vérins à gaz passifs » du 16/07 — à trancher. **Révision du 25/10 (soir), §10 de
  l'étude** : vérins électriques trop lents pour l'expressivité (~25°/s contre 60-104°/s
  pour un humain détendu) → **2 moteurs réversibles rapides sur les axes du cardan +
  ressorts de centrage** (recommandé), ou vérins à gaz + 3 câbles (option, apporte la
  hauteur/respiration). **A RETENUE par David le 25/10** (mouvement > respiration) :
  schéma `pictures/tronc-v2-moteurs.svg` (colonne fixe, courroies 1:4, 4 ressorts,
  GO-M8010-6 ou Robstride 03). Reste : mesurer le bruit d'un moteur au banc.

- **COBOT DU COMMERCE SUR DIDIER — évalué le 2026-09-26, ÉCARTÉ.** Né d'une
  annonce AliExpress (bras collaboratif 6 axes, 5 kg, affiché **90,69 €**) que
  David a fait instruire « pour comprendre ». ⚠️ **Les 90,69 € sont un
  ACOMPTE** — le titre dit « prix d'acompte », la variante s'appelle
  « 5KG (Deposit) ». Le solde n'est **jamais** un champ de la page : vérifié,
  la fiche ne rend ses prix qu'en JavaScript (le HTML servi est une coquille),
  l'API `aeproductsourcesite` est fermée, l'annonce n'est pas indexée. Sur ce
  type d'annonce le prix s'obtient **par message au vendeur**, pas par lecture.
  **Ordre de grandeur réel** (comparables relevés le 26/09) : **10 356,82 €**
  (Acctek 5 kg / 922 mm, prix complet sur AliExpress DE), **8 100 $** (AUBO i5,
  Alibaba, à l'unité), jusqu'à 23 000 $ chez d'autres fournisseurs ⇒ **8 000 à
  15 000 € départ Chine**, + TVA 20 % et droits (~4,5 %) prélevés **sur le
  solde**, pas sur l'acompte.
  **Pourquoi c'est écarté — et ce n'est pas le prix** (datasheet AUBO i5s,
  modèle représentatif de la classe 5 kg) :
  ① **pic 2000 W** (200 W en moyenne) contre un **BMS Daly 30 A** sur 24 V,
  soit **720 W** au maximum que le pack laisse passer — via onduleur, ce pic
  appelle **~98 A** côté batterie. Pour situer : il vaut **4× toute la
  motorisation** du robot (2 × 250 W) ;
  ② l'alimentation est **100-240 V AC** ⇒ onduleur dans la caisse. Or la caisse
  **est l'enceinte acoustique** (`hardware/overview.md`) et le chantier
  ronflement a conclu le 30/08 « une seule batterie, **pas de référence
  secteur** » : l'onduleur rouvrirait exactement le verrou qu'on vient de
  fermer. **C'est rédhibitoire indépendamment de l'énergie** ;
  ③ **+39 kg** (bras 24 kg + control box 15 kg, 390×370×265 mm) sur un robot de
  50 kg — ce n'est plus adapter Didier, c'est refaire châssis, alim et
  motorisation autour du bras.
  **Ce qui passait, et qui surprend** : le **logiciel** (driver ROS 2 officiel
  `AuboRobot/aubo_ros2_driver`, plus un fork communautaire à branche Jazzy ; le
  cobot embarque son propre contrôleur temps réel, donc le tick 20 Hz de Didier
  suffit à lui envoyer des poses) et la **stabilité statique** (bras tendu avec
  5 kg au bout : ~137 N·m de moment de renversement ; à 89 kg de masse totale
  il ne faut qu'une demi-base de 16 cm). Le **dynamique** n'est pas instruit
  (3,4 m/s en bout d'outil, freinage du robot, scène en pente). Et la
  certification cobot **suppose une base FIXE** : cobot + base mobile + public
  sort du cadre ISO/TS 15066.
  ⭐ **La leçon réutilisable est un critère d'achat** : pour un bras sur Didier,
  ce qui décide n'est pas la charge utile mais l'**alimentation native**.
  Filtre à appliquer avant même de regarder un prix : **48 V DC** (pas de
  secteur, pas d'onduleur, pas de ronflement), pic **< 300 W** (le BMS 30 A est
  le plafond), masse **< 5 kg**.
  **Déclencheur de réveil** : un bras DC natif sous 300 W de pic — ou une
  refonte du pack et du BMS décidée pour une autre raison.

- **INVENTAIRE DU STOCK DE COMPOSANTS** — *3 vidéos dépouillées le 03/09* :
  `docs/hardware/inventaire-stock.md`. Motif du chantier : en deux heures, le
  stock avait démenti deux fois la liste de courses — les 74AHCT125 (achetés
  pour les rubans LED, ils règlent la piste *level shifter* laissée ouverte par
  l'incident visage du 13/07) puis les **PC817 DIP-4**, trouvés en quantité
  alors que l'étude s'apprêtait à les faire racheter. Acheter ce qu'on possède
  déjà coûte de l'argent, du délai, et **3,60 € de droits par catégorie** depuis
  juillet 2026.
  **Ce qui est fait — PASSE COMPLÈTE (03/09)** : dépouillement de **427 des 650
  images** d'une vidéo d'atelier de 10 min 50 s (muette) + une photo, en deux
  passes (130 images les plus nettes, puis les 297 restantes en lots temporels
  contigus — une sérigraphie illisible sur une image l'est parfois sur sa
  voisine). Table Markdown par famille : désignation, référence *lue*, boîtier,
  quantité minorante, repère, confiance. Le boîtier est bien la colonne qui
  décide. La nomenclature de l'odométrie y est confrontée ligne à ligne (§1.1) :
  4 lignes sur 12 deviennent des vérifications d'atelier, et le **RP2040-Zero**
  mérite un examen (des RP2040 en stock, mais aucun n'est un remplacement direct
  du plan de plaque). Deux pièces touchent d'autres chantiers : un **isolateur
  audio à transformateurs** (ronflement secteur) et un **BNO055 neuf**.
  **Plan de marquage et de rangement** : `docs/hardware/rangement-atelier.md`
  (établi 03/09, étiqueteuse Marklife P15).
  **DEUXIÈME ET TROISIÈME PASSES — le soir du 03/09**, David a refilmé les zones
  manquantes : une vidéo de **rattrapage** (7 min 39 → 161 images, préfixe `v2:`)
  et une vidéo **ciblée sur la boîte JST** (39 s → 31 images, préfixe `jst:`).
  Ajout méthode : filtre de **nouveauté par dHash** (un panoramique lent repasse
  sur la même scène pendant plusieurs secondes — sans ça on paie plusieurs fois
  la même étagère). Sur les JST, **deux agents aux lots recouvrants concordent**.
  **Ce que ça a levé** : ① la **boîte JST** — il existe bien des boîtiers
  **4 points (~25-35)** et **2 points (~40-55)** plus les embases mâles, donc la
  quantité des 3 lignes d'odométrie est couverte ; ② **`1N5819`** lu sur bande
  → rien à acheter ; ③ **`Teensy 3.2`** (version enfin lue) ; ④ le **bac de
  résistances existe** — ~20 sachets, **plusieurs centaines** de pièces ; ⑤ les
  « petites cartes bleues » sont des **cartes MCU/RP2040**, pas des alims.
  **Ce que ça n'a PAS levé, et pourquoi c'est instructif** : ⓐ **le PAS** — ni
  celui des JST (XH 2,5 vs Dupont 2,54 : indiscernables, et deux tailles
  cohabitent dans le même compartiment) ni celui des **borniers verts**, parce
  qu'**aucune des trois vidéos n'a jamais montré une règle dans le cadre** ;
  ⓑ les **valeurs** des résistances — 7 lisibles sur ~20 sachets, rubans tournés
  vers le fond, coupés par le cadre ou sous un doigt ; ⓒ les **céramiques**,
  toujours jamais filmées ; ⓓ tous les **contenants scellés**, refilmés fermés.
  **Leçon de tournage consignée** (§4) : la netteté ne suffit pas, c'est
  l'**orientation de l'étiquette** qui décide — plan fixe de 2 s, étiquette face
  caméra, règle dans le cadre dès qu'un pas compte. **Et ce qui est dans une
  boîte fermée ne se filme pas, ça s'ouvre.**
  ⚠️ **Garde-fou de synthèse ajouté** : les agents sont tenus aveugles au fichier
  (sinon ils « voient » ce qu'on leur suggère), donc **la synthèse doit
  confronter leurs rapports aux tables avant d'écrire**. Ça a évité de présenter
  comme neuf ce qui était acquis (alim USB, `DS3231`, `PCA9685`, Nano ELEGOO) et
  surtout deux **régressions** : les agents v2 ont dit « Cytron illisible » et
  « PCA9685 non lu » alors que la passe 1 les avait **lus** (`Cytron MDDS30`).
  Une passe plus récente n'est pas une passe mieux informée.
  **Suite, dans l'ordre** : (0) **ouvrir ce qui n'a jamais été ouvert** — colis
  scellés, boîtes Cytron, sachets ESD : c'est le seul travail qui *augmente*
  l'inventaire, et la vidéo n'y peut plus rien ; (1) **le test JST à 10 s** —
  enfoncer un contact de chaque casier dans un boîtier 4 points : s'il verrouille,
  trois lignes de commande tombent ; (2) **le pied à coulisse** sur les borniers
  verts ; (3) **refilmer le bac de résistances sachet par sachet**, ruban face
  caméra, pour chercher les 1,5 kΩ et 10 kΩ.
  **Bonne surprise structurelle** : tous les bacs ont un **porte-étiquette moulé
  d'origine, tous vides** — rien à acheter. Et le tri par famille existe déjà à
  la maille du bac : il n'y a quasiment pas de retri à faire, seulement à
  adresser.
- **INVENTAIRE DU ROBOT (le filmer)** — ouvert le 03/09, **PREMIÈRE PASSE FAITE
  le soir même** : `docs/hardware/robot-embarque.md` (vidéo de 3 min 05 s, 139
  images lues sur 185, 14 agents). Motif d'origine : le croisement de
  l'inventaire du stock avec les études avait déclaré « à acheter » deux pièces
  qui sont **sur le robot** — ReSpeaker XVF3800 et routeur 4G ; les trois
  gisements (stock / robot monté / pièces CAO) n'avaient jamais été posés comme
  tels. **Acquis de la passe** : références enfin lues du routeur
  (`TELTONIKA RUT9…`, qui manquait à `overview.md`), du driver roues
  (`SmartDrive 4.0 / DS40B`), du récepteur HF (`Shure BLX4`, 662-686 MHz), de
  l'« octaver » (**`TC HELICON`**, molette `GENDER` — ce n'est pas un simple
  octaveur, cf. chantier voix) et de toute la chaîne audio (Focal ICU S70,
  ampli Focal classe D, mixette `t.mix MicroMix 2USB`).
  ⚠️ **La vidéo montre le robot EN PIÈCES** : disque d'odométrie **déposé au
  sol**, pignons/jantes/chaîne démontés, panneaux de torse retirés → le test
  scénique au sol suppose d'abord un remontage et une revérification.
  **Restes, par ordre** : ① ~~étiquette `CHARGES LEAD ACID`~~ **RÉSOLU le soir
  même** — David a sorti l'appareil et l'a photographié : **Victron Blue Smart
  24 V/5 A**, `CHARGES LEAD ACID **OR LI-ION**`, il l'a basculé de `normal` en
  `li-ion` (`docs/pictures/charger-victron.jpg`). L'alerte tombe ; il reste une
  question de **justesse de charge** et une **incohérence dans `overview.md`**
  (« 18650, 8×5 » : un 8S NMC monte à 33,6 V, incompatible avec un chargeur
  24 V) → relever la tension réelle dans VictronConnect (Bluetooth, rien à
  démonter), compter les cellules en série, lire la chimie, vérifier le BMS ;
  ② demander pourquoi le disque d'odométrie est
  déposé ; ③ **compter les dents des pignons** (transmission par CHAÎNE, jamais
  documentée — sans le rapport de réduction l'odométrie sortira des distances
  fausses) ; ④ **refilmer la tête**, quasi absente des plans (donc ReSpeaker non
  observé, ce qui ne prouve rien). Post-mortem de l'erreur d'origine :
  `docs/hardware/croisement-etudes.md` §2.
- Calibrer `max_wheel_speed` réel (m/s à consigne 1.0) — mesurable à la
  caméra, distance/temps. Débloque le plafond de vitesse distant (web §2.3).
- Action ROS 2 `PlayAnimation` (les pistes roues des séquences passeront par
  cmd_vel_anim).
- Source unique des séquences JSON (côté robot, la télécommande interroge par
  service).
- Affiner l'URDF depuis les plans FreeCAD (~/Nextcloud/dev/didier/plans).
- Quirk latent à vérifier caméra un jour : en legacy, une paire [0,0] de
  séquence passe par update_cmd(0,0) → PWM au plancher MIN_PWM=5000 (rampage
  lent possible).
- Batterie : aucun capteur câblé — parqué vers le chantier élec (cartes PCB),
  décision télédiagnostic §8.
- ~~Micro réseau~~ — **SORTI DE LA VEILLE** : ReSpeaker XVF3800 acheté
  (66,39 €), **REÇU et testé au banc sur le Pi 5 le 26/08** (driverless UAC 2.0,
  16 kHz natif, 21 dB de SNR à 3 m, Whisper transcrit). Mesures et restes à
  faire : `hardware/overview.md` §Microphone. **DoA testée le 26/08 aussi**
  (`xvf_host`, build `rpi_64bit`). Restent : l'ÉCHO entier (half-duplex à
  implémenter, c'est ce qui a fait couper chat_node le 11/07) et le montage
  (découplage, ports acoustiques VERS LE BAS, offset d'azimut) — un chantier
  CAO à part entière.
- Détection d'obstacle (lidar 2D) — ⚠️ **périmé sur deux points depuis le 02/11 et le 18/11** : le
  C1 est commandé, et l'arrêt se juge sur 360° (voir `spec-A0-corps-sur.md` §2). Texte d'origine :
  RPLIDAR C1 repéré (68,99 €) et contraintes de
  conception consignées dans `hardware/overview.md` §Distance & obstacle sensing
  (2026-07-13, RIEN acheté). Le trou n'est PAS la distance à la personne (déjà
  résolue par la hauteur de silhouette) mais l'obstacle qui n'est pas la personne.
  Points clés : pas besoin de 360° (arc AVANT suffit, secteur occulté à masquer),
  plan de scan BAS, barrière d'obstacle **appliquée EN LIGNE** sur le Pi 4 dans la
  chaîne cmd_vel, CPU négligeable hors nav2. Pas avant la priorité 1 (test au sol) :
  c'est lui qui dira si l'opérateur au deadman suffit.
  ⚠️ **Argument corrigé le 27/08** : cette ligne disait « jamais sur le Pi vision —
  une sécurité qui dépend du wifi n'en est pas une ». Prémisse FAUSSE : une fois
  correctement câblé, **les deux Pi sont en RJ45 sur le routeur embarqué, seule la
  télécommande est en wifi**. Ce qui compte n'est pas le média mais **la manière de
  tomber** : un garde-fou qui est un FILTRE en ligne est fail-safe (on le tue, la
  chaîne casse, le deadman met les zéros en 400 ms) ; un garde-fou qui se contente
  de PUBLIER un veto ne l'est pas (on le tue, aucun veto n'arrive jamais, et le
  robot cesse de voir les obstacles **en silence**). Règle qui survit : **exiger un
  battement de cœur positif** (« vivant et voie libre »), jamais déduire la
  sécurité de l'absence de veto.
- Caméra CSI (nappe) à la place de la webcam USB — module IMX219 130° repéré et
  critères de tri consignés dans `hardware/overview.md` §Vision & camera
  (2026-07-13, RIEN acheté). Gain réel : la webcam plafonne à 16,7 fps alors que
  MediaPipe ne prend que 24 % de CPU. Trois coûts à ne pas oublier : la webcam
  EST le micro de chat_node V2 (→ micro USB à acheter), la nappe FPC traverserait
  le cou mobile (fatigue mécanique), et `cv2.VideoCapture` ne voit pas une CSI
  sur Pi 5 → libcamera/Picamera2 dans le conteneur vision. Ne pas lancer avant
  les priorités 0 et 1.
  **31/08 : un ESSAI devient possible sans rien décider.** Une carte OV5647 5 MP
  à objectif M12 vissé était sur l'étagère (15 broches) ; nappe **SC1129
  Standard–Mini 300 mm commandée ×2** (Gotronic, 2,95 € pièce — la 2ᵉ est la
  rechange : un FPC casse au connecteur en donnant une panne *intermittente*).
  Ce que l'essai tranche, et rien d'autre : libcamera monte-t-il dans le
  conteneur vision, quelle latence, et **quel FOV réel** (l'objectif paraît très
  bombé — si fisheye, la correspondance boîte→cap de `person_follower` cesse
  d'être linéaire ; le M12 vissé rend ça réparable pour ~5 €). Il ne tranche PAS
  l'achat : l'OV5647 reste le capteur écarté sur la basse lumière.
  Protocole : compter les contacts (15 / 22), `rpicam-hello --list-cameras`,
  puis FOV au mètre ruban (2·atan(L/2D)) — **webcam USB laissée branchée**, elle
  est le micro. À noter : le coût « micro perdu » s'allège, le ReSpeaker XVF3800
  est reçu et testé au banc (voir plus haut) — mais son montage et l'écho
  restent entiers, donc ce n'est pas encore une porte ouverte.
  **02/09 : emplacement choisi + module mesuré, le support CAO est recoté.**
  L'emplacement voulu : le bout de la plaque blanche imprimée sous la tête
  (2 trous libres). Module photographié sur la feuille millimétrée : carte
  ~36 × 36, entraxe des 4 trous **29,0 × 28,7 mm** — le `.scad` de
  `plans/supports/support-camera-csi/` (conçu pour l'IMX219 25 × 24 jamais
  acheté) est recoté, STL régénérés (commit plans f1fe038). Découverte
  bloquante : le **connecteur FFC est côté objectif** (bord haut), cas non
  couvert par la conception — le capot doit être échancré avant impression.
  Débloquant : 6 cotes au pied à coulisse, listées dans le README du support.
