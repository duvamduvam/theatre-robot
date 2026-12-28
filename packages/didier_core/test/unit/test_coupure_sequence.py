"""Couper une séquence (animation false, stop, remplacement) rend le cou, les bras et le son ; sa fin
NORMALE laisse finir un son plus long qu'elle (lot B2a, 25/12).

Chaîne réelle : animations_node -> StringTime -> servo_node -> Servo, sous le rclpy factice ; vraies
séquences de data/ ; seuls le PCA9685 et l'horloge sont doublés. Repos et courses du launch du robot,
GRAVÉS : cou 50, bras gauche 90, bras droit 180 borné à 99."""
import json
import random
import sys
import types

import pytest

import rclpy_factice
from dadou_utils_ros.misc import Misc
from dadou_utils_ros.utils.time_utils import TimeUtils

TICK_MS = 50
# nom -> (default_pos du launch, position de repos sur l'échelle 0-99)
SERVOS = {"neck": (50, 50), "left_arm": (90, 90), "right_arm": (180, 99)}


class Corps:
    def __init__(self, horloge, animations, servos):
        self.horloge, self.animations, self.servos = horloge, animations, servos
        self.audio = []
        self.roues = []

    def livrer(self):
        """Transport : chaque message publié va, dans l'ordre, au servo de son topic."""
        for topic, pub in self.animations.publishers.items():
            messages, pub.messages[:] = list(pub.messages), []
            if topic == "audio":
                self.audio += [json.loads(m.msg) for m in messages]
            if topic == "wheels":
                self.roues += [json.loads(m.msg) for m in messages]
            for m in messages:
                if topic in self.servos:
                    self.servos[topic].listener_callback(m)

    def animer(self, valeur):
        self.animations.abonnements["animation"].rappel(rclpy_factice.StringTime(msg=json.dumps(valeur)))
        self.livrer()

    def tourner(self, duree_ms):
        for _ in range(duree_ms // TICK_MS):
            self.horloge["ms"] += TICK_MS
            self.animations.timer_callback()
            self.livrer()
            for s in self.servos.values():
                s.timer_callback()

    def positions(self):
        return {nom: s.servo.current_pos for nom, s in self.servos.items()}

    def modes(self):
        return {s.servo.mode for s in self.servos.values()}


REPOS = {nom: repos for nom, (_, repos) in SERVOS.items()}


@pytest.fixture
def corps(monkeypatch):
    random.seed(25)      # le mode aléatoire tire parfois le repos : sans graine, le témoin échoue par hasard
    banc = rclpy_factice.installer(monkeypatch)
    monkeypatch.setattr(sys.modules["std_msgs.msg"], "String", rclpy_factice.Message, raising=False)
    monkeypatch.setitem(sys.modules, "theatre_interfaces.msg._string_time",
                        rclpy_factice._module("theatre_interfaces.msg._string_time",
                                              StringTime=rclpy_factice.StringTime))
    horloge = {"ms": 1_000_000}
    monkeypatch.setattr(TimeUtils, "current_milli_time", staticmethod(lambda: horloge["ms"]))
    monkeypatch.setattr(Misc, "is_raspberrypi", staticmethod(lambda: True))
    canaux = [types.SimpleNamespace(angle=None) for _ in range(16)]
    monkeypatch.setitem(sys.modules, "adafruit_servokit",
                        types.SimpleNamespace(ServoKit=lambda channels: types.SimpleNamespace(servo=canaux)))
    m_servo = banc.importer("didier_core.nodes.servo_node")
    m_anim = banc.importer("didier_core.nodes.animations_node")
    for m in (m_servo, m_anim):
        monkeypatch.setattr(m.logging.config, "dictConfig", lambda conf: None)
    monkeypatch.setitem(m_servo.config, m_servo.I2C_ENABLED, True)
    servos = {}
    for i, (nom, (defaut, _)) in enumerate(SERVOS.items()):
        banc.parametres.update({"name": nom, "head pwm nb": i, "default_pos": defaut, "max_pos": 180})
        servos[nom] = m_servo.ServosNode()
    return Corps(horloge, m_anim.AnimationsNode(), servos)


def test_le_mode_aleatoire_bouge_vraiment_cou_et_bras(corps):
    """Témoin : sans lui, « revenu au repos » ne prouverait rien."""
    corps.animer("parle")
    corps.tourner(2500)
    assert corps.modes() == {"random"}
    assert all(corps.positions()[nom] != REPOS[nom] for nom in ("left_arm", "right_arm"))


@pytest.mark.parametrize("coupure", [False, "eye-left"], ids=["animation_false", "remplacement"])
@pytest.mark.parametrize("sequence", ["parle", "speak", "crasy-move"])
def test_toute_coupure_rend_cou_et_bras_au_repos_et_ils_y_restent(corps, sequence, coupure):
    """eye-left n'a ni cou ni bras : rien d'autre que la coupure ne peut les ramener."""
    corps.animer(sequence)
    corps.tourner(2500)
    corps.animer(coupure)
    corps.tourner(1000)
    assert corps.positions() == REPOS and corps.modes() == {"normal"}
    corps.tourner(4000)
    assert corps.positions() == REPOS


def test_un_stop_direct_au_servo_coupe_l_aleatoire(corps):
    corps.animer("parle")
    corps.tourner(2500)
    for nom, servo in corps.servos.items():      # STOP général du pont web : « stop » sur chaque topic
        servo.listener_callback(rclpy_factice.StringTime(msg='"stop"'))
    corps.tourner(1000)
    assert corps.positions() == REPOS


def test_la_meme_sequence_relancee_ne_recentre_pas(corps):
    """« parle » est relancée à chaque phrase : le dodelinement continue."""
    corps.animer("parle")
    corps.tourner(2500)
    corps.animer("parle")
    assert corps.modes() == {"random"} and corps.audio == []


# ================================================================ le son
def jouer_jusqu_au_bout(corps, sequence):
    corps.animer(sequence)
    corps.horloge["ms"] += 20        # les ticks réels ne tombent pas pile sur la fin
    corps.tourner(corps.animations.animations_manager.duration + 200)
    assert corps.animations.animations_manager.state_name() == ""


def test_fin_normale_laisse_finir_le_son_et_rend_le_reste(corps):
    """upload-cerveau (10 s) lance à 9 s un son de 36,7 s, joué ainsi en spectacle."""
    jouer_jusqu_au_bout(corps, "upload-cerveau")
    assert corps.audio == ["effects/upgrade.mp3"]
    corps.tourner(1000)
    assert corps.positions() == REPOS


def test_une_phrase_ne_coupe_pas_un_son_qui_deborde(corps):
    """La bouche envoie « parle », puis false, à chaque phrase ; le sélecteur false pour un regard."""
    jouer_jusqu_au_bout(corps, "upload-cerveau")
    corps.animer(False)                          # au repos
    corps.animer("parle")
    corps.tourner(500)
    corps.animer(False)
    assert corps.audio == ["effects/upgrade.mp3"]
    corps.tourner(1000)
    assert corps.positions() == REPOS            # le reste, lui, est bien arrêté


def test_couper_un_bug_joue_le_fait_taire(corps, monkeypatch):
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")     # sim : sur le vrai robot, un bug est refusé (B2)
    corps.animer("begaiement")
    corps.tourner(1000)
    corps.animer(False)                          # ce que bug.py fait publier
    assert corps.audio == ["bugs-joues/begaiement.wav", "stop"]


def test_couper_un_bug_joue_arrete_les_roues(corps, monkeypatch):
    """Coupé en plein pivot : « stop » part tout de suite, et plus rien ensuite. Le pont en fait un Twist
    nul (didier_drive, test_le_stop_d_une_sequence_coupe_tout_de_suite_sur_cmd_vel_anim)."""
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    corps.animations.animations_manager.exiger_validation_roues = False      # comme l'entrée de la sim
    corps.animer("tic")
    corps.tourner(1300)
    assert corps.roues == [[-0.2, 0.2], [-0.2, 0.2]]
    corps.animer(False)
    assert corps.roues[2:] == ["stop"]
    corps.tourner(3000)
    assert corps.roues[2:] == ["stop"]


@pytest.mark.parametrize("suivante, roues", [("eye-left", ["stop"]), ("tic", ["stop"])])
def test_remplacer_un_bug_en_plein_pivot_arrete_les_roues_tout_de_suite(corps, monkeypatch, suivante, roues):
    """Sans attendre le deadman (400 ms). La même relancée aussi (B5b, R7) : roues seulement, elle recommence
    par l'arrêt (rien pendant une seconde)."""
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    corps.animations.animations_manager.exiger_validation_roues = False
    corps.animer("tic")
    corps.tourner(1300)
    corps.roues.clear()
    corps.animer(suivante)
    assert corps.roues == roues
    corps.tourner(900)
    assert corps.roues == roues


def test_la_parole_relancee_ne_coupe_rien(corps):
    corps.animer("parle")
    corps.tourner(500)
    manager = corps.animations.animations_manager
    assert manager.couper_remplacee("parle") == {} and manager.couper_remplacee("eye-left") != {}


def test_remplacer_une_sequence_sans_roues_n_y_touche_pas(corps):
    corps.animer("parle")
    corps.tourner(500)
    corps.animer("eye-left")
    assert corps.roues == []


def test_un_bug_joue_jusqu_au_bout_finit_roues_a_zero(corps, monkeypatch):
    """La paire [0, 0] est bien transmise à la fin du pivot, et « stop » à la fin de la séquence."""
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    corps.animations.animations_manager.exiger_validation_roues = False
    jouer_jusqu_au_bout(corps, "tic")
    assert corps.roues == [[-0.2, 0.2]] * 4 + [[0, 0]] + [[0.2, -0.2]] * 4 + [[0, 0], "stop"]


@pytest.mark.parametrize("coupure", [False, "eye-left"], ids=["animation_false", "remplacement"])
def test_une_coupure_arrete_le_son(corps, coupure):
    corps.animer("upload-cerveau")
    corps.tourner(9500)
    corps.animer(coupure)
    assert corps.audio == ["effects/upgrade.mp3", "stop"]


def test_remplacer_une_sequence_sans_son_ne_coupe_pas_une_musique(corps):
    """Un son lancé à la main (topic audio) n'est pas à « parle »."""
    corps.animer("parle")
    corps.tourner(500)
    corps.animer("eye-left")
    assert corps.audio == []


def test_la_sequence_stop_finit_en_silence(corps):
    """eternel-show/stop : son « stop » est à 100 % de la durée ; la fin l'émet, une seule fois."""
    jouer_jusqu_au_bout(corps, "stop")
    assert corps.audio == ["stop"]


# ================================================================ les sons à 100 % de la durée (T178)
@pytest.mark.parametrize("sequence, sons", [
    ("emotion", ["didier20/superbe-jack.mp3"]),
    ("moon-walk", ["didier20/il-est-genial-ce-corps.mp3"]),
    ("seq2", ["didier20/tu_m_as_fait_quoi.mp3", "didier20/c_est_quoi_ce_bordel.mp3"]),
    ("access-internet", ["effects/upgrade.mp3", "effects/Access-Granted.mp3"]),
])
def test_un_son_a_100_pour_cent_part_une_fois_et_les_roues_s_arretent(corps, sequence, sons):
    corps.animations.animations_manager.exiger_validation_roues = False
    jouer_jusqu_au_bout(corps, sequence)
    assert corps.audio[-len(sons):] == sons and corps.audio.count(sons[-1]) == 1
    assert corps.roues[-1] == "stop" and corps.roues.count("stop") == 1
    corps.audio.clear()
    corps.roues.clear()
    corps.tourner(2000)
    assert corps.audio == [] and corps.roues == []       # rien n'est relancé après la fin
    assert corps.positions() == REPOS


@pytest.mark.parametrize("coupure", [False, "eye-left"], ids=["animation_false", "remplacement"])
def test_une_sequence_coupee_n_emet_pas_son_dernier_son(corps, coupure):
    """Coupée juste avant sa fin, ou après elle mais avant le tick qui la constate."""
    for avance_ms in (29_000, 30_010):
        corps.animer("moon-walk")
        corps.audio.clear()
        corps.horloge["ms"] += avance_ms
        corps.animer(coupure)
        corps.tourner(2000)
        assert corps.audio == ["stop"]
