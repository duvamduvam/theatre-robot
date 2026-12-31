"""Ordonnanceur du régisseur — machine à états PURE : tick(now_s) -> actions.

Garanties (testées) :
 - une panne démarre à son instant, s'arrête à instant + durée (ou tout de
   suite si ponctuelle) ; JAMAIS au-delà de FAULT_MAX_DURATION_S (déjà borné
   au chargement, re-borné ici par sécurité) ;
 - deux pannes sur la même CIBLE ne se chevauchent pas : la seconde est
   SAUTÉE (action "skip"), jamais empilée ;
 - abort() arrête tout ce qui est actif, en une fois — et AVANT start() ne
   fait RIEN (un STOP égaré ne doit pas tuer la séance qui n'a pas commencé) ;
 - la fin du scénario (duration_s) arrête tout ce qui reste actif.
Le node exécute les actions ; ce module ne touche à rien. messages() donne,
pour les types purement messagers du lot R3, les messages EXACTS à publier
(contrats partagés avec chat_node, gravés par test). speed_factor /
speed_in_effect / fader_moved : la vitesse de cheminement telle que le
régisseur la raisonne (rendue à la fin, référence du geste au fader).
VoiceMove (lot I1) : les ordres de marche demandés par Didier (« go » /
« stop »), décidés ici, exécutés par le node via route / route_speed ; lot S1
(25/11) : chacun porte son ORIGINE, et hors séance seule la marche de David
s'applique. Les lubies écrites au scénario (type `lubie`, sautées depuis L5-3 quand le
sélecteur tournait) et leur déclencheur POI (`t: poi`, trigger()) sont SUPPRIMÉS depuis L5-3b
(T55, décidé le 05/12) : le sélecteur de jeu est le seul à produire des écarts ; le régisseur
ne joue plus que des pannes, à leur instant.
« Aller voir » (lot M1, spec-aller-voir.md) : objects_payload (vocabulaire
latché pour chat_node), decide_goto (arbitrage : objet inconnu, route OFF par
David, trop loin), goto_order (l'ordre à route_driver), GotoPolicy (la
manœuvre que NOUS avons ordonnée, ce que la voix et le fader peuvent en
faire), VoiceMove.accept_goto (l'arrêt vocal levé à l'acceptation).
Gestes chiffrés (lot M2, spec §7.2-§7.3) : decide_turn (« tourner »,
angle_deg signé + = gauche, compat « sens ») et decide_forward (« avancer »,
metres, jamais de recul) — mêmes refus que « aller voir » (route OFF par
David, pas de pose), même acceptation (VoiceMove.accept_goto, GotoPolicy).
« Faire le tour » (lot M3, spec §8.3) : decide_tour — objet résolu comme
« aller voir », refus « no_tour » s'il n'a pas de tour (fichier généré),
mêmes refus ensuite, distance jugée au CENTRE du tour ; même acceptation.
Réponse au geste (15/11, topics.REHEARSAL_CHAT_MOVE_REPLY) : move_reply
construit le payload que le node publie pour CHAQUE geste arbitré — le chat
sait enfin qu'un refus a eu lieu (sinon Didier affirmait le geste).
Depuis L5-7b (05/12, D11) : l'arbitrage des gestes (objects_payload, move_reply, decide_*,
goto_order, cap_odometrie…) vit dans decisions_gestes.py, la relance de la route après un kill
(ReenablePolicy) dans relance_route.py ; les deux sont ré-exportés ici par leur nom.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from typing import Dict, List, Tuple

from theatre_contrats import stringtime
from theatre_contrats.chat_move import (CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER, CHAT_MOVE_PAUSE,
                                        CHAT_MOVE_STOP, lire_chat_move)

from didier_rehearsal.contracts import (CHAT_FAULT_TOPIC, EXTERNAL_SPEED_DELTA, FAULT_MAX_DURATION_S,
                                       INSTRUCTION_TOPIC, ROUTE_CMD_TOPIC, ROUTE_SPEED_TOPIC)
from didier_rehearsal.scenario import Fault, Scenario

# Ré-export (L5-7b, 05/12) : l'arbitrage des gestes vit dans decisions_gestes.py, la relance de
# la route après un kill dans relance_route.py ; leurs importeurs (tests du paquet et d'autres
# paquets) les lisent encore ici, par ces noms.
from didier_rehearsal.decisions_gestes import (cap_odometrie, decide_forward, decide_goto, decide_tour,  # noqa: F401
                                              decide_turn, decide_turn_to, garde_corps_sur_m, goto_order,
                                              move_reply, objects_payload, poi_name_of, standoff_pour)
from didier_rehearsal.relance_route import ReenablePolicy  # noqa: F401


@dataclass(frozen=True)
class Action:
    kind: str     # "start" | "stop" | "skip" | "end"
    fault: Fault | None
    t_s: float


class Director:
    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self._status: Dict[str, str] = {f.id: "pending" for f in scenario.faults}
        self._stop_at: Dict[str, float] = {}
        self._active_targets: Dict[str, str] = {}   # cible -> id de la panne active
        self._started = False
        self._ended = False
        self._t0 = 0.0

    # --- état -----------------------------------------------------------------
    @property
    def started(self) -> bool:
        return self._started

    @property
    def ended(self) -> bool:
        return self._ended

    def status(self) -> Dict[str, str]:
        return dict(self._status)

    def active(self) -> List[str]:
        return sorted(self._active_targets.values())

    def active_fault(self, target: str) -> Fault | None:
        """Panne active sur `target`, ou None (vitesse tenue : une panne `speed` est-elle
        active ?)."""
        fid = self._active_targets.get(target)
        return None if fid is None else next(f for f in self.scenario.faults if f.id == fid)

    # --- transitions --------------------------------------------------------------
    def start(self, now_s: float) -> None:
        self._t0 = now_s
        self._started = True

    def abort(self, now_s: float) -> List[Action]:
        """Arrête tout ce qui est actif et clôt le scénario. Séance PAS encore
        démarrée : ne fait RIEN — ni pending -> skipped, ni fin. Sinon un STOP
        envoyé avant START (salve d'un script, page) sautait toute la timeline
        et le START suivant jouait une séance vide."""
        if not self._started:
            return []
        actions: List[Action] = []
        for fid in list(self._active_targets.values()):
            actions.append(self._stop(fid, now_s))
        for fid, st in self._status.items():
            if st == "pending":
                self._status[fid] = "skipped"
        if self._started and not self._ended:
            self._ended = True
            actions.append(Action("end", None, now_s))
        return actions

    def cancel(self, fid: str, now_s: float) -> None:
        """Le node n'a PAS pu appliquer le démarrage (processus absent…) : la
        panne passe en « error », libère sa cible et n'aura jamais de stop —
        un stop sur une panne jamais appliquée serait un mensonge au journal."""
        fault = next(f for f in self.scenario.faults if f.id == fid)
        self._status[fid] = "error"
        if self._active_targets.get(fault.target) == fid:
            self._active_targets.pop(fault.target, None)
        self._stop_at.pop(fid, None)

    def _stop(self, fid: str, now_s: float) -> Action:
        fault = next(f for f in self.scenario.faults if f.id == fid)
        self._status[fid] = "done"
        self._active_targets.pop(fault.target, None)
        self._stop_at.pop(fid, None)
        return Action("stop", fault, now_s)

    def _due_stops(self, rel: float, now_s: float) -> List[Action]:
        """Arrêts échus à l'instant relatif rel (sorted() copie : _stop vide _stop_at)."""
        return [self._stop(fid, now_s)
                for fid, stop_at in sorted(self._stop_at.items(), key=lambda kv: kv[1])
                if rel >= stop_at]

    def _begin(self, f: Fault, now_s: float, start_rel: float) -> List[Action]:
        """Démarre f (fin prévue à start_rel + durée) — ou la SAUTE si sa cible
        est occupée, jamais empilée, ou si un tick en retard la trouve déjà finie (ponctuelle : RETARD_MAX_S).
        En retard, elle part avec sa durée RESTANTE. Dans tous les cas elle quitte « pending »."""
        dur = min(f.duration_s, FAULT_MAX_DURATION_S[f.type])
        reste = round(start_rel + (dur or RETARD_MAX_S) - (now_s - self._t0), 3)     # à la ms, comme les ordres aux exécuteurs
        if f.target in self._active_targets or reste <= 0.0:
            self._status[f.id] = "skipped"
            return [Action("skip", f, now_s)]
        self._status[f.id] = "active"
        actions = [Action("start", replace(f, duration_s=reste) if dur > 0.0 else f, now_s)]
        if dur <= 0.0:
            # Ponctuelle : start et stop dans le même tick.
            actions.append(self._stop(f.id, now_s))
        else:
            self._active_targets[f.target] = f.id
            self._stop_at[f.id] = start_rel + dur
        return actions

    def tick(self, now_s: float) -> List[Action]:
        if not self._started or self._ended:
            return []
        rel = now_s - self._t0
        # 1. arrêts dus (avant les démarrages : libère les cibles)
        actions = self._due_stops(rel, now_s)
        # 2. fin de scénario (avant les démarrages : rien ne part après la fin, même en retard)
        if rel >= self.scenario.duration_s:
            for fid in list(self._active_targets.values()):
                actions.append(self._stop(fid, now_s))
            for fid, st in self._status.items():
                if st == "pending":
                    self._status[fid] = "skipped"
            self._ended = True
            actions.append(Action("end", None, now_s))
            return actions
        # 3. démarrages dus
        for f in self.scenario.faults:
            if self._status[f.id] != "pending" or rel < f.t_s:
                continue
            actions.extend(self._begin(f, now_s, f.t_s))
        return actions


MESSAGE_TYPES = ("instruction", "chat")
RETARD_MAX_S = 5.0      # panne ponctuelle : au-delà, une reprise de gel la jouerait hors de sa scène


def messages(f: Fault, kind: str) -> List[Tuple[str, str]]:
    """-> [(topic, payload StringTime)] d'un « start »/« stop » pour les types
    MESSAGE_TYPES. Pur : le node publie, rien d'autre.
    Contrats : chat_instruction = chaîne JSON, "" = consigne levée ;
    rehearsal/chat_fault = {"op", "params", "until_ms"} — mêmes chaînes que
    les tests du dépôt vision."""
    p = f.params
    if f.type == "instruction":
        if kind == "start":
            return [(INSTRUCTION_TOPIC, json.dumps(p["text"], ensure_ascii=False))]
        # Consigne BORNÉE (R3) : levée à la fin. Ponctuelle (R2) : rien à lever,
        # chat_node la périme seul (120 s).
        return [(INSTRUCTION_TOPIC, json.dumps(""))] if f.duration_s > 0 else []
    if f.type == "chat":
        if kind == "start":
            # Re-borné ici aussi : ce canal n'a PAS de chien de garde.
            until_ms = int(min(f.duration_s, FAULT_MAX_DURATION_S["chat"]) * 1000)
            cmd = {"op": p["op"], "params": p["params"], "until_ms": until_ms}
        elif p["op"] == "phantom":
            # Ponctuel : rien à lever. Un « pass » couperait un garble/deaf en
            # cours (sa cible est `chat`, celle du phantom `chat:phantom`).
            return []
        else:
            cmd = {"op": "pass", "params": {}, "until_ms": None}
        return [(CHAT_FAULT_TOPIC, json.dumps(cmd, ensure_ascii=False))]
    raise ValueError(f"type {f.type!r} : pas un type messager {MESSAGE_TYPES}")


# --- Vitesse de cheminement (route_speed), vue du régisseur -------------------------

def speed_factor(raw) -> float | None:
    """Payload route_speed (ou paramètre) -> facteur tel que route_driver le
    VERRA : chaîne décodée en JSON sinon prise brute (même contrat que
    route_driver), non-nombre ou non-fini -> None (route_driver l'ignore
    aussi), hors 0..1 -> borné (route_driver borne aussi)."""
    if isinstance(raw, str):
        raw = stringtime.decode_or_raw(raw, ROUTE_SPEED_TOPIC)
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):   # OverflowError : entier JSON géant (revue O1)
        return None
    if not math.isfinite(value):
        return None
    return min(1.0, max(0.0, value))


def route_cmd_kind(raw: str) -> str | None:
    """Payload du topic `route` -> "on" | "off" | None, avec EXACTEMENT les
    formats que route_driver accepte (JSON sinon brut ; on/true/1/"1",
    off/false/0/"0"). Revue I1 : le régisseur ne reconnaissait que "off" —
    un `false` de David lui échappait."""
    value = stringtime.decode_or_raw(raw, ROUTE_CMD_TOPIC)
    if value in ("on", True, 1, "1"):
        return "on"
    if value in ("off", False, 0, "0"):
        return "off"
    return None


def speed_in_effect(external: float | None, initial: float | None, fallback: float) -> float:
    """Vitesse EN VIGUEUR côté route : la dernière consigne EXTERNE (fader,
    page) si connue, sinon la vitesse initiale du launch, sinon `fallback`
    (restore du scénario, dernier recours). C'est elle qu'on rend à la fin
    d'un speed — rendre le restore figé du scénario écrasait le fader de David."""
    if external is not None:
        return external
    if initial is not None:
        return initial
    return fallback


def fader_moved(value: float, reference: float) -> bool:
    """Consigne externe `value` = un GESTE de David (et pas une ré-émission
    du boîtier, jitter compris) ? Écart STRICTEMENT supérieur à
    EXTERNAL_SPEED_DELTA. Arrondi au millionième : en flottant, 0.55 - 0.5
    vaut 0.05000000000000004, et « écart de 0,05 = pas un geste » doit tenir
    à la frontière."""
    return round(abs(value - reference), 6) > EXTERNAL_SPEED_DELTA


def curseur_bouge(value: float, reference: float | None) -> bool:
    """David a-t-il bougé le curseur depuis `reference` (sa position à son dernier geste, pas la
    dernière reçue : un glissement lent finit par compter) ? Même seuil que fader_moved, plus
    toute mise à 0 : c'est un arrêt, même d'un seul cran ; et toute sortie de 0 d'un cran entier (0,05, le pas de
    la page) : tue, le sélecteur le croyait encore à 0. En dessous, c'est le bruit du boîtier au repos."""
    return (reference is None or fader_moved(value, reference) or value == 0 != reference
            or (reference == 0 and round(value, 6) >= EXTERNAL_SPEED_DELTA))


def vitesse_tenue(*, arret_vocal: bool, panne_speed: float | None,
                  en_vigueur: float | None) -> float | None:
    """Vitesse que le régisseur TIENT sur route_speed en ce moment (relance sous arrêt,
    28/11) : 0 sous un arrêt vocal (quelle que soit son origine) ;
    sinon, sous une panne `speed` active, le MIN de sa valeur et de la vitesse en vigueur (le
    plus prudent gagne : un fader de David plus récent et plus bas n'est jamais écrasé,
    relecture du 28/11) ; sinon la vitesse en vigueur (fader, sinon vitesse du launch) ; None
    si elle est inconnue (jamais de vitesse inventée).
    Un route_driver qui renaît repart à la vitesse de SON launch, pas à celle-ci : le
    régisseur la rétablit, et ne rallume jamais la route tant qu'elle vaut 0."""
    if arret_vocal:
        return 0
    if panne_speed is not None:
        return panne_speed if en_vigueur is None else min(panne_speed, en_vigueur)
    return en_vigueur


# --- Mouvement à la voix (lot I1, 22/10, étude §13.11) ------------------------------

# « Stop » de David lu en direct (T190) : arrivé moins de ce délai avant son dernier « go », il a pu être dit
# APRÈS lui (le go fait un détour par le sélecteur) : dans le doute, il arrête.
STOP_DIRECT_CROISE_S = 1.0


def stop_direct(valeur, arrive_s: float, go_david_s: float | None,
                dit_s: float | None = None, go_dit_s: float | None = None) -> str | None:
    """La BOUCHE EN DIRECT (rehearsal/chat_move, T190, décidé par David le 27/12) : son « stop » arrête même si
    le sélecteur est mort. -> "arret" ; "perime" si un « go » de David déjà traité est arrivé nettement après lui
    (`go_david_s`, None = aucun ; mêmes horloges monotones) ; None pour tout le reste, qui passe par le
    sélecteur : go, gestes, pause, stop proposé par Didier. Origine inconnue : lue « david », comme partout.
    T207 : ce go a pu être DIT bien avant d'arriver (sélecteur figé). Si les deux heures dites sont connues (`dit_s`,
    `go_dit_s`, chat_move.CHAT_MOVE_DIT_A), le go doit AUSSI avoir été dit nettement après le stop. Les deux
    conditions, jamais les heures dites seules : elles viennent d'horloges de machines différentes, l'arrivée non."""
    cmd, origine = lire_chat_move(valeur)
    if cmd != CHAT_MOVE_STOP or origine == CHAT_MOVE_ORIGINE_DIDIER:
        return None
    if go_david_s is None or go_david_s - arrive_s <= STOP_DIRECT_CROISE_S:
        return "arret"
    if dit_s is not None and go_dit_s is not None and go_dit_s - dit_s <= STOP_DIRECT_CROISE_S:
        return "arret"
    return "perime"


def ordre_perime(dit_s: float | None, stop_dit_s: float | None) -> bool:
    """Un « go » ou un geste de David dit avant son dernier « stop » lu, ou en même temps (T207) : le sélecteur l'a
    relayé en retard, rien ne bouge. Une heure inconnue : l'ordre passe, comme avant T207."""
    return dit_s is not None and stop_dit_s is not None and dit_s <= stop_dit_s


# Anti-rebond : un ordre IDENTIQUE au précédent reçu il y a moins de ce délai
# est ignoré (le LLM peut redire « go » au tour suivant, une salve de test
# peut doubler un message).
VOICE_MOVE_DEBOUNCE_S = 2.0
# Relance vocale de la route : salve de « on » renvoyés toutes les VOICE_RELAUNCH_PERIOD_S
# (un message DDS unique peut se perdre, vécu le 08/10) JUSQU'À la confirmation par l'état
# latché « on » — T123 (16/12) : plus de plafond de 3 envois, ils se perdaient tous quand
# route_driver s'abonnait à `route` après 1 s ; même doctrine que ReenablePolicy. Sans
# confirmation VOICE_RELAUNCH_CONFIRM_S après le premier envoi, elle EXPIRE (journalisé).
VOICE_RELAUNCH_PERIOD_S = 0.5
VOICE_RELAUNCH_CONFIRM_S = 3.0
# T123 (relecture adverse du 15/12) : une salve armée pendant la mort de route_driver attend
# sa renaissance au plus ce délai après son armement, puis EXPIRE — même borne que
# ReenablePolicy.max_delay_s (relance après kill).
VOICE_RELAUNCH_ATTENTE_MAX_S = 30.0

VOICE_COMMANDS = ("go", "stop")
VOICE_ORIGINES = (CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER)


@dataclass(frozen=True)
class VoiceDecision:
    # "resume" | "relaunch" | "hold" | "ignored" ; lot M1 :
    # "rejoin" (« go » après une manœuvre, rien d'autre à lever) | "goto"
    # (acceptation d'un « aller voir », cf. accept_goto)
    effect: str
    reason: str | None = None    # pourquoi « ignored »
    speed: float | None = None   # route_speed à publier (hold : 0, resume : vitesse d'avant)
    # Lot M1 : en PLUS de l'effet, relancer la route (salve « on », comme
    # relaunch) — « go » après une manœuvre « aller voir » terminée ; T123 (15/12) :
    # aussi le « go » qui lève un arrêt vocal sur une route éteinte par un respawn.
    rejoin: bool = False


class VoiceMove:
    """Ordres de marche demandés par Didier (« go »/« stop », topic
    rehearsal/chat_move) — logique PURE ; le node publie. La voix n'agit QUE
    par route / route_speed, comme le reste du régisseur. Règles (gravées
    par test) :
     - ordre hors {"go","stop"} -> ignoré (« invalide ») ; « go » reçu moins
       de debounce_s après un « go » -> ignoré (« rebond ») — JAMAIS
       d'anti-rebond sur « stop » (revue I1) ;
     - ORIGINE (lot S1, 25/11, spec-S1 §3, règle R1 de la relecture adverse) :
       un « stop » n'est JAMAIS ignoré, séance ou non, quelle que soit son
       origine. L'arrêt vocal retient l'origine de qui l'a posé (`hold_origine` ;
       un « stop » de David sur un arrêt de Didier le fait passer à David,
       jamais l'inverse). Un « go » d'origine « didier » ne lève qu'un arrêt
       d'origine « didier » (sinon ignoré, « arret_de_david ») ; un « go » de
       David lève tout. Origine inconnue : « stop » lu « david », « go » ignoré
       (« origine_inconnue »). La séance ne compte plus pour la marche : hors
       séance, seuls les GESTES « didier » sont refusés (geste_refuse) ;
     - RÈGLE GÉNÉRALE (défaut trouvé en sim le 22/10 : une lubie du scénario
       qui finissait par sa durée rendait la vitesse et Didier repartait contre
       l'ordre de David) : tant qu'un ARRÊT VOCAL est posé, le régisseur ne
       publie JAMAIS de vitesse non nulle, sauf par « go » (voix) ou levée au
       fader (David). Le node l'applique aux pannes `speed` ;
     - « stop » : route_speed 0 TOUJOURS republié (idempotent, revue I1 :
       un 0 perdu ou écrasé ne doit pas rendre « stop » inopérant). Pose
       TOUJOURS l'ARRÊT VOCAL s'il n'y en a pas — vitesse retenue = vitesse
       en vigueur, jamais notre propre 0 ; la vitesse déjà retenue n'est
       jamais écrasée. Annule
       une relance vocale en cours ;
     - « go », dans cet ordre : arrêt vocal -> rendre la vitesse retenue
       (jamais plus que la vitesse en vigueur) ; sinon
       route OFF -> relance « route on » si `relaunch_refusal` est None (état
       latché off + cause latchée boot), sinon ignoré avec cette raison
       (« route_off_par_david », « cause_inconnue », « etat_inconnu ») ;
       sinon « deja_en_marche ». Jamais de vitesse inventée ;
     - T123 (15/12) : le « go » qui lève l'arrêt vocal relance AUSSI la route
       (salve, `rejoin`) si le node le permet (`relance_a_la_levee` : en séance,
       aucune relance après kill en attente) et aux MÊMES conditions que la
       branche « route OFF » (route pas ON, `relaunch_refusal` None) : un seul
       « go » fait ce qu'en faisaient deux ;
     - salve (T123, 16/12) : « on » toutes les VOICE_RELAUNCH_PERIOD_S JUSQU'À l'état latché
       « on » (note_state) ou l'expiration ; annulée par « stop », `off` vu, manœuvre acceptée,
       fin de séance. En séance, route_driver mort sans relance après kill en attente : le node
       décide sur l'état de sa renaissance (`route_on` faux, refus `corps_mort`), pas l'état figé ;
     - lot M1 : `rejoin` (le node le calcule par GotoPolicy.rejoin_allowed :
       Didier arrêté par une manœuvre que nous avons ordonnée, jamais contre
       un `off` de David) -> « go » relance AUSSI la route (salve), en plus
       de l'arrêt vocal levé ; seul, effet « rejoin » ;
     - le fader reste maître : une consigne externe qui s'écarte de plus de
       EXTERNAL_SPEED_DELTA de la vitesse retenue LÈVE l'arrêt vocal sans
       rien publier. Abort et fin
       de séance le GARDENT (lot S1, M2 : avant, ils le levaient en silence et
       le « go » de David qui suivait ne trouvait plus de vitesse à rendre —
       Didier restait planté) ; ils n'annulent que la salve de relance
       (fin_de_seance). Le scénario (`speed`) ne le lève JAMAIS.
    """

    def __init__(self, *, debounce_s: float = VOICE_MOVE_DEBOUNCE_S):
        self.debounce_s = float(debounce_s)
        self._last: Tuple[str, float] | None = None   # (ordre, instant) du dernier ordre valide
        self._hold_before: float | None = None        # vitesse retenue par l'arrêt vocal, None = pas d'arrêt
        self._hold_origine: str | None = None         # qui l'a posé (VOICE_ORIGINES), None = pas d'arrêt
        # Début de l'horloge de confirmation (premier « on » dû ; repoussé à chaque tick tant que
        # route_driver est mort, T123), None = pas de relance.
        self._relaunch_since: float | None = None
        self._relaunch_last: float | None = None
        # T123 : instant d'ARMEMENT de la salve (borne l'attente de la renaissance, jamais déplacé).
        self._relaunch_armed_at: float | None = None

    @property
    def hold_before(self) -> float | None:
        return self._hold_before

    @property
    def hold_origine(self) -> str | None:
        return self._hold_origine

    @property
    def relaunching(self) -> bool:
        return self._relaunch_since is not None

    def geste_refuse(self, origine: str | None, in_session: bool) -> str | None:
        """Raison de refuser un GESTE (aller voir, tour, pivot, avancer) d'après son origine,
        ou None (lot S1, R1). Un geste de David passe toujours (hors séance compris : il le
        demande) ; un geste « didier » (initiative du sélecteur) est refusé hors séance
        (« hors_seance ») et sous un arrêt vocal de David (« arret_de_david » : son
        acceptation lèverait l'arrêt). Origine inconnue : traitée « didier » (sens sûr)."""
        if origine == CHAT_MOVE_ORIGINE_DAVID:
            return None
        if not in_session:
            return "hors_seance"
        if self._hold_origine == CHAT_MOVE_ORIGINE_DAVID:
            return "arret_de_david"
        return None

    def decide(self, cmd, now_s: float, *,
               route_on: bool, relaunch_refusal: str | None,
               speed_in_effect: float, rejoin: bool = False,
               origine: str | None = CHAT_MOVE_ORIGINE_DAVID,
               relance_a_la_levee: bool = False) -> VoiceDecision:
        """Décide l'effet d'un ordre et met l'état à jour (arrêt vocal posé
        ou levé, salve de relance armée). `origine` : celle de
        chat_move.lire_chat_move (None = inconnue). `relance_a_la_levee` (T123) :
        le node autorise que le « go » qui lève l'arrêt relance aussi la route.
        Le node exécute : hold / resume -> route_speed `speed` ; relance ->
        relaunch_due()."""
        if cmd == CHAT_MOVE_PAUSE:
            # « Regarde ça » (lot « texte raccord », 18/11) : le sélecteur la traite lui-même ;
            # si une pause arrive jusqu'ici, personne ne relancera la route — c'est un
            # « stop », sens sûr, jamais une reprise automatique.
            cmd = "stop"
        if cmd not in VOICE_COMMANDS:
            return VoiceDecision("ignored", "invalide")
        if origine not in VOICE_ORIGINES:
            if cmd != "stop":
                return VoiceDecision("ignored", "origine_inconnue")
            origine = CHAT_MOVE_ORIGINE_DAVID
        if (cmd == "go" and origine == CHAT_MOVE_ORIGINE_DIDIER
                and self._hold_origine == CHAT_MOVE_ORIGINE_DAVID):
            # AVANT l'anti-rebond : une proposition ignorée ne compte pas comme dernier ordre.
            return VoiceDecision("ignored", "arret_de_david")
        # T269 : arrêté entre les deux par sa manœuvre (`rejoin`), le second n'est plus une redite.
        if (cmd == "go" and not rejoin and self._last is not None and self._last[0] == "go"
                and now_s - self._last[1] < self.debounce_s):
            return VoiceDecision("ignored", "rebond")
        self._last = (cmd, now_s)
        if cmd == "stop":
            # Un « stop » coupe toute relance vocale en vol : jamais de
            # « route on » qui suivrait un ordre d'arrêt.
            self._cancel_relaunch()
            if self._hold_before is None:
                self._hold_before = speed_in_effect
            if self._hold_origine != CHAT_MOVE_ORIGINE_DAVID:
                self._hold_origine = origine   # David l'emporte, jamais l'inverse
            # 0 entier : le texte publié est « 0 ».
            return VoiceDecision("hold", speed=0)
        if rejoin:
            self._arm_relaunch(now_s)
        if self._hold_before is not None:
            # Jamais plus vite que la vitesse en vigueur : le jitter du boîtier
            # (sous le seuil, donc arrêt maintenu) a pu la baisser un peu.
            speed = min(self.release_hold(), speed_in_effect)
            if (not rejoin and relance_a_la_levee and not route_on
                    and relaunch_refusal is None):
                # T123 (15/12) : route éteinte par un respawn sous l'arrêt -> ce « go » relance
                # AUSSI la route, aux MÊMES conditions que la branche « relaunch » ci-dessous
                # (avant, il fallait un second « go » : Didier restait planté). Le node dit
                # quand c'est permis (`relance_a_la_levee`).
                self._arm_relaunch(now_s)
                return VoiceDecision("resume", speed=speed, rejoin=True)
            return VoiceDecision("resume", speed=speed, rejoin=rejoin)
        if rejoin:
            return VoiceDecision("rejoin", rejoin=True)
        if not route_on:
            if relaunch_refusal is not None:
                return VoiceDecision("ignored", relaunch_refusal)
            self._arm_relaunch(now_s)
            return VoiceDecision("relaunch")
        return VoiceDecision("ignored", "deja_en_marche")

    def accept_goto(self, *, speed_in_effect: float) -> VoiceDecision:
        """« Aller voir » ACCEPTÉ par le régisseur (lot M1, spec §3) : comme un
        « go » pour ce qui retient Didier — l'arrêt vocal est levé avec la
        MÊME vitesse que « go » (min(retenue, en vigueur) : jamais au-dessus
        du fader ni d'une panne batterie) ; effet « goto ». Une salve
        de relance en vol est ANNULÉE : son « route on » abandonnerait la
        manœuvre. Pas d'anti-rebond ; l'origine est jugée AVANT (geste_refuse :
        un geste « didier » n'arrive ici ni hors séance ni sous un arrêt de David)."""
        self._cancel_relaunch()
        speed = None
        if self._hold_before is not None:
            speed = min(self.release_hold(), speed_in_effect)
        return VoiceDecision("goto", speed=speed)

    def arm_relaunch(self, now_s: float) -> None:
        """Arme la salve de relance (reprise au fader après une manœuvre, lot M1)."""
        self._arm_relaunch(now_s)

    def _arm_relaunch(self, now_s: float) -> None:
        if self._relaunch_since is None:
            self._relaunch_since = now_s
            self._relaunch_armed_at = now_s
            self._relaunch_last = None

    def release_hold(self) -> float | None:
        """Lève l'arrêt vocal (et oublie son origine) SANS rien publier -> la vitesse qu'il
        retenait (None s'il n'y en avait pas). Seul point qui lève : go, geste accepté, fader,
        et le node si le « 0 » d'un « stop » n'a pas pu partir."""
        held, self._hold_before, self._hold_origine = self._hold_before, None, None
        return held

    def annuler_levee(self, hold_before: float | None, hold_origine: str | None,
                      salve_avant: bool) -> None:
        """Annule un « go » dont la vitesse n'a pas pu partir (T123 (3), seul usage) : l'arrêt
        vocal et son origine redeviennent ceux d'avant ce go, et la salve qu'il a armée est
        annulée (`salve_avant` faux) ; le go suivant refait tout, vitesse puis « on »."""
        self._hold_before, self._hold_origine = hold_before, hold_origine
        if not salve_avant:
            self._cancel_relaunch()

    def fader(self, value: float) -> bool:
        """Consigne route_speed EXTERNE : -> True si elle LÈVE l'arrêt vocal
        (geste de David : écart > EXTERNAL_SPEED_DELTA, cf. fader_moved).
        Rien n'est publié : David vient de fixer la vitesse."""
        if self._hold_before is None or not fader_moved(value, self._hold_before):
            return False
        self.release_hold()
        return True

    def note_route_cmd(self, cmd: str) -> bool:
        """Un `off` vu sur `route` annule la salve : jamais de « on » contre
        David. -> True si une relance a été annulée (le journal le dit)."""
        if cmd != "off" or self._relaunch_since is None:
            return False
        self._cancel_relaunch()
        return True

    def note_state(self, state: str) -> bool:
        """État latché « on » reçu pendant la salve -> True : relance CONFIRMÉE."""
        if state != "on" or self._relaunch_since is None:
            return False
        self._cancel_relaunch()
        return True

    def relaunch_due(self, now_s: float, held: bool = False,
                     corps_mort: bool = False) -> Tuple[bool, bool]:
        """-> (envoyer « on » maintenant ?, relance expirée ?). Un envoi toutes
        les VOICE_RELAUNCH_PERIOD_S jusqu'à la confirmation (note_state) ou l'expiration (T123).
        `held` (vitesse tenue nulle, 28/11 : fader à 0, panne `speed` à 0) : aucun
        envoi — route_driver renaît à la vitesse de son launch, un « on » le ferait
        rouler au-dessus de la vitesse tenue ; la salve expire comme d'habitude.
        `corps_mort` (T123, 15/12 : route_driver tué, pas encore rené) : les « on »
        partiraient dans le vide et la salve expirait avant la renaissance — aucun
        envoi, aucune expiration, l'horloge de confirmation repart ; la salve complète
        part à la renaissance. Testé AVANT l'expiration et avant `held`. Attente BORNÉE
        (relecture adverse du 15/12 : un « on » 200 s après le « go », sur un état figé) :
        VOICE_RELAUNCH_ATTENTE_MAX_S après l'ARMEMENT, la salve expire."""
        if self._relaunch_since is None:
            return False, False
        if corps_mort:
            if now_s - self._relaunch_armed_at >= VOICE_RELAUNCH_ATTENTE_MAX_S:
                self._cancel_relaunch()
                return False, True
            self._relaunch_since = now_s
            self._relaunch_last = None
            return False, False
        if now_s - self._relaunch_since >= VOICE_RELAUNCH_CONFIRM_S:
            self._cancel_relaunch()
            return False, True
        if held:
            return False, False
        if self._relaunch_last is None or now_s - self._relaunch_last >= VOICE_RELAUNCH_PERIOD_S:
            self._relaunch_last = now_s
            return True, False
        return False, False

    def fin_de_seance(self) -> bool:
        """Abort / fin de séance : annule la salve de relance -> True s'il y en avait une.
        L'arrêt vocal est GARDÉ, avec sa vitesse et son origine (lot S1, M2) : le « go » de
        David qui suit la rend (« resume »)."""
        relaunching = self._relaunch_since is not None
        self._cancel_relaunch()
        return relaunching

    def _cancel_relaunch(self) -> None:
        self._relaunch_since = None
        self._relaunch_armed_at = None
        self._relaunch_last = None


# Issues de route_goto_result qui sont un ABANDON par route_driver lui-même (goto.py, `_end(ABORTED,
# …)`), pas une décision de quelqu'un : seules elles autorisent le rejoin d'un go retenu sur un
# `off`. Les autres raisons (« route_off », « route_on », « cancel », « goto_suivant ») viennent
# d'une commande. NB : « odom_stale » n'est pas une issue (goto.py tient zéro et attend).
GOTO_ABANDONS = ("timeout", "stalled", "max_travel", "off_track", "too_far")


class GotoPolicy:
    """La manœuvre « aller voir » que NOUS avons ordonnée — logique PURE.
    Sert à trois choses :
     - journaliser son issue d'après l'état LATCHÉ de route_driver :
       « arrived » -> goto_arrived ; « goto » puis « off » -> goto_cancelled
       (par notre cancel : stop, abort) ou goto_abort (route_driver l'a
       abandonnée seul : délai, distance — la raison est dans son log) ;
     - autoriser la REPRISE (« go », fader) d'un Didier arrêté par elle :
       rejoin_allowed, qui ne vaut JAMAIS contre un `off` de David, connu par l'ordre ou par
       sa seule cause (arrivé, elle vaut même si la manœuvre n'est plus « la nôtre », T262) ;
     - lever l'ambiguïté de la cause latchée : « cmd » peut dater d'un `off`
       de David suivi d'un `on` ; un état « off » qui SUIT notre manœuvre
       n'est pas un `off` de David (off_by_david).
    La manœuvre cesse d'être « la nôtre » (release) dès que David reprend la
    main (commande `route` on/off vue), que la route repart (état « on »),
    ou qu'une cause est publiée (route_driver la publie au boot et à CHAQUE
    `off` par commande : un `off` qui nous aurait échappé tombe ici).

    GO DIFFÉRÉ (S2c, 2e relecture adverse du 28/11) : pendant le pivot d'une LUBIE (un
    `tourner_vers` d'origine « didier »), un « go » qui ne lève rien (« deja_en_marche ») n'est
    plus perdu. Il est retenu (differer_go) et le node fait rejoin dès l'issue du pivot
    (arrived, ou off après goto). Deux cas : le go de David pendant le pivot (avant : avalé,
    le pivot finissait `arrived` et plus rien ne relançait), et la course à l'arrivée (le go
    de reprise du sélecteur, parti sur SON `arrived`, traité ici avant le nôtre). Le go retenu
    tombe à tout ce qui retire la manœuvre (stop, cancel, abort, commande `route`, cause,
    nouvelle manœuvre, fin de séance) : jamais de relance contre un arrêt posé après lui.
    Sur un `off` (3e relecture adverse, 28/11), le rejoin n'a lieu que si l'ISSUE de la
    manœuvre (route_goto_result, même `name`) est CONNUE et est un abandon de route_driver
    (GOTO_ABANDONS) ; issue pas encore reçue : on l'attend ; autre issue (« route_off » d'un
    Route OFF de David dont ni la commande ni la cause ne nous sont encore parvenues,
    « cancel », inconnue) : le go retenu tombe."""

    def __init__(self):
        self._name: str | None = None
        self._pivot_lubie = False           # pivot d'une lubie, ou halte d'un bug joué (go différé permis)
        self._go_differe: str | None = None  # origine du « go » retenu, None = aucun
        self._issue: str | None = None      # raison de route_goto_result pour NOTRE manœuvre
        self._seen_goto = False
        self._cancel_by: str | None = None
        self._arrival_speed: float | None = None
        self._cause_lue = False             # première cause reçue ? (latchée : elle peut être ancienne)
        self._off_par_cause = False         # cause « cmd » publiée depuis la dernière manœuvre acceptée

    @property
    def owned(self) -> str | None:
        """Nom de l'objet de la manœuvre ordonnée, None si aucune."""
        return self._name

    def accept(self, name: str, *, pivot_lubie: bool = False) -> None:
        """`pivot_lubie` : la manœuvre est le pivot d'une lubie du sélecteur, ou la halte avant un bug
        joué (cf. GO DIFFÉRÉ)."""
        self._reset(name)
        self._pivot_lubie = pivot_lubie
        self._off_par_cause = False

    def cancel(self, by: str) -> None:
        """Nous envoyons « cancel » (stop vocal, abort) : l'issue sera goto_cancelled."""
        self._go_differe = None
        if self._name is not None and self._cancel_by is None:
            self._cancel_by = by

    @property
    def go_differe(self) -> str | None:
        return self._go_differe

    def differer_go(self, origine: str, latched_state: str | None) -> bool:
        """« go » sans effet (« deja_en_marche ») reçu PENDANT le pivot d'une lubie : retenu
        -> True. Ailleurs (aller voir, tour, gestes de David) : rien ne change -> False."""
        if self._name is None or not self._pivot_lubie or latched_state != "goto":
            return False
        self._go_differe = origine
        return True

    def oublier_go_differe(self) -> str | None:
        """Un « stop » est arrivé après le go retenu : il tombe -> son origine, ou None."""
        go, self._go_differe = self._go_differe, None
        return go

    def note_result(self, payload) -> None:
        """route_goto_result reçu : retient la raison de l'issue de NOTRE manœuvre (même `name`)."""
        if self._name is not None and isinstance(payload, dict) and payload.get("name") == self._name:
            reason = payload.get("reason")
            self._issue = reason if isinstance(reason, str) else "illisible"

    def go_differe_du(self, latched_state: str | None, off_by_cmd: bool) -> str | None:
        """Issue du pivot vue (état latché, ou route_goto_result) : -> origine du go retenu si le
        rejoin est permis MAINTENANT (il est alors consommé), sinon None. `arrived` suffit ;
        `off` exige une issue connue d'abandon (GOTO_ABANDONS), sinon il attend l'issue ou, si
        elle n'en est pas une, fait tomber le go retenu."""
        if self._go_differe is None or not self.rejoin_allowed(latched_state, off_by_cmd):
            return None
        if latched_state == "off":
            if self._issue is None:
                return None                      # l'issue de cet off n'est pas encore arrivée
            if self._issue not in GOTO_ABANDONS:
                self.oublier_go_differe()        # Route OFF de David, cancel, inconnue
                return None
        return self.oublier_go_differe()

    def release(self) -> None:
        self._reset(None)

    def _reset(self, name: str | None) -> None:
        self._name = name
        self._pivot_lubie = False
        self._go_differe = None
        self._issue = None
        self._seen_goto = False
        self._cancel_by = None
        self._arrival_speed = None

    def note_state(self, state: str, speed_in_effect: float):
        """État latché de route_driver -> (type, payload) à journaliser, ou None."""
        if self._name is None:
            return None
        if state == "goto":
            self._seen_goto = True
            return None
        if state == "arrived":
            self._seen_goto = False
            # Référence de la reprise au fader : la vitesse en vigueur à l'arrivée.
            self._arrival_speed = speed_in_effect
            return "goto_arrived", {"name": self._name}
        if state == "off" and self._seen_goto:
            self._seen_goto = False
            if self._cancel_by is not None:
                return "goto_cancelled", {"name": self._name, "by": self._cancel_by}
            return "goto_abort", {"name": self._name}
        if state == "on":
            self.release()
        return None

    def note_route_cmd(self, cmd: str):
        """Commande `route` vue (David, page, notre salve) : la manœuvre n'est
        plus la nôtre. -> (type, payload) si elle était en cours, sinon None."""
        if self._name is None or cmd not in ("on", "off"):
            return None
        event = None
        if self._seen_goto:
            event = "goto_cancelled", {"name": self._name, "by": f"route_{cmd}"}
        self.release()
        return event

    def note_cause(self, cause: str | None = None) -> None:
        """Cause lue. « cmd » : David vient de couper la route, même si ni l'ordre ni l'état « off » ne sont encore
        lus ; plus de reprise jusqu'à la prochaine manœuvre acceptée. Une Route ON n'a rien à effacer : elle met la
        route à « on », et seule une manœuvre acceptée ramène « arrived » ; lue ici avant un `off` qui la suit, elle
        rendrait la reprise contre lui. La toute première cause est la latchée du démarrage : elle ne dit rien de neuf."""
        self.release()
        self._off_par_cause = self._off_par_cause or (cause == "cmd" and self._cause_lue)
        self._cause_lue = True

    def rejoin_allowed(self, latched_state: str | None, off_by_cmd: bool) -> bool:
        """« go » / fader peuvent-ils relancer la route ? Seulement si Didier est arrêté par une manœuvre
        et qu'aucun `off` de David n'a été vu depuis. « arrived » suffit : nous seuls en ordonnons, même
        si une Route ON lue en retard nous a retiré celle-ci (T262). « off » : il faut que ce soit la NÔTRE.
        Un `off` connu par sa seule cause compte aussi (note_cause)."""
        if off_by_cmd or self._off_par_cause:
            return False
        return latched_state == "arrived" or (latched_state == "off" and self._name is not None)

    def off_by_david(self, latched_state: str | None, cause: str | None, off_by_cmd: bool) -> bool:
        """Refus « route_off_by_david » (spec §3) : `off` vu sur `route`, ou
        état latché « off » de cause « cmd » qui ne fait pas suite à notre
        manœuvre. Route « on », « goto », « arrived » : jamais refusé."""
        if off_by_cmd:
            return True
        return latched_state == "off" and cause == "cmd" and self._name is None

    def fader_rejoins(self, value: float, latched_state: str | None, off_by_cmd: bool) -> bool:
        """Consigne EXTERNE du fader pendant que Didier est ARRIVÉ devant
        l'objet : un geste (fader_moved, même seuil que la fermeture des
        lubies) vers une vitesse > 0 relance la route (spec §1 « ou curseur »)."""
        if latched_state != "arrived" or not self.rejoin_allowed(latched_state, off_by_cmd):
            return False
        if self._arrival_speed is None or value <= 0.0:
            return False
        return fader_moved(value, self._arrival_speed)
