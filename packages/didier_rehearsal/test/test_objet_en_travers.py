"""T166 (séance du 25/12) : un « aller voir » dont la ligne droite passe sur un autre objet connu est refusé
avant de partir, l'objet nommé. Positions de la rue `chantiers`, valeurs gravées à la main.

La scène : Didier en (7,22 ; 0) (carrousel à 5,70 m de son bord, éléphant à 2,3 m), « continue vers les
anneaux », aller voir le carrousel : la droite vers son coin (11,88 ; -3,28) entre dans l'éléphant
(y = -2,28 en x = 10,46, il finit en 11,07). Il a calé après 2,3 m et accusé le manège.

Mutations vérifiées, chacune rougit : largeur de Didier ignorée ; `plat` ignoré ;
marge gardée quand il est déjà collé ; droite jugée jusqu'à l'objet et non jusqu'à l'arrêt ; étape jugée
jusqu'à son seul arrêt ; objet visé ou objet sous lui comptés ; refus non branché dans director_node ; dernier objet nommé au lieu du premier."""
import json
import math
import os

import pytest
import test_director_node

from didier_corps_sur.reglages import charger_reglages
from didier_rehearsal.decisions_gestes import decide_goto, flanc_corps_sur_m, objet_en_travers
from didier_rehearsal.route import RouteError, load_route
from theatre_contrats.objets import Tableau

from test_aller_voir_bord import EMPRISES, ROUTE, _goto, _objet
from test_director_node import regisseur  # noqa: F401 (fixture)
from test_director_node_goto import _aller_voirs, _intention, _odom, _ordres, _reponses

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SCENE = (7.22, 0.0)
FLANC = 1.0    # sim : caisse.demi_largeur 0,40 + zones.marge_arret_m 0,60 (machines/sim/robot/corps_sur.yaml)


def _travers(nom, pose, standoff=1.5):
    d = decide_goto({"cmd": "aller_voir", "objet": nom, "id": "carte/" + nom},
                    tableau=Tableau((_objet(nom),)), pose=pose, off_by_david=False, emprises=EMPRISES)
    assert d.effect == "accepted"
    obstacle = objet_en_travers(pose, d.objet, standoff, ROUTE.pois, FLANC)
    return None if obstacle is None else obstacle["obstacle"]


def test_scene_du_25_12_l_elephant_est_en_travers():
    assert _travers("carrousel", SCENE) == "elephant"


def test_l_objet_vise_n_est_jamais_en_travers():
    """Depuis tout le tracé (un point par mètre), à toute distance permise ; arrêt au plus court (1,5 m du bord)."""
    vus = 0
    for (x0, y0), (x1, y1) in zip(ROUTE.waypoints, ROUTE.waypoints[1:]):
        n = int(math.hypot(x1 - x0, y1 - y0))
        for k in range(n):
            pose = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            for p in ROUTE.pois:
                d = _goto(p.name, pose)
                if d.effect == "accepted":
                    vus += 1
                    assert (objet_en_travers(pose, d.objet, 1.5, ROUTE.pois, FLANC) or {}).get("obstacle") != p.name
    assert vus > 1000


def test_flanc_lu_dans_les_reglages_de_la_sim():
    reglages = charger_reglages(os.path.join(RACINE, "machines", "sim", "robot", "corps_sur.yaml"), "43")
    assert flanc_corps_sur_m(reglages) == pytest.approx(FLANC)


def test_objet_sur_lequel_il_est_deja_ignore():
    # Sur la pelouse, il peut en partir ; à côté, elle compte (son panneau sur pied est un vrai obstacle).
    assert _travers("conteneur_rouge", (126.7, 43.3)) is None
    assert _travers("conteneur_rouge", (122.0, 45.5)) == "pelouse"


def test_chemin_libre():
    assert _travers("carrousel", (13.2, 0.0)) is None


def test_la_largeur_de_didier_compte():
    # Tout droit en y = 1,5 vers le banc (bord 35,28 ; 2,155) : sous la poubelle (bord y = 2,095).
    # En x = 27, la droite est à y ≈ 1,82 : 0,27 m du bord, son corps sûr l'arrête à moins de 1 m.
    assert _travers("banc", (22.0, 1.7)) == "poubelle_tri"
    assert _travers("banc", (22.0, -1.0)) is None          # plus de 1 m sous la poubelle


def test_flaque_et_rails_sont_plats():
    assert {p.name for p in ROUTE.pois if p.plat} == {"flaque", "rails"}
    assert _travers("terrasse", (37.0, 0.0)) is None       # la droite passe sur la flaque


def test_deja_colle_il_peut_repartir():
    # À 0,3 m sous l'éléphant (y = -1,98), le long de lui puis au loin : seul le rectangle nu compte.
    assert _travers("table_basse", (9.2, -1.98)) is None
    assert _travers("carrousel", (9.2, -1.98)) == "elephant"


def test_juge_jusqu_a_l_arret_seulement():
    # Un arrêt à 5 m du carrousel : 0,7 m de fait, l'éléphant n'est pas encore à moins de 1 m.
    assert _travers("carrousel", SCENE, standoff=5.0) is None
    assert _travers("carrousel", SCENE, standoff=9.0) is None


def test_le_premier_rencontre_est_nomme():
    # Vers le poster (22 ; -2,75) la droite touche l'éléphant PUIS le carrousel (bord y = -3,28, élargi -2,78).
    assert _travers("poster_bizarre", (5.0, -3.3)) == "elephant"
    assert _travers("elephant", (20.0, -3.6)) == "carrousel"


@pytest.mark.parametrize("plat", ["oui", 1, None])
def test_plat_illisible_refuse_au_chargement(plat):
    with pytest.raises(RouteError):
        load_route({"name": "r", "waypoints": [{"x": 0, "y": 0}, {"x": 5, "y": 0}],
                    "pois": [{"name": "a", "x": 1, "y": 1, "radius": 1, "plat": plat}]})


def test_node_refuse_avant_de_partir_et_nomme(regisseur, monkeypatch, tmp_path):  # noqa: F811
    route = json.loads(json.dumps(test_director_node.ROUTE))
    route["pois"].append({"name": "elephant", "x": 3.0, "y": 0.0, "radius": 1.0,
                          "emprise": {"cx": 3.0, "cy": 0.0, "demi_x": 0.5, "demi_y": 0.5, "cap": 0.0}})
    monkeypatch.setattr(test_director_node, "ROUTE", route)
    n = test_director_node._creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 0.0, 0.0)
    intent = _intention(n, "aller_voir", "flaque")
    test_director_node._recevoir(n, "jeu/chat_move", json.dumps(intent))
    assert _ordres(n) == []                                # aucun ordre de roues
    assert _aller_voirs(n) == [{"objet": "flaque", "id": "carte/flaque", "effect": "obstacle", "name": "flaque",
                                "distance": 12.0, "obstacle": "elephant", "obstacle_m": 1.5}]
    assert _reponses(n) == [{"demande": intent, "effect": "obstacle", "reason": None, "name": None,
                             "source": "director", "obstacle": "elephant", "obstacle_m": 1.5}]
    _odom(n, 3.0, 4.0)                                     # de côté : la voie est libre, il part
    test_director_node._recevoir(n, "jeu/chat_move", json.dumps(intent))
    assert len(_ordres(n)) == 1


def test_node_une_etape_est_jugee_sur_tout_le_trajet(regisseur, monkeypatch, tmp_path):  # noqa: F811
    """Obstacle à 11 m, première étape de 10 m au plus : refusée au départ, pas découverte en route."""
    route = json.loads(json.dumps(test_director_node.ROUTE))
    route["pois"] += [{"name": "elephant", "x": 13.0, "y": 0.0, "radius": 1.0,
                       "emprise": {"cx": 13.0, "cy": 0.0, "demi_x": 0.5, "demi_y": 0.5, "cap": 0.0}},
                      {"name": "manege", "x": 24.0, "y": 0.0, "radius": 1.0}]
    monkeypatch.setattr(test_director_node, "ROUTE", route)
    n = test_director_node._creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 0.0, 0.0)
    intent = dict(_intention(n, "aller_voir", "manege"), etape=1)
    test_director_node._recevoir(n, "jeu/chat_move", json.dumps(intent))
    assert _ordres(n) == []
    assert [(r["effect"], r["obstacle"]) for r in _reponses(n)] == [("obstacle", "elephant")]
