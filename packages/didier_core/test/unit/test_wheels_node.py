"""Nœud `wheels_node` (didier_core.nodes.wheels_node) sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36). Le dernier maillon avant le PWM, et le SEUL depuis L5-1 (D13) :
abonné à cmd_vel, avec le deadman LOCAL de 400 ms de Wheels (test_wheels.py teste l'action seule).

Né en L4d-1a (D18, spec L4 décision 30). Wheels est la VRAIE, sur un faux PCA9685 (celui de
test_wheels.py) ; l'horloge monotone et l'heure système sont menées à part (T18). Valeurs EN DUR.

Mutations contrôlées (voir le rapport du lot) : `process` retiré du minuteur, `apply_twist` aux
arguments inversés, minuteur remis sur l'horloge du nœud, nœud de génération 1 rétabli dans main.
"""
import logging
import types

import pytest

import rclpy_factice
from didier_core import robot_config
from didier_core.actions import wheels as module_wheels
from didier_core.actions.wheels import Wheels
from test.unit.test_wheels import FakePCA

T0 = 1_000_000                 # ms, horloge monotone
HEURE_SYSTEME = 1_700_000_000_000


@pytest.fixture
def horloge(monkeypatch):
    etat = {"now": T0, "mur": HEURE_SYSTEME}
    monkeypatch.setattr(module_wheels, "time", types.SimpleNamespace(
        monotonic_ns=lambda: etat["now"] * 1_000_000, time=lambda: etat["mur"] / 1000))
    return etat


@pytest.fixture
def module(monkeypatch, horloge):
    banc = rclpy_factice.installer(monkeypatch)
    m = banc.importer("didier_core.nodes.wheels_node")
    monkeypatch.setattr(m.logging.config, "dictConfig", lambda conf: None)    # aucun fichier de journal
    monkeypatch.setattr(m, "Wheels", lambda config: Wheels(config, pca9685=FakePCA()))
    m.banc = banc
    return m


def _roule(wheels):
    return wheels.left_pwm.duty_cycle > 0 or wheels.right_pwm.duty_cycle > 0


# ---------------------------------------------------------------- un seul nœud, un seul chemin
def test_main_construit_le_seul_noeud_cmd_vel(module):
    module.main()
    assert [type(n).__name__ for n in module.banc.noeuds] == ["WheelsCmdVelNode"]
    assert module.banc.noeuds[0].nom == "wheels_node"


def test_plus_de_generation_1_ni_de_drapeau_pour_la_rallumer(module):
    """D13 (L5-1) : ni nœud abonné au StringTime `wheels`, ni drapeau de configuration."""
    assert not hasattr(module, "WheelsNode") and not hasattr(module, "SubscriberNode")
    assert not hasattr(robot_config, "WHEELS_CMD_VEL_ENABLED")
    assert "wheels_cmd_vel_enabled" not in robot_config.config


def test_abonnement_relatif_cmd_vel_et_apply_twist_dans_l_ordre(module):
    noeud = module.WheelsCmdVelNode()
    assert set(noeud.abonnements) == {"cmd_vel"} and noeud.publishers == {}
    abo = noeud.abonnements["cmd_vel"]
    assert abo.type is rclpy_factice.Twist and abo.qos == 1   # T307 : la dernière consigne seule
    appels = []
    noeud.wheels.apply_twist = lambda lin, ang: appels.append((lin, ang))
    twist = rclpy_factice.Twist()
    twist.linear.x, twist.angular.z = 0.2, 0.5
    abo.rappel(twist)
    assert appels == [(0.2, 0.5)]


# ---------------------------------------------------------------- le minuteur
def test_le_minuteur_de_100_ms_est_monotone(module):
    """T18 : sur l'horloge du nœud (l'heure système hors sim), un recul suspendrait le minuteur, donc
    le deadman local qu'il appelle."""
    noeud = module.WheelsCmdVelNode()
    assert len(noeud.minuteurs) == 1
    assert noeud.minuteurs[0].periode == 0.1
    assert noeud.minuteurs[0].clock.clock_type == "STEADY_TIME"


def test_le_minuteur_appelle_process_meme_apres_une_exception(module, caplog):
    noeud = module.WheelsCmdVelNode()
    tic = noeud.minuteurs[0].rappel
    appels = []

    def process():
        appels.append(1)
        if len(appels) == 1:
            raise RuntimeError("i2c perdu")
    noeud.wheels.process = process
    with caplog.at_level(logging.ERROR):
        tic()                                                    # l'exception ne sort pas
    assert "i2c perdu" in caplog.text
    tic()
    assert appels == [1, 1]


# ---------------------------------------------------------------- de bout en bout : le deadman local
def _consigne(noeud, x):
    twist = rclpy_factice.Twist()
    twist.linear.x = x
    noeud.abonnements["cmd_vel"].rappel(twist)


def test_un_twist_puis_le_silence_les_pwm_a_zero_au_premier_tic_apres_400_ms(module, horloge):
    noeud = module.WheelsCmdVelNode()
    tic = noeud.minuteurs[0].rappel
    _consigne(noeud, 0.3)                                        # à T0
    assert _roule(noeud.wheels)
    for dt in (100, 200, 300, 400):                              # 400 ms tout juste : roule encore
        horloge["now"] = T0 + dt
        tic()
        assert _roule(noeud.wheels), dt
    horloge["now"] = T0 + 500                                    # premier tic après 400 ms
    tic()
    assert (noeud.wheels.left_pwm.duty_cycle, noeud.wheels.right_pwm.duty_cycle) == (0, 0)


def test_un_recul_de_l_heure_entre_deux_tics_n_empeche_pas_la_coupure(module, horloge):
    """T18 de bout en bout : consigne, puis l'heure système recule d'une heure ; au tic suivant
    passé 400 ms monotones, les PWM sont à zéro."""
    noeud = module.WheelsCmdVelNode()
    _consigne(noeud, 0.3)
    horloge["mur"] = HEURE_SYSTEME - 3_600_000
    horloge["now"] = T0 + 500
    noeud.minuteurs[0].rappel()
    assert (noeud.wheels.left_pwm.duty_cycle, noeud.wheels.right_pwm.duty_cycle) == (0, 0)


# ---------------------------------------------------------------- T303 : la sortie coupe les roues
@pytest.mark.parametrize("fin", [KeyboardInterrupt, SystemExit, None])
def test_en_sortant_le_noeud_coupe_les_roues(module, monkeypatch, fin):
    def un_tour(noeud):
        noeud.cmd_vel_callback(types.SimpleNamespace(linear=types.SimpleNamespace(x=0.5), angular=types.SimpleNamespace(z=0.0)))
        assert _roule(noeud.wheels)
        noeud.wheels.stop, vrai, essais = None, noeud.wheels.stop, []

        def stop():
            essais.append(1)
            if len(essais) == 1:
                raise OSError("I2C")
            vrai()
        noeud.wheels.stop = stop
        monkeypatch.setattr(module.rclpy, "ok", lambda: False)
        if fin:
            raise fin()

    monkeypatch.setattr(module.rclpy, "ok", lambda: True)
    monkeypatch.setattr(module.rclpy, "spin_once", un_tour)
    if fin:
        with pytest.raises(fin):
            module.main()
    else:
        module.main()
    assert not _roule(module.banc.noeuds[0].wheels)
