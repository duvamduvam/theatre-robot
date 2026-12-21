"""Exécuté par FreeCAD (lancé par agencement_freecad.py) : ouvre le plan, vue isométrique,
« tout voir ». Le centre de rotation de FreeCAD (mode « centre de la fenêtre ») tombe alors au
milieu du robot au lieu du haut du cadre (demande de David, 21/11)."""
import os

import FreeCAD as App
import FreeCADGui as Gui

App.openDocument(os.environ["AGENCEMENT_FICHIER"])
vue = Gui.ActiveDocument.ActiveView
vue.viewIsometric()
vue.fitAll()


def recadrer():
    # 21/12 (David : « le centre n'est pas au milieu ») : le premier « tout voir » part avant que
    # FreeCAD ait posé ses panneaux ; la vue rétrécit ensuite et le robot n'est plus au centre de
    # la fenêtre, autour duquel on tourne. On recadre une fois la fenêtre installée.
    v = Gui.ActiveDocument.ActiveView
    v.viewIsometric()
    v.fitAll()


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2500, recadrer)
