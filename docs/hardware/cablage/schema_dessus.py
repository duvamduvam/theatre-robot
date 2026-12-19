#!/usr/bin/env python3
"""Génère schema-dessus.svg : les boîtes de distribution imprimées vues de dessus, avec tous les
câbles de puissance et de masse du cahier.

Quatre boîtes de la même famille (plans/elec/bornier-distribution/boite-bornier.scad et son
README), dessinées comme des GRILLES : rangées horizontales au pas de 20 mm, colonnes
C1 (départ), F1 (fusible), C2 (départ), F2 (fusible), C3 (entrée) de haut en bas, aux cotes G_COL.
  - contrôle (torse, pan droit, 5 rangées) et audio (torse, pan gauche, 2 rangées) : grille et
    emplacement de chaque fil lus dans longueurs.py (GRILLE, PLACES) : pas de recopie ;
  - caisse (24 V permanent, 3 rangées) et moteurs (24 V après le relais, 4 rangées) : grilles
    recopiées ici, faute d'être encore dans longueurs.py (README des plans, section « Boîte caisse »
    et perces_moteurs() du scad).
Embase verte = rectangle vert, « + » et « − » ; fusible = rond et son calibre ; vis M5 ou M6
= rectangle gris. Les liaisons internes d'une rangée (même tension, soudées au dos) ne sont pas
dessinées : seuls les câbles du cahier le sont (P37, soudé au dos, y compris).

Les rangées sont à l'échelle (3 px/mm, pas de 60 px) ; les symboles, les convertisseurs, les
charges et les distances entre boîtes ne le sont PAS (la place réelle attend les mesures M9 et M12).
Le côté et l'ordre relatif, eux, suivent le torse vu de dessus, porte en haut (y de longueurs.PTS :
gauche du robot à gauche de la page) : boîte audio sur le pan gauche, boîte contrôle sur le pan
droit, convertisseurs de la caisse rangés de gauche à droite comme leur y, boîte moteurs à droite
de la boîte caisse (barre moteurs plus à droite que la barre permanente). La boîte caisse et la
boîte moteurs n'ont pas de position dans PTS : seul leur ordre est tenu. La caisse est dessinée à l'envers (rangée 0 à droite) pour que les câbles des
convertisseurs se croisent le moins possible. Un croisement de deux câbles est dessiné en pont :
rien n'est relié là.

Section et fusible viennent de cahier-cablage.csv. Couleur par tension. Le script refuse de
produire le fichier si une ligne de puissance ou de masse du cahier n'est pas dessinée.

Usage : python3 schema_dessus.py
"""
import csv
import sys
from html import escape
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI))
import longueurs as lg                       # noqa: E402  (grille et emplacements des boîtes du torse)

G_COL, G_PAS, G_PAROI = lg.G_COL, lg.G_PAS, lg.G_PAROI
G_FENTE_X0, G_FUS_X0 = lg.G_FENTE_X0, lg.G_FUS_X0
S = 3                                        # px par mm sur les boîtes : rangées au pas de 60 px

# Boîte caisse (24 V permanent) : README des plans, section « Boîte caisse » (19/12), perces_caisse().
# Rangée : C1 départ, F1, C2 départ, F2, C3 = goujons M6 (+ : P02 pack, P03 vers le relais ;
# − : G01, G09). Les 40 A passent d'un goujon à l'autre : ils ne traversent pas la boîte.
GRILLE_CAISSE = {
    (0, "C1"): ("embase", "SD-50B-5 contrôle"), (0, "F1"): ("fusible", "5 A"),
    (0, "C2"): ("embase", "SD-50B-5 vision"), (0, "F2"): ("fusible", "5 A"),
    (0, "C3"): ("cosses", "goujons M6"),
    (1, "C1"): ("embase", "SD-50B-12"), (1, "F1"): ("fusible", "5 A"),
    (1, "C2"): ("embase", "SD-150B-12"), (1, "F2"): ("fusible", "10 A"),
    (2, "C1"): ("embase", "torse 24 V"), (2, "F1"): ("fusible", "5 A"),
}
# Boîte moteurs, perces_moteurs() : 4 rangées embase + fusible ASME (7,5 A, la 4e libre), et les
# vis M5 des 3 premières rangées (entrée après le relais, SmartDrive gauche et droit) à C_MOT = 60.
COLS_MOTEURS = {"C1": 17, "F1": 40.5, "CM": 60}
GRILLE_MOTEURS = {
    (0, "C1"): ("embase", "ASME bras gauche"), (0, "F1"): ("fusible", "7,5 A"), (0, "CM"): ("cosses", "entrée relais"),
    (1, "C1"): ("embase", "ASME bras droit"), (1, "F1"): ("fusible", "7,5 A"), (1, "CM"): ("cosses", "SmartDrive gauche"),
    (2, "C1"): ("embase", "ASME cou"), (2, "F1"): ("fusible", "7,5 A"), (2, "CM"): ("cosses", "SmartDrive droit"),
    (3, "C1"): ("embase", "libre"), (3, "F1"): ("fusible", "7,5 A"),
}

LIGNES = {l["repere"]: l for l in csv.DictReader(
    (ICI / "cahier-cablage.csv").open(encoding="utf-8"), delimiter=";")}
COUL = {"24V": "#c00000", "24V_MOT": "#e07000", "12V": "#a08a00",
        "12V_AUDIO": "#7a2fb0", "12V_SECU": "#c07a00", "230V": "#6b4f2a", "5V": "#1f5fd0", "": "#000000"}
LARG, HAUT = 1500, 1990
OX = 150                                     # décalage vers la droite de tout ce qui n'est pas la boîte audio (voir placement)
svg, dessines = [], set()
OBST = []                                    # (x0, y0, x1, y1, poids) : à éviter pour les étiquettes de fils
FILS = []                                    # (points, couleur, épaisseur) : sert aux ponts
ETIQ = []                                    # (texte, points, couleur) des câbles du cahier


def texte(x, y, t, taille=12, ancre="start", gras=False, couleur="#000", halo="#fff", rot=False):
    g = ' font-weight="bold"' if gras else ""
    r = f' transform="rotate(-90 {x:.1f} {y:.1f})"' if rot else ""
    svg.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{taille}" text-anchor="{ancre}" '
               f'fill="{couleur}" stroke="{halo}" stroke-width="3" paint-order="stroke"{g}{r}>{escape(t)}</text>')


def rect(x, y, l, h, fond, bord="#444", r=3, obst=False):
    svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{l:.1f}" height="{h:.1f}" rx="{r}" fill="{fond}" stroke="{bord}"/>')
    if obst:
        OBST.append((x, y, x + l, y + h, 200))


def boite(x, y, l, h, lignes, fond="#f2f2f2"):
    rect(x, y, l, h, fond, obst=True)
    y0 = y + h / 2 - (len(lignes) - 1) * 7.5 + 4
    for i, t in enumerate(lignes):
        texte(x + l / 2, y0 + i * 15, t, 12, "middle", gras=(i == 0))


def fil(pts, couleur, ep=2.2, pointille=False):
    d = ' stroke-dasharray="8 5"' if pointille else ""
    p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    svg.append(f'<polyline points="{p}" fill="none" stroke="{couleur}" stroke-width="{ep}" stroke-linejoin="round"{d}/>')
    FILS.append((pts, couleur, ep))


def ponts():
    """Là où deux fils se croisent, le second dessiné passe en pont au-dessus du premier."""
    for i, (pa, _, _) in enumerate(FILS):
        for pb, cb, eb in FILS[i + 1:]:
            for (ax, ay), (bx, by_) in zip(pa, pa[1:]):
                for (cx, cy), (dx, dy) in zip(pb, pb[1:]):
                    if ax == bx and cy == dy:          # premier vertical, second horizontal
                        x, y = ax, cy
                    elif ay == by_ and cx == dx:       # premier horizontal, second vertical
                        x, y = cx, ay
                    else:
                        continue
                    dans = (min(ax, bx) + 1 < x < max(ax, bx) - 1 or ax == bx) and \
                           (min(ay, by_) + 1 < y < max(ay, by_) - 1 or ay == by_) and \
                           (min(cx, dx) + 1 < x < max(cx, dx) - 1 or cx == dx) and \
                           (min(cy, dy) + 1 < y < max(cy, dy) - 1 or cy == dy)
                    if not dans:
                        continue
                    svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#fff"/>')
                    h = cx != dx
                    x1, y1, x2, y2 = (x - 8, y, x + 8, y) if h else (x, y - 8, x, y + 8)
                    svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                               f'stroke="{cb}" stroke-width="{eb}"/>')


def nom(rep):
    l = LIGNES[rep]
    m = [rep, l["section_mm2"].replace(".", ",") + " mm²"]
    if l["fusible_A"]:
        m.append(l["fusible_A"].replace(".", ",") + " A")
    return " · ".join(m)


def cable(rep, pts, lab=None):
    """Câble du cahier : tracé en orthogonal. Étiquette posée à la fin (etiquettes()), sauf si lab
    = (x, y, tournée) la fixe (fil trop court pour la porter)."""
    c = COUL[LIGNES[rep]["tension"]]
    fil(pts, c, 3 if LIGNES[rep]["section_mm2"] in ("4", "6") else 2.2)
    ETIQ.append((nom(rep), pts, c, lab))
    dessines.add(rep)


# ---------------------------------------------------------------- les boîtes (grilles)
class Boite:
    """Une boîte vue de dessus : rangée r au pas de 20 mm vers la droite (vers la gauche si
    miroir), colonnes C1 à C3 de haut en bas. Emplacement et cotes : boite-bornier.scad."""

    def __init__(self, x, y, grille, nb, titre, miroir=False, h_int=127.25, cols=G_COL):
        self.x, self.y, self.grille, self.nb, self.miroir, self.cols = x, y, grille, nb, miroir, cols
        self.w = (G_PAS * nb + 0.2 + 2 * G_PAROI) * S
        self.h = (h_int + 2 * G_PAROI) * S
        rect(x, y, self.w, self.h, "#eef3f8", "#2a6ea8", 6)
        for i, t in enumerate(titre):                      # titre à gauche, lu de bas en haut
            texte(x - 10 - i * 15, y + self.h - 8, t, 13 if i == 0 else 11, "start", i == 0, "#2a6ea8", rot=True)
        for (r, col), (genre, lib) in grille.items():
            self.dessiner(r, col, genre, lib)

    def cx(self, r, genre):
        k = self.nb - 1 - r if self.miroir else r
        return self.x + (G_PAROI + (G_FENTE_X0 if genre == "embase" else G_FUS_X0) + G_PAS * k) * S

    def cy(self, col):
        return self.y + (G_PAROI + self.cols[col]) * S

    def pin(self, r, col, pole):
        genre = self.grille[(r, col)][0]
        cx, cy = self.cx(r, genre), self.cy(col)
        if genre == "embase":
            return (cx - 9, cy + 9) if pole == "+" else (cx + 9, cy - 9)
        return (cx - 14, cy) if pole == "+" else (cx + 14, cy)

    def dessiner(self, r, col, genre, lib):
        cx, cy = self.cx(r, genre), self.cy(col)
        if genre == "fusible":
            svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="14" fill="#fff" stroke="#333" stroke-width="2"/>')
            texte(cx, cy + 4, lib, 10, "middle", True, halo="#fff")
            OBST.append((cx - 14, cy - 14, cx + 14, cy + 14, 200))
            return
        if genre == "embase":
            rect(cx - 18, cy - 24, 36, 48, "#2ea84f", "#14532d", 3, obst=True)
            texte(cx - 14, cy + 13, "+", 11, "middle", True, "#fff", "#14532d")
            texte(cx + 14, cy - 5, "−", 11, "middle", True, "#fff", "#14532d")
            lx = cx - 19
        else:
            rect(cx - 27, cy - 11, 54, 22, "#b8b8b8", "#555", 3, obst=True)
            texte(cx - 22, cy + 4, "+", 11, "middle", True, "#c00000", "#b8b8b8")
            texte(cx + 22, cy + 4, "−", 11, "middle", True, "#000", "#b8b8b8")
            lx = None
        for pole in ("+", "-"):
            px, py = self.pin(r, col, pole)
            svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="#fff" stroke="#000"/>')
        if lx is not None:                                 # fiche : libellé tourné, à gauche
            texte(lx, cy + len(lib) * 2.4, lib, 9, "start", couleur="#333", rot=True)
            OBST.append((lx - 10, cy - len(lib) * 2.4 - 4, lx + 2, cy + len(lib) * 2.4 + 4, 100))
        else:                                              # vis : pas de place à côté, deux lignes au-dessus
            mots = lib.split(" ")
            milieu = max(1, len(mots) // 2) if len(mots) > 1 else 1
            for i, t in enumerate((" ".join(mots[:milieu]), " ".join(mots[milieu:]))):
                if t:
                    texte(cx - 8, cy - 16 - (1 - i) * 9, t, 8, "middle", couleur="#333")
            OBST.append((cx - 28, cy - 36, cx + 28, cy - 12, 100))


def niveaux(items, y_ref, sens, marge=14, pas=11):
    """Hauteur du passage horizontal de chaque fil qui change de colonne. items : [(clé, x_départ,
    x_arrivée)]. Le fil dont la source est la plus loin dans son sens de marche passe au plus près
    de sa source : deux fils qui vont du même côté ne se croisent pas tant que l'ordre des
    arrivées suit celui des départs. sens : -1 vers le haut, +1 vers le bas."""
    droite = sorted((i for i in items if i[2] > i[1]), key=lambda i: -i[1])
    gauche = sorted((i for i in items if i[2] < i[1]), key=lambda i: i[1])
    return {cle: y_ref + sens * (marge + h * pas) for h, (cle, _, _) in enumerate(droite + gauche)}


def routes(items, y_ref, sens, **kw):
    """Trace les fils de items = [(rep ou None, départ [(x,y)…], x_arrivée, y_arrivée, couleur)] :
    du dernier point de départ, passage horizontal à la hauteur voulue, puis jusqu'à l'arrivée.
    None comme rep = fil hors cahier (couleur donnée). Retourne rien : dessine."""
    niv = niveaux([(i, p[-1][0], xa) for i, (_, p, xa, _, _) in enumerate(items)], y_ref, sens, **kw)
    for i, (rep, p, xa, ya, coul) in enumerate(items):
        x0 = p[-1][0]
        pts = list(p) if x0 == xa else list(p) + [(x0, niv[i]), (xa, niv[i])]
        pts.append((xa, ya))
        if rep:
            cable(rep, pts)
        else:
            fil(pts, coul)


# ---------------------------------------------------------------- en-tête
texte(24, 34, "Didier : les boîtes de distribution vues de dessus, avec tout le câblage de puissance", 22, gras=True)
texte(24, 54, "Rangées à l'échelle (pas de 20 mm), symboles, convertisseurs et charges non.  "
              "Trait plein : cahier de câblage.  Croisement en pont : non relié.  Liaisons internes d'une rangée non dessinées.", 12)
x = 24
for t, k in (("24 V permanent", "24V"), ("24 V moteurs", "24V_MOT"), ("12 V contrôle", "12V"),
             ("12 V sécurité", "12V_SECU"), ("12 V audio", "12V_AUDIO"), ("5 V", "5V"), ("230 V", "230V"),
             ("masse", "")):
    fil([(x, 72), (x + 30, 72)], COUL[k], 4)
    texte(x + 36, 76, t, 12)
    x += 150
FILS.clear()                                 # la légende ne croise rien

CT = Boite(450 + OX, 520, lg.GRILLE["boite_distribution"], 5, ["Boîte contrôle", "torse, pan droit"])
AU = Boite(70, 520, lg.GRILLE["dist_audio"], 2, ["Boîte audio", "torse, pan gauche"])
CA = Boite(450 + OX, 1240, GRILLE_CAISSE, 3, ["Boîte caisse", "24 V permanent"], miroir=True)
MO = Boite(1010 + OX, 1330, GRILLE_MOTEURS, 4, ["Boîte moteurs", "24 V, après le relais"], h_int=83, cols=COLS_MOTEURS)
# les emplacements viennent de longueurs.PLACES ; on les relit plutôt que de les répéter
PB, PA = "boite_distribution", "dist_audio"


def p(boite_, nom_boite, rep):
    r, col, pole = lg.PLACES[(rep, nom_boite)]
    return boite_.pin(r, col, "+" if pole == "+" else "-")


# étoile : la vis M6 sur la paroi du haut de la boîte contrôle (ETOILE_X du scad)
ETX, ETY = CT.x + (G_PAROI + lg.G_ETOILE_X) * S, CT.y + 9
svg.append(f'<circle cx="{ETX:.1f}" cy="{ETY:.1f}" r="7" fill="#b8b8b8" stroke="#000" stroke-width="2"/>')
texte(ETX + 10, ETY + 3, "étoile", 9, "start", True, "#555")
OBST.append((ETX - 8, ETY - 8, ETX + 8, ETY + 8, 200))

# ================================================================ boîte contrôle : départs vers le haut
# Routeur : à gauche de la boîte
boite(280 + OX, 360, 120, 40, ["Routeur RUT955"])
a, b = p(CT, PB, "P14"), p(CT, PB, "G18")
cable("P14", [a, (a[0], 387), (400 + OX, 387)])
cable("G18", [b, (b[0], 373), (400 + OX, 373)])

# Carte Puissance : au-dessus des rangées 0 à 3 ; les fils montent droit (couloirs à droite des C2)
PU = (515 + OX, 330, 260, 70)
boite(*PU, ["Carte Puissance", "J20 : 24V_IN, +12V ×2, +5V, GND ×2", "J21, J28, J25, J26, J27, J29, J33, J32"], "#e7f5e7")
yb = PU[1] + PU[3]


def couloir(boite_, nom_boite, rep, dx):
    """Départ d'une fiche C2 : sort à droite jusqu'à x + dx, puis monte (la colonne C1 est dans le chemin)."""
    a = p(boite_, nom_boite, rep)
    return [a, (boite_.cx(lg.PLACES[(rep, nom_boite)][0], "embase") + dx, a[1])]


for rep in ("P25", "G22", "P36", "G30"):            # C1 : montent tout droit
    a = p(CT, PB, rep)
    cable(rep, [a, (a[0], yb)])
for rep, dx in (("P15", 30), ("G07", 24), ("P18", 30), ("P20", 30)):    # C2 : couloir à droite
    c = couloir(CT, PB, rep, dx)
    cable(rep, c + [(c[-1][0], yb)])

# Pi 5 : à droite de la Carte Puissance, couloirs hors de la boîte
boite(781 + OX, 360, 103, 40, ["Pi 5 (USB-C)"])
for rep, x_l in (("P21", 790 + OX), ("G20", 784 + OX)):
    c = couloir(CT, PB, rep, 0)
    cable(rep, [c[0], (x_l, c[0][1]), (x_l, 400)])

# P37 : fil soudé au dos, du rail au fusible amont 1 A de la carte (rangée 0, F2)
f2x, f2y = CT.cx(0, "fusible"), CT.cy("F2")
cable("P37", [(f2x, f2y + 14), (f2x, CT.cy("C3") - 24)], (f2x + 25, CT.cy("C3") - 26, True))

# Sorties de la Carte Puissance : vers les charges, en éventail, par le haut
ORIG = (("P22", "Pi 4", 124), ("G21", None, 172), ("P23", "Ruban LED bas", 252), ("P24", "Ruban LED yeux", 356),
        ("P26", "Moteurs V+ (yeux)", 436), ("G23", None, 484), ("P27", "Odométrie J5", 540), ("G24", None, 588),
        ("J32", "Mini-voltmètre", 668))
CHARGES = (("Pi 4",), ("Ruban LED", "visage bas"), ("Ruban LED", "visage haut"), ("Moteurs V+", "(yeux)"),
           ("Odométrie", "J5"), ("Mini-", "voltmètre"))
for k, lignes in enumerate(CHARGES):
    boite(100 + OX + 104 * k, 150, 96, 40, list(lignes))
sorties = []
for i, (rep, _, xd) in enumerate(ORIG):
    xs = PU[0] + 15 + 26 * i
    sorties.append((rep if rep != "J32" else None, [(xs, PU[1])], xd + OX, 190, COUL["24V"] if rep == "J32" else None))
routes(sorties, PU[1], -1, marge=12, pas=14)
texte(PU[0] + 15 + 26 * 8 + 6, PU[1] - 6, "J32 : sous F5 de la carte", 10, "start", couleur=COUL["24V"])

# ================================================================ boîte audio : départs vers le haut
boite(AU.x - 5, 400, 100, 40, ["Carte Audio"], "#e7f5e7")
for rep in ("P29", "G26"):
    a = p(AU, PA, rep)
    cable(rep, [a, (a[0], 440)])
boite(AU.x + 130, 400, 120, 40, ["VoiceTone C1"])
for rep, x_l in (("P30", AU.x + 152), ("G27", AU.x + 146)):
    a = p(AU, PA, rep)
    cable(rep, [a, (x_l, a[1]), (x_l, 440)])
# Klaxon (19/12) : K3 de la carte Audio ne commande que la bobine du relais externe (P31, G28) ;
# le courant du klaxon part de la rangée 1 (P43, fusible F1), passe le contact 30 → 87 (P44), et
# revient direct à la même fiche (G32), sans traverser la carte Audio.
boite(AU.x - 65, 260, 95, 40, ["Récepteur", "Shure BLX4"])
boite(AU.x + 40, 260, 70, 40, ["Relais", "klaxon"])
boite(AU.x + 70, 95, 70, 40, ["Klaxon"])
for rep, xs in (("P32", AU.x + 5), ("G29", AU.x + 21), ("P31", AU.x + 55), ("G28", AU.x + 71)):
    cable(rep, [(xs, 400), (xs, 300)])
a, b = p(AU, PA, "P43"), p(AU, PA, "G32")
cable("P43", [a, (a[0], 300)])
cable("P44", [(AU.x + 90, 260), (AU.x + 90, 135)])
cable("G32", [b, (b[0], 135)])
# G31 : le − de la boîte audio va à l'étoile de la boîte contrôle, à droite de la fiche du klaxon
a = p(AU, PA, "G31")
cable("G31", [a, (AU.x + 134, a[1]), (AU.x + 134, 500), (ETX, 500), (ETX, ETY)])

# ================================================================ entrées : convertisseurs de la caisse
CONV = {"SD12": (520 + OX, ["SD-50B-12", "contrôle 12 V"], "#fff7d6"), "SD5C": (626 + OX, ["SD-50B-5 n°2", "contrôle 5 V"], "#e8f0ff"),
        "SD5V": (724 + OX, ["SD-50B-5 n°1", "vision 5 V"], "#e8f0ff"), "SD150": (AU.x + 14, ["SD-150B-12", "audio 12 V"], "#f1e6fa")}
YC = 1000
for cx_, lignes, fond in CONV.values():
    boite(cx_, YC, 92, 50, lignes, fond)
for rep in ("P17", "G03", "P19", "G02", "P41", "G04"):    # sorties des convertisseurs, droit vers l'entrée de la boîte contrôle
    a = p(CT, PB, rep)
    cable(rep, [a, (a[0], YC)])
for rep in ("P42", "G05"):                                # SD-150B-12 vers la boîte audio
    a = p(AU, PA, rep)
    cable(rep, [a, (a[0], YC)])
# Ampli : départ par le bas, vers la droite
boite(230, 935, 140, 40, ["Ampli Focal"])
a, b = p(AU, PA, "P28"), p(AU, PA, "G25")
cable("P28", [a, (a[0], 959), (230, 959)])
cable("G25", [b, (b[0], 947), (230, 947)])

# ================================================================ caisse : départs vers le haut
PLACES_CAISSE = {"P10": (0, "C1", "+"), "G14": (0, "C1", "-"), "P11": (0, "C2", "+"), "G15": (0, "C2", "-"),
                 "P12": (1, "C1", "+"), "G16": (1, "C1", "-"), "P13": (1, "C2", "+"), "G17": (1, "C2", "-"),
                 "P40": (2, "C1", "+"), "G10": (2, "C1", "-"),
                 "P02": (0, "C3", "+"), "P03": (0, "C3", "+"), "G01": (0, "C3", "-"), "G09": (0, "C3", "-")}


def pc(rep):
    r, col, pole = PLACES_CAISSE[rep]
    return CA.pin(r, col, pole)


for rep in ("P40", "G10"):                   # vers l'entrée (rangée 0) de la boîte contrôle
    a, b = pc(rep), p(CT, PB, rep)
    cable(rep, [a, b])
# SD-50B-12 : droit
for rep in ("P12", "G16"):
    a = pc(rep)
    cable(rep, [a, (a[0], 1050)])


def lat(rep, dx):                             # sortie d'une fiche C2 par le couloir à droite de sa rangée
    r, col, pole = PLACES_CAISSE[rep]
    a = pc(rep)
    return [a, (CA.cx(r, "embase") + dx, a[1])]


routes([
    ("P10", [pc("P10")], 660 + OX, 1050, None), ("G14", [pc("G14")], 676 + OX, 1050, None),
    ("P11", lat("P11", 30), 756 + OX, 1050, None), ("G15", lat("G15", 24), 740 + OX, 1050, None),
    ("P13", lat("P13", -38), AU.x + 30, 1050, None), ("G17", lat("G17", -33), AU.x + 55, 1050, None)],
    CA.y, -1)

# ================================================================ caisse : goujons, pack, relais, moteurs
boite(230 + OX, 1700, 110, 62, ["Pack", "+ BMS"], "#ffe9e9")
boite(230 + OX, 1810, 110, 40, ["Chargeur"])
boite(230 + OX, 1900, 110, 36, ["Prise 230 V", "+ interrupteur"])
boite(440 + OX, 1705, 62, 40, ["Fusible", "40 A"])
boite(660 + OX, 1720, 120, 50, ["Relais 40 A", "arrêt d'urgence"], "#ffe9e9")
cable("P01", [(340 + OX, 1725), (440 + OX, 1725)])
cable("P16", [(310 + OX, 1810), (310 + OX, 1762)], (316 + OX, 1795, False))
cable("G19", [(270 + OX, 1810), (270 + OX, 1762)], (206 + OX, 1795, False))
cable("S01", [(285 + OX, 1900), (285 + OX, 1850)], (295 + OX, 1893, False))
yg = CA.y + CA.h                              # bas de la boîte caisse
routes([
    ("P02", [pc("P02")], 471 + OX, 1705, None), ("G01", [pc("G01")], 270 + OX, 1700, None),
    ("G09", [pc("G09")], MO.pin(0, "CM", "-")[0], MO.pin(0, "CM", "-")[1], None),
    ("P03", [pc("P03")], 690 + OX, 1720, None)], yg, +1)
c = MO.pin(0, "CM", "+")
cable("P04", [(780 + OX, 1745), (c[0], 1745), c])

# Moteurs : ASME par le haut, SmartDrive par le bas
ASME = (["ASME", "bras gauche"], ["ASME", "bras droit"], ["ASME", "cou (bouche)"])
for k, n in enumerate(ASME):
    boite(1010 + OX + 100 * k, 1170, 90, 40, n)
routes([
    ("P07", [MO.pin(0, "C1", "+")], MO.pin(0, "C1", "+")[0], 1210, None), ("G11", [MO.pin(0, "C1", "-")], MO.pin(0, "C1", "-")[0], 1210, None),
    ("P08", [MO.pin(1, "C1", "+")], MO.pin(1, "C1", "+")[0], 1210, None), ("G12", [MO.pin(1, "C1", "-")], MO.pin(1, "C1", "-")[0], 1210, None),
    ("P09", [MO.pin(2, "C1", "+")], 1245 + OX, 1210, None), ("G13", [MO.pin(2, "C1", "-")], 1265 + OX, 1210, None)],
    MO.y, -1)
boite(1070 + OX, 1700, 100, 60, ["SmartDrive40", "gauche"])
boite(1196 + OX, 1700, 100, 60, ["SmartDrive40", "droit"])
routes([
    ("P05", [MO.pin(1, "CM", "+")], MO.pin(1, "CM", "+")[0], 1700, None), ("G06", [MO.pin(1, "CM", "-")], MO.pin(1, "CM", "-")[0], 1700, None),
    ("P06", [MO.pin(2, "CM", "+")], 1230 + OX, 1700, None), ("G08", [MO.pin(2, "CM", "-")], 1258 + OX, 1700, None)],
    MO.y + MO.h, +1)
boite(1070 + OX, 1850, 100, 40, ["Moteur roue G"])
boite(1196 + OX, 1850, 100, 40, ["Moteur roue D"])
cable("P38", [(1120 + OX, 1760), (1120 + OX, 1850)])
cable("P39", [(1246 + OX, 1760), (1246 + OX, 1850)])
# Barre « − » moteurs : les retours des ASME sont dans les fiches (G11 à G13), ceux des SmartDrive en G06, G08.


# ---------------------------------------------------------------- étiquettes des câbles
def _coupe(seg, r):
    (x1, y1), (x2, y2) = seg
    if y1 == y2:
        return r[1] <= y1 <= r[3] and max(r[0], min(x1, x2)) <= min(r[2], max(x1, x2))
    return r[0] <= x1 <= r[2] and max(r[1], min(y1, y2)) <= min(r[3], max(y1, y2))


def etiquettes(taille=9):
    """Pose l'étiquette de chaque câble sur son propre tracé, là où elle gêne le moins : pas sur
    une autre étiquette, le moins possible sur un autre fil ou une pièce."""
    segs = [(i, s) for i, (_, pts, _, _) in enumerate(ETIQ) for s in zip(pts, pts[1:])]
    posees = []
    for i, (t, pts, c, lab) in enumerate(ETIQ):
        tw = 0.5 * taille * len(t)
        if lab:
            x, y, rot = lab
            posees.append((x - taille, y - tw, x, y) if rot else (x, y - taille, x + tw, y))
            texte(x, y, t, taille, "start", couleur=c, rot=rot)
            continue
        meilleur = None
        for s in zip(pts, pts[1:]):
            (x1, y1), (x2, y2) = s
            long_ = abs(x2 - x1) + abs(y2 - y1)
            if long_ < tw * 0.6 and not (len(pts) == 2):
                continue
            if y1 == y2:                                    # horizontal : au-dessus ou au-dessous
                lo, hi = min(x1, x2), max(x1, x2)
                for xs in range(int(lo) + 2, max(int(hi - tw) - 1, int(lo) + 3), 8):
                    for dy, (ry0, ry1) in ((-3, (y1 - taille - 3, y1 - 2)), (taille + 1, (y1 + 2, y1 + taille + 2))):
                        cand = (xs, y1 + dy, False, (xs, ry0, xs + tw, ry1))
                        meilleur = _meilleur(meilleur, cand, i, segs, posees, long_)
            else:                                           # vertical : à droite ou à gauche, tourné
                lo, hi = min(y1, y2), max(y1, y2)
                for ys in range(int(lo + tw) + 2, max(int(hi) - 1, int(lo + tw) + 3), 8):
                    for dx, rx0 in ((3 + taille - 2, x1 + 3), (-4, x1 - 3 - taille)):
                        cand = (x1 + dx, ys, True, (rx0, ys - tw, rx0 + taille, ys))
                        meilleur = _meilleur(meilleur, cand, i, segs, posees, long_)
        if meilleur is None:                                # fil trop court : près de son premier point
            x0, y0 = pts[0]
            meilleur = (0, (x0 + 6, y0 - 6, False, (x0 + 6, y0 - 6 - taille, x0 + 6 + tw, y0 - 6)))
        _, (x, y, rot, r) = meilleur
        posees.append(r)
        texte(x, y, t, taille, "start", couleur=c, rot=rot)
    chevauchent = [(i, j) for i, q in enumerate(posees) for j, r in enumerate(posees[:i])
                   if not (q[2] < r[0] or q[0] > r[2] or q[3] < r[1] or q[1] > r[3])]
    assert not chevauchent, f"étiquettes de câbles qui se chevauchent : {[(ETIQ[i][0], ETIQ[j][0]) for i, j in chevauchent]}"


def _meilleur(actuel, cand, i, segs, posees, long_):
    r = cand[3]
    score = 0.0
    for q in posees:
        if not (r[2] < q[0] or r[0] > q[2] or r[3] < q[1] or r[1] > q[3]):
            score += 1000
    score += 60 * sum(1 for j, s in segs if j != i and _coupe(s, r))
    score += sum(o[4] for o in OBST if not (r[2] < o[0] or r[0] > o[2] or r[3] < o[1] or r[1] > o[3]))
    score -= long_ * 0.01
    if r[0] < 4 or r[2] > LARG - 4 or r[1] < 90 or r[3] > HAUT - 4:
        score += 5000
    return (score, cand) if actuel is None or score < actuel[0] else actuel


ponts()
etiquettes()

attendues = {r for r, l in LIGNES.items() if l["famille"] in ("puissance", "masse")}
manquantes = attendues - dessines
assert not manquantes, f"lignes du cahier non dessinées : {sorted(manquantes)}"

(ICI / "schema-dessus.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARG}" height="{HAUT}" viewBox="0 0 {LARG} {HAUT}" '
    f'font-family="sans-serif"><title>Didier : boîtes de distribution vues de dessus, tout le câblage de puissance</title>'
    f'<rect width="{LARG}" height="{HAUT}" fill="#fff"/>' + "".join(svg) + "</svg>\n", encoding="utf-8")
print(f"schema-dessus.svg : {len(dessines)} lignes du cahier dessinées")
