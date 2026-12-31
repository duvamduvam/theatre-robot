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


def etats_impro(noeud):
    return [(json.loads(m.msg)["impro"], json.loads(m.msg)["cause"]) for t, m in noeud.publies if t == "jeu/impro_state"]


def test_stop_impro_du_topic_au_topic(noeud):
    """[sécurité] Éteinte dès la construction ; allumée par la page présente ; éteinte par `e_stop` lui-même (le
    corps sûr peut être mort), à la réception. Mutations (28/12) : abonnement e_stop retiré, branche
    « impro_state » de `_vider` vidée."""
    assert etats_impro(noeud) == [("off", "demarrage")]
    recevoir(noeud, "jeu/console", {"presence": True}, {"received_timestamp": time.time_ns()})
    recevoir(noeud, "jeu/impro", "on")
    noeud.abonnements["e_stop"].rappel(types.SimpleNamespace(data=True))
    assert etats_impro(noeud) == [("off", "demarrage"), ("on", "cmd"), ("off", "e_stop")]


def test_l_etat_de_l_impro_bat_meme_sans_rien_de_neuf(noeud, monkeypatch):
    """[sécurité] La réflexion et la bouche l'oublient en 3 s. Mutation (29/12) : appel à `impro.rafraichir` retiré."""
    noeud.publies.clear()
    depart = time.monotonic()
    for ecoule in (1.0, 2.1, 3.0, 4.2):
        monkeypatch.setattr(time, "monotonic", lambda t=depart + ecoule: t)
        noeud.minuteurs[0].rappel()
    assert etats_impro(noeud) == [("off", "demarrage"), ("off", "demarrage")]


def test_t232_follow_state_latche_arrive_au_selecteur(noeud):
    abo = noeud.abonnements["follow_state"]
    assert (abo.qos.depth, abo.qos.durability) == (1, "TRANSIENT_LOCAL")
    abo.rappel(rclpy_factice.StringTime(msg="on", time=0, anim=False))      # brut, comme person_follower
    assert noeud.sel.suivi.suit(time.monotonic())
