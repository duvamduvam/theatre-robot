"""Nœud `twist_deadman` (didier_drive.twist_deadman_node) avec rclpy FACTICE — lot L4d-1a, D18
(spec L4 décision 30). Même procédé que test_director_node.py : rclpy, geometry_msgs et std_msgs
remplacés dans sys.modules ; la classe pure TwistDeadman est la VRAIE.

Ces tests gravent le comportement d'avant L4d-1a (les deux rappels n'ont pas changé d'un caractère)
plus le battement `roues/battement`. Valeurs écrites EN DUR, jamais recalculées avec le code testé.
Le factice ne déclenche aucun minuteur : le test appelle les rappels lui-même, horloge en main.

Mutations contrôlées (chacune rougit au moins un test, voir le rapport du lot) : republication
retirée, nul publié une seule fois, 400 changé en 4 000, horloge murale à la place de celle du
nœud, battement retiré, battement conditionné à l'état du deadman.
"""
import importlib
import sys
import types

import pytest

from theatre_contrats import topics


class _Publieur:
    def __init__(self):
        self.messages = []

    def publish(self, msg):
        self.messages.append(msg)


class _Twist:
    def __init__(self):
        self.linear = types.SimpleNamespace(x=0.0, y=0.0, z=0.0)
        self.angular = types.SimpleNamespace(x=0.0, y=0.0, z=0.0)


class _Empty:
    pass


class _QoS:
    def __init__(self, depth=10, reliability="RELIABLE", durability="VOLATILE"):
        self.depth, self.reliability, self.durability = depth, reliability, durability


class _Clock:
    def __init__(self, clock_type=None):
        self.clock_type = clock_type


class _HorlogeNoeud:
    """get_clock() du nœud : piloté par le test, en ms."""

    def __init__(self):
        self.ms = 0

    def now(self):
        return types.SimpleNamespace(nanoseconds=self.ms * 1_000_000)


class _NodeFactice:
    def __init__(self, nom):
        self.nom = nom
        self.params = {}
        self.publishers = {}         # topic -> (type, qos, publieur)
        self.abonnements = {}        # topic -> (type, callback, qos)
        self.minuteurs = []          # (période s, callback, clock)
        self.horloge = _HorlogeNoeud()

    def declare_parameter(self, nom, defaut):
        self.params[nom] = defaut

    def get_parameter(self, nom):
        return types.SimpleNamespace(value=self.params[nom])

    def create_publisher(self, type_, topic, qos):
        self.publishers[topic] = (type_, qos, _Publieur())
        return self.publishers[topic][2]

    def create_subscription(self, type_, topic, callback, qos):
        self.abonnements[topic] = (type_, callback, qos)

    def create_timer(self, periode, callback, clock=None):
        self.minuteurs.append((periode, callback, clock))

    def get_clock(self):
        return self.horloge


def _module(nom, **attributs):
    module = types.ModuleType(nom)
    module.__dict__.update(attributs)
    return module


@pytest.fixture
def noeud(monkeypatch):
    faux = {
        "rclpy": _module("rclpy"),
        "rclpy.node": _module("rclpy.node", Node=_NodeFactice),
        "rclpy.clock": _module("rclpy.clock", Clock=_Clock,
                               ClockType=types.SimpleNamespace(STEADY_TIME="STEADY_TIME",
                                                               ROS_TIME="ROS_TIME", SYSTEM_TIME="SYSTEM_TIME")),
        "rclpy.qos": _module("rclpy.qos", QoSProfile=_QoS,
                             ReliabilityPolicy=types.SimpleNamespace(BEST_EFFORT="BEST_EFFORT", RELIABLE="RELIABLE")),
        "geometry_msgs": _module("geometry_msgs"),
        "geometry_msgs.msg": _module("geometry_msgs.msg", Twist=_Twist),
        "std_msgs": _module("std_msgs"),
        "std_msgs.msg": _module("std_msgs.msg", Empty=_Empty),
    }
    for nom, module in faux.items():
        monkeypatch.setitem(sys.modules, nom, module)
    monkeypatch.delitem(sys.modules, "didier_drive.twist_deadman_node", raising=False)
    module = importlib.import_module("didier_drive.twist_deadman_node")
    # L'heure du système part très loin de celle du nœud : un code qui la lirait se trahit.
    monkeypatch.setattr(module, "time", types.SimpleNamespace(time=lambda: 1.7e9, monotonic=lambda: 5e5,
                                                              time_ns=lambda: 1.7e18, monotonic_ns=lambda: 5e14),
                        raising=False)
    n = module.TwistDeadmanNode()
    yield n
    sys.modules.pop("didier_drive.twist_deadman_node", None)


def _cmd_vel(n):
    return n.publishers["cmd_vel"][2].messages


def _battements(n):
    return n.publishers["roues/battement"][2].messages


def _tic(n, t_ms):
    """Le minuteur de 50 ms (horloge du nœud) à t_ms."""
    n.horloge.ms = t_ms
    n.timer_callback()


def _twist(x, z):
    t = _Twist()
    t.linear.x, t.angular.z = x, z
    return t


def _nul(t):
    return (t.linear.x, t.linear.y, t.linear.z, t.angular.x, t.angular.y, t.angular.z) == (0.0,) * 6


# ---------------------------------------------------------------- noms, types, QoS, minuteurs
def test_contrat_du_noeud(noeud):
    """Noms relatifs, type Twist, profondeur 10, tic de 50 ms, timeout_ms 400 par défaut."""
    assert noeud.nom == "twist_deadman_node"
    assert noeud.params == {"timeout_ms": 400}
    assert set(noeud.abonnements) == {"cmd_vel_mux"}
    type_, _cb, qos = noeud.abonnements["cmd_vel_mux"]
    assert type_ is _Twist and qos == 10
    assert set(noeud.publishers) == {"cmd_vel", "roues/battement"}
    type_, qos, _ = noeud.publishers["cmd_vel"]
    assert type_ is _Twist and qos == 10
    # Le deadman : tic de 50 ms, horloge par défaut (celle du nœud, use_sim_time).
    assert noeud.minuteurs[0][:2] == (0.05, noeud.timer_callback) and noeud.minuteurs[0][2] is None


def test_battement_contrat_qos_et_horloge_monotone(noeud):
    type_, qos, _ = noeud.publishers["roues/battement"]
    assert type_ is _Empty
    assert (qos.depth, qos.reliability, qos.durability) == (1, "BEST_EFFORT", "VOLATILE")
    assert len(noeud.minuteurs) == 2
    periode, cb, clock = noeud.minuteurs[1]
    assert (periode, cb) == (0.2, noeud.battement_callback)
    assert isinstance(clock, _Clock) and clock.clock_type == "STEADY_TIME"


def test_battement_nom_egal_au_contrat():
    import didier_drive  # noqa: F401  (le module du nœud importe rclpy : on lit sa source)
    import pathlib
    src = (pathlib.Path(didier_drive.__file__).parent / "twist_deadman_node.py").read_text(encoding="utf-8")
    assert 'BATTEMENT_TOPIC = "roues/battement"' in src
    assert topics.ROUES_BATTEMENT == "roues/battement"


# ---------------------------------------------------------------- le deadman (inchangé)
def test_un_twist_recu_ressort_identique_dans_le_meme_rappel(noeud):
    _cb = noeud.abonnements["cmd_vel_mux"][1]
    noeud.horloge.ms = 1000
    twist = _twist(0.2, -0.5)
    _cb(twist)
    assert _cmd_vel(noeud) == [twist]                       # le MÊME objet, sans copie ni filtre


def test_jamais_nourri_un_nul_a_chaque_tic(noeud):
    for t in (0, 50, 100, 150, 200):
        _tic(noeud, t)
    assert len(_cmd_vel(noeud)) == 5 and all(_nul(m) for m in _cmd_vel(noeud))


def test_nourri_a_1000_rien_a_1400_un_nul_a_1401_puis_a_chaque_tic(noeud):
    noeud.horloge.ms = 1000
    noeud.abonnements["cmd_vel_mux"][1](_twist(0.3, 0.0))
    for t in (1050, 1100, 1350, 1400):
        _tic(noeud, t)
    assert len(_cmd_vel(noeud)) == 1                        # le Twist republié seulement
    _tic(noeud, 1401)
    assert len(_cmd_vel(noeud)) == 2 and _nul(_cmd_vel(noeud)[1])
    for t in (1450, 1500, 1550, 5000):
        _tic(noeud, t)
    assert len(_cmd_vel(noeud)) == 6 and all(_nul(m) for m in _cmd_vel(noeud)[1:])


def test_l_horloge_est_celle_du_noeud(noeud):
    """L'heure du système est figée (fixture) : seul get_clock avance, et le deadman le suit."""
    noeud.horloge.ms = 10_000_000
    noeud.abonnements["cmd_vel_mux"][1](_twist(0.3, 0.0))
    _tic(noeud, 10_000_400)
    assert len(_cmd_vel(noeud)) == 1
    _tic(noeud, 10_000_401)
    assert len(_cmd_vel(noeud)) == 2


# ---------------------------------------------------------------- le battement
def test_un_battement_par_appel_nourri_ou_non_expire_ou_non(noeud):
    noeud.battement_callback()                              # jamais nourri (expiré)
    noeud.horloge.ms = 1000
    noeud.abonnements["cmd_vel_mux"][1](_twist(0.3, 0.0))
    noeud.horloge.ms = 1100
    noeud.battement_callback()                              # nourri, frais
    _tic(noeud, 2000)
    noeud.battement_callback()                              # expiré
    assert len(_battements(noeud)) == 3 and all(isinstance(m, _Empty) for m in _battements(noeud))


def test_le_battement_ne_touche_pas_cmd_vel(noeud):
    for _ in range(10):
        noeud.battement_callback()
    assert _cmd_vel(noeud) == [] and len(_battements(noeud)) == 10
