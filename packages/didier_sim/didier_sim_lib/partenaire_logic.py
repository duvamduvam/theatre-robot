"""Logique pure du PARTENAIRE simulé (lot T101, spec docs/spec-T101-partenaire-sim.md §2) — aucun
import ROS ni gz, stdlib seule.

Le partenaire est un cylindre statique des mondes `chantiers` et `stage` (r 0,25 m, h 1,7 m) que
`scripts/partenaire_sim_node` déplace par set_pose, à la direction TENUE aux flèches de la page
scène (`sim/partenaire_cmd`, contrat theatre_contrats.partenaire). Il ne pousse pas Didier (pas de
physique) ; le lidar et la caméra le voient.

Règle : il marche à la vitesse de son allure dans la direction reçue (diagonale comprise : la vitesse
est celle de la marche, pas de chaque axe) tant qu'une commande a moins de SILENCE_ARRET_S ; au-delà
(touche relâchée, page fermée, pont mort), il s'arrête là où il est. Une commande (0, 0) l'arrête aussi.
Il regarde où il marche (`lacet`), et garde ce lacet à l'arrêt.
Direction dans le repère de Didier (spec-suiveur-sim.md §2.2) : son cap est lu quand la direction tenue
CHANGE, puis figé tant qu'elle est tenue — relu à chaque commande, Didier qui suit en tournant
courberait la marche en boucle. `angle` tourne la direction dans ce repère : celui de la vue affichée
sur la page, pour que « haut » s'éloigne de la caméra.
Tout le temps est injecté (horloge du nœud, simulée) : rien ici ne lit l'heure.
"""
from __future__ import annotations

import math
from typing import Optional, Tuple

Point = Tuple[float, float]

VITESSE_M_S = 1.2
# Didier suit à 0,25 m/s au plus (FollowConfig.max_lin) : à 1,2 m/s le personnage le sème.
VITESSES_M_S = {"lente": 0.5, "normale": VITESSE_M_S}
SILENCE_ARRET_S = 0.3
# Où il attend au lancement de la sim, MÊME pose que le modèle `partenaire` des deux mondes
# (gravé par test_partenaire_logic.py contre chantiers.sdf et stage.sdf) : 4,2 m derrière Didier,
# sur sa droite, hors du tracé et des bandes du corps sûr au départ.
DEPART: Point = (-3.0, -3.0)


class Marche:
    """Position du partenaire : `commander` à chaque commande reçue, `avancer(t)` à chaque pas."""

    def __init__(self, depart: Point, t: float):
        self.position: Point = (float(depart[0]), float(depart[1]))
        self.lacet: float = 0.0
        self._direction: Point = (0.0, 0.0)
        self._vitesse: float = VITESSE_M_S
        self._tenue: Optional[tuple] = None    # (dx, dy, repere, angle) dont la direction est figée
        self._t_commande: Optional[float] = None
        self._t: float = t

    def commander(self, dx: int, dy: int, t: float, repere: str = "monde", allure: str = "normale",
                  cap: Optional[float] = None, angle: float = 0.0) -> bool:
        """Direction tenue (-1/0/1 par axe) reçue à l'instant t ; `cap` : lacet de Didier (rad), None
        s'il est inconnu. -> False si la direction ne peut pas être suivie (repère de Didier, cap
        inconnu) : il reste où il est, jamais une direction devinée."""
        self.avancer(t)        # le chemin déjà fait l'est avec l'ancienne direction
        lachee = self._t_commande is None or t - self._t_commande > SILENCE_ARRET_S
        self._t_commande = t
        self._vitesse = VITESSES_M_S[allure]
        if self._tenue == (dx, dy, repere, angle) and not lachee:
            return True
        self._tenue, self._direction = None, (0.0, 0.0)
        if repere == "didier" and cap is None:
            return False
        self._tenue = (dx, dy, repere, angle)
        n = math.hypot(dx, dy)
        if n:
            base = angle + (cap if repere == "didier" else 0.0)
            c, s = math.cos(base), math.sin(base)
            self._direction = ((c * dx - s * dy) / n, (s * dx + c * dy) / n)
            self.lacet = math.atan2(self._direction[1], self._direction[0])
        return True

    def avancer(self, t: float) -> Point:
        """Position à l'instant t : marche jusqu'à t, ou jusqu'à t_commande + SILENCE_ARRET_S."""
        if self._t_commande is not None:
            fin = min(t, self._t_commande + SILENCE_ARRET_S)
            dt = fin - self._t
            if dt > 0:
                self.position = (self.position[0] + self._vitesse * dt * self._direction[0],
                                 self.position[1] + self._vitesse * dt * self._direction[1])
        self._t = max(self._t, t)
        return self.position
