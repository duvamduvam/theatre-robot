"""T160 (séance du 25/12, 10:10:08) : route_driver tué pendant « avancer 3 m ». Aucun
route_goto_result n'arrive ; sa renaissance (cause latchée « boot ») doit finir le geste.

Instants GRAVÉS (ticks de 0,1 s). Mutations (doivent rougir) :
  - « boot » ignoré -> test_boot_en_plein_geste_l_abandonne_tout_de_suite
  - reprise laissée armée -> test_il_ne_repart_pas_seul_mais_au_go_de_david
  - garde « accusé » retirée -> test_geste_pas_encore_accuse_garde_sa_reponse
"""
from conftest import fabriquer

from test_corps_etat_jeu import AVANCER, corps, jouer_corps, scene
from test_reponse_bouche import bouche
from test_selecteur import GO_DAVID, GO_DIDIER, journal, moves

ACCEPTE = {"source": "director", "effect": "accepted", "name": "avancer", "demande": AVANCER}


def accepte(s, t):
    s.sur_move_reply(ACCEPTE, t)
    s.sur_route_state("goto", t)


def boot(s, t):
    s.sur_route_cause("boot", t)       # route_driver publie la cause AVANT l'état
    s.sur_route_state("off", t)


def jouer(evenements, t1=20.0):
    return jouer_corps(fabriquer(pools={}), 0.0, t1, [(0.0, scene), (1.0, bouche(AVANCER))] + evenements)


def test_boot_en_plein_geste_l_abandonne_tout_de_suite():
    out = jouer([(1.1, accepte), (4.0, boot)])
    avant = [e for t, e in corps(out) if t < 4.0][-1]
    apres = [e for t, e in corps(out) if t >= 4.0][0]
    assert avant["geste"]["etat"] == "en_cours"
    assert (apres["geste"]["etat"], apres["geste"]["raison"]) == ("abandonne", "corps_indisponible")
    assert apres["marche"] == "arrete"
    assert "ton corps redémarrait" in apres["phrase"]
    assert "plein geste" not in apres["phrase"]
    assert [t for t, _ in journal(out, "fin")] == [4.0]


def test_il_ne_repart_pas_seul_mais_au_go_de_david():
    out = jouer([(1.1, accepte), (4.0, boot), (90.0, bouche("go"))], t1=95.0)
    assert GO_DIDIER not in [m for _, m in moves(out)]
    assert [t for t, m in moves(out) if m == GO_DAVID] == [90.0]


def test_geste_pas_encore_accuse_garde_sa_reponse():
    out = jouer([(1.1, lambda s, t: s.sur_route_cause("boot", t)), (1.2, accepte)], t1=5.0)
    assert journal(out, "fin") == []
    assert corps(out)[-1][1]["geste"]["etat"] == "en_cours"


def test_boot_hors_geste_ne_change_rien():
    out = jouer_corps(fabriquer(pools={}), 0.0, 5.0, [
        (0.0, scene), (2.0, lambda s, t: s.sur_route_cause("boot", t))])
    assert journal(out, "fin") == [] and journal(out, "reprise_annulee") == []
