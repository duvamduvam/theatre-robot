"""Danses (tools/danses.py) : les fichiers du dépôt sont ceux de l'outil, et ils tombent sur les temps relevés."""
import importlib.util
import json
import pathlib

import pytest

MONO = pathlib.Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("danses", MONO / "packages/didier_jeu/tools/danses.py")
danses = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(danses)


def lire(nom):
    return json.loads((MONO / "data/json/sequences/bugs-joues" / (nom + ".json")).read_text())


@pytest.mark.parametrize("fabrique", [danses.reality, danses.staying_alive])
def test_le_fichier_est_celui_de_l_outil(fabrique):
    nom, sequence = fabrique()
    assert lire(nom) == json.loads(json.dumps(sequence))


def cap_final(sequence):
    """Le cap final (°), à 57,3°/s ; la dernière image est un arrêt."""
    duree, cap = sequence["duration"] / 1000.0, 0.0
    images = sequence["wheels"]
    for (t, (_, droite)), (suivante, _) in zip(images, images[1:]):
        cap += (droite / 0.29) * 57.296 * (suivante - t) * duree
    return round(cap)


def test_reality_un_tour_au_refrain_et_fini_de_face():
    sequence = lire("danse_reality")
    assert cap_final(sequence) == 360                                                  # un tour : face au public
    # Le tour part à 40,10 s de la chanson, 13,47 s de la séquence ; il est fini avant l'immobilité (temps 32).
    departs = [round(t * 41.0, 2) for (t, p), (_, avant) in zip(sequence["wheels"][1:], sequence["wheels"]) if p[0] and not avant[0]]
    assert 13.47 in departs
    assert not [t for t in departs if 25.57 <= t < 32.70]              # temps 32 à 40 : plus rien ne bouge


def test_staying_alive_tombe_avec_la_musique():
    sequence = lire("danse_staying_alive")
    assert cap_final(sequence) == 0
    roues = [t * 43.5 for t, paire in sequence["wheels"] if paire[0]]
    assert not [t for t in roues if 32.70 <= t < 35.01]                # le silence : rien ne tourne
    assert [v for t, v in sequence["left_arm"] if 32.32 < t * 43.5 < 32.62] == ["stop"]
