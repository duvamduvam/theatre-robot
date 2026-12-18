#!/usr/bin/env python3
"""Génère schema-dessus.svg : les platines vues de dessus, avec tous les câbles de puissance.

Un seul point de distribution (David, 03/12) : en haut, la boîte de distribution du bas du
torse (rail 24 V et barre de masse en étoile ; rails 12 V contrôle, 12 V audio, 5 V contrôle,
5 V vision) ; en bas, la caisse (barre 24 V permanente qui alimente les convertisseurs en
fils courts, barre « − » de la caisse juste au-dessus, platine 24 V moteurs). Le − du pack arrive
à la barre « − » de la caisse ; UN câble (G10) la relie à l'étoile de la boîte. Chaque convertisseur monte UN câble à la boîte, tous les
départs en partent.

Platines et porte-fusibles sont à l'échelle (2 px/mm), avec les cotes relues dans
plans/elec/bloc-24v/bloc-24v.scad. Le placement des platines entre elles, les convertisseurs
et les charges ne sont PAS à l'échelle : la place réelle attend les mesures M9 et M12.
Un croisement de deux câbles est dessiné en pont : rien n'est relié là.

Section et fusible viennent de cahier-cablage.csv. Trait plein = ligne du cahier.
Pointillé = câble absent du cahier, proposé, rien n'est tranché. Le script refuse de produire
le fichier si une ligne de puissance ou de masse du cahier n'est pas dessinée.

Usage : python3 schema_dessus.py [chemin de bloc-24v.scad]
"""
import csv
import re
import sys
from html import escape
from pathlib import Path

ICI = Path(__file__).parent
SCAD = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    next((c for c in (ICI.parents[4] / "plans/elec/bloc-24v/bloc-24v.scad",
                      Path.home() / "Nextcloud/dev/didier/plans/elec/bloc-24v/bloc-24v.scad") if c.exists()),
         ICI.parents[4] / "plans/elec/bloc-24v/bloc-24v.scad")   # arbre principal, sinon copie de travail
TXT = SCAD.read_text(encoding="utf-8")


def cote(nom):
    return float(re.search(rf"^{nom}\s*=\s*([\d.]+)", TXT, re.M).group(1))


L, FUS_L, FUS_W, FUS4_L = cote("L"), cote("FUS_L"), cote("FUS_W"), cote("FUS4_L")
BAR_L, BAR_W, MARGE, JEU, NERV = cote("BAR_L"), cote("BAR_W"), cote("MARGE"), cote("JEU"), cote("NERV_EP")
BANDE = cote("BANDE")
W = MARGE + FUS_W + 2 * JEU + NERV + BAR_W + BANDE
S = 2                                    # px par mm sur les platines
PAS, BORNE1, GOUJON = 13.46, 32.3, 9.5   # lus à l'échelle du dessin de la fiche Blue Sea, ±1 mm

LIGNES = {l["repere"]: l for l in csv.DictReader(
    (ICI / "cahier-cablage.csv").open(encoding="utf-8"), delimiter=";")}
COUL = {"24V": "#c00000", "24V_MOT": "#e07000", "12V": "#a08a00",
        "12V_AUDIO": "#7a2fb0", "12V_SECU": "#c07a00", "230V": "#6b4f2a", "5V": "#1f5fd0", "": "#000000"}
LARG, HAUT = 2090, 1900
svg, dessines = [], set()


def texte(x, y, t, taille=12, ancre="start", gras=False, couleur="#000", halo="#fff"):
    g = ' font-weight="bold"' if gras else ""
    svg.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{taille}" text-anchor="{ancre}" '
               f'fill="{couleur}" stroke="{halo}" stroke-width="3" paint-order="stroke"{g}>{escape(t)}</text>')


def rect(x, y, l, h, fond, bord="#444", r=3):
    svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{l:.1f}" height="{h:.1f}" rx="{r}" fill="{fond}" stroke="{bord}"/>')


def boite(x, y, l, h, lignes, fond="#f2f2f2"):
    rect(x, y, l, h, fond)
    y0 = y + h / 2 - (len(lignes) - 1) * 7.5 + 4
    for i, t in enumerate(lignes):
        texte(x + l / 2, y0 + i * 15, t, 12, "middle", gras=(i == 0))


FILS = []                                # (points, couleur, épaisseur) : sert aux ponts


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
    dessines.add(rep)
    m = [rep, l["section_mm2"].replace(".", ",") + " mm²"]
    if l["fusible_A"]:
        m.append(l["fusible_A"].replace(".", ",") + " A")
    return " · ".join(m)


def cable(rep, pts, lab=None, ancre="start"):
    """Câble du cahier ; lab = position de l'étiquette, sinon pas d'étiquette répétée."""
    c = COUL[LIGNES[rep]["tension"]]
    fil(pts, c, 3 if LIGNES[rep]["section_mm2"] in ("4", "6") else 2.2)
    if lab:
        texte(lab[0], lab[1], nom(rep), 11, ancre, couleur=c)
    dessines.add(rep)


def ajout(pts, couleur, lab=None, t="", ancre="start"):
    fil(pts, couleur, 2, True)
    if lab:
        texte(lab[0], lab[1], t, 11, ancre, couleur=couleur)


class Platine:
    def __init__(self, x, y, titres, w=W):
        self.x, self.y, self.w = x, y, w          # w : largeur de la platine en mm (axe Y du dessin)
        rect(x, y, L * S, w * S, "#dbe7f3", "#2a6ea8", 8)
        for i, t in enumerate(titres):           # à gauche de la platine
            texte(x - 10, y + 22 + i * 16, t, 13 if i == 0 else 12, "end", i == 0, "#2a6ea8")
        for sx in (14, (L - 7) * S - 7):
            for sy in (14, (w - 7) * S):
                svg.append(f'<circle cx="{x + sx:.1f}" cy="{y + sy:.1f}" r="5" fill="#fff" stroke="#2a6ea8"/>')

    def px(self, mx):            # X modèle (0 au milieu) vers px
        return self.x + (mx + L / 2) * S

    def py(self, my):            # Y modèle (0 au milieu, + vers le haut) vers px
        return self.y + (self.w / 2 - my) * S


def fusibles(p, x0, y0, long_mm, voies, haut=False, couleur="#333", gauche=None):
    """x0 : bout côté goujon, y0 : bord côté bornes, en mm modèle. haut : bornes vers le haut.
    gauche : la rangée s'étend vers la gauche du goujon (par défaut : comme haut)."""
    sens = -1 if haut else 1
    sx = -1 if (haut if gauche is None else gauche) else 1
    xa, xb = sorted((x0, x0 + sx * long_mm))
    ya, yb = sorted((y0, y0 + sens * FUS_W))
    rect(p.px(xa), p.py(yb), long_mm * S, FUS_W * S, "#4a4a4a", "#111")
    bornes = [(p.px(x0 + sx * (BORNE1 + i * PAS)), p.py(y0 + sens * 6)) for i in range(voies)]
    for bx, by in bornes:
        svg.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="6" fill="#c9b57a" stroke="#000"/>')
    gx, gy = p.px(x0 + sx * GOUJON), p.py(y0 + sens * FUS_W / 2)
    svg.append(f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="6" fill="#ffd27a" stroke="#000"/>')
    return (gx, gy), bornes


def barre(p, y_bas):
    rect(p.px(-BAR_L / 2), p.py(y_bas + BAR_W), BAR_L * S, BAR_W * S, "#3c3c3c", "#111")
    rect(p.px(-BAR_L / 2 + 8), p.py(y_bas + BAR_W / 2 + 5), (BAR_L - 16) * S, 20, "#c9b57a", "#111", 1)
    return [p.px(-60 + i * 13.33) for i in range(10)], p.py(y_bas + BAR_W / 2)


# ---------------------------------------------------------------- en-tête
texte(24, 34, "Didier : les platines vues de dessus, avec tout le câblage de puissance (un seul point de distribution, 03/12)",
      22, gras=True)
texte(24, 54, "Platines et porte-fusibles à l'échelle. Placement, convertisseurs et charges non à l'échelle.  "
              "Trait plein : cahier de câblage.  Pointillé : absent du cahier, proposé.  Croisement en pont : non relié.", 13)
x = 24
for t, k in (("24 V permanent", "24V"), ("24 V moteurs", "24V_MOT"), ("12 V contrôle", "12V"),
             ("12 V sécurité", "12V_SECU"), ("12 V audio", "12V_AUDIO"), ("5 V", "5V"), ("230 V", "230V"),
             ("masse", "")):
    fil([(x, 72), (x + 30, 72)], COUL[k], 4)
    texte(x + 36, 76, t, 12)
    x += 150
FILS.clear()                             # la légende ne croise rien

R, M, J, A, B, K = COUL["24V"], COUL["24V_MOT"], COUL["12V"], COUL["12V_AUDIO"], COUL["5V"], "#000"
CH_X, CH_L = 1600, 210                   # charges alimentées par la boîte
P40_X, G04_X, G05_X, G31_X = 1998, 2040, 2052, 2064   # couloirs du bord droit : P40, masses vision et audio
G10_X, G20_X, G18_X = 2030, 2018, 2008   # couloirs des masses de la barre « − », du Pi 5 et du routeur
SEP = 1110                               # limite boîte / caisse sur le dessin

# ---------------------------------------------------------------- boîte : rail 24 V + étoile
P1 = Platine(620, 150, ["Boîte de distribution", "rail 24 V + barre de masse"])
y_f0 = -W / 2 + MARGE
g1, t1 = fusibles(P1, FUS_L / 2, y_f0, FUS_L, 8, gauche=True)   # goujon à droite : P40 y arrive
bv, by = barre(P1, y_f0 + FUS_W + 2 * JEU + NERV)
ynerv = P1.py(y_f0 + FUS_W + JEU + NERV)
rect(P1.px(-75), ynerv, 150 * S, NERV * S, "#2a6ea8", "#2a6ea8", 0)
texte(P1.px(0), by + 26, "barre de masse en étoile", 11, "middle", True, "#fff", "#3c3c3c")

boite(CH_X, 344, CH_L, 42, ["Routeur RUT955"])
cable("P14", [t1[0], (t1[0][0], 365), (CH_X, 365)], (1130, 360))
# P37 : sa voie porte le fusible amont 1 A de la carte (comme avant le 03/12) ; P15 en part
cable("P37", [t1[7], (t1[7][0], 390)], (t1[7][0] - 8, 386), "end")
texte(t1[7][0] + 8, 386, "voie à 1 A : fusible amont de la carte", 11, couleur=R)
texte(P1.px(5), 372, "6 voies libres", 11, "middle", couleur=R)

# ---------------------------------------------------------------- boîte : 12 V et 5 V
P2 = Platine(620, 560, ["Boîte de distribution", "12 V contrôle, 12 V audio, 5 V"])
rect(P2.px(-75), P2.py(NERV / 2), 150 * S, NERV * S, "#2a6ea8", "#2a6ea8", 0)
gb, tb = fusibles(P2, 78, -W / 2 + MARGE, FUS4_L, 4, gauche=True)   # 12 V contrôle, goujon à droite
gh, th = fusibles(P2, 14.5, W / 2 - MARGE, FUS4_L, 4, haut=True)    # 12 V audio


def fus5(p, x, y, t):
    rect(p.px(x) - 42, p.py(y) - 14, 84, 28, "#fff", B)
    texte(p.px(x), p.py(y) + 5, t, 12, "middle", True, B)


fus5(P2, -50, -28, "5 V, 10 A")
fus5(P2, 50, 28, "5 V, 10 A")
texte(P2.px(-50), P2.py(-28) - 20, "5 V contrôle", 11, "middle", couleur=B)
texte(P2.px(50), P2.py(28) - 20, "5 V vision", 11, "middle", couleur=B)
f5c = (P2.px(-50), P2.py(-28))           # centres des deux fusibles 5 V
f5v = (P2.px(50), P2.py(28))

# Départs 12 V audio : par le haut, vers la colonne des charges
for rep, b, yl, xv, yb, n in (("P28", th[3], 502, 1540, 435, "Ampli Focal"),
                              ("P29", th[2], 524, 1555, 495, "Carte Audio J1, J7, J8"),
                              ("P30", th[1], 546, 1570, 555, "VoiceTone C1")):
    cable(rep, [b, (b[0], yl), (xv, yl), (xv, yb), (CH_X, yb)], (1130, yl - 3))
    boite(CH_X, yb - 21, CH_L, 42, [n], "#e7f5e7" if rep == "P29" else "#f2f2f2")
texte(th[0][0] + 10, th[0][1] + 4, "1 libre", 11, couleur="#e6d2ff", halo="#4a4a4a")
# Barre « − » du rail 12 V audio : au-dessus des départs P28 à P30, hors de leur couloir
PA = Platine(720, 408, [], 40)
bva, bya = barre(PA, -BAR_W / 2)
texte(1096, 424, "Boîte : barre « − » du rail 12 V audio", 12, gras=True, couleur="#2a6ea8")
boite(1850, 425, 142, 40, ["Klaxon"])
cable("P31", [(CH_X + CH_L, 488), (1830, 488), (1830, 445), (1850, 445)], (1852, 418))
boite(1850, 520, 142, 40, ["Récepteur Shure BLX4"])
cable("P32", [(CH_X + CH_L, 505), (1830, 505), (1830, 540), (1850, 540)], (1852, 576))
# 5 V vision : P21 sort du fusible vers le Pi 5
cable("P21", [(f5v[0] + 42, f5v[1]), (CH_X, f5v[1])], (1130, f5v[1] - 5))
boite(CH_X, f5v[1] - 21, CH_L, 42, ["Pi 5 (USB-C)"])

# Départs vers la carte Puissance, à gauche : le plus à droite passe le plus bas
boite(130, 850, 300, 120, ["Carte Puissance", "J20 : 24V_IN, +12V ×2, +5V, GND ×2",
                           "J21, J28, J25, J26, J27, J29, J33, J32"], "#e7f5e7")
cable("P15", [(t1[7][0], 390), (t1[7][0], 430), (400, 430), (400, 850)], (410, 425))
cable("P20", [(f5c[0] - 42, f5c[1]), (600, f5c[1]), (600, 862), (430, 862)], (440, 857))
cable("P36", [tb[2], (tb[2][0], 882), (430, 882)], (440, 877))     # départ dédié 12V-SECU (J21)
cable("P25", [tb[3], (tb[3][0], 902), (430, 902)], (440, 897))
cable("P18", [(gb[0], P2.py(-W / 2 + MARGE + FUS_W)), (gb[0], 922), (430, 922)], (440, 917))
texte(tb[0][0] - 14, tb[0][1] + 36, "2 libres", 11, "middle", couleur=J)
ORIG = (("P22", "Pi 4", 150, B), ("P23", "Ruban LED bas", 280, B), ("P24", "Ruban LED yeux", 410, B),
        ("P26", "Moteurs V+ (yeux)", 540, J), ("P27", "Odométrie J5", 670, J))
RETOUR_CARTE = {"P22": "G21", "P26": "G23", "P27": "G24"}   # J26, J29, J25 : GND de la carte, à côté du +
for i, (rep, n, xb, c) in enumerate(ORIG):
    xs = 160 + i * 56
    yl = 1032 - i * 12                      # le départ le plus à droite passe au-dessus
    cable(rep, [(xs, 970), (xs, yl), (xb + 55, yl), (xb + 55, 1048)], (xb + 60, 1043))
    boite(xb, 1048, 118, 40, [n])
    if rep in RETOUR_CARTE:                 # retour appairé : le même chemin, décalé de 6 px vers le bas et la gauche
        cable(RETOUR_CARTE[rep], [(xs - 6, 970), (xs - 6, yl + 6), (xb + 49, yl + 6), (xb + 49, 1048)], (xb + 4, 1102))
fil([(430, 950), (859, 950), (859, 1048)], R)
texte(440, 945, "J32 vers mini-voltmètre, sous F5 de la carte", 11, couleur=R)
boite(800, 1048, 118, 40, ["Mini-voltmètre"])

# ---------------------------------------------------------------- limite boîte / caisse
svg.append(f'<line x1="20" y1="{SEP}" x2="2080" y2="{SEP}" stroke="#999" stroke-dasharray="10 6"/>')
texte(1820, SEP - 8, "bas du torse : boîte de distribution", 12, "end", True, "#777")
texte(1820, SEP + 36, "caisse", 12, "end", True, "#777")

# ---------------------------------------------------------------- caisse : barre 24 V permanente
C = {"n2": (130, 1180), "b12": (350, 1180), "s150": (1120, 1180), "n1": (1340, 1180)}
CW, CH = 190, 84
boite(*C["n2"], CW, CH, ["SD-50B-5 n°2", "contrôle, 5 V"], "#e8f0ff")
boite(*C["b12"], CW, CH, ["SD-50B-12", "contrôle, 12 V, 4,2 A"], "#fff7d6")
boite(*C["s150"], CW, CH, ["SD-150B-12", "audio, 12 V, à acheter"], "#f1e6fa")
boite(*C["n1"], CW, CH, ["SD-50B-5 n°1", "vision, 5 V"], "#e8f0ff")

P4 = Platine(620, 1300, ["Caisse", "barre 24 V permanente"])
g4, t4 = fusibles(P4, FUS_L / 2, W / 2 - MARGE, FUS_L, 8, haut=True)   # bornes en haut, goujon à droite
texte(P4.px(-45), P4.py(-W / 2 + 30), "le − : barre « − » au-dessus", 11, "middle", couleur="#2a6ea8")
texte(P4.px(-45), P4.py(-W / 2 + 30) + 14, "l'étoile : dans la boîte", 11, "middle", couleur="#2a6ea8")
texte(t4[5][0], t4[5][1] - 26, "4 libres", 11, "middle", couleur=R)
# Fils courts barre → convertisseurs ; celui qui va le plus loin passe le plus bas
# (les deux voies de gauche laissent la place aux retours G01 et G09 : 1272 et 1280)
cable("P10", [t4[7], (t4[7][0], 1296), (280, 1296), (280, 1264)], (276, 1258), "end")
cable("P12", [t4[6], (t4[6][0], 1288), (510, 1288), (510, 1264)], (536, 1258), "end")
cable("P13", [t4[1], (t4[1][0], 1278), (1200, 1278), (1200, 1264)], (930, 1273))
cable("P11", [t4[0], (t4[0][0], 1292), (1420, 1292), (1420, 1264)], (1220, 1287))

# Barre « − » de la caisse, entre les convertisseurs, au-dessus de la barre 24 V permanente.
# Ses vis : pack − (G01), barre − moteurs (G09), étoile (G10), entrées − des 4 convertisseurs.
PM = Platine(620, 1184, [], 40)
bv5, by5 = barre(PM, -BAR_W / 2)
texte(996, 1247, "Caisse, barre « − »", 12, gras=True, couleur="#2a6ea8")
texte(996, 1261, "à côté de la barre 24 V", 11, couleur="#2a6ea8")

# Pack, charge, fusible général, relais
boite(30, 1500, 110, 62, ["Pack", "+ BMS"], "#ffe9e9")
boite(30, 1660, 110, 40, ["Chargeur"])
cable("P16", [(85, 1660), (85, 1562)], (92, 1640))
boite(30, 1740, 110, 36, ["Prise 230 V + inter"])
cable("S01", [(85, 1740), (85, 1700)], (92, 1724))
rect(250, 1519, 42, 22, "#fff", R)
texte(271, 1535, "40 A", 12, "middle", True)
cable("P01", [(140, 1530), (250, 1530)], (146, 1523))
cable("P02", [(292, 1530), (g4[0] - 16, 1530), (g4[0] - 16, P4.py(W / 2 - MARGE - FUS_W))], (322, 1523))
boite(462, 1545, 104, 50, ["Relais 40 A", "arrêt d'urgence"], "#ffe9e9")
cable("P03", [(g4[0] + 9, P4.py(W / 2 - MARGE - FUS_W)), (g4[0] + 9, 1570), (566, 1570)], (700, 1565))

# ---------------------------------------------------------------- caisse : platine moteurs
Y3 = 1620
P3 = Platine(620, Y3, ["Caisse", "platine 24 V moteurs"])
g3, t3 = fusibles(P3, -FUS_L / 2, y_f0, FUS_L, 8)
bv3, by3 = barre(P3, y_f0 + FUS_W + 2 * JEU + NERV)
rect(P3.px(-75), P3.py(y_f0 + FUS_W + JEU + NERV), 150 * S, NERV * S, "#2a6ea8", "#2a6ea8", 0)
texte(P3.px(0), by3 + 26, "barre moins moteurs", 11, "middle", True, "#fff", "#3c3c3c")
cable("P04", [(462, 1570), (440, 1570), (440, g3[1]), g3], (448, 1700))

MOT = (("P05", "SmartDrive40 gauche", 4), ("P06", "SmartDrive40 droit", 3), ("P07", "ASME bras gauche", 2),
       ("P08", "ASME bras droit", 1), ("P09", "ASME cou (bouche)", 0))
for i, (rep, n, b) in enumerate(MOT):
    yb = Y3 + 12 + i * 44
    yl = Y3 + 222 + (4 - b) * 9
    xv = 1030 + (4 - b) * 13
    cable(rep, [t3[b], (t3[b][0], yl), (xv, yl), (xv, yb), (1220, yb)], (1184, yb - 5), "end")
    boite(1220, yb - 19, 220, 38, [n])
    if rep in ("P05", "P06"):              # sorties M+/M− vers les moteurs de roue (P38/P39)
        cable("P38" if rep == "P05" else "P39", [(1440, yb), (1480, yb)])
        boite(1480, yb - 19, 160, 38, ["Moteur roue " + ("G" if rep == "P05" else "D")])
texte(t3[7][0] + 12, t3[7][1] + 4, "3 libres", 11, couleur="#ffc68a", halo="#4a4a4a")

# ---------------------------------------------------------------- montées vers la boîte (dessinées en dernier : elles passent en pont)
# 24 V : P40, de la barre de la caisse au rail de la boîte, par le bord droit
cable("P40", [(g4[0] + 19, g4[1]), (P40_X, g4[1]), (P40_X, g1[1]), (g1[0] + 19, g1[1])], (1700, g4[1] - 5))
# 12 V contrôle : P17 passe par le fusible amont 10 A, qui alimente le goujon (le rail)
cable("P17", [(530, 1180), (530, 1140), (1050, 1140), (1050, 765), (1043, 765)], (560, 1135))
rect(1001, 755, 42, 20, "#fff", J)
texte(1022, 770, "10 A", 12, "middle", True)
texte(1022, 795, "fusible amont", 11, "middle", couleur=J)
fil([(1001, 765), (980, 765), (980, gb[1]), (gb[0] + 19, gb[1])], J)
# 5 V contrôle : P19 entre par le bas du fusible 10 A
cable("P19", [(215, 1180), (215, 1110), (f5c[0] - 28, 1110), (f5c[0] - 28, f5c[1] + 14)], (230, 1125))
# 12 V audio : P42 sur le goujon de la rangée du haut, entre les deux rangées
cable("P42", [(1150, 1180), (1150, 1160), (1080, 1160), (1080, 668), (gh[0] + 36, 668), (gh[0] + 36, gh[1]),
              (gh[0] + 19, gh[1])], (1088, 1060))
# 5 V vision : P41 entre par le bas du fusible 10 A
cable("P41", [(1360, 1180), (1360, 1150), (1100, 1150), (1100, 652), (f5v[0], 652), (f5v[0], f5v[1] + 14)],
      (1108, 900))

# ---------------------------------------------------------------- masses vers l'étoile de la boîte


def vers_barre(rep, pts, vis, niveau, lab=None, ancre="start"):
    """Retour vers une vis de la barre en étoile, par le haut de la platine (niveau : hauteur
    du passage ; le couloir le plus extérieur passe le plus haut et va à la vis la plus loin)."""
    cable(rep, pts + [(bv[vis], niveau), (bv[vis], by)], lab, ancre)


# Côté gauche : cinq câbles montent par des couloirs au bord gauche (le plus bas à partir de sa source
# prend le couloir le plus à l'extérieur, le plus haut passage, et va à la vis la plus à droite).
vers_barre("G02", [(130, 1222), (36, 1222), (36, 122)], 4, 122)
vers_barre("G03", [(365, 1180), (365, 1166), (48, 1166), (48, 125)], 3, 125)
vers_barre("G30", [(130, 910), (60, 910), (60, 128)], 2, 128)
vers_barre("G22", [(130, 890), (72, 890), (72, 131)], 1, 131)
vers_barre("G07", [(130, 870), (84, 870), (84, 134)], 0, 134)
for i, (rep, dest) in enumerate((("G02", "SD-50B-5 n°2, sortie −"), ("G03", "SD-50B-12, sortie −"),
                                 ("G30", "carte Puissance J21 GND"), ("G22", "carte Puissance J28 GND"),
                                 ("G07", "carte Puissance J20 GND ×2"))):
    texte(100, 150 + i * 16, nom(rep) + "  ← " + dest, 11, couleur=K)
# Côté droit : couloirs du bord droit (le plus bas prend le couloir le plus à l'extérieur)
# Audio (§12.6 point 4) : le − du SD-150B-12 va à la barre « − » du rail audio (G05), et cette
# barre rejoint l'étoile par UN fil (G31), dans le couloir le plus extérieur.
cable("G05", [(1290, 1264), (1290, 1272), (G05_X, 1272), (G05_X, 404), (bva[9], 404), (bva[9], bya)])
texte(P40_X - 6, 1255, nom("G05"), 11, "end", couleur=K)
vers_barre("G31", [(bva[8], bya), (bva[8], 392), (G31_X, 392), (G31_X, 130)], 5, 130, (1260, 388))
vers_barre("G04", [(1530, 1222), (G04_X, 1222), (G04_X, 134)], 6, 134)
texte(P40_X - 6, 1215, nom("G04"), 11, "end", couleur=K)
vers_barre("G10", [(bv5[5], by5), (bv5[5], 1124), (G10_X, 1124), (G10_X, 138)], 7, 138, (1180, 1137))
vers_barre("G20", [(CH_X + CH_L, 618), (G20_X, 618), (G20_X, 142)], 8, 142, (CH_X + CH_L + 8, 613))
vers_barre("G18", [(CH_X + CH_L, 372), (G18_X, 372), (G18_X, 146)], 9, 146, (CH_X + CH_L + 8, 367))

# Barre « − » du rail 12 V audio : chaque retour longe son plus (paire serrée), décalé de 6 px
cable("G25", [(bva[2], bya), (bva[2], 508), (1546, 508), (1546, 443), (CH_X, 443)])
cable("G26", [(bva[1], bya), (bva[1], 530), (1561, 530), (1561, 503), (CH_X, 503)])
cable("G27", [(bva[0], bya), (bva[0], 552), (1564, 552), (1564, 563), (CH_X, 563)])
for i, (rep, dest) in enumerate((("G25", "ampli Focal"), ("G26", "carte Audio J1 GND"), ("G27", "VoiceTone C1"))):
    texte(1096, 440 + i * 15, nom(rep) + "  → " + dest, 11, couleur=K)
cable("G28", [(CH_X + CH_L, 498), (1840, 498), (1840, 455), (1850, 455)], (1852, 479))
cable("G29", [(CH_X + CH_L, 511), (1824, 511), (1824, 548), (1850, 548)], (1852, 508))

# Barre « − » de la caisse : pack −, barre − moteurs, entrées − des convertisseurs
cable("G01", [(60, 1500), (60, 1272), (bv5[2], 1272), (bv5[2], by5)], (66, 1462))
texte(66, 1476, "→ barre « − » de la caisse", 11, couleur=K)
cable("G09", [(bv3[0], by3), (bv3[0], 1610), (306, 1610), (306, 1280), (bv5[3], 1280), (bv5[3], by5)], (312, 1600))
cable("G14", [(bv5[1], by5), (bv5[1], 1173), (300, 1173), (300, 1180)], (400, 1168))
cable("G16", [(bv5[0], by5), (540, by5)], (545, by5 - 6))
cable("G17", [(bv5[9], by5), (1120, by5)], (996, by5 - 6))
cable("G15", [(bv5[8], by5), (bv5[8], 1170), (1480, 1170), (1480, 1180)], (1380, 1166))
cable("G19", [(70, 1660), (70, 1562)], (92, 1604))

# Platine moteurs : retours des deux SmartDrive40 et des trois ASME vers la barre « moins moteurs »
cable("G06", [(1220, Y3 + 4), (1202, Y3 + 4), (1202, 1601), (bv3[8], 1601), (bv3[8], by3)], (1226, 1610))
cable("G08", [(1220, Y3 + 48), (1190, Y3 + 48), (1190, 1608), (bv3[9], 1608), (bv3[9], by3)], (1184, 1650), "end")
for rep, yb, lane, track, vis in (("G11", 1720, 1452, 1594, 5), ("G12", 1764, 1462, 1587, 4), ("G13", 1808, 1472, 1580, 3)):
    cable(rep, [(1440, yb + 8), (lane, yb + 8), (lane, track), (bv3[vis], track), (bv3[vis], by3)], (1480, yb + 4))
ponts()

attendues = {r for r, l in LIGNES.items() if l["famille"] in ("puissance", "masse")}
manquantes = attendues - dessines
assert not manquantes, f"lignes du cahier non dessinées : {sorted(manquantes)}"

(ICI / "schema-dessus.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARG}" height="{HAUT}" viewBox="0 0 {LARG} {HAUT}" '
    f'font-family="sans-serif"><title>Didier : platines vues de dessus, tout le câblage de puissance</title>'
    f'<rect width="{LARG}" height="{HAUT}" fill="#fff"/>' + "".join(svg) + "</svg>\n", encoding="utf-8")
print(f"schema-dessus.svg : {len(dessines)} lignes du cahier dessinées")
