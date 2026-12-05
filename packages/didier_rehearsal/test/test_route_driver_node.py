"""Node `route_driver` (didier_rehearsal.route_driver_node) avec rclpy SIMULÉ —
même procédé que test_director_node.py : rclpy, theatre_interfaces,
geometry_msgs et nav_msgs remplacés par des modules factices ; tout le reste
est RÉEL (yaml, route, contracts).

Revue adversariale I1 (22/10, décision D1) : la CAUSE latchée de l'état de
la route (`route_state_cause`, "boot" | "cmd") est ce qui interdit au
régisseur de relancer à la voix contre un `off` de David — quel que soit le
format de ce `off`. Gravé ici, côté producteur."""
import json

import pytest
import rclpy_factice
import yaml

ROUTE = {"name": "essai", "waypoints": [[0.0, 0.0], [20.0, 0.0]], "pois": []}


def _resume(msg):
    return msg.msg


@pytest.fixture
def pilote(monkeypatch, tmp_path):
    banc = rclpy_factice.installer(monkeypatch)
    banc.resume_publie = _resume
    module = banc.importer("didier_rehearsal.route_driver_node")
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    route = tmp_path / "route.yaml"
    route.write_text(yaml.safe_dump(ROUTE), encoding="utf-8")
    banc.parametres["route_file"] = str(route)
    noeud = module.RouteDriverNode()
    yield noeud


def _etat(noeud):
    return [(t, p) for t, p in noeud.publies if t in ("route_state", "route_state_cause")]


def test_au_demarrage_cause_boot_puis_etat_off_latches(pilote):
    assert _etat(pilote) == [("route_state_cause", '"boot"'), ("route_state", "off")]
    for topic in ("route_state", "route_state_cause"):
        assert (pilote.publishers[topic].qos.depth, pilote.publishers[topic].qos.durability) == (1, "TRANSIENT_LOCAL")


@pytest.mark.parametrize("off", ["off", '"off"', "false", "0", '"0"'])
def test_chaque_extinction_par_commande_publie_cause_cmd(pilote, off):
    pilote.publies.clear()
    pilote.abonnements["route"].rappel(rclpy_factice.StringTime(msg="on"))
    assert _etat(pilote) == [("route_state", "on")]          # « on » : la cause ne bouge pas
    pilote.abonnements["route"].rappel(rclpy_factice.StringTime(msg=off))
    pilote.abonnements["route"].rappel(rclpy_factice.StringTime(msg=off))         # À CHAQUE extinction, même répétée
    assert _etat(pilote)[1:] == [("route_state_cause", '"cmd"'), ("route_state", "off")] * 2


@pytest.mark.parametrize("autre", ["restart", "OFF", "2", "n'importe quoi"])
def test_commande_non_extinction_ne_publie_aucune_cause(pilote, autre):
    pilote.publies.clear()
    pilote.abonnements["route"].rappel(rclpy_factice.StringTime(msg=autre))
    assert _etat(pilote) == []
