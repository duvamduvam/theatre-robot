"""Tests de Wheels avec un PCA9685 factice : mapping PWM et surtout le deadman local.

Le deadman est la protection contre l'emballement des roues (incidents déjà
survenus) : 400 ms sans consigne cmd_vel, coupure locale du PWM. L5-1 : la génération 1
(`update`, échéance d'animation) est supprimée avec ses tests (D13) ; le deadman compte sur
l'horloge MONOTONE (T18). L'heure système des tests part ailleurs et RECULE : un code qui la
lirait se trahit. Valeurs écrites EN DUR.
"""
import logging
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


# T62 (T60 suite) : la mutation du 06/12 a montré que la sortie « déjà à l'arrêt » de check_stop
# n'était gravée que pour la roue DROITE seule : mutée en `gauche != 0 and droite == 0`, elle
# laissait tourner la roue GAUCHE seule (pivot) après le délai. Chaque roue seule, dans chaque sens,
# et les deux roues en arrière : PWM posé gravé, encore posé à 400 ms, coupé à 401 ms (le délai est
# STRICT, `> MOVE_TIMEOUT`). Seuls les PWM (canaux 1 et 2) sont exigés à 0 après la coupure : stop()
# ne touche pas aux directions, qui sans PWM ne font rien tourner.
UNE_ROUE_OU_DEUX = [
    # (linear_x, angular_z) : (dir gauche, PWM gauche, PWM droite, dir droite) avant la coupure
    ((0.29, -1.0), (0, 24561, 0, 0)),                   # gauche seule, en avant
    ((-0.29, 1.0), (65530, 24561, 0, 0)),               # gauche seule, en arrière
    ((0.29, 1.0), (0, 0, 24561, 0)),                    # droite seule, en avant
    ((-0.29, -1.0), (0, 0, 24561, 65530)),              # droite seule, en arrière
    ((-0.5, 0.0), (65530, 22159, 22159, 65530)),        # les deux, en arrière
    ((0.0, -1.0), (0, 14609, 14609, 65530)),            # les deux, pivot à droite (sens opposés)
]


def _compter_stop(wheels, monkeypatch):
    """Espionne stop() sans le remplacer : la liste rendue grandit d'un élément par appel."""
    appels = []
    original_stop = wheels.stop
    monkeypatch.setattr(wheels, "stop", lambda: (appels.append(1), original_stop())[1])
    return appels


@pytest.mark.parametrize("twist, avant_coupure", UNE_ROUE_OU_DEUX)
def test_deadman_local_coupe_chaque_roue_seule_et_les_deux(clock, monkeypatch, twist, avant_coupure):
    pca = FakePCA()
    wheels = Wheels(config, pca9685=pca)
    appels = _compter_stop(wheels, monkeypatch)
    wheels.apply_twist(*twist)
    assert _canaux(pca) == avant_coupure
    clock["now"] = T0 + 400                  # 400 ms tout juste : roule encore
    wheels.process()
    assert _canaux(pca) == avant_coupure
    assert appels == []
    clock["now"] = T0 + 401
    wheels.process()
    assert (pca.channels[1].duty_cycle, pca.channels[2].duty_cycle) == (0, 0)
    assert appels == [1]


def test_deadman_local_au_repos_n_appelle_jamais_stop(clock, monkeypatch, caplog):
    """T62 : jamais commandé, le PWM est à 0 ; les tics (wheels_node, à chaque boucle) ne doivent
    PAS appeler stop() — sinon « wheels stopped » à chaque tic, le journal inondé du 04/07."""
    caplog.set_level(logging.INFO)
    pca = FakePCA()
    wheels = Wheels(config, pca9685=pca)
    appels = _compter_stop(wheels, monkeypatch)
    for t in (T0, T0 + 401, T0 + 1_000, T0 + 60_000):
        clock["now"] = t
        wheels.process()
    assert appels == []
    assert [r.getMessage() for r in caplog.records].count("wheels stopped") == 0


def test_deadman_local_coupe_une_seule_fois_puis_se_tait(clock, monkeypatch, caplog):
    """T62 : après la coupure, le PWM est à 0 ; les tics suivants ne rappellent pas stop(). La
    coupure écrit « wheels stopped » UNE fois : c'est la ligne que lit le protocole caméra
    (machines/robot/scripts/validate-cmdvel-protocol.sh), son texte est gravé ici."""
    caplog.set_level(logging.INFO)
    pca = FakePCA()
    wheels = Wheels(config, pca9685=pca)
    appels = _compter_stop(wheels, monkeypatch)
    wheels.apply_twist(0.5, 0.0)
    assert _canaux(pca) == (0, 22159, 22159, 0)
    for t in (T0 + 401, T0 + 402, T0 + 450, T0 + 1_000, T0 + 60_000):
        clock["now"] = t
        wheels.process()
    assert _canaux(pca) == (0, 0, 0, 0)
    assert appels == [1]
    assert [r.getMessage() for r in caplog.records].count("wheels stopped") == 1


def test_deadman_local_flux_repete_rearme_et_recoupe(clock, monkeypatch, caplog):
    """Relecture de T61/T62 : un flux, pas une consigne isolée. Chaque consigne réarme le délai
    à SON instant (ni repoussé au-delà, ni figé à la première), et la coupure se refait après une
    reprise (pas une seule par vie du processus). Instants et canaux gravés."""
    caplog.set_level(logging.INFO)
    pca = FakePCA()
    wheels = Wheels(config, pca9685=pca)
    appels = _compter_stop(wheels, monkeypatch)
    wheels.apply_twist(0.5, 0.0)                         # T0 : consigne avant
    assert _canaux(pca) == (0, 22159, 22159, 0)
    clock["now"] = T0 + 300
    wheels.apply_twist(0.29, -1.0)                       # gauche seule : réarme à T0+300
    assert _canaux(pca) == (0, 24561, 0, 0)
    clock["now"] = T0 + 700                              # 400 ms après la 2e consigne : roule
    wheels.process()
    assert _canaux(pca) == (0, 24561, 0, 0)
    clock["now"] = T0 + 701
    wheels.process()
    assert (pca.channels[1].duty_cycle, pca.channels[2].duty_cycle) == (0, 0)
    assert appels == [1]
    clock["now"] = T0 + 702
    wheels.apply_twist(-0.5, 0.0)                        # reprise en arrière
    assert _canaux(pca) == (65530, 22159, 22159, 65530)
    clock["now"] = T0 + 1102
    wheels.process()
    assert _canaux(pca) == (65530, 22159, 22159, 65530)
    clock["now"] = T0 + 1103
    wheels.process()
    assert (pca.channels[1].duty_cycle, pca.channels[2].duty_cycle) == (0, 0)
    assert appels == [1, 1]
    assert [r.getMessage() for r in caplog.records].count("wheels stopped") == 2


def test_journal_cmd_left_grave(clock, caplog):
    """Relecture de T61/T62 : la ligne de update_cmd commence par « cmd left », que lit le protocole
    caméra (machines/robot/scripts/validate-cmdvel-protocol.sh) pour dater chaque PWM posé ; la
    ligne entière est gravée, valeurs comprises (consigne, rapport cyclique, direction)."""
    caplog.set_level(logging.INFO)
    wheels = Wheels(config, pca9685=FakePCA())
    wheels.apply_twist(0.29, -1.0)
    wheels.apply_twist(-0.5, 0.0)
    lignes = [r.getMessage() for r in caplog.records if r.getMessage().startswith("cmd left")]
    assert lignes == [
        "cmd left 57 duty cycle 24561 direction 0 // cmd right 0 duty cycle 0 direction 0",
        "cmd left -50 duty cycle 22159 direction 65530 // cmd right -50 duty cycle 22159 direction 65530",
    ]


@pytest.mark.parametrize("twist", [(float("nan"), 0.0), (0.0, float("nan")), (float("inf"), 0.0)])
def test_twist_non_fini_leve_et_le_deadman_local_coupe_quand_meme(clock, monkeypatch, twist):
    """Relecture de T61/T62 : un Twist NaN ou infini fait lever apply_twist (int(NaN) dans la
    conversion en pourcents, l'infini devenant NaN à l'écrêtage) AVANT update_cmd : l'ancien PWM
    reste posé et l'échéance n'est PAS repoussée, le deadman local coupe 401 ms après la dernière
    consigne finie. (L'étage ROS ne s'en nourrit plus depuis T78 : test_twist_deadman_node.py.)"""
    pca = FakePCA()
    wheels = Wheels(config, pca9685=pca)
    appels = _compter_stop(wheels, monkeypatch)
    wheels.apply_twist(0.5, 0.0)
    clock["now"] = T0 + 200
    with pytest.raises(ValueError):
        wheels.apply_twist(*twist)
    assert _canaux(pca) == (0, 22159, 22159, 0)
    clock["now"] = T0 + 400
    wheels.process()
    assert _canaux(pca) == (0, 22159, 22159, 0)
    clock["now"] = T0 + 401
    wheels.process()
    assert (pca.channels[1].duty_cycle, pca.channels[2].duty_cycle) == (0, 0)
    assert appels == [1]


# T79 / T80 (06/12) : ORDRE des écritures sur le PCA9685, et une écriture qui échoue (I²C).
class CanalEspion:
    """Canal qui note chaque écriture (canal, valeur) dans le journal commun. Lève OSError (comme
    busio sur un I²C en panne), sans rien écrire, si `en_panne` est vrai ou si la valeur est dans
    `refuse`. Avec `douze_bits`, se relit comme le vrai PCA9685 (12 bits : 65 530 -> 65 520)."""

    def __init__(self, numero, journal):
        self.numero, self.journal, self._valeur = numero, journal, 0
        self.en_panne, self.refuse, self.douze_bits = False, set(), False

    @property
    def duty_cycle(self):
        if self.douze_bits and 0 < self._valeur < 0xFFFF:
            return (self._valeur >> 4) << 4
        return self._valeur

    @duty_cycle.setter
    def duty_cycle(self, valeur):
        if self.en_panne or valeur in self.refuse:
            self.journal.append((self.numero, "OSError"))
            raise OSError(121, "Remote I/O error")
        self.journal.append((self.numero, valeur))
        self._valeur = valeur


class PCAEspion:
    def __init__(self):
        self.journal = []
        self.channels = [CanalEspion(i, self.journal) for i in range(16)]
        self.frequency = None


@pytest.fixture
def espion(clock):
    pca = PCAEspion()
    return pca, Wheels(config, pca9685=pca)


# Canaux : 0 = direction gauche, 1 = PWM gauche, 2 = PWM droite, 3 = direction droite.
# Une roue qui change de sens : son PWM à 0, puis les directions, puis les PWM. Sans changement de
# sens : directions puis PWM. 6 715 = PWM de 5 %, 39 318 = 100 %.
ORDRES = [
    # inversion en marche, 50 % avant -> 50 % arrière : les deux PWM à 0 d'abord
    ((0.5, 0.0), (-0.5, 0.0), [(1, 0), (2, 0), (0, 65530), (3, 65530), (1, 22159), (2, 22159)]),
    # 100 % avant -> 5 % arrière : pas de 39 318 posé en arrière, même un instant (relecture Fable)
    ((1.0, 0.0), (-0.05, 0.0), [(1, 0), (2, 0), (0, 65530), (3, 65530), (1, 6715), (2, 6715)]),
    # arrière -> pivot à droite : seule la gauche change de sens, seul son PWM passe par 0
    ((-0.5, 0.0), (0.0, -1.0), [(1, 0), (0, 0), (3, 65530), (1, 14609), (2, 14609)]),
    # arrière -> pivot sur la roue gauche (gauche à 0 = sens avant) : la gauche change de sens,
    # son ancien PWM tombe à 0 AVANT que sa direction repasse en avant
    ((-0.5, 0.0), (0.29, 1.0), [(1, 0), (2, 0), (0, 0), (3, 0), (1, 0), (2, 24561)]),
    # avant -> pivot sur la roue gauche : une roue à 0 ne change pas de sens, aucun PWM à 0 d'abord
    ((0.5, 0.0), (0.29, 1.0), [(0, 0), (3, 0), (1, 0), (2, 24561)]),
    # sans changement de sens (50 % -> 100 % avant) : l'ordre simple, aucun PWM à 0
    ((0.5, 0.0), (1.0, 0.0), [(0, 0), (3, 0), (1, 39318), (2, 39318)]),
    # sans changement de sens en arrière
    ((-0.5, 0.0), (-1.0, 0.0), [(0, 65530), (3, 65530), (1, 39318), (2, 39318)]),
]


@pytest.mark.parametrize("avant, apres, ecritures", ORDRES)
def test_t79_ordre_des_ecritures(espion, avant, apres, ecritures):
    """T79 : jamais le nouveau PWM sur l'ancien sens, ni l'ancien PWM sur le nouveau sens."""
    pca, wheels = espion
    wheels.apply_twist(*avant)
    del pca.journal[:]
    wheels.apply_twist(*apres)
    assert pca.journal == ecritures


def test_t79_reprise_dans_l_autre_sens_apres_stop(espion):
    """T79 : stop() ne remet que les PWM à 0 et laisse la direction arrière ; la reprise en avant
    est un changement de sens (PWM à 0, déjà nuls, puis directions, puis PWM)."""
    pca, wheels = espion
    wheels.apply_twist(-0.5, 0.0)
    wheels.apply_twist(0.0, 0.0)
    assert _canaux(pca) == (65530, 0, 0, 65530)
    del pca.journal[:]
    wheels.apply_twist(0.5, 0.0)
    assert pca.journal == [(1, 0), (2, 0), (0, 0), (3, 0), (1, 22159), (2, 22159)]


def test_t79_marche_arriere_continue_sur_un_pca_12_bits(espion):
    """Le vrai PCA9685 relit 65 530 en 65 520 : en marche arrière continue, aucune consigne n'est
    prise pour un changement de sens (pas de PWM à 0 toutes les 50 ms)."""
    pca, wheels = espion
    for c in (0, 3):
        pca.channels[c].douze_bits = True
    wheels.apply_twist(-0.5, 0.0)
    assert pca.channels[0].duty_cycle == 65520
    del pca.journal[:]
    wheels.apply_twist(-1.0, 0.0)
    assert pca.journal == [(0, 65530), (3, 65530), (1, 39318), (2, 39318)]


# T80 : une OSError sur N'IMPORTE QUELLE écriture d'update_cmd -> stop() puis l'erreur remonte.
PANNES = [
    # en marche avant, inversion ; direction gauche en panne : droite pas tentée
    ((-0.5, 0.0), 0, None, [(1, 0), (2, 0), (0, "OSError"), (1, 0), (2, 0)], (0, 0, 0, 0)),
    # direction droite en panne : la gauche est passée en arrière, PWM nuls
    ((-0.5, 0.0), 3, None, [(1, 0), (2, 0), (0, 65530), (3, "OSError"), (1, 0), (2, 0)],
     (65530, 0, 0, 0)),
    # relecture Fable : 100 % avant -> 5 % arrière, le PWM gauche de 5 % refusé ; avant, le PWM
    # droit restait à 100 % (puis, T79 première manière, en arrière)
    ((-0.05, 0.0), 1, 6715, [(1, 0), (2, 0), (0, 65530), (3, 65530), (1, "OSError"), (1, 0), (2, 0)],
     (65530, 0, 0, 65530)),
    # sans changement de sens, 100 % -> 5 % avant, le PWM droit de 5 % refusé
    ((0.05, 0.0), 2, 6715, [(0, 0), (3, 0), (1, 6715), (2, "OSError"), (1, 0), (2, 0)], (0, 0, 0, 0)),
]


@pytest.mark.parametrize("apres, canal, valeur_refusee, journal_attendu, canaux_apres", PANNES)
def test_t80_ecriture_en_panne_coupe_les_pwm_et_l_erreur_remonte(espion, clock, monkeypatch, apres, canal,
                                                                 valeur_refusee, journal_attendu,
                                                                 canaux_apres):
    """T80 : aucune écriture en échec ne laisse un PWM non nul ; stop() puis l'OSError remonte
    (wheels_node la journalise, comme avant). Au tic suivant (100 ms ; puis 401 ms et 1 s) : PWM
    déjà à 0, check_stop ne fait rien, aucun stop() de plus. La consigne suivante, canal rétabli,
    s'applique en entier."""
    pca, wheels = espion
    appels = _compter_stop(wheels, monkeypatch)
    wheels.apply_twist(1.0 if valeur_refusee else 0.5, 0.0)
    del pca.journal[:]
    if valeur_refusee is None:
        pca.channels[canal].en_panne = True
    else:
        pca.channels[canal].refuse = {valeur_refusee}
    clock["now"] = T0 + 100
    with pytest.raises(OSError):
        wheels.apply_twist(*apres)
    assert pca.journal == journal_attendu
    assert _canaux(pca) == canaux_apres
    assert appels == [1]
    for t in (T0 + 200, T0 + 501, T0 + 1_100):
        clock["now"] = t
        wheels.process()
    assert _canaux(pca) == canaux_apres
    assert appels == [1]
    pca.channels[canal].en_panne, pca.channels[canal].refuse = False, set()
    wheels.apply_twist(-0.5, 0.0)
    assert _canaux(pca) == (65530, 22159, 22159, 65530)


def test_t80_direction_en_panne_au_repos_aucun_pwm_pose(espion):
    """T80 : depuis l'arrêt, la première consigne dont la direction gauche échoue ne pose aucun
    PWM (aucune écriture non nulle sur 1 ni 2)."""
    pca, wheels = espion
    pca.channels[0].en_panne = True
    with pytest.raises(OSError):
        wheels.apply_twist(0.5, 0.0)
    assert pca.journal == [(0, "OSError"), (1, 0), (2, 0)]
    assert _canaux(pca) == (0, 0, 0, 0)


def test_t80_coupure_en_panne_aussi_l_echeance_n_est_pas_repoussee(espion, clock):
    """T80 : si stop() échoue aussi (PWM gauche en panne totale), l'erreur remonte et move_time
    reste celui de la dernière consigne APPLIQUÉE (T0) : canal rétabli, le deadman local coupe à
    T0 + 401, pas 401 ms après la consigne en échec (T0 + 100)."""
    pca, wheels = espion
    wheels.apply_twist(1.0, 0.0)
    assert _canaux(pca) == (0, 39318, 39318, 0)
    pca.channels[1].en_panne = True
    clock["now"] = T0 + 100
    with pytest.raises(OSError):
        wheels.apply_twist(0.5, 0.0)
    assert _canaux(pca) == (0, 39318, 0, 0)          # la gauche ne répond pas ; la droite est coupée (T303)
    pca.channels[1].en_panne = False
    clock["now"] = T0 + 400
    wheels.process()
    assert _canaux(pca) == (0, 39318, 0, 0)
    clock["now"] = T0 + 401
    wheels.process()
    assert _canaux(pca) == (0, 0, 0, 0)


@pytest.mark.parametrize("panne, reste", [(1, (0, 22159, 0, 0)), (2, (0, 0, 22159, 0))])
def test_t303_une_roue_muette_n_empeche_pas_de_couper_l_autre(espion, clock, panne, reste):
    pca, wheels = espion
    wheels.apply_twist(0.5, 0.0)
    pca.channels[panne].en_panne = True
    with pytest.raises(OSError):
        wheels.apply_twist(0.0, 0.0)
    assert _canaux(pca) == reste
    clock["now"] = T0 + 401
    with pytest.raises(OSError):
        wheels.process()             # l'échéance retente à chaque tic…
    pca.channels[panne].en_panne = False
    wheels.process()                 # … jusqu'à ce que la roue réponde
    assert _canaux(pca) == (0, 0, 0, 0)


def test_t303_un_pwm_illisible_est_coupe(clock, monkeypatch):
    """La lecture du PWM gauche échoue : avant, l'erreur sortait sans rien écrire."""
    Canal = CanalEspion

    class Muet(Canal):
        illisible = False

        @property
        def duty_cycle(self):
            if self.illisible:
                raise OSError("I2C")
            return super().duty_cycle

        @duty_cycle.setter
        def duty_cycle(self, valeur):
            Canal.duty_cycle.fset(self, valeur)

    monkeypatch.setitem(globals(), "CanalEspion", Muet)
    pca = PCAEspion()
    wheels = Wheels(config, pca9685=pca)
    wheels.apply_twist(0.5, 0.0)
    pca.channels[1].illisible = True
    del pca.journal[:]
    wheels.apply_twist(0.0, 0.0)
    assert pca.journal == [(1, 0), (2, 0)]


def test_t303_un_noeud_relance_coupe_ce_que_l_ancien_a_laisse_tourner(clock):
    pca = FakePCA()
    pca.channels[1].duty_cycle = pca.channels[2].duty_cycle = 39318
    Wheels(config, pca9685=pca).process()
    assert _canaux(pca) == (0, 0, 0, 0)
