"""Le VRAI jeu_node sur le rclpy factice partagé : ce que le sélecteur décide part sur le bon topic.

Mutations contrôlées (28/12) : branche « audio » de `_vider` vidée, éditeur branché sur un autre topic."""
import json
import os
import sys
import time
import types

import pytest

from conftest import MONO, PKG, SEQUENCES

sys.path.insert(0, os.path.join(MONO, "tests", "factices"))
import rclpy_factice  # noqa: E402


@pytest.fixture
def noeud(monkeypatch, tmp_path):
    banc = rclpy_factice.installer(monkeypatch, use_sim_time=True)
    ament = types.ModuleType("ament_index_python.packages")
    ament.get_package_share_directory = lambda nom: PKG
    monkeypatch.setitem(sys.modules, "ament_index_python", types.ModuleType("ament_index_python"))
    monkeypatch.setitem(sys.modules, "ament_index_python.packages", ament)
    banc.parametres.update(sequences_dir=SEQUENCES, journal_dir=str(tmp_path), graine=3)
    # jeu_node a son propre attribut `journal`, nom que le factice donne à son journal ROS.
    sys.modules["rclpy.node"].Node.get_logger = lambda self, j=rclpy_factice.Journal(): j
    banc.importer("didier_jeu.jeu_node").main()
    return banc.noeuds[-1]


def recevoir(noeud, topic, valeur, *infos):
    noeud.abonnements[topic].rappel(rclpy_factice.StringTime(msg=json.dumps(valeur), time=0, anim=False), *infos)


def test_t175_le_stop_dit_part_au_regisseur_puis_a_la_sequence_et_au_son(noeud):
    recevoir(noeud, "animation_state", "trip")
    noeud.publies.clear()
    recevoir(noeud, "rehearsal/chat_move", {"cmd": "stop", "origine": "david"},
             {"received_timestamp": time.time_ns()})
    noeud.minuteurs[0].rappel()
    ordres = [(t, json.loads(m.msg)) for t, m in noeud.publies if t in ("jeu/chat_move", "animation", "audio")]
    assert [t for t, _ in ordres] == ["jeu/chat_move", "animation", "audio"]
    assert ordres[0][1]["cmd"] == "stop" and [v for _, v in ordres[1:]] == [False, "stop"]
