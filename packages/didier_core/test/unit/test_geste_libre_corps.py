"""[sécurité] Geste composé (lot L2a, spec I3 R2 bis) joué par animations_node : revérifié, refusé hors simulation et
sous arrêt d'urgence, coupé comme un bug joué.

Même chaîne réelle que test_coupure_sequence.py (fixture `corps`) et test_arret_urgence_corps.py (`scene`, domaine 43).
Valeurs EN DUR."""
import json
import os

import pytest

import rclpy_factice
from didier_core.robot_config import config
from didier_core.robot_static import AUDIOS_DIRECTORY
from test.unit.test_arret_urgence_corps import arreter, etats, scene  # noqa: F401  (fixture)
from test.unit.test_coupure_sequence import REPOS, corps  # noqa: F401  (fixture)
from theatre_contrats import donnees, geste_libre

GAUCHE = [-0.29, 0.29]
# Cou à droite, les deux bras devant, un son, un visage ; pivot à gauche de 1 à 2 s.
GESTE = {"name": "geste-libre", "types": ["geste-libre"], "duration": 5000, "desc": "il cherche",
         "neck": [[0, 0.66], [0.9, "stop"]], "left_arm": [[0, 0.01], [0.9, "stop"]],
         "right_arm": [[0, 0.01], [0.9, "stop"]], "faces": [[0, "joie"], [0.9, "default"]],
         "audios": [[0, "bugs-joues/tic-bzzt.wav"]],
         "wheels": [[0.2, GAUCHE], [0.24, GAUCHE], [0.28, GAUCHE], [0.32, GAUCHE], [0.36, GAUCHE], [0.4, [0, 0]]]}
TETE = {"name": "geste-libre", "types": ["geste-libre"], "duration": 3000, "desc": "",
        "neck": [[0, 0.33], [0.9, "stop"]]}


@pytest.fixture(autouse=True)
def sans_dossier_audios(monkeypatch):
    """Les sons sont hors du dépôt : comme en CI, seule leur inscription au manifeste est jugée."""
    monkeypatch.setitem(config, AUDIOS_DIRECTORY, "/nulle-part/")


def composer(scene, sequence, time=0, **autres):  # noqa: F811
    scene.animations.abonnements["animation"].rappel(
        rclpy_factice.StringTime(msg=json.dumps(dict({"geste_libre": sequence}, **autres)), time=time))
    scene.livrer()


def refus(caplog):
    return [r.getMessage() for r in caplog.records if "geste composé REFUSÉ" in r.getMessage()]


def test_un_geste_joue_par_les_pistes_d_une_sequence(scene, caplog):  # noqa: F811
    etats(scene)
    composer(scene, GESTE, time=60_000)                 # la durée du message est ignorée : rien n'est étiré
    assert scene.animations.animations_manager.remaining_ms() == 5000
    scene.tourner(950)
    assert scene.roues == [] and scene.audio == ["bugs-joues/tic-bzzt.wav"]
    assert (scene.positions()["neck"], scene.positions()["left_arm"]) == (66, 1)
    scene.tourner(1050)
    assert scene.roues == [GAUCHE] * 5 + [[0, 0]]
    scene.tourner(4000)
    assert scene.positions() == REPOS and scene.roues[6:] == ["stop"]
    assert etats(scene) == ["geste-libre", ""] and refus(caplog) == []


def test_ce_que_compose_le_scenariste_est_accepte(scene, caplog):  # noqa: F811
    """Les vraies données : `composer` et le nœud lisent les mêmes références."""
    references = donnees.charger_references(scene.animations.animations_manager.data_dir(), "/nulle-part")
    sequence, corrections = geste_libre.composer({"desc": "il cherche", "temps": [
        {"a": 0, "tete": 100, "visage": "joie", "lumieres": "scan", "son": "bugs-joues/tic-bzzt.wav"},
        {"a": 1, "tourne": 30}]}, references)
    assert corrections == []
    composer(scene, sequence)
    scene.tourner(1500)
    assert scene.roues == [GAUCHE] * 3 and scene.positions()["neck"] == 66 and refus(caplog) == []


def test_huit_levers_du_meme_bras_ne_le_laissent_pas_en_l_air(scene):  # noqa: F811
    """T250, vraie rampe de Servo : un lever toutes les 0,6 s. Repos des bras pendant (50), celui de la sim : au
    launch du vrai robot il est à 90, déjà dans la zone levée (T181)."""
    for nom in ("left_arm", "right_arm"):
        scene.servos[nom].servo.default_pos = scene.servos[nom].servo.current_pos = scene.servos[nom].servo.target_pos = 50
    references = donnees.charger_references(scene.animations.animations_manager.data_dir(), "/nulle-part")
    sequence, _ = geste_libre.composer({"temps": [{"a": 0.6 * n, "bras_g": 100} for n in range(8)]}, references)
    composer(scene, sequence)
    leve = []
    for _ in range(120):
        scene.tourner(50)
        leve.append(scene.positions()["left_arm"] <= 16)
    tenues = [len(t) * 50 for t in "".join("x" if v else " " for v in leve).split()]
    assert tenues == [300, 350, 350, 300]


@pytest.mark.parametrize("contenu, faute", [(None, "fichier audio introuvable : "), (b"autre", "sha256 différent")])
def test_un_son_absent_du_robot_ou_different_est_refuse(scene, monkeypatch, tmp_path, caplog, contenu, faute):  # noqa: F811
    """Dossier des sons présent (celui de la configuration) : le fichier y est jugé, pas seulement son nom."""
    monkeypatch.setitem(config, AUDIOS_DIRECTORY, str(tmp_path) + "/")
    if contenu is not None:
        (tmp_path / "bugs-joues").mkdir()
        (tmp_path / "bugs-joues" / "tic-bzzt.wav").write_bytes(contenu)
    composer(scene, GESTE)
    scene.tourner(1500)
    assert scene.roues == [] and scene.audio == [] and scene.animations.animations_manager.state_name() == ""
    assert len(refus(caplog)) == 1 and faute in refus(caplog)[0]


@pytest.mark.parametrize("domaine", ["42", "", None, "043"])
def test_refuse_sur_le_vrai_robot(scene, monkeypatch, caplog, domaine):  # noqa: F811
    """En entier, cou compris, et la séquence en cours continue."""
    if domaine is None:
        monkeypatch.delenv("ROS_DOMAIN_ID")
    else:
        monkeypatch.setenv("ROS_DOMAIN_ID", domaine)
    scene.animer("little-neck")
    composer(scene, GESTE)
    scene.tourner(1500)
    assert scene.roues == [] and scene.audio == []
    assert scene.animations.animations_manager.state_name() == "little-neck"
    assert refus(caplog) == ["geste composé REFUSÉ : simulation seulement"]


def test_refuse_sous_arret_d_urgence(scene, caplog):  # noqa: F811
    arreter(scene, True)
    composer(scene, GESTE)
    scene.tourner(1500)
    assert scene.roues == [] and scene.audio == [] and etats(scene) == []
    assert sum("REFUSÉE : arrêt d'urgence" in r.getMessage() for r in caplog.records) == 1
    arreter(scene, False)
    scene.tourner(1500)
    assert scene.roues == [] and etats(scene) == []     # la levée ne relance rien


@pytest.mark.parametrize("champs, autres, faute", [
    ({"wheels": [[0.2, [0.29, 0.29]], [0.4, [0, 0]]]}, {}, "n'est pas un pivot"),
    ({"relay": [[0, "on"]]}, {}, "relay"),
    ({"name": "tic"}, {}, "name"),
    ({"duration": 60_000}, {}, "duration"),
    ({"duration": 5000.0}, {}, "duration"),
    ({"neck": [[0, float("nan")], [0.9, "stop"]]}, {}, "neck[0]"),
    ({"right_arm": []}, {}, "BRAS_SEUL_MAX_MS"),
    ({}, {"type": "random"}, "seule clé"),
])
def test_un_geste_hors_contrat_est_refuse_et_ne_coupe_rien(scene, caplog, champs, autres, faute):  # noqa: F811
    scene.animer("tic")
    scene.tourner(1300)
    composer(scene, dict(GESTE, **champs), **autres)
    assert scene.roues == [[-0.2, 0.2], [-0.2, 0.2]] and "stop" not in scene.audio
    assert scene.animations.animations_manager.state_name() == "tic"
    assert len(refus(caplog)) == 1 and faute in refus(caplog)[0]


@pytest.mark.parametrize("sequence", [None, [], "tic", 3, {}])
def test_un_contenu_illisible_est_refuse(scene, caplog, sequence):  # noqa: F811
    composer(scene, sequence)
    scene.tourner(500)
    assert scene.animations.animations_manager.state_name() == "" and len(refus(caplog)) == 1


def test_donnees_illisibles_rien_ne_bouge(scene, monkeypatch, caplog):  # noqa: F811
    def illisible(*_):
        raise ValueError("manifeste")
    monkeypatch.setattr(donnees, "charger_references", illisible)
    composer(scene, GESTE)
    scene.tourner(1500)
    assert scene.roues == [] and scene.positions()["neck"] == 50 and len(refus(caplog)) == 1


@pytest.mark.parametrize("coupure", ["stop", "arret_d_urgence", "fichier", "autre_geste"])
def test_coupe_en_plein_pivot(scene, coupure):  # noqa: F811
    """Roues, bras et son rendus dans l'instant, comme un bug joué. Un second geste porte le même nom :
    sans la coupure entière, les bras levés par le premier y resteraient."""
    composer(scene, GESTE)
    scene.tourner(1300)
    assert scene.roues == [GAUCHE, GAUCHE]
    if coupure == "arret_d_urgence":
        arreter(scene, True, servos=False)              # même si les servos ne l'ont pas reçu
    elif coupure == "autre_geste":
        composer(scene, TETE)
    else:
        scene.animer({"stop": False, "fichier": "eye-left"}[coupure])
    assert scene.roues[2:] == ["stop"] and scene.audio[1:] == ["stop"]
    scene.tourner(1000)
    assert scene.roues[2:] == ["stop"]
    attendu = dict(REPOS, neck=33) if coupure == "autre_geste" else REPOS
    assert scene.positions() == attendu


def test_la_barriere_des_roues_vaut_aussi_pour_lui(scene, monkeypatch):  # noqa: F811
    """Pas de fichier, donc rien au registre : barrière tenue, il joue SANS ses roues et le dit."""
    manager = scene.animations.animations_manager
    manager.exiger_validation_roues = True
    dits = []
    monkeypatch.setattr(scene.animations.roues_refusees_pub, "publish", lambda m: dits.append(m.msg))
    composer(scene, GESTE)
    scene.tourner(1500)
    assert scene.roues == [] and scene.positions()["neck"] == 66 and manager.state_name() == "geste-libre"
    assert dits == ['{"name": "geste-libre", "raison": "non_validee_sim"}']


def test_aucune_sequence_du_depot_ne_porte_le_nom_reserve():
    dossier = os.path.join(os.environ["DIDIER_DATA_DIR"], "json", "sequences")
    noms = [f for _, _, fichiers in os.walk(dossier) for f in fichiers]
    assert len(noms) >= 40 and "geste-libre.json" not in noms
