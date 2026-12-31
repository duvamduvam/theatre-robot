"""QUI suivre, en sim (spec-suiveur-sim.md §3 bis) — logique PURE, ZÉRO import ROS, horloge en paramètre.

La position de David (`scene/partenaire`) et celle de Didier (`ground_truth/odom`) disent où David doit
être ; la caméra reste seule à commander l'avance (follow_control). Ici : se tourner vers lui, dire quand
le désigner à la vision, trier les boîtes. Position ou cap périmés = INCONNU : on ne devine jamais.

Repères : lacet et écart en rad, sens anti-horaire (REP-103) — écart > 0 = David à GAUCHE. Azimut
de la vision (target_picker) : [-1..1], +1 = bord DROIT de l'image, donc de signe opposé.
"""
import math

from theatre_contrats.designation import encoder_azimut
from theatre_contrats.partenaire import FRAICHEUR_S

# David tenu, hors de l'axe au-delà de DEBUT : rotation sur place. Elle finit sous FIN (hystérésis), et tant
# qu'il n'est pas tenu (départ, avant chaque désignation) FIN est le seul seuil.
DEBUT_ROTATION_RAD = math.radians(20.0)
FIN_ROTATION_RAD = math.radians(10.0)
# Caméra de Didier : <horizontal_fov> du capteur `camera`, didier_description/urdf/dadou_robot_gz.urdf.xacro
# (égalité gravée par test_guide_suivi.py). Elle est sur l'axe, 4,7 cm derrière base_link : à 2 m et 20°,
# 0,015 d'azimut d'écart, négligé.
CHAMP_CAMERA_RAD = 1.047
# Écart d'azimut admis entre la boîte et David : celui où la vision elle-même tient deux boîtes pour la même
# personne (target_picker, designated_radius) ; 0,5 m de côté à 2,9 m. Il absorbe le retard de l'image et du lissage.
TOLERANCE_AZIMUT = 0.3
# Une boîte admise mais plus loin que ça de l'azimut attendu (3,3° au centre), sans répit depuis SANS_DAVID_MS : peut-être
# un passant pris pour lui (image en retard, David manqué un instant). On désigne de nouveau, au plus proche de lui.
PROCHE_AZIMUT = 0.1
# Hauteur de boîte × distance, mesuré en sim le 29/12 (personnage de 1,88 m) : 2,02 à 2,28 de 3 à 4,7 m, et la
# projection de la caméra donne 2,17. Plus près, il sort du cadre : la hauteur sature à 1 (0,97 vu à 2,05 m).
HAUTEUR_FOIS_DISTANCE = 2.17
# Rapport admis, dans les deux sens, entre la hauteur vue et l'attendue. Mesures : de 0,93 à 1,05. Le reste est pour
# le retard de l'image et du lissage : 0,86 m d'écart au pire (à 2,2 m, David venant vers lui), soit 0,8 s de marche
# à 0,5 m/s chacun. Pas plus large : à 1,4, David à moins de 2,3 m, aucune boîte admise ne fait avancer (cible 0,75).
TOLERANCE_HAUTEUR = 1.4
# David dans l'axe et aucune boîte de lui depuis ce temps (un autre tenu, ou personne) : on désigne de nouveau.
SANS_DAVID_MS = 1000

# Une rotation se juge sur un cap frais (il est publié à 20 Hz ou plus) : figé, il tournait 2 s à l'aveugle (T240).
CAP_ROTATION_MS = 500

TOURNE, FACE, INCONNU = "tourne", "face", "inconnu"

INFO_TOURNE = "il se tourne vers toi"
INFO_SUIT = "il te suit"
INFO_VOIT_PAS = "il ne te voit pas"
INFO_POSITION = "il attend : ta position ou la sienne manque"
INFO_PRES = "il est assez près"


def lacet_depuis_quaternion(z, w):
    """Lacet d'une rotation à plat (rad)."""
    return 2.0 * math.atan2(z, w)


def ecart_de_cap(didier, david):
    """(x, y, lacet) de Didier, (x, y) de David -> de combien tourner vers lui, au plus court, dans [-pi, pi]."""
    x, y, lacet = didier
    return math.remainder(math.atan2(david[1] - y, david[0] - x) - lacet, math.tau)


def azimut_attendu(ecart):
    """Où la vision doit voir David. Projection plane de la caméra : en tangente, pas linéaire."""
    return -math.tan(ecart) / math.tan(CHAMP_CAMERA_RAD / 2)


def hauteur_attendue(distance):
    """Hauteur de la boîte de David à `distance` (m), en fraction de l'image, 1 au plus."""
    return HAUTEUR_FOIS_DISTANCE / max(distance, HAUTEUR_FOIS_DISTANCE)


def texte_info(phase, hauteur, config):
    """Ce que dit la page pendant le suivi. `hauteur` : silhouette lissée, None si aucune boîte retenue."""
    if phase == TOURNE:
        return INFO_TOURNE
    if phase == INCONNU:
        return INFO_POSITION
    if hauteur is None:
        return INFO_VOIT_PAS
    # Même zone morte que l'avance de follow_control : « assez près » = il n'avance plus.
    return INFO_PRES if config.target_height - hauteur <= config.height_deadzone else INFO_SUIT


class GuideSuivi:
    """`position_david` et `pose_didier` à chaque réception, `accepter` à chaque boîte, `avancer` à chaque tick."""

    def __init__(self, max_ang, pas_ang):
        self.max_ang = max_ang   # rad/s, déjà borné par le plafond absolu de follow_control
        self.pas_ang = pas_ang   # rad/s par tick : la rampe
        self._david = None       # (x, y, reçu_ms)
        self._didier = None      # (x, y, lacet, reçu_ms)
        self.demarrer()

    def demarrer(self):
        """Nouveau suivi : personne n'est désigné. Les positions reçues restent."""
        self.designe = False
        self._tenu = False         # une boîte de David acceptée depuis la dernière désignation
        self._vu_ms = None         # dernière boîte de David ou désignation ; None = à désigner, face à lui
        self._proche_ms = None     # dernière boîte tout près de l'azimut de David, ou désignation
        self._ang = 0.0

    def position_david(self, x, y, now_ms):
        self._david = (x, y, now_ms)

    def pose_didier(self, x, y, lacet, now_ms):
        # Un NaN rendrait fausse toute comparaison, donc « dans l'axe » : ignoré, l'ancienne pose se périme.
        if all(map(math.isfinite, (x, y, lacet))):
            self._didier = (x, y, lacet, now_ms)

    def ecart(self, now_ms):
        """Écart de cap vers David, None si sa position ou le cap de Didier manque ou a plus de FRAICHEUR_S."""
        for recu in (self._david, self._didier):
            if recu is None or now_ms - recu[-1] > FRAICHEUR_S * 1000:
                return None
        return ecart_de_cap(self._didier[:3], self._david[:2])

    def accepter(self, azimut, hauteur, confiance, now_ms):
        """La boîte est-elle celle de David ? Jamais avant de l'avoir désigné, ni pendant une rotation."""
        if not all(map(math.isfinite, (azimut, hauteur, confiance))):
            return False
        ecart = self.ecart(now_ms)
        # Au-delà de DEBUT la rotation part au prochain tick ; et derrière lui, la tangente mentirait.
        if ecart is None or self._vu_ms is None or abs(ecart) > DEBUT_ROTATION_RAD:
            return False
        decalage = abs(azimut - azimut_attendu(ecart))
        if decalage > TOLERANCE_AZIMUT:
            return False
        # Dans l'axe mais pas à sa distance : quelqu'un entre eux deux, ou derrière lui.
        attendue = hauteur_attendue(math.dist(self._didier[:2], self._david[:2]))
        if not attendue / TOLERANCE_HAUTEUR <= hauteur <= attendue * TOLERANCE_HAUTEUR:
            return False
        self._tenu, self._vu_ms = True, now_ms
        if decalage <= PROCHE_AZIMUT:
            self._proche_ms = now_ms
        return True

    def avancer(self, now_ms):
        """-> (phase, rotation en rad/s, ordres `designate` à publier dans l'ordre)."""
        ecart = self.ecart(now_ms)
        if ecart is None:
            self._ang = 0.0
            return INCONNU, 0.0, ()
        if self._vu_ms is not None and now_ms - self._vu_ms >= SANS_DAVID_MS:
            self._tenu = False
        # Pas tenu, il va jusque sous FIN avant de désigner David à la vision.
        if abs(ecart) > DEBUT_ROTATION_RAD if self._tenu else abs(ecart) >= FIN_ROTATION_RAD:
            self._tenu, self._vu_ms = False, None
            if now_ms - self._didier[-1] > CAP_ROTATION_MS:
                self._ang = 0.0
                return INCONNU, 0.0, ()
            cible = math.copysign(self.max_ang, ecart)
            self._ang += max(-self.pas_ang, min(self.pas_ang, cible - self._ang))
            return TOURNE, self._ang, ()
        self._ang = 0.0
        # À l'azimut de David, pas « la plus centrée » : un passant plus centré que lui serait repris sans fin (T241).
        ici = encoder_azimut(azimut_attendu(ecart))
        if self._vu_ms is None:
            ordres = (ici,)
        elif now_ms - min(self._vu_ms, self._proche_ms) >= SANS_DAVID_MS:
            ordres = ("off", ici)
        else:
            return FACE, 0.0, ()
        self.designe, self._vu_ms, self._proche_ms = True, now_ms, now_ms
        return FACE, 0.0, ordres
