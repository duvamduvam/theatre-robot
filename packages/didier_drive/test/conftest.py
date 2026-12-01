"""Tests hôte de didier_drive (sans ROS ni colcon build) — chez lui depuis L5-1 (D5).

Lancer : cd packages/didier_drive && ../../.venv/bin/python -m pytest -q -o addopts=
Les nœuds s'importent sous le rclpy FACTICE partagé (tests/factices/rclpy_factice.py, D36).
Règle : l'attendu est écrit EN DUR, jamais recalculé par le code testé.
"""
import os
import pathlib
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(ICI)                                  # packages/didier_drive
MONO = pathlib.Path(PKG).resolve().parents[1]

for chemin in (
    PKG,
    # theatre_contrats (pur) : le nom de `roues/battement` et les clés du protocole roues.
    str(MONO / "packages" / "theatre_contrats"),
    str(MONO / "tests" / "factices"),
):
    if chemin not in sys.path:
        sys.path.insert(0, chemin)
