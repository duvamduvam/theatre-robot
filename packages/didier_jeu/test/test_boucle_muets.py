"""Un nœud de la chaîne du « stop » meurt pendant que Didier roule (T274, T279, 30/12) : le STOP de David arrête quand
même, et rien ne repart sans lui. Sélecteur, régisseur et pilote de route réels, en boucle fermée.

Mutations (doivent rougir) :
  - pilote qui n'écoute pas le battement -> test_regisseur_mort_il_s_arrete…
  - le régisseur ne lit plus jeu/console -> test_selecteur_mort_le_stop_rouge_arrete
  - « muet » lu par personne -> test_fige_rien_ne_repart_sans_david, test_mort_… ; pas par le sélecteur ->
    test_aucun_bug_joue_apres_la_coupure ; pas par le régisseur -> test_selecteur_mort_aussi_…
  - « muet » relu à sa naissance par le sélecteur -> test_selecteur_relance_apres_le_go_il_roule_encore
  - relance réservée à la séance -> test_hors_seance_un_seul_go
  - T280 : vitesse du pilote non lue à la naissance -> test_regisseur_relance_rend_la_vitesse_du_curseur ; lue, mais
    pas son arrêt -> test_stop_puis_regisseur_relance_il_attend_le_go ; relue ensuite -> …_n_est_lue_qu_a_la_naissance
  - le pilote oublie l'arrêt tenu -> test_curseur_redit_sous_un_stop_pas_un_tour_de_roue
  - un « stop » déjà relayé est réobéi en direct -> test_stop_direct_relu_apres_le_go
"""
import json
import types

import pytest
import test_boucle_route
from conftest import SEQUENCES
from didier_jeu.relais import RelaisSeul
from didier_jeu.repertoire import bugs_joues
from test_boucle_trajet import AVANCER, BANC, Scene, scene  # noqa: F401 (fixture)
from theatre_contrats.chat_move import CHAT_MOVE_DIT_A, Dates

# Ce qui arrive entre le dernier battement et la coupure : chacun finissait en départ sans David (relecture du 30/12).
JUSTE_AVANT = {
    "rien": lambda s: None,
    "trajet": lambda s: s.va_voir(),
    "s_arreter": lambda s: s.publier("scenariste", "jeu/proposition", json.dumps({"quoi": "s_arreter", "pourquoi": ""})),
    "regarde": lambda s: s.dit({"cmd": "pause", "origine": "david", "cote": "gauche"}),
    "geste": lambda s: s.proposer(),
    "avancer": lambda s: s.dit(AVANCER),
    "go_console": lambda s: s.console("go"),
    "go_dit": lambda s: s.dit({"cmd": "go", "origine": "david"}),
}


@pytest.mark.parametrize("trajet", [False, True], ids=["sur_sa_route", "va_voir"])
@pytest.mark.parametrize("stop", [None, "console", "voix"])
def test_regisseur_mort_il_s_arrete_et_attend_david(scene, trajet, stop):  # noqa: F811
    s = scene
    if trajet:
        s.va_voir()
    s.jusqu_a(23.0)
    assert s.pilote._state() == ("goto" if trajet else "on") and s.roule(22.5)
    s.tuer_le_regisseur()
    if stop == "console":
        s.console("stop")
    elif stop == "voix":
        s.dit({"cmd": "stop", "origine": "david"})
    s.jusqu_a(24.3)
    assert s.pilote._state() == "off"
    s.jusqu_a(40.0)
    s.renaitre_le_regisseur()
    s.david("rehearsal/cmd", "start")
    s.jusqu_a(200.0)
    assert s.roule(24.3) == [] and s.pilote._state() == "off"
    s.console("go")
    s.jusqu_a(210.0)
    assert s.pilote._state() == "on" and s.roule(209.0)


@pytest.mark.parametrize("trajet", [False, True], ids=["sur_sa_route", "va_voir"])
def test_selecteur_mort_le_stop_rouge_arrete(scene, trajet):  # noqa: F811
    s = scene
    if trajet:
        s.va_voir()
    s.jusqu_a(23.0)
    assert s.roule(22.5)
    s.tuer_le_selecteur()
    s.console("stop")
    s.jusqu_a(60.0)
    assert s.roule(23.2) == []
    s.relancer_le_selecteur()
    s.jusqu_a(150.0)
    assert s.roule(23.2) == []
    s.console("go")
    s.jusqu_a(160.0)
    assert s.pilote._state() == "on" and s.roule(159.0)


@pytest.mark.parametrize("cmd", ["presence", "ignore", "plus_lent", "reviens", "va_la", "joue_avec", "go"])
def test_selecteur_mort_seul_le_stop_passe(scene, cmd):  # noqa: F811
    s = scene
    s.tuer_le_selecteur()
    s.david("jeu/console", json.dumps({"presence": True} if cmd == "presence" else {"cmd": cmd, "cible": BANC}))
    s.jusqu_a(30.0)
    assert s.pilote._state() == "on" and s.roule(29.0) and s.de("regisseur", "route_goto") == []


@pytest.mark.parametrize("ecart", [0.05, 0.3, 2.0])
def test_stop_puis_go_de_la_console_il_repart(scene, ecart):  # noqa: F811
    s = scene
    s.console("stop")
    s.a(20.0 + ecart, s.console, "go")
    s.jusqu_a(30.0)
    assert s.pilote._state() == "on" and s.roule(29.0) and s.sel.verrou is None


@pytest.mark.parametrize("par_tour", [False, True], ids=["ordre_d_arrivee", "un_par_topic"])
@pytest.mark.parametrize("gel", [1.5, 2.5, 4.0, 5.0, 12.0])
@pytest.mark.parametrize("quoi", JUSTE_AVANT)
def test_fige_rien_ne_repart_sans_david(scene, quoi, gel, par_tour):  # noqa: F811
    s = scene
    s.occupe, s.par_tour = 20.0 + gel, par_tour
    s.a(20.5, JUSTE_AVANT[quoi], s)
    s.jusqu_a(90.0)
    assert s.roule(21.2) == [] and s.pilote._state() != "goto"
    s.console("go")
    s.jusqu_a(100.0)
    assert s.pilote._state() == "on" and s.roule(99.0)


@pytest.mark.parametrize("quoi", JUSTE_AVANT)
def test_mort_puis_relance_rien_ne_repart_sans_david(scene, quoi):  # noqa: F811
    s = scene
    s.tuer_le_regisseur()
    s.a(20.5, JUSTE_AVANT[quoi], s)
    s.a(28.0, s.renaitre_le_regisseur)
    s.a(28.1, s.david, "rehearsal/cmd", "start")
    s.jusqu_a(90.0)
    assert s.roule(21.2) == []
    s.dit({"cmd": "go", "origine": "david"})       # dit à Didier, il suffit : ce n'est pas un STOP de la console
    s.jusqu_a(100.0)
    assert s.pilote._state() == "on" and s.roule(99.0)


def test_selecteur_mort_aussi_le_regisseur_fige_garde_l_arret(scene):  # noqa: F811
    """Un « go » du sélecteur, encore en file quand il meurt, est d'avant la coupure."""
    s = scene
    s.occupe, s.par_tour = 25.0, True
    s.a(20.3, s.console, "go")
    s.a(20.6, s.tuer_le_selecteur)
    s.jusqu_a(90.0)
    assert s.roule(21.2) == []


def test_aucun_bug_joue_apres_la_coupure(scene):  # noqa: F811
    s = scene
    s.tuer_le_regisseur()
    s.sel.bugs.inventaire = tuple(bugs_joues(SEQUENCES, "/absent").acceptes)
    s.jusqu_a(200.0)
    assert [x for t, _, topic, x in s.partis if topic == "animation_state" and t > 21.0] == []


@pytest.mark.parametrize("presences", [0, 6])
def test_stop_direct_relu_apres_le_go(scene, presences):  # noqa: F811
    """Régisseur occupé 0,9 s, des « présence » en file : le STOP direct est lu après le go qui l'a suivi."""
    s = scene
    s.occupe, s.par_tour = 20.9, True
    for i in range(presences):
        s.a(20.01 + i / 100, s.david, "jeu/console", '{"presence": true}')
    s.a(20.3, s.console, "stop")
    s.a(20.6, s.console, "go")
    s.jusqu_a(30.0)
    assert s.pilote._state() == "on" and s.roule(29.0)


@pytest.mark.parametrize("ecart", [-3.0, 3.0])
def test_apres_la_coupure_une_horloge_decalee_ne_perd_pas_son_go(scene, ecart):  # noqa: F811
    s = scene
    s.occupe, s.horloge_david = 21.5, ecart
    s.a(22.0, s.console, "go")
    s.jusqu_a(30.0)
    assert s.pilote._state() == "on" and s.roule(29.0)


def test_selecteur_relance_apres_le_go_il_roule_encore(scene):  # noqa: F811
    """La cause « muet » reste latchée après son go : relue par un sélecteur neuf, elle est de l'histoire ancienne."""
    s = scene
    s.occupe = 21.5
    s.a(25.0, s.console, "go")
    s.a(60.0, s.relancer_le_selecteur)
    s.jusqu_a(90.0)
    assert s.marche(60.0) == [] and s.roule(89.0)


def test_selecteur_relance_pendant_la_coupure_il_attend_encore(scene):  # noqa: F811
    s = scene
    s.occupe = 21.5
    s.a(25.0, s.relancer_le_selecteur, True)
    s.jusqu_a(90.0)
    assert s.roule(21.2) == [] and s.sel.verrou_david


@pytest.mark.parametrize("mort", [False, True], ids=["fige", "relance_sans_start"])
def test_hors_seance_un_seul_go(scene, mort):  # noqa: F811
    s = scene
    if mort:
        s.tuer_le_regisseur()
        s.a(28.0, s.renaitre_le_regisseur)
    else:
        s.david("rehearsal/cmd", "stop")
        s.a(20.5, s.console, "go")
        s.a(23.0, s.david, "route", "on")
        s.a(26.0, setattr, s, "occupe", 28.0)
    s.jusqu_a(35.0)
    assert s.roule(27.5) == [] and s.pilote._state() == "off"
    s.console("go")
    s.jusqu_a(45.0)
    assert s.pilote._state() == "on" and s.roule(44.0)


@pytest.mark.parametrize("ecart", [-60.0, -3.0, 3.0])
def test_regisseur_relance_une_horloge_decalee_ne_perd_pas_son_go(scene, ecart):  # noqa: F811
    s = scene
    s.horloge_david = ecart
    s.tuer_le_regisseur()
    s.a(28.0, s.renaitre_le_regisseur)
    s.a(28.1, s.david, "rehearsal/cmd", "start")
    s.a(30.0, s.console, "go")
    s.jusqu_a(38.0)
    assert s.pilote._state() == "on" and s.roule(37.0)


def test_deux_stops_relus_apres_le_go(scene):  # noqa: F811
    s = scene
    s.occupe, s.par_tour = 20.9, True
    for i in range(6):
        s.a(20.01 + i / 100, s.david, "jeu/console", '{"presence": true}')
    s.a(20.3, s.console, "stop")
    s.a(20.4, s.console, "stop")
    s.a(20.6, s.console, "go")
    s.jusqu_a(30.0)
    assert s.pilote._state() == "on" and s.roule(29.0)


PRESENCE = '{"presence": true}'


@pytest.mark.parametrize("mort", [False, True], ids=["fige", "mort"])
@pytest.mark.parametrize("presence", [False, True])
@pytest.mark.parametrize("voix", [False, True], ids=["console", "voix"])
def test_les_deux_figes_un_vieux_go_ne_relance_pas(scene, mort, presence, voix):  # noqa: F811
    """Relecture du 30/12 : le sélecteur figé lit la coupure puis le go qui la précédait, sur un autre topic."""
    s = scene
    if mort:
        s.tuer_le_regisseur()
        s.a(23.0, s.renaitre_le_regisseur)
        s.a(23.01, s.david, "rehearsal/cmd", "start")
    else:
        s.occupe, s.par_tour = 21.5, True
    s.a(20.3, s.geler_le_selecteur, 24.0 if mort else 21.6)
    if presence:
        s.a(20.4, s.david, "jeu/console", PRESENCE)
        s.a(20.4, s.dit, {"cmd": "go", "origine": "didier"})
    s.a(20.5, *((s.dit, {"cmd": "go", "origine": "david"}) if voix else (s.console, "go")))
    s.jusqu_a(60.0)
    assert s.roule(21.4) == [] and s.sel.verrouille()
    s.console("go")
    s.jusqu_a(70.0)
    assert s.roule(68.0)


@pytest.mark.parametrize("ecart", [-60.0, 0.0, 3.0])
def test_un_go_dit_apres_la_coupure_mais_lu_avant_suffit(scene, ecart):  # noqa: F811
    s = scene
    s.horloge_david = ecart
    s.occupe, s.par_tour = 21.5, True
    s.a(20.9, s.geler_le_selecteur, 22.5)
    s.a(22.0, s.console, "go")
    s.jusqu_a(60.0)
    assert s.roule(59.0) and not s.sel.verrouille()


@pytest.mark.parametrize("puis", ["stop", "route_off"])
def test_un_go_lu_avant_la_coupure_mais_arrete_depuis_n_est_pas_redit(scene, puis):  # noqa: F811
    s = scene
    s.occupe, s.par_tour = 21.5, True
    s.a(20.9, s.geler_le_selecteur, 22.5)
    s.a(22.0, s.dit, {"cmd": "go", "origine": "david"})
    s.a(22.1, *((s.console, "stop") if puis == "stop" else (s.david, "route", "off")))
    s.jusqu_a(60.0)
    assert s.roule(23.0) == [] and s.sel.verrouille()


@pytest.mark.parametrize("cas", ["regisseur_fige", "curseur_regle"])
def test_selecteur_relance_apres_la_coupure_aucun_geste(scene, cas):  # noqa: F811
    """La route encore éteinte dit qu'aucun go n'a suivi, quand le régisseur, lui, ne dit plus d'arrêt."""
    s = scene
    if cas == "regisseur_fige":
        s.occupe = 30.0
        s.a(23.0, s.relancer_le_selecteur, True)
    else:
        s.tuer_le_regisseur()
        s.a(28.0, s.renaitre_le_regisseur)
        s.a(28.1, s.david, "rehearsal/cmd", "start")
        s.a(30.0, s.david, "route_speed", "0.3")        # lève l'arrêt au régisseur
        s.a(32.0, s.relancer_le_selecteur, True)
    s.a(36.0, s.proposer)
    s.jusqu_a(60.0)
    assert [x for t, _, topic, x in s.partis if topic == "animation_state" and x and t > 21.0] == [] and s.roule(22.5) == []
    s.console("go")
    s.jusqu_a(70.0)
    assert s.roule(68.0)


def test_trajet_coupe_puis_pilote_relance_sa_reprise_reste(scene):  # noqa: F811
    """La coupure ne dit pas d'issue : sans solde, le trajet passait pour mort avec le pilote, bien plus tard."""
    s = scene
    s.va_voir()
    s.a(22.0, setattr, s, "occupe", 23.5)
    s.a(26.0, s.console, "go")
    s.a(40.0, s.dit, {"cmd": "stop", "origine": "didier"})
    s.a(41.0, s.tuer_le_pilote)
    s.a(46.0, s.renaitre_le_pilote)
    s.jusqu_a(120.0)
    assert s.roule(118.0)


def test_hors_seance_le_pilote_renait_un_seul_go(scene):  # noqa: F811
    s = scene
    s.david("rehearsal/cmd", "stop")
    s.a(21.0, s.david, "route", "on")
    s.a(25.0, setattr, s, "occupe", 27.0)
    s.a(30.0, s.tuer_le_pilote)
    s.a(35.0, s.renaitre_le_pilote)
    s.a(40.0, s.console, "go")
    s.jusqu_a(50.0)
    assert s.roule(48.0) and not s.regisseur._coupe_muet     # il a roulé : la règle ordinaire revient


LATCHES = [("route_speed_state", "route_state_cause", "route_state"),
           ("route_state_cause", "route_state", "route_speed_state")]


@pytest.mark.parametrize("latches", LATCHES, ids=["vitesse_d_abord", "vitesse_en_dernier"])
def test_regisseur_relance_rend_la_vitesse_du_curseur(scene, latches):  # noqa: F811
    """T280 : David avait réglé 0,3 ; relancé seul, le régisseur rendait les 0,5 du launch."""
    s = scene
    s.a(20.0, s.david, "route_speed", "0.3")
    s.jusqu_a(23.0)
    s.tuer_le_regisseur()
    s.jusqu_a(28.0)
    s.renaitre_le_regisseur(latches)
    s.jusqu_a(40.0)
    assert s.roule(24.3) == [] and s.pilote.follower.speed == 0
    s.console("go")
    s.jusqu_a(50.0)
    assert s.roule(48.0) and s.pilote.follower.speed == 0.3


@pytest.mark.parametrize("latches", LATCHES, ids=["vitesse_d_abord", "vitesse_en_dernier"])
@pytest.mark.parametrize("seance", [False, True], ids=["sans_start", "start"])
def test_stop_puis_regisseur_relance_il_attend_le_go(scene, latches, seance):  # noqa: F811
    """Sous un « stop » le pilote est à 0, route allumée : la vitesse rétablie à la renaissance ne le fait pas
    repartir, et UN go suffit (avant T280 : « déjà en marche », planté)."""
    s = scene
    s.a(20.0, s.david, "route_speed", "0.3")
    s.a(22.0, s.console, "stop")
    s.jusqu_a(23.0)
    s.tuer_le_regisseur()
    s.jusqu_a(28.0)
    s.renaitre_le_regisseur(latches)
    if seance:
        s.david("rehearsal/cmd", "start")
    s.jusqu_a(60.0)
    assert s.roule(22.5) == [] and s.pilote._state() == "on"
    s.console("go")
    s.jusqu_a(70.0)
    assert s.roule(68.0) and s.pilote.follower.speed == 0.3


@pytest.mark.parametrize("latches", LATCHES, ids=["vitesse_d_abord", "vitesse_en_dernier"])
def test_launch_a_zero_l_arret_est_repris_et_le_curseur_le_leve(monkeypatch, tmp_path, latches):
    """Relecture du 31/12 : launch à 0, « stop », régisseur relancé : son curseur à 0,4 restait sans effet."""
    s = Scene(monkeypatch, tmp_path, curseur_du_launch=0.0)
    s.a(20.0, s.console, "stop")
    s.jusqu_a(23.0)
    s.tuer_le_regisseur()
    s.jusqu_a(28.0)
    s.renaitre_le_regisseur(latches)
    s.jusqu_a(30.0)
    assert s.regisseur.voice.hold_before is not None and s.roule(0.0) == []
    s.david("route_speed", "0.4")
    s.jusqu_a(35.0)
    assert s.roule(34.0) and s.pilote.follower.speed == 0.4


@pytest.mark.parametrize("latches", LATCHES, ids=["vitesse_d_abord", "vitesse_en_dernier"])
@pytest.mark.parametrize("arret", [True, False], ids=["stop", "sans_stop"])
@pytest.mark.parametrize("curseur", ["0.2", "0"])
def test_curseur_baisse_pendant_la_mort_du_regisseur(scene, latches, arret, curseur):  # noqa: F811
    """Le GO rend la position où David l'a laissé, jamais celle d'avant."""
    s = scene
    if arret:
        s.a(20.0, s.console, "stop")
        s.a(20.5, s.console, "stop")            # redit : un second 0 du régisseur
    s.jusqu_a(23.0)
    s.tuer_le_regisseur()
    s.a(25.0, s.david, "route_speed", curseur)
    s.jusqu_a(28.0)
    s.renaitre_le_regisseur(latches)
    s.jusqu_a(32.0)
    s.console("go")
    s.jusqu_a(40.0)
    assert s.pilote.follower.speed == float(curseur) and bool(s.roule(39.0)) == (curseur != "0")
    s.david("route_speed", "0.6")
    s.jusqu_a(42.0)
    s.console("go")
    s.jusqu_a(50.0)
    assert s.roule(49.0) and s.pilote.follower.speed == 0.6


@pytest.mark.parametrize("gel", [0.0, 0.3, 0.6, 0.9])
@pytest.mark.parametrize("ecart", [0.1, 0.25])
def test_off_puis_on_rapproches_ne_refusent_rien_ensuite(scene, gel, ecart):  # noqa: F811
    """Régisseur occupé : il relit l'état « on », latché, avant la cause « cmd » de l'extinction d'avant."""
    s = scene
    s.par_tour = True
    s.jusqu_a(20.0)
    s.occupe = 20.0 + gel
    s.david("route", "off")
    s.a(20.0 + ecart, s.david, "route", "on")
    s.jusqu_a(25.0)
    assert s.roule(24.0) and not s.regisseur.reenable.off_by_cmd


def test_la_vitesse_que_david_vient_de_redire_prime(scene):  # noqa: F811
    s = scene
    s.tuer_le_regisseur()
    s.jusqu_a(28.0)
    s.renaitre_le_regisseur(())
    s.david("route_speed", "0.2")
    s.jusqu_a(28.5)
    s.regisseur.abonnements["route_speed_state"].rappel(s.message(msg='{"vitesse": 0.5, "derniere": 0.5}'))
    assert s.regisseur._external_speed == 0.2


def test_la_vitesse_du_pilote_n_est_lue_qu_a_la_naissance(scene):  # noqa: F811
    """Le 0 que le régisseur vient lui-même de demander n'est pas un « stop » de David."""
    s = scene
    s.a(20.0, s.publier, "selecteur", "jeu/chat_move", json.dumps({"cmd": "stop", "origine": "didier"}))
    s.jusqu_a(25.0)
    assert s.pilote.follower.speed == 0 and s.regisseur.voice.hold_origine == "didier"


def test_mode_degrade_meme_regle():
    """RelaisSeul : la coupure est relayée avec son heure, sauf relue à sa naissance ; le « stop » aussi."""
    r = RelaisSeul("x")
    r.sur_route_cause("muet", 0.0, Dates(1.0, 5.0))
    r.sur_route_cause("muet", 6.0, Dates(6.0, 6.1))
    r.sur_console({"cmd": "stop"}, 7.0, Dates(7.0, 6.9))
    assert [x[1] for x in r.sorties if x[0] == "chat_move"] == [
        {"cmd": "stop", "origine": "david", CHAT_MOVE_DIT_A: t} for t in (6.0, 7.0)]


def test_mode_degrade_un_vieux_go_lu_apres_la_coupure():
    r = RelaisSeul("x")
    r.sur_route_cause("boot", 0.0, Dates(1.0, 5.0))
    r.sur_route_cause("muet", 21.4, Dates(21.3, 21.3))
    r.sur_console({"cmd": "go"}, 21.4, Dates(20.5, 20.5))
    assert [x[1]["cmd"] for x in r.sorties if x[0] == "chat_move"] == ["stop"] and r.verrou_david
    r.sur_console({"cmd": "go"}, 25.0, Dates(24.9, 24.9))
    assert [x[1]["cmd"] for x in r.sorties if x[0] == "chat_move"] == ["stop", "go"]


# --- Quatrième relecture (30/12) -------------------------------------------------------------

@pytest.mark.parametrize("fige", [21.5, 22.6])
def test_un_stop_dit_apres_la_coupure_compte_toujours(scene, fige):  # noqa: F811
    """Coupure, GO, « stop » dit, puis tout est relu : la coupure, lue en dernier, n'efface pas ce « stop »."""
    s = scene
    s.par_tour, s.occupe = True, fige
    s.a(20.9, s.geler_le_selecteur, 22.5)
    s.a(21.7, s.david, "jeu/console", '{"presence": true}')
    s.a(21.8, s.console, "go")
    s.a(22.0, s.dit, {"cmd": "stop", "origine": "david"})
    s.jusqu_a(40.0)
    assert not s.roule(24.0) and s.sel.verrou_david
    s.console("go")
    s.jusqu_a(45.0)
    assert s.roule(43.0)


def test_l_horloge_recule_un_vieux_go_n_est_pas_redit(scene, monkeypatch):  # noqa: F811
    s = scene
    monkeypatch.setattr(test_boucle_route.Texte, "dates", property(lambda m: Dates(*(
        None if t is None else 1.7e9 + t - (60 if t >= 40 else 0) for t in (m.emis, m.arrive)))))
    s.console("stop")
    s.a(25.0, s.console, "go")
    s.a(50.0, setattr, s, "occupe", 52.0)
    s.jusqu_a(70.0)
    assert s.roule(45.0) and not s.roule(55.0)


def test_selecteur_relance_apres_le_go_une_route_off_n_est_pas_un_stop(scene):  # noqa: F811
    """La cause « muet », latchée d'une coupure déjà levée, ne vaut plus rien : OFF puis ON le relance."""
    s = scene
    s.occupe = 21.5
    s.a(25.0, s.console, "go")
    s.a(40.0, s.relancer_le_selecteur, True)
    s.jusqu_a(60.0)
    s.geler_le_selecteur(60.05)
    s.david("route", "off")
    s.jusqu_a(65.0)
    s.david("route", "on")
    s.jusqu_a(70.0)
    assert s.roule(68.0) and s.marche(59.0) == []


@pytest.mark.parametrize("redit, roule", [("0.3", False), ("0.33", False), ("0.4", True)])
def test_le_curseur_redit_a_sa_place_ne_leve_pas_le_stop(scene, redit, roule):  # noqa: F811
    s = scene
    s.david("route_speed", "0.3")
    s.jusqu_a(22.0)
    s.console("stop")
    s.jusqu_a(25.0)
    s.david("route_speed", redit)
    s.jusqu_a(30.0)
    assert bool(s.roule(26.0)) is roule and (s.regisseur.voice.hold_before is None) is roule


def test_curseur_redit_sous_un_stop_pas_un_tour_de_roue(scene):  # noqa: F811
    """Revue externe (31/12) : la correction du régisseur, occupé, arrive tard ; le pilote ne l'attend plus."""
    s = scene
    s.david("route_speed", "0.3")
    s.jusqu_a(22.0)
    s.console("stop")
    s.jusqu_a(24.0)
    s.retards["route_speed", "regisseur"] = 1.5
    for t in (25.0, 25.5, 26.0):
        s.a(t, s.david, "route_speed", "0.3")
    s.jusqu_a(30.0)
    assert s.roule(22.5) == [] and s.regisseur.voice.hold_before == 0.3
    s.console("go")
    s.jusqu_a(33.0)
    assert s.roule(32.0) and s.pilote.follower.speed == 0.3


def test_deux_crans_de_curseur_sous_un_stop_un_go_suffit(scene):  # noqa: F811
    """Le 0 redit pour le premier cran (0,35) arrive au pilote après le second (0,4), qui a levé l'arrêt."""
    s = scene
    s.david("route_speed", "0.3")
    s.jusqu_a(22.0)
    s.console("stop")
    s.jusqu_a(25.0)
    s.occupe = 25.3
    s.david("route_speed", "0.35")
    s.a(25.2, s.david, "route_speed", "0.4")
    s.jusqu_a(30.0)
    assert not s.roule(26.0)
    s.console("go")
    s.jusqu_a(33.0)
    assert s.roule(32.0) and s.pilote.follower.speed == 0.4


def test_stop_sous_une_panne_de_vitesse_le_curseur_redit_ne_le_leve_pas(scene):  # noqa: F811
    """L'arrêt retient la vitesse de la panne (0,2) ; le curseur, resté à 0,5, n'a pas bougé pour autant."""
    s = scene
    s.david("route_speed", "0.5")
    s.jusqu_a(22.0)
    panne = types.SimpleNamespace(params={"value": 0.2})
    s.regisseur.director.active_fault = lambda k: panne if k == "speed" else None
    s.regisseur._publish("route_speed", "0.2")
    s.jusqu_a(23.0)
    s.console("stop")
    s.jusqu_a(25.0)
    s.david("route_speed", "0.5")
    s.jusqu_a(30.0)
    assert not s.roule(26.0) and s.regisseur.voice.hold_before == 0.2


def test_mode_degrade_un_stop_dit_apres_la_coupure_compte_toujours():
    for dernier in ("stop", "muet"):        # lus dans un ordre ou dans l'autre
        r = RelaisSeul("x")
        r.sur_route_cause("boot", 0.0, Dates(1.0, 1.0))
        if dernier == "stop":
            r.sur_route_cause("muet", 22.5, Dates(21.1, 21.1))
        r.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 22.5, Dates(22.0, 22.0))
        if dernier == "muet":
            r.sur_route_cause("muet", 22.5, Dates(21.1, 21.1))
        r.sur_console({"cmd": "go"}, 22.5, Dates(21.8, 21.8))
        assert [x[1]["cmd"] for x in r.sorties if x[0] == "chat_move"] == ["stop", "stop"]


def test_un_vieux_stop_dit_lu_apres_la_coupure_ne_la_rajeunit_pas(scene):  # noqa: F811
    s = scene
    s.jusqu_a(20.0)
    s.sel.sur_route_cause("muet", 20.0, Dates(22.0, 22.0))
    s.sel.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 20.0, Dates(21.0, 21.0))
    s.sel.sur_console({"cmd": "go"}, 20.0, Dates(21.5, 21.5))
    assert s.sel.verrou_david


@pytest.mark.parametrize("origine, attendu", [("didier", []), ("david", [("route_speed", "0.4")])])
def test_seul_le_go_de_david_rend_la_vitesse_au_pilote_reste_a_zero(scene, monkeypatch, origine, attendu):  # noqa: F811
    r, publies = scene.regisseur, []
    r._pilote_a_zero, r._external_speed = True, 0.4
    monkeypatch.setattr(r, "_publish", lambda topic, texte: publies.append((topic, texte)))
    r._voice_move("go", origine)
    assert publies == attendu
