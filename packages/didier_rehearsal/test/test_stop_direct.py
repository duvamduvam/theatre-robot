"""Le « stop » de David lu EN DIRECT par le régisseur (T190, décidé le 27/12) : le sélecteur mort, un « stop » dit à
voix haute arrête quand même la route. La bouche en direct : ce seul stop, rien d'autre (L5-3 tient pour le reste).
Banc de test_director_node.py (rclpy simulé) : `rehearsal/chat_move` = la bouche, `jeu/chat_move` = le sélecteur.

Mutations (doivent rougir) :
  - abonnement direct retiré, ou stop direct sans effet -> test_stop_direct_seul_arrete
  - filtre sur « stop » retiré -> test_tout_le_reste_est_ignore_en_direct
  - filtre sur l'origine retiré -> test_tout_le_reste_est_ignore_en_direct (stop_didier)
  - stop en retard jamais périmé -> test_un_stop_en_retard_n_annule_pas_un_go_plus_recent
  - marge retirée, ou heure de lecture au lieu de l'arrivée (stop ou go) -> …_se_juge_a_l_arrivee
  - arrivée dans le futur non bornée (_arrivee) -> …_se_juge_a_l_arrivee (go daté 60 s trop tard)
  - heure d'arrivée exigée -> test_un_stop_sans_heure_d_arrivee_arrete
  - stop relayé compté comme un go -> test_un_stop_relaye_ne_perime_pas_le_stop_direct
  - « go » de Didier compté comme celui de David -> test_un_go_de_didier_ne_perime_pas_le_stop
"""
import json

import pytest
import rclpy_factice

from didier_rehearsal.director import stop_direct
from test_director_node import (_creer, _echos, _etat_route, _fader, _journal, _publie, _recevoir, _tick_a,
                                _voice_moves, regisseur)  # noqa: F401 (fixture)

STOP = {"cmd": "stop", "origine": "david"}
GO = {"cmd": "go", "origine": "david"}
TOPICS = ("route", "route_speed", "route_goto", "rehearsal/chat_move_reply", "rehearsal/state")


def _bouche(n, demande, retard_s=0.0):
    _recevoir(n, "rehearsal/chat_move", json.dumps(demande), retard_s)


def _selecteur(n, demande, retard_s=0.0):
    _recevoir(n, "jeu/chat_move", json.dumps(demande), retard_s)


@pytest.fixture
def en_marche(regisseur, monkeypatch, tmp_path):  # noqa: F811
    """En séance, sur sa route, curseur à 0,5."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _recevoir(n, "rehearsal/cmd", "start")
    _fader(n, "0.5")
    _etat_route(n, "on", cause="boot")
    return n


def _arrete(n):
    return n.voice.hold_before, n.voice.hold_origine


@pytest.mark.parametrize("texte", [json.dumps(STOP), '"stop"', "stop", '{"cmd": " STOP"}',
                                   '{"cmd": "stop", "origine": "inconnue"}'])
def test_stop_direct_seul_arrete(en_marche, texte):
    """Sélecteur mort : rien sur jeu/chat_move. Toutes les formes que le régisseur lit « stop de David »."""
    n = en_marche
    _recevoir(n, "rehearsal/chat_move", texte)
    assert (_publie(n, "route_goto"), _publie(n, "route_speed")) == (['"cancel"'], ["0"])
    assert _arrete(n) == (0.5, "david")
    # Ce que le sélecteur relancé lira (latché) : il coupe alors un bug resté en scène (T194).
    assert json.loads(_publie(n, "rehearsal/state")[-1])["arret_vocal"] is True
    assert _publie(n, "rehearsal/chat_move_reply") == [] and _publie(n, "route") == []
    _echos(n)
    _tick_a(n, 1060.0)
    assert _arrete(n) == (0.5, "david") and _publie(n, "route_speed") == ["0"]


@pytest.mark.parametrize("demande", [
    GO, "go", {"cmd": "go", "origine": "didier"},
    {"cmd": "pause", "origine": "david"}, {"cmd": "pause", "origine": "david", "objet": "banc"},
    {"cmd": "aller_voir", "objet": "banc", "id": "poi:banc", "origine": "david"},
    {"cmd": "tourner", "angle_deg": 90, "origine": "david"}, {"cmd": "avancer", "metres": 2.0, "origine": "david"},
    {"cmd": "tour_de", "objet": "banc", "sens": "gauche", "origine": "david"},
    {"cmd": "tourner_vers", "objet": "banc", "origine": "david"},
    {"cmd": "curseur", "origine": "david"}, {"cmd": "halte", "origine": "didier"}, {"cmd": "halte", "origine": "david"},
    pytest.param({"cmd": "stop", "origine": "didier"}, id="stop_didier"),
    {"cmd": "stoppe", "origine": "david"}, None, 3, ["stop"], {}], ids=lambda d: None)
@pytest.mark.parametrize("sous_arret", [False, True], ids=["en_marche", "sous_arret"])
def test_tout_le_reste_est_ignore_en_direct(en_marche, demande, sous_arret):
    n = en_marche
    if sous_arret:
        _selecteur(n, STOP)
        _echos(n)
    n.horloge.t = 1010.0
    avant, journal = {t: list(_publie(n, t)) for t in TOPICS}, _journal(n)
    _bouche(n, demande)
    assert {t: _publie(n, t) for t in TOPICS} == avant and _journal(n) == journal
    assert _arrete(n) == ((0.5, "david") if sous_arret else (None, None))


@pytest.mark.parametrize("premier, second", [(_bouche, _selecteur), (_selecteur, _bouche)], ids=["direct_relaye", "relaye_direct"])
def test_double_stop_un_seul_arret(en_marche, premier, second):
    n = en_marche
    premier(n, STOP)
    n.horloge.t = 1000.1
    second(n, STOP)
    _echos(n)
    assert _publie(n, "route_speed") == ["0", "0"] and _publie(n, "route_goto") == ['"cancel"', '"cancel"']
    assert _arrete(n) == (0.5, "david")                         # la vitesse d'avant, jamais notre propre 0
    assert _publie(n, "rehearsal/chat_move_reply") == []        # un stop n'a de réponse que du sélecteur
    assert [json.loads(s)["arret_vocal"] for s in _publie(n, "rehearsal/state")][-2:] == [False, True]   # dit une fois
    n.horloge.t = 1005.0
    _selecteur(n, GO)                                           # un seul go suffit
    assert _publie(n, "route_speed") == ["0", "0", "0.5"] and _arrete(n) == (None, None)


def test_un_stop_en_retard_n_annule_pas_un_go_plus_recent(en_marche):
    """Régisseur occupé : stop et go relayés déjà traités, le stop direct attendait encore dans sa file."""
    n = en_marche
    _selecteur(n, STOP)
    n.horloge.t = 1005.0
    _selecteur(n, GO)
    n.horloge.t = 1005.2
    _bouche(n, STOP, retard_s=5.1)
    assert _publie(n, "route_speed") == ["0", "0.5"] and _arrete(n) == (None, None)
    assert _voice_moves(n)[-1] == {"cmd": "stop", "origine": "david", "effect": "ignored", "reason": "go_plus_recent"}
    _bouche(n, STOP)                                            # le stop suivant, lui, arrête
    assert _publie(n, "route_speed") == ["0", "0.5", "0"] and _arrete(n) == (0.5, "david")


@pytest.mark.parametrize("retard_stop, retard_go, arrete", [
    (3.1, 0.0, False), (3.0, 0.0, True),            # go arrivé à 1005 : 1,1 s puis 1,0 s après le stop
    (3.9, 1.0, True), (3.0, 3.0, True),             # go arrivé 0,9 s après le stop, ou 1 s avant, mais lu tard
    (5.2, 1.0, False), (-60.0, 0.0, True), (0.0, -60.0, True)],   # horloge reculée : arrivée datée dans le futur
    ids=str)
def test_le_retard_se_juge_a_l_arrivee(en_marche, retard_stop, retard_go, arrete):
    n = en_marche
    n.horloge.t = 1005.0
    _selecteur(n, GO, retard_s=retard_go)
    n.horloge.t = 1007.0
    _bouche(n, STOP, retard_s=retard_stop)
    assert _arrete(n) == ((0.5, "david") if arrete else (None, None))


def test_un_go_de_didier_ne_perime_pas_le_stop(en_marche):
    n = en_marche
    n.horloge.t = 1005.0
    _selecteur(n, {"cmd": "go", "origine": "didier"})
    _bouche(n, STOP, retard_s=5.0)
    assert _arrete(n) == (0.5, "david")


@pytest.mark.parametrize("info", [{}, {"received_timestamp": 0}], ids=["absente", "nulle"])
def test_un_stop_sans_heure_d_arrivee_arrete(en_marche, info):
    """Un arrêt ne dépend jamais d'un horodatage que le middleware ne donnerait pas."""
    n = en_marche
    _selecteur(n, GO)
    n.abonnements["rehearsal/chat_move"].rappel(rclpy_factice.StringTime(msg=json.dumps(STOP)), info)
    assert _publie(n, "route_speed") == ["0"] and _arrete(n) == (0.5, "david")


def test_un_stop_relaye_ne_perime_pas_le_stop_direct(en_marche):
    n = en_marche
    n.horloge.t = 1005.0
    _selecteur(n, STOP)
    _bouche(n, STOP, retard_s=3.0)
    assert _voice_moves(n)[-1].get("reason") != "go_plus_recent" and _arrete(n) == (0.5, "david")


def test_regle_pure():
    assert stop_direct("stop", 10.0, None) == "arret"
    assert (stop_direct("stop", 10.0, 11.0), stop_direct("stop", 10.0, 11.01)) == ("arret", "perime")
    assert stop_direct("stop", 12.0, 11.0) == "arret"
    assert stop_direct({"cmd": "stop", "origine": "didier"}, 12.0, None) is None
    assert stop_direct("pause", 12.0, None) is None
