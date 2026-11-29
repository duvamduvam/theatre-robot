"""Contrôle « corps sûr DU BRINGUP armé » de la fumée (A0-4, 21/11) : machines/sim/corps_sur_bringup.py
et son comptage des entrées en VERROU (fumee/sim.py).

Fumée 2026-11-20-1707 : le corps sûr du bringup s'est verrouillé seul (capteur_perdu, nœud figé
par la charge) pendant validate-namespace ; edition n°7 est tombée sur « aucun cmd_vel non nul »
sans que rien ne dise pourquoi. Valeurs GRAVÉES, jamais recalculées avec la fonction testée.
Hôte seul : ni ROS ni Docker (rclpy n'est importé que par main()).
"""
import importlib.util
import pathlib
import sys
import types

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[4] / "machines" / "sim"
sys.path.insert(0, str(SCRIPTS))
from fumee import sim as fumee_sim  # noqa: E402

_spec = importlib.util.spec_from_file_location("corps_sur_bringup", SCRIPTS / "corps_sur_bringup.py")
csb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(csb)


def etat(nom, cause="", terrain="sim"):
    return {"etat": nom, "cause": cause, "zone": "LIBRE", "d_min_m": 6.6, "terrain": terrain}


def test_bornes_gravees():
    assert csb.REARMEMENTS_MAX == 2
    assert csb.CAUSE_REARMABLE == "capteur_perdu"


@pytest.mark.parametrize("e, deja, action", [
    (etat("ARME"), 0, "arme"),
    (etat("ARME"), 2, "arme"),
    # Le nœud arme seul quand le capteur est sain : on attend (l'appelant borne l'attente).
    (etat("DEMARRAGE", "capteur_absent"), 0, "attendre"),
    (etat("DEMARRAGE", "sante_en_cours"), 0, "attendre"),
    (None, 0, "attendre"),
    # Le verrou spontané de la fumée 1707 : réarmé, deux fois au plus par épreuve.
    (etat("VERROU", "capteur_perdu"), 0, "rearmer"),
    (etat("VERROU", "capteur_perdu"), 1, "rearmer"),
    (etat("VERROU", "capteur_perdu"), 2, "rouge"),
    (etat("VERROU", "capteur_perdu"), 3, "rouge"),
    # JAMAIS réarmés par le banc : un geste ou une panne, pas la charge du PC.
    (etat("VERROU", "e_stop"), 0, "rouge"),
    (etat("VERROU", "superviseur_perdu"), 0, "rouge"),
    # Armé, mais pas la configuration de la sim : rouge.
    (etat("ARME", terrain="reel"), 0, "rouge"),
    (etat("VERROU", "capteur_perdu", terrain="reel"), 0, "rouge"),
    ({"etat": "ARME", "cause": ""}, 0, "rouge"),
])
def test_decider(e, deja, action):
    assert csb.decider(e, deja)[0] == action


JOURNAL_ROBOT = """\
[corps_sur_node-16] [INFO] [1] [didier.corps_sur]: configuration /home/ros2_ws/sim/corps_sur.yaml : terrain sim
[corps_sur_node-16] [INFO] [2] [didier.corps_sur]: état : {"etat": "DEMARRAGE", "cause": "capteur_absent"}
[corps_sur_node-16] [INFO] [3] [didier.corps_sur]: état : {"etat": "ARME", "cause": ""}
[corps_sur_node-16] [INFO] [4] [didier.corps_sur]: état : {"etat": "VERROU", "cause": "capteur_perdu", "d_min_m": 6.6}
[corps_sur_node-16] [INFO] [5] [didier.corps_sur]: état : {"etat": "VERROU", "cause": "capteur_perdu", "d_min_m": 6.55}
[face_sim-1] du bruit "etat": "VERROU" hors du corps sûr
[corps_sur_node-16] [INFO] [6] [didier.corps_sur]: réarmement accepté : réarmé
[corps_sur_node-16] [INFO] [7] [didier.corps_sur]: état : {"etat": "ARME", "cause": ""}
[corps_sur_node-16] [INFO] [8] [didier.corps_sur]: état : {"etat": "VERROU", "cause": "e_stop"}
"""


def test_verrous_compte_les_entrees_pas_les_lignes():
    """Deux ENTRÉES en VERROU (4 et 8) ; la ligne 5 (d_min qui bouge) et le bruit ne comptent pas.
    Repris de la fumée bash (F3, 29/11) : c'est maintenant Sim.verrous du programme qui compte."""
    appels = []

    def sortie(cmd, **k):
        appels.append(cmd)
        return 0, JOURNAL_ROBOT

    faux_self = types.SimpleNamespace(sy=types.SimpleNamespace(sortie=sortie))
    assert fumee_sim.Sim.verrous(faux_self) == (2, '"etat": "VERROU", "cause": "e_stop"')
    assert appels == [["docker", "logs", "didier-sim-robot"]]
