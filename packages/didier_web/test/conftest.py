"""Tests hôte de didier_web (sans ROS ni colcon build) — chez lui depuis L5-4 (D5).

Lancer : cd packages/didier_web && ../../.venv/bin/python -m pytest -q -o addopts=
Avant L5-4, ces tests vivaient dans packages/didier_core/test/unit/ (le cœur portait les tests
d'un autre paquet). Même environnement qu'au cœur pour ce qu'ils importent : le module du pont
(web_bridge_node, rclpy simulé dans le test) et les données du mono-dépôt.
Règle : l'attendu est écrit EN DUR, jamais recalculé par le code testé.
"""
import os
import pathlib
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(ICI)                                  # packages/didier_web
MONO = pathlib.Path(PKG).resolve().parents[1]
PACKAGES = MONO / "packages"

# Racine des données lue par didier_core/robot_config.py (sinon : chemin conteneur).
# setdefault : un DIDIER_DATA_DIR posé par l'appelant l'emporte (essai sur d'autres données).
os.environ.setdefault("DIDIER_DATA_DIR", str(MONO / "data") + "/")

for chemin in (
    PKG,
    # Le cœur : validation_sim et l'aperçu des lumières lisent robot_config / robot_static.
    str(PACKAGES / "didier_core"),
    # dadou_utils_ros (lib partagée) et theatre_contrats (contrats purs : donnees, fils, stringtime).
    str(PACKAGES / "dadou_utils_ros"),
    str(PACKAGES / "theatre_contrats"),
    # Le rclpy factice partagé (D36) : mis à disposition, `import rclpy_factice`.
    str(MONO / "tests" / "factices"),
):
    if chemin not in sys.path:
        sys.path.insert(0, chemin)
