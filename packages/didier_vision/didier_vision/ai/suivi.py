"""« Suis-moi » dit ou tapé (docs/spec-suiveur-sim.md §3 ter, T230). SIMULATION SEULEMENT.

QUOI : ordre_de_suivi(texte) reconnaît l'ordre par des mots, avant le LLM, comme l'arrêt d'urgence
       (même normalisation, didier_vision.ai.emergency) ; Suivi le publie, exactement comme le bouton
       de la page scène : `route` « off » et `follow` « on », ou `follow` « off ».
POURQUOI strict pour partir, large pour s'arrêter (règle 7) : l'ordre met des roues en mouvement.
       Départ : l'énoncé ne contient QUE l'ordre et des mots de remplissage ; une question ou un autre
       mot = pas d'ordre, la phrase va au LLM. Arrêt : l'énoncé le CONTIENT, quels que soient les autres
       mots, question comprise ; couper à tort ne coûte rien.
UN ORDRE DONNÉ AVANT UN STOP NE PART JAMAIS APRÈS LUI (règle 4) : un texte tapé attend la fin de la
       réplique, une parole attend sa transcription. Suivi compare l'heure de l'ordre à celle du dernier
       STOP vu. Toutes les heures sont dans l'horloge time.monotonic() de CE processus : début de la phrase
       dite, ARRIVÉE d'un message (heure_d_arrivee, T191), pas l'exécution de son rappel.
       Un STOP peut aussi toucher person_follower juste AVANT notre « on » et nous arriver juste APRÈS :
       il ne couperait rien. Le premier STOP vu après un départ est donc suivi d'un `follow` « off »,
       sur le même publisher que le « on », donc lu après lui.
       Annulent aussi un ordre en attente : ORDRE_MAX_S, la pause du chat, `route` « on » (David a choisi la
       route), et le corps sûr pas armé, lu comme person_follower le lit (jamais reçu = pas armé ; une zone
       d'arrêt reste armée). Cette dernière sans `follow` « off » : person_follower la voit lui-même.
Module PUR (aucun rclpy) : testé en CI sans ROS (test_suivi.py).
"""
from __future__ import annotations

import logging
import re
import threading
import time
from typing import Callable, Optional

from didier_vision.ai.emergency import _words, is_emergency_stop
from theatre_contrats import console, stringtime, topics
from theatre_contrats.chat_move import CHAT_MOVE_STOP, dates, lire_chat_move
from theatre_contrats.corps_etat import lire_corps_sur

logger = logging.getLogger(__name__)

ON = "on"
OFF = "off"

# Au-delà, un ordre pas encore parti est oublié (règle 10) : la scène a changé.
ORDRE_MAX_S = 30.0

# Mots normalisés (minuscules, sans accents, tirets et apostrophes = espaces). Jamais un mot porteur
# de sens, ni « non » ni « attends » autour d'un départ.
_REMPLISSAGE = (r"didier|allez|alors|bon|ok|oui|maintenant|eh|he|hey|oh|ho|ah|euh|stp|svp"
                r"|s il (?:te|vous) plait")
# Pas « tu me suis » : à l'oral, rien ne le distingue de la question. « T'as qu'à me suivre » (T292) n'en est
# jamais une ; sa négation (« t'as pas qu'à… ») et « il a qu'à… » ne passent pas.
_PARS = r"suis moi|suivez moi|(?:t|tu|tu n) as qu a me suivre|vous (?:n )?avez qu a me suivre"
# L'ordre au moins une fois, et rien d'autre que lui et le remplissage.
_RE_PARS = re.compile(rf"(?:(?:{_REMPLISSAGE}) )*(?:{_PARS}) (?:(?:{_PARS}|{_REMPLISSAGE}) )*")
# N'importe où dans l'énoncé : une négation de suivre (« suit » : faute courante du STT), ou un verbe d'arrêt
# puis « me suivre ». « Je ne me suis pas trompé » n'est pas « suivre ».
_SUIS = r"\b(?:me|nous) (?:suis|suit|suive|suivez) (?:(?:surtout|vraiment|donc|absolument) )?"
_RE_ARRETE = re.compile(_SUIS + r"plus\b"
                        r"|(?<!\bje )(?<!\bje ne )" + _SUIS + r"pas\b"
                        r"|\b(?:plus|pas) (?:me|nous) suivre\b"
                        r"|\b(?:arr?ete|cesse)[srz]? .*\b(?:me|nous) suivre\b")

# Direction de la réplique (règle 6). Le tableau de situation et ses répliques d'avant disent encore « route
# coupée » : sans la dernière phrase, il répond « je suis bloqué, David doit me lancer » en roulant (sim, 29/12).
DIRECTION = ("on vient de te demander de suivre. Ton corps s'en occupe, tu n'as rien à lancer. Accepte d'une "
             "phrase courte, sans parler de tes roues ni affirmer que tu avances déjà. Rien ne te bloque et personne "
             "n'a de départ à te donner : ne dis pas le contraire, même si tu l'as dit avant.")
DIRECTION_ARRET = ("on vient de te demander de ne plus suivre, et c'est fait : tu ne suis plus personne. Réponds "
                   "d'une phrase courte qui l'accepte, sans dire que tu suis encore ni que tu es bloqué.")

# L'ordre reconnu n'est pas parti (STOP depuis, trop vieux, corps pas armé) : `dire` seul aussi, sinon le modèle
# pourrait le faire repartir par un geste après le STOP.
DIRECTION_ANNULE = ("on t'avait demandé de suivre, mais l'ordre n'est pas parti : tu restes où tu es. Dis en une "
                    "phrase courte que tu ne suis pas et qu'il faut te le redire.")

# Les topics où passe un message qui annule un ordre pas encore parti : les STOP que person_follower écoute,
# et `route` (seul « on » annule : notre propre « off » y repasse).
TOPICS_STOP = (topics.REHEARSAL_CHAT_MOVE, topics.JEU_CONSOLE, topics.REHEARSAL_CMD, topics.FOLLOW, topics.ROUTE)


def ordre_de_suivi(texte: Optional[str]) -> Optional[str]:
    """ON (« suis-moi »), OFF (« ne me suis plus »), ou None. Les deux dans la phrase = OFF. Jamais d'exception."""
    texte = texte or ""
    mots = "".join(mot + " " for mot in _words(texte))
    if _RE_ARRETE.search(mots):
        return OFF
    return ON if not any(q in texte for q in "?？؟") and _RE_PARS.fullmatch(mots) else None


def heure_d_arrivee(info) -> Optional[float]:
    """Arrivée d'un message (`info` du rappel rclpy) dans l'horloge time.monotonic(), None si illisible ou
    dans le futur (l'horloge du PC a sauté)."""
    arrive = dates(info).arrive
    age = None if arrive is None else time.time() - arrive
    return None if age is None or age < 0 else time.monotonic() - age


def est_un_stop(topic: str, brut: str) -> bool:
    """Ce message de l'un des TOPICS_STOP annule-t-il « suis-moi » ? Lu comme person_follower (et
    route_driver pour `route`) le lit."""
    if topic == topics.REHEARSAL_CMD:
        return brut.strip().strip('"') in ("stop", "abort")
    valeur = stringtime.decode_or_raw(brut.strip(), topic)
    if topic == topics.REHEARSAL_CHAT_MOVE:
        return lire_chat_move(valeur)[0] == CHAT_MOVE_STOP      # quelle qu'en soit l'origine
    if topic == topics.JEU_CONSOLE:
        return isinstance(valeur, dict) and valeur.get("cmd") == console.STOP
    if topic == topics.ROUTE:
        return valeur in (ON, True, 1, "1")
    return valeur in (OFF, False, 0, "0")


class Suivi:
    """L'ordre et les STOP, vus de deux threads (conversation et rclpy). `publier(topic, valeur)`."""

    def __init__(self, publier: Callable[[str, str], None]):
        self._publier = publier
        # Tient « comparer puis publier » d'un bloc : un STOP noté entre les deux serait perdu.
        self._lock = threading.Lock()
        self._stop_a = float("-inf")
        self._corps_arme = False    # corps_sur/etat dit ARME ; faux tant qu'il n'a rien dit
        self._parti = False     # un « on » est parti d'ici, aucun STOP vu depuis

    def stop_vu(self, now_s: float) -> None:
        """Un STOP, d'où qu'il vienne : tout ordre donné jusqu'ici est annulé."""
        with self._lock:
            self._stop_a = max(self._stop_a, now_s)
            if self._parti:
                self._parti = False
                self._envoyer(topics.FOLLOW, OFF)

    def annuler(self, now_s: float) -> None:
        """Oublie l'ordre en attente, sans toucher à un suivi déjà parti (pause du chat)."""
        with self._lock:
            self._stop_a = max(self._stop_a, now_s)

    def corps_recu(self, brut: str, now_s: float) -> None:
        """`corps_sur/etat`. Un ordre donné pendant qu'il n'était pas armé ne part pas au réarmement."""
        corps = lire_corps_sur(stringtime.decode_or_raw(brut, topics.CORPS_SUR_ETAT))
        arme = corps is not None and not corps.verrouille
        if not (arme and self._corps_arme):
            self.annuler(now_s)
        self._corps_arme = arme

    def texte_recu(self, texte: str, now_s: float) -> None:
        """Un texte tapé entre en file : s'il arrête, il compte dès maintenant, sinon un « suis-moi »
        tapé avant lui partirait encore, le temps qu'il soit servi. « Ne me suis plus » part ici (T231)."""
        if not self.arreter(texte, now_s) and is_emergency_stop(texte):
            self.stop_vu(now_s)

    def arreter(self, texte: Optional[str], now_s: float) -> bool:
        """Énoncé entendu ou reçu : « ne me suis plus » coupe tout suivi, celui du bouton compris. True si c'en est un."""
        if ordre_de_suivi(texte) != OFF:
            return False
        with self._lock:
            self._stop_a = max(self._stop_a, now_s)
            self._parti = False
            self._envoyer(topics.FOLLOW, OFF)
        return True

    def partir(self, texte: str, donne_a: Optional[float], now_s: float) -> bool:
        """Énoncé compris, donné à l'heure `donne_a` (None = inconnue) : True si « suis-moi » est parti."""
        if donne_a is None or ordre_de_suivi(texte) != ON:
            return False
        with self._lock:
            refus = ("un STOP, une pause ou « route on » est arrivé depuis" if self._stop_a >= donne_a
                     else "ordre trop vieux" if now_s - donne_a > ORDRE_MAX_S
                     else None if self._corps_arme else "le corps sûr n'est pas armé (ou son état est inconnu)")
            if refus is not None:
                logger.warning("« Suis-moi » annulé, %s : %r", refus, texte)
                return False
            self._parti = True      # même si l'envoi échoue à moitié : le prochain STOP coupera
            return self._envoyer(topics.ROUTE, OFF) and self._envoyer(topics.FOLLOW, ON)

    def _envoyer(self, topic: str, valeur: str) -> bool:
        """Publication en échec = ordre perdu, jamais le tour ni le nœud (comme on_move)."""
        try:
            self._publier(topic, valeur)
            return True
        except Exception:
            logger.exception("Suivi : %s %s perdu.", topic, valeur)
            return False
