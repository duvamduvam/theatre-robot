"""Durée d'un geste long (séance du 29/11) — instants GRAVÉS (ticks de 0,1 s, réglages réels :
deplacement_max 70 s, deplacement_plafond 480 s).

Séance : « on peut regarder comment il est derrière ? » -> tour du banc accepté ; le sélecteur l'a
déclaré « c'est fini » à 70 s (échéance d'une étape) alors que la route l'a roulé jusqu'à 130 s
(14 m) : tête et roues en désaccord pendant une minute. Tant que la route roule le geste, c'est
SA fin (route_goto_result, bornée par goto.py) qui compte.

Mutation (doit rougir) : la garde « route en goto » retirée de la boucle d'échéance ->
test_tour_de_130_s_finit_a_larrivee_de_la_route.
"""
from conftest import fabriquer

from test_reponse_bouche import bouche, jouer_regisseur
from test_selecteur import journal, marche

TOUR_BANC = {"cmd": "tour_de", "objet": "banc", "sens": "gauche"}
ARRIVEE = {"name": "tour de banc", "result": "arrived", "reason": "arrived", "travelled": 14.16}


def accepte(demande):
    return {"demande": demande, "effect": "accepted", "reason": None, "name": "tour de banc",
            "source": "director"}


def route(etat):
    return lambda s, t: s.sur_route_state(etat, t)


def arrivee(s, t):
    s.sur_route_state("arrived", t)
    s.sur_goto_result(ARRIVEE, t)


def fins(out):
    return [(t, p["pourquoi"]) for t, p in journal(out, "fin")]


def test_tour_de_130_s_finit_a_larrivee_de_la_route():
    out = jouer_regisseur(fabriquer(pools={}), 140.0,
                          [(0.0, marche), (1.0, bouche(TOUR_BANC)), (1.2, route("goto")), (131.0, arrivee)],
                          accepte)
    assert fins(out) == [(131.0, "faire ce qu'il a dit (faire le tour de « banc ») : il est arrivé")]


def test_route_muette_le_plafond_finit_le_geste():
    out = jouer_regisseur(fabriquer(pools={}), 490.0,
                          [(0.0, marche), (1.0, bouche(TOUR_BANC)), (1.2, route("goto"))], accepte)
    assert fins(out) == [(481.0, "faire ce qu'il a dit (faire le tour de « banc ») : c'est fini")]


def test_route_qui_ne_roule_plus_lecheance_dune_etape_vaut():
    out = jouer_regisseur(fabriquer(pools={}), 80.0,
                          [(0.0, marche), (1.0, bouche(TOUR_BANC)), (1.2, route("goto")), (30.0, route("off"))],
                          accepte)
    assert fins(out) == [(71.0, "faire ce qu'il a dit (faire le tour de « banc ») : c'est fini")]
