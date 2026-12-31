"""Route OFF de David croisée avec un « route on » du régisseur (bugs joués B5b, contre-relecture du 26/12, R5).

Le régisseur envoie « on » (salve vocale, relance après kill) à l'instant où David éteint : route_driver peut lire
l'off PUIS le on, et rouler contre David. L'off est redit une fois, derrière notre « on ». Bancs de
test_director_node.py et test_route_driver_goto.py (rclpy simulé). `_recevoir(n, "route", …)` joue l'arrivée au
régisseur, l'écho de ses propres messages compris.

Mutations (doivent rougir) :
  - off jamais redit -> test_off_croise_redit_une_fois
  - `_t_on` non vidé -> test_off_croise_redit_une_fois (l'écho se redirait sans fin)
  - délai retiré, ou borne exclue -> test_la_demi_seconde_est_une_borne
  - instant de lecture au lieu de l'arrivée -> test_un_off_lu_en_retard_se_juge_a_son_arrivee
  - `_t_on` posé par un seul des deux chemins -> test_off_croise_redit_une_fois / …_de_la_relance_apres_kill
"""
import pytest

from test_director_node import _creer, _etat_route, _fader, _journal, _publie, _recevoir, _tick_a, _types
from test_director_node import regisseur  # noqa: F401 (fixture)
from test_halte import _arriver, _demander, _marche
from test_relance_sous_arret import REBOOT, _relance_prete, _seance_route_on, _ticks
from test_route_driver_goto import _etats, _odom, _tick, _twists, pilote  # noqa: F401 (fixture)
from test_route_driver_goto import _recevoir as _au_pilote


@pytest.fixture
def reprise(regisseur, monkeypatch, tmp_path):  # noqa: F811
    """Route quittée par une halte, puis le « go » de Didier à 1020,0 : notre « on » vient de partir."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _fader(n, "0.5")
    _etat_route(n, "on", cause="boot")
    _demander(n)
    _arriver(n)
    _marche(n, "go", "didier", 1020.0)
    assert _publie(n, "route") == ["on"]
    return n


def _rien_ne_repart(n, t):
    """L'off de David tient : ni salve, ni « go » (de Didier ou vocal de David), ni curseur."""
    assert n.reenable.off_by_cmd is True and n._off_by_david() is True and n.goto_policy.owned is None
    avant = list(_publie(n, "route"))
    _marche(n, "go", "didier", t + 1.0)
    _marche(n, "go", "david", t + 5.0)
    _fader(n, "0.9")
    _ticks(n, t + 6.0, t + 40.0)
    assert _publie(n, "route") == avant


@pytest.mark.parametrize("arrivees", [("on", "off"), ("off", "on")], ids=["on_puis_off", "off_puis_on"])
def test_off_croise_redit_une_fois(reprise, arrivees):
    n = reprise
    for i, cmd in enumerate(arrivees):
        n.horloge.t = 1020.1 + i / 10
        _recevoir(n, "route", cmd)
    assert _publie(n, "route") == ["on", "off"]
    n.horloge.t = 1020.3
    _recevoir(n, "route", "off")                                # l'écho du nôtre : traité, jamais redit
    _recevoir(n, "route", "off")
    assert _publie(n, "route") == ["on", "off"] and _types(n).count("route_off_redit") == 1
    _etat_route(n, "off", cause="cmd")
    _rien_ne_repart(n, 1020.3)


@pytest.mark.parametrize("cmd", ["off", "false", "0"])
def test_tous_les_formats_de_l_off(reprise, cmd):
    _recevoir(reprise, "route", cmd)
    assert _publie(reprise, "route") == ["on", "off"]


@pytest.mark.parametrize("t, redit", [(1020.5, True), (1020.51, False)])
def test_la_demi_seconde_est_une_borne(reprise, t, redit):
    reprise.horloge.t = t
    _recevoir(reprise, "route", "off")
    assert (_publie(reprise, "route") == ["on", "off"]) is redit
    assert reprise.reenable.off_by_cmd is True


@pytest.mark.parametrize("retard, redit", [(2.5, True), (1.6, True), (1.5, True), (1.4, False)])
def test_un_off_lu_en_retard_se_juge_a_son_arrivee(reprise, retard, redit):
    """T191 : régisseur occupé, l'off lu 2 s après notre « on » était arrivé tout près de lui (juste
    avant, à 2,5 s : il attendait déjà dans la file)."""
    reprise.horloge.t = 1022.0
    _recevoir(reprise, "route", "off", retard_s=retard)
    assert (_publie(reprise, "route") == ["on", "off"]) is redit
    assert reprise.reenable.off_by_cmd is True


def test_horloge_murale_reculee_l_off_croise_est_redit(reprise):
    reprise.horloge.t = 1020.2
    _recevoir(reprise, "route", "off", retard_s=-5.0)           # arrivée datée dans le futur
    assert _publie(reprise, "route") == ["on", "off"]


def test_sans_on_de_notre_part_l_off_n_est_pas_redit(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _recevoir(n, "route", "on")                                 # Route ON de David
    _recevoir(n, "route", "off")
    assert _publie(n, "route") == [] and "route_off_redit" not in _types(n)


def test_un_off_vu_avant_notre_on_l_empeche(regisseur, monkeypatch, tmp_path):  # noqa: F811
    """L'autre moitié de la course : l'off est lu d'abord, aucun « on » ne part, il n'y a rien à redire."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _fader(n, "0.5")
    _etat_route(n, "on", cause="boot")
    _demander(n)
    _arriver(n)
    _recevoir(n, "route", "off")
    _marche(n, "go", "didier", 1020.0)
    assert _publie(n, "route") == []


def test_go_entre_la_cause_et_l_ordre_d_un_off_apres_l_arrivee_ne_part_pas(regisseur, monkeypatch, tmp_path):  # noqa: F811
    """Arrivé, la reprise vaut sans que la manœuvre soit la nôtre (T262), mais pas contre un off dont seule la cause est
    lue : ni le « go » de Didier, ni celui de David, ni le curseur (boucle fermée : didier_jeu, test_boucle_route.py)."""
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _fader(n, "0.5")
    _etat_route(n, "on", cause="boot")
    _demander(n)
    _arriver(n)
    _recevoir(n, "route_state_cause", '"cmd"')
    _marche(n, "go", "didier", 1020.0)
    _marche(n, "go", "david", 1023.0)
    _fader(n, "0.9")
    _ticks(n, 1024.0, 1026.0)
    assert _publie(n, "route") == [] and n.voice.relaunching is False
    _recevoir(n, "route", "off")
    _etat_route(n, "off", cause="cmd")
    _rien_ne_repart(n, 1026.0)


def test_route_on_de_david_apres_l_off_redit_gagne(reprise):
    n = reprise
    _recevoir(n, "route", "off")
    _recevoir(n, "route", "off")                                # écho
    n.horloge.t = 1021.0
    _recevoir(n, "route", "on")
    _etat_route(n, "on")
    assert _publie(n, "route") == ["on", "off"]                 # plus rien contre lui
    assert n.reenable.off_by_cmd is False and n.reenable.route_on is True


def test_off_croise_avec_la_relance_apres_kill(regisseur, monkeypatch, tmp_path):  # noqa: F811
    n = _creer(regisseur, monkeypatch, tmp_path, [REBOOT])
    _relance_prete(regisseur, monkeypatch, n)
    _seance_route_on(n)
    _tick_a(n, 1005.0)                                          # kill
    n.horloge.t = 1010.0
    _etat_route(n, "off", cause="boot")
    _tick_a(n, 1011.0)
    assert _publie(n, "route") == ["on"]
    n.horloge.t = 1011.2
    _recevoir(n, "route", "off")                                # David
    _recevoir(n, "route", "on")                                 # l'écho du nôtre, puis de l'off redit
    _recevoir(n, "route", "off")
    assert _publie(n, "route") == ["on", "off"] and n.reenable.pending() == []
    _etat_route(n, "on")                                        # état d'entre les deux : ne confirme rien
    _etat_route(n, "off", cause="cmd")
    assert "route_reenable" not in _types(n)
    _rien_ne_repart(n, 1011.2)


def test_au_pilote_l_off_redit_eteint_la_route_rallumee_contre_david(pilote):  # noqa: F811
    """L'ordre mauvais, vu de route_driver : off de David, notre « on », puis l'off redit."""
    _au_pilote(pilote, "route", "off")
    _au_pilote(pilote, "route", "on")
    _odom(pilote, 1.0, 0.0, 0.0, 0)
    _tick(pilote, 10)
    assert _twists(pilote)[-1][0] > 0.0                         # le défaut : il roule contre David
    _au_pilote(pilote, "route", "off")
    _tick(pilote, 110)
    assert _etats(pilote)[-1] == "off" and _twists(pilote)[-1] == (0.0, 0.0)
