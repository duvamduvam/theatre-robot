"""Orchestrateur d'un tour de conversation (V7) — colle les briques V1-V6
ensemble : micro -> VAD -> STT -> LLM streamé -> parseur de jeu -> TTS ->
lecture, avec publication des messages ROS (face/animation) au bon moment.

QUOI : ConversationEngine ne fait AUCUN I/O lui-même — tout (mic/vad/stt/
       brain/tts/player/publish) est injecté au constructeur. Ce module reste
       donc testable avec des fakes purs (cf. test_conversation.py), même si
       ce n'est pas un module "pur" au sens strict des lots V1-V5 (il
       ORCHESTRE des effets de bord, il ne les produit pas lui-même).
POURQUOI aucun thread supplémentaire créé ici : AudioPlayer a déjà le sien
       (lecture séquentielle en tâche de fond, cf. didier_vision.audio.playback) ;
       run_once() est de toute façon bloquant sur la boucle d'écoute micro
       (read_frame) — ajouter un thread ici n'apporterait rien, juste de la
       complexité de synchronisation en plus. SEULE EXCEPTION (31/10) :
       l'écoute GARDE pendant une réplique (cf. ÉCOUTE GARDE plus bas) — le
       thread de conversation est alors pris par le LLM/TTS/drain, l'arrêt
       vocal ne peut venir que d'ailleurs.

DÉCISION (le déroulé du proto laissait un choix implicite à trancher) :
       thinking() est publié JUSTE APRÈS speech_end, AVANT même de savoir si
       le STT renverra du texte exploitable — donc thinking() part MÊME SI
       le tour est ensuite abandonné (STT vide/trop court). Choix VOLONTAIRE
       (pas un oubli) : le visage "reflechit" est une réaction honnête au
       fait que le STT est réellement en train de tourner (calcul bloquant
       en cours), pas une promesse qu'une réponse va suivre — le spectateur
       voit le robot "y penser", ce qui reste cohérent même si l'énoncé
       capté était en fait trop court pour être exploité. cf.
       test_conversation.py::test_stt_inexploitable_publie_thinking_puis_idle
       pour le test qui fige ce choix.

       CORRECTIF du 2026-07-12 (étude d'arbitrage des actionneurs, scénario
       S1 côté robot, cf. dadou_robot_ros/docs/etude-arbitrage-actionneurs.md
       §3/§5.1) : la « limite connue acceptée » ci-dessus (le visage restait
       coincé sur "reflechit" après un tour abandonné, faute de rattrapage)
       est CORRIGÉE — la condition documentée à l'époque ("à revisiter si ça
       se voit mal sur scène") était remplie, constaté sur le vrai robot.
       run_once() publie désormais idle() (retour au neutre) dans la branche
       STT inexploitable, AVANT de relancer le micro. thinking() reste publié
       dès speech_end SANS changement (réaction honnête toujours voulue) :
       seule la SORTIE d'un tour abandonné change, pas son entrée.

       ÉLARGISSEMENT du 2026-08-30 (gate « source audio vivante », half-
       duplex élargi, cf. dadou_robot_ros/docs/
       etude-declenchement-conversation.md §10) : deux kwargs OPTIONNELS
       `gate` et `show_audio_active` (défaut None = comportement HISTORIQUE
       inchangé à l'octet près, clause de réversibilité du lot). Quand ils
       sont fournis, `_listen_for_utterance` jette toute trame bruyante/
       écrêtée/de spectacle AVANT qu'elle n'atteigne la VAD, et
       `_speak_reply` arme une queue acoustique (`arm_tail`) avant de
       relancer le micro, dans ses DEUX sorties (succès et exception).

       OBSERVABILITÉ (2026-09-13, demande de David en séance -- « un
       indicateur pour voir si ma voix passe », « la conversation n'est pas
       fluide du tout ») : deux kwargs OPTIONNELS de plus, `on_meter` et
       `on_timing` (défaut None = comportement HISTORIQUE inchangé à l'octet
       près, MÊME clause de réversibilité que `gate`/`show_audio_active`
       ci-dessus). `on_meter` est nourri à la cadence des trames (30 ms) par
       `_listen_for_utterance` -- niveau/crête/blocage gate/état VAD, de quoi
       dessiner un vumètre web temps réel (cf. didier_vision/nodes/chat_node.py,
       paramètre `diag_port`). `on_timing` est nourri une fois par tour par
       `run_once`/`_speak_reply` -- durées STT/latence LLM/latence premier
       son/latence totale perçue, pour comprendre OÙ part le temps d'un tour.
       Les DEUX callbacks tournent dans le thread de conversation et NE
       DOIVENT JAMAIS le faire dérailler : un vumètre qui plante ne doit
       jamais rendre Didier muet, cf. `_notify_meter`/`_notify_timing`.

       CORRECTIF du 2026-09-13 (David, en séance : « la bouche n'est pas
       raccord avec la parole » -- pas une demande de synchronisation
       labiale, juste « recaler la fin »/faire cesser le mouvement à la fin
       de la réplique) : MÊME défaut que le CORRECTIF du 2026-07-12
       ci-dessus, jamais porté sur le chemin NOMINAL de `_speak_reply`.
       Mécanisme : l'expression "parle" (json/expressions.json,
       dadou_robot_ros) a `"loop": true` -- Face la rejoue indéfiniment tant
       qu'AUCUN autre message n'arrive sur le topic face. `speaking_stop()`
       coupe la SÉQUENCE de servos (topic animation) mais ne publie RIEN sur
       le topic face ; `self._perf.emotion(emotion_params)` renvoie une liste
       VIDE dès que le LLM n'a pas émis de JSON d'émotion final exploitable
       (cas courant) -- résultat : la bouche continuait de s'agiter pendant
       toute la pause d'écoute suivante, sans qu'aucun message face ne
       vienne jamais l'arrêter. `_speak_reply` publie désormais idle() (visage
       neutre) en RATTRAPAGE si `emotion(...)` n'a rien produit (chemin
       nominal), et de façon INCONDITIONNELLE sur le chemin d'erreur LLM/TTS
       (une panne ne laisse jamais un `emotion_params` de fin fiable) --
       toujours APRÈS `speaking_stop()`, jamais avant.

       RÉGIE (2026-10-14, lot R3 « Chantiers », dadou_robot_ros/docs/
       etude-repetition-simulee.md §13.6) : deux kwargs OPTIONNELS de plus,
       `stage` (didier_vision.ai.stage.StageState) et `on_transcript` -- défaut None
       = comportement HISTORIQUE inchangé, MÊME clause de réversibilité que
       ci-dessus (les tests existants restent verts sans y toucher). Avec
       `stage` : un texte TAPÉ par la régie est servi comme un énoncé entendu
       (ni micro ni STT, au début du tour ou en interrompant l'écoute), la
       PANNE courante est appliquée au texte compris (deaf = tour abandonné,
       garble = contresens, delay = sommeil avant le LLM, mute = répliques
       non synthétisées), et la CONSIGNE courante part au LLM comme second
       message system. `on_transcript(role, texte)` reçoit ce que Didier a
       compris ("david", après garble) et chaque phrase qu'il dit ("didier")
       -- jamais les consignes ni les pannes (David ignore le tirage).

       MOUVEMENT (lot I1, 22/10 ; gestes M1-M4, S2c) : kwargs OPTIONNELS `on_move`
       et `move_task` (défaut None = rien ne bouge, comportement historique). Cette brique ne
       sait RIEN du mouvement : chat_node publie, le sélecteur de jeu et le régisseur décident.
       OUTILS (lot S4-a, 08/12, étude etude-s4-regisseur-bouche.md §3-§4) : la bouche demande un
       geste par un OUTIL de la liste fermée (didier_vision.ai.outils), un seul par réponse, et
       parle par l'outil `dire`. Un tour de geste : la demande part au corps (_faire_geste), la
       bouche attend sa réponse (ATTENTE_CORPS_S), puis la réponse suivante (`dire` seul) la
       raconte. Ont disparu avec le protocole texte `GESTE` : sa lecture, ses filtres, la relance
       de l'appel 2, le repli « Je regarde… », le geste tardif, la garde « geste déjà parti » et
       la réplique contrôlée (raccord) — règle du dépôt : aucun rattrapage de l'écart du LLM par
       du code ; s'il se trompe, on change ce qu'on lui donne.
       ORIGINE (lot S1, 25/11 ; contrat theatre_contrats.chat_move) : `on_move` reçoit la forme
       du contrat {"cmd", "origine", …}. Mot d'arrêt (écoute normale ou garde) -> "stop"
       ORIGINE_DAVID ; tour humain et continuation de SA tâche : gestes, regard (pause) et
       « repartir » -> ORIGINE_DAVID ; `s_arreter` -> ORIGINE_DIDIER (une proposition, sans
       verrou) ; continuation : « repartir » n'est pas émis (la reprise du sélecteur relance
       après le geste) ; TOUR SPONTANÉ : `dire` seul, aucun geste possible (§8 bis).
       Tâche en cours (lot M4, 01/11) : un geste émis par un tour HUMAIN ouvre une tâche ; à
       l'issue du geste, une CONTINUATION est servie pendant l'écoute (TASK_MIN_SILENCE_S, avant
       tout tour spontané), qui enchaîne le geste suivant ou, par `dire` seul, clôt la tâche.

       METTEUR EN SCÈNE INTÉRIEUR (2026-10-23, lot P, dadou_robot_ros/docs/
       spec-metteur-en-scene.md, étude etude-niveaux-reflexion.md) : la
       bouche (ce moteur) ne pense pas, elle LIT ce que la réflexion
       (reflection_node, autre process) a compris — jamais elle ne l'attend.
       Quatre ajouts, tous inertes tant que rien n'est branché/publié :
       - ARRÊT D'URGENCE vocal (didier_vision.ai.emergency) : sur ce que le STT a
         VRAIMENT produit, AVANT les pannes deaf/garble et le LLM —
         on_move({"cmd": "stop", "origine": ORIGINE_DAVID}) part dès la fin du
         STT, puis le tour continue (Didier joue l'arrêt en personnage).
       - TABLEAU DE SITUATION (StageState.situation, TTL) : relu à chaque
         tour, envoyé comme message system (llm_stream.SITUATION_PREFIX).
       - TOUR SPONTANÉ (StageState.pop_prompt) : servi pendant une écoute
         SILENCIEUSE d'au moins SPONTANEOUS_MIN_SILENCE_S — jamais pendant
         que quelqu'un parle (in_speech), jamais pendant que Didier parle ni
         chat OFF (le micro est coupé : aucune trame, aucun sondage), jamais
         moins de SPONTANEOUS_MIN_GAP_S après le précédent (sauf la réponse promise). Il n'émet
         AUCUN mouvement (lot S1 ; S4-a : `dire` est le seul outil offert) ; tout énoncé de
         David vide l'emplacement (direction devenue caduque). STOP IMPRO
         pendant une initiative : plus aucune phrase ne commence, même déjà en
         file (_veiller_stop_impro), celle qui joue finit ; une réponse promise (`due`) se dit quand même. (La
         continuation d'une tâche du lot M4 n'est PAS un tour spontané : elle
         prolonge une demande humaine, cf. MOUVEMENT.)
       - CONSIGNE D'UN BUG JOUÉ (lot B5d, StageState.pop_consigne_bug) : un tour spontané demandé par le
         sélecteur pendant une séquence (`sequence_en_scene`). L'instant est écrit dans le bug : ni
         silence minimal, ni écart, ni retenue pendant le son du spectacle. Le bug quitte la scène avant
         le premier son : le tour est abandonné, sans trace dans l'historique. Voix partie : elle finit.
       - DEMANDE DE RÉFLEXION : champ `demande_au_regisseur` de `dire` ->
         `on_reflect(texte)` (kwarg optionnel, None = rien).
       - RATTRAPAGE (lot S4-g, docs/spec-S4-g-rattrapage.md) : la réflexion démentit la dernière
         réplique (chat_dementi) -> UN tour de plus, `dire` seul, modèle d'après-corps, texte gravé
         (RATTRAPAGE_USER_TEXT) ; gardes : voir _serve_rattrapage et StageState.pop_dementi. Aucune
         réplique n'est réécrite ; les lignes du tour sont marquées « rattrapage » (jamais vérifiées).

ÉCOUTE GARDE et COUPER LA PAROLE (pendant une réplique) : cf. didier_vision.ai.ecoute_garde.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional, Union

from didier_vision.ai import performance
from didier_vision.audio.effects import VOIX_DE_BUG
from didier_vision.audio.mic import frame_peak
from didier_vision.ai.ecoute_garde import (COUPE_DIRECTION, GUARD_JOIN_TIMEOUT_S, GUARD_LATE_GO_WAIT_S,
                                           EcouteGarde, has_usable_text)
from didier_vision.ai.emergency import is_emergency_stop
from didier_vision.ai import outils, suivi as suivi_voix
from didier_vision.ai.move_task import MoveTask
from theatre_contrats import objets, reponse_corps

from didier_vision.ai.stage import ROLE_DAVID, ROLE_DIDIER, StageState, garble_text
from didier_vision.ai.stream_parser import Didascalie, Sentence, StreamPerformanceParser
from didier_vision.textes import texte

# Logger stdlib (PAS le logger rclpy : ce module reste sans dépendance ROS,
# cf. docstring — le node chat configure le niveau/format dans son main()).
# Les tours de conversation sont journalisés ici (STT, répliques, abandons) :
# indispensable pour suivre un protocole physique en direct — le premier test
# micro réel (2026-07-11) s'est fait à l'aveugle faute de ces logs.
logger = logging.getLogger(__name__)

# Attente (s) par défaut avant de retenter un tour quand le flux micro est
# mort : sans elle, run_forever repart IMMÉDIATEMENT dans run_once -> un
# périphérique indisponible (arecord orphelin, câble débranché) devient une
# boucle serrée qui respawne arecord en continu (~200 % CPU constatés au
# premier test réel, 2026-07-11). 0,5 s suffit : assez court pour reprendre
# vite quand le micro revient, assez long pour que la boucle soit inoffensive.
DEAD_MIC_BACKOFF_S = 0.5

# Pas de sondage (s) de la file des textes tapés pendant l'attente « micro
# mort » (cf. _wait_dead_mic_backoff) : un texte de la régie doit être servi
# même quand le micro est HS (banc sans micro, carte débranchée) — attendre
# le backoff à l'aveugle le retarderait pour rien. 50 ms : imperceptible
# pour la régie, négligeable en CPU.
STAGE_POLL_S = 0.05

# Silence d'écoute minimal (s) avant de servir un tour spontané : compté
# depuis le DÉBUT de l'écoute (le micro vient d'être rouvert). Sans lui,
# Didier enchaînerait sa relance juste après sa propre réplique, sans laisser
# à David le temps de répondre — c'est une relance, pas une interruption.
SPONTANEOUS_MIN_SILENCE_S = 3.0
PAROLE_INCOMPRISE_MS = 2000
APRES_BRUIT_S = 1.5         # après un son sans parole : si c'était David mal compris, il a le temps de répéter

# Écart minimal (s) entre deux tours spontanés SERVIS, mesuré côté PAROLE.
# Revue adversariale du 23/10 (M5) : le seul garde-fou de fréquence vivait
# dans reflection_node (SpontaneousPolicy, 12 s) — un autre éditeur de
# chat_prompt, ou un node relancé (état perdu), faisait enchaîner Didier
# relance sur relance. Trop tôt, la direction n'est PAS consommée : elle
# reste dans l'emplacement et se périme (PROMPT_TTL_S) si l'écart n'est pas
# atteint à temps.
SPONTANEOUS_MIN_GAP_S = 10.0

# Texte « user » d'un tour spontané (texte fixé par la spec P3). Il entre dans
# ChatDB comme tour user : VOULU — Haiku 5.5 exige l'alternance user/assistant
# (pas de prefill assistant), et l'historique garde trace du silence.
SPONTANEOUS_USER_TEXT = texte("parler", "silence")

# Le même, pour la consigne d'un bug joué (lot B5d, 26/12) ; ce que le bug lui fait arrive en direction. Dans
# l'historique, ce texte dit aussi à Didier que sa réplique était jouée. `dire` est le seul outil offert.
BUG_USER_TEXT = texte("parler", "bug-joue")
PROMESSE_DIRECTION = texte("parler", "reponse-promise")

# Tâche en cours (lot M4, 01/11, dadou_robot_ros/docs/spec-aller-voir.md §9) :
# silence d'écoute minimal (s) avant de servir une CONTINUATION — court (pas
# SPONTANEOUS_MIN_SILENCE_S) : Didier vient de finir un geste qu'il avait
# annoncé, il enchaîne ; 0,5 s laisse quand même à David le temps d'ouvrir la
# bouche (sa parole passe avant et ferme la tâche).
TASK_MIN_SILENCE_S = 0.5

# « user » d'une continuation (T135) : la fin du geste dite par le contrat (Suite.fait), jamais fixe.
FIN_GESTE_USER = "({fait} Personne ne te parle.)"

# Tour de RATTRAPAGE (lot S4-g, spec §2 point 3 et §3) : texte « user » GRAVÉ par la spec (il entre
# dans ChatDB comme SPONTANEOUS_USER_TEXT) ; silence d'écoute avant de servir (comme une
# continuation : il enchaîne) ; écart minimal entre deux rattrapages SERVIS (l'effet comique s'use).
RATTRAPAGE_USER_TEXT = texte("parler", "rattrapage")
RATTRAPAGE_MIN_SILENCE_S = 0.5
RATTRAPAGE_MIN_GAP_S = 20.0

# ORIGINE d'une demande de mouvement (lot S1, 25/11) : contrat theatre_contrats.chat_move
# CHAT_MOVE_ORIGINE_DAVID / CHAT_MOVE_ORIGINE_DIDIER, gravé des deux côtés (test de contrat).
# « david » = un ordre (mot d'arrêt, demande d'un tour humain), « didier » = une proposition.
ORIGINE_DAVID = outils.ORIGINE_DAVID
ORIGINE_DIDIER = outils.ORIGINE_DIDIER
# Attente de la réponse du corps à un geste (spec S2 §3) : au-delà, la bouche parle quand même, en
# sachant qu'elle n'a pas de réponse — JAMAIS en prétendant que le geste est parti. Le sélecteur
# répond en ~20 ms.
ATTENTE_CORPS_S = 0.5
# Période de relecture de STOP IMPRO pendant une initiative (s).
VEILLE_IMPRO_S = 0.05

@dataclass(frozen=True)
class SpontaneousPrompt:
    """Troisième type de retour de _listen_for_utterance (avec bytes = énoncé
    et str = texte tapé) : une direction de tour spontané à servir. Une
    dataclass et pas une str : run_once distingue les cas par isinstance,
    une str serait confondue avec un texte tapé (servi comme parole de David).
    `bug` : c'est la consigne de ce bug joué (lot B5d) ; `due` : la réponse promise à une demande,
    ou la consigne d'un bug que David a lancé."""
    direction: str
    bug: Optional[str] = None
    due: bool = False


@dataclass(frozen=True)
class Rattrapage:
    """Cinquième type de retour de _listen_for_utterance (lot S4-g) : un démenti à rattraper
    (`dit` : ce que Didier a dit, `fait` : ce qui est vrai)."""
    dit: str
    fait: str


@dataclass(frozen=True)
class TaskContinuation:
    """Quatrième type de retour de _listen_for_utterance (lot M4) : la
    suite d'une tâche en cours (cf. MoveTask) : la fin du geste (message « user »)
    et la consigne. Distincte de SpontaneousPrompt : une continuation PEUT émettre
    des gestes, un tour spontané jamais (B1) — confondre les deux rouvrirait la faille."""
    fait: str
    direction: str


# Énoncés inexploitables de suite à partir desquels on alerte (log WARNING ;
# la page scène lit `jetes_de_suite` dans chat_hearing, cf. hearing.py).
JETES_ALERTE = 3


def utterance_level(speech: bytes, sample_rate: int) -> dict:
    """Durée (ms) et crête (|échantillon| max, S16_LE mono) d'un énoncé capté.
    PURE. POURQUOI (S0, 25/11) : le 24/11, 5 énoncés ont été jetés « STT
    inexploitable : '' » sans qu'on puisse dire si le micro rendait du
    silence, du bruit ou une voix que la transcription ne comprenait pas."""
    n = len(speech) // 2
    duree_ms = int(round(n * 1000 / sample_rate)) if sample_rate > 0 else 0
    return {"duree_ms": duree_ms, "crete": int(frame_peak(speech[:2 * n]))}


class ConversationEngine:
    """Un tour de conversation = un cycle écoute -> pensée -> parole complet.
    Toutes les dépendances (I/O réelles ou fakes de test) sont injectées."""

    def __init__(self, *, mic, vad, stt, brain, tts, player,
                 publish: Callable[[object], None],
                 perf=None,
                 beeps_pcm: bytes = b"", beeps_rate: int = 22050,
                 refresh_ms: int = 15000,
                 dead_mic_backoff_s: float = DEAD_MIC_BACKOFF_S,
                 on_state: Optional[Callable[[str], None]] = None,
                 initial_state: Optional[str] = None,
                 gate=None,
                 show_audio_active: Optional[Callable[[], bool]] = None,
                 on_meter: Optional[Callable[[float, float, bool, bool], None]] = None,
                 on_timing: Optional[Callable[[dict], None]] = None,
                 stage: Optional[StageState] = None,
                 on_transcript: Optional[Callable[[str, str], None]] = None,
                 on_move: Optional[Callable[[Union[str, dict]], None]] = None,
                 on_reflect: Optional[Callable[[str], None]] = None,
                 guard_vad=None,
                 coupe_parole: bool = False,
                 move_task: Optional[MoveTask] = None,
                 numero_depart: Optional[int] = None,
                 sequence_en_scene: Optional[Callable[[], Optional[str]]] = None,
                 suivi: Optional["suivi_voix.Suivi"] = None):
        self._suivi = suivi     # « suis-moi » dit ou tapé (didier_vision.ai.suivi) ; None = phrase ordinaire
        self._mic = mic
        self._vad = vad
        # Écoute garde (cf. docstring de ai.ecoute_garde) : une SECONDE
        # instance de VAD (même config que `vad`), jamais la même — elle est
        # nourrie depuis un autre thread, et la voix de Didier ne doit jamais
        # toucher l'état de l'écoute normale. None = pas d'écoute garde.
        self._guard_vad = guard_vad
        # Couper la parole (T188, cf. docstring de module) : au casque seulement. `_parole` = la
        # phrase qui a coupé Didier, servie au tour suivant.
        self._coupe_parole = coupe_parole
        self._parole: Optional[str] = None
        # Garde de la réplique EN COURS (None hors réplique ou garde inactive).
        self._guard: Optional[EcouteGarde] = None
        # Dernière garde FERMÉE : son thread STT peut encore juger des tranches
        # de fin de réplique (B1) — un "go" attend qu'il ait fini (cf.
        # _emit_start, GUARD_LATE_GO_WAIT_S).
        self._closed_guard: Optional[EcouteGarde] = None
        # Sérialise TOUS les appels STT (écoute normale + garde) : un STT de
        # garde peut encore tourner quand le tour suivant transcrit, et
        # FallbackStt (compteurs d'échecs, last_source) n'est pas sûr entre
        # threads. Coût : le STT du tour suivant peut attendre la fin d'une
        # tranche de garde en vol.
        self._stt_lock = threading.Lock()
        # Source STT du tour en cours (cf. run_once, _notify_timing).
        self._turn_stt_source: Optional[str] = None
        # Énoncés jetés DE SUITE pour « STT inexploitable » (S0, 25/11) : la
        # séance du 24/11 en a jeté 5 d'affilée sans que la page ne le dise ;
        # remis à 0 au premier tour compris (cf. run_once, hearing).
        self._jetes_de_suite = 0
        # Gate « source audio vivante » (half-duplex élargi, cf.
        # dadou_robot_ros/docs/etude-declenchement-conversation.md §10) :
        # None = comportement HISTORIQUE inchangé à l'octet près (clause de
        # réversibilité du lot, cf. §10.5 -- les tests existants restent
        # verts sans y toucher). `show_audio_active` est un CALLABLE (pas un
        # bool figé au constructeur) : il doit refléter l'état COURANT de
        # l'animation en cours à chaque frame, recalculé à la volée par
        # chat_node (cf. arbitration.effective_state, qui applique sa propre
        # péremption deadman) — un bool gelé à la construction serait faux
        # dès la première séquence de spectacle lancée après coup.
        self._gate = gate
        self._show_audio_active = show_audio_active
        # Séquence en scène (animation_state, péremption comprise), lue comme show_audio_active, et le bug
        # joué que CE tour doit dire tant que sa voix n'est pas partie (lot B5d, cf. _bug_parti).
        self._sequence_en_scene = sequence_en_scene
        self._turn_bug: Optional[str] = None
        self._turn_initiative = False           # ce tour est de sa seule initiative : STOP IMPRO le coupe
        # Coupée pour de bon (rallumer n'y change rien), les phrases données au lecteur moins celles qu'il n'a
        # pas jouées, le tour à ranger une fois la voix finie. Verrou : la veille lit et vide d'un autre thread.
        self._coupure = threading.RLock()
        self._turn_coupee, self._turn_dits, self._turn_tour = False, [], None
        self._effet_voix = None                 # celui de ce bug, le tour entier (T200)
        # Vumètre web (2026-09-13, cf. docstring de module OBSERVABILITÉ) :
        # None = comportement HISTORIQUE inchangé (aucun coût -- cf.
        # _listen_for_utterance, frame_peak() n'est même pas calculé si ni
        # `on_meter` ni `gate` ne sont branchés) ; câblé par chat_node quand
        # `diag_port` > 0.
        self._on_meter = on_meter
        # Latences par tour (même lot) : None = comportement historique inchangé.
        self._on_timing = on_timing
        # Régie (lot R3, cf. docstring de module RÉGIE) : None = comportement
        # historique inchangé. Partagé avec chat_node, qui l'ÉCRIT depuis le
        # thread rclpy.spin — StageState porte son propre verrou.
        self._stage = stage
        # Transcript (même lot) : None = personne n'écoute.
        self._on_transcript = on_transcript
        # Mouvement à la voix (lot I1, cf. docstring de module MOUVEMENT) :
        # None = aucun geste ne part (outils de geste non offerts par chat_node).
        self._on_move = on_move
        # Tâche en cours (lot M4, cf. didier_vision.ai.move_task) : None = aucune continuation,
        # comportement M3 inchangé. Partagée avec chat_node, qui y range les issues de geste depuis
        # le thread rclpy.spin (verrou interne). Contexte du tour EN COURS, posé à son entrée (humain :
        # _apply_fault_and_reply ; continuation : _serve_continuation ; spontané : _serve_prompt), lu par _note_gesture.
        self._move_task = move_task
        # Tableau des objets pour la GARDE des gestes (15/11 21:21 ; tableau depuis le lot
        # O1, cf. set_objets) : None = garde NON BRANCHÉE (moteur sans tableau : tests, outils).
        # chat_node la branche sur le tableau VIDE dès le démarrage (jamais reçu = muet).
        self._tableau = None
        # Attente de la réponse du corps à un geste (S2b §3, S4-a) : `_corps_attente` est posé
        # AVANT la publication de la demande et réveillé par note_reponse_corps (thread rclpy) ;
        # `_corps_reponse` porte la réponse. Hors attente : None — une réponse qui arrive trop
        # tard est ignorée ici (MoveTask la reçoit par son chemin habituel, inchangé).
        self._corps_lock = threading.Lock()
        self._corps_attente: Optional[threading.Event] = None
        self._corps_reponse: Optional[dict] = None
        self._corps_reserve: Optional[dict] = None   # « accepted » du jeu, en attendant le régisseur (T164)
        # La demande attendue : seule SA réponse est retenue (appariée par égalité de `demande`,
        # comme MoveTask ; relecture Fable de S4-a, C3).
        self._corps_demande: Optional[dict] = None
        # Numéro de la dernière demande publiée (T105, outils.NUMERO). T108 : il part de l'horloge (ms),
        # pas de 0 — après un redémarrage, corps/etat (gardé 60 s) ne rend jamais un « n » neuf déjà vu.
        self._numero = int(time.time() * 1000) if numero_depart is None else int(numero_depart)
        self._turn_request: Optional[str] = None
        self._turn_continuation = False
        self._turn_spontane = self._derniere_initiative = False     # la dernière réplique : une initiative ?
        self._turn_gesture = False
        self._turn_arret = False        # dernier tour de David = un mot d'arrêt seul : rien ne repart (T207)
        self._turn_arret_traite = False     # … tapé, et déjà parti à sa réception : ce tour n'en réémet aucun (T231)
        # Tient lieu de `guard.lock` quand il n'y a pas de garde (cf. _sous_garde, arret_tape).
        self._sans_garde_lock = threading.Lock()
        # Demande de réflexion (cf. docstring de module METTEUR EN SCÈNE) :
        # None = le champ `demande_au_regisseur` n'est pas lu.
        self._on_reflect = on_reflect
        # Début du dernier tour spontané servi (horloge monotone), cf.
        # SPONTANEOUS_MIN_GAP_S ; None = aucun encore.
        self._last_spontaneous_at: Optional[float] = None
        self._calme_depuis, self._apres_bruit = 0.0, False      # T297 : un bruit sans parole ne rompt pas le silence
        # Début du dernier tour de RATTRAPAGE servi (horloge monotone) ; None = aucun encore.
        self._last_rattrapage_at: Optional[float] = None
        # Vrai en rattrapage, bug joué ou départ de « suis-moi » : lignes de transcript marquées (_notify_transcript).
        self._turn_rattrapage = False
        self._stt = stt
        self._brain = brain
        self._tts = tts
        self._player = player
        self._publish = publish
        # Callback d'état optionnel (chat_node V2, lot D0 outillage) : expose
        # listening/thinking/speaking/off pour la régie, le télédiagnostic et
        # le futur engagement_node (cf. dadou_robot_ros/docs/
        # etude-declenchement-conversation.md §6.2 -- IN_CONVERSATION a besoin
        # de savoir si le chat écoute encore). None = personne n'écoute
        # (comportement actuel inchangé, cf. _set_state ci-dessous).
        self._on_state = on_state
        # Dédup interne (cf. _set_state) : None au départ, aucun état n'a
        # encore été vu.
        self._last_state: Optional[str] = None
        # perf par défaut = le MODULE didier_vision.ai.performance lui-même (ses
        # fonctions thinking/speaking_start/... sont utilisées comme
        # namespace) — un fake de test fournit un objet avec les mêmes noms
        # de fonctions, sans avoir à mocker un module entier.
        self._perf = perf if perf is not None else performance
        self._refresh_ms = refresh_ms
        # Injectable pour les tests (0.0 = pas d'attente) — cf. constante
        # DEAD_MIC_BACKOFF_S pour le pourquoi de la valeur par défaut.
        self._dead_mic_backoff_s = dead_mic_backoff_s
        # Interrupteur de mode interactif, posé par run_forever (None tant
        # qu'on n'y est pas passé) : run_once s'en sert UNIQUEMENT pour
        # distinguer « micro mort » (incident -> warning + backoff + restart)
        # de « micro coupé volontairement par le toggle OFF » (silencieux,
        # pas de restart — le micro doit RESTER coupé pendant la pause).
        self._enabled: Optional[threading.Event] = None
        self._tour_coupe = False        # chat éteint depuis le début de ce tour (cf. couper_gestes)

        # La piste de bips est écrite en wav temporaire UNE SEULE FOIS ici
        # (pas à chaque tour) : son contenu ne change pas d'un tour à
        # l'autre, cf. didier_vision.audio.playback.write_wav_tempfile. Import
        # différé (pas en tête de module) : conversation.py doit rester
        # important sans exiger que didier_vision.audio.playback soit disponible
        # dans TOUS les contextes qui pourraient un jour importer ce module
        # (aucun aujourd'hui, mais évite d'ajouter un couplage silencieux) —
        # en pratique playback.py est pur stdlib+numpy, donc ceci reste sûr
        # même en CI minimal.
        self._beeps_path: Optional[str] = None
        if beeps_pcm:
            from didier_vision.audio.playback import write_wav_tempfile
            self._beeps_path = write_wav_tempfile(beeps_pcm, beeps_rate)

        # État initial émis PAR LE MOTEUR à la construction (et non poussé de
        # l'extérieur en écrivant _last_state, ce qui violerait la frontière
        # de la brique pure) : un abonné ROS latché (chat_node publie en
        # TRANSIENT_LOCAL) doit trouver une valeur dès la souscription, MÊME
        # avant le premier tour — la dédup de _set_state absorbera ensuite le
        # "listening" que run_once() re-signalera au démarrage du thread.
        if initial_state is not None:
            self._set_state(initial_state)

    def _set_state(self, state: str) -> None:
        """Notifie `on_state` d'un changement d'état ("listening"/"thinking"/
        "speaking"/"off"), avec DÉDUPLICATION sur `_last_state` : nécessaire
        car certains points d'émission sont appelés en boucle (la pause
        toggle OFF de run_forever ré-attend à 0,2 s tant que le mode
        interactif reste désactivé ; "speaking" est réémis à chaque Sentence,
        cf. _handle_event) -- sans dédup, un abonné ROS recevrait un flot de
        messages identiques pour rien. try/except : `on_state` finira par
        publier sur un topic ROS (chat_node), un monde que cette brique pure
        ne connaît pas -- un callback qui plante ne doit JAMAIS interrompre un
        tour de conversation en cours, seulement perdre cette notification
        d'état (log warning pour ne pas le perdre en silence)."""
        if self._on_state is None or state == self._last_state:
            return
        self._last_state = state
        try:
            self._on_state(state)
        except Exception:
            logger.warning("Callback on_state en échec (état %r ignoré).", state, exc_info=True)

    def _notify_meter(self, level: float, peak: float, blocked: bool, in_speech: bool) -> None:
        """Notifie `on_meter` (vumètre web, cf. docstring de module
        OBSERVABILITÉ) pour LA TRAME courante -- appelé à la cadence des
        trames (30 ms) par `_listen_for_utterance`. try/except EN DEBUG (pas
        warning, contrairement à `_notify_timing` ci-dessous) : à cette
        cadence, un souci récurrent spammerait le journal pour rien ; le
        vumètre est un outil de confort, jamais un signal de sécurité, cf.
        docstring de module -- un plantage ne doit perdre QUE cette
        notification, jamais faire taire Didier."""
        if self._on_meter is None:
            return
        try:
            self._on_meter(level, peak, blocked, in_speech)
        except Exception:
            logger.debug("Callback on_meter en échec (trame ignorée).", exc_info=True)

    def _notify_timing(self, timing: dict) -> None:
        """Notifie `on_timing` (console de diagnostic web) UNE fois par tour
        qui a réellement atteint le STT (cf. run_once : les abandons AVANT le
        STT -- flux micro mort, coupure volontaire -- n'ont rien à mesurer et
        ne déclenchent jamais cet appel, cf. docstring de `run_once`).
        try/except EN WARNING (pas debug, contrairement à `_notify_meter`) :
        un tour, ça n'arrive pas à 33 Hz -- un warning par tour raté reste
        lisible et utile, sans spammer le journal."""
        if self._on_timing is None:
            return
        # Source du STT de CE tour (FallbackStt.last_source, lue sous
        # _stt_lock dans run_once) : la page « Oreille de Didier » ne doit
        # jamais afficher celle d'une tranche de l'écoute garde.
        timing = dict(timing, stt_source=self._turn_stt_source)
        try:
            self._on_timing(timing)
        except Exception:
            logger.warning("Callback on_timing en échec (mesure du tour perdue).", exc_info=True)

    def _notify_transcript(self, role: str, text: str) -> None:
        """Notifie `on_transcript` (topic chat_transcript, cf. docstring de
        module RÉGIE). Même garde que `_notify_timing` (warning, pas debug :
        une ligne de dialogue, ça n'arrive pas à 33 Hz) — une page de régie
        cassée ne doit jamais rendre Didier muet."""
        if self._on_transcript is None:
            return
        try:
            if self._turn_rattrapage:
                self._on_transcript(role, text, rattrapage=True)    # lot S4-g : jamais vérifiée (ni un bug joué)
            else:
                self._on_transcript(role, text)
        except Exception:
            logger.warning("Callback on_transcript en échec (ligne %r perdue).", role,
                           exc_info=True)

    def _faire_geste(self, geste: "outils.Geste") -> Optional[str]:
        """Un appel de geste de la bouche -> la demande au corps, puis le RÉSULTAT de l'outil
        (phrase de theatre_contrats.reponse_corps) que la réponse suivante lira.
        reponse_corps.NON_ENVOYE si rien n'est parti (arrêt vocal avant la publication, ceinture du
        tour spontané) : rangé dans l'historique, rien n'est dit (T106). None si l'arrêt vocal est
        tombé APRÈS la publication (rien ne sera dit ; l'historique dira le corps muet).

        Règles (S1, M4, S2b, inchangées ; seul le chemin change : un outil au lieu d'une clé) :
        - `s_arreter` : un stop d'ORIGINE_DIDIER (proposition, sans verrou), émis tout de suite et
          hors verrou de la garde : un arrêt n'est jamais avalé ; il ferme la tâche en cours ;
        - les autres demandes sont d'ORIGINE_DAVID (tour humain, ou continuation de SA tâche) et
          passent par _emit_start (barrière des stops tardifs, verrou de la garde) ;
        - continuation : « repartir » n'est pas émis (la reprise du sélecteur relance la route
          après le geste) et une tâche close n'enchaîne plus (15/11) — dits comme des refus ;
        - un geste vers un objet que le tableau refuse n'est jamais publié (_local_refusal) : ce
          refus est la réponse du corps, et MoveTask le sait déjà dit (refus_deja_dit) ;
        - sinon la demande part et la bouche attend la réponse du jeu au plus ATTENTE_CORPS_S.
        Un geste de corps (pas un regard, pas la marche) est signalé à MoveTask (_note_gesture)."""
        logger.info("Outil %s %s", geste.nom, json.dumps(geste.entree, ensure_ascii=False))
        if self._turn_spontane:      # lot S1 : un tour spontané ne bouge jamais (ceinture, Fable C5)
            logger.warning("Tour spontané : geste %s ignoré, rien n'est publié.", geste.nom)
            return reponse_corps.NON_ENVOYE
        d = outils.demande(geste.nom, geste.entree, ORIGINE_DAVID)
        if d.refus is not None:
            return reponse_corps.resultat(None, d.refus)
        intent = self._regard_en_pivot(d.payload)
        cmd = intent["cmd"]
        if cmd == "stop":
            if self._turn_arret_traite:     # déjà parti : un second couperait un GO donné depuis
                return reponse_corps.ARRET_DEJA_PARTI
            self._emit_move("stop", ORIGINE_DIDIER)
            return reponse_corps.ARRETE
        # T105 (S4-b) : chaque demande porte son numéro ; réponses et fin du geste la répètent telle
        # quelle — deux demandes identiques successives ne se confondent plus à l'appariement.
        self._numero += 1
        intent[outils.NUMERO] = self._numero
        if self._turn_continuation and cmd == "go":
            return reponse_corps.resultat(cmd, {"effect": "dropped", "reason": "reprise_du_corps"})
        if not self._suite_permise():
            return reponse_corps.resultat(cmd, {"effect": "dropped", "reason": "tache_close"})
        if self._turn_arret and cmd != "pause":     # David vient de dire « stop » ; un regard reste permis
            return reponse_corps.resultat(cmd, {"effect": "dropped", "reason": "arrete"})
        de_corps = cmd not in ("go", "pause")
        refus = self._local_refusal(intent)
        if refus is not None:
            logger.warning("Outil %s non publié : %s (tableau des objets).", geste.nom,
                           refus.get("reason") or refus["effect"])
            if de_corps:
                if self._move_task is not None:
                    self._move_task.refus_deja_dit(refus, time.monotonic())
                self._note_gesture(intent)
                if self._move_task is not None:
                    self._move_task.on_reply(refus, time.monotonic())
            return reponse_corps.resultat(cmd, refus)
        # L'emplacement d'attente est posé AVANT la publication : le sélecteur répond en ~20 ms.
        attente = self._armer_attente_corps(intent)
        if not self._emit_start(intent, f"Outil {geste.nom}"):
            self._desarmer_attente_corps()
            return reponse_corps.NON_ENVOYE
        if de_corps:
            self._note_gesture(intent)
        if self._reply_interrupted():
            self._desarmer_attente_corps()
            return None
        reponse = self._attendre_corps(attente)
        return reponse_corps.resultat(cmd, reponse)

    # ---------------------------------------------------------------------------------
    # Lot S2b (§3), S4-a : la réponse du corps, avant que la bouche parle
    # ---------------------------------------------------------------------------------

    def note_reponse_corps(self, payload) -> bool:
        """Réponse du corps (`rehearsal/chat_move_reply`), appelée depuis le thread rclpy
        par chat_node EN PLUS de MoveTask (dont le chemin ne change pas). -> True si un tour
        l'attendait (elle le réveille), False sinon (réponse hors attente : ignorée ici).

        Seule la réponse à la demande ATTENDUE est retenue (égalité de `demande`, comme MoveTask :
        relecture Fable de S4-a, C3 — l'« accepted » d'un stop tardif ne doit pas passer pour la
        réponse au geste). Le tri jeu / régisseur : reponse_corps.en_reserve (T164).

        Un refus retenu ici est le résultat de l'outil, que la bouche dit : MoveTask en est prévenu AVANT de le
        recevoir (chat_node appelle cette méthode d'abord), pour ne pas le redire en
        continuation (lot « réglages de parole », 28/11 : le refus était dit deux fois)."""
        if not isinstance(payload, dict):
            return False
        with self._corps_lock:
            attente = self._corps_attente
            if attente is None or self._corps_reponse is not None:
                return False
            reserve = reponse_corps.en_reserve(self._corps_demande, payload)
            if reserve:
                self._corps_reserve = payload
            if reserve is not False:
                return bool(reserve)
            self._corps_reponse = payload
        pivot = payload.get(outils.REPONSE_GESTE)
        if (payload.get("effect") == "accepted" and isinstance(pivot, dict)
                and payload["demande"].get("cmd") == "pause"):
            # T95 (S4-b) : l'objet était derrière lui, le sélecteur fait pivoter le corps à la place
            # du regard ; MoveTask suit ce geste comme tout geste. Noté ICI, dans le thread rclpy,
            # AVANT que la réponse du régisseur au pivot arrive (relecture Fable de S4-b, C2) :
            # noté au réveil du tour, un « accepted » arrivé pendant qu'un autre geste était en
            # vol était jeté, et 8 s plus tard « ton geste n'a PAS eu lieu », vraie fin ignorée.
            self._note_gesture(pivot)
        attente.set()
        if self._move_task is not None and payload.get("effect") != "accepted":
            self._move_task.refus_deja_dit(payload, time.monotonic())
        return True

    def _armer_attente_corps(self, demande: dict) -> threading.Event:
        """Pose l'emplacement d'attente AVANT de publier la demande (sinon une réponse très
        rapide serait perdue). -> l'événement à attendre."""
        attente = threading.Event()
        with self._corps_lock:
            self._corps_attente = attente
            self._corps_reponse = self._corps_reserve = None
            self._corps_demande = demande
        return attente

    def _desarmer_attente_corps(self) -> None:
        with self._corps_lock:
            self._corps_attente = None
            self._corps_reponse = self._corps_reserve = None

    def _attendre_corps(self, attente: threading.Event) -> Optional[dict]:
        """Attend la réponse du corps au plus ATTENTE_CORPS_S (§3). -> la réponse, ou None si le
        corps n'a pas répondu — la bouche parle alors en DOUTANT (jamais en affirmant que le
        geste est parti, cf. reponse_corps.SANS_REPONSE)."""
        attente.wait(ATTENTE_CORPS_S)
        with self._corps_lock:
            reponse = self._corps_reponse or self._corps_reserve
            self._corps_attente = None
            self._corps_reponse = self._corps_reserve = None
        if reponse is None:
            logger.warning("Corps sans réponse après %.1f s : la bouche parle sans savoir.",
                           ATTENTE_CORPS_S)
        return reponse

    def set_objets(self, tableau) -> None:
        """Tableau des objets (theatre_contrats.objets.Tableau, scene/objets ; appelé par
        chat_node depuis le thread rclpy). GARDE DÉTERMINISTE (séance du 15/11 21:21 : Haiku a
        demandé le tour de l'éléphant malgré le prompt ; lot O1 : sur le tableau) : un geste
        vers un objet inconnu, pas ici, hors d'atteinte ou sans tour n'est JAMAIS publié — il
        devient tout de suite une fin de geste ÉCHOUÉE (MoveTask). None = garde non branchée
        (aucune garde : moteur de test) ; chat_node passe VIDE tant que rien n'est reçu ou que
        le flux est muet — tout geste vers un objet est alors refusé « unknown »,
        jamais publié sans id.
        Affectation d'un objet immuable : atomique pour le lecteur."""
        self._tableau = tableau

    def _regard_en_pivot(self, intent: dict) -> dict:
        """« Regarde le banc », objet CONNU et ICI (en vue ou à portée) : la tête ne montre rien
        (caméra sur le buste), le corps se tourne vers lui (`tourner_vers`, séance du 14/12).
        Inconnu, connu mais pas ici (`tourner_vers` y serait refusé : on ne se tourne pas vers ce
        qu'on ne situe pas), côtés et « moi » : inchangés. Résolution : objets.resoudre."""
        objet = intent.get(outils.PAUSE_OBJET)
        if (self._tableau is None or intent["cmd"] != outils.PAUSE_CMD or not objet
                or objets.resoudre(self._tableau, objet).statut != objets.ICI):
            return intent
        return {"cmd": "tourner_vers", "objet": objet, "origine": intent["origine"]}

    def _local_refusal(self, intent: dict) -> Optional[dict]:
        """Réponse de refus (contrat rehearsal/chat_move_reply, source « chat ») si le geste
        vise un objet que le tableau ne permet pas, sinon None — et alors l'`id` de l'objet
        RÉSOLU est joint au geste (la régie et le sélecteur ne connaissent que lui). Règle de
        résolution UNIQUE : theatre_contrats.objets.resoudre. Garde non branchée : None."""
        tableau = self._tableau
        vers_objet = intent.get("cmd") in objets.GESTES_VERS_UN_OBJET
        if tableau is None or not (vers_objet or intent.get("objet")):
            return None
        # LA garde est dans le contrat (objets.garde_geste) : l'épreuve sim validate-objets.sh
        # éprouve le même code (revue O1, 19/11 : elle en recopiait la logique). S4-a : elle
        # refuse aussi un regard vers un objet inconnu (jamais remplacé par un autre).
        garde = objets.garde_geste(tableau, intent)
        o = garde.objet
        if garde.effect is None:
            if vers_objet:
                intent["id"] = o.id
            return None
        out = {"demande": intent, "effect": garde.effect, "reason": garde.reason, "name": None, "source": "chat"}
        if o is not None and o.distance_m is not None:
            out.update(distance_m=o.distance_m, cote=o.cote)
        return out

    def _note_gesture(self, intent: dict) -> None:
        """Un geste de corps vient de partir (cf. _faire_geste) : noté pour la
        réplique en cours (une continuation SANS geste ferme la tâche, cf.
        _serve_continuation) et signalé à MoveTask (None = rien) AVEC le
        geste lui-même — la réponse du régisseur (accepté / refusé) lui est
        appariée par égalité (15/11)."""
        self._turn_gesture = True
        if self._move_task is not None:
            self._move_task.gesture_emitted(self._turn_request or "",
                                            self._turn_continuation, time.monotonic(),
                                            gesture=intent)

    def _emit_start(self, intent, label: str) -> bool:
        """Émet un ordre de MISE EN MOUVEMENT ("go", "pause", aller_voir,
        faire_le_tour, tourner ou avancer) — toujours d'ORIGINE_DAVID (lot S1 : seul
        un tour humain ou la continuation de sa tâche en émet) — en
        respectant l'écoute garde (cf. docstring de ai.ecoute_garde).
        `label` (« Outil repartir ») ne sert qu'aux journaux. -> False si
        l'ordre a été JETÉ (réplique interrompue par un arrêt vocal) : un
        geste jeté n'ouvre aucune tâche."""
        # Relu ici : l'attente de la garde précédente (5 s) a pu épuiser le budget, ou un stop fermer la tâche.
        return self._sous_garde(lambda: self._suite_permise() and self._emit_move(intent, ORIGINE_DAVID), label)

    def _suite_permise(self) -> bool:
        """Hors continuation, toujours ; sinon tant que sa tâche est ouverte et dans son budget."""
        return (not self._turn_continuation or self._move_task is None
                or self._move_task.suite_permise(time.monotonic()))

    def couper_gestes(self) -> None:
        """Chat éteint ou nœud arrêté (thread rclpy) : Didier finit sa phrase, mais le tour en cours ne met
        plus rien en mouvement, même si le chat est rallumé avant sa fin. Un arrêt part toujours.
        À appeler APRÈS avoir baissé `enabled` : run_forever relève ce drapeau avant de le lire."""
        self._tour_coupe = True

    def _sous_garde(self, emettre: Callable[[], Optional[bool]], label: str, tardif: bool = True) -> bool:
        """Suite de _emit_start, partagée avec « suis-moi ». `tardif` faux : si la garde précédente n'a pas
        fini à temps, rien ne part. -> False aussi si `emettre` rend False."""
        # Un stop TARDIF de la réplique précédente (B1) doit partir AVANT cet
        # ordre : sinon il annulerait la nouvelle intention de David.
        closed = self._closed_guard
        if closed is not None and not closed.join_transcriber(GUARD_LATE_GO_WAIT_S):
            logger.warning("Écoute garde précédente encore en cours après %.0f s : %s %s.", GUARD_LATE_GO_WAIT_S,
                           label, "émis quand même (un stop tardif l'annulerait)" if tardif else "ignoré")
            if not tardif:
                return False
        guard = self._guard
        # Sous le verrou de la garde : l'urgence (stop émis PUIS interrupted
        # levé, atomiquement) et cet ordre ne peuvent pas se croiser — jamais
        # de mise en mouvement APRÈS un arrêt vocal de la même réplique.
        with self._sans_garde_lock if guard is None else guard.lock:
            if guard is not None and guard.interrupted.is_set():
                logger.warning("%s ignoré : réplique interrompue par David.", label)
                return False
            if self._tour_coupe:
                logger.warning("%s ignoré : le chat a été éteint depuis.", label)
                return False
            if self._stage is not None and self._stage.arret_en_attente():
                logger.warning("%s ignoré : David a tapé un arrêt depuis.", label)
                return False
            return emettre() is not False

    def arret_tape(self, text: str) -> None:
        """Un texte tapé vient d'arriver (thread rclpy, AVANT push_text) : si c'est un mot d'arrêt, le stop
        part tout de suite, chat OFF compris (T231). Didier parle : même effet qu'un « Stop ! » crié
        (EcouteGarde.arreter). Ne bloque pas : ni `stt_lock`, ni attente de la garde, seulement un verrou tenu
        le temps d'une publication.
        L'arrêt est noté AVANT de lire `_guard` : un geste jugé après le voit ; un geste jugé avant tenait le
        verrou de la garde lue ici, ou est déjà parti, et le stop passe derrière lui."""
        if not is_emergency_stop(text):
            return
        if self._stage is not None:
            self._stage.arret_recu()
        if self._on_move is None:
            logger.warning("ARRÊT D'URGENCE tapé mais NON transmis "
                           "(mouvement à la voix désactivé) : %r", text)
            return
        guard = self._guard
        if guard is not None:
            guard.arreter(text, tape=True)
            return
        logger.warning("ARRÊT D'URGENCE tapé : %r", text)
        with self._sans_garde_lock:
            self._emit_move("stop", ORIGINE_DAVID)

    def _emit_move(self, cmd, origine: str) -> None:
        """Seul point d'émission d'une intention de marche — partagé par les outils de la
        bouche (_faire_geste : `cmd` est alors le dict du contrat, `origine` comprise) et
        l'arrêt d'urgence vocal (avant le LLM). Marche (`cmd` chaîne) : publiée
        sous la forme du contrat {"cmd", "origine"} (lot S1). `on_move` None =
        mouvement désactivé : rien, sans erreur.
        Callback qui lève = ordre perdu, JAMAIS le tour : une publication en
        échec ne doit pas rendre Didier muet (et le deadman reste l'arrêt
        effectif, cf. didier_vision.ai.emergency).

        Tout "stop" (outil s_arreter, arrêt d'urgence vocal, écoute garde —
        appelée alors depuis SON thread STT) ferme la tâche en cours (lot
        M4) AVANT de partir : l'issue « annulé » qui suivra ne trouvera plus
        de tâche à poursuivre."""
        if cmd == "stop" and self._move_task is not None:
            self._move_task.close("stop")
        if self._on_move is None:
            return
        payload = {"cmd": cmd, "origine": origine} if isinstance(cmd, str) else cmd
        try:
            self._on_move(payload)
        except Exception:
            logger.exception("Callback on_move en échec (ordre %r perdu).", payload)
        if cmd == "stop" and self._suivi is not None:
            self._suivi.stop_vu(time.monotonic())   # sans attendre que ce stop nous revienne par le topic

    def _notify_reflect(self, demande) -> None:
        """Champ `demande_au_regisseur` de `dire` -> `on_reflect(demande)` (cf.
        personas.REFLECT_TEMPLATE). Seule une chaîne non vide passe (rognée). Même garde que
        _emit_move. Jamais d'un tour spontané (séance du 09/12 : régisseur et tours spontanés s'y relançaient)."""
        if self._on_reflect is None or self._turn_spontane or not isinstance(demande, str) or not demande.strip():
            return
        demande = demande.strip()
        logger.info("Demande de réflexion : %r", demande)
        try:
            self._on_reflect(demande)
        except Exception:
            logger.exception("Callback on_reflect en échec (demande %r perdue).", demande)

    def _publish_all(self, messages) -> None:
        """publish() ne prend qu'UN SEUL message à la fois (contrat du
        constructeur) ; les fonctions de didier_vision.ai.performance renvoient des
        LISTES (parfois vides, ex: emotion(None)) — ce helper fait le pont,
        dans l'ordre, sans jamais publier quoi que ce soit pour une liste
        vide (une liste vide = "rien à jouer", pas une erreur)."""
        for message in messages:
            self._publish(message)

    def _handle_event(self, event, timing_marks: dict, mute: bool = False) -> None:
        """Traduit UN événement du parseur de flux (Sentence/Didascalie) en effet de bord
        (publish + synthèse/lecture).

        `timing_marks` (dict mutable {"first_sentence_at", "first_play_at"},
        cf. `_speak_reply`) : horodate le PREMIER événement de chaque sorte
        rencontré dans le tour, pour `on_timing` (docstring de module
        OBSERVABILITÉ) — jamais réécrit une fois posé.

        `mute` (panne de régie, cf. docstring de module RÉGIE) : la Sentence
        n'est ni synthétisée ni jouée — tout le reste part normalement
        (transcript, bouche "parle", didascalies, émotion) : c'est le bug
        réel simulé, « texte sans voix »."""
        if isinstance(event, Sentence):
            if timing_marks["first_sentence_at"] is None:
                # AVANT la synthèse : la latence « il réfléchit » vue du spectateur (on_timing).
                timing_marks["first_sentence_at"] = time.monotonic()
            # Journalisée AVANT la synthèse : si le TTS plante, la trace dit
            # quand même ce que Didier ALLAIT dire (diagnostic en direct).
            logger.info("Didier : %s", event.text)
            # Une initiative peut encore être coupée pendant la synthèse : sa ligne attend (jamais dite, elle
            # pourrait être « démentie » ensuite). Sans voix (`mute`), rien à attendre.
            ligne_apres = self._turn_initiative and not mute
            if not ligne_apres:
                self._notify_transcript(ROLE_DIDIER, event.text)
            # "speaking" : dédup absorbe la répétition à CHAQUE Sentence d'un
            # même tour (une réponse a en général plusieurs phrases).
            self._set_state("speaking")
            # speaking_start republié à CHAQUE Sentence (pas seulement la
            # première) : sert de rafraîchissement — cf. commentaire
            # chat_animation_refresh_ms dans vision_config.py, l'animation
            # "parle" doit rester active tant que le TTS streame encore.
            self._publish_all(self._perf.speaking_start(self._refresh_ms))
            if mute:
                return
            pcm, sample_rate = self._tts.synthesize(event.text)
            if self._effet_voix is not None:
                pcm = self._effet_voix(pcm, sample_rate)
            with self._coupure:         # STOP IMPRO tombe avant cette phrase, ou la trouve en file
                if self._reply_interrupted():
                    # Urgence tombée PENDANT la synthèse (bloquante) : cette phrase
                    # ne doit pas partir au haut-parleur.
                    return
                if ligne_apres:
                    self._notify_transcript(ROLE_DIDIER, event.text)
                self._turn_bug = None       # la voix part : elle finira, même si le bug est coupé
                guard = self._guard
                if guard is not None:
                    # Mots de cette phrase notés AVANT play() : son écho dans le
                    # micro ne doit pas passer pour un ordre (cf. EcouteGarde).
                    guard.note_spoken(event.text)
                # play() enfile : la synthèse de la Sentence SUIVANTE peut se
                # faire pendant que celle-ci joue encore (pipeline N/N+1 porté
                # par AudioPlayer, cf. didier_vision.audio.playback).
                self._player.play(pcm, sample_rate)
                if self._turn_initiative:
                    self._turn_dits.append(event.text)
            if timing_marks["first_play_at"] is None:
                # Premier son ENFILÉ, pas encore joué : assez pour la latence perçue (on_timing).
                timing_marks["first_play_at"] = time.monotonic()
            return

        if isinstance(event, Didascalie):
            self._publish_all(self._perf.didascalie(event.action))

    def run_once(self) -> bool:
        """Un tour complet. Retourne True seulement si le tour a été mené
        jusqu'au bout (émotion publiée) ; False dans tous les cas
        d'abandon : flux micro mort, STT vide/trop court, ou erreur
        LLM/TTS (le spectacle continue, cf. docstring de module)."""
        # Texte tapé en attente (régie, cf. docstring de module RÉGIE) :
        # servi SANS démarrer le micro ni passer par le STT.
        # Source STT du tour (cf. _notify_timing) : None tant que le STT de CE
        # tour n'a pas tourné (texte tapé, tour spontané).
        self._turn_stt_source = None
        if self._parole is not None:
            parole, self._parole = self._parole, None
            return self._serve_parole(parole)
        typed = self._stage.pop_text() if self._stage is not None else None
        if typed is not None:
            return self._serve_typed_text(typed)

        self._mic.start()
        self._set_state("listening")

        speech_bytes = self._listen_for_utterance()
        if isinstance(speech_bytes, str):
            # Texte tapé arrivé PENDANT l'écoute (cf. _listen_for_utterance,
            # qui a déjà coupé le micro et jeté l'énoncé partiel).
            return self._serve_typed_text(speech_bytes)
        if isinstance(speech_bytes, SpontaneousPrompt):
            # Direction du metteur en scène servie en plein silence (cf.
            # _listen_for_utterance, qui a déjà coupé le micro).
            return self._serve_prompt(speech_bytes.direction, speech_bytes.bug, speech_bytes.due)
        if isinstance(speech_bytes, TaskContinuation):
            # Fin d'un geste d'une tâche en cours (cf. _listen_for_utterance,
            # qui a déjà coupé le micro).
            return self._serve_continuation(speech_bytes.fait, speech_bytes.direction)
        if isinstance(speech_bytes, Rattrapage):
            # Démenti de la dernière réplique (lot S4-g ; micro déjà coupé).
            return self._serve_rattrapage(speech_bytes.dit, speech_bytes.fait)
        if speech_bytes is None:
            if self._enabled is not None and not self._enabled.is_set():
                # Coupure VOLONTAIRE (toggle chat OFF pendant l'écoute, cf.
                # chat_node._on_chat_cmd qui fait mic.stop()) : pas un
                # incident — ni warning ni backoff ni restart, le micro doit
                # rester coupé pendant toute la pause.
                logger.info("Écoute interrompue (mode interactif désactivé).")
                return False
            # Flux micro mort en cours d'écoute : on retente un démarrage et
            # on abandonne CE tour (pas d'exception qui remonterait jusqu'à
            # run_forever — un souci matériel ponctuel ne doit pas arrêter la
            # boucle de conversation). Le log + le backoff sont indispensables :
            # sans eux, un micro durablement indisponible devient une boucle
            # serrée INVISIBLE qui respawne arecord en continu (cf. constante
            # DEAD_MIC_BACKOFF_S — vécu au premier test réel, 2026-07-11).
            logger.warning(
                "Flux micro mort en cours d'écoute — nouvel essai dans %.1f s.",
                self._dead_mic_backoff_s)
            if self._dead_mic_backoff_s > 0:
                if self._stage is None:
                    time.sleep(self._dead_mic_backoff_s)
                else:
                    self._wait_dead_mic_backoff()
            self._mic.start()
            return False

        # Horodatage de FIN D'ÉNONCÉ (speech_end, cf. on_timing/docstring de
        # module OBSERVABILITÉ) : point de départ de `total_ms` -- la latence
        # perçue par le spectateur commence au dernier mot prononcé, pas au
        # début du tour ni à la fin du STT qui suit.
        speech_end_at = time.monotonic()

        # Anti-larsen : le micro est coupé AVANT que Didier ne parle (cf.
        # didier_vision.audio.mic.MicCapture.stop). thinking() est publié ICI, cf.
        # décision documentée en tête de module (avant même de savoir si le
        # STT renverra du texte exploitable).
        self._mic.stop()
        self._publish_all(self._perf.thinking())
        self._set_state("thinking")

        self._biper()

        # stt_ms mesuré autour de l'appel bloquant (cf. on_timing) : c'est la
        # durée RÉELLE payée par ce tour, pas une estimation.
        stt_started_at = time.monotonic()
        try:
            with self._stt_lock:
                text = self._stt.transcribe(speech_bytes, self._mic.sample_rate)
                # Lue SOUS le verrou, juste après : une tranche de garde ne peut
                # pas l'avoir changée (seconde revue du 31/10, mineur 2).
                self._turn_stt_source = getattr(self._stt, "last_source", None)
        except Exception:
            # Une erreur STT (vécu le 22/10 : PyAV 19 incompatible avec
            # faster-whisper → TypeError à CHAQUE transcription) ne doit pas
            # tuer run_forever : sans cette garde, le thread de conversation
            # mourait et Didier restait sourd jusqu'au redémarrage du node,
            # sans rien d'autre qu'une trace dans le log. Même philosophie
            # que l'erreur LLM/TTS de _speak_reply : on abandonne CE tour,
            # le spectacle continue.
            logging.exception("Erreur STT — tour abandonné, retour à l'écoute.")
            text = None
        stt_ms = (time.monotonic() - stt_started_at) * 1000

        if not has_usable_text(text):
            # Bruit ou énoncé trop court : PAS d'appel LLM (payant), retour à
            # l'écoute. Loggé en INFO : c'est la trace qui permet de régler le
            # VAD/gain micro quand Didier « entend des voix » sur scène.
            # S0 (25/11) : avec la durée et la crête de l'énoncé, qui
            # départagent micro plat (crête ~0), bruit, ou voix incomprise.
            self._jetes_de_suite += 1
            niveau = utterance_level(speech_bytes, self._mic.sample_rate)
            # Longue et pas comprise, c'est quelqu'un qui parle (autre langue), pas un bruit : le silence repart de là.
            self._apres_bruit = not text or niveau["duree_ms"] < PAROLE_INCOMPRISE_MS
            logger.info("Tour abandonné, STT inexploitable : %r (%d ms, crête %d, %d de suite)",
                        text, niveau["duree_ms"], niveau["crete"], self._jetes_de_suite)
            if self._jetes_de_suite == JETES_ALERTE:
                logger.warning("%d énoncés jetés de suite : Didier n'entend plus ce qu'on lui dit"
                               " (micro ? onglet Audio de la page scène)", JETES_ALERTE)
            # abandoned=True, champs AVAL (après le STT) à None : ce tour n'a
            # jamais atteint le LLM/TTS, il n'y a rien de plus à mesurer (cf.
            # docstring de module OBSERVABILITÉ).
            self._notify_timing({
                "stt_ms": stt_ms, "llm_first_ms": None, "audio_first_ms": None,
                "total_ms": None, "stt_text": text, "abandoned": True,
                "jetes_de_suite": self._jetes_de_suite, **niveau,
            })
            # Rattrapage idle() AVANT de relancer le micro (cf. docstring de
            # module, correctif 2026-07-12) : sans ça, le visage restait
            # coincé sur "reflechit" (publié par thinking() ci-dessus) pour
            # tout le reste de la pause d'écoute suivante — visible sur scène.
            self._publish_all(self._perf.idle())
            self._mic.start()
            self._set_state("listening")
            return False

        logger.info("STT : %r", text)
        self._jetes_de_suite = 0
        # Début de la phrase, d'après sa durée (S16 mono) : un STOP donné pendant qu'il parle compte aussi.
        return self._reply_with_stage(text, stt_ms=stt_ms, speech_end_at=speech_end_at,
                                      donne_a=speech_end_at - len(speech_bytes) / (2 * self._mic.sample_rate))

    def _wait_dead_mic_backoff(self) -> None:
        """Backoff « micro mort » quand la régie est branchée : même durée
        que le time.sleep historique, mais en SONDANT la file des textes
        tapés (pas de STAGE_POLL_S) — un texte arrivé pendant l'attente
        l'écourte, il sera servi dès le tour suivant (cf. run_once)."""
        deadline = time.monotonic() + self._dead_mic_backoff_s
        while not self._stage.has_text():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(STAGE_POLL_S, remaining))

    def _serve_parole(self, text: str) -> bool:
        """Couper la parole (T188) : la phrase qui a coupé Didier, déjà transcrite, servie comme un
        énoncé entendu. Sans bips : David vient de parler, il attend sa réponse."""
        self._mic.stop()
        self._publish_all(self._perf.thinking())
        self._set_state("thinking")
        logger.info("STT (parole coupée) : %r", text)
        return self._reply_with_stage(text, direction=COUPE_DIRECTION)

    def _serve_typed_text(self, text: str) -> bool:
        """Un texte TAPÉ (régie ou phantom) est servi comme un énoncé entendu
        dont le STT aurait déjà tourné : mêmes réactions visibles que le
        chemin micro (thinking + bips, « il y pense »), sans micro ni STT.
        mic.stop() d'abord : le micro tourne peut-être depuis la fin du tour
        précédent (anti-larsen, comme le chemin micro avant thinking)."""
        self._mic.stop()
        self._publish_all(self._perf.thinking())
        self._set_state("thinking")
        self._biper()
        logger.info("Texte tapé : %r", text)
        return self._reply_with_stage(text, donne_a=getattr(self._stage, "texte_recu_a", None),
                                      traite=getattr(self._stage, "texte_traite", False))

    def _biper(self) -> None:   # rend la main tout de suite ; jamais sur un son de spectacle (T216 : une chanson)
        if self._beeps_path is not None and not (self._show_audio_active and self._show_audio_active()):
            self._player.play_async_raw(self._beeps_path)

    def _serve_prompt(self, direction: str, bug: Optional[str] = None, due: bool = False) -> bool:
        """Tour SPONTANÉ : Didier relance la scène sur une direction du
        metteur en scène, sans que personne ne lui ait parlé. Visage
        "reflechit" et état "thinking" comme un tour normal, mais SANS bips :
        il ne « calcule » pas une réponse, il a une idée. Pas de ligne
        transcript "david" (David n'a rien dit) ; pas de panne deaf/garble
        (rien n'a été entendu) — seule `mute` s'applique (la voix est en
        panne, quoi qu'il dise). Aucun mouvement (lot S1) : `dire` est le seul outil offert
        (S4-a, llm_stream.Tour). `bug` : la direction est la consigne de ce bug joué (lot B5d)."""
        # Contexte du tour (lot M4) : ni demande humaine ni continuation. Ne
        # FERME pas la tâche en cours : la relance du metteur en scène peut
        # tomber pendant un geste, son issue sera servie après.
        self._turn_request, self._turn_continuation, self._turn_gesture = None, False, False
        self._last_spontaneous_at = time.monotonic()
        self._mic.stop()
        self._publish_all(self._perf.thinking())
        self._set_state("thinking")
        op, _params = (self._stage.fault(time.monotonic()) if self._stage is not None
                       else ("pass", {}))
        logger.info("Tour spontané%s, direction : %r", f" (bug joué {bug})" if bug else "", direction)
        self._turn_bug, self._turn_rattrapage = bug, bug is not None     # un bug est joué : rien à démentir
        self._effet_voix = VOIX_DE_BUG.get(bug)
        try:                                    # un bug lancé de lui-même aussi est une initiative
            return self._parler_seul(BUG_USER_TEXT if bug else SPONTANEOUS_USER_TEXT, not due,
                                     direction=direction, mute=(op == "mute"))
        finally:
            self._turn_bug, self._turn_rattrapage, self._effet_voix = None, False, None

    def _parler_seul(self, texte: str, initiative: bool, **options) -> bool:
        """Un tour sans demande de personne. `initiative` : STOP IMPRO le coupe, veillé jusqu'à sa fin."""
        self._turn_initiative = initiative      # `_turn_bug` tombe à la 1re phrase, pas elle
        self._turn_coupee, self._turn_dits, self._turn_tour = False, [], None
        fini = threading.Event()
        veille = threading.Thread(target=self._veiller_stop_impro, args=(fini,), daemon=True)
        if initiative:
            veille.start()
        try:
            return self._speak_reply(texte, spontaneous=True, **options)
        finally:
            fini.set()
            if initiative:
                veille.join()
                # Bug parti, ou coupée avant son premier son : rien à retenir, sinon il le jouerait plus tard.
                if not self._bug_parti() and (self._turn_dits or not self._turn_coupee):
                    self._clore_tour(self._turn_tour)
            self._turn_initiative = self._turn_coupee = False

    def _serve_rattrapage(self, dit: str, fait: str) -> bool:
        """Tour de RATTRAPAGE (lot S4-g, spec §2 point 3) : comme un tour spontané (`dire` seul, AUCUN
        geste offert, ceinture `_turn_spontane`, pas de bips ni de ligne "david", panne mute seule)
        mais servi par le modèle d'après-corps, sur le texte gravé. Ses lignes de transcript portent
        « rattrapage » : jamais vérifiées, donc jamais de boucle. D'une initiative, il en est une (T246)."""
        self._turn_request, self._turn_continuation, self._turn_gesture = None, False, False
        self._last_rattrapage_at = time.monotonic()
        self._mic.stop()
        self._publish_all(self._perf.thinking())
        self._set_state("thinking")
        op, _params = (self._stage.fault(time.monotonic()) if self._stage is not None
                       else ("pass", {}))
        logger.info("Rattrapage, dit : %r, fait : %r", dit, fait)
        self._turn_rattrapage = True
        try:
            return self._parler_seul(RATTRAPAGE_USER_TEXT.format(dit=dit, fait=fait), self._derniere_initiative,
                                     mute=(op == "mute"), apres_corps=True)
        finally:
            self._turn_rattrapage = False

    def _serve_continuation(self, fait: str, direction: str) -> bool:
        """Tour de CONTINUATION d'une tâche en cours (lot M4, spec-aller-voir.md
        §9.2) : comme _serve_prompt (visage "reflechit", pas de bips, pas de
        ligne "david", panne mute seule) MAIS les gestes PASSENT, par _emit_start
        (barrière des stops tardifs + verrou de la garde), et l'écoute garde est
        ARMÉE dès ici comme pour un tour humain (« stop » pendant cette réplique
        doit arrêter). Modèle « après le corps » (S4-a : la direction porte
        l'issue d'un geste). Une réplique sans geste de corps = « c'est fini » :
        la tâche est close (aussi sur panne LLM : sans geste, rien ne doit plus
        enchaîner — sens sûr ; MoveTask dit « échec » après un geste refusé ou abandonné).
        T135 : `fait` (contrat du corps) est le « user », la direction n'a que la consigne."""
        self._turn_request, self._turn_continuation, self._turn_gesture = None, True, False
        self._turn_arret_traite = False     # le « stop » tapé d'avant n'avale pas un `s_arreter` d'ici
        self._mic.stop()
        self._publish_all(self._perf.thinking())
        self._set_state("thinking")
        op, _params = (self._stage.fault(time.monotonic()) if self._stage is not None
                       else ("pass", {}))
        logger.info("Tâche en cours, continuation : %r, %r", fait, direction)
        guard = self._start_reply_guard()
        try:
            return self._speak_reply(FIN_GESTE_USER.format(fait=fait), direction=direction,
                                     mute=(op == "mute"), spontaneous=False)
        except Exception:
            self._stop_reply_guard(guard)
            raise
        finally:
            if not self._turn_gesture and self._move_task is not None:
                self._move_task.close_without_gesture()
            self._turn_continuation = False

    def _reply_with_stage(self, text: str, *, stt_ms: float = 0.0,
                          speech_end_at: Optional[float] = None,
                          direction: Optional[str] = None, donne_a: Optional[float] = None,
                          traite: bool = False) -> bool:
        """Teste l'arrêt d'urgence sur l'énoncé ENTENDU, applique la PANNE de
        régie courante au texte compris (STT ou texte tapé), publie la ligne
        "david" du transcript, puis répond. Sans `stage` : panne "pass" ->
        appel _speak_reply strictement historique. La panne est lue UNE fois
        par tour (instantané) : une échéance qui tombe en pleine réplique ne
        la coupe pas à moitié. `donne_a` : heure où l'énoncé a été dit ou reçu, None = inconnue (parole
        venue de l'écoute garde, fantôme) : « suis-moi » ne part pas. `traite` : texte tapé dont l'arrêt est
        parti à la réception (arret_tape, Suivi.texte_recu) ; vieux de plusieurs secondes, il ne repart pas."""
        if self._stage is not None:
            # Revue adversariale du 23/10 (I7) : David vient de parler — une
            # direction de tour spontané calculée AVANT cette réplique est
            # caduque (elle répondait à une scène qui n'existe plus).
            promesse = self._stage.clear_prompt()
            # Sauf la réponse promise (T225) : dite dans cette réplique. Pas sur un arrêt ni un « suis-moi ».
            if promesse and not is_emergency_stop(text) and suivi_voix.ordre_de_suivi(text) is None:
                direction = " ".join(filter(None, (direction, PROMESSE_DIRECTION.format(promesse=promesse))))
            # Lot S4-g : et tout démenti d'une réplique d'avant sa parole est abandonné.
            self._stage.david_a_parle(time.monotonic())
        # Lot M4 : David a parlé — la tâche en cours est close AVANT sa
        # réplique (même logique que la direction ci-dessus : sa parole passe
        # avant) ; elle se rouvre si cette réplique émet un geste.
        self._turn_request, self._turn_continuation, self._turn_gesture = None, False, False
        if self._move_task is not None:
            self._move_task.close("tour humain")
        # stt_text du dict on_timing = ce que le STT a VRAIMENT produit (la
        # console de diagnostic dit la vérité technique, même sous garble).
        stt_text = text
        self._turn_arret = is_emergency_stop(stt_text)
        self._turn_arret_traite = self._turn_arret and traite
        if self._turn_arret and not traite:
            # Arrêt d'urgence vocal (cf. docstring de module METTEUR EN
            # SCÈNE) : AVANT tout le reste — pannes, transcript, delay, LLM.
            # Sur stt_text, PAS sur le texte compris : revue adversariale du
            # 23/10 (I3) — une panne de régie (deaf, garble) simule
            # l'INCOMPRÉHENSION de la conversation, jamais la surdité à
            # l'urgence ; « Stop ! » crié pendant une panne deaf de 60 s ne
            # partait pas. Le tour continue ensuite normalement : le LLM joue
            # l'arrêt en personnage ; s'il appelle aussi `s_arreter`, le
            # régisseur est idempotent.
            if self._on_move is None:
                # Mouvement à la voix désactivé (vrai robot : aucun régisseur)
                # — le dire dans le log, pour qu'un essai réel ne fasse jamais
                # croire que la voix arrête quoi que ce soit (le deadman et la
                # télécommande restent les arrêts effectifs).
                logger.warning("ARRÊT D'URGENCE vocal entendu mais NON transmis "
                               "(mouvement à la voix désactivé) : %r", stt_text)
            else:
                logger.warning("ARRÊT D'URGENCE vocal : %r", stt_text)
                self._emit_move("stop", ORIGINE_DAVID)   # un mot d'arrêt est un ORDRE de David
        if self._suivi is not None and not traite:
            self._suivi.arreter(stt_text, time.monotonic())     # comme l'arrêt : malgré toute panne
        # Écoute garde armée DÈS ICI (revue du 31/10, I3), pas seulement au
        # début de la réplique : la panne delay (jusqu'à 9 s) et l'attente du
        # LLM sont des phases où Didier roule sans écouter. Fermée par
        # _speak_reply, par la sortie deaf ci-dessous, ou sur exception.
        guard = self._start_reply_guard()
        try:
            return self._apply_fault_and_reply(text, stt_text, stt_ms, speech_end_at, guard,
                                               direction, donne_a)
        except Exception:
            self._stop_reply_guard(guard)
            raise

    def _apply_fault_and_reply(self, text: str, stt_text: str, stt_ms: float,
                               speech_end_at: Optional[float],
                               guard: Optional[EcouteGarde],
                               direction: Optional[str] = None, donne_a: Optional[float] = None) -> bool:
        """Suite de _reply_with_stage, écoute garde déjà armée (ou None) :
        panne de régie, ligne "david", delay, puis réplique."""
        op, params = (self._stage.fault(time.monotonic()) if self._stage is not None
                      else ("pass", {}))
        if op == "deaf":
            # Énoncé jeté, comme un STT inexploitable (même sortie : idle()
            # avant de relancer le micro, cf. correctif du 2026-07-12) —
            # aucune ligne de transcript : Didier n'a rien entendu.
            logger.info("Tour abandonné, panne deaf : %r", text)
            self._notify_timing({
                "stt_ms": stt_ms, "llm_first_ms": None, "audio_first_ms": None,
                "total_ms": None, "stt_text": stt_text, "abandoned": True,
            })
            self._publish_all(self._perf.idle())
            # Garde fermée avant de rendre le micro à l'écoute normale.
            self._stop_reply_guard(guard)
            self._mic.start()
            self._set_state("listening")
            return False
        if op == "garble":
            text = garble_text(self._stage.rng, params.get("texts"))
            logger.info("Panne garble : %r compris comme %r", stt_text, text)
        self._notify_transcript(ROLE_DAVID, text)
        # Demande d'une éventuelle tâche (lot M4) = ce que Didier a COMPRIS
        # (après garble), comme la ligne "david" : c'est à cela qu'il répond.
        self._turn_request = text
        if op == "delay":
            # AVANT l'appel LLM : les bips jouent déjà (fire-and-forget), le
            # visage est sur "reflechit", l'état reste "thinking" — c'est la
            # latence du Pi 5 (4 à 9 s mesurées) rejouée telle quelle.
            logger.info("Panne delay : %d ms avant le LLM", params["delay_ms"])
            if guard is None:
                time.sleep(params["delay_ms"] / 1000)
            else:
                # Un arrêt vocal ÉCOURTE l'attente : la réplique sera
                # abandonnée dès l'entrée de _speak_reply, sans appel LLM.
                guard.interrupted.wait(timeout=params["delay_ms"] / 1000)
        # « Suis-moi » : APRÈS l'attente (un STOP tombé dedans l'annule), jamais sur un contresens. Parti,
        # la réplique est `dire` seul (la route est coupée, un geste serait refusé), et jamais vérifiée :
        # l'état du corps dit encore « arrêté, route coupée ».
        ordre = suivi_voix.ordre_de_suivi(text) if self._suivi is not None else None
        suit = (ordre == suivi_voix.ON and op != "garble"
                and self._sous_garde(lambda: self._suivi.partir(text, donne_a, time.monotonic()),
                                     "« Suis-moi »", tardif=False))
        if ordre == suivi_voix.ON:
            direction = suivi_voix.DIRECTION if suit else suivi_voix.DIRECTION_ANNULE
        elif ordre == suivi_voix.OFF:
            direction = direction or suivi_voix.DIRECTION_ARRET
        self._turn_rattrapage = suit
        try:
            return self._speak_reply(text, stt_ms=stt_ms, stt_text=stt_text,
                                     speech_end_at=speech_end_at, mute=(op == "mute"),
                                     direction=direction, spontaneous=ordre == suivi_voix.ON)
        finally:
            self._turn_rattrapage = False

    def _listen_for_utterance(self) -> Union[bytes, str, SpontaneousPrompt, TaskContinuation,
                                             Rattrapage, None]:
        """Boucle micro -> VAD jusqu'à détecter la fin d'un énoncé. Retourne
        les octets PCM accumulés depuis le pré-roll, ou None si le flux
        micro est mort avant la fin de l'énoncé — ou une `str` (régie) : un
        texte tapé arrivé pendant l'écoute, qui l'INTERROMPT — ou un
        SpontaneousPrompt (metteur en scène) : une direction servie pendant
        un silence (bytes, str et SpontaneousPrompt sont des types
        disjoints : run_once les distingue par isinstance)."""
        speech_bytes = b""
        in_speech = False
        # Début d'écoute : base du silence minimal du tour spontané.
        listen_started_at = time.monotonic()
        if not self._apres_bruit:
            self._calme_depuis = listen_started_at
        self._apres_bruit = False
        libre_depuis = listen_started_at        # base de l'âge d'une réponse promise ; repart à la fin d'une séquence

        while True:
            frame = self._mic.read_frame()
            # Texte tapé (régie) : vérifié à CHAQUE trame — c'est CE sondage
            # qui interrompt l'écoute (chat_node n'arrête pas le micro depuis
            # son thread, cf. ChatNode._on_chat_text) — et aussi quand
            # read_frame() rend None : un texte en attente passe avant le
            # diagnostic « micro mort ». L'énoncé partiel est jeté et la VAD ramenée
            # en IDLE (même raison que le blocage du gate ci-dessous : sinon
            # elle attendrait la fin d'une phrase qu'on ne lui donne plus).
            typed = self._stage.pop_text() if self._stage is not None else None
            if typed is not None:
                self._mic.stop()
                self._vad.reset()
                return typed
            if frame is None:
                return None
            # Consigne d'un bug joué (lot B5d) : mêmes places et même priorité de David, mais sans les
            # attentes qui suivent (cf. docstring de module).
            if self._stage is not None and not in_speech and self._sequence_en_scene is not None:
                consigne = self._stage.pop_consigne_bug(self._sequence_en_scene(), time.monotonic())
                if consigne is not None:
                    self._mic.stop()
                    self._vad.reset()
                    return SpontaneousPrompt(*consigne)
            # Tour spontané : APRÈS le texte tapé (la régie passe d'abord) et
            # APRÈS le test de flux mort (chat OFF coupe le micro : pas de
            # trame, donc jamais de tour spontané — la direction se périme).
            # Jamais en pleine parole (in_speech) : David a la priorité.
            # pop_prompt n'est même pas appelé avant le silence minimal : la
            # direction attend, elle n'est pas consommée pour rien.
            # Jamais non plus pendant un son de SPECTACLE (show_audio_active,
            # le signal même qu'utilise le gate) : Didier parlerait par-dessus
            # sa propre séquence (décision du 23/10, revue du lot P).
            # Ni moins de SPONTANEOUS_MIN_GAP_S après le précédent (M5) : la
            # direction n'est pas consommée, elle attend ou se périme. La réponse
            # promise, elle, n'est pas retenue par cet écart.
            show_audio_now = (self._show_audio_active() if self._show_audio_active
                              is not None else False)
            now = time.monotonic()
            if show_audio_now:
                libre_depuis = now
            # Continuation d'une tâche (lot M4, spec §9.2) : AVANT le tour
            # spontané (prioritaire sur la direction du metteur en scène),
            # mêmes interdits (in_speech, son de spectacle ; texte tapé et
            # micro mort déjà traités au-dessus), mais silence minimal court
            # et PAS d'écart minimal : c'est la suite de ce que David a demandé.
            if (self._move_task is not None and not in_speech and not show_audio_now
                    and now - listen_started_at >= TASK_MIN_SILENCE_S):
                suite = self._move_task.pop_suite()
                if suite is not None:
                    self._mic.stop()
                    self._vad.reset()
                    return TaskContinuation(suite.fait, suite.consigne)
            # Rattrapage (lot S4-g) : mêmes interdits que la continuation ; trop tôt, le démenti
            # n'est PAS consommé (il attend ou se périme) ; pop_dementi jette le périmé ou le devancé.
            if (self._stage is not None and not in_speech and not show_audio_now
                    and now - listen_started_at >= RATTRAPAGE_MIN_SILENCE_S
                    and (self._last_rattrapage_at is None
                         or now - self._last_rattrapage_at >= RATTRAPAGE_MIN_GAP_S)):
                dementi = self._stage.pop_dementi(now, listen_started_at)
                if dementi is not None and not (self._derniere_initiative and self._stage.impro_eteinte(now)):
                    self._mic.stop()
                    self._vad.reset()
                    return Rattrapage(*dementi)
            gap_ok = (self._last_spontaneous_at is None
                      or now - self._last_spontaneous_at >= SPONTANEOUS_MIN_GAP_S)
            if (self._stage is not None and not in_speech and not show_audio_now
                    and now - listen_started_at >= APRES_BRUIT_S
                    and now - self._calme_depuis >= SPONTANEOUS_MIN_SILENCE_S):
                for due in (True, False) if gap_ok else (True,):    # la réponse promise d'abord
                    direction = self._stage.pop_prompt(time.monotonic(), due, libre_depuis)
                    if direction is not None:
                        self._mic.stop()
                        self._vad.reset()
                        return SpontaneousPrompt(direction, due=due)

            level = self._mic.frame_rms(frame)

            # frame_peak() n'est calculé QUE si un consommateur en a
            # effectivement besoin (gate OU vumètre web, cf. on_meter,
            # docstring de module OBSERVABILITÉ) : c'est un calcul numpy
            # (np.max(np.abs(...))) à la cadence des trames (30 ms) -- inutile
            # de le payer pour rien quand ni l'un ni l'autre n'est branché
            # (comportement historique : gate=None, on_meter=None).
            peak = (self._mic.frame_peak(frame)
                    if (self._gate is not None or self._on_meter is not None) else 0.0)

            blocked = False
            if self._gate is not None:
                # Gate évalué AVANT la VAD (cf. §10.5.1 de l'étude) : la VAD
                # ne doit JAMAIS voir une trame bruyante. Sa calibration est
                # à usage unique (médiane des 1000 premières ms) -- une sono
                # vivante pendant cette fenêtre empoisonnerait le seuil pour
                # toute la vie de l'instance, rendant Didier durablement
                # sourd à un humain sans que rien ne le signale.
                show_audio = (self._show_audio_active() if self._show_audio_active
                              is not None else False)
                blocked = self._gate.feed(level, peak, show_audio)

            # Vumètre web (cf. docstring de module OBSERVABILITÉ) : notifié
            # pour CHAQUE trame lue, bloquée ou non -- c'est justement le
            # blocage par le gate que David veut voir en direct ("ma voix
            # passe-t-elle ?"). `in_speech` reflète l'état AVANT le
            # traitement de CETTE trame (une trame de speech_start n'est donc
            # pas encore "en parole" à l'instant de cette notification).
            self._notify_meter(level, peak, blocked, in_speech)

            if blocked:
                # Trame bloquée : jetée avant la VAD. Un blocage en
                # pleine phrase jette l'énoncé PARTIEL (jamais de
                # recollage d'avant/après un trou de gate, cf. §10.5.2) ;
                # le pré-roll est purgé (§10.5.3, sinon la prochaine
                # phrase légitime démarrerait avec du bruit de sono dans
                # son pré-roll) ; la VAD est ramenée en IDLE (§10.5.4,
                # sans quoi une VAD restée en SPEECH attendrait son
                # end_silence_ms sur des trames qu'elle ne reçoit plus).
                speech_bytes = b""
                in_speech = False
                self._mic.purge_preroll()
                self._vad.reset()
                continue

            event = self._vad.feed(level)

            if not in_speech:
                # Tant que la parole n'a pas VRAIMENT commencé (VAD encore en
                # CALIBRATING/IDLE), on ne fait qu'alimenter la machine à
                # états — feed() renvoie None, la boucle continue.
                if event is not None and event.kind == "speech_start":
                    in_speech = True
                    # preroll() inclut déjà cette trame de déclenchement
                    # comme entrée la plus récente du ring buffer (cf.
                    # didier_vision.audio.mic.MicCapture.read_frame/preroll) : pas
                    # besoin de la rajouter une seconde fois ici.
                    speech_bytes = self._mic.preroll()
                continue

            speech_bytes += frame
            if event is not None and event.kind == "speech_end":
                return speech_bytes

    def _ouvrir_tour(self, text: str, direction: Optional[str], mode: str, apres_corps: bool = False):
        """Ouvre le tour de la bouche pour `text` (seul point d'appel du brain). Sans régie : seule
        une continuation (lot M4) ou un tour spontané porte une direction. Avec régie : consigne de
        jeu, tableau de situation et état du corps (None si absents, levés ou périmés, cf.
        StageState), relus sur le MÊME instant ; l'état du corps à CHAQUE réplique (spec S2 §4), sauf
        au départ de « suis-moi » : « ta route est coupée » contredirait la direction.
        `apres_corps` (rattrapage, lot S4-g) : transmis au brain SEULEMENT quand il est vrai."""
        suite = {"apres_corps": True} if apres_corps else {}
        if self._stage is None:
            return self._brain.tour(text, mode=mode, direction=direction, **suite)
        now = time.monotonic()
        return self._brain.tour(text, mode=mode, extra_system=self._stage.instruction(now),
                                situation=self._stage.situation(now), direction=direction,
                                corps=None if direction == suivi_voix.DIRECTION else self._stage.corps_phrase(now),
                                **suite)

    def _lire_reponse(self, tour, timing_marks: dict, mute: bool):
        """Une réponse du tour : `dire` est dit au fil de l'eau (phrases, didascalies), un geste est
        rendu sans rien dire. -> (outils.Geste ou None, entrée de `dire` ou None). Un arrêt vocal
        coupe et ferme le flux (None, None)."""
        parser = StreamPerformanceParser()
        flux = tour.reponse()
        try:
            for event in flux:
                if isinstance(event, outils.Geste):
                    return event, None
                fini = isinstance(event, outils.DireFini)
                for jeu in (parser.flush() if fini else parser.feed(event.texte)):
                    if self._reply_interrupted():
                        return None, None
                    self._handle_event(jeu, timing_marks, mute)
                if fini:
                    return None, event.entree
                if self._reply_interrupted():
                    return None, None
        finally:
            self._close_stream(flux)
        return None, None

    def _jouer_tour(self, tour, timing_marks: dict, mute: bool) -> Optional[dict]:
        """Le tour : réponse 1 ; si c'est un geste, la demande au corps (_faire_geste), son
        résultat donné au LLM, puis la réponse qui le raconte (`dire` seul, par construction).
        -> l'entrée de `dire` (émotion, demande au régisseur), ou None."""
        geste, dire = self._lire_reponse(tour, timing_marks, mute)
        if geste is None or self._reply_interrupted():
            return dire
        phrase = self._faire_geste(geste)
        if phrase == reponse_corps.NON_ENVOYE:
            tour.resultat(phrase)        # l'historique dit vrai : rien n'est parti (T106)
            return None
        if phrase is None or self._reply_interrupted():
            return None
        logger.info("Réponse du corps : %s", phrase)
        tour.resultat(phrase)
        _geste, dire = self._lire_reponse(tour, timing_marks, mute)
        return dire

    def _speak_reply(self, text: str, *, stt_ms: float = 0.0, stt_text: str = "",
                      speech_end_at: Optional[float] = None, mute: bool = False,
                      direction: Optional[str] = None, spontaneous: bool = False,
                      apres_corps: bool = False) -> bool:
        """Génère et joue la réponse du LLM pour `text` déjà transcrit ;
        retourne True si le tour est allé jusqu'au bout, False sur erreur
        LLM/TTS (log + retour à l'écoute, le spectacle continue).

        `stt_ms`/`stt_text`/`speech_end_at` (cf. run_once, docstring de
        module OBSERVABILITÉ) : mesures du tour DÉJÀ prises en amont,
        transmises telles quelles pour composer le dict `on_timing` en fin de
        méthode — cette méthode n'a besoin de mesurer QUE ce qui se passe à
        partir d'ici (latence LLM, latence premier son).

        `mute` : panne de régie, transmise à _handle_event (cf. son docstring).

        `direction` : direction de jeu d'un tour spontané (cf. _serve_prompt),
        transmise au brain avec le tableau de situation — ignorée sans `stage`.

        `spontaneous` : tour spontané (cf. _serve_prompt) ou « suis-moi », parti ou annulé — `dire` seul (lot S1).
        Une continuation (lot M4) est reconnue à `_turn_continuation`.

        `apres_corps` : tour de rattrapage (lot S4-g, cf. _serve_rattrapage) — servi par le modèle
        d'après-corps."""
        self._apres_bruit = False
        emotion_params = None
        # Horodatage de départ pour llm_first_ms/audio_first_ms (relatifs au
        # début de CETTE méthode, cf. docstring de module OBSERVABILITÉ) ;
        # timing_marks : dict mutable rempli par _handle_event, jamais réécrit
        # une fois un jalon posé (seul le PREMIER Sentence/son de la réponse
        # compte pour la latence perçue).
        reply_started_at = time.monotonic()
        timing_marks = {"first_sentence_at": None, "first_play_at": None}
        # Écoute garde (cf. docstring de ai.ecoute_garde) : déjà armée par
        # _reply_with_stage (I3), sinon démarrée ici (tour spontané), AVANT
        # l'appel LLM. None = inactive (vrai robot) : micro coupé comme avant.
        guard = self._guard if self._guard is not None else self._start_reply_guard()
        if guard is not None and guard.interrupted.is_set():
            # « Stop ! » entendu pendant la panne delay / avant la réplique :
            # Didier se tait, AUCUN appel LLM.
            return self._finish_interrupted_reply(
                guard, stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at)

        mode = (outils.SPONTANE if spontaneous
                else outils.SUITE if self._turn_continuation else outils.HUMAIN)
        self._turn_spontane, self._derniere_initiative = spontaneous, self._turn_initiative
        tour = None
        try:
            tour = self._ouvrir_tour(text, direction, mode, apres_corps)
            emotion_params = self._jouer_tour(tour, timing_marks, mute)
            if emotion_params is not None and not self._reply_interrupted():
                # Indépendant de `mute` : une panne de voix ne coupe pas la tête.
                self._notify_reflect(emotion_params.get("demande_au_regisseur"))
        except Exception:
            # Le spectacle continue : une panne LLM/TTS ponctuelle ne doit
            # jamais arrêter la conversation, seulement ce tour-ci.
            logging.exception(
                "Erreur pendant la génération/synthèse de la réponse — tour abandonné.")
            if guard is not None and guard.interrupted.is_set():
                # Panne APRÈS un arrêt vocal (revue du 31/10, m3) : même sortie
                # que l'interruption — interrupt() rejoué (un play() a pu
                # partir pendant la course), garde fermée, micro rendu.
                return self._finish_interrupted_reply(
                    guard, stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at)
            # Ce qui est en file se dit sous la garde de CE tour (T246, relecture) : laissé au suivant,
            # STOP IMPRO le prendrait pour une phrase d'initiative.
            self._player.drain()
            self._publish_all(self._perf.speaking_stop())
            # Rattrapage visage (2026-09-13, "la bouche n'est pas raccord avec
            # la parole" -- David ; cf. DÉCISION/CORRECTIF en tête de module) :
            # speaking_stop() coupe la SÉQUENCE de servos (topic animation)
            # mais ne publie RIEN sur le topic face -- or l'expression "parle"
            # (json/expressions.json, dadou_robot_ros) a loop:true, Face la
            # rejoue donc indéfiniment tant qu'aucun AUTRE message face
            # n'arrive. Sur ce chemin d'erreur, emotion_params ne reflète
            # JAMAIS un état de fin fiable (la panne a coupé la génération
            # avant tout JSON d'émotion, ou en plein milieu) : idle()
            # INCONDITIONNEL ici, contrairement au chemin nominal ci-dessous
            # qui peut se permettre de retenir une émotion réellement conclue.
            self._publish_all(self._perf.idle())
            if guard is not None and self._coupe_parole:
                guard.finir_phrase()        # comme au chemin nominal : sa phrase commencée est gardée
            # Garde fermée AVANT de rendre le micro à l'écoute normale (jeton
            # périmé + lecteur arrêté : un seul lecteur du micro à la fois).
            self._stop_reply_guard(guard)
            if guard is not None and guard.interrupted.is_set():
                # David a parlé PENDANT le drain : sa parole n'est pas perdue avec la panne.
                return self._finish_interrupted_reply(
                    guard, stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at)
            if self._gate is not None:
                self._gate.arm_tail()       # queue acoustique (C2, §10.5), avant de rendre le micro
            self._mic.start()
            self._set_state("listening")
            # abandoned=True comme le cas STT inexploitable de run_once (même
            # sémantique : ce tour n'a pas produit de réponse) -- les jalons
            # aval restent None si la panne a eu lieu AVANT toute Sentence/
            # lecture (cas le plus courant, ex. erreur réseau LLM), mais
            # reflètent une valeur RÉELLE si la panne a frappé après coup
            # (ex. TTS en échec sur la 2e phrase, la 1re a bien été jouée) --
            # timing_marks porte déjà cette nuance, pas besoin de la
            # dupliquer ici.
            self._notify_timing(self._build_timing(
                stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at, abandoned=True))
            return False
        finally:
            if self._turn_initiative:
                self._turn_tour = tour      # _serve_prompt le range : on ne sait qu'à la fin ce qui a été joué
            elif not self._bug_parti():     # parti : rien à retenir, sinon il le jouerait plus tard
                self._clore_tour(tour)

        if guard is not None and guard.interrupted.is_set():
            return self._finish_interrupted_reply(
                guard, stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at)

        s_est_tu = getattr(tour, "s_est_tu", False)     # T202 : la phrase était pour un autre
        if s_est_tu:
            self._player.couper_hors_file()             # il cesse d'y réfléchir tout haut (les bips)
        self._player.drain()
        bouche_arretee = guard is not None and self._coupe_parole
        if bouche_arretee:
            # David a pu commencer sur les derniers mots de Didier : on le laisse finir (T188),
            # bouche fermée d'abord (l'attente peut durer).
            self._publish_all([] if s_est_tu else self._perf.speaking_stop())    # muet = aucune animation
            guard.finir_phrase()
        # Garde fermée APRÈS le drain (la réplique entière est surveillée) et
        # AVANT le reste : un « Stop ! » de fin de réplique transcrit à partir
        # d'ici émet ENCORE l'ordre stop (B1, sens sûr) mais n'interrompt plus
        # rien — la réplique est finie.
        self._stop_reply_guard(guard)
        if guard is not None and guard.interrupted.is_set():
            # Urgence tombée PENDANT le drain (dernière phrase en cours) : même
            # sortie que ci-dessus (garde déjà fermée, fermeture idempotente).
            return self._finish_interrupted_reply(
                guard, stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at)
        if not bouche_arretee and not s_est_tu:
            self._publish_all(self._perf.speaking_stop())
        # Rattrapage visage (2026-09-13, cf. DÉCISION/CORRECTIF en tête de
        # module pour le mécanisme complet) : self._perf.emotion(...) renvoie
        # une liste VIDE dès que le LLM n'a pas émis de JSON d'émotion final
        # (cas courant) ou une clé d'émotion inconnue du mapping -- dans ce
        # cas AUCUN message ne part sur le topic face, et l'expression "parle"
        # (loop:true côté robot) continue de s'agiter pendant toute l'écoute
        # suivante, speaking_stop() n'ayant coupé QUE la séquence de servos.
        # MÊME trou que celui corrigé le 2026-07-12 sur le chemin "STT
        # inexploitable" (rattrapage idle() avant de relancer le micro),
        # jamais porté jusqu'ici sur le chemin NOMINAL : on garantit
        # désormais qu'AU MOINS un message face part à la fin de CHAQUE
        # réplique -- l'émotion si le LLM en a conclu une exploitable, idle()
        # sinon (jamais les deux : une émotion fraîchement choisie ne doit pas
        # être écrasée par un neutre superflu).
        # Coupé (STOP IMPRO, bug parti) : l'émotion est celle de phrases jamais dites, visage au neutre.
        emotion_messages = self._perf.emotion(None if self._reply_interrupted() else emotion_params)
        self._publish_all(emotion_messages if emotion_messages else self._perf.idle())
        if self._gate is not None:
            # Queue acoustique (C2) après un drain() réussi : cf. commentaire
            # ci-dessus, même raison, chemin nominal.
            self._gate.arm_tail()
        self._mic.start()
        self._set_state("listening")
        self._notify_timing(self._build_timing(
            stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at, abandoned=False))
        return True

    def _clore_tour(self, tour) -> None:
        """Range le tour dans l'historique (llm_stream.Tour.clore), quoi qu'il arrive : une
        demande de David reste dans la conversation même si la réplique a échoué."""
        if tour is None:
            return
        try:
            if self._turn_coupee:
                tour.clore(" ".join(self._turn_dits))
            else:
                tour.clore()
        except Exception:
            logger.exception("Tour : historique non mis à jour.")

    def _reply_interrupted(self) -> bool:
        """Vrai si la réplique en cours a été interrompue par un arrêt vocal
        (cf. EcouteGarde) — point de contrôle du thread de conversation — ou si
        le bug joué qu'elle devait dire a quitté la scène, ou si STOP IMPRO coupe son initiative."""
        guard = self._guard
        return ((guard is not None and guard.interrupted.is_set()) or self._bug_parti()
                or self._initiative_coupee())

    def _bug_parti(self) -> bool:
        """Le bug joué que ce tour devait dire est coupé ou fini, et sa voix n'est pas partie (lot B5d)."""
        return self._turn_bug is not None and self._sequence_en_scene() != self._turn_bug

    def _initiative_coupee(self) -> bool:
        """STOP IMPRO pendant un tour d'initiative : les phrases en file sont retirées. Rien ne coupe le
        son : la phrase commencée finit."""
        with self._coupure:
            if (self._turn_initiative and not self._turn_coupee
                    and self._stage.impro_eteinte(time.monotonic())):
                self._turn_coupee = True
                del self._turn_dits[len(self._turn_dits) - self._player.vider_file():]
            return self._turn_coupee

    def _veiller_stop_impro(self, fini: threading.Event) -> None:
        """Thread d'un tour d'initiative : celui de la conversation est pris par le modèle, la synthèse
        ou drain()."""
        while not fini.wait(VEILLE_IMPRO_S) and not self._initiative_coupee():
            pass

    def _start_reply_guard(self) -> Optional[EcouteGarde]:
        """Démarre l'écoute garde de CETTE réplique, ou None si elle est
        inactive (pas de `on_move` ou pas de `guard_vad` : vrai robot, micro
        coupé comme avant). Le micro, coupé par l'appelant (anti-larsen),
        est rouvert ici. Tout échec = réplique SANS écoute garde, micro coupé
        (comportement historique), jamais une réplique perdue.
        Jamais armée chat OFF (revue du 31/10, I4) : le micro doit RESTER
        coupé pendant toute la pause (cf. run_forever)."""
        if self._on_move is None or self._guard_vad is None:
            return None
        if not self._chat_enabled():
            return None
        try:
            # Seuil de l'écoute normale (calibré sur le silence ambiant, cf.
            # EnergyVad.adopt_threshold) ; getattr : une VAD sans `threshold`
            # exposé (ou pas encore calibrée -> None) laisse la VAD de garde
            # sur son propre état. reset() : repart en IDLE (une réplique
            # précédente a pu la laisser en SPEECH).
            threshold = getattr(self._vad, "threshold", None)
            if threshold is None:
                # Écoute normale pas encore calibrée (1er tour tapé ou
                # spontané) : plancher prudent plutôt qu'une calibration sur
                # la voix de Didier (seconde revue du 31/10, mineur 4).
                threshold = getattr(self._guard_vad, "floor_threshold", None)
                if threshold is not None:
                    logger.info("Écoute garde : écoute normale non calibrée — seuil "
                                "plancher %.2f.", threshold)
            self._guard_vad.adopt_threshold(threshold)
            self._guard_vad.reset()
            guard = EcouteGarde(mic=self._mic, vad=self._guard_vad, stt=self._stt,
                                stt_lock=self._stt_lock,
                                emit_stop=lambda: self._emit_move("stop", ORIGINE_DAVID),
                                interrupt_audio=self._player.interrupt,
                                should_listen=self._chat_enabled,
                                coupe_parole=self._coupe_parole,
                                arret_suivi=None if self._suivi is None else self._suivi.arreter)
            self._mic.start()
            guard.start()
        except Exception:
            logger.exception("Écoute garde impossible à démarrer — réplique SANS arrêt "
                             "vocal (micro coupé comme avant).")
            try:
                self._mic.stop()
            except Exception:
                logger.exception("Écoute garde : micro impossible à recouper.")
            return None
        self._guard = guard
        # Un « stop » tapé avant que la garde existe (transcription, parole gardée) : il se tait quand même.
        # Lu APRÈS avoir posé `_guard` : arret_tape note l'arrêt puis lit `_guard`, l'un des deux le voit.
        if self._stage is not None and self._stage.arret_en_attente():
            guard.interrupted.set()
        return guard

    def _chat_enabled(self) -> bool:
        """Mode interactif actif ? (`_enabled` None = hors run_forever, ex.
        tests de run_once : actif.) Lu depuis le thread lecteur de la garde."""
        return self._enabled is None or self._enabled.is_set()

    def _stop_reply_guard(self, guard: Optional[EcouteGarde]) -> None:
        """Ferme l'écoute garde (idempotent, None = rien) : jeton fermé
        D'ABORD (plus d'interruption possible ; un mot d'arrêt des tranches
        déjà captées émet encore l'ordre, cf. EcouteGarde B1), puis mic.stop() — qui débloque le
        lecteur (EOF d'arecord) ET rend le micro dans l'état historique de fin
        de réplique (coupé, l'appelant le relance) — puis attente bornée du
        lecteur, et purge du pré-roll (une trame lue par le lecteur pendant
        l'arrêt a pu y entrer après la purge de stop() : la voix de Didier ne
        doit jamais ouvrir le prochain énoncé). Jamais d'exception."""
        if guard is None or self._guard is not guard:
            return
        self._guard = None
        self._closed_guard = guard
        guard.close()
        try:
            self._mic.stop()
        except Exception:
            logger.exception("Écoute garde : arrêt du micro en échec.")
        if not guard.join_reader(GUARD_JOIN_TIMEOUT_S):
            logger.warning("Écoute garde : lecteur micro toujours actif après %.1f s "
                           "(thread fuyant).", GUARD_JOIN_TIMEOUT_S)
        try:
            self._mic.purge_preroll()
        except Exception:
            logger.exception("Écoute garde : purge du pré-roll en échec.")

    def _finish_interrupted_reply(self, guard: EcouteGarde, stt_ms: float, stt_text: str,
                                  timing_marks: dict, reply_started_at: float,
                                  speech_end_at: Optional[float]) -> bool:
        """Sortie d'une réplique interrompue par un arrêt vocal ou tapé (l'ordre
        "stop" est DÉJÀ parti, cf. EcouteGarde.arreter). Didier se tait :
        son coupé (interrupt() rejoué : un play() a pu être enfilé pendant la
        course), bouche arrêtée, visage NEUTRE (l'émotion de fin n'a pas été
        conclue), ligne "david" de ce qui a été entendu — comme le chemin
        normal —, PAS d'appel LLM (il ne joue pas l'arrêt ici), micro rendu.
        David lui a COUPÉ LA PAROLE (T188) : même sortie, mais on attend la fin de sa phrase, gardée
        pour le tour suivant (qui en publie la ligne) ; un mot d'arrêt dedans l'emporte.
        Retourne False : le tour n'est pas allé au bout (abandoned=True)."""
        try:
            self._player.interrupt()
        except Exception:
            logger.exception("Écoute garde : coupure du son en échec.")
        self._player.drain()
        self._publish_all(self._perf.speaking_stop())
        self._publish_all(self._perf.idle())
        if guard.coupee:
            guard.finir_phrase()
        self._stop_reply_guard(guard)
        if guard.heard is None:
            self._parole = guard.parole
        else:
            self._notify_transcript(ROLE_DAVID, guard.heard)
        if self._gate is not None:
            # Queue acoustique (C2), comme les deux autres sorties.
            self._gate.arm_tail()
        self._mic.start()
        self._set_state("listening")
        self._notify_timing(self._build_timing(
            stt_ms, stt_text, timing_marks, reply_started_at, speech_end_at, abandoned=True))
        return False

    @staticmethod
    def _close_stream(deltas) -> None:
        """Abandonne le flux LLM (générateur) : close() libère la connexion
        HTTP sans attendre la fin de la génération. Best-effort."""
        close = getattr(deltas, "close", None)
        if close is None:
            return
        try:
            close()
        except Exception:
            logger.debug("Fermeture du flux LLM en échec (ignorée).", exc_info=True)

    @staticmethod
    def _build_timing(stt_ms: float, stt_text: str, timing_marks: dict,
                       reply_started_at: float, speech_end_at: Optional[float],
                       *, abandoned: bool) -> dict:
        """Assemble le dict `on_timing` (cf. docstring de constructeur) à
        partir des horodatages relevés pendant CE tour. Un jalon jamais
        atteint (Sentence/lecture jamais produites, ex. panne LLM avant tout
        texte) reste None plutôt qu'une durée fantaisiste -- la console de
        diagnostic doit pouvoir distinguer "pas encore mesuré" de "zéro
        seconde". `speech_end_at` peut être None (défaut du paramètre,
        n'arrive jamais en pratique via run_once, mais garde cette méthode
        appelable isolément dans les tests sans fournir cette valeur)."""
        def ms_since(started_at, mark_at):
            if mark_at is None or started_at is None:
                return None
            return (mark_at - started_at) * 1000

        return {
            "stt_ms": stt_ms,
            "llm_first_ms": ms_since(reply_started_at, timing_marks["first_sentence_at"]),
            "audio_first_ms": ms_since(reply_started_at, timing_marks["first_play_at"]),
            "total_ms": ms_since(speech_end_at, timing_marks["first_play_at"]),
            "stt_text": stt_text,
            "abandoned": abandoned,
        }

    def run_forever(self, stop_event: threading.Event,
                    enabled: Optional[threading.Event] = None) -> None:
        """Enchaîne les tours jusqu'à stop_event.set() (typiquement déclenché
        par le node ROS appelant à l'arrêt, cf. chat_node V2). Pas de thread
        créé ici, cf. docstring de module.

        `enabled` (optionnel) : interrupteur de MODE INTERACTIF piloté par
        l'appelant (topic `chat` "on"/"off" côté node). Quand il est baissé,
        aucun tour ne démarre — la boucle attend par petits pas (wait borné,
        PAS un wait() infini : il faut re-vérifier stop_event régulièrement
        pour que l'arrêt du node reste réactif même en pause). La bascule OFF
        en PLEIN tour ne coupe pas la réplique en cours (choix scénique :
        Didier finit sa phrase) — c'est le mic.stop() fait par l'appelant qui
        interrompt une ÉCOUTE en cours, cf. chat_node._on_chat_cmd."""
        self._enabled = enabled
        while not stop_event.is_set():
            self._tour_coupe = False
            if enabled is not None and not enabled.is_set():
                # mic.stop() idempotent À CHAQUE passage : certains chemins de
                # fin de tour redémarrent le micro (fin de réplique, STT
                # inexploitable) AVANT que la boucle ne voie le toggle baissé
                # — on garantit ici qu'en pause, le micro est TOUJOURS coupé,
                # quel que soit le chemin qui a rendu la main.
                self._mic.stop()
                self._parole = None     # une phrase d'avant la pause n'a plus d'objet
                if self._stage is not None:
                    self._stage.pop_prompt(time.monotonic(), due=True)      # ni une réponse promise
                # "off" : dédup absorbe la boucle d'attente (ré-émis à chaque
                # itération de 0,2 s tant que la pause dure) -- un seul
                # message part réellement vers on_state par pause.
                self._set_state("off")
                enabled.wait(timeout=0.2)
                continue
            self.run_once()
