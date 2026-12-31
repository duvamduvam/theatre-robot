"""STOP IMPRO côté réflexion et bouche (lot L1).

Éteinte, illisible ou jamais reçue, l'impro interdit à la réflexion toute initiative : tour spontané,
proposition au sélecteur, battement de fond. Le tableau de situation et la réponse à une demande de
Didier continuent. Côté bouche, une direction déjà en attente est jetée.
"""
import ast
import collections
import json
import threading
import time
import types

import pytest

from didier_vision.ai import reflection, reflection_contract
from didier_vision.ai.reflection import ReflectionResult
from didier_vision.ai.reflection_policy import (AttenteJeu, Flights, Job, MemoireDirections,
                                                ReflectionScheduler, SpontaneousPolicy)
from didier_vision.ai.situation import SituationBoard
from didier_vision.ai.stage import StageState

from .test_chat_node import _chat_node_method, _chat_node_tree, _subscriptions
from .test_verificateur import reflection_node  # noqa: F401 - fixture : le nœud importé sans ROS

ALLUMEE = '{"impro": "on", "cause": "cmd", "t_ms": 1}'
ETEINTE = '{"impro": "off", "cause": "cmd", "t_ms": 2}'


class _Editeur:
    def __init__(self):
        self.messages = []

    def publish(self, msg):
        self.messages.append(msg.msg)


@pytest.fixture
def noeud(reflection_node, monkeypatch):  # noqa: F811
    """Le nœud avec ses vraies règles ; seuls ROS, le LLM et la mission sont remplacés. `_impro` vient du
    vrai __init__ (lu dans sa source), pas d'une valeur choisie par le test."""
    monkeypatch.setattr(reflection_node, "StringTime",
                        lambda msg="", time=0, anim=False: types.SimpleNamespace(msg=msg))
    n = object.__new__(reflection_node.ReflectionNode)
    n._lock = threading.Lock()
    n._impro = _impro_au_demarrage(reflection_node.__file__)
    n._persona = None
    n._chat_state = "listening"
    n._last_transcript_s = n._last_spontaneous_s = n._last_published = None
    n._corps = n._tableau = n._image = n._instruction = None
    n._transcript, n._pending_pois = collections.deque(), []
    n._scheduler, n._policy = ReflectionScheduler(), SpontaneousPolicy()
    n._directions, n._board, n._flights = MemoireDirections(), SituationBoard(), Flights()
    n._trace_objets = reflection.TraceObjets()
    n._palette, n._attente = None, AttenteJeu(100)
    n._mission = types.SimpleNamespace(apply=lambda _maj: [], summary=lambda: "")
    n._executor = types.SimpleNamespace(jobs=[], submit=lambda _f, job, _e: n._executor.jobs.append(job))
    n._prompt_pub, n._proposition_pub, n._situation_pub = _Editeur(), _Editeur(), _Editeur()
    n.get_logger = lambda: types.SimpleNamespace(info=lambda *a: None, warning=lambda *a: None)
    return n


def _impro_au_demarrage(source):
    arbre = ast.parse(open(source, encoding="utf-8").read())
    return next(ast.literal_eval(a.value) for a in ast.walk(arbre) if isinstance(a, ast.Assign)
                and ast.unparse(a.targets[0]) == "self._impro")


def _etat(noeud, brut):
    noeud._on_impro_state(types.SimpleNamespace(msg=brut))


def _resultat(noeud, *, deep=False, passing_poi=None):
    """Une réflexion revient, avec une direction à jouer et l'envie de s'arrêter."""
    job = Job(deep=deep, reason="david")
    jeton = noeud._flights.start(job)
    noeud._apply_result(job, dict(flight_token=jeton, persona=None, tableau=None, passing_poi=passing_poi,
                                  used_image=False),
                        ReflectionResult(situation="David rit.", direction="Demande-lui son prénom",
                                         action=reflection.ACTION_ARRET, raison="il rit"), 1.0)
    return len(noeud._prompt_pub.messages), len(noeud._proposition_pub.messages)


def test_allumee_la_reflexion_parle_et_propose(noeud):
    _etat(noeud, ALLUMEE)
    assert _resultat(noeud) == (1, 1)
    assert json.loads(noeud._proposition_pub.messages[0])["quoi"] == "s_arreter"


def test_etat_jamais_recu_ni_tour_ni_proposition(noeud):
    assert _resultat(noeud) == (0, 0)


@pytest.mark.parametrize("brut", [ETEINTE, "", "on", '{"impro": "on"}', "[]"])
def test_eteinte_ou_illisible_ni_tour_ni_proposition(noeud, brut):
    _etat(noeud, ALLUMEE)
    _etat(noeud, brut)
    assert _resultat(noeud) == (0, 0)


def test_eteinte_la_reponse_a_une_demande_est_servie_sans_proposition(noeud):
    _etat(noeud, ETEINTE)
    assert _resultat(noeud, deep=True) == (1, 0)


@pytest.mark.parametrize("deep, due", [(True, True), (False, None)])
def test_la_reponse_promise_est_marquee_l_initiative_non(noeud, deep, due):
    _etat(noeud, ALLUMEE)
    _resultat(noeud, deep=deep)
    assert json.loads(noeud._prompt_pub.messages[0]).get("due") is due


@pytest.mark.parametrize("age, tours, battements", [(2.9, (1, 1), ["heartbeat"]), (3.1, (0, 0), [])])
def test_un_on_trop_vieux_vaut_eteinte(noeud, monkeypatch, age, tours, battements):
    """Sélecteur mort ou figé : personne n'éteindrait plus. Il republie toutes les 2 s, l'état tient 3 s."""
    _etat(noeud, ALLUMEE)
    plus_tard = time.monotonic() + age
    monkeypatch.setattr(time, "monotonic", lambda: plus_tard)
    noeud._scheduler.person_seen(plus_tard)
    noeud._tick()
    assert [job.reason for job in noeud._executor.jobs] == battements
    noeud._flights = Flights()
    assert _resultat(noeud) == tours


def test_eteinte_le_tableau_garde_ce_que_la_reflexion_a_compris(noeud):
    _etat(noeud, ETEINTE)
    _resultat(noeud)
    assert "David rit." in noeud._board.compose(time.monotonic(), "")


def test_un_tour_retenu_ne_brule_pas_l_objet_croise(noeud):
    _etat(noeud, ETEINTE)
    noeud._board.set_route("on")
    noeud._board.set_speed(1.0)
    _resultat(noeud, passing_poi="banc")
    assert not noeud._policy.already_remarked("banc")


@pytest.mark.parametrize("brut, attendus", [(ALLUMEE, ["heartbeat"]), (ETEINTE, []), (None, [])])
def test_le_battement_de_fond_suit_l_interrupteur(noeud, brut, attendus):
    if brut is not None:
        _etat(noeud, brut)
    noeud._scheduler.person_seen(time.monotonic())      # engagé, mais aucun événement en attente
    noeud._tick()
    assert [job.reason for job in noeud._executor.jobs] == attendus


def test_eteinte_david_qui_parle_fait_encore_reflechir(noeud):
    _etat(noeud, ETEINTE)
    noeud._scheduler.notify("david", time.monotonic() - 2.0)
    noeud._tick()
    assert [job.reason for job in noeud._executor.jobs] == ["david"]


# -- la bouche -----------------------------------------------------------------

def _bouche(*bruts):
    """`_on_impro_state` du vrai chat_node, exécuté sans ROS sur un vrai StageState."""
    from theatre_contrats import impro
    methode = _chat_node_method(_chat_node_tree(), "_on_impro_state")
    espace = {"impro": impro, "time": time}
    exec(compile(ast.Module([methode], []), "chat_node", "exec"), espace)
    regie = StageState()
    regie.push_prompt("Raconte ta journée", time.monotonic())
    regie.push_consigne_bug("Bégaie", "bug_begaie", time.monotonic())
    for brut in bruts:
        espace["_on_impro_state"](types.SimpleNamespace(_stage=regie), types.SimpleNamespace(msg=brut))
    return regie


@pytest.mark.parametrize("brut", [ETEINTE, "illisible"])
def test_la_bouche_jette_la_direction_en_attente(brut):
    assert _bouche(brut).pop_prompt(time.monotonic()) is None


def test_la_bouche_garde_la_direction_impro_allumee():
    assert _bouche(ALLUMEE).pop_prompt(time.monotonic()) == "Raconte ta journée"


def test_eteinte_la_consigne_d_un_bug_de_didier_reste_en_place():
    assert _bouche(ETEINTE).pop_consigne_bug("bug_begaie", time.monotonic()) == ("Bégaie", "bug_begaie", False)


def test_la_reflexion_est_abonnee_a_l_etat_latche(reflection_node):  # noqa: F811
    arbre = ast.parse(open(reflection_node.__file__, encoding="utf-8").read())
    abonnements = [[ast.unparse(a) for a in n.args] for n in ast.walk(arbre) if isinstance(n, ast.Call)
                   and ast.unparse(n.func) == "self.create_subscription"]
    assert ["StringTime", "topics.JEU_IMPRO_STATE", "self._on_impro_state", "LATCHED"] in abonnements


def test_la_bouche_est_abonnee_a_l_etat():
    init = _chat_node_method(_chat_node_tree(), "__init__")
    assert ("StringTime", "topics.JEU_IMPRO_STATE", "self._on_impro_state") in _subscriptions(init)
    # LATCHÉ (les quatre arguments) ; et elle suit l'interrupteur, éteint tant que rien n'est reçu.
    appels = [(ast.unparse(n.func), [ast.unparse(a) for a in n.args], [ast.unparse(k) for k in n.keywords])
              for n in ast.walk(init) if isinstance(n, ast.Call)]
    assert ("self.create_subscription",
            ["StringTime", "topics.JEU_IMPRO_STATE", "self._on_impro_state", "qos.latched()"], []) in appels
    assert [k for f, _, k in appels if f == "stage.StageState"] == [["impro_suivie=True"]]


def _recevoir_prompt(regie, brut):
    """`_on_prompt` du vrai chat_node. -> arrêts du jeu de réflexion (« la réponse est là »)."""
    methode = _chat_node_method(_chat_node_tree(), "_on_prompt")
    espace = {"reflection_contract": reflection_contract, "time": time}
    exec(compile(ast.Module([methode], []), "chat_node", "exec"), espace)
    arrets = []
    espace["_on_prompt"](types.SimpleNamespace(
        _stage=regie, _thinking_lock=threading.Lock(), _thinking_armed_s=1.0,
        _thinking=types.SimpleNamespace(stop=lambda: arrets.append(1)),
        get_logger=lambda: types.SimpleNamespace(info=lambda *a: None, warning=lambda *a: None)),
        types.SimpleNamespace(msg=brut))
    return len(arrets)


@pytest.mark.parametrize("allumee, brut, arrets, attendus", [
    (True, '{"direction": "Relance.", "raison": "x"}', 1, (None, "Relance.")),
    (False, '{"direction": "Relance.", "raison": "x"}', 0, (None, None)),
    (None, '{"direction": "Relance.", "raison": "x"}', 0, (None, None)),
    (False, '{"direction": "Il s\'appelle Titan.", "raison": "x", "due": true}', 1, ("Il s'appelle Titan.", None)),
], ids=["allumee", "eteinte", "jamais_recue", "eteinte_reponse_promise"])
def test_un_chat_prompt_arrive_apres_l_extinction(allumee, brut, arrets, attendus):
    regie, t = StageState(impro_suivie=True), time.monotonic()
    if allumee is not None:
        regie.set_impro(allumee, t)
    assert _recevoir_prompt(regie, brut) == arrets
    regie.set_impro(True, time.monotonic())             # jetée à l'arrivée : rallumer ne la ramène pas
    assert (regie.pop_prompt(time.monotonic(), due=True), regie.pop_prompt(time.monotonic())) == attendus


@pytest.mark.parametrize("champ, due", [("", False), (', "due": true', True)], ids=["le_sien", "de_david"])
def test_la_consigne_d_un_bug_dit_qui_l_a_lance(champ, due):
    regie = StageState(impro_suivie=True)
    assert _recevoir_prompt(regie, '{"direction": "Bégaie.", "raison": "x", "bug": "tic"%s}' % champ) == 0
    assert regie.pop_consigne_bug("tic", time.monotonic()) == ("Bégaie.", "tic", due)


def test_l_emplacement_distingue_la_reponse_promise():
    regie = StageState(impro_suivie=True)
    regie.set_impro(True, 0.0)
    regie.push_prompt("Il s'appelle Titan.", 0.0, due=True)
    regie.push_prompt("Relance.", 1.0)                  # n'écrase pas la promesse
    regie.set_impro(False, 2.0)                         # un « on » refusé republie « off » aussi
    regie.set_impro(True, 2.5)
    assert regie.pop_prompt(3.0) is None
    assert regie.pop_prompt(3.0, due=True) == "Il s'appelle Titan."
    regie.push_prompt("Relance.", 4.0)
    regie.push_prompt("Elle s'appelle Iris.", 4.0, due=True)    # la plus récente remplace l'initiative
    assert regie.pop_prompt(4.0) is None
    assert regie.clear_prompt() == "Elle s'appelle Iris."     # David a parlé : la promesse part dans sa réponse
    assert regie.pop_prompt(4.0, due=True) is None


def test_deux_promesses_se_disent_ensemble():
    """T247 : la seconde réponse promise n'efface plus la première."""
    regie = StageState()
    regie.push_prompt("Il s'appelle Titan.", 0.0, due=True)
    regie.push_prompt("Il pèse 20 kg.", 7.0, due=True)
    assert regie.pop_prompt(14.0, due=True) == "Il s'appelle Titan. Il pèse 20 kg."
    assert regie.clear_prompt() is None
    regie.push_prompt("Titan.", 0.0, due=True)
    regie.push_prompt("Titan.", 1.0, due=True)          # la même, redonnée : dite une fois
    assert regie.clear_prompt() == "Titan."
    regie.push_prompt("Relance.", 2.0)
    assert regie.clear_prompt() is None                 # une initiative, elle, est caduque


def test_une_promesse_perimee_laisse_une_ligne_au_journal(caplog):
    regie = StageState()
    regie.push_prompt("Il s'appelle Titan.", 0.0, due=True)
    regie.push_prompt("Relance.", 0.0)
    with caplog.at_level("INFO"):
        assert regie.pop_prompt(9.0, due=True) is None and regie.pop_prompt(9.0) is None
        assert regie.pop_prompt(30.0, due=True, libre_depuis_s=1.0) is None      # plus rien à jeter
    assert [r.getMessage() for r in caplog.records] == [
        "Réponse promise jetée, trop vieille (9 s) : \"Il s'appelle Titan.\""]


def test_la_bouche_perime_l_etat():
    """Le sélecteur republie toutes les 2 s ; muet depuis plus de 3 s, l'impro est éteinte."""
    regie = StageState(impro_suivie=True)
    assert regie.impro_eteinte(0.0) is True
    regie.set_impro(True, 0.0)
    regie.push_prompt("Relance.", 0.0)
    assert regie.impro_eteinte(3.0) is False and regie.impro_eteinte(3.1) is True
    assert regie.pop_prompt(3.1) is None
    assert regie.push_prompt("Relance.", 3.1) is False
