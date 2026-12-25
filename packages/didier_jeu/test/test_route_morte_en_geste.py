"""T160 (séance du 25/12, 10:10:08) : route_driver tué pendant « avancer 3 m ». Aucun
route_goto_result n'arrive ; sa renaissance (cause latchée « boot ») doit finir le geste.

Instants GRAVÉS (ticks de 0,1 s). Mutations (doivent rougir) :
  - « boot » ignoré -> test_boot_en_plein_geste_l_abandonne_tout_de_suite
  - reprise laissée armée -> test_il_ne_repart_pas_seul_mais_au_go_de_david
  - `Manoeuvre._roulait` posé sans attendre « goto » -> test_geste_neuf_accepte_avant_un_boot_tardif_reste_en_cours
  - route en « goto » non regardée -> test_boot_tardif_pendant_un_geste_neuf_qui_roule
  - reprise de la lubie laissée armée -> test_pilote_mort_pendant_le_pivot_d_une_lubie
"""
import pytest

from conftest import fabriquer

from test_corps_etat_jeu import AVANCER, corps, jouer_corps, scene
from test_reponse_bouche import bouche
from test_selecteur import GO_DAVID, GO_DIDIER, PIVOT_LUBIE, _poi, journal, moves, reponse_pivot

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


def test_etat_recu_avant_la_cause_abandonne_aussi():
    # Deux topics : rien n'ordonne « off » et « boot » à l'arrivée.
    out = jouer([(1.1, accepte), (4.0, lambda s, t: s.sur_route_state("off", t)),
                 (4.3, lambda s, t: s.sur_route_cause("boot", t))], t1=60.0)
    assert [t for t, _ in journal(out, "fin")] == [4.3]
    assert GO_DIDIER not in [m for _, m in moves(out)]


def test_geste_neuf_accepte_avant_un_boot_tardif_reste_en_cours():
    # Le régisseur a vu le boot avant nous et accepté : « goto » pas encore reçu.
    out = jouer([(1.1, lambda s, t: s.sur_move_reply(ACCEPTE, t)), (1.2, boot),
                 (1.3, lambda s, t: s.sur_route_state("goto", t))], t1=5.0)
    assert journal(out, "fin") == []
    assert corps(out)[-1][1]["geste"]["etat"] == "en_cours"


def test_boot_tardif_pendant_un_geste_neuf_qui_roule():
    # Relecture Fable M1 : le geste roule, le vieux « boot » arrive après ; il arrive et repart seul.
    def arrive(s, t):
        s.sur_goto_result({"name": "avancer", "result": "arrived", "reason": "arrived", "travelled": 1.0}, t)
        s.sur_route_state("arrived", t)
    out = jouer([(1.1, accepte), (1.3, lambda s, t: s.sur_route_cause("boot", t)), (6.0, arrive)], t1=60.0)
    assert [(t, p["pourquoi"].split(" : ")[-1]) for t, p in journal(out, "fin")] == [(6.0, "il est arrivé")]
    assert [m for _, m in moves(out)][-1] == GO_DIDIER


def test_boot_tardif_puis_etat_arrive_avant_l_issue():
    # Contre-relecture N1 : « arrived » reçu avant l'issue ne vaut pas une mort.
    out = jouer([(1.1, accepte), (1.3, lambda s, t: s.sur_route_cause("boot", t)),
                 (6.0, lambda s, t: s.sur_route_state("arrived", t)),
                 (6.1, lambda s, t: s.sur_goto_result({"name": "avancer", "result": "arrived", "travelled": 1.0}, t))])
    assert [(t, p["pourquoi"].split(" : ")[-1]) for t, p in journal(out, "fin")] == [(6.1, "il est arrivé")]


def test_issue_d_un_ordre_anterieur_ne_cache_pas_la_mort():
    # Contre-relecture N2.
    vieille = {"name": "elephant", "result": "aborted", "reason": "goto_suivant"}
    out = jouer([(1.1, accepte), (1.5, lambda s, t: s.sur_goto_result(vieille, t)), (4.0, boot)])
    assert [t for t, _ in journal(out, "fin")] == [4.0]


def test_david_remet_la_route_avant_que_le_boot_arrive():
    # Contre-relecture N3.
    out = jouer([(1.1, accepte), (4.0, lambda s, t: s.sur_route_state("on", t)),
                 (4.2, lambda s, t: s.sur_route_cause("boot", t))])
    assert [t for t, _ in journal(out, "fin")] == [4.2]


def test_boot_apres_une_issue_dite_garde_la_reprise():
    # Le geste a échoué et l'a DIT ; un redémarrage plus tard n'est pas une mort en manœuvre.
    def cale(s, t):
        s.sur_goto_result({"name": "avancer", "result": "aborted", "reason": "stalled"}, t)
        s.sur_route_state("off", t)
    out = jouer([(1.1, accepte), (4.0, cale), (6.0, boot)], t1=60.0)
    assert GO_DIDIER in [m for _, m in moves(out)]


@pytest.mark.parametrize("instant", [5.0, 6.0])
def test_pilote_mort_pendant_le_pivot_d_une_lubie(instant):
    # Relecture Fable M2 : la reprise de la lubie rallumait la route sans David à 21,4 s.
    out = jouer_corps(fabriquer(pools={}), 0.0, 60.0, [
        (0.0, scene), (1.0, _poi("anneaux")), (4.4, reponse_pivot("anneaux")),
        (4.5, lambda s, t: s.sur_route_state("goto", t)), (instant, boot)])
    assert PIVOT_LUBIE("anneaux") in [m for _, m in moves(out)]
    assert GO_DIDIER not in [m for _, m in moves(out)]
    assert [t for t, _ in journal(out, "reprise_annulee")] == [instant]


def test_boot_hors_geste_ne_change_rien():
    out = jouer_corps(fabriquer(pools={}), 0.0, 5.0, [
        (0.0, scene), (2.0, lambda s, t: s.sur_route_cause("boot", t))])
    assert journal(out, "fin") == [] and journal(out, "reprise_annulee") == []
