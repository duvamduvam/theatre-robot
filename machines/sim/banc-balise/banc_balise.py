"""Banc : une balise radio portée par David suffit-elle à dire QUI suivre ? (docs/etude-identification-acteur.md §4.4)

QUOI : le VRAI code du suivi (GuideSuivi, FollowControl, TargetPicker) en boucle fermée dans un monde plat, sans ROS
       ni Gazebo : David marche, des passants traversent et le cachent. La position de David ne vient plus de la
       vérité, mais d'une balise à défauts : bruit d'angle et de distance, retard, mesures perdues ou aberrantes,
       avant et arrière confondus (deux antennes ne les distinguent pas), corps de David qui masque la balise.
POURQUOI : savoir quelle précision exiger AVANT d'acheter. Les défauts sont des hypothèses, pas des mesures.
    python3 banc_balise.py [--essais 100]        (vingt secondes environ)
"""
import argparse
import math
import pathlib
import random
import statistics
import sys
from collections import deque
from types import SimpleNamespace

RACINE = pathlib.Path(__file__).resolve().parents[3] / "packages"
for paquet in ("didier_core", "didier_vision", "theatre_contrats"):
    sys.path.insert(0, str(RACINE / paquet))

from didier_core.move.follow_control import FollowConfig, FollowControl  # noqa: E402
from didier_core.move.guide_suivi import CHAMP_CAMERA_RAD, FACE, TOURNE, GuideSuivi  # noqa: E402
from didier_vision.tracking.target_picker import TargetPicker  # noqa: E402
from theatre_contrats.designation import lire_azimut  # noqa: E402

PAS_S, DUREE_S, PASSANTS = 0.1, 60.0, 6
CONFIG = FollowConfig(target_height=0.75, max_lin=0.5)      # ceux de la sim (complement_sim.launch.py)
HAUTEUR = 2.17                                              # guide_suivi.HAUTEUR_FOIS_DISTANCE, pour 1,88 m
MEMOIRE_S, AILLEURS_M = 3.0, 1.0      # « ailleurs » : un passant à plus de 1 m de David
PERDU_S, SANS_BOITE_S = 10.0, 30.0                          # person_follower_node

# angle_deg, distance_m : écarts-types. L'erreur d'angle DURE (reflets, corps) : elle change en MEMOIRE_S, sinon un
# filtre la gommerait et le banc serait trop optimiste. perte, aberrant : probabilités par mesure. retourne : avant/arrière confondus.
# masque : probabilité de perdre une mesure quand David fait face à Didier (balise dans son dos). mediane : filtre.
PARFAITE = dict(angle_deg=0, distance_m=0, perte=0, aberrant=0, retourne=False, masque=0, mediane=1, retard=0)
REELLE = dict(PARFAITE, distance_m=0.15, perte=0.1, aberrant=0.05, masque=0.5, retard=2)


class Balise:
    def __init__(self, hasard, d):
        self.h, self.d, self.file, self.mesures = hasard, d, deque(), deque(maxlen=d["mediane"])
        self.erreur = hasard.gauss(0, 1)

    def lire(self, distance, angle, de_face):
        """-> (distance, angle) dans le repère de Didier, ou None. Une mesure tous les pas, `retard` pas plus tard."""
        h, d = self.h, self.d
        mesure, k = None, math.exp(-PAS_S / MEMOIRE_S)
        self.erreur = k * self.erreur + math.sqrt(1 - k * k) * h.gauss(0, 1)
        if h.random() >= d["perte"] and not (de_face and h.random() < d["masque"]):
            a = angle + math.radians(d["angle_deg"] * self.erreur)
            if d["retourne"]:
                a = math.asin(math.sin(a))      # deux antennes : seul le sinus de l'angle est connu
            if h.random() < d["aberrant"]:
                a = h.uniform(-math.pi / 2, math.pi / 2)
            mesure = (max(0.1, distance + h.gauss(0, d["distance_m"])), a)
        self.file.append(mesure)
        mesure = self.file.popleft() if len(self.file) > d["retard"] else None
        if mesure is None:
            return None
        self.mesures.append(mesure)
        return tuple(statistics.median(m[i] for m in self.mesures) for i in (0, 1))


def boites(didier, gens):
    """Ce que voit la caméra : (qui, boîte), un corps plus proche cache ceux qui sont derrière lui."""
    vus = []
    for qui, (x, y, taille) in enumerate(gens):
        d = math.hypot(x - didier[0], y - didier[1])
        a = math.remainder(math.atan2(y - didier[1], x - didier[0]) - didier[2], math.tau)
        if abs(a) < CHAMP_CAMERA_RAD / 2 and 0.5 < d < 12:
            vus.append((d, a, qui, taille))
    vus.sort()
    sortie = []
    for i, (d, a, qui, taille) in enumerate(vus):
        if all(abs(a - b) > 0.2 / e for e, b, _, _ in vus[:i]):
            c, h, w = -math.tan(a) / math.tan(CHAMP_CAMERA_RAD / 2), min(1, HAUTEUR * taille / 1.88 / d), 0.3 / d
            sortie.append((qui, SimpleNamespace(x1=(1 + c - w) * 320, x2=(1 + c + w) * 320, y1=(1 - h) * 240,
                                                y2=(1 + h) * 240, score=0.8)))
    return sortie


def essai(graine, defauts):
    h = random.Random(graine)                       # la scène : la même pour toutes les balises
    balise = Balise(random.Random(graine + 10_000), defauts)
    didier, cap0 = [0.0, 0.0, 0.0], h.choice((0, math.pi / 2, math.pi, -math.pi / 2))
    david, but = [3 * math.cos(cap0), 3 * math.sin(cap0)], None
    passants = []
    suivi, guide, vision = FollowControl(CONFIG), GuideSuivi(0.6, 0.15), TargetPicker()
    suivi.set_enabled(True)
    tenu, phase, vue, boite, bilan = None, None, 0.0, 0.0, dict(david=0.0, autre=0.0, ailleurs=0.0, metres=0.0, coupe=None)
    vus = deque([[], []], maxlen=2)                 # l'image arrive un pas plus tard
    for pas in range(int(DUREE_S / PAS_S)):
        t = pas * PAS_S
        ms = int(t * 1000)
        if but is None or math.dist(but, david) < 0.3:      # il s'éloigne de Didier par à-coups, ou s'arrête
            a = math.atan2(david[1] - didier[1], david[0] - didier[0]) + h.uniform(-1.2, 1.2)
            but, pause = [david[0] + 3 * math.cos(a), david[1] + 3 * math.sin(a)], t + h.uniform(0, 5)
        marche = t > pause and math.dist(david, didier[:2]) < 6
        cap = math.atan2(but[1] - david[1], but[0] - david[0])
        if marche:
            david[0] += 0.5 * PAS_S * math.cos(cap); david[1] += 0.5 * PAS_S * math.sin(cap)
        while len(passants) < PASSANTS:                     # ils traversent autour de Didier et David
            a, v = h.uniform(0, math.tau), h.uniform(0, 1.3)
            c = [didier[0] + 6 * math.cos(a), didier[1] + 6 * math.sin(a)]
            vers = math.atan2((didier[1] + david[1]) / 2 - c[1], (didier[0] + david[0]) / 2 - c[0]) + h.uniform(-.6, .6)
            passants.append([*c, h.uniform(1.55, 1.9), v * math.cos(vers), v * math.sin(vers), t + h.uniform(8, 20)])
        for p in passants:
            p[0] += p[3] * PAS_S; p[1] += p[4] * PAS_S
        passants = [p for p in passants if t < p[5]]

        distance = math.dist(david, didier[:2])
        vers_david = math.atan2(david[1] - didier[1], david[0] - didier[0])
        de_face = not marche or math.cos(cap - vers_david) < 0      # à l'arrêt, il regarde Didier
        lu = balise.lire(distance, math.remainder(vers_david - didier[2], math.tau), de_face)
        if lu is not None:
            guide.pose_didier(0.0, 0.0, 0.0, ms)
            guide.position_david(lu[0] * math.cos(lu[1]), lu[0] * math.sin(lu[1]), ms)

        vus.append(boites(didier, [(*david, 1.88)] + [p[:3] for p in passants]))
        cible = vision.update([b for _, b in vus[0]], 640, 480)
        if cible is not None and guide.accepter(cible.azimuth, cible.height, cible.confidence, ms):
            suivi.update(cible.azimuth, cible.height, cible.confidence, ms)
            vue = boite = t
            brut = vision._last_raw_azimuth
            qui = min(vus[0], key=lambda v: abs((v[1].x1 + v[1].x2) / 640 - 1 - brut))[0]
            tenu = "david" if qui == 0 else "autre"
            if qui and qui <= len(passants) and math.dist(passants[qui - 1][:2], david) > AILLEURS_M:
                tenu = "ailleurs"
        elif t - vue > 0.6:
            tenu = None
        if t - boite >= SANS_BOITE_S or t - vue >= PERDU_S:
            bilan["coupe"] = t
            break
        nouvelle, rotation, ordres = guide.avancer(ms)
        if TOURNE in (nouvelle, phase):
            vue = t
        if nouvelle not in (FACE, phase):
            suivi.set_enabled(False); suivi.set_enabled(True)
        phase = nouvelle
        for ordre in ordres:
            vision.release() if ordre == "off" else vision.designate(lire_azimut(ordre))
        lin, ang = (0.0, rotation) if phase == TOURNE else (suivi.tick(ms) or (0.0, 0.0))
        didier[2] += ang * PAS_S
        didier[0] += lin * PAS_S * math.cos(didier[2]); didier[1] += lin * PAS_S * math.sin(didier[2])
        if tenu:
            bilan[tenu] += PAS_S
            bilan["metres"] += lin * PAS_S if tenu == "ailleurs" else 0
    bilan["duree"] = t
    return bilan


def ligne(nom, defauts, essais):
    b = [essai(g, defauts) for g in range(essais)]
    duree = sum(x["duree"] for x in b)
    print(f"{nom:<44}| {100 * sum(x['david'] for x in b) / duree:5.0f} % | {100 * sum(x['autre'] for x in b) / duree:5.1f} % |"
          f" {100 * sum(x['ailleurs'] for x in b) / duree:5.1f} % |"
          f" {60 * sum(x['metres'] for x in b) / duree:5.2f} m | {sum(x['coupe'] is not None for x in b):3d}/{essais}", flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--essais", type=int, default=100)
    n = a.parse_args().essais
    print(f"{'balise':<44}| David   | collé à lui | ailleurs | roulé vers ailleurs, par min | suivis coupés")
    ligne("position exacte (la sim d'aujourd'hui)", PARFAITE, n)
    for angle in (5, 10, 15, 20, 30):
        ligne(f"angle à ± {angle}° seul", dict(PARFAITE, angle_deg=angle), n)
    ligne("avant/arrière confondus seul", dict(PARFAITE, retourne=True), n)
    for angle in (5, 10, 20):
        ligne(f"tous les défauts, ± {angle}°", dict(REELLE, angle_deg=angle, retourne=True), n)
        ligne(f"tous les défauts, ± {angle}°, médiane de 7", dict(REELLE, angle_deg=angle, retourne=True, mediane=7), n)
    ligne("idem ± 10°, médiane, sans la confusion", dict(REELLE, angle_deg=10, mediane=7), n)


if __name__ == "__main__":
    main()
