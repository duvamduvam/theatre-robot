"""Les objets du jeu dans `nantes` : ceux du monde `chantiers`, posés le long du parcours réel.

Textes (alias, lubie), emprises et collisions repris TELS QUELS de `chantiers` : une seule source à écrire.
Le dessin vient de formes.py, et la description suit ce qu'on VOIT (DESC).
Les monuments ne sont pas repris : le monde a les vrais, on ne donne ici que leur ancre et leur emprise.
"""
import xml.etree.ElementTree as ET
from math import atan2, cos, hypot, sin

import numpy as np
import yaml
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

import formes

MONUMENTS = ("nefs", "elephant", "carrousel", "grue_jaune", "anneaux", "hangar_bananes", "titan_grise", "loire")
ABSENTS = ("cale",)                     # rampe creusée dans le quai de `chantiers` : rien de tel sur le tracé réel
APRES = {"carrousel": "pigeon"}         # ordre réel de la marche : le Carrousel vient 200 m après l'Éléphant
ABSCISSE = {"nefs": 8.0, "elephant": 42.0}   # m sur le tracé, là où on les a sous les yeux ; les autres : au plus près
DESC = {"nefs": "hautes nefs d'acier vitrées", "elephant": "éléphant géant en bois", "carrousel": "grand manège rond en béton",
        "grue_jaune": "grande grue jaune sur pattes", "hangar_bananes": "long hangar, bars et terrasses",
        "pigeon": "gros pigeon gris sur un piquet", "poster_bizarre": "affiche violette, chat vert à lunettes"}   # ce qu'on VOIT ici
MARGE_TRACE, MARGE_OBSTACLE = 1.4, .4   # m


def rectangle(e):
    return translate(rotate(box(-e["demi_x"], -e["demi_y"], e["demi_x"], e["demi_y"]), e["cap"], (0, 0), use_radians=True), e["cx"], e["cy"])


def emprise_de(poly):
    """Rectangle orienté englobant, au format `emprise` de l'itinéraire."""
    r = poly.minimum_rotated_rectangle
    c = np.asarray(r.exterior.coords)
    d1, d2 = c[1] - c[0], c[2] - c[1]
    return dict(cx=r.centroid.x, cy=r.centroid.y, demi_x=hypot(*d1) / 2, demi_y=hypot(*d2) / 2, cap=atan2(d1[1], d1[0]))


def dessine(m, nom):
    """Remplace les formes simples par le maillage de `formes.py` ; les collisions ne bougent pas."""
    for l in list(m.iter("link")):
        for v in l.findall("visual"):
            l.remove(v)
        if l.find("collision") is None:
            m.remove(l)
    m.append(ET.fromstring(f'<link name="dessin"><visual name="v"><geometry><mesh><uri>model://nantes/objets/{nom}.glb</uri></mesh></geometry></visual></link>'))


def place(chantiers_yaml, chantiers_sdf, trace, route, terre, collisions, monuments):
    """-> (pois, modèles SDF). `monuments` : nom -> polygone au sol (None = pas d'emprise, la Loire : (x, y))."""
    src = yaml.safe_load(chantiers_yaml.read_text(encoding="utf8"))
    modeles = {m.get("name"): m for m in ET.parse(chantiers_sdf).getroot().iter("model")}
    vieux = LineString(src["waypoints"])
    route = LineString(route)
    pleins = unary_union([rectangle(dict(cx=x, cy=y, cap=a, demi_x=l / 2, demi_y=p / 2)) for x, y, _, a, l, p, _ in collisions])
    noms = [p for p in src["pois"] if p["name"] not in ABSENTS]
    for n, avant in APRES.items():
        p = noms.pop([q["name"] for q in noms].index(n))
        noms.insert([q["name"] for q in noms].index(avant) + 1, p)

    def cadre(ligne, s):
        s = min(max(s, 0), ligne.length - .5)
        p, q = (np.asarray(ligne.interpolate(k).coords[0]) for k in (s, s + .5))
        d = (q - p) / hypot(*(q - p))
        return p, d

    # Abscisse voulue : les monuments au plus près d'eux ; les autres répartis entre deux monuments, ordre gardé.
    s_mon = {n: ABSCISSE.get(n, trace.project(m if isinstance(m, Point) else m.centroid)) for n, m in monuments.items()}
    voulu, k = [], 0
    while k < len(noms):
        if noms[k]["name"] in s_mon:
            voulu.append(s_mon[noms[k]["name"]])
            k += 1
            continue
        fin = k
        while fin < len(noms) and noms[fin]["name"] not in s_mon:
            fin += 1
        a = voulu[-1] if voulu else 0
        b = s_mon[noms[fin]["name"]] if fin < len(noms) else trace.length
        assert b > a, f"monuments dans le désordre autour de {noms[k]['name']}"
        voulu += [a + (b - a) * (i + 1) / (fin - k + 1) for i in range(fin - k)]
        k = fin

    pois, xml, pris = [], [], []
    for p, s0 in zip(noms, voulu):
        n = p["name"]
        q = {c: v for c, v in p.items() if c not in ("x", "y", "emprise")}
        if n in monuments:
            m = monuments[n]
            # Ancre SUR le tracé, au plus près du monument : elle ne sert qu'à déclencher.
            x, y = route.interpolate(route.project(trace.interpolate(s0))).coords[0]
            q.update(x=x, y=y, desc=DESC.get(n, p["desc"]), radius=max(p["radius"], 6.0))
            if not isinstance(m, Point):
                q["emprise"] = emprise_de(m)
                e = rectangle(q["emprise"])
                if n not in ("nefs",):              # on passe SOUS les Nefs
                    assert e.distance(trace) > 1.0, f"{n} : emprise à {e.distance(trace):.2f} m du tracé"
            pois.append(q)
            continue
        ancien, dir0 = cadre(vieux, vieux.project(Point(p["x"], p["y"])))
        pose = [float(v) for v in modeles[n].find("pose").text.split()]
        lat = float(np.dot((pose[0] - ancien[0], pose[1] - ancien[1]), (-dir0[1], dir0[0])))
        cap0 = atan2(dir0[1], dir0[0])
        e0 = p["emprise"]
        for ds in sorted(np.arange(-24, 24.1, .5), key=abs):      # glisse jusqu'à une place libre
            c, d = cadre(trace, s0 + ds)
            cap = atan2(d[1], d[0])
            x, y = c + lat * np.array((-d[1], d[0]))
            t = cap - cap0
            tourne = lambda a, b: (x + (a - pose[0]) * cos(t) - (b - pose[1]) * sin(t), y + (a - pose[0]) * sin(t) + (b - pose[1]) * cos(t))
            cx, cy = tourne(e0["cx"], e0["cy"])
            e = dict(cx=cx, cy=cy, demi_x=e0["demi_x"], demi_y=e0["demi_y"], cap=e0["cap"] + t)
            r = rectangle(e)
            libre = p.get("plat") or min(r.distance(trace), r.distance(route)) > MARGE_TRACE - (.2 if n == "pelouse" else 0)
            if libre and terre.buffer(-.3).contains(r) and r.distance(pleins) > MARGE_OBSTACLE and all(r.distance(o) > 4 for o in pris):
                break
        else:
            raise SystemExit(f"{n} : aucune place libre autour de s = {s0:.0f} m")
        pris.append(r)
        q.update(x=x, y=y, emprise=e)
        pois.append(q)
        m = ET.fromstring(ET.tostring(modeles[n]))
        if n in DESC:
            q["desc"] = DESC[n]
        if n in formes.NOMS:
            dessine(m, n)
        m.find("pose").text = f"{x:.3f} {y:.3f} 0 0 0 {pose[5] + t:.5f}"
        xml.append(ET.tostring(m, encoding="unicode").strip())
    ecarts = [hypot(a["x"] - b["x"], a["y"] - b["y"]) for a, b in zip(pois, pois[1:])]
    assert min(ecarts) > 4.5, f"deux objets à {min(ecarts):.1f} m"
    for q in pois:                                        # même règle que chantiers : l'ancre se déclenche en suivant la route
        dist = route.distance(Point(q["x"], q["y"]))
        assert dist <= q["radius"] - 1 + .05, f"{q['name']} : ancre à {dist:.2f} m de la route, rayon {q['radius']}"
    return pois, xml


def arrondi(o):
    if isinstance(o, float):
        return round(float(o), 3)
    if isinstance(o, dict):
        return {k: arrondi(v) for k, v in o.items()}
    return o


# ---- passants : immobiles, hors du chemin de Didier -------------------------------------------------
# (abscisse sur le tracé, ce qu'ils regardent, qui). Sans rien à regarder, ils se parlent.
GROUPES = ((20, "elephant", ("retraite", "enfant", "flaneuse")), (92, None, ("marin", "etudiante")), (165, "carrousel", ("photographe",)),
           (250, None, ("flaneuse", "marin", "etudiante")), (330, None, ("retraite", "photographe")), (412, "grue_jaune", ("photographe", "marin")),
           (520, None, ("etudiante", "retraite")), (655, "anneaux", ("photographe", "flaneuse")), (745, "loire", ("marin", "enfant")),
           (850, None, ("flaneuse", "etudiante", "retraite")), (935, "hangar_bananes", ("marin", "etudiante")),
           (1100, "titan_grise", ("retraite", "enfant", "photographe")))
ASSIS, N_ASSIS = ("lectrice", "assis"), 9
ECART_TRACE = 4.5       # m : au-delà de la zone de ralentissement du corps sûr, Didier avance comme s'ils n'étaient pas là


def passants(trace, terre, collisions, monuments, pois, bancs, ecrans):
    """Modèles SDF des passants : une collision cylindrique chacun, comme le partenaire. `ecrans` : les murs, qui cachent la vue."""
    pleins = unary_union([rectangle(dict(cx=x, cy=y, cap=a, demi_x=l / 2, demi_y=p / 2)) for x, y, _, a, l, p, _ in collisions])
    jeu = unary_union([rectangle(q["emprise"]) for q in pois if "emprise" in q])
    xml = []

    def pose(nom, x, y, cap, av=0.0):
        k = len(xml)
        xml.append(f'<model name="passant_{k:02d}"><static>true</static><pose>{x:.3f} {y:.3f} 0 0 0 {cap:.4f}</pose><link name="corps">'
                   f'<collision name="collision"><pose>{av} 0 .85 0 0 0</pose><geometry><cylinder><radius>.28</radius><length>1.7</length></cylinder></geometry></collision>'
                   f'<visual name="v"><geometry><mesh><uri>model://nantes/gens/{nom}.glb</uri></mesh></geometry></visual></link></model>')

    for s0, vers, qui in GROUPES:
        but = monuments[vers] if vers else None
        but = but if but is None or isinstance(but, Point) else but.centroid
        rayon = .35 + .42 * (len(qui) - 1)
        for ds, lat in sorted(((ds, lat) for ds in np.arange(-26, 26.1, 2) for lat in (*np.arange(5.5, 11.1, .5), *-np.arange(5.5, 11.1, .5))),
                              key=lambda q: abs(q[0]) + 1.5 * (abs(q[1]) - 5.5)):
            p, q = (np.asarray(trace.interpolate(s0 + ds + e).coords[0]) for e in (0, .5))
            d = (q - p) / hypot(*(q - p))
            c = p + lat * np.array((-d[1], d[0]))
            rond = Point(c).buffer(rayon)
            if (rond.distance(trace) > ECART_TRACE and terre.buffer(-.8).contains(rond) and rond.distance(pleins) > .5 and rond.distance(jeu) > 3
                    and (vers in (None, "hangar_bananes") or not ecrans.intersects(LineString([c, (but.x, but.y)])))):
                break
        else:
            raise SystemExit(f"passants : aucune place libre autour de s = {s0} m")
        if vers:
            cap = atan2(but.y - c[1], but.x - c[0])
            for i, nom in enumerate(qui):
                e = (i - (len(qui) - 1) / 2) * .8
                pose(nom, c[0] - e * np.sin(cap), c[1] + e * np.cos(cap), cap + .12 * (-1) ** i)
        else:
            for i, nom in enumerate(qui):
                a = atan2(d[1], d[0]) + 2 * np.pi * i / len(qui) + .5
                pose(nom, c[0] + rayon * cos(a) * .85, c[1] + rayon * sin(a) * .85, a + np.pi)

    proches = sorted((b for b in bancs if ECART_TRACE < Point(b[:2]).distance(trace) < 22), key=lambda b: trace.project(Point(b[:2])))
    for i, k in enumerate(np.linspace(0, len(proches) - 1, min(N_ASSIS, len(proches))).astype(int)):
        x, y, cap = proches[k]
        c = .5 * (-1) ** i
        pose(ASSIS[i % 2], x - .04 * cos(cap) - c * sin(cap), y - .04 * sin(cap) + c * cos(cap), cap, .3)
    return xml
