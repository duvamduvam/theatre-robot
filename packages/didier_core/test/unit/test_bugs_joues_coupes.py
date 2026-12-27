"""Un bug joué COUPÉ à n'importe quel instant rend le visage et les lumières au repos `default`
(lot I1b, 25/12). Le sélecteur coupe par `animation` = false ; animations_node envoie alors « stop » à
chaque piste, et Face / Lights reviennent à LEUR repos, qu'une entrée marquée `"default": true` jouée
par le bug aurait pu changer. Vrai code et vraies données : gestionnaire de séquences, visage,
lumières, les sept bugs et les deux danses ; seuls le ruban et l'horloge sont doublés."""
import json
import os
import shutil

import pytest

from dadou_utils_ros.constantes import JSON_DIRECTORY
from didier_core.files.robot_json_manager import RobotJsonManager
from didier_core.robot_config import config
from didier_core.robot_static import SEQUENCES_DIRECTORY
from didier_core.sequences.animation_manager import AnimationManager
from test.unit.test_face import FakeStrip, make_face
from test.unit.test_lights_action import clock, json_manager, make_lights  # noqa: F401  (fixtures)
from theatre_contrats import donnees
from theatre_contrats.keys import DURATION, STOP
from theatre_contrats.organs import FACE, ROBOT_LIGHTS
from theatre_contrats.topics import ANIMATION

BUGS = ["begaiement", "coupure", "court_circuit", "danse_reality", "danse_staying_alive",
        "faux_redemarrage", "mise_a_jour", "tete_figee",
        "tic"]
TICK_MS = 50


def test_les_bugs_et_les_danses_sont_ceux_du_depot():
    dossier = os.path.join(config[JSON_DIRECTORY], "sequences", "bugs-joues")
    assert sorted(f[:-len(".json")] for f in os.listdir(dossier)) == BUGS


@pytest.mark.parametrize("fraction", [0.02, 0.2, 0.45, 0.6, 0.8, 0.95])
@pytest.mark.parametrize("bug", BUGS)
def test_bug_coupe_visage_et_lumieres_au_repos(bug, fraction, clock, make_lights, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")     # sim : sur le vrai robot les bugs sont bloqués (marque)
    manager = AnimationManager(config, RobotJsonManager(config))
    face, (lights, _) = make_face(RobotJsonManager(config), FakeStrip()), make_lights()

    lights.update({ROBOT_LIGHTS: "default"})        # comme Lights.__init__ : une danse n'allume qu'au premier temps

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


def test_une_danse_ne_part_jamais_sur_le_vrai_robot(monkeypatch):
    monkeypatch.setenv("ROS_DOMAIN_ID", "42")
    manager = AnimationManager(config, RobotJsonManager(config))
    for danse in ("danse_reality", "danse_staying_alive"):
        manager.update({ANIMATION: danse})
        assert manager.state_name() == ""


def test_un_tirage_au_hasard_ne_choisit_jamais_un_bug_ni_une_danse(monkeypatch):
    """Un type partagé avec une séquence ordinaire ne les fait pas sortir : ils partent nommés."""
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    manager = AnimationManager(config, RobotJsonManager(config))
    assert manager.get_random_sequence("bug-joue") is None
    assert manager.get_random_sequence("danse") is None
    manager.sequences_name["tic"]["types"] = ["bug-joue", "essai"]
    manager.sequences_name["little-neck"]["types"] = ["essai"]
    assert {manager.get_random_sequence("essai") for _ in range(40)} == {"little-neck"}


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


# ================================================================ fichier hors contrat (T196) [sécurité]
# Mutations à voir rougir : le contrat pas rejugé ; jugé sur la marque seule, ou sur le dossier seul.
PIVOT = [[0.25, [-0.2, 0.2]], [0.45, [0, 0]]]


@pytest.fixture
def depot(tmp_path, monkeypatch):
    """Copie des vraies séquences ; -> poser(chemin, **champs) y écrit un `tic` retouché (None = champ ôté)."""
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    origine, copie = os.path.join(config[JSON_DIRECTORY], "sequences"), tmp_path / "sequences"
    shutil.copytree(origine, copie)
    monkeypatch.setitem(config, SEQUENCES_DIRECTORY, str(copie))

    def poser(chemin, **champs):
        tic = json.loads((copie / "bugs-joues" / "tic.json").read_text(encoding="utf-8"))
        tic = {k: v for k, v in dict(tic, **champs).items() if v is not None}
        (copie / (chemin + ".json")).write_text(json.dumps(tic), encoding="utf-8")
    return poser


@pytest.mark.parametrize("champs, faute", [
    ({"wheels": [[0.25, [0.2, 0.2]], [0.45, [0, 0]]]}, "n'est pas un pivot"),                 # il avance
    ({"wheels": [[0.25, [-0.5, 0.5]], [0.45, [0, 0]]]}, "au-delà de 0.29 (ROUES_MAX)"),
    ({"wheels": [[0.25, [-0.2, 0.2]]]}, "la dernière image doit valoir [0, 0]"),
    ({"wheels": [[0.25, [-0.2, 0.2]], [0.3, "forward"], [0.45, [0, 0]]]}, "(deux nombres) attendue"),
    ({"wheels": [[0.45, [-0.2, 0.2]], [0.25, [0, 0]]]}, "keyframes non triés"),
    ({"wheels": None}, "roues obligatoires"),
    ({"duration": 31_000}, "DUREE_MAX_MS"),
    ({"duration": "4000"}, "champ 'duration' (ms > 0) obligatoire"),
    ({"types": ["random"]}, "types : 'bug-joue' absent"),
    ({"relay": []}, "piste relay interdite"),
    ({"right_arm": [[0.1, 99], [0.9, "stop"]], "left_arm": None}, "levé seul"),
    ({"neck": [[0.1, 20], [0.5, 80]]}, "la dernière image doit ramener"),
])
def test_un_bug_hors_contrat_n_est_pas_joue(depot, caplog, champs, faute):
    """Présent au démarrage, ou retouché ensuite sur le disque : refusé, la séquence en cours continue."""
    depot("bugs-joues/pose", **champs)
    manager = AnimationManager(config, RobotJsonManager(config))
    depot("bugs-joues/tic", **champs)
    manager.update({ANIMATION: "little-neck"})
    for nom in ("pose", "tic"):
        caplog.clear()
        manager.update({ANIMATION: nom})
        assert manager.state_name() == "little-neck"
        dit = [r.getMessage() for r in caplog.records if "hors contrat" in r.getMessage()]
        assert len(dit) == 1 and dit[0].startswith("bug joué %s NON JOUÉ, hors contrat : " % nom) and faute in dit[0]


@pytest.mark.parametrize("roues", [PIVOT, [[0.25, [0.2, 0.2]], [0.45, [0, 0]]]], ids=["conforme", "avance"])
def test_un_bug_range_hors_du_dossier_n_est_pas_joue(depot, roues):
    """Personne ne le surveillerait : le sélecteur et le mode dégradé ne connaissent que bugs-joues/."""
    depot("ailleurs", wheels=roues)
    manager = AnimationManager(config, RobotJsonManager(config))
    manager.update({ANIMATION: "ailleurs"})
    assert manager.state_name() == ""


def test_un_bug_conforme_ajoute_apres_le_demarrage_est_joue(depot):
    """Le son n'est pas jugé ici : un fichier inconnu du manifeste ne met pas les roues en danger."""
    manager = AnimationManager(config, RobotJsonManager(config))
    depot("bugs-joues/neuf", wheels=PIVOT, audios=[[0, "inconnu.wav"]])
    manager.update({ANIMATION: "neuf"})
    assert manager.state_name() == "neuf"


def test_une_sequence_du_spectacle_garde_ses_roues_libres(depot):
    """Hors du dossier et sans la marque, ce contrat ne la juge pas."""
    depot("spectacle", types=["random"], wheels=[[0.0, [0.2, 0.2]], [0.45, [0, 0]]])
    manager = AnimationManager(config, RobotJsonManager(config))
    manager.update({ANIMATION: "spectacle"})
    assert manager.state_name() == "spectacle"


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
