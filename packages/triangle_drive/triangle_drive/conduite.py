"""Conduite du robot triangle : trois roues motrices orientables. Logique PURE (stdlib), sans ROS.

Repère du robot : x devant, y à gauche, lacet positif vers la gauche. Une roue braquée à 0 roule vers
l'avant. Cotes et règles : concept « triangle-3roues » du dépôt des plans (README, plan-de-route).

Règles, toutes du concept :
- la roue sait rouler dans les deux sens : on prend l'orientation la plus proche de l'actuelle ;
- les fils tournent avec elle : jamais au-delà de ±2 tours, et ils se détordent à l'arrêt ;
- angle des roues inconnu : aucune traction.
"""
import math
from dataclasses import dataclass

RAYON_ROUE = 0.160
RAYON_SOMMETS = 0.370                       # centre du robot -> axe de direction de chaque roue
AZIMUTS = (0.0, 2 * math.pi / 3, 4 * math.pi / 3)   # avant, arrière gauche, arrière droite
POSITIONS = tuple((RAYON_SOMMETS * math.cos(a), RAYON_SOMMETS * math.sin(a)) for a in AZIMUTS)

TORSION_MAX = 4 * math.pi                   # ±2 tours de fils
TORSION_REPOS = math.pi                     # au-delà d'un demi-tour, on détord à l'arrêt
VITESSE_NULLE = 1e-3                        # m/s à la roue : en dessous, son orientation ne compte pas


@dataclass(frozen=True)
class Reglages:
    """Le concept plafonne à 15 km/h ; ces valeurs, bien plus basses, sont celles d'un début."""
    vitesse_max: float = 1.0                # m/s, à la roue la plus rapide
    acceleration: float = 0.8               # m/s²
    freinage: float = 1.5                   # m/s²
    silence_max: float = 0.4                # s sans cmd_vel : arrêt
    mesure_max: float = 0.5                 # s sans angle des roues : arrêt
    attente_detorsion: float = 2.0          # s d'arrêt avant de détordre les fils


def vitesses_aux_roues(vx, vy, lacet, vitesse_max):
    """Vecteur vitesse (m/s) de chaque roue. Trop vite : tout est réduit ensemble, la trajectoire reste."""
    vecteurs = [(vx - lacet * y, vy + lacet * x) for x, y in POSITIONS]
    plus_rapide = max(math.hypot(*v) for v in vecteurs)
    k = min(1.0, vitesse_max / plus_rapide) if plus_rapide else 1.0
    return [(k * x, k * y) for x, y in vecteurs]


def orientation(vecteur, angle):
    """(angle visé, vitesse signée) d'une roue qui est à `angle` (tours compris)."""
    v = math.hypot(*vecteur)
    if v < VITESSE_NULLE:
        return angle, 0.0
    direction = math.atan2(vecteur[1], vecteur[0])
    demi_tours = round((angle - direction) / math.pi)
    while abs(direction + demi_tours * math.pi) > TORSION_MAX:
        demi_tours -= int(math.copysign(1, demi_tours))
    return direction + demi_tours * math.pi, -v if demi_tours % 2 else v


class Conduite:
    """Appeler `ordre` et `mesure` à chaque arrivée, `pas` à cadence fixe.

    `t` : horloge des délais ; `dt` : durée du pas pour les rampes (celle de la physique)."""

    def __init__(self, reglages=Reglages()):
        self.reglages = reglages
        self._ordre, self._t_ordre = (0.0, 0.0, 0.0), -math.inf
        self._angles, self._t_mesure = None, -math.inf
        self._vises = None
        self._vitesses = [0.0, 0.0, 0.0]
        self._arret_depuis = None

    def ordre(self, vx, vy, lacet, t):
        if all(map(math.isfinite, (vx, vy, lacet))):
            self._ordre, self._t_ordre = (vx, vy, lacet), t
        else:
            self._ordre = (0.0, 0.0, 0.0)

    def mesure(self, angles, t):
        if all(map(math.isfinite, angles)):
            self._angles, self._t_mesure = list(angles), t

    def pas(self, t, dt):
        """(angles visés, vitesses de rotation des roues en rad/s), ou None : jamais mesurées, ne rien dire."""
        if self._angles is None:
            return None
        r = self.reglages
        ordre = self._ordre if t - self._t_ordre <= r.silence_max else (0.0, 0.0, 0.0)
        voulues = [0.0, 0.0, 0.0]
        if t - self._t_mesure > r.mesure_max:
            self._vitesses = voulues            # à l'aveugle : arrêt sec, la direction ne bouge plus
            return self._vises or self._angles, self._vitesses
        vecteurs = vitesses_aux_roues(*ordre, r.vitesse_max)
        if max(math.hypot(*v) for v in vecteurs) < VITESSE_NULLE:
            self._a_l_arret(t)
        else:
            self._arret_depuis = None
            choix = [orientation(v, a) for v, a in zip(vecteurs, self._angles)]
            self._vises = [angle for angle, _ in choix]
            # Aucune traction tant qu'une roue est à plus de 45° de sa direction, pleine une fois alignées.
            ecart = max(abs(v - a) for v, a in zip(self._vises, self._angles))
            traction = math.cos(2 * ecart) if ecart < math.pi / 4 else 0.0
            voulues = [traction * v for _, v in choix]
        self._rampe(voulues, dt)
        return self._vises, [v / RAYON_ROUE for v in self._vitesses]

    def _a_l_arret(self, t):
        """Un arrêt arrête aussi la direction ; les fils trop tordus se détordent ensuite."""
        if self._arret_depuis is None:
            self._arret_depuis, self._vises = t, list(self._angles)
        elif t - self._arret_depuis >= self.reglages.attente_detorsion and not any(self._vitesses):
            self._vises = [v - math.pi * round(v / math.pi) if abs(v) > TORSION_REPOS else v for v in self._vises]

    def _rampe(self, voulues, dt):
        """Les trois roues changent de vitesse ENSEMBLE : la plus lente à suivre donne le rythme."""
        ecarts = [v - a for v, a in zip(voulues, self._vitesses)]
        plus_grand = max(map(abs, ecarts))
        if plus_grand == 0.0:
            return
        freine = max(map(abs, voulues)) < max(map(abs, self._vitesses))
        limite = (self.reglages.freinage if freine else self.reglages.acceleration) * dt
        if plus_grand <= limite:
            self._vitesses = list(voulues)
        else:
            self._vitesses = [a + e * limite / plus_grand for a, e in zip(self._vitesses, ecarts)]
