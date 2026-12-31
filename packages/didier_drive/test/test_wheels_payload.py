"""Tests du parsing pur du payload roues (didier_drive.wheels_payload).

Couvre toutes les formes `wheels` des séquences JSON (voir wheels_payload.py). L5-1 : chez
didier_drive ; les constantes se comparent au contrat (theatre_contrats), source unique
(l'ancien shim utils_static qui les ré-exportait est supprimé).
"""

import ast
import pathlib

import pytest

from theatre_contrats.keys import BACKWARD, FORWARD, LEFT, RIGHT, SPEED, STOP
from theatre_contrats.organs import WHEELS
from theatre_contrats.topics import ANIMATION
from didier_drive import wheels_payload
from didier_drive.wheels_payload import payload_to_pair


def imported_roots(module):
    """Racines des paquets réellement importés par un module (via son AST)."""
    tree = ast.parse(pathlib.Path(module.__file__).read_text())
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_no_wheels_key_returns_none():
    assert payload_to_pair({}) is None
    assert payload_to_pair({ANIMATION: True}) is None


def test_stop():
    assert payload_to_pair({WHEELS: STOP}) == STOP


def test_dict_left_right_is_converted_from_percent():
    assert payload_to_pair({WHEELS: {LEFT: 50, RIGHT: -100}}) == (0.5, -1.0)
    assert payload_to_pair({WHEELS: {LEFT: 0, RIGHT: 0}}) == (0.0, 0.0)


def test_pair_list_used_as_is():
    assert payload_to_pair({WHEELS: [0.3, -0.4]}) == (0.3, -0.4)
    assert payload_to_pair({WHEELS: (0.3, -0.4)}) == (0.3, -0.4)


def test_pair_list_is_clamped_to_unit_range():
    assert payload_to_pair({WHEELS: [2.0, -3.0]}) == (1.0, -1.0)


def test_string_forward():
    assert payload_to_pair({WHEELS: FORWARD}) == (0.5, 0.5)


def test_string_backward():
    assert payload_to_pair({WHEELS: BACKWARD}) == (-0.5, -0.5)


def test_string_left():
    assert payload_to_pair({WHEELS: LEFT}) == (-0.5, 0.5)


def test_string_right():
    assert payload_to_pair({WHEELS: RIGHT}) == (0.5, -0.5)


def test_speed_key_returns_none():
    assert payload_to_pair({WHEELS: {SPEED: 80}}) is None


def test_unrecognized_form_returns_none():
    assert payload_to_pair({WHEELS: {"unknown": 1}}) is None
    assert payload_to_pair({WHEELS: 42}) is None
    assert payload_to_pair({WHEELS: [0.1, 0.2, 0.3]}) is None


def test_slider_reel_de_la_telecommande():
    """Format réel émis par le slider double de la télécommande (serial_inputs
    send_sliders) : {WHEELS: {LEFT: <-100..100>, RIGHT: <-100..100>}}."""
    assert payload_to_pair({WHEELS: {LEFT: 100, RIGHT: -100}}) == (1.0, -1.0)
    assert payload_to_pair({WHEELS: {LEFT: -60, RIGHT: 60}}) == (-0.6, 0.6)


def test_up_down_non_pilotes():
    """Le D-pad manette publie {WHEELS: "UP"} / {WHEELS: "down"} (constantes
    UP="UP", DOWN="down") que le robot legacy ne traite pas : on renvoie None."""
    assert payload_to_pair({WHEELS: "UP"}) is None
    assert payload_to_pair({WHEELS: "down"}) is None


def test_payload_to_speed_retire_avec_la_branche_remote_du_pont():
    """L4d-1a (spec L4 décision 29) : le facteur vitesse du pont n'avait qu'un usage, la branche
    cmd_vel_remote supprimée ; son décodeur part avec elle."""
    assert not hasattr(wheels_payload, "payload_to_speed")


def test_module_reste_autonome():
    """didier_drive doit s'importer dans le conteneur sim sans rclpy ni
    dadou_utils_ros ni robot.* : on inspecte les imports réels (AST)."""
    roots = imported_roots(wheels_payload)
    assert roots.isdisjoint(("rclpy", "dadou_utils_ros", "robot", "didier_core")), roots


def test_constantes_alignees_avec_le_contrat():
    """Anti-dérive : les constantes du protocole sont dupliquées dans
    didier_drive (autonomie du conteneur sim, qui n'a pas dadou_utils_ros) ;
    elles doivent rester identiques aux originales (theatre_contrats)."""
    from theatre_contrats import keys, organs
    from didier_drive import wheels_payload
    for name in ("STOP", "FORWARD", "BACKWARD", "LEFT", "RIGHT", "SPEED"):
        assert getattr(wheels_payload, name) == getattr(keys, name), name
    assert wheels_payload.WHEELS == organs.WHEELS


@pytest.mark.parametrize("roues", [
    [float("nan"), float("nan")], [0.5, float("nan")], [float("inf"), 0.5], [None, 0], [True, True], ["1", 1], [[], 1],
    {"left": float("nan"), "right": 10}, {"left": None, "right": None}, {"left": True, "right": True},
    [10 ** 400, 0]])
def test_une_consigne_illisible_vaut_stop(roues):
    """T304, T310 : NaN devenait (1.0, 1.0), l'avance pleine ; null tuait le pont."""
    assert payload_to_pair({"wheels": roues}) == "stop"


def test_les_pourcents_sont_bornes_aussi():
    assert payload_to_pair({"wheels": {"left": 500, "right": -500}}) == (1.0, -1.0)
