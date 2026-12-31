"""Un « stop » tapé part dès sa réception (T231), sans attendre la fin de la réplique.

Il arrête des roues : les publications attendues sont GRAVÉES. Même banc que test_suivi : la source des
callbacks de chat_node, exécutée sur le vrai moteur.
"""
import threading
import time
import types

import pytest

from didier_vision.ai import outils

from .test_chat_node import CHAT_NODE_SOURCE, _calls_in_method
from .test_conversation import GUARD_DELTAS, GuardStt, Reponses, _tags, _wait_until
from .test_suivi import ARRET, DEPART, Banc, timeline  # noqa: F401 (fixture)

STOP = [("rehearsal/chat_move", {"cmd": "stop", "origine": "david"})]
GO = [("rehearsal/chat_move", {"cmd": "go", "origine": "david", "n": 1})]
REPARS = Reponses([outils.Geste("repartir", {}), GUARD_DELTAS])


def _banc(timeline, garde=True, **kw):
    """Moteur avec l'écoute garde de la sim (`garde` faux : la même, sans VAD de garde), qui n'entend rien."""
    b = Banc(timeline, garde=True, stt=GuardStt("c'est joli"), **kw)
    b.moteur._on_transcript = lambda role, texte, rattrapage=False: b.lignes.append((role, texte))
    if not garde:
        b.moteur._guard_vad = None
    return b


def _servir(b, deltas):
    """Le tour suivant, sans pause ni garde."""
    b.brain.pause = b.brain.pause_avant_geste = None
    b.brain.reponses = list(deltas) if isinstance(deltas, Reponses) else [deltas]
    b.moteur._guard_vad = None
    return b.moteur.run_once()


# --- Règles 1 et 6 : à la réception ---------------------------------------------

@pytest.mark.parametrize("texte, attendu", [
    ("Stop !", STOP), ("Didier, arrête !", STOP), ("Arrête de râler", []), ("On s'arrête là ?", []), ("Avance", [])])
def test_le_stop_part_a_la_reception_meme_critere_qu_avant(timeline, texte, attendu):
    b = _banc(timeline)
    b.taper(texte)
    assert b.envois == attendu


def test_chat_off_le_stop_part_quand_meme(timeline):
    b = _banc(timeline)
    b.moteur._enabled = b._enabled      # ce que fait run_forever
    b._on_chat_cmd(types.SimpleNamespace(msg="off"))
    b.taper("Stop !")
    assert b.envois == STOP


def test_mouvement_a_la_voix_desactive_rien_ne_part(timeline):
    b = _banc(timeline)
    b.moteur._on_move = None
    b.taper("Stop !")
    _servir(b, ["Bon."])
    assert b.envois == []


def test_l_arret_est_note_avant_de_partir_et_le_texte_enfile_apres(timeline):
    """Noté après, un geste passerait entre les deux ; enfilé avant, sa propre réponse serait coupée."""
    b, vus = _banc(timeline), []
    b.moteur._on_move = lambda cmd: vus.append((cmd["cmd"], b._stage.arret_en_attente(), b._stage.has_text()))
    b.taper("Stop !")
    assert vus == [("stop", True, False)] and b._stage.has_text()


# --- Règle 2 : pendant qu'il parle ou réfléchit ----------------------------------

def test_pendant_la_replique_il_se_tait_puis_repond_sans_second_stop(timeline):
    """Règles 2 et 3 : la ligne « david » s'écrit une fois, quand le texte est servi."""
    b = _banc(timeline, pause=lambda: b.taper("Stop !"))
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is False
    assert b.envois == STOP and "player_interrupt" in _tags(timeline)
    assert [e[1] for e in timeline if e[0] == "tts_synthesize"] == ["Première phrase."]
    assert b.lignes == [("david", "Raconte-moi la rue."), ("didier", "Première phrase.")]
    assert _servir(b, ["Je m'arrête."]) is True
    assert b.lignes[2:] == [("david", "Stop !"), ("didier", "Je m'arrête.")]
    assert b.envois == STOP


@pytest.mark.parametrize("casque", [True, False])
def test_tape_avant_que_la_garde_soit_armee_il_se_tait_aussi(timeline, casque):
    """Pendant la transcription d'une parole, aucune garde n'existe encore."""
    b = _banc(timeline, coupe_parole=casque)
    b.taper("Stop !")
    assert b.moteur._reply_with_stage("Raconte-moi la rue.") is False
    assert not [e for e in timeline if e[0] == "tts_synthesize"]
    assert b.envois == STOP and b.lignes == [("david", "Raconte-moi la rue.")]
    assert _servir(b, ["Je m'arrête."]) is True
    assert b.lignes[1:] == [("david", "Stop !"), ("didier", "Je m'arrête.")] and b.envois == STOP


@pytest.mark.parametrize("garde", [True, False])
def test_aucun_geste_decide_dans_ce_tour_ne_part(timeline, garde):
    b = _banc(timeline, garde, deltas=REPARS, pause_avant_geste=lambda: b.taper("Stop !"))
    b.taper("Repars.")
    b.moteur.run_once()
    assert b.envois == STOP


@pytest.mark.parametrize("garde", [True, False])
def test_un_geste_en_train_de_partir_passe_avant_le_stop_jamais_apres(timeline, garde):
    b, fils = _banc(timeline, garde, deltas=REPARS), []
    publier = b._publish_move

    def lent(cmd):
        if cmd["cmd"] == "go":
            fils.append(threading.Thread(target=b.taper, args=("Stop !",)))
            fils[0].start()
            time.sleep(0.05)
        publier(cmd)

    b.moteur._on_move = lent
    b.taper("Repars.")
    b.moteur.run_once()
    fils[0].join(timeout=2)
    assert b.envois == GO + STOP


# --- Règle 3 : servi, il protège encore mais ne réémet rien -----------------------

@pytest.mark.parametrize("geste", ["repartir", "s_arreter"])
def test_servi_ni_geste_ni_second_stop(timeline, geste):
    """`s_arreter` compris : il couperait aussi un GO donné entre-temps."""
    b = _banc(timeline)
    b.taper("Stop !")
    _servir(b, Reponses([outils.Geste(geste, {}), ["Bon."]]))
    assert b.envois == STOP and len(b.brain.resultats) == 1
    assert "tu t'arrêtes" not in str(b.brain.resultats)     # un GO a pu suivre : ne rien affirmer


def test_une_continuation_apres_un_stop_servi_peut_s_arreter(timeline):
    """Le « stop » servi ne doit pas avaler un `s_arreter` décidé plus tard, sans nouveau tour de David."""
    b = _banc(timeline)
    b.taper("Stop !")
    _servir(b, ["Je m'arrête."])
    b.brain.reponses = [outils.Geste("s_arreter", {}), ["Bon."]]
    b.moteur._serve_continuation("Ton geste est fini.", "Continue.")
    assert b.envois == STOP + [("rehearsal/chat_move", {"cmd": "stop", "origine": "didier"})]


def test_un_texte_tape_avant_le_stop_ne_fait_rien_partir_un_texte_d_apres_oui(timeline):
    """Le stop n'est plus réémis quand il est servi : rien ne rattraperait ce départ."""
    b = _banc(timeline)
    b.taper("Repars.")
    b.taper("Stop !")
    b.taper("Allez, repars.")
    _servir(b, REPARS)
    _servir(b, REPARS)
    assert b.envois == STOP
    _servir(b, REPARS)
    assert [cmd["cmd"] for _topic, cmd in b.envois] == ["stop", "go"]


def test_un_stop_fantome_part_quand_il_est_servi(timeline):
    """Panne de régie : il n'est pas passé par la réception."""
    b = _banc(timeline)
    b._stage.set_fault("phantom", {"text": "Stop !"}, 1000, time.monotonic())
    _servir(b, ["Bon."])
    assert b.envois == STOP


# --- Règle 4 : « ne me suis plus » ------------------------------------------------

def test_ne_me_suis_plus_tape_coupe_le_suivi_du_bouton_sans_le_faire_taire(timeline):
    b = _banc(timeline, pause=lambda: (b.taper("Ne me suis plus"), vus.append(list(b.envois))))
    vus = []
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is True
    assert vus == [ARRET] and "player_interrupt" not in _tags(timeline)


def test_servi_il_ne_coupe_pas_un_suis_moi_parti_depuis(timeline):
    b = _banc(timeline)
    b.taper("Ne me suis plus")
    assert b._suivi.partir("Suis-moi", time.monotonic(), time.monotonic()) is True
    _servir(b, ["Bon."])
    assert b.envois == ARRET + DEPART


# --- Règle 5 : le rappel rclpy ne bloque jamais ------------------------------------

def test_pendant_une_transcription_de_la_garde_il_n_attend_pas(timeline):
    """La garde transcrit (`stt_lock` tenu, STT muet) : le rappel rend la main quand même."""
    fini, libre = [], threading.Event()

    def pause():
        assert _wait_until(b.moteur._stt_lock.locked, timeout=2)
        fil = threading.Thread(target=b.taper, args=("Stop !",))
        fil.start()
        fil.join(timeout=1)
        fini.append((fil.is_alive(), b.moteur._stt_lock.locked(), list(b.envois)))
        libre.set()

    b = _banc(timeline, pause=pause)
    b.moteur._stt.hold = libre
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is False
    assert fini == [(False, True, STOP)]


# --- Chat éteint pendant que le LLM réfléchit (revue externe 6.4) -----------------

@pytest.mark.parametrize("rallume", [False, True])
def test_chat_eteint_pendant_le_llm_le_geste_ne_part_pas(timeline, rallume):
    b = _banc(timeline, garde=False, deltas=REPARS)

    def eteindre():
        b._on_chat_cmd(types.SimpleNamespace(msg="off"))
        if rallume:
            b._on_chat_cmd(types.SimpleNamespace(msg="on"))
    b.brain.pause_avant_geste = eteindre
    b.taper("Repars !")
    b.moteur.run_once()
    assert b.envois == []


def test_chat_eteint_l_arret_demande_par_la_bouche_part_quand_meme(timeline):
    b = _banc(timeline, garde=False, deltas=Reponses([outils.Geste("s_arreter", {}), GUARD_DELTAS]))
    b.brain.pause_avant_geste = lambda: b._on_chat_cmd(types.SimpleNamespace(msg="off"))
    b.taper("Tu peux te poser là")
    b.moteur.run_once()
    assert b.envois == [("rehearsal/chat_move", {"cmd": "stop", "origine": "didier"})]


def test_rallume_le_tour_suivant_bouge(timeline):
    """Le vrai run_forever relève le drapeau au tour suivant."""
    b, fin = _banc(timeline, garde=False, deltas=REPARS), threading.Event()
    b._enabled.set()
    b.moteur.couper_gestes()
    b.moteur._on_move = lambda cmd: (b._publish_move(cmd), fin.set())
    b.taper("Repars !")
    fil = threading.Thread(target=b.moteur.run_forever, args=(fin, b._enabled), daemon=True)
    fil.start()
    fil.join(5)
    assert b.envois == GO and not fil.is_alive()


def test_arret_du_noeud_coupe_les_gestes_avant_d_attendre():
    appels = _calls_in_method(CHAT_NODE_SOURCE, "destroy_node")
    assert appels.index("engine.couper_gestes") < appels.index("mic.stop")
