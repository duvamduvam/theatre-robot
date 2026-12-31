"""Nœud `twist_deadman` (didier_drive.twist_deadman_node) sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36) ; la classe pure TwistDeadman est la VRAIE.

Né en L4d-1a (D18, spec L4 décision 30) dans le cœur, chez didier_drive depuis L5-1 (D5). L5-1 (T18) :
les délais comptent sur l'horloge MONOTONE hors sim, sur celle du nœud (temps simulé) avec
use_sim_time. Chaque comportement du deadman est joué dans les DEUX modes (fixture `mode`) : seule
l'horloge des délais avance, l'autre reste ailleurs, si bien qu'un code qui lirait la mauvaise se
trahit. Valeurs écrites EN DUR, jamais recalculées avec le code testé. Le factice ne déclenche aucun
minuteur : le test appelle les rappels lui-même, horloges en main.

Mutations contrôlées (chacune rougit au moins un test, voir le rapport du lot) : republication
retirée, nul publié une seule fois, 400 changé en 4 000, horloge du nœud remise hors sim, horloge
monotone en sim, battement retiré, battement conditionné à l'état du deadman.
"""
import pytest

import rclpy_factice
from rclpy_factice import nul
from theatre_contrats import topics

MS = 1_000_000
# L'heure système du Pi au moment du test (ns) : très loin du monotone, qui part de 0.
HEURE_SYSTEME = 1_700_000_000_000 * MS


@pytest.fixture(params=["reel", "sim"])
def mode(request):
    return request.param


@pytest.fixture
def banc(monkeypatch, mode):
    b = rclpy_factice.installer(monkeypatch, use_sim_time=(mode == "sim"))
    b.ros_ns = HEURE_SYSTEME if mode == "reel" else 0
    b.module = b.importer("didier_drive.twist_deadman_node")
    return b


@pytest.fixture
def noeud(banc):
    return banc.module.TwistDeadmanNode()


def _avancer(banc, mode, t_ms):
    """Pose l'horloge DES DÉLAIS du mode à t_ms ; l'autre ne bouge pas."""
    if mode == "reel":
        banc.monotone_ns = t_ms * MS
    else:
        banc.ros_ns = t_ms * MS


def _cmd_vel(n):
    return n.publishers["cmd_vel"].messages


def _battements(n):
    return n.publishers["roues/battement"].messages


def _nourrir(n, x=0.3):
    t = rclpy_factice.Twist()
    t.linear.x = x
    n.abonnements["cmd_vel_mux"].rappel(t)
    return t


def _tic(n, banc, mode, t_ms):
    """Le minuteur de 50 ms à t_ms (horloge des délais)."""
    _avancer(banc, mode, t_ms)
    n.timer_callback()


# ---------------------------------------------------------------- noms, types, QoS, minuteurs
def test_contrat_du_noeud(noeud):
    """Noms relatifs, type Twist, profondeur 1 (T307), tic de 50 ms, timeout_ms 400 par défaut."""
    assert noeud.nom == "twist_deadman_node"
    assert noeud.params["timeout_ms"] == 400
    assert set(noeud.abonnements) == {"cmd_vel_mux"}
    abo = noeud.abonnements["cmd_vel_mux"]
    assert abo.type is rclpy_factice.Twist and abo.qos == 1
    assert set(noeud.publishers) == {"cmd_vel", "roues/battement"}
    pub = noeud.publishers["cmd_vel"]
    assert pub.type is rclpy_factice.Twist and pub.qos == 1
    tic = noeud.minuteurs[0]
    assert (tic.periode, tic.rappel) == (0.05, noeud.timer_callback)


def test_hors_sim_le_tic_du_deadman_est_sur_l_horloge_monotone(monkeypatch):
    """T18 : hors sim, le minuteur de 50 ms lui-même est monotone — sur l'heure système, un recul
    le suspendrait (rcl attend l'heure de l'échéance), donc plus aucun nul publié."""
    b = rclpy_factice.installer(monkeypatch, use_sim_time=False)
    n = b.importer("didier_drive.twist_deadman_node").TwistDeadmanNode()
    assert n.minuteurs[0].clock.clock_type == "STEADY_TIME"


def test_en_sim_le_tic_du_deadman_reste_sur_l_horloge_du_noeud(monkeypatch):
    """Comme avant L5-1 : en sim, l'horloge par défaut du minuteur, celle du nœud (temps simulé)."""
    b = rclpy_factice.installer(monkeypatch, use_sim_time=True)
    n = b.importer("didier_drive.twist_deadman_node").TwistDeadmanNode()
    assert n.minuteurs[0].clock is n.get_clock()


@pytest.mark.parametrize("domaine, refuse", [("42", True), ("43", False)])
def test_use_sim_time_refuse_au_demarrage_hors_du_domaine_43(monkeypatch, domaine, refuse):
    """T33 (L5-1b) : use_sim_time sur le vrai robot (42) -> le nœud ne se construit pas ; en 43, si."""
    b = rclpy_factice.installer(monkeypatch, use_sim_time=True)
    monkeypatch.setenv("ROS_DOMAIN_ID", domaine)
    module = b.importer("didier_drive.twist_deadman_node")
    if refuse:
        with pytest.raises(ValueError, match="use_sim_time refusé hors ROS_DOMAIN_ID=43"):
            module.TwistDeadmanNode()
    else:
        assert module.TwistDeadmanNode().horloge is not None


def test_main_refuse_use_sim_time_en_42_sort_en_code_2_sans_rien_publier(monkeypatch):
    """T33 (relecture L5-1b) : main() sur le vrai robot avec use_sim_time -> sortie code 2, et le
    refus tombe AVANT la création du moindre éditeur (ni cmd_vel, ni battement)."""
    b = rclpy_factice.installer(monkeypatch, use_sim_time=True)
    monkeypatch.setenv("ROS_DOMAIN_ID", "42")
    with pytest.raises(SystemExit) as sortie:
        b.importer("didier_drive.twist_deadman_node").main(args=[])
    assert sortie.value.code == 2
    assert [n.publishers for n in b.noeuds] == [{}]


def test_battement_contrat_qos_et_horloge_monotone(noeud):
    pub = noeud.publishers["roues/battement"]
    assert pub.type is rclpy_factice.Empty
    assert (pub.qos.depth, pub.qos.reliability, pub.qos.durability) == (1, "BEST_EFFORT", "VOLATILE")
    assert len(noeud.minuteurs) == 2
    battement = noeud.minuteurs[1]
    assert (battement.periode, battement.rappel) == (0.2, noeud.battement_callback)
    assert battement.clock.clock_type == "STEADY_TIME"


def test_battement_nom_egal_au_contrat(banc):
    assert banc.module.BATTEMENT_TOPIC == topics.ROUES_BATTEMENT == "roues/battement"


# ---------------------------------------------------------------- le deadman, dans les deux modes
def test_un_twist_recu_ressort_identique_dans_le_meme_rappel(noeud, banc, mode):
    _avancer(banc, mode, 1000)
    twist = _nourrir(noeud, 0.2)
    assert _cmd_vel(noeud) == [twist]                       # le MÊME objet, sans copie ni filtre


def test_jamais_nourri_un_nul_a_chaque_tic(noeud, banc, mode):
    for t in (0, 50, 100, 150, 200):
        _tic(noeud, banc, mode, t)
    assert len(_cmd_vel(noeud)) == 5 and all(nul(m) for m in _cmd_vel(noeud))


def test_nourri_a_1000_rien_a_1400_un_nul_a_1401_puis_a_chaque_tic(noeud, banc, mode):
    _avancer(banc, mode, 1000)
    _nourrir(noeud)
    for t in (1050, 1100, 1350, 1400):
        _tic(noeud, banc, mode, t)
    assert len(_cmd_vel(noeud)) == 1                        # le Twist republié seulement
    _tic(noeud, banc, mode, 1401)
    assert len(_cmd_vel(noeud)) == 2 and nul(_cmd_vel(noeud)[1])
    for t in (1450, 1500, 1550, 5000):
        _tic(noeud, banc, mode, t)
    assert len(_cmd_vel(noeud)) == 6 and all(nul(m) for m in _cmd_vel(noeud)[1:])


# ---------------------------------------------------------------- T78 : un Twist non fini ne nourrit pas
NON_FINIS = [(champ, axe, valeur) for champ, axe in
             (("linear", "x"), ("linear", "y"), ("linear", "z"),
              ("angular", "x"), ("angular", "y"), ("angular", "z"))
             for valeur in (float("nan"), float("inf"), float("-inf"))]


@pytest.mark.parametrize("champ, axe, valeur", NON_FINIS)
def test_t78_twist_non_fini_un_nul_tout_de_suite_et_pas_de_rearmement(noeud, banc, mode, champ, axe,
                                                                        valeur):
    """T78 (06/12) : consigne finie à 1000, puis un Twist dont UNE composante est NaN ou infinie à
    1100. Il ne ressort pas : un nul part à sa place dans le même rappel. Et il ne réarme pas :
    le tic de 1401 (401 ms après la dernière consigne FINIE) publie un nul ; nourri à 1100, le
    deadman se serait tu jusqu'à 1500. Avant T78 : republié tel quel, deadman réarmé."""
    _avancer(banc, mode, 1000)
    fini = _nourrir(noeud, 0.3)
    _avancer(banc, mode, 1100)
    casse = rclpy_factice.Twist()
    setattr(getattr(casse, champ), axe, valeur)
    noeud.abonnements["cmd_vel_mux"].rappel(casse)
    assert len(_cmd_vel(noeud)) == 2
    assert _cmd_vel(noeud)[0] is fini and nul(_cmd_vel(noeud)[1])
    _tic(noeud, banc, mode, 1400)
    assert len(_cmd_vel(noeud)) == 2
    _tic(noeud, banc, mode, 1401)
    assert len(_cmd_vel(noeud)) == 3 and nul(_cmd_vel(noeud)[2])


def test_t78_twist_non_fini_journalise_un_avertissement_limite_a_1_s(noeud, banc, mode):
    """T78 (relecture Fable) : le nul de remplacement n'est pas silencieux ; un avertissement,
    limité par le throttle de rclpy à une ligne par seconde. Un Twist fini ne journalise rien."""
    _nourrir(noeud, 0.3)
    assert noeud.journal.lignes == []
    casse = rclpy_factice.Twist()
    casse.linear.x = float("nan")
    noeud.abonnements["cmd_vel_mux"].rappel(casse)
    assert noeud.journal.lignes == [("warning", "cmd_vel_mux : Twist non fini (NaN ou infini), "
                                                "remplacé par un nul sans réarmer (T78)")]
    assert noeud.journal.options == [{"throttle_duration_sec": 1.0}]


def test_t78_twist_fini_sur_les_six_composantes_ressort_identique(noeud, banc, mode):
    """Le contrôle T78 ne refuse pas un Twist fini : six composantes non nulles, finies, très
    grandes ou très petites, ressortent tel quel et nourrissent (jamais nourri, le tic de 1400 publierait un nul)."""
    _avancer(banc, mode, 1000)
    t = rclpy_factice.Twist()
    t.linear.x, t.linear.y, t.linear.z = 1e308, -1e-308, 0.5
    t.angular.x, t.angular.y, t.angular.z = -2.0, 3.0, -1e308
    noeud.abonnements["cmd_vel_mux"].rappel(t)
    assert _cmd_vel(noeud) == [t]
    _tic(noeud, banc, mode, 1400)
    assert _cmd_vel(noeud) == [t]


# ---------------------------------------------------------------- T18 : l'heure système ne compte plus hors sim
def test_hors_sim_un_recul_de_l_heure_n_aveugle_pas_le_deadman(monkeypatch):
    """L'heure système recule d'une heure (NTP) juste après la dernière consigne : le deadman coupe
    quand même au premier tic après 400 ms MONOTONES. Avant L5-1, il restait muet une heure."""
    b = rclpy_factice.installer(monkeypatch, use_sim_time=False)
    n = b.importer("didier_drive.twist_deadman_node").TwistDeadmanNode()
    b.ros_ns, b.monotone_ns = HEURE_SYSTEME, 1000 * MS
    _nourrir(n)
    b.ros_ns = HEURE_SYSTEME - 3_600_000 * MS                # une heure en arrière
    for t in (1100, 1400):
        b.monotone_ns = t * MS
        n.timer_callback()
    assert len(_cmd_vel(n)) == 1
    b.monotone_ns = 1401 * MS
    n.timer_callback()
    assert len(_cmd_vel(n)) == 2 and nul(_cmd_vel(n)[1])


def test_hors_sim_un_saut_de_l_heure_en_avant_ne_coupe_pas_a_tort(monkeypatch):
    b = rclpy_factice.installer(monkeypatch, use_sim_time=False)
    n = b.importer("didier_drive.twist_deadman_node").TwistDeadmanNode()
    b.ros_ns, b.monotone_ns = HEURE_SYSTEME, 1000 * MS
    _nourrir(n)
    b.ros_ns = HEURE_SYSTEME + 3_600_000 * MS                # une heure en avant
    b.monotone_ns = 1300 * MS
    n.timer_callback()
    assert len(_cmd_vel(n)) == 1                            # 300 ms réelles : pas de nul


def test_en_sim_une_pause_de_la_sim_n_est_pas_un_silence(monkeypatch):
    """En sim, comme avant L5-1 : le temps simulé arrêté (pause, RTF bas), le deadman ne compte pas
    le temps réel qui passe."""
    b = rclpy_factice.installer(monkeypatch, use_sim_time=True)
    n = b.importer("didier_drive.twist_deadman_node").TwistDeadmanNode()
    b.ros_ns, b.monotone_ns = 1000 * MS, 0
    _nourrir(n)
    b.monotone_ns = 60_000 * MS                             # une minute réelle, sim figée
    n.timer_callback()
    assert len(_cmd_vel(n)) == 1


# ---------------------------------------------------------------- le battement
def test_un_battement_par_appel_nourri_ou_non_expire_ou_non(noeud, banc, mode):
    noeud.battement_callback()                              # jamais nourri (expiré)
    _avancer(banc, mode, 1000)
    _nourrir(noeud)
    _avancer(banc, mode, 1100)
    noeud.battement_callback()                              # nourri, frais
    _tic(noeud, banc, mode, 2000)
    noeud.battement_callback()                              # expiré
    assert len(_battements(noeud)) == 3 and all(isinstance(m, rclpy_factice.Empty) for m in _battements(noeud))


def test_le_battement_ne_touche_pas_cmd_vel(noeud):
    for _ in range(10):
        noeud.battement_callback()
    assert _cmd_vel(noeud) == [] and len(_battements(noeud)) == 10
