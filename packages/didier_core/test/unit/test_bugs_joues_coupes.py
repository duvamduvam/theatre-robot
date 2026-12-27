"""Un bug joué COUPÉ à n'importe quel instant rend le visage et les lumières au repos `default`
(lot I1b, 25/12). Le sélecteur coupe par `animation` = false ; animations_node envoie alors « stop » à
chaque piste, et Face / Lights reviennent à LEUR repos, qu'une entrée marquée `"default": true` jouée
par le bug aurait pu changer. Vrai code et vraies données : gestionnaire de séquences, visage,
lumières, les huit bugs ; seuls le ruban et l'horloge sont doublés."""
import json
import os

import pytest

from dadou_utils_ros.constantes import JSON_DIRECTORY
from didier_core.files.robot_json_manager import RobotJsonManager
from didier_core.robot_config import config
from didier_core.sequences.animation_manager import AnimationManager
from test.unit.test_face import FakeStrip, make_face
from test.unit.test_lights_action import clock, json_manager, make_lights  # noqa: F401  (fixtures)
from theatre_contrats import donnees
from theatre_contrats.keys import DURATION, STOP
from theatre_contrats.organs import FACE, ROBOT_LIGHTS
from theatre_contrats.topics import ANIMATION

BUGS = ["begaiement", "bras_en_greve", "coupure", "court_circuit", "faux_redemarrage", "mise_a_jour", "tete_figee",
        "tic"]
TICK_MS = 50


def test_les_huit_bugs_sont_ceux_du_depot():
    dossier = os.path.join(config[JSON_DIRECTORY], "sequences", "bugs-joues")
    assert sorted(f[:-len(".json")] for f in os.listdir(dossier)) == BUGS


@pytest.mark.parametrize("fraction", [0.02, 0.2, 0.45, 0.6, 0.8, 0.95])
@pytest.mark.parametrize("bug", BUGS)
def test_bug_coupe_visage_et_lumieres_au_repos(bug, fraction, clock, make_lights, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")     # sim : sur le vrai robot les bugs sont bloqués (marque)
    manager = AnimationManager(config, RobotJsonManager(config))
    face, (lights, _) = make_face(RobotJsonManager(config), FakeStrip()), make_lights()

    def tick():
        evenements = manager.process()
        # Comme animations_node.send_msgs puis lights_node : la durée ne part qu'au 1er message.
        duree = evenements.get(DURATION, 0)
        if FACE in evenements:
            face.update({FACE: evenements[FACE], DURATION: duree})
        if ROBOT_LIGHTS in evenements:
            lights.update({ROBOT_LIGHTS: evenements[ROBOT_LIGHTS], DURATION: duree})
        face.process()
        lights.process()
        clock["now"] += TICK_MS

    manager.update({ANIMATION: bug})
    vus = set()
    for _ in range(int(manager.duration * fraction) // TICK_MS):
        tick()
        vus |= {face.current_face, lights.courante}
    assert vus != {"default"}                       # le bug jouait bien

    manager.update({ANIMATION: False})
    face.update({FACE: STOP, DURATION: 0})
    lights.update({ROBOT_LIGHTS: STOP, DURATION: 0})
    assert (face.current_face, lights.courante) == ("default", "default")
    for _ in range(20_000 // TICK_MS):              # et il y reste
        tick()
    assert (face.current_face, lights.courante) == ("default", "default")
    assert (face.default, lights.default) == ("default", "default")


@pytest.mark.parametrize("domaine,joue", [("43", True), ("42", False), (None, False), ("", False)])
def test_un_bug_n_est_joue_qu_en_sim_avant_le_protocole_camera(domaine, joue, monkeypatch):
    if domaine is None:
        monkeypatch.delenv("ROS_DOMAIN_ID", raising=False)
    else:
        monkeypatch.setenv("ROS_DOMAIN_ID", domaine)
    manager = AnimationManager(config, RobotJsonManager(config))
    manager.update({ANIMATION: "tic"})
    assert manager.state_name() == ("tic" if joue else "")
    # Une séquence ordinaire n'est pas concernée, et un bug refusé ne la coupe pas.
    manager.update({ANIMATION: "little-neck"})
    manager.update({ANIMATION: "tic"})
    assert manager.state_name() == ("tic" if joue else "little-neck")


def test_la_duree_d_un_bug_vient_de_son_fichier_jamais_du_message(monkeypatch, caplog):
    """`time` étiré à 40 s étirerait ses pivots de dix fois l'angle permis ; une autre séquence le garde."""
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    manager = AnimationManager(config, RobotJsonManager(config))
    manager.update({ANIMATION: "tic", DURATION: 40_000})
    assert (manager.state_name(), manager.duration) == ("tic", 4000)
    assert [r.getMessage() for r in caplog.records if "durée demandée" in r.getMessage()] == [
        "durée demandée 40000 ignorée : le bug joué tic dure 4000 ms (son fichier)"]
    manager.update({ANIMATION: "little-neck", DURATION: 40_000})
    assert manager.duration == 40_000


def vrai_robot(monkeypatch, marque, valeur, version=False):
    """Gestionnaire du vrai robot (42) ; `tic` porte `marque`, David a donné l'avis `valeur` sur la version
    dont la marque est `version` (la même que celle chargée, ou une autre)."""
    monkeypatch.setenv("ROS_DOMAIN_ID", "42")
    manager = AnimationManager(config, RobotJsonManager(config))
    manager.sequences_name["tic"]["apres_protocole_camera"] = marque
    with open(os.path.join(config[JSON_DIRECTORY], "sequences", "bugs-joues", "tic.json"), encoding="utf-8") as f:
        fichier = dict(json.load(f), apres_protocole_camera=version)
    avis = valeur and {"valeur": valeur, "note": "", "empreinte": donnees.empreinte(fichier)}
    manager.registre = {"version": 1, "sequence": {"bugs-joues/tic": {"avis": avis}}}
    return manager


@pytest.mark.parametrize("marque,valeur,version,joue", [
    (False, "garder", False, True),          # protocole caméra passé ET gardé par David
    (False, None, False, False),             # pas encore vu
    (False, "a_refaire", False, False),
    (False, "garder", True, False),          # gardé, puis fichier modifié : l'avis est tombé
    (True, "garder", True, False),           # gardé, protocole caméra pas passé
])
def test_sur_le_vrai_robot_protocole_camera_et_garder(marque, valeur, version, joue, monkeypatch):
    manager = vrai_robot(monkeypatch, marque, valeur, version)
    manager.update({ANIMATION: "little-neck"})
    manager.update({ANIMATION: "tic"})
    assert manager.state_name() == ("tic" if joue else "little-neck")    # refusé : rien n'est coupé


def test_sur_le_vrai_robot_les_roues_d_un_bug_attendent_leur_validation(monkeypatch):
    """Protocole passé et gardé par David, le bug joue SANS ses roues tant que leur piste n'est pas validée."""
    manager = vrai_robot(monkeypatch, False, "garder")
    manager.update({ANIMATION: "tic"})
    assert manager.state_name() == "tic" and not manager.wheels_animation.has_data
    assert manager.refus_roues == [{"name": "tic", "raison": "non_validee_sim"}]


def test_registre_illisible_aucun_bug_sur_le_vrai_robot(monkeypatch):
    manager = vrai_robot(monkeypatch, False, "garder")

    def illisible(data_dir):
        raise ValueError("registre")
    monkeypatch.setattr(donnees, "lire_registre", illisible)
    manager.relire_registre()
    manager.update({ANIMATION: "tic"})
    assert manager.state_name() == ""
