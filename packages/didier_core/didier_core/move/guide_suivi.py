"""QUI suivre, en sim (spec-suiveur-sim.md §3 bis) — logique PURE, ZÉRO import ROS, horloge en paramètre.

La position de David (`scene/partenaire`) et celle de Didier (`ground_truth/odom`) disent où David doit
être ; la caméra reste seule à commander l'avance (follow_control). Ici : se tourner vers lui, dire quand
le désigner à la vision, trier les boîtes. Position ou cap périmés = INCONNU : on ne devine jamais.

Repères : lacet et écart en rad, sens anti-horaire (REP-103) — écart > 0 = David à GAUCHE. Azimut
de la vision (target_picker) : [-1..1], +1 = bord DROIT de l'image, donc de signe opposé.
"""
import math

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
# David dans l'axe et aucune boîte de lui depuis ce temps (un autre tenu, ou personne) : on désigne de nouveau.
SANS_DAVID_MS = 1000
# Tourner plus que cela sans une seule boîte de David, d'affilée ou en plusieurs fois : le suivi se coupe.
ROTATION_MAX_MS = 20000

TOURNE, FACE, INCONNU = "tourne", "face", "inconnu"

INFO_TOURNE = "il se tourne vers toi"
INFO_SUIT = "il te suit"
INFO_VOIT_PAS = "il ne te voit pas"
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


def texte_info(phase, hauteur, config):
    """Ce que dit la page pendant le suivi. `hauteur` : silhouette lissée, None si aucune boîte retenue."""
    if phase == TOURNE:
        return INFO_TOURNE
    if phase == INCONNU or hauteur is None:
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
        self.rotation_ms = 0       # temps passé à tourner depuis la dernière boîte de David (ou le départ)
        self._tenu = False         # une boîte de David acceptée depuis la dernière désignation
        self._vu_ms = None         # dernière boîte de David ou désignation ; None = à désigner, face à lui
        self._tourne_ms = None     # dernier tick, s'il tournait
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

    def accepter(self, azimut, now_ms):
        """La boîte est-elle celle de David ? Jamais avant de l'avoir désigné, ni pendant une rotation."""
        ecart = self.ecart(now_ms)
        # Au-delà de DEBUT la rotation part au prochain tick ; et derrière lui, la tangente mentirait.
        if ecart is None or self._vu_ms is None or abs(ecart) > DEBUT_ROTATION_RAD:
            return False
        if abs(azimut - azimut_attendu(ecart)) > TOLERANCE_AZIMUT:
            return False
        self._tenu, self._vu_ms, self.rotation_ms = True, now_ms, 0
        return True

    def avancer(self, now_ms):
        """-> (phase, rotation en rad/s, ordres `designate` à publier dans l'ordre)."""
        if self._tourne_ms is not None:
            self.rotation_ms += now_ms - self._tourne_ms
            self._tourne_ms = None
        ecart = self.ecart(now_ms)
        if ecart is None:
            self._ang = 0.0
            return INCONNU, 0.0, ()
        if self._vu_ms is not None and now_ms - self._vu_ms >= SANS_DAVID_MS:
            self._tenu = False
        # Pas tenu, il va jusque sous FIN : la vision désigne la personne la plus centrée, ce doit être lui.
        if abs(ecart) > DEBUT_ROTATION_RAD if self._tenu else abs(ecart) >= FIN_ROTATION_RAD:
            self._tenu, self._vu_ms, self._tourne_ms = False, None, now_ms
            cible = math.copysign(self.max_ang, ecart)
            self._ang += max(-self.pas_ang, min(self.pas_ang, cible - self._ang))
            return TOURNE, self._ang, ()
        self._ang = 0.0
        if self._vu_ms is None:
            ordres = ("on",)
        elif now_ms - self._vu_ms >= SANS_DAVID_MS:
            ordres = ("off", "on")
        else:
            return FACE, 0.0, ()
        self.designe, self._vu_ms = True, now_ms
        return FACE, 0.0, ordres
