"""T177 (28/12) : l'arrêt d'urgence (`e_stop`) atteint les séquences et les servos SANS le sélecteur de jeu.

Même chaîne réelle que test_coupure_sequence.py (fixture `corps`) : animations_node -> StringTime ->
servo_node -> Servo. Valeurs EN DUR.

Mutations contrôlées : coupure retirée, état de repos non publié, refus retiré ou étendu à `false`, coupure
sans séquence en cours, abonnements retirés, QoS ; ordres non ignorés, `figer` non appelé, et dans `figer` la
cible, le mode, l'échéance ou la garde `enabled` retirés ; process() sauté pendant l'arrêt."""
import json

import pytest

import rclpy_factice
from test.unit.test_coupure_sequence import REPOS, corps  # noqa: F401  (fixture)


def arreter(corps, valeur, animations=True, servos=True):
    msg = rclpy_factice.Bool(data=valeur)
    if servos:
        for servo in corps.servos.values():
            servo.abonnements["e_stop"].rappel(msg)
    if animations:
        corps.animations.abonnements["e_stop"].rappel(msg)
    corps.livrer()


def angles(corps):
    return [s.servo.pwm_channel.angle for s in corps.servos.values()]


def etats(corps):
    """Les états publiés depuis le dernier appel."""
    vus, corps.etats[:] = list(corps.etats), []
    return vus


@pytest.fixture
def scene(corps, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    corps.animations.animations_manager.exiger_validation_roues = False      # comme l'entrée de la sim
    corps.etats = []
    publier = corps.animations.state_publisher.publish
    monkeypatch.setattr(corps.animations.state_publisher, "publish",
                        lambda m: (corps.etats.append(json.loads(m.msg)), publier(m)))
    return corps


# ================================================================ animations_node
def test_abonnement_fiable_volatile_profondeur_10(scene):
    abo = scene.animations.abonnements["e_stop"]
    assert abo.type is rclpy_factice.Bool
    assert (abo.qos.depth, abo.qos.reliability, abo.qos.durability) == (10, "RELIABLE", "VOLATILE")


def test_l_arret_coupe_les_roues_et_le_son_tout_de_suite(scene):
    """« tic » a des roues et un son. Rougit sans la coupure, ou si l'état de repos n'est pas publié."""
    scene.animer("tic")
    scene.tourner(1300)
    assert scene.roues == [[-0.2, 0.2], [-0.2, 0.2]] and "stop" not in scene.audio
    etats(scene)
    arreter(scene, True)
    assert scene.roues[2:] == ["stop"] and scene.audio[-1] == "stop"
    assert etats(scene) == [""]
    roues, audio = list(scene.roues), list(scene.audio)
    arreter(scene, True)                        # source périodique : une seule coupure
    scene.tourner(3000)
    assert (scene.roues, scene.audio) == (roues, audio)


def test_l_arret_coupe_cou_et_bras_meme_si_les_servos_ne_l_ont_pas_recu(scene):
    scene.animer("parle")
    scene.tourner(2500)
    arreter(scene, True, servos=False)
    scene.tourner(1000)
    assert scene.positions() == REPOS and scene.modes() == {"normal"}


def test_sous_arret_toute_sequence_est_refusee_puis_la_levee_ne_relance_rien(scene, caplog):
    scene.animer("tic")
    scene.tourner(1300)
    arreter(scene, True)
    scene.roues.clear()
    etats(scene)
    for demande in ("tic", "parle", "stop"):
        scene.animer(demande)
        scene.tourner(1500)
    assert scene.roues == [] and etats(scene) == []
    assert sum("REFUSÉE" in r.getMessage() for r in caplog.records) == 3
    arreter(scene, False)
    scene.tourner(3000)
    assert scene.roues == [] and etats(scene) == []
    scene.animer("tic")                         # un ordre neuf, lui, joue
    scene.tourner(1300)
    assert scene.roues == [[-0.2, 0.2], [-0.2, 0.2]] and etats(scene) == ["tic"]


def test_animation_false_passe_toujours_sous_arret(scene):
    arreter(scene, True)
    scene.animer(False)
    assert scene.roues == ["stop"]


def test_un_faux_ou_un_arret_au_repos_ne_touche_a_rien(scene):
    scene.animer("tic")
    scene.tourner(1300)
    arreter(scene, False)
    assert scene.roues == [[-0.2, 0.2], [-0.2, 0.2]]
    scene.animer(False)
    scene.roues.clear()
    scene.audio.clear()
    arreter(scene, True)                        # rien ne joue : aucun « stop » de plus
    assert (scene.roues, scene.audio) == ([], [])


# ================================================================ servo_node
def test_le_dodelinement_fige_ou_il_est_et_n_y_bouge_plus(scene):
    """Rougit si le mode aléatoire, la cible de la rampe ou l'échéance de secours survivent."""
    scene.animer("parle")
    scene.tourner(2500)
    for _ in range(200):                        # jusqu'à surprendre la rampe en route
        if any(s.servo.target_pos != s.servo.current_pos for s in scene.servos.values()):
            break
        scene.tourner(50)
    else:
        pytest.fail("la rampe ne bouge jamais : le test ne prouverait rien")
    assert scene.modes() == {"random"}
    avant, pwm = scene.positions(), angles(scene)
    arreter(scene, True)
    scene.tourner(120_000)                      # au-delà de toute échéance de secours
    assert scene.positions() == avant and angles(scene) == pwm
    arreter(scene, False)
    scene.tourner(120_000)
    assert scene.positions() == avant and angles(scene) == pwm


def test_apres_la_levee_le_premier_ordre_suit_la_rampe_sans_saut(scene):
    """160 unités par seconde : 8 par tick de 50 ms, même après une minute d'arrêt."""
    cou = scene.servos["neck"]
    arreter(scene, True)
    scene.tourner(60_000)
    cou.abonnements["neck"].rappel(rclpy_factice.StringTime(msg="90"))      # ignoré
    scene.tourner(1000)
    assert cou.servo.current_pos == 50
    arreter(scene, False)                       # l'ordre neuf arrive avant le tick suivant
    cou.abonnements["neck"].rappel(rclpy_factice.StringTime(msg="90"))
    scene.tourner(50)
    assert cou.servo.current_pos == 58
    scene.tourner(1000)
    assert cou.servo.current_pos == 90


def test_un_servo_sans_materiel_ne_leve_pas(scene):
    """Hors Pi, Servo n'a ni mode ni position : l'arrêt ne doit pas tuer le nœud."""
    servo = scene.servos["neck"].servo
    neuf = object.__new__(type(servo))
    neuf.enabled = False
    neuf.figer()
    assert not hasattr(neuf, "target_pos")
