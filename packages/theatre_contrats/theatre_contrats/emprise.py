"""L'EMPRISE AU SOL d'un objet de la carte : un rectangle orienté, et la distance à son BORD (lot S4-f,
14/12, ticket T118).

Pourquoi : jusqu'au 14/12, toutes les distances données à Didier et l'arrêt d'« aller voir » se
prenaient à l'ANCRE du POI (didier_rehearsal/config/chantiers.yaml), un point de déclenchement posé
entre le tracé et l'objet, jamais sur lui. Séance du 14/12 : devant les Nefs (30 m de hangar), Didier
était à 3,43 m de l'ancre, donc à plus de 5 m de la façade ; « aller voir » s'est arrêté à 2,9 m de
l'ancre après 0,24 m et Didier a dit « je suis tout contre le hangar ». La flaque (posée sur le tracé)
était dite « à deux mètres » alors que son bord mouillé était à 30 cm.

L'emprise d'un POI (`emprise: {cx, cy, demi_x, demi_y, cap}` dans l'itinéraire, m et rad, repère du
monde) = le rectangle orienté qui contient les collisions de son modèle SDF (valeurs gravées et
comparées au monde par didier_core/test/unit/test_chantiers_world.py). La distance au bord et le point
du bord le plus proche ne se calculent QU'ICI (`bord`) : l'écrivain du tableau des objets s'en sert
pour toutes les distances dites (didier_perception.tableau), le régisseur pour l'arrêt d'« aller
voir » (didier_rehearsal.decisions_gestes.decide_goto). Python PUR, stdlib seulement.
"""
import math
from dataclasses import dataclass
from typing import Optional, Tuple

CLES = ("cx", "cy", "demi_x", "demi_y", "cap")
# Clé du rectangle dans un objet de `rehearsal/objects` (régisseur -> écrivain du tableau) : absente
# = objet sans emprise, distances prises comme avant (ancre, ou centre et rayon du tour).
EMPRISE_RECT = "emprise_rect"


@dataclass(frozen=True)
class Emprise:
    """Rectangle orienté : centre (cx, cy), demi-longueurs le long de ses axes, `cap` (rad) = angle
    de son axe x dans le monde (celui du modèle SDF)."""
    cx: float
    cy: float
    demi_x: float
    demi_y: float
    cap: float

    def en_dict(self) -> dict:
        return {k: getattr(self, k) for k in CLES}


def emprise_depuis(d) -> Optional[Emprise]:
    """dict {cx, cy, demi_x, demi_y, cap} (YAML ou payload d'un autre processus) -> Emprise, ou None
    s'il manque une clé, si un nombre n'est pas fini (jamais un booléen) ou si une demi-longueur n'est
    pas > 0. Jamais d'exception : l'appelant dit ce que vaut l'absence (refus au chargement, ou
    comportement d'avant pour un objet sans emprise)."""
    if not isinstance(d, dict):
        return None
    valeurs = []
    for k in CLES:
        v = d.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        try:
            v = float(v)
        except OverflowError:
            return None
        if not math.isfinite(v):
            return None
        valeurs.append(v)
    e = Emprise(*valeurs)
    return e if e.demi_x > 0 and e.demi_y > 0 else None


def bord(e: Emprise, x: float, y: float) -> Tuple[float, float, float]:
    """(distance, px, py) : distance (m) du point (x, y) au rectangle `e` — 0 dedans — et le point
    (px, py) du rectangle le plus proche de lui (le point lui-même s'il est dedans). Le segment
    (x, y) -> (px, py) ne traverse pas le rectangle (convexe) : s'arrêter à `s` m de (px, py) en y
    allant tout droit, c'est s'arrêter à `s` m de l'objet."""
    c, s = math.cos(e.cap), math.sin(e.cap)
    dx, dy = x - e.cx, y - e.cy
    u, v = dx * c + dy * s, -dx * s + dy * c
    uc, vc = max(-e.demi_x, min(e.demi_x, u)), max(-e.demi_y, min(e.demi_y, v))
    return math.hypot(u - uc, v - vc), e.cx + uc * c - vc * s, e.cy + uc * s + vc * c


def entree(e: Emprise, x0: float, y0: float, x1: float, y1: float, marge: float = 0.0) -> Optional[float]:
    """Mètres faits sur le segment (x0, y0) -> (x1, y1) avant d'entrer dans le rectangle `e` élargi de `marge` m
    de chaque côté (0 si le départ y est déjà) ; None s'il n'y entre pas (T166 : objet en travers)."""
    c, s = math.cos(e.cap), math.sin(e.cap)
    u, v = (x0 - e.cx) * c + (y0 - e.cy) * s, -(x0 - e.cx) * s + (y0 - e.cy) * c
    du, dv = (x1 - x0) * c + (y1 - y0) * s, -(x1 - x0) * s + (y1 - y0) * c
    debut, fin = 0.0, 1.0
    for p, d, demi in ((u, du, e.demi_x + marge), (v, dv, e.demi_y + marge)):
        if abs(d) < 1e-9:
            if abs(p) > demi:
                return None
            continue
        a, b = sorted(((-demi - p) / d, (demi - p) / d))
        debut, fin = max(debut, a), min(fin, b)
    return debut * math.hypot(du, dv) if debut <= fin else None
