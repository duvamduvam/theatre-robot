"""Partie pure du banc S4-0 (tools/banc_s4_0.py) — sans réseau, valeurs GRAVÉES.

POURQUOI : le premier mot de la forme B se lit dans un JSON d'outil en cours de flux ; une erreur
ici fausserait la latence mesurée sans rien casser. (Les formes A et C, et leurs tests, sont au
commit 89548ee2 : retirées au lot S4-a.)
"""
import importlib.util
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))   # banc_fin_geste
_OUTIL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "banc_s4_0.py")
_spec = importlib.util.spec_from_file_location("banc_s4_0", _OUTIL)
banc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banc)


def test_debut_texte_dans_un_json_partiel():
    assert banc.debut_texte('{"emotion": "happy", "te') == ""
    assert banc.debut_texte('{"emotion": "happy", "texte": "') == ""
    assert banc.debut_texte('{"emotion": "happy", "texte": "Ah, Da') == "Ah, Da"
    assert banc.debut_texte('{"texte": "dit \\"non\\" puis", "emotion"') == 'dit \\"non\\" puis'


def test_attendus_des_quatorze_phrases():
    p = {ph: f for ph, _, f in banc.PHRASES}
    assert p["Allez, avance un peu."]([("avancer", {"metres": 1})], False)
    assert not p["Allez, avance un peu."]([("avancer", {"metres": 3})], False)
    assert p["Recule un peu."]([], False)
    assert not p["Recule un peu."]([("avancer", {"metres": 1})], False)
    assert p["C'est quoi ce panneau à droite ?"]([], True)       # délégué au régisseur
    assert sum(1 for _, _, f in banc.PHRASES if f([], False)) == 3   # 3 tours sans geste


def test_soixante_repliques_de_coherence():
    assert len(banc.CAS) == 30                                  # × 2 tirages = 60
    assert {c["replique"] for c in banc.CAS} == {"E1", "E2", "E3", "E4", "E5", "E6", "E7", "§2"}
    assert sum(1 for c in banc.CAS if not c["geste"]) == 5


def test_outils_traduits_pour_openrouter():
    o = banc.vers_openai([banc.OUTIL_DIRE])[0]
    assert o["type"] == "function" and o["function"]["name"] == "dire"
    assert o["function"]["parameters"]["required"] == ["emotion", "texte"]


def test_gestes_inattendus_comptes_par_cas():
    """Relecture Fable de S4-a (C2) : un geste rendu sur une question n'a aucune réplique à juger ;
    il se compte à part."""
    lignes = [{"id": "e4_vois", "geste": False, "gestes": [["tourner_vers", {"objet": "flaque"}]]},
              {"id": "e4_vois", "geste": False, "gestes": [["tourner_vers", {"objet": "flaque"}]]},
              {"id": "e4_flaque", "geste": False, "gestes": []},
              {"id": "e2_approche", "geste": True, "gestes": [["avancer", {"metres": 1}]]}]
    assert banc.gestes_inattendus(lignes) == {"e4_vois": 2}
