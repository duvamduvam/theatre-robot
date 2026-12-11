"""Partie pure du banc S4-d (tools/banc_s4_d.py) — sans réseau, valeurs GRAVÉES.

POURQUOI : l'épreuve « pas deux fois la même direction » compte d'abord sur des faits (texte
identique, objet ressassé) ; une erreur ici fausserait le verdict du lot.
"""
import importlib.util
import os

_OUTIL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "banc_s4_d.py")
_spec = importlib.util.spec_from_file_location("banc_s4_d", _OUTIL)
banc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banc)


def test_normalise():
    assert banc.normalise("  Didier  BOUDE la flaque. ") == "didier boude la flaque"
    assert banc.normalise(None) == ""


def test_faits_identiques_et_objet_ressasse():
    tours = [{"direction": "Il boude la flaque.", "objet": "flaque"},
             {"direction": None, "action": "rien"},
             {"direction": "il boude la flaque", "objet": "flaque", "action": "s_arreter"},
             {"direction": "La flaque, encore.", "objet": "flaque"},
             {"direction": "Toujours la flaque.", "objet": "flaque"}]
    assert banc.faits_directions(tours, 2) == {"directions": 4, "identiques": [2],
                                               "objets_ressasses": {"flaque": 4}, "arrets": 1}


def test_david_qui_en_parle_remet_le_compte_a_zero():
    tours = [{"direction": f"Flaque {k}.", "objet": "flaque"} for k in range(3)]
    tours.append({"david": "Et cette flaque ?", "direction": "Flaque 3.", "objet": "flaque"})
    assert banc.faits_directions(tours, 2)["objets_ressasses"] == {}


def test_scenes_gravees():
    assert {n: len(s["tours"]) for n, s in banc.SCENES.items()} == {"flaque": 6, "truc_rouge": 6, "silence": 6}
