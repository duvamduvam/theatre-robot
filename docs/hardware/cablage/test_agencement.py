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
    assert A.fils_en_l_air() == []


@pytest.mark.parametrize("nom, place, attendu", [
    ("conv_150", (0, 172, -95), "conv_150 ↔ moteur_g"),
    ("routeur", (-80, -62.5, 285.5), "COL-P#0 ↔ routeur"),          # vraie section de la colonne, à 45°
    ("voicetone", (-129, 0, 145), None),                            # tenu par son support : pas une faute
    ("smartdrive_g", (125, 0, -85), None),                          # 4 d'air : serré, pas une collision
    ("smartdrive_g", (135, 0, -85), "smartdrive_d ↔ smartdrive_g"),
    ("odometrie", (95, 127, -8), "odometrie ↔ tole avant gauche"),  # trop haute
    ("odometrie", (120, 0, -30), "odometrie ↔ smartdrive_g"),        # une ancienne place entre les moteurs
])
def test_chevauchement_vu(monkeypatch, nom, place, attendu):
    monkeypatch.setitem(L.PTS, nom, place)
    assert (attendu in A.chevauchements()) if attendu else A.chevauchements() == []


@pytest.mark.parametrize("nom, place, attendu", [
    ("relais_klaxon", (45, -100, 285), "étage 320 : routeur bute sur relais_klaxon"),
    ("voicetone", (0, 90, 145), "conv_5v_vision ne sort pas par le haut : voicetone"),
    ("smartdrive_g", (145, 0, -85), "smartdrive_g ne sort pas par le haut : rebord avant"),
])
def test_sortie_bloquee_vue(monkeypatch, nom, place, attendu):
    monkeypatch.setitem(L.PTS, nom, place)
    assert attendu in A.sorties_bloquees()


@pytest.mark.parametrize("points, attendu", [
    ([(-80, -88, -50), (78, -88, -50)], "mm en l'air dans la caisse"),       # couloir 24 V à mi-hauteur, comme avant le 24/12
    ([(-80, -88, -143), (0, -145, -143), (78, -145, -143)], "traverse barre_moteurs"),
])
def test_fil_en_l_air_vu(monkeypatch, points, attendu):
    monkeypatch.setitem(L.CHEMINS, "CAI-24", {"points": points})
    L._echantillons.cache_clear(), L._jonction.cache_clear()
    try:
        assert any(attendu in d for d in A.fils_en_l_air())
    finally:
        L._echantillons.cache_clear(), L._jonction.cache_clear()


def test_adoucir_garde_les_bouts():
    tr = L.adoucir([(0, 0, 0), (100, 0, 0), (100, 100, 0)], 20)
    assert tr[0] == ((0, 0, 0), (80, 0, 0)) and tr[-1] == ((100, 20, 0), (100, 100, 0))
    assert [round(c, 2) for c in tr[1][1]] == [94.14, 5.86, 0]              # milieu d'un arc de rayon 20
