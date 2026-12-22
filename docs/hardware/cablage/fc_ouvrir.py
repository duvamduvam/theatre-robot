"""Exécuté par FreeCAD (lancé par agencement_freecad.py) : ouvre le plan en vue isométrique,
le robot au centre de la fenêtre et le centre de rotation (mode « centre de la fenêtre ») au
milieu du robot (demande de David, 21/11 puis 21/12)."""
import os

import FreeCAD as App
import FreeCADGui as Gui
from pivy import coin

# Rotation autour de l'OBJET et non du milieu de la fenêtre (réglage « Mode de rotation : Centre de
# l'objet », valeur 2 dans View3DSettings.cpp) : au milieu de la fenêtre, le point rouge sortait du
# robot dès qu'on zoomait ou déplaçait la vue (David, 22/12)
App.ParamGet("User parameter:BaseApp/Preferences/View").SetInt("RotationMode", 2)
doc = App.openDocument(os.environ["AGENCEMENT_FICHIER"])


def centre_robot():
    """Milieu de la boîte englobante des volumes VISIBLES. « Tout voir » de FreeCAD compte aussi
    les étiquettes (texte à l'écran) : il cadrait sur un milieu décalé hors du robot (point rouge
    à côté du robot, capture de David du 21/12)."""
    bb = App.BoundBox()
    for o in doc.Objects:
        if hasattr(o, "Shape") and o.ViewObject.Visibility and not o.Shape.isNull():
            bb.add(o.Shape.BoundBox)
    return bb.Center


def recadrer():
    # le premier passage part avant que FreeCAD ait posé ses panneaux : on recommence une fois
    # la fenêtre installée (21/12)
    v = Gui.ActiveDocument.ActiveView
    v.viewIsometric()
    v.fitAll()
    cam = v.getCameraNode()
    c = centre_robot()
    d = cam.orientation.getValue().multVec(coin.SbVec3f(0, 0, -1))
    f = cam.focalDistance.getValue()
    cam.position.setValue(c.x - d[0] * f, c.y - d[1] * f, c.z - d[2] * f)


recadrer()

from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2500, recadrer)
