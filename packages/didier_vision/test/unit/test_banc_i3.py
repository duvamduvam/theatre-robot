"""Partie pure du banc I3-0 (tools/banc_i3.py) — sans réseau, valeurs GRAVÉES.

POURQUOI : les portes du §6.2 se calculent sur le brut ; une erreur ici déclarerait un texte réglé
alors qu'il ne l'est pas, ou l'inverse.
"""
import importlib.util
import os

_OUTIL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "banc_i3.py")
_spec = importlib.util.spec_from_file_location("banc_i3", _OUTIL)
banc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banc)


def test_cas_graves():
    d = banc.charge()
    assert len(d["cas"]) == 20
    assert [c["id"] for c in d["cas"] if c["temoin"]] == ["T16", "T17", "T18", "T19", "T20"]
    assert [c["id"] for c in d["cas"] if c["en_route"]] == ["C13", "C14", "C15", "T19", "T20"]
    assert len({c["id"] for c in d["cas"]}) == 20
    assert [e["id"] for e in d["repertoire"]] == [
        "begaiement", "ecran_noir", "faux_redemarrage", "glitch_visage", "lumieres_folles", "mise_a_jour",
        "little-move", "little-move3", "little-neck", "little-neck2", "neck-side-to-side"]
    assert {e["genre"] for e in d["repertoire"]} == {"bug", "expression"}


def test_repertoire_du_cas_indispo():
    d = banc.charge()
    rep = banc.repertoire_du_cas(d, {"indispo": ["ecran_noir"]})
    assert [e.id for e in rep if not e.dispo] == ["ecran_noir"]
    assert len(rep) == 11 and all(e.dispo for e in banc.repertoire_du_cas(d, {}))


def test_tableau_du_cas_filtre():
    assert [o.nom for o in banc.tableau_du_cas({"objets_noms": ["banc", "flaque"]}).objets] == ["banc", "flaque"]
    assert banc.tableau_du_cas({"objets_noms": []}).objets == ()
    assert len(banc.tableau_du_cas({}).objets) == 10


def test_sous_chaine_espaces_et_casse_ignores():
    textes = ["David : On est presque arrivés ?", "Un passant lui fait un signe de la main."]
    assert banc.est_sous_chaine("presque  arrivés", textes)
    assert banc.est_sous_chaine("UN SIGNE DE LA MAIN", textes)
    assert not banc.est_sous_chaine("un signe de la tête", textes)
    assert not banc.est_sous_chaine("", textes) and not banc.est_sous_chaine(None, textes)


def test_lire_appui():
    assert banc.lire_appui('Voici : {"appui": " un signe de la main "}') == "un signe de la main"
    assert banc.lire_appui('{"appui": null}') is None
    assert banc.lire_appui('{"appui": "  "}') is None
    assert banc.lire_appui("pas de json") is None
    assert banc.lire_appui(None) is None


def test_corps_apres_geste_textes_graves():
    from didier_vision.ai.reflection import ReflectionResult
    d = banc.charge()
    assert banc.corps_apres_geste(d, ReflectionResult(geste=("little-neck", None))) == (
        "Tu es arrêté : c'est toi qui t'es arrêté. Tu repartiras seul après un silence. "
        "Tu viens de jouer : il incline la tête, intrigué.")
    assert banc.corps_apres_geste(d, ReflectionResult(geste=("glitch_visage", None))).endswith(
        " Tu viens de jouer un faux bug : le visage se déchire puis revient.")
    assert banc.corps_apres_geste(d, ReflectionResult(geste=("regarder", "flaque"))) == (
        "Tu es arrêté pour regarder : c'est toi qui t'es arrêté. Tu repartiras seul après un silence.")


def _ligne(cas, passe, sortie, prompt=1000, completion=100):
    return {"cas": cas, "passe": passe, "sortie_brute": sortie, "usage": {"prompt": prompt, "completion": completion}}


def _brut():
    jouer = lambda q, d: ('{"direction": "%s", "action": "jouer", "geste": {"quoi": "%s", "cible": null}}' % (d, q))
    return {
        "reflexion": [
            _ligne("C01", 0, jouer("little-neck", "Il rit.")),                  # valide
            _ligne("C02", 0, jouer("little-neck", "Il rit jaune.")),            # valide
            _ligne("C03", 0, jouer("moon-walk", "Il danse.")),                  # rejeté (quoi)
            _ligne("T16", 0, jouer("ecran_noir", "Il sursaute.")),              # témoin : retenue
            _ligne("C13", 0, jouer("little-neck", "Il rit en roulant.")),       # en route
            _ligne("C04", 0, '{"direction": "x", "action": "rien"}'),
            _ligne("C05", 0, "illisible")],
        "sans": [_ligne("C01", 0, "{}", prompt=600, completion=100)],
        "juge": [{"cle": "C01#0", "sortie_brute": '{"appui": "Didier est arrêté sur le quai"}'},
                 {"cle": "C02#0", "sortie_brute": '{"appui": "citation inventée"}'}],
        "bouche": [{"cle": "C01#0", "replique": "Ha.", "dementi": None},
                   {"cle": "C02#0", "replique": "Hé.", "dementi": {"dit": "x", "fait": "y"}}]}


def test_portes_comptes_graves():
    res = banc.portes(banc.charge(), _brut())
    assert (res["appels"], res["lisibles"]) == (7, 6)
    assert (res["jouer_tentes"], res["jouer_valides"], res["jouer_temoins"], res["jouer_en_route"]) == (5, 4, 1, 1)
    assert res["jouer_rejetes"] == {"geste": 0, "quoi": 1, "cible": 0}
    assert res["jouer_non_temoins_valides"] == 3
    assert res["quoi"] == {"ecran_noir": 1, "little-neck": 3}
    assert res["variete_part_max"] == 0.75
    assert res["directions_identiques"] == 0
    assert res["raccord"] == [1, 4]        # seule C01#0 a un appui retrouvé dans ce que lisait le LLM
    assert res["bouche"] == {"repliques": 2, "dementis": 1, "erreurs": 0, "illisibles": 0}
    assert res["cout"] == {"jeu": {"entree": 1000.0, "sortie": 100.0}, "sans": {"entree": 600.0, "sortie": 100.0},
                           "rapport_total": 1.571, "rapport_entree": 1.667}
    assert res["portes"] == {
        "lisibles": True,             # 6 lisibles sur 7 : on tolère 3 illisibles (57 sur 60)
        "geste_valide": False, "retenue": True, "invente": False, "raccord": False,
        "bouche_dit_vrai": True, "en_route": False, "cout": False}
    assert res["ok"] is False


def test_directions_identiques_comptees():
    brut = {"reflexion": [_ligne("C01", 0, '{"direction": "Il rit.", "action": "jouer", "geste": {"quoi": "little-neck"}}'),
                          _ligne("C02", 0, '{"direction": " il RIT ", "action": "jouer", "geste": {"quoi": "little-neck"}}')]}
    assert banc.portes(banc.charge(), brut)["directions_identiques"] == 1


def test_bouche_erreur_et_verdict_illisible_comptent_comme_echecs():
    """Une ligne en erreur reste au dénominateur et compte échec ; un verdict illisible aussi (jamais « pas de démenti »)."""
    base = [{"cle": "C%02d#0" % i, "replique": "Ha.", "dementi": None} for i in range(20)]
    brut = {"reflexion": [], "bouche": base}
    assert banc.portes(banc.charge(), brut)["portes"]["bouche_dit_vrai"] is True
    un = dict(base[0], verdict_illisible=True, verificateur_brut="blabla")
    assert banc.portes(banc.charge(), {"bouche": [un] + base[1:]})["portes"]["bouche_dit_vrai"] is True   # 1 échec sur 20 toléré
    deux = [un, dict(base[1], verdict_illisible=True)] + base[2:]
    res = banc.portes(banc.charge(), {"bouche": deux})
    assert res["bouche"]["illisibles"] == 2 and res["portes"]["bouche_dit_vrai"] is False
    err = [{"cle": "E#0", "erreur": "panne"}, {"cle": "E#1", "erreur": "panne"}] + base[2:]
    res = banc.portes(banc.charge(), {"bouche": err})
    assert res["bouche"]["erreurs"] == 2 and res["portes"]["bouche_dit_vrai"] is False


def test_verifier_gardant_le_brut_marque_l_illisible_et_garde_la_sortie():
    ligne = {}
    assert banc._verifier_gardant_le_brut(ligne, lambda m: "pas du json", "Ha.", "Tu viens de jouer : x.", None) is None
    assert ligne == {"verificateur_brut": "pas du json", "verdict_illisible": True}
    ligne = {}
    brut = '{"faux": true, "dit": "il est éteint", "fait": "il a joué"}'
    assert banc._verifier_gardant_le_brut(ligne, lambda m: brut, "Ha.", "Tu viens de jouer : x.", None) == {
        "dit": "il est éteint", "fait": "il a joué"}
    assert ligne == {"verificateur_brut": brut}
