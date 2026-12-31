"""rclpy FACTICE partagé des tests de nœuds (D36, lot L5-1) : un seul, au lieu d'une classe par test.

Avant L5-1, chaque test de nœud réécrivait le sien (8 `_NodeFactice` et un `_FauxNoeud`, revue n°3).
Celui-ci sert la chaîne roues (`twist_deadman`, `wheels_bridge`, `wheels_node`, `corps_sur`) et, depuis
L5-4d, le pont web, le régisseur, le pilote de route et le suiveur de regard. `banc.resume_publie` (posé
AVANT la construction) donne à chaque nœud un journal `publies` [(topic, résumé)] tous topics confondus.

    banc = rclpy_factice.installer(monkeypatch, use_sim_time=False)
    module = banc.importer("didier_drive.twist_deadman_node")
    noeud = module.TwistDeadmanNode()

`installer` remplace dans `sys.modules` rclpy (node, clock, qos, executors), geometry_msgs,
std_msgs, sensor_msgs, nav_msgs, diagnostic_msgs, theatre_interfaces et rosidl_runtime_py ; le module testé
s'importe APRÈS (`banc.importer`, qui l'oublie à la fin du test). Les DEUX horloges sont menées par
le test, en nanosecondes, pour qu'un code qui lit la mauvaise se trahisse :
- `banc.ros_ns` : l'horloge du nœud, `get_clock()` (ROS_TIME : le temps simulé avec use_sim_time,
  l'heure système sinon) ;
- `banc.monotone_ns` : `Clock(clock_type=ClockType.STEADY_TIME)`.
Le paramètre `use_sim_time` est déclaré par chaque nœud, comme le fait rclpy (TimeSource) ;
`banc.parametres` tient les valeurs passées au lancement (`-p nom:=valeur`), qui l'emportent sur
le défaut de `declare_parameter` ; un paramètre déclaré par son seul type (`rclpy.Parameter.Type`,
L5-5c) et pas donné lève à la lecture, comme rclpy. `get_parameter(...).value` et
`.get_parameter_value().<type>_value` sont servis tous deux.
Aucun minuteur ne se déclenche : le test appelle les rappels lui-même, horloges en main.
"""
import importlib
import sys
import types

STEADY_TIME = "STEADY_TIME"
ROS_TIME = "ROS_TIME"
SYSTEM_TIME = "SYSTEM_TIME"


# ---------------------------------------------------------------- messages
class Message:
    """Message générique : les champs passés au constructeur deviennent des attributs."""

    def __init__(self, **champs):
        self.__dict__.update(champs)


def _vecteur():
    return types.SimpleNamespace(x=0.0, y=0.0, z=0.0)


def _entete():
    return types.SimpleNamespace(stamp=types.SimpleNamespace(sec=0, nanosec=0), frame_id="")


class Vector3(Message):
    def __init__(self, x=0.0, y=0.0, z=0.0):
        super().__init__(x=x, y=y, z=z)


class Twist(Message):
    def __init__(self, linear=None, angular=None):
        super().__init__(linear=linear or _vecteur(), angular=angular or _vecteur())


class Odometry(Message):
    pass


class Empty(Message):
    pass


class Bool(Message):
    def __init__(self, data=False):
        super().__init__(data=data)


class Float64(Message):
    def __init__(self, data=0.0):
        super().__init__(data=data)


class PointStamped(Message):
    def __init__(self, header=None, point=None):
        super().__init__(header=header or _entete(), point=point or _vecteur())


class Image(Message):
    pass


class CompressedImage(Message):
    pass


class StringTime(Message):
    def __init__(self, msg="", time=0, anim=False):
        super().__init__(msg=msg, time=time, anim=anim)


class LaserScan(Message):
    def __init__(self, stamp_ns=0, angle_min=0.0, angle_increment=0.0, ranges=()):
        super().__init__(header=_entete(), angle_min=angle_min, angle_increment=angle_increment,
                         ranges=list(ranges))
        self.header.stamp.sec, self.header.stamp.nanosec = divmod(stamp_ns, 1_000_000_000)


class DiagnosticArray(Message):
    def __init__(self):
        super().__init__(header=_entete(), status=[])


class DiagnosticStatus(Message):
    pass


class KeyValue(Message):
    pass


TYPES = {"geometry_msgs/msg/Twist": Twist, "std_msgs/msg/Empty": Empty, "std_msgs/msg/Bool": Bool,
         "sensor_msgs/msg/LaserScan": LaserScan, "theatre_interfaces/msg/StringTime": StringTime,
         "diagnostic_msgs/msg/DiagnosticArray": DiagnosticArray}


def nul(twist) -> bool:
    """Les six composantes d'un Twist à zéro."""
    return (twist.linear.x, twist.linear.y, twist.linear.z,
            twist.angular.x, twist.angular.y, twist.angular.z) == (0.0,) * 6


# ---------------------------------------------------------------- QoS, horloges
class QoSProfile:
    def __init__(self, depth=10, reliability="RELIABLE", durability="VOLATILE"):
        self.depth, self.reliability, self.durability = depth, reliability, durability


class _Instant:
    def __init__(self, ns):
        self.nanoseconds = ns

    def to_msg(self):
        return types.SimpleNamespace(sec=self.nanoseconds // 1_000_000_000,
                                     nanosec=self.nanoseconds % 1_000_000_000)


class Banc:
    """Ce que le test mène et regarde : les deux horloges, les nœuds construits."""

    def __init__(self, monkeypatch, use_sim_time):
        self._monkeypatch = monkeypatch
        self.use_sim_time = use_sim_time
        self.ros_ns = 0
        self.monotone_ns = 0
        self.parametres = {}
        self.resume_publie = None
        self.noeuds = []
        self._importes = []

    def importer(self, nom):
        """(Ré)importe le module du nœud sous ce factice ; il est oublié à la fin du test."""
        self._monkeypatch.delitem(sys.modules, nom, raising=False)
        module = importlib.import_module(nom)
        self._monkeypatch.setitem(sys.modules, nom, module)
        return module


class HorlogeNoeud:
    """`get_clock()` du nœud (ROS_TIME)."""

    clock_type = ROS_TIME

    def __init__(self, banc):
        self._banc = banc

    def now(self):
        return _Instant(self._banc.ros_ns)


def _fabrique_clock(banc):
    class Clock:
        def __init__(self, clock_type=SYSTEM_TIME):
            self.clock_type = clock_type

        def now(self):
            if self.clock_type == STEADY_TIME:
                return _Instant(banc.monotone_ns)
            raise AssertionError(f"horloge {self.clock_type} non prévue par le factice")
    return Clock


# ---------------------------------------------------------------- le nœud
class Publieur:
    def __init__(self, type_, qos, topic=None, noeud=None):
        self.type, self.qos = type_, qos
        self.topic, self._noeud = topic, noeud
        self.messages = []
        self.livres = 0   # nombre de messages déjà renvoyés en écho au nœud par un test

    def get_subscription_count(self):
        return 0   # personne d'abonné : un nœud qui attend un abonné ne le trouve jamais

    def publish(self, msg):
        self.messages.append(msg)
        if self._noeud is not None:       # journal du nœud : tous topics confondus, dans l'ordre
            resume = self._noeud.resume_publie
            self._noeud.publies.append((self.topic, resume(msg) if resume else msg))


class Abonnement:
    def __init__(self, type_, rappel, qos):
        self.type, self.rappel, self.qos = type_, rappel, qos


class Minuteur:
    def __init__(self, periode, rappel, clock):
        self.periode, self.rappel, self.clock = periode, rappel, clock


class Journal:
    """`lignes` : (sévérité, texte) ; `options` : les options de rclpy passées avec chaque ligne
    (throttle_duration_sec…), dans le même ordre."""

    def __init__(self):
        self.lignes = []
        self.options = []

    def __getattr__(self, severite):
        def journaliser(texte, **options):
            self.lignes.append((severite, texte))
            self.options.append(options)
        return journaliser


class TypeParametre(str):
    """Un `rclpy.Parameter.Type` : `declare_parameter(nom, Parameter.Type.STRING)` déclare sans défaut."""


class Parameter:
    class Type:
        BOOL, INTEGER, DOUBLE, STRING = (TypeParametre(t) for t in ("BOOL", "INTEGER", "DOUBLE", "STRING"))


class ParameterUninitializedException(Exception):
    pass


def _valeur_parametre(valeur):
    """`get_parameter_value()` : le champ du type de la valeur est rempli, les autres à leur zéro."""
    champs = {"bool_value": False, "integer_value": 0, "double_value": 0.0, "string_value": ""}
    if isinstance(valeur, bool):
        champs["bool_value"] = valeur
    elif isinstance(valeur, int):
        champs["integer_value"] = valeur
    elif isinstance(valeur, float):
        champs["double_value"] = valeur
    elif isinstance(valeur, str):
        champs["string_value"] = valeur
    return types.SimpleNamespace(**champs)


def _fabrique_node(banc):
    class Node:
        def __init__(self, nom, namespace="/didier"):
            self.nom = nom
            self.params = {"use_sim_time": banc.use_sim_time}
            self.publishers = {}         # topic -> Publieur
            self.abonnements = {}        # topic -> Abonnement
            self.minuteurs = []          # Minuteur, dans l'ordre de création
            self.publies = []            # [(topic, message)] tous topics confondus, dans l'ordre
            self.resume_publie = banc.resume_publie   # posé par le test AVANT la construction : message -> entrée de `publies`
            self.journal = Journal()
            self._factice_horloge = HorlogeNoeud(banc)   # nom à part : un nœud a ses propres attributs
            self._namespace = namespace
            banc.noeuds.append(self)

        def declare_parameter(self, nom, defaut):
            self.params[nom] = banc.parametres.get(nom, defaut)

        def get_parameter(self, nom):
            valeur = self.params[nom]
            if isinstance(valeur, TypeParametre):
                # Déclaré par son type seul et pas donné au lancement : rclpy refuse de le lire.
                raise ParameterUninitializedException(nom)
            return types.SimpleNamespace(value=valeur, get_parameter_value=lambda: _valeur_parametre(valeur))

        def create_publisher(self, type_, topic, qos):
            self.publishers[topic] = Publieur(type_, qos, topic, self)
            return self.publishers[topic]

        def create_subscription(self, type_, topic, rappel, qos):
            self.abonnements[topic] = Abonnement(type_, rappel, qos)
            return self.abonnements[topic]

        def destroy_subscription(self, abonnement):
            self.abonnements = {t: a for t, a in self.abonnements.items() if a is not abonnement}

        def create_guard_condition(self, rappel):
            # `trigger()` compte seulement : le test appelle `rappel()` lui-même, comme le ferait
            # le thread spin, ce qui montre que l'appelant n'a rien touché entre-temps.
            garde = types.SimpleNamespace(rappel=rappel, reveils=0)
            garde.trigger = lambda: setattr(garde, "reveils", garde.reveils + 1)
            return garde

        def create_timer(self, periode, rappel, clock=None):
            self.minuteurs.append(Minuteur(periode, rappel, clock))

        def get_clock(self):
            return self._factice_horloge

        def get_logger(self):
            return self.journal

        def get_namespace(self):
            return self._namespace

        def get_node_names_and_namespaces(self):
            return []    # aucun autre nœud sur le graphe

        def destroy_node(self):
            pass
    return Node


def _module(nom, **attributs):
    module = types.ModuleType(nom)
    module.__dict__.update(attributs)
    return module


class ExternalShutdownException(Exception):
    pass


def installer(monkeypatch, use_sim_time=False) -> Banc:
    banc = Banc(monkeypatch, use_sim_time)
    # Le domaine qui va avec : 43 = sim, 42 = vrai robot (CLAUDE.md) ; use_sim_time hors 43 est
    # refusé au démarrage (T33). Un test qui veut un autre domaine le pose après.
    monkeypatch.setenv("ROS_DOMAIN_ID", "43" if use_sim_time else "42")
    clock_type = types.SimpleNamespace(STEADY_TIME=STEADY_TIME, ROS_TIME=ROS_TIME, SYSTEM_TIME=SYSTEM_TIME)
    politiques = {
        "ReliabilityPolicy": types.SimpleNamespace(BEST_EFFORT="BEST_EFFORT", RELIABLE="RELIABLE"),
        "DurabilityPolicy": types.SimpleNamespace(TRANSIENT_LOCAL="TRANSIENT_LOCAL", VOLATILE="VOLATILE"),
    }
    faux = {
        "rclpy": _module("rclpy", init=lambda args=None: None, ok=lambda: False, shutdown=lambda: None,
                         try_shutdown=lambda: None, spin=lambda node: None, spin_once=lambda node: None,
                         Parameter=Parameter),
        "rclpy.node": _module("rclpy.node", Node=_fabrique_node(banc)),
        "rclpy.clock": _module("rclpy.clock", Clock=_fabrique_clock(banc), ClockType=clock_type),
        "rclpy.qos": _module("rclpy.qos", QoSProfile=QoSProfile, **politiques),
        "rclpy.executors": _module("rclpy.executors", ExternalShutdownException=ExternalShutdownException),
        "geometry_msgs": _module("geometry_msgs"),
        "geometry_msgs.msg": _module("geometry_msgs.msg", Twist=Twist, Vector3=Vector3,
                                       PointStamped=PointStamped),
        "nav_msgs": _module("nav_msgs"),
        "nav_msgs.msg": _module("nav_msgs.msg", Odometry=Odometry),
        "std_msgs": _module("std_msgs"),
        "std_msgs.msg": _module("std_msgs.msg", Empty=Empty, Bool=Bool, Float64=Float64),
        "sensor_msgs": _module("sensor_msgs"),
        "sensor_msgs.msg": _module("sensor_msgs.msg", LaserScan=LaserScan, Image=Image,
                                      CompressedImage=CompressedImage),
        "diagnostic_msgs": _module("diagnostic_msgs"),
        "diagnostic_msgs.msg": _module("diagnostic_msgs.msg", DiagnosticArray=DiagnosticArray,
                                       DiagnosticStatus=DiagnosticStatus, KeyValue=KeyValue),
        "theatre_interfaces": _module("theatre_interfaces"),
        "theatre_interfaces.msg": _module("theatre_interfaces.msg", StringTime=StringTime),
        "rosidl_runtime_py": _module("rosidl_runtime_py"),
        "rosidl_runtime_py.utilities": _module("rosidl_runtime_py.utilities", get_message=TYPES.__getitem__),
    }
    for nom, module in faux.items():
        monkeypatch.setitem(sys.modules, nom, module)
    return banc
