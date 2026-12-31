#!/usr/bin/env python3
"""Le partenaire et les passants, taillés dans des champs de distance.

    python3 gens.py            écrit ../../models/nantes/gens/*.glb

Repère : pieds au sol en z = 0, regard vers +x, gauche vers +y. Les passants sont inventés, aucun visage
réel n'a servi de modèle ; le partenaire est le comédien, dessiné à sa demande d'après ses propres photos (aucune dans le dépôt).
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import fast_simplification
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd
from skimage.measure import marching_cubes

from maillage import Maille, Piece, ecrit_piece

SORTIE = Path(__file__).resolve().parents[2] / "models/nantes/gens"
V = lambda *k: np.array(k, float)


# ---- champs de distance : négatif dedans, en mètres ----------------------------------------------
def os_(p, a, b, ra, rb):
    """Membre : segment dont le rayon varie de ra à rb."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t = np.clip(((p - a) @ d) / (d @ d), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * d, axis=-1) - (ra + (rb - ra) * t)


def oeuf(p, c, r):
    r = np.asarray(r, float)
    q = (p - np.asarray(c, float)) / r
    n = np.linalg.norm(q, axis=-1)
    return (n - 1) * n / np.maximum(np.linalg.norm(q / r, axis=-1), 1e-6)


def tronc(p, coupes):
    """Buste : ellipses empilées (z, avancée, demi-profondeur, demi-largeur)."""
    c = np.asarray(coupes, float)
    x, b, a = (np.interp(p[..., 2], c[:, 0], c[:, k]) for k in (1, 2, 3))
    q = np.hypot((p[..., 0] - x) / b, p[..., 1] / a)
    d = (q - 1) * np.minimum(a, b)
    return np.maximum(d, np.maximum(c[0, 0] - p[..., 2], p[..., 2] - c[-1, 0]))


def fond(a, b, k):
    """Union adoucie sur k mètres."""
    h = np.maximum(k - abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def creuse(a, b, k):
    return -fond(-a, b, k)


def plis(p, force, graine):
    """Plis du tissu : ondes en biais, plus serrées dans la hauteur."""
    r = np.random.default_rng(graine)
    s = 0
    for _ in range(7):
        d = r.normal(size=3) * (1, 1, 1.7)
        s = s + np.sin(p @ (d / np.linalg.norm(d)) * r.uniform(28, 75) + r.uniform(0, 6.28))
    return force * s / 2.9


def peau(m, f, bas, haut, pas, uv, garde=.22):
    """Surface du champ f dans la boîte, normales lissées par le gradient."""
    ax = [np.arange(b - 2 * pas, h + 3 * pas, pas) for b, h in zip(bas, haut)]
    c = f(np.stack(np.meshgrid(*ax, indexing="ij"), -1))
    if c.min() >= 0:
        raise ValueError("forme vide")
    s, t, _, _ = marching_cubes(c, 0)
    s = s * pas + [a[0] for a in ax]
    if len(t) > 400:                                        # l'œil ne voit pas la différence, la carte graphique si
        s, t = fast_simplification.simplify(s.astype("f4"), t.astype("i4"), 1 - garde)
        s = s.astype(float)
    e = pas * .6
    n = np.stack([f(s + d) - f(s - d) for d in np.eye(3) * e], -1)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    a = s[t]
    g = np.einsum("ij,ij->i", np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), n[t].sum(1))
    t = np.where((g < 0)[:, None], t[:, ::-1], t)
    m.ajoute(s, n, np.c_[s[:, 1] + .7 * s[:, 0], s[:, 2]] if uv else np.zeros((len(s), 2)), t)


# ---- squelettes -----------------------------------------------------------------------------------
def pose(nom, H):
    """Articulations (m) d'une personne de taille H, pour chaque côté s = -1 (droite), 1 (gauche)."""
    k = H / 1.75
    J = {}
    for s in (-1, 1):
        J[s] = dict(hanche=V(0, s * .092, .90), genou=V(.015, s * .105, .49), cheville=V(-.02, s * .115, .085), pied=.0,
                    epaule=V(-.012, s * .168, 1.392), coude=V(-.035, s * .245, 1.14), main=V(.045, s * .255, .89))
    dz = 0.0
    g, d = J[1], J[-1]
    if nom == "marche":
        g.update(genou=V(.16, .10, .505), cheville=V(.27, .10, .115), pied=.28, coude=V(-.14, .225, 1.165), main=V(-.10, .255, .915))
        d.update(genou=V(-.03, -.095, .485), cheville=V(-.30, -.095, .165), pied=-.55, coude=V(.03, -.24, 1.14), main=V(.19, -.22, .955))
    elif nom == "hanche":                                   # appui sur une jambe, main sur la hanche
        g.update(genou=V(.07, .15, .49), cheville=V(.03, .20, .085), coude=V(-.10, .37, 1.20), main=V(.03, .205, 1.045))
    elif nom == "telephone":
        d.update(coude=V(-.01, -.235, 1.145), main=V(.23, -.10, 1.25))
        g.update(genou=V(.05, .12, .49), cheville=V(.03, .15, .085))
    elif nom == "photo":                                    # filme à deux mains
        for s in (-1, 1):
            J[s].update(coude=V(.13, s * .225, 1.22), main=V(.33, s * .075, 1.47))
    elif nom == "poches":
        for s in (-1, 1):
            J[s].update(coude=V(-.09, s * .27, 1.155), main=V(.045, s * .195, .965))
    elif nom == "montre":                                   # la main ouverte vers ce qu'on regarde, sous l'épaule
        d.update(coude=V(.14, -.27, 1.19), main=V(.37, -.31, 1.24))
    elif nom == "assis":
        dz = .47 - .90 + .085
        for s in (-1, 1):
            J[s].update(genou=V(.43, s * .13, .90 + .01), cheville=V(.42, s * .125, .085 - dz), coude=V(.03, s * .245, 1.15), main=V(.27, s * .10, 1.02))
    for s in (-1, 1):
        J[s] = {a: (b if a == "pied" else (b + (0, 0, dz)) * k) for a, b in J[s].items()}
    return J, dz * k, k


TEINTS = {"clair": (.80, .60, .49), "rose": (.84, .63, .54), "acteur": (.79, .57, .47), "mat": (.66, .46, .33), "brun": (.42, .27, .18), "fonce": (.27, .17, .12)}


def personne(H=1.75, geste="debout", teint="clair", cheveux=("court", (.10, .07, .05)), haut="veste", femme=False, corpulence=1.0,
             regard=0.0, sac=None, graine=1, chaussure="basket", bas="pantalon", pas=.013,
             casquette=False, acteur=False, grains=(), gant=0, col_ouvert=False):
    """-> Piece. Les couleurs des vêtements viennent de MATIERES (voir `distribution`)."""
    J, dz, k = pose(geste, H)
    m, c = Piece(), corpulence
    assis = geste == "assis"
    l_ep, l_ha, l_ta = (.93, 1.05, .90) if femme else (1.0, .98, 1.0)
    coupes = np.array([(.80, .0, .085, .13 * l_ha), (.86, -.008, .112, .165 * l_ha), (.94, -.008, .118, .172 * l_ha), (1.02, 0, .108, .155 * l_ta),
                       (1.10, .004, .102, .142 * l_ta), (1.20, .006, .108, .152 * l_ep), (1.31, .004, .118, .168 * l_ep),
                       (1.39, -.006, .102, .158 * l_ep), (1.435, -.014, .080, .122 * l_ep), (1.485, -.014, .058, .070), (1.52, -.008, .05, .05)])
    coupes[:, 2:] *= np.interp(coupes[:, 0], (.8, 1.05, 1.35, 1.45), (c ** .5, c, c ** .6, 1))[:, None]
    coupes[:, 0] += dz / k
    coupes *= k
    zb = lambda z: z * k + dz                              # hauteur du buste, debout ou assis

    ourlet = dict(veste=.90, manteau=.90, pull=.925, tshirt=.93, chemise=.92)[haut] + (.05 if assis else 0)
    # Bas : jambes et bassin
    ev = .018 if bas == "pantalon" else .004
    def f_bas(p):
        d = tronc(p, coupes[:5] + (0, 0, .006, .006))
        for s in (-1, 1):
            j = J[s]
            d = fond(d, os_(p, j["hanche"] + (0, 0, -.01), j["genou"], (.086 * c ** .5 + ev * .4) * k, (.058 + ev * .6) * k), .05)
            if bas != "short":
                d = fond(d, os_(p, j["genou"], j["cheville"], (.057 + ev * .6) * k, (.046 + ev) * k), .03)
        d = np.maximum(d, p[..., 2] - zb(1.03)) + .016 * np.clip((p[..., 2] - zb(ourlet - .012)) / .03, 0, 1)
        q = plis(p, .0035, graine)
        for s in (-1, 1):
            for a in ("genou", "cheville"):                 # tissu cassé au genou et sur la chaussure
                q = q + .0028 * np.exp(-((p - J[s][a]) ** 2).sum(-1) / .011) * np.sin(p[..., 2] * 105 + p[..., 1] * 70 + p[..., 0] * 60)
        return d + q
    pts = np.array([J[s][a] for s in (-1, 1) for a in ("hanche", "genou", "cheville")])
    peau(m["bas"], f_bas, pts.min(0) - .15, np.maximum(pts.max(0) + .15, (0, .24, zb(1.04))), pas, True)
    if bas == "short":
        peau(m["peau"], lambda p: np.minimum(*(os_(p, J[s]["genou"] + (0, 0, .04), J[s]["cheville"], .05 * k, .036 * k) for s in (-1, 1))),
             pts.min(0) - .08, pts.max(0) + .06, pas, False)

    # Chaussures : tige, puis semelle claire
    for s in (-1, 1):
        ch, an = J[s]["cheville"], J[s]["pied"]
        av, up = V(np.cos(an), s * .12, np.sin(an)), V(-np.sin(an), 0, np.cos(an))
        av /= np.linalg.norm(av)
        la = np.cross(up, av)
        A = np.stack([av, la, up])
        o = ch - up * .085 * k

        def tige(p, A=A, o=o):
            q = (p - o) @ A.T / k
            d = fond(os_(q, (-.045, 0, .045), (.10, 0, .035), .043, .040), os_(q, (.09, 0, .034), (.165, 0, .030), .041, .030), .03)
            d = fond(d, os_(q, (-.01, 0, .05), (-.005, 0, .115 if chaussure == "basket" else .15), .042, .044), .03)
            return np.maximum(d, .018 - q[..., 2]) * k

        def semelle(p, A=A, o=o):
            q = (p - o) @ A.T / k
            d = np.minimum(os_(q * (1, 1, 0), (-.045, 0, 0), (.10, 0, 0), .043, .046), os_(q * (1, 1, 0), (.10, 0, 0), (.165, 0, 0), .046, .034))
            return np.maximum(d, abs(q[..., 2] - .011) - .011) * k
        b0, b1 = ch - (.16, .10, .10), ch + (.24, .10, .10)
        peau(m["chaussure"], tige, b0, b1, .008, False)
        peau(m["semelle"], semelle, b0, b1, .007, False)

    # Haut : buste, manches ; une veste s'ouvre sur la chemise
    ep = dict(veste=.020, manteau=.024, pull=.014, tshirt=.007, chemise=.009)[haut]
    court = haut == "tshirt"
    def buste(p, e):
        d = tronc(p, coupes[1:-1] + (0, 0, e, e)) - .006 * np.clip((zb(1.0) - p[..., 2]) / .1, 0, 1)
        if femme:
            for s in (-1, 1):
                d = fond(d, oeuf(p, (.072 * k, s * .070 * k, zb(1.285)), V(.066, .068, .066) * k + e), .05)
        return d
    def f_haut(p):
        d = buste(p, ep * k)
        for s in (-1, 1):
            j = J[s]
            mi = j["epaule"] + (j["coude"] - j["epaule"]) * .62
            fin = mi if court else j["coude"]
            d = fond(d, os_(p, j["epaule"], fin, (.046 + ep) * k * c ** .3, (.040 + ep) * k), .045)
            if not court:
                d = fond(d, os_(p, j["coude"], j["main"] + (j["coude"] - j["main"]) * .10, (.041 + ep) * k, (.029 + ep) * k), .025)
        q = plis(p, .004 if haut != "tshirt" else .003, graine + 5)
        for s in (-1, 1):
            q = q + .0032 * np.exp(-((p - J[s]["coude"]) ** 2).sum(-1) / .009) * np.sin(p[..., 2] * 95 + p[..., 0] * 80 + p[..., 1] * 60)
        d = np.maximum(d + q, zb(ourlet) - p[..., 2])
        if haut in ("veste", "manteau"):                    # ouverture en V devant
            large = .012 + np.clip((p[..., 2] - zb(1.13)) / k, 0, 1) * .20 + np.clip((zb(1.05) - p[..., 2]) / k, 0, 1) * .14
            d = np.maximum(d, np.where(p[..., 0] > .02, large * k - abs(p[..., 1]), -1))
        if col_ouvert:                                      # deux boutons défaits
            v = np.clip((p[..., 2] - zb(1.36)) / k, 0, 1) * .50
            d = np.maximum(d, np.where(p[..., 0] > .02, v * k - abs(p[..., 1]), -1))
        return d
    pts = np.array([J[s][a] for s in (-1, 1) for a in ("epaule", "coude", "main")] + [(-.12, 0, zb(.88)), (.14, 0, zb(1.5))])
    peau(m["haut"], f_haut, pts.min(0) - .10, pts.max(0) + .09, pas, True)
    if haut in ("veste", "manteau"):
        peau(m["dessous"], lambda p: np.maximum(buste(p, .005 * k) + plis(p, .002, graine + 9), zb(.93) - p[..., 2]),
             (-.16, -.24, zb(.92)), (.2, .24, zb(1.5)), pas, True)
    if col_ouvert:
        peau(m["peau"], lambda p: np.maximum(buste(p, .001 * k), zb(1.30) - p[..., 2]), (-.02, -.12, zb(1.30)), (.2, .12, zb(1.5)), pas, False)
    if haut in ("veste", "manteau") or col_ouvert:
        for s in (-1, 1):                                   # col rabattu
            peau(m["haut"], lambda p, s=s: np.minimum(os_(p, (.045 * k, s * .062 * k, zb(1.475)), (.112 * k, s * .058 * k, zb(1.33)), .017 * k, .008 * k),
                                                     os_(p, (-.065 * k, s * .02, zb(1.49)), (.045 * k, s * .062 * k, zb(1.475)), .017 * k, .017 * k)),
                 (-.12, -.12, zb(1.28)), (.16, .12, zb(1.55)), .009, True)
    if haut == "manteau":                                   # capuche posée dans le dos
        peau(m["haut"], lambda p: creuse(oeuf(p, (-.10 * k, 0, zb(1.45)), V(.075, .12, .085) * k), oeuf(p, (-.075 * k, 0, zb(1.51)), V(.06, .085, .07) * k), .02),
             (-.22, -.16, zb(1.32)), (.03, .16, zb(1.58)), .011, True)

    # Mains : paume, quatre doigts à demi pliés, pouce
    for s in (-1, 1):
        j = J[s]
        av = j["main"] - j["coude"]
        av /= np.linalg.norm(av)
        dedans = V(0, -s, 0) if geste not in ("telephone", "photo", "montre", "assis") else V(.0, -s * .5, .85) if geste != "assis" else V(0, 0, -1)
        dedans = dedans - av * (dedans @ av)
        dedans /= np.linalg.norm(dedans)
        pouce = np.cross(av, dedans)
        pouce *= np.sign(pouce @ V(1, -s * .3, .4)) or 1
        A, o = np.stack([av, pouce, dedans]), j["main"]
        if court:
            peau(m["peau"], lambda p, j=j: os_(p, j["coude"], j["main"], .042 * k, .027 * k) if True else 0,
                 np.minimum(j["coude"], j["main"]) - .07, np.maximum(j["coude"], j["main"]) + .07, pas, False)
            mi = j["epaule"] + (j["coude"] - j["epaule"]) * .5
            peau(m["peau"], lambda p, j=j, mi=mi: os_(p, mi, j["coude"], .046 * k, .042 * k), np.minimum(mi, j["coude"]) - .07, np.maximum(mi, j["coude"]) + .07, pas, False)

        def main_(p, A=A, o=o):
            q = (p - o) @ A.T / k
            d = fond(os_(q, (-.05, 0, 0), (.005, 0, 0), .026, .025), oeuf(q, (.045, 0, .002), (.05, .040, .017)), .02)
            for i, l in enumerate((.070, .078, .072, .056)):
                y = .029 - .0185 * i
                d = fond(d, os_(q, (.080, y, .003), (.080 + l * .55, y, .012), .0095, .0088), .006)
                d = fond(d, os_(q, (.080 + l * .55, y, .012), (.080 + l * .88, y, .034), .0088, .0074), .004)
            d = fond(d, os_(q, (.02, .032, .006), (.062, .056, .020), .0125, .0105), .012)
            return fond(d, os_(q, (.062, .056, .020), (.092, .054, .030), .0105, .0085), .005) * k
        if geste != "poches":
            peau(m["gant" if s == gant else "peau"], (lambda p: main_(p) - .003) if s == gant else main_, o - .20, o + .20, .0055, False)
        if (geste, s) in (("telephone", -1), ("photo", -1)):
            c0 = o + av * .075 * k + dedans * .030 * k if geste == "telephone" else V(o[0] + .06, 0, o[2] + .045)
            axes = (av, pouce, dedans) if geste == "telephone" else (V(0, 1, 0), V(0, 0, 1), V(1, 0, 0))
            m["telephone"].boite(c0, (.150, .072, .009), axes)

    tete(m, k, dz, J, cheveux, regard, femme, graine, casquette, acteur, grains)
    if sac == "dos":
        peau(m["sac"], lambda p: np.linalg.norm(np.maximum(abs(p - (-.195 * k, 0, zb(1.24))) - V(.045, .10, .17), 0), axis=-1) - .045 + plis(p, .002, 3),
             (-.32, -.19, zb(1.0)), (-.08, .19, zb(1.5)), pas, True)
        peau(m["sac"], lambda p: np.linalg.norm(np.maximum(abs(p - (-.29 * k, 0, zb(1.16))) - V(.008, .075, .065), 0), axis=-1) - .025,
             (-.36, -.13, zb(1.03)), (-.23, .13, zb(1.28)), pas, True)
        for s in (-1, 1):
            q = [V(x * k, s * y * k, zb(z)) for x, y, z in ((-.13, .085, 1.43), (-.03, .10, 1.488), (.085, .105, 1.42), (.128, .115, 1.30), (.09, .155, 1.17), (-.05, .175, 1.08), (-.15, .10, 1.06))]
            m["sac"].tube(lisse(q), .017, 8, aplat=None)
    if sac == "besace":                                     # sangle de l'épaule gauche à la hanche droite, sacoche derrière la hanche
        pts = []
        for a in np.linspace(0, 2 * np.pi, 49):
            z, u = zb(1.205 + .255 * np.sin(a)), V(np.cos(a), np.sin(a), 0)
            t = np.linspace(.02, .32, 301)[:, None]
            pts.append(V(0, 0, z) + u * (t[np.argmax(f_haut(V(0, 0, z) + u * t) > .004), 0] if abs(u[1]) < .97 else .20 if u[1] < 0 else .085))
        m["sangle"].tube(np.array(pts), .013, 8, bouts=False)
        c = V(-.05, -.265, zb(.90))
        peau(m["sac"], lambda p: np.linalg.norm(np.maximum(abs(p - c) - V(.115, .018, .095), 0), axis=-1) - .022 + plis(p, .003, 4), c - (.17, .08, .15), c + (.17, .08, .15), pas, True)
        peau(m["sangle"], lambda p: np.linalg.norm(np.maximum(abs(p - c - (0, -.012, .045)) - V(.112, .020, .052), 0), axis=-1) - .024, c - (.17, .09, .06), c + (.17, .09, .16), pas, True)
    if sac == "main":
        o = J[1]["main"] + (0, 0, -.06)
        a = np.linspace(0, np.pi, 13)
        m["sac"].tube([o + (.10 * np.cos(t), .012, .10 * np.sin(t) - .13) for t in a], .007, 8)
        peau(m["sac"], lambda p: np.linalg.norm(np.maximum(abs(p - o - (0, .012, -.27)) - V(.13, .02, .12), 0), axis=-1) - .02 + plis(p, .003, 4),
             o - (.2, .08, .46), o + (.2, .10, -.08), pas, True)
    return m


def lisse(pts, n=8):
    t = np.arange(len(pts))
    from scipy.interpolate import CubicSpline
    return CubicSpline(t, np.asarray(pts))(np.linspace(0, len(pts) - 1, n * (len(pts) - 1)))


def tete(m, k, dz, J, cheveux, regard, femme, graine, casquette=False, acteur=False, grains=()):
    """Tête, cou, oreilles, yeux, bouche, cheveux ; tournée de `regard` (rad) vers la gauche."""
    k_t = k ** .35                                          # la tête grandit peu avec la taille : un enfant l'a grosse
    base = V(-.008 * k, 0, 1.475 * k + dz)
    cr, sr = np.cos(regard), np.sin(regard)
    A = np.array(((cr, sr, 0), (-sr, cr, 0), (0, 0, 1)))
    w = .94 if femme else 1.0
    local = lambda p: (p - base) @ A.T / k_t
    monde = lambda q: np.asarray(q) * k_t @ A + base

    def visage(p):
        q = local(p)
        y = abs(q[..., 1])
        s = np.stack([q[..., 0], y, q[..., 2]], -1)          # symétrique
        d = oeuf(q, (-.008, 0, .182), (.096, .075 * w, .088))
        d = fond(d, oeuf(q, (.026, 0, .118), (.066, .058 * w, .076)), .04)       # face
        d = fond(d, oeuf(q, *(((.064, 0, .055), (.027, .030, .021)) if acteur else ((.062, 0, .062), (.026, .025 * w, .020)))), .035)      # menton
        d = fond(d, os_(s, (-.005, .052 * w, .088), (.050, .026 * w, .062), .013, .012), .03)   # mâchoire
        d = fond(d, os_(s, (.060, .034, .112), (.030, .058 * w, .118), .014, .012), .025)       # pommette
        d = fond(d, os_(s, (.084, .008, .160), (.070, .044, .158), .007, .007), .016)           # arcade
        d = creuse(d, oeuf(s, (.094, .031, .142), (.016, .019, .012)), .016)      # orbite
        d = fond(d, os_(q, (.086, 0, .150 if acteur else .148), (.114, 0, .104) if acteur else (.108, 0, .108), .0065, .0112 if acteur else .0095), .012)   # nez
        d = fond(d, oeuf(s, (.097, .011, .104), (.012, .0075, .0075)), .008)
        d = fond(d, oeuf(q, (.082, 0, .079 if acteur else .083), (.009, .024, .008) if acteur else (.014, .024, .013)), .014)           # lèvres, en volume
        d = np.minimum(d, creuse(oeuf(s, (-.012, .078 * w, .128), (.019, .009, .032)), oeuf(s, (-.004, .086 * w, .130), (.010, .006, .020)), .006))
        return fond(d, os_(q, (-.022, 0, -.03), (-.018, 0, .075), .056 * w, .050 * w), .03) * k_t
    peau(m["peau"], visage, monde((0, 0, 0)) - (.135, .135, .07), monde((0, 0, 0)) + (.15, .135, .30), .005, False)
    levre = lambda p: np.maximum(visage(p) - (.0006 if acteur else .0012), oeuf(local(p), *(((.090, 0, .079), (.022, .025, .0052)) if acteur else ((.094, 0, .0835), (.02, .0235, .0085)))) * k_t)
    peau(m["levre"], levre, monde((.085, 0, .083)) - .04, monde((.085, 0, .083)) + .04, .003, False)
    for s in (-1, 1):
        c = V(.0755, s * .031, .1425)
        m["oeil"].boule(monde(c), .0120 * k_t, cotes=14)
        m["iris"].boule(monde(c + (.0066, 0, -.0006)), .0066 * k_t, cotes=10)
        def paupiere(p, s=s):
            q = local(p)
            return np.maximum(oeuf(q, (.0755, s * .031, .1425), (.0142, .0165, .0140)), np.minimum(.1440 - q[..., 2], q[..., 2] - .1372) - .02 * abs(q[..., 1] * s - .031)) * k_t
        peau(m["peau"], paupiere, monde(c) - .024, monde(c) + .024, .0025, False, .5)
        sourcil = lisse([monde((.0925, s * .014, .1635)), monde((.0905, s * .030, .1690)), monde((.0775, s * .047, .1650))], 5)
        m["sourcil" if acteur else "cheveux"].tube(sourcil, np.interp(np.linspace(0, 1, len(sourcil)), (0, .3, 1), (.0040, .0046, .0020) if acteur else (.0028, .0034, .0015)), 6)

    for x, y, z, r_ in grains:                               # grains de beauté, posés sur la joue
        t = np.linspace(.12, 0, 241)[:, None]
        rayon = monde(np.c_[np.full(241, x), y / abs(y) * t[:, 0], np.full(241, z)])
        m["grain"].boule(rayon[np.argmax(visage(rayon) < 0)], r_ * k_t, cotes=8)
    if acteur:                                               # favoris grisonnants devant l'oreille
        def favoris(p):
            q = local(p)
            s_ = np.stack([q[..., 0], abs(q[..., 1]), q[..., 2]], -1)
            return np.maximum(visage(p) / k_t - .0022, os_(s_, (.006, .072 * w, .175), (.016, .070 * w, .122), .017, .009)) * k_t + plis(p, .0010, graine)
        peau(m["pattes"], favoris, monde((0, 0, .13)) - .11, monde((0, 0, .13)) + .11, .004, True)
    if casquette:                                            # casquette plate : calotte tirée vers l'avant, visière courte
        def calotte(p):
            q = local(p)
            d = fond(oeuf(q, (-.012, 0, .222), (.122, .100, .066)), oeuf(q, (.060, 0, .222), (.066, .078, .036)), .03)
            d = np.maximum(d, .196 + .10 * np.clip(q[..., 0], 0, 1) - q[..., 2])
            vis = np.maximum(oeuf(q, (.080, 0, .205), (.078, .076, .040)), abs(q[..., 2] - .212 + .42 * np.clip(q[..., 0] - .08, 0, 1) + 3.2 * q[..., 1] ** 2) - .0045)
            return fond(d, np.maximum(vis, .055 - q[..., 0]), .006) * k_t + plis(p, .0022, graine)
        peau(m["casquette"], calotte, monde((0, 0, .22)) - (.17, .13, .06), monde((0, 0, .22)) + (.19, .13, .09), .005, True)

    style = cheveux[0]
    if style == "chauve":
        return
    def chev(p):
        q = local(p)
        y = abs(q[..., 1])
        meche = .0016 * np.sin(np.arctan2(q[..., 1], q[..., 0] + .02) * 31 + q[..., 2] * 60 + 9 * plis(q, .1, graine + 2)) + plis(q, .0030, graine)
        ras = style in ("court", "barbe")
        g = .009 if ras else .018
        d = fond(oeuf(q, (-.012, 0, .186), (.098 + g, .077 * w + g, .090 + g)), oeuf(q, (-.045, 0, .13), (.066 + g, .066 + g, .085)), .03)
        # Ligne des cheveux : haute au front, dégagée autour de l'oreille, basse sur la nuque.
        front = .200 + .16 * np.clip(q[..., 0], 0, 1) - .25 * y + .003 * np.sin(q[..., 1] * 190 + graine)
        nuque = (.078 if acteur else .062) + (.105 * np.clip((q[..., 0] + .055) / .045, 0, 1) if ras else 0 * y)
        m_ = np.clip((q[..., 0] - .0) / .05, 0, 1)
        d = np.maximum(d, nuque * (1 - m_) + front * m_ - q[..., 2])
        d = d - (.012 * np.clip((q[..., 2] - .20) / .05, 0, 1) if ras else 0)      # du volume dessus, ras sur les côtés
        if style in ("long", "carre"):
            bas = -.085 if style == "long" else .045
            r = os_(np.stack([q[..., 0], y, q[..., 2]], -1), (-.035, .056, .19), (-.040, .066, bas), .042, .036)
            r = fond(r, os_(q, (-.085, 0, .17), (-.080, 0, bas), .050, .050), .03)
            d = fond(d, r, .02)
        if style == "chignon":
            d = fond(d, oeuf(q, (-.115, 0, .235), (.042, .045, .040)), .012)
        if casquette:
            d = np.maximum(d, q[..., 2] - .212)              # dessous : rien ne dépasse de la calotte
        return (d + meche) * k_t
    o = monde((0, 0, 0))
    peau(m["cheveux"], chev, o - (.20, .16, .14), o + (.16, .16, .36), .0055, True)
    if style == "barbe":
        def barbe(p):
            q = local(p)
            d = np.maximum(visage(p) / k_t - .007, np.maximum(q[..., 2] - .100 - .25 * np.clip(abs(q[..., 1]) - .03, 0, 1), .012 - q[..., 0]))
            return np.maximum(np.maximum(d, .030 - q[..., 2]), -oeuf(q, (.10, 0, .0835), (.03, .025, .010))) * k_t + plis(p, .0012, graine)
        peau(m["cheveux"], barbe, o - (.02, .1, .0), o + (.14, .1, .15), .005, True)


# ---- étoffes ----------------------------------------------------------------------------------------
def tissu(teinte, genre="toile", px=256):
    """Tuile de 0,25 m (uv = 4)."""
    r = np.random.default_rng(3)
    y, x = np.mgrid[0:px, 0:px]
    b = nd.gaussian_filter(r.normal(size=(px, px)), 9, mode="wrap")
    b = b / b.std() * .035 + nd.gaussian_filter(r.normal(size=(px, px)), .8, mode="wrap") * .10
    if genre == "jean":
        b = b + .07 * np.sin((x + y) * 2 * np.pi / 8) + .05 * nd.gaussian_filter1d(r.normal(size=(px, px)), 6, axis=0, mode="wrap")
    elif genre == "maille":
        b = b + .10 * abs(np.sin(x * np.pi / 8)) - .05
    t = np.array(teinte, float)
    t = (t * .82 + t.mean() * .10) * 255                    # tissu porté, un peu passé
    a = t * (1 + b[..., None])
    if genre == "marin":
        a = np.where(((y % 64) < 20)[..., None], np.array((30, 38, 66)) * (1 + b[..., None]), a)
    if genre == "fleurs":                                   # rosaces claires et semis rouille, serrés
        for _ in range(150):
            cx, cy, ray = *r.uniform(0, px, 2), r.uniform(5, 11)
            u, v = (x - cx + px / 2) % px - px / 2, (y - cy + px / 2) % px - px / 2
            d, an = np.hypot(u, v), np.arctan2(v, u)
            petale = abs(d - ray * (.72 + .22 * np.cos(5 * an + cx))) < 1.5
            a = np.where(petale[..., None], np.array((150, 164, 184)), np.where((d < 2.6)[..., None], np.array((168, 92, 74)), a))
    if genre == "carreaux":
        v, h = ((x % 128) < 56), ((y % 128) < 56)
        a = a * (1 - .32 * v[..., None]) * (1 - .32 * h[..., None])
    return Image.fromarray(a.clip(0, 255).astype("u1"))


def meches(teinte, px=256):
    r = np.random.default_rng(5)
    b = nd.gaussian_filter(r.normal(size=(px, px)), (26, 1.1), mode="wrap")
    return Image.fromarray((np.array(teinte) * 255 * (1 + (b / b.std() * .20)[..., None])).clip(0, 255).astype("u1"))


# nom -> (forme, étoffes) ; `partenaire` d'abord
DISTRIBUTION = {
    # Le comédien, dans sa tenue de scène (gant de télécommande à la main gauche). Grains de beauté : x, y, z, rayon (m, tête).
    "partenaire": (dict(H=1.88, geste="marche", haut="chemise", cheveux=("court", (.10, .08, .07)), teint="acteur", pas=.010, chaussure="bottine", sac="besace",
                        casquette=True, acteur=True, gant=1, col_ouvert=True, grains=((.066, -.05, .098, .0026), (.052, -.05, .066, .0018), (.066, .05, .074, .0020))),
                   dict(haut=((.27, .32, .42), "fleurs"), bas=((.50, .15, .13), "toile"), sac=((.16, .14, .13), "toile"), casquette=((.94, .73, .32), "toile"),
                        sangle=((.60, .54, .43), "toile"), chaussure=(.27, .17, .13))),
    "flaneuse": (dict(H=1.68, geste="telephone", femme=True, haut="pull", cheveux=("long", (.30, .17, .09)), sac="main", graine=11, regard=-.1),
                 dict(haut=((.74, .31, .20), "maille"), bas=((.10, .11, .13), "jean"), sac=((.80, .74, .62), "toile"), chaussure=(.86, .85, .82))),
    "marin": (dict(H=1.81, geste="poches", haut="pull", teint="rose", cheveux=("barbe", (.42, .25, .12)), graine=21, regard=.35),
              dict(haut=((.90, .89, .85), "marin"), bas=((.20, .24, .32), "jean"), chaussure=(.33, .20, .12))),
    "photographe": (dict(H=1.72, geste="photo", haut="manteau", teint="mat", cheveux=("court", (.05, .04, .04)), sac="dos", graine=31),
                    dict(haut=((.78, .60, .12), "toile"), bas=((.28, .27, .24), "toile"), dessous=((.25, .27, .30), "toile"), sac=((.16, .20, .24), "toile"), chaussure=(.22, .22, .24))),
    "etudiante": (dict(H=1.64, geste="hanche", femme=True, haut="veste", teint="brun", cheveux=("chignon", (.04, .03, .03)), graine=41, regard=-.3),
                  dict(haut=((.22, .32, .47), "jean"), bas=((.07, .07, .08), "toile"), dessous=((.88, .80, .30), "toile"), chaussure=(.80, .30, .24))),
    "retraite": (dict(H=1.70, geste="montre", haut="chemise", teint="rose", corpulence=1.22, cheveux=("court", (.72, .71, .69)), graine=51, regard=-.25),
                 dict(haut=((.58, .68, .80), "carreaux"), bas=((.55, .48, .37), "toile"), chaussure=(.24, .16, .11))),
    "enfant": (dict(H=1.24, geste="debout", haut="tshirt", bas="short", teint="clair", cheveux=("court", (.45, .30, .16)), graine=61, regard=.2),
               dict(haut=((.16, .50, .62), "toile"), bas=((.30, .30, .34), "toile"), chaussure=(.75, .16, .14))),
    "lectrice": (dict(H=1.66, geste="assis", femme=True, haut="pull", teint="clair", cheveux=("carre", (.20, .12, .08)), graine=71),
                 dict(haut=((.34, .20, .36), "maille"), bas=((.22, .28, .40), "jean"), chaussure=(.12, .11, .11))),
    "assis": (dict(H=1.77, geste="assis", haut="tshirt", teint="fonce", cheveux=("court", (.03, .025, .025)), graine=81, regard=.45),
              dict(haut=((.84, .84, .82), "toile"), bas=((.36, .38, .28), "toile"), chaussure=(.90, .90, .88))),
}


def lin(c):
    return tuple(np.asarray(c, float) ** 2.2)


def une(nom):
    forme, etoffes = DISTRIBUTION[nom]
    p = personne(**forme)
    teint = np.array(TEINTS[forme.get("teint", "clair")])
    mat = {"peau": dict(couleur=lin(teint), rugosite=.55), "levre": dict(couleur=lin(teint * ((.90, .78, .76) if forme.get("acteur") else (.88, .70, .68))), rugosite=.45),
           "oeil": dict(couleur=lin((.80, .78, .75)), rugosite=.25), "iris": dict(couleur=lin((.07, .045, .03)), rugosite=.15),
           "cheveux": dict(image=meches(forme["cheveux"][1]), uv=5, rugosite=.6), "semelle": dict(couleur=lin((.78, .77, .74)), rugosite=.9),
           "chaussure": dict(couleur=lin(etoffes["chaussure"]), rugosite=.6), "telephone": dict(couleur=lin((.03, .03, .035)), rugosite=.2),
           "gant": dict(couleur=lin((.07, .07, .08)), rugosite=.8), "grain": dict(couleur=lin((.42, .27, .22)), rugosite=.7), "sourcil": dict(couleur=lin((.16, .11, .09)), rugosite=.8),
           "pattes": dict(image=meches((.40, .36, .33)), uv=5, rugosite=.8)}
    for q in ("haut", "bas", "dessous", "sac", "sangle", "casquette"):
        if q in etoffes:
            mat[q] = dict(image=tissu(*etoffes[q]), uv=4, rugosite=.9)
    n = ecrit_piece(SORTIE / f"{nom}.glb", p, mat)
    return f"{nom} : {n} triangles"


if __name__ == "__main__":
    SORTIE.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as ex:
        print("\n".join(ex.map(une, sys.argv[1:] or DISTRIBUTION)))
