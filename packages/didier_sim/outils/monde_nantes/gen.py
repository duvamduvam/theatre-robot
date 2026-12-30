#!/usr/bin/env python3
"""Générateur du monde « nantes » : le parcours Nefs -> Titan grise à l'ÉCHELLE 1.

    python3 gen.py <dossier des sources>     (rempli par telecharge.py)
    python3 gen.py <dossier des sources> --geometrie     (sans repeindre le sol : plus rapide)

Écrit worlds/nantes.sdf et models/nantes/ (maillages GLB, textures JPG/PNG).
Repère du monde : x = est, y = nord (Lambert 93), z = 0 au niveau du quai, origine = départ.
Sources : IGN BD ORTHO, BD TOPO, LiDAR HD (Licence Ouverte Etalab 2.0) ; OpenStreetMap
(ODbL) ; ambientCG (CC0). Photos au sol Panoramax : consultées, jamais recopiées.
"""
import json
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from math import atan2, atanh, cos, exp, hypot, pi, radians, sin
from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
import yaml
from PIL import Image
from scipy import ndimage as nd
from shapely import contains_xy, get_parts, line_merge
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import objets
import textures as tx
from maillage import Maille, ecrit_glb

Image.MAX_IMAGE_PIXELS = None
SRC = Path(sys.argv[1]).expanduser()
PKG = Path(__file__).resolve().parents[2]
SORTIE = PKG / "models" / "nantes"
for _d in ("meshes", "textures"):
    (SORTIE / _d).mkdir(parents=True, exist_ok=True)
O = np.array([354627.0, 6688425.0])              # origine du monde, Lambert 93
X0, Y0, X1, Y1 = 353600, 6687500, 355100, 6688700  # emprise des dalles IGN téléchargées
EAU = -4.8                                       # m sous le quai (LiDAR HD : 2,1 contre 6,9)
R = np.random.default_rng(7)

# Tracé (Lambert 93) : esplanade, Mail des Chantiers (OSM), quai des Antilles (OSM), pointe ouest.
TRACE = [(354627, 6688425), (354636, 6688400), (354628, 6688362), (354609, 6688332), (354544, 6688318),
         (354470, 6688301), (354365, 6688277), (354302, 6688263), (354238, 6688249), (354176, 6688235),
         (354140, 6688222), (354058, 6688077), (354022, 6688011), (353899, 6687783), (353893, 6687752),
         (353908, 6687716)]


def l93(lat, lon):
    n, c, e = .7256077650532670, 11754255.426096, .0818191910428158
    s = sin(radians(lat))
    r, g = c * exp(-n * (atanh(s) - e * atanh(e * s))), n * radians(lon - 3)
    return 700000 + r * sin(g), 12655612.049876 - r * cos(g)


loc = lambda p: (p[0] - O[0], p[1] - O[1])
trace = LineString([loc(p) for p in TRACE])
emprise = box(X0 - O[0], Y0 - O[1], X1 - O[0], Y1 - O[1])
mailles, matieres, visuels, collisions, bancs = {}, {}, [], [], []
M = lambda nom: mailles.setdefault(nom, Maille())
Z = np.array((0, 0, 1.))


def polys(g):
    return [] if g.is_empty else [g] if isinstance(g, Polygon) else [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


def lit_geojson(nom):
    out = []
    for f in json.loads((SRC / f"{nom}.json").read_text(encoding="utf8", errors="replace"))["features"]:
        for ch in f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else []:
            p = Polygon([loc(c) for c in ch[0]], [[loc(c) for c in t] for t in ch[1:]])
            out.append((p if p.is_valid else p.buffer(0), f["properties"]))
    return out


# ---- OpenStreetMap ------------------------------------------------------------------------
osm = ET.parse(SRC / "osm.xml").getroot()
NOEUDS, POINTS, VOIES = {}, [], []
for n in osm.iter("node"):
    NOEUDS[n.get("id")] = loc(l93(float(n.get("lat")), float(n.get("lon"))))
    t = {x.get("k"): x.get("v") for x in n.findall("tag")}
    if t:
        POINTS.append((NOEUDS[n.get("id")], t))
for w in osm.iter("way"):
    VOIES.append(([NOEUDS[x.get("ref")] for x in w.findall("nd")], {x.get("k"): x.get("v") for x in w.findall("tag")}))


def voie(nom):
    return next(Polygon(p) for p, t in VOIES if t.get("name") == nom and p[0] == p[-1] and len(p) > 3)


# ---- rasters ------------------------------------------------------------------------------
ortho = np.asarray(Image.open(SRC / "sol.png").convert("RGB"))
mnh = np.load(SRC / "mnh.npy")


def px(x, y, pas):
    return (np.asarray(x) + O[0] - X0) / pas, (Y1 - O[1] - np.asarray(y)) / pas


def haut(x, y, q=None):
    i, j = px(x, y, .5)
    return mnh[np.clip(np.int32(j), 0, mnh.shape[0] - 1), np.clip(np.int32(i), 0, mnh.shape[1] - 1)]


# ---- eau, terre, dalles de sol ------------------------------------------------------------
eau = unary_union([p for p, _ in lit_geojson("surface_hydrographique")]).intersection(emprise)
terre = emprise.difference(eau)
# Le tracé reste à terre même si le trait de rive de l'IGN mord dessus.
terre = terre.union(trace.buffer(4))
rive = unary_union([p.exterior for p in polys(terre)]).difference(emprise.exterior.buffer(1))


def triangule(poly):
    an = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
    v = np.vstack([a[:, :2] for a in an]).astype("f8")
    return v, earcut.triangulate_float64(v, np.cumsum([len(a) for a in an]).astype("u4")).reshape(-1, 3)


def aire2(a):
    """Double aire signée de triangles (n, 3, 2) : négative = sens horaire, à retourner."""
    u, w = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
    return u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]


def dalle(i, j):
    x, y = X0 + 300 * i - O[0], Y0 + 300 * j - O[1]
    return box(x, y, x + 300, y + 300), x, y


def pose_ortho(poly, z):
    """Pose un polygone horizontal habillé de la photo aérienne, découpé par dalle de 300 m."""
    for i in range(5):
        for j in range(4):
            b, x, y = dalle(i, j)
            for p in polys(poly.intersection(b)):
                if p.area < .05:
                    continue
                v, f = triangule(p)
                a = v[f]
                f = np.where((aire2(a) < 0)[:, None], f[:, ::-1], f)
                M(f"sol_{i}_{j}").ajoute(np.c_[v, np.full(len(v), z)], [Z] * len(v), (v - (x, y)) / 300, f)


couloir = trace.buffer(13, cap_style=2, join_style=2).intersection(terre)
nefs_p = voie("Nefs Dubigeon")
halle = nefs_p.buffer(1).difference(couloir)         # sous les Nefs, la photo aérienne montre le TOIT
pose_ortho(terre.difference(couloir).difference(halle), 0)
for p in polys(halle):
    v, f = triangule(p)
    f = np.where((aire2(v[f]) < 0)[:, None], f[:, ::-1], f)
    M("sol_halle").ajoute(np.c_[v, np.zeros(len(v))], [Z] * len(v), v, f)
matieres["sol_halle"] = dict(tex="beton.jpg", norm="beton_n.jpg", rug=.45, uv=1 / 4, teinte=(.78, .72, .64))
for i in range(5):
    for j in range(4):
        Image.open(SRC / f"t_{i}_{j}.jpg").save(SORTIE / f"textures/sol_{i}_{j}.jpg", quality=84)
        matieres[f"sol_{i}_{j}"] = dict(tex=f"sol_{i}_{j}.jpg", rug=.95)

# Couloir de marche : photo aérienne (teinte) × matière photographiée (grain), à 2,5 cm/pixel.
matiere = lambda n, c="Color": np.asarray(Image.open(SRC / f"tex/{n}/{n}_1K-JPG_{c}.jpg").convert("RGB"), float)
flou = np.stack([nd.gaussian_filter(ortho[..., c].astype("f4"), 3.5) for c in range(3)], -1)
GRAINS = {"beton": (matiere("Concrete034"), 3.0), "pave": (tx.paves(), 2.4),
          "gravier": (matiere("Gravel023"), 1.8)}
mail = LineString([loc(p) for p in TRACE[3:11]])
quai = LineString([loc(p) for p in TRACE[10:]])
PAS = .025
LONG = 40.0


def dist_ligne(x, y, ligne):
    """Distance signée (gauche > 0) à une polyligne et abscisse, vectorisées."""
    c = np.asarray(ligne.coords)
    best, sg, ab, s0 = np.full(x.shape, 1e9), np.zeros(x.shape), np.zeros(x.shape), 0
    for a, b in zip(c, c[1:]):
        d = b - a
        L = hypot(*d)
        d = d / L
        t = np.clip((x - a[0]) * d[0] + (y - a[1]) * d[1], 0, L)
        ex, ey = x - a[0] - t * d[0], y - a[1] - t * d[1]
        q = np.hypot(ex, ey)
        m = q < best
        best = np.where(m, q, best)
        sg = np.where(m, np.sign(d[0] * ey - d[1] * ex), sg)
        ab = np.where(m, s0 + t, ab)
        s0 += L
    return best * sg, ab


def grain(nom, x, y):
    a, taille = GRAINS[nom]
    h, l = a.shape[:2]
    g = a[np.int32(-y / taille * l) % h, np.int32(x / taille * l) % l]
    return g / a.mean((0, 1))


def peint_case(nom, a, b):
    """Image d'une case de 40 m du couloir."""
    m = int(LONG / PAS)
    X, Y = np.meshgrid(a + (np.arange(m) + .5) * PAS, b + LONG - (np.arange(m) + .5) * PAS)
    fi, fj = px(X, Y, .2)
    base = np.stack([nd.map_coordinates(flou[..., c], [fj - .5, fi - .5], order=1, mode="nearest") for c in range(3)], -1)
    dm, sm = dist_ligne(X, Y, mail)
    dq, sq = dist_ligne(X, Y, quai)
    surMail, surQuai = (np.abs(dm) < 13) & (X > quai.coords[0][0]) & (X < mail.coords[0][0]), X <= quai.coords[0][0]
    bande = surMail & (np.abs(dm) < 2.1)                        # la bande claire du Mail
    piste = surQuai & (np.abs(dq) < 1.6)                        # la bande lisse du quai
    g = grain("beton", X, Y)
    g = np.where((surMail & ~bande)[..., None], grain("gravier", X, Y) * .5 + .5, g)
    g = np.where((surQuai & ~piste)[..., None], grain("pave", dq, sq), g)
    for ou, k, teinte in ((bande, .45, (168, 163, 150)), (piste, .5, (138, 132, 124)), (surQuai & ~piste, .6, (150, 141, 128))):
        base = np.where(ou[..., None], base * k + np.array(teinte) * (1 - k), base)
    halle_ = contains_xy(nefs_p, X, Y)
    base = np.where(halle_[..., None], np.array((150, 140, 126)), base)
    c = base * (.25 + .75 * g)
    joint = bande & ((np.mod(sm, 5) < .03) | (np.abs(np.abs(dm) - 2.08) < .025))
    rail = surQuai & (np.abs(np.abs(dq - 3.4) - .72) < .035)     # rails noyés du quai
    c = np.where(joint[..., None], c * .55, c)
    c = np.where(rail[..., None], np.array((92, 74, 62)), c)
    Image.fromarray(c.clip(0, 255).astype("u1")).save(SORTIE / f"textures/{nom}.jpg", quality=72)


cases = []
xs0, ys0, xs1, ys1 = couloir.bounds
for a in np.arange(np.floor(xs0 / LONG) * LONG, xs1, LONG):
    for b in np.arange(np.floor(ys0 / LONG) * LONG, ys1, LONG):
        morceau = couloir.intersection(box(a, b, a + LONG, b + LONG))
        if morceau.area < 1:
            continue
        nom = f"couloir_{len(cases):02d}"
        cases.append((nom, a, b))
        for p in polys(morceau):
            v, f = triangule(p)
            q = v[f]
            f = np.where((aire2(q) < 0)[:, None], f[:, ::-1], f)
            M(nom).ajoute(np.c_[v, np.zeros(len(v))], [Z] * len(v), (v - (a, b)) / LONG, f)
        matieres[nom] = dict(tex=f"{nom}.jpg", rug=.88)
n_cases = len(cases)
if "--geometrie" not in sys.argv:                 # le sol peint est l'étape lente : gardé tel quel si on ne touche qu'aux objets
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda q: peint_case(*q), cases))

# Quai : mur de rive, couronnement de pierre, garde-corps rouillé le long du parcours.
for p in polys(terre):
    for an in [p.exterior, *p.interiors]:
        c = np.asarray(an.coords)
        if an is p.exterior and not an.is_ccw or an is not p.exterior and an.is_ccw:
            c = c[::-1]
        for a, b in zip(c, c[1:]):
            if emprise.exterior.distance(Point((a + b) / 2)) < .5:
                continue
            M("beton").quad((*a, EAU - 1), (*b, EAU - 1), (*b, 0), (*a, 0))
            if trace.distance(Point((a + b) / 2)) < 45:
                M("pierre").poutre((*a, .06), (*b, .06), .5, .14)
for g in getattr(rive.intersection(quai.buffer(24)), "geoms", [rive.intersection(quai.buffer(24))]):
    g = g if g.length else None
    if g is None:
        continue
    g = g.simplify(.4)
    for s in np.arange(0, g.length - 1, 2.0):
        a, b = (np.array((*g.interpolate(min(t, g.length)).coords[0], 0)) for t in (s, s + 2))
        M("rouille").poutre(a, a + Z * 1.08, .07)
        for h in (.38, .72, 1.05):
            M("rouille").poutre(a + Z * h, b + Z * h, .05, .06 if h < 1 else .09)
matieres["beton"] = dict(tex="beton.jpg", norm="beton_n.jpg", rug=.9, uv=1 / 3)
matieres["pierre"] = dict(tex="beton.jpg", rug=.85, uv=.4, teinte=(.82, .8, .76))
matieres["rouille"] = dict(tex="rouille.jpg", rug=.8, uv=1.0)

# Loire
AU_LOIN = 1100                                   # m de décor simplifié autour des dalles IGN
large = box(*emprise.buffer(AU_LOIN, join_style=2).bounds)
e = large.bounds
m = M("eau")
for i in range(12):
    for j in range(12):
        d, h = (e[2] - e[0]) / 12, (e[3] - e[1]) / 12
        x, y = e[0] + i * d, e[1] + j * h
        m.quad((x, y, EAU), (x + d, y, EAU), (x + d, y + h, EAU), (x, y + h, EAU),
               [(x, y), (x + d, y), (x + d, y + h), (x, y + h)])
matieres["eau"] = dict(couleur=(.20, .19, .13), spec=1, norm="vagues.png", rug=.1, env=True, uv=1 / 24)

# Au loin, hors des dalles : le vrai tracé du fleuve, des arbres sur les rives, des toits derrière.
RL = np.random.default_rng(44)
dehors = large.difference(emprise.buffer(-1)).difference(unary_union([p for p, _ in lit_geojson("surface_hydrographique")]))
matieres["loin_sol"] = dict(couleur=(.20, .22, .15), rug=1)
matieres["loin_arbres"] = dict(couleur=(.17, .22, .14), rug=1)
matieres["loin_toits"] = dict(couleur=(.52, .51, .49), rug=1)
for p in polys(dehors):
    v, f = triangule(p)
    f = np.where((aire2(v[f]) < 0)[:, None], f[:, ::-1], f)
    M("loin_sol").ajoute(np.c_[v, np.full(len(v), -.4)], [Z] * len(v), v, f)
    for an in (p.exterior, *p.interiors):
        dense = np.interp(np.arange(0, an.length, 6.0) % 1400, np.linspace(0, 1400, 15), [*(d_ := RL.uniform(.2, 1, 14)), d_[0]])
        for q, de in zip(np.arange(0, an.length, 6.0), dense):  # des bosquets, pas une haie régulière
            c = np.array(an.interpolate(q).coords[0]) + RL.uniform(-7, 7, 2)
            if RL.random() < de and emprise.distance(Point(c)) > 8 and dehors.contains(Point(c)):
                h = RL.uniform(2.5, 6.0) * (.6 + .5 * de)
                M("loin_arbres").boule((*c, h * .55), h, (RL.uniform(.9, 1.5), RL.uniform(.9, 1.5), RL.uniform(.8, 1.3)), 6)
for _ in range(900):
    c = np.array((RL.uniform(e[0], e[2]), RL.uniform(e[1], e[3])))
    if dehors.contains(Point(c).buffer(26)):
        q, h = RL.uniform(0, pi), RL.choice((5, 7, 10, 14, 20), p=(.4, .3, .2, .08, .02))
        u = np.array((cos(q), sin(q), 0))
        M("loin_toits").boite((*c, h / 2 - .5), (RL.uniform(12, 40), RL.uniform(9, 14), h), (u, np.cross(Z, u), Z))

# ---- bâtiments ------------------------------------------------------------------------------
mht_p, carr_p, hab_p = (voie(n) for n in ("Maison des Hommes et des Techniques",
                                                  "Carrousel des Mondes Marins", "Hangar à Bananes"))
STYLES = [("fac_blanc", (222, 220, 214), (66, 70, 74), "decale"), ("fac_gris", (142, 145, 147), (44, 47, 50), "balcon"),
          ("fac_sable", (196, 178, 150), (90, 82, 72), "baie"), ("fac_brun", (112, 82, 66), (38, 38, 40), "balcon"),
          ("fac_clair", (206, 208, 208), (58, 62, 66), "bandeau")]
for n, mur, cadre, st in STYLES:
    c, r = tx.facade(mur, cadre, st)
    c.save(SORTIE / f"textures/{n}.jpg", quality=86)
    r.save(SORTIE / f"textures/{n}_r.jpg", quality=80)
    matieres[n] = dict(tex=f"{n}.jpg", rtex=f"{n}_r.jpg", uv=1 / 12)
tx.rdc().save(SORTIE / "textures/rdc.jpg", quality=86)
matieres["rdc"] = dict(tex="rdc.jpg", rug=.35)
for n, c in (("tole_bleue", (74, 104, 128)), ("tole_grise", (150, 154, 156)), ("tole_rouge", (128, 58, 46))):
    tx.tole(c).save(SORTIE / f"textures/{n}.jpg", quality=84)
    matieres[n] = dict(tex=f"{n}.jpg", rug=.55, uv=.25)
tx.hangar_bananes().save(SORTIE / "textures/hab.jpg", quality=88)
matieres["hab"] = dict(tex="hab.jpg", rug=.5)
tx.ateliers().save(SORTIE / "textures/ateliers.jpg", quality=88)
matieres["ateliers"] = dict(tex="ateliers.jpg", rug=.75)


def murs(poly, h, mat, uv, z0=0.0):
    for an in [poly.exterior, *poly.interiors]:
        c = np.asarray(an.coords)[:, :2]
        if (an is poly.exterior) != an.is_ccw:
            c = c[::-1]
        s = 0
        for a, b in zip(c, c[1:]):
            L = hypot(*(b - a))
            if L > .05:
                M(mat).quad((*a, z0), (*b, z0), (*b, h), (*a, h), uv(s, s + L, z0, h))
            s += L


def boite_collision(poly, h):
    r = poly.minimum_rotated_rectangle
    if not isinstance(r, Polygon):
        return
    c = np.asarray(r.exterior.coords)
    d1, d2 = c[1] - c[0], c[2] - c[1]
    collisions.append((r.centroid.x, r.centroid.y, h / 2, atan2(d1[1], d1[0]), hypot(*d1), hypot(*d2), h))


n_bat, ecrans = 0, [mht_p]
for p, t in lit_geojson("batiment"):
    if not emprise.contains(p) or p.area < 12:
        continue
    if any(p.intersection(q).area > .35 * p.area for q in (nefs_p, mht_p, carr_p)) or p.distance(trace) < 1.5:
        continue
    h = t.get("hauteur") or max(3.0, float(np.median(haut(*np.asarray(p.exterior.coords)[:, :2].T))) or 3)
    n_bat += 1
    ecrans.append(p)
    hab = p.intersection(hab_p).area > .5 * p.area
    if hab:
        murs(p, h, "hab", lambda a, b, u, v: [(a / 48, 0), (b / 48, 0), (b / 48, 1), (a / 48, 1)])
    elif t.get("nature") == "Industriel, agricole ou commercial" or h < 5.5:
        murs(p, h, ("tole_bleue", "tole_grise", "tole_rouge", "tole_grise")[n_bat % 4], lambda a, b, u, v: [(a, u), (b, u), (b, v), (a, v)])
    else:
        murs(p, 4.0, "rdc", lambda a, b, u, v: [(a / 12, 0), (b / 12, 0), (b / 12, 1), (a / 12, 1)])
        murs(p, h, STYLES[int(R.integers(5))][0], lambda a, b, u, v: [(a, u), (b, u), (b, v), (a, v)], 4.0)
    pose_ortho(p, h)
    if p.distance(trace) < 60:
        boite_collision(p, h)


def repere(poly):
    """Centre, axe long, axe court (unitaires), longueurs du rectangle englobant."""
    c = np.asarray(poly.minimum_rotated_rectangle.exterior.coords)
    d1, d2 = c[1] - c[0], c[2] - c[1]
    if hypot(*d1) < hypot(*d2):
        d1, d2 = d2, d1
    L, l = hypot(*d1), hypot(*d2)
    return np.asarray(poly.minimum_rotated_rectangle.centroid.coords[0]), d1 / L, d2 / l, L, l


# « Ateliers et Chantiers de Nantes » : long bâtiment à toit d'ardoise en croupe.
c, u, v, L, l = repere(mht_p)
P = lambda a, b, z: (*(c + u * a + v * b), z)
if u[0] * v[1] - u[1] * v[0] < 0:
    v = -v
H, F = 12.5, 17.5
cs = [(-L / 2, -l / 2), (L / 2, -l / 2), (L / 2, l / 2), (-L / 2, l / 2)]
for (a, b), (a2, b2) in zip(cs, cs[1:] + cs[:1]):
    w = hypot(a2 - a, b2 - b)
    M("ateliers").quad(P(a, b, 0), P(a2, b2, 0), P(a2, b2, H), P(a, b, H), [(0, 0), (w / 24, 0), (w / 24, 1), (0, 1)])
q, r1, r2 = [P(a * 1.012, b * 1.05, H) for a, b in cs], P(-L / 2 + 7, 0, F), P(L / 2 - 7, 0, F)
M("ardoise").quad(q[0], q[1], r2, r1)
M("ardoise").quad(q[2], q[3], r1, r2)
M("ardoise").quad(q[1], q[2], r2, r2)
M("ardoise").quad(q[3], q[0], r1, r1)
matieres["ardoise"] = dict(couleur=(.17, .19, .23), rug=.6)
boite_collision(mht_p, H)

# Les Nefs : trois nefs d'acier riveté, toits translucides, côtés ouverts.
c, u, v, L, l = repere(nefs_p)
if u[1] > 0:
    u = -u                                       # u : du nord vers le sud
v = np.array((-u[1], u[0]))
P = lambda a, b, z: np.array((*(c + u * a + v * b), z))
nef, HE, HF = l / 3, 12.5, 17.0
for k in range(4):
    b = -l / 2 + k * nef
    for a in np.arange(-L / 2 + .5, L / 2, 8.6):
        if trace.distance(Point(P(a, b, 0)[:2])) < 2.6:
            continue
        for s in (-.38, .38):                    # poteau en treillis
            M("acier_brun").poutre(P(a + s, b, 0), P(a + s, b, HE), .16, .3)
        for z in np.arange(.5, HE - 1, 1.3):
            M("acier_brun").poutre(P(a - .38, b, z), P(a + .38, b, z + 1.3), .07)
        M("beton").boite(P(a, b, .2), (1.3, .9, .4), ((*u, 0), (*v, 0), Z))
        collisions.append((*P(a, b, 0)[:2], 1.5, atan2(u[1], u[0]), 1.3, .9, 3.0))
    for z in (HE, HE - 1.1, 7.2):
        M("acier_brun").poutre(P(-L / 2, b, z), P(L / 2, b, z), .22, .32)
    for a in np.arange(-L / 2, L / 2 - 1, 2.15):
        M("acier_brun").poutre(P(a, b, HE - 1.1), P(a + 1.07, b, HE), .09)
        M("acier_brun").poutre(P(a + 1.07, b, HE), P(a + 2.15, b, HE - 1.1), .09)
for k in range(3):
    b0, b1 = -l / 2 + k * nef, -l / 2 + (k + 1) * nef
    bm = (b0 + b1) / 2
    for a in np.arange(-L / 2 + .5, L / 2, 8.6):  # fermes
        for x, y in ((b0, bm), (b1, bm)):
            M("acier_brun").poutre(P(a, x, HE), P(a, y, HF), .16, .24)
        M("acier_brun").poutre(P(a, b0, HE), P(a, b1, HE), .14, .2)
        for f in (.25, .5, .75):
            M("acier_brun").poutre(P(a, b0 + nef * f, HE), P(a, b0 + nef * f, HE + (HF - HE) * (1 - abs(2 * f - 1))), .09)
    for f in np.linspace(0, 1, 6)[:-1]:           # pannes
        for x in (b0, b1):
            z = HE + (HF - HE) * f + .15
            M("acier_brun").poutre(P(-L / 2, x + (bm - x) * f, z), P(L / 2, x + (bm - x) * f, z), .1)
    for a in np.arange(-L / 2, L / 2 - 1, 4.3):   # verrière, un panneau clair sur deux opaque
        a2 = min(a + 4.25, L / 2)
        nom = "verriere" if int(a // 4.3) % 3 else "tole_grise"
        M(nom).quad(P(a, b0, HE + .3), P(a2, b0, HE + .3), P(a2, bm, HF + .3), P(a, bm, HF + .3), deux=True)
        M(nom).quad(P(a, bm, HF + .3), P(a2, bm, HF + .3), P(a2, b1, HE + .3), P(a, b1, HE + .3), deux=True)
matieres["acier_brun"] = dict(tex="rouille.jpg", rug=.7, uv=.5, teinte=(.42, .36, .33))
matieres["verriere"] = dict(couleur=(.86, .9, .92), rug=.25, transp=.45)
# Galerie des Machines : boîte vitrée sous la nef est.
g0, g1 = P(-L / 2 + 30, l / 2 - nef + 1, 0), P(L / 2 - 30, l / 2 - 1, 0)
cc = (g0 + g1) / 2 + Z * 3.2
M("galerie").boite(cc, (L - 60, nef - 2, 6.4), ((*u, 0), (*v, 0), Z))
matieres["galerie"] = dict(tex="fac_clair.jpg", rtex="fac_clair_r.jpg", uv=1 / 12)
collisions.append((*cc, atan2(u[1], u[0]), L - 60, nef - 2, 6.4))

# ---- Grand Éléphant ---------------------------------------------------------------------------
elephant = np.array(loc((354594, 6688398)))
cap_e = radians(20)
eu, ev = np.array((cos(cap_e), sin(cap_e))), np.array((-sin(cap_e), cos(cap_e)))
E = lambda a, b, z: np.array((*(elephant + eu * a + ev * b), z))
bois, cuir, os_, or_ = M("bois"), M("cuir"), M("ivoire"), M("dorure")
t = np.linspace(-1, 1, 19)                        # corps : fuselage de bois
bois.tube([E(5.0 * s, 0, 6.6 + .5 * (1 - s * s) - .25 * s) for s in t], 2.75 * (1 - np.abs(t) ** 3.2) ** .5 + .05, 28,
          aplat=[(1.0, 1.08)] * 19)
for a in np.linspace(-3.6, 3.6, 7):               # cerclages de fer
    rr = 2.78 * (1 - abs(a / 5) ** 3.2) ** .5
    an = np.linspace(0, 2 * pi, 29)
    M("fer").tube([E(a, rr * cos(q), 6.6 + .5 * (1 - (a / 5) ** 2) - .05 * a + 1.08 * rr * sin(q)) for q in an], .07, 6, False)
t = np.linspace(-1, 1, 13)                        # tête
bois.tube([E(6.6 + 1.75 * s, 0, 8.0 + .35 * s * -1) for s in t], 1.75 * (1 - np.abs(t) ** 2.6) ** .5 + .05, 24, aplat=[(.95, 1.2)] * 13)
cuir.tube([E(4.5, 0, 7.3), E(5.3, 0, 7.7), E(6.0, 0, 7.9)], [1.7, 1.6, 1.5], 20)
s = np.linspace(0, 1, 26)                         # trompe annelée
ax = [E(8.0 + 1.5 * sin(q * 2.0) + .9 * max(0, q - .7) * 2.4, .5 * sin(q * 4), 7.7 - 6.0 * q + 2.6 * max(0, q - .72) ** 1.3) for q in s]
cuir.tube(ax, np.interp(s, [0, 1], [.78, .24]) * (1 + .09 * (np.arange(26) % 2)), 16)
for sg in (-1, 1):
    q = np.linspace(0, 1, 12)                     # défenses, yeux, oreilles
    os_.tube([E(7.6 + 2.6 * k, sg * (1.0 + .35 * sin(k * 3)), 7.0 - 1.5 * sin(k * 2.4) + .5 * k) for k in q], np.linspace(.2, .04, 12), 10)
    M("fer").tube([E(7.45, sg * 1.38, 8.55), E(7.5, sg * 1.62, 8.6)], [.24, .2], 14)
    an = np.linspace(0, 2 * pi, 25)[:-1]
    pts = [(1.35 * cos(k) * (1 + .12 * cos(3 * k)), 1.75 * sin(k) * (1 + .1 * sin(2 * k + 1))) for k in an]
    cen = E(5.5, sg * 2.45, 7.9)
    for (x0, z0), (x1, z1) in zip(pts, pts[1:] + pts[:1]):
        f = lambda x, z: cen + np.array((*(eu * x * .8 + ev * sg * (-.35 * x + .25)), z))
        cuir.quad(cen, f(x0, z0), f(x1, z1), cen, [(0, 0), (x0, z0), (x1, z1), (0, 0)], deux=True)
    for a0, dep in ((3.3, .55 * sg), (-3.2, -.5 * sg)):   # pattes articulées
        hanche, genou, chev = E(a0, sg * 1.75, 6.0), E(a0 + .35 + dep, sg * 1.9, 3.4), E(a0 + dep * 1.4, sg * 1.9, 1.25)
        bois.tube([hanche, (hanche + genou) / 2, genou], [1.25, 1.0, .78], 18)
        M("fer").tube([genou - (*(ev * .95), 0), genou + (*(ev * .95), 0)], .42, 16)
        bois.tube([genou, (genou + chev) / 2, chev], [.74, .7, .6], 18)
        M("fer").tube([chev - (*(ev * .7), 0), chev + (*(ev * .7), 0)], .3, 14)
        pied = E(a0 + dep * 1.4 + .15, sg * 1.9, 0)
        cuir.tube([pied + Z * .02, pied + Z * .45, pied + Z * 1.1], [.98, .92, .6], 20)
        collisions.append((pied[0], pied[1], 1, cap_e, 1.9, 1.9, 2))
    # balcon latéral
    bb = E(0, sg * 3.0, 6.7)
    axes = ((*eu, 0), (*ev, 0), Z)
    or_.boite(bb, (6.4, 1.3, .28), axes)
    bois.boite(bb - Z * .35, (5.6, .9, .45), axes)
    for a in np.arange(-3.1, 3.2, .42):
        or_.poutre(bb + (*(eu * a + ev * sg * .6), .1), bb + (*(eu * a + ev * sg * .6), 1.1), .05)
    or_.poutre(bb + (*(eu * -3.2 + ev * sg * .6), 1.1), bb + (*(eu * 3.2 + ev * sg * .6), 1.1), .1)
bois.boite(E(-.3, 0, 9.9), (6.2, 3.6, .35), axes)                     # pagode du dos
for a in np.linspace(-3.2, 2.6, 5):
    for sg in (-1, 1):
        or_.poutre(E(a, sg * 1.65, 10), E(a, sg * 1.65, 11.9), .13)
        if a < 2.6:
            or_.poutre(E(a, sg * 1.7, 10.9), E(a + 1.45, sg * 1.7, 10.9), .08)
for k, (la, lo, z) in enumerate(((7.2, 4.6, 11.9), (4.4, 2.8, 12.7))):
    q = [E(-.3 + a * la / 2, b * lo / 2, z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    w = [E(-.3 + a * la * .3, b * lo * .26, z + .75) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        M("toile_rouge").quad(q[i], q[(i + 1) % 4], w[(i + 1) % 4], w[i], deux=True)
        or_.poutre(q[i], q[(i + 1) % 4], .12)
or_.tour([(.3, 13.4), (.45, 13.7), (.1, 14.0), (.04, 14.7)], (*E(-.3, 0, 0)[:2], 0), 14)
ch = E(-8.6, 0, 0)                                                    # châssis porteur arrière
M("fer").boite(ch + Z * 1.75, (5.6, 2.3, 1.5), axes)
for z in (3.0, 3.6):
    M("fer").poutre(ch + (*(eu * 1), z), E(-3.0, 0, 5.2 + z - 3), .28)
for i in range(6):
    M("fer").poutre(ch + (*(eu * (1 + i * .75)), 3.0 + i * .36), ch + (*(eu * (1.5 + i * .75)), 3.9 + i * .3), .1)
for a in (-1.8, 1.6):
    for sg in (-1, 1):
        r0 = ch + (*(eu * a + ev * sg * 1.05), .8)
        M("pneu").tube([r0, r0 + (*(ev * sg * .55), 0)], .8, 24)
collisions.append((*ch[:2], 1.25, cap_e, 5.8, 3.2, 2.5))
matieres.update(bois=dict(tex="planches.jpg", norm="planches_n.jpg", rug=.6, uv=.45, teinte=(.80, .66, .55)),
                cuir=dict(couleur=(.30, .24, .20), rug=.75), ivoire=dict(couleur=(.86, .80, .66), rug=.4),
                dorure=dict(couleur=(.62, .42, .16), rug=.45, metal=.35), fer=dict(couleur=(.07, .07, .08), rug=.5, metal=.4),
                toile_rouge=dict(couleur=(.52, .08, .06), rug=.8), pneu=dict(couleur=(.03, .03, .03), rug=.9))

# ---- Carrousel des Mondes Marins ------------------------------------------------------------
cx = np.asarray(carr_p.centroid.coords[0])
C = lambda r, a, z: np.array((cx[0] + r * cos(a), cx[1] + r * sin(a), z))
N = 24
for k in range(N):                                # résille de béton
    a0, a1 = 2 * pi * k / N, 2 * pi * (k + 1) / N
    M("beton").poutre(C(10.2, a0, 0), C(10.2, a0, 8.6), .55)
    for z in (2.9, 5.8, 8.5):
        M("beton").poutre(C(10.2, a0, z), C(10.2, a1, z), .4)
    for z in (0, 2.9, 5.8):
        M("beton").poutre(C(10.2, a0, z), C(10.2, a1, z + 2.8), .2)
        M("beton").poutre(C(10.2, a1, z), C(10.2, a0, z + 2.8), .2)
M("fer").tour([(9.0, 0), (9.0, 8.4)], (*cx, 0), 32)
M("bois").tour([(11.3, 8.55), (11.3, 8.95), (0, 8.96)], (*cx, 0))
for k in range(16):
    a = 2 * pi * k / 16
    M("acier_brun").poutre(C(9.6, a, 8.9), C(9.6, a, 15.6), .34)
    M("acier_brun").poutre(C(9.6, a, 13.9), C(12.2, a, 15.5), .16)
    if k % 2:
        for d in (-.09, 0, .09):
            M("toile_rouge").tube([C(9.3, a + d, 9), C(9.4, a + d * .6, 12), C(9.3, a + d, 15.5)], [.42, .24, .5], 8, False)
    a0, a1 = 2 * pi * (k - .47) / 16, 2 * pi * (k + .47) / 16
    M("fresque").quad(C(11.9, a0, 15.4), C(11.9, a1, 15.4), C(12.9, a1, 18.3), C(12.9, a0, 18.3), [(0, 0), (1, 0), (1, 1), (0, 1)])
    M("dorure").poutre(C(12.0, a1, 15.2), C(13.1, a1, 18.8), .5)
    an = np.linspace(a0, a1, 7)
    M("dorure").tube([C(12.95, q, 18.3 + .75 * sin(pi * i / 6)) for i, q in enumerate(an)], .22, 8)
    M("fer").tube([C(12.9, a0, 18.7), C(13.5, a0, 19.9), C(14.2, a0, 19.6)], .06, 6)
    M("ampoule").tour([(0, -.2), (.18, 0), (0, .2)], C(14.2, a0, 19.4), 8)
    for z in (9.5, 10.0):
        M("fer").poutre(C(11.2, a0, z), C(11.2, a1 + .02, z), .06)
M("acier_brun").tour([(12.0, 15.3), (12.0, 15.45), (0, 15.5)], (*cx, 0))
M("acier_brun").tour([(0, 15.2), (12.0, 15.3)][::-1], (*cx, 0))
M("toit_rouge").tour([(12.4, 17.6), (7.0, 19.0), (2.6, 21.3)], (*cx, 0))
M("acier_brun").tour([(2.4, 21.2), (2.4, 22.0), (2.9, 23.8), (3.1, 24.1)], (*cx, 0), 16)
M("toit_rouge").tour([(3.2, 24.1), (.2, 25.2)], (*cx, 0), 16)
M("fer").poutre(C(0, 0, 25), C(0, 0, 27.4), .1)
matieres.update(fresque=dict(tex="fresque.jpg", rug=.5), toit_rouge=dict(couleur=(.66, .16, .12), rug=.65),
                ampoule=dict(couleur=(1, .9, .7), rug=.2, emis=(.9, .7, .4)))
collisions.append((*cx, 4, 0, 19, 19, 8))


# ---- grues Titan ------------------------------------------------------------------------------
def treillis(m, a, b, l0, h0, l1, h1, pas, e):
    """Poutre en treillis de section l × h, de a vers b (h vers le haut)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    L = np.linalg.norm(d)
    d /= L
    s = np.cross(d, Z) if abs(d[2]) < .9 else np.array((1., 0, 0))
    s /= np.linalg.norm(s)
    w = np.cross(s, d)
    n = max(2, int(L / pas))
    S = lambda k, i, j: a + d * L * k / n + s * i * np.interp(k / n, [0, 1], [l0, l1]) / 2 + w * j * np.interp(k / n, [0, 1], [h0, h1]) / 2
    for k in range(n + 1):
        for (i, j), (p, q) in zip(((-1, -1), (1, -1), (1, 1), (-1, 1)), ((1, -1), (1, 1), (-1, 1), (-1, -1))):
            m.poutre(S(k, i, j), S(k, p, q), e * .6)
            if k < n:
                m.poutre(S(k, i, j), S(k + 1, i, j), e)
                m.poutre(S(k, i, j), S(k + 1, p, q), e * .55) if k % 2 else m.poutre(S(k, p, q), S(k + 1, i, j), e * .55)


def fleche(m, c, z, az, av, ar):
    d = np.array((sin(radians(az)), cos(radians(az)), 0))
    c = np.array((*c, z))
    treillis(m, c, c + d * av + Z * .4, 3.2, 4.2, 1.8, 1.6, 3.4, .26)
    treillis(m, c, c - d * ar, 3.2, 4.2, 2.6, 2.6, 3.4, .26)
    s = np.array((-d[1], d[0], 0))
    m.boite(c - d * (ar - 2) - Z * .6, (4.4, 4.4, 3.6), (d, s, Z))      # contrepoids
    m.boite(c - d * 1.0 - Z * 4.2, (7.4, 4.4, 4.2), (d, s, Z))          # cabine des treuils
    sommet = c + Z * 6.0
    for f in (av * .62, -ar * .75):
        for q in (-1, 1):
            m.poutre(sommet, c + d * f + s * q * 1.1 + Z * 1.6, .2)
    treillis(m, c + Z * 1, sommet, 2.4, 2.4, .6, .6, 1.6, .2)
    k = c + d * av * .55 - Z * 2
    for q in (-.3, .3):
        M("fer").poutre(k + s * q, k + s * q - Z * 11, .06)
    M("fer").boite(k - Z * 11.6, (.9, .5, 1.3))


gj = np.array(loc((354271, 6688319)))
m = M("jaune")
for i in range(4):                                 # quatre pattes trapues puis fût
    a = radians(13 + 45 + 90 * i)
    p0, p1 = np.array((*(gj + 6.2 * np.array((cos(a), sin(a)))), 0)), np.array((*(gj + 2.1 * np.array((cos(a), sin(a)))), 13))
    pm = p0 * .62 + p1 * .38 + np.array((*(np.array((cos(a), sin(a))) * .9), 1.5))
    m.tube([p0, pm, p1], [1.05, 1.35, 1.6], 4)
    M("beton").boite(p0 + Z * .3, (2.6, 2.6, .6))
    collisions.append((p0[0], p0[1], 2, a, 2.4, 2.4, 4))
m.tour([(3.4, 10.5), (2.5, 14.5), (2.2, 26), (3.0, 27), (3.0, 28.2)], (*gj, 0), 8)
m.tour([(2.6, 28.2), (2.3, 34.8)], (*gj, 0), 4)
fleche(m, gj, 37, 193, 33, 21)
gg = np.array(loc((353921, 6687684)))
m = M("gris")
for i in range(4):
    a = radians(45 + 90 * i)
    e = np.array((cos(a), sin(a)))
    treillis(m, (*(gg + 8 * e), .4), (*(gg + 3 * e), 27), 1.3, 1.3, 1.0, 1.0, 2.6, .24)
    M("beton").boite((*(gg + 8 * e), .35), (2.4, 2.4, .7))
    collisions.append((*(gg + 8 * e), 2, 0, 2.4, 2.4, 4))
    a2 = a + pi / 2
    e2 = np.array((cos(a2), sin(a2)))
    for z in (8, 17.5, 27):
        r = 8 - 5 * z / 27
        m.poutre((*(gg + r * e), z), (*(gg + r * e2), z), .45)
    for z, z2 in ((8, 17.5), (17.5, 27)):
        r, r2 = 8 - 5 * z / 27, 8 - 5 * z2 / 27
        m.poutre((*(gg + r * e), z), (*(gg + r2 * e2), z2), .24)
        m.poutre((*(gg + r * e2), z), (*(gg + r2 * e), z2), .24)
m.tour([(4.4, 27), (4.4, 28.4), (2.6, 29), (2.4, 38.5)], (*gg, 0), 20)
fleche(m, gg, 41, 186, 38, 22)
matieres["jaune"] = dict(couleur=(.86, .56, .07), rug=.5)
matieres["gris"] = dict(couleur=(.46, .50, .53), rug=.5)

# ---- Les Anneaux (Buren, Bouchain) : 18, au ras de l'eau, face au fleuve ----------------------
an = np.linspace(0, 2 * pi, 49)
solides = []                                         # un mur mince par anneau : on ne passe ni dedans ni au travers
for k in range(18):
    s = 14 + k * (quai.length - 105) / 17
    p, p2 = (np.asarray(quai.interpolate(q).coords[0]) for q in (s, s + .5))
    d = (p2 - p) / .5
    drt = np.array((d[1], -d[0]))                   # à droite de la marche : la Loire
    r = 1.0
    while terre.contains(Point(p + drt * r)) and r < 30:
        r += .1
    b = np.array((*(p + drt * (r - .55)), 2.15))
    M("anneau").tube([b + 2.0 * (np.array((*drt, 0)) * cos(q) + Z * sin(q)) for q in an], .2, 10, False, ref=(-drt[1], drt[0], 0))
    solides.append((b[0], b[1], 1, atan2(drt[1], drt[0]), 4.4, .4, 2))
matieres["anneau"] = dict(couleur=(.80, .81, .82), rug=.3, metal=.3)

# ---- mobilier (OSM + rythme vu sur les photos au sol) ------------------------------------------
lampes = [p for p, t in POINTS if t.get("highway") == "street_lamp"]
for ligne, dec, pas in ((mail, 3.4, 32), (quai, -4.6, 34)):
    for s in np.arange(16, ligne.length, pas):
        p, p2 = (np.asarray(ligne.interpolate(q).coords[0]) for q in (s, s + .5))
        d = (p2 - p) / .5
        lampes.append(tuple(p + dec * np.array((-d[1], d[0])) * (1 if ligne is mail else -1)))
gardes = []
for p in lampes:
    q = Point(p)
    if emprise.contains(q) and terre.contains(q) and 2.0 < q.distance(trace) < 160 and all(hypot(p[0] - g[0], p[1] - g[1]) > 9 for g in gardes):
        gardes.append(p)
for x, y in gardes:
    M("lampadaire").tour([(.13, 0), (.12, 1.2), (.09, 1.25), (.06, 9.4)], (x, y, 0), 10)
    dx, dy = np.asarray(trace.interpolate(trace.project(Point(x, y))).coords[0]) - (x, y)
    k = np.array((dx, dy)) / (hypot(dx, dy) or 1)
    M("lampadaire").poutre((x, y, 9.3), (x + k[0] * 1.5, y + k[1] * 1.5, 9.75), .07)
    M("lampadaire").boite((x + k[0] * 1.7, y + k[1] * 1.7, 9.75), (.7, .25, .1), ((*k, 0), (-k[1], k[0], 0), Z))
    if Point(x, y).distance(trace) < 25:
        collisions.append((x, y, 1.5, 0, .26, .26, 3))
matieres["lampadaire"] = dict(couleur=(.16, .12, .10), rug=.5, metal=.3)
for p, t in POINTS:
    q = Point(p)
    if not (1.8 < q.distance(trace) < 70 and terre.contains(q)):
        continue
    k = np.asarray(trace.interpolate(trace.project(q)).coords[0]) - p
    k /= hypot(*k)
    k3, l3 = np.array((*k, 0)), np.array((-k[1], k[0], 0))
    c = np.array((*p, 0))
    if t.get("amenity") == "bench":
        for i in range(3):
            M("bois").boite(c + k3 * (i * .15 - .15) + Z * .45, (.13, 1.9, .05), (k3, l3, Z))
        M("bois").boite(c - k3 * .27 + Z * .72, (.05, 1.9, .3), (k3, l3, Z))
        for e in (-.75, .75):
            M("fer").boite(c + l3 * e + Z * .22, (.45, .07, .44), (k3, l3, Z))
        collisions.append((*p, .4, atan2(k[1], k[0]), .6, 1.9, .8))
        bancs.append((*p, atan2(k[1], k[0])))
    elif t.get("amenity") in ("waste_basket", "recycling"):
        M("fer").tour([(.24, 0), (.27, .85), (.29, .87), (.05, .9)], c, 16)
        collisions.append((*p, .45, 0, .5, .5, .9))
    elif t.get("barrier") == "bollard":
        M("rouille").tour([(.1, 0), (.1, .85), (0, .9)], c, 12)
        collisions.append((*p, .45, 0, .2, .2, .9))
    elif t.get("tourism") == "information":
        M("fer").boite(c + Z * 1.05, (.08, 1.1, 2.1), (k3, l3, Z))
        M("fresque").quad(*(c + k3 * .045 + l3 * a + Z * z for a, z in ((-.48, .7), (.48, .7), (.48, 2.0), (-.48, 2.0))), [(0, 0), (1, 0), (1, 1), (0, 1)])
        collisions.append((*p, 1, atan2(k[1], k[0]), .1, 1.1, 2))

# ---- arbres : sommets de végétation du LiDAR HD, verts sur la photo aérienne ------------------
pet = np.asarray(Image.open(SRC / "sol.png").convert("RGB").resize((mnh.shape[1], mnh.shape[0]), Image.BOX), "f4")
vert = (pet[..., 1] > pet[..., 0] * 1.02) & (pet[..., 1] > pet[..., 2] * 1.06)
lisse = nd.gaussian_filter(np.where(np.isfinite(mnh), mnh, 0), 1.6)
pic = (lisse == nd.maximum_filter(lisse, 11)) & (lisse > 2.6) & (lisse < 28) & (nd.uniform_filter(vert.astype("f4"), 7) > .45)
arbres = []
for j, i in zip(*np.nonzero(pic)):
    x, y = X0 + (i + .5) * .5 - O[0], Y1 - (j + .5) * .5 - O[1]
    q = Point(x, y)
    if q.distance(trace) < 420 and q.distance(trace) > 2.6 and terre.contains(q):
        arbres.append((x, y, float(lisse[j, i]) * 1.06))
TEINTES = [(74, 98, 40), (88, 108, 46), (62, 88, 42), (102, 112, 58)]
for k, c in enumerate(TEINTES):
    tx.feuillage(c).save(SORTIE / f"textures/feuilles_{k}.png", optimize=True)
    fe, tr = Maille(), Maille()                     # arbre type de 10 m
    tr.tube([(0, 0, -.1), (.05, .03, 2.2), (.1, -.05, 4.2), (.04, .02, 7.5)], [.24, .17, .13, .05], 9)
    for b in range(7):
        a, z = b * 2.4, 2.6 + b * .62
        tr.tube([(.05, 0, z), (1.0 * cos(a), 1.0 * sin(a), z + 1.0), (1.9 * cos(a), 1.9 * sin(a), z + 1.5)], [.08, .05, .02], 6)
    for _ in range(150):
        w = R.normal(0, 1, 3)
        w /= np.linalg.norm(w)
        rr = R.uniform(.45, 1) ** .5
        p = np.array((2.7 * w[0] * rr, 2.7 * w[1] * rr, 6.2 + 3.5 * w[2] * rr))
        nn = w + R.normal(0, .55, 3)
        nn /= np.linalg.norm(nn)
        a = np.cross(nn, Z + R.normal(0, .3, 3))
        a /= np.linalg.norm(a)
        b, t_ = np.cross(nn, a), R.uniform(.7, 1.1)
        # normales tournées vers l'extérieur de la couronne : éclairage de volume, pas de carte
        fe.ajoute([p - a * t_ - b * t_, p + a * t_ - b * t_, p + a * t_ + b * t_, p - a * t_ + b * t_], [w * .8 + Z * .35] * 4,
                  [(0, 0), (1, 0), (1, 1), (0, 1)], [0, 1, 2, 0, 2, 3])
    ecrit_glb(SORTIE / f"meshes/feuilles_{k}.glb", fe)
    ecrit_glb(SORTIE / f"meshes/tronc_{k}.glb", tr)
    matieres[f"feuilles_{k}"] = dict(tex=f"feuilles_{k}.png", rug=.9, deux=True)
    matieres[f"tronc_{k}"] = dict(couleur=(.21, .17, .13), rug=.95)

# ---- bordure de quai : 12 cm, comme dans `chantiers` ; sans elle un « tour » finirait dans l'eau ----
bordure = []
for ligne in get_parts(line_merge(rive.intersection(trace.buffer(45)))):
    pts = np.asarray(ligne.simplify(.15).coords)
    for a, b in zip(pts, pts[1:]):
        d = b - a
        L = hypot(*d)
        if L < .05:
            continue
        g = np.array((-d[1], d[0])) / L * .15
        m_ = (a + b) / 2
        m_ = m_ + g if terre.contains(Point(m_ + g)) else m_ - g    # posée côté terre
        bordure.append((*m_, .06, atan2(d[1], d[0]), L, .3, .12))
        M("beton").boite((*m_, .06), (L, .3, .12), ((*(d / L), 0), (-d[1] / L, d[0] / L, 0), Z))

# ---- textures partagées -------------------------------------------------------------------------
for dst, n, ch in (("beton", "Concrete034", "Color"), ("beton_n", "Concrete034", "NormalGL"), ("rouille", "Rust004", "Color"),
                   ("planches", "Planks021", "Color"), ("planches_n", "Planks021", "NormalGL")):
    Image.open(SRC / f"tex/{n}/{n}_1K-JPG_{ch}.jpg").convert("RGB").save(SORTIE / f"textures/{dst}.jpg", quality=85)
tx.vagues().save(SORTIE / "textures/vagues.png")
tx.fresque().save(SORTIE / "textures/fresque.jpg", quality=88)

# ---- SDF ------------------------------------------------------------------------------------------
f3 = lambda *a: " ".join(f"{x:.4g}" if abs(x) < 1 else f"{x:.3f}" for x in a)
URI = "model://nantes"


def mat_xml(m):
    t = m.get("teinte", (1, 1, 1)) if "tex" in m else m["couleur"]
    a = 1 - m.get("transp", 0)
    x = f"<ambient>{f3(*t)} {a}</ambient><diffuse>{f3(*t)} {a}</diffuse><specular>{f3(*[m.get('spec', .3)] * 3)} 1</specular>"
    if "emis" in m:
        x += f"<emissive>{f3(*m['emis'])} 1</emissive>"
    if m.get("deux"):
        x += "<double_sided>true</double_sided>"
    x += "<pbr><metal>"
    for cle, bal in (("tex", "albedo_map"), ("norm", "normal_map"), ("rtex", "roughness_map")):
        if cle in m:
            x += f"<{bal}>{URI}/textures/{m[cle]}</{bal}>"
    if "env" in m:
        x += f"<environment_map>{URI}/textures/reflets.dds</environment_map>"
    if "rtex" not in m:
        x += f"<roughness>{m['rug']}</roughness>"
    return f"<material>{x}<metalness>{m.get('metal', 0)}</metalness></metal></pbr></material>"


def visuel(nom, maille, mat, pose=(0, 0, 0), lacet=0.0, ech=None, ombre=True):
    e = f"<scale>{f3(*ech)}</scale>" if ech else ""
    o = "" if ombre else "<cast_shadows>false</cast_shadows>"
    return (f'<visual name="{nom}"><pose>{f3(*pose)} 0 0 {lacet:.4f}</pose>{o}<geometry><mesh><uri>{URI}/meshes/{maille}.glb</uri>{e}</mesh>'
            f"</geometry>{mat_xml(matieres[mat])}</visual>")


total = 0
for nom, m in mailles.items():
    total += ecrit_glb(SORTIE / f"meshes/{nom}.glb", m, matieres[nom].get("uv", 1.0))
    ombre = not nom.startswith(("couloir", "eau", "loin_"))
    visuels.append(visuel(nom, nom, nom, ombre=ombre))
arb = []
for k, (x, y, h) in enumerate(arbres):
    t, s, g = k % 4, h / 10, R.uniform(.85, 1.2)
    lac = R.uniform(0, 6.28)
    for q in ("feuilles", "tronc"):
        arb.append(visuel(f"{q}_{k}", f"{q}_{t}", f"{q}_{t}", (x, y, 0), lac, (s * g, s * g, s)))
    if Point(x, y).distance(trace) < 20:
        collisions.append((x, y, 1, 0, .35, .35, 2))

# Sol porteur : boîtes le long du tracé, arrêtées à la rive (au-delà : l'eau, 4,8 m plus bas).
sol = []
c = np.asarray(trace.coords)
for k, (a, b) in enumerate(zip(c, c[1:])):
    d = b - a
    L = hypot(*d)
    d /= L
    g = np.array((-d[1], d[0]))
    larg = []
    for sg in (1, -1):
        r = 2.0
        while r < 24 and all(terre.contains(Point(a + d * L * f + g * sg * r)) for f in np.linspace(0, 1, 9)):
            r += .25
        larg.append(r - .25)
    m_ = (a + b) / 2 + g * (larg[0] - larg[1]) / 2
    sol.append((*m_, -.25, atan2(d[1], d[0]), L + 6, sum(larg), .5))
sol.append((*(gg + (-8, 18)), -.25, 0, 40, 40, .5))
# Les boîtes du tracé sont droites, la rive ne l'est pas : jusqu'à 2 m de pavés sans rien dessous (T242).
# Une dalle de 6 m sous chaque bordure, vers la terre, ferme ce vide.
for x, y, _, cap, L, l, _ in bordure:
    n = np.array((-sin(cap), cos(cap)))
    n = n if terre.contains(Point(np.array((x, y)) + n)) else -n
    sol.append((*(np.array((x, y)) + n * (3 - l / 2)), -.25, cap, L, 6, .5))
FROT = "<surface><friction><ode><mu>1.0</mu><mu2>1.0</mu2></ode></friction></surface>"
col = lambda n, q, s="": (f'<collision name="{n}"><pose>{f3(*q[:3])} 0 0 {q[3]:.5f}</pose><geometry><box><size>{f3(*q[4:])}</size></box>'
                          f"</geometry>{s}</collision>")
# ---- objets du jeu, partenaire et itinéraire de la répétition -------------------------------------
points = [trace.interpolate(q).coords[0] for q in np.arange(5, trace.length, 10)]
ann_s = 14 + 2 * (quai.length - 105) / 17                          # le troisième anneau
monuments = {"nefs": nefs_p, "elephant": Polygon([E(a, b, 0)[:2] for a, b in ((-11.5, -3), (9.5, -3), (9.5, 3), (-11.5, 3))]),
             "carrousel": Point(cx).buffer(10.6), "grue_jaune": Point(gj).buffer(7.4), "hangar_bananes": hab_p,
             "titan_grise": Point(gg).buffer(9.2), "anneaux": Point(quai.interpolate(ann_s)).buffer(0.01),
             "loire": quai.interpolate(ann_s + 90)}
p, p2 = (np.asarray(quai.interpolate(q).coords[0]) for q in (ann_s, ann_s + .5))
drt = np.array((p2[1] - p[1], p[0] - p2[0])) / .5                    # vers la Loire
r = 1.0
while terre.contains(Point(p + drt * r)) and r < 30:
    r += .1
monuments["anneaux"] = LineString([p + drt * (r - .55 - 2.2), p + drt * (r - .55 + 2.2)]).buffer(.25, cap_style="flat")
pois, objets_xml = objets.place(PKG.parent / "didier_rehearsal/config/chantiers.yaml", PKG / "worlds/chantiers.sdf",
                                trace, points, terre, collisions + bordure, monuments)
route = {"name": "nantes", "waypoints": [[round(x, 2), round(y, 2)] for x, y in points], "pois": [objets.arrondi(q) for q in pois]}
(PKG.parent / "didier_rehearsal/config/nantes.yaml").write_text(
    "# GÉNÉRÉ par didier_sim/outils/monde_nantes/gen.py : ne pas éditer. Textes des objets : chantiers.yaml.\n"
    + yaml.safe_dump(route, allow_unicode=True, sort_keys=False, width=1000, default_flow_style=None), encoding="utf8")

passants_xml = objets.passants(trace, terre, collisions + bordure, monuments, pois, bancs, unary_union(ecrans))

# Partenaire : origine à 0,85 m et collision du cylindre de `chantiers`, dessin de gens.py.
PARTENAIRE = f"""<model name="partenaire"><static>true</static><pose>-3 -3 0.85 0 0 0</pose><link name="corps">
<collision name="collision"><geometry><cylinder><radius>0.25</radius><length>1.7</length></cylinder></geometry>{FROT}</collision>
<visual name="v"><pose>0 0 -.85 0 0 0</pose><geometry><mesh><uri>{URI}/gens/partenaire.glb</uri></mesh></geometry></visual>
</link></model>"""

DEPARTS = {"nefs": (0, "Entrée des Nefs"), "elephant": (42, "Devant le Grand Éléphant"),
           "mail": (112, "Début du Mail des Chantiers"), "grue_jaune": (405, "Pied de la grue Titan jaune"),
           "anneaux": (640, "Quai des Antilles, premiers Anneaux de Buren"), "hangar_bananes": (940, "Hangar à Bananes"),
           "titan_grise": (1095, "Pointe ouest, face à la grue Titan grise")}

# Vue « Public » de la page (T218) : seule caméra FIXE, sans collision, sur l'axe de Didier à son départ par
# défaut et tournée vers lui, à hauteur d'yeux. À 5 m, Didier et 2 m autour tiennent dans l'image.
p, p2 = (np.asarray(trace.interpolate(DEPARTS["anneaux"][0] + e).coords[0]) for e in (0, 2))
d = (p2 - p) / hypot(*(p2 - p))
CAMERA_PUBLIC = f"""<model name="camera_public"><static>true</static><pose>{f3(*(p + 5 * d), 1.6)} 0 .15 {atan2(-d[1], -d[0]):.4f}</pose><link name="camera">
<sensor name="camera_public" type="camera"><camera><horizontal_fov>1.1</horizontal_fov><image><width>640</width><height>480</height><format>R8G8B8</format></image>
<clip><near>0.1</near><far>1500</far></clip></camera><always_on>1</always_on><update_rate>20</update_rate><topic>camera_public/image_raw</topic></sensor>
</link></model>"""

corps = "\n".join(visuels)
cx_ = "\n".join(col(f"c_{i}", q) for i, q in enumerate(collisions))
sol_ = "\n".join(col(f"sol_{i}", q, FROT) for i, q in enumerate(sol))
bord_ = "\n".join(col(f"b_{i}", q) for i, q in enumerate(bordure))
ann_ = "\n".join(col(f"a_{i}", q) for i, q in enumerate(solides))
SDF = f"""<?xml version="1.0"?>
<!-- GÉNÉRÉ par outils/monde_nantes/gen.py : ne pas éditer à la main.
     Le parcours Nefs -> Titan grise à l'échelle 1. Le monde s'appelle `stage` (contrat du pont LED).
     Données : IGN (Licence Ouverte Etalab 2.0), © contributeurs OpenStreetMap (ODbL), ambientCG (CC0). -->
<sdf version="1.10">
<world name="stage">
<physics name="1ms" type="ignored"><max_step_size>0.001</max_step_size><real_time_factor>1.0</real_time_factor></physics>
<plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
<plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
<plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
<scene><ambient>.58 .62 .70 1</ambient><background>.62 .74 .88 1</background><shadows>true</shadows><sky/></scene>
<!-- Soleil du sud-ouest à 45° : celui de la photo aérienne, pour que les ombres se superposent. -->
<light type="directional" name="sun"><cast_shadows>true</cast_shadows><pose>0 0 60 0 0 0</pose><intensity>2.0</intensity>
<diffuse>1.0 .95 .86 1</diffuse><specular>.5 .5 .45 1</specular><direction>.68 .28 -.70</direction></light>
<model name="nantes"><static>true</static><link name="site">
{corps}
{cx_}
</link></model>
<!-- `esplanade` : le nom du SOL pour didier_rehearsal/tools/compute_tours.py (on roule dessus). -->
<model name="esplanade"><static>true</static><link name="sol">
{sol_}
</link></model>
<model name="bordure_quai"><static>true</static><link name="bordure">
{bord_}
</link></model>
<model name="anneaux_solides"><static>true</static><link name="anneaux">
{ann_}
</link></model>
<model name="arbres"><static>true</static><link name="arbres">
{chr(10).join(arb)}
</link></model>
{chr(10).join(objets_xml)}
{chr(10).join(passants_xml)}
{PARTENAIRE}
{CAMERA_PUBLIC}
</world>
</sdf>
"""
(PKG / "worlds/nantes.sdf").write_text(SDF, encoding="utf8")
# ---- points de départ et itinéraire de la répétition --------------------------------------------
lignes = ["# GÉNÉRÉ par outils/monde_nantes/gen.py. Points de départ du monde `nantes` (argument depart:=).",
          "# x, y (m) et lacet (rad) dans le repère du monde ; s = abscisse sur le parcours."]
for n, (s, d) in DEPARTS.items():
    p, p2 = (np.asarray(trace.interpolate(q).coords[0]) for q in (s, s + 2))
    lignes.append(f'{n}: {{x: {p[0]:.2f}, y: {p[1]:.2f}, lacet: {atan2(*(p2 - p)[::-1]):.4f}, s: {s}, nom: "{d}"}}')
(PKG / "worlds/nantes.departs.yaml").write_text("\n".join(lignes) + "\n", encoding="utf8")

print(f"tracé {trace.length:.0f} m, {n_bat} bâtiments, {len(arbres)} arbres, {len(gardes)} lampadaires, "
      f"{len(collisions)} collisions, {len(bordure)} bordures, {total} triangles hors arbres, {n_cases} cases de couloir, {len(pois)} objets du jeu, {len(passants_xml)} passants")
