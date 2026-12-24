"""Exécuté PAR FreeCAD (lancé par agencement_freecad.py) : construit agencement.FCStd depuis le
JSON de scène. Ne rien importer du dépôt ici : tout vient du JSON.
"""
import json
import os

import FreeCAD as App
import FreeCADGui as Gui
import Part

scene = json.load(open(os.environ["AGENCEMENT_SCENE"], encoding="utf-8"))
cible = os.environ["AGENCEMENT_SORTIE"]

doc = App.newDocument("Agencement_Didier")
groupes = {}
reperes = {}            # calque → sous-groupe « repères », masqué à l'ouverture
# Étiquettes lisibles (David 21/12 : « titres très peu lisibles ») : texte clair sur le fond
# sombre de FreeCAD, nom court dans la vue (le nom complet reste dans l'arbre), et les petits
# repères (fils, chemins, bornes, connecteurs) rangés dans un sous-groupe masqué de leur calque :
# masquer le calque masque toujours ses étiquettes (David 03/12), ESPACE sur « repères » les montre.
TEXTE = (1.0, 1.0, 0.85)


def court(texte):
    for sep in (" (", ", "):
        texte = texte.split(sep)[0]
    return texte


def ranger(o, et):
    if o.get("detail") or o.get("taille_texte", 26) < 26:
        c = o["calque"]
        if c not in reperes:
            g = doc.addObject("App::DocumentObjectGroup", "Reperes")
            g.Label = "repères (" + c + ")"
            groupes[c].addObject(g)
            reperes[c] = g
        reperes[c].addObject(et)
        et.ViewObject.Visibility = False
    else:
        groupes[o["calque"]].addObject(et)


for nom in scene["calques"]:
    g = doc.addObject("App::DocumentObjectGroup", "Calque")
    g.Label = nom
    groupes[nom] = g


# Repère du robot (x vers l'avant, y vers sa gauche) tourné de −90° autour de z pour FreeCAD,
# dont la vue « Avant » regarde depuis −y (David 21/12 : « pourquoi la vue avant est le côté ? ») :
# l'avant du robot passe en −y, sa gauche en +x (la droite de qui le regarde de face).
def R(p):
    return App.Vector(p[1], -p[0], p[2])


def couleur(hexa):
    h = hexa.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def forme(o):
    t = o["type"]
    V = App.Vector
    if t == "boite":
        return Part.makeBox(*o["taille"], V(*o["origine"]))
    if t == "boite_tournee":
        b = Part.makeBox(*o["taille"], V(*o["origine"]))
        b.rotate(V(0, 0, 0), V(0, 0, 1), o["angle_z"])
        return b
    if t == "cylindre":
        base, axe = V(*o["base"]), V(*o["axe"])
        if o["axe"][2] == 0:            # roues/épaules : cylindre centré sur la base
            base = base - axe * (o["hauteur"] / 2)
        return Part.makeCylinder(o["rayon"], o["hauteur"], base, axe)
    if t == "sphere":
        return Part.makeSphere(o["rayon"], V(*o["centre"]))
    if t == "prisme":
        pts = [V(x, y, o["z"]) for x, y in o["points"]]
        face = Part.Face(Part.makePolygon(pts + [pts[0]]))
        return face.extrude(V(0, 0, o["hauteur"]))
    if t == "prisme_regulier":
        import math
        c = o["centre"]
        pts = [V(c[0] + o["rayon"] * math.cos(math.radians(o["rotation"] + k * 360 / o["cotes"])),
                 c[1] + o["rayon"] * math.sin(math.radians(o["rotation"] + k * 360 / o["cotes"])), c[2])
               for k in range(o["cotes"])]
        return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, o["hauteur"]))
    if t == "goulotte":                 # section 25 × larg, à plat contre le pan de normale n
        morceaux = []
        for tr in o["troncons"]:
            a, d = V(*tr["p"]), V(*tr["q"]) - V(*tr["p"])
            n = V(*tr["n"], 0)
            w = d.cross(n)
            w.normalize()
            w, n = w * tr["larg"], n * 25
            c = a - w * 0.5 - n * 0.5
            morceaux.append(Part.Face(Part.makePolygon([c, c + w, c + w + n, c + n, c])).extrude(d))
        return Part.makeCompound(morceaux)
    if t == "point":                    # porteur d'une étiquette seule
        return Part.Vertex(V(*o["etiquette_pos"]))
    if t == "fil":
        morceaux = []
        for tr in o["troncons"]:        # (p, q) droit ; (p, milieu, q) = coin arrondi
            p = [V(*c) for c in tr]
            if len(p) == 2:
                morceaux.append(Part.makeCylinder(o["rayon"], (p[1] - p[0]).Length, p[0], p[1] - p[0]))
            else:
                arc = Part.Arc(*p).toShape()
                cercle = Part.Wire(Part.makeCircle(o["rayon"], p[0], arc.tangentAt(arc.FirstParameter)))
                morceaux.append(Part.Wire(arc).makePipe(cercle))
            morceaux.append(Part.makeSphere(o["rayon"], p[-1]))
        return Part.makeCompound(morceaux)
    if t == "anneaux":
        return Part.makeCompound([Part.makeBox(*a["taille"], V(*[c - d / 2 for c, d in zip(a["centre"], a["taille"])]))
                                  for a in o["anneaux"]])
    raise ValueError(t)


for o in scene["objets"]:
    if o["type"] == "point":            # étiquette seule, sans objet 3D
        et = doc.addObject("App::Annotation", "Etiquette")
        et.Label = o["nom"]
        et.LabelText = [court(o["etiquette"])]
        et.Position = R(o["etiquette_pos"])
        et.ViewObject.FontSize = o.get("taille_texte", 26)
        et.ViewObject.TextColor = TEXTE
        ranger(o, et)
        et.ViewObject.DisplayMode = "Screen"
        continue
    obj = doc.addObject("Part::Feature", "Objet")
    obj.Label = o["nom"]
    forme_robot = forme(o)
    forme_robot.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), -90)
    obj.Shape = forme_robot
    groupes[o["calque"]].addObject(obj)
    vo = obj.ViewObject
    vo.ShapeColor = couleur(o["couleur"])
    vo.Transparency = int(o.get("transparence", 0))
    if o["type"] == "fil":
        vo.LineColor = couleur(o["couleur"])

    # Nom écrit dans la vue 3D, face à l'écran, rangé dans le MÊME calque que l'objet : masquer
    # le calque masque aussi son étiquette (demande de David, 03/12)
    if o.get("etiquette"):
        if o.get("etiquette_pos"):
            pos = R(o["etiquette_pos"])
        else:
            bb = obj.Shape.BoundBox
            pos = App.Vector(bb.Center.x, bb.Center.y, bb.ZMax + 8)
        et = doc.addObject("App::Annotation", "Etiquette")
        et.Label = "nom : " + o["etiquette"]
        et.LabelText = [court(o["etiquette"])]
        et.Position = pos
        ve = et.ViewObject
        ve.FontSize = o.get("taille_texte", 26)
        ve.TextColor = TEXTE
        ranger(o, et)
        ve.DisplayMode = "Screen"

doc.recompute()
for g in reperes.values():
    g.ViewObject.Visibility = False
doc.saveAs(cible)
os._exit(0)
