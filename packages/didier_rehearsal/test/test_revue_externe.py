"""Revue externe de la répétition (31/12) [sécurité] : un test par constat reproduit, sous les bancs existants (rclpy
simulé). Le constat 1 en boucle fermée : didier_jeu/test/test_boucle_muets.py (curseur redit sous un « stop »).

Mutations (doivent rougir) :
  - 1 : 0 du régisseur pris pour le curseur, ou non signé ; arrêt lu volatile ; noté dit avant d'être parti ->
    test_1_* ; le pilote oublie l'arrêt tenu -> test_1_* ; arrêt redit à la naissance du régisseur -> test_1_un_regisseur_neuf… ;
    levée jamais dite -> test_1_le_regisseur_dit_l_arret…
  - 2 : validation retirée (quaternion ou position) -> test_2_* ; la manœuvre garde sa pose -> test_2_…[manoeuvre]
  - 3 : paramètre `enabled` rétabli (nœud ou launch) -> test_3_*
  - 4 : cause sans effet sur la relance, ou sur la salve -> test_4_cause_… ; garde retirée de _envoyer_on, ou `off` connu
    par sa cause oublié -> test_4_tuee_juste_apres… ; jamais levé par « on » ou « goto », ou première cause prise pour
    neuve -> test_4_une_route_rallumee…
  - 5 : validation retirée -> test_5
  - 7 : arrêt levé avant l'ordre, ou gardé levé si la vitesse ne part pas -> test_7_*
  - 8 : min retiré du contexte, ou du début de panne -> test_8_*
  - 9 : reprise retirée (gardien, ou pause partielle) -> test_9_*
  - 10 : fin après les démarrages, périmée jouée, durée entière -> test_10_*
  - 11 : contrôle du type de until_ms, de sa finitude, ou de params retiré -> test_11
"""
import json
import math
import pathlib
import signal
import types

import pytest
import rclpy_factice
import test_route_driver_goto as rd
from test_director_node import (_PublieurCasse, _cmd, _creer, _echos, _etat_route, _fader, _journal, _publie, _recevoir,
                                _tick_a, _types, _voix, regisseur)  # noqa: F401 (fixture)
from test_director_node_goto import _aller_voir
from test_director_node_goto import _odom as _odom_regie
from test_relance_sous_arret import GO_DAVID, REBOOT, STOP_DAVID, _relance_prete, _seance_route_on
from test_route_driver_goto import pilote  # noqa: F401 (fixture)

from didier_rehearsal.director import Director
from didier_rehearsal.process_faults import pause_bounded
from didier_rehearsal.route import RouteConfig, RouteError, RouteFollower, load_route
from didier_rehearsal.scenario import load_scenario

NAN, INF = math.nan, math.inf


# --- 1. arrêt tenu chez le pilote -------------------------------------------------------------

def _roule(n, scene="route"):
    rd._recevoir(n, "route", "on")
    if scene == "manoeuvre":
        rd._recevoir(n, "route_goto", rd.ORDRE)
    for i in range(1, 8):
        rd._odom(n, 5.0, 0.0, 0.0, 100 * i)
        rd._tick(n, 100 * i)
    assert rd._twists(n)[-1] != (0.0, 0.0)


@pytest.mark.parametrize("scene", ["route", "manoeuvre"])
def test_1_sous_l_arret_le_curseur_redit_ne_fait_pas_rouler(pilote, scene):  # noqa: F811
    n = pilote
    _roule(n, scene)
    rd._recevoir(n, "route_speed", "0")
    rd._recevoir(n, "route_arret", "true")
    rd._recevoir(n, "route_speed", "1.0")          # le boîtier redit sa position ; le régisseur n'a encore rien corrigé
    n.publies.clear()
    for ms in range(800, 1300, 100):
        rd._odom(n, 5.0, 0.0, 0.0, ms)
        rd._tick(n, ms)
    assert rd._twists(n) == [(0.0, 0.0)] * 5       # zéro PUBLIÉ : le créneau du mux reste tenu
    rd._recevoir(n, "route_arret", "false")        # curseur vraiment bougé, ou go : il vaut dès la levée
    rd._tick(n, 1310)
    assert rd._twists(n)[-1] != (0.0, 0.0)


def test_1_la_vitesse_dite_est_celle_appliquee(pilote):  # noqa: F811
    for topic, texte in (("route_arret", "true"), ("route_speed", "0.3"), ("route_arret", "false")):
        rd._recevoir(pilote, topic, texte)
    assert [json.loads(p) for t, p in pilote.publies if t == "route_speed_state"] == [
        {"vitesse": 1.0, "derniere": 1.0, "arret": False}, {"vitesse": 0.0, "derniere": 1.0, "arret": True},
        {"vitesse": 0.0, "derniere": 0.3, "arret": True}, {"vitesse": 0.3, "derniere": 0.3, "arret": False}]


@pytest.mark.parametrize("texte, anim, derniere", [("0", True, 1.0), ("0", False, 0.0), ("0.2", True, 0.2), ("nan", False, 1.0)])
def test_1_le_zero_du_regisseur_n_est_pas_une_position_du_curseur(pilote, texte, anim, derniere):  # noqa: F811
    rd._recevoir(pilote, "route_arret", "true")
    pilote.abonnements["route_speed"].rappel(rclpy_factice.StringTime(msg=texte, anim=anim))
    assert json.loads([p for t, p in pilote.publies if t == "route_speed_state"][-1])["derniere"] == derniere


def test_1_le_regisseur_signe_ses_vitesses(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _voix(n, STOP_DAVID)
    assert [(m.msg, m.anim) for m in n.publishers["route_speed"].messages] == [("0", True)]


def test_1_l_arret_est_lu_latche_par_le_pilote(pilote):  # noqa: F811
    """Un pilote relancé sous un « stop » doit le retrouver."""
    profil = pilote.abonnements["route_arret"].qos
    assert (profil.depth, profil.durability, profil.reliability) == (1, "TRANSIENT_LOCAL", "RELIABLE")


def test_1_un_arret_pas_parti_est_redit(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    with monkeypatch.context() as m:
        m.setattr(n, "pub_arret", _PublieurCasse())
        _voix(n, STOP_DAVID)
    assert _publie(n, "route_arret") == []
    n._publish_state()
    assert _publie(n, "route_arret") == ["true"]


def test_1_un_arret_illisible_arrete(pilote):  # noqa: F811
    _roule(pilote)
    rd._recevoir(pilote, "route_arret", "???")
    rd._tick(pilote, 710)
    assert rd._twists(pilote)[-1] == (0.0, 0.0)


@pytest.mark.parametrize("levee", ["go", "curseur"])
def test_1_le_regisseur_dit_l_arret_et_sa_levee(regisseur, monkeypatch, tmp_path, levee):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    assert (n.publishers["route_arret"].qos.depth, n.publishers["route_arret"].qos.durability) == (1, "TRANSIENT_LOCAL")
    _fader(n, "0.5")
    _voix(n, STOP_DAVID)
    _echos(n)
    _fader(n, "0.5")
    assert _publie(n, "route_arret") == ["true"]
    n.horloge.t = 1005.0
    _voix(n, GO_DAVID) if levee == "go" else _fader(n, "0.8")
    assert _publie(n, "route_arret") == ["true", "false"]


def test_1_un_regisseur_neuf_ne_leve_pas_l_arret_d_avant(regisseur, monkeypatch, tmp_path):  # noqa: F811
    """Le boîtier a déjà redit sa position avant qu'il lise la vitesse du pilote : 0, donc un « stop » tenait."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _fader(n, "0.5")
    assert _publie(n, "route_arret") == []
    _recevoir(n, "route_speed_state", '{"vitesse": 0.0, "derniere": 0.5}')
    assert (n.voice.hold_before, n.voice.hold_origine) == (0.5, "david") and _publie(n, "route_arret") == ["true"]
    n.horloge.t = 1005.0
    _voix(n, GO_DAVID)
    _recevoir(n, "route_speed_state", '{"vitesse": 0.0, "derniere": 0.5}')     # une suivante n'est plus une naissance
    assert n.voice.hold_before is None


# --- 2. odométrie illisible -------------------------------------------------------------------

@pytest.mark.parametrize("scene", ["route", "manoeuvre"])
@pytest.mark.parametrize("x, y, q", [
    (NAN, 0.0, (0, 0, 0, 1)), (5.0, INF, (0, 0, 0, 1)), (5.0, 0.0, (0, 0, NAN, 1)),
    (5.0, 0.0, (0, 0, 0, 0)), (5.0, 0.0, (0, 0, 0.5, 0.5))], ids=["x_nan", "y_inf", "q_nan", "q_nul", "q_non_unitaire"])
def test_2_odometrie_illisible_zero(pilote, scene, x, y, q):  # noqa: F811
    n = pilote
    _roule(n, scene)
    n.publies.clear()
    pose = types.SimpleNamespace(position=types.SimpleNamespace(x=x, y=y, z=0.0),
                                 orientation=types.SimpleNamespace(**dict(zip("xyzw", map(float, q)))))
    for ms in range(800, 1100, 100):
        n.horloge["ms"] = ms
        n.abonnements["ground_truth/odom"].rappel(types.SimpleNamespace(pose=types.SimpleNamespace(pose=pose)))
        rd._tick(n, ms)
    assert rd._twists(n) == [(0.0, 0.0)] and n._last_pose is None      # un zéro franc, puis silence
    rd._odom(n, 5.0, 0.0, 0.0, 1100)
    rd._tick(n, 1100)
    assert rd._twists(n)[-1] != (0.0, 0.0)


# --- 3. relancé, il est éteint ----------------------------------------------------------------

def test_3_le_pilote_nait_toujours_eteint(pilote):  # noqa: F811
    pilote.banc.parametres["enabled"] = True
    neuf = type(pilote)()
    assert neuf.follower.enabled is False and neuf._state() == "off"


def test_3_le_launch_ne_sait_plus_l_allumer():
    launch = pathlib.Path(__file__).resolve().parents[1] / "launch" / "rehearsal.launch.py"
    assert '"enabled"' not in launch.read_text(encoding="utf-8")


# --- 4. la cause « cmd » vaut l'`off` de David ------------------------------------------------

def test_4_cause_cmd_annule_la_relance_apres_kill(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)
    assert n.reenable.pending() == ["reboot"]
    _recevoir(n, "route_state_cause", '"cmd"')     # son `off` n'est pas encore lu sur `route`
    assert n.reenable.pending() == []
    for t in range(1010, 1050):
        _tick_a(n, float(t))
    assert _publie(n, "route") == []


def test_4_cause_cmd_annule_la_salve(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _seance_route_on(n)
    _etat_route(n, "off", cause="boot")
    _voix(n, GO_DAVID)
    assert _publie(n, "route") == ["on"]
    _recevoir(n, "route_state_cause", '"cmd"')
    for t in range(1001, 1010):
        _tick_a(n, float(t))
    assert _publie(n, "route") == ["on"]
    assert ("voice_relaunch_cancelled", {"by": "route_off"}) in _journal(n)


def test_4_tuee_juste_apres_l_off_elle_n_est_pas_relancee(regisseur, monkeypatch, tmp_path):  # noqa: F811
    """La cause est lue, ni l'ordre ni l'état : le régisseur croit la route allumée et arme une relance au kill."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _recevoir(n, "route_state_cause", '"cmd"')
    _tick_a(n, 1005.0)
    _etat_route(n, "off", cause="boot")
    for t in range(1010, 1050):
        _tick_a(n, float(t))
    assert _publie(n, "route") == []


@pytest.mark.parametrize("etats", [["on"], ["on", "goto", "on"]], ids=str)
@pytest.mark.parametrize("premiere", [False, True], ids=["cause_neuve", "cause_latchee"])
def test_4_une_route_rallumee_est_relancee(regisseur, monkeypatch, tmp_path, etats, premiere):  # noqa: F811
    """Un vieil `off`, suivi d'un « on » de David : la relance après kill doit partir."""
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    if premiere:                                   # régisseur né après : l'état latché d'abord, la cause ensuite
        for etat in etats:
            _recevoir(n, "route_state", etat)
        _recevoir(n, "route_state_cause", '"cmd"')
    else:
        _etat_route(n, "off", cause="boot")
        _recevoir(n, "route_state_cause", '"cmd"')
        for etat in etats:
            _recevoir(n, "route_state", etat)
    _cmd(n, "start")
    _tick_a(n, 1005.0)
    _etat_route(n, "off", cause="boot")
    _tick_a(n, 1012.0)
    assert _publie(n, "route") == ["on"]


@pytest.mark.parametrize("cause_emise, coupee", [(1.0, False), (3.0, True)], ids=["avant_le_on", "apres_le_on"])
def test_4_cause_lue_apres_l_etat_on(regisseur, monkeypatch, tmp_path, cause_emise, coupee):  # noqa: F811
    """Deux topics sans ordre garanti : l'heure d'émission du pilote dit lequel vient après."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _etat_route(n, "off", cause="boot")
    for topic, texte, emis in (("route_state", "on", 2.0), ("route_state_cause", '"cmd"', cause_emise)):
        n.abonnements[topic].rappel(rclpy_factice.StringTime(msg=texte), {"source_timestamp": int((1.7e9 + emis) * 1e9)})
    assert n.reenable.off_by_cmd is coupee


# --- 5. réglages refusés à la construction ----------------------------------------------------

@pytest.mark.parametrize("nom", ["max_lin", "max_ang", "ang_gain", "arrive_radius_m", "heading_slow_rad", "lin_slew",
                                 "ang_slew", "odom_timeout_ms"])
@pytest.mark.parametrize("valeur", [-10.0, NAN, INF])
def test_5_reglage_invalide_refuse(nom, valeur):
    with pytest.raises(RouteError, match=nom):
        RouteFollower(load_route(rd.ROUTE), RouteConfig(**{nom: valeur}))


# --- 7. manœuvre acceptée : l'ordre d'abord ----------------------------------------------------

def _sous_arret(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _fader(n, "0.5")
    _etat_route(n, "on", cause="boot")
    _voix(n, STOP_DAVID)
    _echos(n)
    _odom_regie(n, 0.0, 0.0)
    return n


def test_7_l_ordre_puis_la_vitesse_puis_la_levee(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _sous_arret(regisseur, monkeypatch, tmp_path)
    ordre = []
    for topic in ("route_goto", "route_speed", "route_arret"):
        pub = n.publishers[topic]
        monkeypatch.setattr(pub, "publish", lambda m, topic=topic: ordre.append((topic, m.msg)))
    _aller_voir(n, "banc")
    assert [t for t, _ in ordre] == ["route_goto", "route_speed", "route_arret"]
    assert ordre[1:] == [("route_speed", "0.5"), ("route_arret", "false")]


@pytest.mark.parametrize("casse", ["pub_goto", "pub_speed"])
def test_7_echec_l_arret_reste(regisseur, monkeypatch, tmp_path, casse):  # noqa: F811
    n = _sous_arret(regisseur, monkeypatch, tmp_path)
    avant = _publie(n, "route_speed")
    monkeypatch.setattr(n, casse, _PublieurCasse())
    _aller_voir(n, "banc")
    assert (n.voice.hold_before, n.voice.hold_origine) == (0.5, "david")
    assert _publie(n, "route_speed") == avant and _publie(n, "route_arret") == ["true"]
    assert "voice_hold_released" not in _types(n)


def test_7_lus_au_meme_tour_l_ordre_passe_avant_la_levee(pilote):  # noqa: F811
    """rclpy sert les abonnements prêts dans leur ordre de création."""
    topics = list(pilote.abonnements)
    assert topics.index("route_goto") < topics.index("route_arret")


# --- 8. panne de vitesse : jamais plus que le fader ---------------------------------------------

LENTE = {"id": "lente", "type": "speed", "value": 0.4, "t": 5, "duration_s": 100}


def test_8_stop_puis_go_sous_panne_rend_le_fader(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [LENTE])
    _fader(n, "0.5")
    _etat_route(n, "on", cause="boot")
    _cmd(n, "start")
    _tick_a(n, 1005.0)
    _echos(n)
    _fader(n, "0.1")
    _voix(n, STOP_DAVID)
    n.horloge.t = 1010.0
    _voix(n, GO_DAVID)
    assert _publie(n, "route_speed") == ["0.4", "0", "0.1"]


def test_8_la_panne_ne_commence_pas_au_dessus_du_fader(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [LENTE])
    _fader(n, "0.1")
    _cmd(n, "start")
    _tick_a(n, 1005.0)
    assert _publie(n, "route_speed") == ["0.1"]


# --- 9. pause sans gardien ---------------------------------------------------------------------

def _signaux(refus=None):
    recus = []

    def kill(pid, sig):
        if (pid, sig) == refus:
            raise PermissionError(pid)
        recus.append((pid, sig))
    return recus, kill


def test_9_gardien_impossible_les_processus_reprennent():
    recus, kill = _signaux(refus=(12, signal.SIGCONT))     # une reprise refusée n'empêche pas la suivante
    appels = []

    def spawn(_cmd):
        raise BlockingIOError("fork")

    def pgrep(args):
        appels.append(args)
        return "12\n34\n"
    with pytest.raises(BlockingIOError):
        pause_bounded("face_sim", 3.0, spawn=spawn, kill=kill, pgrep=pgrep)
    assert recus == [(12, signal.SIGSTOP), (34, signal.SIGSTOP), (34, signal.SIGCONT)]
    assert len(appels) == 1                                # aucun processus de plus pour reprendre


def test_9_pause_refusee_en_route_le_premier_reprend():
    recus, kill = _signaux(refus=(34, signal.SIGSTOP))
    with pytest.raises(PermissionError):
        pause_bounded("face_sim", 3.0, spawn=lambda _c: None, kill=kill, pgrep=lambda _a: "12\n34\n")
    assert recus == [(12, signal.SIGSTOP), (12, signal.SIGCONT)]


# --- 10. tick en retard --------------------------------------------------------------------------

def _joue(*pannes, t, fin=300):
    d = Director(load_scenario({"name": "essai", "duration_s": fin, "faults": list(pannes)}))
    d.start(1000.0)
    return d, [(a.kind, a.fault and a.fault.id, a.fault and a.fault.duration_s) for a in d.tick(1000.0 + t)]


PAUSE = {"id": "p", "type": "pause", "process": "face_sim", "t": 5, "duration_s": 2}
KILL = {"id": "k", "type": "kill", "process": "route_driver", "t": 5}


def test_10_apres_la_fin_rien_ne_part():
    d, actions = _joue(KILL, PAUSE, t=20, fin=10)
    assert [a[0] for a in actions] == ["end"] and d.status() == {"k": "skipped", "p": "skipped"}


@pytest.mark.parametrize("t, attendu", [
    (15.0, [("skip", "p", 2.0)]), (7.0, [("skip", "p", 2.0)]),
    (6.5, [("start", "p", 0.5)]), (5.0, [("start", "p", 2.0)])])
def test_10_perimee_sautee_en_retard_duree_restante(t, attendu):
    d, actions = _joue(PAUSE, t=t)
    assert actions == attendu
    assert [a.kind for a in d.tick(1007.0)] == (["stop"] if attendu[0][0] == "start" else [])


@pytest.mark.parametrize("t, attendu", [
    (9.9, [("start", "k", 0.0), ("stop", "k", 0.0)]), (10.0, [("skip", "k", 0.0)]), (200.0, [("skip", "k", 0.0)])])
def test_10_une_ponctuelle_en_retard_part_dans_les_5_s(t, attendu):
    assert _joue(KILL, t=t)[1] == attendu


# --- 11. relais : commande mal typée --------------------------------------------------------------

@pytest.mark.parametrize("champs", [
    '"until_ms": {}', '"until_ms": 1e999', '"until_ms": NaN', '"until_ms": "5"', '"until_ms": true',
    '"params": [["p", 0.5]]', '"params": [1]', '"params": "p"', '"params": {"p": {}}'])
def test_11_commande_mal_typee_refusee_sans_tuer_le_relais(monkeypatch, champs):
    banc = rclpy_factice.installer(monkeypatch)
    module = banc.importer("didier_rehearsal.fault_relay_node")
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    banc.parametres["relay"] = "cmd_vel_follow"
    n = module.FaultRelayNode()
    n.abonnements["rehearsal/relay_cmd"].rappel(rclpy_factice.StringTime(
        msg='{"relay": "cmd_vel_follow", "op": "drop", %s}' % champs))
    assert n.relay.op == "pass"
    assert [niveau for niveau, _ in n.journal.lignes].count("warning") == 1


def test_t233_route_coupee_pendant_le_retard_publie_un_zero(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    module = banc.importer("didier_rehearsal.fault_relay_node")
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    monkeypatch.setattr(module, "_now_ms", lambda: 0)
    banc.parametres["relay"] = "cmd_vel_follow"
    n = module.FaultRelayNode()
    n.relay.heartbeat(0)
    n.relay.set_op("delay", {"delay_ms": 1500}, 0, 5000)
    ordre = rclpy_factice.Twist()
    ordre.linear.x = 0.3
    n.abonnements["cmd_vel_follow_raw"].rappel(ordre)
    n.abonnements["route_state"].rappel(rclpy_factice.StringTime(msg="goto"))
    assert n.publies == []
    n.abonnements["route_state"].rappel(rclpy_factice.StringTime(msg="off"))
    assert [(t, m.linear.x) for t, m in n.publies] == [("cmd_vel_follow", 0.0)]
