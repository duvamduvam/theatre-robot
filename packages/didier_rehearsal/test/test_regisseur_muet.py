"""Régisseur muet (T274, 30/12) : les « stop » de David arrivent au pilote de route par le régisseur ; lui mort,
rien ne doit rouler. Banc de test_route_driver_goto.py ; en boucle fermée : didier_jeu/test/test_boucle_muets.py.

Mutations (doivent rougir) :
  - coupure retirée, ou qui oublie la route, ou la manœuvre -> test_ce_qui_roule_est_coupe
  - délai allongé ou raccourci -> test_ce_qui_roule_est_coupe
  - coupure levée au retour du battement -> test_son_retour_ne_relance_rien
  - vitesse 0 coupée aussi -> test_arrete_sur_sa_route_le_zero_reste_pose
  - compté à l'horloge -> test_un_pilote_fige_n_accuse_pas_le_regisseur
"""
import json

import pytest
from test_route_driver_goto import (ORDRE, _en_route_vers_l_objet, _etats, _odom, _recevoir, _tick, _twists,
                                    pilote)  # noqa: F401 (fixture)


def _causes(n):
    return [p for t, p in n.publies if t == "route_state_cause"]


def _seul(n, de, a, x=5.0):
    """Ticks à 10 Hz sans battement, `de` et `a` en dixièmes de seconde après le dernier."""
    for i in range(de, a + 1):
        _odom(n, x, 0.0, 0.0, n.horloge["ms"] + 100)
        _tick(n, n.horloge["ms"], regisseur=False)


def _sur_sa_route(n):
    _recevoir(n, "route", "on")
    _odom(n, 5.0, 0.0, 0.0, 0)
    _tick(n, 10)


@pytest.mark.parametrize("scene", [_sur_sa_route, _en_route_vers_l_objet])
def test_ce_qui_roule_est_coupe(pilote, scene):  # noqa: F811
    scene(pilote)
    pilote.publies.clear()
    _seul(pilote, 1, 9)
    assert _etats(pilote) == [] and len(_twists(pilote)) == 9 and _twists(pilote)[-1] != (0.0, 0.0)
    _seul(pilote, 10, 10)      # 1,0 s sans battement
    assert _twists(pilote)[9:] == [(0.0, 0.0)] and _causes(pilote) == ['"boot"'] and _etats(pilote) == ["off"]
    assert pilote.publies[-2:] == [("route_state_cause", '"boot"'), ("route_state", "off")]
    _seul(pilote, 11, 40)
    assert len(_twists(pilote)) == 10 and _etats(pilote) == ["off"]      # dit une fois, puis silence


@pytest.mark.parametrize("scene", [_sur_sa_route, _en_route_vers_l_objet])
def test_son_retour_ne_relance_rien(pilote, scene):  # noqa: F811
    scene(pilote)
    _seul(pilote, 1, 20)
    pilote.publies.clear()
    for i in range(30):
        _odom(pilote, 5.0, 0.0, 0.0, pilote.horloge["ms"] + 100)
        _tick(pilote, pilote.horloge["ms"])
    assert pilote.publies == []
    _recevoir(pilote, "route", "on")        # le go de David, relayé par le régisseur
    _tick(pilote, pilote.horloge["ms"] + 10)
    assert _etats(pilote) == ["on"] and _twists(pilote)[-1] != (0.0, 0.0)


@pytest.mark.parametrize("ordre", [("route", "on"), ("route_goto", ORDRE)])
def test_rien_ne_demarre_sans_regisseur(pilote, ordre):  # noqa: F811
    _seul(pilote, 1, 30)
    _recevoir(pilote, *ordre)
    _seul(pilote, 31, 50)
    assert _twists(pilote) == [] and _etats(pilote)[-1] == "off"


def test_arrete_sur_sa_route_le_zero_reste_pose(pilote):  # noqa: F811
    """Sous un « stop », la route reste allumée à vitesse 0 : le zéro continu ferme les roues aux séquences."""
    _sur_sa_route(pilote)
    _recevoir(pilote, "route_speed", json.dumps(0))
    pilote.publies.clear()
    _seul(pilote, 1, 30)
    assert _twists(pilote) == [(0.0, 0.0)] * 30 and _etats(pilote) == []
    _recevoir(pilote, "route_speed", json.dumps(0.5))       # le curseur remonte, personne pour l'arrêter
    pilote.publies.clear()
    _seul(pilote, 31, 40)
    assert [v for v, _ in _twists(pilote) if v] == [] and _etats(pilote) == ["off"]


def test_une_route_off_de_david_garde_sa_cause(pilote):  # noqa: F811
    _sur_sa_route(pilote)
    _recevoir(pilote, "route", "off")
    pilote.publies.clear()
    _seul(pilote, 1, 30)
    assert _causes(pilote) == [] and _etats(pilote) == []


def test_un_pilote_fige_n_accuse_pas_le_regisseur(pilote):  # noqa: F811
    """Figé 20 s, il se réveille : un tick, puis les battements qui l'attendaient."""
    _sur_sa_route(pilote)
    _odom(pilote, 5.0, 0.0, 0.0, 20000)
    _tick(pilote, 20010, regisseur=False)
    _tick(pilote, 20110)
    assert _etats(pilote)[-1] == "on" and _twists(pilote)[-1] != (0.0, 0.0)
