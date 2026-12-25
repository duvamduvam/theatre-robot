"""Nœud mince `audio_node` (didier_core.nodes.audio_node) sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36) ; AudioManager est remplacé par un enregistreur (sa logique a
ses propres tests), le décodage `payload.decode` est le VRAI.

L5-5a (D13) : le nœud n'hérite plus de SubscriberNode ; topic `audio` relatif, StringTime, profondeur
10, minuteur de 0,05 s, nom `audio_node`, rappels branchés. Valeurs EN DUR.

Mutations contrôlées : topic changé, profondeur changée, minuteur non branché, `process` retiré,
exception du minuteur non attrapée, `update` appelé sur un message indécodable.
"""
import sys
import types

import pytest

import rclpy_factice


class Enregistreur:
    def __init__(self, *args):
        self.args = args
        self.updates, self.process_appels, self.leve, self.arrets = [], 0, None, 0

    def update(self, msg):
        self.updates.append(msg)

    def process(self):
        self.process_appels += 1
        if self.leve:
            raise self.leve

    def stop_sound(self):
        self.arrets += 1


@pytest.fixture
def module(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    # simpleaudio (lecture réelle, absent de l'hôte et de la CI) : AudioManager l'importe à travers
    # SoundObject ; ce test ne lit aucun son, il remplace de toute façon AudioManager.
    monkeypatch.setitem(sys.modules, "dadou_utils_ros.audios.sound_object",
                        types.SimpleNamespace(SoundObject=object))
    m = banc.importer("didier_core.nodes.audio_node")
    monkeypatch.setattr(m.logging.config, "dictConfig", lambda conf: None)    # aucun fichier de journal
    monkeypatch.setattr(m, "RobotJsonManager", lambda config: "json-manager")
    monkeypatch.setattr(m, "AudioManager", Enregistreur)
    m.banc = banc
    return m


def test_main_construit_le_seul_noeud_audio(module):
    module.main()
    assert [type(n).__name__ for n in module.banc.noeuds] == ["AudioNode"]
    assert module.banc.noeuds[0].nom == "audio_node"
    assert module.banc.noeuds[0].audio.arrets == 1      # en sortant : aucun lecteur orphelin


def test_audio_manager_recoit_la_config_et_le_gestionnaire_json(module):
    noeud = module.AudioNode()
    assert noeud.audio.args == (module.config, "json-manager")


def test_abonnement_relatif_audio_stringtime_profondeur_10(module):
    noeud = module.AudioNode()
    assert set(noeud.abonnements) == {"audio"} and noeud.publishers == {}
    abo = noeud.abonnements["audio"]
    assert abo.type is rclpy_factice.StringTime and abo.qos == 10
    assert abo.rappel == noeud.listener_callback


def test_minuteur_de_50_ms_sur_l_horloge_du_noeud(module):
    noeud = module.AudioNode()
    assert len(noeud.minuteurs) == 1
    assert noeud.minuteurs[0].periode == 0.05 and noeud.minuteurs[0].clock is None
    assert noeud.minuteurs[0].rappel == noeud.timer_callback


def test_message_decode_et_transmis_a_update(module):
    noeud = module.AudioNode()
    noeud.abonnements["audio"].rappel(rclpy_factice.StringTime(msg='"bonjour"', time=1500, anim=True))
    assert noeud.audio.updates == [{"audio": "bonjour", "animation": True, "duration": 1500}]


def test_message_sans_duree(module):
    noeud = module.AudioNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg='{"k": 2}', time=0, anim=False))
    assert noeud.audio.updates == [{"audio": {"k": 2}, "animation": False}]


def test_message_indecodable_ignore(module):
    noeud = module.AudioNode()
    noeud.listener_callback(rclpy_factice.StringTime(msg="pas du json {", time=0, anim=False))
    assert noeud.audio.updates == []


def test_le_minuteur_appelle_process(module):
    noeud = module.AudioNode()
    noeud.timer_callback()
    noeud.timer_callback()
    assert noeud.audio.process_appels == 2


def test_une_exception_de_process_est_journalisee_pas_propagee(module, caplog):
    noeud = module.AudioNode()
    noeud.audio.leve = RuntimeError("boum")
    noeud.timer_callback()
    assert any("boum" in r.getMessage() for r in caplog.records)
