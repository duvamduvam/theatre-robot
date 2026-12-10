"""Régisseur × ÉTAPE d'une approche par étapes (S4-d suite, 10/12 ; étude S4 §10) — valeurs GRAVÉES.

Décision du 09/12 au soir : un objet connu au-delà de la portée n'est plus refusé, Didier y va par
étapes d'au plus 10 m (theatre_contrats.objets.ETAPE_MAX_M). Le régisseur ne fait qu'une chose de
plus : un « aller voir » marqué `etape` s'arrête à max(arrêt normal, distance − 10 m) — une étape
ne peut que RACCOURCIR le geste — et sa réponse acceptée dit `derniere`. Ses refus (too_far à
40 m, route coupée, pose périmée, inconnu) et goto.py ne changent pas.

Mutants vérifiés à la main (10/12), chacun rougit :
  - max -> min dans etape_aller_voir (l'étape allongée)        -> test_etape_s_arrete_10_m_plus_pres
  - ETAPE_MAX_M lu 20 (étape plus longue)                       -> test_etape_s_arrete_10_m_plus_pres
  - `derniere` toujours True / toujours False                   -> test_etape_s_arrete_10_m_plus_pres,
                                                                   test_derniere_etape_arret_normal
  - rang illisible accepté (bool, flottant, 0)                  -> test_rang_illisible_refuse_rien_ne_part
  - too_far sauté pour une étape                                -> test_etape_trop_loin_toujours_refusee
"""
import json

import pytest

from didier_rehearsal.decisions_gestes import etape_aller_voir, rang_etape
from theatre_contrats.objets import Objet

from test_director_node import _creer, _journal, _publie, _recevoir, regisseur  # noqa: F401 (fixture)
from test_director_node_goto import _intention, _odom, _ordres, _reponses

GARDE = 0.9        # garde du corps sûr de la sim (A0-4) : arrêt normal d'un objet de taille inconnue 2,9 m


def _etape(noeud, objet, rang):
    intent = _intention(noeud, "aller_voir", objet, etape=rang, origine="david")
    _recevoir(noeud, "jeu/chat_move", json.dumps(intent))
    return intent


def _aller_voirs(noeud):
    return [p for t, p in _journal(noeud) if t == "aller_voir"]


def test_etape_s_arrete_10_m_plus_pres(regisseur, monkeypatch, tmp_path):
    """Banc (5, 0), Didier à (−17, 0) : 22 m. L'étape vise le banc et s'arrête à 12 m de lui
    (10 m de chemin au plus), pas la dernière."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, -17.0, 0.0)
    intent = _etape(n, "banc", 1)
    assert _ordres(n) == [{"name": "banc", "x": 5.0, "y": 0.0, "standoff": 12.0}]
    assert _reponses(n) == [{"demande": intent, "effect": "accepted", "reason": None, "name": "banc",
                             "source": "director", "derniere": False}]
    assert _aller_voirs(n) == [{"objet": "banc", "id": "carte/banc", "etape": 1, "effect": "accepted", "name": "banc",
                                "distance": 22.0, "standoff": 12.0, "derniere": False}]


def test_derniere_etape_arret_normal(regisseur, monkeypatch, tmp_path):
    """À 11 m : 11 − 10 = 1 m < arrêt normal 2,9 m -> l'arrêt normal, et c'est la dernière."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, -6.0, 0.0)
    _etape(n, "banc", 2)
    assert _ordres(n) == [{"name": "banc", "x": 5.0, "y": 0.0, "standoff": 2.9}]
    assert _reponses(n)[0]["derniere"] is True


def test_aller_voir_ordinaire_inchange(regisseur, monkeypatch, tmp_path):
    """Sans `etape` : ni standoff raccourci ni `derniere` dans la réponse (contrat d'avant)."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, -17.0, 0.0)
    _recevoir(n, "jeu/chat_move", json.dumps(_intention(n, "aller_voir", "banc")))
    assert _ordres(n) == [{"name": "banc", "x": 5.0, "y": 0.0, "standoff": 2.9}]
    assert "derniere" not in _reponses(n)[0]


@pytest.mark.parametrize("rang", [True, 0, -1, 1.0, "1", None])
def test_rang_illisible_refuse_rien_ne_part(regisseur, monkeypatch, tmp_path, rang):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, -17.0, 0.0)
    _etape(n, "banc", rang)
    assert _ordres(n) == []
    assert [r["effect"] for r in _reponses(n)] == ["invalid"]


def test_etape_trop_loin_toujours_refusee(regisseur, monkeypatch, tmp_path):
    """La borne de 40 m du régisseur (GOTO_MAX_DISTANCE_M) vaut aussi pour une étape."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, -35.5, 0.0)
    _etape(n, "banc", 1)
    assert _ordres(n) == [] and [r["effect"] for r in _reponses(n)] == ["too_far"]


def test_etape_route_coupee_par_david(regisseur, monkeypatch, tmp_path):
    from test_director_node import _etat_route
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, -17.0, 0.0)
    _etat_route(n, "off", cause="cmd")
    _etape(n, "banc", 3)
    assert _ordres(n) == [] and [r["effect"] for r in _reponses(n)] == ["route_off_by_david"]


def test_rang_etape_pur():
    assert rang_etape({"cmd": "aller_voir"}) is None
    assert rang_etape({"etape": 3}) == 3
    assert [rang_etape({"etape": v}) for v in (True, False, 0, 2.0, "2")] == [False] * 5
    assert rang_etape("aller_voir") is None


def test_etape_aller_voir_pur():
    banc = Objet(id="carte/banc", nom="banc", x=36.2, y=2.5, emprise_m=1.1)    # arrêt normal 2,5 m
    assert etape_aller_voir(banc, 22.3, GARDE) == (12.3, False)
    assert etape_aller_voir(banc, 12.6, GARDE) == (2.6, False)
    assert etape_aller_voir(banc, 12.5, GARDE) == (2.5, True)
    assert etape_aller_voir(banc, 4.0, GARDE) == (2.5, True)
    # Jamais plus long qu'un aller voir ordinaire : le standoff n'est jamais sous l'arrêt normal.
    assert all(etape_aller_voir(banc, d / 10, GARDE)[0] >= 2.5 for d in range(0, 400))


def test_borne_de_distance_source_unique():
    """Relecture Fable T115, point 2 : la borne de 40 m de goto.py est CELLE du contrat des objets,
    que l'écrivain du tableau lit pour `par_etapes` — une seule valeur, jamais deux qui divergent."""
    from didier_rehearsal import contracts
    from theatre_contrats import objets
    assert contracts.GOTO_MAX_DISTANCE_M == objets.GOTO_MAX_DISTANCE_M == 40.0
