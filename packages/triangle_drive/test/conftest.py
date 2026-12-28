"""Tests hôte, sans ROS : cd packages/triangle_drive && ../../.venv/bin/python -m pytest -q -o addopts="""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
