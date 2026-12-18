"""Relance de la route SOUS UN ARRÊT (relecture adverse du 28/11, défaut roues en sim).

Scénario du relecteur : séance « chantiers », route ON ; David presse le gros STOP de la page
scène (arrêt d'origine david, route_speed 0, route tenue « on » à zéro) ; la panne `reboot`
tue route_driver (`reenable: true`) ; la relance s'armait (route latchée « on »), route_driver
renaissait à la vitesse de SON launch (0,5) et le régisseur renvoyait « on » sans jamais
republier le 0 : Didier roulait sous le verrou de David, sans GO. Variante : le STOP pressé
pendant que route_driver est mort, son 0 part dans le vide, même fin.

Correction (director.vitesse_tenue, ReenablePolicy.hold, VoiceMove.relaunch_due(held=…),
DirectorNode._arret_tenu / _retablir_vitesse) : tant que la vitesse tenue est nulle, aucun
« route on » ne part (relance après kill ni salve vocale) ; la relance reste armée sans
expirer et part à la levée de l'arrêt ; à la renaissance de route_driver, et au premier « on »
qui suit, la vitesse tenue est republiée si elle diffère de celle du launch.

Banc : celui de test_director_node.py (rclpy simulé, journal relu sur disque). Mutations qui
doivent rougir (jouées le 28/11) :
  - garde `_arret_tenu` retirée du tick -> test_stop_david_puis_reboot_aucune_vitesse_avant_le_go,
    test_stop_pendant_la_mort_de_route_driver_vitesse_0_a_la_renaissance,
    test_stop_de_didier_retient_aussi_la_relance ;
  - republication à la cause « boot » retirée -> test_stop_pendant_la_mort_…_renaissance,
    test_renaissance_rend_le_fader_de_david ;
  - republication au premier « on » retirée -> test_route_on_de_david_apres_renaissance_republie_le_0 ;
  - échéance non repoussée dans hold() -> test_hold_n_expire_pas_et_la_relance_part_a_la_levee,
    test_stop_david_puis_reboot_…, test_stop_pendant_la_mort_… ;
  - `held` ignoré par relaunch_due -> test_salve_retenue_ne_part_pas_et_expire,
    test_salve_vocale_fader_a_zero_aucun_on.
(L5-3b : la lubie stop du scénario est supprimée, son test et sa ligne de vitesse_tenue avec.)
Relecture adverse de la PR #68 (28/11), mêmes règles, toutes rouges :
  - B2 manœuvre acceptée sans annuler la relance -> test_b2_manoeuvre_acceptee_annule_la_relance_retenue ;
  - C1 rétablissement au seul « on » -> test_c1_* (et 3 autres) ;
  - C2 min retiré de vitesse_tenue -> test_c2_batterie_active_…, test_vitesse_tenue_* ;
  - C3 panne `speed` ou fader ignorés par le nœud -> test_c3_relance_apres_kill_sous_fader_mort,
    test_c3_relance_apres_kill_sous_fader_a_zero (et d'autres) ;
  - « on » venu d'ailleurs pris pour une confirmation -> test_pure_un_on_venu_d_ailleurs_…,
    test_route_on_de_david_sous_relance_retenue_aucun_route_reenable ;
  - fin de séance qui garde la relance -> test_fin_de_seance_vide_la_relance_retenue.
Suite de la relecture (28/11), toutes rouges :
  - B2 restreint à « aller voir » -> test_b2_chaque_geste_accepte_annule_la_relance_retenue[4 gestes] ;
  - garde « corps_indisponible » retirée, ou kill de route_driver non noté ->
    test_geste_pendant_la_mort_de_route_driver_refuse_corps_indisponible[5 gestes],
    test_corps_indisponible_sans_relance_armee_et_go_apres_renaissance ;
  - cause « boot » qui ne rend pas la main -> les mêmes, plus test_b2_* ;
  - phrase de la bouche retirée (move_task) -> test_move_task.py::test_raisons_en_clair_gravees.
"""
import json

import pytest

from didier_rehearsal.director import (VOICE_RELAUNCH_CONFIRM_S, ReenablePolicy, VoiceMove,
                                       vitesse_tenue)

from test_director_node_goto import _aller_voir, _intention, _odom, _ordres
from test_director_tour import TOUR_BANC, _tours_frere
from test_director_node import (BATTERIE, _PublieurCasse, _cmd, _creer, _etat_route, _fader, _journal, _voice_moves,
                                          _publie, _recevoir, _tick_a, _voix, regisseur)  # noqa: F401 (fixture)

REBOOT = {"id": "reboot", "type": "kill", "t": 5, "process": "route_driver", "reenable": True}
REBOOT_SANS_REPRISE = {"id": "reboot_sans_reprise", "type": "kill", "t": 5, "process": "route_driver",
                       "reenable": False}
STOP_DAVID = {"cmd": "stop", "origine": "david"}
GO_DAVID = {"cmd": "go", "origine": "david"}


# --- logique pure ---------------------------------------------------------------------

def test_vitesse_tenue_zero_sous_tout_arret_sinon_panne_sinon_en_vigueur():
    assert vitesse_tenue(arret_vocal=True, panne_speed=1.0, en_vigueur=0.5) == 0
    assert vitesse_tenue(arret_vocal=False, panne_speed=0.4, en_vigueur=0.5) == 0.4
    # Panne `speed` : le MIN avec la vitesse en vigueur, le plus prudent gagne (relecture C2).
    assert vitesse_tenue(arret_vocal=False, panne_speed=1.0, en_vigueur=0.5) == 0.5
    assert vitesse_tenue(arret_vocal=False, panne_speed=0.4, en_vigueur=0.3) == 0.3
    assert vitesse_tenue(arret_vocal=False, panne_speed=0.4, en_vigueur=None) == 0.4
    assert vitesse_tenue(arret_vocal=False, panne_speed=None, en_vigueur=0.3) == 0.3
    assert vitesse_tenue(arret_vocal=False, panne_speed=None, en_vigueur=None) is None


def test_preuve_du_relecteur_le_stop_retient_la_relance():
    """La preuve de la relecture, rejouée : stop de David (retenue 0,5), relance armée sur la
    route latchée « on » — mais sous l'arrêt, hold() remplace due() : rien ne part."""
    voix = VoiceMove()
    assert voix.decide("stop", 0.0, route_on=True, relaunch_refusal=None,
                       speed_in_effect=0.5).speed == 0
    assert (voix.hold_before, voix.hold_origine) == (0.5, "david")
    p = ReenablePolicy(min_delay_s=6.0, max_delay_s=30.0, retry_s=1.0)
    p.note_state("on", 0.0)
    assert p.arm("reboot", 1.0) is True
    assert p.hold(7.0) == ["reboot"]               # retenue, dite une fois
    assert p.hold(8.0) == []
    assert p.pending() == ["reboot"]


def test_hold_n_expire_pas_et_la_relance_part_a_la_levee():
    p = ReenablePolicy(min_delay_s=6.0, max_delay_s=30.0, retry_s=1.0)
    p.note_state("on", 0.0)
    p.arm("k", 0.0)                                # échéance d'origine : 30 s
    for t in range(1, 101):
        p.hold(float(t))                           # arrêt de 100 s
    assert p.pending() == ["k"]
    assert p.due(101.0, True) == (True, [])        # levée : « on » tout de suite
    assert p.due(123.5, True) == (True, [])        # ré-essais tant que non confirmée…
    assert p.due(124.0, True) == (False, ["k"])    # …puis expiration, 24 s après le dernier hold


def test_salve_retenue_ne_part_pas_et_expire():
    voix = VoiceMove()
    assert voix.decide("go", 0.0, route_on=False, relaunch_refusal=None,
                       speed_in_effect=0.0).effect == "relaunch"
    assert voix.relaunch_due(0.0, held=True) == (False, False)
    assert voix.relaunch_due(1.0, held=True) == (False, False)
    assert voix.relaunch_due(VOICE_RELAUNCH_CONFIRM_S, held=True) == (False, True)


# --- le nœud --------------------------------------------------------------------------

def _relance_prete(regisseur, monkeypatch, n):
    """route_driver vivant et abonné à `route` : la relance après kill PEUT partir."""
    monkeypatch.setattr(regisseur, "apply", lambda op, process: [4242])
    monkeypatch.setattr(regisseur, "find_pids", lambda _process: [4242])
    n.publishers["route"].get_subscription_count = lambda: 1


def _seance_route_on(n):
    _etat_route(n, "off", cause="boot")            # démarrage de route_driver
    _recevoir(n, "route", "on"); _etat_route(n, "on")
    _cmd(n, "start")                               # t = 1000


def _ticks(n, debut, fin):
    for t in range(int(debut * 10), int(fin * 10) + 1, 5):
        _tick_a(n, t / 10.0)


def _non_nulles(n):
    return [v for v in _publie(n, "route_speed") if float(json.loads(v)) != 0.0]


def test_stop_david_puis_reboot_aucune_vitesse_avant_le_go(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)                 # gros STOP de la page scène
    assert _publie(n, "route_speed") == ["0"]
    _tick_a(n, 1005.0)                             # kill, relance armée (route latchée « on »)
    assert "fault_start" in [t for t, _ in _journal(n)]
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")            # route_driver renaît, à 0,5, éteint
    _ticks(n, 1010.5, 1060.0)                      # 50 s : au-delà de l'échéance d'origine (30 s)
    assert _publie(n, "route") == []               # aucun « on » sous l'arrêt de David
    assert _non_nulles(n) == []                    # aucune vitesse non nulle
    assert [p for t, p in _journal(n) if t == "route_reenable_held"] == [
        {"after_kill": ["reboot"], "reason": "arret"}]
    assert "route_reenable_expired" not in [t for t, _ in _journal(n)]
    _voix(n, GO_DAVID, t=1061.0)                   # le GO de David : il repart
    assert _publie(n, "route_speed")[-1] == "0.5"
    _tick_a(n, 1061.1)
    assert _publie(n, "route") == ["on"]
    _etat_route(n, "on")
    assert ("route_reenable", {"after_kill": ["reboot"]}) in _journal(n)


def test_stop_pendant_la_mort_de_route_driver_vitesse_0_a_la_renaissance(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)                             # kill
    _voix(n, STOP_DAVID, t=1007.0)                 # STOP pendant la mort : ce 0 part dans le vide
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")            # renaissance : le 0 est REPUBLIÉ (boot, puis « off »)
    assert _publie(n, "route_speed") == ["0", "0", "0"]
    assert ("route_speed_retablie", {"quand": "boot", "speed": 0}) in _journal(n)
    assert ("route_speed_retablie", {"quand": "off", "speed": 0}) in _journal(n)
    _ticks(n, 1010.5, 1040.0)
    assert _publie(n, "route") == [] and _non_nulles(n) == []
    _voix(n, GO_DAVID, t=1041.0)
    _tick_a(n, 1041.1)
    assert _publie(n, "route") == ["on"] and _publie(n, "route_speed")[-1] == "0.5"


def test_route_on_de_david_apres_renaissance_republie_le_0(regisseur, monkeypatch, tmp_path):
    """Le 0 de la renaissance a pu se perdre (découverte DDS) : au premier « on » qui suit
    (ici une Route ON de David, sans relance armée), la vitesse tenue repart APRÈS lui."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT_SANS_REPRISE])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    avant = len(_publie(n, "route_speed"))
    _recevoir(n, "route", "on"); _etat_route(n, "on")
    assert _publie(n, "route_speed")[avant:] == ["0"]
    assert ("route_speed_retablie", {"quand": "on", "speed": 0}) in _journal(n)
    _etat_route(n, "off"); _etat_route(n, "on")    # un seul rétablissement par renaissance
    assert len(_publie(n, "route_speed")) == avant + 1


def test_renaissance_sans_arret_ne_republie_rien_si_vitesse_du_launch(regisseur, monkeypatch, tmp_path):
    """Sans arrêt ni fader, la vitesse tenue EST celle du launch : rien à rétablir."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _tick_a(n, 1011.0)
    assert _publie(n, "route") == ["on"] and _publie(n, "route_speed") == []


def test_renaissance_rend_le_fader_de_david(regisseur, monkeypatch, tmp_path):
    """Même défaut sans arrêt : fader à 0,2, route_driver renaît à 0,5 — rétabli à 0,2."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _fader(n, "0.2")
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    assert _publie(n, "route_speed") == ["0.2", "0.2"]   # au boot, puis à l'état « off »


def test_stop_de_didier_retient_aussi_la_relance(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, {"cmd": "stop", "origine": "didier"}, t=1002.0)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1020.0)
    assert _publie(n, "route") == [] and _non_nulles(n) == []
    _voix(n, {"cmd": "go", "origine": "didier"}, t=1021.0)
    _tick_a(n, 1021.1)
    assert _publie(n, "route") == ["on"]


def test_salve_vocale_fader_a_zero_aucun_on(regisseur, monkeypatch, tmp_path):
    """Salve vocale (« go » sur une route éteinte par un respawn) : fader de David à 0,
    route_driver renaît à 0,5 — aucun « on » ne part, la salve expire."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT_SANS_REPRISE])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _fader(n, "0")
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _voix(n, GO_DAVID, t=1011.0)
    _ticks(n, 1011.5, 1015.0)
    assert _publie(n, "route") == []
    assert ("voice_relaunch_expired", {}) in _journal(n)


# --- relecture adverse de la PR #68 (28/11) ------------------------------------------

def test_pure_un_on_venu_d_ailleurs_ne_confirme_pas_la_relance():
    p = ReenablePolicy(min_delay_s=6.0, max_delay_s=30.0)
    p.note_state("on", 0.0); p.arm("k", 0.0)
    p.hold(7.0)
    assert p.note_state("on", 8.0) == []            # rien n'est parti de chez nous
    assert p.pop_superseded() == ["k"] and p.pending() == []
    assert p.pop_superseded() == []


def test_b2_manoeuvre_acceptee_annule_la_relance_retenue(regisseur, monkeypatch, tmp_path):
    """STOP de David, reboot, relance retenue, puis « aller voir banc » de David : la
    manœuvre est acceptée et AUCUN « route on » ne part ensuite (il l'abandonnerait)."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1020.0)
    assert n.reenable.pending() == ["reboot"]
    _odom(n, 1.0, 0.0, t=1020.2)
    _aller_voir(n, "banc")
    assert _ordres(n)[-1]["name"] == "banc"         # acceptée
    assert ("route_reenable_cancelled", {"after_kill": ["reboot"], "by": "aller_voir"}) in _journal(n)
    _ticks(n, 1020.5, 1060.0)
    assert _publie(n, "route") == []


def test_c1_retablie_aussi_a_l_etat_goto_puis_plus_rien(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT_SANS_REPRISE])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _fader(n, "0.3")
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _recevoir(n, "route_state_cause", json.dumps("boot"))   # boot : 1er envoi
    _etat_route(n, "goto")                          # une manœuvre part avant tout « off » vu
    assert _publie(n, "route_speed") == ["0.3", "0.3"]
    assert ("route_speed_retablie", {"quand": "goto", "speed": 0.3}) in _journal(n)
    _etat_route(n, "arrived"); _etat_route(n, "on")   # ré-essai fini
    assert _publie(n, "route_speed") == ["0.3", "0.3"]


def test_c1_reessai_a_chaque_etat_jusqu_au_premier_on(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT_SANS_REPRISE])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _recevoir(n, "route_state_cause", json.dumps("boot"))
    _etat_route(n, "off"); _etat_route(n, "off")
    assert _publie(n, "route_speed") == ["0", "0", "0", "0"]   # stop, boot, off, off
    _recevoir(n, "route", "on"); _etat_route(n, "on")
    _etat_route(n, "off"); _etat_route(n, "on")
    assert _publie(n, "route_speed") == ["0", "0", "0", "0", "0"]


def test_c2_batterie_active_a_la_renaissance_le_min_avec_le_fader(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [BATTERIE, dict(REBOOT, t=205)])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _fader(n, "0.6")
    _tick_a(n, 1200.0)                              # batterie 0.4 active
    assert _publie(n, "route_speed") == ["0.4"]
    _fader(n, "0.3")                                # David baisse le fader APRÈS la panne
    _tick_a(n, 1205.0)                              # kill pendant la batterie
    n.horloge.t = 1209.0
    _etat_route(n, "off", cause="boot")
    assert _publie(n, "route_speed")[1:] == ["0.3", "0.3"]   # jamais écrasé par le 0.4
    _fader(n, "0.9")
    _etat_route(n, "off")
    assert _publie(n, "route_speed")[-1] == "0.4"   # fader plus haut : la panne plafonne


def test_c3_relance_apres_kill_sous_fader_a_zero(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _fader(n, "0")
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1050.0)
    assert _publie(n, "route") == [] and _non_nulles(n) == []
    _fader(n, "0.4")                                # David remonte le fader : la relance part
    _tick_a(n, 1050.5)
    assert _publie(n, "route") == ["on"]


def test_c3_relance_apres_kill_sous_fader_mort(regisseur, monkeypatch, tmp_path):
    fader_mort = {"id": "fader_mort", "type": "speed", "t": 3, "duration_s": 30, "value": 0.0}
    n = _creer(regisseur, monkeypatch, tmp_path, [fader_mort, REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1003.0)                              # fader_mort : 0.0 publié
    _tick_a(n, 1005.0)                              # kill pendant la panne
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1032.5)
    assert _publie(n, "route") == [] and _non_nulles(n) == []
    _tick_a(n, 1033.0)                              # fin de la panne : vitesse rendue…
    _tick_a(n, 1033.5)                              # …puis la relance part
    assert _publie(n, "route") == ["on"]


def test_fin_de_seance_vide_la_relance_retenue(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT], duration_s=30)
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1030.0)                       # fin par durée à 1030
    assert ("route_reenable_cancelled", {"after_kill": ["reboot"], "by": "fin"}) in _journal(n)
    _voix(n, GO_DAVID, t=1040.0)
    _ticks(n, 1040.5, 1050.0)
    assert _publie(n, "route") == []                # le GO d'après la fin ne rallume rien


def test_route_on_de_david_sous_relance_retenue_aucun_route_reenable(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1015.0)
    _recevoir(n, "route", "on"); _etat_route(n, "on")   # David rallume à la main
    types_ = [t for t, _ in _journal(n)]
    assert "route_reenable" not in types_
    assert ("route_reenable_cancelled", {"after_kill": ["reboot"], "by": "route_on"}) in _journal(n)
    assert _publie(n, "route_speed")[-1] == "0"     # sous son STOP, toujours à 0


# --- suite de la relecture : B2 sur chaque geste, corps indisponible (28/11) ------------
# Les QUATRE autres gestes qui passent par _accept_maneuver (« aller voir » a son test plus
# haut) : (fabrique de l'intention, `name` du journal, ordre sur route_goto) GRAVÉS — Didier en
# (1, 0) cap 90°, banc en (5, 0), tour du banc = TOUR_BANC (fichier frère).
GESTES_ACCEPTES = {
    "tourner": (lambda n: {"cmd": "tourner", "angle_deg": 90}, "pivot +90°",
                {"turn_rad": 1.5707963267948966}),
    "avancer": (lambda n: {"cmd": "avancer", "metres": 1.5}, "avancer 1.5 m",
                {"forward_m": 1.5, "heading_rad": 1.5708}),   # cap porté par l'ordre (T132 C1)
    "tour_de": (lambda n: _intention(n, "tour_de", "banc", sens="droite"), "tour de banc",
                {"name": "tour de banc", "orbit_x": 5.0, "orbit_y": 0.5, "orbit_r": 2.0, "orbit_dir": -1}),
    "tourner_vers": (lambda n: _intention(n, "tourner_vers", "banc"), "banc",   # journal : l'objet
                     {"turn_rad": pytest.approx(-1.5707963267948966)}),   # angle calculé (atan2)
}


def _geste(n, cmd, t):
    n.horloge.t = t
    intent = GESTES_ACCEPTES[cmd][0](n)
    _recevoir(n, "jeu/chat_move", json.dumps(intent))
    return intent


def _relance_retenue_apres_reboot(regisseur, monkeypatch, tmp_path):
    """Le scénario de B2 jusqu'à la relance retenue : STOP de David, reboot, renaissance."""
    _tours_frere(tmp_path, TOUR_BANC)
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)
    _tick_a(n, 1005.0)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1020.0)
    assert n.reenable.pending() == ["reboot"]
    return n


@pytest.mark.parametrize("cmd", sorted(GESTES_ACCEPTES))
def test_b2_chaque_geste_accepte_annule_la_relance_retenue(regisseur, monkeypatch, tmp_path, cmd):
    """B2 n'était gravé que pour « aller voir » : restreint à lui, aucune suite ne rougissait."""
    n = _relance_retenue_apres_reboot(regisseur, monkeypatch, tmp_path)
    _odom(n, 1.0, 0.0, t=1020.2, cap_deg=90.0)
    _geste(n, cmd, t=1020.3)
    _intent, nom, ordre = GESTES_ACCEPTES[cmd]
    assert [(p["effect"], p.get("name")) for t, p in _journal(n) if t == cmd] == [("accepted", nom)]
    assert _ordres(n)[-1] == ordre
    assert ("route_reenable_cancelled", {"after_kill": ["reboot"], "by": cmd}) in _journal(n)
    assert n.reenable.pending() == []
    _ticks(n, 1020.5, 1060.0)
    assert _publie(n, "route") == []                # aucun « on » n'abandonne la manœuvre


TOUS_LES_GESTES = sorted(GESTES_ACCEPTES) + ["aller_voir"]


def _geste_ou_aller_voir(n, cmd, t):
    if cmd != "aller_voir":
        return _geste(n, cmd, t)
    n.horloge.t = t
    intent = _intention(n, "aller_voir", "banc")
    _recevoir(n, "jeu/chat_move", json.dumps(intent))
    return intent


@pytest.mark.parametrize("cmd", TOUS_LES_GESTES)
def test_geste_pendant_la_mort_de_route_driver_refuse_corps_indisponible(regisseur, monkeypatch, tmp_path, cmd):
    """Entre le kill et la renaissance, un geste partait dans le vide, journalisé « accepted », et
    annulait la relance : Didier restait planté, la bouche annonçait le geste. Désormais REFUSÉ
    « corps_indisponible » (journal, réponse au chat), sans ordre, et la relance reste armée."""
    _tours_frere(tmp_path, TOUR_BANC)
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _voix(n, STOP_DAVID, t=1002.0)
    _tick_a(n, 1005.0)                              # kill : route_driver mort
    _odom(n, 1.0, 0.0, t=1006.0, cap_deg=90.0)
    intent = _geste_ou_aller_voir(n, cmd, t=1006.1)
    assert [p for t, p in _journal(n) if t == cmd] == [{"effect": "corps_indisponible", "origine": "david"}]
    assert [json.loads(m) for m in _publie(n, "rehearsal/chat_move_reply")] == [
        {"demande": intent, "effect": "corps_indisponible", "reason": None, "name": None, "source": "director"}]
    assert _ordres(n) == ["cancel"]                 # celui du STOP, aucun ordre de geste
    assert n.reenable.pending() == ["reboot"]       # relance NON annulée
    assert "route_reenable_cancelled" not in [t for t, _ in _journal(n)]
    assert _publie(n, "route_speed") == ["0"]       # l'arrêt de David tient (rien de levé)
    # Renaissance : le même geste est de nouveau arbitré, et accepté.
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _odom(n, 1.0, 0.0, t=1010.2, cap_deg=90.0)
    _geste_ou_aller_voir(n, cmd, t=1010.3)
    assert [p["effect"] for t, p in _journal(n) if t == cmd] == ["corps_indisponible", "accepted"]


def test_corps_indisponible_sans_relance_armee_et_go_apres_renaissance(regisseur, monkeypatch, tmp_path):
    """Kill sans reprise (`reenable: false`), aucun arrêt : le geste est refusé tout de même (le
    corps est mort, quelle que soit la relance) ; la cause « boot » rend la main."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT_SANS_REPRISE])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)
    _odom(n, 1.0, 0.0, t=1006.0)
    _recevoir(n, "jeu/chat_move", json.dumps({"cmd": "avancer", "metres": 1.5, "origine": "didier"}))
    assert [p for t, p in _journal(n) if t == "avancer"] == [{"effect": "corps_indisponible", "origine": "didier"}]
    assert _ordres(n) == []
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _odom(n, 1.0, 0.0, t=1010.2)
    _recevoir(n, "jeu/chat_move", json.dumps({"cmd": "avancer", "metres": 1.5, "origine": "didier"}))
    assert _ordres(n) == [{"forward_m": 1.5, "heading_rad": 0.0}]


def test_litteral_corps_indisponible_grave():
    """Code partagé avec la bouche (move_task, geste_dabord) et l'état du corps (corps_etat)."""
    from theatre_contrats import chat_move
    assert chat_move.CHAT_MOVE_REPLY_CORPS_INDISPONIBLE == "corps_indisponible"


# --- T123 (15/12) : le « go » qui lève l'arrêt relance aussi la route ---------------------
# Défaut vu à la fumée du 15/12 : Didier arrêté par une manœuvre (« arrived »), route_driver
# tué (route pas ON : relance après kill sautée) puis rené (off/boot), STOP puis GO de David ->
# « resume » sans relance, Didier planté jusqu'à un second « go ». Et un « go » pendant la mort
# envoyait sa salve dans le vide puis l'expirait avant la renaissance. Mutations jouées le
# 15/12 : condition retirée de decide -> test_t123_cas_a_un_seul_go_relance ; `corps_mort`
# ignoré -> test_t123_cas_b_salve_attend_la_renaissance ; garde de séance retirée du nœud ->
# test_t123_apres_la_fin_de_seance_go_sans_relance, test_fin_de_seance_vide_la_relance_retenue ;
# garde `pending` retirée -> test_t123_relance_apres_kill_en_attente_pas_de_salve (et 3 autres).

def _arrive_puis_kill(regisseur, monkeypatch, tmp_path, faults=(REBOOT,), duration_s=300):
    """Séance, « aller voir banc » de David arrivé, puis kill de route_driver à 1005."""
    n = _creer(regisseur, monkeypatch, tmp_path, list(faults), duration_s=duration_s)
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _odom(n, 1.0, 0.0, t=1001.0)
    _aller_voir(n, "banc", t=1001.1)
    assert _ordres(n)[-1]["name"] == "banc"
    _etat_route(n, "goto"); _etat_route(n, "arrived")
    _tick_a(n, 1005.0)                              # kill : route pas ON, relance sautée
    assert ("route_reenable_skipped", {"after_kill": "reboot", "reason": "route était OFF"}) in _journal(n)
    return n


def test_t123_cas_a_un_seul_go_relance(regisseur, monkeypatch, tmp_path):
    n = _arrive_puis_kill(regisseur, monkeypatch, tmp_path)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")             # renaissance
    _voix(n, STOP_DAVID, t=1012.0)
    _voix(n, GO_DAVID, t=1015.0)                    # UN seul go
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume", "rejoin": True}
    assert _publie(n, "route") == ["on"]            # premier « on » de la salve, tout de suite
    _etat_route(n, "on")
    assert ("voice_relaunch_confirmed", {}) in _journal(n)


def test_t123_relance_apres_kill_en_attente_pas_de_salve(regisseur, monkeypatch, tmp_path):
    """Route ON au kill : la relance après kill, retenue par le STOP, part seule au tick
    suivant le GO (comportement d'avant, non régressé) ; le GO ne lance pas de salve."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)                              # kill, relance armée
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _voix(n, STOP_DAVID, t=1011.0)
    _ticks(n, 1011.5, 1014.0)
    assert _publie(n, "route") == []
    _voix(n, GO_DAVID, t=1015.0)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume"}
    assert _publie(n, "route") == [] and n.voice.relaunching is False
    _tick_a(n, 1015.1)
    assert _publie(n, "route") == ["on"]
    _etat_route(n, "on")
    assert ("route_reenable", {"after_kill": ["reboot"]}) in _journal(n)


def test_t123_cas_b_salve_attend_la_renaissance(regisseur, monkeypatch, tmp_path):
    n = _arrive_puis_kill(regisseur, monkeypatch, tmp_path)
    _voix(n, GO_DAVID, t=1006.0)                    # pendant la mort : rejoin sur l'état périmé
    assert _voice_moves(n)[-1]["rejoin"] is True and n.voice.relaunching is True
    _ticks(n, 1006.5, 1012.0)                       # 6 s de mort : plus que les 3 s de confirmation
    assert _publie(n, "route") == []
    assert "voice_relaunch_expired" not in [t for t, _ in _journal(n)]
    _recevoir(n, "route_state_cause", json.dumps("boot"))   # renaissance
    _tick_a(n, 1012.1)
    assert _publie(n, "route") == ["on"]


def test_t123_apres_la_fin_de_seance_go_sans_relance(regisseur, monkeypatch, tmp_path):
    """Cas A, mais le GO arrive après la fin de séance : comportement d'avant (resume seul),
    comme test_fin_de_seance_vide_la_relance_retenue ; hors séance, question ouverte (T123)."""
    n = _arrive_puis_kill(regisseur, monkeypatch, tmp_path, duration_s=30)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _voix(n, STOP_DAVID, t=1012.0)
    _ticks(n, 1012.5, 1030.0)                       # fin par durée à 1030
    assert "scenario_end" in [t for t, _ in _journal(n)]
    _voix(n, GO_DAVID, t=1040.0)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume"}
    _ticks(n, 1040.5, 1050.0)
    assert _publie(n, "route") == []


def test_t123_attente_bornee_dite_une_fois_puis_expiree(regisseur, monkeypatch, tmp_path):
    """Relecture adverse du 15/12 : GO pendant la mort, route_driver ne renaît pas avant 30 s ->
    l'attente est journalisée une fois, la salve expire, et la renaissance tardive ne relance
    rien. Mutation (borne retirée) -> rouge."""
    n = _arrive_puis_kill(regisseur, monkeypatch, tmp_path)
    _voix(n, GO_DAVID, t=1006.0)
    _ticks(n, 1006.5, 1040.0)
    types_ = [t for t, _ in _journal(n)]
    assert [p for t, p in _journal(n) if t == "voice_relaunch_waiting"] == [{"reason": "route_driver_mort"}]
    assert types_.count("voice_relaunch_expired") == 1
    assert _publie(n, "route") == []
    n.horloge.t = 1041.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1041.5, 1050.0)
    assert _publie(n, "route") == []


# --- T123 suite (16/12) : go pendant la mort de route_driver, salve jusqu'à confirmation ---
# Relevés (1) et (2) de la relecture adverse du 15/12. (1) kill `reenable: false` route ON, STOP
# et GO pendant la mort : l'état latché figé « on » faisait rendre la vitesse seule, il fallait un
# second go après la renaissance. Le nœud décide désormais sur l'état de la renaissance (off/boot,
# `perime` dans _voice_move, ReenablePolicy.voice_relaunch_refusal(corps_mort=True)), sauf si une
# relance après kill attend. (2) la salve s'arrêtait à 3 « on » en 1 s, perdus si route_driver
# s'abonne à `route` plus tard : elle renvoie toutes les 0,5 s jusqu'à confirmation ou 3 s.
# Mutations jouées le 16/12, toutes rouges :
#   - plafond de 3 envois remis -> test_director.py::test_t123_salve_renvoie_jusqu_a_l_expiration,
#     test_t123_salve_attend_la_renaissance, test_director_node.py::test_voix_go_apres_kill_…,
#     test_t123_suite_salve_six_on_puis_expiree ;
#   - `perime` forcé à faux -> test_t123_suite_stop_go_pendant_la_mort_un_seul_go,
#     test_t123_suite_go_sans_arret_pendant_la_mort_relance ;
#   - garde `pending` retirée de `perime` -> test_t123_suite_relance_apres_kill_armee_pas_de_salve[sans_stop] ;
#   - branche `corps_mort` de voice_relaunch_refusal qui rend toujours None ->
#     test_director.py::test_t123_refus_corps_mort_seulement_contre_un_off_de_david,
#     test_t123_suite_off_de_david_pendant_la_mort_aucun_on.

def _route_on_kill_sans_reprise(regisseur, monkeypatch, tmp_path, duration_s=300):
    """Séance route ON, fader de David à 0,3 (≠ 0,5 du launch), kill sans reprise à 1005."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT_SANS_REPRISE], duration_s=duration_s)
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _fader(n, "0.3")
    _tick_a(n, 1005.0)
    assert "fault_start" in [t for t, _ in _journal(n)] and n.reenable.pending() == []
    return n


def test_t123_suite_stop_go_pendant_la_mort_un_seul_go(regisseur, monkeypatch, tmp_path):
    n = _route_on_kill_sans_reprise(regisseur, monkeypatch, tmp_path)
    _voix(n, STOP_DAVID, t=1006.0)
    _voix(n, GO_DAVID, t=1008.0)                    # UN seul go, pendant la mort
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume", "rejoin": True}
    _ticks(n, 1008.5, 1012.0)
    assert _publie(n, "route") == []                # aucun « on » dans le vide
    assert _publie(n, "route_speed") == ["0", "0.3"]
    n.horloge.t = 1012.2
    _recevoir(n, "route_state_cause", json.dumps("boot"))   # renaissance : la vitesse d'abord…
    assert _publie(n, "route_speed") == ["0", "0.3", "0.3"] and _publie(n, "route") == []
    assert ("route_speed_retablie", {"quand": "boot", "speed": 0.3}) in _journal(n)
    _tick_a(n, 1012.3)                              # …puis le « on », au tick
    assert _publie(n, "route") == ["on"]
    _etat_route(n, "on")
    assert ("voice_relaunch_confirmed", {}) in _journal(n)


def test_t123_suite_go_sans_arret_pendant_la_mort_relance(regisseur, monkeypatch, tmp_path):
    n = _route_on_kill_sans_reprise(regisseur, monkeypatch, tmp_path)
    _voix(n, GO_DAVID, t=1008.0)                    # avant : ignored / deja_en_marche
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "relaunch"}
    _ticks(n, 1008.5, 1012.0)
    assert _publie(n, "route") == []
    n.horloge.t = 1012.2
    _etat_route(n, "off", cause="boot")
    _tick_a(n, 1012.3)
    assert _publie(n, "route") == ["on"]


def test_t123_suite_off_de_david_pendant_la_mort_aucun_on(regisseur, monkeypatch, tmp_path):
    n = _route_on_kill_sans_reprise(regisseur, monkeypatch, tmp_path)
    _voix(n, STOP_DAVID, t=1006.0)
    _recevoir(n, "route", "off")                    # David coupe la route pendant la mort
    _voix(n, GO_DAVID, t=1008.0)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume"}
    n.horloge.t = 1012.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1012.5, 1050.0)
    assert _publie(n, "route") == []


@pytest.mark.parametrize("avec_stop", [True, False], ids=["stop", "sans_stop"])
def test_t123_suite_relance_apres_kill_armee_pas_de_salve(regisseur, monkeypatch, tmp_path, avec_stop):
    """REBOOT (reprise armée) : le go pendant la mort ne lance pas de salve, la relance après
    kill part seule après la renaissance (chemin d'avant, inchangé)."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)                              # kill, relance armée
    assert n.reenable.pending() == ["reboot"]
    if avec_stop:
        _voix(n, STOP_DAVID, t=1006.0)
    _voix(n, GO_DAVID, t=1008.0)
    assert _voice_moves(n)[-1] == ({"cmd": "go", "origine": "david", "effect": "resume"} if avec_stop else
                                   {"cmd": "go", "origine": "david", "effect": "ignored",
                                    "reason": "deja_en_marche"})
    assert n.voice.relaunching is False
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1011.0)
    assert _publie(n, "route") == ["on"]            # relance après kill (not_before = 1011)
    _etat_route(n, "on")
    assert ("route_reenable", {"after_kill": ["reboot"]}) in _journal(n)


def test_t123_suite_apres_la_fin_de_seance_resume_seul(regisseur, monkeypatch, tmp_path):
    n = _route_on_kill_sans_reprise(regisseur, monkeypatch, tmp_path, duration_s=30)
    _voix(n, STOP_DAVID, t=1006.0)
    _ticks(n, 1006.5, 1030.0)                       # fin par durée à 1030, route_driver toujours mort
    assert "scenario_end" in [t for t, _ in _journal(n)]
    _voix(n, GO_DAVID, t=1040.0)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume"}
    n.horloge.t = 1041.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1041.5, 1050.0)
    assert _publie(n, "route") == []


def _go_sur_off_boot(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _etat_route(n, "off", cause="boot")
    _cmd(n, "start")
    _voix(n, GO_DAVID, t=1001.0)
    assert _voice_moves(n) == [{"cmd": "go", "origine": "david", "effect": "relaunch"}]
    return n


def test_t123_suite_salve_six_on_puis_expiree(regisseur, monkeypatch, tmp_path):
    n = _go_sur_off_boot(regisseur, monkeypatch, tmp_path)
    _ticks(n, 1001.5, 1003.5)
    assert _publie(n, "route") == ["on"] * 6        # 1001,0 … 1003,5, aucun état « on » reçu
    assert "voice_relaunch_expired" not in [t for t, _ in _journal(n)]
    _ticks(n, 1004.0, 1006.0)
    assert _publie(n, "route") == ["on"] * 6
    assert [t for t, _ in _journal(n)].count("voice_relaunch_expired") == 1


def test_t123_suite_stop_coupe_la_salve(regisseur, monkeypatch, tmp_path):
    n = _go_sur_off_boot(regisseur, monkeypatch, tmp_path)
    _tick_a(n, 1001.5)
    _voix(n, STOP_DAVID, t=1002.2)                  # 1,2 s après le go
    assert ("voice_relaunch_cancelled", {"by": "stop"}) in _journal(n)
    _ticks(n, 1002.5, 1006.0)
    assert _publie(n, "route") == ["on", "on"]
    assert "voice_relaunch_expired" not in [t for t, _ in _journal(n)]


# --- T123, relecture adverse du 16/12 : vitesse tenue avant chaque « on », séance seulement ---
# A1 : la salve insiste jusqu'à ce qu'un « on » passe, mais la vitesse tenue ne partait qu'à la
# cause « boot » et à chaque état : route_driver pas encore apparié sur `route_speed` s'allumait à
# la vitesse de son launch. Tant que la renaissance n'est pas confirmée, chaque « on » du régisseur
# (salve vocale, relance après kill) est précédé de la vitesse tenue (_retablir_vitesse("avant_on")).
# R1 : `perime` ne vaut qu'en séance (hors séance : gardé tel quel, décision de David du 15/12).
# Mutations jouées le 16/12, toutes rouges :
#   - appel « avant_on » retiré de la salve vocale -> test_t123_rel_salve_vitesse_avant_chaque_on ;
#   - appel « avant_on » retiré de la relance après kill -> test_t123_rel_relance_apres_kill_vitesse_avant_chaque_on ;
#   - `_en_seance()` retiré de `perime` -> test_t123_rel_hors_seance_go_pendant_la_mort_comme_avant ;
#   - `_relaunch_last = None` retiré de la branche `corps_mort` de relaunch_due ->
#     test_director.py::test_t123_renaissance_juste_apres_un_envoi_renvoie_tout_de_suite.

def _route_et_vitesse(n, depuis):
    """Publications sur `route` et `route_speed`, dans l'ordre, à partir de l'indice `depuis`."""
    return [(t, m.msg) for t, m in n.publies[depuis:] if t in ("route", "route_speed")]


def test_t123_rel_salve_vitesse_avant_chaque_on(regisseur, monkeypatch, tmp_path):
    n = _route_on_kill_sans_reprise(regisseur, monkeypatch, tmp_path)   # fader 0,3
    _voix(n, GO_DAVID, t=1008.0)
    assert _voice_moves(n)[-1]["effect"] == "relaunch"
    _ticks(n, 1008.5, 1012.0)
    depuis = len(n.publies)
    n.horloge.t = 1012.2
    _recevoir(n, "route_state_cause", json.dumps("boot"))   # renaissance, aucun état encore
    for t in (1012.5, 1013.0, 1013.5):
        _tick_a(n, t)
    _etat_route(n, "on")                                     # confirmée : plus rien après
    _ticks(n, 1014.0, 1016.0)
    assert _route_et_vitesse(n, depuis) == [
        ("route_speed", "0.3"),                              # cause « boot »
        ("route_speed", "0.3"), ("route", "on"),
        ("route_speed", "0.3"), ("route", "on"),
        ("route_speed", "0.3"), ("route", "on"),
        ("route_speed", "0.3")]                              # état « on »
    assert [p for t, p in _journal(n) if t == "route_speed_retablie"].count(
        {"quand": "avant_on", "speed": 0.3}) == 3


def test_t123_rel_relance_apres_kill_vitesse_avant_chaque_on(regisseur, monkeypatch, tmp_path):
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _fader(n, "0.3")
    _tick_a(n, 1005.0)                              # kill, relance armée (not_before 1011)
    depuis = len(n.publies)
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1012.0)
    _etat_route(n, "on")
    assert _route_et_vitesse(n, depuis) == [
        ("route_speed", "0.3"), ("route_speed", "0.3"),     # cause « boot », état « off »
        ("route_speed", "0.3"), ("route", "on"),            # 1011
        ("route_speed", "0.3"), ("route", "on"),            # 1012 (retry_s)
        ("route_speed", "0.3")]                             # état « on »
    assert ("route_reenable", {"after_kill": ["reboot"]}) in _journal(n)


@pytest.mark.parametrize("reprise", [False, True], ids=["salve", "relance_apres_kill"])
def test_t123_rel_vitesse_du_launch_rien_de_plus(regisseur, monkeypatch, tmp_path, reprise):
    """Fader à la vitesse du launch (0,5) : rien de plus sur `route_speed` qu'avant."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT if reprise else REBOOT_SANS_REPRISE])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)
    if not reprise:
        _voix(n, GO_DAVID, t=1008.0)
    _ticks(n, 1008.5, 1009.5)                       # le tick tourne pendant la mort
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1010.5, 1012.0)
    assert _publie(n, "route") == (["on", "on"] if reprise else ["on"] * 4)
    assert _publie(n, "route_speed") == []
    assert "route_speed_retablie" not in [t for t, _ in _journal(n)]


def test_t123_rel_hors_seance_go_pendant_la_mort_comme_avant(regisseur, monkeypatch, tmp_path):
    """Kill sans reprise route ON, fin de séance (STOP de la page), GO pendant la mort : l'état figé
    « on » décide, comme avant le 16/12 -> `deja_en_marche`, aucun « on » après la renaissance."""
    n = _route_on_kill_sans_reprise(regisseur, monkeypatch, tmp_path)
    _cmd(n, "stop")
    assert "scenario_end" in [t for t, _ in _journal(n)]
    _voix(n, GO_DAVID, t=1008.0)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "ignored",
                                   "reason": "deja_en_marche"}
    n.horloge.t = 1012.0
    _etat_route(n, "off", cause="boot")
    _ticks(n, 1012.5, 1030.0)
    assert _publie(n, "route") == []


# --- T123 (3), 17/12 : le « go » qui rend la vitesse ET relance publie la vitesse AVANT le « on » ---
# Défaut : _voice_move envoyait le premier « on » de la salve (rejoin) puis la vitesse rendue ; la route
# repartait un instant sous le 0 de l'arrêt vocal, et si la vitesse ne partait pas, la route était
# déjà « on » sans elle. Cas sans kill (rejoin du lot M1) : pas de renaissance, donc pas de vitesse
# « avant_on » qui masquerait l'ordre. Mutations jouées le 17/12 (ancien ordre remis) : les deux rouges.
# Relecture adverse du 17/12 : un go dont la vitesse ne part pas est ANNULÉ (VoiceMove.annuler_levee) ;
# mutation jouée (appel retiré) : les deux derniers tests rouges.

def _arrive_stop(regisseur, monkeypatch, tmp_path):
    """Séance route ON, fader de David à 0,3, « aller voir banc » arrivé, puis STOP de David."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _seance_route_on(n)
    _fader(n, "0.3")
    _odom(n, 1.0, 0.0, t=1001.0)
    _aller_voir(n, "banc", t=1001.1)
    _etat_route(n, "goto"); _etat_route(n, "arrived")
    _voix(n, STOP_DAVID, t=1012.0)
    return n


def test_t123_3_go_rejoin_vitesse_avant_le_on(regisseur, monkeypatch, tmp_path):
    n = _arrive_stop(regisseur, monkeypatch, tmp_path)
    depuis = len(n.publies)
    _voix(n, GO_DAVID, t=1015.0)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume", "rejoin": True}
    assert _route_et_vitesse(n, depuis) == [("route_speed", "0.3"), ("route", "on")]


def test_t123_3_vitesse_pas_partie_aucun_on(regisseur, monkeypatch, tmp_path):
    n = _arrive_stop(regisseur, monkeypatch, tmp_path)
    depuis = len(n.publies)
    n.pub_speed = _PublieurCasse()
    _voix(n, GO_DAVID, t=1015.0)                    # la vitesse lève : le callback journalise
    assert any(niveau == "error" and "chat_move" in texte for niveau, texte in n.journal.lignes)
    # Relecture adverse du 17/12 : sans annulation du go, le tick reprenait la salve (six « on »
    # sans vitesse, arrêt vocal effacé). Le go est annulé entier : l'état d'avant ce go revient.
    _ticks(n, 1015.1, 1019.0)
    assert _route_et_vitesse(n, depuis) == []
    assert _publie(n, "route") == []
    assert n.voice.hold_before == 0.3
    assert n.voice.hold_origine == "david"
    assert n.voice.relaunching is False
    assert ("voice_move_echec", {"cmd": "go", "origine": "david", "raison": "vitesse_non_publiee"}) \
        in _journal(n)


def test_t123_3_go_suivant_refait_vitesse_puis_on(regisseur, monkeypatch, tmp_path):
    n = _arrive_stop(regisseur, monkeypatch, tmp_path)
    pub_speed = n.pub_speed
    n.pub_speed = _PublieurCasse()
    _voix(n, GO_DAVID, t=1015.0)                    # vitesse non publiée : go annulé
    _ticks(n, 1015.1, 1019.0)
    n.pub_speed = pub_speed                         # DDS réparé
    depuis = len(n.publies)
    _voix(n, GO_DAVID, t=1020.0)                    # hors anti-rebond (2 s)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "david", "effect": "resume", "rejoin": True}
    assert _route_et_vitesse(n, depuis) == [("route_speed", "0.3"), ("route", "on")]
