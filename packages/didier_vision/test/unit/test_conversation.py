"""Tests de didier_vision/ai/conversation.py (V7) — orchestrateur d'un tour de
conversation. Fakes PURS uniquement : AUCUN subprocess/réseau (mic/vad/stt/
brain/tts/player sont tous des objets scriptés, jamais les vraies
implémentations arecord/aplay/openai/faster-whisper/piper de didier_vision/audio et
didier_vision/ai — celles-ci restent hors de portée de la CI, cf. CLAUDE.md).

TIMELINE : une liste UNIQUE partagée par tous les fakes, où chaque effet de
bord observable (mic start/stop, publish, transcribe, tour (brain),
synthesize, play, drain) ajoute un tuple. Les tests assertent des séquences
ordonnées de cette timeline — c'est l'ordre CROISÉ entre briques (micro coupé
avant thinking, animation republiée avant chaque synthèse, speaking_stop
publié même en cas d'erreur...) qui est le vrai contrat de
ConversationEngine, pas le comportement isolé d'un seul fake.
"""
import json
import os
import random
import re
import threading
import time
import types

import pytest

from theatre_contrats.organs import FACE
from theatre_contrats.topics import ANIMATION

from didier_vision.ai.stream_parser import Sentence
from didier_vision.ai import conversation as conversation_module
from didier_vision.ai import outils
from didier_vision.ai.ecoute_garde import EcouteGarde
from didier_vision.ai.conversation import ConversationEngine, has_usable_text
from didier_vision.ai.move_task import MoveTask, Suite
from theatre_contrats.corps_etat import Geste
from theatre_contrats.objets import Objet, Tableau
from didier_vision.ai.performance import RosMessage
from didier_vision.ai.stage import StageState
from didier_vision.audio.playback import AudioPlayer
from didier_vision.audio.vad import VadEvent

REFRESH_MS = 15000
BEEPS_PCM = b"\x00\x01" * 100  # contenu bidon, seule la présence compte ici
BEEPS_RATE = 22050
# La marche telle que on_move la reçoit (lot S1, 25/11, contrat theatre_contrats.chat_move) :
# mot d'arrêt et continuation = « david », « marche »: « stop » d'un tour humain = « didier ».
STOP_DAVID = {"cmd": "stop", "origine": "david"}
STOP_DIDIER = {"cmd": "stop", "origine": "didier"}
# Une demande publiée par la bouche porte son numéro (T105, S4-b) : la première d'un moteur neuf a 1.
GO_DAVID = {"cmd": "go", "origine": "david", "n": 1}
PAUSE_DAVID = {"cmd": "pause", "origine": "david", "n": 1}
# Résultats de l'outil d'un geste (ce que la bouche lit avant de parler), GRAVÉS ici : l'attendu ne
# se recalcule jamais avec le code testé (theatre_contrats.reponse_corps).
RESULTAT_SANS_REPONSE = "Ton corps n'a pas répondu : tu ne sais pas s'il a bougé."
RESULTAT_PARTI = "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."
RESULTAT_ARRETE = "Fait : tu t'arrêtes."


# ---------------------------------------------------------------------------
# Fakes — un seul rôle chacun, tous n'écrivent que dans la timeline partagée.
# ---------------------------------------------------------------------------

class FakeMic:
    """Micro scripté : consomme une liste FIXE de trames ; frame_rms est sans
    objet ici (le fake VAD ci-dessous ignore le niveau, cf. FakeVad) —
    seul le NOMBRE d'appels à read_frame() doit correspondre au nombre
    d'événements scriptés dans FakeVad (un feed() par read_frame(), cf.
    ConversationEngine._listen_for_utterance)."""

    sample_rate = 16000

    def __init__(self, timeline, frames, preroll=b"PREROLL"):
        self._timeline = timeline
        self._frames = list(frames)
        self._preroll = preroll

    def start(self):
        self._timeline.append(("mic_start",))

    def stop(self):
        self._timeline.append(("mic_stop",))

    def read_frame(self):
        if not self._frames:
            return None
        return self._frames.pop(0)

    def frame_rms(self, frame):
        return 0.0  # valeur sans importance : FakeVad ne l'utilise pas

    def frame_peak(self, frame):
        # Valeur sans importance ici aussi : dans les tests du gate (cf. plus
        # bas), c'est FakeGate qui décide du blocage via sa séquence
        # scriptée, jamais via level/peak — même logique que frame_rms.
        return 0.0

    def preroll(self):
        return self._preroll

    def purge_preroll(self):
        # Purge du pré-roll appelée par le gate (§10.5.3) quand une trame est
        # bloquée en pleine phrase — notée dans la timeline pour les tests
        # dédiés au gate ci-dessous (jamais invoquée quand gate=None).
        self._timeline.append(("mic_purge_preroll",))


class FakeVad:
    """VAD scripté : renvoie une séquence FIXE de VadEvent/None, un par
    feed() — reproduit une machine à états réelle sans en être une (le
    comportement de EnergyVad est déjà testé indépendamment, cf.
    test_vad.py)."""

    def __init__(self, events, timeline=None):
        self._events = list(events)
        # timeline optionnelle (None par défaut, cf. usages existants qui ne
        # la fournissent pas) : sert UNIQUEMENT à noter les appels à reset()
        # pour les tests du gate — feed() n'y écrit RIEN, pour ne jamais
        # perturber les assertions de séquence COMPLÈTE des tests existants.
        self._timeline = timeline
        # Compteur de trames VUES par feed() — le test de contrat §10.8
        # ("une trame bloquée n'atteint jamais la VAD") s'appuie dessus :
        # un faux VAD qui compte, comme demandé par la spec.
        self.feed_calls = 0

    def feed(self, level):
        self.feed_calls += 1
        if not self._events:
            return None
        return self._events.pop(0)

    def reset(self):
        if self._timeline is not None:
            self._timeline.append(("vad_reset",))


class FakeStt:
    def __init__(self, timeline, text):
        self._timeline = timeline
        self._text = text

    def transcribe(self, pcm, sample_rate):
        self._timeline.append(("stt_transcribe", pcm, sample_rate))
        return self._text


class FakeSttQuiLeve:
    """STT qui lève à CHAQUE appel (erreur de dépendance, fichier
    temporaire illisible…) : le tour doit être abandonné proprement, jamais
    propager (cf. garde ajoutée le 22/10 dans run_once)."""
    def __init__(self, timeline):
        self._timeline = timeline

    def transcribe(self, pcm, sample_rate):
        self._timeline.append(("stt_transcribe", pcm, sample_rate))
        raise TypeError("open() got an unexpected keyword argument 'metadata_errors'")


class Reponses(list):
    """Script d'un tour à plusieurs réponses (un tour de geste) : chaque élément est un
    outils.Geste, ou une liste de deltas (un `dire`). Une simple liste de deltas = un tour dont la
    seule réponse est `dire`."""


def _separer_json(delta):
    """Delta scripté -> (texte, clés utiles). Un objet JSON en fin de delta (`{"emotion": ...}`,
    héritage du script d'avant les outils) devient l'entrée de `dire` : seuls `emotion` et
    `demande_au_regisseur` en sont lus."""
    m = re.search(r"\{[^{}]*\}\s*$", delta)
    if m:
        try:
            objet = json.loads(m.group())
        except ValueError:
            objet = None
        if isinstance(objet, dict):
            return delta[:m.start()], {k: v for k, v in objet.items()
                                       if k in ("emotion", "demande_au_regisseur")}
    return delta, {}


MUET = object()      # réponse scriptée : la phrase était pour un autre, il se tait (T202)


class FakeTour:
    """Tour scripté (llm_stream.Tour) : `reponse()` rend la réponse suivante du script — des
    outils.Dire (un par delta de texte) puis outils.DireFini, ou un outils.Geste ; `resultat` note la
    phrase donnée au LLM ; `clore` compte. Comme le vrai Tour, il refuse de rendre une réponse tant
    qu'un geste n'a pas reçu son résultat."""

    def __init__(self, brain, mode):
        self._brain = brain
        self.mode = mode
        self._rang = 0
        self._attend_resultat = False
        self._pause_faite = False

    def reponse(self):
        brain = self._brain
        assert not self._attend_resultat, "un geste attend son résultat (Tour.resultat)"
        assert self._rang < len(brain.reponses), "réponse non scriptée"
        script = brain.reponses[self._rang]
        self._rang += 1
        if script is MUET:
            self.s_est_tu = True
            return
        if isinstance(script, outils.Geste):
            self._attend_resultat = True
            if brain.pause_avant_geste is not None and not self._pause_faite:
                self._pause_faite = True
                brain.pause_avant_geste()
            yield script
            return
        texte, entree = "", {}
        for i, delta in enumerate(script):
            morceau, cles = _separer_json(delta)
            if morceau:
                texte += morceau
                yield outils.Dire(morceau)
            entree.update(cles)
            if i == 0 and brain.pause is not None and not self._pause_faite:
                self._pause_faite = True
                brain.pause()
                if brain.raise_after_pause:
                    raise RuntimeError("panne LLM simulée après l'urgence (test)")
        if brain.raise_error:
            raise RuntimeError("panne LLM simulée (test)")
        entree["texte"] = texte.strip()
        yield outils.DireFini(entree)

    def resultat(self, phrase):
        self._attend_resultat = False
        self._brain.resultats.append(phrase)

    def clore(self, dit=None):
        self._brain.tours_clos += 1
        self._brain.dit = dit


class FakeBrain:
    """Brain scripté : `tour()` note ("brain_stream_reply", user_text) dans la timeline (le texte
    transmis tel quel) et rend un FakeTour qui joue `deltas` (une liste de deltas = un `dire`, ou
    des Reponses). `raise_error` : panne LLM APRÈS les morceaux de texte, AVANT le DireFini (la
    panne coupe avant l'émotion). Garde aussi les modes demandés, les résultats de geste reçus et le
    nombre de tours clos."""

    def __init__(self, timeline, deltas, raise_error=False):
        self._timeline = timeline
        self.reponses = list(deltas) if isinstance(deltas, Reponses) else [deltas]
        self.raise_error = raise_error
        self.pause = None                  # appelée après le 1er delta du premier `dire`
        self.raise_after_pause = False
        self.pause_avant_geste = None      # appelée avant de rendre le premier geste
        self.modes = []
        self.resultats = []
        self.tours_clos = 0

    def tour(self, user_text, *, mode=outils.HUMAIN, direction=None):
        self._timeline.append(("brain_stream_reply", user_text))
        self.modes.append(mode)
        return FakeTour(self, mode)


class FakeTts:
    def __init__(self, timeline):
        self._timeline = timeline

    def synthesize(self, text):
        self._timeline.append(("tts_synthesize", text))
        return (b"PCM:" + text.encode(), 22050)


class FakePlayer:
    def __init__(self, timeline):
        self._timeline = timeline

    def play(self, pcm, sample_rate):
        self._timeline.append(("player_play", pcm, sample_rate))

    def play_async_raw(self, path):
        self._timeline.append(("player_play_async_raw", path))

    def couper_hors_file(self):
        self._timeline.append(("player_couper_hors_file",))

    def drain(self):
        self._timeline.append(("player_drain",))

    def vider_file(self):
        return 0                # ici, tout ce qui est donné est déjà joué


def _make_publish(timeline):
    def publish(message):
        timeline.append(("publish", message))
    return publish


class FakeGate:
    """Gate scripté : feed() consomme une séquence FIXE de booléens (un par
    trame VUE, bloquée ou pas — un appel par frame lue, cf.
    ConversationEngine._listen_for_utterance) et note chaque appel dans la
    timeline partagée. La vraie temporisation (hold_s, écrêtage...) est
    testée indépendamment côté didier_vision.audio.live_audio_gate (cf.
    test_live_audio_gate.py) : ici on ne teste QUE le câblage — l'ordre des
    appels côté ConversationEngine, pas la décision elle-même."""

    def __init__(self, timeline, blocked_sequence):
        self._timeline = timeline
        self._blocked_sequence = list(blocked_sequence)

    def feed(self, level, peak, show_audio=False):
        self._timeline.append(("gate_feed", level, peak, show_audio))
        if not self._blocked_sequence:
            return False
        return self._blocked_sequence.pop(0)

    def arm_tail(self):
        self._timeline.append(("gate_arm_tail",))


def _make_engine(timeline, *, frames, vad_events, stt_text, brain_deltas,
                  brain_raises=False, beeps=True, on_state=None,
                  initial_state=None, gate=None, show_audio_active=None,
                  on_meter=None, on_timing=None, on_move=None, on_reflect=None):
    """Assemble un ConversationEngine avec des fakes câblés sur la même
    timeline — factorise le câblage répété par les tests ci-dessous.
    L'appelant est responsable de _cleanup_beeps(engine) en fin de test.
    dead_mic_backoff_s=0.0 : pas d'attente réelle dans les tests (la valeur
    par défaut ferait dormir 0,5 s chaque test de flux micro mort).
    gate/show_audio_active/on_meter/on_timing : None par défaut (cf. les
    tests dédiés plus bas), pour ne rien changer aux appels existants de
    cette factory."""
    return ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=FakeMic(timeline, frames),
        vad=FakeVad(vad_events, timeline=timeline),
        stt=FakeStt(timeline, stt_text),
        brain=FakeBrain(timeline, brain_deltas, raise_error=brain_raises),
        tts=FakeTts(timeline),
        player=FakePlayer(timeline),
        publish=_make_publish(timeline),
        beeps_pcm=BEEPS_PCM if beeps else b"",
        beeps_rate=BEEPS_RATE,
        refresh_ms=REFRESH_MS,
        dead_mic_backoff_s=0.0,
        on_state=on_state,
        initial_state=initial_state,
        gate=gate,
        show_audio_active=show_audio_active,
        on_meter=on_meter,
        on_timing=on_timing,
        on_move=on_move,
        on_reflect=on_reflect,
    )


def _cleanup_beeps(engine):
    """Supprime le wav temporaire des bips écrit une fois au constructeur
    (cf. ConversationEngine.__init__) — sans quoi chaque test laisserait un
    fichier orphelin dans /tmp."""
    path = engine._beeps_path
    if path is not None and os.path.exists(path):
        os.remove(path)


@pytest.fixture
def timeline():
    return []


@pytest.fixture(autouse=True)
def corps_vite_muet(monkeypatch):
    """Aucun test n'attend vraiment 0,5 s un corps qui ne répond pas (ATTENTE_CORPS_S) : les tests
    qui veulent une réponse du corps la donnent par engine.note_reponse_corps (cf. _tour_geste)."""
    monkeypatch.setattr(conversation_module, "ATTENTE_CORPS_S", 0.02)


# --------------------------------------------------------------------------
# Trame micro/VAD commune : 3 trames, speech_start sur la 2e, speech_end sur
# la 3e — suffisant pour déclencher un tour complet dans tous les tests.
# --------------------------------------------------------------------------

def _speech_frames_and_events():
    frames = [b"f0", b"f1", b"f2"]
    events = [
        None,
        VadEvent(kind="speech_start", preroll_frames=2),
        VadEvent(kind="speech_end", reason="silence"),
    ]
    return frames, events


# --------------------------------------------------------------------------
# Tour nominal : ordre exact des publish + pipeline TTS phrase par phrase.
# --------------------------------------------------------------------------

def test_nominal_turn_ordre_exact_des_evenements(timeline):
    frames, events = _speech_frames_and_events()
    # Réponse LLM streamée en UN SEUL delta : "Salut." (phrase confirmée),
    # une didascalie *rit* (mappée sur "joie", cf. performance.py), une
    # deuxième phrase "Comment ça va ?", puis le JSON d'émotion final. Un
    # seul delta suffit à produire tous ces événements dès le feed() (cf.
    # stream_parser.py : seule la partie JSON est retenue pour le flush()).
    deltas = ['Salut. *rit* Comment ça va ? {"emotion": "happy"}']

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="raconte une blague", brain_deltas=deltas,
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True

    beeps_path = engine._beeps_path
    assert beeps_path is not None

    assert timeline == [
        ("mic_start",),
        ("mic_stop",),
        ("publish", RosMessage(FACE, json.dumps("reflechit"))),
        ("player_play_async_raw", beeps_path),
        ("stt_transcribe", b"PREROLLf2", 16000),
        ("brain_stream_reply", "raconte une blague"),
        ("publish", RosMessage(ANIMATION, json.dumps("parle"), time_ms=REFRESH_MS)),
        ("tts_synthesize", "Salut."),
        ("player_play", b"PCM:Salut.", 22050),
        ("publish", RosMessage(FACE, json.dumps("joie"))),  # didascalie "rit"
        ("publish", RosMessage(ANIMATION, json.dumps("parle"), time_ms=REFRESH_MS)),
        ("tts_synthesize", "Comment ça va ?"),
        # Bytes non-ASCII (ç/à) : littéral b"..." interdit en Python, on
        # encode dynamiquement plutôt que de simplifier le texte de test.
        ("player_play", b"PCM:" + "Comment ça va ?".encode(), 22050),
        ("player_drain",),
        ("publish", RosMessage(ANIMATION, json.dumps(False))),  # speaking_stop
        ("publish", RosMessage(FACE, json.dumps("joie"))),  # emotion happy -> joie
        ("mic_start",),
    ]


def test_micro_coupe_avant_la_parole_et_redemarre_apres(timeline):
    # Même scénario que le tour nominal : on vérifie ICI spécifiquement la
    # règle anti-larsen (cf. didier_vision.audio.mic.MicCapture.stop) — le micro
    # est coupé AVANT toute publication liée à la réponse, et redémarré
    # SEULEMENT après que toute la parole a été jouée (drain + speaking_stop
    # + emotion), jamais entre-temps.
    frames, events = _speech_frames_and_events()
    deltas = ['Salut. {"emotion": "neutral"}']

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=deltas,
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    tags = [event[0] for event in timeline]

    mic_stop_index = tags.index("mic_stop")
    # Aucun mic_start entre le mic_stop initial et la toute fin du tour.
    assert "mic_start" not in tags[mic_stop_index + 1:-1]
    # Le dernier événement de la timeline est bien le redémarrage du micro.
    assert tags[-1] == "mic_start"
    # Le micro est coupé avant toute action côté parole (bips/STT/LLM/TTS).
    assert mic_stop_index < tags.index("player_play_async_raw")
    assert mic_stop_index < tags.index("stt_transcribe")


# --------------------------------------------------------------------------
# STT inexploitable (vide, trop court, ou PONCTUATION PURE — whisper transcrit
# le bruit en "... ... ...", vécu au premier test micro caméra 2026-07-11) :
# thinking() est publié quand même (décision documentée en tête de
# didier_vision/ai/conversation.py — réaction honnête au fait que le STT tournait
# réellement), PUIS idle() en rattrapage (correctif 2026-07-12, étude
# d'arbitrage des actionneurs côté robot, scénario S1 : le visage ne doit
# plus rester coincé sur "reflechit" après un tour abandonné) — rien d'autre
# après, surtout pas d'appel LLM payant.
# --------------------------------------------------------------------------

@pytest.mark.parametrize("stt_text", ["", "a", "... ... ... ...", " ?! . ", "Thank you."])
def test_stt_inexploitable_publie_thinking_puis_idle(timeline, stt_text):
    frames, events = _speech_frames_and_events()

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text=stt_text, brain_deltas=["ne doit jamais être utilisé"],
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False

    tags = [event[0] for event in timeline]
    # thinking() PUIS idle() : ce sont les DEUX SEULS publish de tout le
    # tour (plus rien après le rattrapage, cf. commentaire ci-dessus).
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes == [
        RosMessage(FACE, json.dumps("reflechit")),
        RosMessage(FACE, json.dumps("stop")),  # idle()
    ]
    # Le LLM n'a JAMAIS été sollicité : le tour est abandonné avant.
    assert "brain_stream_reply" not in tags
    assert "tts_synthesize" not in tags
    # Le micro est bien redémarré malgré l'abandon, APRÈS le rattrapage idle().
    assert tags[-1] == "mic_start"
    assert tags.count("mic_start") == 2  # le start() initial + le restart
    assert tags.index("publish") < tags.index("mic_start", 1)


# --------------------------------------------------------------------------
# Panne LLM en cours de génération : le spectacle continue (speaking_stop
# publié quand même, tour abandonné proprement, pas d'exception qui remonte).
# --------------------------------------------------------------------------

def test_erreur_llm_publie_quand_meme_speaking_stop(timeline):
    frames, events = _speech_frames_and_events()
    # Un premier delta produit une Sentence complète (donc une synthèse/
    # lecture AVANT la panne) ; le générateur lève ensuite une erreur après
    # avoir tout streamé (cf. FakeBrain.tour).
    deltas = ["Bonjour ! "]

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=deltas, brain_raises=True,
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False

    tags = [event[0] for event in timeline]
    # La phrase reçue AVANT la panne a bien été jouée.
    assert ("tts_synthesize", "Bonjour !") in timeline
    assert ("player_play", b"PCM:Bonjour !", 22050) in timeline
    # speaking_stop est publié MALGRÉ l'erreur, PUIS idle() (correctif du
    # 2026-09-13, cf. DÉCISION/CORRECTIF en tête de module) : sans lui,
    # l'expression "parle" (loop:true côté robot) resterait à s'agiter
    # indéfiniment après un tour cassé, aucun JSON d'émotion n'ayant jamais
    # été vu (tour abandonné avant flush()) pour la remplacer.
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes[-2] == RosMessage(ANIMATION, json.dumps(False))
    assert publishes[-1] == RosMessage(FACE, json.dumps("stop"))
    # Ce qui est déjà en file finit AVANT que la bouche s'arrête et que le tour rende la main (T246).
    assert timeline.index(("player_drain",)) < timeline.index(("publish", SPEAKING_STOP))
    assert tags[-1] == "mic_start"
    # Le tour est rangé dans l'historique quoi qu'il arrive (la demande de David y reste).
    assert engine._brain.tours_clos == 1


# --------------------------------------------------------------------------
# Rattrapage visage en fin de réplique (2026-09-13, "la bouche n'est pas
# raccord avec la parole" -- David, cf. DÉCISION/CORRECTIF en tête de module).
# C'est le test ci-dessous (sans émotion finale) qui aurait attrapé le bug :
# emotion(None) renvoie une liste vide, donc AUCUN publish sur le topic face
# ne partait après speaking_stop() -- l'expression "parle" (loop:true côté
# robot) restait à s'agiter indéfiniment pendant toute l'écoute suivante.
# --------------------------------------------------------------------------

def test_tour_nominal_sans_emotion_publie_idle_en_rattrapage(timeline):
    frames, events = _speech_frames_and_events()

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=["Salut."],  # aucun JSON d'émotion
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    # ORDRE : idle() part APRÈS speaking_stop(), jamais avant -- sinon
    # l'animation "parle" encore en cours réécraserait le visage neutre.
    assert publishes[-2] == RosMessage(ANIMATION, json.dumps(False))  # speaking_stop
    assert publishes[-1] == RosMessage(FACE, json.dumps("stop"))  # idle()


def test_tour_nominal_avec_emotion_ne_publie_pas_idle_en_plus(timeline):
    # Une émotion EST exploitée par le LLM : elle doit être publiée telle
    # quelle, JAMAIS écrasée par un idle() superflu juste après (le rattrapage
    # ne doit se déclencher QUE quand emotion() n'a rien produit).
    frames, events = _speech_frames_and_events()

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=['Salut. {"emotion": "happy"}'],
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes[-2] == RosMessage(ANIMATION, json.dumps(False))  # speaking_stop
    assert publishes[-1] == RosMessage(FACE, json.dumps("joie"))  # emotion happy -> joie, PAS idle()


# --------------------------------------------------------------------------
# Flux micro mort en cours d'écoute : abandon propre, pas d'exception.
# --------------------------------------------------------------------------

def test_flux_micro_mort_abandonne_le_tour_proprement(timeline, caplog):
    # Une seule trame puis plus rien (read_frame() renverra None ensuite) :
    # aucun speech_start n'est jamais atteint.
    frames = [b"f0"]
    vad_events = [None]

    engine = _make_engine(
        timeline, frames=frames, vad_events=vad_events,
        stt_text="jamais utilisé", brain_deltas=["jamais utilisé"],
    )
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    tags = [event[0] for event in timeline]
    assert "publish" not in tags  # même thinking() n'est pas atteint ici
    assert "stt_transcribe" not in tags
    assert tags == ["mic_start", "mic_start"]  # start initial + restart sur flux mort
    # L'incident est VISIBLE dans les logs (le premier test réel a montré
    # qu'une boucle micro-mort silencieuse est indiagnosticable en direct).
    assert any("micro mort" in record.message for record in caplog.records)


# --------------------------------------------------------------------------
# Filtre de texte STT exploitable : au moins 2 caractères alphanumériques
# (whisper transcrit le bruit pur en ponctuation, cf. has_usable_text).
# --------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    (None, False),
    ("", False),
    ("a", False),                    # 1 seul alphanumérique
    ("... ... ... ...", False),      # bruit transcrit en ponctuation pure
    (" ?! . ", False),
    ("ça", True),                    # 2 alphanumériques (accentué compris)
    ("Salut Didier !", True),
    ("a1", True),
    # Fantômes du STT distant (T41) : phrase entière seulement.
    ("Thank you.", False),
    ("Yeah.", False),
    ("There you go.", False),
    ("Sous-titres réalisés par la communauté d'Amara.org", False),
    ("Merci.", True),
    ("Oui.", True),
    ("Thank you, Didier, avance.", True),
    ("Allez, go.", True),
    ("Stop.", True),
    # Alphabet non latin (T167, séance du 25/12) : jeté ; un mot étranger dans une phrase française, non.
    ("Продолжение следует...", False),
    ("اشتركوا في القناة", False),
    ("ご視聴ありがとうございました", False),
    ("Didier, tu connais le mot привет ?", True),
    ("Où est l'œuvre, là-bas ?", True),
    ("13", True),
])
def test_has_usable_text(text, expected):
    assert has_usable_text(text) is expected


# --------------------------------------------------------------------------
# Mode interactif (toggle chat on/off, cf. chat_node) : en pause, AUCUN tour
# ne démarre et le micro est maintenu coupé ; une coupure micro volontaire
# (OFF pendant l'écoute) n'est PAS traitée comme un incident.
# --------------------------------------------------------------------------

def test_run_forever_en_pause_ne_lance_aucun_tour_et_coupe_le_micro(timeline):
    engine = _make_engine(
        timeline, frames=[b"f0"], vad_events=[None],
        stt_text="jamais utilisé", brain_deltas=["jamais utilisé"],
    )
    stop_event = threading.Event()
    enabled = threading.Event()  # baissé = mode interactif désactivé

    thread = threading.Thread(
        target=engine.run_forever, args=(stop_event, enabled), daemon=True)
    try:
        thread.start()
        time.sleep(0.05)  # laisse la boucle de pause tourner quelques cycles
        stop_event.set()
        thread.join(timeout=2.0)
        assert not thread.is_alive()
    finally:
        stop_event.set()
        _cleanup_beeps(engine)

    tags = [event[0] for event in timeline]
    # Aucun tour n'a démarré (pas de mic_start = pas de run_once) ; le micro
    # a été activement maintenu coupé pendant la pause.
    assert "mic_start" not in tags
    assert "mic_stop" in tags


def test_micro_coupe_volontairement_pas_de_restart_ni_warning(timeline, caplog):
    # Coupure volontaire : l'interrupteur est BAISSÉ au moment où le flux
    # micro meurt (scénario toggle OFF pendant l'écoute, cf.
    # chat_node._on_chat_cmd qui fait mic.stop()).
    engine = _make_engine(
        timeline, frames=[b"f0"], vad_events=[None],
        stt_text="jamais utilisé", brain_deltas=["jamais utilisé"],
    )
    engine._enabled = threading.Event()  # posé normalement par run_forever

    try:
        with caplog.at_level("INFO", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    tags = [event[0] for event in timeline]
    # PAS de restart micro : il doit rester coupé pendant toute la pause.
    assert tags == ["mic_start"]  # uniquement le start initial du tour
    # Pas de warning « micro mort » : ce n'est pas un incident.
    assert not any(record.levelname == "WARNING" for record in caplog.records)


# --------------------------------------------------------------------------
# Topic d'état du chat (`on_state`, lot D0 outillage — cf.
# dadou_robot_ros/docs/etude-declenchement-conversation.md §6.1/§6.2 : l'état
# listening/thinking/speaking/off est consommé par la régie, le
# télédiagnostic et le futur engagement_node). Dédup interne testée ici, pas
# seulement câblée : c'est le contrat qui protège un abonné ROS d'un flot de
# messages identiques (pause à 5 Hz, speaking republié par Sentence).
# --------------------------------------------------------------------------

def test_tour_complet_emet_la_sequence_d_etats_avec_dedup_speaking(timeline):
    # Deux Sentences dans la réponse (cf. deltas) : "speaking" ne doit
    # apparaître qu'UNE SEULE FOIS dans la séquence malgré les deux
    # publications de speaking_start (dédup interne de _set_state).
    frames, events = _speech_frames_and_events()
    deltas = ['Salut. Comment ça va ? {"emotion": "neutral"}']
    states = []

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=deltas, on_state=states.append,
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    assert states == ["listening", "thinking", "speaking", "listening"]


def test_tour_abandonne_stt_inexploitable_n_emet_jamais_speaking(timeline):
    frames, events = _speech_frames_and_events()
    states = []

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="a", brain_deltas=["ne doit jamais être utilisé"],
        on_state=states.append,
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    assert states == ["listening", "thinking", "listening"]
    assert "speaking" not in states


def test_callback_on_state_qui_leve_ne_casse_pas_le_tour(timeline, caplog):
    # Un on_state qui plante à CHAQUE appel ne doit jamais empêcher le tour
    # de se terminer normalement (try/except de _set_state) -- seule la
    # notification d'état est perdue, jamais le tour de conversation.
    frames, events = _speech_frames_and_events()
    deltas = ['Salut. {"emotion": "neutral"}']

    def on_state(_state):
        raise RuntimeError("callback on_state cassé (test)")

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=deltas, on_state=on_state,
    )
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True  # le tour est allé jusqu'au bout malgré le callback cassé
    assert any("on_state" in record.message for record in caplog.records)


def test_initial_state_emis_par_le_moteur_et_deduplique_au_premier_tour(timeline):
    # L'état initial est émis PAR LE MOTEUR à la construction (chat_node lui
    # passe initial_state="listening" pour que le topic latché ait une valeur
    # avant même le premier tour) — et la dédup absorbe le "listening" que
    # run_once() re-signale ensuite : UN SEUL "listening" en tête de séquence,
    # jamais de doublon sur le topic. Fige aussi l'interdit de revue : c'est
    # le constructeur qui amorce _last_state, pas un écrivain extérieur.
    frames, events = _speech_frames_and_events()
    deltas = ['Salut. {"emotion": "neutral"}']
    states = []

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=deltas, on_state=states.append,
        initial_state="listening",
    )
    try:
        assert states == ["listening"]  # émis dès la construction
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    assert states == ["listening", "thinking", "speaking", "listening"]


def test_run_forever_pause_off_emis_une_seule_fois(timeline):
    # Plusieurs itérations de la boucle d'attente (0,2 s) pendant la pause :
    # "off" ne doit être notifié qu'UNE SEULE FOIS grâce à la dédup, pas à
    # chaque tour de boucle.
    engine = _make_engine(
        timeline, frames=[b"f0"], vad_events=[None],
        stt_text="jamais utilisé", brain_deltas=["jamais utilisé"],
    )
    states = []
    engine._on_state = states.append
    stop_event = threading.Event()
    enabled = threading.Event()  # baissé = mode interactif désactivé

    thread = threading.Thread(
        target=engine.run_forever, args=(stop_event, enabled), daemon=True)
    try:
        thread.start()
        time.sleep(0.5)  # laisse plusieurs cycles d'attente de 0,2 s tourner
        stop_event.set()
        thread.join(timeout=2.0)
        assert not thread.is_alive()
    finally:
        stop_event.set()
        _cleanup_beeps(engine)

    assert states == ["off"]


# --------------------------------------------------------------------------
# Gate « source audio vivante » (half-duplex élargi, lot du 2026-08-30, cf.
# dadou_robot_ros/docs/etude-declenchement-conversation.md §10) — contrat de
# tests fixé par §10.8 : les trames bloquées n'atteignent jamais la VAD, un
# blocage en pleine phrase jette l'énoncé partiel, gate=None laisse le
# comportement strictement inchangé, et le micro redémarre avec le gate
# amorcé (arm_tail) après drain(). La vraie décision de blocage (niveaux,
# écrêtage, maintien...) est testée indépendamment côté
# test_live_audio_gate.py -- ici on ne teste QUE le câblage.
# --------------------------------------------------------------------------

def test_trame_bloquee_par_le_gate_n_atteint_jamais_la_vad(timeline):
    # 3 trames, celle du MILIEU est bloquée : la VAD ne doit voir QUE les
    # deux autres (feed_calls == 2, jamais 3) -- "faux VAD compteur" demandé
    # par la spec (§10.8).
    frames = [b"f0", b"f1", b"f2"]
    vad = FakeVad([None, None])
    gate = FakeGate(timeline, blocked_sequence=[False, True, False])

    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=FakeMic(timeline, frames),
        vad=vad,
        stt=FakeStt(timeline, "jamais utilisé"),
        brain=FakeBrain(timeline, ["jamais utilisé"]),
        tts=FakeTts(timeline),
        player=FakePlayer(timeline),
        publish=_make_publish(timeline),
        gate=gate,
    )
    try:
        result = engine._listen_for_utterance()
    finally:
        _cleanup_beeps(engine)

    assert result is None  # frames épuisées sans qu'aucune parole ne démarre
    assert vad.feed_calls == 2  # PAS 3 : la trame bloquée n'a jamais atteint feed()
    # La trame bloquée est quand même vue par le gate lui-même (3 appels).
    gate_calls = [event for event in timeline if event[0] == "gate_feed"]
    assert len(gate_calls) == 3


def test_blocage_en_pleine_phrase_jette_l_enonce_partiel(timeline):
    # Un premier speech_start démarre un énoncé (f0, f1 accumulées), puis le
    # gate bloque EN PLEIN MILIEU (f2) : l'énoncé partiel doit être jeté (pas
    # de recollage), le pré-roll purgé et la VAD réarmée -- un DEUXIÈME
    # speech_start légitime (f3, f4) doit repartir de zéro.
    frames = [b"f0", b"f1", b"f2", b"f3", b"f4"]
    vad_events = [
        VadEvent(kind="speech_start", preroll_frames=2),  # f0
        None,                                              # f1 (mi-phrase)
        VadEvent(kind="speech_start", preroll_frames=2),  # f3 (nouveau départ)
        VadEvent(kind="speech_end", reason="silence"),    # f4
    ]
    gate = FakeGate(timeline, blocked_sequence=[False, False, True, False, False])

    engine = _make_engine(
        timeline, frames=frames, vad_events=vad_events,
        stt_text="peu importe", brain_deltas=["peu importe {\"emotion\": \"neutral\"}"],
        gate=gate,
    )
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)

    # Le STT reçoit UNIQUEMENT le pré-roll + f4 du SECOND énoncé -- si le
    # partiel (PREROLL+f1) n'avait pas été jeté, ces octets se retrouveraient
    # concaténés ou dédoublés dans les octets transmis.
    assert ("stt_transcribe", b"PREROLLf4", 16000) in timeline
    tags = [event[0] for event in timeline]
    assert tags.count("mic_purge_preroll") == 1  # une seule trame bloquée
    assert tags.count("vad_reset") == 1


def test_gate_none_laisse_le_chemin_gate_totalement_inerte(timeline):
    # gate=None (défaut) : AUCUNE méthode liée au gate ne doit jamais être
    # sollicitée -- clause de réversibilité du lot (§10.5 : "les tests
    # existants restent verts sans y toucher"). Vérifié ici en profondeur
    # (pas seulement par l'absence de régression sur les tests existants)
    # avec un mic/VAD qui LÈVENT si frame_peak/purge_preroll/reset sont
    # appelés malgré tout.
    class PoisonedMic(FakeMic):
        def frame_peak(self, frame):
            raise AssertionError("frame_peak appelé alors que gate=None")

        def purge_preroll(self):
            raise AssertionError("purge_preroll appelé alors que gate=None")

    class PoisonedVad(FakeVad):
        def reset(self):
            raise AssertionError("vad.reset() appelé alors que gate=None")

    frames, events = _speech_frames_and_events()
    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=PoisonedMic(timeline, frames),
        vad=PoisonedVad(events),
        stt=FakeStt(timeline, "salut"),
        brain=FakeBrain(timeline, ['Salut. {"emotion": "neutral"}']),
        tts=FakeTts(timeline),
        player=FakePlayer(timeline),
        publish=_make_publish(timeline),
        beeps_pcm=BEEPS_PCM, beeps_rate=BEEPS_RATE, refresh_ms=REFRESH_MS,
        dead_mic_backoff_s=0.0,
        # gate et show_audio_active volontairement OMIS (défaut None).
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True  # le tour s'est déroulé normalement malgré les pièges


def test_apres_drain_le_micro_redemarre_avec_le_gate_amorce(timeline):
    # arm_tail() DOIT être appelé juste AVANT le mic_start final qui relance
    # l'écoute après que Didier a fini de parler (§10.5 : "dans les DEUX
    # sorties de _speak_reply") -- chemin nominal (succès, après drain()).
    frames, events = _speech_frames_and_events()
    gate = FakeGate(timeline, blocked_sequence=[False, False, False])

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=['Salut. {"emotion": "neutral"}'],
        gate=gate,
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    tags = [event[0] for event in timeline]
    final_mic_start = tags.index("mic_start", 1)  # le restart, pas le start initial
    assert tags[final_mic_start - 1] == "gate_arm_tail"


def test_apres_une_erreur_llm_le_micro_redemarre_aussi_avec_le_gate_amorce(timeline):
    # Même exigence que ci-dessus, sur l'AUTRE sortie de _speak_reply (celle
    # de l'exception) : la queue acoustique doit être armée avant de réécouter.
    frames, events = _speech_frames_and_events()
    gate = FakeGate(timeline, blocked_sequence=[False, False, False])

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=["Bonjour ! "], brain_raises=True,
        gate=gate,
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    tags = [event[0] for event in timeline]
    final_mic_start = tags.index("mic_start", 1)
    assert tags[final_mic_start - 1] == "gate_arm_tail"


def test_show_audio_active_est_transmis_au_gate_a_chaque_trame(timeline):
    # show_audio_active est un CALLABLE réévalué à chaque frame (pas un bool
    # figé, cf. docstring de ConversationEngine.__init__) : sa valeur de
    # retour doit se retrouver telle quelle dans le show_audio passé à
    # gate.feed().
    frames = [b"f0", b"f1"]
    gate = FakeGate(timeline, blocked_sequence=[False, False])

    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=FakeMic(timeline, frames),
        vad=FakeVad([None, None]),
        stt=FakeStt(timeline, "jamais utilisé"),
        brain=FakeBrain(timeline, ["jamais utilisé"]),
        tts=FakeTts(timeline),
        player=FakePlayer(timeline),
        publish=_make_publish(timeline),
        gate=gate, show_audio_active=lambda: True,
    )
    try:
        engine._listen_for_utterance()
    finally:
        _cleanup_beeps(engine)

    gate_calls = [event for event in timeline if event[0] == "gate_feed"]
    assert len(gate_calls) == 2
    assert all(call[3] is True for call in gate_calls)


# --------------------------------------------------------------------------
# Vumètre web + latences par tour (2026-09-13, demande de David en séance —
# cf. docstring de module OBSERVABILITÉ). Mêmes clauses de réversibilité que
# le gate ci-dessus : gate/show_audio_active/on_meter/on_timing restent
# indépendants les uns des autres, on_meter/on_timing=None (déjà le défaut de
# TOUS les tests précédents de ce fichier, jamais modifiés) prouve que le
# reste de la suite couvre déjà "sans les kwargs, rien ne change".
# --------------------------------------------------------------------------

def test_on_meter_appele_pour_chaque_trame_avec_blocage_gate(timeline):
    # 3 trames, celle du MILIEU bloquée par le gate : on_meter doit être
    # notifié pour LES TROIS (contrairement à la VAD qui n'en voit que 2, cf.
    # test_trame_bloquee_par_le_gate_n_atteint_jamais_la_vad) -- c'est
    # justement ce blocage que le vumètre web doit pouvoir montrer en direct.
    frames = [b"f0", b"f1", b"f2"]
    vad = FakeVad([None, None])
    gate = FakeGate(timeline, blocked_sequence=[False, True, False])
    meter_calls = []

    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=FakeMic(timeline, frames),
        vad=vad,
        stt=FakeStt(timeline, "jamais utilisé"),
        brain=FakeBrain(timeline, ["jamais utilisé"]),
        tts=FakeTts(timeline),
        player=FakePlayer(timeline),
        publish=_make_publish(timeline),
        gate=gate,
        on_meter=lambda level, peak, blocked, in_speech:
            meter_calls.append((level, peak, blocked, in_speech)),
    )
    try:
        engine._listen_for_utterance()
    finally:
        _cleanup_beeps(engine)

    assert len(meter_calls) == 3  # une notification par trame LUE, pas par trame VUE par la VAD
    assert [call[2] for call in meter_calls] == [False, True, False]


def test_on_meter_sans_gate_blocked_toujours_false(timeline):
    # gate=None (comportement historique, cf. clause de réversibilité) :
    # on_meter reste utilisable seul, blocked vaut toujours False -- il n'y a
    # simplement personne pour jeter une trame.
    frames, events = _speech_frames_and_events()
    meter_calls = []

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=['Salut. {"emotion": "neutral"}'],
        on_meter=lambda level, peak, blocked, in_speech:
            meter_calls.append((level, peak, blocked, in_speech)),
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    assert len(meter_calls) == 3  # les 3 trames de _speech_frames_and_events()
    assert all(call[2] is False for call in meter_calls)


def test_callback_on_meter_qui_leve_ne_casse_pas_le_tour(timeline, caplog):
    # Le vumètre est un outil de confort, jamais un signal de sécurité (cf.
    # docstring de module) : un on_meter qui plante à CHAQUE trame ne doit
    # jamais empêcher le tour de se terminer normalement.
    frames, events = _speech_frames_and_events()

    def failing_meter(level, peak, blocked, in_speech):
        raise RuntimeError("vumètre cassé (test)")

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=['Salut. {"emotion": "neutral"}'],
        on_meter=failing_meter,
    )
    try:
        with caplog.at_level("DEBUG", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True  # le tour est allé jusqu'au bout malgré le callback cassé
    assert any("on_meter" in record.message for record in caplog.records)


def test_on_timing_appele_une_fois_par_tour_nominal(timeline):
    # UNE SEULE notification par tour, même si la réponse contient plusieurs
    # Sentence (donc plusieurs synthèses/lectures) -- seul le PREMIER jalon de
    # chaque sorte compte pour la latence perçue.
    frames, events = _speech_frames_and_events()
    timing_calls = []

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=['Salut. Comment ça va ? {"emotion": "neutral"}'],
        on_timing=lambda timing: timing_calls.append(timing),
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    assert len(timing_calls) == 1
    timing = timing_calls[0]
    assert timing["abandoned"] is False
    assert timing["stt_text"] == "salut"
    # Tous les jalons sont atteints dans un tour nominal : aucun ne doit
    # rester None (cf. docstring de module -- None = "jamais atteint").
    assert timing["stt_ms"] >= 0.0
    assert timing["llm_first_ms"] is not None and timing["llm_first_ms"] >= 0.0
    assert timing["audio_first_ms"] is not None and timing["audio_first_ms"] >= 0.0
    assert timing["total_ms"] is not None and timing["total_ms"] >= 0.0


def test_on_timing_abandoned_sur_stt_inexploitable(timeline):
    # Réplique EXACTE du contrat documenté en tête de module : STT
    # inexploitable -> abandoned=True, champs AVAL (après le STT) à None.
    frames, events = _speech_frames_and_events()
    timing_calls = []

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="... ...", brain_deltas=["jamais utilisé"],
        on_timing=lambda timing: timing_calls.append(timing),
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    assert len(timing_calls) == 1
    timing = timing_calls[0]
    assert timing["abandoned"] is True
    assert timing["stt_text"] == "... ..."
    assert timing["stt_ms"] >= 0.0  # le STT, lui, a bien tourné
    assert timing["llm_first_ms"] is None
    assert timing["audio_first_ms"] is None
    assert timing["total_ms"] is None


def test_on_timing_abandoned_sur_erreur_llm(timeline):
    # Extension du contrat documenté (cf. commentaire de _speak_reply) : une
    # panne LLM/TTS EST aussi la fin d'un tour, donc notifiée -- ici la panne
    # survient AVANT toute Sentence (aucun delta ne contient de frontière de
    # phrase), les jalons aval restent donc None comme sur l'abandon STT.
    frames, events = _speech_frames_and_events()
    timing_calls = []

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        # "Bonjour" SANS terminateur de phrase (contrairement au delta du
        # test test_erreur_llm_publie_quand_meme_speaking_stop) : aucune
        # frontière de phrase n'est encore vue quand l'exception part, donc
        # aucune Sentence n'est jamais émise -- condition nécessaire pour
        # tester le cas "jalons aval jamais atteints".
        stt_text="salut", brain_deltas=["Bonjour"], brain_raises=True,
        on_timing=lambda timing: timing_calls.append(timing),
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    assert len(timing_calls) == 1
    timing = timing_calls[0]
    assert timing["abandoned"] is True
    assert timing["llm_first_ms"] is None
    assert timing["audio_first_ms"] is None
    assert timing["total_ms"] is None


def test_on_timing_jamais_appele_si_flux_micro_mort_avant_le_stt(timeline):
    # Un tour qui n'atteint jamais le STT (flux micro mort en cours d'écoute)
    # n'a rien à mesurer -- cf. docstring de run_once : ce chemin ne doit
    # JAMAIS déclencher on_timing (pas de notification à moitié remplie).
    timing_calls = []

    engine = _make_engine(
        timeline, frames=[], vad_events=[],
        stt_text="jamais utilisé", brain_deltas=["jamais utilisé"],
        on_timing=lambda timing: timing_calls.append(timing),
    )
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    assert timing_calls == []


def test_callback_on_timing_qui_leve_ne_casse_pas_le_tour(timeline, caplog):
    # Même exigence que pour on_meter/on_state : un tableau de bord cassé ne
    # doit jamais rendre Didier muet.
    frames, events = _speech_frames_and_events()

    def failing_timing(_timing):
        raise RuntimeError("console de diagnostic cassée (test)")

    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="salut", brain_deltas=['Salut. {"emotion": "neutral"}'],
        on_timing=failing_timing,
    )
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True  # le tour est allé jusqu'au bout malgré le callback cassé
    assert any("on_timing" in record.message for record in caplog.records)


# --------------------------------------------------------------------------
# Régie du chat (lot R3 « Chantiers », 2026-10-14 — dadou_robot_ros/docs/
# etude-repetition-simulee.md §13.6, cf. docstring de module RÉGIE de
# didier_vision.ai.conversation) : texte tapé sans micro ni STT, pannes deaf/garble/
# delay/mute/phantom, consigne en second message system, transcript. Les
# bornes de StageState (plafond, péremption) sont testées dans test_stage.py ;
# ici on teste le CÂBLAGE dans le tour. Les pannes sont armées avec
# time.monotonic() : c'est l'horloge que le moteur lit.
# --------------------------------------------------------------------------

PARLE = RosMessage(ANIMATION, json.dumps("parle"), time_ms=REFRESH_MS)
THINKING = RosMessage(FACE, json.dumps("reflechit"))
IDLE = RosMessage(FACE, json.dumps("stop"))
SPEAKING_STOP = RosMessage(ANIMATION, json.dumps(False))
JOIE = RosMessage(FACE, json.dumps("joie"))


class FakeStageBrain(FakeBrain):
    """FakeBrain qui accepte `extra_system` (consigne de régie) et le note à
    part, dans l'ordre des appels — la timeline garde le même tuple
    ("brain_stream_reply", texte) que les tests historiques.
    `**kwargs` (metteur en scène, lot P ; état du corps) : situation/direction/corps notés dans
    `calls` (un dict par appel, avec `mode`) pour les tests qui les lisent."""

    def __init__(self, timeline, deltas, raise_error=False):
        super().__init__(timeline, deltas, raise_error=raise_error)
        self.extra_systems = []
        self.calls = []

    def tour(self, user_text, *, mode=outils.HUMAIN, extra_system=None, **kwargs):
        self.extra_systems.append(extra_system)
        self.calls.append(dict(kwargs, user_text=user_text, extra_system=extra_system, mode=mode))
        return super().tour(user_text, mode=mode, direction=kwargs.get("direction"))


class FakeMicAvecRegie(FakeMic):
    """FakeMic qui appelle `on_read(n)` (n = numéro de lecture, à partir de 1)
    AVANT de rendre la trame : simule un callback chat_node qui pousse un
    texte pendant que le moteur écoute (thread rclpy.spin en vrai)."""

    def __init__(self, timeline, frames, on_read):
        super().__init__(timeline, frames)
        self._on_read = on_read
        self._reads = 0

    def read_frame(self):
        self._reads += 1
        self._on_read(self._reads)
        return super().read_frame()


def _make_stage_engine(timeline, stage, *, brain_deltas, frames=(), vad_events=(),
                       stt_text="jamais utilisé", mic=None, on_state=None,
                       on_transcript=None, on_timing=None, dead_mic_backoff_s=0.0,
                       on_move=None, on_reflect=None, move_task=None):
    """Factory dédiée aux tests de régie (la factory historique reste
    intacte) : renvoie (engine, brain) pour lire brain.extra_systems.
    `move_task` : tâche en cours (lot M4), None par défaut."""
    brain = FakeStageBrain(timeline, brain_deltas)
    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=mic if mic is not None else FakeMic(timeline, frames),
        vad=FakeVad(vad_events, timeline=timeline),
        stt=FakeStt(timeline, stt_text),
        brain=brain,
        tts=FakeTts(timeline),
        player=FakePlayer(timeline),
        publish=_make_publish(timeline),
        beeps_pcm=BEEPS_PCM,
        beeps_rate=BEEPS_RATE,
        refresh_ms=REFRESH_MS,
        dead_mic_backoff_s=dead_mic_backoff_s,
        on_state=on_state,
        on_timing=on_timing,
        stage=stage,
        on_transcript=on_transcript,
        on_move=on_move,
        on_reflect=on_reflect,
        move_task=move_task,
    )
    return engine, brain


def _transcript_recorder():
    lines = []
    return lines, lambda role, text: lines.append((role, text))


def test_texte_tape_servi_sans_micro_ni_stt(timeline):
    stage = StageState()
    stage.push_text("bonjour Didier")
    states = []
    lines, on_transcript = _transcript_recorder()
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=['Salut. {"emotion": "happy"}'],
        on_state=states.append, on_transcript=on_transcript)
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    # Pas de mic_start en tête, pas de STT : le micro est coupé (il tournait
    # peut-être depuis la fin du tour précédent), puis le tour se joue comme
    # après un STT.
    assert timeline == [
        ("mic_stop",),
        ("publish", THINKING),
        ("player_play_async_raw", engine._beeps_path),
        ("brain_stream_reply", "bonjour Didier"),
        ("publish", PARLE),
        ("tts_synthesize", "Salut."),
        ("player_play", b"PCM:Salut.", 22050),
        ("player_drain",),
        ("publish", SPEAKING_STOP),
        ("publish", JOIE),
        ("mic_start",),
    ]
    assert states == ["thinking", "speaking", "listening"]
    assert lines == [("david", "bonjour Didier"), ("didier", "Salut.")]
    assert stage.has_text() is False


def test_texte_tape_pendant_l_ecoute_l_interrompt(timeline):
    stage = StageState()
    frames, events = _speech_frames_and_events()

    def on_read(n):
        if n == 3:  # en pleine phrase : f1 a déclenché speech_start
            stage.push_text("tu m'entends ?")

    mic = FakeMicAvecRegie(timeline, frames, on_read)
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=["Oui."], frames=frames, vad_events=events,
        stt_text="ne doit jamais être transcrit", mic=mic)
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    tags = [event[0] for event in timeline]
    # L'énoncé PARTIEL (pré-roll + f1) est jeté : jamais transcrit.
    assert "stt_transcribe" not in tags
    # Écoute interrompue : micro coupé + VAD ramenée en IDLE, puis le texte
    # est servi (second mic_stop = anti-larsen de _serve_typed_text,
    # idempotent sur le vrai MicCapture).
    assert timeline[:5] == [
        ("mic_start",),
        ("mic_stop",),
        ("vad_reset",),
        ("mic_stop",),
        ("publish", THINKING),
    ]
    assert ("brain_stream_reply", "tu m'entends ?") in timeline


def test_texte_tape_avec_micro_coupe_n_est_pas_un_micro_mort(timeline, caplog):
    # read_frame() rend None (flux coupé) alors qu'un texte attend déjà dans
    # la file : le texte est servi, pas de faux « micro mort ».
    stage = StageState()

    def on_read(n):
        if n == 1:
            stage.push_text("allô ?")

    mic = FakeMicAvecRegie(timeline, [], on_read)  # read_frame() -> None
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=["Oui."], mic=mic)
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    assert ("brain_stream_reply", "allô ?") in timeline
    assert not any("micro mort" in record.message for record in caplog.records)


def test_backoff_micro_mort_sonde_la_file_au_lieu_de_dormir(timeline, monkeypatch):
    stage = StageState()
    sleeps = []

    def fake_sleep(seconds):
        sleeps.append(seconds)
        stage.push_text("le micro est mort, mais moi je tape")

    monkeypatch.setattr(conversation_module.time, "sleep", fake_sleep)
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=["Je t'entends."], dead_mic_backoff_s=5.0)
    try:
        first = engine.run_once()   # micro mort : backoff écourté par le texte
        second = engine.run_once()  # le texte est servi au tour suivant
    finally:
        _cleanup_beeps(engine)

    assert first is False
    # UN SEUL pas de sondage (STAGE_POLL_S = 0,05 s), jamais le sleep(5.0)
    # aveugle de l'historique.
    assert sleeps == [0.05]
    assert second is True
    assert ("brain_stream_reply", "le micro est mort, mais moi je tape") in timeline


def test_panne_deaf_abandonne_le_tour_comme_un_stt_inexploitable(timeline, caplog):
    stage = StageState()
    stage.set_fault("deaf", {}, 20000, time.monotonic())
    frames, events = _speech_frames_and_events()
    states = []
    lines, on_transcript = _transcript_recorder()
    engine, brain = _make_stage_engine(
        timeline, stage, brain_deltas=["ne doit jamais être utilisé"], frames=frames,
        vad_events=events, stt_text="raconte une blague",
        on_state=states.append, on_transcript=on_transcript)
    try:
        with caplog.at_level("INFO", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is False
    tags = [event[0] for event in timeline]
    assert "stt_transcribe" in tags          # le STT a tourné…
    assert "brain_stream_reply" not in tags  # …mais Didier n'a rien « entendu »
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes == [THINKING, IDLE]
    assert tags[-1] == "mic_start"
    assert states == ["listening", "thinking", "listening"]
    assert lines == []  # aucune ligne de transcript : rien n'a été compris
    assert any("panne deaf" in record.message for record in caplog.records)


def test_panne_garble_remplace_le_texte_compris(timeline):
    stage = StageState(rng=random.Random(42))
    stage.set_fault("garble", {}, 30000, time.monotonic())
    frames, events = _speech_frames_and_events()
    lines, on_transcript = _transcript_recorder()
    timings = []
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=["Astérix ? Jamais entendu parler."], frames=frames,
        vad_events=events, stt_text="raconte une blague",
        on_transcript=on_transcript, on_timing=timings.append)
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    garbled = "Sous-titres réalisés par la communauté d'Amara.org"  # graine 42
    assert ("brain_stream_reply", garbled) in timeline
    assert ("brain_stream_reply", "raconte une blague") not in timeline
    # Transcript = ce que Didier a COMPRIS ; la console de diagnostic, elle,
    # garde la vérité technique du STT.
    assert lines[0] == ("david", garbled)
    assert timings[0]["stt_text"] == "raconte une blague"


def test_panne_garble_tire_dans_params_texts(timeline):
    stage = StageState()
    stage.set_fault("garble", {"texts": ["Tu as dit banane ?"]}, 30000, time.monotonic())
    stage.push_text("tu as dit quoi ?")
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=["Banane."])
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert ("brain_stream_reply", "Tu as dit banane ?") in timeline


def test_panne_delay_dort_avant_le_llm_pendant_les_bips(timeline, monkeypatch):
    stage = StageState()
    stage.set_fault("delay", {"delay_ms": 6000}, 40000, time.monotonic())
    monkeypatch.setattr(conversation_module.time, "sleep",
                        lambda seconds: timeline.append(("sleep", seconds)))
    frames, events = _speech_frames_and_events()
    states = []
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=['Euh… oui. {"emotion": "neutral"}'], frames=frames,
        vad_events=events, stt_text="tu es lent", on_state=states.append)
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    tags = [event[0] for event in timeline]
    assert ("sleep", 6.0) in timeline
    assert tags.count("sleep") == 1
    # APRÈS le STT et les bips, AVANT l'appel LLM.
    assert tags.index("player_play_async_raw") < tags.index("sleep")
    assert tags.index("stt_transcribe") < tags.index("sleep") < tags.index("brain_stream_reply")
    # L'état reste "thinking" pendant le sommeil (pas d'état intermédiaire).
    assert states == ["listening", "thinking", "speaking", "listening"]


def test_panne_mute_texte_sans_voix(timeline):
    stage = StageState()
    stage.set_fault("mute", {}, 20000, time.monotonic())
    stage.push_text("chante-moi quelque chose")
    lines, on_transcript = _transcript_recorder()
    engine, _brain = _make_stage_engine(
        timeline, stage,
        brain_deltas=['Salut. *rit* Comment ça va ? {"emotion": "happy"}'],
        on_transcript=on_transcript)
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    tags = [event[0] for event in timeline]
    assert "tts_synthesize" not in tags
    assert "player_play" not in tags
    # Tout le reste joue normalement : bouche, didascalie, émotion finale.
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes == [THINKING, PARLE, JOIE, PARLE, SPEAKING_STOP, JOIE]
    assert lines == [("david", "chante-moi quelque chose"),
                     ("didier", "Salut."), ("didier", "Comment ça va ?")]


def test_consigne_transmise_au_brain_puis_levee(timeline):
    stage = StageState()
    stage.set_instruction("Tu es amoureux du lampadaire.", time.monotonic())
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=["Qu'il est beau."])
    try:
        stage.push_text("on avance ?")
        engine.run_once()
        stage.set_instruction("", time.monotonic())
        stage.push_text("et maintenant ?")
        engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert brain.extra_systems == ["Tu es amoureux du lampadaire.", None]
    assert brain.modes == ["humain", "humain"]


def test_phantom_servi_comme_un_enonce_entendu(timeline):
    stage = StageState()
    stage.set_fault("phantom", {"text": "Sous-titres réalisés par la communauté d'Amara.org"},
                    1000, time.monotonic())
    lines, on_transcript = _transcript_recorder()
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=["Merci à eux."], on_transcript=on_transcript)
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    assert lines[0] == ("david", "Sous-titres réalisés par la communauté d'Amara.org")
    assert stage.fault(time.monotonic()) == ("pass", {})


def test_transcript_sans_stage_et_appel_brain_historique(timeline):
    # on_transcript est indépendant de `stage` ; sans stage, le brain est
    # appelé SANS extra_system (FakeBrain historique ne l'accepte même pas).
    frames, events = _speech_frames_and_events()
    lines, on_transcript = _transcript_recorder()
    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=FakeMic(timeline, frames), vad=FakeVad(events, timeline=timeline),
        stt=FakeStt(timeline, "salut"), brain=FakeBrain(timeline, ["Salut. Ça va ?"]),
        tts=FakeTts(timeline), player=FakePlayer(timeline), publish=_make_publish(timeline),
        refresh_ms=REFRESH_MS, dead_mic_backoff_s=0.0, on_transcript=on_transcript,
    )
    assert engine.run_once() is True
    assert lines == [("david", "salut"), ("didier", "Salut."), ("didier", "Ça va ?")]


def test_callback_on_transcript_qui_leve_ne_casse_pas_le_tour(timeline, caplog):
    stage = StageState()
    stage.push_text("salut")

    def failing_transcript(_role, _text):
        raise RuntimeError("page scène cassée (test)")

    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=['Salut. {"emotion": "neutral"}'],
        on_transcript=failing_transcript)
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    assert ("tts_synthesize", "Salut.") in timeline
    assert any("on_transcript" in record.message for record in caplog.records)


def test_erreur_stt_abandonne_le_tour_sans_tuer_le_moteur(timeline):
    """Une exception du STT (22/10 : PyAV 19 vs faster-whisper 1.2.1) ne doit
    PAS remonter de run_once : le tour est abandonné comme un STT
    inexploitable (thinking puis idle, micro relancé), le LLM n'est jamais
    appelé, et le tour SUIVANT se déroule normalement — sans cette garde, le
    thread run_forever mourait et Didier restait sourd jusqu'au redémarrage."""
    frames, events = _speech_frames_and_events()
    engine = _make_engine(
        timeline, frames=frames, vad_events=events,
        stt_text="jamais utilisé", brain_deltas=["ne doit jamais être utilisé"],
    )
    engine._stt = FakeSttQuiLeve(timeline)
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert result is False
    tags = [event[0] for event in timeline]
    assert "stt_transcribe" in tags
    assert "brain_stream_reply" not in tags
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes == [
        RosMessage(FACE, json.dumps("reflechit")),
        RosMessage(FACE, json.dumps("stop")),  # idle() : le visage ne reste pas sur « réfléchit »
    ]
    # Le micro est relancé pour le tour suivant (mic_start APRÈS mic_stop).
    assert tags.index("mic_stop") < len(tags) - 1 - tags[::-1].index("mic_start")


# --------------------------------------------------------------------------
# Mouvement à la voix (lots I1, M1-M3, S1, S4-a) : un geste est l'OUTIL de la réponse 1
# (outils.Geste). Le moteur le traduit en demande du contrat chat_move (origine « david », sauf
# s_arreter = « didier »), la publie sur on_move, attend la réponse du corps (au plus
# ATTENTE_CORPS_S), donne la phrase du contrat à `tour.resultat`, puis lit la réponse qui la
# raconte. La traduction fine (valeurs, bornes) est testée dans test_outils.py ; ici, ce que le
# MOTEUR en fait.
# --------------------------------------------------------------------------

# Les demandes telles que on_move les reçoit : GRAVÉES (la chaîne que le régisseur décode).
ANNEAUX = {"cmd": "aller_voir", "objet": "anneaux", "origine": "david", "n": 1}
TOURNE_DROITE = {"cmd": "tourner", "angle_deg": -90, "origine": "david", "n": 1}
AVANCE_UN = {"cmd": "avancer", "metres": 1, "origine": "david", "n": 1}
TOUR_GAUCHE = {"cmd": "tour_de", "objet": "poubelle_tri", "sens": "gauche", "origine": "david", "n": 1}
REGARDE_DROITE = {"angle_deg": -60, "hold_ms": 4000}
# Les gestes de MISE EN MOUVEMENT (soumis à la barrière des stops tardifs et au verrou de la garde)
# avec la demande publiée.
GESTES_DE_MARCHE = [
    pytest.param(outils.Geste("repartir", {}), GO_DAVID, id="repartir"),
    pytest.param(outils.Geste("aller_voir", {"objet": "anneaux"}), ANNEAUX, id="aller_voir"),
    pytest.param(outils.Geste("tourner", {"cote": "droite"}), TOURNE_DROITE, id="tourner"),
    pytest.param(outils.Geste("avancer", {"metres": 1}), AVANCE_UN, id="avancer"),
]


def _geste_puis_dire(nom, dire='Voilà. {"emotion": "happy"}', **entree):
    """Le script d'un tour de geste : le geste, puis la réplique qui raconte la réponse du corps."""
    return Reponses([outils.Geste(nom, entree), [dire]])


def _tour_geste(timeline, reponses, *, on_move=None, reponse_du_corps=None,
                stt_text="avance"):
    """Un tour humain complet joué sur `reponses` -> (résultat de run_once, moteur).
    `reponse_du_corps` : payload que le « corps » renvoie dès que la demande est publiée."""
    frames, events = _speech_frames_and_events()
    publie = on_move
    if reponse_du_corps is not None:
        def publie(cmd):
            if on_move is not None:
                on_move(cmd)
            # Appariée à la demande publiée (C3) : le corps répond à CE geste.
            engine.note_reponse_corps(dict(reponse_du_corps, demande=cmd))
    engine = _make_engine(timeline, frames=frames, vad_events=events, stt_text=stt_text,
                          brain_deltas=reponses, on_move=publie)
    try:
        return engine.run_once(), engine
    finally:
        _cleanup_beeps(engine)


def test_repartir_emet_un_go_de_david_une_fois(timeline):
    ordres = []
    result, engine = _tour_geste(timeline, _geste_puis_dire("repartir", "On y va. {\"emotion\": \"happy\"}"),
                                 on_move=ordres.append)
    assert result is True
    assert ordres == [GO_DAVID]
    # Rien ne répond : la bouche le sait (jamais « accepté » par défaut).
    assert engine._brain.resultats == [RESULTAT_SANS_REPONSE]
    # L'émotion de la réplique joue toujours.
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes[-1] == RosMessage(FACE, json.dumps("joie"))


def test_la_demande_part_avant_toute_parole_et_la_replique_suit_le_resultat(timeline):
    # Un tour de geste ne parle pas avant la réponse du corps : la demande est publiée AVANT la
    # première synthèse, la réplique ne vient qu'après le résultat de l'outil.
    result, engine = _tour_geste(
        timeline, _geste_puis_dire("aller_voir", "J'y vais !", objet="anneaux"),
        on_move=_move_dans_la_timeline(timeline))
    assert result is True
    tags = _tags(timeline)
    assert timeline.index(("move", ANNEAUX)) < tags.index("tts_synthesize")
    assert engine._brain.resultats == [RESULTAT_SANS_REPONSE]
    assert ("tts_synthesize", "J'y vais !") in timeline


@pytest.mark.parametrize("reponse, attendu", [
    ({"effect": "accepted", "name": "anneaux"}, RESULTAT_PARTI),
    ({"effect": "refused", "reason": "corps_sur"},
     "Refusé : ta sécurité te retient : tu ne peux pas avancer là."),
    ({"effect": "deja_face"}, "Fait : tu lui fais déjà face : rien n'a bougé, et c'est normal.")])
def test_le_resultat_du_geste_est_la_reponse_du_corps(timeline, reponse, attendu):
    ordres = []
    result, engine = _tour_geste(timeline, _geste_puis_dire("aller_voir", objet="anneaux"),
                                 on_move=ordres.append, reponse_du_corps=reponse)
    assert result is True
    assert ordres == [ANNEAUX]
    assert engine._brain.resultats == [attendu]


def test_s_arreter_emet_un_stop_de_didier_sans_attendre_le_corps(timeline):
    ordres = []
    result, engine = _tour_geste(timeline, _geste_puis_dire("s_arreter"), on_move=ordres.append)
    assert result is True
    assert ordres == [STOP_DIDIER]
    assert engine._brain.resultats == [RESULTAT_ARRETE]


def test_sans_geste_rien_n_est_appele(timeline):
    ordres = []
    result, engine = _tour_geste(timeline, ['Salut. {"emotion": "happy"}'], on_move=ordres.append)
    assert result is True
    assert ordres == []
    assert engine._brain.resultats == []
    assert engine._brain.modes == [outils.HUMAIN]


def test_on_move_none_aucun_effet(timeline):
    # Mouvement à la voix désactivé : le geste ne publie rien, sans erreur ; le tour va au bout.
    result, engine = _tour_geste(timeline, _geste_puis_dire("repartir"), on_move=None)
    assert result is True
    assert engine._brain.resultats == [RESULTAT_SANS_REPONSE]
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes[-1] == RosMessage(FACE, json.dumps("joie"))


def test_on_move_qui_leve_ne_casse_pas_le_tour(timeline, caplog):
    def on_move(_cmd):
        raise RuntimeError("publisher cassé (test)")

    with caplog.at_level("ERROR", logger="didier_vision.ai.conversation"):
        result, _engine = _tour_geste(timeline, _geste_puis_dire("repartir", 'On y va. {"emotion": "happy"}'),
                                      on_move=on_move)
    assert result is True
    assert ("tts_synthesize", "On y va.") in timeline
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes[-2:] == [SPEAKING_STOP, JOIE]   # le tour s'est fini normalement
    assert any("on_move" in record.message for record in caplog.records)


def test_geste_part_meme_pendant_une_panne_mute(timeline):
    stage = StageState()
    stage.set_fault("mute", {}, 20000, time.monotonic())
    stage.push_text("repars")
    ordres = []
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=_geste_puis_dire("repartir"), on_move=ordres.append)
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert "tts_synthesize" not in [event[0] for event in timeline]   # la voix est coupée…
    assert ordres == [GO_DAVID]                                         # …pas les jambes


@pytest.mark.parametrize("nom, entree, refus", [
    ("avancer", {"metres": -2}, "Refusé : tu ne sais pas reculer."),
    ("avancer", {"metres": 12}, "Refusé : c'est plus que ce que ton corps sait faire en un geste."),
    ("tourner", {"cote": "derriere"}, "Refusé : la demande est incompréhensible."),
    ("aller_voir", {"objet": "   "}, "Refusé : la demande est incompréhensible.")])
def test_geste_illisible_n_est_jamais_publie_et_son_refus_est_le_resultat(
        timeline, nom, entree, refus):
    ordres = []
    result, engine = _tour_geste(timeline, _geste_puis_dire(nom, **entree), on_move=ordres.append)
    assert result is True
    assert ordres == []
    assert engine._brain.resultats == [refus]


# --- Les demandes publiées, au format du contrat chat_move ----------------------------------

def test_aller_voir_emis_au_format_du_contrat(timeline):
    ordres = []
    result, _engine = _tour_geste(timeline, _geste_puis_dire("aller_voir", objet="anneaux"),
                                  on_move=ordres.append)
    assert result is True
    assert ordres == [ANNEAUX]
    # Payload publié par chat_node (json.dumps de l'intention) : GRAVÉ, c'est la chaîne que le
    # régisseur décode.
    assert json.dumps(ordres[0]) == '{"cmd": "aller_voir", "objet": "anneaux", "origine": "david", "n": 1}'


def test_aller_voir_garde_la_casse(timeline):
    # La résolution (minuscules, accents, articles) est l'affaire du régisseur.
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("aller_voir", objet="La Grue"), on_move=ordres.append)
    assert ordres == [{"cmd": "aller_voir", "objet": "La Grue", "origine": "david", "n": 1}]


def test_tourner_vers_emis_au_format_du_contrat(timeline):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("tourner_vers", objet="anneaux"), on_move=ordres.append)
    assert ordres == [{"cmd": "tourner_vers", "objet": "anneaux", "origine": "david", "n": 1}]


@pytest.mark.parametrize("cote, angle", [("un_peu_gauche", 30), ("un_peu_droite", -30),
                                        ("gauche", 90), ("droite", -90), ("demi_tour", 180)])
def test_tourner_emis_au_format_du_contrat(timeline, cote, angle):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("tourner", cote=cote), on_move=ordres.append)
    assert ordres == [{"cmd": "tourner", "angle_deg": angle, "origine": "david", "n": 1}]


def test_tourner_payload_publie_grave(timeline):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("tourner", cote="droite"), on_move=ordres.append)
    assert json.dumps(ordres[0]) == '{"cmd": "tourner", "angle_deg": -90, "origine": "david", "n": 1}'


@pytest.mark.parametrize("metres", [1, 0.5, 5, 2.25])
def test_avancer_emis_au_format_du_contrat(timeline, metres):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("avancer", metres=metres), on_move=ordres.append)
    assert ordres == [{"cmd": "avancer", "metres": metres, "origine": "david", "n": 1}]


def test_avancer_payload_publie_grave(timeline):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("avancer", metres=1.5), on_move=ordres.append)
    assert json.dumps(ordres[0]) == '{"cmd": "avancer", "metres": 1.5, "origine": "david", "n": 1}'


@pytest.mark.parametrize("sens", ["gauche", "droite"])
def test_faire_le_tour_emis_au_format_du_contrat(timeline, sens):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("faire_le_tour", objet="poubelle_tri", sens=sens),
                on_move=ordres.append)
    assert ordres == [{"cmd": "tour_de", "objet": "poubelle_tri", "sens": sens, "origine": "david", "n": 1}]


def test_faire_le_tour_payload_publie_grave(timeline):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("faire_le_tour", objet="poubelle_tri", sens="gauche"),
                on_move=ordres.append)
    assert ordres == [TOUR_GAUCHE]
    assert json.dumps(ordres[0]) == (
        '{"cmd": "tour_de", "objet": "poubelle_tri", "sens": "gauche", "origine": "david", "n": 1}')


# --- « Regarder » : une pause au sélecteur, seul auteur du regard demandé (S4-b, T100) ---------

@pytest.mark.parametrize("cible, cote", [("gauche", "gauche"), ("droite", "droite"), ("devant", "devant"),
                                         ("moi", "personne")])
def test_regarder_un_cote_est_une_pause_avec_son_cote(timeline, cible, cote):
    ordres = []
    result, _engine = _tour_geste(timeline, _geste_puis_dire("regarder", cible=cible), on_move=ordres.append)
    assert result is True
    assert ordres == [dict(PAUSE_DAVID, cote=cote)]      # la tête, c'est le sélecteur qui la tourne
    assert [e[1] for e in timeline if e[0] == "publish"][-1] == JOIE


def test_regarder_un_objet_nomme_est_une_pause_avec_son_objet(timeline):
    ordres = []
    _tour_geste(timeline, _geste_puis_dire("regarder", cible="anneaux"), on_move=ordres.append)
    assert ordres == [{"cmd": "pause", "origine": "david", "objet": "anneaux", "n": 1}]


PIVOT_GRUE = {"cmd": "tourner_vers", "objet": "grue", "id": "carte/grue", "origine": "david"}


def test_regarder_derriere_lui_le_pivot_est_suivi_comme_un_geste(timeline):
    # T95 : le sélecteur répond à la pause par un pivot (réponse « accepted » + geste) ; la bouche
    # le dit parti, pas fini (MoveTask le suit jusqu'à sa fin : test suivant).
    result, engine = _tour_geste(timeline, _geste_puis_dire("regarder", cible="grue"), on_move=lambda _c: None,
                                 reponse_du_corps={"effect": "accepted", "geste": PIVOT_GRUE})
    assert result is True
    assert engine._brain.resultats == [
        "Parti : ton corps pivote pour lui faire face ; ta caméra, sur ton buste, le verra à la fin. Ce n'est pas fait : tu sauras la suite."]


def test_regarder_derriere_lui_ouvre_la_tache_du_pivot(timeline):
    task = MoveTask()
    frames, events = _speech_frames_and_events()
    engine = _make_engine(timeline, frames=frames, vad_events=events, stt_text="regarde la grue",
                          brain_deltas=_geste_puis_dire("regarder", cible="grue"),
                          on_move=lambda cmd: engine.note_reponse_corps(
                              {"demande": cmd, "effect": "accepted", "geste": PIVOT_GRUE, "source": "jeu"}))
    engine._move_task = task
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert task.is_open() and task._gesture == PIVOT_GRUE


def test_c2_pivot_accepte_pendant_un_autre_geste_n_est_pas_perdu(timeline):
    """Relecture Fable de S4-b (C2) : un geste est en vol quand « regarde la grue » donne un pivot.
    Comme chat_node, la réponse du jeu passe par note_reponse_corps PUIS MoveTask.on_reply, et le
    régisseur accepte le pivot aussitôt (avant le réveil du tour). Avant : le pivot n'était noté
    qu'au réveil, l'« accepted » du régisseur était jeté (autre geste en vol) et 8 s plus tard
    « ton geste n'a PAS eu lieu ». Mutation : noter le pivot dans _faire_geste -> rouge."""
    task = MoveTask()
    avant = {"cmd": "avancer", "metres": 1.0, "origine": "david", "n": 7}
    task.gesture_emitted("avance", False, 0.0, gesture=avant)

    def corps(cmd):
        jeu = {"demande": cmd, "effect": "accepted", "geste": PIVOT_GRUE, "source": "jeu"}
        engine.note_reponse_corps(jeu)
        task.on_reply(jeu, 0.1)
        task.on_reply({"demande": PIVOT_GRUE, "effect": "accepted", "reason": None, "source": "director"}, 0.2)

    frames, events = _speech_frames_and_events()
    engine = _make_engine(timeline, frames=frames, vad_events=events, stt_text="regarde la grue",
                          brain_deltas=_geste_puis_dire("regarder", cible="grue"), on_move=corps)
    engine._move_task = task
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert (task._gesture, task._acked) == (PIVOT_GRUE, True)
    assert task.check_ack(1e9) is None                  # pas de « n'a PAS eu lieu »


def test_regarder_la_pause_obtient_la_phrase_du_corps(timeline):
    result, engine = _tour_geste(
        timeline, _geste_puis_dire("regarder", cible="droite"), on_move=lambda _c: None,
        reponse_du_corps={"effect": "accepted"})
    assert result is True
    assert engine._brain.resultats == [
        "Fait : tu t'arrêtes un instant et tu tournes la tête ; ta caméra est sur ton buste, tu n'en vois pas plus. Ta route reprendra d'elle-même."]


# --------------------------------------------------------------------------
# Metteur en scène intérieur (lot P, 2026-10-23, dadou_robot_ros/docs/
# spec-metteur-en-scene.md) : arrêt d'urgence vocal AVANT le LLM, tableau de
# situation relu à chaque tour, tour spontané pendant un silence, demande de
# réflexion par le champ `demande_au_regisseur` de `dire`.
# --------------------------------------------------------------------------

SPONTANE = "(Silence. Personne ne te parle : c'est à toi de relancer la scène.)"


def test_texte_user_du_tour_spontane_grave():
    assert conversation_module.SPONTANEOUS_USER_TEXT == SPONTANE
    assert conversation_module.SPONTANEOUS_MIN_SILENCE_S == 3.0


# --- P1 : arrêt d'urgence vocal ---------------------------------------------

def _move_dans_la_timeline(timeline):
    return lambda cmd: timeline.append(("move", cmd))


def test_urgence_emise_avant_le_llm_puis_le_tour_continue(timeline):
    frames, events = _speech_frames_and_events()
    engine = _make_engine(timeline, frames=frames, vad_events=events,
                          stt_text="Didier, stop !",
                          brain_deltas=['Bon, bon, je m\'arrête. {"emotion": "neutral"}'],
                          on_move=_move_dans_la_timeline(timeline))
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    tags = [event[0] for event in timeline]
    # L'intention part APRÈS le STT et AVANT le premier appel LLM…
    assert timeline.index(("move", STOP_DAVID)) < tags.index("brain_stream_reply")
    assert tags.index("stt_transcribe") < timeline.index(("move", STOP_DAVID))
    # …une seule fois, et le tour va jusqu'au bout (Didier joue l'arrêt).
    assert timeline.count(("move", STOP_DAVID)) == 1
    assert ("brain_stream_reply", "Didier, stop !") in timeline
    assert ("tts_synthesize", "Bon, bon, je m'arrête.") in timeline


def test_urgence_avant_la_ligne_david_du_transcript(timeline):
    stage = StageState()
    stage.push_text("Arrête !")
    engine, _brain = _make_stage_engine(
        timeline, stage, brain_deltas=["D'accord."],
        on_move=_move_dans_la_timeline(timeline))
    engine._on_transcript = lambda role, text: timeline.append(("transcript", role, text))
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert (timeline.index(("move", STOP_DAVID))
            < timeline.index(("transcript", "david", "Arrête !"))
            < [e[0] for e in timeline].index("brain_stream_reply"))


def test_phrase_avec_contexte_ne_declenche_pas_l_urgence(timeline, caplog):
    ordres = []
    frames, events = _speech_frames_and_events()
    engine = _make_engine(timeline, frames=frames, vad_events=events,
                          stt_text="Arrête de râler", brain_deltas=["Je ne râle pas."],
                          on_move=ordres.append)
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert ordres == []
    assert not any("URGENCE" in record.message for record in caplog.records)


def test_urgence_puis_s_arreter_du_llm_emet_deux_fois(timeline):
    # Le régisseur est idempotent (hold republié) : pas de dédup ici. Lot S1 : le premier
    # est l'ordre de David (mot d'arrêt), le second la proposition du LLM (outil s_arreter).
    ordres = []
    _tour = _make_engine(timeline, frames=_speech_frames_and_events()[0],
                         vad_events=_speech_frames_and_events()[1], stt_text="Stop !",
                         brain_deltas=_geste_puis_dire("s_arreter", 'Je stoppe. {"emotion": "neutral"}'),
                         on_move=ordres.append)
    try:
        assert _tour.run_once() is True
    finally:
        _cleanup_beeps(_tour)
    assert ordres == [STOP_DAVID, STOP_DIDIER]


def test_urgence_avec_on_move_qui_leve_le_tour_continue(timeline, caplog):
    def on_move(_cmd):
        raise RuntimeError("publisher cassé (test)")

    frames, events = _speech_frames_and_events()
    engine = _make_engine(timeline, frames=frames, vad_events=events, stt_text="Halte !",
                          brain_deltas=['Halte. {"emotion": "neutral"}'], on_move=on_move)
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            result = engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert result is True
    assert ("brain_stream_reply", "Halte !") in timeline
    assert ("tts_synthesize", "Halte.") in timeline
    messages = [record.message for record in caplog.records]
    assert "ARRÊT D'URGENCE vocal : 'Halte !'" in messages
    assert any("on_move" in message for message in messages)


def test_urgence_sans_on_move_loggue_non_transmis(timeline, caplog):
    # Révisé le 23/10 : sans régisseur (vrai robot), l'arrêt vocal n'agit
    # pas — le log doit le DIRE (sinon un essai réel ferait croire l'inverse).
    frames, events = _speech_frames_and_events()
    engine = _make_engine(timeline, frames=frames, vad_events=events, stt_text="Stop !",
                          brain_deltas=["Bien."])
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert [record.message for record in caplog.records] == [
        "ARRÊT D'URGENCE vocal entendu mais NON transmis "
        "(mouvement à la voix désactivé) : 'Stop !'"]


def test_urgence_testee_sur_le_stt_avant_la_panne_garble(timeline):
    # Revue adversariale du 23/10 (I3) : l'urgence est testée sur ce que le
    # STT a VRAIMENT produit, AVANT garble — la panne simule l'incompréhension
    # de la conversation, jamais la surdité à l'urgence. Avant : « Stop ! »
    # garblé en contresens n'arrêtait pas Didier.
    stage = StageState()
    stage.set_fault("garble", {"texts": ["Tu as dit banane ?"]}, 30000, time.monotonic())
    stage.push_text("Stop !")
    lines, on_transcript = _transcript_recorder()
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=["Banane ?"],
                                        on_move=_move_dans_la_timeline(timeline),
                                        on_transcript=on_transcript)
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    # L'intention part AVANT le LLM, qui reçoit quand même le contresens.
    assert timeline.count(("move", STOP_DAVID)) == 1
    assert (timeline.index(("move", STOP_DAVID))
            < timeline.index(("brain_stream_reply", "Tu as dit banane ?")))
    assert lines[0] == ("david", "Tu as dit banane ?")


def test_contresens_garble_qui_ressemble_a_un_stop_n_arrete_pas(timeline):
    # Corollaire (I3) : seul l'énoncé ENTENDU compte — un contresens tiré par
    # la régie n'invente pas un ordre que personne n'a crié.
    stage = StageState()
    stage.set_fault("garble", {"texts": ["Arrête-toi !"]}, 30000, time.monotonic())
    stage.push_text("Bonjour Didier")
    ordres = []
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=["Quoi ?"],
                                        on_move=ordres.append)
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert ordres == []
    assert ("brain_stream_reply", "Arrête-toi !") in timeline


def test_urgence_transmise_sous_panne_deaf_puis_enonce_jete(timeline):
    # Revue adversariale du 23/10 (I3), réécrit (gravait l'inverse) : sous
    # panne deaf, l'intention stop PART, puis l'énoncé est jeté comme avant
    # (aucun LLM, aucune ligne de transcript, idle puis micro relancé).
    stage = StageState()
    stage.set_fault("deaf", {}, 30000, time.monotonic())
    stage.push_text("Stop !")
    lines, on_transcript = _transcript_recorder()
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=["jamais"],
                                        on_move=_move_dans_la_timeline(timeline),
                                        on_transcript=on_transcript)
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert timeline.count(("move", STOP_DAVID)) == 1
    assert "brain_stream_reply" not in [event[0] for event in timeline]
    assert lines == []
    assert timeline.index(("move", STOP_DAVID)) < timeline.index(("publish", IDLE))
    assert timeline[-1] == ("mic_start",)


# --- P2 : tableau de situation relu à chaque tour ---------------------------

def test_situation_transmise_au_brain(timeline):
    stage = StageState()
    stage.set_situation("Une dame en rouge à ta droite.", time.monotonic())
    stage.push_text("Tu vois quelqu'un ?")
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=["Oui."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == [{"user_text": "Tu vois quelqu'un ?", "extra_system": None,
                            "situation": "Une dame en rouge à ta droite.", "direction": None,
                            "corps": None, "mode": "humain"}]


def test_situation_perimee_n_est_pas_transmise(timeline):
    stage = StageState()
    stage.set_situation("Deux enfants devant toi.", time.monotonic() - 5.1)
    stage.push_text("Et maintenant ?")
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=["Rien."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["situation"] is None


# --- P3 : tour spontané -----------------------------------------------------

class FakeClock:
    """Horloge monotone simulée, avancée par le micro (cf. FakeMicHorloge) :
    chaque lecture de trame « dure » `step` secondes."""

    def __init__(self, start=100.0):
        self.t = start

    def monotonic(self):
        return self.t


class FakeMicHorloge(FakeMic):
    """FakeMic qui avance l'horloge de `step` s à CHAQUE read_frame (y
    compris quand le flux est épuisé -> None : micro coupé par chat OFF)."""

    def __init__(self, timeline, frames, clock, step):
        super().__init__(timeline, frames)
        self._clock = clock
        self._step = step

    def read_frame(self):
        self._clock.t += self._step
        return super().read_frame()


@pytest.fixture
def clock(monkeypatch):
    # On remplace la référence `time` DU MODULE conversation seulement (pas le
    # module time global) : le moteur lit cette horloge, le reste du process non.
    fake = FakeClock()
    monkeypatch.setattr(conversation_module, "time",
                        type("FakeTime", (), {"monotonic": staticmethod(fake.monotonic),
                                              "sleep": staticmethod(lambda _s: None)}))
    return fake


def _spontane_engine(timeline, stage, clock, *, frames, vad_events=(), step=1.0,
                     stt_text="jamais utilisé", brain_deltas=("Alors, on y va ?",)):
    mic = FakeMicHorloge(timeline, frames, clock, step)
    return _make_stage_engine(timeline, stage, brain_deltas=list(brain_deltas), frames=frames,
                              vad_events=vad_events, stt_text=stt_text, mic=mic)


def test_tour_spontane_servi_en_silence_apres_3_s(timeline, clock):
    stage = StageState()
    stage.push_prompt("Demande à la dame en rouge si elle connaît le Titan.", clock.t)
    states = []
    lines, on_transcript = _transcript_recorder()
    engine, brain = _spontane_engine(timeline, stage, clock,
                                     frames=[b"f0", b"f1", b"f2", b"f3", b"f4"])
    engine._on_state = states.append
    engine._on_transcript = on_transcript
    try:
        result = engine.run_once()
    finally:
        _cleanup_beeps(engine)

    assert result is True
    # 3 trames lues (t = +1, +2, +3 s) : servi à la 3e, pas avant.
    assert engine._mic._frames == [b"f3", b"f4"]
    # Micro coupé + VAD remise à zéro, puis thinking SANS bips, puis la réplique.
    assert timeline == [
        ("mic_start",),
        ("mic_stop",),
        ("vad_reset",),
        ("mic_stop",),
        ("publish", THINKING),
        ("brain_stream_reply", SPONTANE),
        ("publish", PARLE),
        ("tts_synthesize", "Alors, on y va ?"),
        ("player_play", b"PCM:Alors, on y va ?", 22050),
        ("player_drain",),
        ("publish", SPEAKING_STOP),
        ("publish", IDLE),
        ("mic_start",),
    ]
    assert brain.calls[0]["direction"] == "Demande à la dame en rouge si elle connaît le Titan."
    assert brain.modes == ["spontane"]
    assert states == ["listening", "thinking", "speaking", "listening"]
    # Pas de ligne "david" : personne n'a parlé.
    assert lines == [("didier", "Alors, on y va ?")]
    assert stage.pop_prompt(clock.t) is None   # consommé


def test_tour_spontane_non_servi_avant_3_s_d_ecoute(timeline, clock):
    stage = StageState()
    stage.push_prompt("Relance.", clock.t)
    # 2 trames (t = +1, +2 s) puis flux épuisé (t = +3 s, None) : l'écoute
    # n'a jamais atteint 3 s AVEC une trame.
    engine, brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1"])
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []
    assert stage.pop_prompt(clock.t) == "Relance."   # pas consommée pour rien


def test_un_bruit_ne_rompt_pas_le_silence_avant_un_tour_spontane(timeline, clock):
    # T297 : le 31/12, un bruit toutes les 2 s remettait les 3 s à zéro et la direction se périmait.
    stage = StageState()
    engine, brain = _spontane_engine(
        timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3", b"f4"], stt_text="",
        vad_events=[VadEvent(kind="speech_start", preroll_frames=1), VadEvent(kind="speech_end", reason="silence")])
    try:
        assert engine.run_once() is False       # le bruit, 2 s
        stage.push_prompt("Relance.", clock.t)
        assert engine.run_once() is True        # 2 s d'écoute (1,5 s au moins) : plus de 3 s sans parole en tout
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["direction"] == "Relance."


def test_une_longue_parole_incomprise_n_est_pas_un_bruit(timeline, clock, monkeypatch):
    # Quelqu'un parle une autre langue : le silence repart de la fin de sa phrase, il peut continuer.
    for duree_ms, servi in ((1999, True), (2000, False)):
        monkeypatch.setattr(conversation_module, "utterance_level", lambda *_, d=duree_ms: {"duree_ms": d, "crete": 900})
        stage = StageState()
        engine, _brain = _spontane_engine(
            timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"], stt_text="你好",
            vad_events=[VadEvent(kind="speech_start", preroll_frames=1), VadEvent(kind="speech_end", reason="silence")])
        try:
            assert engine.run_once() is False
            stage.push_prompt("Relance.", clock.t)
            assert engine.run_once() is servi       # 2 s d'écoute
        finally:
            _cleanup_beeps(engine)


def test_tour_spontane_jamais_quand_le_micro_est_coupe(timeline, clock):
    # Chat OFF : mic.stop() -> read_frame() rend None. Même avec 5 s
    # écoulées, aucune direction n'est servie (elle attendra ou se périmera).
    stage = StageState()
    stage.push_prompt("Relance.", clock.t)
    engine, brain = _spontane_engine(timeline, stage, clock, frames=[], step=5.0)
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []
    assert stage.pop_prompt(clock.t) == "Relance."


def test_tour_spontane_non_servi_pendant_que_quelqu_un_parle(timeline, clock):
    stage = StageState()
    stage.push_prompt("Relance.", clock.t)
    frames = [b"f0", b"f1", b"f2", b"f3", b"f4", b"f5"]
    events = [VadEvent(kind="speech_start", preroll_frames=2), None, None, None, None,
              VadEvent(kind="speech_end", reason="silence")]
    engine, brain = _spontane_engine(timeline, stage, clock, frames=frames,
                                     vad_events=events, stt_text="je te parle")
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    # La parole de David est servie, pas la direction (6 s d'écoute pourtant).
    assert brain.calls[0]["user_text"] == "je te parle"
    assert brain.calls[0]["direction"] is None
    # Réécrit (revue adversariale du 23/10, I7) : l'énoncé de David a VIDÉ
    # l'emplacement — la direction, calculée avant, ne sera pas jouée après.
    assert stage.pop_prompt(clock.t) is None


def test_tour_spontane_perime_n_est_pas_servi(timeline, clock):
    stage = StageState()
    stage.push_prompt("Vieille direction.", clock.t - 5.5)   # âgée de 8,5 s à la 3e trame
    engine, brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2"])
    try:
        assert engine.run_once() is False   # flux épuisé, rien servi
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []
    assert stage.pop_prompt(clock.t) is None   # jetée


def test_tour_spontane_sous_panne_mute_sans_voix(timeline, clock):
    stage = StageState()
    stage.set_fault("mute", {}, 20000, clock.t)
    stage.push_prompt("Relance.", clock.t)
    engine, _brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2"])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert "tts_synthesize" not in [event[0] for event in timeline]


# --- P4 : demande de réflexion ----------------------------------------------

def _tour_reflechir(timeline, deltas, on_reflect, stage=None):
    if stage is None:
        stage = StageState()
    stage.push_text("Va demander à la dame en rouge si elle connaît le Titan")
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=deltas,
                                        on_reflect=on_reflect)
    try:
        return engine.run_once()
    finally:
        _cleanup_beeps(engine)


def test_reflechir_appelle_on_reflect(timeline):
    demandes = []
    assert _tour_reflechir(
        timeline, ['Hmm. *réfléchit* {"emotion": "neutral", '
                   '"demande_au_regisseur": " Demander le Titan à la dame en rouge. "}'],
        demandes.append) is True
    assert demandes == ["Demander le Titan à la dame en rouge."]


@pytest.mark.parametrize("valeur", ['""', '"   "', "null", "42", '["x"]', "true"])
def test_reflechir_vide_ou_non_chaine_ignore(timeline, valeur):
    demandes = []
    assert _tour_reflechir(
        timeline, ['Bof. {"emotion": "neutral", "demande_au_regisseur": ' + valeur + '}'],
        demandes.append) is True
    assert demandes == []


def test_sans_demande_au_regisseur_rien(timeline):
    demandes = []
    _tour_reflechir(timeline, ['Salut. {"emotion": "happy"}'], demandes.append)
    assert demandes == []


def test_reflechir_part_meme_sous_panne_mute(timeline):
    stage = StageState()
    stage.set_fault("mute", {}, 20000, time.monotonic())
    demandes = []
    assert _tour_reflechir(
        timeline, ['Je regarde. {"emotion": "neutral", "demande_au_regisseur": "Regarder."}'],
        demandes.append, stage=stage) is True
    assert "tts_synthesize" not in [event[0] for event in timeline]
    assert demandes == ["Regarder."]


def test_on_reflect_qui_leve_ne_casse_pas_le_tour(timeline, caplog):
    def on_reflect(_demande):
        raise RuntimeError("publisher cassé (test)")

    with caplog.at_level("ERROR", logger="didier_vision.ai.conversation"):
        result = _tour_reflechir(
            timeline, ['Hmm. {"emotion": "happy", "demande_au_regisseur": "Regarder."}'], on_reflect)
    assert result is True
    assert [e[1] for e in timeline if e[0] == "publish"][-2:] == [SPEAKING_STOP, JOIE]
    assert any("on_reflect" in record.message for record in caplog.records)


def test_tour_spontane_jamais_pendant_un_son_de_spectacle(timeline, clock):
    # Décision du 23/10 (revue du lot P) : une séquence joue du son → Didier
    # ne prend pas la parole de lui-même par-dessus, même après 3 s.
    stage = StageState()
    stage.push_prompt("Relance.", clock.t)
    engine, brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"])
    engine._show_audio_active = lambda: True
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []
    # Toujours en attente : elle sera servie après le son, ou se périmera.
    assert stage.pop_prompt(clock.t) == "Relance."


# --------------------------------------------------------------------------
# Revue adversariale du 23/10 : corrections B1 (jamais de "go" spontané), I7
# (un énoncé de David vide l'emplacement), M5 (écart minimal côté parole).
# --------------------------------------------------------------------------

def test_tour_spontane_n_ouvre_qu_un_tour_spontane_et_aucun_mouvement(timeline, clock, caplog):
    # B1 (bloquant, revue du 23/10) + lot S1 : un tour spontané ne met jamais Didier en mouvement ni
    # ne tourne sa tête. Depuis S4-a la garantie est de construction : le moteur ouvre un tour de
    # mode « spontane », qui n'offre que `dire` (llm_stream.Tour) ; rien ne passe par on_move (le
    # regard aussi, depuis S4-b), et le tour va au bout.
    stage = StageState()
    stage.push_prompt("Reprends la route.", clock.t)
    ordres = []
    engine, brain = _spontane_engine(
        timeline, stage, clock, frames=[b"f0", b"f1", b"f2"],
        brain_deltas=['On repart ! {"emotion": "happy"}'])
    engine._on_move = ordres.append
    try:
        with caplog.at_level("WARNING", logger="didier_vision.ai.conversation"):
            assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.modes == ["spontane"]
    assert ordres == []
    assert brain.resultats == []
    assert caplog.records == []
    # Le reste du tour est intact (la réplique est dite, l'émotion jouée).
    assert ("tts_synthesize", "On repart !") in timeline
    assert [e[1] for e in timeline if e[0] == "publish"][-1] == JOIE


def test_enonce_de_david_vide_l_emplacement_du_tour_spontane(timeline):
    # I7, scénario : la réflexion propose « demande-lui son prénom », David
    # le donne entre-temps — la direction ne doit pas être jouée APRÈS.
    stage = StageState()
    stage.push_prompt("Demande-lui son prénom.", time.monotonic())
    stage.push_text("Je m'appelle Marie.")
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=["Enchanté, Marie."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["direction"] is None
    assert stage.pop_prompt(time.monotonic()) is None


@pytest.mark.parametrize("dit, attendue", [("Alors ?", True), ("Stop !", False)])
def test_la_reponse_promise_se_dit_dans_la_replique_a_david(timeline, dit, attendue):
    """T225 : on parle à Didier avant qu'il ait donné sa réponse : il la donne là, sauf sur un arrêt."""
    stage = StageState()
    stage.push_prompt("Il s'appelle Titan.", time.monotonic(), due=True)
    stage.push_text(dit)
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=["Titan !"])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert ("« Il s'appelle Titan. »" in (brain.calls[0]["direction"] or "")) is attendue
    assert stage.pop_prompt(time.monotonic(), due=True) is None     # une fois, pas deux


def test_ecart_minimal_entre_deux_tours_spontanes_cote_parole(timeline, clock):
    # M5, scénario : un second éditeur de chat_prompt (ou un reflection_node
    # relancé, état perdu) pousse une direction juste après la précédente —
    # Didier enchaînait relance sur relance.
    assert conversation_module.SPONTANEOUS_MIN_GAP_S == 10.0
    stage = StageState()
    stage.push_prompt("Première relance.", clock.t)
    engine, brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2"])
    try:
        assert engine.run_once() is True               # servi à t = 103
        assert len(brain.calls) == 1
        # Trop tôt : 3 s de silence à t = 106, mais 3 s seulement depuis le
        # précédent — pas servie, et PAS consommée (elle reste, puis se périme).
        stage.push_prompt("Deuxième relance.", clock.t)
        engine._mic._frames = [b"g0", b"g1", b"g2"]
        assert engine.run_once() is False              # flux épuisé, rien servi
        assert len(brain.calls) == 1
        assert stage.pop_prompt(clock.t) == "Deuxième relance."
        # Pile 10 s après le précédent (t = 113) : servie.
        clock.t = 110.0
        stage.push_prompt("Troisième relance.", clock.t)
        engine._mic._frames = [b"h0", b"h1", b"h2"]
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert [c["direction"] for c in brain.calls] == ["Première relance.", "Troisième relance."]


# --------------------------------------------------------------------------
# Écoute GARDE pendant une réplique (2026-10-31, constaté en répétition
# simulée : « Stop ! » crié pendant que Didier parlait n'était jamais entendu,
# la route continuait d'avancer). Décision de David : pendant une réplique,
# Didier n'est interruptible QUE par un mot d'arrêt. Revue adversariale du
# 31/10 intégrée (B1, I1-I5, m1, m3). Les threads de la garde tournent pour
# de vrai : les fakes se synchronisent par threading.Event (bornés, jamais
# d'attente infinie en CI).
# --------------------------------------------------------------------------

WAIT_S = 2.0


def _wait_until(predicate, timeout=WAIT_S):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


class GuardMic(FakeMic):
    """Micro lu par le thread LECTEUR de la garde (le texte est tapé, l'écoute
    normale ne lit rien). Ne rend ses trames qu'une fois `release` levé (par
    défaut au premier play() : la garde entend David PENDANT que Didier
    parle ; `release_on_start` : dès l'ouverture). stop() simule l'EOF
    d'arecord. Options : `block_when_empty` (flux vivant mais silencieux
    jusqu'au stop), `endless` (trames sans fin), `gates` {n° de trame:
    Event} (trame n rendue seulement une fois l'Event levé)."""

    def __init__(self, timeline, frames, *, release_on_start=False, block_when_empty=False,
                 endless=False, gates=None):
        super().__init__(timeline, frames)
        self.release = threading.Event()
        self.reads = 0
        self._stopped = threading.Event()
        self._release_on_start = release_on_start
        self._block_when_empty = block_when_empty
        self._endless = endless
        self._gates = gates or {}

    def start(self):
        # Flux neuf : il ne rend rien tant que Didier n'a pas parlé (le
        # mic.stop() d'avant la réplique a levé `release`, cf. stop()).
        self._stopped.clear()
        if self._release_on_start:
            self.release.set()
        else:
            self.release.clear()
        super().start()

    def stop(self):
        self._stopped.set()
        self.release.set()
        super().stop()

    def read_frame(self):
        self.release.wait(timeout=WAIT_S)
        if self._stopped.is_set():
            return None
        if self._endless:
            time.sleep(0.005)
            return b"x"
        gate = self._gates.get(self.reads)
        if gate is not None:
            gate.wait(timeout=WAIT_S)
        if not self._frames and self._block_when_empty:
            self._stopped.wait(timeout=WAIT_S)
            return None
        frame = super().read_frame()
        if frame is not None:
            self.reads += 1
        return frame

    def purge_preroll(self):
        pass   # hors timeline : appelée par la fermeture de la garde


class GuardVad(FakeVad):
    """VAD de garde scriptée + trace des seuils adoptés."""

    floor_threshold = 1.3   # = VadConfig() : min_floor 1.0 × threshold_factor 1.3

    def __init__(self, events):
        super().__init__(events)
        self.adopted = []

    def adopt_threshold(self, threshold):
        self.adopted.append(threshold)


class GuardStt:
    """STT de la garde : rend `text` (ou lève si `raises`), le PREMIER appel
    attendant éventuellement `hold` (STT lent). `entered`/`returned` : jalons
    de synchronisation des tests."""

    def __init__(self, text="Stop !", raises=False, hold=None):
        self.text = text
        self.raises = raises
        self.hold = hold
        self.calls = []
        self.entered = threading.Event()
        self.returned = threading.Event()

    def transcribe(self, pcm, sample_rate):
        self.calls.append((pcm, sample_rate))
        first = not self.entered.is_set()
        self.entered.set()
        try:
            if first and self.hold is not None:
                self.hold.wait(timeout=WAIT_S)
            if self.raises:
                raise RuntimeError("STT de garde cassé (test)")
            return self.text
        finally:
            self.returned.set()


class SourcedStt(GuardStt):
    """GuardStt qui, comme FallbackStt, écrit `last_source` à chaque appel."""

    def __init__(self, text):
        super().__init__(text)
        self.last_source = "distant"

    def transcribe(self, pcm, sample_rate):
        self.last_source = "repli"
        return super().transcribe(pcm, sample_rate)


class InterruptiblePlayer(FakePlayer):
    """FakePlayer + interrupt() ; le premier play() lève `mic.release` (sauf
    `release_on_play=False`) ; `on_drain` : appelé dans drain()."""

    def __init__(self, timeline, mic, *, release_on_play=True, on_drain=None):
        super().__init__(timeline)
        self._mic = mic
        self._release_on_play = release_on_play
        self._on_drain = on_drain
        self.interrupted = threading.Event()

    def play(self, pcm, sample_rate):
        super().play(pcm, sample_rate)
        if self._release_on_play:
            self._mic.release.set()

    def drain(self):
        super().drain()
        if self._on_drain is not None:
            self._on_drain()

    def interrupt(self):
        self._timeline.append(("player_interrupt",))
        self.interrupted.set()


class HookTts(FakeTts):
    """FakeTts qui appelle hooks[texte]() PENDANT la synthèse de ce texte."""

    def __init__(self, timeline, hooks):
        super().__init__(timeline)
        self._hooks = hooks

    def synthesize(self, text):
        result = super().synthesize(text)
        hook = self._hooks.get(text)
        if hook is not None:
            hook()
        return result


class PausingBrain(FakeStageBrain):
    """Brain qui streame son PREMIER delta, puis attend `pause()` (borné)
    avant les suivants : laisse à la garde le temps d'agir en pleine réplique.
    `raise_after_pause` : panne LLM juste après la pause. `pause_avant_geste` : attente avant de
    rendre le premier geste du script (l'arrêt vocal tombe AVANT que le geste ne parte)."""

    def __init__(self, timeline, deltas, pause, raise_after_pause=False, pause_avant_geste=None):
        super().__init__(timeline, deltas)
        self.pause = pause
        self.raise_after_pause = raise_after_pause
        self.pause_avant_geste = pause_avant_geste


# Deux phrases d'une réplique `dire` (aucun geste : les gestes se scriptent par Reponses).
GUARD_DELTAS = ["Première phrase. ", 'Deuxième phrase. {"emotion": "happy"}']
# Le même tour, précédé d'un « repars » : le go part AVANT la parole (la bouche ne parle qu'après le
# résultat du geste).
GUARD_AVEC_GO = Reponses([outils.Geste("repartir", {}), GUARD_DELTAS])
# Une tranche : speech_start sur la 1re trame, speech_end sur la 3e.
GUARD_FRAMES = [b"g0", b"g1", b"g2"]
GUARD_EVENTS = [VadEvent(kind="speech_start", preroll_frames=2), None,
                VadEvent(kind="speech_end", reason="silence")]
START = VadEvent(kind="speech_start", preroll_frames=2)
END = VadEvent(kind="speech_end", reason="silence")


def _guard_engine(timeline, *, stt, pause=lambda: None, on_move, guard=True,
                  mic=None, events=GUARD_EVENTS, player=None, tts=None,
                  raise_after_pause=False, stage=None, deltas=GUARD_DELTAS,
                  main_threshold=7.5, pause_avant_geste=None, coupe_parole=False):
    if stage is None:
        stage = StageState()
    stage.push_text("Raconte-moi la rue.")
    mic = mic if mic is not None else GuardMic(timeline, GUARD_FRAMES)
    main_vad = FakeVad([])
    main_vad.threshold = main_threshold   # seuil calibré de l'écoute normale
    guard_vad = GuardVad(events)
    player = player if player is not None else InterruptiblePlayer(timeline, mic)
    lines, on_transcript = _transcript_recorder()
    states = []
    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=mic, vad=main_vad, stt=stt,
        brain=PausingBrain(timeline, deltas, pause, raise_after_pause, pause_avant_geste),
        tts=tts if tts is not None else FakeTts(timeline), player=player,
        publish=_make_publish(timeline),
        refresh_ms=REFRESH_MS, dead_mic_backoff_s=0.0, on_state=states.append,
        stage=stage, on_transcript=on_transcript, on_move=on_move,
        guard_vad=guard_vad if guard else None, coupe_parole=coupe_parole)
    return engine, mic, guard_vad, player, lines, states


def _ordres_thread_safe():
    ordres, lock = [], threading.Lock()

    def on_move(cmd):
        with lock:
            ordres.append(cmd)
    return ordres, on_move


def _tags(timeline):
    return [event[0] for event in timeline]


# --- Cas nominaux -----------------------------------------------------------

@pytest.mark.parametrize("entendu", [
    "Stop !",
    # I1 : la tranche contient l'écho de Didier autour du cri de David.
    "Première phrase. Stop ! Deuxième",
])
def test_garde_stop_pendant_la_replique_arrete_et_interrompt(timeline, caplog, entendu):
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt(entendu)
    holder = {}
    engine, mic, guard_vad, player, lines, states = _guard_engine(
        timeline, stt=stt, on_move=on_move,
        pause=lambda: holder["player"].interrupted.wait(timeout=WAIT_S))
    holder["player"] = player
    with caplog.at_level("WARNING", logger="didier_vision.ai"):
        result = engine.run_once()

    assert result is False                       # tour interrompu, pas mené au bout
    assert ordres == [STOP_DAVID]                    # une seule fois
    assert stt.calls == [(b"PREROLLg1g2", 16000)]  # même STT, tranche pré-roll + trames
    assert guard_vad.adopted == [7.5]            # seuil de l'écoute normale repris
    synth = [event[1] for event in timeline if event[0] == "tts_synthesize"]
    assert synth == ["Première phrase."]         # la 2e n'est jamais dite
    assert "player_interrupt" in _tags(timeline)
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes[-2:] == [SPEAKING_STOP, IDLE]   # bouche arrêtée, visage neutre
    assert lines[-1] == ("david", entendu)
    assert _tags(timeline).count("brain_stream_reply") == 1
    assert timeline[-1] == ("mic_start",)        # micro rendu à l'écoute normale
    assert states[-1] == "listening"
    assert f"ARRÊT D'URGENCE vocal pendant la réplique : {entendu!r}" in [
        record.message for record in caplog.records]


def test_garde_parole_quelconque_ne_coupe_rien(timeline):
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("c'est joli")

    def pause():
        # Le texte est transcrit ET traité avant la suite de la réplique.
        stt.returned.wait(timeout=WAIT_S)
        time.sleep(0.2)

    engine, mic, _vad, player, lines, states = _guard_engine(
        timeline, stt=stt, on_move=on_move, pause=pause)
    assert engine.run_once() is True
    assert len(stt.calls) == 1                   # la garde a bien entendu…
    assert ordres == []                              # …sans rien émettre
    synth = [event[1] for event in timeline if event[0] == "tts_synthesize"]
    assert synth == ["Première phrase.", "Deuxième phrase."]
    assert "player_interrupt" not in _tags(timeline)
    assert ("david", "c'est joli") not in lines


def test_garde_sans_on_move_micro_coupe_pendant_la_replique(timeline):
    # Vrai robot (on_move None) : comportement historique, aucune écoute garde
    # — même si une VAD de garde est fournie.
    stt = GuardStt("Stop !")
    engine, mic, guard_vad, _player, _lines, _states = _guard_engine(
        timeline, stt=stt, on_move=None)
    assert engine.run_once() is True
    tags = _tags(timeline)
    # Micro coupé avant la réplique, relancé UNE seule fois, tout à la fin.
    assert tags[0] == "mic_stop"
    assert tags.count("mic_start") == 1
    assert timeline[-1] == ("mic_start",)
    assert mic.reads == 0 and stt.calls == [] and guard_vad.adopted == []


def test_garde_stt_qui_leve_la_replique_continue(timeline, caplog):
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt(raises=True)

    def pause():
        stt.returned.wait(timeout=WAIT_S)
        time.sleep(0.2)

    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move, pause=pause)
    with caplog.at_level("WARNING", logger="didier_vision.ai"):
        assert engine.run_once() is True
    assert len(stt.calls) == 1
    synth = [event[1] for event in timeline if event[0] == "tts_synthesize"]
    assert synth == ["Première phrase.", "Deuxième phrase."]
    assert ordres == []
    assert any(record.message.startswith("Écoute garde : STT en échec")
               for record in caplog.records)


# --- B1 : stop de FIN de réplique — l'ordre part, l'interruption non --------

def test_garde_stop_transcrit_apres_la_fin_de_replique_emet_quand_meme(timeline):
    ordres, on_move = _ordres_thread_safe()
    hold = threading.Event()
    stt = GuardStt("Stop !", hold=hold)
    # La réplique ne se finit qu'une fois la tranche PARTIE au STT ; le STT,
    # lui, ne rend qu'après la fin.
    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move,
                               pause=lambda: stt.entered.wait(timeout=WAIT_S))
    try:
        assert engine.run_once() is True         # réplique allée au bout
        assert stt.entered.is_set()
    finally:
        hold.set()
    assert _wait_until(lambda: len(ordres) == 1)
    assert ordres == [STOP_DAVID]                      # le stop tardif PART…
    assert "player_interrupt" not in _tags(timeline)   # …mais n'interrompt rien


def test_garde_tranche_en_cours_a_la_fermeture_part_au_stt(timeline):
    # « Stop ! » dit pile à la fin : la VAD n'a pas encore vu le silence de
    # fin quand la réplique se ferme — la tranche partielle part quand même.
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("Stop !")
    mic = GuardMic(timeline, GUARD_FRAMES, block_when_empty=True)
    engine, *_ = _guard_engine(
        timeline, stt=stt, on_move=on_move, mic=mic, events=[START, None, None],
        pause=lambda: _wait_until(lambda: mic.reads == 3))
    assert engine.run_once() is True
    assert _wait_until(lambda: len(ordres) == 1)
    assert stt.calls == [(b"PREROLLg1g2", 16000)]
    assert ordres == [STOP_DAVID]
    assert "player_interrupt" not in _tags(timeline)


@pytest.mark.parametrize("geste, ordre", GESTES_DE_MARCHE)
def test_garde_stop_tardif_part_avant_le_geste_du_tour_suivant(timeline, geste, ordre):
    # Barrière des stops tardifs (B1, GUARD_LATE_GO_WAIT_S) : la demande de mise en mouvement du tour
    # 2 attend le « Stop ! » du tour 1 encore en cours de transcription.
    ordres, on_move = _ordres_thread_safe()
    hold = threading.Event()
    stt = GuardStt("Stop !", hold=hold)
    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move,
                               deltas=Reponses([geste, GUARD_DELTAS]),
                               pause=lambda: stt.entered.wait(timeout=WAIT_S))
    assert engine.run_once() is True             # tour 1 : geste, stop en attente de STT
    engine._stage.push_text("Avance !")
    timer = threading.Timer(0.3, hold.set)       # le STT tardif rend PENDANT le tour 2
    timer.start()
    try:
        assert engine.run_once() is True         # tour 2 : sa demande attend le stop tardif
    finally:
        timer.cancel()
        hold.set()
    # La nouvelle intention de David gagne ; c'est une NOUVELLE demande, numérotée 2 (T105).
    assert ordres == [ordre, STOP_DAVID, dict(ordre, n=2)]


# --- I2 : file STT bornée, les tranches récentes d'abord --------------------

def test_garde_file_bornee_garde_les_tranches_recentes(timeline):
    ordres, on_move = _ordres_thread_safe()
    hold = threading.Event()
    stt = GuardStt("bla bla", hold=hold)
    frames = [b"a0", b"a1", b"b0", b"b1", b"c0", b"c1", b"d0", b"d1"]
    # La 2e tranche n'est lue qu'une fois la 1re entrée en STT (bloqué) :
    # les 2e, 3e et 4e s'entassent dans une file de 2 places.
    mic = GuardMic(timeline, frames, gates={2: stt.entered})

    def pause():
        _wait_until(lambda: mic.reads == 8)
        time.sleep(0.05)
        hold.set()
        _wait_until(lambda: len(stt.calls) == 3)

    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move, mic=mic,
                               events=[START, END] * 4, pause=pause)
    assert engine.run_once() is True
    time.sleep(0.2)
    assert [pcm for pcm, _rate in stt.calls] == [b"PREROLLa1", b"PREROLLc1", b"PREROLLd1"]


# --- I3 : garde armée dès _reply_with_stage (panne delay, attente LLM) ------

def test_garde_stop_pendant_la_panne_delay_sans_appel_llm(timeline):
    ordres, on_move = _ordres_thread_safe()
    stage = StageState()
    stage.set_fault("delay", {"delay_ms": 1500}, 30000, time.monotonic())
    stt = GuardStt("Stop !")
    mic = GuardMic(timeline, GUARD_FRAMES, release_on_start=True)
    engine, _mic, _vad, _player, lines, states = _guard_engine(
        timeline, stt=stt, on_move=on_move, mic=mic, stage=stage)
    started = time.monotonic()
    assert engine.run_once() is False
    assert time.monotonic() - started < 1.0      # l'attente de 1,5 s est écourtée
    assert ordres == [STOP_DAVID]
    assert "brain_stream_reply" not in _tags(timeline)
    assert lines == [("david", "Raconte-moi la rue."), ("david", "Stop !")]
    assert states[-1] == "listening" and timeline[-1] == ("mic_start",)


# --- I4 : chat OFF ----------------------------------------------------------

def test_garde_jamais_armee_chat_off(timeline):
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("Stop !")
    engine, mic, guard_vad, *_ = _guard_engine(timeline, stt=stt, on_move=on_move)
    engine._enabled = threading.Event()          # toggle OFF (baissé)
    engine.run_once()
    assert _tags(timeline).count("mic_start") == 1   # seul le start historique de fin
    assert mic.reads == 0 and stt.calls == [] and guard_vad.adopted == []


def test_garde_chat_off_pendant_la_replique_recoupe_le_micro(timeline):
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("bla")
    mic = GuardMic(timeline, [], endless=True)
    enabled = threading.Event()
    enabled.set()

    def pause():
        enabled.clear()                          # chat OFF en pleine réplique
        _wait_until(lambda: _tags(timeline).count("mic_stop") >= 2)

    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move, mic=mic,
                               events=[], pause=pause)
    engine._enabled = enabled
    engine.run_once()
    tags = _tags(timeline)
    # Le micro est recoupé PAR LA GARDE pendant la réplique (avant le drain).
    assert "mic_stop" in tags[tags.index("player_play"):tags.index("player_drain")]


# --- I5 : contrôles de course ----------------------------------------------

@pytest.mark.parametrize("geste, _ordre", GESTES_DE_MARCHE)
def test_geste_jamais_emis_apres_une_interruption_de_la_meme_replique(timeline, geste, _ordre):
    ordres, on_move = _ordres_thread_safe()
    engine, *_ = _guard_engine(timeline, stt=GuardStt(), on_move=on_move)
    interrupted = threading.Event()
    interrupted.set()
    engine._guard = types.SimpleNamespace(lock=threading.Lock(), interrupted=interrupted)
    # Jeté : rien ne sera dit, et l'historique dira que rien n'est parti (T106).
    assert engine._faire_geste(geste) == "Rien n'est parti : ce geste n'a pas été envoyé à ton corps."
    # Un arrêt, lui, n'est jamais avalé, même après l'interruption.
    assert engine._faire_geste(outils.Geste("s_arreter", {})) == RESULTAT_ARRETE
    assert ordres == [STOP_DIDIER]


@pytest.mark.parametrize("geste, _ordre", GESTES_DE_MARCHE)
def test_geste_pris_sous_le_verrou_de_la_garde(timeline, geste, _ordre):
    # L'urgence émet stop PUIS lève interrupted sous guard.lock : la demande ne doit pas pouvoir
    # partir tant que le verrou est tenu, ni après l'arrêt.
    ordres, on_move = _ordres_thread_safe()
    engine, *_ = _guard_engine(timeline, stt=GuardStt(), on_move=on_move)
    guard = types.SimpleNamespace(lock=threading.Lock(), interrupted=threading.Event())
    engine._guard = guard
    resultat = []
    with guard.lock:
        worker = threading.Thread(target=lambda: resultat.append(engine._faire_geste(geste)),
                                  daemon=True)
        worker.start()
        time.sleep(0.1)
        assert ordres == []                      # bloqué derrière le verrou
        guard.interrupted.set()                  # l'urgence tombe entre-temps
    worker.join(WAIT_S)
    assert ordres == []
    assert resultat == ["Rien n'est parti : ce geste n'a pas été envoyé à ton corps."]   # T106


def test_arret_vocal_avant_le_geste_le_geste_est_jete_et_rien_n_est_dit(timeline):
    # Le modèle met du temps à répondre (réponse 1 = repartir) ; David crie « Stop ! » pendant ce
    # temps : le go ne part jamais, la réplique n'est jamais dite.
    ordres, on_move = _ordres_thread_safe()
    holder = {}
    mic = GuardMic(timeline, GUARD_FRAMES, release_on_start=True)
    engine, _mic, _vad, player, lines, _states = _guard_engine(
        timeline, stt=GuardStt("Stop !"), on_move=on_move, mic=mic, deltas=GUARD_AVEC_GO,
        pause_avant_geste=lambda: holder["player"].interrupted.wait(timeout=WAIT_S))
    holder["player"] = player
    assert engine.run_once() is False
    assert ordres == [STOP_DAVID]
    assert "tts_synthesize" not in _tags(timeline)
    assert engine._brain.resultats == []         # aucun résultat donné : le geste n'a pas été demandé
    assert lines[-1] == ("david", "Stop !")


def test_garde_stop_pendant_la_synthese_la_phrase_n_est_pas_jouee(timeline):
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("Stop !")
    mic = GuardMic(timeline, GUARD_FRAMES)
    player = InterruptiblePlayer(timeline, mic, release_on_play=False)

    def pendant_la_synthese():
        mic.release.set()
        player.interrupted.wait(timeout=WAIT_S)

    engine, *_ = _guard_engine(
        timeline, stt=stt, on_move=on_move, mic=mic, player=player,
        tts=HookTts(timeline, {"Deuxième phrase.": pendant_la_synthese}))
    assert engine.run_once() is False
    assert ("tts_synthesize", "Deuxième phrase.") in timeline
    assert _tags(timeline).count("player_play") == 1     # synthétisée, jamais jouée
    assert ordres == [STOP_DAVID]


def test_garde_stop_pendant_le_drain_sortie_interrompue(timeline):
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("Stop !")
    mic = GuardMic(timeline, GUARD_FRAMES)
    holder = {}

    def pendant_le_drain():
        mic.release.set()
        holder["player"].interrupted.wait(timeout=WAIT_S)

    player = InterruptiblePlayer(timeline, mic, release_on_play=False, on_drain=pendant_le_drain)
    holder["player"] = player
    engine, _mic, _vad, _player, lines, _states = _guard_engine(
        timeline, stt=stt, on_move=on_move, mic=mic, player=player)
    assert engine.run_once() is False
    publishes = [event[1] for event in timeline if event[0] == "publish"]
    assert publishes[-2:] == [SPEAKING_STOP, IDLE]       # pas l'émotion "joie" de fin
    assert lines[-1] == ("david", "Stop !")
    assert ordres == [STOP_DAVID]


def test_garde_fermee_sur_le_chemin_d_exception(timeline):
    ordres, on_move = _ordres_thread_safe()
    engine, *_ = _guard_engine(timeline, stt=GuardStt("bla"), on_move=on_move,
                               raise_after_pause=True)
    assert engine.run_once() is False
    assert engine._guard is None
    assert timeline[-3:] == [("publish", IDLE), ("mic_stop",), ("mic_start",)]


def test_garde_panne_llm_apres_urgence_rejoue_interrupt(timeline):
    # m3 : la panne tombe APRÈS l'arrêt vocal — sortie d'interruption complète.
    ordres, on_move = _ordres_thread_safe()
    holder = {}
    engine, _mic, _vad, player, lines, states = _guard_engine(
        timeline, stt=GuardStt("Stop !"), on_move=on_move, raise_after_pause=True,
        pause=lambda: holder["player"].interrupted.wait(timeout=WAIT_S))
    holder["player"] = player
    assert engine.run_once() is False
    assert _tags(timeline).count("player_interrupt") == 2   # garde + rattrapage
    assert lines[-1] == ("david", "Stop !")
    assert ordres == [STOP_DAVID]
    assert states[-1] == "listening" and timeline[-1] == ("mic_start",)


def test_garde_stop_pendant_le_drain_d_une_reponse_en_panne(timeline):
    ordres, on_move = _ordres_thread_safe()
    mic, tenu = GuardMic(timeline, GUARD_FRAMES), {}

    def pendant_le_drain():
        mic.release.set()
        tenu["player"].interrupted.wait(timeout=WAIT_S)

    player = tenu["player"] = InterruptiblePlayer(timeline, mic, release_on_play=False, on_drain=pendant_le_drain)
    engine, _mic, _vad, _player, lines, _states = _guard_engine(
        timeline, stt=GuardStt("Stop !"), on_move=on_move, mic=mic, player=player, raise_after_pause=True)
    assert engine.run_once() is False
    assert lines[-1] == ("david", "Stop !") and ordres == [STOP_DAVID]
    assert timeline[-1] == ("mic_start",)


# --- m1 : la garde n'écrase pas la source STT du tour -----------------------

def test_garde_n_ecrase_pas_la_source_stt(timeline):
    ordres, on_move = _ordres_thread_safe()
    stt = SourcedStt("c'est joli")

    def pause():
        stt.returned.wait(timeout=WAIT_S)
        time.sleep(0.2)

    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move, pause=pause)
    assert engine.run_once() is True
    assert len(stt.calls) == 1
    assert stt.last_source == "distant"



# --- Seconde revue du 31/10 : écho de Didier, plancher VAD, source STT -------

def _pause_apres_stt(stt):
    def pause():
        stt.returned.wait(timeout=WAIT_S)
        time.sleep(0.2)
    return pause


M_ARRETE = ["D'accord, je m'arrête. ", 'Voilà. {"emotion": "happy"}']


def test_garde_echo_de_didier_je_m_arrete_ignore(timeline, caplog):
    # Important 1 : David a crié stop (écoute normale), Didier répond « je
    # m'arrête » — son propre écho ne doit pas couper sa réplique.
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("je m'arrête")
    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move, deltas=M_ARRETE,
                               pause=_pause_apres_stt(stt))
    with caplog.at_level("INFO", logger="didier_vision.ai"):
        assert engine.run_once() is True
    assert len(stt.calls) == 1
    assert ordres == []
    synth = [event[1] for event in timeline if event[0] == "tts_synthesize"]
    assert synth == ["D'accord, je m'arrête.", "Voilà."]
    assert "player_interrupt" not in _tags(timeline)
    assert ("Écoute garde : \"je m'arrête\" ignoré — ['arrete'] déjà dit par Didier dans "
            "cette réplique (écho probable).") in [record.message for record in caplog.records]


def test_garde_stop_crie_pendant_une_replique_sans_stop_est_emis(timeline):
    # Didier a dit « arrête » (forme arrete), David crie « Stop ! » : autre
    # forme, l'ordre part et la réplique est interrompue.
    ordres, on_move = _ordres_thread_safe()
    holder = {}
    engine, _mic, _vad, player, _lines, _states = _guard_engine(
        timeline, stt=GuardStt("Stop !"), on_move=on_move, deltas=M_ARRETE,
        pause=lambda: holder["player"].interrupted.wait(timeout=WAIT_S))
    holder["player"] = player
    assert engine.run_once() is False
    assert ordres == [STOP_DAVID]
    synth = [event[1] for event in timeline if event[0] == "tts_synthesize"]
    assert synth == ["D'accord, je m'arrête."]


def test_garde_stop_crie_pendant_une_replique_qui_dit_stop_ignore(timeline):
    # FAUX NÉGATIF ACCEPTÉ ET GRAVÉ (cf. EcouteGarde._handle_text) : Didier a
    # lui-même dit « stop » — un « Stop ! » de David est indiscernable de son
    # écho. Le deadman et la télécommande restent les arrêts effectifs.
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("Stop !")
    engine, *_ = _guard_engine(timeline, stt=stt, on_move=on_move,
                               deltas=["Bon, stop, je me tais. ", 'Voilà. {"emotion": "happy"}'],
                               pause=_pause_apres_stt(stt))
    assert engine.run_once() is True
    assert len(stt.calls) == 1
    assert ordres == []
    assert "player_interrupt" not in _tags(timeline)


def test_garde_plancher_si_ecoute_normale_non_calibree(timeline):
    # Mineur 4 : 1er tour tapé — l'écoute normale n'a pas de seuil ; la garde
    # prend le plancher de la config, jamais une calibration sur Didier.
    ordres, on_move = _ordres_thread_safe()
    engine, _mic, guard_vad, *_ = _guard_engine(
        timeline, stt=GuardStt("bla"), on_move=on_move, main_threshold=None)
    engine.run_once()
    assert guard_vad.adopted == [1.3]


class _BrainQuiChangeLaSource(FakeBrain):
    """Simule une tranche de garde transcrite PENDANT la réplique : elle
    réécrit last_source du STT partagé."""

    def __init__(self, timeline, deltas, stt):
        super().__init__(timeline, deltas)
        self._stt = stt

    def tour(self, user_text, **kwargs):
        self._stt.last_source = "repli"
        return super().tour(user_text, **kwargs)


def test_source_stt_du_tour_dans_le_dict_de_timing(timeline):
    # Mineur 2 : la source affichée est celle du STT de DAVID (lue sous le
    # verrou juste après), pas celle que l'écoute garde a laissée ensuite.
    frames, events = _speech_frames_and_events()
    timings = []
    engine = _make_engine(timeline, frames=frames, vad_events=events, stt_text="salut",
                          brain_deltas=["Bonjour."], on_timing=timings.append)
    engine._stt.last_source = "distant"
    engine._brain = _BrainQuiChangeLaSource(timeline, ["Bonjour."], engine._stt)
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert timings[0]["stt_source"] == "distant"


def test_regarder_jete_apres_une_interruption_ne_part_pas(timeline):
    # La pause passe par _emit_start (barrière et verrou de la garde) : jetée par l'arrêt vocal,
    # elle ne part pas, et rien ne tourne la tête (le sélecteur ne l'a jamais reçue).
    ordres = []
    engine, *_ = _guard_engine(timeline, stt=GuardStt(), on_move=ordres.append)
    interrupted = threading.Event()
    interrupted.set()
    engine._guard = types.SimpleNamespace(lock=threading.Lock(), interrupted=interrupted)
    assert engine._faire_geste(outils.Geste("regarder", {"cible": "devant"})) == "Rien n'est parti : ce geste n'a pas été envoyé à ton corps."
    assert ordres == []


# --------------------------------------------------------------------------
# Tâche en cours (lot M4, 01/11, dadou_robot_ros/docs/spec-aller-voir.md §9) :
# une tâche ouverte par un HUMAIN se poursuit d'elle-même — continuation
# servie pendant l'écoute (avant tout tour spontané), gestes PERMIS, garde
# armée ; un tour spontané ne bouge toujours jamais (B1) ; parole/texte de
# David, "stop", réplique sans geste ferment la tâche.
# --------------------------------------------------------------------------

TACHE = "fais le tour de la place"
# La fin du geste lue dans corps/etat depuis S4-b (T91).
FIN_DU_TOUR = Geste(TOUR_GAUCHE, "arrive", None, 12.6)
# Suite rendue par MoveTask pour FIN_DU_TOUR (textes GRAVÉS) : `fait` = phrase du contrat du corps,
# servie en « user » (T135) ; `consigne` = la direction.
FAIT = "Ton dernier geste (faire le tour de « poubelle tri ») est fini : tu es arrivé après 12,6 m."
CONSIGNE = (
    "Ta tâche, demandée par David : « fais le tour de la place ». Si elle n'est pas "
    "finie, fais le geste suivant. Si elle est finie, tout le monde l'a vu : ne l'annonce pas. "
    "Avec `dire` seul, une phrase courte à la personne, ou sur ce que tu vois vraiment.")
CONTINUATION = Suite(FAIT, CONSIGNE, False)
TACHE_USER = f"({FAIT} Personne ne te parle.)"


def test_tache_constantes_gravees():
    assert not hasattr(conversation_module, "TASK_USER_TEXT")     # T135 : plus de « user » fixe
    assert conversation_module.TASK_MIN_SILENCE_S == 0.5


def _tache_en_attente(now):
    """Tâche ouverte par David, premier geste fini : continuation rangée."""
    task = MoveTask()
    task.gesture_emitted(TACHE, False, now)
    assert task.on_fin_geste(FIN_DU_TOUR, now) == CONTINUATION
    return task


def _tache_engine(timeline, clock, task, *, deltas, stage=None, frames=(b"f0", b"f1", b"f2"),
                  step=1.0, vad_events=(), stt_text="jamais utilisé"):
    stage = stage if stage is not None else StageState()
    ordres = []
    mic = FakeMicHorloge(timeline, list(frames), clock, step)
    engine, brain = _make_stage_engine(
        timeline, stage, brain_deltas=deltas, frames=frames, vad_events=vad_events,
        stt_text=stt_text, mic=mic, on_move=ordres.append, move_task=task)
    return engine, brain, ordres


def test_tour_humain_avec_geste_ouvre_la_tache(timeline):
    stage = StageState()
    stage.push_text(TACHE)
    task = MoveTask()
    ordres = []
    engine, _brain = _make_stage_engine(
        timeline, stage, on_move=ordres.append, move_task=task,
        brain_deltas=_geste_puis_dire("faire_le_tour", "Allons-y.", objet="poubelle_tri", sens="gauche"))
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert ordres == [TOUR_GAUCHE]
    assert task.is_open() and task.steps == 1
    # 15/11 21:21 : seule l'issue de l'ordre ACCEPTÉ (nommé) finit le geste.
    task.on_reply({"demande": TOUR_GAUCHE, "effect": "accepted", "reason": None,
                   "name": "tour de poubelle_tri", "source": "director"}, time.monotonic())
    assert task.on_fin_geste(FIN_DU_TOUR, time.monotonic()) == CONTINUATION


def _phrase_pendant_une_tache(timeline, clock, deltas, texte="Tu viens manger, Paul ?"):
    stage = StageState()
    stage.push_text(texte)
    task = MoveTask()
    task.gesture_emitted(TACHE, False, clock.t)
    engine, _brain, _ordres = _tache_engine(timeline, clock, task, stage=stage, deltas=deltas)
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    return task


def test_phrase_pour_un_autre_les_bips_s_arretent_et_la_tache_se_ferme(timeline, clock):
    """Fermée même s'il se tait : il a pu se taire à tort, il ne continue pas de bouger sans rien dire (relecture)."""
    task = _phrase_pendant_une_tache(timeline, clock, Reponses([MUET]))
    assert not task.is_open() and task.last_close == "tour humain"
    assert ("player_couper_hors_file",) in timeline and "player_play" not in _tags(timeline)
    assert ("publish", SPEAKING_STOP) not in timeline


def test_phrase_pour_lui_les_bips_continuent(timeline, clock):
    task = _phrase_pendant_une_tache(timeline, clock, ["Oui ?"], "Didier ?")
    assert not task.is_open() and task.last_close == "tour humain"
    assert ("player_couper_hors_file",) not in timeline


def test_tour_humain_avec_go_seul_n_ouvre_pas_de_tache(timeline):
    stage = StageState()
    stage.push_text("repars")
    task = MoveTask()
    engine, _brain = _make_stage_engine(
        timeline, stage, on_move=lambda _c: None, move_task=task,
        brain_deltas=_geste_puis_dire("repartir", "Je repars."))
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert not task.is_open()


def test_continuation_servie_avant_le_tour_spontane_et_geste_emis(timeline, clock):
    stage = StageState()
    stage.push_prompt("Relance la scène.", clock.t)
    task = _tache_en_attente(clock.t)
    # step 3 s : à la 1re trame, la continuation ET la direction sont servables.
    engine, brain, ordres = _tache_engine(
        timeline, clock, task, stage=stage, step=3.0,
        deltas=_geste_puis_dire("tourner", "La moitié est faite, je continue.", cote="droite"))
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["user_text"] == TACHE_USER
    assert brain.calls[0]["direction"] == CONSIGNE
    assert brain.modes == ["suite"]
    assert engine._mic._frames == [b"f1", b"f2"]     # servie dès la 1re trame
    # Le geste PASSE (mode « suite », pas « spontane ») et compte pour la même tâche.
    assert ordres == [TOURNE_DROITE]
    assert task.is_open() and task.steps == 2
    # Visage "reflechit" sans bips, pas de ligne "david" (cf. _serve_prompt).
    assert ("publish", THINKING) in timeline
    assert "player_play_async_raw" not in _tags(timeline)
    # La direction du metteur en scène attend toujours (non consommée).
    assert stage.pop_prompt(clock.t) == "Relance la scène."


def test_continuation_apres_un_demi_seconde_de_silence(timeline, clock):
    task = _tache_en_attente(clock.t)
    engine, brain, _ordres = _tache_engine(timeline, clock, task, step=0.25,
                                           deltas=["C'est fini."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    # t = +0,25 puis +0,5 s : servie à la 2e trame, pas avant.
    assert engine._mic._frames == [b"f2"]
    assert brain.calls[0]["direction"] == CONSIGNE


def test_t135_abandon_dit_par_le_contrat_en_user_et_la_consigne_seule_en_direction(timeline, clock):
    """T135 : après l'abandon de « avancer 1 m » à 0,21 m, le message « user » est la phrase du contrat
    (plus « Ton geste est fini ») et la direction ne porte que la consigne."""
    avancer = {"cmd": "avancer", "metres": 1}
    task = MoveTask()
    task.gesture_emitted(TACHE, False, clock.t, avancer)
    task.on_fin_geste(Geste(avancer, "abandonne", "stalled", 0.21), clock.t)
    engine, brain, _ordres = _tache_engine(timeline, clock, task, step=0.25, deltas=["Zut, je suis bloqué."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["user_text"] == (
        "(Ton dernier geste (avancer de 1,0 m) a été abandonné après 0,2 m : tu étais bloqué. "
        "Personne ne te parle.)")
    assert brain.calls[0]["direction"] == (
        "Ta tâche, demandée par David : « fais le tour de la place ». Dis-le en personnage, en une phrase : "
        "ne prétends JAMAIS l'avoir fait. Ne redemande pas ce geste-là ; si un autre geste sert la tâche, "
        "fais-le, sinon dis que tu ne peux pas, avec `dire` seul.")
    assert "Ton geste est fini" not in repr(brain.calls)


def test_continuation_jamais_pendant_un_son_de_spectacle(timeline, clock):
    task = _tache_en_attente(clock.t)
    engine, brain, _ordres = _tache_engine(timeline, clock, task, deltas=["x"])
    engine._show_audio_active = lambda: True
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []
    assert task.pop_suite() == CONTINUATION     # toujours en attente


def test_continuation_jamais_pendant_que_david_parle(timeline, clock):
    task = _tache_en_attente(clock.t)
    frames = [b"f0", b"f1", b"f2", b"f3"]
    events = [VadEvent(kind="speech_start", preroll_frames=2), None, None,
              VadEvent(kind="speech_end", reason="silence")]
    # Pas de 0,25 s : la parole commence AVANT le silence minimal de 0,5 s.
    engine, brain, _ordres = _tache_engine(
        timeline, clock, task, frames=frames, vad_events=events, stt_text="attends",
        deltas=["D'accord."], step=0.25)
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    # La parole de David est servie… et FERME la tâche.
    assert brain.calls[0]["user_text"] == "attends"
    assert brain.calls[0]["direction"] is None
    assert not task.is_open()
    assert task.pop_suite() is None


def test_continuation_sans_geste_ferme_la_tache(timeline, clock):
    task = _tache_en_attente(clock.t)
    engine, _brain, ordres = _tache_engine(
        timeline, clock, task, deltas=['Voilà, j\'ai fait le tour ! {"emotion": "happy"}'])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert ordres == []
    assert not task.is_open()


def test_continuation_avec_repartir_seul_ferme_la_tache(timeline, clock):
    # "go" n'est pas un geste de corps : la tâche est finie. Lot S1 (R3, 25/11) : le go n'est
    # plus émis en continuation — la reprise du sélecteur relance la route après le geste (un
    # go de David y lèverait un arrêt vocal que David n'a pas levé).
    task = _tache_en_attente(clock.t)
    engine, brain, ordres = _tache_engine(
        timeline, clock, task, deltas=_geste_puis_dire("repartir", "Fini, je repars."))
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert ordres == []
    assert not task.is_open()
    # Le go n'est pas émis : la bouche l'apprend comme un refus.
    assert brain.resultats == ["Refusé : ta route reprendra d'elle-même après ton geste."]


def test_continuation_avec_s_arreter_ferme_la_tache(timeline, clock):
    task = _tache_en_attente(clock.t)
    engine, _brain, ordres = _tache_engine(
        timeline, clock, task, deltas=_geste_puis_dire("s_arreter", "Je m'arrête là."))
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert ordres == [STOP_DIDIER]          # R3 : le LLM décide de s'arrêter, une proposition
    assert not task.is_open()


def test_texte_tape_passe_avant_la_continuation_et_ferme_la_tache(timeline, clock):
    stage = StageState()
    stage.push_text("Arrête de tourner en rond.")
    task = _tache_en_attente(clock.t)
    engine, brain, _ordres = _tache_engine(timeline, clock, task, stage=stage,
                                           deltas=["Bon, d'accord."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["user_text"] == "Arrête de tourner en rond."
    assert not task.is_open()
    assert task.pop_suite() is None


def test_tour_spontane_ne_bouge_jamais_meme_avec_une_tache_ouverte(timeline, clock):
    # B1 inchangé : la tâche attend l'issue de son geste, le metteur en scène relance la scène —
    # tour « spontane » (`dire` seul) : rien n'est émis, la tâche n'avance pas et reste ouverte
    # (lot S1 : ni stop spontané, qui l'aurait fermée).
    stage = StageState()
    stage.push_prompt("Va voir plus loin.", clock.t)
    task = MoveTask()
    task.gesture_emitted(TACHE, False, clock.t)
    engine, brain, ordres = _tache_engine(
        timeline, clock, task, stage=stage,
        deltas=['On avance ! {"emotion": "happy"}'])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["user_text"] == SPONTANE
    assert brain.modes == ["spontane"]
    assert ordres == []
    assert task.is_open() and task.steps == 1       # ni fermée ni avancée


def test_continuation_sans_regie_transmet_la_direction(timeline, clock):
    # stage None : l'appel brain reste historique SAUF la direction, sans
    # laquelle le LLM ignorerait l'issue du geste et la tâche.
    task = _tache_en_attente(clock.t)
    brain = FakeStageBrain(timeline, ["C'est fini."])
    engine = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=FakeMicHorloge(timeline, [b"f0", b"f1"], clock, 1.0),
        vad=FakeVad([], timeline=timeline), stt=FakeStt(timeline, "x"), brain=brain,
        tts=FakeTts(timeline), player=FakePlayer(timeline), publish=_make_publish(timeline),
        refresh_ms=REFRESH_MS, dead_mic_backoff_s=0.0, on_move=lambda _c: None,
        move_task=task)
    assert engine.run_once() is True
    assert brain.calls == [{"direction": CONSIGNE, "user_text": TACHE_USER,
                            "extra_system": None, "mode": "suite"}]


def test_continuation_garde_armee_stop_crie_arrete_et_ferme(timeline):
    # « Stop ! » crié pendant la réplique de continuation : l'ordre stop part,
    # le geste de fin n'est JAMAIS émis, la tâche est close.
    ordres, on_move = _ordres_thread_safe()
    stt = GuardStt("Stop !")
    holder = {}
    mic = GuardMic(timeline, GUARD_FRAMES, release_on_start=True)
    engine, mic, guard_vad, player, _lines, _states = _guard_engine(
        timeline, stt=stt, on_move=on_move, mic=mic,
        pause_avant_geste=lambda: holder["player"].interrupted.wait(timeout=WAIT_S),
        deltas=_geste_puis_dire("avancer", "Encore un bout.", metres=3))
    holder["player"] = player
    task = MoveTask()
    task.gesture_emitted(TACHE, False, time.monotonic())
    task.on_fin_geste(FIN_DU_TOUR, time.monotonic())
    engine._move_task = task
    suite = task.pop_suite()
    assert engine._serve_continuation(suite.fait, suite.consigne) is False
    assert ordres == [STOP_DAVID]
    assert guard_vad.adopted == [7.5]            # garde armée (seuil repris)
    assert "player_interrupt" in _tags(timeline)
    assert not task.is_open()


# --------------------------------------------------------------------------
# Geste refusé (15/11, séance « fais le tour de l'éléphant ») : le moteur
# signale à MoveTask le geste LUI-MÊME (appariement de la réponse du
# régisseur) ; une continuation dont la tâche est déjà close ne bouge pas.
# --------------------------------------------------------------------------

TOUR_ELEPHANT = {"cmd": "tour_de", "objet": "elephant", "sens": "gauche", "origine": "david", "n": 1}


def test_geste_emis_apparie_au_refus_du_regisseur(timeline):
    stage = StageState()
    stage.push_text("fais le tour de l'éléphant")
    task = MoveTask()
    ordres = []
    engine, _brain = _make_stage_engine(
        timeline, stage, on_move=ordres.append, move_task=task,
        brain_deltas=_geste_puis_dire("faire_le_tour", "Je file !", objet="elephant", sens="gauche"))
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert ordres == [TOUR_ELEPHANT]
    refus = {"demande": TOUR_ELEPHANT, "effect": "no_tour", "reason": None, "source": "director"}
    assert task.on_reply(refus, time.monotonic()).fait.startswith(
        "Ton geste « faire le tour de elephant » n'a PAS eu lieu : impossible d'en faire le tour")


def test_continuation_d_une_tache_close_ne_bouge_pas(timeline, clock):
    # Budget épuisé sur un refus : MoveTask ferme la tâche MAIS sert l'échec ;
    # la réplique qui le dit ne doit rien enchaîner.
    task = MoveTask()
    task.gesture_emitted(TACHE, False, clock.t, gesture=dict(TOUR_ELEPHANT))
    acceptee = {"demande": TOUR_ELEPHANT, "effect": "accepted", "reason": None,
                "name": "tour de poubelle_tri", "source": "director"}
    for k in range(2, 9):
        task.on_reply(acceptee, clock.t)
        assert task.on_fin_geste(Geste(TOUR_ELEPHANT, "arrive", None, 9.4), clock.t) is not None
        task.pop_suite()
        task.gesture_emitted(TACHE, True, clock.t, gesture=dict(TOUR_ELEPHANT))
    refus = {"demande": TOUR_ELEPHANT, "effect": "no_tour", "reason": None, "source": "director"}
    assert task.on_reply(refus, clock.t) is not None and not task.is_open()
    engine, brain, ordres = _tache_engine(
        timeline, clock, task, deltas=_geste_puis_dire("avancer", "Je réessaie.", metres=2))
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.calls[0]["direction"].endswith("ne prétends JAMAIS l'avoir fait ; réponds avec `dire` seul.")
    assert ordres == []
    # Le geste est refusé à la bouche (il le dit en personnage), jamais enchaîné.
    assert brain.resultats == ["Refusé : ta tâche est finie : tu ne fais plus de geste pour elle."]


# --------------------------------------------------------------------------
# Séance du 15/11 21:21 : GARDE DÉTERMINISTE — un tour impossible (ou un
# aller_voir vers un objet inconnu, pas ici ou hors d'atteinte) n'est JAMAIS
# publié ; il devient tout de suite une fin de geste ÉCHOUÉE. Et l'arrivée de
# l'ancien aller_voir ne termine jamais le tour. Lot O1 (18/11) : la garde lit
# le TABLEAU DES OBJETS et joint l'id de l'objet résolu au geste publié.
# --------------------------------------------------------------------------

AV_ELEPHANT = {"cmd": "aller_voir", "objet": "elephant", "origine": "david", "n": 1}


# Tableau de la séance du 15/11 vu de x = 14 (valeurs gravées dans didier_perception).
ELEPHANT_O = Objet(id="carte/elephant", nom="elephant", alias=("éléphant",), distance_m=5.6, azimut_deg=-165.5,
                   cote="derriere", x=8.6, y=-1.4, atteignable=True)
POUBELLE_O = Objet(id="carte/poubelle_tri", nom="poubelle_tri", alias=("poubelles",), distance_m=8.0,
                   azimut_deg=10.0, cote="devant", x=22.0, y=1.4, en_vue=True, tour=True, atteignable=True)
LOINTAINE_O = Objet(id="carte/poubelle_loin", nom="poubelle_loin", distance_m=13.2, azimut_deg=10.5,
                    cote="devant", x=27.0, y=2.4, en_vue=True, tour=True, atteignable=False)
BANC_O = Objet(id="carte/banc", nom="banc", distance_m=22.3, azimut_deg=6.4, cote="devant", x=36.2, y=2.5,
               tour=True)
TABLEAU_X14 = Tableau((ELEPHANT_O, POUBELLE_O, LOINTAINE_O, BANC_O))


def _tour_humain(timeline, texte, reponses, task, vocab=TABLEAU_X14):
    """Un tour de David sur `reponses` -> (demandes publiées, moteur)."""
    stage = StageState()
    stage.push_text(texte)
    ordres = []
    engine, _brain = _make_stage_engine(timeline, stage, on_move=ordres.append, move_task=task,
                                        brain_deltas=reponses)
    if vocab is not None:
        engine.set_objets(vocab)
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    return ordres, engine


def _refus_non_publies(caplog):
    return [r.message for r in caplog.records if "non publié" in r.message]


def test_seance_2121_tour_hors_liste_jamais_publie_et_jamais_termine(timeline, caplog):
    task = MoveTask()
    # 21:20:56 : aller_voir elephant parti et accepté (ordre « elephant »).
    task.gesture_emitted("va voir l'éléphant", False, time.monotonic(), gesture=dict(AV_ELEPHANT))
    task.on_reply({"demande": AV_ELEPHANT, "effect": "accepted", "reason": None, "name": "elephant",
                   "source": "director"}, time.monotonic())
    # 21:21:16 : « Peux-tu faire le tour de l'éléphant ? » — Haiku demande le tour quand même.
    with caplog.at_level("WARNING", logger="didier_vision.ai"):
        ordres, engine = _tour_humain(
            timeline, "Peux-tu faire le tour de l'éléphant ?",
            _geste_puis_dire("faire_le_tour", "Bien sûr !", objet="elephant", sens="gauche"), task)
    assert ordres == []                                         # JAMAIS publié
    assert _refus_non_publies(caplog) == [
        "Outil faire_le_tour non publié : no_tour (tableau des objets)."]
    # Le refus est le RÉSULTAT de l'outil : la bouche le dit tout de suite…
    assert engine._brain.resultats == ["Refusé : il n'y a pas la place d'en faire le tour."]
    # …et la tâche le sait déjà dit : fermée sans continuation (jamais redit au silence suivant).
    assert task.last_close == "échec : refus déjà dit"
    assert not task.is_open() and task.pop_suite() is None
    # 21:21:19 : l'ancien aller_voir arrive — ce n'est pas la fin du tour, et rien ne se redit.
    assert task.on_fin_geste(Geste({"cmd": "aller_voir", "objet": "elephant"}, "arrive", None, 3.2),
                             time.monotonic()) is None


def test_aller_voir_hors_des_objets_jamais_publie(timeline):
    task = MoveTask()
    ordres, engine = _tour_humain(timeline, "va voir le pigeon",
                                  _geste_puis_dire("aller_voir", "J'y vais.", objet="pigeon"), task)
    assert ordres == []
    assert engine._brain.resultats == ["Refusé : tu ne connais pas d'objet de ce nom ici."]
    assert task.last_close == "échec : refus déjà dit" and task.pop_suite() is None


def test_aller_voir_le_banc_a_22_m_jamais_publie_et_dit_ou_il_est(timeline, caplog):
    # LA panne du 15/11 21:29, rejouée côté bouche : Didier à x = 14, « va voir le banc ».
    task = MoveTask()
    with caplog.at_level("WARNING", logger="didier_vision.ai"):
        ordres, engine = _tour_humain(
            timeline, "va voir le banc", _geste_puis_dire("aller_voir", "Le banc !", objet="le banc"),
            task)
    assert ordres == []
    assert _refus_non_publies(caplog) == [
        "Outil aller_voir non publié : pas_ici (tableau des objets)."]
    assert engine._brain.resultats == ["Refusé : cet objet n'est pas ici."]


def test_aller_voir_le_banc_par_etapes_publie_avec_son_id(timeline, caplog):
    # S4-d suite (séance du 09/12, « rapproche-toi » -> « trop loin ») : le banc à 22 m, position
    # sûre (`par_etapes`, écrit par l'écrivain du tableau), n'est plus refusé par la bouche ; le
    # sélecteur l'approchera par étapes. Un tour de lui reste refusé.
    import dataclasses
    loin = Tableau((ELEPHANT_O, POUBELLE_O, LOINTAINE_O, dataclasses.replace(BANC_O, par_etapes=True)))
    ordres, _engine = _tour_humain(timeline, "rapproche-toi du banc",
                                   _geste_puis_dire("aller_voir", "J'y vais.", objet="le banc"), MoveTask(), vocab=loin)
    assert ordres == [{"cmd": "aller_voir", "objet": "le banc", "id": "carte/banc", "origine": "david", "n": 1}]
    ordres, engine = _tour_humain(timeline, "fais le tour du banc",
                                  _geste_puis_dire("faire_le_tour", "Oui.", objet="le banc", sens="gauche"),
                                  MoveTask(), vocab=loin)
    assert ordres == [] and engine._brain.resultats == ["Refusé : cet objet n'est pas ici."]


def test_tour_en_vue_mais_hors_atteinte_jamais_publie(timeline):
    task = MoveTask()
    ordres, engine = _tour_humain(
        timeline, "fais le tour de la poubelle là-bas",
        _geste_puis_dire("faire_le_tour", "Oui.", objet="poubelle_loin", sens="gauche"), task)
    assert ordres == []
    assert engine._brain.resultats == ["Refusé : cet objet est trop loin pour un seul geste."]


def test_tour_possible_publie_avec_l_id_du_tableau(timeline):
    task = MoveTask()
    ordres, _engine = _tour_humain(
        timeline, "fais le tour des poubelles",
        _geste_puis_dire("faire_le_tour", "Allons-y.", objet="les poubelles", sens="gauche"), task)
    assert ordres == [{"cmd": "tour_de", "objet": "les poubelles", "sens": "gauche",
                       "id": "carte/poubelle_tri", "origine": "david", "n": 1}]
    assert task.pop_suite() is None


def test_regarder_un_objet_inconnu_jamais_publie_ni_remplace_par_un_autre(timeline):
    # Banc S4-0 : « regarde le tabouret » donnait la table basse. Le regard vers un objet absent du
    # tableau est refusé (tableau des objets), jamais publié : la bouche le dit.
    task = MoveTask()
    ordres, engine = _tour_humain(timeline, "regarde le tabouret",
                                  _geste_puis_dire("regarder", "Hum.", cible="tabouret"), task)
    assert ordres == []
    assert engine._brain.resultats == ["Refusé : tu ne connais pas d'objet de ce nom ici."]


def test_tableau_vide_refuse_tout_objet(timeline):
    # Écrivain muet OU jamais entendu (TABLEAU_TTL_S de chat_node, revue O1 du 19/11 : chat_node
    # pose VIDE dès le démarrage) : tableau VIDE, jamais une position périmée ni un geste sans id.
    task = MoveTask()
    ordres, engine = _tour_humain(
        timeline, "va voir les poubelles",
        _geste_puis_dire("aller_voir", "Hop.", objet="poubelle_tri"), task, vocab=Tableau())
    assert ordres == []
    assert engine._brain.resultats == ["Refusé : tu ne connais pas d'objet de ce nom ici."]


def test_garde_non_branchee_le_geste_part_sans_id(timeline):
    # Moteur SANS tableau branché (None : tests, outils — chat_node, lui, branche VIDE d'entrée) :
    # aucune garde, le geste part tel quel, sans id ; la régie le refuserait « unknown ».
    task = MoveTask()
    ordres, _engine = _tour_humain(
        timeline, "fais le tour de l'éléphant",
        _geste_puis_dire("faire_le_tour", "Hop.", objet="elephant", sens="gauche"), task, vocab=None)
    assert ordres == [{"cmd": "tour_de", "objet": "elephant", "sens": "gauche", "origine": "david", "n": 1}]


def test_garde_locale_est_celle_du_contrat():
    """Revue O1 (19/11) : la garde des gestes vit dans theatre_contrats.objets.garde_geste, que
    l'épreuve sim validate-objets.sh appelle aussi — une SEULE logique, éprouvée en sim. Retirer la
    délégation (ou réécrire la règle ici) fait rougir ce test."""
    import inspect
    import textwrap
    source = textwrap.dedent(inspect.getsource(ConversationEngine._local_refusal))
    assert "objets.garde_geste(tableau, intent)" in source
    code = "\n".join(l for l in source.splitlines() if not l.strip().startswith("#"))
    assert "resoudre(" not in code and ".atteignable" not in code and "PAS_ICI" not in code


# --------------------------------------------------------------------------
# S0 (25/11) : énoncés jetés DE SUITE et niveau de l'énoncé. La séance du
# 24/11 a jeté 5 énoncés « STT inexploitable : '' » d'affilée sans que la
# page ne le dise, ni si le micro rendait du silence ou une voix incomprise.
# --------------------------------------------------------------------------

def test_utterance_level_duree_et_crete_gravees():
    from didier_vision.ai.conversation import utterance_level
    son = b"\x00\x00" * 1599 + (-1000).to_bytes(2, "little", signed=True)  # 1600 éch. à 16 kHz
    assert utterance_level(son, 16000) == {"duree_ms": 100, "crete": 1000}
    assert utterance_level(b"", 16000) == {"duree_ms": 0, "crete": 0}
    assert utterance_level(b"\x01", 16000) == {"duree_ms": 0, "crete": 0}  # octet orphelin ignoré


def test_jetes_de_suite_compte_puis_repart_a_zero_au_tour_compris(timeline):
    timings = []
    frames, events = _speech_frames_and_events()
    engine = _make_engine(timeline, frames=frames, vad_events=events, stt_text="",
                          brain_deltas=["Oui."], on_timing=timings.append)

    def tour(texte):
        f, e = _speech_frames_and_events()
        engine._mic._frames, engine._vad._events, engine._stt._text = list(f), list(e), texte
        engine.run_once()

    try:
        engine.run_once()
        tour("")
        tour("")
        tour("bonjour Didier")
        tour("...")
    finally:
        _cleanup_beeps(engine)
    jetes = [t.get("jetes_de_suite") for t in timings if t.get("abandoned")]
    assert jetes == [1, 2, 3, 1]
    assert all(isinstance(t["crete"], int) and isinstance(t["duree_ms"], int)
               for t in timings if t.get("abandoned"))


# --------------------------------------------------------------------------
# Lot S4-g g-2 : tour de RATTRAPAGE (docs/spec-S4-g-rattrapage.md §2 point 3 et §3). Chaque garde du
# tableau §3 est gravée avec sa valeur EN DUR : 0,5 s, 20 s, 6 s, David a parlé, vérificateur muet,
# jamais de boucle. L'horloge est celle du moteur (monotone, pas de 0,25 s par trame).
# --------------------------------------------------------------------------

TEXTE_RATTRAPAGE = ("(Tu viens de dire : « J'avance vers le hangar ». C'est faux : ton geste a été "
                    "refusé, tu n'as pas bougé. Rattrape-toi en UNE phrase courte, à ta façon : "
                    "mauvaise foi, excuse bidon ou aveu grognon. Ne répète pas ce que tu avais dit. "
                    "N'annonce aucun geste. Ne parle d'aucun objet nouveau.)")
DIT_FAUX, FAIT_VRAI = "J'avance vers le hangar", "ton geste a été refusé, tu n'as pas bougé"


def _rattrapage_engine(timeline, stage, clock, *, frames, step=0.25, brain_deltas=("Je réchauffais mes pneus.",)):
    return _spontane_engine(timeline, stage, clock, frames=frames, step=step, brain_deltas=brain_deltas)


def test_rattrapage_servi_apres_0_5_s_de_silence_texte_grave_et_dire_seul(timeline, clock):
    assert conversation_module.RATTRAPAGE_MIN_SILENCE_S == 0.5
    assert conversation_module.RATTRAPAGE_USER_TEXT.format(dit=DIT_FAUX, fait=FAIT_VRAI) == TEXTE_RATTRAPAGE
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    lignes = []
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"])
    engine._on_transcript = lambda role, text, **kw: lignes.append((role, text, kw))
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    # 2 trames lues (+0,25 s, +0,5 s) : servi à la 2e, pas avant.
    assert engine._mic._frames == [b"f2", b"f3"]
    # Le texte « user » est celui de la spec ; tour spontané (`dire` seul), modèle d'après-corps.
    assert brain.calls[0]["user_text"] == TEXTE_RATTRAPAGE
    assert brain.modes == ["spontane"]
    assert brain.calls[0]["apres_corps"] is True
    # La phrase est publiée sur le transcript MARQUÉE rattrapage, sans ligne « david ».
    assert lignes == [("didier", "Je réchauffais mes pneus.", {"rattrapage": True})]
    assert stage.pop_dementi(clock.t) is None          # consommé


def test_rattrapage_pas_avant_0_5_s(timeline, clock):
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    # 2 trames de 0,245 s (0,49 s), puis flux épuisé : le silence n'a jamais atteint 0,5 s AVEC une trame.
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1"], step=0.245)
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []
    assert stage.pop_dementi(clock.t) == (DIT_FAUX, FAIT_VRAI)      # pas consommé pour rien


def test_rattrapage_ecart_minimal_de_20_s(timeline, clock):
    assert conversation_module.RATTRAPAGE_MIN_GAP_S == 20.0
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"a0", b"a1", b"a2"])
    try:
        assert engine.run_once() is True                  # servi à t = 100,5
        servi_a = engine._last_rattrapage_at
        assert servi_a == 100.5
        # Un 2e démenti, frais, mais le silence de 0,5 s tombe à 19,5 s du précédent (et 19,75 s à la
        # trame suivante) : pas servi, et PAS consommé.
        clock.t = servi_a + 19.0
        stage.push_dementi("Je fonce", "tu n'as pas bougé", clock.t)
        engine._mic._frames = [b"b0", b"b1", b"b2"]
        assert engine.run_once() is False                 # trop tôt : moins de 20 s depuis le précédent
        assert len(brain.calls) == 1
        assert stage.pop_dementi(clock.t) == ("Je fonce", "tu n'as pas bougé")
        # Un nouveau démenti, frais, 20 s pile après le précédent : servi.
        clock.t = servi_a + 19.5                          # la 2e trame lira t = servi_a + 20,0
        stage.push_dementi("Je fonce", "tu n'as pas bougé", clock.t)
        engine._mic._frames = [b"c0", b"c1", b"c2", b"c3"]
        assert engine.run_once() is True
        assert engine._last_rattrapage_at == servi_a + 20.0
    finally:
        _cleanup_beeps(engine)
    assert len(brain.calls) == 2


def test_dementi_perime_6_s_apres_la_fin_de_la_replique_n_est_pas_dit(timeline, clock):
    from didier_vision.ai import stage as stage_module
    assert stage_module.DEMENTI_TTL_S == 6.0
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t - 6.0)      # réplique d'il y a 6 s, vue à t
    assert stage.pop_dementi(clock.t) == (DIT_FAUX, FAIT_VRAI)  # pile 6 s : encore valable
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t - 6.01)
    assert stage.pop_dementi(clock.t) is None                   # 6,01 s : périmé, jeté
    assert stage.pop_dementi(clock.t) is None
    # Côté moteur (péremption comptée depuis la FIN de la réplique, début de l'écoute) : une ligne
    # vieille de 9 s est servie si l'écoute ne date que de 0,5 s…
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t - 9.0)
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2"])
    try:
        assert engine.run_once() is True
        # …mais jeté si l'écoute dure depuis plus de 6 s sans que les gardes le laissent passer
        # (écart de 20 s : écoute de 25 trames d'1 s, démenti encore là mais périmé à l'ouverture).
        stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
        engine._mic._frames = [b"g%d" % k for k in range(25)]
        engine._mic._step = 1.0
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert len(brain.calls) == 1
    assert stage.pop_dementi(clock.t) is None


def test_david_a_parle_depuis_la_replique_rattrapage_abandonne(timeline, clock):
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    stage.david_a_parle(clock.t + 1.0)
    assert stage.pop_dementi(clock.t + 1.5) is None             # rangé avant sa parole : abandonné
    # Un démenti qui ARRIVE après la parole de David, pour une réplique d'avant, est abandonné aussi
    # (la vérification prend ~1 s) ; celui d'une réplique d'après est conservé.
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    assert stage.pop_dementi(clock.t + 1.5) is None
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t + 2.0)
    assert stage.pop_dementi(clock.t + 2.5) == (DIT_FAUX, FAIT_VRAI)


def test_enonce_de_david_abandonne_le_rattrapage_en_attente(timeline):
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, time.monotonic())
    stage.push_text("Dis donc, tu as bougé ?")
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=["Oui, un peu."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.modes == ["humain"]
    assert "apres_corps" not in brain.calls[0]
    assert stage.pop_dementi(time.monotonic()) is None


def test_pas_de_dementi_pas_de_rattrapage_verificateur_muet(timeline, clock):
    # Vérificateur en panne, muet ou JSON illisible : rien n'est publié sur chat_dementi, l'emplacement
    # est vide, la bouche n'invente jamais un rattrapage.
    stage = StageState()
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"])
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []


def test_rattrapage_jamais_pendant_un_son_de_spectacle(timeline, clock):
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"])
    engine._show_audio_active = lambda: True
    try:
        assert engine.run_once() is False
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []


def test_rattrapage_n_offre_que_dire_aucun_geste_ne_part(timeline, clock):
    # Même si le LLM répondait par un geste, le tour est SPONTANÉ : l'unique réponse attendue est
    # `dire`, rien ne passe par on_move (aucun chemin vers les roues ni vers les gestes).
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    ordres = []
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2"],
                                       brain_deltas=['Je repars ! {"emotion": "happy"}'])
    engine._on_move = ordres.append
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert brain.modes == ["spontane"]
    assert ordres == []
    assert brain.resultats == []
    assert engine._turn_spontane is True


def test_les_lignes_hors_rattrapage_ne_sont_pas_marquees(timeline, clock):
    # Le marquage est propre au tour de rattrapage : le tour d'après publie une ligne ordinaire.
    stage = StageState()
    stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
    lignes = []
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2"])
    engine._on_transcript = lambda role, text, **kw: lignes.append((role, kw))
    try:
        assert engine.run_once() is True
        assert engine._turn_rattrapage is False
        engine._notify_transcript("didier", "Une phrase ordinaire.")
    finally:
        _cleanup_beeps(engine)
    assert lignes == [("didier", {"rattrapage": True}), ("didier", {})]


# --------------------------------------------------------------------------
# Lot B5d (26/12) : la consigne d'un bug joué. Mutations à voir rougir : retenue pendant le son du
# spectacle, après la direction du metteur en scène, sur la parole de David, dite après le bug.
# --------------------------------------------------------------------------

def _moteur_bug(timeline, clock, scene, *, frames=(b"f0", b"f1"), vad_events=(), deltas=("Ma tête ! ", "Au secours."),
                **kw):
    """Moteur dont la consigne du bug « tic » attend ; `scene` : [séquence en scène], que le test change."""
    stage = StageState()
    stage.push_consigne_bug("Ta tête est coincée.", "tic", clock.t)
    engine, brain = _spontane_engine(timeline, stage, clock, frames=list(frames), vad_events=vad_events,
                                     brain_deltas=deltas, **kw)
    engine._show_audio_active = lambda: True            # la séquence du bug joue
    engine._sequence_en_scene = lambda: scene[0]
    ranges = []
    engine._clore_tour = ranges.append
    return engine, brain, stage, ranges


def _dits(timeline):
    return [e[1] for e in timeline if e[0] == "player_play"]


def test_texte_user_du_bug_joue_grave():
    assert conversation_module.BUG_USER_TEXT == (
        "(Tu joues un faux bug devant le public : ton corps le joue déjà, à toi de le dire. Parle au public, à la "
        "première personne et au présent : décris ce qui t'arrive, plains-t'en, exagère de plus en plus. Trois "
        "phrases courtes au plus. N'explique pas que c'est un jeu. N'annonce ni ne demande aucun geste. Ne promets "
        "rien au public et ne lui donne aucune consigne de sécurité, ne lui dis pas de s'écarter : il n'y a aucun "
        "vrai danger. Ne dis jamais « stop » ni « arrête » : ces mots t'arrêtent pour de vrai.)")


def test_consigne_de_bug_servie_tout_de_suite_pendant_sa_sequence(timeline, clock):
    engine, brain, stage, ranges = _moteur_bug(timeline, clock, ["tic"])
    engine._last_spontaneous_at = clock.t                       # ni écart, ni silence minimal
    lignes = []
    engine._on_transcript = lambda role, text, **kw: lignes.append((role, kw))
    stage.push_prompt("Relance.", clock.t)                      # la direction du metteur en scène attend
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert engine._mic._frames == [b"f1"]                       # servie à la première trame
    assert ("brain_stream_reply", conversation_module.BUG_USER_TEXT) in timeline
    assert brain.calls[0]["direction"] == "Ta tête est coincée."
    assert brain.modes == ["spontane"]                          # `dire` seul
    assert _dits(timeline) == [b"PCM:Ma t\xc3\xaate !", b"PCM:Au secours."]
    assert len(ranges) == 1 and engine._turn_bug is None
    # Un bug est joué : ses lignes ne sont jamais vérifiées, donc jamais démenties.
    assert lignes and all(ligne == ("didier", {"rattrapage": True}) for ligne in lignes)
    assert stage.pop_prompt(clock.t) == "Relance."


def test_la_voix_du_court_circuit_est_deformee_pour_ce_tour_seulement(timeline, clock, monkeypatch):
    monkeypatch.setitem(conversation_module.VOIX_DE_BUG, "tic", lambda pcm, taux: b"JUS%d:" % taux + pcm)
    engine, _brain, _stage, _ranges = _moteur_bug(timeline, clock, ["tic"])
    try:
        assert engine.run_once() is True
        assert _dits(timeline) == [b"JUS22050:PCM:Ma t\xc3\xaate !", b"JUS22050:PCM:Au secours."]
        engine._handle_event(Sentence("Normal."), {"first_sentence_at": None, "first_play_at": None})
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline)[-1] == b"PCM:Normal."


@pytest.mark.parametrize("scene", ["", None, "coupure"])
def test_consigne_de_bug_jamais_hors_de_sa_sequence(timeline, clock, scene):
    engine, brain, _stage, _ranges = _moteur_bug(timeline, clock, [scene], frames=[b"f"] * 7)
    try:
        assert engine.run_once() is False                       # micro épuisé, rien servi
    finally:
        _cleanup_beeps(engine)
    assert brain.calls == []


def test_consigne_de_bug_jamais_devant_david(timeline, clock):
    """Il parle : elle attend la fin de sa phrase, qui la fait tomber."""
    engine, brain, stage, _ranges = _moteur_bug(
        timeline, clock, [""], frames=[b"f0", b"f1", b"f2"], stt_text="Ça va Didier ?", step=0.1,
        vad_events=[VadEvent("speech_start", 0), None, VadEvent("speech_end", 60)])
    engine._sequence_en_scene = lambda: "tic" if engine._mic._frames != [b"f1", b"f2"] else ""
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert [c["direction"] for c in brain.calls] == [None]
    assert stage.pop_consigne_bug("tic", clock.t) is None


def test_bug_coupe_pendant_que_le_modele_repond_rien_n_est_dit(timeline, clock):
    scene = ["tic"]
    engine, brain, _stage, ranges = _moteur_bug(timeline, clock, scene)
    ouvrir = brain.tour

    def tour(*a, **k):
        scene[0] = ""
        return ouvrir(*a, **k)

    brain.tour = tour
    lignes, engine._on_transcript = _transcript_recorder()
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == [] and lignes == []
    assert ranges == []                 # rien dans l'historique : il ne le jouera pas au tour suivant
    assert timeline[-1] == ("mic_start",) and engine._turn_bug is None


@pytest.mark.parametrize("phrase,dits", [(1, []), (2, [b"PCM:Ma t\xc3\xaate !", b"PCM:Au secours."])])
def test_bug_coupe_pendant_la_synthese(timeline, clock, phrase, dits):
    """Avant le premier son : muet. Voix déjà partie : elle finit."""
    scene = ["tic"]
    engine, _brain, _stage, ranges = _moteur_bug(timeline, clock, scene)
    synthese, appels = engine._tts.synthesize, []

    def synthesize(texte):
        appels.append(texte)
        if len(appels) == phrase:
            scene[0] = ""
        return synthese(texte)

    engine._tts.synthesize = synthesize
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == dits
    assert len(ranges) == (1 if dits else 0)


# --- STOP IMPRO pendant un tour (29/12) : une initiative ne commence plus, la réponse promise se dit ---

def _moteur_initiative(timeline, clock, *, due=False, **kw):
    stage = StageState(impro_suivie=True)
    stage.set_impro(True, clock.t + 3.0)                       # le sélecteur bat encore quand elle est servie
    stage.push_prompt("Relance.", clock.t + 3.0, due)
    engine, brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"],
                                     brain_deltas=("Dis-moi. ", "Tu viens ?"), **kw)
    ranges = []
    engine._clore_tour = ranges.append
    return engine, brain, stage, ranges


@pytest.mark.parametrize("due, dits, clos", [(False, [], 0), (True, [b"PCM:Dis-moi.", b"PCM:Tu viens ?"], 1)])
def test_impro_eteinte_pendant_que_le_modele_repond(timeline, clock, due, dits, clos):
    engine, brain, stage, ranges = _moteur_initiative(timeline, clock, due=due)
    ouvrir = brain.tour

    def tour(*a, **k):
        stage.set_impro(False, clock.t)
        return ouvrir(*a, **k)

    brain.tour = tour
    lignes, engine._on_transcript = _transcript_recorder()
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == dits and len(lignes) == len(dits)
    assert len(ranges) == clos          # rien dit, rien retenu
    assert timeline[-1] == ("mic_start",) and engine._turn_initiative is False


@pytest.mark.parametrize("phrase, dits", [(1, []), (2, [b"PCM:Dis-moi."])])
def test_impro_eteinte_pendant_la_synthese_la_phrase_commencee_finit(timeline, clock, phrase, dits):
    """Avant le premier son : muet. Après : la phrase qui joue finit (jamais d'interrupt), la suivante ne part pas."""
    engine, _brain, stage, ranges = _moteur_initiative(timeline, clock)
    synthese, appels = engine._tts.synthesize, []

    def synthesize(texte):
        appels.append(texte)
        if len(appels) == phrase:
            stage.set_impro(False, clock.t)
        return synthese(texte)

    engine._tts.synthesize = synthesize
    lignes, engine._on_transcript = _transcript_recorder()
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == dits and "player_interrupt" not in [e[0] for e in timeline]
    assert len(ranges) == (1 if dits else 0)    # ce qui a été dit reste dans la conversation
    assert lignes == [("didier", "Dis-moi.")][:len(dits)]       # jamais dite, jamais écrite


@pytest.mark.parametrize("due, attente, dits", [
    (True, 0.0, [b"PCM:Alors, on y va ?"]),     # 20 s de séquence : elle attend, puis se dit
    (False, 0.0, []),                           # une initiative se périme pendant ce temps
    (True, 9.0, [b"PCM:Alors, on y va ?"]),     # l'écart entre tours spontanés ne la retient pas
], ids=["promise", "initiative", "promise_malgre_l_ecart"])
def test_la_reponse_promise_attend_la_fin_d_une_sequence(timeline, clock, due, attente, dits):
    stage = StageState()
    stage.push_prompt("Il s'appelle Titan.", clock.t, due)
    engine, _brain = _spontane_engine(timeline, stage, clock, frames=[b"f"] * 40)
    fin = clock.t + 20.0
    engine._show_audio_active = lambda: clock.t < fin
    engine._last_spontaneous_at = fin + attente - 10.0          # l'écart de 10 s court encore `attente` s
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == dits


def test_la_reponse_promise_attend_que_didier_ait_fini_de_parler(timeline, clock):
    """Arrivée 12 s avant que l'écoute reprenne : ses 8 s partent de là."""
    stage = StageState()
    stage.push_prompt("Il s'appelle Titan.", clock.t - 12.0, due=True)
    engine, _brain = _spontane_engine(timeline, stage, clock, frames=[b"f"] * 5)
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == [b"PCM:Alors, on y va ?"]


def test_chat_eteint_la_reponse_promise_tombe(timeline):
    """Sinon elle sortirait au rallumage, des minutes plus tard."""
    stage = StageState()
    stage.push_prompt("Il s'appelle Titan.", time.monotonic(), due=True)
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=["Bien."])
    fini, allume = threading.Event(), types.SimpleNamespace(is_set=lambda: False, wait=lambda timeout: fini.set())
    try:
        engine.run_forever(fini, allume)
    finally:
        _cleanup_beeps(engine)
    assert stage.pop_prompt(time.monotonic(), due=True) is None


@pytest.mark.parametrize("due, panne, ordre", [
    (False, None, ["synthese", "ligne", "son"]),
    (True, None, ["ligne", "synthese", "son"]),         # la réponse promise garde l'ordre des réponses
    (False, "mute", ["ligne"]),                         # texte sans voix : la ligne part quand même
], ids=["initiative", "reponse_promise", "initiative_muette"])
def test_la_ligne_d_une_initiative_attend_sa_synthese(timeline, clock, due, panne, ordre):
    stage = StageState(impro_suivie=True)
    stage.set_impro(True, clock.t + 3.0)
    stage.push_prompt("Relance.", clock.t + 3.0, due)
    if panne:
        stage.set_fault(panne, {}, 60_000, clock.t)
    engine, _brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"])
    engine._on_transcript = lambda role, text, **kw: timeline.append(("ligne", text))
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    noms = {"tts_synthesize": "synthese", "player_play": "son", "ligne": "ligne"}
    assert [noms[e[0]] for e in timeline if e[0] in noms] == ordre


@pytest.mark.parametrize("due, dits", [
    (False, [b"PCM:Un.", b"PCM:Deux."]), (True, [b"PCM:Un.", b"PCM:Deux.", b"PCM:Trois."])],
    ids=["lance_par_lui", "lance_par_david"])
def test_impro_eteinte_pendant_la_deuxieme_phrase_d_un_bug(timeline, clock, due, dits):
    """Le bug reste en scène : seul STOP IMPRO peut couper sa voix, et seulement s'il l'a lancé de lui-même."""
    stage = StageState(impro_suivie=True)
    stage.set_impro(True, clock.t)
    stage.push_consigne_bug("Ta tête est coincée.", "tic", clock.t, due)
    engine, _brain = _spontane_engine(timeline, stage, clock, frames=[b"f0", b"f1"],
                                      brain_deltas=("Un. ", "Deux. ", "Trois."))
    engine._sequence_en_scene = lambda: "tic"
    jouer = engine._player.play

    def play(pcm, taux):
        jouer(pcm, taux)
        if pcm == b"PCM:Deux.":
            stage.set_impro(False, clock.t)

    engine._player.play = play
    lignes, engine._on_transcript = [], lambda role, text, **kw: lignes.append(text)
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == dits and "player_interrupt" not in [e[0] for e in timeline]
    assert lignes == [d.decode()[4:] for d in dits]


class _VraiSon:
    """Le vrai AudioPlayer ; seul `aplay` est faux. La première phrase dure jusqu'à ce que `attendre` soit
    levé, plus une demi-seconde (dix lectures de l'interrupteur)."""

    def __init__(self, timeline, attendre, au_premier=lambda: None, duree=0.5):
        self.sortis, self.premier_fini = [], threading.Event()
        self._timeline, self._attendre, self._au_premier, self._duree = timeline, attendre, au_premier, duree
        self.player = AudioPlayer("mixette", run_cmd=self._lancer)

    def _lancer(self, cmd):
        with open(cmd[-1], "rb") as f:
            self.sortis.append(f.read().split(b"PCM:")[1].decode())
        return types.SimpleNamespace(wait=self._jouer, terminate=lambda: self._timeline.append(("son_coupe",)))

    def _jouer(self):
        if len(self.sortis) == 1:
            assert self._attendre.wait(10)
            self._au_premier()
            time.sleep(self._duree)
            self._timeline.append(("fin_du_son",))
            self.premier_fini.set()


TROIS = ["Un. ", "Deux. ", 'Trois. {"emotion": "happy"}']


def _moteur_vrai_son(timeline, deltas=TROIS):
    """Impro allumée, éteinte pendant la première phrase, une fois les trois données au lecteur."""
    stage, donnees = StageState(impro_suivie=True), threading.Event()
    stage.set_impro(True, time.monotonic() + 60.0)          # rien ne périme, même sur une machine lente
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=list(deltas))
    engine._sequence_en_scene = lambda: "tic"
    son = _VraiSon(timeline, donnees, lambda: stage.set_impro(False, time.monotonic()))
    engine._player, jouer, compte = son.player, son.player.play, []

    def play(pcm, taux):
        jouer(pcm, taux)
        compte.append(pcm)
        if len(compte) == 3:
            donnees.set()

    son.player.play = play
    return engine, brain, stage, son, donnees


HAPPY = RosMessage(FACE, json.dumps("joie"))


@pytest.mark.parametrize("bug, due, sortis, dit, visage", [
    (None, False, ["Un."], "Un.", IDLE), ("tic", False, ["Un."], "Un.", IDLE),
    (None, True, ["Un.", "Deux.", "Trois."], None, HAPPY), ("tic", True, ["Un.", "Deux.", "Trois."], None, HAPPY),
], ids=["initiative", "bug_de_didier", "reponse_promise", "bug_de_david"])
def test_impro_eteinte_les_phrases_deja_en_file(timeline, bug, due, sortis, dit, visage):
    engine, brain, _stage, son, _donnees = _moteur_vrai_son(timeline)
    try:
        assert engine._serve_prompt("Relance.", bug, due) is True
    finally:
        _cleanup_beeps(engine)
        son.player.stop()
    assert son.sortis == sortis and ("son_coupe",) not in timeline
    assert (brain.tours_clos, brain.dit) == (1, dit)        # l'historique garde ce qui a été joué
    # La bouche s'arrête après la phrase en cours, puis le visage.
    assert timeline[timeline.index(("fin_du_son",)):] == [
        ("fin_du_son",), ("publish", SPEAKING_STOP), ("publish", visage), ("mic_start",)]


@pytest.mark.parametrize("tour, allumee, servi", [
    ("initiative", False, 0), ("initiative", True, 1), ("promise", False, 1), ("david", False, 1)])
def test_impro_eteinte_seule_une_initiative_ne_se_rattrape_pas(timeline, clock, tour, allumee, servi):
    """Essai en sim du 29/12 : « Bon, d'accord, j'ai brodé », deux secondes après STOP IMPRO."""
    stage = StageState(impro_suivie=True)
    stage.set_impro(True, clock.t)
    engine, brain = _rattrapage_engine(timeline, stage, clock, frames=[b"f0", b"f1", b"f2", b"f3"])
    try:
        engine._serve_prompt("Relance.")                    # seule la DERNIÈRE réplique compte
        if tour == "david":
            engine._speak_reply("Ça va ?")
        elif tour == "promise":
            engine._serve_prompt("Relance.", None, True)
        avant = len(brain.calls)
        stage.set_impro(allumee, clock.t)
        stage.push_dementi(DIT_FAUX, FAIT_VRAI, clock.t)
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    assert [c["user_text"] for c in brain.calls[avant:]] == [TEXTE_RATTRAPAGE] * servi
    assert stage.pop_dementi(clock.t) is None               # jeté pour de bon : rallumer ne le ressort pas


@pytest.mark.parametrize("initiative, sortis", [(True, ["Un."]), (False, ["Un.", "Deux.", "Trois."])])
def test_impro_eteinte_pendant_un_rattrapage(timeline, initiative, sortis):
    engine, brain, _stage, son, _donnees = _moteur_vrai_son(timeline)
    engine._derniere_initiative = initiative
    try:
        assert engine._serve_rattrapage(DIT_FAUX, FAIT_VRAI) is True
    finally:
        _cleanup_beeps(engine)
        son.player.stop()
    assert son.sortis == sortis and brain.tours_clos == 1


def test_impro_eteinte_les_phrases_en_file_d_une_reponse_a_david(timeline):
    engine, brain, stage, son, _donnees = _moteur_vrai_son(timeline)
    stage.push_text("Ça va ?")
    engine._biper = lambda: None
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
        son.player.stop()
    assert son.sortis == ["Un.", "Deux.", "Trois."] and (brain.tours_clos, brain.dit) == (1, None)


def test_une_reponse_a_david_en_panne_dit_sa_file_avant_de_rendre_la_main(timeline):
    """Sinon STOP IMPRO, au tour d'initiative suivant, retirerait la fin de la réponse à David."""
    engine, _brain, stage, son, donnees = _moteur_vrai_son(timeline)
    synthese = engine._tts.synthesize

    def synthesize(texte):
        if texte == "Trois.":
            donnees.set()
            raise RuntimeError("panne de voix simulée (test)")
        return synthese(texte)

    engine._tts.synthesize = synthesize
    stage.push_text("Ça va ?")
    engine._biper = lambda: None
    try:
        assert engine.run_once() is False
        assert son.sortis == ["Un.", "Deux."] and son.player.vider_file() == 0
    finally:
        _cleanup_beeps(engine)
        son.player.stop()


@pytest.mark.parametrize("panne", [False, True], ids=["synthese_lente", "synthese_en_panne"])
def test_impro_eteinte_pendant_que_la_suite_se_prepare(timeline, panne):
    """La deuxième phrase est en file, la troisième bloque la synthèse, ou la casse : la deuxième ne sort pas."""
    engine, brain, _stage, son, donnees = _moteur_vrai_son(timeline)
    synthese = engine._tts.synthesize

    def synthesize(texte):
        if texte == "Trois.":
            donnees.set()
            if panne:
                raise RuntimeError("panne de voix simulée (test)")
            assert son.premier_fini.wait(10)
            time.sleep(0.2)                     # le lecteur aurait le temps de passer à la suivante
        return synthese(texte)

    engine._tts.synthesize = synthesize
    try:
        assert engine._serve_prompt("Relance.") is not panne
        son.player.drain()
    finally:
        _cleanup_beeps(engine)
        son.player.stop()
    assert son.sortis == ["Un."] and brain.dit == "Un."
    assert timeline[-2:] == [("publish", IDLE), ("mic_start",)]


def test_rallumer_pendant_la_phrase_ne_ramene_pas_la_suite(timeline):
    engine, _brain, stage, son, donnees = _moteur_vrai_son(timeline)
    synthese = engine._tts.synthesize

    def synthesize(texte):
        if texte == "Trois.":
            donnees.set()
            assert son.premier_fini.wait(10)
            stage.set_impro(True, time.monotonic() + 60.0)
        return synthese(texte)

    engine._tts.synthesize = synthesize
    try:
        engine._serve_prompt("Relance.")
    finally:
        _cleanup_beeps(engine)
        son.player.stop()
    assert son.sortis == ["Un."]


def test_impro_eteinte_pendant_la_synthese_de_la_derniere_phrase_visage_neutre(timeline):
    """Son émotion est celle d'une phrase jamais dite."""
    stage = StageState(impro_suivie=True)
    stage.set_impro(True, time.monotonic() + 60.0)
    engine, brain = _make_stage_engine(timeline, stage, brain_deltas=["Un. ", 'Deux {"emotion": "happy"}'])
    synthese = engine._tts.synthesize

    def synthesize(texte):
        if texte == "Deux":             # sans point : elle sort à la fin du flux, l'émotion est déjà lue
            stage.set_impro(False, time.monotonic())
        return synthese(texte)

    engine._tts.synthesize = synthesize
    try:
        engine._serve_prompt("Relance.")
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == [b"PCM:Un."] and brain.dit == "Un."
    assert timeline[-3:] == [("publish", SPEAKING_STOP), ("publish", IDLE), ("mic_start",)]


def test_impro_eteinte_david_a_toujours_sa_reponse(timeline):
    stage = StageState(impro_suivie=True)
    stage.push_text("Ça va ?")
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=["Très bien."])
    try:
        assert engine.run_once() is True
    finally:
        _cleanup_beeps(engine)
    assert _dits(timeline) == [b"PCM:Tr\xc3\xa8s bien."]


# --- Couper la parole à Didier (T188, au casque) ----------------------------

class SttParTranche(GuardStt):
    """STT de garde qui rend un texte par tranche (clé = octets), « ? » sinon."""

    def __init__(self, textes):
        super().__init__("")
        self.textes = textes

    def transcribe(self, pcm, sample_rate):
        self.text = self.textes.get(pcm, "?")
        return super().transcribe(pcm, sample_rate)


def _dites(timeline):
    return [event[1] for event in timeline if event[0] == "tts_synthesize"]


def _coupeur(timeline, stt, **options):
    """Moteur au casque ; la 2e phrase de Didier attend que David l'ait coupé."""
    ordres, on_move = _ordres_thread_safe()
    tenu = {}
    options.setdefault("pause", lambda: tenu["player"].interrupted.wait(timeout=WAIT_S))
    engine, mic, vad, player, lines, states = _guard_engine(
        timeline, stt=stt, on_move=on_move, coupe_parole=True, **options)
    tenu["player"] = player
    return engine, mic, player, lines, ordres


def test_coupe_parole_didier_se_tait_et_repond_a_la_phrase(timeline):
    engine, _mic, _player, lines, ordres = _coupeur(timeline, GuardStt("Attends, regarde le chien"))
    assert engine.run_once() is False
    assert _dites(timeline) == ["Première phrase."]
    assert ordres == []                          # couper la parole n'arrête pas la route
    assert ("david", "Attends, regarde le chien") not in lines     # publiée par SON tour
    engine._brain.pause = lambda: None
    engine._guard_vad = None                     # le tour suivant n'est pas recoupé
    assert engine.run_once() is True
    appel = engine._brain.calls[-1]
    assert appel["user_text"] == "Attends, regarde le chien"
    assert "couper la parole" in appel["direction"]
    assert lines.count(("david", "Attends, regarde le chien")) == 1
    assert engine._parole is None                # servie une seule fois


@pytest.mark.parametrize("entendu", [
    "Oui.",                          # un mot : acquiescement
    "La première phrase",            # écho de Didier (haut-parleurs)
])
def test_coupe_parole_un_mot_ou_un_echo_ne_coupe_pas(timeline, entendu):
    stt = GuardStt(entendu)

    def pause():
        stt.returned.wait(timeout=WAIT_S)
        time.sleep(0.2)

    engine, _mic, player, _lines, _ordres = _coupeur(
        timeline, stt, pause=pause, deltas=["La première phrase. ", "Deuxième phrase."])
    assert engine.run_once() is True
    assert stt.calls
    assert _dites(timeline) == ["La première phrase.", "Deuxième phrase."]
    assert not player.interrupted.is_set() and engine._parole is None


def _phrase_longue(monkeypatch, timeline, textes, **options):
    """Phrase en deux tranches : `a` coupe Didier, la fin n'est lue qu'ensuite."""
    monkeypatch.setattr("didier_vision.ai.ecoute_garde.COUPE_TRANCHE_S", 10 / 32000)  # 10 octets
    stt = SttParTranche(textes)
    coupe = threading.Event()
    mic = GuardMic(timeline, [b"g0", b"aaaa", b"bb"], gates={2: coupe})
    engine, mic, player, lines, ordres = _coupeur(
        timeline, stt, mic=mic, events=[START, None, END], **options)
    interrompre = player.interrupt

    def interrupt():
        interrompre()
        coupe.set()                 # Didier s'est tu : David finit sa phrase
    player.interrupt = interrupt
    return engine, stt, lines, ordres


DEBUT, FIN, ENTIERE = b"PREROLLaaaa", b"PREROLLbb", b"PREROLLaaaabb"


def test_coupe_parole_attend_la_fin_de_la_phrase(monkeypatch, timeline):
    engine, stt, _lines, _ordres = _phrase_longue(monkeypatch, timeline, {
        DEBUT: "Va voir le", FIN: "banc", ENTIERE: "Va voir le banc"})
    assert engine.run_once() is False
    assert [pcm for pcm, _ in stt.calls] == [DEBUT, FIN, ENTIERE]
    assert engine._parole == "Va voir le banc"


def test_coupe_parole_phrase_entiere_illisible_garde_les_tranches(monkeypatch, timeline):
    engine, *_ = _phrase_longue(monkeypatch, timeline, {
        DEBUT: "Va voir le", FIN: "banc", ENTIERE: None})
    assert engine.run_once() is False
    assert engine._parole == "Va voir le banc"


def _deux_phrases(timeline, seconde, *, deja_en_train):
    """David coupe Didier, puis dit `seconde`. `deja_en_train` : il l'a commencée quand Didier
    voit la coupure ; sinon le fil de conversation tarde (attente du LLM) et elle est finie."""
    coupe = threading.Event()
    mic = GuardMic(timeline, [b"a0", b"a1", b"b0", b"b1"], gates={2: coupe})
    stt = SttParTranche({b"PREROLLa1": "Va voir le banc", b"PREROLLb1": seconde})
    engine, mic, player, _lines, ordres = _coupeur(
        timeline, stt, mic=mic, events=[START, END] * 2,
        pause=lambda: _wait_until(lambda: mic.reads >= (3 if deja_en_train else 4)))
    interrompre = player.interrupt

    def interrupt():
        interrompre()
        coupe.set()
    player.interrupt = interrupt
    assert engine.run_once() is False
    return engine, ordres


@pytest.mark.parametrize("deja_en_train", [True, False])
def test_coupe_parole_stop_dit_apres_la_phrase_arrete(timeline, deja_en_train):
    # Relecture du 26/12 : le thread STT s'arrêtait à la première phrase, ce « Stop ! » se perdait.
    engine, ordres = _deux_phrases(timeline, "Stop !", deja_en_train=deja_en_train)
    assert ordres == [STOP_DAVID]
    assert engine._parole is None       # « Va voir le banc » n'est pas servi après l'arrêt


@pytest.mark.parametrize("seconde, ordres_attendus, parole", [
    ("Stop !", [STOP_DAVID], None), ("et le chien", [], "Va voir le banc et le chien")])
def test_coupe_parole_ce_qui_est_dit_pendant_la_transcription_est_entendu(
        monkeypatch, timeline, seconde, ordres_attendus, parole):
    # Essai en sim du 26/12 : phrase finie, plus personne n'écoutait le temps de la transcrire.
    engine, stt, _lines, ordres = _phrase_longue(monkeypatch, timeline, {
        DEBUT: "Va voir le", FIN: "banc", ENTIERE: "Va voir le banc", b"PREROLLs1": seconde})
    mic, suite = engine._mic, threading.Event()
    mic._frames += [b"s0", b"s1"]
    mic._gates[3] = suite
    engine._guard_vad._events += [START, END]
    transcrire = stt.transcribe

    def transcribe(pcm, sample_rate):
        if pcm == ENTIERE:
            assert engine._guard._finir.wait(timeout=WAIT_S)
            time.sleep(0.1)             # le lecteur a vu la fin de phrase : il doit continuer
            suite.set()
            _wait_until(lambda: mic.reads == 5)
        return transcrire(pcm, sample_rate)
    stt.transcribe = transcribe
    assert engine.run_once() is False
    assert ordres == ordres_attendus and engine._parole == parole


def test_ecoute_garde_une_tranche_jetee_ne_compte_plus_comme_attendue(timeline):
    # Sinon l'écoute l'attendrait 15 s à la fin de la phrase.
    garde = EcouteGarde(mic=GuardMic(timeline, []), vad=GuardVad([]), stt=GuardStt(),
                        stt_lock=threading.Lock(), emit_stop=lambda: None,
                        interrupt_audio=lambda: None, should_listen=lambda: True)
    for tranche in (b"a", b"b", b"c"):
        garde._push(tranche)
    assert garde._segments.unfinished_tasks == garde._segments.qsize() == 2


def test_coupe_parole_deux_phrases_de_suite_sont_gardees(timeline):
    engine, ordres = _deux_phrases(timeline, "Et le chien", deja_en_train=True)
    assert ordres == [] and engine._parole == "Va voir le banc Et le chien"


def test_coupe_parole_stop_en_fin_de_phrase_arrete(monkeypatch, timeline):
    engine, stt, lines, ordres = _phrase_longue(monkeypatch, timeline, {
        DEBUT: "Non mais attends", FIN: "stop !", ENTIERE: "Non mais attends stop !"})
    assert engine.run_once() is False
    assert ordres == [STOP_DAVID]
    assert [pcm for pcm, _ in stt.calls] == [DEBUT, FIN]    # sans attendre la phrase entière
    assert engine._parole is None and lines[-1] == ("david", "stop !")


def test_coupe_parole_stop_deja_dit_par_didier_arrete_quand_meme(timeline):
    # Au casque Didier ne s'entend pas : ce « Stop ! » est de David, pas un écho.
    engine, _mic, _player, _lines, ordres = _coupeur(
        timeline, GuardStt("Stop !"), deltas=["Dis-moi stop. ", "Deuxième phrase."])
    assert engine.run_once() is False
    assert ordres == [STOP_DAVID] and engine._parole is None


def _garde_seule(timeline, stt, ordres, mic=None, vad=None):
    return EcouteGarde(mic=mic or GuardMic(timeline, []), vad=vad or GuardVad([]), stt=stt,
                       stt_lock=threading.Lock(), emit_stop=lambda: ordres.append("stop"),
                       interrupt_audio=lambda: None, should_listen=lambda: True, coupe_parole=True)


def test_coupe_parole_stop_pas_chasse_par_la_phrase_suivante(timeline):
    # Relectures du 27/12 : STT lent, « Stop ! » en attente, puis une phrase en trois tranches.
    ordres = []
    garde = _garde_seule(timeline, SttParTranche({b"s": "Stop !", b"p": "viens par ici"}), ordres)
    for tranche in (b"s", b"p", b"p", b"p"):
        garde._push(tranche)
    garde._reader_done.set()
    garde._transcriber.start()
    garde._transcriber.join(WAIT_S)
    assert ordres == ["stop"] and garde.parole is None


def test_coupe_parole_rien_n_est_servi_si_un_stop_peut_encore_arriver(monkeypatch, timeline):
    # Relectures du 27/12 : le stop partait après l'attente, puis « Va voir le banc » relançait.
    monkeypatch.setattr("didier_vision.ai.ecoute_garde.COUPE_ATTENTE_S", 0.3)
    ordres, libre = [], threading.Event()
    stt = SttParTranche({b"p": "Va voir le banc", b"s": "Stop !"})
    transcrire = stt.transcribe

    def transcribe(pcm, sample_rate):
        if pcm == b"s":
            libre.wait(WAIT_S)
        return transcrire(pcm, sample_rate)
    stt.transcribe = transcribe
    garde = _garde_seule(timeline, stt, ordres)
    garde._push(b"p", entiere=True)
    garde._push(b"s")
    garde._reader_done.set()
    garde._transcriber.start()
    garde.finir_phrase()
    garde.close()
    assert ordres == [] and garde.coupee and garde.parole is None
    debut = time.monotonic()
    garde.finir_phrase()        # second appel (sortie d'une réplique coupée) : n'attend pas encore
    assert time.monotonic() - debut < 0.2
    libre.set()
    garde._transcriber.join(WAIT_S)
    assert ordres == ["stop"] and garde.parole is None


def test_coupe_parole_des_bruits_ne_retiennent_pas_la_conversation(monkeypatch, timeline):
    # Relecture du 27/12 : chaque toux relançait l'attente, jusqu'à 15 s.
    monkeypatch.setattr("didier_vision.ai.ecoute_garde.COUPE_ATTENTE_BRUIT_S", 0.3)
    garde = _garde_seule(timeline, GuardStt("?"), [])
    garde._transcriber.start()      # lecteur jamais fini : il resterait toujours un bruit à juger
    debut = time.monotonic()
    garde.finir_phrase()
    assert 0.3 <= time.monotonic() - debut < 2.0
    garde._reader_done.set()


def test_coupe_parole_phrase_a_cheval_sur_la_fin_de_didier(timeline):
    # David parle encore quand la dernière phrase finit : sa phrase n'est pas perdue.
    fini = threading.Event()
    mic = GuardMic(timeline, GUARD_FRAMES, gates={2: fini})
    engine, mic, player, _lines, _ordres = _coupeur(
        timeline, GuardStt("Et le chien alors"), mic=mic,
        pause=lambda: _wait_until(lambda: mic.reads == 2))
    player._on_drain = lambda: threading.Timer(0.2, fini.set).start()
    assert engine.run_once() is False
    assert _dites(timeline) == ["Première phrase.", "Deuxième phrase."]
    assert engine._parole == "Et le chien alors"


def test_coupe_parole_pendant_la_fin_d_une_reponse_en_panne(timeline):
    # Le modèle casse ; David parle pendant que Didier finit ce qu'il avait en file : gardé pour le tour suivant.
    fini = threading.Event()
    mic = GuardMic(timeline, GUARD_FRAMES, gates={2: fini})
    engine, mic, player, _lines, _ordres = _coupeur(
        timeline, GuardStt("Et le chien alors"), mic=mic, raise_after_pause=True,
        pause=lambda: _wait_until(lambda: mic.reads == 2))
    player._on_drain = lambda: threading.Timer(0.2, fini.set).start()
    assert engine.run_once() is False
    assert engine._parole == "Et le chien alors"


def test_coupe_parole_bruit_sur_la_fin_la_replique_finit_normalement(timeline):
    # La bouche s'arrête dès que Didier a fini, une seule fois, et le tour va au bout.
    fini = threading.Event()
    mic = GuardMic(timeline, GUARD_FRAMES, gates={2: fini})
    engine, mic, player, _lines, _ordres = _coupeur(
        timeline, GuardStt("?"), mic=mic, pause=lambda: _wait_until(lambda: mic.reads == 2))
    player._on_drain = lambda: threading.Timer(0.2, fini.set).start()
    assert engine.run_once() is True
    publies = [event[1] for event in timeline if event[0] == "publish"]
    assert publies.count(SPEAKING_STOP) == 1 and engine._parole is None


def test_coupe_parole_bouche_fermee_avant_l_attente(monkeypatch, timeline):
    engine, *_ = _coupeur(timeline, GuardStt("jamais"), mic=GuardMic(timeline, [], endless=True),
                          events=[], pause=lambda: None)
    publies = []
    monkeypatch.setattr(EcouteGarde, "finir_phrase", lambda _garde: publies.extend(
        event[1] for event in timeline if event[0] == "publish"))
    assert engine.run_once() is True
    assert SPEAKING_STOP in publies


def test_coupe_parole_sans_parole_la_fin_de_replique_n_attend_pas(timeline):
    mic = GuardMic(timeline, [], endless=True)      # salle calme, micro ouvert
    engine, *_ = _coupeur(timeline, GuardStt("jamais"), mic=mic, events=[], pause=lambda: None)
    debut = time.monotonic()
    assert engine.run_once() is True
    assert time.monotonic() - debut < 1.0
    publies = [event[1] for event in timeline if event[0] == "publish"]
    assert publies.count(SPEAKING_STOP) == 1


@pytest.mark.parametrize("geste, _ordre", GESTES_DE_MARCHE)
def test_coupe_parole_le_geste_de_la_replique_coupee_ne_part_pas(timeline, geste, _ordre):
    tenu = {}
    mic = GuardMic(timeline, GUARD_FRAMES, release_on_start=True)
    engine, _mic, player, _lines, ordres = _coupeur(
        timeline, GuardStt("Non, plutôt la fontaine"), mic=mic,
        deltas=Reponses([geste, GUARD_DELTAS]),
        pause_avant_geste=lambda: tenu["player"].interrupted.wait(timeout=WAIT_S))
    tenu["player"] = player
    assert engine.run_once() is False
    assert ordres == [] and engine._parole == "Non, plutôt la fontaine"


def test_coupe_parole_phrase_trop_longue_jugee_par_ses_tranches(monkeypatch, timeline):
    # Jamais une longue transcription, qui retiendrait un « Stop ! » dit derrière elle.
    monkeypatch.setattr("didier_vision.ai.ecoute_garde.COUPE_PHRASE_MAX_S", 10 / 32000)
    engine, stt, _lines, _ordres = _phrase_longue(monkeypatch, timeline, {
        DEBUT: "Va voir le", FIN: "banc", ENTIERE: "jamais transcrite"})
    assert engine.run_once() is False
    assert [pcm for pcm, _ in stt.calls] == [DEBUT, FIN]
    assert engine._parole == "Va voir le banc"


def test_coupe_parole_oubliee_si_le_chat_est_coupe(timeline):
    engine, *_ = _coupeur(timeline, GuardStt("Attends, regarde le chien"))
    engine._parole = "vieille phrase"
    arret, actif = threading.Event(), threading.Event()
    fil = threading.Thread(target=engine.run_forever, args=(arret, actif), daemon=True)
    fil.start()
    try:
        assert _wait_until(lambda: engine._parole is None)
    finally:
        arret.set()
        fil.join(WAIT_S)


@pytest.mark.parametrize("spectacle,bips", [(False, True), (True, False)])
def test_pas_de_bips_de_reflexion_sur_une_chanson(spectacle, bips):
    """T216 (David, 28/12 : « plein de bips pendant la chanson »)."""
    timeline, stage = [], StageState()
    engine, _brain = _make_stage_engine(timeline, stage, brain_deltas=['Salut. {"emotion": "happy"}'])
    engine._show_audio_active = lambda: spectacle
    try:
        engine._biper()
    finally:
        _cleanup_beeps(engine)
    assert ("player_play_async_raw" in _tags(timeline)) is bips


# --------------------------------------------------------------------------
# Revue externe 6.5 : le budget de la tâche se relit au départ du geste de continuation.
# --------------------------------------------------------------------------

def _continuation_a(timeline, clock, avant_le_geste, garde=None):
    task = _tache_en_attente(clock.t)
    engine, brain, ordres = _tache_engine(
        timeline, clock, task, deltas=_geste_puis_dire("avancer", "Encore un bout.", metres=2))
    engine._closed_guard = garde
    brain.pause_avant_geste = avant_le_geste
    try:
        engine.run_once()
    finally:
        _cleanup_beeps(engine)
    return task, brain, ordres


def test_continuation_le_llm_repond_apres_le_budget_rien_ne_part(timeline, clock):
    task, brain, ordres = _continuation_a(timeline, clock, lambda: setattr(clock, "t", clock.t + 180.0))
    assert ordres == [] and task.last_close == "budget"
    assert brain.resultats == ["Refusé : ta tâche est finie : tu ne fais plus de geste pour elle."]


def test_continuation_un_stop_tardif_pendant_l_attente_de_la_garde_rien_ne_part(timeline, clock):
    """La tâche se ferme APRÈS le premier contrôle : relue au moment de publier."""
    class Garde:
        def join_transcriber(self, _timeout):
            task_vue[0].close("stop")
            return True

    task_vue = []
    vrai = MoveTask.suite_permise

    def suivre(self, now):
        task_vue[:] = [self]
        return vrai(self, now)

    MoveTask.suite_permise = suivre
    try:
        _task, _brain, ordres = _continuation_a(timeline, clock, None, garde=Garde())
    finally:
        MoveTask.suite_permise = vrai
    assert ordres == []
