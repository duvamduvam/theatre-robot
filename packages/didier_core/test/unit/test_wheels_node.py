"""Nœud `wheels_node` (didier_core.nodes.wheels_node) avec rclpy FACTICE — lot L4d-1a, D18 (spec L4
décision 30). Le dernier maillon avant le PWM : sur le vrai robot, c'est WheelsCmdVelNode (abonné à
cmd_vel) qui tourne, avec le deadman LOCAL de 400 ms de Wheels (test_wheels.py teste l'action seule).

Procédé de test_director_node.py : rclpy, geometry_msgs et theatre_interfaces remplacés dans
sys.modules ; Wheels est la VRAIE, sur un faux PCA9685 (celui de test_wheels.py), horloge de
TimeUtils pilotée. Valeurs écrites EN DUR. Rien ne change dans le nœud : ces tests gravent
l'existant avant le protocole caméra.

Mutations contrôlées (voir le rapport du lot) : `process` retiré du minuteur, `apply_twist` aux
arguments inversés.
"""
import importlib
import logging
import sys
import types

import pytest

from dadou_utils_ros.utils.time_utils import TimeUtils
from didier_core import robot_config
from didier_core.actions.wheels import Wheels
from test.unit.test_wheels import FakePCA

T0 = 1_000_000


class _NodeFactice:
    construits = []

    def __init__(self, nom):
        self.nom = nom
        self.abonnements = {}        # topic -> (type, callback, qos)
        self.minuteurs = []          # (période s, callback)
        _NodeFactice.construits.append(self)

    def create_subscription(self, type_, topic, callback, qos):
        self.abonnements[topic] = (type_, callback, qos)

    def create_timer(self, periode, callback):
        self.minuteurs.append((periode, callback))


class _Twist:
    def __init__(self, x=0.0, z=0.0):
        self.linear = types.SimpleNamespace(x=x, y=0.0, z=0.0)
        self.angular = types.SimpleNamespace(x=0.0, y=0.0, z=z)


def _module(nom, **attributs):
    module = types.ModuleType(nom)
    module.__dict__.update(attributs)
    return module


@pytest.fixture
def horloge(monkeypatch):
    etat = {"now": T0}
    monkeypatch.setattr(TimeUtils, "current_milli_time", staticmethod(lambda: etat["now"]))
    return etat


@pytest.fixture
def module(monkeypatch, horloge):
    rclpy = _module("rclpy", init=lambda args=None: None, ok=lambda: False, shutdown=lambda: None,
                    spin_once=lambda node: None)
    faux = {
        "rclpy": rclpy,
        "rclpy.node": _module("rclpy.node", Node=_NodeFactice),
        "geometry_msgs": _module("geometry_msgs"),
        "geometry_msgs.msg": _module("geometry_msgs.msg", Twist=_Twist),
        "theatre_interfaces": _module("theatre_interfaces"),
        "theatre_interfaces.msg": _module("theatre_interfaces.msg", StringTime=object),
        "theatre_interfaces.msg._string_time": _module("theatre_interfaces.msg._string_time", StringTime=object),
    }
    for nom, m in faux.items():
        monkeypatch.setitem(sys.modules, nom, m)
    for nom in ("didier_core.nodes.wheels_node", "didier_core.nodes.abstract_subscriber"):
        monkeypatch.delitem(sys.modules, nom, raising=False)
    m = importlib.import_module("didier_core.nodes.wheels_node")
    monkeypatch.setattr(m.logging.config, "dictConfig", lambda conf: None)    # aucun fichier de journal
    monkeypatch.setattr(m, "Wheels", lambda config: Wheels(config, pca9685=FakePCA()))
    monkeypatch.setattr(_NodeFactice, "construits", [])
    yield m
    for nom in ("didier_core.nodes.wheels_node", "didier_core.nodes.abstract_subscriber"):
        sys.modules.pop(nom, None)


def _roule(wheels):
    return wheels.left_pwm.duty_cycle > 0 or wheels.right_pwm.duty_cycle > 0


# ---------------------------------------------------------------- le mode du vrai robot
def test_cmd_vel_active_et_main_construit_le_noeud_cmd_vel(module):
    assert robot_config.config[robot_config.WHEELS_CMD_VEL_ENABLED] is True
    module.main()
    assert [type(n).__name__ for n in _NodeFactice.construits] == ["WheelsCmdVelNode"]
    assert _NodeFactice.construits[0].nom == "wheels_node"


def test_abonnement_relatif_cmd_vel_et_apply_twist_dans_l_ordre(module):
    noeud = module.WheelsCmdVelNode()
    assert set(noeud.abonnements) == {"cmd_vel"}
    type_, callback, qos = noeud.abonnements["cmd_vel"]
    assert type_ is _Twist and qos == 10
    appels = []
    noeud.wheels.apply_twist = lambda lin, ang: appels.append((lin, ang))
    callback(_Twist(0.2, 0.5))
    assert appels == [(0.2, 0.5)]


# ---------------------------------------------------------------- le minuteur
def test_le_minuteur_de_100_ms_appelle_process_meme_apres_une_exception(module, caplog):
    noeud = module.WheelsCmdVelNode()
    assert len(noeud.minuteurs) == 1
    periode, tic = noeud.minuteurs[0]
    assert periode == 0.1
    appels = []

    def process():
        appels.append(1)
        if len(appels) == 1:
            raise RuntimeError("i2c perdu")
    noeud.wheels.process = process
    with caplog.at_level(logging.ERROR):
        tic()                                                    # l'exception ne sort pas
    assert "i2c perdu" in caplog.text
    tic()
    assert appels == [1, 1]


# ---------------------------------------------------------------- de bout en bout : le deadman local
def test_un_twist_puis_le_silence_les_pwm_a_zero_au_premier_tic_apres_400_ms(module, horloge):
    noeud = module.WheelsCmdVelNode()
    _type, callback, _qos = noeud.abonnements["cmd_vel"]
    _periode, tic = noeud.minuteurs[0]
    callback(_Twist(0.3, 0.0))                                   # à T0
    assert _roule(noeud.wheels)
    for dt in (100, 200, 300, 400):                              # 400 ms tout juste : roule encore
        horloge["now"] = T0 + dt
        tic()
        assert _roule(noeud.wheels), dt
    horloge["now"] = T0 + 500                                    # premier tic après 400 ms
    tic()
    assert (noeud.wheels.left_pwm.duty_cycle, noeud.wheels.right_pwm.duty_cycle) == (0, 0)
