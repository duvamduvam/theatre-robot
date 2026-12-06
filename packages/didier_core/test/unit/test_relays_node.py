"""Nœud mince `relays_node` (didier_core.nodes.relays_node) sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36). RelaysManager (carte PCF8574 en I2C, repli « relais
désactivés ») est remplacé par un enregistreur : aucune broche ni aucun bus I2C n'est touché, et sa
logique a ses propres tests (test_isolation_demarrage.py). Le décodage `payload.decode` est le VRAI.

L5-5b (D13) : le nœud n'hérite plus de SubscriberNode ; topic `relay` relatif, StringTime,
profondeur 10, minuteur de 0,05 s, nom `relay_node`, rappels branchés. Valeurs EN DUR.

Mutations contrôlées : topic changé, profondeur changée, minuteur changé ou non branché, `process`
retiré, exception du minuteur non attrapée, `update` appelé sur un message indécodable,
RelaysManager construit sans le gestionnaire JSON.
"""
import pytest

import rclpy_factice


class Enregistreur:
    def __init__(self, *args):
        self.args = args
        self.updates, self.process_appels, self.leve = [], 0, None

    def update(self, msg):
        self.updates.append(msg)

    def process(self):
        self.process_appels += 1
        if self.leve:
            raise self.leve


@pytest.fixture
def module(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    m = banc.importer("didier_core.nodes.relays_node")
    monkeypatch.setattr(m.logging.config, "dictConfig", lambda conf: None)    # aucun fichier de journal
    monkeypatch.setattr(m, "RobotJsonManager", lambda config: "json-manager")
    monkeypatch.setattr(m, "RelaysManager", Enregistreur)
    m.banc = banc
    return m


def test_main_construit_le_seul_noeud_relais(module):
    module.main()
    assert [type(n).__name__ for n in module.banc.noeuds] == ["RelaysNode"]
    assert module.banc.noeuds[0].nom == "relay_node"


def test_relays_manager_recoit_la_config_et_le_gestionnaire_json(module):
    noeud = module.RelaysNode()
    assert noeud.relays.args == (module.config, "json-manager")


def test_abonnement_relatif_relay_stringtime_profondeur_10(module):
    noeud = module.RelaysNode()
    assert set(noeud.abonnements) == {"relay"} and noeud.publishers == {}
    abo = noeud.abonnements["relay"]
    assert abo.type is rclpy_factice.StringTime and abo.qos == 10
    assert abo.rappel == noeud.listener_callback


def test_minuteur_de_50_ms_sur_l_horloge_du_noeud(module):
    noeud = module.RelaysNode()
    assert len(noeud.minuteurs) == 1
    assert noeud.minuteurs[0].periode == 0.05 and noeud.minuteurs[0].clock is None
    assert noeud.minuteurs[0].rappel == noeud.timer_callback


def test_message_decode_et_transmis_a_update(module):
    noeud = module.RelaysNode()
    noeud.abonnements["relay"].rappel(rclpy_factice.StringTime(msg='"klaxon"', time=1500, anim=True))
    assert noeud.relays.updates == [{"relay": "klaxon", "animation": True, "duration": 1500}]


def test_message_sans_duree(module):
    noeud = module.RelaysNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg='{"name": "effect_on"}', time=0, anim=False))
    assert noeud.relays.updates == [{"relay": {"name": "effect_on"}, "animation": False}]


def test_message_indecodable_ignore(module):
    noeud = module.RelaysNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg="pas du json {", time=0, anim=False))
    assert noeud.relays.updates == []


def test_le_minuteur_appelle_process(module):
    noeud = module.RelaysNode()
    noeud.timer_callback()
    noeud.timer_callback()
    assert noeud.relays.process_appels == 2


def test_une_exception_de_process_est_journalisee_pas_propagee(module, caplog):
    noeud = module.RelaysNode()
    noeud.relays.leve = RuntimeError("boum")
    noeud.timer_callback()
    assert any("boum" in r.getMessage() for r in caplog.records)
