"""Pilote toucher du matériel (spec L4 §13.3, décision 53) : le XPT2046 de l'écran KeDei, lu par le
pilote `ads7846` du noyau (axes redressés par l'overlay de machine.yml), en evdev sur
`toucher.peripherique`. `lire()` vide les évènements en attente et rend UN (x, y) en pixels 480 × 320
par contact, à l'appui (décision 37) : rien au relâchement, rien pendant que le doigt glisse.

Deux fonctions PURES, testées sans evdev : `contacts` (BTN_TOUCH à 1, puis la position de chaque
SYN_REPORT : dès que les ECHANTILLONS derniers sont proches les uns des autres (PROCHE_BRUTS par axe),
leur MÉDIANE fait le contact — D47, décision 70 : une dalle résistive donne mal le premier échantillon,
E1 a mesuré (1991, 676) pour une croix en (3715, 638), soit un autre onglet ; ≈ 30 ms de plus avant
d'agir. Un appui relâché avant d'être stable ne rend rien. Un appui qui suit un relâchement de moins de
REBOND_S est ignoré, le repli de la décision 53 appliqué après E1 : 51 contacts pour 50 appuis le
02/12 ; une heure noyau qui RECULE (l'heure système, réglée par NTP) ne fait pas un rebond) et
`brut_vers_pixel` (bilinéaire sur les quatre coins de `toucher.coins` : deux coins ne suffisent pas,
les quatre mesurés ne forment pas un rectangle, §13.0 fait 14).

Santé : `absent` (chemin vide, périphérique introuvable ou disparu ; nouvel essai une fois par
seconde) ou `ok` (ouvert). Jamais d'exception ni d'attente (décision 45) : on ne lit que ce que
`select` dit prêt. Ce qu'il ne voit pas : une dalle qui ne répond plus n'émet rien, comme un écran
que personne ne touche. evdev est importé À L'APPEL (décision 44).
"""
import select
import time

from theatre_gabarit.pilotes import ABSENT, OK

from telecommande_core.ecran import HAUTEUR, LARGEUR
from telecommande_core.reglages import COINS

# Codes du noyau (linux/input-event-codes.h), gravés en nombres : les fonctions pures n'importent pas evdev.
EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
SYN_REPORT, ABS_X, ABS_Y, BTN_TOUCH = 0, 0, 1, 330
# Les croix du calibrage, à 20 px des bords, dans l'ordre de reglages.COINS.
CROIX = dict(zip(COINS, ((20, 20), (LARGEUR - 20, 20), (LARGEUR - 20, HAUTEUR - 20), (20, HAUTEUR - 20))))
# (dernier ABS_X, dernier ABS_Y, appui en attente de sa position stable, heure noyau du dernier
# relâchement, les derniers échantillons de cet appui)
DEPART = (None, None, False, None, ())
REBOND_S = 0.060                # décision 53 : la dalle résistive rebondit, un appui en donnait deux
ECHANTILLONS = 3                # décision 70 : trois échantillons consécutifs proches, leur médiane
# Proches = à 100 bruts au plus les uns des autres sur chaque axe, soit ≈ 13 px en x et ≈ 10 px en y
# (coins de E1 : 3 323 bruts pour 440 px, 2 894 pour 280) : moins que le plus petit onglet (60 × 34 px)
# et loin des 1 700 bruts du contact aberrant de E1 ; le doigt posé, lui, bouge de quelques bruts.
PROCHE_BRUTS = 100
ITERATIONS = 8                  # Newton sur un quadrilatère presque rectangle : 3 suffisent, 8 sans compter
ESSAI_S = 1.0


def _mediane(serie):
    """La médiane de chaque axe, si les échantillons sont proches ; sinon None."""
    xs, ys = sorted(e[0] for e in serie), sorted(e[1] for e in serie)
    if xs[-1] - xs[0] > PROCHE_BRUTS or ys[-1] - ys[0] > PROCHE_BRUTS:
        return None
    return xs[len(xs) // 2], ys[len(ys) // 2]


def contacts(evenements, etat=DEPART):
    """(type, code, valeur, heure noyau en s) -> ([(x, y) bruts], état suivant). La position d'un
    échantillon est la DERNIÈRE lue : le noyau n'émet un ABS que si sa valeur change. Chaque SYN_REPORT
    d'un appui en attente est un échantillon ; les ECHANTILLONS derniers, proches, donnent le contact
    (leur médiane), une fois. Un BTN_TOUCH 1 sans position connue attend la sienne ; un BTN_TOUCH 0 ne
    rend rien, abandonne un appui pas encore stable et date le relâchement : un BTN_TOUCH 1 moins de
    REBOND_S après lui est un rebond, ignoré (une heure qui recule n'en est pas un)."""
    x, y, appui, relache, serie = etat
    bruts = []
    for type_, code, valeur, t_s in evenements:
        if type_ == EV_ABS and code == ABS_X:
            x = valeur
        elif type_ == EV_ABS and code == ABS_Y:
            y = valeur
        elif type_ == EV_KEY and code == BTN_TOUCH and valeur == 0:
            relache, appui, serie = t_s, False, ()
        elif type_ == EV_KEY and code == BTN_TOUCH and valeur == 1:
            appui, serie = relache is None or not 0 <= t_s - relache < REBOND_S, ()
        elif type_ == EV_SYN and code == SYN_REPORT and appui and x is not None and y is not None:
            serie = (serie + ((x, y),))[-ECHANTILLONS:]
            stable = _mediane(serie) if len(serie) == ECHANTILLONS else None
            if stable is not None:
                appui, serie = False, ()
                bruts.append(stable)
    return bruts, (x, y, appui, relache, serie)


def brut_vers_pixel(x, y, coins):
    """Brut -> pixel, borné à l'écran. Les quatre coins bruts sont l'image des quatre croix par une
    application bilinéaire ; on l'inverse par Newton (u, v de 0 à 1 entre les croix)."""
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = (coins[nom] for nom in COINS)   # HG, HD, BD, BG
    u = v = 0.5
    for _ in range(ITERATIONS):
        ex = (1 - u) * (1 - v) * ax + u * (1 - v) * bx + u * v * cx + (1 - u) * v * dx - x
        ey = (1 - u) * (1 - v) * ay + u * (1 - v) * by + u * v * cy + (1 - u) * v * dy - y
        dux, duy = (1 - v) * (bx - ax) + v * (cx - dx), (1 - v) * (by - ay) + v * (cy - dy)
        dvx, dvy = (1 - u) * (dx - ax) + u * (cx - bx), (1 - u) * (dy - ay) + u * (cy - by)
        det = dux * dvy - dvx * duy
        if det == 0:            # impossible avec des coins validés (reglages : 1 000 bruts d'écart)
            break
        u -= (ex * dvy - ey * dvx) / det
        v -= (dux * ey - duy * ex) / det
    (gauche, haut), (droite, bas) = CROIX["haut_gauche"], CROIX["bas_droite"]
    return (min(LARGEUR - 1, max(0, round(gauche + u * (droite - gauche)))),
            min(HAUTEUR - 1, max(0, round(haut + v * (bas - haut)))))


class ToucherEvdev:
    def __init__(self, horloge=time.monotonic):
        self.horloge = horloge
        self.chemin, self.coins = "", None
        self._dev, self._etat, self._essai = None, DEPART, None

    def preparer(self, config):
        self.chemin, self.coins = config["toucher"]["peripherique"], config["toucher"]["coins"]
        self._ouvrir()

    def _ouvrir(self):
        self._essai, self._etat = self.horloge(), DEPART
        if not self.chemin:
            return
        import evdev
        try:
            self._dev = evdev.InputDevice(self.chemin)
        except OSError:
            self._dev = None

    def lire_bruts(self):
        """Les contacts en BRUTS depuis le dernier appel ; `lire` et calibrer.py passent par ici."""
        if self._dev is None and self.horloge() - self._essai >= ESSAI_S:
            self._ouvrir()
        if self._dev is None:
            return []
        evenements = []
        try:
            while select.select([self._dev.fd], [], [], 0)[0]:
                evenements += [(e.type, e.code, e.value, e.timestamp()) for e in self._dev.read()]
        except OSError:                                    # débranché, overlay retiré : ENODEV
            self._fermer()
            return []
        bruts, self._etat = contacts(evenements, self._etat)
        return bruts

    def lire(self):
        return [brut_vers_pixel(x, y, self.coins) for x, y in self.lire_bruts()]

    def _fermer(self):
        try:
            self._dev.close()
        except OSError:
            pass
        self._dev, self._essai = None, self.horloge()

    def injecter(self, x, y):
        """Un toucher d'essai n'a de sens qu'en sim : ignoré sur le matériel (spec L4 décision 49)."""

    def sante(self):
        return OK if self._dev is not None else ABSENT
