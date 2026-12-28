#!/usr/bin/env python3
"""Les petits objets du jeu, dessinés : une pièce par objet, dans le repère et l'emprise du modèle de `chantiers`.

    python3 formes.py            écrit ../../models/nantes/objets/*.glb

Les collisions restent celles de `chantiers` : ne pas dessiner hors d'elles.
"""
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box

from maillage import Maille, Piece, ecrit_piece
from matieres import objets
from textures import R, bruit

SORTIE = Path(__file__).resolve().parents[2] / "models/nantes/objets"
X, Y, Z = np.eye(3)


def image(p, nom, c, l, h, n=-Y):
    """Image posée face à n, centrée en c."""
    n, c = np.asarray(n, float), np.asarray(c, float)
    u = np.cross(Z, n)
    a = c - u * l / 2 - Z * h / 2
    p[nom].quad(a, a + u * l, a + u * l + Z * h, a + Z * h, [(0, 0), (1, 0), (1, 1), (0, 1)])


def anneau(m, c, r, e, cotes=40, axe=Y):
    a = np.linspace(0, 2 * pi, cotes + 1)
    u = np.cross(axe, Z) if abs(axe[2]) < .9 else X
    v = np.cross(axe, u)
    m.tube(np.asarray(c) + r * (np.outer(np.cos(a), u) + np.outer(np.sin(a), v)), e, 10, bouts=False, ref=axe)


def courbe(pts, n=24):
    """Courbe lisse (Catmull-Rom) par les points donnés."""
    p = np.asarray(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    s = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        s.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack([*s, p[-2:-1]])


def table_basse():
    p = Piece()
    for k in range(5):
        p["bois_gris"].boite((0, .7 + (k - 2) * .121, .306), (.028, .115, 1.2), (Z, Y, -X))
    for x in (-.45, .45):
        p["bois_fonce"].boite((x, .7, .282), (.05, .54, .02))
    for x in (-.55, .55):
        for y in (.45, .95):
            p["bois_fonce"].cylindre((x, y, 0), (x * .97, y, .292), .018, 14, .027)
    p["blanc"].boite((.2, .7, .3225), (.21, .297, .003), (np.array((cos(.3), sin(.3), 0)), np.array((-sin(.3), cos(.3), 0)), Z))
    t = Maille()
    t.tour([(0, 0), (.03, 0), (.038, .07), (.034, .07), (.028, .008), (0, .008)], cotes=24)
    p["rouge"].colle(t, t=(-.3, .62, .32))
    return p


def poster_bizarre():
    p = Piece()
    for x in (-.45, .45):
        p["gris"].cylindre((x, -1.3, 0), (x, -1.3, .52), .028, 14)
    p["violet"].boite((0, -1.3, 1.2), (1.1, .05, 1.4))
    image(p, "chat", (0, -1.273, 1.2), 1.02, 1.30, Y)
    image(p, "chat", (0, -1.327, 1.2), 1.02, 1.30, -Y)
    for x in (-.545, .545):
        p["gris"].boite((x, -1.3, 1.2), (.03, .062, 1.43))
    for z in (.5, 1.9):
        p["gris"].boite((0, -1.3, z), (1.12, .062, .03))
    return p


def poubelle_tri():
    p = Piece()
    for x, c in ((-.75, "jaune"), (0, "vert"), (.75, "gris")):
        b = Maille()
        b.tour([(0, .02), (.225, .02), (.235, .05), (.255, .78), (.272, .79), (.272, .84), (.262, .85)], cotes=40)
        b.tour([(.283, .85), (.285, .88), (.262, .93), (.17, .963), (0, .972)], cotes=40)
        b.tour([(.262, .85), (.283, .85)], cotes=40)
        for k in range(12):                                   # nervures
            a = k * pi / 6 + .26
            b.poutre((.237 * cos(a), .237 * sin(a), .10), (.254 * cos(a), .254 * sin(a), .74), .022, .010)
        p[c].colle(b, t=(x, 1, 0))
        p["caoutchouc"].cylindre((x, 1, 0), (x, 1, .03), .215, 32)
        for y in (-1, 1):                                     # bouche et étiquette, des deux côtés
            p["caoutchouc"].plaque(LineString([(-.07, 0), (.07, 0)]).buffer(.035), .02, (x, 1 + y * .247, .905), -y * X, np.array((0, -y * .75, .66)))
            p["blanc"].plaque(box(-.07, -.05, .07, .05), .006, (x, 1 + y * .266, .52), -y * X, Z)
    return p


def pigeon():
    p = Piece()
    c = np.array((0., -1., 0))
    p["bois_fonce"].cylindre(c, c + .5 * Z, .042, 16, .038)
    p["bois_fonce"].boule(c + .5 * Z, .038, (1, 1, .35), 16)
    prof = courbe([(-.20, .655), (-.10, .665), (.02, .69), (.10, .74), (.135, .82), (.145, .885)], 8)
    t = np.linspace(0, 1, len(prof))
    r = np.interp(t, [0, .15, .35, .55, .7, .85, 1], [.012, .075, .122, .118, .083, .052, .046])
    corps = np.stack([prof[:, 0], np.zeros(len(prof)), prof[:, 1]], 1) + c
    k = int(len(prof) * .62)
    p["plume"].tube(corps[:k + 1], r[:k + 1], 26, ref=Y)
    p["gorge"].tube(corps[k:], r[k:], 26, ref=Y)
    p["plume"].boule(c + (.155, 0, .905), .053, (1.12, .92, 1), 22)
    p["plume_noire"].cylindre(c + (.20, 0, .900), c + (.252, 0, .884), .013, 10, .004)
    p["blanc"].boule(c + (.205, 0, .912), .011, (1.2, 1.2, .8), 10)
    p["plume"].boite(c + (-.27, 0, .628), (.18, .10, .018), (np.array((.98, 0, .2)), Y, np.array((-.2, 0, .98))))
    p["plume_noire"].boite(c + (-.352, 0, .611), (.035, .105, .020), (np.array((.98, 0, .2)), Y, np.array((-.2, 0, .98))))
    for s in (-1, 1):
        p["orange"].boule(c + (.172, s * .044, .915), .012, cotes=12)
        p["plume_noire"].boule(c + (.174, s * .0505, .915), .0065, cotes=10)
        aile = [(.06, s * .100, .73), (-.04, s * .124, .715), (-.14, s * .100, .69), (-.25, s * .045, .655)]
        q = courbe([np.array(a) + c for a in aile], 8)
        w = np.interp(np.linspace(0, 1, len(q)), [0, .15, .5, .85, 1], [.01, .058, .066, .035, .008])
        p["plume_claire"].tube(q, w, 14, aplat=np.tile((.30, 1.0), (len(q), 1)), ref=Z)
        for x in (-.09, -.14):                                 # les deux barres noires de l'aile
            j = np.argmin(abs(q[:, 0] - c[0] - x))
            p["plume_noire"].tube(q[j:j + 3], w[j:j + 3] * 1.05, 14, aplat=np.tile((.32, 1.0), (3, 1)), ref=Z)
        p["patte"].cylindre(c + (.0, s * .035, .585), c + (.012, s * .024, .512), .007, 8)
        for a in (-.5, 0, .5, pi):
            p["patte"].cylindre(c + (.012, s * .020, .512), c + (.012 + .034 * cos(a), s * .020 + .020 * sin(a), .509), .005, 6, .003)
    return p


def banc():
    p = Piece()
    for k in range(4):
        p["bois_gris"].boite((0, .83 + k * .112, .462), (.036, .10, 1.8), (Z, Y, -X))
    for k in range(3):
        p["bois_gris"].boite((0, 1.215 + k * .012, .60 + k * .125), (.034, .105, 1.8), (Y, Z, X))
    for x in (-.75, .75):
        p["acier_noir"].tube(courbe([(x, .82, .0), (x, .87, .20), (x, .83, .43)], 8), .022, 12)
        p["acier_noir"].tube(courbe([(x, 1.19, .0), (x, 1.14, .20), (x, 1.20, .44), (x, 1.262, .90)], 8), .022, 12)
        p["acier_noir"].poutre((x, .81, .432), (x, 1.21, .432), .04, .022)
        p["acier_noir"].poutre((x, .86, .18), (x, 1.15, .18), .02)
    return p


def chaise(p, c, cap):
    a = Piece()
    a["rotin"].tour([(0, .432), (.185, .432), (.195, .445), (.185, .458), (0, .462)], cotes=32)
    for s in (-1, 1):
        a["acier_noir"].cylindre((.14, s * .14, .435), (.18, s * .17, 0), .010, 10)
        a["acier_noir"].tube(courbe([(-.18, s * .165, 0), (-.145, s * .15, .44), (-.185, s * .145, .70), (-.195, s * .10, .84), (-.198, 0, .875)], 8), .011, 10)
    anneau(a["acier_noir"], (0, 0, .22), .165, .006, 28, Z)
    q = Polygon([(-.125, .0), (.125, .0), (.115, .20), (.07, .27), (-.07, .27), (-.115, .20)])
    n = np.array((.985, 0, .17))
    a["rotin"].plaque(q, .012, (-.158, 0, .565), Y, np.cross(n, Y))
    p.colle(a, np.array([[cos(cap), -sin(cap), 0], [sin(cap), cos(cap), 0], [0, 0, 1]]), c)


def terrasse():
    p = Piece()
    for x0, toile in ((-1., "toile_rouge"), (1.3, "toile_ecrue")):
        c = np.array((x0, 1.4, 0))
        p["marbre"].tour([(0, .715), (.37, .715), (.38, .722), (.38, .738), (.37, .745), (0, .745)], c, 44)
        p["laiton"].tour([(.381, .716), (.385, .716), (.385, .744), (.381, .744)], c, 44)
        p["acier_noir"].tour([(0, .0), (.24, .0), (.24, .018), (.06, .05), (.035, .09), (.035, .69), (.09, .715)], c, 28)
        for dx, dy, cap in ((-.5, -.65, .92), (.5, -.65, pi - .92), (0, .65, -pi / 2)):
            chaise(p, c + (dx, dy, 0), cap)
        p["blanc"].cylindre(c + .745 * Z, c + 2.18 * Z, .021, 16)
        n = 8                                                  # parasol : huit pans, volant
        a = np.arange(n + 1) * 2 * pi / n
        h = c + 2.40 * Z
        b = c + np.stack([1.0 * np.cos(a), 1.0 * np.sin(a), np.full(n + 1, 2.09)], 1)
        for k in range(n):
            m = p[toile if (k % 2 == 0 or toile == "toile_rouge") else "toile_rouge"]
            for u, v, w in ((h, b[k], b[k + 1]), (h - .006 * Z, b[k + 1] - .006 * Z, b[k] - .006 * Z)):
                nn = np.cross(v - u, w - u)
                m.ajoute([u, v, w], [nn / np.linalg.norm(nn)] * 3, [(0, 1), (-.4, 0), (.4, 0)], [0, 1, 2])
            m.quad(b[k] - .13 * Z, b[k + 1] - .13 * Z, b[k + 1], b[k], deux=True)
            p["bois_gris"].poutre(h - .05 * Z, b[k] - .02 * Z, .012)
        p["bois_gris"].boule(h, .025, cotes=12)
        p["blanc"].tour([(0, .746), (.035, .746), (.055, .752), (.055, .755), (0, .752)], c + (.16, -.1, 0), 24)
        p["blanc"].tour([(.018, .752), (.030, .80), (.027, .80), (.016, .757), (0, .757)], c + (.16, -.1, 0), 24)
        p["bois_fonce"].boite(c + (-.15, .08, .805), (.10, .012, .12), (np.array((.8, .6, 0)), np.array((-.6, .8, 0)), Z))
    return p


def velo_cadenas():
    p, y = Piece(), 1.0
    P = lambda x, z, d=0.: np.array((x, y + d, z))
    av, ar, ped = P(.55, .34), P(-.55, .34), P(-.10, .29)
    selle, tub_h, tub_b = P(-.27, .74), P(.35, .76), P(.40, .62)
    for c in (av, ar):
        anneau(p["caoutchouc"], c, .322, .017, 52)
        anneau(p["acier"], c, .300, .009, 52)
        p["acier"].cylindre(c - .035 * Y, c + .035 * Y, .018, 12)
        for k in range(24):
            a = k * pi / 12
            p["acier"].cylindre(c + (.012 * cos(a + .8 * (-1) ** k), .025 * (-1) ** k, .012 * sin(a + .8 * (-1) ** k)), c + (.295 * cos(a), 0, .295 * sin(a)), .0014, 4)
        a = np.linspace(.35, 2.5, 20)
        p["rouge"].tube(c + np.stack([.352 * np.cos(a), 0 * a, .352 * np.sin(a)], 1), .024, 8, aplat=np.tile((1., .25), (20, 1)), ref=Y)
    for a, b, r in ((selle, ped, .015), (selle - .06 * Z, tub_h - .02 * Z, .014), (ped, tub_b, .017), (tub_h, tub_b, .019)):
        p["rouge"].cylindre(a, b, r, 14)
    for s in (-1, 1):
        p["rouge"].cylindre(ped + s * .02 * Y, ar + s * .055 * Y, .009, 10)
        p["rouge"].cylindre(selle - .05 * Z + s * .012 * Y, ar + s * .055 * Y, .007, 10)
        p["rouge"].tube(courbe([tub_b + s * .015 * Y, P(.46, .52, s * .05), av + s * .05 * Y], 8), .010, 10)
        p["caoutchouc"].cylindre(P(.27, .93, s * .15), P(.25, .925, s * .25), .016, 12)
        p["acier"].cylindre(ped + s * .02 * Y, ped + s * .055 * Y, .012, 10)
        q = ped + s * np.array((.12, 0, -.115)) + s * .06 * Y
        p["acier"].cylindre(ped + s * .06 * Y, q, .008, 8)
        p["caoutchouc"].boite(q + s * .045 * Y, (.09, .08, .02))
    p["acier"].tube(courbe([P(.27, .93, -.25), P(.33, .94, -.12), P(.345, .92), P(.33, .94, .12), P(.27, .93, .25)], 8), .011, 12)
    p["acier"].cylindre(tub_h - .02 * Z, P(.345, .92), .012, 12)
    p["acier"].cylindre(selle, P(-.293, .83), .012, 12)
    p["bois_fonce"].tube([P(-.42, .85), P(-.38, .853), P(-.28, .853), P(-.16, .85), P(-.13, .845)], [.03, .075, .055, .022, .012], 18, aplat=np.tile((1., .35), (5, 1)), ref=Z)
    p["acier"].cylindre(ped + .040 * Y, ped + .046 * Y, .088, 32)
    p["acier"].cylindre(ar + .040 * Y, ar + .046 * Y, .036, 20)
    for s in (-1, 1):
        p["acier_noir"].poutre(ped + (0, .043, s * .087), ar + (0, .043, s * .035), .006, .008)
    # cadenas en U jaune : roue arrière et cadre
    p["jaune"].boite(P(-.30, .565, -.08), (.05, .035, .16), (np.array((.8, 0, .6)), Y, np.array((-.6, 0, .8))))
    p["acier_noir"].tube(courbe([P(-.255, .50, -.08), P(-.26, .49, .0), P(-.27, .49, .08), P(-.34, .61, .08), P(-.35, .62, .0), P(-.345, .62, -.08)], 8), .009, 10)
    return p


def panneau_info():
    p = Piece()
    for x in (-.55, .55):
        p["acier_noir"].boite((x, -1.3, .97), (.07, .036, 1.94))
        p["acier_noir"].boite((x, -1.3, .006), (.16, .12, .012))
    p["acier_noir"].boite((0, -1.3, 1.45), (1.5, .045, .95))
    for s in (-1, 1):
        image(p, "plan", (0, -1.3 + s * .025, 1.45), 1.42, .87, s * Y)
        for x in (-.735, .735):
            p["acier"].boite((x, -1.3 + s * .024, 1.45), (.03, .012, .95))
        for z in (.99, 1.91):
            p["acier"].boite((0, -1.3 + s * .024, z), (1.5, .012, .03))
    p["acier_noir"].boite((0, -1.3, 1.95), (1.56, .12, .02))
    return p


def lampadaire():
    p, c = Piece(), (0, 1, 0)
    p["acier_noir"].tour([(0, 0), (.15, 0), (.15, .04), (.125, .07), (.115, .32), (.085, .38), (.092, .41), (.07, .45), (.052, .60), (.042, 3.80), (.06, 3.83),
                          (.045, 3.87), (.11, 3.96), (.13, 3.99), (.10, 4.0), (0, 4.0)], c, 32)
    p["globe"].boule((0, 1, 4.25), .28, cotes=36)
    p["acier_noir"].tour([(.09, 4.52), (.08, 4.545), (.02, 4.56), (.0, 4.60)], c, 24)
    for k in range(8):
        a = k * pi / 4
        p["acier_noir"].poutre((.118 * cos(a), 1 + .118 * sin(a), .08), (.110 * cos(a), 1 + .110 * sin(a), .31), .02, .012)
    return p


def bollard():
    p = Piece()
    for x in (0, 2.6):
        c = (x, -3.8, 0)
        p["acier_noir"].tour([(0, 0), (.24, 0), (.24, .025), (.20, .045), (.165, .10), (.15, .33)], c, 40)
        p["jaune"].tour([(.152, .33), (.152, .39)], c, 40)
        p["acier_noir"].tour([(.15, .39), (.165, .45), (.225, .50), (.24, .54), (.235, .575), (.19, .605), (.09, .62), (0, .622)], c, 40)
        for k in range(6):
            a = k * pi / 3
            p["acier"].cylindre((x + .215 * cos(a), -3.8 + .215 * sin(a), .02), (x + .215 * cos(a), -3.8 + .215 * sin(a), .042), .014, 6)
    return p


def plot_chantier():
    p, c = Piece(), (0, .9, 0)
    p["caoutchouc"].plaque(box(-.25, -.25, .25, .25).buffer(-.05).buffer(.05), .035, (0, .9, .035), X, Y)
    r = lambda z: .185 - (z - .035) * .205
    for m, a, b in (("orange", .035, .30), ("blanc", .30, .42), ("orange", .42, .54), ("blanc", .54, .62), ("orange", .62, .745)):
        p[m].tour([(r(a), a), (r(b), b)], c, 40)
    p["orange"].tour([(r(.745), .745), (.032, .752), (.024, .752), (.024, .70)], c, 40)
    p["caoutchouc"].tour([(.024, .70), (0, .70)], c, 24)
    return p


def chien():
    p, c = Piece(), np.array((0, -1., 0))
    q = courbe([c + k for k in ((-.37, 0, .44), (-.28, 0, .42), (-.08, 0, .41), (.14, 0, .42), (.30, 0, .46), (.42, 0, .56), (.47, 0, .62))], 8)
    r = np.interp(np.linspace(0, 1, len(q)), [0, .05, .15, .4, .62, .82, 1], [.03, .09, .145, .14, .15, .105, .09])
    p["plastique"].tube(q, r, 30, ref=Y)
    p["plastique"].boule(c + (.50, 0, .665), .125, (1.05, .92, .95), 28)
    p["plastique"].tube([c + (.56, 0, .635), c + (.66, 0, .62), c + (.71, 0, .62), c + (.725, 0, .62)], [.075, .060, .048, .02], 22, ref=Y)
    p["plastique_fonce"].boule(c + (.722, 0, .645), .024, (1, 1.3, .9), 16)
    p["rouge"].boite(c + (.70, 0, .572), (.07, .045, .012), (np.array((.8, 0, -.6)), Y, np.array((.6, 0, .8))))
    a = np.linspace(0, 2 * pi, 33)
    p["rouge"].tube(c + (.395, 0, .545) + .118 * (np.outer(np.cos(a), Y) + np.outer(np.sin(a), (-.62, 0, .78))), .014, 10, bouts=False)
    p["jaune"].boule(c + (.50, 0, .455), .022, cotes=14)
    for s in (-1, 1):
        p["blanc"].boule(c + (.595, s * .055, .715), .026, cotes=16)
        p["caoutchouc"].boule(c + (.615, s * .060, .717), .014, cotes=12)
        p["plastique_fonce"].tube(courbe([c + (.47, s * .085, .755), c + (.46, s * .135, .73), c + (.475, s * .150, .64), c + (.485, s * .145, .575)], 8), np.interp(np.linspace(0, 1, 25), [0, .5, .9, 1], [.03, .042, .036, .01]), 16,
                                  aplat=np.tile((1., .35), (25, 1)), ref=X)
        for x in (-.28, .28):
            p["plastique"].tube([c + (x * .94, s * .085, .40), c + (x, s * .10, .20), c + (x, s * .10, .05), c + (x + .01, s * .10, .0)], [.075, .048, .045, .05], 20)
            p["plastique"].boule(c + (x + .03, s * .10, .03), .05, (1.3, 1, .7), 18)
    p["plastique"].tube(courbe([c + (-.36, 0, .47), c + (-.44, 0, .54), c + (-.50, 0, .65), c + (-.47, 0, .74)], 8), np.linspace(.032, .014, 25), 14, ref=Y)
    return p


def caisse_bois():
    p, c = Piece(), np.array((0, 1.2, 0))
    d = .475
    p["caoutchouc"].boite(c + .37 * Z, (.93, .93, .64))
    for k in range(5):
        z = .115 + k * .128
        for n, u in ((X, Y), (-X, -Y), (Y, -X), (-Y, X)):
            p["bois_gris"].boite(c + d * n + z * Z, (.022, .120, .95), (n, Z, np.cross(n, Z)))
    for k in range(7):
        p["bois_gris"].boite(c + (0, (k - 3) * .142, .725), (.024, .136, 1.0), (Z, Y, -X))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p["bois_fonce"].boite(c + (sx * .44, sy * .492, .37), (.09, .018, .68))
            p["bois_fonce"].boite(c + (sx * .492, sy * .45, .37), (.018, .09, .68))
            for z in (.10, .37, .64):
                p["acier"].cylindre(c + (sx * .44, sy * .50, z), c + (sx * .44, sy * .504, z), .008, 8)
        p["bois_fonce"].boite(c + (sx * .33, 0, .03), (.09, .98, .06))
        for s in (-1, 1):
            p["acier_noir"].tube(courbe([c + (sx * .505, -.09, .56), c + (sx * .55, -.06, .54), c + (sx * .55, .06, .54), c + (sx * .505, .09, .56)], 6), .010, 8)
    for s in (-1, 1):
        image(p, "fragile", c + (0, s * .4875, .40), .46, .34, s * Y)
    return p


def tas_de_sable():
    p, n = Piece(), 90
    x, y = np.linspace(-1.15, .80, n), np.linspace(-2.66, -.74, n)
    gx, gy = np.meshgrid(x, y)
    h = np.zeros_like(gx)
    for cx, cy, r, ht in ((0, -1.5, .75, .66), (-.7, -2.2, .45, .34)):
        d = np.hypot(gx - cx, gy - cy) / r * (1 + .05 * np.sin(5 * np.arctan2(gy - cy, gx - cx)))
        h = np.maximum(h, ht * np.clip(1 - d, 0, 1) ** .92 - ht * .10 * np.exp(-(d / .18) ** 2))
    h += (bruit(n, n, 6, .012) + bruit(n, n, 2, .006)) * (h > .01)
    h = np.where(h > .004, h, -.02)
    dy, dx = np.gradient(h, y, x)
    N = np.stack([-dx, -dy, np.ones_like(h)], -1)
    N /= np.linalg.norm(N, axis=2)[..., None]
    I = [(k * n + j, k * n + j + 1, (k + 1) * n + j + 1, k * n + j, (k + 1) * n + j + 1, (k + 1) * n + j) for k in range(n - 1) for j in range(n - 1)
         if h[k:k + 2, j:j + 2].max() > 0]
    p["sable"].ajoute(np.stack([gx, gy, h], -1), N, np.stack([gx, gy], -1), I)
    c = (.9, -1, 0)
    p["rouge"].tour([(0, .005), (.082, .005), (.115, .205), (.122, .205), (.122, .22), (.110, .22), (.080, .02), (0, .02)], c, 32)
    a = np.linspace(0, pi, 20)
    p["blanc"].tube(np.array(c) + np.stack([.118 * np.cos(a), .05 * np.sin(a), .20 + .11 * np.sin(a)], 1), .005, 8)
    p["jaune"].cylindre((-.05, -1.32, .55), (.05, -1.24, .86), .013, 12)            # la pelle plantée
    p["jaune"].boite((.055, -1.236, .875), (.10, .022, .022))
    return p


def horloge_arretee():
    p, c = Piece(), (0, 1.2, 0)
    p["acier_noir"].tour([(0, 0), (.16, 0), (.16, .03), (.10, .07), (.085, .45), (.06, .50), (.05, .60), (.045, 2.55), (.07, 2.58), (.05, 2.62), (0, 2.62)], c, 28)
    t = Maille()
    t.tour([(0, -.075), (.58, -.075), (.62, -.055), (.62, .055), (.58, .075), (0, .075)], cotes=56)
    p["acier_noir"].colle(t, np.stack([Z, X, Y], 1), (0, 1.2, 3.2))
    for s in (-1, 1):
        a = np.linspace(0, 2 * pi, 49)
        u = -s * X
        pts = np.array((0, 1.2 + s * .077, 3.2)) + .56 * (np.outer(np.cos(a), u) + np.outer(np.sin(a), Z))
        uv = np.stack([.5 + .5 * np.cos(a), .5 + .5 * np.sin(a)], 1)
        p["cadran"].ajoute(np.vstack([[(0, 1.2 + s * .077, 3.2)], pts]), [s * Y] * 50, np.vstack([[(.5, .5)], uv]), [(0, k + 1, k + 2) for k in range(48)])
        anneau(p["laiton"], (0, 1.2 + s * .077, 3.2), .575, .014, 56)
    p["acier_noir"].boule((0, 1.2, 3.85), .045, cotes=16)
    return p


def bouche_incendie():
    p, c = Piece(), (0, -1, 0)
    p["rouge"].tour([(0, 0), (.185, 0), (.185, .03), (.15, .045), (.135, .10), (.135, .50), (.16, .52), (.16, .56), (.145, .58), (.14, .66), (.18, .67), (.18, .72),
                     (.15, .76), (.09, .81), (.045, .83), (0, .835)], c, 40)
    p["jaune"].cylindre((0, -1, .83), (0, -1, .872), .032, 5)
    for s in (-1, 1):
        p["rouge"].cylindre((0, -1 + s * .12, .40), (0, -1 + s * .20, .40), .062, 24)
        p["jaune"].cylindre((0, -1 + s * .20, .40), (0, -1 + s * .27, .40), .072, 24)
        p["jaune"].cylindre((0, -1 + s * .27, .40), (0, -1 + s * .30, .40), .026, 5)
        p["blanc"].cylindre((s * .055, -1 + .13, .615), (s * .055, -1 + .150, .615), .030, 20)      # deux regards ronds : le « petit robot timide »
        p["caoutchouc"].cylindre((s * .055, -1 + .150, .615), (s * .055, -1 + .153, .615), .014, 14)
        p["blanc"].tour([(.137, .22), (.137, .27)], c, 40)
    p["rouge"].cylindre((.12, -1, .34), (.185, -1, .34), .078, 24)
    p["jaune"].cylindre((.185, -1, .34), (.215, -1, .34), .085, 24)
    for k in range(8):
        a = k * pi / 4
        p["acier"].cylindre((.165 * cos(a), -1 + .165 * sin(a), .03), (.165 * cos(a), -1 + .165 * sin(a), .045), .010, 6)
    return p


def pelouse():
    p = Piece()
    p["herbe"].boite((0, .9, .006), (3.6, 3.0, .012))
    n = 5200                                                   # brins : un triangle, vu des deux côtés
    x, y = R.uniform(-1.78, 1.78, n), .9 + R.uniform(-1.48, 1.48, n)
    a, h, i = R.uniform(0, 2 * pi, n), R.uniform(.03, .065, n), R.uniform(-.02, .02, (n, 2))
    e = np.stack([np.cos(a), np.sin(a), 0 * a], 1) * .005
    b = np.stack([x, y, np.full(n, .011)], 1)
    P = np.stack([b - e, b + e, b + np.stack([i[:, 0], i[:, 1], h], 1)], 1)
    N = np.tile(np.array((0, 0, 1.)), (3 * n, 1))               # éclairés comme le sol : pas de scintillement
    k = np.arange(3 * n).reshape(-1, 3)
    p["brin"].ajoute(P, N, np.zeros((3 * n, 2)), np.concatenate([k, k[:, ::-1]]))
    p["bois_fonce"].cylindre((1.5, 2.72, 0), (1.5, 2.72, .98), .022, 12)
    p["rouge"].boite((1.5, 2.70, .85), (.40, .018, .30))
    image(p, "interdit", (1.5, 2.690, .85), .39, .29, -Y)
    return p


def conteneur_rouge():
    p, c = Piece(), np.array((0, -2., .7))
    L, l, h = 3.2, 1.3, 1.4
    def ondule(a, u, n, longueur, haut, pas=.16, prof=.028):
        """Tôle nervurée de a, le long de u, creusée vers l'intérieur (−n)."""
        x, pts = 0, []
        while x < longueur - 1e-6:
            for dx, dd in ((0, 0), (.42, 0), (.55, 1), (.87, 1)):
                pts.append((min(x + dx * pas, longueur), dd * prof))
            x += pas
        pts.append((longueur, 0))
        for (s0, d0), (s1, d1) in zip(pts, pts[1:]):
            if s1 - s0 > 1e-6:
                q0, q1 = a + s0 * u - d0 * n, a + s1 * u - d1 * n
                p["tole_rouge"].quad(q0, q1, q1 + haut * Z, q0 + haut * Z, [(s0, 0), (s1, 0), (s1, haut), (s0, haut)])
    e = .06
    ondule(c + (-L / 2 + e, -l / 2 + .012, -h / 2 + e), X, -Y, L - 2 * e, h - 2 * e)
    ondule(c + (L / 2 - e, l / 2 - .012, -h / 2 + e), -X, Y, L - 2 * e, h - 2 * e)
    ondule(c + (-L / 2 + .012, l / 2 - e, -h / 2 + e), -Y, -X, l - 2 * e, h - 2 * e)
    p["tole_rouge"].boite(c + (0, 0, h / 2 - .012), (L - .02, l - .02, .015))
    for sy in (-1, 1):
        for sz in (-1, 1):
            p["tole_rouge"].boite(c + (0, sy * (l / 2 - e / 2), sz * (h / 2 - e / 2)), (L, e, e))
            for sx in (-1, 1):
                p["gris"].boite(c + (sx * (L / 2 - .035), sy * (l / 2 - .03), sz * (h / 2 - .03)), (.09, .072, .072))
        for sx in (-1, 1):
            p["tole_rouge"].boite(c + (sx * (L / 2 - e / 2), sy * (l / 2 - e / 2), 0), (e, e, h))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p["tole_rouge"].boite(c + (sx * (L / 2 - e / 2), 0, sz * (h / 2 - e / 2)), (e, l, e))
    for s in (-1, 1):                                          # deux portes, barres et poignées
        p["tole_rouge"].boite(c + (L / 2 - .02, s * .295, 0), (.025, .575, h - 2 * e))
        for y in (.13, .43):
            p["acier"].cylindre(c + (L / 2 + .012, s * y, -h / 2 + .07), c + (L / 2 + .012, s * y, h / 2 - .07), .013, 12)
            for z in (-.5, 0, .5):
                p["gris"].boite(c + (L / 2 + .008, s * y, z), (.02, .06, .04))
            p["acier"].boite(c + (L / 2 + .025, s * (y + .07), -.12), (.012, .17, .025))
        image(p, "maree", c + (.75 * s, s * (l / 2 - .008), .34), .84, .28, s * Y)
    return p


def tag_mur():
    p = Piece()
    p["beton"].boite((0, 5.55, 1.225), (3.4, .06, 2.45))        # le mur descend jusqu'au sol
    p["beton"].boite((0, 5.55, 2.47), (3.46, .11, .06))
    image(p, "tag", (0, 5.517, 1.35), 3.36, 2.0, -Y)
    image(p, "tag", (0, 5.583, 1.35), 3.36, 2.0, Y)
    return p


def flaque():
    p = Piece()
    a = np.linspace(0, 2 * pi, 72, endpoint=False)
    r = 1 + .13 * np.sin(2 * a + .6) + .10 * np.sin(3 * a + 2) + .06 * np.sin(5 * a) + .03 * np.sin(9 * a + 1)
    for m, k, z in (("mouille", 1.02, .003), ("ciel", .86, .005)):
        p[m].plaque(Polygon(np.stack([k * 1.08 * r * np.cos(a), k * r * np.sin(a)], 1)), .002, (0, 0, z), X, Y)
    return p


TOUS = (table_basse, poster_bizarre, poubelle_tri, pigeon, banc, flaque, terrasse, velo_cadenas, panneau_info, lampadaire, bollard, plot_chantier, chien,
        caisse_bois, tas_de_sable, horloge_arretee, bouche_incendie, pelouse, conteneur_rouge, tag_mur)
NOMS = {f.__name__ for f in TOUS}                              # les autres (rails) gardent leurs formes de `chantiers`


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    mats, total = objets(), 0
    for f in TOUS:
        n = ecrit_piece(SORTIE / f"{f.__name__}.glb", f(), mats)
        total += n
        print(f"{f.__name__:16s} {n:6d} triangles {(SORTIE / (f.__name__ + '.glb')).stat().st_size / 1024:6.0f} Ko")
    print(total, "triangles")


if __name__ == "__main__":
    main()
