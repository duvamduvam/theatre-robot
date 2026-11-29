"""Tests hôte de telecommande_core (sans ROS ni colcon build).

Lancer : cd packages/telecommande_core && ../../.venv/bin/python -m pytest -q -o addopts=
Règle (spec L3 décision 7) : l'attendu est écrit EN DUR, jamais recalculé par le code testé ;
une règle faussée doit faire rougir au moins un test (mutation, notée dans la PR).
"""
import pathlib
import sys

PKG = pathlib.Path(__file__).resolve().parents[1]
MONO = PKG.parents[1]
# didier_web, didier_corps_sur : seulement pour COMPARER nos messages à ceux de la page scène et au
# contrat du corps sûr (jamais importés par le code).
for chemin in (PKG, MONO / "packages" / "theatre_contrats", MONO / "packages" / "theatre_gabarit",
               MONO / "packages" / "didier_web", MONO / "packages" / "didier_corps_sur"):
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))
