"""Exécuté PAR FreeCAD (lancé par planches_agencement.py) : une image par calque et par vue,
pour valider le plan ensemble par ensemble (demande de David, 21/12 : « c'est pas toujours
simple sur FreeCAD »).

Chaque planche montre un ou plusieurs calques en couleur, étiquettes et repères compris, et
la caisse + le torse en fantôme pour se repérer. Fond blanc, texte noir (lisible imprimé).
Ne rien importer du dépôt ici : la liste des planches vient de l'environnement (JSON).
"""
import json
import os

import FreeCAD as App
import FreeCADGui as Gui

PLANCHES = json.loads(os.environ["PLANCHES"])        # [{"fichier", "calques": [...]}]
CONTEXTE = json.loads(os.environ["PLANCHES_CONTEXTE"])
SORTIE = os.environ["PLANCHES_SORTIE"]
LARGEUR, HAUTEUR = 1600, 1200

# direction OÙ EST la caméra (x vers l'avant, y vers la gauche du robot, z vers le haut) et
# quel axe monte à l'écran
VUES = {
    "avant": ((1.0, -0.75, 0.6), (0, 0, 1)),        # 3/4 avant droit
    "arriere": ((-1.0, 0.75, 0.6), (0, 0, 1)),      # 3/4 arrière gauche
    "dessus": ((0.0, 0.0, 1.0), (1, 0, 0)),         # avant du robot en haut de l'image
    "droite": ((0.0, -1.0, 0.0), (0, 0, 1)),        # côté droit, l'avant à droite de l'image
}


def orientation(direction, haut):
    """Rotation de la caméra Coin (elle regarde vers son −z) pour qu'elle soit du côté
    `direction` de la scène, `haut` vers le haut de l'image."""
    # directions données dans le repère du robot ; le plan FreeCAD est tourné de −90° (fc_construire)
    z = App.Vector(direction[1], -direction[0], direction[2]).normalize()
    y = App.Vector(haut[1], -haut[0], haut[2])
    y = (y - z * y.dot(z)).normalize()
    x = y.cross(z)
    m = App.Matrix(x.x, y.x, z.x, 0, x.y, y.y, z.y, 0, x.z, y.z, z.z, 0, 0, 0, 0, 1)
    return App.Rotation(m)


# sans animation de caméra : sinon l'image part avant la fin du mouvement (vues décalées,
# vu au premier essai du 21/12)
App.ParamGet("User parameter:BaseApp/Preferences/View").SetBool("UseNavigationAnimations", False)
doc = App.openDocument(os.environ["AGENCEMENT_FICHIER"])
gdoc = Gui.getDocument(doc.Name)
vue = gdoc.activeView()

calques = {o.Label: o for o in doc.Objects if o.TypeId == "App::DocumentObjectGroup"
           and o.Label[:2].isdigit()}


def descendants(g):
    for o in g.Group:
        yield o
        if o.TypeId == "App::DocumentObjectGroup":
            yield from descendants(o)


# état d'origine : couleurs du texte et transparences, rendues à l'identique objet par objet
for o in doc.Objects:
    if o.TypeId == "App::Annotation":
        o.ViewObject.TextColor = (0.0, 0.0, 0.0)
transp = {o.Name: o.ViewObject.Transparency for o in doc.Objects
          if hasattr(o.ViewObject, "Transparency")}

for p in PLANCHES:
    montres = set(p["calques"])
    for o in doc.Objects:
        o.ViewObject.Visibility = False
    for nom, g in calques.items():
        if nom in montres or nom in CONTEXTE:
            g.ViewObject.Visibility = True
            fantome = nom in CONTEXTE and nom not in montres
            for o in descendants(g):
                if o.TypeId == "App::Annotation":
                    o.ViewObject.Visibility = not fantome
                    continue
                o.ViewObject.Visibility = True
                if o.Name in transp:
                    o.ViewObject.Transparency = 88 if fantome else transp[o.Name]
    # repères des fils de la famille de la planche (le calque 17 les mêle toutes)
    if p.get("reperes") and os.environ["PLANCHES_CALQUE_REPERES"] in calques:
        voulus = set(p["reperes"])
        for o in descendants(calques[os.environ["PLANCHES_CALQUE_REPERES"]]):
            if o.TypeId == "App::Annotation" and o.LabelText and o.LabelText[0] in voulus:
                o.ViewObject.Visibility = True
    # cadrage sur les éléments MONTRÉS (pas sur le fantôme) : le sujet remplit l'image
    sujets = [o for nom in montres if nom in calques for o in descendants(calques[nom])
              if o.TypeId != "App::Annotation" and o.TypeId != "App::DocumentObjectGroup"]
    for nom_vue, (direction, haut) in VUES.items():
        vue.setCameraOrientation(orientation(direction, haut), True)
        Gui.updateGui()
        Gui.Selection.clearSelection()
        for o in sujets:
            Gui.Selection.addSelection(o)
        Gui.SendMsgToActiveView("ViewSelection")
        Gui.Selection.clearSelection()
        Gui.updateGui()
        vue.saveImage(os.path.join(SORTIE, f"{p['fichier']}-{nom_vue}.png"), LARGEUR, HAUTEUR, "White")

os._exit(0)
