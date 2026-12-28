#!/usr/bin/env python3
"""Didier d'après les photos (docs/pictures) et les cotes de docs/hardware/agencement-3d.

    python3 didier.py            écrit ../../models/didier/*.glb, une pièce par lien de l'URDF

SEUL LE DESSIN change : liens, axes, masses et collisions restent ceux de dadou_robot.urdf.xacro, à la taille
réelle (cotes mesurées ou lues sur photo, dites là-bas). Les petites pièces ont été dessinées plus grandes et
sont réduites à l'écriture (`reduite`).
Repères = ceux des liens (m, x devant, y à gauche, z en haut).
"""
from math import asin, cos, pi, sin, tan
from pathlib import Path

import numpy as np
from shapely.affinity import scale
from shapely.geometry import LineString, Point, Polygon, box

from maillage import Maille, Piece, ecrit_piece
from matieres import toutes

SORTIE = Path(__file__).resolve().parents[2] / "models/didier"
X, Y, Z = np.eye(3)
VERS_X = np.stack([Y, Z, X], 1)          # une pièce tournée autour de z, couchée vers l'avant
VERS_Y = np.stack([Z, X, Y], 1)          # … vers la gauche
DEMI = .178                              # demi-largeur du torse, bois compris
H = .56
EPAULE = .48
R_ROUE = .115                            # les trois roues sont identiques
ESSIEU = R_ROUE - .23                    # base_link est à 0,23 du sol
# La caisse penche en arrière (mesuré le 28/12 : 18 cm du sol devant, 8 derrière) ; mêmes formules que l'URDF.
PENTE = asin((.18 - .08) / .40)
PENCHE = np.array(((cos(PENTE), 0, -sin(PENTE)), (0, 1, 0), (sin(PENTE), 0, cos(PENTE))))
CAISSE = np.array((.145, 0, .18 - .23)) + PENCHE @ (-.20, 0, .075)      # centre de la caisse dans base_link
# LED : le dessin et l'URDF doivent s'accorder (joints fixes du mode « maillages »).
FENTES = [(-.046, .380, .484), (-.023, .368, .496), (0, .356, .510), (.023, .368, .496), (.046, .380, .484)]   # y, bas, haut


def reduite(piece, k, t=(0, 0, 0)):
    p = Piece()
    p.colle(piece, t=t, k=k)
    return p


def fente(x0, y0, x1, y1, r):
    return LineString([(x0, y0), (x1, y1)]).buffer(r, quad_segs=6)


def vis(p, c, n, r=.0095, mat="acier"):
    """Tête de vis ronde, fendue."""
    n = np.asarray(n, float)
    c = np.asarray(c, float)
    p[mat].tube([c - .002 * n, c + .002 * n, c + .0045 * n], [r, r, r * .6], 14)
    t = np.cross(n, Z) if abs(n[2]) < .9 else X
    p["acier_noir"].boite(c + .0045 * n, (r * 1.5, .0018, .0012), (t, np.cross(n, t), n))


def caisse():
    p, q = Piece(), Piece()
    lx, ly, lz = .40, .40, .15
    q["larmee"].boite((0, 0, 0), (lx - .012, ly - .012, lz - .012))
    e, c = .004, .025                                      # cornières : deux ailes de 25 mm
    for sy in (-1, 1):
        for sz in (-1, 1):
            q["acier_noir"].boite((0, sy * (ly / 2 - e / 2), sz * (lz / 2 - c / 2)), (lx, e, c))
            q["acier_noir"].boite((0, sy * (ly / 2 - c / 2), sz * (lz / 2 - e / 2)), (lx, c, e))
            for x in np.linspace(-.165, .165, 4):
                vis(q, (x, sy * ly / 2, sz * (lz / 2 - c / 2)), (0, sy, 0), .006)
    for sx in (-1, 1):
        for sz in (-1, 1):
            q["acier_noir"].boite((sx * (lx / 2 - e / 2), 0, sz * (lz / 2 - c / 2)), (e, ly, c))
            q["acier_noir"].boite((sx * (lx / 2 - c / 2), 0, sz * (lz / 2 - e / 2)), (c, ly, e))
            for y in np.linspace(-.155, .155, 4):
                vis(q, (sx * lx / 2, y, sz * (lz / 2 - c / 2)), (sx, 0, 0), .006)
        for sy in (-1, 1):
            q["acier_noir"].boite((sx * (lx / 2 - e / 2), sy * (ly / 2 - c / 2), 0), (e, c, lz))
            q["acier_noir"].boite((sx * (lx / 2 - c / 2), sy * (ly / 2 - e / 2), 0), (c, e, lz))
    # interrupteur et connecteur sur le flanc gauche
    q["acier"].cylindre((-.025, .20, .04), (-.025, .222, .046), .004, 10)
    q["acier_noir"].cylindre((-.095, .198, .01), (-.095, .208, .01), .014)
    p.colle(q, PENCHE, CAISSE)
    # essieu, paliers, flèche et chape de la roue folle
    p["acier_noir"].cylindre((.1, -.25, ESSIEU), (.1, .25, ESSIEU), .011)
    for y in (-.13, -.045, .045, .13):
        p["acier_noir"].boite((.1, y, ESSIEU + .023), (.034, .022, .068))
    p["acier_noir"].poutre((-.255, 0, -.022), (-.47, 0, .040), .045, .040)      # flèche : tracé estimé
    p["acier_noir"].boite((-.45, 0, .012), (.085, .11, .012))
    for s in (-1, 1):
        p["acier_noir"].boite((-.45, s * .049, ESSIEU / 2), (.04, .006, .026 - ESSIEU))
        vis(p, (-.45, s * .052, ESSIEU), (0, s, 0), .011)
    # motoréducteurs et chaînes, devant à l'extérieur
    for s in (-1, 1):
        mot, roue = CAISSE + PENCHE @ (.110, 0, .005), np.array((.1, 0, ESSIEU))
        g = Maille()
        g.tour([(0, 0), (.040, 0), (.043, .004), (.043, .014), (.034, .019), (.016, .021), (0, .021)], cotes=28)
        p["fonte"].colle(g, VERS_Y if s > 0 else np.stack([Z, -X, -Y], 1), (mot[0], s * .20, mot[2]))
        for k in range(6):
            a = k * pi / 3
            p["fonte"].cylindre((mot[0] + .043 * cos(a), s * .20, mot[2] + .043 * sin(a)), (mot[0] + .043 * cos(a), s * .214, mot[2] + .043 * sin(a)), .009, 10)
        p["acier"].cylindre((mot[0], s * .215, mot[2]), (mot[0], s * .254, mot[2]), .009, 14)
        # chaîne : ligne fermée autour du pignon (r 18) et de la couronne (r 62)
        d = roue - mot
        L, a0 = np.hypot(d[0], d[2]), np.arctan2(d[2], d[0])
        b = np.arcsin((.062 - .018) / L)
        a1 = np.linspace(a0 + pi / 2 + b, a0 + 3 * pi / 2 - b, 10)
        a2 = np.linspace(a0 - pi / 2 - b, a0 + pi / 2 + b, 22)
        pts = [(mot[0] + .018 * cos(a), mot[2] + .018 * sin(a)) for a in a1] + [(roue[0] + .062 * cos(a), roue[2] + .062 * sin(a)) for a in a2]
        ligne = LineString(pts + pts[:1])
        n = 64
        for k in range(n):
            q0, q1 = (np.asarray(ligne.interpolate(j / n, normalized=True).coords[0]) for j in (k, k + .86))
            for sy in ((-1, 1) if k % 2 else (0,)):
                p["laiton"].poutre((q0[0], s * (.2495 + sy * .0035), q0[1]), (q1[0], s * (.2495 + sy * .0035), q1[1]), .002 if k % 2 else .005, .008)
    return p


def roue(rayon, larg, exterieur=0):
    """Pneu à pavés autour de y. exterieur = +1/-1 : côté du moyeu apparent."""
    p, g = Piece(), Maille()
    r0, w = rayon - .004, larg / 2
    g.tour([(r0 * .52, -w * .72), (r0 * .74, -w * .98), (r0 * .90, -w * .94), (r0 * .975, -w * .66), (r0, -w * .28), (r0, w * .28),
            (r0 * .975, w * .66), (r0 * .90, w * .94), (r0 * .74, w * .98), (r0 * .52, w * .72)], cotes=56)
    p["pneu"].colle(g, VERS_Y)
    n = int(2 * pi * rayon / .024)
    for k in range(n):                                       # sculptures en quinconce
        for j, y in enumerate((-.62, -.21, .21, .62)):
            a = 2 * pi * (k + .5 * (j % 2)) / n
            rr = r0 * (.978 if abs(y) > .5 else 1.0)
            u, t = np.array((cos(a), 0, sin(a))), np.array((-sin(a), 0, cos(a)))
            v = np.array((0, 1, 0)) - .45 * np.sign(y) * u if abs(y) > .5 else Y
            v = v / np.linalg.norm(v)
            p["pneu"].boite(rr * u + y * w * Y, (.015, larg * .17, .008), (t, v, np.cross(t, v)))
    j = Maille()
    f = w * .62
    j.tour([(0, -f), (r0 * .30, -f), (r0 * .42, -f * .7), (r0 * .52, -f * 1.12), (r0 * .56, -f * 1.12), (r0 * .56, f * 1.12), (r0 * .52, f * 1.12),
            (r0 * .42, f * .7), (r0 * .30, f), (0, f)], cotes=40)
    p["jante"].colle(j, VERS_Y)
    for s in ((-1, 1) if not exterieur else (exterieur,)):
        p["acier"].cylindre((0, 0, 0), (0, s * (w * .9), 0), r0 * .10, 16)
        p["acier"].cylindre((0, 0, 0), (0, s * (w * 1.02), 0), r0 * .06, 6)
        for k in range(4):
            a = k * pi / 2 + .4
            vis(p, (r0 * .22 * cos(a), s * f * 1.02, r0 * .22 * sin(a)), (0, s, 0), .006)
    if exterieur:                                            # couronne de chaîne, côté caisse
        yy = -exterieur * (w + .001)
        p["acier"].cylindre((0, yy, 0), (0, yy + exterieur * .006, 0), .060, 40)
        p["acier"].cylindre((0, yy + exterieur * .006, 0), (0, 0, 0), .025, 16)
    return p


def torse():
    p = Piece()
    demi_pan = DEMI * tan(pi / 8)
    ep = .018
    for k in range(8):
        a = k * pi / 4
        n, u = np.array((cos(a), sin(a), 0)), np.array((-sin(a), cos(a), 0))
        pan = box(-demi_pan + .0012, .004, demi_pan - .0012, H - .004)
        if k == 0:
            for y, b, h in FENTES:
                pan = pan.difference(fente(y, b + .0065, y, h - .0065, .0065))
        if k in (1, 7):
            pan = pan.difference(Point(0, .424).buffer(.051))
        p["sapin"].plaque(pan, ep, DEMI * n, u, Z)
        for z in (.022, H - .022):                            # grosses vis fendues en tête et pied de pan
            for y in (-.042, .042):
                vis(p, DEMI * n + y * u + z * Z, n, .0075)
        if k in (1, 7):
            g = Piece()
            enceinte(g, (0, 0, 0), u, n)
            p.colle(g, t=DEMI * n + .424 * Z, k=.78)
            loquet = DEMI * n + (.050 if k == 1 else -.050) * u + .275 * Z
            p["acier"].boite(loquet + .004 * n, (.036, .024, .008), (u, Z, n))
            p["acier"].boite(loquet + .010 * n + (.012 if k == 1 else -.012) * u, (.030, .012, .006), (u, Z, n))
    p["membrane"].plaque(Polygon([(.155 * cos(pi / 8 + k * pi / 4), .155 * sin(pi / 8 + k * pi / 4)) for k in range(8)]), .004, (0, 0, .02), X, Y)
    coins = [(DEMI / cos(pi / 8) * cos(pi / 8 + k * pi / 4), DEMI / cos(pi / 8) * sin(pi / 8 + k * pi / 4)) for k in range(8)]
    p["sapin"].plaque(Polygon(coins).buffer(-.002), .018, (0, 0, H + .002), X, Y)      # tablette
    # Fond blanc derrière les fentes : la plaque LED du corps est posée devant lui.
    p["membrane"].boite((DEMI - .029, 0, .432), (.004, .13, .18))
    b = Piece()
    bouche(b)
    p.colle(b, t=(DEMI, 0, .186), k=.82)
    arceau(p)
    # cou : tambour bleu et sa bride
    p["cou_bleu"].cylindre((0, 0, H), (0, 0, H + .020), .042, 32)
    p["acier"].cylindre((0, 0, H + .002), (0, 0, H + .007), .053, 32)
    # paliers des bras
    for s in (-1, 1):
        p["acier_noir"].cylindre((0, s * .172, EPAULE), (0, s * .206, EPAULE), .026, 24)
    return p


def enceinte(p, c, u, n):
    """Haut-parleur latéral et sa grille d'acajou à cinq ouïes, sur entretoises."""
    c = np.asarray(c)
    R3 = np.stack([u, Z, n], 1)
    g = Maille()
    g.tour([(.071, .0), (.071, .006), (.063, .009), (.060, .004), (.056, .002), (.052, -.006), (.030, -.030), (.020, -.026)], cotes=36)
    p["membrane"].colle(g, R3, c + .001 * n)
    p["membrane"].cylindre(c - .032 * n, c - .028 * n, .06, 24)
    d = Maille()
    d.tour([(.022, -.026), (.021, -.004), (.014, .004), (0, .007)], cotes=24)
    p["acier"].colle(d, R3, c)
    l, h, b = .074, .140, .034
    forme = Polygon([(-l, -h + .062), (-b, -h), (b, -h), (l, -h + .062), (l, h - .062), (b, h), (-b, h), (-l, h - .062)]).buffer(-.006).buffer(.006, quad_segs=4)
    for k, dl in zip(range(-2, 3), (.026, .046, .046, .046, .026)):
        forme = forme.difference(fente(-dl, k * .046, dl, k * .046, .0125))
    p["acajou"].plaque(forme, .012, c + .034 * n, u, Z)
    for sx in (-1, 1):
        for sz in (-1, 1):
            q = c + sx * .063 * u + sz * .068 * Z
            p["acier_noir"].cylindre(q, q + .038 * n, .0045, 10)
            p["acier_noir"].cylindre(q + .034 * n, q + .041 * n, .0075, 10)


def bouche(p):
    """Le grand rond de façade : haut-parleur derrière, deux longues ouïes, plastron à huit fenêtres."""
    r, o = .186, np.zeros(3)
    g = Maille()
    g.tour([(r - .012, -.002), (r - .004, .0), (r - .004, .044), (r - .020, .044)], cotes=72)
    p["membrane"].colle(g, VERS_X, o)
    cone = Maille()
    cone.tour([(r - .006, .030), (.148, .030), (.135, .036), (.12, .030), (.05, .004), (.045, .006), (0, .004)], cotes=48)   # du bord vers le centre : vu de devant
    p["membrane"].colle(cone, VERS_X, o)
    disque = Point(0, 0).buffer(r, quad_segs=24)
    for z, d in ((.098, .092), (.044, .122)):
        disque = disque.difference(fente(-d, z, d, z, .0175))
    p["acajou"].plaque(disque, .016, o + .060 * X, Y, Z)
    bas = Point(0, 0).buffer(r - .016, quad_segs=24).intersection(box(-1, -1, 1, .006)).buffer(-.022).buffer(.022, quad_segs=6)
    for k in range(8):
        y = (k - 3.5) * .026
        bas = bas.difference(fente(y, -.066, y, -.052, .0085))
    p["acajou"].plaque(bas, .012, o + .074 * X, Y, Z)
    p["membrane"].boite(o + (.0605, 0, -.059), (.001, .22, .04))
    for y, z in ((-.062, .150), (.062, .150)):
        vis(p, o + (.060, y, z), X)
    for y, z in ((-.132, -.03), (.132, -.03), (0, -.145)):
        vis(p, o + (.074, y, z), X, .008, "acier_noir")


def arceau(p):
    """Arche d'acier noir : montants sur les flancs, pans coupés, traverse au-dessus de la tête ; fils torsadés."""
    y0, z1, y1, z2 = .191, .665, .075, .780
    pts = [(-y0, .0), (-y0, z1), (-y1, z2), (y1, z2), (y0, z1), (y0, .0)]
    x = -.02
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        p["acier_noir"].poutre((x, ya, za), (x, yb, zb), .028, .018)
    for y, z in pts[1:-1]:
        p["acier_noir"].cylindre((x - .014, y, z), (x + .014, y, z), .010, 14)
    # axe de tête sous la traverse
    p["acier"].cylindre((0, 0, .725), (0, 0, z2 - .008), .008, 14)
    p["laiton"].cylindre((0, 0, .740), (0, 0, .746), .022, 24)
    p["acier_noir"].boite((-.005, 0, z2), (.045, .055, .012))
    for s in (-1, 1):                                        # support de chaque œil, sur le pan coupé
        p["servo"].boite((-.01, s * .133, .748), (.036, .024, .034))
        p["fil_rouge"].boite((-.01, s * .133, .729), (.026, .018, .005))
        chemin = [(x + .018, s * .133, .740), (x + .021, s * .172, .690), (x + .018, s * .192, .640), (x + .021, s * .184, .595), (x + .018, s * .135, .563)]
        q = np.array([np.interp(np.linspace(0, 4, 60), range(5), [c[k] for c in chemin]) for k in range(3)]).T
        t = np.linspace(0, 30, 60)
        for nom, ph in (("fil_rouge", 0), ("fil_jaune", 2.1), ("acier_noir", 4.2)):
            p[nom].tube(q + .0032 * np.stack([np.cos(t + ph), np.sin(t + ph), 0 * t], 1), .0019, 6)
    # mât arrière
    p["acier_noir"].boite((-DEMI - .012, 0, .305), (.022, .045, .61))
    p["acier_noir"].poutre((-DEMI - .012, 0, .60), (-.02, 0, z2), .022, .022)


CONTOUR = [(.110, -.044), (.110, .044), (.040, .114), (-.050, .114), (-.110, .050), (-.110, -.050), (-.050, -.114), (.040, -.114)]


def tete():
    p = Piece()
    h = .19
    for a, b in zip(CONTOUR, CONTOUR[1:] + CONTOUR[:1]):
        a, b = np.array(a), np.array(b)
        L = np.hypot(*(b - a))
        p["diffuseur"].quad((*a, .014), (*b, .014), (*b, h - .014), (*a, h - .014),
                            [(-L / 2 + .042, 0), (L / 2 + .042, 0), (L / 2 + .042, h - .028), (-L / 2 + .042, h - .028)])
    corps = Polygon(CONTOUR)
    for z in (.014, h):
        p["chapeau"].plaque(corps.buffer(.0035, join_style="mitre"), .015, (0, 0, z), X, Y)
    for (x, y), n in (((.047, .110), (1, 1, 0)), ((.047, -.110), (1, -1, 0))):
        n = np.array(n) / 2 ** .5
        for z in (.034, h - .034):
            vis(p, (x, y, z), n, .005, "acier_noir")
    return p


def bouche_led():
    """Trait de lumière sur les trois pans avant, dans le repère de mouth_leds_link (origine : pan avant, mi-hauteur)."""
    p = Piece()
    o = np.array((.110, 0, 0))
    q = [np.array((.0775, -.0765)), np.array(CONTOUR[0]), np.array(CONTOUR[1]), np.array((.0775, .0765))]
    q = [k + d for k, d in zip(q, ((.002, -.002), (.0025, -.001), (.0025, .001), (.002, .002)))]
    for a, b in zip(q, q[1:]):
        p["led"].quad((*a, -.013) - o, (*b, -.013) - o, (*b, .013) - o, (*a, .013) - o, deux=True)
    return p


def oeil():
    """Gros galet : face claire devant, coque imprimée bordeaux qui se referme derrière."""
    p = Piece()
    prof = [(-.078, .012), (-.076, .024), (-.068, .037), (-.050, .049), (-.025, .056), (.005, .0595), (.024, .060)]
    ang = np.linspace(0, 2 * pi, 49)
    e = .72                                                 # superellipse : entre rond et carré arrondi
    fy = np.sign(np.cos(ang)) * abs(np.cos(ang)) ** e
    fz = np.sign(np.sin(ang)) * abs(np.sin(ang)) ** e * .92
    P = np.array([np.stack([np.full(49, x), r * fy, r * fz], 1) for x, r in prof])
    du = np.gradient(P, axis=1)
    du[:, 0] = du[:, -1] = P[:, 1] - P[:, -2]
    N = np.cross(du, np.gradient(P, axis=0))
    N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]
    p["coque_oeil"].grille(P, N, np.stack([np.tile(ang * .06, (len(prof), 1)), np.tile([[k[0]] for k in prof], (1, 49))], -1))
    face = Polygon(np.stack([.060 * fy, .060 * fz], 1)[:-1])
    p["face_oeil"].plaque(face, .004, (.027, 0, 0), Y, Z)
    p["servo"].cylindre((-.084, 0, 0), (-.07, 0, 0), .013, 14)
    for y, z in ((-.044, .034), (.044, .034), (-.044, -.034), (.044, -.034)):
        vis(p, (.027, y, z), X, .003, "acier_noir")
    return p


def oeil_led():
    """Matrice 8 × 8 : un anneau de points, prunelle éteinte au milieu, comme sur scène."""
    p = Piece()
    pas = .0085
    for i in range(8):
        for j in range(8):
            y, z = (i - 3.5) * pas, (j - 3.5) * pas
            r = np.hypot(y, z) / pas
            if 1.6 < r < 4.35:
                p["led"].boite((0, y, z), (.003, .0062, .0062))
    return p


def bras(s):
    """Lame de bois : tranche vers l'avant, bouts ronds, plus étroite en bas ; moyeu noir côté torse."""
    p = Piece()
    f = Point(0, 0).buffer(.035, quad_segs=10).union(Point(0, -.29).buffer(.025, quad_segs=10)).convex_hull
    # u × v = normale extérieure (± y)
    p["lame"].plaque(f, .020, (0, s * .010, 0), -s * X, Z)
    p["acier_noir"].cylindre((0, -s * .016, 0), (0, -s * .008, 0), .020, 24)
    vis(p, (0, s * .010, 0), (0, s, 0), .009)
    return p


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    mats = toutes()
    pieces = {"caisse": caisse(), "roue_gauche": roue(R_ROUE, .075, 1), "roue_droite": roue(R_ROUE, .075, -1), "roue_folle": roue(R_ROUE, .075),
              "torse": torse(), "tete": reduite(tete(), .8), "bouche_led": reduite(bouche_led(), .8), "oeil": reduite(oeil(), .86), "oeil_led": reduite(oeil_led(), .86),
              "bras_gauche": bras(1), "bras_droit": bras(-1)}
    for nom, p in pieces.items():
        n = ecrit_piece(SORTIE / f"{nom}.glb", p, mats)
        print(f"{nom:12s} {n:6d} triangles {(SORTIE / (nom + '.glb')).stat().st_size / 1024:6.0f} Ko")


if __name__ == "__main__":
    main()
