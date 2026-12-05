"""Nœud mince `system_node` (didier_core.nodes.system_node) sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36). Status (boutons d'extinction/redémarrage, LED de statut,
mesures) n'est PAS importé : digitalio et psutil sont absents de l'hôte et aucune broche ne doit
bouger en test ; un enregistreur prend sa place (la logique des broches n'a pas été touchée par
L5-5a et n'est pas testée ici). Le décodage `payload.decode` est le VRAI.

L5-5a (D13) : le nœud n'hérite plus de SubscriberNode ; topic `system` relatif, StringTime,
profondeur 10, minuteur de 0,05 s, nom `system_node`, rappels branchés. Valeurs EN DUR.

Mutations contrôlées : topic changé, profondeur changée, minuteur non branché, `process` retiré,
exception du minuteur non attrapée, `update` appelé sur un message indécodable, Status construit
sans la configuration.
"""
import sys
import types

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
    monkeypatch.setitem(sys.modules, "dadou_utils_ros.utils.status", types.SimpleNamespace(Status=Enregistreur))
    m = banc.importer("didier_core.nodes.system_node")
    monkeypatch.setattr(m.logging.config, "dictConfig", lambda conf: None)    # aucun fichier de journal
    m.banc = banc
    return m


def test_main_construit_le_seul_noeud_system(module):
    module.main()
    assert [type(n).__name__ for n in module.banc.noeuds] == ["SystemNode"]
    assert module.banc.noeuds[0].nom == "system_node"


def test_status_recoit_la_configuration(module):
    noeud = module.SystemNode()
    assert noeud.system.args == (module.config,)


def test_abonnement_relatif_system_stringtime_profondeur_10(module):
    noeud = module.SystemNode()
    assert set(noeud.abonnements) == {"system"} and noeud.publishers == {}
    abo = noeud.abonnements["system"]
    assert abo.type is rclpy_factice.StringTime and abo.qos == 10
    assert abo.rappel == noeud.listener_callback


def test_minuteur_de_50_ms_sur_l_horloge_du_noeud(module):
    noeud = module.SystemNode()
    assert len(noeud.minuteurs) == 1
    assert noeud.minuteurs[0].periode == 0.05 and noeud.minuteurs[0].clock is None
    assert noeud.minuteurs[0].rappel == noeud.timer_callback


def test_message_decode_et_transmis_a_update(module):
    noeud = module.SystemNode()
    noeud.abonnements["system"].rappel(rclpy_factice.StringTime(msg='"etat"', time=1500, anim=True))
    assert noeud.system.updates == [{"system": "etat", "animation": True, "duration": 1500}]


def test_message_sans_duree(module):
    noeud = module.SystemNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg='{"k": 2}', time=0, anim=False))
    assert noeud.system.updates == [{"system": {"k": 2}, "animation": False}]


def test_message_indecodable_ignore(module):
    noeud = module.SystemNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg="pas du json {", time=0, anim=False))
    assert noeud.system.updates == []


def test_le_minuteur_appelle_process(module):
    noeud = module.SystemNode()
    noeud.timer_callback()
    noeud.timer_callback()
    assert noeud.system.process_appels == 2


def test_une_exception_de_process_est_journalisee_pas_propagee(module, caplog):
    noeud = module.SystemNode()
    noeud.system.leve = RuntimeError("boum")
    noeud.timer_callback()
    assert any("boum" in r.getMessage() for r in caplog.records)
