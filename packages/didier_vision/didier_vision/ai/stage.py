"""Régie du chat — état PUR partagé entre les topics de régie et le moteur de
conversation (lot R3 « Chantiers », 2026-10-14).

QUOI : StageState porte les trois choses qu'une régie peut imposer à la
       conversation SANS passer par le micro (spec fermée :
       dadou_robot_ros/docs/etude-repetition-simulee.md §13.4 point 3 et §13.6) :
       - la file des textes TAPÉS (topic `chat_text`, clavier de la régie) :
         « entendus » sans micro ni STT ;
       - la CONSIGNE de jeu courante (topic `chat_instruction`), injectée
         comme second message system à chaque tour (cf. llm_stream) ;
       - la PANNE de conversation courante (topic `rehearsal/chat_fault`,
         publié par le régisseur de la répétition simulée) : delay, garble,
         deaf, mute, phantom.
       Plus les décodeurs JSON de ces trois topics et l'encodage du
       transcript, pour que chat_node reste un node FIN (I/O seulement).
       Depuis le 2026-10-23 (metteur en scène intérieur, lot P,
       dadou_robot_ros/docs/spec-metteur-en-scene.md) : le TABLEAU DE
       SITUATION (topic chat_situation, relu à chaque tour, périmé en
       SITUATION_TTL_S) et la DIRECTION du tour spontané (topic chat_prompt,
       cf. push_prompt, périmée en PROMPT_TTL_S) — même verrou, mêmes
       bornes tenues côté consommateur. Depuis le 2026-10-31 (lot M1 « Aller
       voir ») : le décodeur du vocabulaire d'objets (`rehearsal/objects`),
       sans état ici — la liste formatée vit dans StreamingBrain. Depuis le lot O1
       (18/11) : plus de décodeur d'objets ici, le tableau des objets (scene/objets) se
       décode par theatre_contrats.objets.
POURQUOI un module PUR (aucun rclpy) : même règle que _chat_wiring et
       arbitration — les bornes de sécurité de ce canal (plafond 60 s de la
       panne, péremption 120 s de la consigne, phantom ponctuel) doivent être
       testées en CI, sans ROS ni matériel (cf. test/unit/test_stage.py).
POURQUOI un threading.Lock (et pas l'argument « affectation atomique sous le
       GIL » de chat_node._animation_state) : ÉCRIT par le thread rclpy.spin
       (callbacks des trois topics) et LU par le thread de conversation
       (ConversationEngine.run_forever) — mais ici les lectures MODIFIENT
       (pop de la file, retombée sur "pass" à l'échéance) et l'état tient en
       plusieurs champs liés (op + params + échéance) : une lecture déchirée
       pourrait appliquer les params d'une panne à l'op d'une autre.
POURQUOI les bornes sont tenues ICI, côté consommateur, en plus du
       régisseur : ce canal n'a pas de chien de garde (c'est du texte, pas des
       roues, cf. §13.4) — si le régisseur meurt en pleine panne, son "pass"
       de fin n'arrive jamais. Le plafond local (FAULT_MAX_S) et la
       péremption de la consigne (INSTRUCTION_TTL_S) font retomber l'état
       SEULS, comme le deadman des roues.
"""
from __future__ import annotations

import json
import logging
import random
import threading
import time
from collections import deque
from typing import Optional, Sequence, Tuple

from theatre_contrats import corps_etat, impro
from theatre_contrats.objets import ARTICLES, normaliser_nom

from didier_vision.ai.emergency import is_emergency_stop
from didier_vision.ai.reflection_contract import SITUATION_TTL_S

logger = logging.getLogger(__name__)

# Péremption de la direction d'un tour SPONTANÉ (s, topic chat_prompt, lot
# P3 du metteur en scène intérieur) : la direction est servie quand l'écoute
# a duré au moins 3 s sans parole (SPONTANEOUS_MIN_SILENCE_S, conversation) —
# au-delà de 8 s d'attente (Didier parlait, quelqu'un parlait, chat OFF), la
# scène a bougé : une vieille direction ferait relancer Didier à contretemps.
# Elle se périme, la réflexion en proposera une neuve. La réponse promise, elle, attend la fin de ce qui la
# retient (pop_prompt).
PROMPT_TTL_S = 8.0

# Péremption d'un DÉMENTI (s, topic chat_dementi, lot S4-g, spec §3), comptée depuis la FIN de la
# réplique démentie (début de l'écoute qui suit, StageState.pop_dementi) : un rattrapage tardif n'a plus de sens, la scène a bougé. Périmé, il n'est pas dit ;
# la ligne démentie reste marquée pour le metteur en scène (côté réflexion).
DEMENTI_TTL_S = 6.0

# Péremption LOCALE de la consigne (s) : la consigne la plus longue du régisseur
# dure 120 s (FAULT_MAX_DURATION_S["instruction"], §13.4 ; la `lubie` du scénario,
# même borne, est supprimée en L5-3b) — au-delà, une consigne
# encore posée signifie que le "" de levée s'est perdu (régisseur mort) : elle
# tombe seule, Didier ne reste pas coincé dans un délire pour toute la séance.
INSTRUCTION_TTL_S = 120.0

# Plafond LOCAL d'une panne de conversation (s), quel que soit `until_ms` reçu
# (None, absurde ou trop grand) : même borne que FAULT_MAX_DURATION_S["chat"]
# côté régisseur — tenue des DEUX côtés (§13.4 point 3).
FAULT_MAX_S = 60.0

# Opérations de panne reconnues (contrat JSON gravé dans les tests des deux
# dépôts, mêmes chaînes que le régisseur) — liste FERMÉE.
FAULT_OPS = ("pass", "delay", "garble", "deaf", "mute", "phantom")

# Rôles du transcript (topic `chat_transcript`, §13.6) : "david" = ce que
# Didier a COMPRIS (après garble), "didier" = chaque phrase qu'il dit.
ROLE_DAVID = "david"
ROLE_DIDIER = "didier"

# Contresens d'un whisper `tiny` sur du bruit de rue (panne `garble`, bug n°17
# du catalogue §13.5) — brouillons d'atelier, à valider par David. Deux
# familles, toutes deux VÉCUES avec whisper : les hallucinations de génériques
# (le modèle a appris sur des vidéos sous-titrées et les ressort sur du
# silence ou du bruit) et les contresens de phrase courte. Crédibles d'abord :
# Didier doit pouvoir y répondre sérieusement, c'est de là que vient le drôle.
GARBLE_TEXTS = (
    "Il parle d'Astérix ?",
    "Sous-titres réalisés par la communauté d'Amara.org",
    "Merci d'avoir regardé cette vidéo !",
    "N'oubliez pas de vous abonner à la chaîne.",
    "C'est combien le kilo de boulons ?",
    "Tu as vu ma tante Ginette ?",
    "Le chien a mangé la télécommande.",
    "Il paraît qu'il pleut des grenouilles à Rezé.",
)


def garble_text(rng: random.Random, texts: Optional[Sequence[str]] = None) -> str:
    """Tire un contresens : dans `texts` (params.texts de la panne) s'il est
    fourni, sinon dans la liste gravée GARBLE_TEXTS. `rng` INJECTÉ (jamais le
    module random global) : déterministe en test avec une graine, et la
    répétition reste rejouable si un jour la graine du régisseur est relayée."""
    return rng.choice(list(texts) if texts else GARBLE_TEXTS)


def fault_duration_s(until_ms) -> float:
    """Durée (s) d'une panne à partir du champ `until_ms` du contrat. C'est
    une DURÉE relative à la réception (même convention que les ordres relais
    du régisseur, didier_rehearsal/contracts.py : `"until_ms": durée` — les
    horloges du Pi vision et du conteneur sim ne sont pas partagées, un
    instant absolu n'aurait pas de sens). None, booléen, non-nombre, NaN,
    ≤ 0 ou au-delà du plafond = LE PLAFOND : une valeur absurde ne doit
    jamais produire une panne plus longue que FAULT_MAX_S."""
    if (isinstance(until_ms, bool) or not isinstance(until_ms, (int, float))
            or not 0 < until_ms <= FAULT_MAX_S * 1000):
        return FAULT_MAX_S
    return until_ms / 1000.0


def _validate_fault_params(op: str, params) -> dict:
    """Params NORMALISÉS de la panne `op` (seules les clés connues sont
    gardées), ou ValueError avec un message précis — appelée AVANT tout effet
    sur l'état (même règle que FaultRelay.set_op côté robot : un ordre refusé
    ne change pas le régime en cours)."""
    if op not in FAULT_OPS:
        raise ValueError(f"panne chat : op inconnue {op!r} — attendues : {list(FAULT_OPS)}")
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise ValueError(f"panne chat {op} : params doit être un objet, reçu {params!r}")
    if op == "delay":
        delay_ms = params.get("delay_ms")
        # Borne haute = le plafond de la panne : le sommeil est fait par le
        # thread de conversation (time.sleep, non interruptible) — un
        # delay_ms absurde le gèlerait bien au-delà de la vie de la panne.
        if (isinstance(delay_ms, bool) or not isinstance(delay_ms, (int, float))
                or not 1 <= delay_ms <= FAULT_MAX_S * 1000):
            raise ValueError(
                f"panne chat delay : delay_ms doit être un entier dans "
                f"[1, {int(FAULT_MAX_S * 1000)}], reçu {delay_ms!r}")
        return {"delay_ms": int(delay_ms)}
    if op == "garble":
        texts = params.get("texts")
        if texts is None:
            return {}
        if (not isinstance(texts, list) or not texts
                or not all(isinstance(t, str) and t.strip() for t in texts)):
            raise ValueError(
                f"panne chat garble : texts doit être une liste NON VIDE de "
                f"chaînes non vides, reçu {texts!r}")
        return {"texts": [t.strip() for t in texts]}
    if op == "phantom":
        text = params.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                f"panne chat phantom : text doit être une chaîne non vide, reçu {text!r}")
        return {"text": text.strip()}
    # pass/deaf/mute : aucun paramètre (ceux reçus sont ignorés).
    return {}


class StageState:
    """État de régie du chat, protégé par un verrou (cf. docstring de module).
    Toutes les méthodes datées prennent `now_s` en argument (horloge
    MONOTONE de l'appelant, time.monotonic() en prod) : aucune lecture
    d'horloge ici, les bornes se testent à la seconde près."""

    def __init__(self, rng: Optional[random.Random] = None, impro_suivie: bool = False):
        """`impro_suivie` (chat_node) : STOP IMPRO s'applique, éteinte tant qu'aucun « on » n'est reçu.
        False : un moteur sans sélecteur (tests, outils), rien n'est retenu."""
        self._lock = threading.Lock()
        # File NON bornée : elle n'est remplie que par un humain au clavier
        # (et par phantom, ponctuel) — un tour la vide d'un texte à la fois.
        self._texts: deque = deque()        # (texte, heure de réception ou None, traité à la réception ?)
        # Heure de réception du dernier texte rendu par pop_text (None = inconnue, un fantôme) : lue par
        # le seul thread de conversation, qui dépile (« suis-moi », didier_vision.ai.suivi).
        self.texte_recu_a: Optional[float] = None
        # Son arrêt (« stop », « ne me suis plus ») est parti à la réception : ne pas le réémettre (T231).
        self.texte_traite = False
        self._arrets = 0        # « stop » tapés, partis, et pas encore servis
        self._instruction: Optional[str] = None
        self._instruction_deadline_s = 0.0
        self._fault_op = "pass"
        self._fault_params: dict = {}
        self._fault_deadline_s: Optional[float] = None
        # Tableau de situation (topic chat_situation) : texte + heure de
        # RÉCEPTION (horloge locale — l'horodatage du payload vient d'une
        # autre machine, cf. reflection_contract).
        self._situation: Optional[str] = None
        self._situation_at_s = 0.0
        # Lot S2b : phrase de `corps/etat` (ce que le corps fait VRAIMENT), avec son heure
        # de réception — périmée, elle n'est pas donnée au LLM (jamais un état figé).
        self._corps_phrase: Optional[str] = None
        self._corps_at_s = 0.0
        # Tour spontané (topic chat_prompt), cf. push_prompt : {réponse due ? : (direction, heure)}.
        self._prompts: dict = {}
        # STOP IMPRO : heure du dernier « on » du sélecteur (None = éteinte), si on la suit.
        self._impro_suivie = impro_suivie
        self._impro_on_s: Optional[float] = None
        # Consigne d'un bug joué (même topic, champ `bug`) : son emplacement à elle, (consigne, bug, due, heure).
        self._consigne_bug: Optional[Tuple[str, str, bool, float]] = None
        # Démenti de la dernière réplique (topic chat_dementi, lot S4-g) : UN seul emplacement,
        # (dit, fait, heure de la réplique) ; et l'heure de la dernière parole de David.
        self._dementi: Optional[Tuple[str, str, float]] = None
        self._david_a_parle_s: Optional[float] = None
        # T165 : marche du corps (corps_etat.MARCHES) et heure de son dernier changement.
        self._marche: Optional[str] = None
        self._marche_change_s: Optional[float] = None
        # Tirage des contresens (garble) : utilisé par le SEUL thread de
        # conversation, d'où l'absence de verrou dessus.
        self.rng = rng if rng is not None else random.Random()

    # --- Textes tapés (topic chat_text, et phantom) -----------------------

    def arret_recu(self) -> None:
        """Un « stop » tapé arrive : AVANT de l'émettre, et avant son push_text(traite=True)."""
        with self._lock:
            self._arrets += 1

    def arret_en_attente(self) -> bool:
        """Un « stop » tapé est parti et n'est pas encore servi : ce que le LLM décide répond à un texte
        d'avant lui, rien ne doit partir."""
        with self._lock:
            return self._arrets > 0

    def push_text(self, text: str, recu_a: Optional[float] = None, traite: bool = False) -> None:
        """Enfile un texte « entendu » sans micro. Vide (après strip) =
        ValueError : un Entrée sans texte sur la console ne doit pas coûter un
        appel LLM ni faire répondre Didier au silence."""
        text = (text or "").strip()
        if not text:
            raise ValueError("texte tapé vide ignoré")
        with self._lock:
            self._texts.append((text, recu_a, traite))

    def pop_text(self) -> Optional[str]:
        """Le plus ancien texte en attente, ou None."""
        with self._lock:
            if not self._texts:
                return None
            text, self.texte_recu_a, self.texte_traite = self._texts.popleft()
            if self.texte_traite and is_emergency_stop(text):
                self._arrets -= 1
            return text

    def has_text(self) -> bool:
        """Sondage SANS consommer (attente « micro mort » du moteur, cf.
        ConversationEngine._wait_dead_mic_backoff)."""
        with self._lock:
            return bool(self._texts)

    # --- Consigne de jeu (topic chat_instruction) --------------------------

    def set_instruction(self, text: str, now_s: float) -> None:
        """Pose la consigne courante (péremption à now_s + INSTRUCTION_TTL_S),
        ou la LÈVE si `text` est vide (le "" de fin de lubie du régisseur)."""
        text = (text or "").strip()
        with self._lock:
            if text:
                self._instruction = text
                self._instruction_deadline_s = now_s + INSTRUCTION_TTL_S
            else:
                self._instruction = None

    def instruction(self, now_s: float) -> Optional[str]:
        """Consigne en vigueur, ou None (jamais posée, levée, ou PÉRIMÉE —
        auquel cas elle est oubliée pour de bon)."""
        with self._lock:
            if self._instruction is not None and now_s >= self._instruction_deadline_s:
                self._instruction = None
            return self._instruction

    # --- Tableau de situation (topic chat_situation, metteur en scène) -----

    def set_situation(self, text: str, now_s: float) -> None:
        """Range le dernier tableau reçu. Vide = tableau vide (la réflexion
        n'a rien à dire) : la parole retire le bloc du prompt."""
        text = (text or "").strip()
        with self._lock:
            self._situation = text or None
            self._situation_at_s = now_s

    def situation(self, now_s: float) -> Optional[str]:
        """Tableau en vigueur, ou None (vide, jamais reçu, ou reçu il y a plus
        de SITUATION_TTL_S). La réflexion republie toutes les secondes : un
        tableau qui vieillit signifie qu'elle est morte — Didier parle alors
        sans, jamais avec une vision du monde figée (une personne partie
        depuis 30 s dont il parlerait encore)."""
        with self._lock:
            if self._situation is None or now_s - self._situation_at_s > SITUATION_TTL_S:
                return None
            return self._situation

    # --- État du corps (topic corps/etat, lot S2) --------------------------

    def set_corps_phrase(self, phrase: Optional[str], now_s: float, marche: Optional[str] = None) -> None:
        """Range la phrase de `corps/etat` (theatre_contrats.corps_etat), écrite par le
        sélecteur. Vide = rien à dire du corps. `marche` : l'heure où elle CHANGE périme les démentis
        (pop_dementi)."""
        phrase = (phrase or "").strip()
        with self._lock:
            if marche != self._marche:
                if self._marche is not None:
                    self._marche_change_s = now_s
                self._marche = marche
            self._corps_phrase = phrase or None
            self._corps_at_s = now_s

    def corps_phrase(self, now_s: Optional[float] = None) -> Optional[str]:
        """Phrase du corps en vigueur, ou None (vide, jamais reçue, ou périmée depuis plus de
        corps_etat.PEREMPTION_S). Le sélecteur republie au plus tard toutes les 2 s : une
        phrase qui vieillit veut dire que la source est muette — la bouche parle alors sans
        état plutôt qu'avec un état faux (même règle que le tableau de situation)."""
        if now_s is None:
            now_s = time.monotonic()
        with self._lock:
            if self._corps_phrase is None or now_s - self._corps_at_s > corps_etat.PEREMPTION_S:
                return None
            return self._corps_phrase

    # --- Tour spontané (topic chat_prompt, metteur en scène) ---------------

    def push_prompt(self, direction: str, now_s: float, due: bool = False) -> bool:
        """Pose la direction du prochain tour spontané : la plus récente
        REMPLACE l'ancienne (une vieille direction n'a plus de valeur, et deux
        tours spontanés d'affilée n'ont pas de sens) — sauf la réponse DUE
        (promise à quelqu'un), qu'une initiative n'écrase pas. Impro éteinte, une initiative
        est jetée : False. Vide = ValueError (même règle que push_text)."""
        direction = (direction or "").strip()
        if not direction:
            raise ValueError("direction de tour spontané vide ignorée")
        with self._lock:
            if not due and self._eteinte(now_s):
                return False
            if due:
                # Une promesse n'en efface pas une autre (T247) : les deux se disent dans le même tour.
                attendue = self._prompts.get(True)
                self._prompts.clear()
                if attendue is not None and attendue[0] != direction:
                    direction = f"{attendue[0]} {direction}"
            self._prompts[due] = (direction, now_s)
            return True

    def pop_prompt(self, now_s: float, due: bool = False, libre_depuis_s: float = 0.0) -> Optional[str]:
        """Consomme l'initiative (ou la réponse `due`) en attente, ou None (vide, plus vieille
        que PROMPT_TTL_S, ou initiative et impro éteinte — auquel cas elle est jetée pour de bon).
        La réponse `due` est promise : son âge ne compte que depuis `libre_depuis_s`, quand rien (Didier
        qui parle, une séquence) ne l'empêchait plus d'être dite."""
        with self._lock:
            direction, t = self._prompts.pop(due, (None, now_s))
            if due:
                t = max(t, libre_depuis_s)
                if now_s - t > PROMPT_TTL_S:
                    logger.info("Réponse promise jetée, trop vieille (%.0f s) : %r", now_s - t, direction)
            if now_s - t > PROMPT_TTL_S or (not due and self._eteinte(now_s)):
                return None
            return direction

    # --- STOP IMPRO (topic jeu/impro_state, theatre_contrats.impro) ---------

    def set_impro(self, allumee: bool, now_s: float) -> None:
        """L'état que le sélecteur vient de dire. Éteinte : l'initiative en attente est jetée ; la réponse due
        et la consigne d'un bug (elle tombe avec lui ; la sienne, le moteur ne la dit pas) restent."""
        with self._lock:
            self._impro_on_s = now_s if allumee else None
            if not allumee:
                self._prompts.pop(False, None)

    def impro_eteinte(self, now_s: float) -> bool:
        with self._lock:
            return self._eteinte(now_s)

    def _eteinte(self, now_s: float) -> bool:
        """Verrou pris. Un « on » plus republié (sélecteur mort) vaut éteinte."""
        return self._impro_suivie and not impro.encore_allumee(self._impro_on_s, now_s)

    def clear_prompt(self) -> Optional[str]:
        """Vide l'emplacement du tour spontané, et rend la réponse promise qui attendait (T225) : la réplique
        à David la dira, au lieu qu'elle soit perdue. Appelé dès qu'un énoncé de
        David est servi (ConversationEngine._reply_with_stage). Revue
        adversariale du 23/10 (I7) : une direction calculée AVANT sa
        dernière réplique (« demande-lui son prénom ») était jouée APRÈS,
        à contretemps — David venait justement de le donner. La consigne d'un bug joué tombe de même."""
        with self._lock:
            promesse, _t = self._prompts.pop(True, (None, 0.0))
            self._prompts.clear()
            self._consigne_bug = None
            if promesse is not None:
                logger.info("Réponse promise rendue au tour de David : %r", promesse)
            return promesse

    # --- Consigne d'un bug joué (topic chat_prompt, champ `bug`, lot B5d) ---

    def push_consigne_bug(self, consigne: str, bug: str, now_s: float, due: bool = False) -> None:
        """Range la consigne du bug `bug`, à côté de la direction du metteur en scène : elle passe devant,
        et aucune direction arrivée entre-temps ne l'écrase. `due` : David l'a lancé, STOP IMPRO ne la coupe pas."""
        with self._lock:
            self._consigne_bug = (consigne, bug, due, now_s)

    def pop_consigne_bug(self, en_scene: Optional[str], now_s: float) -> Optional[Tuple[str, str, bool]]:
        """Consomme (consigne, bug, due) si la séquence `en_scene` est ce bug, sinon None. Un autre état la laisse
        en place : elle a pu croiser animation_state ; périmée comme une direction (PROMPT_TTL_S)."""
        with self._lock:
            if self._consigne_bug is None or self._consigne_bug[1] != en_scene:
                return None
            (consigne, bug, due, t), self._consigne_bug = self._consigne_bug, None
            return None if now_s - t > PROMPT_TTL_S else (consigne, bug, due)

    def sequence_en_scene(self, nom: Optional[str]) -> None:
        """animation_state vient de dire `nom` : la consigne d'un autre bug (coupé, fini) est retirée."""
        with self._lock:
            if self._consigne_bug is not None and self._consigne_bug[1] != nom:
                self._consigne_bug = None

    # --- Démenti (topic chat_dementi, lot S4-g) ----------------------------

    def push_dementi(self, dit: str, fait: str, replique_at_s: float) -> None:
        """Range le démenti de la réplique dite à `replique_at_s` (horloge monotone de l'appelant ;
        chat_node convertit l'âge porté par le payload). Le plus récent REMPLACE l'ancien : un seul
        rattrapage à la fois."""
        with self._lock:
            self._dementi = (dit, fait, replique_at_s)

    def pop_dementi(self, now_s: float, depuis_s: Optional[float] = None) -> Optional[Tuple[str, str]]:
        """Consomme le démenti en attente : (dit, fait), ou None s'il n'y en a pas, s'il est plus
        vieux que DEMENTI_TTL_S, si David a parlé depuis la réplique (sa parole passe avant), ou si le
        corps a changé de marche depuis (T165, séance du 25/12 : « il n'est pas reparti » servi à Didier
        qui roulait depuis 14 s) — auquel cas il est jeté pour de bon. L'âge se compte depuis la FIN de la réplique : le
        transcript est par phrase, la ligne démentie peut être la première d'une réplique longue ;
        `depuis_s` (début de l'écoute en cours, Didier a fini de parler) borne donc l'âge :
        max(heure de la ligne, depuis_s)."""
        with self._lock:
            dementi, self._dementi = self._dementi, None
            if dementi is None:
                return None
            dit, fait, replique_at_s = dementi
            debut_s = replique_at_s if depuis_s is None else max(replique_at_s, depuis_s)
            if now_s - debut_s > DEMENTI_TTL_S:
                return None
            if self._david_a_parle_s is not None and replique_at_s <= self._david_a_parle_s:
                return None
            if self._marche_change_s is not None and replique_at_s <= self._marche_change_s:
                return None
            return dit, fait

    def david_a_parle(self, now_s: float) -> None:
        """David vient de parler : tout démenti d'une réplique antérieure est abandonné — celui qui
        est rangé, et celui qui arrivera encore (la vérification prend ~1 s)."""
        with self._lock:
            self._david_a_parle_s = now_s
            self._dementi = None

    # --- Panne de conversation (topic rehearsal/chat_fault) ----------------

    def set_fault(self, op: str, params, until_ms, now_s: float) -> None:
        """Arme la panne `op` pour fault_duration_s(until_ms) (plafonnée à
        FAULT_MAX_S). Params validés AVANT tout effet (ValueError, état
        inchangé). "pass" désarme. `phantom` est PONCTUEL : son texte est
        enfilé comme un énoncé entendu et la panne en cours n'est PAS
        touchée — un fantôme est un événement, pas un régime (le régisseur
        publie de toute façon "pass" à la fin de chaque panne chat, et ses
        pannes chat ne se chevauchent pas : cible d'exclusion `chat`)."""
        params = _validate_fault_params(op, params)
        if op == "phantom":
            self.push_text(params["text"])
            return
        with self._lock:
            self._fault_op = op
            self._fault_params = params
            self._fault_deadline_s = None if op == "pass" else now_s + fault_duration_s(until_ms)

    def fault(self, now_s: float) -> Tuple[str, dict]:
        """(op, params) en vigueur ; retombe SEUL sur ("pass", {}) à
        l'échéance (régisseur mort = la panne ne reste pas armée). params
        est une COPIE : l'appelant ne touche jamais l'état sous verrou."""
        with self._lock:
            if self._fault_deadline_s is not None and now_s >= self._fault_deadline_s:
                self._fault_op = "pass"
                self._fault_params = {}
                self._fault_deadline_s = None
            return self._fault_op, dict(self._fault_params)


# --- Décodage des topics de régie (même esprit que
# _chat_wiring.decode_persona_command : jamais d'exception autre que
# ValueError, le node la transforme en warning) -----------------------------

def decode_text_payload(raw) -> str:
    """Payload de `chat_text` / `chat_instruction` -> texte rogné. JSON
    toléré comme brut : le régisseur et la console web publient
    json.dumps(texte) ; un `ros2 topic pub` de débogage envoie souvent du
    brut. Un JSON qui n'est PAS une chaîne (42, true, null…) est gardé tel
    que tapé : c'est un texte, pas une valeur. Peut renvoyer "" (= consigne
    levée pour chat_instruction ; refusé par push_text pour chat_text)."""
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        value = raw
    if not isinstance(value, str):
        value = raw
    return str(value if value is not None else "").strip()


def decode_fault_command(raw) -> Tuple[str, dict, object]:
    """Payload de `rehearsal/chat_fault` -> (op, params, until_ms).
    Contrat (§13.4 point 3) : objet JSON {"op", "params", "until_ms"} ; params
    absent/null = {} ; until_ms rendu TEL QUEL (None ou absurde = plafond,
    décidé par StageState.set_fault, qui valide aussi les params par op).
    ValueError avec un message précis sur tout le reste — PAS de forme brute
    ici : une panne sans structure n'a pas de sens, mieux vaut la refuser
    bruyamment que de deviner."""
    try:
        value = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"panne chat illisible (objet JSON attendu) : {raw!r}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"panne chat : objet JSON attendu, reçu {value!r}")
    op = value.get("op")
    if op not in FAULT_OPS:
        raise ValueError(f"panne chat : op inconnue {op!r} — attendues : {list(FAULT_OPS)}")
    params = value.get("params")
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise ValueError(f"panne chat {op} : params doit être un objet, reçu {params!r}")
    return op, params, value.get("until_ms")


# Clé de correspondance d'un nom d'objet : LA clé du dépôt depuis le lot O0 (18/11),
# theatre_contrats.objets.normaliser_nom — avant, une copie ici et une dans la régie,
# « gravées des deux côtés ». Alias gardés pour les appelants du chat.
OBJECT_ARTICLES = ARTICLES
normalize_object_name = normaliser_nom


def encode_transcript(role: str, text: str, t_ms: int, rattrapage: bool = False) -> str:
    """Payload StringTime du topic `chat_transcript` (§13.6) : JSON
    {"role", "text", "t_ms"}. ensure_ascii=False : le texte est lu par un
    humain (page « scène », journal) — des \\u00e9 partout le rendraient
    illisible au débrief sans rien apporter. `rattrapage` (lot S4-g) : la phrase est dite par un
    tour de rattrapage (le champ `"rattrapage": true` est ajouté, seulement alors) — le vérificateur de
    répliques ne la juge jamais, il n'y a donc pas de boucle."""
    ligne = {"role": role, "text": text, "t_ms": t_ms}
    if rattrapage:
        ligne["rattrapage"] = True
    return json.dumps(ligne, ensure_ascii=False)
