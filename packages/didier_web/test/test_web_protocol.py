"""Tests du protocole pur du pont web W0 (didier_web.web_protocol).

Couvre : whitelist (garantie de sécurité W0 -- pas de roues/e_stop), parsing
des 5 types de message client, auth/écriture exclusive/heartbeat de
SessionManager (horloge injectée, jamais time.time() réel), le contenu exact
de stop_all_commands() et les constructeurs de messages serveur. Depuis la page
« scène » : whitelist de répétition SIM-ONLY (effective_whitelist), flux "feed",
contrat des pages statiques avec le protocole, et le pont lui-même (file de
flux entre le thread rclpy et la boucle asyncio) avec rclpy simulé.
"""

import ast
import asyncio
import json
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import types

import pytest
import rclpy_factice

from didier_web import web_catalog, web_protocol
from didier_web.web_protocol import (
    DRIVE_TIMEOUT_S, HEARTBEAT_PERIOD_S, TOPICS_FLUX, TOPICS_LECTURE, WHITELIST,
    WHITELIST_REPETITION, WHITELIST_SPECTACLE, WHITELIST_TECHNIQUE,
    WRITE_TIMEOUT_S, DriveFlow, ProtocolError, SessionManager, build_ack,
    build_err, build_feed, build_hb_ack, build_hello, build_state,
    drive_to_twist, effective_whitelist, mode_from_domain_id,
    TOPICS_MASQUES, parse_client_message, rehearsal_allowed, snapshot_visible,
    scene_stop_commands,
    stop_all_commands,
    stop_appareils_commands,
    ordres_hors_stop,
)

# Racine du package didier_web (static/ est un frère de didier_web/ dans le dépôt).
PACKAGE_WEB = pathlib.Path(web_protocol.__file__).resolve().parent.parent
STATIC = PACKAGE_WEB / "static"

# Topics qui ne doivent JAMAIS pouvoir être publiés par le web, répétition
# activée ou non : les roues, le verrou e_stop, et tout ce qui est en lecture seule.
TOPICS_INTERDITS = ["wheels", "cmd_vel", "cmd_vel_web", "cmd_vel_remote", "cmd_vel_anim",
                    "cmd_vel_mux", "cmd_vel_follow", "e_stop"]


def imported_roots(module):
    """Racines des paquets réellement importés par un module (via son AST).
    Même motif que test_wheels_payload.py : didier_web doit rester un paquet
    autonome, importable dans le conteneur sim sans rclpy ni dadou_utils_ros."""
    tree = ast.parse(pathlib.Path(module.__file__).read_text())
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


# --- Autonomie (garde-fou AST) ----------------------------------------------

def test_web_protocol_reste_autonome():
    roots = imported_roots(web_protocol)
    assert roots.isdisjoint(("rclpy", "aiohttp", "dadou_utils_ros", "robot", "didier_core")), roots


def test_web_catalog_reste_autonome():
    roots = imported_roots(web_catalog)
    assert roots.isdisjoint(("rclpy", "aiohttp", "dadou_utils_ros", "robot", "didier_core")), roots


# --- Whitelist : contrat de sécurité W0 -------------------------------------

def test_whitelist_n_expose_jamais_les_roues_ni_e_stop():
    """W0 = supervision + contenus + panneau technique. AUCUN accès roues ni
    verrou e_stop -- vérifié explicitement, pas juste "absent par hasard"."""
    interdits = {"wheels", "cmd_vel", "cmd_vel_web", "cmd_vel_remote", "cmd_vel_anim",
                 "cmd_vel_mux", "e_stop"}
    assert interdits.isdisjoint(WHITELIST)


def test_whitelist_est_l_union_spectacle_technique():
    # "chat" (2026-07-12) : toggle on/off de la parole IA (chat_node, Pi
    # vision) -- topic de commande comme "gaze", pas un actionneur.
    # "persona" (2026-07-13, lot D3) : sélection de la personnalité de Didier
    # (payload = nom de variante, cf. didier_vision.ai.personas) -- même nature que
    # "chat", une commande de configuration, pas un actionneur.
    # "chat_text" / "chat_instruction" (2026-10-14, page « scène ») : la régie
    # souffle un texte « entendu » ou pose une consigne de jeu -- conversation,
    # pas un actionneur.
    assert WHITELIST == WHITELIST_SPECTACLE | WHITELIST_TECHNIQUE
    # Lot L3a (28/11, spec L3 décision 19) : ordres d'appareils construits depuis le registre
    # (theatre_contrats.appareils) — type audio en spectacle, type relais en technique.
    assert WHITELIST_SPECTACLE == {"animation", "face", "audio", "robot_lights", "sono/audio"}
    assert WHITELIST_TECHNIQUE == {"relay", "neck", "left_eye", "right_eye", "left_arm",
                                    "right_arm", "gaze", "chat", "persona", "system",
                                    "chat_text", "chat_instruction", "sono/relais",
                                    # STOP IMPRO (28/12, lot L1) : la commande, robot réel compris.
                                    "jeu/impro"}


def test_topics_lecture_jamais_publiables():
    # Les topics d'ÉTAT observés par le pont (surbrillance des options
    # actives, 2026-07-13) ne doivent JAMAIS entrer dans la whitelist de
    # publication : un client web ne peut pas forger l'état du chat.
    # rehearsal/state (31/10) : séance + arrêt vocal du régisseur ; camera_state
    # (31/10) : état réel de la webcam de perception.
    # camera_source_state / camera_sources (31/10) : source d'images réelle de la
    # perception et liste des sources disponibles, latchées côté vision.
    # jeu/intention, rehearsal/objects (02/11, lot A1) : panneau « Jeu » de la page scène.
    # deploy_sha (04/11, lot L1c) : badge version ; `catalogue` n'y entre PAS.
    # mission_state (18/11, panneau « Coulisses ») : la mission du metteur en scène,
    # LATCHÉE par reflection_node -- seul un topic latché a sa place ici.
    assert TOPICS_LECTURE == {"chat_state", "persona_state", "route_state", "chat_audio_chain",
                              "rehearsal/state", "camera_state", "camera_source_state",
                              "camera_sources", "jeu/intention", "rehearsal/objects",
                              "deploy_sha", "mission_state",
                              # jeu/impro_state (28/12, lot L1) : STOP IMPRO, écrit par le sélecteur, LATCHÉ.
                              "jeu/impro_state",
                              # corps_sur/etat (24/11, lot A0-5) : état du corps sûr, LATCHÉ.
                              "corps_sur/etat",
                              # corps/etat (27/11, lot S2a) : état du corps écrit par le sélecteur, LATCHÉ.
                              "corps/etat",
                              # sono/etat (28/11, lot L3a) : état d'appareil du registre, LATCHÉ.
                              "sono/etat",
                              # telecommande/etat (29/11, lot L4a) : idem, sans aucun ordre au registre.
                              "telecommande/etat",
                              # follow_state, follow_info (29/12) : le suivi aux roues, LATCHÉS par person_follower.
                              "follow_state", "follow_info"}
    # Les topics VOLATILS du panneau « Coulisses » n'y sont PAS : un abonnement
    # TRANSIENT_LOCAL est incompatible avec un publieur volatile (ils sont en flux).
    assert TOPICS_LECTURE.isdisjoint({"chat_situation", "chat_prompt", "rehearsal/journal"})
    assert TOPICS_LECTURE.isdisjoint(WHITELIST)
    assert TOPICS_LECTURE.isdisjoint(WHITELIST_REPETITION)


# --- Parsing des messages client --------------------------------------------

def test_parse_auth_token_present():
    assert parse_client_message('{"type":"auth","token":"secret"}') == {
        "type": "auth", "token": "secret"}


def test_parse_auth_token_null():
    assert parse_client_message('{"type":"auth","token":null}') == {
        "type": "auth", "token": None}


def test_parse_auth_token_invalide_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"auth","token":42}')


def test_parse_hb():
    assert parse_client_message('{"type":"hb","t":1234}') == {"type": "hb", "t": 1234}


def test_parse_hb_sans_t_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"hb"}')


def test_parse_hb_t_booleen_refuse():
    """bool est une sous-classe d'int en Python : un horodatage True/False
    n'a pas de sens, on doit le rejeter explicitement (pas de faux positif)."""
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"hb","t":true}')


def test_parse_cmd_valide():
    assert parse_client_message('{"type":"cmd","topic":"face","value":"joie","time":500}') == {
        "type": "cmd", "topic": "face", "value": "joie", "time": 500}


def test_parse_cmd_time_defaut_zero():
    assert parse_client_message('{"type":"cmd","topic":"face","value":"joie"}')["time"] == 0


def test_parse_cmd_value_quelconque():
    """value est du JSON quelconque : objet, booléen, null, nombre..."""
    assert parse_client_message('{"type":"cmd","topic":"robot_lights","value":{"brightness":0.2}}'
                                 )["value"] == {"brightness": 0.2}
    assert parse_client_message('{"type":"cmd","topic":"animation","value":false}')["value"] is False


@pytest.mark.parametrize("time_ms", [-1, 2 ** 63])
def test_parse_cmd_time_hors_bornes_leve(time_ms):
    """StringTime.time est un int64 : hors bornes, rclpy lèverait à
    l'affectation dans le node et tuerait la connexion du client au lieu d'un
    refus propre. Négatif refusé aussi (time = durée ms, jamais négative)."""
    with pytest.raises(ProtocolError):
        parse_client_message(
            '{{"type":"cmd","topic":"face","value":"joie","time":{}}}'.format(time_ms))


def test_parse_cmd_sans_value_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"cmd","topic":"face"}')


def test_parse_cmd_topic_hors_whitelist_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"cmd","topic":"inconnu","value":1}')


@pytest.mark.parametrize("topic", ["wheels", "cmd_vel_web", "cmd_vel", "e_stop",
                                    "cmd_vel_remote", "cmd_vel_anim"])
def test_parse_cmd_roues_et_e_stop_toujours_refuses(topic):
    """Vérification EXPLICITE demandée par la spec : ces topics ne doivent
    jamais être acceptés par le pont web W0, quelle que soit la valeur envoyée."""
    with pytest.raises(ProtocolError):
        parse_client_message('{{"type":"cmd","topic":"{}","value":[0.5,0.5]}}'.format(topic))


def test_parse_take_control():
    assert parse_client_message('{"type":"take_control"}') == {"type": "take_control"}


def test_parse_stop_all():
    assert parse_client_message('{"type":"stop_all"}') == {"type": "stop_all"}


def test_parse_scene_stop():
    assert parse_client_message('{"type":"scene_stop"}') == {"type": "scene_stop"}


def test_parse_json_casse_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('{"type": "cmd", ')


def test_parse_non_objet_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('[1, 2, 3]')


def test_parse_type_manquant_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('{"topic":"face","value":"joie"}')


def test_parse_type_inconnu_leve():
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"boum"}')


# --- stop_all_commands : liste et ordre exacts ------------------------------
# Décision de David du 28/11 : arrêt général, roues d'abord. Le Twist nul (hors liste) part
# avant tout, cf. les tests du pont `test_pont_stop_*`.

ORGANES_AVANT_L3A = [
    ("animation", False),
    ("audio", "stop"),
    ("face", "stop"),
    ("neck", "stop"),
    ("left_eye", "stop"),
    ("right_eye", "stop"),
    ("left_arm", "stop"),
    ("right_arm", "stop"),
]


def test_stop_all_commands_liste_et_ordre_exacts():
    assert stop_all_commands() == ORGANES_AVANT_L3A + [("jeu/impro", "off"), ("sono/audio", "stop"), ("sono/relais", "stop")]
    assert stop_all_commands(False) == stop_all_commands()


def test_stop_all_commands_repetition_route_console_seance_avant_animation():
    """SIM-ONLY : répétition activée, `route off`, `jeu/console stop` puis `rehearsal/cmd stop`
    (l'abort vide la file de la panne `retard`) AVANT `animation=false` : tout ce qui empêche
    les roues de repartir passe avant le reste."""
    assert stop_all_commands(True) == (
        [("route", "off"), ("follow", "off"), ("jeu/console", {"cmd": "stop"}), ("rehearsal/cmd", "stop")]
        + ORGANES_AVANT_L3A
        + [("jeu/impro", "off"), ("sono/audio", "stop"), ("sono/relais", "stop")])
    assert {"jeu/console", "route", "follow", "rehearsal/cmd"} <= WHITELIST_REPETITION


def test_scene_stop_commands_animation_console_puis_son_rien_d_autre():
    # Gros STOP du panneau « Jeu » : ni route ni séance (un GO console relance, règle S1).
    assert scene_stop_commands(True) == [("follow", "off"), ("animation", False), ("jeu/console", {"cmd": "stop"}),
                                         ("audio", "stop")]
    assert scene_stop_commands(False) == [("animation", False), ("audio", "stop")]
    assert scene_stop_commands() == scene_stop_commands(False)


def test_stop_all_commands_ne_publie_que_des_topics_de_la_whitelist_effective():
    # Un topic hors whitelist n'a pas de publisher : le pont lèverait KeyError.
    for repetition in (False, True):
        assert {t for t, _ in stop_all_commands(repetition)} <= effective_whitelist(repetition)
        assert {t for t, _ in scene_stop_commands(repetition)} <= effective_whitelist(repetition)


def test_topics_masques_graves_et_filtres_du_state():
    """`chat_instruction` (la lubie en cours) et `route_speed` (batterie faible,
    arrêt devant un objet) ne sortent JAMAIS dans `state` : David ignore le
    tirage. Ils restent publiables (whitelist) -- seul l'écho est coupé."""
    assert TOPICS_MASQUES == frozenset({"chat_instruction", "route_speed"})
    assert "chat_instruction" in WHITELIST_TECHNIQUE
    assert "route_speed" in WHITELIST_REPETITION
    topics = {"chat_state": {"msg": "listening", "at_s": 1.0},
              "chat_instruction": {"msg": "tu es amoureux", "at_s": 1.0},
              "route_speed": {"msg": 0, "at_s": 1.0},
              "route_state": {"msg": "on", "at_s": 1.0}}
    assert snapshot_visible(topics) == {"chat_state": {"msg": "listening", "at_s": 1.0},
                                        "route_state": {"msg": "on", "at_s": 1.0}}
    assert snapshot_visible({}) == {}


def test_stop_all_commands_ne_touche_jamais_aux_roues():
    topics = {topic for topic, _value in stop_all_commands()}
    assert "wheels" not in topics
    assert "e_stop" not in topics


# --- Mode robot / sim --------------------------------------------------------

def test_mode_from_domain_id_simulation():
    assert mode_from_domain_id(43) == "SIMULATION"


def test_mode_from_domain_id_robot_reel():
    assert mode_from_domain_id(42) == "ROBOT RÉEL"


@pytest.mark.parametrize("domain_id", [0, 1, -1, 99])
def test_mode_from_domain_id_inconnu(domain_id):
    assert mode_from_domain_id(domain_id) == "INCONNU"


# --- Constructeurs de messages serveur --------------------------------------

def test_build_hello():
    assert build_hello(43, writer=True, token_required=False,
                       drive_enabled=False, max_linear=0.5, max_angular=1.0) == {
        "type": "hello", "domain_id": 43, "mode": "SIMULATION",
        "writer": True, "token_required": False,
        "drive_enabled": False, "max_linear": 0.5, "max_angular": 1.0,
        "rehearsal": False, "perception": False, "exterior": False,
        "data_edit": False, "validation_sim": False, "audio_banc": False}


def test_build_hello_expose_les_plafonds_et_l_etat_pilotage():
    """L'UI verrouille le pad et affiche les limites depuis ces champs :
    drive_enabled=true doit passer tel quel, avec ses plafonds."""
    hello = build_hello(42, writer=False, token_required=True,
                        drive_enabled=True, max_linear=0.3, max_angular=0.8)
    assert hello["drive_enabled"] is True
    assert hello["max_linear"] == 0.3
    assert hello["max_angular"] == 0.8


def test_build_hb_ack_echo_t():
    assert build_hb_ack(999) == {"type": "hb_ack", "t": 999}


def test_build_ack():
    assert build_ack("face") == {"type": "ack", "topic": "face"}
    # Boutons STOP : les envois ratés, liste vide comprise (« tout est parti » est dit).
    assert build_ack("stop_all", []) == {"type": "ack", "topic": "stop_all", "rates": []}
    assert build_ack("stop_all", ("route",)) == {"type": "ack", "topic": "stop_all", "rates": ["route"]}


def test_build_err():
    assert build_err("topic hors whitelist") == {"type": "err", "reason": "topic hors whitelist"}


def test_build_state():
    assert build_state(topics={"face": {"msg": "joie", "age_s": 0.4}}, nodes=["lights_node"],
                        clients=2, writer_present=True) == {
        "type": "state",
        "topics": {"face": {"msg": "joie", "age_s": 0.4}},
        "nodes": ["lights_node"],
        "clients": 2,
        "writer_present": True,
    }


def test_build_state_porte_les_lignes_d_appareils():
    # Lot L3a : la tuile « Appareils » voyage dans `state`, sous la clé `appareils`.
    assert build_state({}, [], 0, False, appareils_lignes=[{"appareil": "sono"}]) == {
        "type": "state", "topics": {}, "nodes": [], "clients": 0, "writer_present": False,
        "appareils": [{"appareil": "sono"}]}
    assert "appareils" not in build_state({}, [], 0, False)


# --- SessionManager : auth ---------------------------------------------------

def test_auth_libre_quand_token_serveur_vide():
    sessions = SessionManager(token=None)
    assert sessions.token_required is False
    assert sessions.authenticate("c1", token=None, now_s=0.0) is True
    assert sessions.authenticate("c2", token="n'importe quoi", now_s=0.0) is True


def test_auth_avec_bon_token():
    sessions = SessionManager(token="secret")
    assert sessions.token_required is True
    assert sessions.authenticate("c1", token="secret", now_s=0.0) is True


def test_auth_avec_mauvais_token_rejetee():
    sessions = SessionManager(token="secret")
    assert sessions.authenticate("c1", token="faux", now_s=0.0) is False
    assert sessions.is_writer("c1") is False


# --- SessionManager : écriture exclusive ------------------------------------

def test_premier_client_authentifie_prend_l_ecriture():
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    assert sessions.is_writer("c1") is True
    assert sessions.writer_present() is True


def test_second_client_est_lecteur():
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    sessions.authenticate("c2", None, now_s=0.0)
    assert sessions.is_writer("c1") is True
    assert sessions.is_writer("c2") is False


def test_take_control_reprend_l_ecriture_explicitement():
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    sessions.authenticate("c2", None, now_s=0.0)
    assert sessions.take_control("c2", now_s=1.0) is True
    assert sessions.is_writer("c2") is True
    assert sessions.is_writer("c1") is False


def test_take_control_refuse_si_non_authentifie():
    sessions = SessionManager(token="secret")
    assert sessions.take_control("inconnu", now_s=0.0) is False


def test_deconnexion_du_writer_libere_l_ecriture_sans_reprise_automatique():
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    sessions.authenticate("c2", None, now_s=0.0)
    was_writer = sessions.remove_client("c1")
    assert was_writer is True
    assert sessions.writer_present() is False
    # c2 était lecteur, il ne récupère PAS l'écriture automatiquement.
    assert sessions.is_writer("c2") is False


def test_deconnexion_d_un_lecteur_ne_touche_pas_l_ecriture():
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    sessions.authenticate("c2", None, now_s=0.0)
    was_writer = sessions.remove_client("c2")
    assert was_writer is False
    assert sessions.is_writer("c1") is True


# --- SessionManager : heartbeat / timeout -----------------------------------

def test_heartbeat_rearme_l_horloge_writer():
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    assert sessions.heartbeat("c1", now_s=2.0) is True
    # Juste avant le timeout depuis le dernier battement (2.0 + 2.9 < 2.0 + WRITE_TIMEOUT_S) :
    assert sessions.check_timeouts(now_s=2.0 + WRITE_TIMEOUT_S - 0.1) is None
    assert sessions.is_writer("c1") is True


def test_heartbeat_ignore_pour_un_non_writer():
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    sessions.authenticate("c2", None, now_s=0.0)
    assert sessions.heartbeat("c2", now_s=1.0) is False


def test_timeout_libere_l_ecriture_horloge_avancee_a_la_main():
    """Le coeur du test : aucune horloge réelle, on avance now_s à la main."""
    sessions = SessionManager(token=None)
    sessions.authenticate("c1", None, now_s=0.0)
    assert sessions.is_writer("c1") is True

    # Silence total au-delà de WRITE_TIMEOUT_S depuis l'auth (qui arme l'horloge) :
    released = sessions.check_timeouts(now_s=WRITE_TIMEOUT_S + 0.01)
    assert released == "c1"
    assert sessions.writer_present() is False
    assert sessions.is_writer("c1") is False


def test_timeout_ne_libere_rien_si_pas_de_writer():
    sessions = SessionManager(token=None)
    assert sessions.check_timeouts(now_s=1000.0) is None


def test_constante_heartbeat_period_inferieure_au_timeout():
    """Sanity check du couple de constantes exportées : le client doit battre
    plusieurs fois avant expiration, sinon la moindre latence réseau ferait
    perdre l'écriture en continu."""
    assert HEARTBEAT_PERIOD_S < WRITE_TIMEOUT_S


# --- Pilotage roues : parsing du message drive (SIM-ONLY) -------------------

def test_parse_drive_valide():
    assert parse_client_message('{"type":"drive","x":0.5,"z":-0.3}') == {
        "type": "drive", "x": 0.5, "z": -0.3}


def test_parse_drive_entiers_acceptes():
    # 0/1 entiers sont des nombres finis valides (convertis en float).
    msg = parse_client_message('{"type":"drive","x":1,"z":0}')
    assert msg["x"] == 1.0 and msg["z"] == 0.0


def test_parse_drive_clamp_silencieux():
    """Un joystick qui déborde de [-1, 1] est ramené SANS lever d'erreur (pas de
    spam à 15 Hz sur un dépassement de 1 %)."""
    msg = parse_client_message('{"type":"drive","x":1.4,"z":-2.0}')
    assert msg["x"] == 1.0
    assert msg["z"] == -1.0


@pytest.mark.parametrize("payload", [
    '{"type":"drive","x":true,"z":0}',       # bool exclu (sous-classe d'int)
    '{"type":"drive","x":0,"z":false}',
    '{"type":"drive","x":"0.5","z":0}',      # chaîne refusée
    '{"type":"drive","x":0}',                # z manquant
    '{"type":"drive","z":0}',                # x manquant
    '{"type":"drive","x":null,"z":0}',       # null refusé
])
def test_parse_drive_types_invalides_leves(payload):
    with pytest.raises(ProtocolError):
        parse_client_message(payload)


@pytest.mark.parametrize("valeur", ["NaN", "Infinity", "-Infinity"])
def test_parse_drive_non_fini_refuse(valeur):
    """NaN/inf (que json.loads accepte hélas) : une consigne roues non finie ne
    doit JAMAIS atteindre le calcul de Twist -- refus explicite."""
    with pytest.raises(ProtocolError):
        parse_client_message('{{"type":"drive","x":{},"z":0}}'.format(valeur))


# --- drive_to_twist : plafond de sécurité (clamp backend) -------------------

def test_drive_to_twist_plafonne():
    # Consignes à fond -> pile les plafonds, jamais au-delà.
    lin, ang = drive_to_twist(1.0, 1.0, max_linear=0.5, max_angular=1.0)
    assert lin == 0.5
    assert ang == 1.0


def test_drive_to_twist_signes_conserves():
    lin, ang = drive_to_twist(-1.0, 0.5, max_linear=0.4, max_angular=2.0)
    assert lin == -0.4
    assert ang == 1.0


def test_drive_to_twist_clamp_meme_hors_bornes():
    """C'EST le rempart : même une entrée hors [-1, 1] (navigateur bugué qui
    court-circuite le parsing) ne peut pas dépasser les plafonds."""
    lin, ang = drive_to_twist(5.0, -9.0, max_linear=0.5, max_angular=1.0)
    assert lin == 0.5
    assert ang == -1.0


def test_drive_to_twist_zero_reste_zero():
    assert drive_to_twist(0.0, 0.0, 0.5, 1.0) == (0.0, 0.0)


# --- DriveFlow : zéro publié une seule fois par arrêt -----------------------

def test_driveflow_pas_de_zero_sans_drive():
    flow = DriveFlow()
    assert flow.should_zero(now_s=100.0) is False


def test_driveflow_zero_apres_silence():
    flow = DriveFlow()
    flow.on_drive(now_s=0.0)
    # Toujours dans la fenêtre d'activité : pas de zéro.
    assert flow.should_zero(now_s=DRIVE_TIMEOUT_S) is False
    # Silence dépassé : UN zéro.
    assert flow.should_zero(now_s=DRIVE_TIMEOUT_S + 0.01) is True


def test_driveflow_zero_une_seule_fois():
    """Le coeur du contrat anti-spam : un seul True par arrêt, horloge avancée
    à la main."""
    flow = DriveFlow()
    flow.on_drive(now_s=0.0)
    assert flow.should_zero(now_s=1.0) is True
    # Toujours silence, mais le zéro a déjà été émis : plus rien.
    assert flow.should_zero(now_s=2.0) is False
    assert flow.should_zero(now_s=3.0) is False


def test_driveflow_reprend_apres_nouveau_drive():
    flow = DriveFlow()
    flow.on_drive(now_s=0.0)
    assert flow.should_zero(now_s=1.0) is True
    # Nouvelle salve : un nouveau zéro sera dû après son propre silence.
    flow.on_drive(now_s=2.0)
    assert flow.should_zero(now_s=2.1) is False
    assert flow.should_zero(now_s=2.0 + DRIVE_TIMEOUT_S + 0.01) is True


def test_driveflow_reset_annule_le_zero_pendant():
    """reset() = le zéro a déjà été publié par un autre chemin (déconnexion,
    STOP...) : DriveFlow ne doit pas en émettre un second."""
    flow = DriveFlow()
    flow.on_drive(now_s=0.0)
    flow.reset()
    assert flow.should_zero(now_s=100.0) is False


def test_drive_reste_hors_whitelist_cmd():
    """drive est un canal SÉPARÉ (Twist), pas un cmd : cmd_vel_web n'est jamais
    dans la whitelist, la garantie de sécurité W0 tient toujours."""
    assert "cmd_vel_web" not in WHITELIST
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"cmd","topic":"cmd_vel_web","value":[1,1]}')


# --- Page « scène » : whitelist de répétition (SIM-ONLY) ---------------------

# Valeurs GRAVÉES en toutes lettres (jamais recalculées depuis les constantes du
# module testé : un test qui recalcule l'attendu avec le code ne teste rien).
WHITELIST_BASE_GRAVEE = {
    "animation", "face", "audio", "robot_lights",
    "relay", "neck", "left_eye", "right_eye", "left_arm", "right_arm", "gaze",
    "chat", "persona", "system", "chat_text", "chat_instruction",
    # Lot L3a (28/11) : ordres des appareils du registre (sono).
    "sono/audio", "sono/relais",
    # Lot L1 (28/12) : STOP IMPRO.
    "jeu/impro",
}
TOPICS_REPETITION_GRAVES = {"route", "route_speed", "rehearsal/cmd", "camera_enable",
                            "camera_source", "jeu/console",
                            "follow",   # 29/12 : « Suis-moi », le suivi aux roues, sim seulement
                            "sim/partenaire_cmd"}   # lot T101 : les flèches de la page scène


def _publishers_de_base(domaine):
    """Publishers d'un pont sans option : la whitelist de base, plus -- en domaine 43
    seulement (L1d-3) -- le publisher DÉDIÉ de la porte sim `validation_sim_demande`
    (hors whitelist, bouton « Valider les roues pour le robot »). Partout (A0-5, 24/11) : le
    publisher DÉDIÉ `corps_sur/rearmer` (bouton « Réarmer », robot ET sim)."""
    return WHITELIST_BASE_GRAVEE | {"corps_sur/rearmer"} | (
        {"validation_sim_demande"} if domaine == "43" else set())


def test_whitelist_repetition_exacte_et_hors_whitelist_de_base():
    assert WHITELIST_REPETITION == TOPICS_REPETITION_GRAVES
    assert WHITELIST_REPETITION.isdisjoint(WHITELIST)


def test_camera_enable_ecrivable_seulement_en_repetition():
    """Bouton « Webcam ON/OFF » (31/10) : jamais écrivable hors répétition simulée
    (donc jamais sur le vrai robot) ; camera_state / rehearsal/state, eux, ne le
    sont dans AUCUN des deux cas (lecture seule)."""
    assert "camera_enable" not in effective_whitelist(False)
    assert "camera_enable" in effective_whitelist(True)
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"cmd","topic":"camera_enable","value":"off"}',
                             effective_whitelist(False))
    assert parse_client_message('{"type":"cmd","topic":"camera_enable","value":"off"}',
                                effective_whitelist(True))["topic"] == "camera_enable"
    for rehearsal in (False, True):
        for lecture in ("camera_state", "rehearsal/state"):
            with pytest.raises(ProtocolError):
                parse_client_message('{{"type":"cmd","topic":"{}","value":"on"}}'.format(lecture),
                                     effective_whitelist(rehearsal))


def test_camera_source_ecrivable_seulement_en_repetition():
    """Sélecteur de source d'images (31/10) : écrivable UNIQUEMENT en répétition
    simulée ; camera_source_state et camera_sources (états latchés par la vision)
    ne le sont dans AUCUN cas."""
    assert "camera_source" not in effective_whitelist(False)
    assert "camera_source" in effective_whitelist(True)
    with pytest.raises(ProtocolError):
        parse_client_message('{"type":"cmd","topic":"camera_source","value":"gazebo"}',
                             effective_whitelist(False))
    assert parse_client_message('{"type":"cmd","topic":"camera_source","value":"gazebo"}',
                                effective_whitelist(True))["topic"] == "camera_source"
    for rehearsal in (False, True):
        for lecture in ("camera_source_state", "camera_sources"):
            assert lecture not in effective_whitelist(rehearsal)
            with pytest.raises(ProtocolError):
                parse_client_message('{{"type":"cmd","topic":"{}","value":"webcam"}}'.format(lecture),
                                     effective_whitelist(rehearsal))


def test_whitelist_de_base_gravee():
    assert WHITELIST == WHITELIST_BASE_GRAVEE


def test_whitelist_effective_sans_repetition_est_la_base():
    assert effective_whitelist(False) == WHITELIST_BASE_GRAVEE


def test_whitelist_effective_avec_repetition_ajoute_exactement_cinq_topics():
    assert effective_whitelist(True) == WHITELIST_BASE_GRAVEE | TOPICS_REPETITION_GRAVES


def test_whitelist_effective_immuable():
    # Le node la partage entre publishers et parseur : personne ne doit pouvoir
    # l'élargir en cours de route.
    assert isinstance(effective_whitelist(True), frozenset)


@pytest.mark.parametrize("rehearsal", [False, True])
@pytest.mark.parametrize("topic", TOPICS_INTERDITS + ["chat_state", "persona_state",
                                                       "route_state", "follow_state", "chat_transcript",
                                                       "rehearsal/state", "camera_state",
                                                       "camera_source_state", "camera_sources"])
def test_topics_interdits_et_en_lecture_seule_jamais_publiables(topic, rehearsal):
    """Répétition activée ou non : ni les roues, ni e_stop, ni les topics d'état
    ou de flux (lecture seule) n'entrent dans la whitelist effective."""
    assert topic not in effective_whitelist(rehearsal)
    with pytest.raises(ProtocolError):
        parse_client_message('{{"type":"cmd","topic":"{}","value":1}}'.format(topic),
                             effective_whitelist(rehearsal))


@pytest.mark.parametrize("topic,valeur", [
    ("route", '"on"'), ("route", '"restart"'), ("route_speed", "0.5"),
    ("rehearsal/cmd", '"start"'), ("sim/partenaire_cmd", '{"dx": 1, "dy": 0}'),
    ("follow", '"on"'), ("follow", '"off"'),
])
def test_cmd_repetition_refusee_par_defaut_et_quand_desactivee(topic, valeur):
    raw = '{{"type":"cmd","topic":"{}","value":{}}}'.format(topic, valeur)
    # Sans whitelist passée : le défaut est la base, donc refus (oubli = côté sûr).
    with pytest.raises(ProtocolError) as defaut:
        parse_client_message(raw)
    assert "topic de répétition désactivé" in defaut.value.raison
    # Whitelist effective répétition OFF : même refus, même message clair.
    with pytest.raises(ProtocolError) as desactive:
        parse_client_message(raw, effective_whitelist(False))
    assert "topic de répétition désactivé" in desactive.value.raison
    assert topic in desactive.value.raison


@pytest.mark.parametrize("topic,valeur,attendu", [
    ("route", '"on"', "on"),
    ("route", '"off"', "off"),
    ("route", '"restart"', "restart"),
    ("route_speed", "0.5", 0.5),
    ("route_speed", "0", 0),
    ("rehearsal/cmd", '"start"', "start"),
    ("rehearsal/cmd", '"stop"', "stop"),
    ("follow", '"on"', "on"), ("follow", '"off"', "off"),
    ("sim/partenaire_cmd", '{"dx": -1, "dy": 1}', {"dx": -1, "dy": 1}),
])
def test_cmd_repetition_acceptee_quand_activee(topic, valeur, attendu):
    raw = '{{"type":"cmd","topic":"{}","value":{}}}'.format(topic, valeur)
    assert parse_client_message(raw, effective_whitelist(True)) == {
        "type": "cmd", "topic": topic, "value": attendu, "time": 0}


def test_topic_inconnu_garde_son_message_hors_whitelist_meme_activee():
    with pytest.raises(ProtocolError) as exc:
        parse_client_message('{"type":"cmd","topic":"inconnu","value":1}', effective_whitelist(True))
    assert "hors whitelist" in exc.value.raison


@pytest.mark.parametrize("topic", ['["face"]', '{"a":1}', "42", "null", "true"])
def test_cmd_topic_non_chaine_refuse_proprement(topic):
    """Un topic JSON liste/objet n'est pas hashable : sans garde, `in` sur un
    ensemble lève TypeError (donc PAS ProtocolError) et la connexion du client
    tombe au lieu d'un refus. Défaut constaté avant la page « scène »."""
    with pytest.raises(ProtocolError):
        parse_client_message('{{"type":"cmd","topic":{},"value":1}}'.format(topic))


@pytest.mark.parametrize("topic,valeur", [
    ("chat_text", '"bonjour Didier"'),
    ("chat_instruction", '"tu es pressé"'),
    ("chat_instruction", '""'),   # "" = consigne levée : valeur vide VALIDE
])
def test_cmd_chat_text_et_chat_instruction_acceptes_en_prod(topic, valeur):
    raw = '{{"type":"cmd","topic":"{}","value":{}}}'.format(topic, valeur)
    assert parse_client_message(raw)["topic"] == topic


@pytest.mark.parametrize("domain_id,attendu", [(43, True), (42, False), (0, False), (-1, False), (99, False)])
def test_rehearsal_allowed_seulement_en_simulation(domain_id, attendu):
    assert rehearsal_allowed(domain_id) is attendu


# --- Page « scène » : lecture seule, flux et hello --------------------------------

def test_topics_flux_graves_et_jamais_publiables():
    # data_edit_result, validation_sim, roues_refusees (L1d-3) : les verdicts sont des
    # événements, corrélés par id côté page.
    # chat_situation, chat_prompt, rehearsal/journal (18/11, panneau « Coulisses ») :
    # volatils (republication 1 Hz, tour spontané, événements du régisseur).
    assert TOPICS_FLUX == {"chat_transcript", "chat_hearing", "jeu/journal",
                           "data_edit_result", "validation_sim", "roues_refusees",
                           "chat_situation", "chat_prompt", "rehearsal/journal"}
    assert TOPICS_FLUX.isdisjoint(WHITELIST | WHITELIST_REPETITION | TOPICS_LECTURE)
    # Lecture seule : aucun des topics des coulisses n'est écrivable, quelle que soit
    # la whitelist effective (répétition active ou non).
    for topic in ("chat_situation", "chat_prompt", "rehearsal/journal", "mission_state"):
        assert topic not in effective_whitelist(True), topic
        assert topic not in effective_whitelist(False), topic


def test_scene_onglets_ne_cachent_jamais_stop_go_ni_la_route():
    """Onglets du panneau de droite (27/12) : chaque bloc vise un onglet qui existe, et le panneau « Jeu »
    (STOP, GO, route) comme l'alerte du corps sûr restent hors de tout onglet, donc toujours visibles."""
    from html.parser import HTMLParser

    class Analyse(HTMLParser):
        pile, sous_onglet, vises = [], {}, set()

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            self.vises |= set((attrs.get("data-onglet") or "").split())
            if tag not in ("input", "img", "br", "meta", "link"):
                self.pile.append((tag, "data-onglet" in attrs))
            for nom in (attrs.get("id"), attrs.get("data-jeu"), attrs.get("data-topic")):
                self.sous_onglet[nom] = any(s for _t, s in self.pile)

        def handle_endtag(self, tag):
            while self.pile and self.pile.pop()[0] != tag:
                pass

    analyse = Analyse()
    analyse.feed(_lire("scene.html"))
    onglets = re.findall(r'data-onglet-cible="(\w+)"', _lire("scene.html"))
    assert onglets == ["jouer", "bugs", "danses", "reglages", "coulisses", "technique"]
    assert analyse.vises == set(onglets)
    for nom in ("stop", "go", "route", "scene-vitesse", "scene-arret-vocal", "scene-alerte-corps", "scene-media"):
        assert analyse.sous_onglet[nom] is False, nom
    assert analyse.sous_onglet["corps-sur-rearmer"] is True   # l'analyse voit bien les onglets
    assert not re.search(r"envoyer(Cmd|Saisie)?\(", _lire("scene_onglets.js"))   # affichage seul


def test_scene_deux_blocs_du_panneau_jamais_ouverts_ensemble():
    """« Préparer » et la conversation partagent une case de grille : ouvertes ensemble, l'une
    couvre l'autre et prend ses clics (T215, danses et bugs impossibles à lancer)."""
    html = _lire("scene.html")
    rail, conversation = (
        set(re.search(rf'<{balise}[^>]*class="{classe}" data-onglet="([^"]+)"', html).group(1).split())
        for balise, classe in (("details", "scene-rail"), ("section", "scene-conversation")))
    assert rail == {"bugs", "danses", "reglages"}
    assert conversation == {"jouer", "coulisses", "technique"}


def test_scene_coulisses_ids_graves_et_ouvert_par_defaut():
    """Panneau « Coulisses » (18/11) : <details> OUVERT par défaut (David veut voir),
    et bloc du régisseur sous `scene-repetition` + hidden (sim seulement)."""
    html = _lire("scene.html")
    assert re.search(r'<details id="scene-coulisses"[^>]*\bopen\b', html)
    ids = _ids_html("scene.html")
    assert {"scene-coulisses", "coulisses-situation", "coulisses-age", "coulisses-prompt",
            "coulisses-mission", "coulisses-journal"} <= ids
    bloc = re.search(r'<section class="([^"]*)"[^>]*\bhidden\b[^>]*>\s*<h3>Régisseur</h3>', html)
    assert bloc is not None and "scene-repetition" in bloc.group(1).split()
    # Le panneau est dans la colonne conversation, APRÈS le fil.
    colonne = html[html.index('<section class="scene-conversation"'):]
    assert colonne.index('id="scene-fil"') < colonne.index('id="scene-coulisses"')


def test_build_feed_evenement_de_conversation():
    replique = {"role": "david", "text": "bonjour", "t_ms": 1200}
    assert build_feed("chat_transcript", replique) == {
        "type": "feed", "topic": "chat_transcript",
        "msg": {"role": "david", "text": "bonjour", "t_ms": 1200}}


def test_build_feed_charge_brute_inchangee():
    assert build_feed("chat_transcript", "pas du json") == {
        "type": "feed", "topic": "chat_transcript", "msg": "pas du json"}


def test_build_hello_annonce_la_repetition():
    hello = build_hello(43, writer=True, token_required=False, drive_enabled=False,
                        max_linear=0.5, max_angular=1.0, rehearsal=True)
    assert hello["rehearsal"] is True


def test_build_hello_repetition_absente_par_defaut():
    # Défaut = False : un appelant qui oublie le champ n'ouvre rien.
    hello = build_hello(42, writer=False, token_required=True, drive_enabled=False,
                        max_linear=0.5, max_angular=1.0)
    assert hello["rehearsal"] is False


def test_build_hello_annonce_la_perception():
    hello = build_hello(43, writer=False, token_required=False, drive_enabled=False,
                        max_linear=0.5, max_angular=1.0, perception=True)
    assert hello["perception"] is True


def test_build_hello_perception_absente_par_defaut():
    # Défaut = False : sans perception_topic, le panneau reste masqué.
    hello = build_hello(42, writer=False, token_required=True, drive_enabled=False,
                        max_linear=0.5, max_angular=1.0)
    assert hello["perception"] is False


# --- Pages statiques : contrat avec le protocole -------------------------------------
# Le front n'a pas de test navigateur : ces gardes lisent les VRAIS fichiers et
# attrapent les erreurs qui casseraient une page au chargement (id manquant,
# déclaration en double entre scripts) ou qui trahiraient une règle de sécurité.

def _lire(nom):
    return (STATIC / nom).read_text(encoding="utf-8")


# La page scène, découpée en L5-7c (D11) : ses scripts dans l'ordre de chargement de scene.html.
# Les tests « de page » lisent leur concaténation, comme le navigateur les enchaîne.
SCENE_SCRIPTS = ["scene.js", "scene_audio.js", "scene_led.js", "scene_conversation.js", "scene_corps.js",
                 "scene_vues.js", "scene_coulisses.js", "scene_jeu.js", "scene_editeur.js",
                 "scene_appareils.js", "scene_partenaire.js", "scene_onglets.js", "scene_demarrage.js"]


def _lire_scene():
    return "\n".join(_lire(nom) for nom in SCENE_SCRIPTS)


def _ids_html(nom):
    return set(re.findall(r'\bid="([^"]+)"', _lire(nom)))


def _ids_js(*noms):
    """Ids passés LITTÉRALEMENT à $("...") (les ids calculés échappent au test)."""
    return {i for nom in noms for i in re.findall(r'\$\("([^"]+)"\)', _lire(nom))}


def _declarations_globales(nom):
    """Noms déclarés au niveau racine d'un script classique : function/const/let
    en colonne 0. Un const déclaré par deux scripts = SyntaxError au chargement
    du second, donc page morte."""
    return set(re.findall(r"^(?:async\s+)?(?:function\s+(\w+)|(?:const|let|var)\s+(\w+))",
                          _lire(nom), re.M)) and {
        a or b for a, b in re.findall(
            r"^(?:async\s+)?(?:function\s+(\w+)|(?:const|let|var)\s+(\w+))", _lire(nom), re.M)}


@pytest.mark.parametrize("page,scripts", [
    ("index.html", ("commun.js", "app.js")),
    ("scene.html", ("commun.js", *SCENE_SCRIPTS)),
])
def test_page_fournit_tous_les_ids_que_ses_scripts_utilisent(page, scripts):
    manquants = _ids_js(*scripts) - _ids_html(page)
    assert manquants == set(), f"{page} : ids absents du HTML alors que le JS les lit : {sorted(manquants)}"


@pytest.mark.parametrize("page,scripts", [("index.html", ["app.js"]),
                                          # lumieres.js (lot I0) : dessin pur des bandes LED, avant scene.js.
                                          ("scene.html", ["lumieres.js", *SCENE_SCRIPTS])])
def test_commun_charge_avant_le_script_de_la_page(page, scripts):
    sources = re.findall(r'<script src="/static/([\w.]+)"', _lire(page))
    assert sources == ["commun.js"] + scripts


@pytest.mark.parametrize("script", ["app.js", *SCENE_SCRIPTS, "lumieres.js"])
def test_script_de_page_ne_redeclare_rien_de_commun(script):
    doublons = _declarations_globales("commun.js") & _declarations_globales(script)
    assert doublons == set(), f"{script} redéclare des noms de commun.js : {sorted(doublons)}"


def test_lumieres_et_scene_ne_se_marchent_pas_dessus():
    """Trois scripts classiques, une portée globale : un nom déclaré deux fois tue la page.
    lumieres.js ne déclare que des noms préfixés « lum » / « LUM_ »."""
    noms = _declarations_globales("lumieres.js")
    assert noms and all(n.startswith(("lum", "LUM_")) for n in noms), sorted(noms)
    assert not noms & set().union(*map(_declarations_globales, SCENE_SCRIPTS))


def test_scene_ne_lit_que_les_topics_d_etat_publics():
    """De `state`, la page scène ne lit QUE ces topics. Jamais chat_instruction
    (le régisseur y publie ses consignes) ni route_speed (une panne « batterie
    faible » y passerait) : TOPICS_MASQUES reste en vigueur. Depuis le 18/11 les
    coulisses sont visibles (re-décision de David), mais par les topics dédiés :
    mission_state (latché) ici, chat_situation / chat_prompt / rehearsal/journal
    en flux -- pas en levant le masque.
    chat_audio_chain (31/10) : le branchement du son — public, il ne porte
    aucune panne (micro, moteurs, persona).
    jeu/intention (02/11, lot A1) : ce que le SÉLECTEUR DE JEU a choisi et
    pourquoi — la lisibilité voulue (spec A1 §5), pas un tirage du régisseur
    (la séance A1 tourne avec un scénario vide) ; rehearsal/objects : le
    vocabulaire d'objets, déjà public (envoyé à la bouche).
    corps_sur/etat (24/11, lot A0-5) : l'état du filtre des roues autonomes, public ; ses
    causes sont des pannes RÉELLES (lidar, arrêt d'urgence), jamais un tirage du régisseur.
    corps/etat (27/11, lot S2a) : l'état du corps écrit par le SÉLECTEUR (verrou de David,
    reprise de Didier, corps sûr, séance) — de même nature que jeu/intention, déjà public ; le
    jeu tourne sans lubie du scénario (spec-S1 §3 : fault_skip), aucun tirage n'y passe.
    jeu/impro_state (28/12, lot L1) : l'interrupteur de David et la cause d'une extinction.
    follow_state (29/12) : le suivi aux roues, « on » ou « off », pour le bouton « Suis-moi » ;
    follow_info : ce qu'il fait ou pourquoi il s'est arrêté, aucun tirage n'y passe."""
    lus = re.findall(r'valeurTopic\(msg\.topics, "([^"]+)"\)', _lire_scene())
    assert sorted(lus) == ["camera_source_state", "camera_sources", "camera_state",
                           "chat_audio_chain", "chat_state", "corps/etat", "corps_sur/etat", "follow_info", "follow_state",
                           "jeu/impro_state", "jeu/intention",
                           "mission_state",
                           "persona_state", "rehearsal/objects", "rehearsal/state", "route_state"]
    # Et un seul accès direct aux topics du message state : l'âge de follow_state (suiveur muet, T236).
    assert re.findall(r"msg\.topics[.\[][^;]*;", _lire_scene()) == ["msg.topics.follow_state;"]
    assert len(re.findall(r"msg\.topics", _lire_scene())) == len(lus) + 1


def test_scene_personas_graves():
    bloc = re.search(r"const PERSONAS = \[(.*?)\n\];", _lire_scene(), re.S).group(1)
    assert re.findall(r'\["(\w+)",', bloc) == ["bougon", "naif", "vantard", "mauvaisefoi"]


def test_scene_publie_seulement_des_topics_de_la_whitelist_effective():
    topics = set(re.findall(r'data-topic="([^"]+)"', _lire("scene.html")))
    topics |= set(re.findall(r'envoyerSaisie\("([^"]+)"', _lire_scene()))
    topics |= set(re.findall(r'creerBoutonCatalogue\("([^"]+)"', _lire_scene()))
    # jeu/console (02/11, lot A1) : panneau « Jeu » (ordres macro du sélecteur de jeu).
    # animation, face, robot_lights (L1d-3) : bouton « Rejouer » de l'éditeur.
    assert topics == {"chat", "persona", "chat_text", "chat_instruction",
                      "route", "route_speed", "rehearsal/cmd", "camera_enable", "camera_source",
                      "jeu/console", "jeu/impro", "animation", "face", "robot_lights", "follow"}
    assert topics <= effective_whitelist(True)


def test_scene_boutons_de_repetition_masques_par_defaut():
    """Chaque élément de répétition de scene.html (boutons route/séance, curseur
    de vitesse) doit être sous un ancêtre `scene-repetition` portant `hidden` :
    sur le vrai robot, la page n'en montre aucun tant que hello.rehearsal n'est
    pas vrai."""
    from html.parser import HTMLParser

    class Analyse(HTMLParser):
        def __init__(self):
            super().__init__()
            self.pile = []        # (balise, protégé ?) des éléments ouverts
            self.trouves = []     # (identifiant, protégé ?) des éléments de répétition

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            classes = (attrs.get("class") or "").split()
            protege = "scene-repetition" in classes and "hidden" in attrs
            if tag not in ("input", "img", "br", "meta", "link"):
                self.pile.append((tag, protege))
            sous_protection = any(p for _t, p in self.pile)
            if attrs.get("data-topic") in TOPICS_REPETITION_GRAVES or attrs.get("id") == "scene-vitesse":
                self.trouves.append((attrs.get("data-topic") or attrs.get("id"), sous_protection))
            # Panneau « Jeu » (lot A1) : ses boutons publient jeu/console via scene.js.
            if "jeu-bouton" in classes:
                self.trouves.append((attrs.get("data-jeu"), sous_protection))
            # STOP IMPRO (28/12) : dans le panneau « Jeu », donc en simulation seulement.
            if attrs.get("id") == "impro":
                self.trouves.append(("impro", sous_protection))

        def handle_endtag(self, tag):
            for i in range(len(self.pile) - 1, -1, -1):
                if self.pile[i][0] == tag:
                    del self.pile[i:]
                    break

    analyse = Analyse()
    analyse.feed(_lire("scene.html"))
    # 3 route + 1 séance (« Finir » ; GO lance, 09/12) + 2 webcam + 2 source + 1 curseur + 7 boutons du panneau « Jeu »
    # (va là, joue avec, ignore, reviens, plus lent, STOP, GO — STOP et GO distincts) + l'interrupteur de l'impro.
    assert len(analyse.trouves) == 17
    assert [x[0] for x in analyse.trouves[-8:]] == ["va_la", "joue_avec", "ignore", "reviens",
                                                    "plus_lent", "stop", "go", "impro"]
    assert [x for x in analyse.trouves if not x[1]] == []


def test_robot_web_ne_cite_jamais_le_package_de_repetition():
    """Anti-fuite étendu : test_rehearsal_contract ne lit que py/xml/yaml/sh/cfg ;
    ici TOUS les fichiers du package (html, js, css compris). Les noms de topics
    (route, rehearsal/cmd) sont permis -- pas le package sim-only lui-même."""
    fuites = []
    for chemin in PACKAGE_WEB.rglob("*"):
        # test/ (depuis L5-4, les tests sont dans le paquet) cite le nom pour l'interdire : hors balayage.
        if not chemin.is_file() or "__pycache__" in chemin.parts or "test" in chemin.relative_to(PACKAGE_WEB).parts[:1]:
            continue
        if "didier_rehearsal" in chemin.read_text(encoding="utf-8", errors="ignore"):
            fuites.append(str(chemin.relative_to(PACKAGE_WEB)))
    assert fuites == []


# --- Le pont lui-même, rclpy simulé -----------------------------------------------------
# web_bridge_node importe rclpy : absent sur l'hôte de CI. On le remplace par un
# Node factice qui ENREGISTRE publishers et abonnements, le reste (aiohttp, PIL)
# est réel -- d'où l'importorskip : sans eux, ces tests sont ignorés, pas rouges.

@pytest.fixture
def pont(monkeypatch):
    """Le module web_bridge_node importé avec rclpy & co simulés ; retire le
    module de sys.modules à la fin pour ne rien laisser derrière."""
    pytest.importorskip("aiohttp")
    pytest.importorskip("PIL")
    banc = rclpy_factice.installer(monkeypatch)
    monkeypatch.setitem(sys.modules, "ament_index_python", types.ModuleType("ament_index_python"))
    monkeypatch.setitem(sys.modules, "ament_index_python.packages", types.SimpleNamespace(
        get_package_share_directory=lambda _nom: str(PACKAGE_WEB)))
    module = banc.importer("didier_web.web_bridge_node")
    module.banc_test = banc
    return module


def _creer_noeud(pont, monkeypatch, domaine="43", **params):
    monkeypatch.setenv("ROS_DOMAIN_ID", domaine)
    pont.banc_test.parametres.update(params)
    return pont.WebBridgeNode()


def test_pont_par_defaut_sans_topics_de_repetition(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    assert set(noeud.publishers) == _publishers_de_base("43")
    assert noeud.rehearsal_enabled is False
    assert noeud.hello_message("c1")["rehearsal"] is False


def test_pont_perception_desactivee_par_defaut(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    assert noeud.perception_topic == ""
    assert "camera/image_raw/compressed" not in noeud.abonnements
    assert noeud.hello_message("c1")["perception"] is False


@pytest.mark.parametrize("domaine", ["43", "42"])
def test_pont_perception_active_lecture_seule(pont, monkeypatch, domaine):
    noeud = _creer_noeud(pont, monkeypatch, domaine=domaine,
                         perception_topic="camera/image_raw/compressed")
    assert noeud.hello_message("c1")["perception"] is True
    qos = noeud.abonnements["camera/image_raw/compressed"].qos
    callback = noeud.abonnements["camera/image_raw/compressed"].rappel
    assert (qos.depth, qos.reliability) == (1, "BEST_EFFORT")
    # Lecture seule : aucun publisher sur ce topic, ni dans la whitelist.
    assert set(noeud.publishers) == _publishers_de_base(domaine)
    for rehearsal in (False, True):
        assert "camera/image_raw/compressed" not in effective_whitelist(rehearsal)
    with pytest.raises(ProtocolError):
        parse_client_message(
            '{"type":"cmd","topic":"camera/image_raw/compressed","value":1}',
            effective_whitelist(True))


def test_pont_perception_garde_le_jpeg_tel_quel(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch, perception_topic="camera/image_raw/compressed")
    callback = noeud.abonnements["camera/image_raw/compressed"].rappel
    callback(types.SimpleNamespace(format="jpeg", data=b"\xff\xd8abc"))
    jpeg, _at = noeud.flux_perception.snapshot()
    assert jpeg == b"\xff\xd8abc"
    # Le flux caméra n'est pas touché, un format non JPEG est ignoré.
    assert noeud.flux_camera.snapshot()[0] is None
    noeud2 = _creer_noeud(pont, monkeypatch, perception_topic="p")
    noeud2.abonnements["p"].rappel(types.SimpleNamespace(format="png", data=b"x"))
    assert noeud2.flux_perception.snapshot()[0] is None


def test_build_hello_annonce_l_exterieur():
    hello = build_hello(43, writer=False, token_required=False, drive_enabled=False,
                        max_linear=0.5, max_angular=1.0, exterior=True)
    assert hello["exterior"] is True
    # Défaut = False : sans exterior_topic (vrai robot), le panneau reste masqué.
    hello = build_hello(42, writer=False, token_required=True, drive_enabled=False,
                        max_linear=0.5, max_angular=1.0)
    assert hello["exterior"] is False


def test_pont_exterieur_desactive_par_defaut(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    assert noeud.exterior_topic == ""
    assert "camera_ext/image_raw" not in noeud.abonnements
    assert noeud.hello_message("c1")["exterior"] is False


@pytest.mark.parametrize("domaine", ["43", "42"])
def test_pont_exterieur_actif_lecture_seule(pont, monkeypatch, domaine):
    noeud = _creer_noeud(pont, monkeypatch, domaine=domaine,
                         exterior_topic="camera_ext/image_raw")
    assert noeud.hello_message("c1")["exterior"] is True
    qos = noeud.abonnements["camera_large/image_raw"].qos
    assert (qos.depth, qos.reliability) == (1, "RELIABLE")
    # Lecture seule : aucun publisher sur ce topic, ni dans la whitelist.
    assert set(noeud.publishers) == _publishers_de_base(domaine)
    for rehearsal in (False, True):
        assert "camera_ext/image_raw" not in effective_whitelist(rehearsal)
    with pytest.raises(ProtocolError):
        parse_client_message(
            '{"type":"cmd","topic":"camera_ext/image_raw","value":1}',
            effective_whitelist(True))


def test_pont_exterieur_encode_en_jpeg_sans_toucher_la_camera(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch, exterior_topic="camera_ext/image_raw")
    callback = noeud.abonnements["camera_large/image_raw"].rappel
    callback(types.SimpleNamespace(encoding="rgb8", width=2, height=2, data=bytes(12)))
    jpeg, _at = noeud.flux_exterieur.snapshot()
    assert jpeg[:2] == b"\xff\xd8"          # signature JPEG
    assert noeud.flux_camera.snapshot()[0] is None
    assert noeud.flux_perception.snapshot()[0] is None


def _pont_deux_vues(pont, monkeypatch):
    return _creer_noeud(pont, monkeypatch, exterior_topic="camera_ext/image_raw")


def _cameras_exterieures(noeud):
    return sorted(t for t in noeud.abonnements if t.startswith("camera_") and t.endswith("/image_raw"))


_IMAGE = types.SimpleNamespace(encoding="rgb8", width=2, height=2, data=bytes(12))


def test_une_seule_camera_exterieure_abonnee_et_large_par_defaut(pont, monkeypatch):
    noeud = _pont_deux_vues(pont, monkeypatch)
    assert _cameras_exterieures(noeud) == ["camera_large/image_raw"]
    for vue, camera in (("face", "camera_face/image_raw"), ("dos", "camera_ext/image_raw"),
                        ("visage", "camera_visage/image_raw"), ("gauche", "camera_gauche/image_raw"),
                        ("droite", "camera_droite/image_raw"), ("large", "camera_large/image_raw"),
                        ("dessus", "camera_dessus/image_raw"), ("public", "camera_public/image_raw")):
        noeud.choisir_vue_exterieure(vue)
        noeud.reveil_exterieur.rappel()         # le thread spin
        assert _cameras_exterieures(noeud) == [camera]
        qos = noeud.abonnements[camera].qos
        assert (qos.depth, qos.reliability) == (1, "RELIABLE")


def test_l_abonnement_n_est_remplace_que_par_le_thread_spin(pont, monkeypatch):
    noeud = _pont_deux_vues(pont, monkeypatch)
    noeud.choisir_vue_exterieure("face")        # le thread asyncio : réveil seulement
    assert noeud.reveil_exterieur.reveils == 1
    assert _cameras_exterieures(noeud) == ["camera_large/image_raw"]
    noeud.choisir_vue_exterieure("face")        # même vue : rien
    assert noeud.reveil_exterieur.reveils == 1


def test_changer_de_vue_ne_sert_jamais_l_ancienne_image(pont, monkeypatch):
    noeud = _pont_deux_vues(pont, monkeypatch)
    ancien = noeud.abonnements["camera_large/image_raw"].rappel
    ancien(_IMAGE)
    assert noeud.flux_exterieur.snapshot()[0] is not None
    noeud.choisir_vue_exterieure("face")
    assert noeud.flux_exterieur.snapshot()[0] is None
    ancien(_IMAGE)                              # frame tardive de l'ancienne caméra
    assert noeud.flux_exterieur.snapshot()[0] is None
    noeud.reveil_exterieur.rappel()
    noeud.abonnements["camera_face/image_raw"].rappel(_IMAGE)
    assert noeud.flux_exterieur.snapshot()[0][:2] == b"\xff\xd8"


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_get_exterior_vue_liste_fermee(pont, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from didier_web import video

    monkeypatch.setattr(video, "ATTENTE_VUE_S", 0.1)
    noeud = _pont_deux_vues(pont, monkeypatch)
    sans = _creer_noeud(pont, monkeypatch, exterior_topic="")      # le vrai robot

    async def statuts(n, *chemins):
        async with TestServer(pont.build_app(n)) as serveur, TestClient(serveur) as client:
            return [(await client.get(c)).status for c in chemins]

    async def scenario():
        for mauvaise in ("profil", "", "FACE"):
            assert await statuts(noeud, "/exterior?vue=" + mauvaise) == [400]
        assert noeud.choix_exterieur[0] == "large"
        assert await statuts(noeud, "/exterior?vue=face") == [503]   # pas encore d'image
        assert noeud.choix_exterieur[0] == "face"
        assert await statuts(noeud, "/exterior") == [503]            # ré-essai : ne bascule pas
        assert noeud.choix_exterieur[0] == "face"
        assert await statuts(noeud, "/exterior?vue=dos") == [503]
        assert noeud.choix_exterieur[0] == "dos"
        assert await statuts(sans, "/exterior?vue=face", "/exterior?vue=profil") == [404, 404]
        assert _cameras_exterieures(sans) == []

    asyncio.run(scenario())


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_changer_de_vue_attend_la_premiere_image(pont, monkeypatch):
    """28/12 : la caméra choisie met 1 s à rendre ; un 503 laissait la page noire 5 s (ré-essai)."""
    from aiohttp.test_utils import TestClient, TestServer

    noeud = _pont_deux_vues(pont, monkeypatch)

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            demande = asyncio.ensure_future(client.get("/exterior?vue=face"))
            await asyncio.sleep(0.3)
            assert not demande.done()
            noeud.reveil_exterieur.rappel()
            noeud.abonnements["camera_face/image_raw"].rappel(_IMAGE)
            reponse = await asyncio.wait_for(demande, 2)
            assert reponse.status == 200
            reponse.close()

    asyncio.run(scenario())


def test_les_vues_exterieures_passent_les_20_images_par_seconde(pont, monkeypatch):
    """Caméra à 20 : 0,045 s d'écart (gigue) doit passer ; les autres flux gardent video_fps."""
    noeud = _pont_deux_vues(pont, monkeypatch)
    for vue in ("large", "face"):
        noeud.choisir_vue_exterieure(vue)
        assert noeud.flux_exterieur.admettre(1.0) and noeud.flux_exterieur.admettre(1.045)
    assert noeud.flux_camera.admettre(1.0) and not noeud.flux_camera.admettre(1.045)


def test_la_page_a_un_bouton_par_vue_exterieure():
    import re
    from didier_web import video
    page = (pathlib.Path(video.__file__).parents[1] / "static" / "scene.html").read_text(encoding="utf-8")
    assert re.findall(r'data-cam="(\w+)"', page) == list(video.VUES_EXTERIEURES)


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent : scene_vues.js non joué")
def test_la_page_dit_quand_le_decor_n_a_pas_de_vue_public():
    """T218 : hors du monde `nantes`, « Public » n'a pas de caméra ; les autres vues gardent leur message."""
    from didier_web import video
    static = pathlib.Path(video.__file__).parents[1] / "static"
    script = """
const elements = {};
const element = (cam) => ({ dataset: { cam }, ecoutes: {}, textContent: "", setAttribute() {},
  addEventListener(nom, f) { this.ecoutes[nom] = f; } });
const $ = (id) => elements[id] || (elements[id] = element());
const boutons = { large: element("large"), public: element("public") };
const document = { querySelectorAll: () => Object.values(boutons) };
const localStorage = { getItem: () => null, setItem() {} };
const urlHttp = (chemin) => chemin;
const urls = [];
const creerFluxMjpeg = (img, placeholder, url) => ({ charger() { urls.push(url().replace(/ts=[0-9]+/, "")); } });
""" + (static / "scene_vues.js").read_text(encoding="utf-8") + """
installerExterieur();
const textes = [];
const evenement = (nom) => { $("exterieur").ecoutes[nom](); textes.push($("exterieur-placeholder").textContent); };
evenement("error");                                          // large, sim pas prête
boutons.public.ecoutes.click(); evenement("error");          // décor sans la caméra
evenement("load"); evenement("error");                       // image reçue, puis flux tombé
boutons.large.ecoutes.click(); evenement("error");
console.log(JSON.stringify([urls, textes]));
"""
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    urls, textes = json.loads(sortie.stdout)
    assert urls == ["/exterior?&vue=public", "/exterior?&vue=large"]
    absente = "pas de vue Public dans ce décor"
    assert textes == ["pas de vidéo", absente, absente, "pas de vidéo", "pas de vidéo"]


def test_derniere_frame_jpeg_throttle(pont):
    flux = pont.DerniereFrameJpeg(10)   # 10 i/s : une frame admise par 0,1 s
    assert flux.admettre(1.0) is True
    assert flux.admettre(1.05) is False
    assert flux.admettre(1.1) is True


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_les_trois_flux_video_sont_servis_depuis_video_py(pont, monkeypatch):
    """D20 (L4c) : la vidéo sortie dans video.py garde ses trois routes et leurs réponses :
    pas de frame = 503, flux désactivé = 404, une frame fraîche = MJPEG."""
    import time
    from aiohttp.test_utils import TestClient, TestServer

    noeud = _creer_noeud(pont, monkeypatch)

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            assert (await client.get("/video")).status == 503
            assert (await client.get("/perception")).status == 404
            assert (await client.get("/exterior")).status == 404
            noeud.flux_camera.poser(b"\xff\xd8abc", time.monotonic())
            rep = await client.get("/video")
            assert rep.status == 200
            assert rep.headers["Content-Type"] == "multipart/x-mixed-replace; boundary=frame"
            debut = await rep.content.read(64)
            assert debut.startswith(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: 5\r\n\r\n")
            rep.close()

    asyncio.run(scenario())


def test_pont_repetition_activee_en_simulation(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch, rehearsal_enabled=True)
    assert set(noeud.publishers) == _publishers_de_base("43") | TOPICS_REPETITION_GRAVES
    assert noeud.hello_message("c1")["rehearsal"] is True
    # Abonné aussi aux topics de répétition (la supervision voit les commandes).
    assert TOPICS_REPETITION_GRAVES <= set(noeud.abonnements)


@pytest.mark.parametrize("domaine", ["42", "0", "abc"])
def test_pont_repetition_demandee_hors_simulation_est_ignoree_et_dite(pont, monkeypatch, domaine):
    """Garde-fou « ne jamais mélanger » : rehearsal_enabled=true sur le domaine du
    vrai robot (ou inconnu) n'ouvre rien, et le dit en ERROR (jamais silencieux)."""
    noeud = _creer_noeud(pont, monkeypatch, domaine=domaine, rehearsal_enabled=True)
    assert noeud.rehearsal_enabled is False
    assert set(noeud.publishers) == _publishers_de_base(domaine)
    assert noeud.hello_message("c1")["rehearsal"] is False
    erreurs = [t for niveau, t in noeud.journal.lignes if niveau == "error"]
    assert len(erreurs) == 1 and "rehearsal_enabled IGNORÉ" in erreurs[0]


def test_pont_fleches_du_partenaire_au_contrat_de_la_sim(pont, monkeypatch):
    """Lot T101 : la direction envoyée par la page part sur sim/partenaire_cmd telle que
    partenaire_sim_node la lit (theatre_contrats.partenaire) ; sans répétition, pas de publisher."""
    from theatre_contrats import partenaire
    assert "sim/partenaire_cmd" not in _creer_noeud(pont, monkeypatch).publishers
    noeud = _creer_noeud(pont, monkeypatch, rehearsal_enabled=True)
    noeud.publish_cmd("sim/partenaire_cmd", {"dx": 1, "dy": -1})
    assert [partenaire.lire_commande(m.msg) for m in noeud.publishers["sim/partenaire_cmd"].messages] == [(1, -1)]


def test_pont_etats_latches_et_flux_sans_publisher(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch, rehearsal_enabled=True)
    # Lecture seule : aucun publisher sur un topic d'état ni de flux.
    assert set(noeud.publishers).isdisjoint(TOPICS_LECTURE | TOPICS_FLUX)
    # État latché par son publieur : abonné TRANSIENT_LOCAL depth 1 (sinon le
    # pont ne recevrait jamais l'état courant, seulement la prochaine transition).
    for topic in TOPICS_LECTURE:
        qos = noeud.abonnements[topic].qos
        assert (qos.depth, qos.durability) == (1, "TRANSIENT_LOCAL"), topic
    # Flux : QoS par défaut (10, volatile) -- compatible avec un publieur volatile.
    for topic in TOPICS_FLUX:
        qos = noeud.abonnements[topic].qos
        assert qos == 10, topic


def test_flux_avant_demarrage_de_la_boucle_est_jete_sans_erreur(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    callback = noeud.abonnements["chat_transcript"].rappel
    assert noeud.feed_sink is None
    callback(rclpy_factice.StringTime(msg=json.dumps({"role": "david", "text": "x", "t_ms": 1})))


class _ClientFactice:
    """Un WebSocket de client, côté serveur : n'enregistre que ce qu'on lui envoie."""
    closed = False

    def __init__(self):
        self.recus = []

    async def send_json(self, payload):
        self.recus.append(payload)


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_flux_diffuse_dans_l_ordre_depuis_le_thread_rclpy(pont, monkeypatch):
    """Le piège : le callback d'abonnement tourne dans le thread rclpy, les
    WebSockets appartiennent à la boucle asyncio. 200 répliques déposées depuis
    un AUTRE thread doivent arriver à TOUS les clients, toutes, dans l'ordre.
    La boucle tourne en mode DEBUG d'asyncio : il lève RuntimeError sur toute
    opération non thread-safe venue d'un autre thread (ex. queue.put_nowait
    direct depuis le callback) -- sans lui, le réveil de la boucle par ses
    minuteurs masquerait la faute.
    `_lumieres_loop` diffuse aussi ses aperçus (`lumieres`) à tous les clients pendant le
    scénario : course sans rapport avec le flux, qui faisait rougir la suite complète. On
    compare donc les seuls `feed` ; rien d'autre que ces deux types ne doit arriver."""
    noeud = _creer_noeud(pont, monkeypatch)
    callback = noeud.abonnements["chat_transcript"].rappel

    def feeds(client):
        return [m for m in client.recus if m.get("type") == "feed"]
    clients = {"c1": _ClientFactice(), "c2": _ClientFactice()}
    total = 200

    async def scenario():
        app = pont.web.Application()
        app["node"] = noeud
        app["clients"] = clients
        boucles = pont._background_loops_ctx(app)
        await boucles.__anext__()          # démarre les boucles : feed_sink posé
        assert noeud.feed_sink is not None
        # Laisse le consommateur arriver à son `queue.get()` : c'est le getter en
        # attente qu'un dépôt non thread-safe tenterait de réveiller (et que le
        # mode debug sanctionne). Sans cette pause, la file se remplit avant que
        # personne n'attende et la faute passe inaperçue.
        await asyncio.sleep(0.05)

        def depuis_rclpy():
            for i in range(total):
                callback(rclpy_factice.StringTime(
                    msg=json.dumps({"role": "didier", "text": str(i), "t_ms": i})))

        fil = threading.Thread(target=depuis_rclpy)
        fil.start()
        for _ in range(200):               # 2 s max
            if all(len(feeds(c)) == total for c in clients.values()):
                break
            await asyncio.sleep(0.01)
        fil.join()
        with pytest.raises(StopAsyncIteration):
            await boucles.__anext__()      # arrêt propre : boucles annulées
        assert noeud.feed_sink is None     # alimentation coupée en premier

    asyncio.run(scenario(), debug=True)
    attendu = [build_feed("chat_transcript", {"role": "didier", "text": str(i), "t_ms": i})
               for i in range(total)]
    for client in clients.values():
        assert feeds(client) == attendu
        assert {m.get("type") for m in client.recus} <= {"feed", "lumieres"}


def test_flux_charge_non_json_transmise_brute(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    callback = noeud.abonnements["chat_transcript"].rappel
    recus = []
    noeud.feed_sink = recus.append
    callback(rclpy_factice.StringTime(msg="pas du json"))
    assert recus == [build_feed("chat_transcript", "pas du json")]


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_pont_fleches_du_partenaire_silencieuses(pont, monkeypatch):
    """T101 : une flèche tenue = 10 commandes/s. Publiées, mais ni ligne de journal ni accusé (le badge
    de la page ne clignote qu'à l'accusé). Mutant : condition retirée -> un ack et une ligne -> rougit."""
    from aiohttp.test_utils import TestClient, TestServer

    noeud = _creer_noeud(pont, monkeypatch, rehearsal_enabled=True)

    async def lire(ws, type_attendu):
        for _ in range(10):
            msg = await asyncio.wait_for(ws.receive_json(), timeout=2)
            if msg["type"] == type_attendu:
                return msg
        raise AssertionError("message {!r} jamais reçu".format(type_attendu))

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            ws = await client.ws_connect("/ws")
            await lire(ws, "hello")
            await ws.send_json({"type": "auth", "token": None})
            assert (await lire(ws, "hello"))["writer"] is True
            avant = len(noeud.journal.lignes)
            for _ in range(3):
                await ws.send_json({"type": "cmd", "topic": "sim/partenaire_cmd", "value": {"dx": 1, "dy": 0}})
            await ws.send_json({"type": "cmd", "topic": "route", "value": "on"})
            # Le premier accusé reçu est celui de `route` : aucun pour les trois flèches.
            assert (await lire(ws, "ack"))["topic"] == "route"
            assert [m.msg for m in noeud.publishers["sim/partenaire_cmd"].messages] == ['{"dx": 1, "dy": 0}'] * 3
            assert not [t for _, t in noeud.journal.lignes[avant:] if "partenaire" in t]
            await ws.close()

    asyncio.run(scenario())


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_pont_de_bout_en_bout_scene_cmd_et_flux(pont, monkeypatch):
    """Vrai serveur aiohttp, vrai WebSocket : /scene est servie, le hello annonce
    la répétition, une cmd `route` est publiée (valeur nue en JSON), une cmd de
    répétition est refusée quand elle est désactivée, et un feed poussé depuis un
    autre thread arrive au client."""
    from aiohttp.test_utils import TestClient, TestServer

    noeud = _creer_noeud(pont, monkeypatch, rehearsal_enabled=True)
    callback = noeud.abonnements["chat_transcript"].rappel

    async def lire(ws, type_attendu):
        for _ in range(10):
            msg = await asyncio.wait_for(ws.receive_json(), timeout=2)
            if msg["type"] == type_attendu:
                return msg
        raise AssertionError("message {!r} jamais reçu".format(type_attendu))

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            page = await client.get("/scene")
            assert page.status == 200
            assert "<title>Didier -- scène</title>" in await page.text()
            for script in SCENE_SCRIPTS:
                assert (await client.get("/static/" + script)).status == 200, script
            assert (await client.get("/static/commun.js")).status == 200

            ws = await client.ws_connect("/ws")
            assert (await lire(ws, "hello"))["rehearsal"] is True
            await ws.send_json({"type": "auth", "token": None})
            assert (await lire(ws, "hello"))["writer"] is True

            await ws.send_json({"type": "cmd", "topic": "route", "value": "on"})
            assert (await lire(ws, "ack"))["topic"] == "route"
            assert [m.msg for m in noeud.publishers["route"].messages] == ['"on"']
            await ws.send_json({"type": "cmd", "topic": "route_speed", "value": 0.35})
            await lire(ws, "ack")
            assert [m.msg for m in noeud.publishers["route_speed"].messages] == ["0.35"]

            threading.Thread(target=callback, args=(rclpy_factice.StringTime(
                msg=json.dumps({"role": "david", "text": "salut", "t_ms": 7})),)).start()
            assert await lire(ws, "feed") == build_feed(
                "chat_transcript", {"role": "david", "text": "salut", "t_ms": 7})
            await ws.close()

    asyncio.run(scenario())


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
@pytest.mark.parametrize("repetition, suivi", [(True, ['"off"']), (False, None)])
@pytest.mark.parametrize("perte", ["onglet_ferme", "battement_muet", "main_prise"])
def test_pilote_perdu_coupe_roues_web_et_suivi(pont, monkeypatch, perte, repetition, suivi):
    """spec-suiveur-sim.md §3 : sans personne à la page, Didier ne suit plus. Un seul zéro et un seul
    `follow off`, au même moment ; hors répétition, `follow` n'existe pas et le zéro part quand même."""
    from aiohttp.test_utils import TestClient, TestServer

    noeud = _creer_noeud(pont, monkeypatch, rehearsal_enabled=repetition, drive_enabled=True)
    monkeypatch.setattr(pont, "STATE_PERIOD_S", 0.02)

    def ordres():
        roues = [(m.linear.x, m.angular.z) for m in noeud.publishers["cmd_vel_web"].messages]
        return roues, [m.msg for m in noeud.publishers["follow"].messages] if repetition else None

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            async def auth():
                ws = await client.ws_connect("/ws")
                await ws.send_json({"type": "auth", "token": None})
                while noeud.sessions.client_count() < len(serveur.app["clients"]):
                    await asyncio.sleep(0.01)
                return ws
            pilote, autre = await auth(), await auth()
            assert ordres() == ([], [] if repetition else None)
            await autre.close()                              # un spectateur qui part ne coupe rien
            await asyncio.sleep(0.1)
            assert ordres() == ([], [] if repetition else None)
            if perte == "onglet_ferme":
                await pilote.close()
            elif perte == "battement_muet":
                noeud.sessions._sessions[noeud.sessions.writer_id].last_hb_s -= 3.1
            else:
                autre = await auth()
                await autre.send_json({"type": "take_control"})
            await asyncio.sleep(0.2)
            assert ordres() == ([(0.0, 0.0)], suivi)

    asyncio.run(scenario())
    assert ("follow" in noeud.publishers) is repetition


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_pont_de_bout_en_bout_repetition_desactivee_refuse_route(pont, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer

    noeud = _creer_noeud(pont, monkeypatch)   # rehearsal_enabled par défaut : false

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            ws = await client.ws_connect("/ws")
            assert (await ws.receive_json())["rehearsal"] is False
            await ws.send_json({"type": "auth", "token": None})
            await ws.receive_json()
            await ws.send_json({"type": "cmd", "topic": "route", "value": "on"})
            refus = await ws.receive_json()
            assert refus["type"] == "err" and "topic de répétition désactivé" in refus["reason"]
            # Et un topic de liste (défaut TypeError d'avant) est un refus, pas une chute.
            await ws.send_json({"type": "cmd", "topic": ["route"], "value": "on"})
            assert (await ws.receive_json())["type"] == "err"
            assert not ws.closed
            await ws.close()

    asyncio.run(scenario())
    assert "route" not in noeud.publishers


# --- Tickets « Noter un problème » (08/11) ------------------------------------------
# Valeurs GRAVÉES : la borne de taille, le nom de fichier, le contenu, l'anti-rafale.

from didier_web import tickets as tk  # noqa: E402  (bloc ajouté en fin de fichier)


def test_ticket_parse_texte_nettoye_et_borne():
    assert parse_client_message('{"type":"ticket","texte":"  le micro coupe  "}') == {
        "type": "ticket", "texte": "le micro coupe"}
    # Hors whitelist et sans topic : valable quelle que soit la whitelist du node.
    assert parse_client_message('{"type":"ticket","texte":"x"}', frozenset())["texte"] == "x"
    assert web_protocol.TICKET_TEXTE_MAX == 2000
    parse_client_message(json.dumps({"type": "ticket", "texte": "a" * 2000}))


@pytest.mark.parametrize("brut", [
    '{"type":"ticket"}', '{"type":"ticket","texte":""}', '{"type":"ticket","texte":"   "}',
    '{"type":"ticket","texte":42}', json.dumps({"type": "ticket", "texte": "a" * 2001}),
])
def test_ticket_parse_refuse(brut):
    with pytest.raises(ProtocolError):
        parse_client_message(brut)


def test_ticket_nom_de_fichier_trie_par_heure():
    assert tk.nom_fichier("2026-11-08T16:50:03.123+00:00", 7) == "20261108-165003-007.json"
    assert tk.nom_fichier("2026-11-08T16:50:03.123+00:00", 1007) == "20261108-165003-007.json"


def test_ticket_contenu():
    assert tk.construire_ticket("ça coince", "T", 43, "SIMULATION", {"route_state": 1}) == {
        "origine": "page", "t_wall": "T", "domain_id": 43, "mode": "SIMULATION",
        "texte": "ça coince", "topics": {"route_state": 1}}


def test_ticket_pare_rafale():
    pare = tk.PareRafale()
    assert tk.INTERVALLE_MIN_S == 2.0
    assert [pare.admettre(t) for t in (10.0, 11.9, 12.0, 12.5, 14.1)] == [
        True, False, True, False, True]
    assert pare.compteur == 3


class _WsFactice:
    closed = False

    def __init__(self):
        self.envoyes = []

    async def send_json(self, payload):
        self.envoyes.append(payload)


@pytest.mark.parametrize("domaine", ["43", "42"])
def test_pont_ticket_ecrit_un_fichier_sans_la_main(pont, monkeypatch, tmp_path, domaine):
    """Un client en LECTURE SEULE note un ticket : un fichier JSON lisible, sans les
    topics masqués, et un ack — sur la sim comme sur le vrai robot."""
    noeud = _creer_noeud(pont, monkeypatch, domaine=domaine, tickets_dir=str(tmp_path))
    noeud.last_topics = {"route_state": {"msg": "on", "at_s": 0.0},
                         "chat_instruction": {"msg": "LUBIE SECRÈTE", "at_s": 0.0}}
    ws = _WsFactice()
    asyncio.run(pont.handle_client_message(
        noeud, {"clients": {}}, "c1", ws, '{"type":"ticket","texte":"Didier sourd"}'))
    assert ws.envoyes == [{"type": "ack", "topic": "ticket"}]
    fichiers = list(tmp_path.glob("*.json"))
    assert len(fichiers) == 1 and not list(tmp_path.glob("*.tmp"))
    ticket = json.loads(fichiers[0].read_text(encoding="utf-8"))
    assert ticket["texte"] == "Didier sourd" and ticket["origine"] == "page"
    assert ticket["domain_id"] == int(domaine)
    assert set(ticket["topics"]) == {"route_state"}
    # Rafale : le 2e ticket immédiat est refusé, pas perdu en silence.
    asyncio.run(pont.handle_client_message(
        noeud, {"clients": {}}, "c1", ws, '{"type":"ticket","texte":"bis"}'))
    assert ws.envoyes[-1]["type"] == "err" and len(list(tmp_path.glob("*.json"))) == 1


@pytest.mark.parametrize("domaine", ["43", "42"])
def test_pont_ticket_de_la_telecommande_par_le_topic(pont, monkeypatch, tmp_path, domaine):
    """L4c, décision 15 : le topic `ticket` (StringTime, volatile 10) écrit le MÊME fichier que la
    page, origine `telecommande`, sur la sim comme sur le vrai robot ; même pare-rafale que la page."""
    noeud = _creer_noeud(pont, monkeypatch, domaine=domaine, tickets_dir=str(tmp_path))
    qos = noeud.abonnements["ticket"].qos
    rappel = noeud.abonnements["ticket"].rappel
    assert (qos.depth, qos.durability, qos.reliability) == (10, "VOLATILE", "RELIABLE")
    assert "ticket" not in noeud.publishers
    noeud.last_topics = {"route_state": {"msg": "on", "at_s": 0.0},
                         "chat_instruction": {"msg": "LUBIE SECRÈTE", "at_s": 0.0}}
    rappel(rclpy_factice.StringTime(msg=json.dumps("  marqué depuis la télécommande  ")))
    fichiers = list(tmp_path.glob("*.json"))
    assert len(fichiers) == 1 and not list(tmp_path.glob("*.tmp"))
    ticket = json.loads(fichiers[0].read_text(encoding="utf-8"))
    assert (ticket["origine"], ticket["texte"], ticket["domain_id"]) == (
        "telecommande", "marqué depuis la télécommande", int(domaine))
    assert set(ticket["topics"]) == {"route_state"}
    # Rafale partagée avec la page : refusé, dit au journal, rien d'écrit.
    ws = _WsFactice()
    asyncio.run(pont.handle_client_message(
        noeud, {"clients": {}}, "c1", ws, '{"type":"ticket","texte":"bis"}'))
    assert ws.envoyes[-1]["type"] == "err" and len(list(tmp_path.glob("*.json"))) == 1
    rappel(rclpy_factice.StringTime(msg='"ter"'))
    assert len(list(tmp_path.glob("*.json"))) == 1
    assert noeud.journal.lignes[-1] == ("error", "ticket de la télécommande NON écrit : un autre vient d'être noté")


@pytest.mark.parametrize("brut", ['""', '"   "', "42", '{"texte": "x"}', "pas du json",
                                  json.dumps("a" * 2001)])
def test_pont_ticket_illisible_de_la_telecommande_est_dit_et_jamais_leve(pont, monkeypatch, tmp_path, brut):
    noeud = _creer_noeud(pont, monkeypatch, tickets_dir=str(tmp_path))
    noeud.abonnements["ticket"].rappel(rclpy_factice.StringTime(msg=brut))
    assert list(tmp_path.iterdir()) == []
    erreurs = [t for niveau, t in noeud.journal.lignes if niveau == "error"]
    assert len(erreurs) == 1 and erreurs[0].startswith("ticket de la télécommande NON écrit : ")


def test_pont_ticket_de_la_telecommande_disque_plein_est_dit(pont, monkeypatch, tmp_path):
    (tmp_path / "bloque").write_text("un fichier, pas un dossier", encoding="utf-8")
    noeud = _creer_noeud(pont, monkeypatch, tickets_dir=str(tmp_path / "bloque" / "tickets"))
    noeud.abonnements["ticket"].rappel(rclpy_factice.StringTime(msg='"x"'))
    erreurs = [t for niveau, t in noeud.journal.lignes if niveau == "error"]
    assert len(erreurs) == 1 and erreurs[0].startswith("ticket de la télécommande NON écrit : ")


def test_ticket_contenu_origine_telecommande():
    assert tk.construire_ticket("x", "T", 42, "ROBOT", {}, "telecommande")["origine"] == "telecommande"


def test_scene_a_le_formulaire_ticket_hors_garde_d_ecriture():
    html, js = _lire("scene.html"), _lire_scene()
    assert 'id="form-ticket"' in html and 'maxlength="2000"' in html
    bloc = js[js.index('$("form-ticket")'):js.index("liaison.surReponse")]
    assert 'type: "ticket"' in bloc and "isWriter" not in bloc


# --- Édition des données à travers le robot (lot L1d-3) ------------------------------
# Spec L1 « L1d », décisions 11 et 12. Valeurs GRAVÉES : la borne de taille (en octets
# UTF-8, pas en caractères), la chaîne exacte publiée, les états de la porte sim, les sha.

from didier_web import data_edit as ecrivain, lecture_donnees  # noqa: E402
from theatre_contrats import donnees  # noqa: E402

DEMANDE_SEQUENCE = {"id": "p1", "kind": "sequence", "mode": "create", "name": "bugs/é",
                    "content": {"a": 1}}
BRUT_SEQUENCE = '{"id":"p1","kind":"sequence","mode":"create","name":"bugs/é","content":{"a":1}}'


def test_lecture_donnees_reste_autonome():
    roots = imported_roots(lecture_donnees)
    assert roots.isdisjoint(("rclpy", "aiohttp", "dadou_utils_ros", "robot", "didier_core")), roots


def test_data_edit_taille_max_egale_celle_de_l_ecrivain():
    # Constante dupliquée (web_protocol reste autonome) : l'égalité est la garde.
    assert web_protocol.DATA_EDIT_TAILLE_MAX == 131_072
    assert web_protocol.DATA_EDIT_TAILLE_MAX == ecrivain.TAILLE_MAX_DEMANDE


def test_data_edit_et_porte_sim_jamais_dans_une_whitelist():
    assert web_protocol.DATA_EDIT_TOPIC == "data_edit"
    assert web_protocol.VALIDATION_SIM_DEMANDE_TOPIC == "validation_sim_demande"
    for rehearsal in (False, True):
        for topic in ("data_edit", "validation_sim_demande", "data_edit_result", "validation_sim",
                      "roues_refusees"):
            assert topic not in effective_whitelist(rehearsal)
            with pytest.raises(ProtocolError):
                parse_client_message(json.dumps({"type": "cmd", "topic": topic, "value": {}}),
                                     effective_whitelist(rehearsal))


def test_parse_data_edit_publie_le_json_compact_exact():
    msg = parse_client_message(json.dumps({"type": "data_edit", "demande": DEMANDE_SEQUENCE}),
                               frozenset())
    assert msg == {"type": "data_edit", "brut": BRUT_SEQUENCE, "id": "p1",
                   "kind": "sequence", "name": "bugs/é"}
    # kind/name non textuels : relayés quand même (le robot juge), absents du journal du pont.
    msg = parse_client_message('{"type":"data_edit","demande":{"id":"p2","kind":3}}')
    assert (msg["brut"], msg["kind"], msg["name"]) == ('{"id":"p2","kind":3}', None, None)


def test_parse_data_edit_borne_en_octets_utf8():
    # {"id":"p","content":{"x":""}} = 29 octets : 131 043 caractères de remplissage tiennent.
    def demande(remplissage):
        return json.dumps({"type": "data_edit", "demande": {"id": "p", "content": {"x": remplissage}}})
    assert len(parse_client_message(demande("a" * 131_043))["brut"].encode("utf-8")) == 131_072
    with pytest.raises(ProtocolError) as refus:
        parse_client_message(demande("a" * 131_044))
    assert refus.value.raison == "data_edit trop gros (131073 > 131072 octets)"
    # « é » = 2 octets : 65 521 + 1 = 131 043 octets passent, 65 522 (131 044) non.
    parse_client_message(demande("é" * 65_521 + "a"))
    with pytest.raises(ProtocolError) as refus:
        parse_client_message(demande("é" * 65_522))
    assert refus.value.raison == "data_edit trop gros (131073 > 131072 octets)"


@pytest.mark.parametrize("brut", [
    '{"type":"data_edit"}', '{"type":"data_edit","demande":[1]}', '{"type":"data_edit","demande":"x"}',
    '{"type":"data_edit","demande":{}}', '{"type":"data_edit","demande":{"id":""}}',
    '{"type":"data_edit","demande":{"id":7}}',
])
def test_parse_data_edit_refuse_une_enveloppe_fausse(brut):
    with pytest.raises(ProtocolError):
        parse_client_message(brut)


def test_parse_valider_roues():
    assert parse_client_message('{"type":"valider_roues","id":"v1","name":"bugs/x","autre":1}') == {
        "type": "valider_roues", "brut": '{"id":"v1","name":"bugs/x"}', "id": "v1", "name": "bugs/x"}
    assert parse_client_message('{"type":"valider_roues","id":"v1","name":"bugs/x","empreinte":"e1"}')["brut"] == \
        '{"id":"v1","name":"bugs/x","empreinte":"e1"}'
    for brut in ('{"type":"valider_roues","name":"bugs/x"}', '{"type":"valider_roues","id":"v1"}',
                 '{"type":"valider_roues","id":"","name":"x"}', '{"type":"valider_roues","id":"v","name":"x","empreinte":""}',
                 '{"type":"valider_roues","id":"v","name":"x","empreinte":null}', '{"type":"valider_roues","id":"v","name":2}'):
        with pytest.raises(ProtocolError):
            parse_client_message(brut)


def test_build_hello_annonce_l_edition_et_la_porte_sim():
    hello = build_hello(43, writer=True, token_required=False, drive_enabled=False,
                        max_linear=0.5, max_angular=1.0, data_edit=True, validation_sim=True)
    assert (hello["data_edit"], hello["validation_sim"]) == (True, True)


# --- Lecture : GET /api/data (lecture_donnees, pur) ---

SEQ_A = b'{"duration": 1000, "neck": [[0, 0.5]]}\n'
SHA_SEQ_A = "d5fba92b73d55891590b15f7d00ab633868eedf6b7164a2dfbe23d3bf811547a"
EXPRESSION_JOIE = {"loop": False, "duration": 1000, "keys": ["k"], "mouths": [[0, "m.png"]],
                   "left_eyes": [[0, "e.png"]], "right_eyes": [[0, "e.png"]]}
SHA_JOIE = "82e28dd013f61dabde66cfcec477fd39466c5e7831ed3fc62f7cb631567ecbca"
PNG_FAUX = b"\x89PNG\r\n\x1a\nfaux"
SHA_PNG_FAUX = "2ca39923cec91a5146b92803ca2b69ce81577af42d115d624f7373806b2804e6"
SEQ_ROUES = {"duration": 2000, "wheels": [[0, [0.2, 0.2]], [0.5, [0, 0]]]}


@pytest.fixture
def donnees_banc(tmp_path):
    """Un data_dir minimal : 2 séquences (dont une à roues), une expression, une lumière,
    une brique, deux images, et des fichiers que la liste doit IGNORER (nom hors forme,
    pas du JSON, sous-dossier d'images)."""
    seq = tmp_path / "json" / "sequences" / "dos"
    seq.mkdir(parents=True)
    (seq / "a.json").write_bytes(SEQ_A)
    (seq / "r.json").write_text(json.dumps(SEQ_ROUES), encoding="utf-8")
    (seq / "Majuscule.json").write_text("{}", encoding="utf-8")
    (seq / "notes.txt").write_text("x", encoding="utf-8")
    json_dir = tmp_path / "json"
    (json_dir / "expressions.json").write_text(json.dumps({"joie": EXPRESSION_JOIE}), encoding="utf-8")
    (json_dir / "robot_lights.json").write_text(json.dumps(
        {"calme": {"loop": True, "duration": 1000, "keys": "None", "sequences": {"bleu": 1}}}),
        encoding="utf-8")
    (json_dir / "lights_base.json").write_text(json.dumps({"bleu": {"method": "solid"}}), encoding="utf-8")
    for zone, nom in (("mouth", "m"), ("eye", "e")):
        (tmp_path / "medias" / "visuals" / zone).mkdir(parents=True)
        (tmp_path / "medias" / "visuals" / zone / (nom + ".png")).write_bytes(PNG_FAUX)
    (tmp_path / "medias" / "visuals" / "mouth" / "persos").mkdir()
    (tmp_path / "medias" / "visuals" / "mouth" / "persos" / "p.png").write_bytes(PNG_FAUX)
    return tmp_path


def _poser_registre(data_dir, **sequences):
    registre = donnees.registre_vide()
    registre["sequence"] = sequences
    (data_dir / "json" / "validations-sim.json").write_bytes(donnees.serialiser_registre(registre))


def test_lecture_registre_absent_tout_est_a_rejouer(donnees_banc):
    assert lecture_donnees.lister(donnees_banc, "sequence") == [
        {"name": "dos/a", "rejeu": "a_faire"},
        {"name": "dos/r", "rejeu": "a_faire", "roues": "a_faire"}]
    assert lecture_donnees.lister(donnees_banc, "expression") == [{"name": "joie", "rejeu": "a_faire"}]
    assert lecture_donnees.lister(donnees_banc, "lumiere") == [{"name": "calme", "rejeu": "a_faire"}]
    # Ni brique ni image ne se rejouent : aucun état.
    assert lecture_donnees.lister(donnees_banc, "brique") == [{"name": "bleu"}]
    assert lecture_donnees.lister(donnees_banc, "image") == [{"name": "eye/e"}, {"name": "mouth/m"}]
    assert lecture_donnees.lister(donnees_banc, "relais") == []


def test_lecture_etats_de_la_porte_sim(donnees_banc):
    a = donnees.empreinte_contenu("sequence", "dos/a", donnees_banc)
    r = donnees.empreinte_contenu("sequence", "dos/r", donnees_banc)
    roues = donnees.empreinte_roues(SEQ_ROUES)
    _poser_registre(donnees_banc, **{"dos/a": {"rejeu": a, "roues": None},
                                     "dos/r": {"rejeu": r, "roues": roues, "origine_roues": "heritee"}})
    assert lecture_donnees.lister(donnees_banc, "sequence") == [
        {"name": "dos/a", "rejeu": "a_jour"},
        {"name": "dos/r", "rejeu": "a_jour", "roues": "heritee"}]
    _poser_registre(donnees_banc, **{"dos/r": {"rejeu": r, "roues": roues, "origine_roues": "sim"}})
    assert lecture_donnees.lister(donnees_banc, "sequence")[1] == {
        "name": "dos/r", "rejeu": "a_jour", "roues": "a_jour"}
    # Une trajectoire retouchée : le tampon de rejeu ET celui des roues ne valent plus.
    (donnees_banc / "json" / "sequences" / "dos" / "r.json").write_text(json.dumps(
        {"duration": 2000, "wheels": [[0, [0.3, 0.3]], [0.5, [0, 0]]]}), encoding="utf-8")
    assert lecture_donnees.lister(donnees_banc, "sequence")[1] == {
        "name": "dos/r", "rejeu": "a_faire", "roues": "a_faire"}


def test_lecture_contenu_et_sha_graves(donnees_banc):
    assert lecture_donnees.lire(donnees_banc, "sequence", "dos/a") == {
        "name": "dos/a", "content": {"duration": 1000, "neck": [[0, 0.5]]}, "sha256": SHA_SEQ_A}
    assert lecture_donnees.lire(donnees_banc, "expression", "joie") == {
        "name": "joie", "content": EXPRESSION_JOIE, "sha256": SHA_JOIE}
    assert lecture_donnees.lire(donnees_banc, "image", "mouth/m") == {
        "name": "mouth/m", "content": "iVBORw0KGgpmYXV4", "sha256": SHA_PNG_FAUX}
    # Le sha rendu est celui que l'écrivain attend en base_sha256.
    assert SHA_JOIE == donnees.sha256_entree(EXPRESSION_JOIE)


@pytest.mark.parametrize("kind,name", [
    ("sequence", "dos/absente"), ("sequence", "../x"), ("sequence", "dos/../../x"),
    ("sequence", "dos/Majuscule"), ("expression", "absente"), ("image", "nez/m"),
    ("image", "mouth/persos/p"), ("relais", "x"), ("sequence", None),
])
def test_lecture_nom_hors_forme_ou_absent(donnees_banc, kind, name):
    assert lecture_donnees.lire(donnees_banc, kind, name) is None


# --- Le pont : publishers conditionnels, writer seul, /api/data ---

def _ecrivain(noeud, client="c1"):
    assert noeud.sessions.authenticate(client, None, 0.0)
    assert noeud.sessions.is_writer(client)


def _envoyer(pont, noeud, ws, client, objet):
    asyncio.run(pont.handle_client_message(noeud, {"clients": {}}, client, ws, json.dumps(objet)))


@pytest.mark.parametrize("domaine", ["43", "42"])
def test_pont_edition_desactivee_par_defaut(pont, monkeypatch, domaine):
    noeud = _creer_noeud(pont, monkeypatch, domaine=domaine)
    assert "data_edit" not in noeud.publishers
    assert noeud.hello_message("c1")["data_edit"] is False
    _ecrivain(noeud)
    ws = _WsFactice()
    _envoyer(pont, noeud, ws, "c1", {"type": "data_edit", "demande": DEMANDE_SEQUENCE})
    assert ws.envoyes == [{"type": "err", "reason": "édition des données désactivée (DATA_EDIT)"}]


@pytest.mark.parametrize("domaine", ["43", "42"])
def test_pont_edition_activee_relaie_le_brut_writer_seul(pont, monkeypatch, domaine):
    noeud = _creer_noeud(pont, monkeypatch, domaine=domaine, data_edit_enabled=True)
    assert noeud.hello_message("c1")["data_edit"] is True
    _ecrivain(noeud)
    ws = _WsFactice()
    _envoyer(pont, noeud, ws, "c1", {"type": "data_edit", "demande": DEMANDE_SEQUENCE})
    assert ws.envoyes == [{"type": "ack", "topic": "data_edit"}]
    assert [(m.msg, m.time, m.anim) for m in noeud.publishers["data_edit"].messages] == [
        (BRUT_SEQUENCE, 0, False)]
    # Journal : id, kind, nom -- jamais le contenu.
    ligne = [t for niveau, t in noeud.journal.lignes if "data_edit relayé" in t]
    assert len(ligne) == 1 and "p1 sequence bugs/é" in ligne[0] and '"a"' not in ligne[0]
    # Un lecteur (second client) est refusé, rien ne part.
    assert noeud.sessions.authenticate("c2", None, 0.0) and not noeud.sessions.is_writer("c2")
    _envoyer(pont, noeud, ws, "c2", {"type": "data_edit", "demande": DEMANDE_SEQUENCE})
    assert ws.envoyes[-1] == {"type": "err", "reason": "écriture non détenue"}
    assert len(noeud.publishers["data_edit"].messages) == 1


def test_pont_valider_roues_en_simulation_seulement(pont, monkeypatch):
    sim = _creer_noeud(pont, monkeypatch, domaine="43")
    assert sim.hello_message("c1")["validation_sim"] is True
    _ecrivain(sim)
    ws = _WsFactice()
    _envoyer(pont, sim, ws, "c1", {"type": "valider_roues", "id": "v1", "name": "bugs/x"})
    assert ws.envoyes == [{"type": "ack", "topic": "valider_roues"}]
    assert [m.msg for m in sim.publishers["validation_sim_demande"].messages] == [
        '{"id":"v1","name":"bugs/x"}']

    robot = _creer_noeud(pont, monkeypatch, domaine="42", data_edit_enabled=True)
    assert robot.hello_message("c1")["validation_sim"] is False
    assert "validation_sim_demande" not in robot.publishers
    _ecrivain(robot)
    ws = _WsFactice()
    _envoyer(pont, robot, ws, "c1", {"type": "valider_roues", "id": "v1", "name": "bugs/x"})
    assert ws.envoyes == [{"type": "err",
                           "reason": "validation des roues : simulation seulement (domaine 43)"}]


def test_parse_avis_bug():
    bon = {"type": "avis_bug", "id": "a1", "name": "bugs-joues/tic", "avis": "a_refaire", "note": "été"}
    assert parse_client_message(json.dumps(dict(bon, autre=1))) == {
        "type": "avis_bug", "id": "a1", "name": "bugs-joues/tic",
        "brut": '{"id":"a1","name":"bugs-joues/tic","avis":"a_refaire","note":"été"}'}
    assert parse_client_message(json.dumps(dict(bon, note="")))["brut"].endswith('"note":""}')
    for faux in ({"id": ""}, {"name": 3}, {"avis": ""}, {"avis": None}, {"note": None}):
        with pytest.raises(ProtocolError):
            parse_client_message(json.dumps(dict(bon, **faux)))


def test_pont_avis_bug_ecrivain_seul_et_en_simulation_seulement(pont, monkeypatch):
    demande = {"type": "avis_bug", "id": "a1", "name": "bugs-joues/tic", "avis": "garder", "note": ""}
    sim = _creer_noeud(pont, monkeypatch, domaine="43")
    _ecrivain(sim)
    ws = _WsFactice()
    _envoyer(pont, sim, ws, "c1", demande)
    assert ws.envoyes == [{"type": "ack", "topic": "avis_bug"}]
    publies = sim.publishers["validation_sim_demande"].messages
    assert [m.msg for m in publies] == ['{"id":"a1","name":"bugs-joues/tic","avis":"garder","note":""}']
    assert sim.sessions.authenticate("c2", None, 0.0)
    _envoyer(pont, sim, ws, "c2", demande)
    assert ws.envoyes[-1] == {"type": "err", "reason": "écriture non détenue"} and len(publies) == 1

    robot = _creer_noeud(pont, monkeypatch, domaine="42", data_edit_enabled=True)
    _ecrivain(robot)
    ws = _WsFactice()
    _envoyer(pont, robot, ws, "c1", demande)
    assert ws.envoyes == [{"type": "err", "reason": "avis sur un bug : simulation seulement (domaine 43)"}]


def test_parse_corps_sur_rearmer_sans_champ():
    assert parse_client_message('{"type": "corps_sur_rearmer", "x": 1}') == {"type": "corps_sur_rearmer"}


def test_pont_rearmer_le_corps_sur_ecrivain_seul_robot_et_sim(pont, monkeypatch):
    """Lot A0-5 : le bouton publie UN Empty sur corps_sur/rearmer, robot (42) comme sim (43) ;
    lecture seule = refus, rien de publié (le réarmement rend le mouvement autonome possible)."""
    for domaine in ("42", "43"):
        noeud = _creer_noeud(pont, monkeypatch, domaine=domaine)
        ws = _WsFactice()
        _envoyer(pont, noeud, ws, "c1", {"type": "corps_sur_rearmer"})
        assert ws.envoyes == [{"type": "err", "reason": pont.ERR_LECTURE_SEULE}]
        assert noeud.publishers["corps_sur/rearmer"].messages == []
        _ecrivain(noeud)
        ws = _WsFactice()
        _envoyer(pont, noeud, ws, "c1", {"type": "corps_sur_rearmer"})
        assert ws.envoyes == [{"type": "ack", "topic": "corps_sur_rearmer"}]
        assert [type(m).__name__ for m in noeud.publishers["corps_sur/rearmer"].messages] == ["Empty"]


def test_pont_verdicts_diffuses_en_flux(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    recus = []
    noeud.feed_sink = recus.append
    verdict = {"id": "p1", "ok": False, "code": "contrat", "detail": ["x"]}
    for topic in ("data_edit_result", "validation_sim", "roues_refusees"):
        assert noeud.abonnements[topic].qos == 10   # volatile, comme les publieurs
        noeud.abonnements[topic].rappel(rclpy_factice.StringTime(msg=json.dumps(verdict)))
    assert recus == [build_feed(t, verdict) for t in ("data_edit_result", "validation_sim", "roues_refusees")]


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_pont_api_data_de_bout_en_bout(pont, monkeypatch, donnees_banc):
    from aiohttp.test_utils import TestClient, TestServer

    noeud = _creer_noeud(pont, monkeypatch, data_dir=str(donnees_banc))

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            reponse = await client.get("/api/data", params={"kind": "sequence"})
            assert reponse.status == 200
            assert await reponse.json() == [{"name": "dos/a", "rejeu": "a_faire"},
                                            {"name": "dos/r", "rejeu": "a_faire", "roues": "a_faire"}]
            reponse = await client.get("/api/data", params={"kind": "sequence", "name": "dos/a"})
            assert await reponse.json() == {"name": "dos/a", "content": {"duration": 1000, "neck": [[0, 0.5]]},
                                            "sha256": SHA_SEQ_A}
            for params in ({"kind": "sequence", "name": "../x"}, {"kind": "sequence", "name": "dos/zz"},
                           {"kind": "relais"}, {}):
                assert (await client.get("/api/data", params=params)).status == 404, params

    asyncio.run(scenario())


@pytest.mark.filterwarnings("ignore:It is recommended to use web.AppKey")
def test_pont_un_disque_lent_ne_retient_pas_la_boucle(pont, monkeypatch, donnees_banc):
    """La même boucle envoie le zéro de la conduite web."""
    import threading
    from aiohttp.test_utils import TestClient, TestServer
    from didier_web import api_lecture

    noeud = _creer_noeud(pont, monkeypatch, data_dir=str(donnees_banc))
    fini = threading.Event()
    lent = lambda *_: [{"attendu": fini.wait(5)}]  # noqa: E731
    monkeypatch.setattr(api_lecture.lecture_donnees, "lister", lent)
    monkeypatch.setattr(api_lecture.lecture_donnees, "bugs_joues", lent)
    monkeypatch.setattr(api_lecture, "build_catalog", lent)

    async def scenario():
        async with TestServer(pont.build_app(noeud)) as serveur, TestClient(serveur) as client:
            for url in ("/api/data?kind=sequence", "/api/bugs-joues", "/api/catalog"):
                fini.clear()
                demande = asyncio.create_task(client.get(url))
                await asyncio.sleep(0.1)        # la boucle tourne pendant la lecture : c'est elle qui la libère
                assert not demande.done(), url
                fini.set()
                assert await (await demande).json() == [{"attendu": True}], url

    asyncio.run(scenario())


# --- La page : panneau masqué, une seule voie d'écriture ---

def test_scene_editeur_masque_par_defaut_dans_la_colonne_conversation():
    html = _lire("scene.html")
    assert '<details id="scene-editeur" class="scene-editeur" hidden>' in html
    conversation = html[html.index('<section class="scene-conversation"'):html.index("</main>")]
    assert 'id="scene-editeur"' in conversation
    # Les quatre familles, dans cet ordre, et les deux zones d'image du contrat.
    familles = re.findall(r'<option value="(\w+)"', html[html.index('id="editeur-famille"'):])[:4]
    assert familles == ["sequence", "expression", "lumiere", "brique"]
    assert re.findall(r'<option value="(\w+)"', html[html.index('id="editeur-image-zone"'):])[:2] == [
        "mouth", "eye"]
    assert 'id="editeur-valider-roues" type="button" hidden' in html


def test_scene_editeur_garde_sa_hauteur_et_le_panneau_defile():
    """T215 : à 1300 × 800, audio et oreille dépliés, l'éditeur tombait à 172 px pour 493 de contenu."""
    def regles(selecteur):
        corps = re.findall(r"^" + re.escape(selecteur) + r" \{(.*?)\}", _lire("scene.css"), re.M | re.S)
        assert len(corps) == 1, selecteur
        return dict(re.findall(r"([\w-]+): ([^;]+);", corps[0]))

    assert regles(".scene-editeur[open]") == {"flex": "1 0 auto"}      # grandit, ne rétrécit jamais
    assert regles(".scene-conversation")["overflow-y"] == "auto"


def test_scene_editeur_suit_le_hello_et_l_ecriture():
    js, commun = _lire_scene(), _lire("commun.js")
    assert "state.dataEdit = !!msg.data_edit;" in commun
    assert "state.validationSim = !!msg.validation_sim;" in commun
    assert "const montrer = Boolean(state.dataEdit);" in js and "panneau.hidden = !montrer;" in js
    # Les quatre envois sont inertes en lecture seule (Charger, qui lit, ne l'est pas).
    selecteur = js[js.index('document.querySelectorAll(".bouton-catalogue'):js.index(".forEach((el) => { el.disabled")]
    for ident in ("#editeur-envoyer", "#editeur-rejouer", "#editeur-valider-roues", "#editeur-image-envoyer"):
        assert ident in selecteur
    assert "#editeur-charger" not in selecteur
    # Le bouton de validation n'existe qu'en sim (hello.validation_sim).
    assert "state.validationSim && familleEditeur() === \"sequence\"" in js


def test_scene_editeur_n_ecrit_que_par_data_edit_et_valider_roues():
    js = _lire_scene()
    assert 'envoyer({ type: "data_edit", demande: demande });' in js
    assert 'envoyer({ type: "valider_roues", id: id, name: name, empreinte: empreinte });' in js
    assert not re.search(r'envoyer(Cmd|Saisie)\("(data_edit|validation_sim_demande)"', js)
    assert "const EDITEUR_ATTENTE_MS = 5000;" in js
    # JSON illisible : erreur locale, AUCUN envoi (le return précède la construction).
    bloc = js[js.index("function envoyerTexte()"):js.index("function texteVerdict")]
    assert bloc.index("JSON.parse") < bloc.index("return;\n  }\n  const demande")


def test_scene_corps_sur_bouton_rearmer_regles_gravees():
    """Lot A0-5 : groupe « Corps sûr » HORS .scene-repetition (robot ET sim) ; « Réarmer »
    désactivé au chargement, actif seulement en VERROU ET avec la main, une demande à la fois ;
    envoie le seul type corps_sur_rearmer ; le refus du nœud est dit (cause encore là)."""
    html = _lire("scene.html")
    groupe = html[html.index('<div id="scene-corps-sur"'):html.index('<p id="corps-sur-detail"')]
    assert "scene-repetition" not in groupe
    assert '<button id="corps-sur-rearmer" type="button" disabled' in groupe
    js = _lire_scene()
    assert '$("corps-sur-rearmer").disabled = !(state.isWriter && verrou && corpsSur.demande === null);' in js
    assert 'const verrou = corpsSur.etat !== null && corpsSur.etat.etat === "VERROU";' in js
    assert 'envoyer({ type: "corps_sur_rearmer" });' in js
    assert "réarmement refusé : cause encore là" in js
    # Un err du pont pendant la demande est dit tel quel (pas « cause encore là »).
    assert "surReponseRearmer(msg);" in js and '"réarmement refusé par le pont : " + msg.reason' in js


# ------------------------------------------------- lot S3 (28/11) : Séance en haut, Réarmer qui parle
def _raisons_rearmer(appels):
    """Résultats de raisonRearmerInactif(...) pour chaque appel, calculés par le VRAI scene.js
    (la fonction seule, extraite du fichier : le reste de la page exige un DOM)."""
    import subprocess
    js = _lire_scene()
    m = re.search(r"^function raisonRearmerInactif\(.*?^}\n", js, re.S | re.M)
    assert m is not None, "raisonRearmerInactif introuvable dans scene.js"
    script = m.group(0) + "\nconsole.log(JSON.stringify(" + json.dumps(appels) \
        + ".map(a => raisonRearmerInactif(...a))));"
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(sortie.stdout)


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : scene.js non joué")
def test_scene_rearmer_dit_pourquoi_il_est_inactif():
    """Séance du 24/11 : « Réarmer » grisé et muet sans la main. Sans la main, la page dit de la
    prendre (quel que soit l'état) ; avec la main hors VERROU, elle dit pourquoi ; "" = actif."""
    assert _raisons_rearmer([
        [False, "VERROU", False], [False, "ARME", False], [False, None, False],
        [True, "VERROU", False], [True, "VERROU", True],
        [True, None, False], [True, "ARME", False], [True, "DEMARRAGE", False],
        [True, "PAUSE_DUREE", False], [True, "INCONNU", False],
    ]) == [
        "prends la main d'abord pour réarmer",
        "prends la main d'abord pour réarmer",
        "prends la main d'abord pour réarmer",
        "",
        "",
        "rien à réarmer : aucun état reçu du corps sûr",
        "rien à réarmer : le corps sûr est armé",
        "rien à réarmer : au démarrage, il s'arme seul dès que la cause disparaît",
        "rien à réarmer : Réarmer ne sert qu'en VERROU",
        "rien à réarmer : Réarmer ne sert qu'en VERROU",
    ]


def test_scene_rearmer_raison_affichee_sans_toucher_a_la_regle():
    """La raison s'affiche sous le bouton et dans son title ; la règle d'activation reste la ligne
    gravée par test_scene_corps_sur_bouton_rearmer_regles_gravees (main ET VERROU, côté page) —
    le pont et le nœud refusent de toute façon."""
    html = _lire("scene.html")
    groupe = html[html.index('<div id="scene-corps-sur"'):html.index('<p id="corps-sur-detail"')]
    # Au chargement on n'a pas la main : la raison est déjà écrite, avant tout JS.
    assert '<p id="corps-sur-raison" class="scene-note scene-raison">prends la main d\'abord pour réarmer</p>' in groupe
    js = _lire_scene()
    assert '$("corps-sur-raison").textContent = raison;' in js
    assert '$("corps-sur-rearmer").title = raison ? "inactif : " + raison : TITRE_REARMER;' in js
    # La raison est recalculée à chaque changement d'écriture (surLiaison) et d'état du corps.
    assert js.count("majBoutonRearmer();") >= 5


def test_scene_seance_dans_le_bandeau_et_toujours_sim_seulement():
    """Séance du 26/11 : « Séance → Démarrer » était en bas du rail, il fallait défiler. Il vit dans
    le BANDEAU (en tête de page, PC et téléphone), juste après « Prendre la main », toujours sous
    scene-repetition + hidden ; plus rien de la séance dans « Préparer »."""
    html = _lire("scene.html")
    bandeau = html[html.index('<header id="bandeau">'):html.index("</header>")]
    seance = bandeau[bandeau.index('<span id="scene-seance"'):]
    assert seance.startswith('<span id="scene-seance" class="scene-seance scene-repetition" hidden>')
    assert bandeau.index('id="btn-prendre-main"') < bandeau.index('id="scene-seance"') \
        < bandeau.index('id="audio-bandeau"')
    for attendu in ('data-topic="rehearsal/cmd" data-value="stop">Finir</button>',
                    'id="scene-etat-seance"'):
        assert attendu in seance
    preparer = html[html.index('<details id="scene-preparer"'):html.index("</details>", html.index('<details id="scene-preparer"'))]
    assert "rehearsal/cmd" not in preparer and "scene-etat-seance" not in preparer
    # 09/12, décision 7 : plus de « Démarrer » (le GO du panneau Jeu lance la séance qui attend).
    assert html.count('data-topic="rehearsal/cmd"') == 1 and 'data-value="start"' not in html


# ------------------------------------------------- lot L3a (28/11) : tuile « Appareils »
def test_scene_tuile_appareils_ids_graves_hors_repetition():
    """Spec L3 décision 18 : tuile générique dans la colonne technique, à côté du corps sûr,
    robot ET sim (hors .scene-repetition) ; id gravé (épreuve SO10 de la fumée sono)."""
    html = _lire("scene.html")
    debut = html.index('<div id="scene-appareils"')
    assert html.index('<div id="scene-corps-sur"') < debut
    groupe = html[debut:html.index('<div id="appareils-lignes"')]
    assert "scene-repetition" not in groupe and "<h2>Appareils</h2>" in groupe
    js = _lire_scene()
    assert "afficherAppareils(msg.appareils);" in js
    # Les boutons de la tuile sont inertes sans la main (même liste que les autres).
    assert "#audio-tester, #audio-redetecter, .appareil-bouton" in js


def test_scene_appareils_n_ecrit_que_vers_le_topic_d_ordre_de_l_organe():
    """Aucun nom de topic d'appareil écrit dans la page : elle publie vers `organe.topic_ordre`
    (jugé par le pont depuis le registre), et seulement ces trois ordres."""
    js = _lire_scene()
    bloc = js[js.index("// --- Appareils (lot L3a"):]
    assert re.findall(r"envoyerSaisie\(([^,]+),", bloc) == ["organe.topic_ordre"] * 3
    assert "sono" not in bloc


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : scene.js non joué")
def test_scene_texte_audio_avance_calculee_par_la_page():
    import subprocess
    js = _lire_scene()
    fonctions = "".join(re.search(r"^function " + nom + r"\(.*?^}\n", js, re.S | re.M).group(0)
                        for nom in ("secondes", "texteAudio"))
    appels = [
        [{"actif": False, "texte": "silence"}, 0],
        [{"actif": True, "texte": "bugs-joues/begaiement.wav", "debut_ms": 1000, "duree_ms": 2160}, 2200],
        [{"actif": True, "texte": "a.wav", "debut_ms": 1000, "duree_ms": 2160}, 9000],
        [{"actif": True, "texte": "a.wav", "debut_ms": None, "duree_ms": None}, 9000],
    ]
    script = fonctions + "\nconsole.log(JSON.stringify(" + json.dumps(appels) \
        + ".map(a => texteAudio(...a))));"
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(sortie.stdout) == [
        "silence", "♪ bugs-joues/begaiement.wav — 1,2 / 2,2 s", "♪ a.wav — 2,2 / 2,2 s", "♪ a.wav"]


def _fonctions_js(js, *noms):
    return "".join(re.search(r"^(?:async )?function " + nom + r"\(.*?^}\n", js, re.S | re.M).group(0) for nom in noms)


def _jouer_js(script):
    import subprocess
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(sortie.stdout)


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : commun.js non joué")
def test_page_ack_de_stop_avec_rates_flashe_en_echec():
    """28/11 : un ack de STOP qui liste des envois ratés flashe le bouton en ÉCHEC et nomme les
    topics au journal d'erreurs ; sans raté (ou ack ordinaire), flash vert."""
    script = _fonctions_js(_lire("commun.js"), "envoisRates", "traiterMessageServeur") + """
const traces = [];
const bouton = "btn";
const state = { attenteAck: {} };
const liaison = {};
function $(id) { return id; }
function flash(el, ok) { traces.push(["flash", el, ok]); }
function logErreur(m) { traces.push(["err", m]); }
for (const msg of [{ type: "ack", topic: "scene_stop", rates: ["animation", "jeu/console"] },
                   { type: "ack", topic: "scene_stop", rates: [] },
                   { type: "ack", topic: "face" }]) {
  state.attenteAck[msg.topic] = bouton;
  traiterMessageServeur(msg);
}
console.log(JSON.stringify(traces));"""
    assert _jouer_js(script) == [
        ["err", "STOP incomplet, envois ratés : animation, jeu/console"], ["flash", "btn", False],
        ["flash", "btn", True],
        ["flash", "btn", True]]


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : commun.js non joué")
def test_page_restee_ouverte_relance_ses_flux_quand_le_serveur_revient():
    """28/12 : sim relancée, page ouverte ; le flux du visage s'est terminé sans erreur et l'image restait
    figée. À la DEUXIÈME liaison, chaque flux déjà chargé est redemandé, jamais un flux non annoncé."""
    script = _fonctions_js(_lire("commun.js"), "connecter", "creerFluxMjpeg") + """
const traces = [];
const elements = {};
function $(id) { return elements[id] || (elements[id] = { addEventListener() {}, naturalWidth: 0, hidden: false,
  set src(v) { traces.push(v); } }); }
globalThis.setInterval = () => 1; globalThis.clearInterval = () => {};
const RECONNECT_MIN_MS = 1000, FLUX_RETRY_MS = 5000, FLUX_WATCH_MS = 500;
const fluxMjpeg = [];
const state = { dejaConnecte: false };
function urlWebSocket() { return "ws"; }
function majBadgeConnexion() {}
let ouvrir;
globalThis.WebSocket = class { addEventListener(type, f) { if (type === "open") { ouvrir = f; } } };
creerFluxMjpeg("visage", "p1", () => "visage").charger();
creerFluxMjpeg("perception", "p2", () => "perception");
connecter(); ouvrir(); traces.push("première");
connecter(); ouvrir(); traces.push("deuxième");
console.log(JSON.stringify(traces));"""
    assert _jouer_js(script) == ["visage", "première", "visage", "deuxième"]


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : scene_onglets.js non joué")
def test_config_fermee_ne_laisse_que_jouer_et_bugs():
    """28/12 : ⚙ range réglages, coulisses, technique et avis ; un renvoi vers un onglet rangé l'ouvre."""
    html = _lire("scene.html")
    ranges = re.findall(r'data-onglet-cible="(\w+)" data-config', html)
    assert ranges == ["reglages", "coulisses", "technique"]
    assert re.search(r'<button id="bugs-couper"[^>]*>', html).group(0).count("data-config") == 0
    script = _fonctions_js(_lire("scene_onglets.js"), "montrerConfig", "choisirOnglet", "boutonOnglet") + """
const CLE_ONGLET = "o", CLE_CONFIG = "c";
const memoire = {};
globalThis.localStorage = { setItem(k, v) { memoire[k] = v; } };
const el = (nom, config) => ({ dataset: { ongletCible: nom }, setAttribute() {}, classList: { remove() {} },
                               hasAttribute: () => config });
const boutons = [el("jouer", false), el("bugs", false), el("reglages", true)];
let ouverte = false;
const $ = () => ({ setAttribute() {}, scrollTop: 0, scrollHeight: 0 });
globalThis.document = { body: { classList: { toggle(c, on) { ouverte = on; } } },
  querySelector: (s) => boutons.find((b) => s.includes('"' + b.dataset.ongletCible + '"')),
  querySelectorAll: (s) => (s.startsWith("#scene-onglets") ? boutons : []) };
const vus = [];
for (const nom of ["bugs", "reglages"]) { choisirOnglet(nom); vus.push([memoire.o, ouverte]); }
console.log(JSON.stringify(vus));"""
    assert _jouer_js(script) == [["bugs", False], ["reglages", True]]


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : scene.js non joué")
def test_page_scene_gros_stop_envoie_un_seul_scene_stop():
    """Le gros STOP du panneau « Jeu » envoie UN message `scene_stop` (la liste est côté
    serveur), jamais `jeu/console` composé par la page ; les autres boutons du jeu, si."""
    script = _fonctions_js(_lire_scene(), "envoyerJeu") + """
const traces = [];
const state = { isWriter: true, attenteAck: {} };
const jeu = { intention: null };
function envoyer(o) { traces.push(["ws", o]); }
function envoyerSaisie(t, v, b) { traces.push(["saisie", t, v]); }
envoyerJeu("stop", "btn-stop");
envoyerJeu("go", "btn-go");
traces.push(["attente", state.attenteAck.scene_stop]);
state.isWriter = false;
envoyerJeu("stop", "btn-stop");
console.log(JSON.stringify(traces));"""
    assert _jouer_js(script) == [
        ["ws", {"type": "scene_stop"}],
        ["saisie", "jeu/console", {"cmd": "go", "presence": True}],
        ["attente", "btn-stop"],
        ["ws", {"type": "scene_stop"}]]         # sans la main aussi


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : scene_led.js non joué")
def test_page_scene_couper_un_bug_tait_aussi_un_son_qui_deborde():
    """B2a : `animation=false` n'arrête plus le son d'une séquence déjà finie ; « Couper » le dit donc."""
    script = _fonctions_js(_lire("scene_led.js"), "installerBugs") + """
const traces = [];
const state = { isWriter: true };
let clic;
function $(id) { return { addEventListener: (_, f) => { clic = f; } }; }
function envoyerSaisie(t, v, b) { traces.push([t, v]); }
function envoyerCmd(t, v) { traces.push([t, v]); }
function urlHttp(u) { return u; }
function fetch() { return Promise.reject(new Error("hors ligne")); }
function logErreur() {}
installerBugs();
clic();
state.isWriter = false;
clic();
console.log(JSON.stringify(traces));"""
    assert _jouer_js(script) == [["animation", False], ["audio", "stop"]]


# ------------------------------------------------- lot L3a (28/11) : STOP et appareils (relecture adverse)
def test_stop_appareils_seulement_types_connus_et_whitelistes(monkeypatch):
    from theatre_contrats import appareils
    assert stop_appareils_commands(effective_whitelist(False)) == [("sono/audio", "stop"), ("sono/relais", "stop")]
    # Un 3e type d'organe au registre (hors whitelist, sans publisher) n'entre pas dans le STOP.
    monkeypatch.setitem(appareils.REGISTRE, "lumieres", {"etat": "lumieres/etat",
                                                         "ordres": {"dmx": "lumieres/dmx"}})
    assert stop_appareils_commands(effective_whitelist(True)) == [("sono/audio", "stop"), ("sono/relais", "stop")]
    assert stop_appareils_commands(frozenset({"sono/relais"})) == [("sono/relais", "stop")]


def _stop(pont, monkeypatch, **params):
    # Le Twist factice de la fixture n'a pas de champs : un vrai gabarit linear/angular ici.
    monkeypatch.setattr(pont, "Twist", lambda: types.SimpleNamespace(
        linear=types.SimpleNamespace(x=None), angular=types.SimpleNamespace(z=None)))
    noeud = _creer_noeud(pont, monkeypatch, drive_enabled=True, **params)
    noeud.sessions.authenticate("c1", token=None, now_s=0.0)
    ws = _WsFactice()
    return noeud, ws


# Listes EXACTES, dans l'ordre, de tout ce que publient les vrais handlers (Twist nul compris) :
# décision de David du 28/11, « on stop tout mais on commence bien par les roues ».
STOP_REPETITION = [
    ("cmd_vel_web", (0.0, 0.0)),
    ("route", '"off"'), ("follow", '"off"'), ("jeu/console", '{"cmd": "stop"}'), ("rehearsal/cmd", '"stop"'),
    ("animation", "false"), ("audio", '"stop"'), ("face", '"stop"'), ("neck", '"stop"'),
    ("left_eye", '"stop"'), ("right_eye", '"stop"'), ("left_arm", '"stop"'), ("right_arm", '"stop"'),
    ("jeu/impro", '"off"'), ("sono/audio", '"stop"'), ("sono/relais", '"stop"'),
]
STOP_SANS_REPETITION = [e for e in STOP_REPETITION if e[0] not in ("route", "follow", "jeu/console", "rehearsal/cmd")]
SCENE_STOP_REPETITION = [("cmd_vel_web", (0.0, 0.0)), ("follow", '"off"'), ("animation", "false"),
                         ("jeu/console", '{"cmd": "stop"}'), ("audio", '"stop"')]
SCENE_STOP_SANS_REPETITION = [e for e in SCENE_STOP_REPETITION if e[0] not in ("follow", "jeu/console")]
BOUTONS_STOP = [("stop_all", STOP_REPETITION), ("scene_stop", SCENE_STOP_REPETITION)]


def _espionner(noeud, monkeypatch, ws=None, casse=None):
    """Remplace le publish de CHAQUE publisher du nœud : l'ordre global de tout ce qui part
    (rien d'autre ne peut sortir sans passer par là). `ws` : ses envois entrent dans la même
    liste (l'ordre envois / ack). `casse` : topic dont le publish lève."""
    ordre = []
    for topic, pub in noeud.publishers.items():
        def publier(m, t=topic):
            if t == casse:
                raise RuntimeError("publish cassé")
            ordre.append((t, (m.linear.x, m.angular.z) if t == "cmd_vel_web" else m.msg))
        monkeypatch.setattr(pub, "publish", publier)
    if ws is not None:
        async def envoyer(payload):
            ordre.append(("ws", payload))
        monkeypatch.setattr(ws, "send_json", envoyer)
    return ordre


def _appuyer(pont, noeud, ws, bouton, client="c1"):
    asyncio.run(pont.handle_client_message(noeud, {"clients": {}}, client, ws, '{"type":"%s"}' % bouton))


def _erreurs(noeud):
    return [t for n, t in noeud.journal.lignes if n == "error"]


@pytest.mark.parametrize("bouton, attendu", BOUTONS_STOP)
def test_pont_stop_twist_nul_d_abord_puis_liste_exacte_et_ack_en_dernier(pont, monkeypatch, bouton, attendu):
    noeud, ws = _stop(pont, monkeypatch, rehearsal_enabled=True)
    ordre = _espionner(noeud, monkeypatch, ws=ws)
    _appuyer(pont, noeud, ws, bouton)
    # L'ack APRÈS tous les envois : il dit ce qui est parti.
    assert ordre == attendu + [("ws", {"type": "ack", "topic": bouton, "rates": []})]
    assert _erreurs(noeud) == []


@pytest.mark.parametrize("bouton, attendu", [("stop_all", STOP_SANS_REPETITION),
                                             ("scene_stop", SCENE_STOP_SANS_REPETITION)])
def test_pont_stop_sans_repetition_ni_route_ni_console_et_aucune_erreur(pont, monkeypatch, bouton, attendu):
    noeud, ws = _stop(pont, monkeypatch)
    ordre = _espionner(noeud, monkeypatch)
    _appuyer(pont, noeud, ws, bouton)
    assert ordre == attendu
    assert ws.envoyes == [{"type": "ack", "topic": bouton, "rates": []}]
    assert _erreurs(noeud) == []


@pytest.mark.parametrize("bouton, casse", [(b, t) for b, liste in BOUTONS_STOP for t, _ in liste])
def test_pont_stop_un_envoi_qui_leve_n_empeche_ni_les_suivants_ni_l_ack(pont, monkeypatch, bouton, casse):
    noeud, ws = _stop(pont, monkeypatch, rehearsal_enabled=True)
    ordre = _espionner(noeud, monkeypatch, casse=casse)
    _appuyer(pont, noeud, ws, bouton)
    assert ordre == [e for e in dict(BOUTONS_STOP)[bouton] if e[0] != casse]
    assert ws.envoyes == [{"type": "ack", "topic": bouton, "rates": [casse]}]
    attendu = ("STOP : Twist nul impossible : RuntimeError('publish cassé')" if casse == "cmd_vel_web"
               else "STOP : arrêt de {} impossible : RuntimeError('publish cassé')".format(casse))
    assert _erreurs(noeud) == [attendu]


@pytest.mark.parametrize("bouton", ["stop_all", "scene_stop"])
def test_pont_stop_part_sans_la_main_mais_pas_sans_authentification(pont, monkeypatch, bouton):
    """Relecture du 31/12 : un Wi-Fi calé 3 s fait perdre la main, jamais le STOP."""
    noeud, ws = _stop(pont, monkeypatch, rehearsal_enabled=True)
    noeud.sessions.authenticate("c2", token=None, now_s=0.0)   # c1 garde la main
    ordre = _espionner(noeud, monkeypatch)
    _appuyer(pont, noeud, ws, bouton, client="inconnu")
    assert ordre == [] and ws.envoyes == [pont.build_err(pont.ERR_LECTURE_SEULE)]
    _appuyer(pont, noeud, ws, bouton, client="c2")
    assert ordre == dict(BOUTONS_STOP)[bouton]


def test_pont_le_stop_de_la_telecommande_coupe_la_conduite_web(pont, monkeypatch):
    noeud, _ws = _stop(pont, monkeypatch)
    ordre = _espionner(noeud, monkeypatch)
    horloge = [10.0]
    monkeypatch.setattr(pont.time, "monotonic", lambda: horloge[0])
    noeud.on_drive_received(1.0, 0.0, 10.0)
    ordre.clear()
    message = types.SimpleNamespace(msg='{"cmd": "stop"}', time=0)
    noeud.abonnements["jeu/console"].rappel(message)
    assert ordre == [("cmd_vel_web", (0.0, 0.0))]
    for k in range(1, 20):                              # manette restée poussée, 15 Hz
        noeud.on_drive_received(1.0, 0.0, 10.0 + k * 0.066)
    assert ordre == [("cmd_vel_web", (0.0, 0.0))]
    noeud.on_drive_received(1.0, 0.0, 12.0)             # lâchée, puis reprise
    assert len(ordre) == 2 and ordre[1][1][0] > 0


@pytest.mark.parametrize("texte", ["[" * 100000, "1" * 5000, '{"brightness": 1' + "0" * 400 + "}", '"\\ud800"', '{"v": NaN}'],
                         ids=["imbrique", "entier_geant", "hors_flottant", "surrogat", "nan"])
@pytest.mark.parametrize("topic", ["chat_transcript", "robot_lights", "face", "corps/etat", "ticket"])
def test_pont_aucun_texte_recu_ne_tue_le_fil_ros(pont, monkeypatch, tmp_path, topic, texte):
    noeud = _creer_noeud(pont, monkeypatch, tickets_dir=str(tmp_path))
    noeud.abonnements[topic].rappel(types.SimpleNamespace(msg=texte, time=0))


def test_pont_un_nan_recu_ne_fige_pas_la_page(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    noeud.abonnements["corps/etat"].rappel(types.SimpleNamespace(msg='{"v": [NaN, 1e999, 2.5, "a"]}', time=0))
    assert noeud.snapshot_topics()["corps/etat"]["msg"] == {"v": [None, None, 2.5, "a"]}


def test_pont_un_apercu_qui_leve_ne_tue_pas_le_fil_ros(pont, monkeypatch):
    noeud = _creer_noeud(pont, monkeypatch)
    noeud.apercu_lumieres.recevoir = lambda *a: float("vite")
    noeud.abonnements["robot_lights"].rappel(types.SimpleNamespace(msg='"rouge"', time=0))
    assert noeud.last_topics["robot_lights"]["msg"] == "rouge" and len(_erreurs(noeud)) == 1


@pytest.mark.parametrize("bouton", ["stop_all", "scene_stop"])
def test_pont_stop_clot_la_salve_de_pilotage(pont, monkeypatch, bouton):
    """publish_drive_zero remet drive_flow à zéro : après le STOP, la boucle 20 Hz n'a plus de
    zéro en attente (la salve est close) et le pilotage n'est plus « actif »."""
    noeud, ws = _stop(pont, monkeypatch)
    noeud.on_drive_received(1.0, 0.0, now_s=10.0)
    assert noeud._drive_active is True       # témoin : la salve est ouverte (should_zero consomme)
    _appuyer(pont, noeud, ws, bouton)
    assert noeud.drive_flow.should_zero(100.0) is False
    assert noeud._drive_active is False


@pytest.mark.parametrize("bouton, attendu", [("stop_all", STOP_SANS_REPETITION[1:]),
                                             ("scene_stop", SCENE_STOP_SANS_REPETITION[1:])])
def test_pont_stop_sans_pilotage_configuration_du_vrai_robot(pont, monkeypatch, bouton, attendu):
    """drive_enabled=False (vrai robot) : pas de publisher cmd_vel_web, le Twist nul est un
    no-op (trou connu : le STOP de la page n'y arrête pas les roues) ; tout le reste part, aucun
    raté, aucune erreur."""
    monkeypatch.setattr(pont, "Twist", lambda: types.SimpleNamespace(
        linear=types.SimpleNamespace(x=None), angular=types.SimpleNamespace(z=None)))
    noeud = _creer_noeud(pont, monkeypatch, domaine="42")
    noeud.sessions.authenticate("c1", token=None, now_s=0.0)
    ws = _WsFactice()
    assert "cmd_vel_web" not in noeud.publishers
    ordre = _espionner(noeud, monkeypatch)
    _appuyer(pont, noeud, ws, bouton)
    assert ordre == attendu
    assert ws.envoyes == [{"type": "ack", "topic": bouton, "rates": []}]
    assert _erreurs(noeud) == []


def test_pont_stop_organe_inconnu_au_registre(pont, monkeypatch):
    from theatre_contrats import appareils
    monkeypatch.setitem(appareils.REGISTRE, "lumieres", {"etat": "lumieres/etat",
                                                         "ordres": {"dmx": "lumieres/dmx"}})
    noeud, ws = _stop(pont, monkeypatch)
    asyncio.run(pont.handle_client_message(noeud, {"clients": {}}, "c1", ws, '{"type":"stop_all"}'))
    assert "lumieres/dmx" not in noeud.publishers
    assert len(noeud.publishers["cmd_vel_web"].messages) == 1
    assert ws.envoyes == [{"type": "ack", "topic": "stop_all", "rates": []}]


# ------------------------------------------------- relecture adverse de L3a (28/11) : rien d'écarté en silence
def test_ordres_hors_stop_complement_du_stop(monkeypatch):
    from theatre_contrats import appareils
    assert ordres_hors_stop(effective_whitelist(False)) == []
    monkeypatch.setitem(appareils.REGISTRE, "lumieres", {"etat": "lumieres/etat",
                                                         "ordres": {"dmx": "lumieres/dmx"}})
    assert ordres_hors_stop(effective_whitelist(False)) == [("lumieres", "dmx", "lumieres/dmx")]
    assert ordres_hors_stop(frozenset({"sono/relais"})) == [
        ("sono", "audio", "sono/audio"), ("lumieres", "dmx", "lumieres/dmx")]


def test_pont_journalise_au_demarrage_un_ordre_hors_stop(pont, monkeypatch):
    from theatre_contrats import appareils
    noeud = _creer_noeud(pont, monkeypatch)
    assert [t for n, t in noeud.journal.lignes if n == "error" and t.startswith("STOP")] == []
    monkeypatch.setitem(appareils.REGISTRE, "lumieres", {"etat": "lumieres/etat",
                                                         "ordres": {"dmx": "lumieres/dmx"}})
    noeud = _creer_noeud(pont, monkeypatch)
    assert [t for n, t in noeud.journal.lignes if n == "error" and t.startswith("STOP")] == [
        "STOP : l'ordre lumieres/dmx de l'appareil lumieres (type 'dmx') n'est PAS arrêté par STOP"
        " (type d'organe inconnu ou hors whitelist)"]


def test_pont_stop_all_arrete_la_sono_en_dernier_apres_les_roues(pont, monkeypatch):
    """L3b : la sono est arrêtée par stop_all, en partie 3 (« le reste »), APRÈS le Twist nul et
    animation=false (roues d'abord, PR #67) — ordre réellement envoyé par le pont, gravé."""
    noeud, ws = _stop(pont, monkeypatch)
    envois = []
    monkeypatch.setattr(noeud, "publish_drive_zero", lambda: envois.append("cmd_vel_web"))
    monkeypatch.setattr(noeud, "publish_cmd", lambda topic, valeur, time_ms=0: envois.append((topic, valeur)))
    asyncio.run(pont.handle_client_message(noeud, {"clients": {}}, "c1", ws, '{"type":"stop_all"}'))
    assert envois == ["cmd_vel_web", ("animation", False), ("audio", "stop"), ("face", "stop"),
                      ("neck", "stop"), ("left_eye", "stop"), ("right_eye", "stop"), ("left_arm", "stop"),
                      ("right_arm", "stop"), ("jeu/impro", "off"), ("sono/audio", "stop"),
                      ("sono/relais", "stop")]
    assert ws.envoyes == [{"type": "ack", "topic": "stop_all", "rates": []}]



# --- Revue externe du 31/12 : STOP et conduite, plafonds, écriture périmée, client lent ----
def test_stop_puis_manette_restee_poussee_ne_roule_pas(pont, monkeypatch):
    """5.1 : la page continue d'émettre à 15 Hz après le STOP ; rien ne repart avant 0,3 s de silence."""
    noeud = _creer_noeud(pont, monkeypatch, drive_enabled=True)
    envoyes = []
    noeud.publish_twist = lambda lin, ang: envoyes.append((lin, ang))
    noeud.on_drive_received(1.0, 0.0, 10.0)
    assert envoyes.pop()[0] > 0
    monkeypatch.setattr(pont.time, "monotonic", lambda: 10.0)
    commandes = sys.modules["didier_web.commandes_ws"]
    commandes._envoyer_stop(noeud, [])
    assert envoyes == [(0.0, 0.0)]
    noeud.on_drive_received(0.0, 0.0, 10.01)        # le zéro que la page envoie avec son STOP ne lève rien
    for i in range(1, 60):
        noeud.on_drive_received(1.0, 0.0, 10.0 + i * 0.066)
    assert set(envoyes) == {(0.0, 0.0)}
    noeud.on_drive_received(1.0, 0.0, 10.0 + 59 * 0.066 + 0.31)     # lâchée, puis reprise
    assert envoyes[-1][0] > 0


@pytest.mark.parametrize("plafond", [float("nan"), float("inf"), -0.3, 0.0])
def test_un_plafond_non_fini_ou_negatif_refuse_le_pilotage(pont, monkeypatch, plafond):
    noeud = _creer_noeud(pont, monkeypatch, drive_enabled=True, max_linear=plafond)
    assert noeud.drive_enabled is False and noeud.twist_pub is None


def test_un_battement_trop_tard_ne_ressuscite_pas_l_ecriture():
    """5.5 : battement à 3,9 s, contrôle à 4 s : l'écriture devait tomber à 3 s."""
    sessions = web_protocol.SessionManager("")
    sessions.authenticate("c1", None, 0.0)
    assert sessions.heartbeat("c1", 3.0) is True
    assert sessions.heartbeat("c1", 6.9) is False
    assert sessions.check_timeouts(7.0) == "c1"


def test_un_client_qui_ne_lit_plus_est_coupe(pont, monkeypatch):
    """5.5 : sans délai, il bloquait la boucle qui publie « perte d'écriture -> Twist nul »."""
    diffusion = sys.modules["didier_web.diffusion_ws"]
    monkeypatch.setattr(diffusion, "ENVOI_MAX_S", 0.02)
    coupes = []

    class Lent:
        closed = False
        _req = types.SimpleNamespace(transport=types.SimpleNamespace(abort=lambda: coupes.append(1)))

        async def send_json(self, _payload):
            await asyncio.sleep(3600)
    vif = _ClientFactice()

    async def scenario():
        await asyncio.wait_for(diffusion._broadcast({"clients": {"a": Lent(), "b": vif}}, {"type": "state"}), 2)
    asyncio.run(scenario())
    assert coupes == [1] and vif.recus == [{"type": "state"}]


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : app.js non joué")
def test_page_apres_stop_la_manette_doit_revenir_au_repos():
    source = (PACKAGE_WEB / "static" / "app.js").read_text(encoding="utf-8")
    fonction = source[source.index("function consignePilotage()"):source.index("function lireManette()")]
    stop = source[source.index('$("btn-stop-contenus")'):source.index("// --- Système (double")]
    script = """
    const drive = { padActive: false, attendRelache: false };
    let manche = { x: 1, z: 0 };
    function lireManette() { return manche; }
    let presser; const $ = () => ({ addEventListener: (_e, f) => { presser = f; } });
    const envoyer = () => {}; const arreterPilotage = () => {};
    %s
    %s
    const vus = [consignePilotage()];
    presser();
    vus.push(consignePilotage(), consignePilotage());
    manche = null; vus.push(consignePilotage());
    manche = { x: 1, z: 0 }; vus.push(consignePilotage());
    console.log(JSON.stringify(vus));
    """ % (fonction, stop)
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(sortie.stdout) == [{"x": 1, "z": 0}, None, None, None, {"x": 1, "z": 0}]


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="node absent : commun.js non joué")
def test_page_un_flux_video_fini_est_dit_et_redemande():
    """5.13 : la dernière image d'une caméra morte restait affichée comme vivante."""
    source = (PACKAGE_WEB / "static" / "commun.js").read_text(encoding="utf-8")
    code = source[source.index("const FLUX_RETRY_MS"):source.index("// --- Vidéo (flux MJPEG /video)")]
    script = """
    const minuteurs = []; let n = 0;
    globalThis.setInterval = () => 0; globalThis.clearInterval = () => {};
    globalThis.setTimeout = (f, ms) => { minuteurs.push({ id: ++n, f, ms }); return n; };
    globalThis.clearTimeout = (id) => { const i = minuteurs.findIndex((m) => m.id === id);
                                        if (i >= 0) { minuteurs.splice(i, 1); } };
    const ecoutes = {}; const srcs = [];
    const img = { naturalWidth: 640, addEventListener: (e, f) => { ecoutes[e] = f; }, set src(u) { srcs.push(u); } };
    const placeholder = { hidden: false };
    const $ = (id) => (id === "img" ? img : placeholder);
    %s
    creerFluxMjpeg("img", "p", () => "/video").charger();
    ecoutes.load(); ecoutes.load();
    const vu = [placeholder.hidden, minuteurs.map((m) => m.ms), srcs.length];
    minuteurs[0].f();
    console.log(JSON.stringify([vu, placeholder.hidden, minuteurs.length, srcs.length]));
    """ % code
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(sortie.stdout) == [[True, [3000], 1], False, 0, 2]
