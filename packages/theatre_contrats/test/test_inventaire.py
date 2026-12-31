"""Liste GRAVÉE de ce que theatre_contrats reprend de dadou_utils_ros/utils_static.py.

Ajouter ou retirer un nom du contrat exige de toucher CE test (et de vérifier
les consommateurs : robot, vision). L'ancien script AST de recomptage des imports
(tools/inventaire.py) est supprimé : le shim utils_static qu'il cherchait n'existe plus.
"""
from theatre_contrats import keys, organs, topics

ORGANES = {
    "AUDIO": "audio", "FACE": "face", "LEFT_ARM": "left_arm", "LEFT_EYE": "left_eye",
    "NECK": "neck", "RELAY": "relay", "RIGHT_ARM": "right_arm", "RIGHT_EYE": "right_eye",
    "ROBOT_LIGHTS": "robot_lights", "WHEELS": "wheels",
}
TOPICS_HORS_ORGANES = {
    "ANIMATION": "animation", "ANIMATION_STATE": "animation_state",
    "EXPRESSION": "expression", "LIGHTS": "lights", "SPEAK": "speak", "SYSTEM": "system",
}
# T198 : la bouche qui suit la voix, à part des animations.
TOPICS_BOUCHE = {"BOUCHE": "bouche"}
# Nouveaux au lot L1a (anciens littéraux absolus de la vision) : PAS repris de utils_static.
TOPICS_PERCEPTION = {
    "VISION_PERSON": "vision/person", "VISION_PERSON_BOX": "vision/person_box",
    "VISION_PERSONNES": "vision/personnes",
    "VISION_STATUS": "vision/status",
    # Lot L4a-2 : le topic `designate` (ancien, côté vision), nommé pour que la télécommande l'écrive.
    "DESIGNATE": "designate",
}
# Nouveaux au lot A1 (sélecteur de jeu, didier_jeu) : PAS repris de utils_static.
TOPICS_JEU = {
    "JEU_CONSOLE": "jeu/console", "JEU_INTENTION": "jeu/intention",
    "JEU_CHAT_MOVE": "jeu/chat_move", "JEU_JOURNAL": "jeu/journal",
    # Lot I0 (étude improvisation §3.2, §4.1) : STOP IMPRO, scénariste, répertoire.
    "JEU_IMPRO": "jeu/impro", "JEU_IMPRO_STATE": "jeu/impro_state",
    "JEU_PROPOSITION": "jeu/proposition", "JEU_REPERTOIRE": "jeu/repertoire",
}
# Nouveau au lot O0 (tableau des objets, theatre_contrats/objets.py) : PAS repris de utils_static.
TOPICS_OBJETS = {"SCENE_OBJETS": "scene/objets"}
# Nouveaux au lot T101 (partenaire de scène, theatre_contrats/partenaire.py) : PAS repris de utils_static.
TOPICS_PARTENAIRE = {"SCENE_PARTENAIRE": "scene/partenaire", "SIM_PARTENAIRE_CMD": "sim/partenaire_cmd"}
# Nouveau au lot S2a (état du corps, theatre_contrats/corps_etat.py) : PAS repris de utils_static.
TOPICS_CORPS_ETAT = {"CORPS_ETAT": "corps/etat"}
# Nouveaux au lot L1c (le robot publie catalogue + sha) : PAS repris de utils_static.
TOPICS_CATALOGUE = {"CATALOGUE": "catalogue", "DEPLOY_SHA": "deploy_sha"}
# Nouveaux au lot L1d (édition à travers le robot) : PAS repris de utils_static.
TOPICS_EDITION = {"DATA_EDIT": "data_edit", "DATA_EDIT_RESULT": "data_edit_result"}
# Nouveaux au lot L1d-2 (porte sim) : PAS repris de utils_static.
TOPICS_PORTE_SIM = {"VALIDATION_SIM": "validation_sim", "VALIDATION_SIM_DEMANDE": "validation_sim_demande",
                    "ROUES_REFUSEES": "roues_refusees"}
# Nouveaux au lot A0 (corps sûr, didier_corps_sur, spec docs/spec-A0-corps-sur.md §3.2) : PAS repris
# de utils_static.
TOPICS_CORPS_SUR = {"SCAN": "scan", "CMD_VEL_ANIM_SUR": "cmd_vel_anim_sur",
                    "CMD_VEL_FOLLOW_SUR": "cmd_vel_follow_sur", "CMD_VEL_WEB_SUR": "cmd_vel_web_sur",
                    "SUPERVISEUR_BATTEMENT": "superviseur/battement", "CORPS_SUR_ETAT": "corps_sur/etat",
                    "CORPS_SUR_REARMER": "corps_sur/rearmer",
                    "E_STOP": "e_stop"}     # T177 : nom ancien (verrou du mux), versé au contrat
# Nouveaux au lot L3a (appareils du parc, theatre_contrats/appareils.py, spec docs/spec-L3-gabarit-sono.md
# décision 9) : PAS repris de utils_static.
TOPICS_APPAREILS = {"SONO_AUDIO": "sono/audio", "SONO_RELAIS": "sono/relais", "SONO_ETAT": "sono/etat",
                    "TELECOMMANDE_ETAT": "telecommande/etat",
                    "TELECOMMANDE_SIM_TOUCHER": "telecommande/sim/toucher",
                    "TELECOMMANDE_SIM_MANCHE": "telecommande/sim/manche",
                    "TELECOMMANDE_SIM_FIGER": "telecommande/sim/figer"}
# Lot L4a (29/11) : la séance du régisseur, ici pour que la télécommande n'importe pas didier_rehearsal.
TOPICS_SEANCE = {"REHEARSAL_CMD": "rehearsal/cmd", "REHEARSAL_STATE": "rehearsal/state"}
# Lot L5-2b (D4) : la voix et les points d'intérêt du régisseur, sortis de didier_rehearsal.contracts.
TOPICS_REGISSEUR = {"REHEARSAL_CHAT_MOVE": "rehearsal/chat_move",
                    "REHEARSAL_CHAT_MOVE_REPLY": "rehearsal/chat_move_reply",
                    "REHEARSAL_POI_EVENT": "rehearsal/poi_event"}
# Lot L4a : écrits par la télécommande aux lots L4b (roues) et L4c (ticket).
TOPICS_TELECOMMANDE = {"TICKET": "ticket", "CMD_VEL_REMOTE": "cmd_vel_remote"}
# Lot L4d-1a : le signal de vie de la chaîne roues (twist_deadman), lu par la télécommande.
TOPICS_ROUES = {"ROUES_BATTEMENT": "roues/battement"}
# Robot suiveur en sim (spec-suiveur-sim.md §3).
TOPICS_SUIVI = {"FOLLOW": "follow", "FOLLOW_STATE": "follow_state",
                "FOLLOW_INFO": "follow_info", "ROUTE_STATE": "route_state", "ROUTE": "route"}
CLES = {
    "A": "A", "ANGLO": "anglo", "AUDIOS": "audios", "B": "B", "BACKWARD": "backward",
    "BRIGHTNESS": "brightness", "COLOR": "color", "DEFAULT": "default", "DEVICES": "devices",
    "DOWN": "down", "DURATION": "duration", "FACES": "faces", "FORWARD": "forward",
    "INCLINO": "inclino", "JOYSTICK": "self.gamepad", "KEY": "key", "KEYS": "keys",
    "LEFT": "left", "LOOP": "loop", "METHOD": "method", "MODE": "mode", "MOUTH": "mouth",
    "NAME": "name", "NORMAL": "normal", "RANDOM": "random", "RIGHT": "right",
    "SEQUENCES": "sequences", "SPEED": "speed", "STOP": "stop", "TYPE": "type", "UP": "UP",
    "WHEEL_LEFT": "wheel_left", "WHEEL_RIGHT": "wheel_right", "X": "X", "Y": "Y",
}


def _constantes(module):
    return {n: v for n, v in vars(module).items() if n.isupper() and isinstance(v, str)}


def test_organes():
    assert _constantes(organs) == ORGANES
    assert organs.ORGANS == tuple(ORGANES[n] for n in sorted(ORGANES))


def test_topics():
    assert _constantes(topics) == {**ORGANES, **TOPICS_HORS_ORGANES, **TOPICS_PERCEPTION, **TOPICS_JEU,
                                         **TOPICS_CATALOGUE, **TOPICS_EDITION, **TOPICS_PORTE_SIM,
                                         **TOPICS_OBJETS, **TOPICS_CORPS_SUR, **TOPICS_CORPS_ETAT,
                                         **TOPICS_APPAREILS, **TOPICS_SEANCE, **TOPICS_REGISSEUR, **TOPICS_TELECOMMANDE,
                                         **TOPICS_ROUES, **TOPICS_PARTENAIRE, **TOPICS_BOUCHE, **TOPICS_SUIVI}


def test_cles():
    assert _constantes(keys) == CLES


def test_nombre_de_constantes_reprises():
    # 51 noms repris de utils_static le 2026-11-02 (sur 74 importés par du code :
    # les 23 autres — chemins, logging, plateforme, ORANGE — restent dans la lib).
    assert len(ORGANES) + len(TOPICS_HORS_ORGANES) + len(CLES) == 51


def test_un_nom_une_definition():
    # Un nom défini dans deux modules finirait par diverger.
    assert not set(ORGANES) & set(CLES)
    assert not set(TOPICS_HORS_ORGANES) & set(CLES)
