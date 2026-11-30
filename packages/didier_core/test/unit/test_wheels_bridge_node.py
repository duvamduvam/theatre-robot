"""Nœud `wheels_bridge` (didier_drive.wheels_bridge_node) avec rclpy FACTICE, et l'écrivain unique de
`cmd_vel_remote` — lot L4d-1a, D24 (spec L4 décision 29).

L'entrée 100 du mux contourne le corps sûr : elle n'a qu'un écrivain, la télécommande neuve. Le pont
ne garde que la branche des animations (`anim` vrai -> cmd_vel_anim, comme avant) ; un `wheels` hors
animation est ignoré et dit au journal, une fois par seconde au plus. Valeurs écrites EN DUR.
"""
import ast
import importlib
import json
import logging
import pathlib
import sys
import types

import pytest

PACKAGES = pathlib.Path(__file__).resolve().parents[3]


class _Publieur:
    def __init__(self):
        self.messages = []

    def publish(self, msg):
        self.messages.append(msg)


class _NodeFactice:
    def __init__(self, nom):
        self.nom = nom
        self.params = {}
        self.publishers = {}         # topic -> publieur
        self.abonnements = {}        # topic -> callback

    def declare_parameter(self, nom, defaut):
        self.params[nom] = defaut

    def get_parameter(self, nom):
        return types.SimpleNamespace(value=self.params[nom])

    def create_publisher(self, _type, topic, _qos):
        self.publishers[topic] = _Publieur()
        return self.publishers[topic]

    def create_subscription(self, _type, topic, callback, _qos):
        self.abonnements[topic] = callback


class _Twist:
    def __init__(self):
        self.linear = types.SimpleNamespace(x=0.0, y=0.0, z=0.0)
        self.angular = types.SimpleNamespace(x=0.0, y=0.0, z=0.0)


def _module(nom, **attributs):
    module = types.ModuleType(nom)
    module.__dict__.update(attributs)
    return module


@pytest.fixture
def pont(monkeypatch):
    faux = {
        "rclpy": _module("rclpy"),
        "rclpy.node": _module("rclpy.node", Node=_NodeFactice),
        "geometry_msgs": _module("geometry_msgs"),
        "geometry_msgs.msg": _module("geometry_msgs.msg", Twist=_Twist),
        "theatre_interfaces": _module("theatre_interfaces"),
        "theatre_interfaces.msg": _module("theatre_interfaces.msg", StringTime=object),
    }
    for nom, m in faux.items():
        monkeypatch.setitem(sys.modules, nom, m)
    monkeypatch.delitem(sys.modules, "didier_drive.wheels_bridge_node", raising=False)
    m = importlib.import_module("didier_drive.wheels_bridge_node")
    horloge = {"t": 100.0}
    monkeypatch.setattr(m, "time", types.SimpleNamespace(monotonic=lambda: horloge["t"]))
    n = m.WheelsBridgeNode()
    n.horloge = horloge
    yield n
    sys.modules.pop("didier_drive.wheels_bridge_node", None)


def _wheels(valeur, anim):
    return types.SimpleNamespace(msg=json.dumps(valeur), time=0, anim=anim)


def test_un_seul_editeur_cmd_vel_anim_et_aucun_cmd_vel_remote(pont):
    assert set(pont.publishers) == {"cmd_vel_anim"}
    assert set(pont.abonnements) == {"wheels"}
    assert not hasattr(pont, "speed_factor")


def test_anim_vrai_sort_sur_cmd_vel_anim_comme_avant(pont):
    recevoir = pont.abonnements["wheels"]
    recevoir(_wheels([0.5, 0.5], True))
    recevoir(_wheels([-0.5, 0.5], True))
    recevoir(_wheels("stop", True))
    sortis = [(t.linear.x, t.angular.z) for t in pont.publishers["cmd_vel_anim"].messages]
    # DiffDrive(0,58 m, 1,0 m/s) : (0,5 ; 0,5) = 0,5 m/s tout droit ; (-0,5 ; 0,5) = 1/0,58 rad/s.
    assert sortis == [(0.5, 0.0), (0.0, pytest.approx(1.0 / 0.58)), (0.0, 0.0)]


def test_le_reglage_de_vitesse_n_a_plus_d_effet(pont):
    """`speed_factor` est parti avec la branche (fait 4) : les animations sortent à pleine échelle."""
    recevoir = pont.abonnements["wheels"]
    recevoir(_wheels({"speed": 50}, False))
    recevoir(_wheels({"speed": 50}, True))
    recevoir(_wheels([0.5, 0.5], True))
    assert [t.linear.x for t in pont.publishers["cmd_vel_anim"].messages] == [0.5]


@pytest.mark.parametrize("valeur", ["forward", [0.4, 0.4], {"left": 50, "right": 50}])
def test_anim_faux_rien_ne_sort(pont, valeur):
    pont.abonnements["wheels"](_wheels(valeur, False))
    assert pont.publishers["cmd_vel_anim"].messages == []


def test_le_stop_d_une_sequence_coupe_tout_de_suite_sur_cmd_vel_anim(pont, caplog):
    """B1 (décision de David du 30/11) : animations_node.send_msgs publie `json.dumps("stop")` avec
    `anim` faux à chaque fin de séquence : un Twist nul immédiat sur cmd_vel_anim, jamais rien sur
    cmd_vel_remote, et pas l'avertissement « ignoré »."""
    recevoir = pont.abonnements["wheels"]
    with caplog.at_level(logging.WARNING):
        recevoir(types.SimpleNamespace(msg=json.dumps([0.8, 0.8]), time=3000, anim=True))
        recevoir(types.SimpleNamespace(msg='"stop"', time=0, anim=False))
    sortis = [(t.linear.x, t.angular.z) for t in pont.publishers["cmd_vel_anim"].messages]
    assert sortis == [(0.8, 0.0), (0.0, 0.0)]
    assert "cmd_vel_remote" not in pont.publishers and caplog.records == []


def test_anim_faux_dit_au_journal_une_fois_par_seconde_au_plus(pont, caplog):
    recevoir = pont.abonnements["wheels"]
    with caplog.at_level(logging.WARNING):
        for t in (100.0, 100.5, 100.999):
            pont.horloge["t"] = t
            recevoir(_wheels("forward", False))
        assert len(caplog.records) == 1
        pont.horloge["t"] = 101.0
        recevoir(_wheels("forward", False))
        assert len(caplog.records) == 2
    assert "ignoré" in caplog.records[0].getMessage()


# ---------------------------------------------------------------- un seul écrivain dans packages/
def _editeurs_cmd_vel_remote():
    """Les fichiers .py de packages/ (hors tests) qui créent un éditeur sur cmd_vel_remote : par son
    nom en littéral, ou par la constante du contrat (CMD_VEL_REMOTE)."""
    trouves = set()
    for p in PACKAGES.rglob("*.py"):
        if "test" in p.parts or "__pycache__" in p.parts:
            continue
        arbre = ast.parse(p.read_text(encoding="utf-8"))
        noms = {n.targets[0].id for n in ast.walk(arbre) if isinstance(n, ast.Assign)
                and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)
                and n.value.value == "cmd_vel_remote"}
        for appel in ast.walk(arbre):
            if isinstance(appel, ast.Call) and ast.unparse(appel.func).endswith("create_publisher"):
                texte = ast.unparse(appel)
                if "cmd_vel_remote" in texte or "CMD_VEL_REMOTE" in texte or any(n in texte for n in noms):
                    trouves.add(p.relative_to(PACKAGES).parts[0])
    return trouves


def test_un_seul_editeur_de_cmd_vel_remote_dans_packages():
    assert _editeurs_cmd_vel_remote() == {"telecommande_core"}
