"""Noms de topics du parc Didier — TOUJOURS relatifs (jamais de « / » initial).

Pourquoi relatifs : au lot L1b, chaque robot aura son namespace (`/didier/…`) ;
un nom absolu y échapperait. Sans namespace (situation actuelle), un nom
relatif se résout à l'identique (`vision/person` -> `/vision/person`) : passer
de l'absolu au relatif ne change RIEN sur le fil aujourd'hui.

Les organes (organs.py) sont aussi des topics : ils sont ré-exportés ici pour
qu'un consommateur trouve TOUS les noms de topics au même endroit.
"""

from theatre_contrats.organs import (  # noqa: F401  (ré-export voulu)
    AUDIO, FACE, LEFT_ARM, LEFT_EYE, NECK, RELAY, RIGHT_ARM, RIGHT_EYE,
    ROBOT_LIGHTS, WHEELS,
)

# ---------------------------------------------------------------- StringTime hors organes
ANIMATION = 'animation'
# État d'activité des animations (arbitrage amont, étude 2026-07-12 côté robot :
# docs/etude-arbitrage-actionneurs.md). Publié LATCHÉ par animations_node
# (qos.latched() des DEUX côtés — un abonné volatile ne reçoit pas l'état) :
# msg = json.dumps(nom de la séquence en cours) ou json.dumps("") au repos.
# Consommé par les comportements autonomes (gaze côté robot, chat côté vision)
# qui se taisent tant qu'une séquence a la main sur visage + tête.
ANIMATION_STATE = 'animation_state'
EXPRESSION = 'expression'
# StringTime volatile, la bouche (chat_node) -> le visage (lights_node, face_sim_node) : Didier parle.
# msg = json.dumps(True), time = durée de sécurité en ms (la bouche s'arrête seule au bout), ou
# json.dumps(False). Ne touche que la zone bouche du visage : ni yeux, ni servos, ni roues (T198).
BOUCHE = 'bouche'
# Lumières de SCÈNE (appareil lights), à ne pas confondre avec ROBOT_LIGHTS.
LIGHTS = 'lights'
SPEAK = 'speak'
SYSTEM = 'system'

# ---------------------------------------------------------------- perception (Pi vision -> robot)
# geometry_msgs/PointStamped, x=azimut [-1..1], y=élévation [-1..1],
# z=confiance [0..1] ; silence = personne perdue. GELÉ (gaze_follower).
VISION_PERSON = 'vision/person'
# geometry_msgs/PointStamped, x=azimut, y=HAUTEUR de silhouette [0..1] (proxy
# de distance), z=confiance ; silence = perdue. Consommé par person_follower
# et reflection_node.
VISION_PERSON_BOX = 'vision/person_box'
# StringTime VOLATIL, JSON (theatre_contrats.personnes) : toutes les personnes de l'image (T282). Lu par objets_node.
VISION_PERSONNES = 'vision/personnes'
# std_msgs/String '<hostname> uptime=<s>s' toutes les 5 s : preuve de vie du Pi vision.
VISION_STATUS = 'vision/status'
# StringTime COMMANDE (volatile, pas latché), JSON "on" | "off" : « on » verrouille le suivi sur la
# personne centrée (« c'est moi »), « off » rend le regard libre. Lu par person_tracker_node ; écrit
# par la télécommande (touches C'EST MOI / REGARD LIBRE du gant, lot L4a-2). Topic ancien, nommé ici.
# En sim, person_follower y écrit aussi {"azimut": x} : la personne vue là (T241, designation.py).
DESIGNATE = 'designate'

# ---------------------------------------------------------------- suivi aux roues (spec-suiveur-sim.md §3)
# `follow` : StringTime COMMANDE volatile, "on" | "off" (JSON ou brut), lue par person_follower. Écrite
# par la page scène en SIM SEULEMENT (whitelist de répétition du pont web).
FOLLOW = 'follow'
# StringTime COMMANDE volatile, "on" | "off", lue par route_driver (didier_rehearsal.contracts.ROUTE_CMD_TOPIC,
# même chaîne gravée par test). Ici pour « suis-moi » dit ou tapé (§3 ter) : chat_node n'y écrit que "off".
ROUTE = 'route'
# StringTime LATCHÉ (qos.latched() des DEUX côtés), écrit par person_follower SEUL, brut comme
# `route_state` : "on" | "off" | "attente" (demande gardée 5 s au plus, le temps que la route soit coupée),
# l'état réel du suivi — la page montre cet état, jamais le dernier clic.
FOLLOW_STATE = 'follow_state'
# StringTime LATCHÉ (qos.latched() des DEUX côtés), écrit par person_follower SEUL, brut : ce que Didier fait
# pendant le suivi, ou la cause de la dernière coupure ou du dernier refus (spec §3 bis, règle 7). Un texte
# à montrer tel quel, jamais à interpréter : l'état se lit sur follow_state.
FOLLOW_INFO = 'follow_info'
# StringTime LATCHÉ, écrit par route_driver (didier_rehearsal.contracts.ROUTE_STATE_TOPIC, même chaîne
# gravée par test) : "on" | "off" | "goto" | "arrived". person_follower le lit : il partage
# `cmd_vel_follow` avec la route, jamais les deux à la fois.
ROUTE_STATE = 'route_state'

# ---------------------------------------------------------------- sélecteur de jeu (lot A1, SIM-ONLY)
# Contrat : docs/spec-A1-selecteur-de-jeu.md §4 (mono-dépôt). Producteur ou
# consommateur côté robot : packages/didier_jeu (refus hors domaine 43).
# StringTime JSON, page scène -> sélecteur : {"cmd": "va_la"|"joue_avec"|
# "ignore"|"reviens"|"plus_lent"|"stop"|"go", "cible"?, "presence": true} ;
# la page renvoie {"presence": true} à 2 Hz tant qu'elle est visible (battement). La télécommande
# écrit les mêmes ordres SANS `presence` (D23, 30/11).
JEU_CONSOLE = 'jeu/console'
# StringTime LATCHÉ (qos.latched() des DEUX côtés), sélecteur -> page scène :
# {"action", "cible", "pourquoi", "t_ms", "fin_prevue_ms"} ; {"action": "rien"} au repos.
JEU_INTENTION = 'jeu/intention'
# StringTime, sélecteur -> régisseur : MÊME payload que rehearsal/chat_move, plus `dit_a` sur go et gestes de David (T207)
# (le régisseur y est abonné par défaut, sans remap, lot L5-3).
JEU_CHAT_MOVE = 'jeu/chat_move'
# StringTime volatile : une ligne du journal JSONL du sélecteur par message
# (format boîte noire, theatre_contrats.journal), pour la page scène.
JEU_JOURNAL = 'jeu/journal'
# Improvisation (lot I0, étude docs/etudes/etude-improvisation.md §3.2 et §4.1) : forme des
# payloads, encodeurs et décodeurs dans theatre_contrats/impro.py.
# StringTime VOLATILE (un vieux « on » rejoué ne doit jamais rallumer l'impro), page scène ou
# télécommande -> sélecteur : "on" | "off" (JSON ou brut, comme `route`).
JEU_IMPRO = 'jeu/impro'
# StringTime LATCHÉ (qos.latched() des DEUX côtés), écrit par le sélecteur SEUL :
# {"impro": "on"|"off", "cause", "t_ms"} — la page n'affiche que cet état, jamais le dernier clic.
JEU_IMPRO_STATE = 'jeu/impro_state'
# StringTime VOLATILE, réflexion (scénariste) -> sélecteur : {"quoi": "s_arreter"|"jouer", "cible": "<id>"|null,
# "pourquoi"[, "n", "geste"]} ; une PROPOSITION que le sélecteur pèse et peut refuser.
JEU_PROPOSITION = 'jeu/proposition'
# StringTime LATCHÉ, écrit par le sélecteur SEUL : la palette du geste composé, {"visage": {nom: ce qu'on
# voit}, "lumieres": {…}, "son": {…}} — les seuls noms que le scénariste connaisse.
JEU_REPERTOIRE = 'jeu/repertoire'

# ---------------------------------------------------------------- tableau des objets (lot O0)
# StringTime LATCHÉ (qos.latched() des DEUX côtés), écrit par didier_perception/objets_node
# (SEUL écrivain) : ce que Didier sait des objets en ce moment — forme et encodage dans
# theatre_contrats/objets.py, étude docs/etudes/etude-objets-vus-et-carte.md §6. Lu par la
# bouche, la réflexion, le sélecteur de jeu et la régie, qui désignent un objet par son `id`.
SCENE_OBJETS = 'scene/objets'
# Partenaire de scène (lot T101, 15/12) — forme et règles dans theatre_contrats/partenaire.py :
# `scene/partenaire`, StringTime JSON {"x", "y", "repere", "t_ms"}, sa position (en sim seulement
# dans ce lot), lue par objets_node ; `sim/partenaire_cmd`, StringTime JSON {"dx", "dy"}, SIM
# SEULEMENT : la direction tenue aux flèches de la page scène (pont web -> partenaire_sim_node).
SCENE_PARTENAIRE = 'scene/partenaire'
SIM_PARTENAIRE_CMD = 'sim/partenaire_cmd'

# ---------------------------------------------------------------- état du corps (lot S2a, 27/11)
# StringTime LATCHÉ (qos.latched() des DEUX côtés, profondeur 1), écrit par le sélecteur de jeu
# (didier_jeu, SEUL écrivain) : ce que le corps fait et pourquoi, en une phrase — forme, règle et
# encodage dans theatre_contrats/corps_etat.py, spec docs/spec-S2-le-corps-raconte.md §2.
# Republié à chaque changement et au plus tard toutes les 2 s. Lu par la page scène (et, au lot
# S2b, par la bouche et la réflexion).
CORPS_ETAT = 'corps/etat'

# ---------------------------------------------------------------- catalogue + version (lot L1c)
# StringTime LATCHÉ (qos.latched() des DEUX côtés), publié par catalogue_node
# (didier_web) : msg = JSON de l'objet des 7 familles {faces, audios, animations,
# relays, robot_lights, visuals, playlists}. Republié seulement quand il change (L1d : écrire
# un fichier suffit). Sert la télécommande même sans pont web.
CATALOGUE = 'catalogue'
# StringTime LATCHÉ, même nœud : msg = json.dumps du sha git déployé (suffixe
# "-dirty" si l'arbre de travail l'était au rsync) ou "dev" (sim, pas de fichier).
DEPLOY_SHA = 'deploy_sha'

# ---------------------------------------------------------------- édition à travers le robot (lot L1d)
# Spec : docs/spec-L1-contrats-donnees.md, « L1d », décisions 1 et 2. StringTime, qos.volatile(10)
# des DEUX côtés, JAMAIS latché : une demande rejouée à un écrivain redémarré réécrirait une
# vieille retouche. Demande (msg = objet JSON ≤ 131 072 octets) : {id, kind, mode, name,
# content, base_sha256?} ; écrivain = data_edit_node (didier_web), désactivé par défaut.
DATA_EDIT = 'data_edit'
# Verdict, vu de TOUS (page, journal, rechargement à chaud) : {id, ok, code, detail, kind,
# name, mode, sha256, sauvegarde, avertissements}. animations_node, lights_node, face_sim et
# leds_sim_node s'y abonnent pour relire ce qui vient d'être écrit.
DATA_EDIT_RESULT = 'data_edit_result'

# ---------------------------------------------------------------- porte sim (lot L1d-2)
# Spec : « L1d », décisions 7 bis et 7 ter. StringTime, qos.volatile(10) des deux côtés.
# Verdict de l'observateur validation_sim_node (sim SEULEMENT, domaine 43) : {kind, name, ok,
# code, detail} (+ id pour une demande de validation des roues).
VALIDATION_SIM = 'validation_sim'
# Demande {id, name} du bouton « Valider les roues pour le robot » (page scène, L1d-3) :
# acceptée seulement si la version actuelle a été jouée jusqu'au bout en sim. Avec {avis, note} en plus :
# l'avis de David sur un bug joué (lot B2 bis, theatre_contrats.bugs_joues).
VALIDATION_SIM_DEMANDE = 'validation_sim_demande'
# Refus de jouer une piste roues non validée, publié par animations_node sur le robot :
# {name, raison: "non_validee_sim"} ; le reste de la séquence joue.
ROUES_REFUSEES = 'roues_refusees'

# ---------------------------------------------------------------- corps sûr (lot A0)
# Spec : docs/spec-A0-corps-sur.md §3.2. Producteur ou consommateur côté robot :
# packages/didier_corps_sur (corps_sur_node), placé AVANT twist_mux sur les trois entrées
# autonomes des roues ; la télécommande (cmd_vel_remote) n'y passe pas.
# sensor_msgs/LaserScan, lidar (pilote réel sllidar_ros2 ou pont Gazebo pont_lidar) -> corps sûr ;
# le corps sûr s'y abonne en best effort, profondeur 1 (seul le plus récent compte).
SCAN = 'scan'
# std_msgs/Bool, qos.volatile(10) : l'arrêt d'urgence, vrai = arrêté. AUCUN éditeur à ce jour (W1). Même
# chaîne que le verrou de didier_drive/config/twist_mux.yaml. Lu par twist_mux, le corps sûr et, depuis
# T177, animations_node (coupe et refuse les séquences) et chaque servo_node (se fige).
E_STOP = 'e_stop'
# geometry_msgs/Twist, corps sûr -> twist_mux : les SORTIES filtrées des trois demandes
# cmd_vel_anim (prio 10), cmd_vel_follow (prio 20), cmd_vel_web (prio 50). Un canal est muet
# tant que sa demande l'est : jamais de consigne propre, sauf le zéro anticipé (nul).
CMD_VEL_ANIM_SUR = 'cmd_vel_anim_sur'
CMD_VEL_FOLLOW_SUR = 'cmd_vel_follow_sur'
CMD_VEL_WEB_SUR = 'cmd_vel_web_sur'
# std_msgs/Empty, best effort profondeur 1 : battement du superviseur, écouté par le corps sûr
# (`superviseur.exige`, faux sur le robot et en sim). PERSONNE ne le publie : la télécommande l'a
# fait de L4a-2 à L4c ; retiré par la décision de David du 30/11 (D23, docs/tickets.md).
SUPERVISEUR_BATTEMENT = 'superviseur/battement'
# StringTime LATCHÉ (qos.latched() des DEUX côtés), JSON publié à chaque changement :
# {etat, cause, zone, d_min_m, vue, superviseur, temoin, terrain} (spec §5.7).
CORPS_SUR_ETAT = 'corps_sur/etat'
# std_msgs/Empty, fiable profondeur 10 : lève un VERROU si sa cause a disparu (spec §5.6).
CORPS_SUR_REARMER = 'corps_sur/rearmer'

# ---------------------------------------------------------------- appareils du parc (lot L3a)
# Spec : docs/spec-L3-gabarit-sono.md §2, décisions 9 à 12 ; registre et enveloppe d'état dans
# theatre_contrats/appareils.py. Un appareil tourne sous le namespace du robot, ses topics sont
# préfixés par son nom. Sono : StringTime qos.volatile(10) des deux côtés pour les ORDRES —
# `sono/audio` = chemin relatif d'un audio du manifeste ou "stop" (même forme que `audio` du
# robot), `sono/relais` = nom d'un relais de machines/sono/sono.yaml ou "stop" ; `sono/etat` =
# l'enveloppe d'état, StringTime LATCHÉ (qos.latched() des DEUX côtés).
SONO_AUDIO = 'sono/audio'
SONO_RELAIS = 'sono/relais'
SONO_ETAT = 'sono/etat'

# ---------------------------------------------------------------- séance du régisseur (lot L4a)
# Producteur : didier_rehearsal (domaine 43 seulement aujourd'hui) ; lus et écrits ici pour que la
# télécommande n'en dépende pas. Chaînes gravées avec didier_rehearsal.contracts (test du cœur).
# `rehearsal/cmd` : StringTime, "start" | "stop" | "abort" (la télécommande n'envoie que "start").
# `rehearsal/state` : StringTime LATCHÉ, JSON {"seance": "attente"|"en_cours"|"terminee", "arret_vocal",
# "curseur_a_zero" (curseur de vitesse de David à 0), "arret_david" (arrêt vocal posé par David, T207)} ; seance.py.
REHEARSAL_CMD = 'rehearsal/cmd'
REHEARSAL_STATE = 'rehearsal/state'

# ---------------------------------------------------------------- voix et points d'intérêt du régisseur (L5-2b)
# Contrat seul depuis L5-2b (D4, ex-didier_rehearsal.contracts) : le régisseur et le sélecteur de jeu
# les lisent ici. SIM-ONLY (domaine 43). `rehearsal/chat_move` : StringTime JSON, la bouche
# (chat_node) -> sélecteur, qui la relaie au régisseur sur jeu/chat_move (L5-3), et -> régisseur, qui
# n'en retient que le « stop » de David (T190) ; `rehearsal/chat_move_reply` : StringTime JSON
# VOLATILE, réponse du régisseur ou du sélecteur à une demande — forme des deux et règle de lecture dans
# theatre_contrats/chat_move.py. `rehearsal/poi_event` : StringTime JSON {"poi": nom, "event":
# "enter"|"exit", "distance": m}, publié par route_driver ; un « enter » déclenche les éléments de
# scénario `t: poi` (R3), le sélecteur s'en sert aussi.
REHEARSAL_CHAT_MOVE = 'rehearsal/chat_move'
REHEARSAL_CHAT_MOVE_REPLY = 'rehearsal/chat_move_reply'
REHEARSAL_POI_EVENT = 'rehearsal/poi_event'

# ---------------------------------------------------------------- télécommande (lot L4a)
# Appareil du parc (registre, theatre_contrats/appareils.py) : `telecommande/etat` = l'enveloppe
# d'état commune, StringTime LATCHÉ ; elle ne reçoit AUCUN ordre (témoins `liaison` et `manche`).
# `telecommande/sim/toucher` : SIM SEULEMENT, StringTime JSON {"x", "y"} en pixels de l'écran
# 480 x 320 — un toucher d'essai (le pilote `sim` ; refusé hors domaine 43 par le gabarit).
# Lot L4b, SIM SEULEMENT aussi : `telecommande/sim/manche`, StringTime JSON — la position du manche
# d'essai, en [-1, 1] : {"x", "y"} (boîtier) ou {"gauche", "droite"} (faders), selon le modèle des
# réglages ; s'en taire = manche muet. `telecommande/sim/figer`, StringTime JSON {"ms"} : le prochain
# rendu de l'écran simulé bloque `ms` millisecondes (l'épreuve « rendu bloqué »).
TELECOMMANDE_ETAT = 'telecommande/etat'
TELECOMMANDE_SIM_TOUCHER = 'telecommande/sim/toucher'
TELECOMMANDE_SIM_MANCHE = 'telecommande/sim/manche'
TELECOMMANDE_SIM_FIGER = 'telecommande/sim/figer'
# `ticket` : StringTime, télécommande -> pont web (« Noter un problème », décision 15 de la spec L4) : un
# texte, que le pont écrit par didier_web/tickets.py avec l'origine `telecommande`. Écrit au lot L4c.
TICKET = 'ticket'
# geometry_msgs/Twist, télécommande -> twist_mux (priorité 100, délai 0,5 s ; PAS de corps sûr ni de
# filtre) : le chemin roues, lot L4b. Chaîne gravée avec didier_drive/config/twist_mux.yaml. Un SEUL
# écrivain depuis L4d-1a (D24) : la télécommande ; wheels_bridge n'y publie plus.
CMD_VEL_REMOTE = 'cmd_vel_remote'
# std_msgs/Empty, best effort profondeur 1, jamais latché : le signal de vie de la chaîne roues (lot
# L4d-1a, spec L4 décision 26), publié par twist_deadman (didier_drive) toutes les 200 ms (5 Hz) sur
# l'horloge MONOTONE, nourri ou non. Lu par la télécommande : sa liaison (périmée à 1,0 s,
# telecommande_core.logique.LIAISON_PERIMEE_MS ; mêmes chiffres que `superviseur/battement`).
# twist_deadman lit ce nom ici depuis L5-2a (D4) : plus de littéral recopié dans didier_drive.
ROUES_BATTEMENT = 'roues/battement'
