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
for nom in scene["calques"]:
    g = doc.addObject("App::DocumentObjectGroup", "Calque")
    g.Label = nom
    groupes[nom] = g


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
    if t == "point":                    # porteur d'une étiquette seule
        return Part.Vertex(V(*o["etiquette_pos"]))
    if t == "fil":
        morceaux = []
        pts = [V(*p) for p in o["points"]]
        for a, b in zip(pts, pts[1:]):
            d = b - a
            if d.Length < 0.5:
                continue
            morceaux.append(Part.makeCylinder(o["rayon"], d.Length, a, d))
            morceaux.append(Part.makeSphere(o["rayon"], b))
        return Part.makeCompound(morceaux)
    raise ValueError(t)


for o in scene["objets"]:
    if o["type"] == "point":            # étiquette seule, sans objet 3D
        et = doc.addObject("App::Annotation", "Etiquette")
        et.Label = o["nom"]
        et.LabelText = [o["etiquette"]]
        et.Position = App.Vector(*o["etiquette_pos"])
        groupes[o["calque"]].addObject(et)
        et.ViewObject.FontSize = o.get("taille_texte", 26)
        et.ViewObject.TextColor = (0.0, 0.0, 0.0)
        et.ViewObject.DisplayMode = "Screen"
        continue
    obj = doc.addObject("Part::Feature", "Objet")
    obj.Label = o["nom"]
    obj.Shape = forme(o)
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
            pos = App.Vector(*o["etiquette_pos"])
        else:
            bb = obj.Shape.BoundBox
            pos = App.Vector(bb.Center.x, bb.Center.y, bb.ZMax + 8)
        et = doc.addObject("App::Annotation", "Etiquette")
        et.Label = "nom : " + o["etiquette"]
        et.LabelText = [o["etiquette"]]
        et.Position = pos
        groupes[o["calque"]].addObject(et)
        ve = et.ViewObject
        ve.FontSize = o.get("taille_texte", 26)
        ve.TextColor = (0.0, 0.0, 0.0)
        ve.DisplayMode = "Screen"

doc.recompute()
doc.saveAs(cible)
os._exit(0)
