"""ros.py : l'éditeur et les abonnements vers le robot, avec un faux rclpy (aucun ROS sur l'hôte)."""
import sys
import types

import pytest

from telecommande_core import contrat, ros


class Profil:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Message:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __eq__(self, autre):
        return type(self) is type(autre) and self.__dict__ == autre.__dict__


class StringTime(Message):
    pass


class Empty(Message):
    pass


class Vecteur(Message):
    def __init__(self):
        super().__init__(x=0.0, y=0.0, z=0.0)


class Twist(Message):
    def __init__(self):
        super().__init__(linear=Vecteur(), angular=Vecteur())


class Noeud:
    def __init__(self):
        self.publieurs, self.abonnements = {}, []

    def create_publisher(self, type_, topic, profil):
        p = types.SimpleNamespace(type=type_, profil=profil, envoyes=[])
        p.publish = p.envoyes.append
        self.publieurs[topic] = p
        return p

    def create_subscription(self, type_, topic, rappel, profil):
        self.abonnements.append((type_, topic, rappel, profil))


@pytest.fixture
def faux_ros(monkeypatch):
    qos = types.ModuleType("rclpy.qos")
    qos.QoSProfile = lambda **kw: Profil(**kw)
    qos.ReliabilityPolicy = types.SimpleNamespace(BEST_EFFORT="best_effort")
    qos.DurabilityPolicy = types.SimpleNamespace(TRANSIENT_LOCAL="transient_local")
    rclpy = types.ModuleType("rclpy")
    rclpy.qos = qos
    std = types.ModuleType("std_msgs.msg")
    std.Empty = Empty
    msgs = types.ModuleType("theatre_interfaces.msg")
    msgs.StringTime = StringTime
    geo = types.ModuleType("geometry_msgs.msg")
    geo.Twist = Twist
    for nom, module in (("rclpy", rclpy), ("rclpy.qos", qos), ("std_msgs", types.ModuleType("std_msgs")),
                        ("std_msgs.msg", std), ("theatre_interfaces", types.ModuleType("theatre_interfaces")),
                        ("theatre_interfaces.msg", msgs), ("geometry_msgs", types.ModuleType("geometry_msgs")),
                        ("geometry_msgs.msg", geo)):
        monkeypatch.setitem(sys.modules, nom, module)


def test_editeur_un_publieur_par_topic_et_les_qos(faux_ros):
    noeud = Noeud()
    ros.editeur(noeud)
    assert sorted(noeud.publieurs) == sorted(contrat.PUBLIES)
    for topic in contrat.PUBLIES[:4]:
        assert noeud.publieurs[topic].type is StringTime and noeud.publieurs[topic].profil.depth == 10
    assert "superviseur/battement" not in noeud.publieurs                  # D23 (30/11)
    roues = noeud.publieurs["cmd_vel_remote"]
    assert roues.type is Twist and roues.profil.depth == 10 and not hasattr(roues.profil, "reliability")


def test_publier_le_codec_stringtime_avec_la_duree(faux_ros):
    noeud = Noeud()
    publier = ros.editeur(noeud)
    publier("audio", "didier20/long.mp3", 5000)
    publier("animation", "move-speak", 5000)
    publier("animation", False)
    publier("audio", "stop")
    publier("jeu/console", {"cmd": "go"})
    publier("rehearsal/cmd", "start")
    publier("designate", "on")
    envoyes = {t: p.envoyes for t, p in noeud.publieurs.items()}
    assert envoyes["audio"] == [StringTime(msg='"didier20/long.mp3"', time=5000, anim=False),
                                StringTime(msg='"stop"', time=0, anim=False)]
    assert envoyes["animation"] == [StringTime(msg='"move-speak"', time=5000, anim=False),
                                    StringTime(msg="false", time=0, anim=False)]
    assert envoyes["jeu/console"] == [StringTime(msg='{"cmd": "go"}', time=0, anim=False)]
    assert envoyes["rehearsal/cmd"] == [StringTime(msg='"start"', time=0, anim=False)]
    assert envoyes["designate"] == [StringTime(msg='"on"', time=0, anim=False)]


def test_publier_un_twist_lineaire_x_angulaire_z(faux_ros):
    noeud = Noeud()
    publier = ros.editeur(noeud)
    publier("cmd_vel_remote", (0.15, -0.3))
    publier("cmd_vel_remote", (0, 0))
    (a, b) = noeud.publieurs["cmd_vel_remote"].envoyes
    assert (a.linear.x, a.linear.y, a.linear.z, a.angular.x, a.angular.y, a.angular.z) == (0.15, 0.0, 0.0, 0.0, 0.0, -0.3)
    assert (b.linear.x, b.angular.z) == (0.0, 0.0) and type(b.linear.x) is float


def test_lire_abonne_en_latche_et_rend_le_texte_et_l_heure(faux_ros):
    noeud, recus = Noeud(), []
    ros.lire(noeud, {"corps/etat": lambda texte, t: recus.append(("corps", texte, t)),
                     "catalogue": lambda texte, t: recus.append(("cat", texte, t))}, lambda: 4242)
    assert [(a[0], a[1]) for a in noeud.abonnements] == [(StringTime, "corps/etat"), (StringTime, "catalogue")]
    assert all(a[3].depth == 1 and a[3].durability == "transient_local" for a in noeud.abonnements)
    noeud.abonnements[0][2](StringTime(msg="{}", time=0, anim=False))
    noeud.abonnements[1][2](StringTime(msg="[1]", time=0, anim=False))
    assert recus == [("corps", "{}", 4242), ("cat", "[1]", 4242)]


def test_ecouter_battement_empty_best_effort_profondeur_1_et_l_heure(faux_ros):
    """L4d-1a (décision 26) : `roues/battement`, la QoS de son éditeur (twist_deadman)."""
    noeud, recus = Noeud(), []
    ros.ecouter_battement(noeud, recus.append, lambda: 777)
    ((type_, topic, rappel, profil),) = noeud.abonnements
    assert (type_, topic) == (Empty, "roues/battement")
    assert (profil.depth, profil.reliability) == (1, "best_effort") and not hasattr(profil, "durability")
    rappel(Empty())
    assert recus == [777]
    assert noeud.publieurs == {}                                           # rien ne part (D23)
