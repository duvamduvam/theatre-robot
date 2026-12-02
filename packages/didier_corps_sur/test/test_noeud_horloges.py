"""Les horloges du nœud corps_sur (T18, lot L5-1), sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36) : le nœud est IMPORTÉ et joué, pas seulement lu.

Hors sim, les délais (péremption du capteur, durée bornée) et la minuterie 20 Hz comptent sur la
MONOTONE : un recul de l'heure système ne les aveugle plus. Ce recul fait aussi reculer les `stamp`
du lidar, refusés : le corps sûr se verrouille (le sens sûr, voulu par moteur.py). En sim, rien ne change : l'horloge du
nœud (temps simulé). L'âge d'un balayage à la réception reste lu à l'heure du nœud (son `stamp`
en est une). Valeurs écrites EN DUR (réglages : machines/robot/corps_sur.yaml et
machines/sim/robot/corps_sur.yaml : capteur périmé à 0,30 s, santé 1,0 s, âge max 0,25 s).

Mutations contrôlées (voir le rapport du lot) : horloge du nœud remise hors sim, minuterie remise
sur l'horloge par défaut, âge du balayage lu sur la monotone, monotone en sim.
"""
import math

import pytest

import rclpy_factice
from conftest import MONO

S = 1_000_000_000
HEURE = 1_700_000_000 * S            # l'heure système du Pi (ns)
UNE_HEURE = 3600 * S
N = 500


def _noeud(monkeypatch, use_sim_time):
    banc = rclpy_factice.installer(monkeypatch, use_sim_time=use_sim_time)
    machine = "sim/robot" if use_sim_time else "robot"
    banc.parametres["config"] = str(MONO / "machines" / machine / "corps_sur.yaml")
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    noeud = banc.importer("didier_corps_sur.corps_sur_node").CorpsSurNode()
    return banc, noeud


def _a(banc, monotone_s=None, ros_ns=None):
    if monotone_s is not None:
        banc.monotone_ns = round(monotone_s * S)
    if ros_ns is not None:
        banc.ros_ns = ros_ns


def _balayage(noeud, banc, age_s=0.02):
    """Un balayage vide, horodaté à l'heure du nœud moins `age_s`."""
    msg = rclpy_factice.LaserScan(stamp_ns=banc.ros_ns - round(age_s * S), angle_min=0.0,
                                  angle_increment=2 * math.pi / N, ranges=[math.inf] * N)
    noeud.abonnements["scan"].rappel(msg)


def _consigne(noeud, v):
    t = rclpy_factice.Twist()
    t.linear.x = v
    noeud.abonnements["cmd_vel_follow"].rappel(t)


def _sorties(noeud):
    return [m.linear.x for m in noeud.publishers["cmd_vel_follow_sur"].messages]


def _armer_hors_sim(noeud, banc):
    """Balayages frais à 10 Hz pendant 1,0 s (monotone 100,0 → 101,0 ; heure HEURE → +1,0 s)."""
    for k in range(11):
        _a(banc, 100.0 + k / 10, HEURE + k * S // 10)
        _balayage(noeud, banc)
    assert noeud.corps.garde.etat == "ARME"


# ---------------------------------------------------------------- hors sim
def test_hors_sim_la_minuterie_est_monotone(monkeypatch):
    _banc, noeud = _noeud(monkeypatch, use_sim_time=False)
    assert len(noeud.minuteurs) == 1
    assert noeud.minuteurs[0].periode == 0.05
    assert noeud.minuteurs[0].clock.clock_type == "STEADY_TIME"


def test_hors_sim_un_recul_de_l_heure_n_aveugle_pas_la_peremption_du_capteur(monkeypatch):
    """Le lidar se tait et l'heure système recule d'une heure : au tic passé 0,30 s monotones, zéro
    sur la sortie et VERROU. Avant L5-1, le capteur restait « sain » une heure."""
    banc, noeud = _noeud(monkeypatch, use_sim_time=False)
    _armer_hors_sim(noeud, banc)
    _a(banc, 101.05, HEURE + 1_050_000_000)
    _consigne(noeud, 0.2)
    assert _sorties(noeud) == [0.2]
    _a(banc, 101.25, HEURE - UNE_HEURE)
    noeud.minuteurs[0].rappel()
    assert _sorties(noeud) == [0.2]                        # 0,25 s : capteur encore sain
    _a(banc, 101.35)
    noeud.minuteurs[0].rappel()
    assert _sorties(noeud) == [0.2, 0.0]
    assert (noeud.corps.garde.etat, noeud.corps.garde.cause) == ("VERROU", "capteur_perdu")


def test_hors_sim_un_recul_de_l_heure_en_plein_mouvement_verrouille(monkeypatch):
    """Didier avance (consigne et balayages à 10 Hz) ; l'heure système recule d'une heure. Les
    `stamp` du lidar reculent avec elle : refusés (stamp_non_croissant), ils ne nourrissent plus le
    capteur, qui se périme en 0,30 s MONOTONES — zéro et VERROU. Avec l'horloge du nœud pour les
    délais, le capteur restait « sain » une heure et Didier roulait."""
    banc, noeud = _noeud(monkeypatch, use_sim_time=False)
    _armer_hors_sim(noeud, banc)
    sorties_a = {}
    for k in range(1, 21):                                 # monotone 101,1 → 103,0
        recul = UNE_HEURE if k >= 10 else 0                # à 102,0, l'heure recule d'une heure
        _a(banc, 101.0 + k / 10, HEURE + S + k * S // 10 - recul)
        _balayage(noeud, banc)
        _consigne(noeud, 0.2)
        sorties_a[k] = _sorties(noeud)[-1]
    assert all(sorties_a[k] == 0.2 for k in range(1, 12))  # dernier balayage valide à 101,9
    assert all(sorties_a[k] == 0.0 for k in range(13, 21))  # 102,3 − 101,9 > 0,30
    assert (noeud.corps.garde.etat, noeud.corps.garde.cause) == ("VERROU", "capteur_perdu")


def test_hors_sim_l_age_du_balayage_se_lit_a_l_heure_du_noeud(monkeypatch):
    """Un balayage vieux de 0,26 s (> 0,25) ne nourrit pas le capteur, même si la monotone et
    l'heure sont à 1,7 milliard de secondes l'une de l'autre. Son stamp (HEURE + 0,99) suit le
    précédent (HEURE + 0,98) : l'âge est la seule cause du refus."""
    banc, noeud = _noeud(monkeypatch, use_sim_time=False)
    _armer_hors_sim(noeud, banc)
    _a(banc, 101.25, HEURE + 1_250_000_000)
    _balayage(noeud, banc, age_s=0.26)
    _a(banc, 101.35)
    noeud.minuteurs[0].rappel()
    assert noeud.corps.garde.etat == "VERROU"              # 101,35 − 101,0 > 0,30


# ---------------------------------------------------------------- en sim : comme avant L5-1
def test_en_sim_la_minuterie_et_les_delais_suivent_le_temps_simule(monkeypatch):
    banc, noeud = _noeud(monkeypatch, use_sim_time=True)
    assert noeud.minuteurs[0].clock is noeud.get_clock()
    for k in range(11):                                    # temps simulé 10,0 → 11,0 ; monotone figée
        _a(banc, ros_ns=10 * S + k * S // 10)
        _balayage(noeud, banc)
    assert noeud.corps.garde.etat == "ARME"
    _a(banc, monotone_s=500.0)                             # une pause de la sim : le temps réel file
    noeud.minuteurs[0].rappel()
    assert noeud.corps.garde.etat == "ARME"
    _a(banc, ros_ns=11_350_000_000)                        # 0,35 s simulées sans balayage
    noeud.minuteurs[0].rappel()
    assert (noeud.corps.garde.etat, noeud.corps.garde.cause) == ("VERROU", "capteur_perdu")


@pytest.mark.parametrize("domaine, refuse", [("42", True), ("43", False)])
def test_use_sim_time_refuse_au_demarrage_hors_du_domaine_43(monkeypatch, domaine, refuse):
    """T33 (L5-1b) : la configuration du ROBOT (terrain reel) en use_sim_time — refusée en 42 (le vrai
    robot, sans /clock), acceptée en 43 (CS12 la joue ainsi en sim)."""
    banc = rclpy_factice.installer(monkeypatch, use_sim_time=True)
    banc.parametres["config"] = str(MONO / "machines" / "robot" / "corps_sur.yaml")
    monkeypatch.setenv("ROS_DOMAIN_ID", domaine)
    module = banc.importer("didier_corps_sur.corps_sur_node")
    if refuse:
        from didier_corps_sur.reglages import ReglagesError
        with pytest.raises(ReglagesError, match="use_sim_time refusé hors ROS_DOMAIN_ID=43"):
            module.CorpsSurNode()
    else:
        assert module.CorpsSurNode().corps.reglages.terrain == "reel"
