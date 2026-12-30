"""Le scénariste propose d'aller voir (lot L4c, spec I3 R3 quinquies) : où il peut aller, ce que le prompt en dit, la
lecture de sa réponse, l'attente jusqu'à l'arrivée, ce qui part au sélecteur puis à la bouche. Attendus écrits EN DUR.

Mutations contrôlées (30/12), 33, chacune vue rouge : chaque condition d'offre ; cible hors liste admise ou direction gardée ;
480 s, redites, silence et refus ; numéro d'un autre trajet admis, ou qui ne ferme pas ; objet du départ au lieu du relu ;
direction ouverte au départ."""
import json
import time
import types
from dataclasses import replace

import pytest

from didier_vision.ai import reflection
from didier_vision.ai.reflection import build_messages, cibles_aller_voir, parse_reflection
from didier_vision.ai.reflection_policy import AttenteJeu, Job
from theatre_contrats import corps_etat, impro
from theatre_contrats.objets import Objet, Tableau

from .test_geste_scenariste import (GESTE, PALETTE, corps, demande, envois, joue, msg, pret,  # noqa: F401 - fixture
                                    repond, revient)
from .test_impro_reflexion import ALLUMEE, ETEINTE, _etat, noeud  # noqa: F401 - fixture dont `pret` dépend
from .test_verificateur import reflection_node  # noqa: F401 - fixture dont `noeud` dépend


def objet(nom="banc", distance_m=6.0, **champs):
    return Objet(**{**dict(id="carte/" + nom, nom=nom, desc="", distance_m=distance_m, azimut_deg=0.0, cote="devant",
                           sources=("carte",), vu_il_y_a_s=None, en_vue=True, tour=False, atteignable=distance_m <= 10.0),
                    **champs})


# ---------------------------------------------------------------- où il peut aller
def test_les_cibles_les_objets_ou_il_peut_aller_puis_la_personne():
    t = Tableau((objet("table", 1.0), objet("banc"), objet("banc", 7.0, id="carte/banc2"), objet("flaque", 9.0), objet("grue", 25.0)))
    assert cibles_aller_voir(t, False) == ("banc", "flaque")
    assert cibles_aller_voir(t, True) == ("banc", "flaque", "personne")


@pytest.mark.parametrize("tableau", [None, Tableau(()), Tableau((objet("grue", 25.0), objet("table", 1.0)))])
def test_aucun_objet_ou_aller_rien_d_offert_meme_avec_quelqu_un(tableau):
    assert cibles_aller_voir(tableau, True) == ()


# ---------------------------------------------------------------- le prompt
BLOC_ATTENDU = """\
Ton corps sait aussi ALLER VOIR de près : "action": "aller_voir" avec "cible", un nom exact pris dans « Où il peut aller ». Même exception que "jouer", et elle ne vaut que pour "cible".
- C'est RARE, et cela coûte : il quitte sa route, il avance lentement, et il ne dit rien de lui-même avant d'être arrivé. Seulement quand quelque chose l'attire là-bas pour de bon : on l'y appelle, on vient de lui en parler. Sinon "jouer", "parler" ou "rien".
- "direction" est ce qu'il dira une fois ARRIVÉ devant, jamais qu'il y va. "direction": null = il y va sans rien dire."""


def messages(**k):
    return build_messages([], "x", "y", None, None, None, partner="David", destination="le paradis",
                          palette={"visage": {"joie": "il rit"}}, **k)


def test_le_prompt_offert():
    sans, avec = messages(), messages(cibles=("banc", "personne"))
    assert avec[0]["content"].endswith("\n\n" + BLOC_ATTENDU)
    assert avec[0]["content"].count(
        '"action": "parler" ou "s_arreter" ou "jouer" ou "aller_voir" ou "rien", "cible": "<un nom exact de « Où il peut '
        'aller »>" ou null, "geste": {"desc": ') == 1
    lignes = avec[1]["content"].split("\n")
    assert lignes[lignes.index('- visage : "joie" (il rit)') + 1:][:2] == ['Où il peut aller : "banc" ; "personne".', ""]
    assert avec[1]["content"].replace('\nOù il peut aller : "banc" ; "personne".', "") == sans[1]["content"]


def test_pas_offert_le_prompt_du_jeu_a_l_octet():
    assert messages(cibles=()) == messages()
    assert "aller_voir" not in str(messages()) and "Où il peut aller" not in str(messages())


# ---------------------------------------------------------------- la lecture
def lire(cible, cibles=("banc", "personne"), jeu=True, **champs):
    r = parse_reflection(json.dumps({"direction": "Il le salue.", "action": "aller_voir", "cible": cible, **champs}), jeu, cibles)
    return r.action, r.cible, r.direction, r.cible_rejetee


def test_contrat():
    assert reflection.ACTION_ALLER == impro.PROPOSITION_ALLER_VOIR == "aller_voir"


@pytest.mark.parametrize("cible", ["banc", "personne", " banc "])
def test_une_cible_donnee(cible):
    assert lire(cible) == ("aller_voir", cible.strip(), "Il le salue.", False)


@pytest.mark.parametrize("cible", [None, "", "grue", "Banc", 3, ["banc"], {"nom": "banc"}])
def test_cible_absente_ou_hors_de_la_liste_lue_rien_direction_fermee(cible):
    assert lire(cible) == ("rien", None, None, True)


def test_pas_offert_une_valeur_hors_liste_comme_une_autre():
    assert lire("banc", cibles=()) == ("rien", None, "Il le salue.", False)


def test_une_autre_action_ne_porte_pas_de_cible():
    assert lire("banc", action="parler") == ("parler", None, "Il le salue.", False)
    assert lire("banc", action="jouer", geste=GESTE) == ("jouer", None, "Il le salue.", False)


# ---------------------------------------------------------------- AttenteJeu
def geste(etat, n=100, raison=None):
    return corps_etat.Geste({"cmd": "aller_voir", "objet": "banc", "n": n}, etat, raison)


def attente(parti=None):
    a = AttenteJeu(100)
    a.proposer("Salue-le.", None, "il est seul", 10.0, trajet=True)
    if parti:
        assert a.recevoir_trajet(geste("en_cours"), parti) is None
    return a


def test_servi_a_l_arrivee_une_seule_fois():
    a = attente(10.1)
    assert a.recevoir_trajet(geste("en_cours"), 300.0) is None and a.en_attente(300.0)
    g = a.recevoir_trajet(geste("arrive"), 301.0)
    assert (g.n, g.direction, g.raison, g.trajet) == (100, "Salue-le.", "il est seul", True)
    assert a.recevoir_trajet(geste("arrive"), 303.0) is None
    assert a.offrable(301.0) and a.joues(301.0) == []       # un trajet n'est pas un geste joué


@pytest.mark.parametrize("reste_m, servie", [(3.6, False), (0.1, False), (0.0, True), (None, True)])
def test_arrive_au_bord_du_chemin_il_n_est_pas_devant_direction_fermee(reste_m, servie):
    a = attente(10.1)
    assert (a.recevoir_trajet(replace(geste("arrive"), reste_m=reste_m), 20.0) is not None) is servie
    assert not a.en_attente(20.0) and a.offrable(20.0)      # il y est allé : ce n'est pas un refus


def test_en_cours_a_pu_se_perdre():
    assert attente().recevoir_trajet(geste("arrive"), 12.0).n == 100


def test_480_s_depuis_en_cours_redit_ne_repousse_pas():
    a = attente(10.5)
    a.recevoir_trajet(geste("en_cours"), 400.0)
    assert a.en_attente(490.4) and not a.en_attente(490.5)
    assert a.offrable(490.5)                                # il y est allé : ce n'est pas un refus


def test_silence_5_s_vaut_refus():
    a = attente()
    assert a.en_attente(14.9) and not a.en_attente(15.0)
    assert not a.offrable(34.9) and a.offrable(35.0)


def test_un_geste_sans_reponse_n_est_pas_un_refus():
    a = AttenteJeu(100)
    a.proposer(None, None, "", 10.0)
    assert a.offrable(15.0)


def test_refuse_par_le_regisseur_ferme_avec_la_pause():
    a = attente(10.1)
    assert a.recevoir_trajet(geste("refuse", raison="obstacle"), 11.0) is None
    assert not a.en_attente(11.0) and not a.offrable(30.9) and a.offrable(31.0)


def test_abandonne_ferme_sans_pause():
    a = attente(10.1)
    assert a.recevoir_trajet(geste("abandonne", raison="stalled"), 20.0) is None
    assert not a.en_attente(20.0) and a.offrable(20.0)


AUTRES = {"autre_numero": geste("arrive", n=99), "sans_numero": corps_etat.Geste({"cmd": "avancer"}, "arrive"),
          "demande_en_texte": corps_etat.Geste("avancer", "arrive"), "plus_de_geste": None}


@pytest.mark.parametrize("cas", AUTRES)
def test_un_autre_geste_avant_le_depart_n_est_pas_sa_reponse_apres_il_a_ete_remplace(cas):
    a = attente()
    assert a.recevoir_trajet(AUTRES[cas], 10.1) is None and a.en_attente(10.1)
    a = attente(10.1)
    assert a.recevoir_trajet(AUTRES[cas], 20.0) is None and not a.en_attente(20.0)


def test_le_trajet_suivant_repart_de_zero():
    a = attente(10.1)
    a.recevoir_trajet(geste("arrive"), 20.0)
    a.proposer(None, None, "", 100.0, trajet=True)
    assert a.recevoir_trajet(geste("arrive"), 100.1) is None and a.en_attente(100.1)    # l'arrivée d'avant, redite
    assert not a.en_attente(105.0) and not a.offrable(124.9)


def test_chacun_sa_reponse():
    a = AttenteJeu(100)
    a.proposer("Un geste.", None, "", 10.0)
    assert a.recevoir_trajet(geste("arrive"), 10.1) is None and a.en_attente(10.1)
    a = attente(10.1)
    assert a.recevoir(None, 10.2) is None and a.en_attente(10.2)


# ---------------------------------------------------------------- le nœud
def voit(n, *objets, age=0.0):
    n._tableau = (Tableau(objets or (objet(), objet("table", 1.0))), time.monotonic() - age)


def offertes(n, deep=False):
    n._deep = types.SimpleNamespace(take=lambda: ("Que faire ?", False))
    return n._snapshot(time.monotonic(), Job(deep=deep, reason="david"))["cibles"]


def quelqu_un(n, age=0.0):
    n._board.update_person(0.0, 0.3, 0.9, time.monotonic() - age)


def test_offert_avec_le_jeu_et_la_personne_si_elle_est_en_vue(pret):  # noqa: F811
    voit(pret)
    assert offertes(pret) == ("banc",)
    quelqu_un(pret)
    assert offertes(pret) == ("banc", "personne")
    quelqu_un(pret, age=2.1)
    assert offertes(pret) == ("banc",)


@pytest.mark.parametrize("gene", [
    lambda n: _etat(n, ETEINTE), lambda n: n._on_route_state(msg("goto")), lambda n: corps(n, "david_stop_voix"),
    lambda n: n._attente.proposer(None, None, "", time.monotonic()), lambda n: n._on_palette(msg("{}")),
    lambda n: voit(n, objet("grue", 25.0)), lambda n: voit(n, age=60.0),
], ids=["impro_eteinte", "goto", "stop_de_david", "en_attente", "sans_palette", "rien_a_portee", "tableau_perime"])
def test_pas_offert(pret, gene):  # noqa: F811
    voit(pret)
    quelqu_un(pret)
    gene(pret)
    assert offertes(pret) == ()


def test_pas_offert_a_une_demande_profonde(pret):  # noqa: F811
    voit(pret)
    assert offertes(pret, deep=True) == ()


def test_l_appel_et_le_lecteur_ont_les_memes_cibles(pret):  # noqa: F811
    appels = []
    pret._partner, pret._destination, pret._camera_is_partner, pret._camera_source = "David", "le paradis", False, "webcam"
    pret._reflector = types.SimpleNamespace(reflect=lambda messages, jeu=False, cibles=(): appels.append(
        ([li for li in messages[1]["content"].split("\n") if "peut aller" in li], jeu, cibles)))
    voit(pret)
    for route in ("on", "goto"):
        pret._on_route_state(msg(route))
        job = Job(False, "david")
        jeton = pret._flights.start(job)
        pret._run_job(job, dict(pret._snapshot(time.monotonic(), job), flight_token=jeton))
    assert appels == [(['Où il peut aller : "banc".'], True, ("banc",)), ([], False, ())]


def va(n, **champs):
    revient(n, **{**dict(situation="Le banc est seul.", direction="Salue-le.", action="aller_voir", cible="banc", raison="seul"),
                  **champs})


def trajet(n, etat, numero=100):
    n._on_corps_etat(msg(corps_etat.encoder(replace(corps_etat.INCONNU, geste=geste(etat, numero)), 1)))


def test_il_y_va_d_abord_il_parle_a_l_arrivee(pret):  # noqa: F811
    va(pret)
    assert envois(pret) == ([{"quoi": "aller_voir", "cible": "banc", "pourquoi": "seul", "n": 100}], [])
    trajet(pret, "en_cours")
    assert envois(pret)[1] == [] and pret._directions.ouverte is None
    trajet(pret, "arrive")
    trajet(pret, "arrive")
    assert [(m["direction"], m["raison"]) for m in envois(pret)[1]] == [("Salue-le.", "seul")]
    assert pret._directions.ouverte == 1 and "Salue-le." in pret._board.compose(time.monotonic(), "")


def test_arrive_a_3_6_m_du_banc_rien_n_est_dit(pret):  # noqa: F811
    va(pret)
    trajet(pret, "en_cours")
    pret._on_corps_etat(msg(corps_etat.encoder(replace(corps_etat.INCONNU, geste=replace(geste("arrive"), reste_m=3.6)), 1)))
    trajet(pret, "arrive")
    assert envois(pret)[1] == [] and pret._directions.ouverte is None


def test_a_l_arrivee_l_objet_est_relu(pret):  # noqa: F811
    """Au départ le banc était à 6 m."""
    va(pret, objet="banc", tableau=Tableau((objet(),)))
    voit(pret, objet("banc", 1.2))
    trajet(pret, "arrive")
    assert envois(pret)[1][0]["direction"] == (
        "Salue-le. (banc, à 1 m : tu sais qu'il est là, sans l'avoir vu de tes yeux ; tu ne le vois pas, et lui ne te "
        "regarde pas.)")


def test_a_l_arrivee_tableau_perime_rien_n_est_dit_de_l_objet(pret):  # noqa: F811
    va(pret, objet="banc", tableau=Tableau((objet(),)))
    voit(pret, age=60.0)
    trajet(pret, "arrive")
    assert envois(pret)[1][0]["direction"] == "Salue-le."


@pytest.mark.parametrize("etat", ["refuse", "abandonne"])
def test_refuse_ou_abandonne_rien_n_est_dit(pret, etat):  # noqa: F811
    va(pret)
    trajet(pret, "en_cours")
    trajet(pret, etat)
    trajet(pret, "arrive")
    assert envois(pret)[1] == [] and pret._directions.ouverte is None


@pytest.mark.parametrize("evenement", [
    lambda n: n._on_transcript(msg('{"role": "david", "text": "Tu vas où ?"}')), lambda n: _etat(n, ETEINTE),
    lambda n: n._on_persona_state(msg("naif")), lambda n: demande(n), lambda n: trajet(n, "en_cours", 99),
], ids=["david_parle", "stop_impro", "autre_personnage", "demande_profonde", "autre_geste"])
def test_ce_qui_ferme_la_direction_avant_l_arrivee(pret, evenement):  # noqa: F811
    pret._persona = "bougon"
    va(pret, persona="bougon")
    trajet(pret, "en_cours")
    evenement(pret)
    _etat(pret, ALLUMEE)
    trajet(pret, "arrive")
    assert envois(pret)[1] == []


def test_pendant_le_trajet_une_reflexion_ordinaire_ne_fait_ni_parler_ni_jouer(pret):  # noqa: F811
    va(pret)
    trajet(pret, "en_cours")
    pret._last_spontaneous_s = pret._attente.dernier_depart = None
    joue(pret)
    joue(pret, action="parler", geste=None)
    assert len(envois(pret)[0]) == 1 and envois(pret)[1] == []


@pytest.mark.parametrize("gene", [lambda n: _etat(n, ETEINTE), lambda n: setattr(n, "_chat_state", "speaking")],
                         ids=["impro_eteinte_pendant_l_appel", "il_parle"])
def test_pas_envoye(pret, gene):  # noqa: F811
    gene(pret)
    va(pret)
    assert envois(pret) == ([], []) and not pret._attente.en_attente(time.monotonic())


def test_un_geste_garde_sa_reponse(pret):  # noqa: F811
    joue(pret)
    trajet(pret, "arrive")
    assert envois(pret)[1] == []
    repond(pret, "fini")
    assert len(envois(pret)[1]) == 1
