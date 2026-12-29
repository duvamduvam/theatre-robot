"""Nœud `person_follower` (spec-suiveur-sim.md §3) avec rclpy SIMULÉ : qui a le droit de le lancer,
tout ce qui le coupe, l'état qu'il publie. La conduite elle-même est gravée par test_follow_control.py.

Le suiveur et route_driver publient sur le MÊME topic roues (cmd_vel_follow) : ces tests gravent
qu'ils n'y sont jamais ensemble, et qu'un STOP ne se défait que par un nouveau `follow on`.
Contrôlé par mutation (une par règle du §3, rapportées dans la PR).
"""
import json
import types

import pytest
import rclpy_factice


def _resume(msg):
    if isinstance(msg, rclpy_factice.Twist):
        return (round(msg.linear.x, 6), round(msg.angular.z, 6))
    return msg.msg


@pytest.fixture
def suiveur(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    banc.resume_publie = _resume
    module = banc.importer("didier_core.nodes.person_follower_node")
    horloge = {"ms": 0}
    monkeypatch.setattr(module, "_now_ms", lambda: horloge["ms"])
    noeud = module.PersonFollowerNode()
    noeud.horloge = horloge
    return noeud


def _recevoir(noeud, topic, texte):
    noeud.abonnements[topic].rappel(rclpy_factice.StringTime(msg=texte))


def _personne_loin(noeud):
    """Personne au centre, loin (hauteur 0,35, cible 0,55), sûre : tout droit, 0,25 m/s au plus."""
    noeud.abonnements["vision/person_box"].rappel(
        types.SimpleNamespace(point=types.SimpleNamespace(x=0.0, y=0.35, z=0.9)))


def _tick(noeud, n=1):
    for _ in range(n):
        noeud.horloge["ms"] += 100
        _personne_loin(noeud)
        noeud._on_tick()


def _roues(noeud):
    return [p for t, p in noeud.publies if t == "cmd_vel_follow"]


def _etats(noeud):
    return [p for t, p in noeud.publies if t == "follow_state"]


def _en_suivi(noeud, route="off"):
    _recevoir(noeud, "route_state", route)
    _recevoir(noeud, "follow", '"on"')
    _tick(noeud, 2)
    assert _roues(noeud) == [(0.05, 0.0), (0.1, 0.0)]      # témoin : il roule
    assert _etats(noeud) == ["off", "on"]
    noeud.publies.clear()


def test_demarre_desactive_etat_off_latche_et_roues_muettes(suiveur):
    _recevoir(suiveur, "route_state", "off")
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]
    qos = suiveur.publishers["follow_state"].qos
    assert (qos.depth, qos.durability) == (1, "TRANSIENT_LOCAL")
    qos = suiveur.abonnements["route_state"].qos            # sinon l'état d'avant son démarrage est perdu
    assert (qos.depth, qos.durability) == (1, "TRANSIENT_LOCAL")


@pytest.mark.parametrize("route", ["off", "arrived"])
def test_follow_on_accepte_quand_la_route_ne_conduit_pas(suiveur, route):
    _en_suivi(suiveur, route)


@pytest.mark.parametrize("route", ["on", "goto", None, "inconnu"])
def test_follow_on_refuse_tant_que_la_route_conduit_ou_est_inconnue(suiveur, route):
    if route is not None:
        _recevoir(suiveur, "route_state", route)
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]
    assert [n for n, _ in suiveur.journal.lignes].count("warning") == 1
    _recevoir(suiveur, "route_state", "off")                # le refus n'est pas une demande en attente
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


COUPURES = [
    ("route_state", "on"),
    ("route_state", "goto"),
    ("follow", '"off"'),
    ("follow", "off"),
    ("jeu/console", '{"cmd": "stop"}'),
    ("jeu/console", '{"cmd": "stop", "presence": true}'),
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "david"}'),
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "didier"}'),
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "autre"}'),
    ("rehearsal/chat_move", '"stop"'),
    ("rehearsal/chat_move", " STOP "),
]


@pytest.mark.parametrize("topic, texte", COUPURES)
def test_coupure_un_zero_franc_puis_silence_et_rien_ne_repart_seul(suiveur, topic, texte):
    _en_suivi(suiveur)
    _recevoir(suiveur, topic, texte)
    assert _etats(suiveur) == ["off"]
    _tick(suiveur, 5)                                       # la personne est toujours vue
    assert _roues(suiveur) == [(0.0, 0.0)]
    # Ni le retour de la route à « off », ni un GO, ni une parole : seul un nouveau « Suis-moi ».
    _recevoir(suiveur, "route_state", "off")
    _recevoir(suiveur, "jeu/console", '{"cmd": "go", "presence": true}')
    _recevoir(suiveur, "rehearsal/chat_move", '{"cmd": "go", "origine": "david"}')
    _tick(suiveur, 5)
    assert _roues(suiveur) == [(0.0, 0.0)]
    assert _etats(suiveur) == ["off"]
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur)
    assert _roues(suiveur) == [(0.0, 0.0), (0.05, 0.0)]     # reparti de zéro, rampe comprise
    assert _etats(suiveur) == ["off", "on"]


@pytest.mark.parametrize("topic, texte", [
    ("route_state", "off"), ("route_state", "arrived"),
    ("jeu/console", '{"presence": true}'), ("jeu/console", '{"cmd": "go"}'), ("jeu/console", "pas du json"),
    ("rehearsal/chat_move", '{"cmd": "tourner", "angle_deg": 30}'), ("rehearsal/chat_move", "pas du json"),
    ("follow", '"peut-être"'),
])
def test_le_reste_ne_coupe_rien(suiveur, topic, texte):
    _en_suivi(suiveur)
    _recevoir(suiveur, topic, texte)
    _tick(suiveur)
    assert _roues(suiveur) == [(0.15, 0.0)]
    assert _etats(suiveur) == []


def test_un_stop_a_l_arret_ne_publie_rien(suiveur):
    for topic, texte in COUPURES:
        _recevoir(suiveur, topic, texte)
    _tick(suiveur, 2)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


def test_n_ecrit_que_sa_demande_de_roues_et_son_etat(suiveur):
    assert sorted(suiveur.publishers) == ["cmd_vel_follow", "follow_state"]


def test_le_stop_de_la_console_est_celui_du_pont_et_de_la_telecommande():
    from theatre_contrats import console, topics
    assert json.dumps({"cmd": console.STOP}) == '{"cmd": "stop"}'
    assert (topics.JEU_CONSOLE, topics.REHEARSAL_CHAT_MOVE) == ("jeu/console", "rehearsal/chat_move")
