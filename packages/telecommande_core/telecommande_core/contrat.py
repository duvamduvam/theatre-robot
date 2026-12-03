"""Contrat du nœud telecommande : noms, types, QoS (spec L4 décisions 7, 10 à 14 et 17, geste G2).

Tout nom vient de theatre_contrats (topics.py + appareils.REGISTRE) : le nœud n'en code aucun.
Les QoS ne sont pas posées ici mais par theatre_gabarit.noeud (état `latched()`, ordre de sim
`volatile(10)`, diagnostics fiable 10) et par `ros.py` (les topics du robot) ; elles sont écrites
ci-dessous pour être GRAVÉES par test/test_contrat_noeud.py.

`TOPICS` = les topics PROPRES de l'appareil (préfixe `telecommande/`, sauf `diagnostics`), ceux que
verifier_appareil contrôle. Les topics du robot, publiés ou lus, sont listés à part : la
télécommande n'a AUCUN ordre (registre : `ordres: {}`), elle écrit chez les autres.
"""
from theatre_contrats import appareils, topics

NOM_APPAREIL = "telecommande"
NOM_NOEUD = "telecommande"      # /didier/telecommande (machines/telecommande/machine.yml, noeuds_attendus)
ETAT = appareils.REGISTRE[NOM_APPAREIL]["etat"]                      # topics.TELECOMMANDE_ETAT
SIM_TOUCHER = topics.TELECOMMANDE_SIM_TOUCHER
SIM_MANCHE = topics.TELECOMMANDE_SIM_MANCHE      # L4b : la position du manche d'essai (sim seulement)
SIM_FIGER = topics.TELECOMMANDE_SIM_FIGER        # L4b : le prochain rendu bloque (sim seulement)
DIAGNOSTICS = "diagnostics"      # relatif : /didier/diagnostics, comme celui de corps_sur et de la sono

TOPICS = (ETAT, SIM_TOUCHER, SIM_MANCHE, SIM_FIGER, DIAGNOSTICS)

# Écrits chez le robot (décisions 10 à 13 et 15, + `designate`, `robot_lights`) : un StringTime chacun, sauf
# le chemin roues (Twist sur l'entrée `remote` de twist_mux : priorité 100, délai 0,5 s, décision 17).
# Plus de battement `superviseur/battement` ni de `presence` (D23, décision de David du 30/11).
AUDIO = topics.AUDIO
ANIMATION = topics.ANIMATION
JEU_CONSOLE = topics.JEU_CONSOLE
REHEARSAL_CMD = topics.REHEARSAL_CMD
DESIGNATE = topics.DESIGNATE        # « on » = c'est moi, « off » = regard libre (touches du gant, L4a-2)
CMD_VEL_REMOTE = topics.CMD_VEL_REMOTE
TICKET = topics.TICKET              # « Noter un problème » : un texte, écrit par le pont web (L4c)
ROBOT_LIGHTS = topics.ROBOT_LIGHTS  # {"brightness": 0..0,3} : luminosité du ruban (visage et corps), T8
PUBLIES = (AUDIO, ANIMATION, JEU_CONSOLE, REHEARSAL_CMD, DESIGNATE, CMD_VEL_REMOTE, TICKET, ROBOT_LIGHTS)
# Lus chez le robot (décisions 8, 9 et 11) : tous des StringTime LATCHÉS.
CORPS_ETAT = topics.CORPS_ETAT
REHEARSAL_STATE = topics.REHEARSAL_STATE
SCENE_OBJETS = topics.SCENE_OBJETS
CATALOGUE = topics.CATALOGUE
JEU_INTENTION = topics.JEU_INTENTION
LUS = (CORPS_ETAT, REHEARSAL_STATE, SCENE_OBJETS, CATALOGUE, JEU_INTENTION)
# La liaison (L4d-1a, spec L4 décisions 26 et 27) : le signal de vie de la chaîne roues, un
# std_msgs/Empty à 5 Hz publié par twist_deadman, best effort profondeur 1 des deux côtés.
ROUES_BATTEMENT = topics.ROUES_BATTEMENT
# La voie du robot, en m (L4d-1c c-2, D46, spec L4 décision 68) : celle avec laquelle wheels.py
# (didier_core/actions/wheels.py, `Wheels.WHEEL_SEPARATION`) démêle le Twist en deux roues. La SOURCE
# est wheels.py ; elle est recopiée ici parce que l'image de la télécommande n'embarque pas didier_core,
# et didier_core/test/unit/test_faders_au_pwm.py rougit si les deux divergent. La rotation maximale du
# manche en est DÉRIVÉE (logique.py) : avec elle, un fader au centre laisse sa roue à 0.
VOIE_M = 0.58

STRING_TIME = "theatre_interfaces/msg/StringTime"
TWIST = "geometry_msgs/msg/Twist"
EMPTY = "std_msgs/msg/Empty"
TYPES = {ETAT: STRING_TIME, SIM_TOUCHER: STRING_TIME, SIM_MANCHE: STRING_TIME, SIM_FIGER: STRING_TIME,
         DIAGNOSTICS: "diagnostic_msgs/msg/DiagnosticArray",
         **{t: STRING_TIME for t in PUBLIES if t != CMD_VEL_REMOTE},
         CMD_VEL_REMOTE: TWIST, **{t: STRING_TIME for t in LUS}, ROUES_BATTEMENT: EMPTY}
# (fiable, profondeur, latché) — la forme de theatre_contrats.qos.
QOS = {ETAT: (True, 1, True), SIM_TOUCHER: (True, 10, False), SIM_MANCHE: (True, 10, False),
       SIM_FIGER: (True, 10, False), DIAGNOSTICS: (True, 10, False),
       AUDIO: (True, 10, False), ANIMATION: (True, 10, False), JEU_CONSOLE: (True, 10, False),
       REHEARSAL_CMD: (True, 10, False), DESIGNATE: (True, 10, False),
       CMD_VEL_REMOTE: (True, 10, False), TICKET: (True, 10, False), ROBOT_LIGHTS: (True, 10, False),
       **{t: (True, 1, True) for t in LUS}, ROUES_BATTEMENT: (False, 1, False)}
