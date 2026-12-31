"""Le scénariste compose et propose son geste (lot L3, spec I3 R2 quater) : l'attente de la réponse du corps, table de
la spec ligne à ligne ; quand le jeu est offert au LLM ; ce qui part au sélecteur, puis à la bouche. Heures, numéros
et textes attendus écrits EN DUR.

Mutations contrôlées (30/12), chacune vue rouge : servir au lieu d'attendre « fini » ; « en cours » redit qui repousse la
limite ; autre `n` ou autre genre accepté ; David, STOP IMPRO ou un personnage neuf qui ne ferment pas ; pause après refus
oubliée ; réflexion pendant l'attente qui parle, s'arrête ou ouvre sa direction ; chaque condition d'offre retirée."""
import json
import time
import types
from dataclasses import replace

import pytest

from didier_vision.ai.mission import MissionState
from didier_vision.ai.reflection import ReflectionResult, direction_du_geste, parse_reflection
from didier_vision.ai.reflection_policy import AttenteJeu, Flights, Job
from didier_vision.vision_config import config
from theatre_contrats import corps_etat
from theatre_contrats.corps_etat import Jeu
from theatre_contrats.objets import Objet

from .test_impro_reflexion import ALLUMEE, ETEINTE, _etat, noeud  # noqa: F401 - fixture : le nœud sans ROS
from .test_verificateur import reflection_node  # noqa: F401 - fixture dont `noeud` dépend


def jeu(etat, n=100, genre="geste", desc="il salue"):
    return Jeu(genre, "geste-libre", desc, etat, n, None)


# ---------------------------------------------------------------- AttenteJeu
def attente():
    a = AttenteJeu(100)
    a.proposer("Raconte.", None, "il rit", 10.0)
    return a


def test_un_geste_a_la_fois_et_les_numeros_montent():
    a = AttenteJeu(100)
    assert (a.prochain, a.en_attente(10.0), a.offrable(10.0)) == (100, False, True)
    a.proposer("Raconte.", None, "il rit", 10.0)
    assert (a.prochain, a.en_attente(10.0), a.offrable(10.0)) == (101, True, False)


def test_en_cours_puis_fini_la_direction_est_servie_une_fois():
    a = attente()
    assert a.recevoir(jeu("en_cours"), 10.5) is None and a.en_attente(10.5)
    fini = a.recevoir(jeu("fini"), 14.0)
    assert (fini.n, fini.direction, fini.objet, fini.raison) == (100, "Raconte.", None, "il rit")
    assert not a.en_attente(14.0) and a.recevoir(jeu("fini"), 16.0) is None      # l'état est redit toutes les 2 s
    assert a.joues(14.0) == ["il salue"]


def test_fini_sans_avoir_vu_en_cours_est_servi_aussi():
    a = attente()
    assert a.recevoir(jeu("fini"), 14.0).n == 100 and a.joues(14.0) == ["il salue"]


@pytest.mark.parametrize("reponse", [None, jeu("fini", n=99), jeu("refuse", n=101), jeu("coupe", n=None),
                                     jeu("fini", genre="bug")])
def test_la_reponse_d_un_autre_est_ignoree(reponse):
    a = attente()
    assert a.recevoir(reponse, 11.0) is None
    assert a.en_attente(11.0) and a.recevoir(jeu("fini"), 12.0) is not None


def test_refuse_il_ferme_et_la_pause_dure_20_secondes():
    a = attente()
    assert a.recevoir(jeu("refuse"), 10.2) is None
    assert not a.en_attente(10.2) and a.joues(10.2) == []
    assert not a.offrable(30.1) and a.offrable(30.2)


def test_coupe_il_ferme_sans_pause():
    a = attente()
    a.recevoir(jeu("en_cours"), 10.5)
    assert a.recevoir(jeu("coupe"), 12.0) is None
    assert a.offrable(12.0) and a.joues(12.0) == ["il salue"]


def test_coupe_avant_d_avoir_joue_n_entre_pas_en_memoire():
    a = attente()
    a.recevoir(jeu("coupe"), 12.0)
    assert a.offrable(12.0) and a.joues(12.0) == []


def test_sans_reponse_il_ferme_a_5_secondes():
    a = attente()
    assert a.en_attente(14.9) and not a.en_attente(15.0)
    a = attente()
    assert a.recevoir(jeu("fini"), 15.0) is None


def test_en_cours_redit_ne_repousse_pas_les_12_secondes():
    a = attente()
    for t in (11.0, 13.0, 15.0, 17.0, 19.0, 21.0):
        a.recevoir(jeu("en_cours"), t)
    assert a.en_attente(22.9) and not a.en_attente(23.0)
    assert a.recevoir(jeu("fini"), 23.0) is None and a.joues(23.0) == ["il salue"]


def test_annonce_donne_5_secondes_de_plus_une_seule_fois():
    a = attente()                                        # sans elle : 15,0
    for t in (10.2, 12.2, 14.2, 16.2, 18.2):
        assert a.recevoir(jeu("annonce"), t) is None
    assert a.en_attente(19.9) and not a.en_attente(20.0)
    assert a.joues(20.0) == []                           # il n'a rien joué
    a.proposer("Encore.", None, "il rit", 30.0)          # numéro 101 : la rallonge vaut pour chacun
    a.recevoir(jeu("annonce", n=101), 30.2)
    assert a.en_attente(39.9) and not a.en_attente(40.0)


def test_annonce_puis_joue_les_12_secondes_partent_de_en_cours():
    a = attente()
    a.recevoir(jeu("annonce"), 10.1)
    a.recevoir(jeu("en_cours"), 13.5)
    assert a.en_attente(25.4)
    assert a.recevoir(jeu("fini"), 25.4).direction == "Raconte." and a.joues(25.4) == ["il salue"]


def test_annonce_puis_refuse_il_ferme_avec_la_pause():
    a = attente()
    a.recevoir(jeu("annonce"), 10.1)
    assert a.recevoir(jeu("refuse"), 13.1) is None
    assert not a.en_attente(13.1) and a.joues(13.1) == []
    assert not a.offrable(33.0) and a.offrable(33.1)


def test_memoire_des_4_derniers_pendant_5_minutes():
    a = AttenteJeu(1)
    for n in range(1, 6):
        a.proposer(None, None, "", 100.0 * n)
        a.recevoir(jeu("fini", n=n, desc="geste {}".format(n)), 100.0 * n)
    assert a.joues(500.0) == ["geste 2", "geste 3", "geste 4", "geste 5"]
    assert a.joues(600.0) == ["geste 3", "geste 4", "geste 5"]
    assert a.joues(801.0) == []


# ---------------------------------------------------------------- le nœud : quand le jeu est offert
PALETTE = '{"visage": {"joie": "il rit"}, "lumieres": {"fete": "arc-en-ciel"}, "son": {"a.wav": "un bip"}}'
GESTE = {"desc": "il salue", "temps": [{"a": 0, "tete": 50}]}


def msg(texte):
    return types.SimpleNamespace(msg=texte)


@pytest.fixture
def pret(noeud):  # noqa: F811
    noeud._on_palette(msg(PALETTE))
    _etat(noeud, ALLUMEE)
    noeud._on_route_state(msg("off"))
    corps(noeud)
    return noeud


def corps(n, cause="aucune", marche="arrete"):
    n._on_corps_etat(msg(corps_etat.encoder(replace(corps_etat.INCONNU, marche=marche, cause=cause), 1)))


def offert(n, deep=False):
    n._deep = types.SimpleNamespace(take=lambda: ("Que faire ?", False))
    return n._snapshot(time.monotonic(), Job(deep=deep, reason="david"))["palette"]


def test_offert_palette_recue_impro_allumee_a_l_arret(pret):
    assert offert(pret) == {"visage": {"joie": "il rit"}, "lumieres": {"fete": "arc-en-ciel"}, "son": {"a.wav": "un bip"}}


@pytest.mark.parametrize("gene", [
    lambda n: n._on_palette(msg("{}")), lambda n: _etat(n, ETEINTE),
    lambda n: n._on_route_state(msg("goto")), lambda n: n._on_route_state(msg("?")),
    lambda n: n._attente.proposer(None, None, "", time.monotonic()), lambda n: refuse(n),
], ids=["palette_illisible", "impro_eteinte", "goto", "route_illisible", "geste_en_attente", "refus_recent"])
def test_pas_offert(pret, gene):
    gene(pret)
    assert offert(pret) is None


@pytest.mark.parametrize("cause", ["aucune", "didier_lubie", "didier_pause", "didier_stop", "geste_fini"])
@pytest.mark.parametrize("route", ["off", "arrived", "on"])
def test_offert_route_quittee_ou_sur_sa_route_sans_raison_ou_de_lui_meme(pret, route, cause):
    pret._on_route_state(msg(route))
    corps(pret, cause)
    assert offert(pret) is not None


@pytest.mark.parametrize("cause,marche", [
    ("david_stop_voix", "arrete"), ("david_stop_console", "arrete"), ("david_route_off", "arrete"),
    ("corps_sur_verrou", "empeche"), ("corps_sur_zone", "empeche"), ("corps_sur_attente", "empeche"),
    ("corps_sur_coince", "empeche"), ("corps_sur_pause", "empeche"), ("seance_non_lancee", "arrete"),
    ("aucune", "empeche"), ("cause_neuve", "arrete")])
@pytest.mark.parametrize("route", ["off", "on"])
def test_pas_offert_sous_un_verrou_le_corps_sur_hors_seance_ou_corps_inconnu(pret, cause, marche, route):
    pret._on_route_state(msg(route))
    corps(pret, cause, marche)
    assert offert(pret) is None


@pytest.mark.parametrize("age,oui", [(2.9, True), (3.1, False)])
def test_pas_offert_sur_un_etat_du_corps_perime(pret, monkeypatch, age, oui):
    plus_tard = time.monotonic() + age
    monkeypatch.setattr(time, "monotonic", lambda: plus_tard)
    _etat(pret, ALLUMEE)
    assert (offert(pret) is not None) is oui


def test_pas_offert_tant_que_le_corps_n_a_rien_dit(noeud):  # noqa: F811
    noeud._on_palette(msg(PALETTE))
    _etat(noeud, ALLUMEE)
    noeud._on_route_state(msg("off"))
    assert offert(noeud) is None


def test_arrive_le_tableau_ne_change_pas(pret):
    """« arrived » ouvre l'offre, il ne fait rien dire de plus."""
    pret._on_route_state(msg("arrived"))
    assert pret._board.perception_text(time.monotonic()) == "Personne en vue."


def refuse(n):
    n._attente.proposer(None, None, "", time.monotonic())
    n._attente.recevoir(jeu("refuse"), time.monotonic())


def test_pas_offert_a_une_demande_profonde_ni_avant_la_palette_ou_la_route(pret, noeud):  # noqa: F811
    assert offert(pret, deep=True) is None
    pret._palette = None
    assert offert(pret) is None
    pret._on_palette(msg(PALETTE))
    pret._board = type(pret._board)()
    assert offert(pret) is None


def test_joue_recemment_dans_la_memoire_seulement_si_le_jeu_est_offert(pret):
    pret._attente.proposer(None, None, "", time.monotonic())
    pret._attente.recevoir(jeu("fini"), time.monotonic())
    assert pret._snapshot(time.monotonic(), Job(False, "david"))["memoire"] == "Joué récemment : il salue."
    pret._on_route_state(msg("goto"))
    assert pret._snapshot(time.monotonic(), Job(False, "david"))["memoire"] == ""


def test_l_appel_dit_au_lecteur_si_le_jeu_etait_offert(pret, reflection_node, monkeypatch):  # noqa: F811
    appels = []
    pret._partner, pret._destination, pret._camera_is_partner, pret._camera_source = "David", "le paradis", False, "webcam"
    pret._reflector = types.SimpleNamespace(reflect=lambda messages, jeu=False: appels.append(
        ("Ce que ton corps peut faire" in messages[1]["content"], 'un "tourne" l\'arrête' in messages[1]["content"], jeu)))
    for route in ("off", "arrived", "on", "goto"):
        pret._on_route_state(msg(route))
        job = Job(False, "david")
        jeton = pret._flights.start(job)
        pret._run_job(job, dict(pret._snapshot(time.monotonic(), job), flight_token=jeton))
    assert appels == [(True, False, True), (True, False, True), (True, True, True), (False, False, False)]


def test_au_demarrage_palette_latchee_et_numero_pris_a_l_heure(reflection_node, monkeypatch):  # noqa: F811
    """Le vrai __init__, ROS en coquille : `corps/etat` latché peut porter la réponse d'une vie d'avant."""
    abonnements = {}
    classe = reflection_node.ReflectionNode
    for nom, faux in {
            "declare_parameter": lambda self, nom, valeur: None,
            "get_parameter": lambda self, nom: types.SimpleNamespace(value="x"),
            "create_publisher": lambda self, *a: types.SimpleNamespace(publish=lambda m: None),
            "create_subscription": lambda self, _type, topic, rappel, qos: abonnements.update({topic: (rappel, qos)}),
            "create_timer": lambda self, *a: None, "_publish_mission": lambda self: None,
            "get_logger": lambda self: types.SimpleNamespace(info=lambda *a: None)}.items():
        monkeypatch.setattr(classe, nom, faux, raising=False)
    monkeypatch.setattr(reflection_node.llm_providers, "resolve_provider", lambda *a: "openrouter")
    monkeypatch.setattr(reflection_node.reflection, "Reflector", lambda **k: None)
    monkeypatch.setattr(reflection_node.time, "time", lambda: 1767100000.7)
    n = classe()
    assert abonnements["jeu/repertoire"] == (n._on_palette, reflection_node.LATCHED)
    assert n._attente.prochain == 1767100000


# ---------------------------------------------------------------- le nœud : ce qui part
def revient(n, *, deep=False, persona=None, tableau=None, passing_poi=None, **resultat):
    """Une réflexion revient."""
    n._flights = Flights()
    job = Job(deep=deep, reason="david")
    jeton = n._flights.start(job)
    n._apply_result(job, dict(flight_token=jeton, persona=persona, tableau=tableau, passing_poi=passing_poi, used_image=False),
                    ReflectionResult(**resultat), 1.0)


def joue(n, **champs):
    revient(n, **{**dict(situation="David rit.", direction="Demande-lui son prénom", action="jouer", geste=GESTE,
                         raison="il rit"), **champs})


def repond(n, etat, numero=100, desc="il salue", ampute=False):
    etat_corps = replace(corps_etat.INCONNU, jeu=replace(jeu(etat, numero, desc=desc), ampute=ampute))      # la réponse part même corps inconnu
    n._on_corps_etat(msg(corps_etat.encoder(etat_corps, 1)))


def envois(n):
    return [json.loads(m) for m in n._proposition_pub.messages], [json.loads(m) for m in n._prompt_pub.messages]


def test_le_geste_d_abord_la_parole_quand_le_corps_a_fini(pret):
    joue(pret)
    assert envois(pret) == ([{"quoi": "jouer", "cible": None, "pourquoi": "il rit", "n": 100, "geste": GESTE}], [])
    assert pret._directions.ouverte is None and "Demande-lui" not in pret._board.compose(time.monotonic(), "")
    repond(pret, "en_cours")
    assert envois(pret)[1] == []
    repond(pret, "fini")
    repond(pret, "fini")
    assert [m["direction"] for m in envois(pret)[1]] == ["Demande-lui son prénom (Ton corps vient de jouer : il salue.)"]
    assert [m["raison"] for m in envois(pret)[1]] == ["il rit"]
    assert pret._directions.ouverte == 1 and "Demande-lui" in pret._board.compose(time.monotonic(), "")
    assert pret._directions.replique_didier() == (1, "jouée")


def test_la_direction_servie_garde_ce_qu_il_sait_de_son_objet(pret):
    flaque = Objet(id="carte/flaque", nom="flaque", desc="", distance_m=9.0, azimut_deg=0.0, cote="devant",
                   sources=("carte",), vu_il_y_a_s=None, en_vue=True, tour=False, atteignable=True)
    joue(pret, tableau=types.SimpleNamespace(objets=[flaque]), objet="flaque", direction="Parle de la flaque.")
    repond(pret, "fini")
    assert envois(pret)[1][0]["direction"] == (
        "Parle de la flaque. (flaque, à 9 m : tu sais qu'il est là, sans l'avoir vu de tes yeux ; tu ne le vois pas, "
        "et lui ne te regarde pas.) (Ton corps vient de jouer : il salue.)")


def test_en_roulant_le_geste_part_toujours_mais_il_n_en_parle_qu_a_l_objet_croise_une_fois(pret):
    """La règle du 31/10 borne la parole, pas le corps ; tenu à zéro par son propre arrêt, il ne roule pas."""
    pret._on_route_state(msg("on"))
    pret._board.set_speed(0.5)

    def un_geste(**k):
        pret._last_spontaneous_s = pret._attente.dernier_depart = None
        joue(pret, **k)
        repond(pret, "fini", 99 + len(envois(pret)[0]))
        return len(envois(pret)[0]), len(envois(pret)[1])
    assert un_geste(direction="Un.") == (1, 0)
    assert un_geste(direction="Deux.", passing_poi="flaque") == (2, 1)
    assert un_geste(direction="Trois.", passing_poi="flaque") == (3, 1)
    pret._board.set_speed(0.0)
    assert un_geste(direction="Quatre.") == (4, 2)


def test_en_roulant_un_geste_attend_comme_ailleurs_le_silence_et_l_ecart(pret):
    pret._on_route_state(msg("on"))
    pret._board.set_speed(0.5)
    for occupe in ("speaking", "thinking"):         # « thinking » : le sélecteur refuserait, et ce refus coûte 20 s
        pret._chat_state = occupe
        joue(pret)
    pret._chat_state, pret._last_spontaneous_s = "listening", time.monotonic()
    joue(pret)
    assert envois(pret) == ([], [])


@pytest.mark.parametrize("arret_vocal, dites", [(True, 1), (False, 0)])
def test_en_roulant_il_ne_parle_a_quelqu_un_que_si_un_stop_crie_arrete_les_roues(pret, monkeypatch, arret_vocal, dites):
    # Sur le robot, le « stop » dit n'est pas transmis : la règle du 31/10 y tient toujours.
    monkeypatch.setitem(config, "chat_move_enabled", arret_vocal)
    pret._on_route_state(msg("on"))
    pret._board.set_speed(0.5)
    pret._board.update_person(0.0, 0.5, 0.9, time.monotonic())
    joue(pret, action="parler", geste=None)
    assert len(envois(pret)[1]) == dites


@pytest.mark.parametrize("arret_vocal, dites", [(True, 1), (False, 0)])
def test_retenu_par_le_corps_sur_il_parle_meme_sans_voir_personne(pret, monkeypatch, arret_vocal, dites):
    """T285. Sans ordre à la voix (vrai robot), non : la voie se libère, et il roulerait en parlant."""
    monkeypatch.setitem(config, "chat_move_enabled", arret_vocal)
    pret._on_route_state(msg("on"))
    pret._board.set_speed(0.5)
    retenu = replace(corps_etat.INCONNU, cause=corps_etat.CORPS_SUR_ZONE)
    pret._board.set_corps(retenu, time.monotonic())
    joue(pret, action="parler", geste=None)
    assert len(envois(pret)[1]) == dites


def test_un_geste_muet_ne_fait_rien_dire(pret):
    joue(pret, direction=None)
    repond(pret, "fini")
    assert len(envois(pret)[0]) == 1 and envois(pret)[1] == []


@pytest.mark.parametrize("etat", ["refuse", "coupe"])
def test_refuse_ou_coupe_rien_n_est_dit(pret, etat):
    joue(pret)
    repond(pret, etat)
    repond(pret, "fini")
    assert envois(pret)[1] == [] and pret._directions.ouverte is None


@pytest.mark.parametrize("evenement", [
    lambda n: n._on_transcript(msg('{"role": "david", "text": "Didier ?"}')), lambda n: _etat(n, ETEINTE),
    lambda n: n._on_persona_state(msg("naif")), lambda n: demande(n),
], ids=["david_parle", "stop_impro", "autre_personnage", "demande_profonde"])
def test_ce_qui_ferme_l_attente_tout_de_suite(pret, evenement):
    pret._persona = "bougon"
    joue(pret, persona="bougon")
    repond(pret, "en_cours")
    evenement(pret)
    assert not pret._attente.en_attente(time.monotonic())
    _etat(pret, ALLUMEE)                                # rallumée : le geste d'avant ne parle plus
    repond(pret, "fini")
    assert envois(pret)[1] == []


def demande(n):
    n._deep = types.SimpleNamespace(take=lambda: ("Que faire ?", False))
    n._scheduler.notify("reflect", time.monotonic())
    n._tick()
    assert [job.reason for job in n._executor.jobs] == ["reflect"]


def test_didier_qui_parle_ne_ferme_pas_l_attente(pret):
    joue(pret)
    pret._on_transcript(msg('{"role": "didier", "text": "Voilà."}'))
    assert pret._attente.en_attente(time.monotonic())


def test_servir_relit_l_impro_perimee_compte(pret, monkeypatch):
    """Sélecteur muet depuis plus de 3 s : son dernier « on » ne vaut plus."""
    joue(pret)
    plus_tard = time.monotonic() + 3.1
    monkeypatch.setattr(time, "monotonic", lambda: plus_tard)
    repond(pret, "fini")
    assert envois(pret)[1] == []


@pytest.mark.parametrize("action", ["parler", "s_arreter", "jouer", "rien"])
def test_pendant_l_attente_une_reflexion_ordinaire_ne_donne_que_la_situation_et_la_mission(pret, action):
    pret._attente.proposer("Raconte.", None, "", time.monotonic())
    maj = []
    pret._mission.apply = lambda m: maj.append(m) or []
    pret._last_spontaneous_s = None
    joue(pret, action=action, geste=GESTE if action == "jouer" else None, mission_update={"indication": "à gauche"})
    assert envois(pret) == ([], []) and pret._directions.ouverte is None
    assert "David rit." in pret._board.compose(time.monotonic(), "") and maj == [{"indication": "à gauche"}]
    assert pret._attente.en_attente(time.monotonic())


def test_une_reponse_profonde_passe_pendant_l_attente(pret):
    pret._attente.proposer("Raconte.", None, "", time.monotonic())
    joue(pret, deep=True, action="rien", geste=None)
    assert [m["direction"] for m in envois(pret)[1]] == ["Demande-lui son prénom"]


@pytest.mark.parametrize("gene", [
    lambda n: _etat(n, ETEINTE), lambda n: setattr(n, "_chat_state", "speaking"),
    lambda n: setattr(n, "_last_transcript_s", time.monotonic() - 3.9),
    lambda n: setattr(n, "_last_spontaneous_s", time.monotonic() - 11.9),
    lambda n: setattr(n, "_persona", "naif"),
], ids=["impro_eteinte", "bouche_occupee", "silence", "ecart", "autre_personnage"])
def test_pas_envoye_au_retour_de_l_appel_ni_direction_ni_parole(pret, gene):
    gene(pret)
    joue(pret)
    assert envois(pret) == ([], []) and pret._directions.ouverte is None
    assert not pret._attente.en_attente(time.monotonic()) and pret._attente.prochain == 100


@pytest.mark.parametrize("deep", [False, True])
@pytest.mark.parametrize("action", ["parler", "s_arreter"])
def test_l_ancien_personnage_ne_parle_ni_n_arrete_la_mission_reste(pret, deep, action):
    """Revue externe 6.11 : seule sa direction était jetée ; sa situation partait en parole, son arrêt aussi."""
    maj = []
    pret._mission.apply = lambda m: maj.append(m) or []
    pret._persona = "naif"
    joue(pret, deep=deep, persona="bougon", action=action, geste=None, mission_update={"indication": "à gauche"})
    assert envois(pret) == ([], []) and maj == [{"indication": "à gauche"}]


@pytest.mark.parametrize("etat", ["refuse", "coupe", "fini"])
def test_un_geste_muet_ne_fait_pas_attendre_la_parole(pret, etat):
    joue(pret, direction=None)
    repond(pret, etat)
    joue(pret, action="parler", geste=None)
    assert len(envois(pret)[0]) == 1 and [m["direction"] for m in envois(pret)[1]] == ["Demande-lui son prénom"]


@pytest.mark.parametrize("age,partis", [(11.9, 1), (12.1, 2)])
def test_deux_gestes_muets_gardent_l_ecart_d_un_tour(pret, monkeypatch, age, partis):
    joue(pret, direction=None)
    repond(pret, "fini")
    plus_tard = time.monotonic() + age
    monkeypatch.setattr(time, "monotonic", lambda: plus_tard)
    _etat(pret, ALLUMEE)
    joue(pret, direction=None)
    assert len(envois(pret)[0]) == partis


# La parole d'un geste se décide quand il est fini (relecture adverse de L4a, 30/12). Mutations contrôlées, chacune vue
# rouge : objet marqué au départ, ou jamais ; écart de parole relancé par un geste ; aucun écart entre deux gestes ;
# marche ignorée à la fin ; `ampute` ignoré ; curseur à 0 offert.
def en_route(n, vitesse=0.5):
    n._on_route_state(msg("on"))
    n._board.set_speed(vitesse)


@pytest.mark.parametrize("etat", ["refuse", "coupe"])
def test_un_geste_refuse_ou_coupe_ne_brule_pas_la_remarque_sur_l_objet(pret, etat):
    en_route(pret)
    joue(pret, passing_poi="flaque")
    repond(pret, etat)
    revient(pret, passing_poi="flaque", situation="David rit.", direction="Parle de la flaque.", action="parler")
    assert [m["direction"] for m in envois(pret)[1]] == ["Parle de la flaque."]


def test_servie_la_direction_prend_la_remarque_sur_l_objet_deja_donnee_non(pret):
    en_route(pret)
    pret._directions.ouvrir("Un.", None)
    joue(pret, passing_poi="flaque", direction="Un.")
    repond(pret, "fini")
    assert envois(pret)[1] == [] and not pret._policy.already_remarked("flaque")
    pret._attente.dernier_depart = None
    joue(pret, passing_poi="flaque", direction="Deux.")
    repond(pret, "fini", 101)
    assert len(envois(pret)[1]) == 1 and pret._policy.already_remarked("flaque")


@pytest.mark.parametrize("depart,fin,objet,dites", [
    (0.0, 0.5, None, 0), (0.5, 0.0, None, 1), (0.5, 0.5, None, 0), (0.5, 0.5, "flaque", 1), (0.5, 0.0, "flaque", 1)])
def test_la_parole_se_decide_a_la_fin_du_geste(pret, depart, fin, objet, dites):
    en_route(pret, depart)
    joue(pret, passing_poi=objet)
    repond(pret, "en_cours")
    en_route(pret, fin)
    repond(pret, "fini")
    assert len(envois(pret)[0]) == 1 and len(envois(pret)[1]) == dites


def test_ampute_sa_direction_n_est_pas_dite(pret):
    joue(pret)
    repond(pret, "fini", ampute=True)
    assert envois(pret)[1] == [] and pret._directions.ouverte is None and pret._last_spontaneous_s is None


@pytest.mark.parametrize("cause,vitesse,oui", [
    ("aucune", 0.0, False), ("aucune", 0.5, True), ("aucune", None, True), ("didier_pause", 0.0, True)])
def test_sur_sa_route_curseur_a_zero_le_jeu_n_est_pas_offert(pret, cause, vitesse, oui):
    en_route(pret, vitesse)
    corps(pret, cause)
    assert (offert(pret) is not None) is oui


def test_route_quittee_la_derniere_vitesse_ne_compte_pas(pret):
    pret._board.set_speed(0.0)
    assert offert(pret) is not None


@pytest.mark.parametrize("geste", [{"desc": "x" * 16384, "temps": [{"a": 0}]}, {"desc": "\ud800", "temps": [{"a": 0}]}])
def test_trop_long_ou_illisible_pour_le_selecteur_pas_envoye(pret, geste):
    joue(pret, geste=geste)
    assert envois(pret) == ([], []) and not pret._attente.en_attente(time.monotonic())
    assert pret._last_spontaneous_s is None and pret._attente.dernier_depart is None


# ---------------------------------------------------------------- relecture adverse (30/12)
# Mutations contrôlées, chacune vue rouge : une cause admise de trop, péremption ou « arrived » oubliés ; demi-caractère
# gardé (_opt_text, mission) ; faits tronqués ; devancement jugé sous un autre verrou ; `fermer` qui garde « en cours » ;
# direction servie sans compter comme un tour, ni son objet comme commenté.
def test_un_demi_caractere_du_llm_ne_part_dans_aucun_message(pret):
    resultat = parse_reflection(json.dumps({
        "situation": "Il rit \ud83d", "direction": "Dis bravo \ud83d", "action": "parler", "raison": "\ude00 il rit",
        "mission": {"indication": "à gauche \ud83d", "guide": {"nom": "Léa \ud83d"}}}))
    pret._mission, pret._mission_pub = MissionState("le paradis"), pret._situation_pub
    revient(pret, **vars(resultat))
    assert envois(pret)[1] == [{"direction": "Dis bravo ?", "raison": "? il rit"}]
    tableau = pret._board.compose(time.monotonic(), pret._mission.summary())
    assert "Dis bravo ?" in tableau and "Il rit ?" in tableau and "à gauche ?" in tableau
    (tableau + json.dumps(pret._mission.to_dict(), ensure_ascii=False)).encode()        # ce que fait rclpy


def test_un_emoji_entier_reste():
    assert parse_reflection('{"direction": "Bravo \\ud83d\\ude00"}').direction == "Bravo \U0001f600"


def test_trop_longue_la_direction_raccourcit_pas_ce_que_le_corps_a_joue(pret):
    joue(pret, direction="a" * 580)
    repond(pret, "fini")
    assert [m["direction"] for m in envois(pret)[1]] == ["a" * 560 + "… (Ton corps vient de jouer : il salue.)"]


def test_les_faits_les_plus_longs_tiennent_entiers():
    objet = Objet(id="carte/x", nom="n" * 40, desc="", distance_m=10.5, azimut_deg=0.0, cote="devant", sources=("carte",),
                  vu_il_y_a_s=None, en_vue=True, tour=False, atteignable=True)
    texte = direction_du_geste("a" * 300, objet, "d" * 80)
    assert len(texte) <= 600 and texte.startswith("a" * 300 + " (")
    assert " (" + "n" * 40 + ", à " in texte and texte.endswith(" (Ton corps vient de jouer : " + "d" * 80 + ".)")


def test_a_600_caracteres_rien_n_est_coupe():
    faits = " (Ton corps vient de jouer : il salue.)"            # 39 caractères
    assert direction_du_geste("a" * 561, None, "il salue") == "a" * 561 + faits
    assert direction_du_geste("a" * 562, None, "il salue") == "a" * 560 + "…" + faits


class _VerrouEpie:
    """Une demande profonde part dès que le verrou est rendu pour la première fois."""
    def __init__(self, ensuite):
        self.ensuite = ensuite

    def __enter__(self):
        pass

    def __exit__(self, *_):
        ensuite, self.ensuite = self.ensuite, None
        if ensuite is not None:
            ensuite()


def test_devance_et_envoi_se_jugent_sous_le_meme_verrou(pret):
    """Partie entre les deux, la demande profonde a fermé l'attente AVANT qu'elle ne s'ouvre : sa réponse serait suivie
    de la direction du geste."""
    pret._lock = _VerrouEpie(lambda: (pret._flights.finish(Job(False, "david")), demande(pret)))
    joue(pret)
    assert not pret._attente.en_attente(time.monotonic())


def test_devancee_rien_ne_part_et_le_journal_le_dit(pret):
    dits = []
    pret.get_logger = lambda: types.SimpleNamespace(info=dits.append, warning=dits.append, error=dits.append)
    pret._partner, pret._destination, pret._camera_is_partner, pret._camera_source = "David", "le paradis", False, "webcam"
    pret._reflector = types.SimpleNamespace(reflect=lambda messages, jeu=False: (
        pret._flights.start(Job(True, "reflect")),
        ReflectionResult(situation="David rit.", direction="Chante.", action="jouer", geste=GESTE))[1])
    job = Job(False, "david")
    jeton = pret._flights.start(job)
    pret._run_job(job, dict(pret._snapshot(time.monotonic(), job), flight_token=jeton))
    assert envois(pret) == ([], []) and "David rit." not in pret._board.compose(time.monotonic(), "")
    assert dits == ["réflexion (david) devancée par une demande profonde : résultat jeté (0.0 s)"]


def test_deux_gestes_enchaines_le_second_jamais_vu_n_herite_pas_du_premier():
    a = attente()
    a.recevoir(jeu("en_cours"), 10.5)
    a.recevoir(jeu("fini"), 14.0)
    a.proposer(None, None, "", 30.0)
    a.recevoir(jeu("refuse", n=101), 30.2)
    assert a.joues(30.2) == ["il salue"]
    a.proposer(None, None, "", 60.0)
    a.recevoir(jeu("en_cours", n=102, desc="il tourne"), 60.5)
    assert a.en_attente(72.4) and not a.en_attente(72.5)            # 12 s depuis SON « en cours »
    assert a.joues(72.5) == ["il salue", "il tourne"]


def test_la_direction_servie_compte_comme_un_tour_spontane(pret):
    joue(pret)
    pret._last_spontaneous_s = None                     # le geste est parti il y a longtemps
    repond(pret, "fini")
    revient(pret, situation="David rit.", direction="Chante.", action="parler")
    assert [m["direction"] for m in envois(pret)[1]] == ["Demande-lui son prénom (Ton corps vient de jouer : il salue.)"]


def test_la_direction_servie_compte_son_objet_comme_commente(pret):
    flaque = Objet(id="carte/flaque", nom="flaque", desc="", distance_m=9.0, azimut_deg=0.0, cote="devant",
                   sources=("carte",), vu_il_y_a_s=None, en_vue=True, tour=False, atteignable=True)
    joue(pret, tableau=types.SimpleNamespace(objets=[flaque]), objet="flaque", direction="Parle de la flaque.")
    assert pret._directions.texte() == ""
    repond(pret, "fini")
    assert pret._directions.texte().startswith("Objets déjà commentés : flaque (1 fois).")
