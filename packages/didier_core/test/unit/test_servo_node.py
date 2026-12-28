"""Nœud `servo_node` (didier_core.nodes.servo_node) sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36). Servo (PCA9685 en I2C) est remplacé par un enregistreur :
aucun bus n'est touché, et sa logique a ses propres tests (test_servo_ramp.py,
test_servo_random_mode.py). Le décodage `payload.decode` est le VRAI.

L5-5c (D13) : la forme du message d'action passe par `message_action`. ANIMATION et DURATION y
alimentent le deadman servo (`Servo.update`, échéance d'arrêt de secours) : leur présence est
gravée ici, au nœud, en plus du module pur. Nom `servo_node`, quatre paramètres déclarés par leur
type, topic = paramètre NAME, StringTime, profondeur 10, minuteur de 0,05 s. Valeurs EN DUR.

Mutations contrôlées : DURATION ou ANIMATION perdues au nœud, topic, profondeur, période, nom,
type d'un paramètre, arguments de Servo, `process` retiré, exception du minuteur non attrapée,
`update` appelé sur un message indécodable.
"""
import pytest

import rclpy_factice


class Enregistreur:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.updates, self.process_appels, self.leve, self.figes = [], 0, None, 0

    def update(self, msg):
        self.updates.append(msg)

    def figer(self):
        self.figes += 1

    def process(self):
        self.process_appels += 1
        if self.leve:
            raise self.leve


@pytest.fixture
def module(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    # Ce que le launch passe au nœud du cou (didier_bringup/launch/robot_app.launch.py).
    banc.parametres.update({"name": "neck", "head pwm nb": 3, "default_pos": 50, "max_pos": 180})
    m = banc.importer("didier_core.nodes.servo_node")
    monkeypatch.setattr(m.logging.config, "dictConfig", lambda conf: None)    # aucun fichier de journal
    monkeypatch.setattr(m, "Servo", Enregistreur)
    m.banc = banc
    return m


def test_main_construit_le_seul_noeud_servo(module):
    module.main()
    assert [type(n).__name__ for n in module.banc.noeuds] == ["ServosNode"]
    assert module.banc.noeuds[0].nom == "servo_node"


def test_quatre_parametres_declares_par_leur_type(module, monkeypatch):
    appels = []
    declarer = module.Node.declare_parameter
    monkeypatch.setattr(module.Node, "declare_parameter",
                        lambda self, nom, defaut: (appels.append((nom, defaut)), declarer(self, nom, defaut)))
    module.ServosNode()
    assert appels == [("name", "STRING"), ("head pwm nb", "INTEGER"), ("default_pos", "INTEGER"),
                      ("max_pos", "INTEGER")]


def test_servo_construit_avec_les_parametres_et_la_config(module):
    noeud = module.ServosNode()
    # i2c_enabled et pwm_channels_enabled : posés à True en dur par robot_config.py.
    assert noeud.servo.kwargs == {"servo_type": "neck", "pwm_channel_nb": 3, "default_pos": 50, "servo_max": 180,
                                  "i2c_enabled": True, "pwm_channels_enabled": True}


def test_abonnement_au_topic_du_servo_stringtime_profondeur_10(module):
    module.banc.parametres["name"] = "left_eye"
    noeud = module.ServosNode()
    assert set(noeud.abonnements) == {"left_eye", "e_stop"} and noeud.publishers == {}
    abo = noeud.abonnements["left_eye"]
    assert abo.type is rclpy_factice.StringTime and abo.qos == 10
    assert abo.rappel == noeud.listener_callback


def test_e_stop_bool_fiable_volatile_profondeur_10(module):
    """T177 : même nom relatif et même QoS que l'abonnement du corps sûr."""
    abo = module.ServosNode().abonnements["e_stop"]
    assert abo.type is rclpy_factice.Bool
    assert (abo.qos.depth, abo.qos.reliability, abo.qos.durability) == (10, "RELIABLE", "VOLATILE")


def test_e_stop_fige_et_ignore_les_ordres_jusqu_a_la_levee(module):
    noeud = module.ServosNode()
    ordre = noeud.abonnements["neck"].rappel
    noeud.abonnements["e_stop"].rappel(rclpy_factice.Bool(data=False))
    assert noeud.servo.figes == 0
    noeud.abonnements["e_stop"].rappel(rclpy_factice.Bool(data=True))
    assert noeud.servo.figes == 1
    for texte in ("45", '"stop"', '{"default": 20}'):
        ordre(rclpy_factice.StringTime(msg=texte))
    assert noeud.servo.updates == []
    noeud.abonnements["e_stop"].rappel(rclpy_factice.Bool(data=False))
    assert noeud.servo.updates == [] and noeud.servo.figes == 1
    ordre(rclpy_factice.StringTime(msg="46"))
    assert noeud.servo.updates == [{"neck": 46, "animation": False}]


def test_minuteur_de_50_ms_sur_l_horloge_du_noeud(module):
    noeud = module.ServosNode()
    assert len(noeud.minuteurs) == 1
    assert noeud.minuteurs[0].periode == 0.05 and noeud.minuteurs[0].clock is None
    assert noeud.minuteurs[0].rappel == noeud.timer_callback


def test_keyframe_d_animation_arme_le_deadman(module):
    """anim=True et le temps restant : les deux clés qui arment l'échéance d'arrêt de Servo.update."""
    noeud = module.ServosNode()
    noeud.abonnements["neck"].rappel(rclpy_factice.StringTime(msg="45", time=1500, anim=True))
    assert noeud.servo.updates == [{"neck": 45, "animation": True, "duration": 1500}]


def test_message_sans_duree_ni_animation(module):
    noeud = module.ServosNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg='{"pos": 30}', time=0, anim=False))
    assert noeud.servo.updates == [{"neck": {"pos": 30}, "animation": False}]


def test_duree_negative_transmise_telle_quelle(module):
    noeud = module.ServosNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg="12", time=-200, anim=False))
    assert noeud.servo.updates == [{"neck": 12, "animation": False, "duration": -200}]


def test_message_indecodable_ignore(module):
    noeud = module.ServosNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg="pas du json {", time=1500, anim=True))
    assert noeud.servo.updates == []


def test_le_minuteur_appelle_process(module):
    noeud = module.ServosNode()
    noeud.timer_callback()
    noeud.timer_callback()
    assert noeud.servo.process_appels == 2


def test_une_exception_de_process_est_journalisee_pas_propagee(module, caplog):
    noeud = module.ServosNode()
    noeud.servo.leve = RuntimeError("boum")
    noeud.timer_callback()
    assert any("boum" in r.getMessage() for r in caplog.records)
