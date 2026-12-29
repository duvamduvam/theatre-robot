"""D46 (L4d-1c c-2, spec L4 décision 68) : des faders au PWM, à travers les DEUX paquets, sans ROS.

    faders -> telecommande_core.logique (Twist de cmd_vel_remote) -> didier_core Wheels.apply_twist
    -> DiffDrive -> PWM des quatre canaux du PCA9685 (factice)

La télécommande mélange (avance = moyenne, rotation = demi-différence), le robot démêle avec sa voie :
les deux ne sont inverses que si la rotation maximale vaut 2 × plafond linéaire / voie. C'est ce que la
décision 68 a posé ; le protocole caméra C1 attend « la roue dont le fader est au centre ne bouge pas
(PWM 0) ». PWM gravés en littéral (canaux : 0 = direction gauche, 1 = PWM gauche, 2 = PWM droite,
3 = direction droite ; 65 530 = en arrière), pour chaque vitesse manuelle de l'écran (20 … 100 %).
Avant c-2 (ω à 1,0 rad/s), (1, 0) à 60 % donnait la roue droite à -1 %, PWM 5 343 en ARRIÈRE (revue 5 §3).

Mutations jouées (chacune rougit au moins un test) :
  - ω_max remis à 1,0 rad/s                      -> la roue au centre reçoit du PWM
  - voie de la télécommande différente de wheels.py (0,50) -> test_la_voie_est_celle_de_wheels et PWM
  - demi-différence au lieu de différence inversée (gauche et droite échangés) -> croisés, un seul fader
"""
import json
import pathlib
import sys
import types

import pytest

MONO = pathlib.Path(__file__).resolve().parents[4]
if str(MONO / "packages" / "telecommande_core") not in sys.path:
    sys.path.insert(0, str(MONO / "packages" / "telecommande_core"))

from didier_core.actions import wheels as module_wheels          # noqa: E402
from didier_core.actions.wheels import Wheels                     # noqa: E402
from didier_core.robot_config import config                       # noqa: E402
from telecommande_core import contrat, logique, reglages          # noqa: E402

ARRIERE = 65530


class Canal:
    duty_cycle = 0


class Famille:
    """Un pilote de la télécommande réduit à ce que la logique appelle : sain, et le manche rend ce
    qu'on lui donne (les pilotes `sim` du paquet tirent theatre_gabarit, hors des dépendances du cœur)."""
    def __init__(self):
        self.positions = []
        self.touches = {}       # le gant : aucune touche, donc aucune enfoncée
        self.refusee = False

    def lire(self):
        lu, self.positions = self.positions, []
        return lu

    def tenues(self):
        return []

    def afficher(self, vue):
        pass

    def sante(self):
        return "ok"


class PCA:
    def __init__(self):
        self.channels = [Canal() for _ in range(16)]


@pytest.fixture(autouse=True)
def horloge(monkeypatch):
    monkeypatch.setattr(module_wheels, "time", types.SimpleNamespace(monotonic_ns=lambda: 0))


def pwm(faders, vitesse):
    """Les quatre canaux après le Twist que la télécommande publie pour `faders` à `vitesse` %."""
    cfg = reglages.charger(MONO / "machines" / "telecommande" / "telecommande.yaml")
    assert cfg["manche"]["modele"] == "faders"
    sorties = []
    pilotes = types.SimpleNamespace(ecran=Famille(), toucher=Famille(), gant=Famille(), manche=Famille())
    tc = logique.Telecommande(pilotes, cfg, lambda t, v, d=0: sorties.append((t, v)), heure=lambda t: "20:31")
    tc.corps(json.dumps({"v": 2, "t_ms": 0, "marche": "en_route", "cause": "aucune", "qui_relance": None,
                         "repart_dans_s": None, "geste": None, "ici": {"sur": None, "proches": []},
                         "phrase": "ok"}), 1000)
    tc.action("onglet", "ecran", "conduire", 0)
    for t in (600, 800, 1000):
        tc.battement(t)
    pilotes.manche.positions = [(0.0, 0.0)]
    tc.tic(1000)
    assert tc.action("armer", "ecran", None, 1000) == ""
    tc.vitesse = vitesse
    tc.battement(1050)
    pilotes.manche.positions = [faders]
    tc.tic(1050)
    (twist,) = [v for t, v in sorties if t == contrat.CMD_VEL_REMOTE][-1:]
    pca = PCA()
    Wheels(config, pca9685=pca).apply_twist(*twist)
    return tuple(pca.channels[c].duty_cycle for c in range(4))


def test_la_voie_est_celle_de_wheels():
    assert contrat.VOIE_M == Wheels.WHEEL_SEPARATION == 0.58


# (gauche seul à fond) : PWM gauche selon la vitesse manuelle, roue DROITE à 0 — à chaque vitesse.
@pytest.mark.parametrize("vitesse, pwm_gauche", [(20, 6715), (40, 8431), (60, 10147), (80, 11863), (100, 13579)])
def test_un_fader_a_fond_l_autre_au_centre_pwm_0_sur_la_roue_au_centre(vitesse, pwm_gauche):
    assert pwm((1.0, 0.0), vitesse) == (0, pwm_gauche, 0, 0)
    assert pwm((0.0, 1.0), vitesse) == (0, 0, pwm_gauche, 0)
    assert pwm((-1.0, 0.0), vitesse) == (ARRIERE, pwm_gauche, 0, 0)


@pytest.mark.parametrize("vitesse, pwm_roue", [(60, 10147), (100, 13579)])
def test_les_deux_a_fond_les_deux_roues_egales(vitesse, pwm_roue):
    assert pwm((1.0, 1.0), vitesse) == (0, pwm_roue, pwm_roue, 0)
    assert pwm((-1.0, -1.0), vitesse) == (ARRIERE, pwm_roue, pwm_roue, ARRIERE)


@pytest.mark.parametrize("vitesse, pwm_roue", [(60, 10147), (100, 13579)])
def test_croises_pivot_sur_place(vitesse, pwm_roue):
    # gauche en avant, droite en arrière : pivot à droite (horaire), les deux roues au même PWM.
    assert pwm((1.0, -1.0), vitesse) == (0, pwm_roue, pwm_roue, ARRIERE)
    assert pwm((-1.0, 1.0), vitesse) == (ARRIERE, pwm_roue, pwm_roue, 0)
