"""Contrat du nœud telecommande : noms, types, QoS (spec L4 décisions 7 et 10 à 14, geste G2).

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
DIAGNOSTICS = "diagnostics"      # relatif : /didier/diagnostics, comme celui de corps_sur et de la sono

TOPICS = (ETAT, SIM_TOUCHER, DIAGNOSTICS)

# Écrits chez le robot (décisions 10 à 14, + `designate`) : un StringTime chacun, sauf le battement (Empty).
AUDIO = topics.AUDIO
ANIMATION = topics.ANIMATION
JEU_CONSOLE = topics.JEU_CONSOLE
REHEARSAL_CMD = topics.REHEARSAL_CMD
DESIGNATE = topics.DESIGNATE        # « on » = c'est moi, « off » = regard libre (touches du gant, L4a-2)
BATTEMENT = topics.SUPERVISEUR_BATTEMENT
PUBLIES = (AUDIO, ANIMATION, JEU_CONSOLE, REHEARSAL_CMD, DESIGNATE, BATTEMENT)
# Lus chez le robot (décisions 8, 9 et 11) : tous des StringTime LATCHÉS.
CORPS_ETAT = topics.CORPS_ETAT
REHEARSAL_STATE = topics.REHEARSAL_STATE
SCENE_OBJETS = topics.SCENE_OBJETS
CATALOGUE = topics.CATALOGUE
JEU_INTENTION = topics.JEU_INTENTION
LUS = (CORPS_ETAT, REHEARSAL_STATE, SCENE_OBJETS, CATALOGUE, JEU_INTENTION)

STRING_TIME = "theatre_interfaces/msg/StringTime"
EMPTY = "std_msgs/msg/Empty"
TYPES = {ETAT: STRING_TIME, SIM_TOUCHER: STRING_TIME, DIAGNOSTICS: "diagnostic_msgs/msg/DiagnosticArray",
         **{t: STRING_TIME for t in PUBLIES if t != BATTEMENT}, BATTEMENT: EMPTY,
         **{t: STRING_TIME for t in LUS}}
# (fiable, profondeur, latché) — la forme de theatre_contrats.qos ; le battement : best effort 1.
QOS = {ETAT: (True, 1, True), SIM_TOUCHER: (True, 10, False), DIAGNOSTICS: (True, 10, False),
       AUDIO: (True, 10, False), ANIMATION: (True, 10, False), JEU_CONSOLE: (True, 10, False),
       REHEARSAL_CMD: (True, 10, False), DESIGNATE: (True, 10, False), BATTEMENT: (False, 1, False),
       **{t: (True, 1, True) for t in LUS}}
