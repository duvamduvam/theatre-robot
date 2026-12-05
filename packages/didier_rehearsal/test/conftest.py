"""Tests hôte de didier_rehearsal (sans ROS ni colcon build) — chez lui depuis L5-4b (D5).

Lancer : cd packages/didier_rehearsal && ../../.venv/bin/python -m pytest -q -o addopts=
Avant L5-4b, ces tests vivaient dans packages/didier_core/test/unit/ (le cœur portait les tests
d'un autre paquet). Les nœuds (régisseur, suiveur, relais) se testent sous un rclpy simulé
DANS le test ; tout le reste est réel. Règle : l'attendu est écrit EN DUR, jamais recalculé.
"""
import os
import pathlib
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(ICI)                                  # packages/didier_rehearsal
MONO = pathlib.Path(PKG).resolve().parents[1]
PACKAGES = MONO / "packages"

# Racine des données (setdefault : un DIDIER_DATA_DIR posé par l'appelant l'emporte).
os.environ.setdefault("DIDIER_DATA_DIR", str(MONO / "data") + "/")

for chemin in (
    PKG,
    # Réglages du corps sûr : le régisseur en lit la garde d'« aller voir » (arête voulue, D4).
    str(PACKAGES / "didier_corps_sur"),
    # theatre_contrats : contrats purs (chat_move, topics, objets, journal, stringtime).
    str(PACKAGES / "theatre_contrats"),
    # Le rclpy factice partagé (D36) : mis à disposition, `import rclpy_factice`.
    str(MONO / "tests" / "factices"),
):
    if chemin not in sys.path:
        sys.path.insert(0, chemin)
