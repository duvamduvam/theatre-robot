"""Partie pure du banc S4-0 (tools/banc_s4_0.py) — sans réseau, valeurs GRAVÉES.

POURQUOI : le premier mot de la forme B se lit dans un JSON d'outil en cours de flux, et celui de
la forme A en sautant la ligne GESTE ; une erreur ici fausserait la latence mesurée sans rien
casser. Et les gestes de la forme A doivent se traduire dans le vocabulaire des outils, sinon
« bon outil » ne compare pas les formes sur les mêmes attendus.
"""
import importlib.util
import os

_OUTIL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "banc_s4_0.py")
_spec = importlib.util.spec_from_file_location("banc_s4_0", _OUTIL)
banc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banc)


def test_debut_texte_dans_un_json_partiel():
    assert banc.debut_texte('{"emotion": "happy", "te') == ""
    assert banc.debut_texte('{"emotion": "happy", "texte": "') == ""
    assert banc.debut_texte('{"emotion": "happy", "texte": "Ah, Da') == "Ah, Da"
    assert banc.debut_texte('{"texte": "dit \\"non\\" puis", "emotion"') == 'dit \\"non\\" puis'


def test_forme_a_la_ligne_geste_n_est_pas_dite():
    assert banc.dit_forme_a("GES") == ""                       # peut encore devenir GESTE
    assert banc.dit_forme_a('GESTE {"avancer": 1}\n') == ""
    assert banc.dit_forme_a('GESTE {"avancer": 1}\nJ\'y') == "J'y"
    assert banc.dit_forme_a("Ah") == "Ah"                      # ne peut pas devenir GESTE
    assert banc.dit_forme_a("GE") == ""
    assert banc.dit_forme_a("GE", fini=True) == "GE"


def test_forme_a_traduite_en_outils():
    texte = 'GESTE {"tourner": -90}\nJe regarde. {"emotion": "happy", "regarder": 60}'
    assert banc.appels_forme_a(texte) == [("tourner", {"cote": "droite"}),
                                          ("regarder", {"cible": "gauche"})]
    assert banc.appels_forme_a('GESTE {"tourner": 180}') == [("tourner", {"cote": "demi_tour"})]
    assert banc.appels_forme_a('GESTE {"marche": "stop"}') == [("s_arreter", {})]
    assert banc.appels_forme_a('Non. {"emotion": "sad"}') == []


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


def test_forme_b_sans_json_de_fin():
    prompt = banc.sans_json(banc.personas.compose_system_prompt("bougon", "David", move=False))
    assert "JSON" not in prompt
    assert "Émotions possibles" in prompt


def test_outils_traduits_pour_openrouter():
    o = banc.vers_openai([banc.OUTIL_DIRE])[0]
    assert o["type"] == "function" and o["function"]["name"] == "dire"
    assert o["function"]["parameters"]["required"] == ["emotion", "texte"]
