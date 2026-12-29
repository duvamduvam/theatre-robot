"""« Suis-moi » dit ou tapé (docs/spec-suiveur-sim.md §3 ter, T230). SIMULATION SEULEMENT.

QUOI : ordre_de_suivi(texte) reconnaît l'ordre par des mots, avant le LLM, comme l'arrêt d'urgence
       (même normalisation, didier_vision.ai.emergency) ; Suivi le publie, exactement comme le bouton
       de la page scène : `route` « off » et `follow` « on », ou `follow` « off ».
POURQUOI une règle stricte : l'ordre met des roues en mouvement. L'énoncé ne contient QUE l'ordre et
       des mots de remplissage ; une question, une négation ou un autre mot = pas d'ordre, la phrase
       va au LLM. Entre partir et s'arrêter, un doute = pas de départ.
UN ORDRE DONNÉ AVANT UN STOP NE PART JAMAIS APRÈS LUI (règle 4) : un texte tapé attend la fin de la
       réplique, une parole attend sa transcription. Suivi compare l'heure de l'ordre à celle du dernier
       STOP vu. Toutes les heures sont celles de time.monotonic() dans CE processus (réception du texte,
       début de la phrase, réception du STOP) : jamais l'horloge d'un message.
       Un STOP peut aussi toucher person_follower juste AVANT notre « on » et nous arriver juste APRÈS :
       il ne couperait rien. Le premier STOP vu après un départ est donc suivi d'un `follow` « off »,
       sur le même publisher que le « on », donc lu après lui.
Module PUR (aucun rclpy) : testé en CI sans ROS (test_suivi.py).
"""
from __future__ import annotations

import logging
import re
import threading
from typing import Callable, Optional

from didier_vision.ai.emergency import _words, is_emergency_stop
from theatre_contrats import console, stringtime, topics
from theatre_contrats.chat_move import CHAT_MOVE_STOP, lire_chat_move

logger = logging.getLogger(__name__)

ON = "on"
OFF = "off"

# Mots normalisés (minuscules, sans accents, tirets et apostrophes = espaces). Jamais un mot porteur
# de sens, ni « non » ni « attends » autour d'un départ.
_REMPLISSAGE = (r"didier|allez|alors|bon|ok|oui|maintenant|eh|he|hey|oh|ho|ah|euh|stp|svp"
                r"|s il (?:te|vous) plait")
_PARS = r"suis moi|suivez moi|tu me suis"
_ARRETE = r"(?:ne )?me (?:suis|suivez) (?:plus|pas)|arr?ete[sz]? de me suivre"


def _seulement(ordre: str, autour: str) -> "re.Pattern":
    """L'ordre au moins une fois, et rien d'autre que lui et les mots `autour`."""
    return re.compile(rf"(?:(?:{autour}) )*(?:{ordre}) (?:(?:{ordre}|{autour}) )*")


_RE_PARS = _seulement(_PARS, _REMPLISSAGE)
_RE_ARRETE = _seulement(_ARRETE, _REMPLISSAGE + r"|non|stop|arr?ete[sz]?")

# Direction de la réplique qui accompagne un départ (règle 6) : le suiveur peut encore refuser.
DIRECTION = ("on vient de te demander de suivre. Ton corps s'en occupe, tu n'as rien à lancer. Réponds d'une "
             "phrase courte, sans affirmer que tu avances déjà.")

# Les topics où passe un STOP qui annule un ordre pas encore parti : ceux que person_follower écoute.
TOPICS_STOP = (topics.REHEARSAL_CHAT_MOVE, topics.JEU_CONSOLE, topics.REHEARSAL_CMD, topics.FOLLOW)


def ordre_de_suivi(texte: Optional[str]) -> Optional[str]:
    """ON (« suis-moi »), OFF (« ne me suis plus »), ou None. Jamais d'exception."""
    texte = texte or ""
    if "?" in texte:
        return None
    mots = "".join(mot + " " for mot in _words(texte))
    if _RE_PARS.fullmatch(mots):
        return ON
    return OFF if _RE_ARRETE.fullmatch(mots) else None


def est_un_stop(topic: str, brut: str) -> bool:
    """Ce message de l'un des TOPICS_STOP arrête-t-il le suivi ? Lu comme person_follower le lit."""
    if topic == topics.REHEARSAL_CMD:
        return brut.strip().strip('"') in ("stop", "abort")
    valeur = stringtime.decode_or_raw(brut.strip(), topic)
    if topic == topics.REHEARSAL_CHAT_MOVE:
        return lire_chat_move(valeur)[0] == CHAT_MOVE_STOP      # quelle qu'en soit l'origine
    if topic == topics.JEU_CONSOLE:
        return isinstance(valeur, dict) and valeur.get("cmd") == console.STOP
    return valeur in (OFF, False, 0, "0")


class Suivi:
    """L'ordre et les STOP, vus de deux threads (conversation et rclpy). `publier(topic, valeur)`."""

    def __init__(self, publier: Callable[[str, str], None]):
        self._publier = publier
        # Tient « comparer puis publier » d'un bloc : un STOP noté entre les deux serait perdu.
        self._lock = threading.Lock()
        self._stop_a = float("-inf")
        self._parti = False     # un « on » est parti d'ici, aucun STOP vu depuis

    def stop_vu(self, now_s: float) -> None:
        """Un STOP, d'où qu'il vienne : tout ordre donné jusqu'ici est annulé."""
        with self._lock:
            self._stop_a = max(self._stop_a, now_s)
            if self._parti:
                self._parti = False
                self._envoyer(topics.FOLLOW, OFF)

    def texte_recu(self, texte: str, now_s: float) -> None:
        """Un texte tapé entre en file : s'il arrête, il compte dès maintenant, sinon un « suis-moi »
        tapé avant lui partirait encore, le temps qu'il soit servi."""
        if is_emergency_stop(texte) or ordre_de_suivi(texte) == OFF:
            self.stop_vu(now_s)

    def arreter(self, texte: str, now_s: float) -> None:
        """Énoncé compris : « ne me suis plus » coupe tout suivi, celui du bouton compris."""
        if ordre_de_suivi(texte) == OFF:
            self.stop_vu(now_s)
            self._envoyer(topics.FOLLOW, OFF)

    def partir(self, texte: str, donne_a: Optional[float]) -> bool:
        """Énoncé compris, donné à l'heure `donne_a` (None = inconnue) : True si « suis-moi » est parti."""
        if donne_a is None or ordre_de_suivi(texte) != ON:
            return False
        with self._lock:
            if self._stop_a >= donne_a:
                logger.warning("« Suis-moi » annulé, un STOP est arrivé depuis : %r", texte)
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
