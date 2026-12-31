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


def test_reality_un_tour_d_un_trait_au_refrain_et_fini_de_face():
    sequence = lire("danse_reality")
    assert cap_final(sequence) == 0                                                    # rien à rattraper : face au public
    roues = [(round(t * 44.0, 2), paire) for t, paire in sequence["wheels"]]
    # « Dreams are my reality » : 40,10 s de la chanson, 13,47 s de la séquence. 6,28 s à 57,3°/s = 360°, sans un arrêt.
    tour = [i for i in roues if 13.47 <= i[0] <= 19.76]
    assert (tour[0], tour[-1]) == ((13.47, [-0.29, 0.29]), (19.75, [0, 0]))
    assert all(paire == [-0.29, 0.29] for _, paire in tour[:-1])
    # Dos au public (temps 33 à 41), il s'enlace : les roues se taisent.
    assert not [t for t, paire in roues if 27.1 <= t < 33.35 and paire[0]]


def test_staying_alive_tombe_avec_la_musique():
    sequence = lire("danse_staying_alive")
    assert cap_final(sequence) == 0
    roues = [t * 43.5 for t, paire in sequence["wheels"] if paire[0]]
    assert not [t for t in roues if 30.37 <= t < 32.69]                # le silence : rien ne tourne
    assert [v for t, v in sequence["left_arm"] if 30.00 < t * 43.5 < 30.30] == ["stop"]
