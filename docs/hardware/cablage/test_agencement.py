#!/usr/bin/env python3
"""Le plan est sain, et ses contrôles VOIENT les fautes : chaque cas remet une erreur vécue
(22/12) et attend le constat écrit en clair. `python3 -m pytest test_agencement.py`."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import agencement_3d as A  # noqa: E402
import longueurs as L  # noqa: E402


def test_plan_sain():
    assert A.chevauchements() == []
    assert A.sorties_bloquees() == []
    assert A.fils_hors_chemins() == []


@pytest.mark.parametrize("nom, place, attendu", [
    ("conv_150", (0, 172, -95), "conv_150 ↔ moteur_g"),
    ("routeur", (-80, -62.5, 285.5), "COL-P#0 ↔ routeur"),          # vraie section de la colonne, à 45°
    ("voicetone", (-129, 0, 145), None),                            # tenu par son support : pas une faute
    ("relais", (12, -90, -130), "Support SmartDrive droit#1 ↔ relais"),
])
def test_chevauchement_vu(monkeypatch, nom, place, attendu):
    monkeypatch.setitem(L.PTS, nom, place)
    assert (attendu in A.chevauchements()) if attendu else A.chevauchements() == []


@pytest.mark.parametrize("nom, place, attendu", [
    ("relais_klaxon", (45, -100, 285), "étage 320 : routeur bute sur relais_klaxon"),
    ("voicetone", (0, 90, 145), "conv_5v_vision ne sort pas par le haut : voicetone"),
])
def test_sortie_bloquee_vue(monkeypatch, nom, place, attendu):
    monkeypatch.setitem(L.PTS, nom, place)
    assert attendu in A.sorties_bloquees()
