"""Où sont les gens que la caméra voit (T282) — logique PURE, sim seulement (la pose de Didier y est connue).

Une seule caméra : la distance se déduit deux fois, des PIEDS (la caméra est horizontale, à hauteur connue : aucun
besoin de la taille de la personne) et de la HAUTEUR de la boîte (taille supposée). La plus COURTE des deux est gardée :
se tromper fait s'arrêter trop tôt, jamais dans quelqu'un (un enfant, pris pour un adulte, paraîtrait plus loin). Le
corps sûr garde les roues dans tous les cas, et il est le SEUL garde quand le bas du corps est caché (banc, autre personne) :
la boîte finit trop haut, les deux distances s'allongent ensemble. Un adulte caché de plus de 30 cm est refusé
(PIEDS_TROP_LOIN) ; caché de moins, ou un enfant caché, il est cru plus loin qu'il n'est.
"""
import math
from typing import Optional, Tuple

from theatre_contrats.objets import GENS as ALIAS, PORTEE_M, Pose
from theatre_contrats.personnes import Boite

NOM = "passant"
DESC = "quelqu'un que tu vois"
EMPRISE_M = 0.3
# Ils marchent : plus vus depuis ce délai, ils ne sont plus où ils étaient.
VIE_S = 4.0
# Son nom reste réservé après : une demande préparée pour lui ne doit pas désigner le suivant.
NOM_LIBRE_S = 10.0
# Les plus proches seulement : une foule chasserait les objets de la carte des textes et de la télécommande.
PASSANTS_MAX = 3
# Deux boîtes d'une même image plus proches que ça : la même personne, ou deux qui se touchent.
MEME_PERSONNE_M = 0.5

# Caméra de Didier, didier_description/urdf/dadou_robot_gz.urdf.xacro (égalité gravée par test_passants.py).
DEMI_LARGEUR = math.tan(1.047 / 2)         # à 1 m
DEMI_HAUTEUR = DEMI_LARGEUR * 480 / 640
CAMERA_HAUTEUR_M = 0.895
TAILLE_M = 1.70
# Celle du détecteur (person_tracker_node, score_threshold) : à 8 m il note les gens de 0,41 à 0,52, plus haut ils
# clignotaient dans la liste (essai du 31/12). Le vrai tri, c'est l'accord entre les pieds et la taille, plus bas.
CONFIANCE_MIN = 0.4
# Pieds coupés par le bas de l'image : il est plus près que le premier point du sol que la caméra voit.
BAS_COUPE = 0.98
PIEDS_VUS_M = CAMERA_HAUTEUR_M / DEMI_HAUTEUR
# Dit alors à cette distance : « déjà là » (objets.DEJA_LA_M, 2 m), même au bord de l'image. Il n'avance pas.
TOUT_PRES_M = 1.5
# Les deux distances s'écartent plus que ça : pas une personne debout et entière (cachée, assise, ou une statue au loin).
DESACCORD_MAX = 1.6
# Pieds plus loin que la taille ne le dit : le bas est caché. 1,2 laisse passer 2 m de haut.
PIEDS_TROP_LOIN = 1.2
# Erreur sur la distance : 10 %, soit 1 m, la borne d'une cible, à PORTEE_M.
SIGMA_PART = 0.10
SIGMA_MIN_M = 0.3
# Autour du partenaire, dont la position est connue : c'est lui, pas un passant.
PARTENAIRE_M = 1.5
PARTENAIRE_PART = 0.2


def distance(b: Boite) -> Optional[float]:
    """Profondeur (m) de la personne devant la caméra, None si la boîte ne permet pas de le dire."""
    if b.confiance < CONFIANCE_MIN or b.hauteur <= 0:
        return None
    par_taille = TAILLE_M / (2 * DEMI_HAUTEUR * b.hauteur)
    if b.bas >= BAS_COUPE:
        return min(par_taille, TOUT_PRES_M)
    sous_horizon = 2 * b.bas - 1
    if sous_horizon <= 0:
        return None
    par_pieds = PIEDS_VUS_M / sous_horizon
    if par_pieds > PIEDS_TROP_LOIN * par_taille or par_taille > DESACCORD_MAX * par_pieds:
        return None
    return min(par_taille, par_pieds)


def placer(b: Boite, pose: Pose) -> Optional[Tuple[float, float, float]]:
    """(x, y, sigma) dans le repère de la pose, None si on ne sait pas ou si c'est hors de portée."""
    d = distance(b)
    if d is None:
        return None
    gauche = -b.azimut * DEMI_LARGEUR * d
    loin = math.hypot(d, gauche)
    if loin > PORTEE_M:
        return None
    cap = math.radians(pose.cap_deg)
    return (pose.x + d * math.cos(cap) - gauche * math.sin(cap), pose.y + d * math.sin(cap) + gauche * math.cos(cap),
            max(SIGMA_MIN_M, SIGMA_PART * loin))
