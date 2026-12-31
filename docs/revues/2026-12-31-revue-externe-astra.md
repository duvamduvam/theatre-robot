# Revue externe du code par GPT-6 Astra : 31/12/2026

- **Commit relu** : `f77afdf4` (`origin/main`).
- **Modèle** : GPT-6 Astra (OpenAI), relecture adverse demandée par David. C'est l'analyse externe
  « après la migration » annoncée le 29/11 dans le [`README`](README.md).
- **Périmètre** : `packages/`, `machines/`, `deploy/`, hors tests, en huit lots relus séparément.
  Quatre repères cachés dans chaque lot ont tous été rendus : chaque fichier est arrivé entier.
- **Limite** : Astra n'a vu qu'un lot à la fois. Une protection écrite dans un autre lot lui manquait.
- **Résultat** : 91 constats. Réponses complètes : [texte intégral](2026-12-31-astra-texte-integral.md).
- **Contrôle** (Opus 5.6, même jour) : la colonne « Vérifié » dit ce qui a été fait.
  **R** = reproduit en exécutant le code du dépôt ; **L** = ligne relue, défaut réel ;
  **N** = réel mais atténué, voir la note ; **C** = déjà connu ou choix écrit ; **—** = pas encore
  contrôlé, à traiter comme une piste. Aucun essai en sim ni sur le robot.

## À corriger d'abord (chemin des roues du vrai robot)

1. **`wheels_node` meurt sans couper les roues** (2.1) : son `finally` ferme ROS sans `stop()`, et le
   garde local de 400 ms vit dans ce même processus. Processus tué ou figé : plus rien n'écrit zéro,
   et le PCA9685 garde sa dernière consigne (écrit dans `docs/hardware/overview.md`). Le `finally`
   couvre la sortie normale ; la mort brutale demande une coupure matérielle (refonte électrique).
2. **`Wheels.stop()` abandonne la roue droite** si l'écriture I²C de la gauche échoue (2.2).
3. **Un balayage lidar tout en NaN vaut « voie libre »** et nourrit le garde (1.2) ; même chose avec
   un incrément d'angle nul (1.3).
4. **`[NaN, NaN]` sur la piste roues devient `(1.0, 1.0)`** (1.1), que les contrôles NaN en aval ne
   voient plus. Le corps sûr garde ses plafonds, sa durée et sa zone d'arrêt.
5. **Le protocole caméra mesure mal l'arrêt** (8.5) : il compte depuis le dernier PWM, pas depuis la
   coupure. Un arrêt 5 s après la perte de liaison peut s'afficher « 100 ms ». À corriger AVANT de
   s'en servir pour autoriser un roulage.
6. **Déploiement** : une compilation ratée efface la sentinelle et l'ancien code démarre (8.3) ;
   `compose-up-pi.sh` rend un succès quand Docker échoue (8.12) ; le conteneur robot n'a pas le
   `stop_signal: SIGINT` de la sono et de la télécommande (8.2).

## Les 91 constats

### Lot 1 : roues et corps sûr

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 1.1 | critique | Payload NaN changé en avance pleine | `didier_drive/wheels_payload.py:47` | R |
| 1.2 | critique | Balayage tout NaN = espace libre | `didier_corps_sur/balayage.py:111` | R |
| 1.3 | critique | Géométrie de scan dégénérée acceptée | `didier_corps_sur/balayage.py:106` | R |
| 1.4 | majeur | Consigne ancienne redatée au traitement | `didier_drive/twist_deadman_node.py:89` | L |
| 1.5 | majeur | Arrêt d'urgence déjà actif ignoré au redémarrage | `didier_corps_sur/garde.py:85` | C (T84) |
| 1.6 | majeur | Le deadman s'arrête sans publier zéro | `didier_drive/twist_deadman_node.py:110` | N : `Wheels.check_stop` coupe à 400 ms |
| 1.7 | majeur | Avance interdite publiée avant son zéro | `didier_corps_sur/moteur.py:190` | L |
| 1.8 | majeur | `duree_max_mouvement_s: 0` accepté en réel | `didier_corps_sur/reglages.py:204` | L ; le YAML du robot vaut 4 s |
| 1.9 | majeur | Battement tardif efface la perte du superviseur | `didier_corps_sur/garde.py:120` | L ; sans effet tant que `exige: false` |
| 1.10 | majeur | `rosidl_default_generator` sans « s » | `theatre_interfaces/package.xml:12` | L |

### Lot 2 : cœur, lib, sono

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 2.1 | critique | Sortie ou mort de `wheels_node` sans coupure | `didier_core/nodes/wheels_node.py:67` | L |
| 2.2 | critique | Erreur I²C à gauche : droite jamais coupée | `didier_core/actions/wheels.py:157` | R |
| 2.3 | critique | Consigne retardée réarme les 400 ms | `didier_core/nodes/wheels_node.py:38` | L (même cause que 1.4) |
| 2.4 | majeur | Durée jouée différente de la durée validée | `didier_core/sequences/animation_manager.py:274` | L |
| 2.5 | majeur | Track rejoue un mouvement déjà dépassé | `didier_core/sequences/track.py:86` | R |
| 2.6 | majeur | Servo : consigne 1 devient 99 | `didier_core/actions/servo.py:171` | R |
| 2.7 | majeur | Servo : NaN devient 99 | `didier_core/actions/servo.py:173` | R |
| 2.8 | majeur | Un azimut NaN bloque le regard en butée | `didier_core/move/gaze_control.py:317` | R |
| 2.9 | majeur | Animations et servos sur l'heure murale | `dadou_utils_ros/utils/time_utils.py:16` | L |
| 2.10 | majeur | Position servo 0 jamais publiée | `didier_core/sequences/animation_manager.py:414` | C (gardé exprès, commenté) |
| 2.11 | majeur | `max_ang` NaN dépasse le plafond du suivi | `didier_core/move/follow_control.py:110` | — (sim seulement) |
| 2.12 | majeur | Coupure de relais ratée, jamais retentée | `sono_core/logique.py:89` | L |
| 2.13 | majeur | Impulsions de relais cumulées sans plafond | `sono_core/logique.py:123` | L |

### Lot 3 : télécommande et contrats

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 3.1 | critique | Fader laissé hors centre : roule sans opérateur | `telecommande_core/logique.py:363` | C (homme-mort abandonné par David) |
| 3.2 | critique | Deux contacts rapides : « va là » non choisi | `telecommande_core/logique.py:598` | L |
| 3.3 | critique | STOP puis Envoyer du même lot relance une animation | `telecommande_core/logique.py:353` | L |
| 3.4 | critique | Trame de faders répétée jugée fraîche | `telecommande_core/pilotes/serie.py:158` | L |
| 3.5 | critique | Consignes roues gardées dans une file de 10 | `telecommande_core/ros.py:22` | — (même famille que 1.4) |
| 3.6 | majeur | STOP du gant tenu au branchement ignoré | `telecommande_core/pilotes/serie.py:213` | C (choix écrit ; à revoir pour STOP) |
| 3.7 | majeur | État du corps illisible affiché « Arrêté, GO » | `telecommande_core/logique.py:259` | L (décodage) |
| 3.8 | majeur | Accusé de STOP venant d'un ancien arrêt | `telecommande_core/logique.py:292` | C (limite écrite) |
| 3.9 | majeur | Calibration tactile croisée acceptée | `telecommande_core/reglages.py:102` | — |
| 3.10 | majeur | JSON très imbriqué fait tomber le nœud | `theatre_contrats/corps_etat.py:625` | R (`RecursionError`) |

### Lot 4 : jeu (domaine 43, sim seulement)

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 4.1 | critique | Superviseur perdu : déplacement engagé non coupé | `didier_jeu/selecteur.py:1764` | L |
| 4.2 | critique | Avance après pivot sans revoir la personne | `didier_jeu/selecteur.py:823` | L |
| 4.3 | critique | Homonyme à roues retiré avant le contrôle des doublons | `didier_jeu/repertoire.py:89` | L |
| 4.4 | critique | Issue d'un ancien geste prise pour la nouvelle | `didier_jeu/selecteur.py:817` | L |
| 4.5 | majeur | « Ignore » ou délai : suivi effacé, sans arrêt | `didier_jeu/selecteur.py:1095` | — |
| 4.6 | majeur | Route OFF ne désarme pas la reprise | `didier_jeu/selecteur.py:755` | L |
| 4.7 | majeur | Mesures datées à la réception | `didier_jeu/jeu_node.py:261` | — |
| 4.8 | majeur | Bug lancé à la main sous corps verrouillé | `didier_jeu/selecteur.py:1492` | — |

### Lot 5 : pont web

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 5.1 | critique | STOP : la manette tenue réémet au cycle suivant | `didier_web/static/app.js:71` | L ; pilotage web éteint sur le robot |
| 5.2 | critique | `drive_enabled` accepté hors domaine 43 | `didier_web/web_bridge_node.py:176` | N : éteint par défaut, usage réel prévu après protocole caméra |
| 5.3 | critique | Sans token, commandes ouvertes au réseau | `didier_web/launch/web.launch.py:33` | L ; aucun token trouvé dans `deploy/`, `machines/robot`, `didier_bringup` |
| 5.4 | critique | Commande web retardée jugée fraîche | `didier_web/web_protocol.py:304` | — |
| 5.5 | majeur | Heartbeat tardif garde l'écriture | `didier_web/web_protocol.py:717` | — |
| 5.6 | majeur | Lectures disque dans la boucle qui envoie zéro | `didier_web/api_lecture.py:37` | — |
| 5.7 | majeur | Plafonds NaN ou négatifs acceptés | `didier_web/web_bridge_node.py:177` | L |
| 5.8 | majeur | Expression mal formée tue le fil ROS, pas le web | `didier_web/apercu_lumieres.py:231` | — |
| 5.9 | majeur | Validation des roues : zéro ancien accepté | `didier_web/validation_sim.py:274` | — |
| 5.10 | majeur | Journal illisible = « sans erreur » | `didier_web/validation_sim.py:111` | — |
| 5.11 | majeur | Séquence illisible arrête le nœud d'édition | `didier_web/data_edit.py:172` | — |
| 5.12 | majeur | « Échec » annoncé alors que le fichier est remplacé | `didier_web/data_edit.py:382` | — |
| 5.13 | majeur | Vidéo morte affichée comme vivante | `didier_web/static/commun.js:457` | — |

### Lot 6 : vision et parole

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 6.1 | majeur | Personne datée après l'inférence | `didier_vision/nodes/person_tracker_node.py:463` | L |
| 6.2 | majeur | `ema_alpha` non borné | `didier_vision/tracking/target_picker.py:131` | — |
| 6.3 | majeur | La désignation peut passer à un autre passant | `didier_vision/tracking/target_picker.py:276` | L (voisin de T234) |
| 6.4 | majeur | Geste publié après chat OFF | `didier_vision/ai/conversation.py:768` | — |
| 6.5 | majeur | Budget de 180 s non contrôlé au départ | `didier_vision/ai/move_task.py:357` | — |
| 6.6 | majeur | Outil au JSON illisible peut donner « go » | `didier_vision/ai/llm_stream.py:102` | L (rend `{}`) |
| 6.7 | majeur | Arrêt du chat bloqué par un sous-processus | `didier_vision/audio/mic.py:142` | — |
| 6.8 | majeur | `aplay` absent : la voix meurt en silence | `didier_vision/audio/playback.py:128` | — |
| 6.9 | majeur | Émotion mal typée tue la conversation | `didier_vision/ai/performance.py:113` | — |
| 6.10 | majeur | Écrêtage négatif du micro non vu | `didier_vision/audio/mic.py:53` | R |
| 6.11 | majeur | Réflexion d'une ancienne personnalité publiée | `didier_vision/nodes/reflection_node.py:520` | — |
| 6.12 | majeur | Diagnostic ouvert à tout le réseau | `didier_vision/nodes/chat_node.py:588` | — (éteint par défaut) |
| 6.13 | mineur | `banc_t202` lit `_ravise`, qui n'existe pas | `didier_vision/tools/banc_t202.py:89` | L |

### Lot 7 : répétition et sim (domaine 43)

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 7.1 | critique | Fader réémis : la route repart sous arrêt vocal | `didier_rehearsal/director.py:566` | L (côté régisseur) |
| 7.2 | critique | Odométrie NaN fait tourner Didier | `didier_rehearsal/route.py:375` | — |
| 7.3 | critique | `enabled:=true` réappliqué à chaque relance | `didier_rehearsal/launch/rehearsal.launch.py:79` | — |
| 7.4 | critique | Cause « cmd » n'annule pas les relances | `didier_rehearsal/director_node.py:486` | — |
| 7.5 | critique | `max_lin` négatif dépasse le plafond absolu | `didier_rehearsal/route.py:317` | R (borne) |
| 7.6 | majeur | Odométrie datée à la réception | `didier_rehearsal/route_driver_node.py:187` | — |
| 7.7 | majeur | Arrêt levé avant que l'ordre parte | `didier_rehearsal/director_node.py:945` | — |
| 7.8 | majeur | « Go » sous panne dépasse le fader | `didier_rehearsal/director_node.py:711` | L |
| 7.9 | majeur | Gardien absent : processus gelé pour toujours | `didier_rehearsal/process_faults.py:82` | — |
| 7.10 | majeur | Pannes périmées exécutées après la séance | `didier_rehearsal/director.py:173` | — |
| 7.11 | majeur | Commande de relais mal typée tue le nœud | `didier_rehearsal/fault_relay_node.py:82` | — |

### Lot 8 : machines et déploiement

| # | Gravité (Astra) | Constat | Où | Vérifié |
|---|---|---|---|---|
| 8.1 | critique | Superviseur non exigé sur le robot | `machines/robot/corps_sur.yaml:80` | C (obligatoire avant la rue, écrit au-dessus) |
| 8.2 | critique | Pas de `stop_signal: SIGINT` sur le robot | `machines/robot/docker/arm/docker-compose-arm.yml` | L ; effet à mesurer sur le Pi |
| 8.3 | majeur | Compilation ratée, ancien code lancé | `machines/robot/scripts/launch-ros-in-docker.sh:23` | L (robot relu ; mêmes lignes citées pour les autres machines) |
| 8.4 | majeur | Déploiement pendant que la pile tourne | `deploy/roles/synchronise/tasks/main.yml:107` | — |
| 8.5 | majeur | Le protocole caméra mesure mal l'arrêt | `machines/robot/scripts/validate-cmdvel-protocol.sh:46` | L |
| 8.6 | majeur | NaN jugé « roues à zéro » | `machines/sim/bugs_verdicts.py:263` | R |
| 8.7 | majeur | Un zéro tardif valide l'intervalle d'avant | `machines/sim/bugs_verdicts.py:357` | — |
| 8.8 | majeur | Mesures absentes = distances validées | `machines/sim/validate-corps-sur.sh:473` | — |
| 8.9 | majeur | Verrou de sim perdu, la fumée continue | `machines/sim/fumee/banc.py:242` | — |
| 8.10 | majeur | Rapatriement refusé, fichiers déjà modifiés | `deploy/rapatrier_editions.py:214` | L |
| 8.11 | majeur | Conteneur vision jamais relancé | `machines/vision/docker/arm/docker-compose-arm.yml` | L (aucun `restart:`) |
| 8.12 | majeur | Échec de Docker rendu comme un succès | `deploy/templates/scripts/compose-up-pi.sh:29` | L |
| 8.13 | majeur | Mot de passe public de MediaMTX | `machines/vision/mediamtx/mediamtx.yml:21` | — (usage actuel à confirmer) |

## Trois causes qui reviennent

- **NaN** : `max(bas, min(haut, NaN))` rend la borne haute. Une seule fonction de bornage qui refuse le
  non fini, dans `theatre_contrats`, règle 1.1, 2.7, 2.8, 5.7 et 7.2 au même endroit.
- **Fraîcheur** : l'âge se compte depuis la réception, jamais depuis l'émission (1.4, 2.3, 3.5, 4.7,
  5.4, 6.1, 7.6). À traiter par une décision unique, pas nœud par nœud.
- **Contrôles qui passent au vert sans mesure** (5.9, 5.10, 8.5 à 8.8) : l'absence de donnée doit
  faire échouer l'épreuve.
