"""Verrou de la Route OFF (T261) [sécurité] : posé et levé d'après l'ordre `route` lui-même, quel que soit l'ordre
d'arrivée de `route`, `route_state` et `route_state_cause` (trois topics : seul l'ordre DANS un topic est garanti).

Deux dangers opposés : un pivot sous une Route OFF, et un Didier planté que ni Route ON ni le GO de la console ne
relancent. Tous les entrelacements sont joués, sur une file de profondeur 1 aussi (états latchés : seul le dernier est lu).

Mutations contrôlées (30/12), chacune vue rouge : l'ordre « off » ne pose rien ; « on » lève malgré un dernier ordre
« off » ; l'ordre « on » ne lève rien ; il lève sans attendre la route ; il ne remplace pas l'état « off » jamais vu ;
verrou de la console remplacé ; reprise ou lubie gardée ; « on » pas transmis par le nœud ; relais sourd au « on »."""
import functools
import time
import types

import pytest

import conftest
import test_bug
from conftest import fabriquer
from didier_jeu.relais import RelaisSeul
from test_bug import lancer_node
from test_geste import PIVOT, TETE, codes, ordres, pret, proposer

OFF, ON = "off", "on"


@pytest.fixture(autouse=True)
def fichiers_lus_une_fois(monkeypatch):
    """Des centaines de sélecteurs neufs : les mêmes fichiers ne se relisent pas."""
    monkeypatch.setattr(test_bug, "bugs_joues", functools.lru_cache(test_bug.bugs_joues))
    monkeypatch.setattr(conftest, "donnees_reglages", functools.lru_cache(conftest.donnees_reglages))


def entrelacer(*files):
    """Tous les ordres d'arrivée qui gardent l'ordre de chaque file."""
    if not any(files):
        yield ()
        return
    for i, file in enumerate(files):
        if file:
            for suite in entrelacer(*files[:i], file[1:], *files[i + 1:]):
                yield (file[0],) + suite


def arrivees(ordres_david, perdus=False):
    """Pilote vivant : un état par ordre, une cause par « off ». `perdus` : seul le dernier de chaque latché est lu."""
    route = [("route", o) for o in ordres_david]
    etats = [("etat", o) for o in ordres_david]
    causes = [("cause", "cmd")] * ordres_david.count(OFF)
    return sorted(set(entrelacer(route, *((etats[-1:], causes[-1:]) if perdus else (etats, causes)))))


def livrer(sel, messages, t=5.0):
    for quoi, valeur in messages:
        if quoi == "etat":
            sel.sur_route_state(valeur, t)
        elif quoi == "cause":
            sel.sur_route_cause(valeur, t)
        elif valeur == OFF:
            sel.sur_route_off(t)
        else:
            sel.sur_route_on(t)


def depart(etat):
    """Impro allumée, en séance, immobile. `coupee` : David a déjà coupé la route, tout est arrivé."""
    sel = pret()
    if etat == "coupee":
        livrer(sel, [("route", OFF), ("cause", "cmd"), ("etat", OFF)], 1.0)
    else:
        sel.sur_route_state(etat, 1.0)
    return sel


def refuse_tout(sel):
    """Aucun geste, avec ou sans pivot, bien après le calme d'un ordre."""
    for geste in (PIVOT, TETE):
        sel.bugs.mesurer(0.0, 0.0, 30.0)
        sel.vider_sorties()
        sorties = proposer(sel, geste, t=30.0)
        if ordres(sorties) or codes(sorties) != [(7, "corps")]:
            return False
    return True


# ================================================================ la Route OFF tient
@pytest.mark.parametrize("perdus", [False, True], ids=["tout_lu", "file_de_1"])
@pytest.mark.parametrize("etat, suite, combien", [
    ("on", (OFF,), 6), ("arrived", (OFF,), 6), ("on", (OFF, ON, OFF), 560), ("arrived", (OFF, ON, OFF), 560),
    ("arrived", (ON, OFF), 30), ("on", (ON, OFF), 30), ("coupee", (ON, OFF), 30), ("coupee", (ON, OFF, ON, OFF), 3150),
], ids=["off", "off_arrive", "off_on_off", "off_on_off_arrive", "on_off", "on_off_en_route", "on_off_deja_coupee",
        "on_off_on_off"])
def test_dernier_ordre_off_le_verrou_tient(etat, suite, combien, perdus):
    cas = arrivees(suite, perdus)
    assert perdus or len(cas) == combien
    for messages in cas[::1 if combien < 1000 else 11]:
        sel = depart(etat)
        livrer(sel, messages)
        assert sel.route_state == "off" and sel.verrou == "route", messages
        if combien < 100:
            assert refuse_tout(sel), messages


@pytest.mark.parametrize("etat", ["on", "off", "arrived", "goto"])
def test_pilote_mort_l_ordre_seul_pose_le_verrou(etat):
    """T195 : ni état ni cause ne viendront."""
    sel = depart(etat)
    sel.sur_route_off(5.0)
    assert sel.verrou == "route" and refuse_tout(sel)


def test_le_verrou_de_la_console_reste_le_sien():
    for messages in arrivees((OFF, ON)):
        sel = depart("on")
        sel.sur_console({"cmd": "stop"}, 4.0)
        livrer(sel, messages)
        assert sel.verrou == "console", messages


def test_l_ordre_seul_desarme_la_reprise_et_annule_la_lubie():
    sel = depart("on")
    sel.relayer_stop("didier", "regisseur", 4.0)
    assert sel.reprise is not None
    sel.sur_route_off(5.0)
    assert sel.reprise is None and sel.ordre is None
    annulees = []
    sel._annuler = lambda now, pourquoi: annulees.append(pourquoi)
    sel.en_cours = types.SimpleNamespace(candidat=types.SimpleNamespace(action="lubie"), stop_envoye=False,
                                          approche=None)
    sel.sur_route_off(6.0)
    assert annulees == ["David a coupé la route"]


# ================================================================ jamais planté
def leve_par_la_console(sel):
    sel.sur_console({"cmd": "go"}, 8.0)
    return sel.verrou is None


@pytest.mark.parametrize("perdus", [False, True], ids=["tout_lu", "file_de_1"])
@pytest.mark.parametrize("etat, suite", [("on", (OFF, ON)), ("arrived", (OFF, ON)), ("coupee", (ON,)),
                                         ("coupee", (ON, OFF, ON))])
def test_dernier_ordre_on_le_verrou_tombe(etat, suite, perdus):
    """Seule une cause lue APRÈS le « on » et son état peut reposer le verrou : rien ne dit alors de quel « off » elle
    est. La Route ON suivante le lève, dans les deux ordres d'arrivée ; le GO de la console aussi."""
    for messages in arrivees(suite, perdus):
        def rejouer():
            sel = depart(etat)
            livrer(sel, messages)
            return sel
        sel = rejouer()
        assert sel.route_state == "on"
        if sel.verrou is not None:
            i = len(messages) - 1 - messages[::-1].index(("cause", "cmd"))
            assert ("route", ON) not in messages[i:] and (perdus or ("etat", ON) not in messages[i:]), messages
            assert leve_par_la_console(rejouer()), messages
            for encore in arrivees((ON,)):
                sel = rejouer()
                livrer(sel, encore, 7.0)
                assert sel.verrou is None, (messages, encore)


def test_l_ordre_on_ne_leve_rien_tant_que_la_route_ne_roule_pas():
    """Sinon un pivot partirait sous le nez de la route qui démarre."""
    sel = depart("coupee")
    sel.sur_route_on(5.0)
    assert sel.verrou == "route" and refuse_tout(sel)
    sel.sur_route_state("on", 5.1)
    assert sel.verrou is None


@pytest.mark.parametrize("encore", arrivees((ON,)))
def test_pilote_mort_puis_rene_route_on_le_releve(encore):
    sel = depart("on")
    sel.sur_route_off(5.0)
    sel.sur_route_cause("boot", 6.0)
    sel.sur_route_state("off", 6.0)
    assert sel.verrou == "route"
    livrer(sel, encore, 7.0)
    assert sel.verrou is None


@pytest.mark.parametrize("etat", ["on", "off", "arrived", "goto"])
def test_pilote_mort_le_go_de_la_console_leve_toujours(etat):
    sel = depart(etat)
    sel.sur_route_off(5.0)
    assert leve_par_la_console(sel)


@pytest.mark.parametrize("encore", arrivees((ON,)))
def test_selecteur_relance_sur_une_vieille_cause_route_on_le_releve(encore):
    """jeu_node renaît pendant que Didier roule : la cause latchée d'une Route OFF ancienne repose un verrou."""
    sel = fabriquer()
    sel.sur_route_state("on", 0.0)
    sel.sur_route_cause("cmd", 0.0)
    assert sel.verrou == "route"
    livrer(sel, encore, 1.0)
    assert sel.verrou is None


# ================================================================ le nœud et le relais
def test_le_noeud_transmet_les_deux_ordres_et_rien_d_autre(monkeypatch, tmp_path):
    noeud = lancer_node(monkeypatch, tmp_path)
    vus = []
    noeud.sel = types.SimpleNamespace(sur_route_off=lambda t: vus.append(("off", t)),
                                      sur_route_on=lambda t: vus.append(("on", t)), vider_sorties=lambda: [])
    monkeypatch.setattr(time, "monotonic", lambda: 7.0)
    for brut in ("on", '"on"', "true", "1", "restart", "?", "off", "false", "0"):
        noeud.abonnements["route"].rappel(types.SimpleNamespace(msg=brut))
    assert vus == [("on", 7.0)] * 4 + [("off", 7.0)] * 3


@pytest.mark.parametrize("suite, coupe", [((OFF, ON), True), ((OFF,), False), ((OFF, ON, OFF), False), ((ON, OFF), False)])
def test_mode_degrade_un_bug_est_coupe_si_et_seulement_si_la_route_roule(suite, coupe):
    """L'ordre « off » lu en retard laissait croire la route coupée alors qu'elle roulait."""
    for messages in arrivees(suite):
        r = RelaisSeul("x")
        r.bugs_connus = frozenset({"tic"})
        r.sur_route_state("on", 1.0)
        livrer(r, messages)
        r.vider_sorties()
        r.sur_animation_state("tic", 6.0)
        assert (("animation", False) in r.vider_sorties()) is coupe, messages
        assert r.verrou_david is False


def test_le_defaut_du_ticket_off_on_off_puis_un_geste():
    """T261, tel que vu : les deux causes d'abord, les états ensuite, et un geste qui pivote."""
    sel = depart("arrived")
    livrer(sel, [("route", OFF), ("route", ON), ("route", OFF), ("cause", "cmd"), ("cause", "cmd"),
                 ("etat", OFF), ("etat", ON), ("etat", OFF)])
    sel.bugs.mesurer(0.0, 0.0, 30.0)
    sel.vider_sorties()
    sorties = proposer(sel, PIVOT, t=30.0)
    assert ordres(sorties) == [] and codes(sorties) == [(7, "corps")]
    assert sel.etat_corps(30.0).en_dict()["cause"] == "david_route_off"
