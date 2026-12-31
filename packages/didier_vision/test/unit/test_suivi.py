"""« Suis-moi » dit ou tapé (didier_vision/ai/suivi.py, T230, docs/spec-suiveur-sim.md §3 ter).

L'ordre met des roues en mouvement : les phrases et les publications attendues sont GRAVÉES ici. Trois
étages : la reconnaissance et Suivi (purs), le moteur (fakes de test_conversation), et les callbacks de
chat_node, exécutés depuis leur SOURCE (rclpy est absent de l'hôte) sur le vrai moteur.
"""
import ast
import functools
import inspect
import json
import threading
import time
import types

import pytest

from didier_vision.ai import outils, stage as stage_module
from didier_vision.ai.stage import StageState
from didier_vision.ai.ecoute_garde import EcouteGarde
from didier_vision.ai.suivi import TOPICS_STOP, Suivi, est_un_stop, heure_d_arrivee, ordre_de_suivi
from didier_vision.audio.vad import VadEvent

from .test_chat_node import CHAT_NODE_SOURCE, _chat_node_method, _chat_node_tree, _subscriptions
from .test_conversation import (GUARD_FRAMES, STOP_DAVID, GuardMic, GuardStt, SttParTranche, _cleanup_beeps, _guard_engine,
                                _make_stage_engine, _speech_frames_and_events, _tags, _wait_until)

DEPART = [("route", "off"), ("follow", "on")]      # ce que fait le bouton
ARRET = [("follow", "off")]
STOPS = [("rehearsal/chat_move", '{"cmd": "stop", "origine": "david"}'), ("jeu/console", '{"cmd": "stop"}'),
         ("rehearsal/cmd", "stop"), ("rehearsal/cmd", '"abort"'), ("follow", '"off"')]
ROUTE_ON = [("route", "on"), ("route", '"on"'), ("route", "true"), ("route", "1")]     # David a choisi la route
ARME, PAS_ARMES = '{"etat": "ARME", "zone": "LIBRE"}', ['{"etat": "VERROU"}', '{"etat": "DEMARRAGE"}', "illisible"]


# --- Règles 1, 2 et 7 : les mots ------------------------------------------------

@pytest.mark.parametrize("texte", [
    "T'as qu'à me suivre", "Bon, Didier, tu n'as qu'à me suivre !", "Tu as qu'à me suivre.",    # T292
    "Vous n'avez qu'à me suivre",
    "Suis-moi", "Suis-moi !", "suis moi.", "Didier, suis-moi !", "Allez, suivez-moi s'il te plaît.",
    "Suivez-moi, s'il vous plaît", "SUIS-MOI, SUIS-MOI !", "Euh… suis-moi stp", "Ok, suis-moi",
])
def test_ordre_de_partir(texte):
    assert ordre_de_suivi(texte) == "on"


@pytest.mark.parametrize("texte", [
    "Ne me suis plus", "Ne me suis plus !", "Didier, ne me suis plus s'il te plaît", "Me suis plus",
    "Ne me suivez plus", "Ne me suis pas", "Arrête de me suivre", "Arrêtez de me suivre !",
    "Non, arrête de me suivre", "Stop, ne me suis plus !", "Arrrête de me suivre",
    # Relecture adverse du 29/12 : aucune de celles-ci n'arrêtait.
    "Ne me suit plus", "Arrêter de me suivre", "Tu ne me suis plus", "Tu arrêtes de me suivre",
    "Ne me suis plus du tout", "Arrête de me suivre tout de suite", "Cesse de me suivre", "Arrête de nous suivre",
    "Attends, ne me suis plus", "Mais arrête de me suivre", "Arrête-toi, ne me suis plus", "Halte, ne me suis plus",
    "Ne me suis plus, merci", "Arrête de me suivre ?",
    "Ne me suis surtout pas", "Tu ne me suis vraiment plus", "Ne me suis donc plus", "Ne plus me suivre",
    "Je t'ai dit de ne plus me suivre", "Ne me suive plus",
    "Cessez de me suivre", "Tu me suis plus ?", "Je veux que tu arrêtes tout de suite de me suivre",
    "Suis-moi, non, ne me suis plus", "Ne me suis plus. Suis-moi !",       # les deux = arrêt
])
def test_ordre_d_arreter(texte):
    assert ordre_de_suivi(texte) == "off"


@pytest.mark.parametrize("texte", [
    None, "", "Didier", "s'il te plaît",
    "T'as qu'à me suivre ?", "T'as pas qu'à me suivre", "Il a qu'à me suivre", "T'as qu'à me suivre des yeux",
    "T'as qu'à suivre", "T'as plus qu'à me suivre", "Si t'as qu'à me suivre c'est facile",     # T292
    "Tu me suis ?", "Suis-moi ?", "Suis-moi？", "Suis-moi؟", "Est-ce que tu me suis",      # questions
    "Tu me suis.", "Tu me suis", "Bon, Didier, maintenant tu me suis",     # à l'oral, la même que la question
    "Je suis moi-même", "Je suis moi", "Moi, je suis", "Suis-moi du regard", "Suis-moi des yeux",
    "Suis-moi pas", "Non, suis-moi", "Attends, suis-moi", "Suis-le", "Suis la dame", "Tu suis", "Suis",
    "Elle m'a dit suis-moi", "Tu me suis depuis tout à l'heure", "Suis-moi jusqu'à la grue",
    "Ne suis pas la dame", "Arrête de suivre la dame", "Arrête", "Je ne me suis pas trompé",
    "Même suis pas la dame",
])
def test_pas_un_ordre(texte):
    assert ordre_de_suivi(texte) is None


# --- Règle 4 : ce qui compte comme un STOP ------------------------------------

def test_les_topics_de_stop():
    assert TOPICS_STOP == ("rehearsal/chat_move", "jeu/console", "rehearsal/cmd", "follow", "route")


@pytest.mark.parametrize("topic, brut, attendu", [
    *[(t, b, True) for t, b in STOPS + ROUTE_ON],
    ("route", "off", False), ("route", '"off"', False), ("route", "false", False), ("route", "?", False),
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "didier"}', True), ("rehearsal/chat_move", "stop", True),
    ("rehearsal/chat_move", '{"cmd": "go", "origine": "david"}', False),
    ("jeu/console", '{"cmd": "go"}', False), ("jeu/console", '{"presence": true}', False), ("jeu/console", "?", False),
    ("rehearsal/cmd", "start", False), ("follow", "off", True), ("follow", "false", True), ("follow", '"on"', False),
])
def test_est_un_stop(topic, brut, attendu):
    assert est_un_stop(topic, brut) is attendu


def _suivi():
    envois = []
    s = Suivi(lambda topic, valeur: envois.append((topic, valeur)))
    s.corps_recu(ARME, 0.0)
    return s, envois


def test_depart_route_coupee_d_abord():
    s, envois = _suivi()
    assert s.partir("Suis-moi", 10.0, 10.0) is True
    assert envois == [("route", "off"), ("follow", "on")]


@pytest.mark.parametrize("stop_a, part", [(9.9, True), (10.0, False), (10.1, False)])
def test_un_stop_depuis_l_ordre_l_annule(stop_a, part):
    s, envois = _suivi()
    s.stop_vu(stop_a)
    assert s.partir("Suis-moi", 10.0, 11.0) is part
    assert envois == (DEPART if part else [])


def test_un_stop_plus_ancien_note_en_retard_ne_fait_rien_oublier():
    s, envois = _suivi()
    s.stop_vu(11.0)
    s.stop_vu(9.0)
    assert s.partir("Suis-moi", 10.0, 11.0) is False and envois == []


def test_heure_inconnue_pas_de_depart():
    s, envois = _suivi()
    assert s.partir("Suis-moi", None, 10.0) is False and envois == []


@pytest.mark.parametrize("age_s, part", [(29.9, True), (30.1, False), (3600.0, False)])
def test_un_ordre_expire_apres_30_s(age_s, part):
    """Règle 10."""
    s, envois = _suivi()
    assert s.partir("Suis-moi", 10.0, 10.0 + age_s) is part
    assert envois == (DEPART if part else [])


def test_corps_sur_jamais_recu_pas_de_depart():
    """Règle 11, le contrat de person_follower : inconnu = pas armé."""
    envois = []
    s = Suivi(lambda topic, valeur: envois.append((topic, valeur)))
    assert s.partir("Suis-moi", 10.0, 10.0) is False and envois == []


@pytest.mark.parametrize("brut", PAS_ARMES)
def test_corps_sur_pas_arme_annule_et_rearmer_ne_relance_rien(brut):
    s, envois = _suivi()
    s.corps_recu(brut, 5.0)
    assert s.partir("Suis-moi", 10.0, 10.0) is False
    s.corps_recu(ARME, 11.0)
    assert s.partir("Suis-moi", 10.0, 12.0) is False        # donné pendant qu'il n'était pas armé
    assert s.partir("Suis-moi", 13.0, 13.0) is True
    s.corps_recu(brut, 14.0)
    assert envois == DEPART         # aucun « off » d'ici : person_follower coupe lui-même


@pytest.mark.parametrize("zone", ["ARRET", "PAUSE_DUREE", "RALENTI"])
def test_une_zone_d_arret_n_est_pas_un_desarmement(zone):
    s, envois = _suivi()
    s.corps_recu(json.dumps({"etat": "ARME", "zone": zone}), 11.0)
    assert s.partir("Suis-moi", 10.0, 12.0) is True and envois == DEPART


# --- Règle 12 : l'heure d'arrivée ----------------------------------------------

def test_heure_d_arrivee_dans_l_horloge_du_processus(monkeypatch):
    monkeypatch.setattr("didier_vision.ai.suivi.time",
                        types.SimpleNamespace(time=lambda: 1_800_000_010.0, monotonic=lambda: 500.0))
    assert heure_d_arrivee({"received_timestamp": 1_800_000_007_000_000_000, "source_timestamp": 1}) == 497.0
    for illisible in ({}, None, {"received_timestamp": 0}, {"received_timestamp": "?"},
                      {"source_timestamp": 1_800_000_007_000_000_000}, {"received_timestamp": 1_800_000_011_000_000_000}):
        assert heure_d_arrivee(illisible) is None


def test_un_stop_vu_apres_le_depart_est_suivi_d_un_seul_off():
    """person_follower a pu lire ce STOP avant notre « on » : le « off » part derrière lui."""
    s, envois = _suivi()
    s.partir("Suis-moi", 10.0, 10.0)
    s.stop_vu(10.5)
    s.stop_vu(10.6)
    assert envois == DEPART + ARRET


def test_un_stop_pendant_la_publication_attend_et_coupe_derriere():
    """Le STOP tombe entre « route off » et « follow on » : jamais « off » avant « on »."""
    envois, fils = [], []

    def publier(topic, valeur):
        if topic == "route":
            fils.append(threading.Thread(target=s.stop_vu, args=(10.5,)))
            fils[0].start()
            time.sleep(0.05)
        envois.append((topic, valeur))

    s = Suivi(publier)
    s.corps_recu(ARME, 0.0)
    s.partir("Suis-moi", 10.0, 10.0)
    fils[0].join(timeout=2)
    assert envois == [("route", "off"), ("follow", "on"), ("follow", "off")]


def test_une_publication_qui_leve_ne_part_pas_et_ne_leve_pas():
    def publier(_topic, _valeur):
        raise RuntimeError("publisher détruit (test)")
    s = Suivi(publier)
    s.corps_recu(ARME, 0.0)
    assert s.partir("Suis-moi", 10.0, 10.0) is False
    s.stop_vu(11.0)
    s.arreter("Ne me suis plus", 12.0)


# --- Le moteur et les callbacks de chat_node ----------------------------------

def _info(il_y_a_s=0.0):
    """Ce que rclpy passe à un rappel à deux arguments."""
    return {"received_timestamp": time.time_ns() - int(il_y_a_s * 1e9)}


_MOTEURS = []       # ceux du test en cours, pour effacer leurs bips


ANNULE = ("on t'avait demandé de suivre, mais l'ordre n'est pas parti : tu restes où tu es. Dis en une "
          "phrase courte que tu ne suis pas et qu'il faut te le redire.")


class Banc:
    """Les callbacks de chat_node (leur source, exécutée), un bus et le vrai moteur."""

    def __init__(self, timeline, *, garde=False, **moteur):
        self.envois, self.lignes = [], []
        espace = {"time": time, "json": json, "stage": stage_module, "est_un_stop": est_un_stop,
                  "heure_d_arrivee": heure_d_arrivee,
                  "StringTime": lambda **k: types.SimpleNamespace(**k)}
        for nom in ("_on_chat_text", "_on_stop_suivi", "_on_corps_sur", "_on_chat_cmd", "_publish_move", "_publish_suivi"):
            methode = ast.Module(body=[_chat_node_method(_chat_node_tree(), nom)], type_ignores=[])
            exec(compile(ast.fix_missing_locations(methode), str(CHAT_NODE_SOURCE), "exec"), espace)
            setattr(self, nom, types.MethodType(espace[nom], self))
        journal = types.SimpleNamespace(info=lambda m: None, warning=lambda m: None)
        self.get_logger = lambda: journal
        self._suivi_pubs = {t: self._pub(t) for t in ("route", "follow")}
        self._move_pub = self._pub("rehearsal/chat_move")
        self._suivi = Suivi(self._publish_suivi)
        self._on_corps_sur(types.SimpleNamespace(msg=ARME), _info(60.0))
        self._enabled, self._mic, self._move_task = threading.Event(), types.SimpleNamespace(stop=lambda: None), None
        self._stage = StageState()
        if garde:
            self.moteur, *_ = _guard_engine(timeline, on_move=self._publish_move, stage=self._stage, **moteur)
            self._stage.pop_text()      # le texte d'office de cette fabrique
        else:
            self.moteur, _brain = _make_stage_engine(
                timeline, self._stage, on_move=self._publish_move,
                on_transcript=lambda role, texte, rattrapage=False: self.lignes.append((role, texte)), **moteur)
        self.moteur._suivi = self._suivi
        self._engine = self.moteur          # le nom que lui donne chat_node
        self.brain = self.moteur._brain
        _MOTEURS.append(self.moteur)

    def _pub(self, topic):
        def publish(message):
            self.envois.append((topic, json.loads(message.msg)))
        return types.SimpleNamespace(publish=publish)

    def taper(self, texte, info=None):
        self._on_chat_text(types.SimpleNamespace(msg=json.dumps(texte)), _info() if info is None else info)

    def recevoir(self, topic, brut, info=None):
        self._on_stop_suivi(topic, types.SimpleNamespace(msg=brut), _info() if info is None else info)


@pytest.fixture
def timeline():
    yield []
    while _MOTEURS:
        _cleanup_beeps(_MOTEURS.pop())


def _parole(texte, **kw):
    frames, events = _speech_frames_and_events()
    return dict(frames=frames, vad_events=events, stt_text=texte, brain_deltas=["Entendu."], **kw)


def test_tape_il_part_et_repond_sans_geste_avec_la_direction(timeline):
    """Règle 6 : `dire` seul, une direction qui n'affirme pas qu'il roule."""
    b = Banc(timeline, brain_deltas=["Je suis à toi."])
    b.taper("Suis-moi !")
    assert b.moteur.run_once() is True
    assert b.envois == DEPART
    appel = b.brain.calls[-1]
    assert appel["mode"] == outils.SPONTANE == "spontane"
    assert appel["user_text"] == "Suis-moi !"
    assert appel["direction"] == (
        "on vient de te demander de suivre. Ton corps s'en occupe, tu n'as rien à lancer. Accepte d'une "
        "phrase courte, sans parler de tes roues ni affirmer que tu avances déjà. Rien ne te bloque et personne "
        "n'a de départ à te donner : ne dis pas le contraire, même si tu l'as dit avant.")
    assert b.lignes == [("david", "Suis-moi !"), ("didier", "Je suis à toi.")]


def test_a_ne_me_suis_plus_il_repond_que_c_est_fait(timeline):
    """Sim du 29/12 : il répondait « Si, je te suis », puis « David doit lancer la machine »."""
    b = Banc(timeline, brain_deltas=["D'accord, je reste là."])
    b.taper("Attends, tu ne me suis plus")
    b.moteur.run_once()
    appel = b.brain.calls[-1]
    assert appel["mode"] == "humain" and appel["direction"] == (
        "on vient de te demander de ne plus suivre, et c'est fait : tu ne suis plus personne. Réponds "
        "d'une phrase courte qui l'accepte, sans dire que tu suis encore ni que tu es bloqué.")


def test_dit_il_part(timeline):
    b = Banc(timeline, **_parole("Didier, suis-moi."))
    assert b.moteur.run_once() is True
    assert b.envois == DEPART
    assert b.brain.calls[-1]["mode"] == "spontane"


def test_une_phrase_ordinaire_va_au_llm_comme_avant(timeline):
    b = Banc(timeline, brain_deltas=["Des yeux seulement."])
    b.taper("Suis-moi du regard")
    b.moteur.run_once()
    assert b.envois == []
    assert b.brain.calls[-1]["mode"] == "humain" and b.brain.calls[-1]["direction"] is None


def test_sans_suivi_la_phrase_va_au_llm(timeline):
    """Règle 3 : CHAT_SUIVI absent."""
    b = Banc(timeline, brain_deltas=["Où ça ?"])
    b.moteur._suivi = None
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == [] and b.brain.calls[-1]["mode"] == "humain"


@pytest.mark.parametrize("topic, brut", STOPS + ROUTE_ON)
def test_stop_pendant_que_le_texte_attend_en_file(timeline, topic, brut):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    b.recevoir(topic, brut)
    b.moteur.run_once()
    assert b.envois == []
    # Aucun geste offert (« repartir » le ferait rouler après le STOP), rien ne lui fait croire qu'il suit.
    assert b.brain.calls[-1]["direction"] == ANNULE and b.brain.calls[-1]["mode"] == "spontane"


def test_un_nouvel_ordre_apres_le_stop_part(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.recevoir("jeu/console", '{"cmd": "stop"}')
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == DEPART


@pytest.mark.parametrize("arret, envoye", [("Stop !", [("rehearsal/chat_move", STOP_DAVID)]),
                                           ("Ne me suis plus", [("follow", "off")])])
def test_un_arret_tape_derriere_l_ordre_l_annule_avant_d_etre_servi(timeline, arret, envoye):
    """L'arrêt part à la réception (T231), l'ordre tapé avant lui ne part jamais."""
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    b.taper(arret)
    b.moteur.run_once()
    assert b.envois == envoye


def test_un_arret_tape_apres_le_depart_coupe_sans_attendre_la_replique(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    b.moteur.run_once()
    b.taper("Stop !")
    assert b.envois == DEPART + ARRET + [("rehearsal/chat_move", STOP_DAVID)]


def test_stop_pendant_la_transcription(timeline):
    b = Banc(timeline, **_parole("Suis-moi"))
    transcrire = b.moteur._stt.transcribe

    def lente(pcm, taux):
        b.recevoir("follow", '"off"')
        return transcrire(pcm, taux)

    b.moteur._stt.transcribe = lente
    b.moteur.run_once()
    assert b.envois == [] and b.brain.calls[-1]["direction"] == ANNULE


@pytest.mark.parametrize("il_y_a_s, part", [(0.5, False), (5.0, True)])
def test_stop_pendant_la_phrase_dite(timeline, il_y_a_s, part):
    """L'ordre date du DÉBUT de la phrase : ici elle dure 2 s (64 000 octets à 16 kHz S16)."""
    b = Banc(timeline, frames=[b"x" * 32000, b"x" * 32000, b"x" * 32000], stt_text="Suis-moi", brain_deltas=["Bon."],
             vad_events=[VadEvent(kind="speech_start", preroll_frames=1), None,
                         VadEvent(kind="speech_end", reason="silence")])
    b._suivi.stop_vu(time.monotonic() - il_y_a_s)
    b.moteur.run_once()
    assert b.envois == (DEPART if part else [])


def test_stop_pendant_la_panne_delay(timeline, monkeypatch):
    b = Banc(timeline, brain_deltas=["Bon."])
    b._stage.set_fault("delay", {"delay_ms": 6000}, 40000, time.monotonic())
    monkeypatch.setattr("didier_vision.ai.conversation.time.sleep",
                        lambda s: b.recevoir("rehearsal/cmd", "stop"))
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == [] and b.brain.calls[-1]["direction"] == ANNULE


def test_la_panne_delay_seule_laisse_partir(timeline, monkeypatch):
    b = Banc(timeline, brain_deltas=["Bon."])
    b._stage.set_fault("delay", {"delay_ms": 6000}, 40000, time.monotonic())
    monkeypatch.setattr("didier_vision.ai.conversation.time.sleep", lambda s: None)
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == DEPART


def test_stop_crie_pendant_la_panne_delay(timeline):
    """L'écoute garde l'entend : le stop part, le suivi jamais."""
    b = Banc(timeline, garde=True, stt=GuardStt("Stop !"),
             mic=GuardMic(timeline, GUARD_FRAMES, release_on_start=True))
    b._stage.set_fault("delay", {"delay_ms": 1500}, 30000, time.monotonic())
    b.taper("Suis-moi")
    assert b.moteur.run_once() is False
    assert b.envois == [("rehearsal/chat_move", {"cmd": "stop", "origine": "david"})]


def test_parole_coupee_pendant_la_panne_delay_ne_part_pas(timeline):
    """David reprend la parole avant le départ (« attends, regarde le chien ») : doute, pas de départ."""
    b = Banc(timeline, garde=True, stt=GuardStt("Attends, regarde le chien"), coupe_parole=True,
             mic=GuardMic(timeline, GUARD_FRAMES, release_on_start=True))
    b._stage.set_fault("delay", {"delay_ms": 1500}, 30000, time.monotonic())
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == []


# --- Règle 8 : la garde de la réplique précédente ------------------------------

def _garde_lente(timeline, hold, **kw):
    """Didier parle, « Stop ! » est crié en fin de réplique, sa transcription attend `hold`."""
    stt = GuardStt("Stop !", hold=hold)
    b = Banc(timeline, garde=True, stt=stt, pause=lambda: stt.entered.wait(timeout=2), **kw)
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is True
    return b


def test_un_stop_crie_en_fin_de_replique_et_transcrit_tard_annule_le_depart(timeline):
    """Le bloquant de la relecture : `route off`, `follow on`, PUIS le stop."""
    hold = threading.Event()
    b = _garde_lente(timeline, hold)
    b.taper("Suis-moi")
    minuterie = threading.Timer(0.3, hold.set)
    minuterie.start()
    b.moteur.run_once()
    minuterie.join()
    assert b.envois == [("rehearsal/chat_move", STOP_DAVID)]
    assert b.brain.calls[-1]["mode"] == "spontane" and b.brain.calls[-1]["direction"] == ANNULE


def test_garde_precedente_trop_lente_pas_de_depart(timeline, monkeypatch):
    """Un geste, lui, partirait quand même : le régisseur le rattrape. Ici, rien ne part."""
    monkeypatch.setattr("didier_vision.ai.conversation.GUARD_LATE_GO_WAIT_S", 0.05)
    hold = threading.Event()
    b = _garde_lente(timeline, hold)
    b.taper("Suis-moi")
    try:
        b.moteur._sous_garde, sous_garde = (lambda *a, **k: (sous_garde(*a, **k), hold.set())[0]), b.moteur._sous_garde
        b.moteur.run_once()
    finally:
        hold.set()
    assert b.brain.calls[-1]["mode"] == "spontane" and ("follow", "on") not in b.envois


def test_le_depart_se_verifie_et_se_publie_sous_le_verrou_de_la_garde(timeline):
    b = Banc(timeline, garde=True, stt=GuardStt(""))
    tenus = []
    publier = b._suivi._publier
    b._suivi._publier = lambda t, v: (tenus.append(b.moteur._guard.lock.locked()), publier(t, v))
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == DEPART and tenus == [True, True]


# --- Règle 9 : entendu pendant qu'il parle --------------------------------------

@pytest.mark.parametrize("casque", [False, True])
def test_ne_me_suis_plus_pendant_sa_replique_coupe_le_suivi_pas_la_parole(timeline, casque):
    stt = GuardStt("Didier, ne me suis plus")
    b = Banc(timeline, garde=True, stt=stt, coupe_parole=casque,
             pause=lambda: _wait_until(lambda: ("follow", "off") in b.envois, timeout=1))
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is True              # la réplique va au bout
    assert b.envois == ARRET
    assert "player_interrupt" not in _tags(timeline) and _tags(timeline).count("player_play") == 2


@pytest.mark.parametrize("deja_coupee", [False, True])
def test_au_casque_apres_la_coupure_ne_me_suis_plus_reste_dans_sa_phrase(deja_coupee):
    garde, gardees = EcouteGarde.__new__(EcouteGarde), []
    garde._arret_suivi, garde.coupee = (lambda texte, now: True), deja_coupee
    garde._couper = lambda texte, entiere: gardees.append(texte) or True
    assert garde._handle_text("Ne me suis plus") is False
    assert gardees == (["Ne me suis plus"] if deja_coupee else [])


def test_ne_me_suis_plus_pendant_sa_replique_annule_l_ordre_en_attente(timeline):
    b = Banc(timeline, garde=True, stt=GuardStt("Ne me suis plus"),
             pause=lambda: (b.taper("Suis-moi"), b.moteur._mic.release.set(),
                            _wait_until(lambda: ("follow", "off") in b.envois, timeout=1)))
    b.moteur._player._release_on_play = False
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is True
    b.brain.pause, b.moteur._guard_vad = (lambda: None), None
    b.moteur.run_once()
    assert b.brain.calls[-1]["user_text"] == "Suis-moi" and b.envois == ARRET


def test_arrete_de_me_suivre_pendant_sa_replique_garde_l_effet_d_un_stop(timeline):
    """Un mot d'arrêt y est : tout ce que fait « Stop ! » reste, le suivi coupé en premier."""
    b = Banc(timeline, garde=True, stt=GuardStt("Arrête de me suivre"),
             pause=lambda: b.moteur._player.interrupted.wait(timeout=2))
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is False
    assert b.envois == ARRET + [("rehearsal/chat_move", STOP_DAVID)]


# --- Règles 10 à 12, dans le moteur ---------------------------------------------

@pytest.mark.parametrize("il_y_a_s, part", [(25.0, True), (31.0, False), (3600.0, False)])
def test_un_vieux_texte_ne_part_plus(timeline, il_y_a_s, part):
    b = Banc(timeline, brain_deltas=["Bon."])
    b._suivi._stop_a = float("-inf")
    b.taper("Suis-moi", _info(il_y_a_s))
    b.moteur.run_once()
    assert b.envois == (DEPART if part else [])


def test_la_pause_du_chat_oublie_l_ordre(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    for cmd in ("off", "on"):
        b._on_chat_cmd(types.SimpleNamespace(msg=cmd))
    b.moteur.run_once()
    assert b.envois == [] and b.brain.calls[-1]["direction"] == ANNULE


def test_un_ordre_tape_pendant_la_pause_ne_part_pas_a_la_reprise(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b._on_chat_cmd(types.SimpleNamespace(msg="off"))
    b.taper("Suis-moi")
    b._on_chat_cmd(types.SimpleNamespace(msg="on"))
    b.moteur.run_once()
    assert b.envois == [] and b.brain.calls[-1]["direction"] == ANNULE


@pytest.mark.parametrize("brut", PAS_ARMES)
def test_corps_sur_desarme_puis_rearme_pendant_l_attente(timeline, brut):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    for etat in (brut, ARME):
        b._on_corps_sur(types.SimpleNamespace(msg=etat), _info())
    b.moteur.run_once()
    assert b.envois == []


def test_notre_propre_route_off_ne_boucle_pas(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    b.moteur.run_once()
    b.recevoir("route", '"off"')
    b.recevoir("follow", '"on"')
    assert b.envois == DEPART
    b.recevoir("route", "on")       # croisé avec notre « off » : la route de David l'emporte
    b.recevoir("follow", '"off"')
    b.recevoir("route", "on")
    assert b.envois == DEPART + ARRET


@pytest.mark.parametrize("texte_s, stop_s, part", [(3.0, 2.0, False), (2.0, 3.0, True)])
@pytest.mark.parametrize("stop_lu_d_abord", [True, False])
def test_seul_l_ordre_d_arrivee_compte(timeline, texte_s, stop_s, part, stop_lu_d_abord):
    """Lus en retard, dans un ordre ou dans l'autre : un STOP arrivé APRÈS l'ordre l'annule, un plus ancien non."""
    b = Banc(timeline, brain_deltas=["Bon."])
    gestes = [lambda: b.recevoir("jeu/console", '{"cmd": "stop"}', _info(stop_s)),
              lambda: b.taper("Suis-moi", _info(texte_s))]
    for geste in gestes if stop_lu_d_abord else reversed(gestes):
        geste()
    b.moteur.run_once()
    assert b.envois == (DEPART if part else [])


def test_heure_illisible_depart_refuse_et_stop_compte_maintenant(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi", {})
    b.moteur.run_once()
    assert b.envois == []
    b.taper("Suis-moi")
    b.recevoir("rehearsal/cmd", "stop", {})
    b.moteur.run_once()
    assert b.envois == []


# --- Règle 13 : l'état du corps ne contredit pas la direction --------------------

@pytest.mark.parametrize("texte, corps, verifiee", [
    ("Suis-moi", None, False), ("Tu viens d'où ?", "Tu es arrêté : David a coupé ta route.", True)])
def test_au_depart_ni_la_bouche_ni_le_verificateur_n_ont_l_etat_du_corps(timeline, texte, corps, verifiee):
    b = Banc(timeline, brain_deltas=["Je suis à toi."])
    marques = []
    b.moteur._on_transcript = lambda role, texte, rattrapage=False: marques.append((role, rattrapage))
    b._stage.set_corps_phrase("Tu es arrêté : David a coupé ta route.", time.monotonic(), "arrete")
    b.taper(texte)
    b.moteur.run_once()
    assert b.brain.calls[-1]["corps"] == corps
    # Une ligne marquée n'est jamais donnée au vérificateur (reflection_node._on_transcript, lot S4-g).
    assert marques == [("david", False), ("didier", not verifiee)]
    b.taper("Et la mer ?")
    b.moteur.run_once()
    assert b.brain.calls[-1]["corps"] is not None and marques[-1] == ("didier", False)


# --- Règle 5 : ce qui ne déclenche jamais -------------------------------------

@pytest.mark.parametrize("panne, params", [("deaf", {}), ("garble", {"texts": ["Tu as dit banane"]}),
                                           ("garble", {"texts": ["Suis-moi"]})])
def test_sourd_ou_contresens_ne_part_pas_mais_s_arrete(timeline, panne, params):
    b = Banc(timeline, brain_deltas=["Hein ?"])
    b._stage.set_fault(panne, params, 30000, time.monotonic())
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == []
    b.taper("Arrête de me suivre")
    b.moteur.run_once()
    assert b.envois == ARRET


def test_ne_me_suis_plus_coupe_aussi_le_suivi_du_bouton(timeline):
    b = Banc(timeline, **_parole("Ne me suis plus."))
    b.moteur.run_once()
    assert b.envois == ARRET


def test_un_enonce_fantome_ne_part_pas(timeline):
    """Personne ne l'a dit : son heure est inconnue."""
    b = Banc(timeline, brain_deltas=["Oui ?"])
    b._stage.set_fault("phantom", {"text": "Suis-moi"}, 1000, time.monotonic())
    b.moteur.run_once()
    assert b.envois == [] and b.lignes[0] == ("david", "Suis-moi")


def test_la_parole_de_l_ecoute_garde_ne_part_pas_mais_s_arrete(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.moteur._parole = "Suis-moi"
    b.moteur.run_once()
    assert b.envois == []
    b.moteur._parole = "Ne me suis plus"
    b.moteur.run_once()
    assert b.envois == ARRET


def test_suis_moi_entendu_pendant_sa_replique_ne_part_pas(timeline):
    """Écoute garde du casque, de bout en bout : la phrase coupe Didier, puis est servie comme une parole."""
    b = Banc(timeline, garde=True, stt=SttParTranche({b"PREROLLg1g2": "Didier, suis-moi"}), coupe_parole=True,
             pause=lambda: b.moteur._player.interrupted.wait(timeout=5))
    b.taper("Raconte-moi la rue.")
    assert b.moteur.run_once() is False
    assert b.moteur._parole == "Didier, suis-moi"
    b.brain.pause, b.moteur._guard_vad = (lambda: None), None
    b.moteur.run_once()
    assert b.brain.calls[-1]["user_text"] == "Didier, suis-moi" and b.envois == []


def test_ni_sa_replique_ni_un_tour_spontane_ne_declenchent(timeline):
    b = Banc(timeline, brain_deltas=["Suis-moi !"])
    b.taper("Tu viens d'où ?")
    b.moteur.run_once()
    b.moteur._serve_prompt("Suis-moi")
    assert [ligne for ligne in b.lignes if ligne[0] == "didier"] == [("didier", "Suis-moi !")] * 2
    assert b.envois == []


# --- Câblage de chat_node (règle 3) -------------------------------------------

def test_chat_node_ne_cree_rien_sans_chat_suivi_et_n_ecrit_que_ces_deux_topics():
    init = _chat_node_method(_chat_node_tree(), "__init__")
    poses = {ast.unparse(n.targets[0]): ast.unparse(n.value) for n in ast.walk(init) if isinstance(n, ast.Assign)}
    assert poses["self._suivi_pubs"] == (
        "{topics.ROUTE: self.create_publisher(StringTime, topics.ROUTE, 10), "
        "topics.FOLLOW: self.create_publisher(StringTime, topics.FOLLOW, 10)} "
        "if config['chat_suivi_enabled'] else None")
    assert poses["self._suivi"] == "Suivi(self._publish_suivi) if self._suivi_pubs is not None else None"
    assert "suivi=self._suivi" in poses["self._engine"]
    assert CHAT_NODE_SOURCE.read_text(encoding="utf-8").count("create_publisher(StringTime, topics.ROUTE") == 1


def test_les_rappels_dates_recoivent_l_heure_d_arrivee():
    """rclpy ne passe `info` qu'à un rappel qui REFUSE un seul argument (Subscription.callback) : un défaut
    sur `info` le ferait disparaître, et tout départ avec."""
    init = _chat_node_method(_chat_node_tree(), "__init__")
    bloc, = [n for n in ast.walk(init) if isinstance(n, ast.If) and ast.unparse(n.test) == "self._suivi is not None"]
    boucle, corps_sur = bloc.body
    assert ast.unparse(boucle.iter) == "TOPICS_STOP"
    assert sorted(_subscriptions(bloc)) == [
        ("StringTime", "topic", "functools.partial(self._on_stop_suivi, topic)"),
        ("StringTime", "topics.CORPS_SUR_ETAT", "self._on_corps_sur")]
    assert ast.unparse(corps_sur.value.args[3]) == "qos.latched()"      # sinon l'état d'avant notre démarrage manque
    b = Banc([], brain_deltas=[])
    for rappel in (b._on_chat_text, functools.partial(b._on_stop_suivi, "follow"), b._on_corps_sur):
        with pytest.raises(TypeError):
            inspect.signature(rappel).bind(object())
        inspect.signature(rappel).bind(object(), object())


def test_seul_suivi_ecrit_route_et_seulement_off():
    """La vision ne commande pas le mouvement : `route` s'écrit pour la COUPER, par Suivi seulement."""
    dossier = CHAT_NODE_SOURCE.parents[1]
    noms = {}
    for chemin in dossier.rglob("*.py"):
        n = sum(isinstance(x, ast.Attribute) and ast.unparse(x) == "topics.ROUTE" for x in ast.walk(ast.parse(
            chemin.read_text(encoding="utf-8"))))
        if n:
            noms[str(chemin.relative_to(dossier))] = n
    # suivi.py : écoute, lecture, et l'envoi ; chat_node : le publisher (clé et topic).
    assert noms == {"ai/suivi.py": 3, "nodes/chat_node.py": 2}
    arbre = ast.parse((dossier / "ai" / "suivi.py").read_text(encoding="utf-8"))
    envois = [ast.unparse(x) for x in ast.walk(arbre) if isinstance(x, ast.Call)
              and ast.unparse(x.func) in ("self._envoyer", "self._publier")]
    assert sorted(set(envois)) == ["self._envoyer(topics.FOLLOW, OFF)", "self._envoyer(topics.FOLLOW, ON)",
                                   "self._envoyer(topics.ROUTE, OFF)", "self._publier(topic, valeur)"]
    # Dans chat_node, ce publisher ne sert qu'à _publish_suivi, que seul Suivi reçoit.
    source = ast.unparse(_chat_node_tree())
    assert source.count("self._suivi_pubs[") == 1 == source.count("self._publish_suivi")
    envoi = _chat_node_method(_chat_node_tree(), "_publish_suivi").body[1].value
    assert ast.unparse(envoi.func) == "self._suivi_pubs[topic].publish"
