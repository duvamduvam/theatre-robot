"""Régisseur × gestes chiffrés « tourner » / « avancer » (lot M2,
spec-aller-voir.md §7.2-§7.3) — arbitrage PUR puis node avec rclpy SIMULÉ
(banc RÉUTILISÉ de test_director_node.py). Valeurs GRAVÉES.

Mutations du lot M2 (doivent rougir) :
  - signe de la compat inversé (gauche = −90) -> test_tourner_compat_sens
  - borne |angle| ≤ 180 retirée -> test_tourner_refus_hors_bornes
  - recul accepté -> test_avancer_refus_recul_et_bornes
  - borne 5 m retirée -> test_avancer_refus_recul_et_bornes
  - refus route_off_by_david retiré pour les gestes -> test_node_geste_refuse_route_off_par_david
  - arrêt vocal non levé à l'acceptation d'un geste -> test_node_tourner_leve_l_arret_vocal
  - « stop » sans cancel pendant un geste -> test_node_stop_annule_le_geste

T132 (17/12, spec-t132.md §3.2) : « avancer » reste dans le COULOIR du tracé. Tracé de
config/chantiers.yaml (le Mail sur y = 0 de x = 2 à 70), cap en radians ; y choisis hors des
multiples de 0,05 (aucune comparaison pile sur la limite). Mutations vérifiées à la main, chacune
rougit :
  - couloir ignoré dans decide_forward         -> A1, A3, A4, A7
  - limite = COULOIR_M seul (départ oublié)     -> A5
  - limite = distance de départ seule          -> A1
  - plancher FORWARD_MIN_M oublié (ordre de 0) -> A3
  - cap ignoré (avance supposée le long de x)  -> A1, A7
  - nom de l'ordre = distance demandée         -> A1, A10
  - bord_du_chemin absent de la réponse        -> A10 (+ A14, didier_jeu)
  - pose ou tracé non passés par _geste        -> A10
Relecture adverse T132 (17/12), chacune rougit :
  - cap de l'ordre ignoré par goto (cap de la 1re pose)  -> test_c1_cap_qui_change_entre_decision_et_execution
  - cap absent de l'ordre émis                           -> idem, A1-A10
  - cap None accepté sans tracé                          -> test_t132_cap_inconnu_refuse_meme_sans_trace
  - reste arrondi à 0,0 dit quand même (M2)              -> test_m2_node_reste_nul_au_dixieme_pas_dit
"""
import json
import math

import pytest

from test_director_node import (_cmd, _creer, _echos, _etat_route, _fader,
                                                 _journal, _publie, _recevoir, _voix,
                                                 regisseur)  # noqa: F401 (fixture)
from test_director_node_goto import _odom
from test_aller_voir_bord import ROUTE as CHANTIERS
from didier_rehearsal.director import decide_forward, decide_turn
from didier_rehearsal.goto import ALIGN, ARRIVED, DRIVE, ForwardOrder, GotoConfig, GotoManeuver, parse_order


def _t(intent, pose_known=True, off_by_david=False):
    d = decide_turn(intent, pose_known=pose_known, off_by_david=off_by_david)
    return d.effect, d.reason, d.name, None if d.order is None else json.loads(d.order)


def _f(intent, pose=(1.0, 0.0, 0.0), trace=(), off_by_david=False):
    d = decide_forward(intent, pose=pose, trace=trace, off_by_david=off_by_david)
    return d.effect, d.reason, d.name, None if d.order is None else json.loads(d.order)


# --- arbitrage pur -------------------------------------------------------------------

def test_tourner_angle_signe_gauche_positif():
    assert _t({"angle_deg": 90}) == ("accepted", None, "pivot +90°", {"turn_rad": 1.5707963267948966})
    assert _t({"angle_deg": -45}) == ("accepted", None, "pivot -45°", {"turn_rad": -0.7853981633974483})
    assert _t({"angle_deg": 180})[3] == {"turn_rad": math.pi}


def test_tourner_compat_sens():
    assert _t({"sens": "gauche"})[2:] == ("pivot +90°", {"turn_rad": 1.5707963267948966})
    assert _t({"sens": "Droite "})[2:] == ("pivot -90°", {"turn_rad": -1.5707963267948966})
    assert _t({"sens": "demi_tour"})[2:] == ("pivot +180°", {"turn_rad": math.pi})
    assert _t({"angle_deg": 30, "sens": "droite"})[2] == "pivot +30°"     # angle_deg fait foi


@pytest.mark.parametrize("intent, reason", [
    ({"angle_deg": 0}, "hors_bornes"), ({"angle_deg": 180.5}, "hors_bornes"),
    ({"angle_deg": -270}, "hors_bornes"), ({"angle_deg": "90"}, "illisible"),
    ({"angle_deg": True}, "illisible"), ({"angle_deg": None, "sens": "gauche"}, "illisible"),
    ({"sens": "tout_droit"}, "illisible"), ({}, "illisible"),
])
def test_tourner_refus_hors_bornes(intent, reason):
    assert _t(intent) == ("invalid", reason, None, None)


def test_avancer_accepte():
    assert _f({"metres": 2}) == ("accepted", None, "avancer 2 m", {"forward_m": 2.0, "heading_rad": 0.0})
    assert _f({"metres": 5})[0] == "accepted"
    assert _f({"metres": 0.1})[0] == "accepted"                          # plancher inclus


@pytest.mark.parametrize("intent, reason", [
    ({"metres": -1}, "recul"), ({"metres": 0}, "hors_bornes"), ({"metres": 5.5}, "hors_bornes"),
    pytest.param({"metres": 0.09}, "hors_bornes", id="sous 10 cm"),
    ({"metres": "2"}, "illisible"), ({}, "illisible"), ({"metres": float("nan")}, "illisible"),
])
def test_avancer_refus_recul_et_bornes(intent, reason):
    assert _f(intent) == ("invalid", reason, None, None)


def test_refus_communs_dans_l_ordre():
    assert _t({"angle_deg": 90}, off_by_david=True, pose_known=False)[0] == "route_off_by_david"
    assert _t({"angle_deg": 90}, pose_known=False)[:3] == ("no_pose", None, "pivot +90°")
    assert _f({"metres": 1}, off_by_david=True)[0] == "route_off_by_david"
    assert _f({"metres": 1}, pose=None)[0] == "no_pose"
    assert _f({"metres": -1}, off_by_david=True)[:2] == ("invalid", "recul")   # invalide d'abord


# --- T132 : « avancer » dans le couloir du tracé (spec-t132.md §3.2) ------------------

def _c(metres, pose, trace=CHANTIERS.waypoints):
    """(effect, reason, name, ordre, reste_m) d'« avancer `metres` » sur le tracé de chantiers.yaml."""
    d = decide_forward({"cmd": "avancer", "metres": metres}, pose=pose, trace=trace, off_by_david=False)
    return d.effect, d.reason, d.name, None if d.order is None else json.loads(d.order), d.reste_m


@pytest.mark.parametrize("metres, pose, attendu", [
    # A1 : séance du 17/12 — depuis y = 4,68 vers la façade, 5,0 − 4,68 = 0,32 : 0,30 au pas de 0,05.
    pytest.param(1.0, (13.5, 4.68, math.pi / 2),
                 ("accepted", None, "avancer 0.3 m", {"forward_m": 0.3, "heading_rad": 1.5708}, 0.7), id="A1"),
    # A2 : sur le tracé, 4 m vers le nord, jusqu'à y = 4 : dans le couloir.
    pytest.param(4.0, (13.5, 0.0, math.pi / 2),
                 ("accepted", None, "avancer 4 m", {"forward_m": 4.0, "heading_rad": 1.5708}, None),
                 id="A2"),
    # A3 : y = 4,98, le premier pas (5,03) sort : 0 m permis, sous FORWARD_MIN_M.
    pytest.param(1.0, (13.5, 4.98, math.pi / 2), ("invalid", "bord_du_chemin", None, None, None), id="A3"),
    # A4 : déjà dehors (5,65), il ne s'en éloigne pas plus.
    pytest.param(1.0, (13.5, 5.65, math.pi / 2), ("invalid", "bord_du_chemin", None, None, None), id="A4"),
    # A5 : déjà dehors mais il revient vers le tracé.
    pytest.param(1.0, (13.5, 5.65, -math.pi / 2),
                 ("accepted", None, "avancer 1 m", {"forward_m": 1.0, "heading_rad": -1.5708}, None),
                 id="A5"),
    # A6 : le long du tracé à 4,9 m de lui.
    pytest.param(3.0, (13.5, 4.9, 0.0), ("accepted", None, "avancer 3 m", {"forward_m": 3.0, "heading_rad": 0.0}, None),
                 id="A6"),
    # A7 : en biais (45°) depuis y = 3 : 3 + t·0,7071 ≤ 5 -> t ≤ 2,828, soit 2,80 ; reste 2,2.
    pytest.param(5.0, (13.5, 3.0, math.pi / 4),
                 ("accepted", None, "avancer 2.8 m", {"forward_m": 2.8, "heading_rad": 0.7854}, 2.2), id="A7"),
    # A8 : cap refusé (cap_odometrie -> None) : jamais un trajet sur un cap inventé.
    pytest.param(1.0, (13.5, 4.68, None), ("no_pose", None, "avancer 1 m", None, None), id="A8"),
])
def test_t132_avancer_reste_dans_le_couloir(metres, pose, attendu):
    assert _c(metres, pose) == attendu


def test_t132_cap_inconnu_refuse_meme_sans_trace():
    # Relecture adverse : sans tracé, le cap n'est pas lu pour le couloir — il l'est pour l'ordre.
    assert _c(1.0, (13.5, 4.68, None), trace=()) == ("no_pose", None, "avancer 1 m", None, None)
    assert _c(1.0, None, trace=()) == ("no_pose", None, "avancer 1 m", None, None)


def test_c1_cap_qui_change_entre_decision_et_execution():
    """Relecture adverse T132 (C1) : Didier pivote vers la façade (0,6 rad/s). « Avancer 5 m » est
    décidé au cap 3° depuis (13,5 ; 4,7) : 4,7 + 5 × sin 3° = 4,96 ≤ 5,0, accepté entier. À
    l'exécution il est à 18° : sur ce cap il finirait à 4,7 + 5 × sin 18° = 6,25, HORS des dalles
    (bord à 6,0). L'ordre porte le cap décidé ; goto s'y aligne sur place, puis roule dessus.
    Cinématique d'unicycle parfaite, ticks de 100 ms, pose fraîche à chaque tick."""
    d = decide_forward({"cmd": "avancer", "metres": 5}, pose=(13.5, 4.7, math.radians(3)),
                       trace=CHANTIERS.waypoints, off_by_david=False)
    assert (d.effect, d.name, json.loads(d.order), d.reste_m) == (
        "accepted", "avancer 5 m", {"forward_m": 5.0, "heading_rad": 0.0524}, None)
    ordre = parse_order(json.loads(d.order))
    assert ordre == ForwardOrder("avancer 5 m", 5.0, 0.0524)
    g = GotoManeuver(ordre, 0, GotoConfig())
    x, y, cap = 13.5, 4.7, math.radians(18)
    g.update_pose(x, y, cap, 0)
    phases, y_max = [], y
    for k in range(1, 400):
        out = g.tick(100 * k, 1.0)
        if not phases or phases[-1] != out.phase:
            phases.append(out.phase)
        if g.finished:
            break
        x, y, cap = x + out.lin * 0.1 * math.cos(cap), y + out.lin * 0.1 * math.sin(cap), cap + out.ang * 0.1
        y_max = max(y_max, y)
        g.update_pose(x, y, cap, 100 * k + 50)
    assert phases == [ALIGN, DRIVE, ARRIVED] and g.reason == "arrived"
    assert (k, round(x, 3), round(y, 3), round(y_max, 3)) == (152, 18.445, 4.976, 4.976)


def test_t132_a9_sans_trace_inchange():
    assert _c(1.0, (13.5, 4.68, math.pi / 2), trace=()) == (
        "accepted", None, "avancer 1 m", {"forward_m": 1.0, "heading_rad": 1.5708}, None)


# --- node --------------------------------------------------------------------------

def _geste(noeud, intent, t=None):
    if t is not None:
        noeud.horloge.t = t
    _recevoir(noeud, "jeu/chat_move", json.dumps(intent))


def _ordres(noeud):
    return [json.loads(m) for m in _publie(noeud, "route_goto")]


def test_node_tourner_accepte_hors_seance(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _etat_route(n, "off", cause="boot")
    _odom(n, 1.0, 0.0)
    _geste(n, {"cmd": "tourner", "angle_deg": 90, "bavard": "x"})
    assert [p for t, p in _journal(n) if t == "tourner"] == [
        {"angle_deg": 90, "effect": "accepted", "name": "pivot +90°"}]   # champs du contrat seuls
    assert _ordres(n) == [{"turn_rad": 1.5707963267948966}]
    # Nom de l'ordre dans la réponse (15/11) : celui que route_goto_result renverra.
    assert [json.loads(m)["name"] for m in _publie(n, "rehearsal/chat_move_reply")] == ["pivot +90°"]


def test_node_avancer_refus_recul_rien_ne_part(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 1.0, 0.0)
    _geste(n, {"cmd": "avancer", "metres": -2})
    assert [p for t, p in _journal(n) if t == "avancer"] == [
        {"metres": -2, "effect": "invalid", "reason": "recul"}]
    assert _ordres(n) == []
    # Le refus revient au chat avec sa sous-raison (15/11).
    assert [json.loads(m) for m in _publie(n, "rehearsal/chat_move_reply")] == [
        {"demande": {"cmd": "avancer", "metres": -2}, "effect": "invalid", "reason": "recul", "name": None,
         "source": "director"}]


def test_node_geste_refuse_route_off_par_david(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 1.0, 0.0)
    _recevoir(n, "route", "on"); _etat_route(n, "on")
    _recevoir(n, "route", "off")                    # `off` de David VU
    _geste(n, {"cmd": "tourner", "sens": "gauche"})
    _geste(n, {"cmd": "avancer", "metres": 1})
    assert [p["effect"] for t, p in _journal(n) if t in ("tourner", "avancer")] == [
        "route_off_by_david", "route_off_by_david"]
    assert _ordres(n) == []


def test_node_geste_sans_pose_refuse(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _geste(n, {"cmd": "avancer", "metres": 1})
    assert [p["effect"] for t, p in _journal(n) if t == "avancer"] == ["no_pose"]
    assert _ordres(n) == []


def test_node_tourner_leve_l_arret_vocal(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _fader(n, "0.6")
    _recevoir(n, "route", "on"); _etat_route(n, "on")
    _odom(n, 1.0, 0.0)
    _voix(n, "stop", t=1001.0)
    _echos(n)
    _odom(n, 1.0, 0.0, t=1002.0)
    _geste(n, {"cmd": "tourner", "sens": "droite"})
    assert _publie(n, "route_speed") == ["0", "0.6"]
    assert n.voice.hold_before is None
    assert ("voice_hold_released", {"by": "tourner", "speed": 0.6}) in _journal(n)
    assert _ordres(n) == ["cancel", {"turn_rad": -1.5707963267948966}]


def test_node_stop_annule_le_geste(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 1.0, 0.0)
    _geste(n, {"cmd": "avancer", "metres": 3})
    _etat_route(n, "goto")
    _voix(n, "stop", t=1001.0)
    assert _publie(n, "route_goto")[-1] == '"cancel"'
    _etat_route(n, "off")
    assert _journal(n)[-1] == ("goto_cancelled", {"name": "avancer 3 m", "by": "stop"})


def test_t132_a10_node_avancer_raccourci_au_bord_du_chemin(regisseur, monkeypatch, tmp_path):
    # Tracé du banc : (0 ; 0) -> (20 ; 0). Odométrie de A1 : (13,5 ; 4,68), cap 90° -> 0,3 m permis.
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 13.5, 4.68, cap_deg=90.0)
    _geste(n, {"cmd": "avancer", "metres": 1})
    assert _ordres(n) == [{"forward_m": 0.3, "heading_rad": 1.5708}]
    assert [p for t, p in _journal(n) if t == "avancer"] == [
        {"metres": 1, "effect": "accepted", "name": "avancer 0.3 m", "bord_du_chemin": 0.7}]
    assert [json.loads(m) for m in _publie(n, "rehearsal/chat_move_reply")] == [
        {"demande": {"cmd": "avancer", "metres": 1}, "effect": "accepted", "reason": None, "name": "avancer 0.3 m",
         "source": "director", "bord_du_chemin": 0.7}]


def test_m2_node_reste_nul_au_dixieme_pas_dit(regisseur, monkeypatch, tmp_path):
    # Relecture adverse T132 (M2) : depuis y = 4,04 cap 90°, « avancer 0,97 m » finirait à 5,01 : raccourci
    # à 0,95 (4,99), 0,02 m non faits. Le journal garde 0,02 ; la réponse (au dixième) ne dit rien :
    # « il te manquait 0,0 m » serait faux, le geste est fait à 5 cm près (tolérance d'arrivée).
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 13.5, 4.04, cap_deg=90.0)
    _geste(n, {"cmd": "avancer", "metres": 0.97})
    assert _ordres(n) == [{"forward_m": 0.95, "heading_rad": 1.5708}]
    assert [p for t, p in _journal(n) if t == "avancer"] == [
        {"metres": 0.97, "effect": "accepted", "name": "avancer 0.95 m", "bord_du_chemin": 0.02}]
    assert [json.loads(m) for m in _publie(n, "rehearsal/chat_move_reply")] == [
        {"demande": {"cmd": "avancer", "metres": 0.97}, "effect": "accepted", "reason": None,
         "name": "avancer 0.95 m", "source": "director"}]


def test_node_go_apres_pivot_rejoint(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _recevoir(n, "route", "on"); _etat_route(n, "on")
    _cmd(n, "start")
    _odom(n, 1.0, 0.0, t=1001.0)
    _geste(n, {"cmd": "tourner", "sens": "demi_tour"})
    _etat_route(n, "goto"); _etat_route(n, "arrived")
    assert _journal(n)[-1] == ("goto_arrived", {"name": "pivot +180°"})
    _voix(n, "go", t=1010.0)
    assert _publie(n, "route") == ["on"]


def test_litteraux_partages_avec_chat_node():
    """Chaînes et bornes gravées des DEUX côtés (chat_node, dépôt vision)."""
    from didier_rehearsal import contracts
    from theatre_contrats import chat_move
    assert (chat_move.CHAT_MOVE_TURN_CMD, chat_move.CHAT_MOVE_FORWARD_CMD) == ("tourner", "avancer")
    assert contracts.TURN_DEG_COMPAT == {"gauche": 90.0, "droite": -90.0, "demi_tour": 180.0}
    assert (contracts.TURN_MAX_DEG, contracts.TURN_TIMEOUT_S) == (180.0, 15.0)
    assert contracts.FORWARD_MIN_M == 0.1
    assert (contracts.FORWARD_MAX_M, contracts.FORWARD_TIMEOUT_BASE_S, contracts.FORWARD_TIMEOUT_PER_M_S) == \
        (5.0, 10.0, 4.0)
