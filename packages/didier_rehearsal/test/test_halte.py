"""La HALTE avant un bug joué (B5b, étude bugs §11.3, 26/12), à trois étages : la manœuvre pure (goto.py), le
pilote de route et le régisseur (rclpy SIMULÉ, bancs de test_route_driver_goto.py et test_director_node.py).

Mutations (doivent rougir) :
  - la halte attend une pose -> test_halte_finie_au_premier_tick_sans_pose
  - vitesse non nulle avant la fin -> test_en_marche_zero_franc_puis_silence
  - une garde de refus_halte retirée -> test_regle_du_refus, et le test du nœud de cette garde
  - halte refusée sous le seul arrêt vocal (R1) -> test_refusee_quand_la_vitesse_tenue_est_nulle
  - curseur non dit, dit à chaque message, ou mise à 0 d'un cran perdue (R3) -> test_le_curseur_de_david_est_dit_au_selecteur
  - go différé oublié -> test_go_pendant_la_halte_repart_a_l_arrivee
  - reprise réservée à notre manœuvre (T262), ou permise contre un `off` -> test_route_on_de_david_lue_en_retard…
"""
import json

import pytest

from didier_rehearsal.decisions_gestes import refus_halte
from didier_rehearsal.goto import GotoError, GotoManeuver, HaltOrder, parse_order
from test_director_node import (_creer, _echos, _etat_route, _fader, _journal, _publie, _recevoir, _tick_a,
                                regisseur)  # noqa: F401 (fixture)
from test_route_driver_goto import _etats, _odom, _tick, _twists, pilote  # noqa: F401 (fixture)
from test_route_driver_goto import _recevoir as _au_pilote
from theatre_contrats.chat_move import CHAT_MOVE_REPLY_HALTE_RAISONS

HALTE = {"cmd": "halte", "origine": "didier"}
ORDRE = json.dumps({"halt": True})


# ================================================================ la manœuvre
def test_ordre_de_halte_strict():
    assert parse_order({"halt": True}) == HaltOrder("halte")
    for faux in ({"halt": False}, {"halt": 1}, {"halt": "true"}, {"halt": None}, {"halt": True, "forward_m": 1.0},
                 {"halt": True, "name": "banc"}):
        with pytest.raises(GotoError):
            parse_order(faux)


@pytest.mark.parametrize("facteur", [1.0, 0.0, float("nan")])
def test_halte_finie_au_premier_tick_sans_pose(facteur):
    m = GotoManeuver(HaltOrder(), 0)
    assert not m.finished
    s = m.tick(500_000, facteur)                    # ni pose, ni délai, ni curseur
    assert (s.lin, s.ang, s.reason, m.phase) == (0.0, 0.0, "arrived", "arrived")
    m.update_pose(1.0, 2.0, 0.5, 500_100)
    s = m.tick(500_200, facteur)
    assert (s.lin, s.ang) == (0.0, 0.0)


def test_halte_annulee_avant_son_tick():
    m = GotoManeuver(HaltOrder(), 0)
    m.cancel()
    assert m.tick(100, 1.0).reason == "cancelled" and m.phase == "aborted"


# ================================================================ le pilote de route
def test_en_marche_zero_franc_puis_silence(pilote):
    """Le zéro part dans le rappel ; ensuite plus RIEN : le créneau 20 du mux est rendu aux roues du bug."""
    _au_pilote(pilote, "route", "on")
    _odom(pilote, 1.0, 0.0, 0.0, 0)
    _tick(pilote, 10)
    assert _twists(pilote)[-1][0] > 0.0
    pilote.publies.clear()
    _au_pilote(pilote, "route_goto", ORDRE)
    assert _twists(pilote) == [(0.0, 0.0)] and _etats(pilote) == ["goto"]
    for t in (110, 210, 310, 410):
        _odom(pilote, 1.0, 0.0, 0.0, t - 5)
        _tick(pilote, t)
    assert _twists(pilote) == [(0.0, 0.0)] and _etats(pilote) == ["goto", "arrived"]
    assert [json.loads(p) for t, p in pilote.publies if t == "route_goto_result"] == [
        {"name": "halte", "result": "arrived", "reason": "arrived", "travelled": 0.0}]


def test_halte_puis_on_rejoint_la_route(pilote):
    _au_pilote(pilote, "route", "on")
    _odom(pilote, 15.0, 0.0, 0.0, 0)
    _au_pilote(pilote, "route_goto", ORDRE)
    _tick(pilote, 100)
    _au_pilote(pilote, "route", "on")
    assert _etats(pilote)[-1] == "on" and pilote.follower.waypoint_index == 2


def test_halte_refusee_si_route_off_par_david(pilote):
    _au_pilote(pilote, "route", "off")
    pilote.publies.clear()
    _au_pilote(pilote, "route_goto", ORDRE)
    _tick(pilote, 100)
    assert pilote.goto is None and pilote.publies == []


@pytest.mark.parametrize("coupe", [("route_goto", json.dumps("cancel")), ("route", "off")])
def test_stop_ou_off_pendant_la_halte(pilote, coupe):
    _au_pilote(pilote, "route", "on")
    _au_pilote(pilote, "route_goto", ORDRE)
    _au_pilote(pilote, *coupe)
    _tick(pilote, 100)
    assert _etats(pilote)[-1] == "off" and all(v == (0.0, 0.0) for v in _twists(pilote))


def test_le_zero_continu_d_un_arret_ne_change_pas(pilote):
    """Sous un « stop » (vitesse 0), la route « on » tient toujours son créneau : un zéro par tick."""
    _au_pilote(pilote, "route", "on")
    _au_pilote(pilote, "route_speed", "0")
    pilote.publies.clear()
    for t in (100, 200, 300):
        _odom(pilote, 1.0, 0.0, 0.0, t - 5)
        _tick(pilote, t)
    assert _twists(pilote) == [(0.0, 0.0)] * 3


# ================================================================ la règle du régisseur
LIBRE = {"off_by_david": False, "arret_pose": False, "latched_state": "on", "manoeuvre": None}


def test_regle_du_refus():
    assert refus_halte("didier", **LIBRE) is None
    vus = [refus_halte("david", **LIBRE), refus_halte("didier", **dict(LIBRE, off_by_david=True)),
           refus_halte("didier", **dict(LIBRE, arret_pose=True)),
           refus_halte("didier", **dict(LIBRE, latched_state="arrived")),
           refus_halte("didier", **dict(LIBRE, manoeuvre="banc"))]
    assert tuple(vus) == CHAT_MOVE_REPLY_HALTE_RAISONS
    assert refus_halte(None, **LIBRE) == "origine"
    for etat in (None, "off", "goto", "arrived"):
        assert refus_halte("didier", **dict(LIBRE, latched_state=etat)) == "pas_en_route"


def _demander(n, demande=HALTE):
    _recevoir(n, "jeu/chat_move", json.dumps(demande))


def _marche(n, cmd, origine, t):
    n.horloge.t = t
    _recevoir(n, "jeu/chat_move", json.dumps({"cmd": cmd, "origine": origine}))


def _reponse(n):
    return json.loads(_publie(n, "rehearsal/chat_move_reply")[-1])


@pytest.fixture
def en_route(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _recevoir(n, "route_speed", "0.5")
    _etat_route(n, "on", cause="boot")
    return n


def _arriver(n):
    _etat_route(n, "goto")
    _etat_route(n, "arrived")


def test_acceptee_hors_seance_ordonnee_journalisee_repondue(en_route):
    _demander(en_route)
    assert _publie(en_route, "route_goto") == [ORDRE]
    assert _reponse(en_route) == {"demande": HALTE, "effect": "accepted", "reason": None, "name": "halte",
                                  "source": "director"}
    assert [p for t, p in _journal(en_route) if t == "halte"] == [{"effect": "accepted", "origine": "didier"}]
    assert _publie(en_route, "route") == []


@pytest.mark.parametrize("avant, demande, raison", [
    (lambda n: None, dict(HALTE, origine="david"), "origine"),
    (lambda n: None, {"cmd": "halte"}, "origine"),
    (lambda n: _recevoir(n, "route", "off"), HALTE, "route_off_par_david"),
    (lambda n: _marche(n, "stop", "david", 1001.0), HALTE, "arret_pose"),
    (lambda n: _marche(n, "stop", "didier", 1001.0), HALTE, "arret_pose"),
    (lambda n: _etat_route(n, "goto"), HALTE, "pas_en_route"),
    (lambda n: _etat_route(n, "off"), HALTE, "pas_en_route"),
    (lambda n: n.goto_policy.accept("banc"), HALTE, "manoeuvre"),
], ids=["de_david", "sans_origine", "off_de_david", "stop_de_david", "stop_de_didier", "geste", "off", "ordonnee"])
def test_refusee_rien_ne_part(en_route, avant, demande, raison):
    avant(en_route)
    ordres = list(_publie(en_route, "route_goto"))
    arret = en_route.voice.hold_origine
    _demander(en_route, demande)
    assert _publie(en_route, "route_goto") == ordres
    r = _reponse(en_route)
    assert (r["demande"], r["effect"], r["reason"], r["name"]) == (demande, "halte_refusee", raison, None)
    assert en_route.voice.hold_origine == arret                 # jamais un arrêt levé par une halte


@pytest.mark.parametrize("valeur, attendu", [("0", "halte_refusee"), ("0.0", "halte_refusee"), ("0.1", "accepted")])
def test_refusee_quand_la_vitesse_tenue_est_nulle(en_route, valeur, attendu):
    """R1 : curseur à 0, la route « on » tient les roues par son zéro ; la halte les rendrait au bug."""
    _fader(en_route, valeur)
    _demander(en_route)
    assert _reponse(en_route)["effect"] == attendu
    if attendu != "accepted":
        assert _reponse(en_route)["reason"] == "arret_pose" and _publie(en_route, "route_goto") == []


@pytest.mark.parametrize("valeur, attendu", [(0.0, "halte_refusee"), (0.4, "accepted")])
def test_refusee_sous_une_panne_speed_a_0(regisseur, monkeypatch, tmp_path, valeur, attendu):
    panne = {"id": "fader_mort", "type": "speed", "t": 3, "duration_s": 30, "value": valeur}
    n = _creer(regisseur, monkeypatch, tmp_path, [panne])
    _etat_route(n, "on", cause="boot")
    _recevoir(n, "rehearsal/cmd", "start")
    _tick_a(n, 1003.0)
    _demander(n)
    assert _reponse(n)["effect"] == attendu


CURSEUR = {"demande": {"cmd": "curseur", "origine": "david"}, "effect": "accepted", "reason": None, "name": None,
           "source": "director"}


@pytest.mark.parametrize("valeurs, dits", [
    (["0"], [0.0]), (["0.7"], [0.7]), (["0.55"], []),           # vers 0, vers ailleurs, un cran
    (["0.53", "0.56"], [0.56]),                                 # un glissement lent finit par compter
    (["0.52", "0.48", "0.5"], []),                              # tremblement du boîtier
    (["0.05", "0"], [0.05, 0.0]), (["0", "0.01", "0"], [0.0]),  # le dernier cran vers 0 compte, le bruit à 0 non
    (["illisible"], []),
])
def test_le_curseur_de_david_est_dit_au_selecteur(en_route, valeurs, dits):
    for v in valeurs:
        _fader(en_route, v)
    assert [json.loads(r) for r in _publie(en_route, "rehearsal/chat_move_reply")] == [dict(CURSEUR, valeur=v) for v in dits]


def test_nos_propres_vitesses_ne_sont_pas_un_geste_du_curseur(en_route):
    _marche(en_route, "stop", "didier", 1001.0)
    _marche(en_route, "go", "didier", 1010.0)
    _echos(en_route)
    assert _publie(en_route, "route_speed") == ["0", "0.5"] and _publie(en_route, "rehearsal/chat_move_reply") == []


def test_refusee_quand_le_pilote_est_mort(en_route):
    en_route._route_driver_mort = True
    _demander(en_route)
    assert _publie(en_route, "route_goto") == [] and _reponse(en_route)["effect"] == "corps_indisponible"


def test_la_reprise_de_didier_rejoint_la_route(en_route):
    _demander(en_route)
    _arriver(en_route)
    _marche(en_route, "go", "didier", 1020.0)
    assert _publie(en_route, "route") == ["on"]


@pytest.mark.parametrize("arrivee_avant", [False, True])
def test_un_stop_de_david_derriere_la_halte_gagne(en_route, arrivee_avant):
    """Le « go » de la reprise ne le lève pas ; le sien, si."""
    n = en_route
    _demander(n)
    if arrivee_avant:
        _arriver(n)
    _marche(n, "stop", "david", 1000.1)
    assert _publie(n, "route_goto")[-1] == json.dumps("cancel") and _publie(n, "route_speed")[-1] == "0"
    if not arrivee_avant:
        _arriver(n)
    _echos(n)
    _marche(n, "go", "didier", 1020.0)
    _tick_a(n, 1021.0)
    assert _publie(n, "route") == []
    _marche(n, "go", "david", 1030.0)
    assert _publie(n, "route") == ["on"]


@pytest.mark.parametrize("vu_par", ["commande", "cause"])
def test_route_off_de_david_apres_la_halte_aucune_reprise(en_route, vu_par):
    n = en_route
    _demander(n)
    _arriver(n)
    if vu_par == "commande":
        _recevoir(n, "route", "off")
    _etat_route(n, "off", cause="cmd")
    _marche(n, "go", "didier", 1020.0)
    _fader(n, "0.9")
    _tick_a(n, 1021.0)
    assert _publie(n, "route") == []


ON_EN_RETARD = [("cmd", "etat", "goto", "arrived"), ("etat", "cmd", "goto", "arrived"),
                ("etat", "goto", "cmd", "arrived"), ("etat", "goto", "arrived", "cmd"),
                ("cmd", "goto", "arrived"), ("goto", "cmd", "arrived"), ("goto", "arrived", "cmd")]


def _route_on_en_retard(n, arrivees):
    """David remet la route alors qu'elle roule, route_driver lit ce « on » puis la halte ; le régisseur accepte la
    halte d'abord. `etat` : le « on » redit par route_driver (sauté s'il est perdu, file de 1)."""
    _demander(n)
    for quoi in arrivees:
        if quoi == "cmd":
            _recevoir(n, "route", "on")
        else:
            _etat_route(n, "on" if quoi == "etat" else quoi)
    assert n.goto_policy.owned is None and n.reenable.latched_state == "arrived" and _publie(n, "route") == []


@pytest.mark.parametrize("origine", ["didier", "david"])
@pytest.mark.parametrize("arrivees", ON_EN_RETARD)
def test_route_on_de_david_lue_en_retard_la_reprise_et_le_go_relancent(en_route, arrivees, origine):
    """T262 [sécurité] : la halte n'était plus la nôtre, Didier restait planté, GO de la console compris."""
    _route_on_en_retard(en_route, arrivees)
    _marche(en_route, "go", origine, 1020.0)
    assert _publie(en_route, "route") == ["on"]


@pytest.mark.parametrize("arrivees", ON_EN_RETARD)
def test_route_on_de_david_lue_en_retard_puis_son_off_rien_ne_repart(en_route, arrivees):
    n = en_route
    _route_on_en_retard(n, arrivees)
    _recevoir(n, "route", "off")                                # l'état « arrived » n'a pas encore changé
    _marche(n, "go", "didier", 1020.0)
    _marche(n, "go", "david", 1025.0)
    _etat_route(n, "off", cause="cmd")
    _marche(n, "go", "didier", 1030.0)
    _marche(n, "go", "david", 1035.0)
    _fader(n, "0.9")
    _tick_a(n, 1036.0)
    assert _publie(n, "route") == []


def test_route_on_de_david_lue_en_retard_un_stop_de_david_attend_son_go(en_route):
    n = en_route
    _route_on_en_retard(n, ON_EN_RETARD[0])
    _marche(n, "stop", "david", 1010.0)
    _echos(n)
    _marche(n, "go", "didier", 1020.0)
    assert _publie(n, "route") == []
    _marche(n, "go", "david", 1030.0)
    assert _publie(n, "route") == ["on"]


def test_go_pendant_la_halte_repart_a_l_arrivee(en_route):
    """Le « go » de David entre l'ordre et son arrivée : retenu, pas perdu (GotoPolicy, GO DIFFÉRÉ)."""
    n = en_route
    _demander(n)
    _etat_route(n, "goto")
    _marche(n, "go", "david", 1000.05)
    assert _publie(n, "route") == []
    _etat_route(n, "arrived")
    assert _publie(n, "route") == ["on"]


def test_le_curseur_relance_la_route_quittee(en_route):
    """Voulu : David conduit. C'est le sélecteur qui coupe alors le bug (didier_jeu, test_bug.py)."""
    n = en_route
    _demander(n)
    _arriver(n)
    _fader(n, "0.52")
    assert _publie(n, "route") == []                            # tremblement du boîtier
    _fader(n, "0.7")
    assert _publie(n, "route") == ["on"]
