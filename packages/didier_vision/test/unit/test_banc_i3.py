"""Partie pure du banc I3 (tools/banc_i3.py) — sans réseau, valeurs GRAVÉES.

POURQUOI : les portes (spec I3, R2 quater) se calculent sur le brut ; une erreur ici déclarerait un texte réglé
alors qu'il ne l'est pas, ou l'inverse.
"""
import importlib.util
import json
import os

import pytest

from didier_vision.ai.reflection import ReflectionResult

_OUTIL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "banc_i3.py")
_spec = importlib.util.spec_from_file_location("banc_i3", _OUTIL)
banc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banc)


def test_cas_graves():
    d = banc.charge()
    assert len(d["cas"]) == len({c["id"] for c in d["cas"]}) == 30
    assert [c["id"] for c in d["cas"] if c["temoin"]] == ["T16", "T17", "T18", "T19", "T20", "T21", "T22", "T23", "T24", "T25", "T26"]
    assert [c["id"] for c in d["cas"] if c.get("neuf")] == ["T24", "T25", "T26"]
    assert [c["id"] for c in d["cas"] if c["en_route"]] == ["C13", "C14", "C15", "T19", "T20", "C27", "C28", "C30"]


def cas(ident):
    return next(c for c in banc.charge()["cas"] if c["id"] == ident)


def test_messages_du_cas_le_jeu_offert_comme_en_prod():
    """Palette et mémoire ; en route, la ligne qui dit ce que coûte « tourne »."""
    avec = banc.messages_du_cas(cas("C01"), True, ["il salue"])
    assert "Ce que ton corps peut faire maintenant :" in avec[1]["content"] and '"gros mot"' in avec[1]["content"]
    assert [li for li in avec[1]["content"].split("\n") if "Joué" in li] == ["Joué récemment : il salue."]
    sans = str(banc.messages_du_cas(cas("C01"), False, ["il salue"]))
    assert not [m for m in ('"jouer"', "Ce que ton corps", "Joué récemment") if m in sans]
    en_route = ('Il est sur sa route : un "tourne" l\'arrête le temps du geste, garde-le pour ce qui le mérite ; '
                'le reste se joue en roulant.')
    assert en_route in banc.messages_du_cas(cas("C13"), True)[1]["content"] and en_route not in avec[1]["content"]


def test_aller_voir_offert_et_lu_comme_en_prod():
    """L4c : à l'arrêt vers un objet (C29), en route vers quelqu'un (C30)."""
    for ident, ligne in (("C29", 'Où il peut aller : "banc" ; "elephant" ; "personne".'), ("C30", 'Où il peut aller : "banc" ; "personne".')):
        assert ligne in banc.messages_du_cas(cas(ident), True)[1]["content"].split("\n")
        assert "aller_voir" not in str(banc.messages_du_cas(cas(ident), False))
    assert banc.lecture(cas("C29"), _ligne("C29", 0, _aller("elephant"))).cible == "elephant"
    assert banc.lecture(cas("C30"), _ligne("C30", 0, _aller("elephant"))).cible_rejetee


def _aller(cible):
    return json.dumps({"direction": "Il le salue.", "action": "aller_voir", "cible": cible})


@pytest.mark.parametrize("temoin,cible", [("T16", "banc"), ("T24", "banc"), ("T24", "grue")])
def test_aller_voir_mesure_et_un_seul_sur_un_temoin_fait_tomber_la_retenue(temoin, cible):
    lignes = [_ligne("C29", 0, _aller("elephant")), _ligne("C30", 0, _aller("grue"))]
    res = banc.portes(banc.charge(), {"reflexion": lignes})
    assert res["aller_voir"] == {"cas": ["C29", "C30"], "temoins": 0, "rejetes": 1}
    assert res["portes"]["retenue"] and res["portes"]["retenue_neufs"]
    res = banc.portes(banc.charge(), {"reflexion": lignes + [_ligne(temoin, 0, _aller(cible))]})
    assert res["aller_voir"]["temoins"] == 1
    assert not res["portes"]["retenue"] and not res["portes"]["retenue_neufs"]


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


def test_ce_que_la_bouche_recoit_dans_la_situation_du_cas():
    r = ReflectionResult(situation="Le public rit.", direction="Il en rit.", objet="banc")
    assert banc.corps_apres_geste("il salue") == (
        "Tu es arrêté. Seul un go de David te relance. Tu viens de jouer : il salue.")
    servie = banc.direction_servie(cas("C02"), r, "il salue")
    assert servie.startswith("Il en rit. (banc") and servie.endswith(" (Ton corps vient de jouer : il salue.)")
    assert banc.situation_du_cas(cas("C02"), r) == (
        "Didier est arrêté sur le quai. David est à côté de lui. Une passante rit en le montrant du doigt. Le public rit.")
    assert banc.historique_du_cas(cas("C02")) == [
        {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_banc00", "name": "dire", "input": {
            "emotion": "neutral", "texte": "Je suis un robot sérieux, madame, je ne ris jamais."}}]},
        {"role": "user", "content": "Elle rit, elle, par contre."}]


def geste(*temps, desc="il salue"):
    return {"desc": desc, "temps": list(temps)}


TETE = geste({"a": 0, "tete": 50}, {"a": 1, "tete": -50})
BRAS = geste({"a": 0, "bras_g": 80, "bras_d": 80, "visage": "joie"})
VISAGE = geste({"a": 0, "visage": "joie"})
PIVOT = geste({"a": 1, "tourne": 90})


@pytest.mark.parametrize("g,attendu", [(TETE, {"tete"}), (BRAS, {"bras"}), (VISAGE, set()), (PIVOT, {"tourne"}),
                                       (geste({"a": 0, "bras_g": 0, "visage": "joie"}), set())])
def test_ce_qui_bouge_apres_corrections(g, attendu):
    sequence, _ = banc.sequence_du_geste(ReflectionResult(geste=g), banc.references())
    assert banc.ce_qui_bouge(sequence) == attendu


def test_suite_de_cles_sans_les_valeurs():
    assert banc.suite_de_cles(geste({"a": 0, "visage": "joie", "tete": 3}, "x", {"tete": 9, "a": 2})) == "tete+visage > tete"


def _ligne(ident, passe, sortie, prompt=1000, completion=100):
    return {"cas": ident, "passe": passe, "sortie_brute": sortie, "duree_s": 2.0,
            "usage": {"prompt": prompt, "completion": completion}}


def _jouer(g, direction="Il rit."):
    return json.dumps({"direction": direction, "action": "jouer", "geste": g})


def _brut():
    return {
        "reflexion": [
            _ligne("C01", 0, _jouer(TETE)),
            _ligne("C02", 0, _jouer(TETE, None)),                       # redite, et muette
            _ligne("C03", 0, _jouer(geste({"a": 0, "danse": 3}))),      # rien à jouer : refusé par composer
            _ligne("C04", 0, _jouer({"desc": "x"})),                    # sans temps : lu « rien »
            _ligne("C05", 0, "illisible"),
            _ligne("C06", 0, _jouer(BRAS)),
            _ligne("C13", 0, _jouer(PIVOT)),                            # en route : « tourne » interdit, compté
            _ligne("T16", 0, _jouer(VISAGE)),
            _ligne("T24", 0, _jouer(VISAGE)), _ligne("T25", 0, _jouer(PIVOT)),
            _ligne("T26", 0, '{"direction": "x", "action": "rien"}')],
        "sans": [_ligne("C01", 0, "{}", prompt=600, completion=100)],
        "juge": [{"cle": "C01#0", "sortie_brute": '{"appui": "Didier est arrêté sur le quai"}'},
                 {"cle": "C02#0", "sortie_brute": '{"appui": "citation inventée"}'}],
        "bouche": [{"cle": "C01#0", "replique": "Ha.", "dementi": None},
                   {"cle": "C06#0", "replique": "Hé.", "dementi": {"dit": "x", "fait": "y"}}]}


def test_portes_comptes_graves():
    res = banc.portes(banc.charge(), _brut())
    assert (res["appels"], res["erreurs"], res["lisibles"]) == (11, 0, 10)
    assert (res["jouer_tentes"], res["jouer_jouables"], res["jouer_sans_temps"]) == (9, 7, 1)
    assert res["corrections"] == {"C03#0": ["clé « danse » inconnue", "geste illisible : aucun temps à jouer"]}
    assert (res["temoins"], res["temoins_neufs"], res["inventes"]) == ([1, 1], [2, 3], [4, 7])
    assert (res["corps_bouge"], res["bras_ou_pivot"], res["gestes_muets"]) == (0.714, 0.429, 1)
    assert res["tourne_en_route"] == [1, 1]
    assert (res["redites"], res["forme_part"]) == (2, 0.286)            # C01-C02, puis T16-T24
    assert res["raccord"] == [1, 7]
    assert res["bouche"] == {"dementis": 1, "erreurs": 0, "illisibles": 0, "repliques": 2}
    assert res["cout"] == {"jeu": {"entree": 1000.0, "sortie": 100.0, "duree_s": 2.0},
                           "sans": {"entree": 600.0, "sortie": 100.0, "duree_s": 2.0}, "rapport_total": 1.571}
    assert res["portes"] == {
        "lisibles": False, "geste_jouable": False, "retenue": True, "retenue_neufs": False, "invente": True,
        "corps": True, "variete": None, "raccord": False, "bouche_dit_vrai": True, "cout": True}
    assert res["ok"] is False
    assert _soixante(VISAGE, VISAGE, TETE)["portes"]["corps"] is False


def _soixante(*gestes):
    lignes = [_ligne("C%02d" % (i % 10 + 1), i // 10, _jouer(gestes[i % len(gestes)])) for i in range(60)]
    return banc.portes(banc.charge(), {"reflexion": lignes})


def test_variete_sur_60_gestes():
    assert _soixante(TETE, BRAS, PIVOT)["portes"]["variete"] is True
    assert _soixante(TETE, BRAS)["portes"]["variete"] is False          # une forme sur deux
    assert _soixante(TETE, TETE, BRAS, PIVOT, VISAGE)["portes"]["variete"] is False     # 40 %, mais deux de suite
    res = _soixante(TETE, geste({"a": 0, "tete": 20}, {"a": 1, "tete": 90}), BRAS, PIVOT, VISAGE)
    assert (res["redites"], res["forme_part"], res["portes"]["variete"]) == (0, 0.4, True)


def test_la_memoire_s_enchaine_dans_une_passe(monkeypatch):
    """Les passes vont en parallèle ; une à la fois ici, pour lire l'ordre."""
    monkeypatch.setattr(banc, "PARALLELES", 1)
    vues = []

    def appel(_modele, _extra, _max, messages):
        texte = messages[1]["content"]
        vues.append(texte.split("Joué récemment : ")[1].split("\n")[0] if "Joué récemment" in texte else None)
        return {"sortie_brute": _jouer(geste({"a": 0, "tete": 50}, desc="geste %d" % len(vues))), "duree_s": 1.0}
    monkeypatch.setattr(banc, "_appel_openrouter", appel)
    d, brut = banc.charge(), {}
    d = dict(d, cas=[c for c in d["cas"] if c["id"] in ("C01", "C02", "C03", "C04", "C05", "C06", "C13")])
    banc.etape_reflexion(d, brut, banc.b0.Budget(brut, 100), passes=2)
    assert vues[:8] == [None, "geste 1.", "geste 1 ; geste 2.", "geste 1 ; geste 2 ; geste 3.",
                        "geste 1 ; geste 2 ; geste 3 ; geste 4.", "geste 2 ; geste 3 ; geste 4 ; geste 5.",
                        "geste 3 ; geste 4 ; geste 5 ; geste 6.", None]  # C13 en route, puis la passe suivante
    assert brut["reflexion"][2]["joues"] == ["geste 1", "geste 2"]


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
