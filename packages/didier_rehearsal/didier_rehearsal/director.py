"""Ordonnanceur du régisseur — machine à états PURE : tick(now_s) -> actions.

Garanties (testées) :
 - une panne démarre à son instant, s'arrête à instant + durée (ou tout de
   suite si ponctuelle) ; JAMAIS au-delà de FAULT_MAX_DURATION_S (déjà borné
   au chargement, re-borné ici par sécurité) ;
 - deux pannes sur la même CIBLE ne se chevauchent pas : la seconde est
   SAUTÉE (action "skip"), jamais empilée ;
 - abort() arrête tout ce qui est actif, en une fois — et AVANT start() ne
   fait RIEN (un STOP égaré ne doit pas tuer la séance qui n'a pas commencé) ;
 - close_active() termine sur-le-champ la panne active d'une cible (fermeture
   d'une lubie au fader par David) ;
 - la fin du scénario (duration_s) arrête tout ce qui reste actif ;
 - un déclencheur POI (t_s None) ne part QUE par trigger(), une seule fois ;
   jamais atteint -> « skipped » à la fin (ou à l'abort), comme un pending.
Le node exécute les actions ; ce module ne touche à rien. messages() donne,
pour les types purement messagers du lot R3, les messages EXACTS à publier
(contrats partagés avec chat_node, gravés par test). speed_factor /
speed_in_effect / fader_moved : la vitesse de cheminement telle que le
régisseur la raisonne (rendue à la fin, référence de la fermeture au fader).
VoiceMove (lot I1) : les ordres de marche demandés par Didier (« go » /
« stop »), décidés ici, exécutés par le node via route / route_speed ; lot S1
(25/11) : chacun porte son ORIGINE, et hors séance seule la marche de David
s'applique. Director(jeu=True), le défaut depuis L5-3 (lot S1) : les lubies du
scénario ne partent pas quand le sélecteur de jeu tourne (« skip », raison « jeu »).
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
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

from theatre_contrats import stringtime
from theatre_contrats.chat_move import CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER, CHAT_MOVE_PAUSE

from didier_rehearsal.contracts import (CHAT_FAULT_TOPIC, EXTERNAL_SPEED_DELTA, FAULT_MAX_DURATION_S,
                                       FORWARD_MAX_M, FORWARD_MIN_M, GOTO_DIDIER_RAYON_M, GOTO_EMPRISE_INCONNUE_M,
                                       GOTO_MARGE_M, GOTO_MAX_DISTANCE_M, GOTO_STANDOFF_M, INSTRUCTION_TOPIC,
                                       ROUTE_CMD_TOPIC, ROUTE_SPEED_TOPIC, ROUTE_STATE_CAUSES, ROUTE_STATES, TOUR_SENS, TOUR_SENS_DEFAUT,
                                       TOUR_CLEARANCE_M, TURN_DEG_COMPAT, TURN_MAX_DEG)
from didier_rehearsal.goto import forward_name, tour_name, turn_name
from didier_rehearsal.route import Tour, wrap_angle, yaw_from_quaternion
from didier_rehearsal.scenario import Fault, Scenario


@dataclass(frozen=True)
class Action:
    kind: str     # "start" | "stop" | "skip" | "end"
    fault: Fault | None
    t_s: float
    reason: str | None = None   # pourquoi un « skip » (None = cible occupée, la règle historique)


# Raison du « skip » d'une lubie du scénario quand le sélecteur de jeu tourne (lot S1).
SKIP_LUBIE_JEU = "jeu"


class Director:
    def __init__(self, scenario: Scenario, *, jeu: bool = True):
        """`jeu` (lot S1, 25/11, spec-S1 §3) : le sélecteur de jeu tourne (vrai par défaut depuis L5-3) — il a
        SES lubies ; celles du scénario sont SAUTÉES à leur échéance (« skip », raison
        SKIP_LUBIE_JEU) : un seul mécanisme de lubies. Les autres pannes ne changent pas."""
        self.scenario = scenario
        self.jeu = jeu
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
        """Panne active sur `target`, ou None (mouvement à la voix : y a-t-il
        une lubie à fermer sur la cible `speed` ?)."""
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

    def close_active(self, target: str, now_s: float, only_type: str = "lubie") -> List[Action]:
        """Termine TOUT DE SUITE la panne active sur `target` si elle est du
        type `only_type` (-> [stop]) ; sinon, ou si la cible est libre : [].
        Usage : David bouge le fader pendant une lubie -> elle se ferme ; une
        batterie faible (speed, même cible) ne se ferme PAS au fader."""
        fid = self._active_targets.get(target)
        if fid is None:
            return []
        fault = next(f for f in self.scenario.faults if f.id == fid)
        if fault.type != only_type:
            return []
        return [self._stop(fid, now_s)]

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
        est occupée, jamais empilée, ou si c'est une lubie et que le jeu tourne
        (lot S1). Dans tous les cas elle quitte « pending »."""
        if self.jeu and f.type == "lubie":
            self._status[f.id] = "skipped"
            return [Action("skip", f, now_s, reason=SKIP_LUBIE_JEU)]
        if f.target in self._active_targets:
            self._status[f.id] = "skipped"
            return [Action("skip", f, now_s)]
        self._status[f.id] = "active"
        actions = [Action("start", f, now_s)]
        dur = min(f.duration_s, FAULT_MAX_DURATION_S[f.type])
        if dur <= 0.0:
            # Ponctuelle : start et stop dans le même tick.
            actions.append(self._stop(f.id, now_s))
        else:
            self._active_targets[f.target] = f.id
            self._stop_at[f.id] = start_rel + dur
        return actions

    def trigger(self, poi_name: str, now_s: float) -> List[Action]:
        """Événement « enter » d'un POI : démarre les déclencheurs `t: poi` de
        ce POI encore pending, avec la même exclusion par cible que tick()
        (arrêts échus d'abord, pour ne pas sauter une lubie à 50 ms d'une
        cible libérée). UN SEUL déclenchement par séance, PAS de seconde
        chance : sauté pour cible occupée, il passe « skipped » ; un 2e enter
        (Didier repoussé en arrière par la télécommande) ne rejoue rien — la
        lubie est liée au PASSAGE devant l'objet, pas à l'objet.
        Avant start / après la fin : rien (le déclencheur reste pending)."""
        if not self._started or self._ended:
            return []
        rel = now_s - self._t0
        if rel >= self.scenario.duration_s:
            return []   # le prochain tick clôt le scénario et le saute
        actions = self._due_stops(rel, now_s)
        for f in self.scenario.faults:
            if f.trigger_poi == poi_name and self._status[f.id] == "pending":
                actions.extend(self._begin(f, now_s, rel))
        return actions

    def skip_poi(self, poi_name: str, only_type: str = "lubie") -> List[str]:
        """Saute (« skipped », définitif) les déclencheurs `t: poi` de ce POI
        encore pending et du type `only_type` -> leurs ids. Lot M1 : la lubie
        de l'objet qu'on VA VOIR ne part pas (son « enter » arrive pendant
        l'approche, standoff < rayon) — Didier joue l'objet lui-même à
        l'arrivée. Hors séance : rien (comme trigger)."""
        if not self._started or self._ended:
            return []
        ids = [f.id for f in self.scenario.faults
               if f.trigger_poi == poi_name and f.type == only_type and self._status[f.id] == "pending"]
        for fid in ids:
            self._status[fid] = "skipped"
        return ids

    def tick(self, now_s: float) -> List[Action]:
        if not self._started or self._ended:
            return []
        rel = now_s - self._t0
        # 1. arrêts dus (avant les démarrages : libère les cibles)
        actions = self._due_stops(rel, now_s)
        # 2. démarrages dus — les déclencheurs POI (t_s None) ne partent que par trigger()
        for f in self.scenario.faults:
            if f.t_s is None or self._status[f.id] != "pending" or rel < f.t_s:
                continue
            actions.extend(self._begin(f, now_s, f.t_s))
        # 3. fin de scénario
        if rel >= self.scenario.duration_s:
            for fid in list(self._active_targets.values()):
                actions.append(self._stop(fid, now_s))
            for fid, st in self._status.items():
                if st == "pending":
                    self._status[fid] = "skipped"
            self._ended = True
            actions.append(Action("end", None, now_s))
        return actions


MESSAGE_TYPES = ("instruction", "lubie", "chat")

# Sentinelle de messages() : restore_value non fourni -> `restore` du scénario
# (dernier recours, rétro-compatible). None, lui, veut dire « ne rien rendre ».
SCENARIO_RESTORE = object()


def messages(f: Fault, kind: str, lubie_text: str = "",
             restore_value=SCENARIO_RESTORE) -> List[Tuple[str, str]]:
    """-> [(topic, payload StringTime)] d'un « start »/« stop » pour les types
    MESSAGE_TYPES. Pur : le node publie, rien d'autre. `lubie_text` = consigne
    RÉSOLUE de la lubie (texte du scénario ou champ `lubie` du POI).
    `restore_value` = vitesse rendue au stop d'une lubie stop=true : le node
    passe la vitesse EN VIGUEUR (speed_in_effect), ou None quand la lubie est
    fermée AU FADER (David vient de fixer la vitesse : pas de route_speed).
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
    if f.type == "lubie":
        if kind == "start":
            out = [(INSTRUCTION_TOPIC, json.dumps(lubie_text, ensure_ascii=False))]
            if p["stop"]:
                # Didier s'arrête devant l'objet : la télécommande (prio 100), le
                # fader ou l'expiration le font repartir.
                out.append((ROUTE_SPEED_TOPIC, "0"))
            return out
        out = [(INSTRUCTION_TOPIC, json.dumps(""))]
        # On ne rend la vitesse QUE si on l'a prise : une lubie stop=false ne
        # doit pas écraser le fader de David en finissant.
        value = p["restore"] if restore_value is SCENARIO_RESTORE else restore_value
        if p["stop"] and value is not None:
            out.append((ROUTE_SPEED_TOPIC, json.dumps(value)))
        return out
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
    d'un speed / d'une lubie — rendre le restore figé du scénario écrasait le
    fader de David — et elle sert de référence à la fermeture au fader."""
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


def vitesse_tenue(*, arret_vocal: bool, lubie_stop: bool, panne_speed: float | None,
                  en_vigueur: float | None) -> float | None:
    """Vitesse que le régisseur TIENT sur route_speed en ce moment (relance sous arrêt,
    28/11) : 0 sous un arrêt vocal (quelle que soit son origine) ou une lubie stop active ;
    sinon, sous une panne `speed` active, le MIN de sa valeur et de la vitesse en vigueur (le
    plus prudent gagne : un fader de David plus récent et plus bas n'est jamais écrasé,
    relecture du 28/11) ; sinon la vitesse en vigueur (fader, sinon vitesse du launch) ; None
    si elle est inconnue (jamais de vitesse inventée).
    Un route_driver qui renaît repart à la vitesse de SON launch, pas à celle-ci : le
    régisseur la rétablit, et ne rallume jamais la route tant qu'elle vaut 0."""
    if arret_vocal or lubie_stop:
        return 0
    if panne_speed is not None:
        return panne_speed if en_vigueur is None else min(panne_speed, en_vigueur)
    return en_vigueur


@dataclass
class Reenable:
    fault_id: str
    not_before_s: float
    deadline_s: float
    last_sent_s: float | None = None
    held: bool = False   # déjà retenue par un arrêt (journalisé une fois)


class ReenablePolicy:
    """Relance de la route après un `kill` de route_driver — logique PURE, en
    BOUCLE FERMÉE (revue du 08/10 + bug vécu le même jour). Règles :
     - on n'arme une relance QUE si la route était ON au moment du kill
       (état latché `route_state` OU commande `route on` vue) ;
     - tout ordre `off` arrivé depuis l'ANNULE — jamais de « route on » contre
       l'ordre de David ;
     - une fois `min_delay_s` passé et le consommateur prêt, `due()` demande
       d'envoyer « on » puis de RÉ-ESSAYER toutes les `retry_s` : un message
       DDS unique peut se perdre pendant que les deux bouts se découvrent
       (vécu : « on » publié 300 ms après le respawn, jamais reçu) ;
     - la relance n'est CONFIRMÉE que par l'état latché « on » reçu après
       `not_before` (note_state) — c'est seulement là qu'on journalise
       route_reenable ; passé `max_delay_s` sans confirmation, elle EXPIRE et
       le journal le dit ;
     - SOUS UN ARRÊT (relecture adverse du 28/11 : STOP de David, reboot, la
       relance rallumait la route et route_driver renaissait à la vitesse de
       son launch — Didier roulait sous le verrou de David) : tant que le node
       appelle hold() (vitesse tenue nulle), rien ne part et rien n'expire ;
       l'échéance glisse et la relance part à la LEVÉE de l'arrêt (le « go »
       de David pour un arrêt de David) ;
     - abort() vide tout.
    """

    def __init__(self, *, min_delay_s: float = 6.0, max_delay_s: float = 30.0, retry_s: float = 1.0):
        self.min_delay_s = float(min_delay_s)
        self.max_delay_s = float(max_delay_s)
        self.retry_s = float(retry_s)
        self._route_on = False
        # Le dernier ordre vu sur `route` est-il un `off` (David, page, STOP
        # contenus) ? CEINTURE de la cause latchée ci-dessous (revue I1) : un
        # `off` peut échapper à l'écoute et un régisseur relancé l'oublie,
        # mais quand il a été vu, il interdit la relance vocale même après
        # un reboot. Inchangé par note_state.
        self._off_by_cmd = False
        # BRETELLES (revue I1, 22/10) : état et cause LATCHÉS publiés par
        # route_driver (None = jamais reçus). Seuls « off » + « boot » (route
        # éteinte par un respawn) autorisent la relance vocale.
        self._latched_state: str | None = None
        self._cause: str | None = None
        self._pending: List[Reenable] = []
        # Relances rendues inutiles par un « on » venu d'ailleurs AVANT tout envoi de notre
        # part (relecture du 28/11 : jamais de route_reenable quand rien n'est parti).
        self._superseded: List[str] = []

    @property
    def route_on(self) -> bool:
        return self._route_on

    @property
    def off_by_cmd(self) -> bool:
        return self._off_by_cmd

    @property
    def cause(self) -> str | None:
        return self._cause

    @property
    def latched_state(self) -> str | None:
        return self._latched_state

    def note_cause(self, cause) -> None:
        """Cause latchée de l'état (route_state_cause) ; valeur hors
        ROUTE_STATE_CAUSES ignorée (la dernière connue tient)."""
        if cause in ROUTE_STATE_CAUSES:
            self._cause = cause

    def voice_relaunch_refusal(self) -> str | None:
        """La voix (« go ») peut-elle relancer la route ? -> None si oui,
        sinon la raison du refus. Seulement si l'état latché est « off » ET
        sa cause latchée « boot » (respawn), et qu'aucun `off` n'a été vu sur
        `route` : jamais de « route on » vocal contre l'ordre de David."""
        if self._off_by_cmd or self._cause == "cmd":
            return "route_off_par_david"
        if self._cause is None:
            return "cause_inconnue"
        if self._latched_state != "off":
            return "etat_inconnu"
        return None

    def voice_may_relaunch(self) -> bool:
        return self.voice_relaunch_refusal() is None

    def note_state(self, state: str, now_s: float) -> List[str]:
        """État latché de route_driver. « on » reçu après not_before CONFIRME
        les relances en attente (-> leurs ids). « off » (route_driver respawné
        qui démarre éteint) n'annule RIEN. « goto » / « arrived » (lot M1) :
        mémorisés, la route n'est PAS on (un kill pendant une manœuvre n'arme
        aucune relance : Didier reste arrêté)."""
        if state not in ROUTE_STATES:
            return []
        self._latched_state = state
        self._route_on = state == "on"
        if state != "on":
            return []
        due = [r for r in self._pending if now_s >= r.not_before_s]
        self._pending = [r for r in self._pending if now_s < r.not_before_s]
        # Confirmée = NOUS avons envoyé « on » ; sinon la route a été rallumée par un autre
        # (David) : la relance tombe, sans route_reenable (pop_superseded la dit).
        self._superseded += [r.fault_id for r in due if r.last_sent_s is None]
        return [r.fault_id for r in due if r.last_sent_s is not None]

    def pop_superseded(self) -> List[str]:
        """Ids des relances tombées sur un « on » qu'elles n'avaient pas envoyé (note_state)."""
        ids, self._superseded = self._superseded, []
        return ids

    def note_route_cmd(self, cmd: str) -> None:
        """Commande vue sur `route` : seul un `off` ANNULE les relances."""
        if cmd == "on":
            self._route_on = True
            self._off_by_cmd = False
        elif cmd == "off":
            self._route_on = False
            self._off_by_cmd = True
            self._pending.clear()

    def arm(self, fault_id: str, now_s: float) -> bool:
        """-> True si une relance est armée (route ON au moment du kill)."""
        if not self._route_on:
            return False
        self._pending.append(Reenable(fault_id, now_s + self.min_delay_s, now_s + self.max_delay_s))
        return True

    def abort(self) -> List[str]:
        ids = [r.fault_id for r in self._pending]
        self._pending.clear()
        return ids

    def pending(self) -> List[str]:
        return [r.fault_id for r in self._pending]

    def hold(self, now_s: float) -> List[str]:
        """Appelé À LA PLACE de due() tant que la vitesse tenue est nulle : aucun envoi,
        aucune expiration ; chaque échéance est repoussée à au moins
        now + (max_delay_s - min_delay_s), le temps de confirmer une fois l'arrêt levé.
        -> ids retenus pour la PREMIÈRE fois (le journal le dit une fois)."""
        fresh = []
        for r in self._pending:
            r.deadline_s = max(r.deadline_s, now_s + self.max_delay_s - self.min_delay_s)
            if not r.held:
                r.held = True
                fresh.append(r.fault_id)
        return fresh

    def due(self, now_s: float, ready: bool) -> tuple:
        """-> (envoyer « on » maintenant ?, ids expirés). Envoi au plus tous
        les retry_s tant qu'une relance due n'est pas confirmée."""
        expired = [r.fault_id for r in self._pending if now_s >= r.deadline_s]
        self._pending = [r for r in self._pending if now_s < r.deadline_s]
        send = False
        if ready:
            for r in self._pending:
                if now_s >= r.not_before_s and (r.last_sent_s is None or now_s - r.last_sent_s >= self.retry_s):
                    send = True
                    r.last_sent_s = now_s
        return send, expired


# --- Mouvement à la voix (lot I1, 22/10, étude §13.11) ------------------------------

# Anti-rebond : un ordre IDENTIQUE au précédent reçu il y a moins de ce délai
# est ignoré (le LLM peut redire « go » au tour suivant, une salve de test
# peut doubler un message).
VOICE_MOVE_DEBOUNCE_S = 2.0
# Relance vocale de la route : salve de VOICE_RELAUNCH_SENDS « on » espacés
# de VOICE_RELAUNCH_PERIOD_S (un message DDS unique peut se perdre, vécu le
# 08/10), confirmée SEULEMENT par l'état latché « on » ; sans confirmation
# VOICE_RELAUNCH_CONFIRM_S après le premier envoi, elle EXPIRE (journalisé).
VOICE_RELAUNCH_SENDS = 3
VOICE_RELAUNCH_PERIOD_S = 0.5
VOICE_RELAUNCH_CONFIRM_S = 3.0

VOICE_COMMANDS = ("go", "stop")
VOICE_ORIGINES = (CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER)


@dataclass(frozen=True)
class VoiceDecision:
    # "close_lubie" | "resume" | "relaunch" | "hold" | "ignored" ; lot M1 :
    # "rejoin" (« go » après une manœuvre, rien d'autre à lever) | "goto"
    # (acceptation d'un « aller voir », cf. accept_goto)
    effect: str
    reason: str | None = None    # pourquoi « ignored »
    speed: float | None = None   # route_speed à publier (hold : 0, resume : vitesse d'avant)
    # Lot M1 : en PLUS de l'effet, relancer la route (salve « on », comme
    # relaunch) — « go » après une manœuvre « aller voir » terminée.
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
     - RÈGLE GÉNÉRALE (défaut trouvé en sim le 22/10 : une lubie qui finissait
       par sa durée rendait la vitesse et Didier repartait contre l'ordre de
       David) : tant qu'un ARRÊT VOCAL est posé, le régisseur ne publie
       JAMAIS de vitesse non nulle, sauf par « go » (voix) ou levée au fader
       (David). Le node l'applique aux lubies et aux pannes `speed` ;
     - « stop » : route_speed 0 TOUJOURS republié (idempotent, revue I1 :
       un 0 perdu ou écrasé ne doit pas rendre « stop » inopérant). Pose
       TOUJOURS l'ARRÊT VOCAL s'il n'y en a pas, même pendant une lubie stop
       (qui reste intacte) — vitesse retenue = vitesse en vigueur, jamais
       notre propre 0 ; la vitesse déjà retenue n'est jamais écrasée. Annule
       une relance vocale en cours ;
     - « go », dans cet ordre : lubie active -> la fermer (closed_by
       « voix ») ; sans arrêt vocal, la lubie rend la vitesse EN VIGUEUR ;
       avec un arrêt vocal, il est levé aussi et `speed` porte l'UNIQUE
       vitesse à publier, min(retenue, en vigueur) ; sinon arrêt vocal -> rendre
       la vitesse retenue (jamais plus que la vitesse en vigueur) ; sinon
       route OFF -> relance « route on » si `relaunch_refusal` est None (état
       latché off + cause latchée boot), sinon ignoré avec cette raison
       (« route_off_par_david », « cause_inconnue », « etat_inconnu ») ;
       sinon « deja_en_marche ». Jamais de vitesse inventée ;
     - lot M1 : `rejoin` (le node le calcule par GotoPolicy.rejoin_allowed :
       Didier arrêté par une manœuvre que nous avons ordonnée, jamais contre
       un `off` de David) -> « go » relance AUSSI la route (salve), en plus
       de la lubie fermée / de l'arrêt vocal levé ; seul, effet « rejoin » ;
     - le fader reste maître : une consigne externe qui s'écarte de plus de
       EXTERNAL_SPEED_DELTA de la vitesse retenue LÈVE l'arrêt vocal sans
       rien publier (le node ferme aussi une lubie stop active). Abort et fin
       de séance le GARDENT (lot S1, M2 : avant, ils le levaient en silence et
       le « go » de David qui suivait ne trouvait plus de vitesse à rendre —
       Didier restait planté) ; ils n'annulent que la salve de relance
       (fin_de_seance). Le scénario (lubie, `speed`) ne le lève JAMAIS.
    """

    def __init__(self, *, debounce_s: float = VOICE_MOVE_DEBOUNCE_S):
        self.debounce_s = float(debounce_s)
        self._last: Tuple[str, float] | None = None   # (ordre, instant) du dernier ordre valide
        self._hold_before: float | None = None        # vitesse retenue par l'arrêt vocal, None = pas d'arrêt
        self._hold_origine: str | None = None         # qui l'a posé (VOICE_ORIGINES), None = pas d'arrêt
        self._relaunch_since: float | None = None     # premier envoi de la salve, None = pas de relance
        self._relaunch_sent = 0
        self._relaunch_last: float | None = None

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

    def decide(self, cmd, now_s: float, *, lubie_active: bool,
               route_on: bool, relaunch_refusal: str | None,
               speed_in_effect: float, rejoin: bool = False,
               origine: str | None = CHAT_MOVE_ORIGINE_DAVID) -> VoiceDecision:
        """Décide l'effet d'un ordre et met l'état à jour (arrêt vocal posé
        ou levé, salve de relance armée). `lubie_active` : une lubie tient la
        cible `speed`. `origine` : celle de chat_move.lire_chat_move (None =
        inconnue). Le node exécute : close_lubie -> close_active +
        fermeture « voix » (+ `speed` publiée seule si non None) ; hold /
        resume -> route_speed `speed` ; relance -> relaunch_due()."""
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
        if (cmd == "go" and self._last is not None and self._last[0] == "go"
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
            # 0 entier : même texte « 0 » que l'arrêt d'une lubie.
            return VoiceDecision("hold", speed=0)
        if rejoin:
            self._arm_relaunch(now_s)
        if lubie_active:
            if self._hold_before is None:
                return VoiceDecision("close_lubie", rejoin=rejoin)
            # Lubie ET arrêt vocal : les deux tombent, UNE seule vitesse part.
            speed = min(self.release_hold(), speed_in_effect)
            return VoiceDecision("close_lubie", speed=speed, rejoin=rejoin)
        if self._hold_before is not None:
            # Jamais plus vite que la vitesse en vigueur : le jitter du boîtier
            # (sous le seuil, donc arrêt maintenu) a pu la baisser un peu.
            speed = min(self.release_hold(), speed_in_effect)
            return VoiceDecision("resume", speed=speed, rejoin=rejoin)
        if rejoin:
            return VoiceDecision("rejoin", rejoin=True)
        if not route_on:
            if relaunch_refusal is not None:
                return VoiceDecision("ignored", relaunch_refusal)
            self._arm_relaunch(now_s)
            return VoiceDecision("relaunch")
        return VoiceDecision("ignored", "deja_en_marche")

    def accept_goto(self, *, lubie_active: bool, speed_in_effect: float) -> VoiceDecision:
        """« Aller voir » ACCEPTÉ par le régisseur (lot M1, spec §3) : comme un
        « go » pour ce qui retient Didier — l'arrêt vocal est levé avec la
        MÊME vitesse que « go » (min(retenue, en vigueur) : jamais au-dessus
        du fader ni d'une panne batterie) et une lubie active est fermée
        (« close_lubie », closed_by « voix ») ; sinon effet « goto ». Une salve
        de relance en vol est ANNULÉE : son « route on » abandonnerait la
        manœuvre. Pas d'anti-rebond ; l'origine est jugée AVANT (geste_refuse :
        un geste « didier » n'arrive ici ni hors séance ni sous un arrêt de David)."""
        self._cancel_relaunch()
        speed = None
        if self._hold_before is not None:
            speed = min(self.release_hold(), speed_in_effect)
        return VoiceDecision("close_lubie" if lubie_active else "goto", speed=speed)

    def arm_relaunch(self, now_s: float) -> None:
        """Arme la salve de relance (reprise au fader après une manœuvre, lot M1)."""
        self._arm_relaunch(now_s)

    def _arm_relaunch(self, now_s: float) -> None:
        if self._relaunch_since is None:
            self._relaunch_since = now_s
            self._relaunch_sent = 0
            self._relaunch_last = None

    def release_hold(self) -> float | None:
        """Lève l'arrêt vocal (et oublie son origine) SANS rien publier -> la vitesse qu'il
        retenait (None s'il n'y en avait pas). Seul point qui lève : go, geste accepté, fader,
        et le node si le « 0 » d'un « stop » n'a pas pu partir."""
        held, self._hold_before, self._hold_origine = self._hold_before, None, None
        return held

    def fader(self, value: float) -> bool:
        """Consigne route_speed EXTERNE : -> True si elle LÈVE l'arrêt vocal
        (geste de David, même seuil que la fermeture d'une lubie au fader).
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

    def relaunch_due(self, now_s: float, held: bool = False) -> Tuple[bool, bool]:
        """-> (envoyer « on » maintenant ?, relance expirée ?). Au plus
        VOICE_RELAUNCH_SENDS envois, espacés de VOICE_RELAUNCH_PERIOD_S.
        `held` (vitesse tenue nulle, 28/11 : fader à 0, panne `speed` à 0) : aucun
        envoi — route_driver renaît à la vitesse de son launch, un « on » le ferait
        rouler au-dessus de la vitesse tenue ; la salve expire comme d'habitude."""
        if self._relaunch_since is None:
            return False, False
        if now_s - self._relaunch_since >= VOICE_RELAUNCH_CONFIRM_S:
            self._cancel_relaunch()
            return False, True
        if held:
            return False, False
        if self._relaunch_sent < VOICE_RELAUNCH_SENDS and (
                self._relaunch_last is None or now_s - self._relaunch_last >= VOICE_RELAUNCH_PERIOD_S):
            self._relaunch_sent += 1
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
        self._relaunch_sent = 0
        self._relaunch_last = None


# --- « Aller voir » (lot M1, spec-aller-voir.md) -------------------------------------

def objects_payload(pois, tours=()) -> str:
    """Payload LATCHÉ de rehearsal/objects (spec §2.1) : JSON liste
    [{"name", "desc", "x", "y", "tour"}] dans l'ordre de l'itinéraire, desc =
    nom si absente. Les alias n'y sont PAS : ils servent à la résolution ici,
    pas au prompt. x, y (m, repère du monde = ANCRE du POI, pas le centre de
    l'objet) ajoutés au lot A1 (02/11) pour que le sélecteur de jeu oriente le
    regard vers l'objet d'une lubie (SIM-ONLY). `tour` (15/11) : True si le
    POI a un tour dans `tours` (noms -> Tour, fichier généré) — chat_node le
    dit au LLM, qui ne propose plus un tour que le régisseur refuserait
    (« no_tour » : Didier annonçait le tour de l'éléphant, collé à la Loire).
    Lot O1 (18/11) : le SEUL lecteur est désormais l'écrivain du tableau des objets
    (didier_perception, carte_depuis_payload), qui reçoit aussi `alias` (la résolution d'un nom
    dit vit dans le tableau, theatre_contrats.objets.resoudre) et, pour un POI qui a un tour,
    `cx`, `cy` = CENTRE de la géométrie de collision (l'ancre du banc est à 1,1 m de l'objet,
    « aller voir » doit viser l'objet : étude objets §4.1, épreuve 1) et `emprise` = rayon
    d'emprise au sol autour de ce centre. Le fichier des tours ne garde que le rayon de l'ORBITE,
    arrondi au 0,1 m SUPÉRIEUR de emprise + TOUR_CLEARANCE_M (tools/compute_tours.py) : orbite −
    dégagement est donc un MAJORANT de l'emprise (exact à 0,1 m près) — revue O1 du 19/11 : c'est
    l'emprise, pas l'orbite, qui règle la distance d'arrêt (standoff_pour) et la fusion caméra."""
    out = []
    for p in pois:
        o = {"name": p.name, "desc": p.shown_desc, "alias": list(p.alias), "x": p.x, "y": p.y,
             "tour": p.name in tours}
        tour = tours.get(p.name) if isinstance(tours, dict) else None
        if tour is not None:
            o.update(cx=tour.x, cy=tour.y, emprise=round(tour.radius - TOUR_CLEARANCE_M, 3))
        out.append(o)
    return json.dumps(out, ensure_ascii=False)


def move_reply(demande, effect: str, reason: str | None = None, name: str | None = None) -> str:
    """Payload de rehearsal/chat_move_reply (topics.REHEARSAL_CHAT_MOVE_REPLY)
    pour un geste arbitré ICI : la demande TELLE QUE REÇUE (le chat apparie par
    égalité avec ce qu'il a émis), l'effet du journal, la sous-raison, et
    `name` = nom de l'ORDRE parti sur route_goto quand il est accepté (celui que
    route_goto_result renverra : « tour de elephant » ≠ « elephant ») — le chat
    et le sélecteur n'attribuent à une demande que l'issue de SON ordre."""
    return json.dumps({"demande": demande, "effect": effect, "reason": reason, "name": name,
                       "source": "director"}, ensure_ascii=False)


# Préfixe des ids d'objets de CARTE dans le tableau des objets (didier_perception :
# ObjetCarte.id = "carte/<nom du POI>") : la régie relie un id à SON POI (tours, lubie sautée).
CARTE_ID_PREFIX = "carte/"


def poi_name_of(objet) -> str | None:
    """Nom du POI de la carte derrière un objet du tableau, ou None (objet vu par la caméra)."""
    id_ = getattr(objet, "id", None)
    return id_[len(CARTE_ID_PREFIX):] if isinstance(id_, str) and id_.startswith(CARTE_ID_PREFIX) else None


def _target(intent, tableau):
    """Objet du tableau visé par un geste, par son `id` SEULEMENT (lot O1, 18/11 : la régie ne
    cherche plus de nom dans son YAML — le nom dit a été résolu UNE fois, dans le tableau, par
    la bouche ou le sélecteur). None : id absent, inconnu, ou tableau pas encore reçu."""
    id_ = intent.get("id") if isinstance(intent, dict) else None
    return tableau.par_id(id_) if tableau is not None else None


@dataclass(frozen=True)
class GotoDecision:
    # "accepted" | "unknown" | "no_position" | "route_off_by_david" | "no_pose" | "too_far"
    effect: str
    objet: object | None = None   # theatre_contrats.objets.Objet
    distance: float | None = None


def decide_goto(intent, *, tableau, pose, off_by_david: bool) -> GotoDecision:
    """Arbitrage d'un « aller voir » (spec §3, lot O1), dans cet ordre : objet introuvable
    dans le tableau par son id -> « unknown » ; sans position en repère monde (la pose de la
    régie est la vérité terrain) -> « no_position » ; route OFF par David ->
    « route_off_by_david » (jamais de mouvement contre lui) ; pas de pose fraîche -> « no_pose »
    (jamais deviné) ; distance pose -> objet > GOTO_MAX_DISTANCE_M -> « too_far » (borne PROPRE
    de la régie ; « atteignable », la borne de 10 m, est jugée par les lecteurs du tableau).
    `pose` : (x, y) ou None."""
    objet = _target(intent, tableau)
    if objet is None:
        return GotoDecision("unknown")
    if objet.x is None or objet.repere != "monde":
        return GotoDecision("no_position", objet)
    if off_by_david:
        return GotoDecision("route_off_by_david", objet)
    if pose is None:
        return GotoDecision("no_pose", objet)
    distance = math.hypot(objet.x - pose[0], objet.y - pose[1])
    if distance > GOTO_MAX_DISTANCE_M:
        return GotoDecision("too_far", objet, distance)
    return GotoDecision("accepted", objet, distance)


def garde_corps_sur_m(reglages) -> float:
    """Ce que l'avant de Didier doit laisser libre devant un objet pour rester HORS de la bande
    d'arrêt de son corps sûr (A0-4, décision du 22/11) : `caisse.x_avant` (de `base_link` à la
    face avant du rectangle du corps sûr) + `zones.marge_arret_m` (la bande ARRET), lus dans les
    réglages du corps sûr (`didier_corps_sur.reglages.Reglages`), jamais recopiés ici.

    Pourquoi : CONV D5 (fumée 2026-11-21-2149). Garé par « va voir la table basse » à 0,55 m de la
    table, Didier était DANS sa zone ARRET ; le corps sûr met alors tout à zéro, pivot compris, et
    Didier ne repartait plus seul. Sortir de l'ARRET par recul ou pivot : non (relecture A0-8)."""
    garde = float(reglages.caisse.x_avant) + float(reglages.zones.marge_arret_m)
    if not (math.isfinite(garde) and garde > 0):
        raise ValueError(f"garde du corps sûr non valide : {garde!r}")
    return garde


def standoff_pour(emprise_m, garde_corps_m: float) -> float:
    """Distance d'arrêt (m, centre de Didier -> CENTRE de l'objet) d'un « aller voir » :
    max(GOTO_STANDOFF_M,
        emprise + GOTO_DIDIER_RAYON_M + GOTO_MARGE_M,   # revue O1 (19/11) : la roulette qui pivote
        emprise + garde_corps_m + GOTO_MARGE_M)         # A0-4 (22/11) : hors de la bande ARRET
    `garde_corps_m` = garde_corps_sur_m(réglages du corps sûr) ; GOTO_MARGE_M couvre la tolérance
    d'arrivée de goto.py (0,3) + 0,2 m de jeu. Emprise inconnue (None), négative, non finie ou
    absurde -> GOTO_EMPRISE_INCONNUE_M (borne prudente). Bornée à GOTO_MAX_DISTANCE_M (le plafond
    de parse_order) : un objet plus gros que ça n'est de toute façon jamais approché."""
    garde = _number(garde_corps_m)
    if garde is None or garde <= 0:
        raise ValueError(f"standoff_pour : garde du corps sûr manquante ou non valide ({garde_corps_m!r})")
    emprise = _number(emprise_m)
    if emprise is None or emprise < 0:
        emprise = GOTO_EMPRISE_INCONNUE_M
    return round(min(GOTO_MAX_DISTANCE_M,
                     max(GOTO_STANDOFF_M, emprise + GOTO_DIDIER_RAYON_M + GOTO_MARGE_M,
                         emprise + garde + GOTO_MARGE_M)), 2)


def goto_order(objet, garde_corps_m: float) -> str:
    """Payload route_goto (spec §2.3) : la position du TABLEAU (centre de l'objet quand la
    carte le connaît), nommée comme l'objet du tableau, arrêt à standoff_pour(emprise, garde)."""
    return json.dumps({"name": objet.nom, "x": objet.x, "y": objet.y,
                       "standoff": standoff_pour(objet.emprise_m, garde_corps_m)})


@dataclass(frozen=True)
class GestureDecision:
    # "accepted" | "invalid" | "route_off_by_david" | "no_pose"
    effect: str
    reason: str | None = None   # invalid : "illisible" | "hors_bornes" | "recul"
    name: str | None = None     # nom de la manœuvre — MÊME texte que route_driver (goto.*_name)
    order: str | None = None    # payload route_goto, si accepté


def _number(value) -> float | None:
    """Nombre fini (jamais un booléen), sinon None — jamais d'exception : un entier JSON de 400
    chiffres faisait lever OverflowError à math.isfinite (revue O1, 19/11)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None


def _gesture(name: str, order: dict, *, pose_known: bool, off_by_david: bool) -> GestureDecision:
    """Refus communs à « aller voir », dans le même ordre (spec §7.2) : route
    OFF par David, puis pas de pose fraîche (route_driver resterait à zéro,
    mais le refus est DIT au journal plutôt que de laisser croire qu'il part)."""
    if off_by_david:
        return GestureDecision("route_off_by_david", name=name)
    if not pose_known:
        return GestureDecision("no_pose", name=name)
    return GestureDecision("accepted", name=name, order=json.dumps(order))


def decide_turn(intent: dict, *, pose_known: bool, off_by_david: bool) -> GestureDecision:
    """« Tourner » (spec §7.2) : {"angle_deg": a} signé, + = GAUCHE (ROS), ou
    compat {"sens": "gauche"|"droite"|"demi_tour"} (= +90 / −90 / +180).
    "angle_deg" présent fait foi (illisible -> refus, pas de repli sur "sens").
    0 < |a| ≤ TURN_MAX_DEG, sinon refus « hors_bornes » — jamais saturé : un
    pivot faux ne tourne pas. Ordre : {"turn_rad": radians(a)}."""
    if "angle_deg" in intent:
        angle = _number(intent["angle_deg"])
    else:
        sens = intent.get("sens")
        angle = TURN_DEG_COMPAT.get(sens.strip().lower()) if isinstance(sens, str) else None
    if angle is None:
        return GestureDecision("invalid", "illisible")
    if not 0.0 < abs(angle) <= TURN_MAX_DEG:
        return GestureDecision("invalid", "hors_bornes")
    rad = math.radians(angle)
    return _gesture(turn_name(rad), {"turn_rad": rad}, pose_known=pose_known, off_by_david=off_by_david)


def decide_forward(intent: dict, *, pose_known: bool, off_by_david: bool) -> GestureDecision:
    """« Avancer » (spec §7.3) : {"metres": m}, FORWARD_MIN_M ≤ m ≤ FORWARD_MAX_M.
    Négatif -> refus « recul » (on ne recule pas), sous 0,1 m ou trop loin ->
    « hors_bornes ».
    Ordre : {"forward_m": m}."""
    metres = _number(intent.get("metres"))
    if metres is None:
        return GestureDecision("invalid", "illisible")
    if metres < 0.0:
        return GestureDecision("invalid", "recul")
    if not FORWARD_MIN_M <= metres <= FORWARD_MAX_M:
        return GestureDecision("invalid", "hors_bornes")
    return _gesture(forward_name(metres), {"forward_m": metres}, pose_known=pose_known,
                    off_by_david=off_by_david)


@dataclass(frozen=True)
class TourDecision:
    # "accepted" | "unknown" | "no_tour" | "invalid" | "route_off_by_david" | "no_pose" | "too_far"
    effect: str
    objet: object | None = None   # theatre_contrats.objets.Objet
    reason: str | None = None     # invalid : "sens"
    name: str | None = None       # « tour de <poi> » — MÊME texte que route_driver (goto.tour_name)
    distance: float | None = None  # pose -> CENTRE du tour
    order: str | None = None      # payload route_goto, si accepté
    poi: str | None = None        # nom du POI tourné (sa lubie est sautée)


def decide_tour(intent: dict, *, tableau, tours, pose, off_by_david: bool) -> TourDecision:
    """« Faire le tour de X » (spec §8.2-§8.3, lot O1), dans cet ordre : objet introuvable dans
    le tableau par son id -> « unknown » ; objet sans tour (objet vu, ou POI absent du fichier
    généré) -> « no_tour » ; sens autre que TOUR_SENS -> « invalid » (jamais deviné ; absent =
    TOUR_SENS_DEFAUT) ; puis comme « aller voir » : route OFF par David, pas de pose fraîche,
    centre du tour à plus de GOTO_MAX_DISTANCE_M. `tours` : {nom de POI: Tour} (la géométrie
    de l'orbite reste à la régie : objets de carte seulement, §6.5) ; `pose` : (x, y) ou None.
    Ordre : {"name", "orbit_x", "orbit_y", "orbit_r", "orbit_dir"}."""
    objet = _target(intent, tableau)
    if objet is None:
        return TourDecision("unknown")
    poi = poi_name_of(objet)
    name = tour_name(poi or objet.nom)
    tour: Tour | None = tours.get(poi) if poi is not None else None
    if tour is None:
        return TourDecision("no_tour", objet, name=name, poi=poi)
    sens = intent.get("sens", TOUR_SENS_DEFAUT)
    direction = TOUR_SENS.get(sens.strip().lower()) if isinstance(sens, str) else None
    if direction is None:
        return TourDecision("invalid", objet, reason="sens", name=name, poi=poi)
    if off_by_david:
        return TourDecision("route_off_by_david", objet, name=name, poi=poi)
    if pose is None:
        return TourDecision("no_pose", objet, name=name, poi=poi)
    distance = math.hypot(tour.x - pose[0], tour.y - pose[1])
    if distance > GOTO_MAX_DISTANCE_M:
        return TourDecision("too_far", objet, name=name, distance=distance, poi=poi)
    order = json.dumps({"name": name, "orbit_x": tour.x, "orbit_y": tour.y, "orbit_r": tour.radius,
                        "orbit_dir": direction})
    return TourDecision("accepted", objet, name=name, distance=distance, order=order, poi=poi)


@dataclass(frozen=True)
class TurnToDecision:
    """« Se tourner vers <objet> » (lot S2c)."""
    # "accepted" | "unknown" | "no_position" | "route_off_by_david" | "no_pose"
    # | "trop_pres" | "deja_face"
    effect: str
    objet: object | None = None   # theatre_contrats.objets.Objet
    angle_deg: float | None = None  # angle calcule (signe, + = gauche), pour le journal
    name: str | None = None       # « pivot +37° » — MÊME texte que route_driver (goto.turn_name)
    order: str | None = None      # payload route_goto, si accepte


# Sous cet ecart de cap, Didier regarde DEJA l'objet : pas de pivot (le corps sur interdit
# les micro-pivots aveugles, et un pivot de 2° ne se voit pas). Memes 10° que la tolerance
# d'ajustement de la spec S2c §5.
TURN_TO_TOL_DEG = 10.0
# Objet à moins de cette distance du CENTRE de Didier (m) : refus « trop_pres » (relecture
# adverse S2c, 28/11). Le cap vers un point quasi confondu avec la pose tient au bruit de
# l'odométrie — à 5 cm près, l'angle calculé peut valoir n'importe quoi. 0,3 m = la tolérance
# d'arrivée de goto.py (arrive_tol_m) : en deçà, la régie ne sait déjà plus où est l'objet.
TURN_TO_MIN_DISTANCE_M = 0.3
# Écart toléré à la norme 1 du quaternion de l'odométrie : au-delà (quaternion nul, abîmé), le
# cap qu'on en tirerait est faux SANS le dire (un quaternion nul donne un cap de 0) — refus.
QUATERNION_NORM_TOL = 0.01


def cap_odometrie(qx, qy, qz, qw) -> float | None:
    """Cap (rad) d'un quaternion de l'odométrie, par la MÊME formule que route_driver
    (route.yaw_from_quaternion), ou None s'il n'est pas un quaternion unitaire fini : nul,
    NaN, infini, de norme ≠ 1 à QUATERNION_NORM_TOL près (relecture adverse S2c, 28/11 :
    « se tourner vers » publiait un pivot calculé sur un cap inventé)."""
    q = [_number(v) for v in (qx, qy, qz, qw)]
    if any(v is None for v in q):
        return None
    norme = math.sqrt(sum(v * v for v in q))
    if not abs(norme - 1.0) <= QUATERNION_NORM_TOL:
        return None
    return yaw_from_quaternion(*q)


def decide_turn_to(intent: dict, *, tableau, pose, off_by_david: bool) -> TurnToDecision:
    """« Se tourner vers un objet NOMMÉ » (spec S2c §5), dans l'ordre de `decide_goto` :
    objet introuvable par son id -> « unknown » ; sans position FINIE en repère monde ->
    « no_position » ; route OFF par David -> « route_off_by_david » ; pas de pose fraîche, ou
    pose / cap non finis ou absents (quaternion refusé par cap_odometrie) -> « no_pose » (jamais
    un angle deviné : c'est TOUT le point du lot, et jamais de `turn_rad: NaN` publié) ; objet à
    moins de TURN_TO_MIN_DISTANCE_M du centre de Didier -> « trop_pres ».

    L'angle est CALCULÉ depuis la pose (x, y, cap) et la position de l'objet, jamais lu dans
    l'intention : le LLM nomme l'objet, il n'invente plus de valeur (séance du 25/11, « regarde
    l'éléphant à droite » -> pivot fixe de −90°). Déjà face à moins de TURN_TO_TOL_DEG ->
    « deja_face » (aucun ordre). Pas de refus « hors bornes » : l'angle, replié dans ]−180°,
    180°], est toujours dans TURN_MAX_DEG (180°) — la branche, inatteignable, est retirée.

    `pose` : (x, y, cap_rad) ou None ; cap_rad None = cap refusé — la SEULE décision qui a
    besoin du cap. Ordre : {"turn_rad": ...}, celui de `decide_turn` (même chemin, mêmes bornes)."""
    objet = _target(intent, tableau)
    if objet is None:
        return TurnToDecision("unknown")
    if objet.repere != "monde" or _number(objet.x) is None or _number(objet.y) is None:
        return TurnToDecision("no_position", objet)
    if off_by_david:
        return TurnToDecision("route_off_by_david", objet)
    pose = tuple(_number(v) for v in pose) if pose is not None else None
    if pose is None or len(pose) != 3 or any(v is None for v in pose):
        return TurnToDecision("no_pose", objet)
    x, y, yaw = pose
    if math.hypot(objet.x - x, objet.y - y) < TURN_TO_MIN_DISTANCE_M:
        return TurnToDecision("trop_pres", objet)
    rad = wrap_angle(math.atan2(objet.y - y, objet.x - x) - yaw)
    angle_deg = round(math.degrees(rad), 1)
    if abs(angle_deg) < TURN_TO_TOL_DEG:
        return TurnToDecision("deja_face", objet, angle_deg=angle_deg)
    return TurnToDecision("accepted", objet, angle_deg=angle_deg, name=turn_name(rad),
                          order=json.dumps({"turn_rad": rad}))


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
       rejoin_allowed, qui ne vaut JAMAIS contre un `off` de David ;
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
        self._pivot_lubie = False           # la manœuvre est le pivot d'une lubie (go différé permis)
        self._go_differe: str | None = None  # origine du « go » retenu, None = aucun
        self._issue: str | None = None      # raison de route_goto_result pour NOTRE manœuvre
        self._target: str | None = None   # POI visé (aller voir, tour) — sa lubie est sautée
        self._seen_goto = False
        self._cancel_by: str | None = None
        self._arrival_speed: float | None = None

    @property
    def owned(self) -> str | None:
        """Nom de l'objet de la manœuvre ordonnée, None si aucune."""
        return self._name

    def accept(self, name: str, target: str | None = None, *, pivot_lubie: bool = False) -> None:
        """`target` : POI visé s'il diffère du nom (tour : « tour de X » vise
        X) ; défaut = le nom (aller voir : le nom EST le POI). `pivot_lubie` : la
        manœuvre est le pivot d'une lubie (cf. GO DIFFÉRÉ)."""
        self._reset(name)
        self._target = name if target is None else target
        self._pivot_lubie = pivot_lubie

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
        self._target = name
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

    def note_cause(self) -> None:
        self.release()

    def is_target(self, poi_name: str, latched_state: str | None) -> bool:
        """`poi_name` est-il l'objet de NOTRE manœuvre, en cours ou atteint
        (état latché « goto » / « arrived ») ? Sa lubie ne doit pas partir."""
        return self._name is not None and self._target == poi_name and latched_state in ("goto", "arrived")

    def rejoin_allowed(self, latched_state: str | None, off_by_cmd: bool) -> bool:
        """« go » / fader peuvent-ils relancer la route ? Seulement si Didier
        est arrêté par NOTRE manœuvre (arrivé, ou abandonnée -> « off ») et
        qu'aucun `off` de David n'a été vu depuis."""
        return self._name is not None and latched_state in ("arrived", "off") and not off_by_cmd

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
