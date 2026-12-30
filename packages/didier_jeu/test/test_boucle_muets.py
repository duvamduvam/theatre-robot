"""Un nœud de la chaîne du « stop » meurt pendant que Didier roule (T274, T279, 30/12) : le STOP de David arrête quand
même, et rien ne repart sans lui. Sélecteur, régisseur et pilote de route réels, en boucle fermée.

Mutations (doivent rougir) :
  - pilote qui n'écoute pas le battement -> test_regisseur_mort_il_s_arrete…
  - le régisseur ne lit plus jeu/console -> test_selecteur_mort_le_stop_rouge_arrete
  - stop relayé sans son heure -> test_stop_puis_go_de_la_console_il_repart
"""
import json

import pytest
from test_boucle_trajet import BANC, Scene, scene  # noqa: F401 (fixture)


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
