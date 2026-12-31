"""Validité des points et d'un balayage, masques, témoin (spec A0 §4.2-4.3) — PUR.

Convention des MASQUES (dans `laser_frame`, degrés, sens trigonométrique) : un
masque `[debut, fin]` couvre l'arc parcouru de `debut` à `fin` en tournant dans
le sens des angles CROISSANTS, bornes comprises, angles pris modulo 360. Donc :
`[90, 270]` = le demi-tour arrière (passe par 180°) ; `[170, 190]` = ±10° autour
de l'arrière ; `[350, 10]` et `[-10, 10]` = ±10° autour de l'avant (passe par 0) ;
`[270, 90]` = le demi-tour AVANT (l'ordre compte). Un masque dont `fin − debut`
vaut 360 ou plus couvre tout le tour ; `debut == fin` ne couvre que cet angle.

Le TÉMOIN (§4.2) : des auto-retours stables du corps, mesurés au banc. Ils sont
dans un secteur masqué (ce ne sont pas des obstacles) ; on les cherche donc parmi
les rayons BRUTS : distance finie dans `distance_m`, angle dans `secteur_deg`
(même convention qu'un masque). Moins de `points_min` → balayage invalide
(capteur aveuglé : capot, vitre sale, laser coupé).
"""
import math
from dataclasses import dataclass

from didier_corps_sur.geometrie import Caisse, PoseLidar, distance_caisse, distance_essieu, point_dans_base

# Motifs d'invalidité d'un balayage (§4.3), dans l'ordre où ils sont examinés.
RAYONS_INSUFFISANTS = "rayons_insuffisants"
STAMP_NON_CROISSANT = "stamp_non_croissant"
TROP_VIEUX = "trop_vieux"
STAMP_FUTUR = "stamp_futur"
TEMOIN_ABSENT = "temoin_absent"
GEOMETRIE_INVALIDE = "geometrie_invalide"
RAYONS_ILLISIBLES = "rayons_illisibles"

# T304 : au-delà de cette part de rayons NaN hors masque, le balayage ne prouve plus que la voie est libre
# (2 % d'un tour = 7°, soit 7 cm à 0,60 m). Le pilote du C1 n'en émet pas : sans écho, il écrit +inf.
PART_ILLISIBLE_MAX = 0.02
# Un balayage fait un tour complet, à 5 % près : la couverture (couverture.py) est calculée pour un tour.
TOUR_MIN, TOUR_MAX = 0.95 * math.tau, 1.05 * math.tau


@dataclass(frozen=True)
class Temoin:
    exige: bool
    secteur_deg: tuple[float, float]
    distance_m: tuple[float, float]
    points_min: int


@dataclass(frozen=True)
class ParametresBalayage:
    portee_min_m: float
    portee_max_m: float
    rayons_min: int
    age_max_reception_s: float
    avance_max_s: float
    masques_deg: tuple[tuple[float, float], ...]
    temoin: Temoin


@dataclass(frozen=True)
class Lecture:
    """Résultat d'un balayage. `valide` = il nourrit le chien de garde du
    capteur ; `d_min_m` = plus petite distance à la caisse des points valides
    (`inf` s'il n'y en a aucun) — calculée même pour un balayage invalide, pour
    que l'appelant puisse appliquer l'entrée immédiate en ARRET (§5.1) ;
    `d_essieu_m` = plus petite distance à l'ESSIEU des mêmes points (cercle de
    pivot, T90-a), même règle."""
    motifs: tuple[str, ...]
    d_min_m: float
    retour_dans_caisse: bool
    rayons: int
    points_valides: int
    temoin_points: int
    d_essieu_m: float

    @property
    def valide(self) -> bool:
        return not self.motifs


def dans_arc(angle_deg: float, debut_deg: float, fin_deg: float) -> bool:
    """Vrai si l'angle est dans l'arc [debut → fin] parcouru en sens croissant
    (convention du module, voir la docstring)."""
    if fin_deg - debut_deg >= 360.0:
        return True
    etendue = (fin_deg - debut_deg) % 360.0
    return (angle_deg - debut_deg) % 360.0 <= etendue


def dans_masque(angle_deg: float, masques_deg: tuple[tuple[float, float], ...]) -> bool:
    return any(dans_arc(angle_deg, debut, fin) for debut, fin in masques_deg)


def lire_balayage(params: ParametresBalayage, caisse: Caisse, pose: PoseLidar,
                  stamp_s: float, stamp_precedent_s: float | None, maintenant_s: float,
                  angle_min: float, increment: float, distances: list[float]) -> Lecture:
    """Un `LaserScan` (horodatage, horloge du nœud, géométrie, `ranges`) → `Lecture`.

    Lecture d'un rayon hors masque (T304, T309) : dans [portee_min, portee_max] = un point ; SOUS
    portee_min, `-inf` compris = quelque chose touche le lidar, compté comme un point à portee_min ;
    au-delà de portee_max, `+inf` compris = libre ; NaN = illisible, jamais « libre ».
    Le balayage est valide si : au moins `rayons_min` rayons lisibles ; au plus `PART_ILLISIBLE_MAX` de
    rayons illisibles hors masque ; un tour complet ; `stamp` strictement
    postérieur au précédent (un republieur figé ne nourrit rien) ; âge à la
    réception ≤ `age_max_reception_s` ; `stamp` en avance sur l'horloge du nœud d'au plus
    `avance_max_s` (T86, décidé le 06/12 : 0,2 s, écart d'horloges Pi/lidar ; au-delà, refus
    `stamp_futur`) ; témoin présent s'il est exigé.
    Tous les motifs trouvés sont rendus (diagnostic), pas seulement le premier.
    """
    motifs = []
    assez = sum(1 for r in distances if not math.isnan(r)) >= params.rayons_min
    if not assez:
        motifs.append(RAYONS_INSUFFISANTS)
    if stamp_precedent_s is not None and not stamp_s > stamp_precedent_s:
        motifs.append(STAMP_NON_CROISSANT)
    if maintenant_s - stamp_s > params.age_max_reception_s:
        motifs.append(TROP_VIEUX)
    if stamp_s - maintenant_s > params.avance_max_s:
        motifs.append(STAMP_FUTUR)
    placable = math.isfinite(angle_min) and math.isfinite(increment) and increment != 0
    if not placable or assez and not TOUR_MIN <= abs(increment) * len(distances) <= TOUR_MAX:
        motifs.append(GEOMETRIE_INVALIDE)
    if not placable:        # un tour incomplet, lui, montre encore l'obstacle qu'il voit (§5.1)
        return Lecture(tuple(motifs), math.inf, False, len(distances), 0, 0, math.inf)

    d_min = d_essieu = math.inf
    valides = 0
    temoin = illisibles = 0
    t = params.temoin
    for i, r in enumerate(distances):
        angle = angle_min + i * increment
        angle_deg = math.degrees(angle)
        if t.exige and t.distance_m[0] <= r <= t.distance_m[1] \
                and dans_arc(angle_deg, t.secteur_deg[0], t.secteur_deg[1]):
            temoin += 1
        if r > params.portee_max_m or dans_masque(angle_deg, params.masques_deg):
            continue
        if math.isnan(r):
            illisibles += 1
            continue
        r = max(r, params.portee_min_m)
        valides += 1
        x, y = point_dans_base(pose, angle, r)
        d_min = min(d_min, distance_caisse(caisse, x, y))
        d_essieu = min(d_essieu, distance_essieu(caisse, x, y))
    if t.exige and temoin < t.points_min:
        motifs.append(TEMOIN_ABSENT)
    if illisibles > PART_ILLISIBLE_MAX * len(distances):
        motifs.append(RAYONS_ILLISIBLES)
    # Un retour hors masque DANS la caisse = obstacle (motif retour_dans_caisse) :
    # des masques faux se voient tout de suite, Didier ne bouge pas (§4.2).
    return Lecture(tuple(motifs), d_min, d_min == 0.0, len(distances), valides, temoin, d_essieu)
