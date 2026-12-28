"""T177 : le VRAI servos_sim_node (didier_sim, script sans .py) sur le rclpy factice : `e_stop` fige les servos.

Mutations contrôlées : abonnement retiré, ordres non ignorés, `figer` non appelé."""
import importlib.machinery
import importlib.util
import json
import pathlib

import pytest

import rclpy_factice

SCRIPT = pathlib.Path(__file__).resolve().parents[4] / "packages" / "didier_sim" / "scripts" / "servos_sim_node"


@pytest.fixture
def noeud(monkeypatch):
    rclpy_factice.installer(monkeypatch, use_sim_time=True)
    charge = importlib.machinery.SourceFileLoader("servos_sim_node_teste", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(charge.name, charge))
    charge.exec_module(module)
    n = module.ServosSimNode()
    n.envois = []
    for nom, pub in n._publishers.items():
        monkeypatch.setattr(pub, "publish", lambda m, nom=nom: n.envois.append((nom, round(m.data, 3))))
    n.heure = 0
    monkeypatch.setattr(n, "_now_ms", lambda: n.heure)
    return n


def ordre(n, nom, valeur):
    n.abonnements[nom].rappel(rclpy_factice.StringTime(msg=json.dumps(valeur), time=0, anim=False))


def test_e_stop_fige_ignore_les_ordres_et_la_levee_ne_relance_rien(noeud):
    ordre(noeud, "left_arm", 99)
    noeud._on_timer()
    assert noeud.envois == [("left_arm", 1.571)]
    ordre(noeud, "left_arm", 0)                 # pas encore parti quand l'arrêt tombe
    noeud.abonnements["e_stop"].rappel(rclpy_factice.Bool(data=True))
    ordre(noeud, "right_arm", 99)
    noeud._on_timer()
    noeud.abonnements["e_stop"].rappel(rclpy_factice.Bool(data=False))
    noeud._on_timer()
    assert noeud.envois == [("left_arm", 1.571)]
    ordre(noeud, "right_arm", 99)
    noeud._on_timer()
    assert noeud.envois[1:] == [("right_arm", 1.571)]
