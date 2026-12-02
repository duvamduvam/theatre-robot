"""Tests de Wheels avec un PCA9685 factice : mapping PWM et surtout le deadman local.

Le deadman est la protection contre l'emballement des roues (incidents déjà
survenus) : 400 ms sans consigne cmd_vel, coupure locale du PWM. L5-1 : la génération 1
(`update`, échéance d'animation) est supprimée avec ses tests (D13) ; le deadman compte sur
l'horloge MONOTONE (T18). L'heure système des tests part ailleurs et RECULE : un code qui la
lirait se trahit. Valeurs écrites EN DUR.
"""
import types

import pytest

from dadou_utils_ros.utils.time_utils import TimeUtils
from didier_core.actions import wheels as module_wheels
from didier_core.robot_config import config
from didier_core.actions.wheels import Wheels

T0 = 1_000_000                 # ms, horloge monotone
HEURE_SYSTEME = 1_700_000_000_000


class FakeChannel:
    def __init__(self):
        self.duty_cycle = 0


class FakePCA:
    def __init__(self):
        self.channels = [FakeChannel() for _ in range(16)]
        self.frequency = None


@pytest.fixture
def clock(monkeypatch):
    """`clock["now"]` : la monotone (ms) ; `clock["mur"]` : l'heure système (ms), menée à part."""
    state = {"now": T0, "mur": HEURE_SYSTEME}
    monkeypatch.setattr(module_wheels, "time", types.SimpleNamespace(
        monotonic_ns=lambda: state["now"] * 1_000_000, monotonic=lambda: state["now"] / 1000,
        time=lambda: state["mur"] / 1000, time_ns=lambda: state["mur"] * 1_000_000))
    monkeypatch.setattr(TimeUtils, "current_milli_time", staticmethod(lambda: state["mur"]))
    return state


@pytest.fixture
def wheels(clock):
    return Wheels(config, pca9685=FakePCA())


def moving(wheels):
    return wheels.left_pwm.duty_cycle > 0 or wheels.right_pwm.duty_cycle > 0


def test_la_generation_1_n_existe_plus():
    """D13 (L5-1) : un seul chemin vers le PWM, cmd_vel -> apply_twist. Plus d'`update` (StringTime
    posé sur le PWM hors mux et hors deadman ROS), plus d'échéance d'animation, plus de manœuvres."""
    for nom in ("update", "animation_deadline", "animation_ongoing", "ANIMATION_STOP_MARGIN",
                "ANIMATION_FALLBACK_TIMEOUT", "mode", "move_straight", "start_circle", "move_circle",
                "set_front_pos", "get_back_front", "set_9dof", "test"):
        assert not hasattr(Wheels, nom), nom


def test_deadman_local_coupe_apres_400_ms_monotones(wheels, clock):
    wheels.apply_twist(0.5, 0.0)
    clock["now"] = T0 + 400                  # 400 ms tout juste : roule encore
    wheels.process()
    assert moving(wheels)
    clock["now"] = T0 + 401
    wheels.process()
    assert (wheels.left_pwm.duty_cycle, wheels.right_pwm.duty_cycle) == (0, 0)


def test_un_recul_de_l_heure_systeme_n_aveugle_pas_le_deadman_local(wheels, clock):
    """T18 : l'heure système recule d'une heure (NTP) juste après la consigne ; le PWM tombe quand
    même au premier tic après 400 ms monotones. Avant L5-1, il restait posé une heure."""
    wheels.apply_twist(0.5, 0.0)
    clock["mur"] = HEURE_SYSTEME - 3_600_000
    clock["now"] = T0 + 401
    wheels.process()
    assert (wheels.left_pwm.duty_cycle, wheels.right_pwm.duty_cycle) == (0, 0)


def test_un_saut_de_l_heure_en_avant_ne_coupe_pas_a_tort(wheels, clock):
    wheels.apply_twist(0.5, 0.0)
    clock["mur"] = HEURE_SYSTEME + 3_600_000
    clock["now"] = T0 + 300
    wheels.process()
    assert moving(wheels)


def test_apply_twist_forward(wheels):
    # Mode /cmd_vel : Twist avant pur -> les deux roues en avant, même vitesse.
    wheels.apply_twist(0.5, 0.0)
    assert wheels.left_pwm.duty_cycle == wheels.right_pwm.duty_cycle > 0
    assert wheels.dir_left.duty_cycle == 0 and wheels.dir_right.duty_cycle == 0


def test_apply_twist_backward(wheels):
    wheels.apply_twist(-0.5, 0.0)
    assert wheels.left_pwm.duty_cycle == wheels.right_pwm.duty_cycle > 0
    assert wheels.dir_left.duty_cycle == wheels.MAX_DIR
    assert wheels.dir_right.duty_cycle == wheels.MAX_DIR


def test_apply_twist_pivot(wheels):
    # angular_z > 0 = rotation vers la gauche (REP 103) : roue gauche en arrière,
    # roue droite en avant, vitesses symétriques.
    wheels.apply_twist(0.0, 1.0)
    assert wheels.dir_left.duty_cycle == wheels.MAX_DIR      # gauche en arrière
    assert wheels.dir_right.duty_cycle == 0                  # droite en avant
    assert wheels.left_pwm.duty_cycle == wheels.right_pwm.duty_cycle > 0


# T31 (L5-1b) : le PWM posé, GRAVÉ canal par canal du PCA9685 (câblage de robot_config :
# 0 = direction gauche, 1 = PWM gauche, 2 = PWM droite, 3 = direction droite). PWM = pourcent
# tronqué de la consigne roue, ramené sur [MIN_PWM 5 000, MAX_PWM 39 318] ; direction 65 530 =
# en arrière. Une roue commandée à 0 reçoit 0, jamais MIN_PWM (décision L5-1b ; avant : 5 000,
# soit 7,6 % de PWM sur la roue censée rester à l'arrêt, revue 4 §2). Doubler la vitesse, monter
# MIN_PWM ou croiser gauche et droite fait rougir au moins une ligne.
PWM_GRAVES = [
    # (linear_x, angular_z) : (dir gauche, PWM gauche, PWM droite, dir droite)
    ((0.5, 0.0), (0, 22159, 22159, 0)),                  # avant, 50 %
    ((-0.5, 0.0), (65530, 22159, 22159, 65530)),         # arrière, 50 %
    ((1.0, 0.0), (0, 39318, 39318, 0)),                  # plein avant : MAX_PWM
    ((0.0, 1.0), (65530, 14609, 14609, 0)),              # pivot à gauche (REP 103), 28 %
    ((0.4, 0.5), (0, 13579, 23531, 0)),                  # courbe à gauche : 25 % / 54 %
    ((0.29, 1.0), (0, 0, 24561, 0)),                     # pivot sur la roue gauche, à 0 : PWM 0
]


@pytest.mark.parametrize("twist, attendu", PWM_GRAVES)
def test_pwm_graves_par_canal(clock, twist, attendu):
    pca = FakePCA()
    Wheels(config, pca9685=pca).apply_twist(*twist)
    assert tuple(pca.channels[c].duty_cycle for c in range(4)) == attendu
    assert all(pca.channels[c].duty_cycle == 0 for c in range(4, 16))


PIVOT_SUR_LA_GAUCHE = (0.29, 1.0)    # gauche à 0, droite seule : (0, 0, 24561, 0)


def _canaux(pca):
    return tuple(pca.channels[c].duty_cycle for c in range(4))


def test_deadman_local_coupe_la_roue_qui_tourne_seule(clock):
    """Relecture L5-1b : depuis la roue à 0 = PWM 0, une seule roue peut tourner ; le deadman local
    doit la couper quand même (un `and` devenu `or` dans check_stop la laisserait tourner)."""
    pca = FakePCA()
    wheels = Wheels(config, pca9685=pca)
    wheels.apply_twist(*PIVOT_SUR_LA_GAUCHE)
    assert _canaux(pca) == (0, 0, 24561, 0)
    clock["now"] = T0 + 401
    wheels.process()
    assert _canaux(pca) == (0, 0, 0, 0)


def test_twist_nul_apres_un_pivot_sur_une_roue_coupe(clock):
    """Relecture L5-1b : le Twist nul passe par stop() dès qu'UNE roue tourne encore."""
    pca = FakePCA()
    wheels = Wheels(config, pca9685=pca)
    wheels.apply_twist(*PIVOT_SUR_LA_GAUCHE)
    assert _canaux(pca) == (0, 0, 24561, 0)
    wheels.apply_twist(0.0, 0.0)
    assert _canaux(pca) == (0, 0, 0, 0)


def test_apply_twist_zero_stops_pwm(wheels):
    wheels.apply_twist(0.5, 0.0)
    assert moving(wheels)
    wheels.apply_twist(0.0, 0.0)          # Twist nul -> coupure franche (pas de MIN_PWM)
    assert not moving(wheels)


def test_apply_twist_manual_deadman_still_active(wheels, clock):
    # Dernier rempart : si la chaîne ROS amont se tait, le deadman 400 ms coupe.
    wheels.apply_twist(0.5, 0.0)

    clock["now"] = T0 + 399
    wheels.process()
    assert moving(wheels)

    clock["now"] = T0 + 401
    wheels.process()
    assert not moving(wheels)


def test_apply_twist_zero_stops_only_once(wheels, monkeypatch):
    """Au repos le twist_deadman inonde de zéros à 20 Hz : stop() ne doit être
    appelé qu'à la transition mouvement->arrêt, pas à chaque zéro (spam log)."""
    calls = []
    original_stop = wheels.stop
    monkeypatch.setattr(wheels, "stop", lambda: (calls.append(1), original_stop())[1])
    wheels.apply_twist(0.3, 0.0)   # roule
    wheels.apply_twist(0.0, 0.0)   # premier zéro -> stop
    wheels.apply_twist(0.0, 0.0)   # zéros suivants -> silence
    wheels.apply_twist(0.0, 0.0)
    assert len(calls) == 1
