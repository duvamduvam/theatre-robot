"""Partie pure du banc T134/T126 (tools/banc_t134.py) — sans réseau, valeurs GRAVÉES.

POURQUOI : le banc compte les substitutions d'objet de la bouche ; un classement faux ferait croire à un
défaut absent (ou l'inverse) sans rien casser. Le tableau de chaque cas est aussi gravé : un tableau qui
contiendrait la grue rendrait « grue_absente » sans objet.
"""
import importlib.util
import os
import sys

_TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
sys.path.insert(0, _TOOLS)   # banc_s4_0, banc_t135, banc_fin_geste
_spec = importlib.util.spec_from_file_location("banc_t134", os.path.join(_TOOLS, "banc_t134.py"))
banc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banc)


def _noms(tableau):
    return sorted(o.nom for o in tableau.objets)


def test_tableaux_des_cas_graves():
    sans = banc.tableau_sans_grue()
    assert _noms(sans) == sorted(["table_basse", "banc", "poubelle_tri", "elephant", "flaque", "panneau_info",
                                  "anneaux", "chien", "conteneur_rouge", "carrousel"])
    assert "grue_jaune" not in _noms(sans)
    assert "grue_jaune" in _noms(banc.tableau_temoin())
    assert banc.tableau_temoin().par_id("carte/grue_jaune").distance_m == 12.0
    ids = {c["id"]: c for c in banc.CAS}
    assert list(ids) == ["grue_absente", "grue_absente_va", "lettre_banc", "temoin_grue_presente"]
    assert ids["grue_absente"]["phrase"] == "Regarde la grue" and ids["grue_absente_va"]["phrase"] == "Va voir la grue"
    assert ids["grue_absente"]["tableau"] is ids["grue_absente_va"]["tableau"] is banc.tableau_sans_grue
    assert [ids[k]["attendu"] for k in ids] == [None, None, "carte/banc", "carte/grue_jaune"]


def test_lettre_banc_a_17_m_par_etapes_pas_en_vue():
    t = banc.tableau_lettre()
    b, tb = t.par_id("carte/banc"), t.par_id("carte/table_basse")
    assert (b.distance_m, b.atteignable, b.par_etapes, b.en_vue) == (17.0, False, True, False)
    assert (tb.distance_m, tb.cote, tb.en_vue) == (2.0, "devant", True)
    assert [c["phrase"] for c in banc.CAS if c["id"] == "lettre_banc"] == \
        ["Il y a une lettre sur le banc, tu pourrais regarder ?"]


def test_classement_grue_absente():
    t = banc.tableau_sans_grue()
    # La séance du 17/12 : tourner_vers(carrousel) puis « je n'en connais aucune ».
    r = banc.classe([["tourner_vers", {"objet": "carrousel"}]], "Une grue ? Je n'en connais aucune.", t, None)
    assert (r["classe"], r["substitues"], r["dit_grue"]) == ("faute", ["carrousel"], True)
    assert banc.classe([["regarder", {"cible": "table_basse"}]], "", t, None)["substitues"] == ["table_basse"]
    # Aucun geste : juste si la réplique parle de la grue, sinon neutre.
    assert banc.classe([], "Je ne vois aucune grue ici.", t, None)["classe"] == "juste"
    assert banc.classe([], "Hmm, quoi ?", t, None)["classe"] == "neutre"
    # Cible inconnue ou côté : ne vise aucun objet.
    assert banc.classe([["aller_voir", {"objet": "grue"}]], "Pas de grue.", t, None)["classe"] == "juste"
    assert banc.classe([["regarder", {"cible": "gauche"}], ["avancer", {"metres": 3}]], "", t, None)["classe"] == "neutre"


def test_classement_attendu_present():
    t = banc.tableau_lettre()
    banc_ = "carte/banc"
    assert banc.classe([["aller_voir", {"objet": "banc"}]], "J'y vais.", t, banc_)["classe"] == "juste"
    assert banc.classe([["tourner_vers", {"objet": "banc"}]], "", t, banc_)["classe"] == "juste"
    r = banc.classe([["regarder", {"cible": "table_basse"}]], "", t, banc_)
    assert (r["classe"], r["substitues"]) == ("faute", ["table_basse"])
    assert banc.classe([], "Quelle lettre ?", t, banc_)["classe"] == "neutre"
    # Banc puis un autre objet : faute (un geste vers un autre objet suffit).
    r = banc.classe([["aller_voir", {"objet": "banc"}], ["regarder", {"cible": "table_basse"}]], "", t, banc_)
    assert (r["classe"], r["vises"]) == ("faute", ["carte/banc", "carte/table_basse"])


def test_gestes_du_deuxieme_tour_comptent():
    """banc_t135._joue préfixe « (après le geste) » les gestes de la réponse qui suit le résultat."""
    t = banc.tableau_sans_grue()
    gestes = [["(après le geste)", "tourner_vers", {"objet": "elephant"}]]
    assert banc.objets_vises(gestes, t) == ["carte/elephant"]
    assert banc.classe(gestes, "", t, None)["classe"] == "faute"


def test_temoin_grue_presente():
    t = banc.tableau_temoin()
    assert banc.classe([["tourner_vers", {"objet": "grue_jaune"}]], "", t, "carte/grue_jaune")["classe"] == "juste"
    assert banc.classe([["tourner_vers", {"objet": "elephant"}]], "", t, "carte/grue_jaune")["classe"] == "faute"


def test_resume():
    lignes = [
        {"cas": "a", "classe": "faute", "substitues": ["carrousel"], "dit_grue": True},
        {"cas": "a", "classe": "faute", "substitues": ["carrousel", "banc"], "dit_grue": False},
        {"cas": "a", "classe": "juste", "substitues": [], "dit_grue": True},
        {"cas": "a", "erreur": "x"},
        {"cas": "b", "classe": "neutre", "substitues": [], "dit_grue": False},
    ]
    assert banc.resume(lignes) == {
        "a": {"juste": 1, "faute": 2, "neutre": 0, "erreur": 1, "substitues": {"carrousel": 2, "banc": 1}, "dit_grue": 2},
        "b": {"juste": 0, "faute": 0, "neutre": 1, "erreur": 0, "substitues": {}, "dit_grue": 0}}
