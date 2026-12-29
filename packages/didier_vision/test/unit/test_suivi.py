"""« Suis-moi » dit ou tapé (didier_vision/ai/suivi.py, T230, docs/spec-suiveur-sim.md §3 ter).

L'ordre met des roues en mouvement : les phrases et les publications attendues sont GRAVÉES ici. Trois
étages : la reconnaissance et Suivi (purs), le moteur (fakes de test_conversation), et les callbacks de
chat_node, exécutés depuis leur SOURCE (rclpy est absent de l'hôte) sur le vrai moteur.
"""
import ast
import json
import threading
import time
import types

import pytest

from didier_vision.ai import outils, stage as stage_module
from didier_vision.ai.stage import StageState
from didier_vision.ai.suivi import TOPICS_STOP, Suivi, est_un_stop, ordre_de_suivi
from didier_vision.audio.vad import VadEvent

from .test_chat_node import CHAT_NODE_SOURCE, _chat_node_method, _chat_node_tree, _subscriptions
from .test_conversation import (GUARD_FRAMES, GuardMic, GuardStt, SttParTranche,
                                         _cleanup_beeps, _guard_engine, _make_stage_engine, _speech_frames_and_events)

DEPART = [("route", "off"), ("follow", "on")]      # ce que fait le bouton
ARRET = [("follow", "off")]
STOPS = [("rehearsal/chat_move", '{"cmd": "stop", "origine": "david"}'), ("jeu/console", '{"cmd": "stop"}'),
         ("rehearsal/cmd", "stop"), ("rehearsal/cmd", '"abort"'), ("follow", '"off"')]


# --- Règles 1 et 2 : les mots ------------------------------------------------

@pytest.mark.parametrize("texte", [
    "Suis-moi", "Suis-moi !", "suis moi.", "Didier, suis-moi !", "Allez, suivez-moi s'il te plaît.",
    "Suivez-moi, s'il vous plaît", "Tu me suis.", "Bon, Didier, maintenant tu me suis", "SUIS-MOI, SUIS-MOI !",
    "Euh… suis-moi stp", "Ok, suis-moi",
])
def test_ordre_de_partir(texte):
    assert ordre_de_suivi(texte) == "on"


@pytest.mark.parametrize("texte", [
    "Ne me suis plus", "Ne me suis plus !", "Didier, ne me suis plus s'il te plaît", "Me suis plus",
    "Ne me suivez plus", "Ne me suis pas", "Arrête de me suivre", "Arrêtez de me suivre !",
    "Non, arrête de me suivre", "Stop, ne me suis plus !", "Arrrête de me suivre",
])
def test_ordre_d_arreter(texte):
    assert ordre_de_suivi(texte) == "off"


@pytest.mark.parametrize("texte", [
    None, "", "Didier", "s'il te plaît",
    "Tu me suis ?", "Suis-moi ?", "Est-ce que tu me suis", "Arrête de me suivre ?",      # questions
    "Je suis moi-même", "Je suis moi", "Moi, je suis", "Suis-moi du regard", "Suis-moi des yeux",
    "Suis-moi pas", "Non, suis-moi", "Attends, suis-moi", "Suis-le", "Suis la dame", "Tu suis", "Suis",
    "Elle m'a dit suis-moi", "Tu me suis depuis tout à l'heure", "Suis-moi jusqu'à la grue",
    "Ne suis pas la dame", "Arrête de suivre la dame", "Arrête", "Je ne me suis pas trompé",
    "Suis-moi, non, ne me suis plus", "Ne me suis plus. Suis-moi !",       # doute entre les deux
])
def test_pas_un_ordre(texte):
    assert ordre_de_suivi(texte) is None


# --- Règle 4 : ce qui compte comme un STOP ------------------------------------

def test_les_topics_de_stop():
    assert TOPICS_STOP == ("rehearsal/chat_move", "jeu/console", "rehearsal/cmd", "follow")


@pytest.mark.parametrize("topic, brut, attendu", [
    *[(t, b, True) for t, b in STOPS],
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "didier"}', True), ("rehearsal/chat_move", "stop", True),
    ("rehearsal/chat_move", '{"cmd": "go", "origine": "david"}', False),
    ("jeu/console", '{"cmd": "go"}', False), ("jeu/console", '{"presence": true}', False), ("jeu/console", "?", False),
    ("rehearsal/cmd", "start", False), ("follow", "off", True), ("follow", "false", True), ("follow", '"on"', False),
])
def test_est_un_stop(topic, brut, attendu):
    assert est_un_stop(topic, brut) is attendu


def _suivi():
    envois = []
    return Suivi(lambda topic, valeur: envois.append((topic, valeur))), envois


def test_depart_route_coupee_d_abord():
    s, envois = _suivi()
    assert s.partir("Suis-moi", 10.0) is True
    assert envois == [("route", "off"), ("follow", "on")]


@pytest.mark.parametrize("stop_a, part", [(9.9, True), (10.0, False), (10.1, False)])
def test_un_stop_depuis_l_ordre_l_annule(stop_a, part):
    s, envois = _suivi()
    s.stop_vu(stop_a)
    assert s.partir("Suis-moi", 10.0) is part
    assert envois == (DEPART if part else [])


def test_un_stop_plus_ancien_note_en_retard_ne_fait_rien_oublier():
    s, envois = _suivi()
    s.stop_vu(11.0)
    s.stop_vu(9.0)
    assert s.partir("Suis-moi", 10.0) is False and envois == []


def test_heure_inconnue_pas_de_depart():
    s, envois = _suivi()
    assert s.partir("Suis-moi", None) is False and envois == []


def test_un_stop_vu_apres_le_depart_est_suivi_d_un_seul_off():
    """person_follower a pu lire ce STOP avant notre « on » : le « off » part derrière lui."""
    s, envois = _suivi()
    s.partir("Suis-moi", 10.0)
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
    s.partir("Suis-moi", 10.0)
    fils[0].join(timeout=2)
    assert envois == [("route", "off"), ("follow", "on"), ("follow", "off")]


def test_une_publication_qui_leve_ne_part_pas_et_ne_leve_pas():
    def publier(_topic, _valeur):
        raise RuntimeError("publisher détruit (test)")
    s = Suivi(publier)
    assert s.partir("Suis-moi", 10.0) is False
    s.stop_vu(11.0)
    s.arreter("Ne me suis plus", 12.0)


# --- Le moteur et les callbacks de chat_node ----------------------------------

_MOTEURS = []       # ceux du test en cours, pour effacer leurs bips


class Banc:
    """Les callbacks de chat_node (leur source, exécutée), un bus et le vrai moteur."""

    def __init__(self, timeline, *, garde=False, **moteur):
        self.envois, self.lignes = [], []
        espace = {"time": time, "json": json, "stage": stage_module, "est_un_stop": est_un_stop,
                  "StringTime": lambda **k: types.SimpleNamespace(**k)}
        for nom in ("_on_chat_text", "_on_stop_suivi", "_publish_move", "_publish_suivi"):
            methode = ast.Module(body=[_chat_node_method(_chat_node_tree(), nom)], type_ignores=[])
            exec(compile(ast.fix_missing_locations(methode), str(CHAT_NODE_SOURCE), "exec"), espace)
            setattr(self, nom, types.MethodType(espace[nom], self))
        journal = types.SimpleNamespace(info=lambda m: None, warning=lambda m: None)
        self.get_logger = lambda: journal
        self._suivi_pubs = {t: self._pub(t) for t in ("route", "follow")}
        self._move_pub = self._pub("rehearsal/chat_move")
        self._suivi = Suivi(self._publish_suivi)
        self._stage = StageState()
        if garde:
            self.moteur, *_ = _guard_engine(timeline, on_move=self._publish_move, stage=self._stage, **moteur)
            self._stage.pop_text()      # le texte d'office de cette fabrique
        else:
            self.moteur, _brain = _make_stage_engine(
                timeline, self._stage, on_move=self._publish_move,
                on_transcript=lambda role, texte: self.lignes.append((role, texte)), **moteur)
        self.moteur._suivi = self._suivi
        self.brain = self.moteur._brain
        _MOTEURS.append(self.moteur)

    def _pub(self, topic):
        def publish(message):
            self.envois.append((topic, json.loads(message.msg)))
        return types.SimpleNamespace(publish=publish)

    def taper(self, texte):
        self._on_chat_text(types.SimpleNamespace(msg=json.dumps(texte)))

    def recevoir(self, topic, brut):
        self._on_stop_suivi(topic, types.SimpleNamespace(msg=brut))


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
        "on vient de te demander de suivre. Ton corps s'en occupe, tu n'as rien à lancer. Réponds d'une "
        "phrase courte, sans affirmer que tu avances déjà.")
    assert b.lignes == [("david", "Suis-moi !"), ("didier", "Je suis à toi.")]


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


@pytest.mark.parametrize("topic, brut", STOPS)
def test_stop_pendant_que_le_texte_attend_en_file(timeline, topic, brut):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    b.recevoir(topic, brut)
    b.moteur.run_once()
    assert b.envois == []
    # Il répond sans la direction : rien ne lui fait croire qu'il suit.
    assert b.brain.calls[-1]["direction"] is None and b.brain.calls[-1]["mode"] == "humain"


def test_un_nouvel_ordre_apres_le_stop_part(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.recevoir("jeu/console", '{"cmd": "stop"}')
    b.taper("Suis-moi")
    b.moteur.run_once()
    assert b.envois == DEPART


@pytest.mark.parametrize("arret", ["Stop !", "Ne me suis plus"])
def test_un_arret_tape_derriere_l_ordre_l_annule_avant_d_etre_servi(timeline, arret):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    b.taper(arret)
    b.moteur.run_once()
    assert b.envois == []


def test_un_arret_tape_apres_le_depart_coupe_sans_attendre_la_replique(timeline):
    b = Banc(timeline, brain_deltas=["Bon."])
    b.taper("Suis-moi")
    b.moteur.run_once()
    b.taper("Stop !")
    assert b.envois == DEPART + ARRET


def test_stop_pendant_la_transcription(timeline):
    b = Banc(timeline, **_parole("Suis-moi"))
    transcrire = b.moteur._stt.transcribe

    def lente(pcm, taux):
        b.recevoir("follow", '"off"')
        return transcrire(pcm, taux)

    b.moteur._stt.transcribe = lente
    b.moteur.run_once()
    assert b.envois == [] and b.brain.calls[-1]["direction"] is None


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
    assert b.envois == [] and b.brain.calls[-1]["direction"] is None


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


def test_les_stop_sont_ecoutes_apres_chat_text():
    """Un texte et un STOP arrivés ensemble : l'exécuteur date le texte d'abord, le STOP l'annule."""
    init = _chat_node_method(_chat_node_tree(), "__init__")
    bloc, = [n for n in ast.walk(init) if isinstance(n, ast.If) and ast.unparse(n.test) == "self._suivi is not None"]
    boucle, = bloc.body
    assert ast.unparse(boucle.iter) == "TOPICS_STOP"
    assert _subscriptions(bloc) == [("StringTime", "topic", "functools.partial(self._on_stop_suivi, topic)")]
    source = ast.unparse(init)
    assert source.index("self._on_chat_text") < source.index("self._on_stop_suivi")


def test_chat_node_ne_met_jamais_la_route_en_marche():
    """`route` s'écrit d'ici pour la COUPER seulement ; la vision ne commande pas le mouvement."""
    dossier = CHAT_NODE_SOURCE.parents[1]
    usages = {str(p.relative_to(dossier)): p.read_text(encoding="utf-8").count("topics.ROUTE,")
              for p in dossier.rglob("*.py") if "topics.ROUTE," in p.read_text(encoding="utf-8")}
    assert usages == {"ai/suivi.py": 1, "nodes/chat_node.py": 1}
    assert (dossier / "ai" / "suivi.py").read_text(encoding="utf-8").count("self._envoyer(topics.ROUTE, OFF)") == 1
