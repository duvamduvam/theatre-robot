"""« Aller voir » au BORD de l'emprise de l'objet (lot S4-f, 14/12, T118) — valeurs GRAVÉES, calculées
à la main sur les emprises de config/chantiers.yaml (point du rectangle le plus proche par bornage de
x et de y sur ses côtés — cap 0 sur le Mail —, puis hypot), jamais par theatre_contrats.emprise.bord.

Séance du 14/12 : à 3,43 m de l'ANCRE des Nefs (4 ; 2), Didier était à 6,6 m de la façade (toit à
y = 6,6) ; « aller voir » visait l'ancre, arrêt à 2,9 m : 0,24 m parcourus, « je suis tout contre le
hangar ». Depuis S4-f : distance et point visé au bord, arrêt compté depuis le bord, et un objet déjà
à portée ne fait partir AUCUN geste (« deja_la »).

Mutations vérifiées à la main (14/12), chacune fait rougir au moins un test :
  - decide_goto ignore les emprises (centre / ancre)          -> test_nefs_a_3_43_m_de_l_ancre_avance_vers_la_facade
  - objet visé non ramené au bord (x, y du tableau gardés)     -> test_nefs_a_3_43_m_de_l_ancre_avance_vers_la_facade
  - emprise de l'objet visé gardée (arrêt 2,9 au lieu de 1,5)  -> test_objet_loin_arret_au_bord_plus_marge
  - deja_la : marge 0,5 oubliée                                -> test_deja_la_seuil_arret_plus_un_demi_metre
  - deja_la jamais vrai (ou non branché dans director_node)    -> test_flaque_a_2_m_de_son_centre_deja_la,
                                                                  test_node_deja_la_aucun_ordre_reponse_dediee
  - garde du corps sûr oubliée depuis le bord                  -> test_garantie_hors_bande_d_arret_depuis_le_bord
"""
import json
import os

import pytest
import yaml

import test_director_node
from didier_rehearsal.contracts import GOTO_STANDOFF_M
from didier_rehearsal.decisions_gestes import decide_goto, deja_la, etape_aller_voir, goto_order
from didier_rehearsal.route import load_route
from theatre_contrats import objets
from theatre_contrats.objets import Objet, Tableau

from test_director_node import _creer, _recevoir, regisseur  # noqa: F401 (fixture)
from test_director_node_goto import _aller_voirs, _intention, _odom, _ordres, _reponses

CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "chantiers.yaml")
GARDE = 0.90   # sim : caisse.x_avant 0,30 + zones.marge_arret_m 0,60 (machines/sim/robot/corps_sur.yaml)

with open(CONFIG, encoding="utf-8") as _f:
    ROUTE = load_route(yaml.safe_load(_f))
POIS = {p.name: p for p in ROUTE.pois}
EMPRISES = {p.name: p.emprise for p in ROUTE.pois}


def _objet(nom):
    """L'objet de carte tel que le tableau le publie (position = ancre : peu importe ici)."""
    return Objet(id="carte/" + nom, nom=nom, x=POIS[nom].x, y=POIS[nom].y)


def _goto(nom, pose, emprises=EMPRISES):
    return decide_goto({"cmd": "aller_voir", "objet": nom, "id": "carte/" + nom},
                       tableau=Tableau((_objet(nom),)), pose=pose, off_by_david=False, emprises=emprises)


def test_nefs_a_3_43_m_de_l_ancre_avance_vers_la_facade():
    # Didier sur le tracé à (1,21 ; 0) : à hypot(2,79 ; 2) = 3,43 m de l'ancre (4 ; 2). Le rectangle des
    # Nefs (toit 30,8 x 12,8 centré en (15 ; 13)) couvre x de -0,4 à 30,4 et y de 6,6 à 19,4 : le bord le
    # plus proche est (1,21 ; 6,6), à 6,6 m. Pas « déjà là » : il AVANCE vers la façade, d'environ 5,1 m.
    d = _goto("nefs", (1.21, 0.0))
    assert (d.effect, round(d.distance, 3), d.objet.x, round(d.objet.y, 3), d.objet.emprise_m) == (
        "accepted", 6.6, 1.21, 6.6, 0.0)
    assert not deja_la(d.objet, d.distance, GARDE)
    assert json.loads(goto_order(d.objet, GARDE)) == {"name": "nefs", "x": 1.21, "y": 6.6, "standoff": 1.5}
    # Sans emprise (calcul d'avant) : l'ancre à 3,43 m, et c'était « déjà là » à tort.
    avant = _goto("nefs", (1.21, 0.0), emprises={})
    assert (round(avant.distance, 2), avant.objet.x, avant.objet.y) == (3.43, 4.0, 2.0)


def test_flaque_a_2_m_de_son_centre_deja_la():
    # Flaque centrée en (40,8 ; 0), bord mouillé 1,35 m devant : x de 39,45 à 42,15. Didier à 2,0 m du
    # centre, en (38,8 ; 0) : le bord est à 0,65 m. Arrêt normal 1,5 + 0,5 : aucun geste.
    d = _goto("flaque", (38.8, 0.0))
    assert (d.effect, round(d.distance, 3), d.objet.x, d.objet.y) == ("accepted", 0.65, 39.45, 0.0)
    assert deja_la(d.objet, d.distance, GARDE)
    # Dans la flaque (Didier roule dedans) : distance 0, déjà là.
    dedans = _goto("flaque", (40.8, 0.5))
    assert (dedans.distance, deja_la(dedans.objet, dedans.distance, GARDE)) == (0.0, True)


def test_objet_loin_arret_au_bord_plus_marge():
    # Banc : x de 35,3 à 37,1, y de 2,175 à 2,645. Depuis (20 ; 0), son coin (35,3 ; 2,175) à
    # hypot(15,3 ; 2,175) = 15,454 m. Arrêt à 1,5 m de ce coin (et non 2,9 m d'un centre).
    d = _goto("banc", (20.0, 0.0))
    assert (d.effect, round(d.distance, 3), d.objet.x, d.objet.y) == ("accepted", 15.454, 35.3, 2.175)
    assert json.loads(goto_order(d.objet, GARDE)) == {"name": "banc", "x": 35.3, "y": 2.175, "standoff": 1.5}
    # En étapes (T115) : une étape s'arrête à 15,454 − 10 = 5,45 m du bord, pas la dernière.
    assert etape_aller_voir(d.objet, d.distance, GARDE) == (5.45, False)
    assert etape_aller_voir(d.objet, 11.0, GARDE) == (1.5, True)


@pytest.mark.parametrize("garde, attendu", [(0.5, 1.5), (0.9, 1.5), (1.2, 1.7), (2.0, 2.5)])
def test_garantie_hors_bande_d_arret_depuis_le_bord(garde, attendu):
    # Depuis le BORD, l'arrêt reste au moins garde du corps sûr + GOTO_MARGE_M (0,5) : l'avant de Didier
    # (x_avant) ne finit jamais dans la bande ARRET de son corps sûr, tolérance d'arrivée comprise.
    d = _goto("banc", (20.0, 0.0))
    arret = json.loads(goto_order(d.objet, garde))["standoff"]
    assert arret == attendu and arret >= garde + 0.5


def test_deja_la_seuil_arret_plus_un_demi_metre():
    banc = _goto("banc", (20.0, 0.0)).objet         # ramené au bord, emprise 0
    assert (deja_la(banc, 2.0, GARDE), deja_la(banc, 2.01, GARDE)) == (True, False)
    assert (deja_la(banc, 2.2, 1.2), deja_la(banc, 2.21, 1.2)) == (True, False)   # arrêt 1,7 + 0,5
    # Objet sans emprise de taille inconnue (objet vu) : arrêt prudent 2,9 du centre, + 0,5.
    vu = Objet(id="vu/1", nom="vélo", sources=("vu",), x=3.0, y=0.0)
    assert (deja_la(vu, 3.4, GARDE), deja_la(vu, 3.41, GARDE)) == (True, False)


def test_plancher_de_la_garde_de_la_bouche():
    # La garde de la bouche (objets.DEJA_LA_M) ne refuse jamais ce que le régisseur accepterait : elle
    # vaut le PLANCHER de son seuil, arrêt minimal 1,5 + marge 0,5.
    assert objets.DEJA_LA_M == GOTO_STANDOFF_M + objets.DEJA_LA_MARGE_M == 2.0


def _route_avec_emprise():
    """Le banc du banc de test du nœud, avec une emprise : x de 4,5 à 5,5, y de -0,5 à 0,5."""
    route = json.loads(json.dumps(test_director_node.ROUTE))
    route["pois"][0]["emprise"] = {"cx": 5.0, "cy": 0.0, "demi_x": 0.5, "demi_y": 0.5, "cap": 0.0}
    return route


def test_node_deja_la_aucun_ordre_reponse_dediee(regisseur, monkeypatch, tmp_path):
    monkeypatch.setattr(test_director_node, "ROUTE", _route_avec_emprise())
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 3.0, 0.0)                                   # bord du banc en x = 4,5 : 1,5 m
    intent = _intention(n, "aller_voir", "banc")
    _recevoir(n, "jeu/chat_move", json.dumps(intent))
    assert _aller_voirs(n) == [{"objet": "banc", "id": "carte/banc", "effect": "deja_la", "name": "banc",
                                "distance": 1.5}]
    assert _ordres(n) == []                              # AUCUN geste
    assert _reponses(n) == [{"demande": intent, "effect": "deja_la", "reason": None, "name": None,
                             "source": "director", "distance_m": 1.5}]
    # Plus loin : il part, vers le bord (4,5 ; 0), arrêt 1,5.
    _odom(n, 0.0, 0.0)                                   # bord à 4,5 m
    _recevoir(n, "jeu/chat_move", json.dumps(intent))
    assert _ordres(n) == [{"name": "banc", "x": 4.5, "y": 0.0, "standoff": 1.5}]
