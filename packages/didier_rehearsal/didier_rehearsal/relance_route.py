"""Relance de la route après un `kill` de route_driver — logique PURE, en boucle fermée
(ReenablePolicy et son entrée Reenable ; règles dans la docstring de la classe).

Sorti de director.py le 05/12 (lot L5-7b, dette D11) sans rien changer : classes déplacées
telles quelles (AST identique à l'original). director.py ré-exporte ReenablePolicy par son nom
pour ses importeurs (tests) ; le nœud l'importe d'ici. Ne dépend que des contrats du paquet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from didier_rehearsal.contracts import ROUTE_STATE_CAUSES, ROUTE_STATES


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
     - relance VOCALE (voice_relaunch_refusal) : seulement sur « off » de cause « boot », jamais
       après un `off` de David ; T123 (16/12) : en séance, route_driver mort sans relance après
       kill en attente, la décision est celle qui vaudra à sa renaissance (`corps_mort`), l'état
       figé est périmé — toujours refusée contre un `off` de David ;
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
        # Le même `off`, connu par sa seule cause « cmd » (l'ordre pas encore lu, ou manqué). Levé par l'état
        # « on » ou « goto » : la route a été rallumée depuis.
        self._off_par_cause = False
        # BRETELLES (revue I1, 22/10) : état et cause LATCHÉS publiés par
        # route_driver (None = jamais reçus). Seuls « off » + « boot » (route
        # éteinte par un respawn) autorisent la relance vocale.
        self._latched_state: str | None = None
        self._cause: str | None = None
        self._allumee_a: float | None = None    # émission du dernier état « on » ou « goto » lu
        self._pending: List[Reenable] = []
        # Relances rendues inutiles par un « on » venu d'ailleurs AVANT tout envoi de notre
        # part (relecture du 28/11 : jamais de route_reenable quand rien n'est parti).
        self._superseded: List[str] = []

    @property
    def route_on(self) -> bool:
        return self._route_on

    @property
    def off_by_cmd(self) -> bool:
        return self._off_by_cmd or self._off_par_cause

    @property
    def cause(self) -> str | None:
        return self._cause

    @property
    def latched_state(self) -> str | None:
        return self._latched_state

    def note_cause(self, cause, emis: float | None = None) -> None:
        """Cause latchée de l'état (route_state_cause) ; valeur hors
        ROUTE_STATE_CAUSES ignorée (la dernière connue tient). « cmd » : David a coupé la route,
        les relances en attente tombent comme à la lecture de son `off`. La toute première cause
        est la latchée du démarrage, peut-être suivie d'un « on » : elle n'interdit rien ensuite. De même
        une cause émise (`emis`, horloge du pilote) avant le dernier « on » déjà lu : OFF puis ON rapprochés."""
        depassee = None not in (emis, self._allumee_a) and emis < self._allumee_a
        if cause == "cmd" and not depassee:
            self._pending.clear()
            self._off_par_cause = self._cause is not None
        if cause in ROUTE_STATE_CAUSES:
            self._cause = cause

    def voice_relaunch_refusal(self, corps_mort: bool = False) -> str | None:
        """La voix (« go ») peut-elle relancer la route ? -> None si oui,
        sinon la raison du refus. Seulement si l'état latché est « off » ET
        sa cause latchée « boot » (respawn), et qu'aucun `off` n'a été vu sur
        `route` : jamais de « route on » vocal contre l'ordre de David.
        `corps_mort` (T123, 16/12 : en séance, route_driver tué, aucune relance après kill en
        attente) : l'état latché est PÉRIMÉ ; la décision est celle qui vaudra à la renaissance
        (off, cause « boot »). Elle peut donc permettre ce que l'état figé refusait (« arrived »,
        « goto », cause inconnue) ; contre un `off` de David (vu sur `route`, ou état figé « off »
        de cause « cmd »), toujours refusé."""
        if corps_mort:
            if self.off_by_cmd or (self._latched_state == "off" and self._cause == "cmd"):
                return "route_off_par_david"
            return None
        if self.off_by_cmd or self._cause == "cmd":
            return "route_off_par_david"
        if self._cause is None:
            return "cause_inconnue"
        if self._latched_state != "off":
            return "etat_inconnu"
        return None

    def voice_may_relaunch(self) -> bool:
        return self.voice_relaunch_refusal() is None

    def note_state(self, state: str, now_s: float, emis: float | None = None) -> List[str]:
        """État latché de route_driver. « on » reçu après not_before CONFIRME
        les relances en attente (-> leurs ids). « off » (route_driver respawné
        qui démarre éteint) n'annule RIEN. « goto » / « arrived » (lot M1) :
        mémorisés, la route n'est PAS on (un kill pendant une manœuvre n'arme
        aucune relance : Didier reste arrêté)."""
        if state not in ROUTE_STATES:
            return []
        self._latched_state = state
        self._route_on = state == "on"
        if state in ("on", "goto"):
            self._off_par_cause, self._allumee_a = False, emis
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
