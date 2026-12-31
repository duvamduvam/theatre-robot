"""Logique PURE du cheminement de Didier dans la rue simulée (stdlib seulement).

Trois objets, aucun ROS :
  - load_route(dict) -> Route : lecture + VALIDATION d'un itinéraire (refus
    explicite RouteError, jamais de valeur devinée) ;
  - RouteFollower : suit la polyligne point par point, borné, lissé, et retombe
    à ZÉRO FRANC dès que quelque chose manque (désactivé, pas de pose,
    odométrie périmée, arrivé) ;
  - PoiWatcher : événements enter/exit à hystérésis autour des points
    d'intérêt (lampadaire, boulangerie, hangar...) — la matière des lubies ;
  - normalize_name / nearest_ahead_index (lot M1 « aller voir ») : la clé de
    correspondance des objets nommés par David, et l'index de REPRISE de
    l'itinéraire après une manœuvre ;
  - tours_path / load_tours (lot M3 « faire le tour de X ») : le fichier
    FRÈRE généré (<itinéraire>_tours.yaml) -> {nom de POI: Tour}.

POURQUOI un suivi de waypoints et pas un pure pursuit : la polyligne d'un
trottoir est douce, le robot roule à 0,4 m/s, et la simplicité se teste
(valeurs gravées dans test_route_follower.py). Pas d'évitement d'obstacle :
se bloquer sur le chien ou la terrasse EST une scène (étude §2).
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from theatre_contrats.emprise import Emprise, emprise_depuis
from theatre_contrats.objets import ARTICLES, normaliser_nom

from didier_rehearsal.contracts import (ABS_MAX_ANG, ABS_MAX_LIN, POI_EXIT_FACTOR, TOUR_MAX_RADIUS_M,
                                       TOUR_MIN_RADIUS_M)


class RouteError(ValueError):
    """Itinéraire invalide — le message dit QUOI et OÙ (clé, index)."""


@dataclass(frozen=True)
class Poi:
    name: str
    x: float
    y: float
    radius: float
    # Lot R3, optionnels : `lubie` = consigne de jeu écrite pour ce POI (envoyée au chat par
    # le type de panne `lubie`, supprimé en L5-3b : plus lue en machine, texte gardé en
    # attendant la décision de T55) ; `fermeture` = indice de mise en scène, lu par PERSONNE
    # en machine (débrief, écriture).
    lubie: str = ""
    fermeture: str = ""
    # Lot M1 « aller voir », optionnels : `desc` = ce qu'on VOIT (≤ DESC_MAX_WORDS
    # mots, envoyé à chat_node dans rehearsal/objects ; vide = le nom, cf.
    # Poi.shown_desc) ; `alias` = mots que David peut dire pour le désigner.
    desc: str = ""
    alias: Tuple[str, ...] = ()
    # Lot S4-f (T118), optionnelle : emprise au sol de l'OBJET (rectangle orienté,
    # theatre_contrats.emprise) — distances dites et arrêt d'« aller voir » au bord ; None =
    # calcul d'avant (ancre, ou centre du tour).
    emprise: Optional[Emprise] = None
    # T166 : l'objet est au ras du sol, Didier roule dessus (flaque, rails) : jamais « en travers ».
    plat: bool = False

    @property
    def shown_desc(self) -> str:
        """Description publiée : `desc`, sinon le nom (spec §2.1 « absent ->
        desc = nom »). Stockée vide pour qu'un POI sans desc reste égal à
        Poi(name, x, y, radius) — l'absence est une information."""
        return self.desc or self.name


# Plafond de mots d'une `desc` (spec §2.1) : elle part dans le prompt de
# chat_node pour CHAQUE objet, trente fois — une phrase longue le noierait.
DESC_MAX_WORDS = 6

# Clé de correspondance d'un objet nommé (spec §3) : minuscules, sans accents, ponctuation et
# `_` en espaces, articles de tête retirés (« Les Anneaux ! » -> "anneaux"). LA clé du dépôt
# depuis le lot O0 (18/11) : theatre_contrats.objets.normaliser_nom (ici une copie gravée des
# deux côtés avec la bouche, avant). Gardée pour le chargement : un mot ne désigne qu'UN POI.
_ARTICLES = ARTICLES
normalize_name = normaliser_nom


@dataclass(frozen=True)
class Route:
    name: str
    waypoints: Tuple[Tuple[float, float], ...]
    pois: Tuple[Poi, ...]


def _finite(value, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RouteError(f"{where} : nombre attendu, reçu {value!r}")
    value = float(value)
    if not math.isfinite(value):
        raise RouteError(f"{where} : nombre fini attendu, reçu {value!r}")
    return value


def load_route(data: dict) -> Route:
    """dict (YAML déjà chargé) -> Route validée. Clés : name (str), waypoints
    (liste de [x, y], au moins 2), pois (liste de {name, x, y, radius > 0,
    lubie?: str, fermeture?: str, desc?: str ≤ DESC_MAX_WORDS mots,
    alias?: [str], emprise?: {cx, cy, demi_x > 0, demi_y > 0, cap}, plat?: bool}, noms uniques ;
    optionnelle). Lot M1 : les noms ET alias
    normalisés (normalize_name) désignent UN SEUL POI — un mot partagé par
    deux objets enverrait Didier au hasard, refusé ici."""
    if not isinstance(data, dict):
        raise RouteError("itinéraire : un dictionnaire est attendu à la racine")
    name = data.get("name")
    if not isinstance(name, str) or not name:
        raise RouteError("name : chaîne non vide attendue")

    raw_wps = data.get("waypoints")
    if not isinstance(raw_wps, list) or len(raw_wps) < 2:
        raise RouteError("waypoints : liste d'au moins 2 points [x, y] attendue")
    waypoints: List[Tuple[float, float]] = []
    for i, wp in enumerate(raw_wps):
        if not isinstance(wp, (list, tuple)) or len(wp) != 2:
            raise RouteError(f"waypoints[{i}] : paire [x, y] attendue, reçu {wp!r}")
        waypoints.append((_finite(wp[0], f"waypoints[{i}].x"), _finite(wp[1], f"waypoints[{i}].y")))

    raw_pois = data.get("pois", [])
    if not isinstance(raw_pois, list):
        raise RouteError("pois : liste attendue")
    pois: List[Poi] = []
    seen = set()
    owner: Dict[str, str] = {}   # clé normalisée -> POI qu'elle désigne (nom ou alias)
    for i, p in enumerate(raw_pois):
        if not isinstance(p, dict):
            raise RouteError(f"pois[{i}] : dictionnaire {{name, x, y, radius}} attendu")
        pname = p.get("name")
        if not isinstance(pname, str) or not pname:
            raise RouteError(f"pois[{i}].name : chaîne non vide attendue")
        if pname in seen:
            raise RouteError(f"pois[{i}].name : nom en double « {pname} »")
        seen.add(pname)
        radius = _finite(p.get("radius"), f"pois[{i}].radius")
        if radius <= 0:
            raise RouteError(f"pois[{i}].radius : > 0 attendu, reçu {radius}")
        texts = {}
        for key in ("lubie", "fermeture"):
            # Une consigne non textuelle (nombre, liste) partirait telle quelle
            # au chat : refusée ici plutôt que convertie.
            value = p.get(key, "")
            if not isinstance(value, str):
                raise RouteError(f"pois[{i}].{key} : chaîne attendue, reçu {value!r}")
            texts[key] = value
        desc = p.get("desc", "")
        if not isinstance(desc, str):
            raise RouteError(f"pois[{i}].desc : chaîne attendue, reçu {desc!r}")
        if len(desc.split()) > DESC_MAX_WORDS:
            raise RouteError(f"pois[{i}].desc : {DESC_MAX_WORDS} mots au plus, reçu « {desc} »")
        raw_alias = p.get("alias", [])
        if not isinstance(raw_alias, list):
            raise RouteError(f"pois[{i}].alias : liste de chaînes attendue, reçu {raw_alias!r}")
        for j, a in enumerate(raw_alias):
            if not isinstance(a, str) or not normalize_name(a):
                raise RouteError(f"pois[{i}].alias[{j}] : mot non vide attendu, reçu {a!r}")
        for word in [pname] + raw_alias:
            key = normalize_name(word)
            if owner.setdefault(key, pname) != pname:
                raise RouteError(f"pois[{i}] : « {word} » désigne déjà « {owner[key]} » (nom ou alias)")
        emprise = None
        if "emprise" in p:
            emprise = emprise_depuis(p["emprise"])
            if emprise is None:
                raise RouteError(f"pois[{i}].emprise : {{cx, cy, demi_x > 0, demi_y > 0, cap}} finis "
                                 f"attendus, reçu {p['emprise']!r}")
        plat = p.get("plat", False)
        if not isinstance(plat, bool):
            raise RouteError(f"pois[{i}].plat : booléen attendu, reçu {plat!r}")
        pois.append(Poi(pname, _finite(p.get("x"), f"pois[{i}].x"),
                        _finite(p.get("y"), f"pois[{i}].y"), radius, **texts,
                        desc=desc, alias=tuple(raw_alias), emprise=emprise, plat=plat))

    return Route(name=name, waypoints=tuple(waypoints), pois=tuple(pois))


@dataclass(frozen=True)
class Tour:
    """Orbite d'un POI (lot M3, spec §8.1) : centre de l'OBJET (pas l'ancre du
    POI) et rayon du cercle que Didier parcourt."""
    x: float
    y: float
    radius: float


# Suffixe du fichier frère généré par tools/compute_tours.py.
TOURS_SUFFIX = "_tours"


def tours_path(route_file: str) -> str:
    """Itinéraire -> son fichier de tours frère : « …/chantiers.yaml » ->
    « …/chantiers_tours.yaml » (même dossier, installé avec lui)."""
    stem, ext = os.path.splitext(route_file)
    return f"{stem}{TOURS_SUFFIX}{ext}"


def load_tours(data, pois: Sequence[Poi]) -> Dict[str, Tour]:
    """dict (YAML du fichier de tours déjà chargé) -> {nom de POI: Tour}.
    None / {} = aucun tour (fichier vide). Refus explicite (RouteError) d'un
    POI inconnu de l'itinéraire (fichier désynchronisé : regénérer), d'un
    nombre non fini ou d'un rayon hors [TOUR_MIN_RADIUS_M ; TOUR_MAX_RADIUS_M]
    — les mêmes bornes que goto.parse_order : un tour chargé est un tour
    exécutable. L'ABSENCE du fichier (aucun tour) se juge chez l'appelant."""
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise RouteError("tours : dictionnaire {poi: {x, y, rayon}} attendu à la racine")
    names = {p.name for p in pois}
    tours: Dict[str, Tour] = {}
    for name, t in data.items():
        if name not in names:
            raise RouteError(f"tours.{name} : POI inconnu de l'itinéraire (regénérer le fichier)")
        if not isinstance(t, dict):
            raise RouteError(f"tours.{name} : {{x, y, rayon}} attendu, reçu {t!r}")
        radius = _finite(t.get("rayon"), f"tours.{name}.rayon")
        if not TOUR_MIN_RADIUS_M <= radius <= TOUR_MAX_RADIUS_M:
            raise RouteError(f"tours.{name}.rayon : entre {TOUR_MIN_RADIUS_M:g} et {TOUR_MAX_RADIUS_M:g} m "
                             f"attendu, reçu {radius}")
        tours[name] = Tour(_finite(t.get("x"), f"tours.{name}.x"), _finite(t.get("y"), f"tours.{name}.y"),
                           radius)
    return tours


def nearest_on_route(waypoints: Sequence[Tuple[float, float]], x: float,
                     y: float) -> Tuple[int, Tuple[float, float]]:
    """(index de reprise, point du CHEMIN le plus proche de la pose) : la projection bornée sur le
    segment le plus proche (premier en cas d'égalité) et l'index de sa FIN — avant le départ
    (projection au début du 1er segment) : (0, premier waypoint). Itinéraire d'un seul point :
    (0, ce point). Voir nearest_ahead_index pour le sens de « devant »."""
    if len(waypoints) < 2:
        return 0, (float(waypoints[0][0]), float(waypoints[0][1]))
    best_d, best_i, best_t, best_p = math.inf, 0, 0.0, (float(waypoints[0][0]), float(waypoints[0][1]))
    for i in range(len(waypoints) - 1):
        (ax, ay), (bx, by) = waypoints[i], waypoints[i + 1]
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        t = 0.0 if length2 == 0.0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length2))
        px, py = ax + t * dx, ay + t * dy
        d = math.hypot(px - x, py - y)
        if d < best_d:
            best_d, best_i, best_t, best_p = d, i, t, (px, py)
    if best_i == 0 and best_t == 0.0:
        return 0, best_p
    return best_i + 1, best_p


def nearest_ahead_index(waypoints: Sequence[Tuple[float, float]], x: float, y: float) -> int:
    """Index de REPRISE de l'itinéraire depuis une pose quelconque (lot M1,
    spec §4 : après une manœuvre « aller voir », vers le waypoint le plus
    proche DEVANT, pas vers l'ancien index s'il est derrière). « Devant » =
    le long de l'itinéraire, pas selon le cap : Didier, face à l'objet, est
    de travers sur le chemin. Méthode : le segment le plus proche de la pose
    (projection bornée, premier en cas d'égalité) ; on vise sa FIN. Seule
    exception : avant le départ (projection au début du 1er segment) -> 0.
    RouteFollower.tick avance ensuite l'index s'il est déjà atteint."""
    return nearest_on_route(waypoints, x, y)[0]


def yaw_from_quaternion(x: float, y: float, z: float, w: float) -> float:
    """Lacet (rad, REP-103 : +z anti-horaire) depuis un quaternion ROS."""
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def wrap_angle(a: float) -> float:
    """Ramène un angle dans ]-pi, pi]."""
    return math.atan2(math.sin(a), math.cos(a))


@dataclass(frozen=True)
class RouteConfig:
    """Réglages du cheminement — UNE source de vérité, documentée ici."""
    # Vitesse de croisière à facteur 1 (bornée par ABS_MAX_LIN au constructeur).
    # 0,4 m/s = un pas lent : Didier flâne, il ne fonce pas.
    max_lin: float = 0.4
    # Rotation max (bornée par ABS_MAX_ANG).
    max_ang: float = 0.8
    # rad/s par radian d'erreur de cap.
    ang_gain: float = 1.5
    # Waypoint « atteint » sous cette distance -> on vise le suivant.
    arrive_radius_m: float = 0.5
    # Au-delà de cette erreur de cap (rad), on ne roule plus : on tourne sur
    # place d'abord. Entre 0 et ce seuil, la vitesse linéaire décroît
    # linéairement — évite les grands arcs vers le caniveau.
    heading_slow_rad: float = 0.8
    # Slew par tick (10 Hz) : 0,05 -> 0,5 m/s² ; 0,15 -> 1,5 rad/s². Mêmes
    # valeurs que FollowConfig : même mécanique, mêmes à-coups à éviter.
    lin_slew: float = 0.05
    ang_slew: float = 0.15
    # Sans odométrie fraîche depuis ce délai -> zéro franc (une sim en pause,
    # un bridge mort : on ne roule pas sur une pose fantôme).
    odom_timeout_ms: int = 600


@dataclass
class RouteOutput:
    lin: float
    ang: float
    finished: bool
    # "ok" | "held" (facteur 0 : zéro, PUBLIÉ par le node) | "disabled" |
    # "no_pose" | "odom_stale" | "finished"
    reason: str


class RouteFollower:
    """Instancier une fois ; update_pose() à chaque /odom, tick() à cadence
    fixe (10 Hz). Démarre DÉSACTIVÉ. Toute sortie non « ok » est (0, 0)."""

    def __init__(self, route: Route, config: RouteConfig = RouteConfig(), *,
                 enabled: bool = False, speed: float = 1.0):
        self.route = route
        # Un plafond négatif ferait reculer sans borne, un NaN annule les comparaisons : refus au démarrage.
        for nom, v in vars(config).items():
            if not math.isfinite(v) or v < 0 or (nom == "heading_slow_rad" and v == 0):
                raise RouteError(f"réglage {nom} invalide : {v!r} (nombre fini, positif)")
        # Plafonds absolus appliqués AU CONSTRUCTEUR : un paramètre ROS trop
        # grand ne peut pas les franchir (même garantie que FollowControl).
        self.config = RouteConfig(
            max_lin=min(config.max_lin, ABS_MAX_LIN),
            max_ang=min(config.max_ang, ABS_MAX_ANG),
            ang_gain=config.ang_gain,
            arrive_radius_m=config.arrive_radius_m,
            heading_slow_rad=config.heading_slow_rad,
            lin_slew=config.lin_slew,
            ang_slew=config.ang_slew,
            odom_timeout_ms=config.odom_timeout_ms,
        )
        self._enabled = enabled
        self._speed = 0.0
        self._arret = False     # arrêt vocal tenu par le régisseur : vitesse 0 quoi que dise le curseur
        self.set_speed(speed)
        self._pose: Optional[Tuple[float, float, float]] = None
        self._pose_ms: Optional[int] = None
        self._index = 0
        # Point du chemin à rejoindre D'ABORD après une manœuvre (rejoin) ; None = suivre les
        # waypoints.
        self._rejoin_point: Optional[Tuple[float, float]] = None
        self._lin = 0.0
        self._ang = 0.0

    # --- entrées -----------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def speed(self) -> float:
        """Facteur APPLIQUÉ : 0 sous un arrêt tenu (set_arret)."""
        return 0.0 if self._arret else self._speed

    @property
    def waypoint_index(self) -> int:
        return self._index

    @property
    def rejoin_point(self) -> Optional[Tuple[float, float]]:
        """Le point du chemin visé avant le waypoint courant (après rejoin), sinon None."""
        return self._rejoin_point

    def set_enabled(self, enabled: bool) -> None:
        if not enabled:
            # Zéro FRANC, pas lissé : désactiver = s'arrêter, tout de suite.
            self._lin = 0.0
            self._ang = 0.0
        self._enabled = bool(enabled)

    def set_speed(self, factor: float) -> float | None:
        """Facteur 0..1 (le fader). Hors bornes -> borné, jamais refusé : un
        fader qui dépasse ne doit pas couper la séance. -> le facteur retenu, None si illisible."""
        try:
            f = float(factor)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(f):
            return None
        self._speed = min(1.0, max(0.0, f))
        return self._speed

    def set_arret(self, arret: bool) -> None:
        """Pose ou lève l'arrêt ; le curseur reçu entre-temps est gardé et ne vaut qu'à la levée."""
        self._arret = arret

    def invalider_pose(self) -> None:
        """Odométrie illisible : plus de pose, donc zéro franc (« no_pose ») jusqu'à la prochaine bonne."""
        self._pose = self._pose_ms = None

    def update_pose(self, x: float, y: float, yaw: float, now_ms: int) -> None:
        self._pose = (float(x), float(y), float(yaw))
        self._pose_ms = int(now_ms)

    def restart(self) -> None:
        """Reprend l'itinéraire depuis le premier point (nouvelle séance)."""
        self._index = 0
        self._rejoin_point = None

    def rejoin(self) -> None:
        """Après une manœuvre (lot M1) : vise le waypoint le plus proche
        DEVANT la pose courante (nearest_ahead_index) — y compris EN ARRIÈRE
        de l'ancien index (demi-tour vers un objet dépassé : on ne saute pas
        le bout de chemin qui reste). Sans pose : index inchangé.

        Décision du 22/11 (A0-4, CONV D5) : Didier rejoint D'ABORD le point du chemin le plus
        proche (la projection sur le segment courant), PUIS continue vers le waypoint. La
        diagonale directe vers le waypoint passait au coin de l'objet qu'il venait de voir (la
        table basse) et le corps sûr l'arrêtait en ARRET. Déjà sur le chemin (moins que
        arrive_radius_m) : pas de point de reprise."""
        if self._pose is None:
            return
        x, y = self._pose[0], self._pose[1]
        self._index, point = nearest_on_route(self.route.waypoints, x, y)
        loin = math.hypot(point[0] - x, point[1] - y) >= self.config.arrive_radius_m
        self._rejoin_point = point if loin else None

    # --- sortie ------------------------------------------------------------
    def _zero(self, reason: str, finished: bool = False) -> RouteOutput:
        self._lin = 0.0
        self._ang = 0.0
        return RouteOutput(0.0, 0.0, finished, reason)

    def _slew(self, current: float, target: float, step: float) -> float:
        if target > current + step:
            return current + step
        if target < current - step:
            return current - step
        return target

    def tick(self, now_ms: int) -> RouteOutput:
        if not self._enabled:
            return self._zero("disabled")
        if self._pose is None or self._pose_ms is None:
            return self._zero("no_pose")
        if now_ms - self._pose_ms > self.config.odom_timeout_ms:
            return self._zero("odom_stale")

        x, y, yaw = self._pose
        wps = self.route.waypoints
        # Avance l'index tant que le point courant est ATTEINT (rayon) ou
        # DÉPASSÉ le long du segment vers le suivant (projection > 0). Le
        # second critère est ce qui permet à la télécommande (prio 100) de
        # pousser Didier en avant sans qu'il rebrousse chemin vers un point
        # déjà passé : on ne revient JAMAIS en arrière sur l'itinéraire. Le
        # dernier point, lui, ne se valide qu'au rayon (c'est l'arrivée).
        while self._index < len(wps):
            tx, ty = wps[self._index]
            if math.hypot(tx - x, ty - y) < self.config.arrive_radius_m:
                self._index += 1
                continue
            if self._index + 1 < len(wps):
                nx, ny = wps[self._index + 1]
                if (x - tx) * (nx - tx) + (y - ty) * (ny - ty) > 0.0:
                    self._index += 1
                    continue
            break
        if self._index >= len(wps):
            return self._zero("finished", finished=True)
        if self.speed == 0.0:
            # Fader à zéro (arrêt vocal, lubie stop, David) : zéro FRANC, pas
            # même un pivot vers le waypoint (revue M1 : après rejoin(), Didier
            # pivotait à 0,8 rad/s fader en bas). Le node PUBLIE ce zéro à
            # chaque tick : le créneau 20 du mux reste tenu, comme avant.
            return self._zero("held")

        tx, ty = wps[self._index]
        if self._rejoin_point is not None:
            rx, ry = self._rejoin_point
            if math.hypot(rx - x, ry - y) < self.config.arrive_radius_m:
                self._rejoin_point = None          # sur le chemin : on continue vers le waypoint
            else:
                tx, ty = rx, ry
        err = wrap_angle(math.atan2(ty - y, tx - x) - yaw)
        c = self.config
        ang_target = max(-c.max_ang, min(c.max_ang, c.ang_gain * err))
        heading_factor = max(0.0, 1.0 - abs(err) / c.heading_slow_rad)
        lin_target = c.max_lin * self._speed * heading_factor

        self._lin = self._slew(self._lin, lin_target, c.lin_slew)
        self._ang = self._slew(self._ang, ang_target, c.ang_slew)
        return RouteOutput(self._lin, self._ang, False, "ok")


@dataclass
class PoiEvent:
    poi: str
    event: str      # "enter" | "exit"
    distance: float


class PoiWatcher:
    """Événements de proximité à hystérésis : enter sous radius, exit au-delà
    de radius * POI_EXIT_FACTOR. Une pose -> zéro, un ou plusieurs événements,
    dans l'ordre des POI de l'itinéraire (déterministe)."""

    def __init__(self, pois: Sequence[Poi]):
        self._pois = tuple(pois)
        self._inside: Dict[str, bool] = {p.name: False for p in self._pois}

    def update(self, x: float, y: float) -> List[PoiEvent]:
        events: List[PoiEvent] = []
        for p in self._pois:
            d = math.hypot(p.x - x, p.y - y)
            if not self._inside[p.name] and d < p.radius:
                self._inside[p.name] = True
                events.append(PoiEvent(p.name, "enter", d))
            elif self._inside[p.name] and d > p.radius * POI_EXIT_FACTOR:
                self._inside[p.name] = False
                events.append(PoiEvent(p.name, "exit", d))
        return events

    def inside(self) -> Tuple[str, ...]:
        return tuple(name for name, v in self._inside.items() if v)
