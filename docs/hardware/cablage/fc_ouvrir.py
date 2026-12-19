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
