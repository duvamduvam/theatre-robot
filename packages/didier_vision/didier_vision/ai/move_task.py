"""Tâche en cours — « il fait ce qu'il annonce, jusqu'au bout » (lot M4, 01/11).

QUOI : MoveTask suit UNE tâche de mouvement ouverte par une demande HUMAINE
       (« fais le tour de la place », « va aux anneaux puis reviens ») : le
       nombre de gestes déjà faits, l'âge de la tâche, et si un geste est en
       vol (`awaiting`). Quand le geste FINIT (arrivé ou abandonné), `on_fin_geste`
       rend la DIRECTION de continuation et la range dans l'emplacement unique que
       le moteur de conversation sert pendant l'écoute (dadou_robot_ros/docs/
       spec-aller-voir.md §9).
FIN DU GESTE (lot S4-b, 09/12, étude S4 §4.2, T91) : la source est `corps/etat.geste`, écrite
       par le sélecteur (seul à apparier l'issue de la régie à SON ordre, et à savoir que le corps
       sûr était la cause), et non plus `route_goto_result` lu en direct. Appariée par ÉGALITÉ de
       `demande` (numérotée, T105). Avant S4-b, un abandon d'une raison hors CONTINUE_REASONS
       (annulé, corps sûr, raison inconnue) fermait la tâche EN SILENCE : la bouche ne savait pas
       que son geste « parti » n'avait pas fini (« me voilà au bon angle », séance du 06/12). Il
       est désormais DIT une fois (fin d'échec, tâche close), jamais deviné.
POURQUOI : chaque geste finit par un arrêt et Didier ne reprenait JAMAIS la
       main à ce moment — un tour spontané ne peut pas le remettre en
       mouvement (revue B1 du 23/10, cf. ConversationEngine._faire_geste).
       Décision de David (01/11) : assouplissement BORNÉ de B1 — seule une
       tâche ouverte par un humain enchaîne, et dans un budget fixe
       (TASK_MAX_STEPS gestes, TASK_MAX_S secondes).
POURQUOI un module PUR (aucun rclpy, horloge INJECTÉE par `now`) : les
       bornes (budget, défaut sûr des raisons) se testent en CI à la seconde
       près, sans ROS (cf. test/unit/test_move_task.py).
POURQUOI un verrou : `on_fin_geste` est appelé par le thread rclpy.spin
       (chat_node), `gesture_emitted`/`close`/`pop_continuation` par le
       thread de conversation, et `close("stop")` aussi par le thread STT de
       l'écoute garde. L'état tient en plusieurs champs liés (tâche, steps,
       awaiting, emplacement) : la continuation est rangée SOUS le même verrou
       que la fermeture — une tâche close ne peut jamais laisser derrière elle
       une continuation servie après coup.
PIÈGE (défaut SÛR) : seule une issue CONNUE poursuit la tâche (arrivée, ou
       abandon par une borne de manœuvre listée dans CONTINUE_REASONS) ; toute
       autre raison (annulé, corps sûr, raison inventée demain) FERME la tâche —
       ce qu'on ne connaît pas arrête Didier — après l'avoir dite (S4-b).
APPROCHE PAR ÉTAPES (S4-d suite, relecture Fable T115, point 1) : l'abandon d'une étape par une
       borne de manœuvre arrive PRÉFIXÉ (corps_etat.raison_etape : « etape_stalled »), donc hors
       CONTINUE_REASONS : la tâche se FERME. Sinon le LLM réémettait « aller voir », ordre neuf de
       David pour le sélecteur, et la suite repartait seule avec des compteurs remis à zéro.
GESTE REFUSÉ (15/11, séance : « fais le tour de l'éléphant », refusé faute
       de tour ; la tâche restait ouverte, la réflexion imaginait le tour
       fini et Didier affirmait « j'ai fait le tour de l'éléphant » sans avoir
       bougé) : le régisseur — ou le sélecteur de jeu qui ne transmet pas —
       répond à CHAQUE geste (rehearsal/chat_move_reply, `on_reply`, appariée
       par égalité avec le geste émis). Un refus devient une fin de geste
       ÉCHOUÉE : direction « n'a PAS eu lieu : <raison en clair> », servie
       comme une continuation — Didier le dit en personnage, ne le prétend
       jamais fait, et la tâche continue honnêtement (autre geste) ou se
       ferme (réplique sans geste). Pas de réponse en ACK_TIMEOUT_S
       (`check_ack`, appelé par le timer de chat_node) : même chose, raison
       « personne n'a donné suite ». Une réponse ARRIVÉE AVANT que la
       conversation ait noté son geste (le régisseur répond en quelques ms)
       est gardée EARLY_REPLY_S et appliquée à la notation.
CORRÉLATION (15/11 21:21, séance : « aller voir l'éléphant » roulait encore
       quand David a demandé le tour ; l'ARRIVÉE de l'ancien aller_voir a été
       prise pour la fin du tour -> « j'ai fait le tour ») : un geste noté AVEC son
       dict n'est fini que par la fin de CE geste — `corps/etat.geste.demande` égale
       au geste émis (le sélecteur ne l'écrit que pour l'issue de SON ordre, appariée
       au `name` rendu par la régie). Autre demande : ignorée.
ÉCHEC (18/11 21:35, séance de la lettre sur le banc : « aller voir banc » refusé, la réplique
       qui le disait n'avait pas de geste et la tâche se fermait « fini ») : la continuation
       servie dit si le geste a ÉCHOUÉ (`pop_suite` -> Suite.echec) — et une réplique sans geste ferme la tâche
       par `close_without_gesture`, qui rend « échec » après un geste refusé, « fini » sinon.
REFUS DIT UNE FOIS (lot « réglages de parole », 28/11) : depuis S2b, le refus du JEU (et celui
       du tableau des objets) est le résultat de l'outil de la bouche (S4-a), qui le dit tout de suite. En
       faire AUSSI une continuation le faisait redire au silence suivant. La bouche le signale
       (`refus_deja_dit`, AVANT que la réponse n'atteigne `on_reply`) : ce refus-là ferme la
       tâche (CLOSE_FAILED_DIT) sans continuation. La réponse qui le dit n'a que `dire` : la tâche ne
       peut pas enchaîner, la fermer est le seul état vrai. Un refus que la bouche n'a PAS reçu
       (verdict tardif du régisseur, réponse après le délai de garde) reste dit par ici.
"""
from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from typing import Optional

from theatre_contrats import corps_etat
from theatre_contrats.objets import ou

logger = logging.getLogger(__name__)

# Budget d'une tâche (spec §9.1, gravés dans les tests) : au plus 8 gestes et
# 180 s depuis son ouverture. Au-delà, la tâche est close ("budget") : un LLM
# qui ne dit jamais « c'est fini » ne fait pas tourner Didier indéfiniment.
TASK_MAX_STEPS = 8
TASK_MAX_S = 180.0

# Abandons par une borne de manœuvre (didier_rehearsal/goto.py) qui POURSUIVENT
# la tâche : Didier dit où il en est et tente la suite — avec la raison en
# clair pour le LLM (textes gravés dans les tests). Liste FERMÉE (défaut sûr).
CONTINUE_REASONS = {
    "timeout": "trop long",
    "stalled": "bloqué",
    "off_track": "sorti de sa trajectoire",
    "max_travel": "trop de chemin parcouru",
    "too_far": "trop loin",
}

# Raisons de fermeture d'une tâche par une réplique SANS geste (close_without_gesture) : textes
# EXACTS gravés en test (ils sont dans le journal du chat, relu au débrief).
CLOSE_DONE = "fini"
CLOSE_FAILED = "échec : geste refusé"
# Refus DÉJÀ dit par la bouche (résultat de son outil) (lot « réglages de parole », 28/11) : la tâche se
# ferme sans continuation (cf. refus_deja_dit).
CLOSE_FAILED_DIT = "échec : refus déjà dit"


@dataclass(frozen=True)
class Suite:
    """Continuation servie à la conversation : la direction, et si elle annonce un geste ÉCHOUÉ
    (refusé ou resté sans réponse). Lot S4-a : plus aucune réplique n'est « contrôlée » (le juge
    par motifs est parti) : `echec` n'a plus de lecteur dans la conversation ; il est gardé pour
    S4-b, qui remet la fin du geste à la bouche (étude S4 §4.2)."""
    texte: str
    echec: bool


# Fin commune du texte de continuation (spec §9.1, texte EXACT).
_TASK_TAIL = ("Ta tâche, demandée par David : « {request} ». Si elle n'est pas finie, "
              "dis où tu en es en quelques mots et fais le geste suivant ; si elle est "
              "finie, dis-le en une phrase, avec `dire` seul.")

# Geste REFUSÉ ou resté sans réponse (15/11, spec §9.6) — textes gravés dans
# les tests. Délai au-delà duquel un geste ni accepté ni refusé est déclaré
# sans suite : le sélecteur de jeu répond au plus tard ~6 s après la demande
# (TTL de l'offre 3 s, ou décision + deplacement_accuse 3 s), le régisseur en
# quelques ms. Réponse arrivée avant la notation du geste : gardée 2 s.
ACK_TIMEOUT_S = 8.0
EARLY_REPLY_S = 2.0
ACCEPTED = "accepted"
# Raisons EN CLAIR pour le LLM (2e personne : c'est Didier qui le dira).
# Clés : effect du régisseur (topics.REHEARSAL_CHAT_MOVE_REPLY) ; ("invalid",
# sous-raison) ; codes du sélecteur de jeu (CHAT_MOVE_REPLY_JEU_REASONS) ;
# "no_reply" (jeu) et NO_ANSWER (ce module). Inconnu -> REFUSAL_DEFAULT.
NO_ANSWER = "sans_reponse"
REFUSAL_REASONS = {
    "unknown": "tu ne connais pas cet objet ici, tu ne le trouves pas",
    "no_position": "tu ne sais pas exactement où il est",
    "no_tour": "impossible d'en faire le tour, il n'y a pas la place tout autour (eau, mur ou obstacle)",
    "too_far": "c'est trop loin d'ici",
    "no_pose": "tu ne sais pas où tu es en ce moment",
    "route_off_by_david": "David a coupé ta route, tu ne bouges pas sans lui",
    ("invalid", "recul"): "tu ne sais pas reculer",
    # T132 (17/12) : « avancer » au bord du couloir du tracé, dans ce cap (didier_rehearsal.decide_forward).
    ("invalid", "bord_du_chemin"): "tu es au bord du chemin : tu ne vas pas plus loin par là",
    ("invalid", "hors_bornes"): "c'est plus que ce que ton corps sait faire en un geste",
    ("invalid", "sens"): "le sens du tour était incompréhensible",
    "invalid": "ta demande de geste était incompréhensible",
    # Lot S2c (« se tourner vers ») : l'angle est calculé par la régie.
    "deja_face": "tu lui fais déjà face, tu n'as pas eu à bouger",
    # Lot S4-f (T118) : « aller voir » déjà à portée, aucun geste n'est parti.
    "deja_la": "tu y es déjà, tu n'avais pas à bouger",
    "trop_pres": "tu es presque dessus, tu ne peux pas te tourner vers lui",
    "arrete": "tu es arrêté jusqu'à ce qu'on te dise de repartir",
    "sans_superviseur": "personne ne te surveille, tu ne te déplaces pas seul",
    # Sélecteur, T90-a (06/12) : refus d'emblée en zone ARRET du corps sûr (étude T90 §7).
    "corps_sur_zone": "quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu peux te tourner",
    "corps_sur_attente": "quelque chose est trop près de toi : tu attends que ça s'écarte",
    "corps_sur_coince": "tu es coincé, tu ne peux ni avancer ni tourner : demande à David de te dégager",
    "pas_retenu": "ton corps ne t'a pas suivi",
    # Régisseur, lot S1 (25/11) : geste d'origine « didier » refusé (didier_rehearsal.director.
    # VoiceMove.geste_refuse). (Retirés au même lot : fatigue, trop_tot, ignore — un ordre de
    # David n'est plus refusé pour ça.)
    "hors_seance": "la séance n'est pas lancée, tu ne pars pas de toi-même",
    "arret_de_david": "David t'a arrêté, tu attends qu'il te relance",
    "degrade": "ton corps ne répond qu'à « stop » et « go » en ce moment",
    # Régisseur, 28/11 : route_driver tué par une panne, pas encore rené (le geste partirait dans le vide).
    "corps_indisponible": "ton corps redémarre, il ne peut pas bouger pour l'instant",
    "no_reply": "personne n'a donné suite",
    NO_ANSWER: "personne n'a donné suite",
}
REFUSAL_DEFAULT = "le geste n'a pas pu se faire"
# Codes « dropped » d'un objet du tableau qui n'est pas atteignable (theatre_contrats.chat_move.
# CHAT_MOVE_REPLY_JEU_REASONS) -> raison en clair, `où` = « à 22 m devant toi » ou "" (inconnu).
OBJET_HORS_ATTEINTE = {
    "pas_ici": lambda ou_: (f"il n'est pas ici : il est {ou_}, tu ne le vois pas d'où tu es" if ou_
                            else "il n'est pas ici, tu ne le vois pas d'où tu es"),
    "hors_atteinte": lambda ou_: (f"il est trop loin pour y aller d'un seul geste ({ou_})" if ou_
                                  else "il est trop loin pour y aller d'un seul geste"),
}
_REFUSED_TAIL = ("Ta tâche, demandée par David : « {request} ». Dis-le en personnage, en une "
                 "phrase : ne prétends JAMAIS l'avoir fait. Ne redemande pas ce geste-là ; si un "
                 "autre geste sert la tâche, fais-le, sinon dis que tu ne peux pas, avec `dire` seul.")
_REFUSED_FINAL_TAIL = ("Ta tâche, demandée par David : « {request} », s'arrête là. Dis-le en "
                       "personnage, en une phrase : ne prétends JAMAIS l'avoir fait ; réponds avec `dire` seul.")


def refusal_reason(payload) -> str:
    """Réponse de refus (rehearsal/chat_move_reply) -> raison en clair.
    Défaut SÛR : une raison inconnue reste un ÉCHEC (REFUSAL_DEFAULT)."""
    effect = payload.get("effect") if isinstance(payload, dict) else None
    reason = payload.get("reason") if isinstance(payload, dict) else None
    if effect == "dropped" and reason in OBJET_HORS_ATTEINTE:
        # Tableau des objets (lot O1) : refus du sélecteur ou de la garde du chat, avec la distance
        # et le côté LUS dans le tableau — Didier peut dire où est l'objet, il ne part pas.
        return OBJET_HORS_ATTEINTE[reason](ou(payload.get("distance_m"), payload.get("cote")))
    if effect == "dropped":
        return REFUSAL_REASONS.get(reason, REFUSAL_DEFAULT) if isinstance(reason, str) else REFUSAL_DEFAULT
    for key in ((effect, reason), effect):
        try:
            if key in REFUSAL_REASONS:
                return REFUSAL_REASONS[key]
        except TypeError:   # clé non hachable (payload hostile)
            break
    return REFUSAL_DEFAULT


def gesture_label(gesture) -> str:
    """Geste émis (dict du contrat chat_move) -> libellé court pour le LLM."""
    if not isinstance(gesture, dict):
        return "?"
    cmd = gesture.get("cmd")
    if cmd == "aller_voir":
        return f"aller voir {gesture.get('objet')}"
    if cmd == "tour_de":
        return f"faire le tour de {gesture.get('objet')}"
    if cmd == "tourner_vers":
        return f"te tourner vers {gesture.get('objet')}"
    if cmd == "tourner":
        return f"tourner de {gesture.get('angle_deg')}°"
    if cmd == "avancer":
        return f"avancer de {gesture.get('metres')} m"
    return str(cmd)


def refused_text(gesture, reason_text: str, request: str, final: bool) -> str:
    """Direction d'un geste ÉCHOUÉ (texte EXACT gravé dans les tests)."""
    head = f"Ton geste « {gesture_label(gesture)} » n'a PAS eu lieu : {reason_text}. Tu n'as pas bougé."
    return head + " " + (_REFUSED_FINAL_TAIL if final else _REFUSED_TAIL).format(request=request)


def _format_travelled(raw) -> str:
    """Distance parcourue (m, déjà arrondie à 0,01 par route_driver) -> texte
    court (« 3.5 », « 1 ») ; illisible (absent, booléen, non fini) -> « ? » :
    un payload abîmé ne doit pas empêcher Didier de poursuivre."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
        return "?"
    return f"{raw:g}"


def continuation_text(gesture, arrived: bool, reason, travelled, request: str, reste=None) -> str:
    """Direction de continuation (spec §9.1, texte EXACT gravé dans les tests).
    `arrived` -> « est terminé (N m parcourus) », ou « presque pas bougé » pour un « aller voir »
    sous corps_etat.PRESQUE_IMMOBILE_M (S4-f) ; sinon `reason` doit être une clé de
    CONTINUE_REASONS (l'appelant l'a vérifié). `reste` (S4-f, B1) : arrêté au bord du chemin, l'objet
    encore à `reste` m — jamais « terminé » tout court."""
    if arrived and reste is not None:
        # T132 : « avancer » raccourci au même bord, `reste` = les mètres non faits (corps_etat._phrase_geste).
        manque = "il te manquait" if isinstance(gesture, dict) and gesture.get("cmd") == "avancer" else "il est encore à"
        head = (f"Ton geste « {gesture_label(gesture)} » est fini : tu t'es arrêté au bord du chemin "
                f"({_format_travelled(travelled)} m parcourus), {manque} {_format_travelled(reste)} m.")
    elif arrived and corps_etat.presque_immobile(gesture, travelled):
        # S4-f (T118) : jamais « terminé » tout court pour 0,24 m (« tout contre le hangar », 14/12).
        head = (f"Ton geste « {gesture_label(gesture)} » est fini, mais tu n'as presque pas bougé "
                f"({_format_travelled(travelled)} m parcourus).")
    elif arrived:
        head = f"Ton geste « {gesture_label(gesture)} » est terminé ({_format_travelled(travelled)} m parcourus)."
    else:
        head = f"Ton geste « {gesture_label(gesture)} » s'est interrompu ({CONTINUE_REASONS[reason]})."
    return head + " " + _TASK_TAIL.format(request=request)


_ABANDON_TAIL = ("Ta tâche, demandée par David : « {request} », s'arrête là. Dis-le en personnage, en une "
                 "phrase : ne prétends JAMAIS l'avoir fini ; réponds avec `dire` seul.")


def abandoned_text(gesture, reason, travelled, request: str) -> str:
    """Direction d'un geste ABANDONNÉ pour une raison qui ne poursuit pas la tâche (S4-b, texte
    EXACT gravé dans les tests) ; raison en clair du contrat (corps_etat.raison_dite : l'abandon d'une
    étape d'approche, préfixé, dit la raison d'origine)."""
    clair = corps_etat.raison_dite(reason)
    apres = "" if _format_travelled(travelled) == "?" else f" après {_format_travelled(travelled)} m"
    return (f"Ton geste « {gesture_label(gesture)} » a été abandonné{apres} : {clair}. "
            + _ABANDON_TAIL.format(request=request))


class MoveTask:
    """Tâche de mouvement en cours (au plus une), protégée par un verrou (cf.
    docstring de module). Toutes les méthodes datées prennent `now` (horloge
    MONOTONE de l'appelant, time.monotonic() en prod)."""

    def __init__(self):
        self._lock = threading.Lock()
        # Demande de David qui a ouvert la tâche ; None = aucune tâche.
        self._request: Optional[str] = None
        self._opened_at = 0.0
        self._steps = 0
        # Un geste est en vol : seule SON issue peut faire avancer la tâche.
        self._awaiting = False
        # Emplacement de continuation (spec §9.2) : UN seul, la plus récente
        # remplace ; vidé par close().
        self._continuation: Optional[str] = None
        # Geste en vol (dict du contrat, apparié aux réponses et à sa fin), quand il
        # est parti, et s'il a été ACCEPTÉ (alors seule sa fin le finit).
        self._gesture: Optional[dict] = None
        self._emitted_at = 0.0
        self._acked = False
        # Réponse arrivée avant la notation de son geste : (payload, instant).
        self._early: Optional[tuple] = None
        # La continuation rangée annonce-t-elle un ÉCHEC ? Et le DERNIER geste de la tâche a-t-il
        # échoué (fermeture « échec » plutôt que « fini », cf. close_without_gesture) ?
        self._continuation_failed = False
        self._last_failed = False
        # Raison de la dernière fermeture (journal, tests) ; None = aucune encore.
        self.last_close: Optional[str] = None
        # Refus déjà dit par la bouche (cf. refus_deja_dit) : (demande, instant), ou None.
        self._dit: Optional[tuple] = None

    @property
    def steps(self) -> int:
        """Gestes déjà émis par la tâche en cours (0 sans tâche) — pour le log."""
        with self._lock:
            return self._steps if self._request is not None else 0

    def is_open(self) -> bool:
        with self._lock:
            return self._request is not None

    def gesture_emitted(self, request: str, continuation: bool, now: float,
                        gesture: Optional[dict] = None) -> None:
        """Une réplique NON spontanée vient d'émettre un geste de corps
        (aller_voir, tour_de, tourner, avancer — pas go/stop). Tour humain :
        NOUVELLE tâche (steps = 1). Tour de continuation : même tâche,
        steps += 1. Dans les deux cas un geste est en vol (awaiting).
        Continuation sans tâche ouverte (close tombée pendant la réplique) :
        ignoré — on ne rouvre jamais une tâche qu'un humain n'a pas demandée."""
        with self._lock:
            if continuation:
                if self._request is None:
                    logger.warning("Tâche : geste de continuation sans tâche ouverte, ignoré.")
                    return
                self._steps += 1
                logger.info("Tâche : geste %d/%d.", self._steps, TASK_MAX_STEPS)
            else:
                self._request = request
                self._opened_at = now
                self._steps = 1
                self._continuation = None
                logger.info("Tâche ouverte : %r (geste 1/%d).", request, TASK_MAX_STEPS)
            self._awaiting = True
            self._last_failed = False
            self._gesture, self._emitted_at, self._acked = gesture, now, False
            early, self._early = self._early, None
            if (early is not None and gesture is not None and now - early[1] <= EARLY_REPLY_S
                    and early[0].get("demande") == gesture):
                self._apply_reply_locked(early[0], now)

    def close(self, reason: str) -> bool:
        """Ferme la tâche en cours (et vide l'emplacement de continuation).
        -> True s'il y en avait une. Journalisé seulement dans ce cas : un
        "stop" sans tâche (le cas courant) ne doit pas remplir le log."""
        with self._lock:
            return self._close_locked(reason)

    def close_without_gesture(self) -> Optional[str]:
        """Une réplique de continuation s'est finie SANS geste de corps : la tâche est close —
        « échec : geste refusé » si son dernier geste a échoué (jamais « fini » : séance du
        18/11), « fini » sinon. -> la raison, ou None s'il n'y avait plus de tâche."""
        with self._lock:
            reason = CLOSE_FAILED if self._last_failed else CLOSE_DONE
            return reason if self._close_locked(reason) else None

    def _close_locked(self, reason: str) -> bool:
        had_task = self._request is not None
        if had_task:
            logger.info("Tâche close (%s) : %r après %d geste(s).",
                        reason, self._request, self._steps)
            self.last_close = reason
        self._request = None
        self._steps = 0
        self._awaiting = False
        self._continuation = None
        self._continuation_failed = False
        self._last_failed = False
        self._gesture = None
        return had_task

    def on_fin_geste(self, geste, now: float) -> Optional[str]:
        """Fin d'un geste lue dans `corps/etat` (corps_etat.Geste, cf. docstring FIN DU GESTE ;
        republié toutes les 2 s : seule la première lecture compte). -> texte rangé dans
        l'emplacement, sous le même verrou, ou None. Règles (spec §9.1, S4-b) : aucune tâche, pas
        de geste en vol, autre geste, geste en cours ou refusé (le refus vient par on_reply) ->
        None sans rien changer ; arrivée ou abandon de CONTINUE_REASONS -> continuation si le
        budget le permet, sinon close("budget") ; tout autre abandon -> dit une fois, tâche close."""
        with self._lock:
            if self._request is None or not self._awaiting or geste is None:
                return None
            if geste.etat not in (corps_etat.GESTE_ARRIVE, corps_etat.GESTE_ABANDONNE):
                return None
            if self._gesture is not None and geste.demande != self._gesture:
                return None   # la fin d'un AUTRE geste (antérieur, ou du sélecteur)
            arrived = geste.etat == corps_etat.GESTE_ARRIVE
            gesture = self._gesture if self._gesture is not None else geste.demande
            if not arrived and geste.raison not in CONTINUE_REASONS:
                text = abandoned_text(gesture, geste.raison, geste.parcouru_m, self._request)
                self._close_locked(f"geste abandonné : {geste.raison}")
                self._continuation, self._continuation_failed = text, True
                return text
            if self._steps >= TASK_MAX_STEPS or now - self._opened_at >= TASK_MAX_S:
                self._close_locked("budget")
                return None
            self._awaiting = False
            text = continuation_text(gesture, arrived, geste.raison, geste.parcouru_m, self._request, geste.reste_m)
            self._continuation, self._continuation_failed = text, False
            return text

    def on_reply(self, payload, now: float) -> Optional[str]:
        """Réponse au geste (rehearsal/chat_move_reply {demande, effect,
        reason, source}). -> direction d'échec (aussi RANGÉE) ou None.
        Appariée par ÉGALITÉ de `demande` avec le geste en vol ; sans geste
        en vol, gardée EARLY_REPLY_S (elle a pu devancer la notation)."""
        if not isinstance(payload, dict):
            return None
        with self._lock:
            if self._request is None or not self._awaiting or self._gesture is None:
                self._early = (payload, now)
                return None
            if payload.get("demande") != self._gesture:
                return None   # le geste d'un autre (sélecteur, console) ou un ancien
            return self._apply_reply_locked(payload, now)

    def refus_deja_dit(self, payload, now: float) -> None:
        """La bouche vient de recevoir ce refus comme résultat de son outil (conversation) :
        quand il atteindra `on_reply` (juste après, même thread de chat_node ; ou déjà rangé en
        réponse précoce), il fermera la tâche sans continuation. Apparié par ÉGALITÉ de
        `demande`, valable EARLY_REPLY_S."""
        if isinstance(payload, dict):
            with self._lock:
                self._dit = (payload.get("demande"), now)

    def check_ack(self, now: float) -> Optional[str]:
        """Borne de l'absence de réponse (timer de chat_node) : un geste ni
        accepté ni refusé depuis ACK_TIMEOUT_S = échoué (« personne n'a donné
        suite »). -> direction d'échec ou None."""
        with self._lock:
            if (self._request is None or not self._awaiting or self._gesture is None
                    or self._acked or now - self._emitted_at < ACK_TIMEOUT_S):
                return None
            return self._apply_reply_locked({"effect": NO_ANSWER}, now)

    def _apply_reply_locked(self, payload: dict, now: float) -> Optional[str]:
        if payload.get("effect") == ACCEPTED:
            self._acked = True
            return None
        dit, self._dit = self._dit, None
        if dit is not None and now - dit[1] <= EARLY_REPLY_S and dit[0] == payload.get("demande"):
            logger.info("Tâche : geste %r refusé, refus déjà dit par la bouche : pas de continuation.",
                        self._gesture)
            self._close_locked(CLOSE_FAILED_DIT)
            return None
        reason = refusal_reason(payload)
        gesture, request = self._gesture, self._request
        final = self._steps >= TASK_MAX_STEPS or now - self._opened_at >= TASK_MAX_S
        logger.info("Tâche : geste %r refusé (%s)%s.", gesture, reason, ", budget épuisé" if final else "")
        if final:
            # Budget épuisé : la tâche se ferme, mais l'échec est QUAND MÊME dit
            # (jamais de silence qui laisserait croire au geste) — la réplique
            # n'enchaîne rien (conversation : geste refusé sans tâche ouverte).
            self._close_locked("budget")
        self._awaiting = False
        self._gesture = None
        if not final:
            self._last_failed = True
        text = refused_text(gesture, reason, request or "", final)
        self._continuation, self._continuation_failed = text, True
        return text

    def pop_suite(self) -> Optional[Suite]:
        """Consomme la continuation en attente avec son type (échec ou non), ou None — en UNE
        prise de verrou : une réponse rangée entre deux lectures ne peut pas les désassortir."""
        with self._lock:
            text, failed = self._continuation, self._continuation_failed
            self._continuation, self._continuation_failed = None, False
            return Suite(text, failed) if text is not None else None

    def pop_continuation(self) -> Optional[str]:
        """Consomme la continuation en attente, ou None (thread de conversation)."""
        suite = self.pop_suite()
        return suite.texte if suite is not None else None
