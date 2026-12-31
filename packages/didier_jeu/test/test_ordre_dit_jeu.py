"""Tout ce qui BOUGE au nom de David porte l'heure où il l'a dit (T207) [sécurité] : le régisseur ignore ce qui a
été dit avant son dernier stop (didier_rehearsal/test/test_ordre_dit.py).

Mutations (doivent rougir) :
  - dater ne date que le go, date un stop ou un ordre de Didier -> test_dater_…
  - heure de la bouche ou de la console non retenue -> test_geste_…, test_reviens_…
  - « va là » oublié -> test_va_la_par_etapes_…
  - ordre de la page plus vieux que le stop accepté, ou jugé sur l'émission -> test_un_ordre_de_la_page_…
  - aucun verrou à la relance, ou reposé à chaque état -> test_relance_…
  - étape datée du dernier ordre reçu -> test_un_ordre_refuse_…
  - heure prise sur « ignore », ou sur un stop -> test_un_ordre_qui_ne_bouge_rien_ne_redate_pas
  - heure ancienne gardée quand la neuve manque -> test_une_heure_inconnue_ne_reprend_pas_la_precedente
"""
import pytest

from conftest import fabriquer
from didier_jeu.relais import dater
from test_approche_par_etapes import accepte_va_la, arrive, banc, jouer, scene, tableau
from theatre_contrats.chat_move import Dates

DIT = 1700000001.5
TOURNE = {"cmd": "tourner", "angle_deg": 90.0, "origine": "david"}


@pytest.fixture
def s():
    sel = fabriquer()
    sel.sur_console({"presence": True}, 0.0)
    sel.tick(0.0)
    sel.vider_sorties()
    return sel


def _partis(sel):
    return [o[1] for o in sel.vider_sorties() if o[0] == "chat_move"]


def test_dater_tout_ordre_de_david_sauf_un_stop():
    for cmd in ("go", "aller_voir", "tourner", "avancer", "tour_de", "tourner_vers"):
        assert dater({"cmd": cmd, "origine": "david"}, DIT) == {"cmd": cmd, "origine": "david", "dit_a": DIT}
        assert dater({"cmd": cmd, "origine": "didier"}, DIT) == {"cmd": cmd, "origine": "didier"}
    assert dater({"cmd": "tourner"}, DIT) == {"cmd": "tourner", "dit_a": DIT}       # ancienne forme : David
    assert dater({"cmd": "stop", "origine": "david"}, DIT) == {"cmd": "stop", "origine": "david"}
    assert dater(TOURNE, None) == TOURNE


def test_geste_date_en_sortie_seulement(s):
    s.sur_chat_move_bouche(TOURNE, 1.0, dates=Dates(DIT))
    sorties = s.vider_sorties()
    assert [o[1] for o in sorties if o[0] == "chat_move"] == [{**TOURNE, "dit_a": DIT}]
    assert [o[1]["demande"] for o in sorties if o[0] == "chat_move_reply"] == [TOURNE]
    s.sur_move_reply({"source": "director", "demande": TOURNE, "effect": "accepted"}, 1.1)
    assert s.en_cours.accuse is True


def test_reviens_porte_l_heure_de_la_console(s):
    s.sur_console({"cmd": "reviens"}, 1.0, dates=Dates(DIT))
    s.tick(1.1)
    assert _partis(s) == [{"cmd": "go", "origine": "david", "dit_a": DIT}]


def test_un_ordre_qui_ne_bouge_rien_ne_redate_pas(s):
    s.sur_console({"cmd": "reviens"}, 1.0, dates=Dates(DIT))
    s.sur_console({"cmd": "plus_lent"}, 1.05, dates=Dates(DIT + 50.0))
    s.tick(1.1)
    assert _partis(s) == [{"cmd": "go", "origine": "david", "dit_a": DIT}]
    s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 2.0, dates=Dates(DIT + 60.0))
    s.sur_console({"cmd": "stop"}, 2.1, dates=Dates(DIT + 70.0))
    assert (_partis(s), s.dit_a) == ([{"cmd": "stop", "origine": "david", "dit_a": DIT + 60.0},
                                       {"cmd": "stop", "origine": "david", "dit_a": DIT + 70.0}], DIT)


def test_une_heure_inconnue_ne_reprend_pas_la_precedente(s):
    s.sur_chat_move_bouche({"cmd": "go", "origine": "david"}, 1.0, dates=Dates(DIT))
    assert _partis(s) == [{"cmd": "go", "origine": "david", "dit_a": DIT}]      # le node vide après chaque message
    s.sur_chat_move_bouche(TOURNE, 2.0)
    assert _partis(s) == [TOURNE]


def test_un_ordre_de_la_page_arrive_avant_le_stop_et_lu_apres_est_ignore(s):
    """Deux topics : le sélecteur occupé lit le « stop » d'abord. Jugé sur l'ARRIVÉE, une seule horloge : l'heure de
    la page, fausse de 60 s dans un sens ou dans l'autre, n'y change rien."""
    s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 1.0, dates=Dates(DIT, DIT))
    for emis in (DIT - 60.0, DIT + 60.0):
        for cmd in ("go", "reviens"):
            s.sur_console({"cmd": cmd}, 1.1, dates=Dates(emis, DIT - 0.25))
            s.tick(1.2)
    assert _partis(s) == [{"cmd": "stop", "origine": "david", "dit_a": DIT}] and s.verrou == "voix"
    s.sur_console({"cmd": "go"}, 2.0, dates=Dates(DIT - 60.0, DIT + 0.25))
    assert _partis(s) == [{"cmd": "go", "origine": "david", "dit_a": DIT - 60.0}] and s.verrou is None


def test_relance_sous_un_stop_de_david_un_geste_ne_le_leve_pas(s):
    """Sélecteur mort et relancé pendant que la bouche cherche encore quoi répondre à « va voir le banc »."""
    s.sur_seance({"seance": "en_cours", "arret_vocal": True, "arret_david": True}, 1.0)
    s.sur_chat_move_bouche(TOURNE, 2.0)
    assert _partis(s) == []
    s.sur_chat_move_bouche({"cmd": "go", "origine": "david"}, 3.0)
    assert _partis(s) == [{"cmd": "go", "origine": "david"}]
    s.sur_seance({"seance": "en_cours", "arret_vocal": True, "arret_david": True}, 4.0)     # au premier état seulement
    assert s.verrou is None


def test_un_ordre_refuse_ne_rajeunit_pas_l_approche_en_cours():
    out = jouer(fabriquer(), 0.0, 40.0, [
        (0.0, scene), (1.0, lambda s, t: s.sur_console({"cmd": "va_la", "cible": "le banc"}, t, dates=Dates(DIT))),
        (1.1, accepte_va_la(1)),
        (19.0, lambda s, t: s.sur_console({"cmd": "va_la", "cible": "inconnu"}, t, dates=Dates(DIT + 18.0))),
        (20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte_va_la(2, True))])
    assert [(o[2]["etape"], o[2]["dit_a"]) for o in out if o[1] == "chat_move"][:2] == [(1, DIT), (2, DIT)]


def test_joue_avec_porte_son_heure(s):
    s.sur_console({"cmd": "joue_avec", "cible": "p1"}, 1.0, dates=Dates(DIT))
    assert s.dit_a == DIT


def test_va_la_par_etapes_chaque_etape_porte_l_heure_de_l_ordre():
    """La deuxième étape part bien après l'ordre : un stop dit entre les deux doit la faire ignorer."""
    out = jouer(fabriquer(), 0.0, 40.0, [
        (0.0, scene), (1.0, lambda s, t: s.sur_console({"cmd": "va_la", "cible": "le banc"}, t, dates=Dates(DIT))),
        (1.1, accepte_va_la(1)), (20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte_va_la(2, True))])
    assert [(o[2]["etape"], o[2]["dit_a"]) for o in out if o[1] == "chat_move"][:2] == [(1, DIT), (2, DIT)]


@pytest.mark.parametrize("arret, redit", [(None, True), ("stop", False), ("route_off", False)])
def test_un_go_lu_avant_la_coupure_est_redit_sauf_arrete_depuis(s, arret, redit):
    s.sur_route_cause("boot", 0.5, Dates(DIT - 90.0, DIT - 90.0))
    s.sur_console({"cmd": "go"}, 1.0, dates=Dates(DIT, DIT))
    if arret == "stop":
        s.sur_console({"cmd": "stop"}, 1.1, dates=Dates(DIT + 0.2, DIT + 0.2))
    elif arret == "route_off":
        s.sur_route_off(1.1)
    s.vider_sorties()
    s.sur_route_cause("muet", 1.2, Dates(DIT - 1.0, DIT - 1.0))
    assert [m["cmd"] for m in _partis(s)] == ["stop"] + ["go"] * redit and (s.verrou is None) == redit


@pytest.mark.parametrize("etats, coupee", [(["off"], True), (["on", "off"], True), (["on"], False), (["arrived"], False),
                                           (["goto", "off"], False)])
def test_coupure_relue_a_la_naissance(s, etats, coupee):
    s.sur_route_cause("muet", 0.5, Dates(DIT - 90.0, DIT))
    for etat in etats:
        s.sur_route_state(etat, 0.6)
    assert [m["cmd"] for m in _partis(s)] == ["stop"] * coupee and s.verrouille() == coupee
