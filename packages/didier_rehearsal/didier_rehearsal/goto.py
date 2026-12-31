"""Manœuvre « aller voir » (lot M1, spec-aller-voir.md §4) — logique PURE
(stdlib seulement), exécutée par route_driver, testée sans ROS.

Machine à états, une instance par ordre :
  ALIGN   pivot sur place (v = 0) vers le point d'arrêt P ;
  DRIVE   avance vers P, cap corrigé, v ≤ facteur du fader × ABS_MAX_LIN,
          rampe identique au suivi d'itinéraire (RouteConfig.lin_slew) ;
  FACE    pivot sur place face à la CIBLE (la caméra, fixée au buste, la
          voit de face) ;
  ARRIVED zéro franc, terminal : le node publie UN zéro puis se tait (le
          mux retombe, le deadman fait le reste).
P = cible − standoff le long de l'axe (pose de départ -> cible), calculé
UNE fois à la première pose : la manœuvre vise un point fixe, ce qui rend
la borne de distance parcourue mesurable.

SÉCURITÉ (tests gravés + mutation, test_goto.py) — toute sortie non « ok »
est (0, 0) :
  - cancel() (stop, route off, cancel) : zéro franc IMMÉDIAT, terminal ;
  - odométrie périmée (même seuil que le suivi) : zéro, la manœuvre attend ;
  - durée > budget (cf. DÉLAIS ci-dessous) ou distance parcourue >
    GOTO_MAX_TRAVEL_FACTOR × distance initiale : abandon terminal (le node
    journalise goto_abort) ;
  - CALAGE (revue M1) : consigne v > stall_lin_ms et déplacement < stall_dist_m
    pendant stall_window_ms -> abandon « stalled » (Didier contre un objet :
    la pose ne bouge plus, la distance parcourue ne le verrait jamais) ;
    sinon (v ≤ stall_lin_ms : pivot) |ω| > stall_ang_rads et rotation <
    stall_turn_rad pendant stall_window_ms -> « stalled » aussi. Contrôle
    commun à TOUTE sortie « ok » (_checked), toutes phases, tous ordres
    (T132 lot B, 17/12 : un pivot d'ALIGN figé attendait les 60 s du délai).
    Sous ces seuils (T146, 28/12 : fader bas, petit écart de cap), le mouvement
    mesuré doit atteindre stall_part_min de la consigne sur la même fenêtre ;
    v ≤ stall_lin_min_ms et |ω| ≤ stall_ang_min_rads ne se jugent pas : le
    délai les couvre ;
  - pose non finie (NaN, inf) IGNORÉE : elle vieillit -> odométrie périmée
    -> zéro ; P et la borne de distance ne sont jamais calculés dessus ;
  - plafonds ABS_MAX_LIN / ABS_MAX_ANG appliqués au constructeur, et pivots
    sous GOTO_MAX_ANG ;
  - facteur de vitesse 0 (fader en bas, arrêt vocal, lubie stop) : zéro en
    TOUTE phase, pivots compris — un fader à zéro ne laisse rien tourner.
Pas d'évitement d'obstacle (spec §5) : ligne droite, SIM-ONLY.

DÉLAIS de l'aller voir (T157, 22/12, même règle que l'approche du tour,
décision de David du 16/11) — séance s1g du 19/12 : une étape d'~10 m,
roulée droit à ~0,2 m/s après ~15 s de pivot, abandonnée « timeout » à
9,53 m, au bout des 60 s fixes. Budget, raison « timeout » inchangée :
    max(timeout_s, |pose − P| / TOUR_MIN_MS), fixé à la première pose,
    compté depuis l'ordre (avant la première pose : timeout_s) —
soit 100 s pour une étape de 10 m, le plancher de 60 s sous 6 m. Seule la
durée change : calage, distance parcourue, odométrie périmée, cancel, fader
et vitesses abandonnent ou retiennent comme avant, sans attendre le délai.
« Tourner » (TURN_TIMEOUT_S) et « avancer » (FORWARD_TIMEOUT_*) gardent le
leur.

GESTES CHIFFRÉS (lot M2, spec §7.2-§7.3) — même machine, mêmes bornes :
  TurnOrder    pivot seul : démarre en FACE, cap visé = cap de la première
               pose fraîche + turn_rad (+ = gauche, ROS). La rotation est
               INTÉGRÉE pas à pas (somme des wrap(Δyaw)), pas recalculée par
               wrap(cible − cap) : un demi-tour (π) aurait sinon un sens
               choisi au bruit de la pose près. Délai TURN_TIMEOUT_S ;
               translation bornée à min_travel_m (poussé = abandon).
               Calage du pivot (revue M2, étendu à tous les pivots par T132
               lot B) : |ω| consigné > stall_ang_rads et rotation <
               stall_turn_rad pendant stall_window_ms -> « stalled ».
  ForwardOrder ligne droite : démarre en DRIVE en TENANT le cap de la
               première pose fraîche ; ARRIVED dès que la PROJECTION du
               déplacement sur ce cap atteint m (à forward_tol_m près) — pas
               de FACE, et jamais de pivot de retour s'il dépasse (revue
               M2 : viser un point P le faisait s'arrêter 0,3 m avant, et
               faire demi-tour au-delà). Délai FORWARD_TIMEOUT_BASE_S +
               FORWARD_TIMEOUT_PER_M_S × m ; distance parcourue ≤
               GOTO_MAX_TRAVEL_FACTOR × m ; calage, fader, croisière : ceux
               du DRIVE. Jamais de recul (m ≥ FORWARD_MIN_M).
               Cap de l'ORDRE (heading_rad, relecture adverse T132 C1, 17/12) :
               le régisseur a calculé le couloir du tracé sur le cap qu'il
               lisait ; la ligne droite suit CE cap, pas celui de la première
               pose (Didier encore en pivot l'aurait décalé : « avancer 5 m »
               décidé à 3°, exécuté à 18°, sortait des dalles). Pose à plus de
               heading_tol_rad de ce cap : ALIGN d'abord (pivot sur place,
               plafonné et calé comme les autres), puis DRIVE. Sans cap dans
               l'ordre : cap de la première pose fraîche, comme avant.
Pivots (ALIGN, FACE, TurnOrder) : |ω| ≤ max_ang × facteur du fader, avec un
plancher pivot_min_ang dès que le facteur est > 0 (un pivot trop lent cale
sur le frottement) — revue M2.

HALTE (bugs joués B5b, 26/12) — HaltOrder : quitter la route, sans bouger. ARRIVED au premier tick, sans
attendre de pose ni regarder le fader ; jamais une vitesse non nulle.

FAIRE LE TOUR (lot M3, spec §8.4) — OrbitOrder, même machine, une phase de plus :
  ALIGN/DRIVE  vers le point d'entrée E = C + r·(pose − C)/|pose − C| (le
               point du cercle le plus proche ; à < ORBIT_CENTER_EPS_M du
               centre, E droit devant), arrivée à arrive_tol_m. Déjà sur le
               cercle : ORBIT d'emblée (viser E à 0 m = un cap au bruit près) ;
  ORBIT        cap visé = θ + dir·π/2 + dir·clamp(orbit_k_r·(d − r), ±orbit_max_corr)
               (trop loin -> rentre vers le centre), ω = ang_gain·erreur +
               dir·v/r (anticipation, sur le v RAMPÉ), v = min(max_lin × facteur,
               TOUR_CRUISE_MS) × facteur de cap (à l'entrée, il pivote d'abord).
               Angle balayé INTÉGRÉ pose à pose (Σ dir·wrap(Δθ)), cumul jamais
               sous zéro (un recul au départ ne crée pas de dette) ; ≥ 2π -> FACE ;
  FACE         pivot face au CENTRE, la vitesse linéaire de l'orbite retombe
               par la rampe (pas de pilage à 0,35 m/s) -> ARRIVED.
  Sûreté en plus : |d − r| > TOUR_MAX_DEV_M en ORBIT -> abandon « off_track » ;
  distance parcourue ≤ GOTO_MAX_TRAVEL_FACTOR × (|pose − E| + 2πr), plancher
  min_travel_m.
  DÉLAIS (décision de David du 16/11, après le tour du banc du 15/11 : ~108 s
  d'approche au curseur avaient mangé le budget, abandon « timeout » à
  mi-orbite) — DEUX budgets, raison « timeout » pour les deux :
    approche = max(timeout_s, |pose − E| / TOUR_MIN_MS), compté depuis l'ordre
               (avant la première pose : timeout_s, comme un aller voir) ;
    orbite   = timeout_s + 2πr / TOUR_MIN_MS, compté depuis l'ENTRÉE sur le
               cercle (DRIVE -> ORBIT), FACE final compris ; déjà sur le
               cercle à la première pose : depuis l'ordre (inchangé).
  Seule la façon de compter le temps change : vitesses, rampes, arrêt (zéro
  franc terminal) et autres bornes sont ceux d'avant.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Tuple, Union

from theatre_contrats.chat_move import CHAT_MOVE_HALTE_CMD

from didier_rehearsal.contracts import (ABS_MAX_ANG, ABS_MAX_LIN, FORWARD_MAX_M, FORWARD_MIN_M,
                                       FORWARD_TIMEOUT_BASE_S,
                                       FORWARD_TIMEOUT_PER_M_S, GOTO_MAX_ANG, GOTO_MAX_DISTANCE_M,
                                       GOTO_MAX_TRAVEL_FACTOR, GOTO_MIN_STANDOFF_M, GOTO_TIMEOUT_S,
                                       TOUR_CRUISE_MS, TOUR_MAX_DEV_M, TOUR_MAX_RADIUS_M, TOUR_MIN_MS,
                                       TOUR_MIN_RADIUS_M, TURN_MAX_DEG, TURN_TIMEOUT_S)
from didier_rehearsal.route import RouteConfig, wrap_angle

ALIGN = "align"
DRIVE = "drive"
ORBIT = "orbit"
FACE = "face"
ARRIVED = "arrived"
ABORTED = "aborted"
# Phases terminales : plus aucune sortie non nulle, jamais.
TERMINAL = (ARRIVED, ABORTED)


class GotoError(ValueError):
    """Ordre de manœuvre invalide — le message dit QUOI."""


@dataclass(frozen=True)
class GotoOrder:
    name: str
    x: float
    y: float
    standoff: float


@dataclass(frozen=True)
class TurnOrder:
    name: str
    turn_rad: float


@dataclass(frozen=True)
class ForwardOrder:
    name: str
    metres: float
    # Cap à suivre (rad), celui sur lequel le régisseur a jugé le couloir (T132 C1) ;
    # None : cap de la première pose fraîche.
    heading_rad: Optional[float] = None


@dataclass(frozen=True)
class OrbitOrder:
    name: str
    cx: float
    cy: float
    radius: float
    # 1 = gauche (sens trigonométrique, l'objet à GAUCHE de Didier), -1 = droite.
    direction: int


@dataclass(frozen=True)
class HaltOrder:
    """HALTE (bugs joués B5b, 26/12) : quitter la route, rien d'autre. Terminée au premier tick, SANS pose
    (un arrêt ne dépend pas de l'odométrie) ; aucune vitesse non nulle ne peut en sortir."""
    name: str = CHAT_MOVE_HALTE_CMD


Order = Union[GotoOrder, TurnOrder, ForwardOrder, OrbitOrder, HaltOrder]

# Distance au centre sous laquelle la direction pose -> centre n'a plus de
# sens (spec §8.4) : le point d'entrée est alors pris droit devant.
ORBIT_CENTER_EPS_M = 0.2
# Clés de la forme « tour » de route_goto (une seule suffit à la désigner).
_ORBIT_KEYS = ("orbit_x", "orbit_y", "orbit_r", "orbit_dir")

# Tolérance de la borne du pivot : radians(180) arrondi par le producteur
# (3.1416 > π) ne doit pas être refusé ; un tour complet, si.
_TURN_MAX_RAD = math.radians(TURN_MAX_DEG) + 1e-3


def turn_name(turn_rad: float) -> str:
    """Nom d'un pivot (journal, état, déduplication) — MÊME texte des deux
    côtés : le régisseur l'utilise pour reconnaître l'issue de son ordre."""
    return f"pivot {math.degrees(turn_rad):+.0f}°"


def forward_name(metres: float) -> str:
    """Nom d'une ligne droite, même usage que turn_name."""
    return f"avancer {metres:g} m"


def tour_name(poi: str) -> str:
    """Nom d'un tour (spec §8.2 « tour de <poi> »), même usage que turn_name :
    le régisseur le met dans l'ordre et reconnaît l'issue sous ce nom."""
    return f"tour de {poi}"


def _finite(value, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GotoError(f"{where} : nombre attendu, reçu {value!r}")
    try:
        value = float(value)
    except OverflowError:
        # Entier JSON géant : refus PROPRE (route_driver n'attrape que GotoError — une
        # OverflowError tuerait son callback ; revue O1, 19/11).
        raise GotoError(f"{where} : nombre hors bornes (entier géant)") from None
    if not math.isfinite(value):
        raise GotoError(f"{where} : nombre fini attendu, reçu {value!r}")
    return value


def parse_order(value) -> Order:
    """Payload route_goto DÉJÀ décodé (dict) -> ordre validé. Refus explicite
    (GotoError), jamais de valeur devinée ni saturée : un ordre faux ne roule
    pas. Cinq formes EXCLUSIVES :
      {name, x, y, standoff}  standoff dans [GOTO_MIN_STANDOFF_M, GOTO_MAX_DISTANCE_M] ;
      {turn_rad}              0 < |turn_rad| ≤ radians(TURN_MAX_DEG) ;
      {forward_m}             FORWARD_MIN_M ≤ forward_m ≤ FORWARD_MAX_M (négatif : on ne recule pas) ;
                              heading_rad facultatif (cap à suivre, fini, T132 C1) ;
      {name, orbit_x, orbit_y, orbit_r, orbit_dir}
                              orbit_r dans [TOUR_MIN_RADIUS_M, TOUR_MAX_RADIUS_M],
                              orbit_dir ∈ {1, -1} (jamais un booléen) ;
      {halt}                  exactement {"halt": true}, aucun autre champ."""
    if not isinstance(value, dict):
        raise GotoError(f"ordre : objet JSON {{name, x, y, standoff}} attendu, reçu {value!r}")
    if "halt" in value:
        if value["halt"] is not True or len(value) != 1:
            raise GotoError(f'halt : exactement {{"halt": true}} attendu, reçu {value!r}')
        return HaltOrder()
    kinds = [k for k in ("x", "turn_rad", "forward_m") if k in value]
    if any(k in value for k in _ORBIT_KEYS):
        kinds.append("orbit")
    if len(kinds) > 1:
        raise GotoError(f"ordre ambigu : {kinds} (une seule forme à la fois)")
    if "heading_rad" in value and kinds != ["forward_m"]:
        raise GotoError("heading_rad : seulement avec forward_m")
    if kinds == ["orbit"]:
        return _parse_orbit(value)
    if kinds == ["turn_rad"]:
        turn = _finite(value["turn_rad"], "turn_rad")
        if not 0.0 < abs(turn) <= _TURN_MAX_RAD:
            raise GotoError(f"turn_rad : 0 < |a| ≤ {TURN_MAX_DEG:g}° attendu, reçu {turn}")
        return TurnOrder(turn_name(turn), turn)
    if kinds == ["forward_m"]:
        metres = _finite(value["forward_m"], "forward_m")
        if not FORWARD_MIN_M <= metres <= FORWARD_MAX_M:
            raise GotoError(f"forward_m : {FORWARD_MIN_M:g} ≤ m ≤ {FORWARD_MAX_M:g} attendu (pas de recul), "
                            f"reçu {metres}")
        heading = _finite(value["heading_rad"], "heading_rad") if "heading_rad" in value else None
        if heading is not None and not -math.pi < heading <= math.pi:
            heading = wrap_angle(heading)   # replié seulement hors ]-π, π] : la valeur de l'ordre reste exacte
        return ForwardOrder(forward_name(metres), metres, heading)
    name = value.get("name")
    if not isinstance(name, str) or not name:
        raise GotoError("name : chaîne non vide attendue")
    standoff = _finite(value.get("standoff"), "standoff")
    if not GOTO_MIN_STANDOFF_M <= standoff <= GOTO_MAX_DISTANCE_M:
        raise GotoError(f"standoff : entre {GOTO_MIN_STANDOFF_M} et {GOTO_MAX_DISTANCE_M} m attendu, "
                        f"reçu {standoff}")
    return GotoOrder(name, _finite(value.get("x"), "x"), _finite(value.get("y"), "y"), standoff)


def _parse_orbit(value: dict) -> OrbitOrder:
    name = value.get("name")
    if not isinstance(name, str) or not name:
        raise GotoError("name : chaîne non vide attendue")
    radius = _finite(value.get("orbit_r"), "orbit_r")
    if not TOUR_MIN_RADIUS_M <= radius <= TOUR_MAX_RADIUS_M:
        raise GotoError(f"orbit_r : entre {TOUR_MIN_RADIUS_M:g} et {TOUR_MAX_RADIUS_M:g} m attendu, reçu {radius}")
    direction = value.get("orbit_dir")
    # True == 1 en Python : un booléen n'est PAS un sens.
    if isinstance(direction, bool) or direction not in (1, -1):
        raise GotoError(f"orbit_dir : 1 (gauche) ou -1 (droite) attendu, reçu {direction!r}")
    return OrbitOrder(name, _finite(value.get("orbit_x"), "orbit_x"), _finite(value.get("orbit_y"), "orbit_y"),
                      radius, int(direction))


@dataclass(frozen=True)
class GotoConfig:
    """Réglages de la manœuvre — UNE source de vérité, documentée ici."""
    # v max à facteur 1 (spec §4 : fader × ABS_MAX_LIN) ; borné au constructeur.
    max_lin: float = ABS_MAX_LIN
    # Rotation max, pivots ET cap corrigé ; bornée par ABS_MAX_ANG au constructeur.
    max_ang: float = GOTO_MAX_ANG
    # rad/s par radian d'erreur de cap (même gain que le suivi).
    ang_gain: float = 1.5
    # ALIGN / FACE terminés sous cette erreur de cap (rad, ≈ 6°).
    heading_tol_rad: float = 0.1
    # DRIVE : comme le suivi, v décroît avec l'erreur de cap et s'annule au-delà.
    heading_slow_rad: float = 0.8
    # DRIVE terminé sous cette distance de P (m).
    arrive_tol_m: float = 0.3
    # DRIVE : v ≤ approach_gain × distance à P (1/s) — Didier ralentit à
    # l'approche au lieu de piler depuis 0,5 m/s : à arrive_tol, v ≤ 0,15.
    approach_gain: float = 0.5
    # Rampes par tick (10 Hz) : MÊMES valeurs que le suivi (spec §4).
    lin_slew: float = RouteConfig.lin_slew
    ang_slew: float = RouteConfig.ang_slew
    # Odométrie périmée : MÊME seuil que le suivi (spec §4).
    odom_timeout_ms: int = RouteConfig.odom_timeout_ms
    timeout_s: float = GOTO_TIMEOUT_S
    max_travel_factor: float = GOTO_MAX_TRAVEL_FACTOR
    # Plancher de la borne de distance parcourue (m) : un ordre donné à
    # 0,2 m du point d'arrêt (FACE seul) ne doit pas avorter sur le
    # tremblement de la pose pendant le pivot.
    min_travel_m: float = 1.0
    # Calage : consigne v au-dessus de ce seuil (m/s) et déplacement sous
    # stall_dist_m pendant stall_window_ms -> abandon « stalled ». À 0,1 m/s,
    # 2 s = 0,2 m attendus : 0,05 m laisse la marge du démarrage en rampe.
    stall_lin_ms: float = 0.1
    stall_dist_m: float = 0.05
    stall_window_ms: int = 2000
    # Calage d'un PIVOT (toute sortie à v ≤ stall_lin_ms, T132 lot B) : |ω|
    # consigné au-dessus de ce seuil (rad/s) et rotation sous stall_turn_rad
    # pendant stall_window_ms.
    stall_ang_rads: float = 0.2
    stall_turn_rad: float = 0.05
    # Consigne LENTE (sous les deux seuils ci-dessus, T146) : calé si le
    # mouvement reste sous cette part de la consigne × stall_window_ms. Le corps
    # sûr en RALENTI en laisse la moitié : 0,2 garde 2,5 fois de marge (sim lente).
    stall_part_min: float = 0.2
    # Planchers : sous eux, on ne juge pas. Le pas de l'odométrie prévue est de
    # 19,6 mm au sol (docs/etude-odometrie.md) : à 0,05 m/s, 0,2 × 0,05 × 2 s =
    # 20 mm, un pas ; plus bas, un pas de bruit suffirait à cacher le calage. En
    # rotation, un pas = 0,034 rad (voie 0,58 m) : à 0,1 rad/s, 0,04 rad. Tout pivot
    # établi est au-dessus (1,5 × heading_tol_rad et pivot_min_ang valent 0,15).
    stall_lin_min_ms: float = 0.05
    stall_ang_min_rads: float = 0.1
    # Pivots : plancher du plafond |ω| au fader (rad/s), si facteur > 0.
    pivot_min_ang: float = 0.15
    # Ligne droite : arrivée quand il reste moins que ça à parcourir (m).
    forward_tol_m: float = 0.05
    # Orbite (spec §8.4) : correction de cap par mètre d'écart radial (rad/m),
    # plafonnée à orbit_max_corr (rad) — trop loin, il rentre vers le centre.
    orbit_k_r: float = 1.0
    orbit_max_corr: float = 0.6
    # Orbite : croisière sur le cercle (m/s), sous max_lin × facteur.
    orbit_cruise_ms: float = TOUR_CRUISE_MS
    # Orbite : écart radial |d − r| toléré (m) ; au-delà, abandon « off_track ».
    orbit_max_dev_m: float = TOUR_MAX_DEV_M


@dataclass
class GotoOutput:
    lin: float
    ang: float
    phase: str
    # "ok" | "held" (facteur 0) | "no_pose" | "odom_stale" | "arrived"
    # | "cancelled" | "timeout" | "max_travel" | "stalled" | "too_far" | "off_track"
    reason: str


class GotoManeuver:
    """Instancier à l'ordre ; update_pose() à chaque /odom, tick() à cadence
    fixe (10 Hz). Toute sortie non « ok » est (0, 0)."""

    def __init__(self, order: Order, now_ms: int, config: GotoConfig = GotoConfig()):
        self.order = order
        # Délai propre au geste (spec §7) : jamais au-dessus de celui de la config.
        timeout_s = config.timeout_s
        if isinstance(order, TurnOrder):
            timeout_s = min(timeout_s, TURN_TIMEOUT_S)
        elif isinstance(order, ForwardOrder):
            timeout_s = min(timeout_s, FORWARD_TIMEOUT_BASE_S + FORWARD_TIMEOUT_PER_M_S * order.metres)
        # Tour : deux budgets (cf. docstring de module, DÉLAIS) ; tour et aller
        # voir : timeout_s reste celui de l'approche avant la première pose
        # (_first_pose l'allonge à la distance) ; tourner, avancer : le seul.
        self._approach_timeout_s = timeout_s
        self._orbit_timeout_s = (timeout_s + 2.0 * math.pi * order.radius / TOUR_MIN_MS
                                 if isinstance(order, OrbitOrder) else None)
        self._orbit_start_ms: Optional[int] = None
        # Plafonds absolus AU CONSTRUCTEUR (même garantie que RouteFollower) :
        # un paramètre trop grand ne peut pas les franchir.
        self.config = GotoConfig(
            **{**config.__dict__,
               "max_lin": min(config.max_lin, ABS_MAX_LIN),
               "max_ang": min(config.max_ang, GOTO_MAX_ANG, ABS_MAX_ANG),
               "timeout_s": timeout_s})
        self._start_ms = int(now_ms)
        # Pivot : FACE seul ; ligne droite : DRIVE seul ; aller voir : dès ALIGN.
        self._phase = (FACE if isinstance(order, TurnOrder)
                       else DRIVE if isinstance(order, ForwardOrder) else ALIGN)
        self._turned = 0.0   # pivot : rotation intégrée depuis la première pose fraîche
        self._turn_stall_ref: Optional[Tuple[int, float]] = None   # pivot : (instant, _turned)
        self._origin: Optional[Tuple[float, float, float]] = None   # ligne droite : pose de départ
        self._swept = 0.0    # orbite : angle balayé autour du centre (rad, ≥ 0, dans le sens demandé)
        self._reason = "ok"
        self._pose: Optional[Tuple[float, float, float]] = None
        self._pose_ms: Optional[int] = None
        self._stop: Optional[Tuple[float, float]] = None   # P, fixé à la première pose
        self._travel_max = 0.0
        self._travelled = 0.0
        self._lin = 0.0
        self._ang = 0.0
        # La rampe a-t-elle atteint la cible (v, ω) ? Une consigne lente ne se juge qu'ensuite.
        self._lin_etabli = self._ang_etabli = False
        # Calage : (instant, pose) de référence tant que la consigne dépasse
        # stall_lin_min_ms ; None dès qu'elle retombe.
        self._stall_ref: Optional[Tuple[int, float, float]] = None

    # --- état ----------------------------------------------------------------
    @property
    def phase(self) -> str:
        return self._phase

    @property
    def finished(self) -> bool:
        return self._phase in TERMINAL

    @property
    def reason(self) -> str:
        return self._reason

    @property
    def stop_point(self) -> Optional[Tuple[float, float]]:
        return self._stop

    @property
    def travelled(self) -> float:
        return self._travelled

    @property
    def approach_timeout_s(self) -> float:
        """Tour et aller voir : budget de l'approche (s), fixé à la première
        pose ; tourner, avancer : leur délai fixe."""
        return self._approach_timeout_s

    @property
    def orbit_timeout_s(self) -> Optional[float]:
        """Tour : budget de l'orbite (s), compté depuis l'entrée sur le cercle."""
        return self._orbit_timeout_s

    @property
    def swept(self) -> float:
        """Orbite : angle balayé dans le sens demandé (rad), 0 hors ORBIT."""
        return self._swept

    # --- entrées -------------------------------------------------------------
    def update_pose(self, x: float, y: float, yaw: float, now_ms: int) -> None:
        x, y, yaw = float(x), float(y), float(yaw)
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(yaw)):
            # Pose non finie IGNORÉE (y compris la première) : la dernière
            # bonne vieillit et devient périmée -> zéro. Jamais de P, de borne
            # ni de distance parcourue calculés sur un NaN.
            return
        if self._pose is not None and not self.finished:
            # Distance RÉELLEMENT parcourue (somme des pas de la pose vérité
            # terrain), pas la distance au but : un détour, une oscillation ou
            # une poussée la font grimper. Un Didier BLOQUÉ, non (sa pose ne
            # bouge pas) : c'est le détecteur de calage qui le voit.
            self._travelled += math.hypot(x - self._pose[0], y - self._pose[1])
            # Rotation intégrée pas à pas (|Δyaw| ≪ π entre deux poses à 10+ Hz).
            self._turned += wrap_angle(yaw - self._pose[2])
            if self._phase == ORBIT:
                # Angle balayé autour du centre, pose à pose (|Δθ| ≪ π : en
                # ORBIT, d ≥ r − orbit_max_dev_m ≥ 0,5 m). Cumul plancher 0.
                o = self.order
                dtheta = wrap_angle(math.atan2(y - o.cy, x - o.cx)
                                    - math.atan2(self._pose[1] - o.cy, self._pose[0] - o.cx))
                self._swept = max(0.0, self._swept + o.direction * dtheta)
        self._pose = (x, y, yaw)
        self._pose_ms = int(now_ms)

    def invalider_pose(self) -> None:
        """Odométrie illisible : zéro (« no_pose ») jusqu'à la prochaine bonne ; les délais courent."""
        self._pose_ms = None
        self._stall_ref = self._turn_stall_ref = None   # un trou d'odométrie n'est pas un calage

    def cancel(self) -> None:
        """stop / route off / cancel : zéro franc, terminal, sur-le-champ."""
        self._end(ABORTED, "cancelled")

    # --- sortie --------------------------------------------------------------
    def _end(self, phase: str, reason: str) -> None:
        if not self.finished:
            self._phase, self._reason = phase, reason
        self._lin = self._ang = 0.0

    def _zero(self, reason: str) -> GotoOutput:
        self._lin = self._ang = 0.0
        return GotoOutput(0.0, 0.0, self._phase, reason)

    @staticmethod
    def _slew(current: float, target: float, step: float) -> float:
        if target > current + step:
            return current + step
        if target < current - step:
            return current - step
        return target

    def _first_pose(self) -> None:
        """Fixe P et la borne de distance à la première pose."""
        x, y, yaw = self._pose
        o, c = self.order, self.config
        if isinstance(o, TurnOrder):
            # Sur place : P = ici, translation tolérée = le plancher (tremblement).
            self._stop = (x, y)
            self._travel_max = c.min_travel_m
            self._travelled = self._turned = 0.0
            return
        if isinstance(o, ForwardOrder):
            # Origine FIXÉE sur cette pose fraîche, cap = celui de l'ordre s'il en a
            # un (T132 C1), sinon celui de la pose ; P (droit devant) n'est plus
            # qu'indicatif (stop_point), l'arrivée se juge à la projection.
            cap = yaw if o.heading_rad is None else o.heading_rad
            if abs(wrap_angle(cap - yaw)) >= c.heading_tol_rad:
                self._phase = ALIGN   # pas encore sur le cap décidé : pivot d'abord
            self._origin = (x, y, cap)
            self._stop = (x + o.metres * math.cos(cap), y + o.metres * math.sin(cap))
            self._travel_max = max(c.max_travel_factor * o.metres, c.min_travel_m)
            self._travelled = 0.0
            return
        if isinstance(o, OrbitOrder):
            d = math.hypot(x - o.cx, y - o.cy)
            if d > GOTO_MAX_DISTANCE_M:
                self._end(ABORTED, "too_far")   # ceinture : le régisseur refuse déjà
                return
            if d < ORBIT_CENTER_EPS_M:
                # Direction pose -> centre indéfinie : E droit devant.
                ux, uy = math.cos(yaw), math.sin(yaw)
            else:
                ux, uy = (x - o.cx) / d, (y - o.cy) / d
            self._stop = (o.cx + o.radius * ux, o.cy + o.radius * uy)   # E
            approach = math.hypot(self._stop[0] - x, self._stop[1] - y)
            # Budget de l'approche : la distance à la vitesse plancher, jamais
            # sous celui d'un aller voir (cf. docstring de module, DÉLAIS).
            self._approach_timeout_s = max(c.timeout_s, approach / TOUR_MIN_MS)
            if approach < c.arrive_tol_m:
                # Déjà sur le cercle : viser E à quelques cm donnerait un cap au
                # bruit près (ALIGN pivoterait au hasard) — l'orbite pivote seule.
                self._phase = ORBIT
                self._orbit_start_ms = self._start_ms   # pas d'approche : budget depuis l'ordre
            self._travel_max = max(c.max_travel_factor * (approach + 2.0 * math.pi * o.radius),
                                   c.min_travel_m)
            self._travelled = self._swept = 0.0
            return
        d = math.hypot(o.x - x, o.y - y)
        if d > GOTO_MAX_DISTANCE_M:
            self._end(ABORTED, "too_far")   # ceinture : le régisseur refuse déjà
            return
        if d <= o.standoff + c.arrive_tol_m:
            # Déjà à distance de jeu (ou plus près) : pas de recul, on pivote.
            self._stop = (x, y)
            self._phase = FACE
        else:
            k = (d - o.standoff) / d
            self._stop = (x + k * (o.x - x), y + k * (o.y - y))
        approach = math.hypot(self._stop[0] - x, self._stop[1] - y)
        # Budget : la distance à la vitesse plancher, jamais sous timeout_s
        # (T157, cf. docstring de module, DÉLAIS de l'aller voir).
        self._approach_timeout_s = max(c.timeout_s, approach / TOUR_MIN_MS)
        self._travel_max = max(c.max_travel_factor * approach, c.min_travel_m)
        self._travelled = 0.0

    def tick(self, now_ms: int, speed: float) -> GotoOutput:
        """`speed` : facteur 0..1 du fader (borné ici aussi)."""
        if self.finished:
            return self._zero(self._reason)
        if isinstance(self.order, HaltOrder):   # avant le délai et la pose : un arrêt n'attend rien
            self._end(ARRIVED, "arrived")
            return self._zero("arrived")
        c = self.config
        if self._timed_out(now_ms):
            self._end(ABORTED, "timeout")
            return self._zero("timeout")
        if self._pose is None or self._pose_ms is None:
            return self._zero("no_pose")
        if now_ms - self._pose_ms > c.odom_timeout_ms:
            self._stall_ref = self._turn_stall_ref = None   # un trou d'odométrie n'est pas un calage
            return self._zero("odom_stale")
        if self._stop is None:
            self._first_pose()
            if self.finished:
                return self._zero(self._reason)
        # Écrit « not <= » : un NaN dans la somme déclenche l'abandon au lieu
        # de désactiver la borne (toute comparaison à NaN est fausse).
        if not (self._travelled <= self._travel_max):
            self._end(ABORTED, "max_travel")
            return self._zero("max_travel")
        try:
            factor = min(1.0, max(0.0, float(speed)))
        except (TypeError, ValueError):
            factor = 0.0
        if not math.isfinite(factor) or factor == 0.0:
            # Une retenue non plus : à la reprise, fenêtre neuve (relecture adverse T132, M4).
            self._stall_ref = self._turn_stall_ref = None
            return self._zero("held")

        x, y, yaw = self._pose
        px, py = self._stop
        # Plafond |ω| des pivots au fader, plancher pour ne pas caler.
        pivot_cap = min(c.max_ang, max(c.max_ang * factor, c.pivot_min_ang))
        if isinstance(self.order, ForwardOrder):
            return self._forward(now_ms, factor, pivot_cap)
        if self._phase == ALIGN:
            err = wrap_angle(math.atan2(py - y, px - x) - yaw)
            if abs(err) < c.heading_tol_rad:
                self._phase = DRIVE
            else:
                return self._checked(now_ms, self._out(0.0, err, pivot_cap))
        if self._phase == DRIVE:
            dist = math.hypot(px - x, py - y)
            if dist < c.arrive_tol_m:
                if isinstance(self.order, OrbitOrder):
                    # E atteint : l'orbite commence ICI (angle balayé compté
                    # à partir de cette pose) ; v ≤ approach_gain × arrive_tol,
                    # la rampe le ramène à 0 pendant le pivot d'entrée.
                    # Le budget de l'orbite part d'ici (cf. DÉLAIS).
                    self._phase = ORBIT
                    self._orbit_start_ms = int(now_ms)
                else:
                    self._phase = FACE
                    self._lin = 0.0   # depuis ≤ approach_gain × arrive_tol : arrêt doux
            else:
                err = wrap_angle(math.atan2(py - y, px - x) - yaw)
                heading_factor = max(0.0, 1.0 - abs(err) / c.heading_slow_rad)
                lin = min(c.max_lin * factor, c.approach_gain * dist) * heading_factor
                return self._checked(now_ms, self._out(lin, err))
        if self._phase == ORBIT:
            out = self._orbit(factor, pivot_cap)
            if out is not None:
                return out if out.reason != "ok" else self._checked(now_ms, out)
        # FACE
        if isinstance(self.order, TurnOrder):
            # Reste à tourner, NON replié dans ]-π, π] (cf. docstring de module).
            err = self.order.turn_rad - self._turned
        elif isinstance(self.order, OrbitOrder):
            err = wrap_angle(math.atan2(self.order.cy - y, self.order.cx - x) - yaw)
        else:
            err = wrap_angle(math.atan2(self.order.y - y, self.order.x - x) - yaw)
        if abs(err) < c.heading_tol_rad:
            self._end(ARRIVED, "arrived")
            return self._zero("arrived")
        return self._checked(now_ms, self._out(0.0, err, pivot_cap))

    def _timed_out(self, now_ms: int) -> bool:
        """Délai dépassé ? Tour : budget de l'orbite dès l'entrée sur le
        cercle, celui de l'approche avant ; aller voir : celui de l'approche ;
        tourner, avancer : timeout_s (leur budget d'approche n'en bouge pas)."""
        if self._orbit_timeout_s is None:
            return now_ms - self._start_ms > self._approach_timeout_s * 1000.0
        if self._orbit_start_ms is not None:
            return now_ms - self._orbit_start_ms > self._orbit_timeout_s * 1000.0
        return now_ms - self._start_ms > self._approach_timeout_s * 1000.0

    def _forward(self, now_ms: int, factor: float, pivot_cap: float) -> GotoOutput:
        """Ligne droite : ALIGN sur le cap de l'ordre s'il le faut (T132 C1), puis
        DRIVE, cap TENU, arrivée à la projection."""
        c, (x0, y0, yaw0) = self.config, self._origin
        x, y, yaw = self._pose
        if self._phase == ALIGN:
            err = wrap_angle(yaw0 - yaw)
            if abs(err) >= c.heading_tol_rad:
                return self._checked(now_ms, self._out(0.0, err, pivot_cap))
            self._phase = DRIVE
        progress = (x - x0) * math.cos(yaw0) + (y - y0) * math.sin(yaw0)
        remaining = self.order.metres - progress
        if remaining <= c.forward_tol_m:
            # Atteint OU dépassé : arrêt, jamais de retour en arrière.
            self._end(ARRIVED, "arrived")
            return self._zero("arrived")
        err = wrap_angle(yaw0 - yaw)
        heading_factor = max(0.0, 1.0 - abs(err) / c.heading_slow_rad)
        lin = min(c.max_lin * factor, c.approach_gain * remaining) * heading_factor
        return self._checked(now_ms, self._out(lin, err))

    def _orbit(self, factor: float, pivot_cap: float) -> Optional[GotoOutput]:
        """Phase ORBIT (spec §8.4). -> sortie, ou None si le tour est bouclé
        (phase passée à FACE : l'appelant enchaîne le pivot vers le centre).
        |ω| plafonné comme un PIVOT (au fader, revue M2) : à l'entrée, v = 0
        tant que le cap n'est pas tangent — c'est un pivot sur place ; en
        régime, l'anticipation v/r ≤ 0,5·f/1,5 reste sous 0,6·f."""
        c, o = self.config, self.order
        x, y, yaw = self._pose
        d = math.hypot(x - o.cx, y - o.cy)
        # Garde AVANT le test d'achèvement : une pose téléportée a pu gonfler
        # l'angle balayé (update_pose) ; elle abandonne, elle ne « finit » pas.
        # Écrit « not <= » : un NaN abandonne.
        if not (abs(d - o.radius) <= c.orbit_max_dev_m):
            self._end(ABORTED, "off_track")
            return self._zero("off_track")
        if self._swept >= 2.0 * math.pi:
            self._phase = FACE
            return None
        theta = math.atan2(y - o.cy, x - o.cx)
        corr = max(-c.orbit_max_corr, min(c.orbit_max_corr, c.orbit_k_r * (d - o.radius)))
        err = wrap_angle(theta + o.direction * (math.pi / 2 + corr) - yaw)
        heading_factor = max(0.0, 1.0 - abs(err) / c.heading_slow_rad)
        lin = min(c.max_lin * factor, c.orbit_cruise_ms) * heading_factor
        # Anticipation dir·v/r sur le v RAMPÉ (celui que les roues font vraiment).
        return self._out(lin, err, pivot_cap, curvature=o.direction / o.radius)

    def _checked(self, now_ms: int, out: GotoOutput) -> GotoOutput:
        """Calage, contrôle commun à toute sortie « ok » (T132 lot B) : avance
        commandée (v > stall_lin_ms) -> _stalled ; sinon, s'il tourne, c'est un
        pivot (ALIGN, DRIVE dont l'erreur de cap annule v, entrée d'orbite,
        FACE) -> _turn_stalled ; sinon une avance lente (T146) -> _stalled.
        La référence de l'autre détecteur est remise à zéro : un pivot qui suit
        une avance repart d'une fenêtre neuve. Calé : abandon « stalled », zéro franc."""
        c = self.config
        if out.lin <= c.stall_lin_ms and abs(out.ang) > c.stall_ang_min_rads:
            self._stall_ref = None
            stalled = self._turn_stalled(now_ms, out.ang)
        else:
            self._turn_stall_ref = None
            stalled = self._stalled(now_ms, out.lin)
        if stalled:
            self._end(ABORTED, "stalled")
            return self._zero("stalled")
        return out

    def _attendu(self, consigne: float, plein: float) -> float:
        """Consigne lente (T146) : mouvement attendu en stall_window_ms, jamais plus que le seuil plein."""
        c = self.config
        return min(plein, c.stall_part_min * consigne * c.stall_window_ms / 1000.0)

    def _turn_stalled(self, now_ms: int, ang: float) -> bool:
        """Pivot : |ω| consigné > stall_ang_min_rads sans la rotation attendue
        depuis stall_window_ms ? (Didier coincé : la pose ne tourne plus.)"""
        c, w = self.config, abs(ang)
        lent = w <= c.stall_ang_rads
        attendu = self._attendu(w, c.stall_turn_rad) if lent else c.stall_turn_rad
        if self._turn_stall_ref is None and lent and not self._ang_etabli:
            return False   # départ : la rampe passe par les consignes lentes
        if self._turn_stall_ref is None or abs(self._turned - self._turn_stall_ref[1]) >= attendu:
            self._turn_stall_ref = (int(now_ms), self._turned)
            return False
        return now_ms - self._turn_stall_ref[0] >= c.stall_window_ms

    def _stalled(self, now_ms: int, lin: float) -> bool:
        """Consigne v > stall_lin_min_ms sans le déplacement attendu depuis
        stall_window_ms ? Référence reprise à chaque déplacement suffisant."""
        c = self.config
        x, y, _yaw = self._pose
        if lin <= c.stall_lin_min_ms:
            self._stall_ref = None
            return False
        lent = lin <= c.stall_lin_ms
        attendu = self._attendu(lin, c.stall_dist_m) if lent else c.stall_dist_m
        if self._stall_ref is None and lent and not self._lin_etabli:
            return False   # départ : la rampe passe par les consignes lentes
        if self._stall_ref is None or math.hypot(x - self._stall_ref[1], y - self._stall_ref[2]) >= attendu:
            self._stall_ref = (int(now_ms), x, y)
            return False
        return now_ms - self._stall_ref[0] >= c.stall_window_ms

    def _out(self, lin_target: float, err: float, ang_cap: Optional[float] = None,
             curvature: float = 0.0) -> GotoOutput:
        """`curvature` (1/m) : anticipation ω += curvature × v rampé (orbite)."""
        c = self.config
        cap = c.max_ang if ang_cap is None else min(c.max_ang, ang_cap)
        self._lin = self._slew(self._lin, lin_target, c.lin_slew)
        ang_target = max(-cap, min(cap, c.ang_gain * err + curvature * self._lin))
        self._ang = self._slew(self._ang, ang_target, c.ang_slew)
        self._lin_etabli, self._ang_etabli = self._lin == lin_target, self._ang == ang_target
        # Ceinture finale : jamais au-delà des plafonds absolus, quoi qu'il arrive au-dessus.
        lin = max(-ABS_MAX_LIN, min(ABS_MAX_LIN, self._lin))
        ang = max(-ABS_MAX_ANG, min(ABS_MAX_ANG, self._ang))
        return GotoOutput(lin, ang, self._phase, "ok")
