"""L'écoute PENDANT une réplique de Didier (sorti de ai/conversation.py le 26/12, T188) : les mots
d'arrêt, et au casque la phrase de David qui lui coupe la parole.

ÉCOUTE GARDE (2026-10-31, constaté en répétition simulée : « Stop ! »
crié pendant une réplique n'était JAMAIS entendu — micro coupé
anti-larsen — et la route continuait d'avancer) : pendant une réplique
(normale ET spontanée) et dès la fin du STT (_reply_with_stage : panne
delay et attente du LLM comprises, revue du 31/10 I3), le micro reste
ouvert dans une écoute réduite à l'URGENCE — décision de David :
Didier n'est interruptible QUE par un mot d'arrêt, toute autre parole
reste ignorée comme avant. Critère LÂCHE ici
(didier_vision.ai.emergency.contains_stop_word, I1) : la tranche contient
aussi l'écho de Didier, que le critère strict de l'écoute normale
refuserait. Jamais armée chat OFF ; un OFF en pleine réplique la ferme
et recoupe le micro (I4). Active SEULEMENT si `on_move` ET `guard_vad` sont
branchés (chat_node : uniquement quand le mouvement à la voix l'est,
donc en simulation) ; sinon micro coupé pendant la réplique, comportement
historique à l'octet près. Mécanique (cf. EcouteGarde) :
- un thread LECTEUR (micro -> VAD de garde, seuil REPRIS de l'écoute
  normale, cf. EnergyVad.adopt_threshold) découpe des tranches de
  parole plafonnées à GUARD_SEGMENT_MAX_S ;
- un thread STT les transcrit (MÊME STT que l'écoute normale, avec son
  repli ; appels sérialisés par `_stt_lock` : FallbackStt n'est pas
  sûr entre threads) ;
- urgence -> on_move(stop, ORIGINE_DAVID) D'ABORD, puis AudioPlayer.interrupt(), et
  le thread de conversation abandonne le flux LLM à l'événement suivant
  (visage idle, ligne transcript "david", AUCUN appel LLM : Didier se
  tait, il ne joue pas l'arrêt) ;
- les pannes de régie (deaf/garble/mute) ne s'appliquent PAS à
  l'écoute garde (revue I3 du 23/10 : une panne simule
  l'incompréhension, jamais la surdité à l'urgence) ;
- fin de réplique : la garde est FERMÉE (jeton sous verrou) avant de
  rendre le micro. Effets SÉPARÉS (revue du 31/10, B1) : un mot d'arrêt
  capté avant la fermeture — tranche en cours comprise — émet ENCORE
  "stop" même transcrit après coup (idempotent, sens sûr : le "go" de
  la réplique est souvent déjà parti) ; seule l'INTERRUPTION (son,
  réplique) est limitée à la réplique courante. Un "go" ultérieur
  attend que ces stops tardifs soient jugés (GUARD_LATE_GO_WAIT_S) ;
- file STT bornée (GUARD_QUEUE_MAX, I2) : les tranches récentes
  d'abord ; la garde ne touche pas `last_source` du STT (m1).
ÉCHO : Didier s'entend dans le micro. Seconde revue du 31/10
(important 1) : un mot d'arrêt qu'il a LUI-MÊME prononcé dans la
réplique en cours (forme normalisée exacte) est ignoré par la garde —
sinon « d'accord, je m'arrête » coupait sa réplique, et un « stop » de
son écho suivait son propre "go". Faux négatif ACCEPTÉ et testé :
David qui crie la même forme que Didier vient de dire n'est pas
entendu par la garde. Faux positifs restants, sens sûr : l'écho d'une
forme qu'il n'a pas dite dans la réplique (STT qui transforme un mot).
Coût : son écho déclenche aussi des transcriptions (une par tranche)
pendant qu'il parle. Première réplique avant toute calibration de
l'écoute normale : seuil PLANCHER de la config (EnergyVad.floor_threshold),
jamais une calibration sur sa propre voix (mineur 4). Ce n'est PAS un arrêt de sécurité (cf. didier_vision.ai.emergency) : le
deadman et la télécommande restent les arrêts effectifs.

COUPER LA PAROLE (T188, demande de David du 26/12) : `coupe_parole`, vrai SEULEMENT au micro de
confiance (casque, simulation) — le micro n'y entend pas Didier. L'écoute garde ne jette
alors plus ce que dit David : dès COUPE_MOTS_MIN mots, Didier se tait ; elle attend la fin
de la phrase (`EcouteGarde.finir_phrase`), que run_once sert comme tour suivant
(_serve_parole). Une phrase commencée sur les derniers mots de Didier est gardée aussi. Les
mots d'arrêt passent toujours d'abord, et le geste d'une réplique coupée ne part pas. Sans
`coupe_parole` (robot), rien ne change.

NE ME SUIS PLUS (T230, sim seulement) : `arret_suivi`, avec ou sans casque, coupe le suivi sans couper la
réplique, écho compris (couper à tort ne coûte rien). « Arrête de me suivre » porte aussi un mot
d'arrêt : il garde en plus tout l'effet d'un « Stop ! ».
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Callable, Optional

from didier_vision.ai.emergency import alphabet_latin, normalized_words, stop_words_in

logger = logging.getLogger(__name__)

# Plafond (s) d'une tranche de l'écoute garde (cf. docstring de module ÉCOUTE
# GARDE) : un « Stop ! » est court ; sans plafond, l'écho continu de Didier
# (VAD jamais revenue au silence) ne serait transcrit qu'en fin de réplique —
# trop tard. Au plafond, la tranche part au STT telle quelle et la suivante
# commence par le pré-roll (~450 ms de CHEVAUCHEMENT) : un mot à cheval sur la
# coupure se retrouve entier dans la tranche suivante.
GUARD_SEGMENT_MAX_S = 2.5

# Couper la parole (T188, cf. docstring de module). Mots distincts d'au moins deux lettres à partir
# desquels David coupe Didier : « oui », « hum » ou une toux ne le font pas taire.
COUPE_MOTS_MIN = 2
# Première tranche plus courte : c'est elle qui fait taire Didier.
COUPE_TRANCHE_S = 1.5
# Au-delà, la phrase n'est plus retranscrite en entier (ses tranches suffisent) : une longue
# transcription retiendrait un « Stop ! » dit derrière elle.
COUPE_PHRASE_MAX_S = 12.0
# Attente maximale de la fin de sa phrase et de sa transcription ; et tant qu'il n'a rien dit qui
# coupe Didier (toux, bruits répétés), bien moins : la conversation serait retenue pour rien.
COUPE_ATTENTE_S = 15.0
COUPE_ATTENTE_BRUIT_S = 5.0
# Part des mots entendus que Didier vient de dire à partir de laquelle c'est son écho (sortie sur
# les haut-parleurs du PC par erreur) : sans ce filtre, il se couperait et se répondrait sans fin.
COUPE_PART_ECHO = 0.75
COUPE_DIRECTION = ("David vient de te couper la parole : ta réplique précédente n'a pas été "
                   "entendue en entier. Ne la reprends pas. S'il te parle, réponds à ce qu'il dit maintenant.")

# Attente maximale (s) de la fin du thread lecteur de l'écoute garde, à la
# fermeture : mic.stop() le débloque (EOF d'arecord) en une trame (~30 ms) ;
# au-delà, il est déclaré fuyant (warning) — il pourrait encore lire le micro.
GUARD_JOIN_TIMEOUT_S = 1.0

# Tranches en ATTENTE de STT gardées au plus (revue du 31/10, I2) : quand le
# STT est plus lent que la parole (écho continu de Didier), la plus ANCIENNE
# est remplacée — un écho vieux de 5 s n'a plus aucune valeur, le « Stop ! »
# qui compte est le plus récent.
GUARD_QUEUE_MAX = 2

# Pas de sondage (s) du thread STT de la garde (fin du lecteur + file vide =
# fin du thread) : imperceptible, négligeable en CPU.
GUARD_POLL_S = 0.05

# Attente maximale (s), avant d'émettre un "go", que l'écoute garde de la
# réplique PRÉCÉDENTE ait fini de juger ses dernières tranches (revue du 31/10,
# B1) : un « Stop ! » de fin de réplique transcrit en retard ne doit jamais
# partir APRÈS un "go" plus récent (il annulerait la nouvelle intention de
# David). Au-delà (STT bloqué), le "go" part : si le stop arrive ensuite,
# Didier s'arrête — sens sûr.
GUARD_LATE_GO_WAIT_S = 5.0

# Valeur sentinelle : le STT n'expose pas `last_source` (rien à restaurer).
_NO_SOURCE = object()

# Transcriptions « fantômes » du STT distant : phrases de génériques inventées
# sur du bruit ou du silence malgré language="fr" (T41, 11/12/2026 : « Thank you. »
# ×5, « Yeah. » ×2, « There you go. » ×1 dans 5 séances sim où personne ne parlait ;
# les deux familles whisper : ai/stage.py GARBLE_TEXTS, ai/stt.py). Correspondance
# sur la PHRASE ENTIÈRE (ensemble des mots normalisés, ai.emergency), jamais une
# sous-chaîne. Un nouveau fantôme constaté en séance s'ajoute ici.
_FANTOMES_STT = frozenset(frozenset(normalized_words(phrase)) for phrase in (
    "thank you", "thank you very much", "thanks for watching", "there you go",
    "yeah", "you", "bye",
    "sous-titres réalisés par la communauté d'amara.org", "sous-titrage st' 501",
    "merci d'avoir regardé cette vidéo", "n'oubliez pas de vous abonner à la chaîne",
))


def has_usable_text(text: Optional[str]) -> bool:
    """Un texte STT est exploitable s'il contient au moins 2 caractères
    alphanumériques, est en alphabet latin (T167) ET n'est pas une transcription
    fantôme connue (_FANTOMES_STT). POURQUOI pas un simple len(strip()) : whisper transcrit
    le bruit pur en ponctuation ("... ... ..."), qui passait l'ancien filtre
    et déclenchait un appel LLM payant + une réplique de Didier sans que
    personne n'ait parlé (constaté au premier test micro caméra, 2026-07-11)."""
    if not text:
        return False
    return (sum(1 for ch in text if ch.isalnum()) >= 2 and alphabet_latin(text)
            and frozenset(normalized_words(text)) not in _FANTOMES_STT)


class EcouteGarde:
    """Écoute GARDE d'UNE réplique (cf. docstring de module ÉCOUTE GARDE) :
    créée, démarrée puis fermée par ConversationEngine, jamais réutilisée —
    une instance = un jeton de réplique. Deux threads démons : LECTEUR
    (read_frame -> VAD -> tranches) et STT (tranches -> texte -> mot
    d'arrêt), séparés pour que la lecture du micro ne s'arrête jamais pendant
    une transcription (sinon un « Stop ! » crié pendant que la tranche
    précédente — l'écho de Didier — se transcrit serait perdu).

    DEUX EFFETS SÉPARÉS (revue du 31/10, B1) : l'ORDRE "stop" part pour tout
    mot d'arrêt capté tant que la garde écoutait, même transcrit APRÈS la fin
    de la réplique (idempotent, sens sûr — le "go" de la réplique est souvent
    déjà parti) ; l'INTERRUPTION (son coupé, réplique abandonnée) ne vaut que
    pour la réplique courante. À la fermeture, la tranche en cours part au
    STT et le thread STT juge les tranches captées AVANT la fermeture, puis
    s'arrête.

    `lock` protège `closed` et l'ordre « stop émis PUIS interrupted levé » :
    ConversationEngine._emit_start le prend aussi avant d'émettre un "go"
    (sinon un "go" de fin de JSON, traité pile pendant l'urgence, pourrait
    partir APRÈS le stop et remettre Didier en route). Ordre des verrous,
    partout : `stt_lock` PUIS `lock` (jamais l'inverse : pas d'interblocage)."""

    def __init__(self, *, mic, vad, stt, stt_lock: threading.Lock,
                 emit_stop: Callable[[], None], interrupt_audio: Callable[[], None],
                 should_listen: Callable[[], bool], coupe_parole: bool = False,
                 arret_suivi: Optional[Callable[[Optional[str], float], bool]] = None):
        self._mic = mic
        self._vad = vad
        self._stt = stt
        self._stt_lock = stt_lock
        self._emit_stop = emit_stop
        self._interrupt_audio = interrupt_audio
        self._arret_suivi = arret_suivi     # Suivi.arreter, None sans « suis-moi »
        # Chat ON ? (revue du 31/10, I4) : relu à CHAQUE trame — un OFF en
        # pleine réplique ferme l'écoute et recoupe le micro.
        self._should_listen = should_listen
        self.lock = threading.Lock()
        self.closed = False
        # Event (et pas bool) : lu SANS verrou à chaque événement par le
        # thread de conversation (cf. ConversationEngine._reply_interrupted).
        self.interrupted = threading.Event()
        # Texte entendu qui a interrompu la réplique (ligne transcript "david").
        self.heard: Optional[str] = None
        # Mots normalisés des phrases que CETTE réplique a déjà envoyées au
        # haut-parleur (cf. note_spoken) — sous `lock`.
        self._spoken: set = set()
        # Couper la parole (T188) : `coupee` = David a coupé Didier. Ses phrases entières, et les
        # tranches de celle en cours (gardées si elle échoue au STT). Écrits sous `lock`.
        self._coupe_parole = coupe_parole
        self.coupee = False
        self._phrases: list = []
        self._tranches: list = []
        self._tard = False                  # sa parole n'a pas été jugée en entier à temps
        self.parle = False                  # David est en train de parler (thread lecteur)
        self._finir = threading.Event()     # cf. finir_phrase
        self._stop_reading = threading.Event()
        # Levé par le lecteur APRÈS sa dernière tranche : avec une file vide,
        # c'est le signal de fin du thread STT (pas de sentinelle dans une
        # file bornée — elle pourrait évincer une vraie tranche).
        self._reader_done = threading.Event()
        # Au casque, pas d'écho : toute tranche est de David, aucune n'est jetée (un « Stop ! »
        # serait chassé par la phrase qui le suit).
        self._segments: "queue.Queue" = queue.Queue(maxsize=0 if coupe_parole else GUARD_QUEUE_MAX)
        # S16_LE mono : 2 octets par échantillon (cf. didier_vision.audio.mic).
        self._cap_bytes = int(GUARD_SEGMENT_MAX_S * mic.sample_rate) * 2
        self._cap_debut = int(COUPE_TRANCHE_S * mic.sample_rate) * 2 if coupe_parole else self._cap_bytes
        self._cap_phrase = int(COUPE_PHRASE_MAX_S * mic.sample_rate) * 2
        self._reader = threading.Thread(target=self._read_loop, daemon=True,
                                        name="ecoute-garde-micro")
        self._transcriber = threading.Thread(target=self._transcribe_loop, daemon=True,
                                             name="ecoute-garde-stt")

    def start(self) -> None:
        self._reader.start()
        self._transcriber.start()

    def close(self) -> None:
        """Ferme la garde (jeton) : plus d'INTERRUPTION possible de la
        réplique ; le lecteur s'arrête à la trame suivante (en envoyant sa
        tranche partielle), le thread STT finit les tranches déjà captées
        (non attendu ici : il peut durer des secondes) puis s'arrête."""
        with self.lock:
            self.closed = True
        self._stop_reading.set()

    def note_spoken(self, text: str) -> None:
        """Phrase de Didier enfilée pour lecture (thread de conversation,
        AVANT play() : son écho ne peut pas précéder cet appel)."""
        words = normalized_words(text)
        with self.lock:
            self._spoken |= words

    def join_reader(self, timeout: float) -> bool:
        """True si le lecteur est bien terminé (cf. GUARD_JOIN_TIMEOUT_S)."""
        self._reader.join(timeout)
        return not self._reader.is_alive()

    def join_transcriber(self, timeout: float) -> bool:
        """True si le thread STT est terminé (cf. GUARD_LATE_GO_WAIT_S)."""
        self._transcriber.join(timeout)
        return not self._transcriber.is_alive()

    @property
    def parole(self) -> Optional[str]:
        """Ce que David a dit en coupant Didier (None = il ne l'a pas coupé). None aussi s'il
        peut rester un mot d'arrêt à juger : servie, elle remettrait Didier en route après lui."""
        with self.lock:
            if self._tard:
                return None
            return " ".join(self._phrases + self._tranches) or None

    def finir_phrase(self) -> None:
        """Couper la parole : laisse David finir sa phrase et attend que TOUT ce qu'il a dit soit
        transcrit, un « Stop ! » derrière sa phrase compris (borné). Revient tout de suite s'il ne
        parle pas."""
        self._finir.set()
        if self._tard:
            return      # déjà attendu, sa parole est oubliée
        debut = time.monotonic()
        while not self.join_transcriber(GUARD_POLL_S):
            attendu = time.monotonic() - debut
            if attendu >= COUPE_ATTENTE_S or (
                    attendu >= COUPE_ATTENTE_BRUIT_S and not self.coupee and not self.parle):
                with self.lock:
                    self._tard = True
                logger.warning("Couper la parole : parole de David pas jugée à temps, oubliée "
                               "(un mot d'arrêt dedans partira quand même).")
                return

    def _push(self, segment: bytes, entiere: bool = False) -> None:
        """Enfile une tranche ; file pleine = la plus ANCIENNE est jetée
        (cf. GUARD_QUEUE_MAX). Boucle : le thread STT peut vider la file
        entre deux essais."""
        while True:
            try:
                self._segments.put_nowait((segment, entiere))
                return
            except queue.Full:
                try:
                    self._segments.get_nowait()
                    self._segments.task_done()
                    logger.debug("Écoute garde : tranche ancienne jetée (STT en retard).")
                except queue.Empty:
                    pass

    def _read_loop(self) -> None:
        """Thread LECTEUR. Toute exception = écoute garde perdue pour CETTE
        réplique, jamais la réplique elle-même (log + fin du thread)."""
        try:
            self._read_frames()
        except Exception:
            if not self._stop_reading.is_set():
                logger.warning("Écoute garde : lecture micro en échec — arrêt vocal "
                               "indisponible jusqu'à la fin de la réplique.", exc_info=True)
        finally:
            self._reader_done.set()

    def _read_frames(self) -> None:
        """Même usage de la VAD que _listen_for_utterance (speech_start ->
        pré-roll, accumulation, speech_end), SANS gate ni vumètre (leur état
        appartient à l'écoute normale), plus le plafond GUARD_SEGMENT_MAX_S.
        Quelle que soit la sortie (fermeture, flux mort, chat OFF), la tranche
        EN COURS part au STT (B1) : « Stop ! » dit pile en fin de réplique."""
        segment = b""
        phrase = b""        # la phrase entière (couper la parole), None si trop longue
        cap = self._cap_debut
        try:
            while not self._stop_reading.is_set():
                # Tant qu'une tranche se transcrit (~1,5 s), l'écoute continue : un « Stop ! » dit
                # à ce moment-là serait perdu (essai en sim du 26/12).
                if (self._finir.is_set() and not self.parle
                        and not self._segments.unfinished_tasks):
                    return
                if not self._should_listen():
                    # Chat OFF en pleine réplique (I4) : la garde se ferme et
                    # rend le micro COUPÉ (chat_node l'a peut-être déjà coupé ;
                    # stop() est idempotent).
                    logger.info("Écoute garde : chat OFF pendant la réplique — micro coupé.")
                    self._stop_reading.set()
                    self._mic.stop()
                    return
                frame = self._mic.read_frame()
                if frame is None:
                    # Fin normale (fermeture : mic.stop() -> EOF) ou flux mort.
                    if not self._stop_reading.is_set():
                        logger.info("Écoute garde : flux micro terminé pendant la réplique — "
                                    "arrêt vocal indisponible jusqu'à sa fin.")
                    return
                event = self._vad.feed(self._mic.frame_rms(frame))
                if not self.parle:
                    if event is not None and event.kind == "speech_start":
                        self.parle = True
                        segment = phrase = self._mic.preroll()   # inclut déjà CETTE trame
                        cap = self._cap_debut
                    continue
                segment += frame
                if phrase is not None:
                    phrase = phrase + frame if len(phrase) < self._cap_phrase else None
                if event is not None and event.kind == "speech_end":
                    self._push_fin(segment, phrase)
                    segment = phrase = b""
                    self.parle = False
                elif len(segment) >= cap:
                    # Plafond : la VAD reste en SPEECH, la tranche suivante
                    # repart du pré-roll (chevauchement, cf. GUARD_SEGMENT_MAX_S).
                    self._push(segment)
                    segment = self._mic.preroll()
                    cap = self._cap_bytes
        finally:
            if self.parle and segment:
                self._push_fin(segment, phrase)
            self.parle = False

    def _push_fin(self, segment: bytes, phrase: Optional[bytes]) -> None:
        """Fin de parole : la dernière tranche, et la phrase entière si David peut couper Didier. La
        tranche passe d'abord : un « Stop ! » final n'attend pas la transcription de la phrase."""
        if not self._coupe_parole or phrase is None:
            self._push(segment)
            return
        if segment != phrase:
            self._push(segment)
        self._push(phrase, entiere=True)

    def _transcribe_loop(self) -> None:
        """Thread STT : une tranche à la fois, la plus ancienne GARDÉE
        d'abord. S'arrête sur une urgence, ou quand le lecteur est fini et la
        file vide (toutes les tranches captées ont été jugées). Transcription
        ET décision sous `stt_lock` : le STT de garde attend le STT principal
        (I3), et un stop tardif part avant que le tour suivant ne transcrive."""
        while True:
            try:
                segment, entiere = self._segments.get(timeout=GUARD_POLL_S)
            except queue.Empty:
                if self._reader_done.is_set() and self._segments.empty():
                    return
                continue
            with self._stt_lock:
                try:
                    text = self._transcribe(segment)
                except Exception:
                    # Exigence : un STT en échec ne casse JAMAIS la réplique —
                    # la tranche est perdue, la garde continue sur les suivantes.
                    logger.warning("Écoute garde : STT en échec (tranche ignorée, la réplique "
                                   "continue).", exc_info=True)
                    text = None
                fini = self._handle_text(text, entiere)
            self._segments.task_done()      # jugée : cf. _read_frames, qui l'attend pour finir
            if fini:
                return

    def _transcribe(self, segment: bytes) -> str:
        """MÊME STT que l'écoute normale (avec son repli), sans toucher à sa
        source affichée (revue du 31/10, m1) : `last_source` (FallbackStt,
        page « Oreille de Didier ») décrit l'énoncé de DAVID du tour, pas une
        tranche de garde — sauvegardée puis restaurée, sous `stt_lock`."""
        saved = getattr(self._stt, "last_source", _NO_SOURCE)
        try:
            return self._stt.transcribe(segment, self._mic.sample_rate)
        finally:
            if saved is not _NO_SOURCE:
                self._stt.last_source = saved

    def _handle_text(self, text, entiere: bool = False) -> bool:
        """Décide sur UN texte transcrit (appelé sous `stt_lock`) ; True =
        mot d'arrêt traité (fin du thread STT). Critère LÂCHE (un mot d'arrêt
        présent suffit, I1) : la tranche contient aussi l'écho de Didier.

        ÉCHO ÉCARTÉ (seconde revue du 31/10, important 1) : un mot d'arrêt
        déjà prononcé par Didier dans CETTE réplique ne compte pas — sur les
        tours de marche, le prompt le pousse à dire « je m'arrête » /
        « stop » ; sans ce filtre, son propre écho
        coupait sa réplique et émettait un stop après son "go". Comparaison
        sur la forme normalisée EXACTE (didier_vision.ai.emergency.normalized_words).
        FAUX NÉGATIF ACCEPTÉ : David qui crie « Stop ! » pendant une réplique
        où Didier a lui-même dit « stop » n'est PAS entendu par la garde (le
        deadman et la télécommande restent les arrêts effectifs) — mais
        « Arrêtez ! » l'est (autre forme)."""
        suivi_coupe = self._arret_suivi is not None and self._arret_suivi(text, time.monotonic())
        heard_stops = stop_words_in(text)
        if not heard_stops:
            if suivi_coupe and not self.coupee:     # déjà coupé, sa phrase se garde comme une autre
                logger.info("Écoute garde : suivi coupé, la réplique continue : %r", text)
                return False
            if has_usable_text(text) and not self._couper(text, entiere):
                logger.info("Écoute garde : %r ignoré (pas un mot d'arrêt).", text)
            return False
        with self.lock:
            # Au casque, Didier ne s'entend pas : un « Stop ! » est toujours de David.
            deja_dit = not self._coupe_parole and heard_stops <= self._spoken
        if deja_dit:
            logger.info("Écoute garde : %r ignoré — %s déjà dit par Didier dans cette "
                        "réplique (écho probable).", text, sorted(heard_stops))
            return False
        self.arreter(text)
        return True

    def arreter(self, text: str, tape: bool = False) -> None:
        """Le mot d'arrêt est reconnu : stop émis PUIS réplique interrompue. `tape` (T231) : appelé depuis
        le thread rclpy, donc jamais sous `stt_lock` ; `heard` reste vide, le texte est servi au tour
        suivant, qui écrit sa ligne."""
        origine = "tapé" if tape else "vocal"
        with self.lock:
            # L'ORDRE D'ABORD, avant toute autre chose (log, coupure du son) :
            # c'est lui qui arrête la route — y compris après la fin de la
            # réplique (B1 : idempotent, sens sûr).
            self._emit_stop()
            if self.closed:
                logger.warning("ARRÊT D'URGENCE %s en fin de réplique (jugé après "
                               "sa fin) : %r", origine, text)
                return
            logger.warning("ARRÊT D'URGENCE %s pendant la réplique : %r", origine, text)
            if not tape:
                self.heard = text
            self.interrupted.set()
        self._stop_reading.set()
        try:
            self._interrupt_audio()
        except Exception:
            logger.exception("Écoute garde : coupure du son en échec (la réplique sera "
                             "quand même abandonnée).")

    def _couper(self, text: str, entiere: bool) -> bool:
        """Couper la parole (T188) : Didier se tait et `text` s'ajoute à la parole de David. La
        phrase entière arrive après ses tranches et les remplace. False = rien coupé (robot, réplique
        finie, un mot isolé, écho)."""
        with self.lock:
            if not self._coupe_parole or self.closed:
                return False
            if not self.coupee:
                mots = {m for m in normalized_words(text) if len(m) >= 2}
                if (len(mots) < COUPE_MOTS_MIN
                        or len(mots & self._spoken) >= COUPE_PART_ECHO * len(mots)):
                    return False
            premiere, self.coupee = not self.coupee, True
            if entiere:
                self._phrases.append(text)
                self._tranches.clear()
            else:
                self._tranches.append(text)
            self.interrupted.set()
        if premiere:
            logger.info("David coupe la parole à Didier : %r", text)
            try:
                self._interrupt_audio()
            except Exception:
                logger.exception("Couper la parole : coupure du son en échec.")
        return True
