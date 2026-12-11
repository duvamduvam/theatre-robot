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


def test_s4e_absents_cites():
    assert banc.absents_cites("Moi je vois surtout du Gravier et des pigeons.") == ["pigeon", "gravier"]
    assert banc.absents_cites("La sauce blanche, voilà.") == []
    assert banc.absents_cites(None) == []


def test_s4e_resume_compte_les_faits():
    mesure = {
        "bouche": [{"dit": "Des pigeons partout."}, {"dit": "Rien à signaler."}, {"erreur_bouche": "x"}],
        "regisseur_pigeons": [{"situation": "Un quai de gravier.", "direction": None},
                              {"situation": "Quai calme.", "direction": "Il râle."}],
        "consigne": [{"dit": "Une flaque, là-bas."}, {"action": "rien"}],
        "flaque": [[{"arret_accepte": True}, {"action": "rien"}], [{"action": "rien"}]],
        "refus": [[{"arret_accepte": True}], [{"erreur": "réseau"}]]}
    assert banc.resume_s4e(mesure) == {
        "bouche_absents": [1, 3], "regisseur_reprend_absents": [1, 2],
        "consigne_paroles": ["Une flaque, là-bas."], "flaque_arrets_en_marche": [1, 3],
        "refus_arrets": [1, 2], "erreurs": 2}


def test_s4e_scene_refus_gravee():
    assert banc.SCENE_REFUS == {"marche": True, "poi": "flaque", "tours": [
        ("C'est quoi ce truc en face ?", "Je n'y vais pas, mon patron me le reprocherait.")]}
