"""Approche PAR ÉTAPES d'un objet lointain (S4-d suite, 10/12 ; étude S4 §10) — valeurs GRAVÉES.

Séance du 09/12 (point 3) : « rapproche-toi » du banc à ~22 m était refusé « pas_ici » et la bouche
disait « trop loin ». Décision du soir : plus de refus a priori — Didier y va par étapes d'au plus
10 m (objets.ETAPE_MAX_M) et RÉÉVALUE à chaque arrêt. Le sélecteur reste seul décideur du corps :
chaque étape est un « aller voir » ordinaire au régisseur (marqué `etape`), mêmes bornes.

Scène : Didier en (14, 0) cap +x, le banc de la carte à 22,3 m devant (par_etapes). Ticks de 0,1 s,
réglages réels. Le régisseur et l'écrivain du tableau sont joués à la main (instants gravés).

Mutants vérifiés à la main (10/12), chacun rougit :
  - _hors_atteinte ignore par_etapes (refus « pas_ici » gardé)    -> test_banc_a_22_m_par_etapes_jusqu_a_l_arrivee
  - « accepted » sans par_etapes                                  -> test_banc_a_22_m_par_etapes_jusqu_a_l_arrivee
  - réévaluation retirée (étape suivante sans relire le tableau)  -> test_reevaluation_objet_perdu, _repere_robot
  - garde de progrès retirée / borne 1 m changée                  -> test_sans_progres_arrete_la_suite
  - ETAPES_MAX non vérifié                                        -> test_nombre_d_etapes_borne
  - durée totale non vérifiée                                     -> test_duree_totale_bornee
  - verrou / corps sûr / superviseur non relus entre deux étapes  -> test_route_coupee_par_david_entre_deux_etapes,
                                                                     test_corps_sur_verrouille_entre_deux_etapes,
                                                                     test_superviseur_parti_entre_deux_etapes
  - suite suspendue par un stop de Didier (R4) et rejouée         -> test_stop_de_didier_coupe_la_suite_sans_reprise
  - `derniere` absent lu comme « pas la dernière »                -> test_derniere_non_dite_vaut_derniere
  - ré-émission R4 qui lance une suite                            -> test_reemission_r4_ne_lance_jamais_une_suite
Relecture Fable T115 (10/12), mutants vérifiés à la main, chacun rougit :
  - raison du régisseur NON préfixée (point 1 : la bouche poursuivait sa tâche)
                                       -> test_etape_abandonnee_par_la_route_ferme_la_tache_de_la_bouche,
                                          test_regisseur_refuse_une_etape_abandon_avec_le_parcouru
  - reprise armée après la suite (point 3, _finir / _armer_reprise sans loin_de_sa_route)
                                       -> test_arrivee_finale_aucune_reprise_vers_la_route,
                                          test_stop_de_didier_coupe_la_suite_sans_reprise,
                                          test_regarde_pendant_une_etape_coupe_la_suite_sans_reprise
  - loin_de_sa_route jamais levé       -> test_route_revenue_a_on_la_reprise_revient
  - reprise d'avant la suite gardée    -> test_reprise_armee_avant_la_suite_tombe
  - `derniere` absent lu comme arrivée -> test_derniere_non_dite_abandon_jamais_arrive
"""
import pytest

from conftest import fabriquer

from theatre_contrats import corps_etat
from theatre_contrats.objets import Objet, Tableau

from test_selecteur import (GO_DAVID, GO_DIDIER, PIVOT_LUBIE, STOP_DAVID, STOP_DIDIER, _poi, jouer, journal,
                            marche, moves)
from test_corps_etat_jeu import ARME, VERROU
from test_reponse_bouche import bouche, reponses

AV = {"cmd": "aller_voir", "objet": "le banc", "id": "carte/banc", "origine": "david", "n": 7}


def banc(distance, **champs):
    """Le banc de la carte vu de Didier à `distance` (l'écrivain : par_etapes au-delà de 10 m)."""
    loin = distance > 10.0
    return Objet(id="carte/banc", nom="banc", alias=("banc",), x=36.2, y=2.496, distance_m=distance,
                 azimut_deg=6.4, cote="devant", tour=True, atteignable=not loin, par_etapes=loin,
                 **champs)


def tableau(*objets):
    return lambda s, t: s.sur_tableau(Tableau(objets), t)


def scene(s, t):
    s.sur_seance({"seance": "en_cours", "arret_vocal": False}, t)
    s.sur_route_state("on", t)
    s.sur_corps_sur(ARME, t)
    s.sur_tableau(Tableau((banc(22.3),)), t)


def etape(rang):
    return dict(AV, etape=rang)


def accepte(rang, derniere=False):
    """Le régisseur accepte l'étape `rang` (et dit si elle finit devant l'objet), la route roule."""
    def f(s, t):
        rep = {"demande": etape(rang), "effect": "accepted", "reason": None, "name": "banc",
               "source": "director"}
        if derniere is not None:
            rep["derniere"] = derniere
        s.sur_move_reply(rep, t)
        s.sur_route_state("goto", t)
    return f


def arrive(parcouru, result="arrived", reason=None):
    def f(s, t):
        s.sur_route_state("off", t)
        s.sur_goto_result({"name": "banc", "result": result, "reason": reason, "travelled": parcouru}, t)
    return f


def geste(s):
    g = s.geste_corps
    return {k: g[k] for k in ("demande", "etat", "raison", "parcouru_m")}


DEBUT = [(0.0, scene), (1.0, bouche(AV)), (1.1, accepte(1))]


def test_banc_a_22_m_par_etapes_jusqu_a_l_arrivee():
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 40.0, DEBUT + [
        (20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2, derniere=True)),
        (30.0, tableau(banc(2.5))), (30.0, arrive(9.8))])
    # La bouche apprend tout de suite que c'est loin et que le corps y va (jamais « trop loin »).
    assert reponses(out) == [(1.0, {"demande": AV, "effect": "accepted", "reason": None, "source": "jeu",
                                    "distance_m": 22.3, "par_etapes": True})]
    # Deux étapes, la 2e après la relecture du tableau ; rien après la dernière.
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2))]
    # Le geste suivi par la bouche est SA demande, du début à la fin (parcours cumulé).
    assert geste(s) == {"demande": AV, "etat": "arrive", "raison": None, "parcouru_m": 19.8}
    assert [p["pourquoi"] for _, p in journal(out, "approche")] == [
        "« banc » est à 22 m devant toi, au-delà de 10 m : il y va par étapes d'au plus 10 m, "
        "et regarde où il en est à chaque arrêt",
        "étape 1 finie : « banc » est à 12 m devant toi, il repart vers lui (étape 2)"]


def test_tour_d_un_objet_lointain_toujours_refuse():
    tour = {"cmd": "tour_de", "objet": "banc", "id": "carte/banc", "sens": "gauche", "origine": "david"}
    out = jouer(fabriquer(pools={}), 0.0, 3.0, [(0.0, scene), (1.0, bouche(tour))])
    assert moves(out) == []
    assert reponses(out)[0][1]["reason"] == "pas_ici"


def _abandon_apres_etape_1(evenements, t1=25.0, surcharges=None):
    s = fabriquer(surcharges, pools={})
    out = jouer(s, 0.0, t1, DEBUT + evenements)
    return s, out


def test_reevaluation_objet_perdu():
    """Le banc a disparu du tableau (vu, non revu) : pas d'étape 2, geste abandonné « objet_perdu »."""
    s, out = _abandon_apres_etape_1([(20.0, tableau()), (20.0, arrive(10.0))])
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s) == {"demande": AV, "etat": "abandonne", "raison": "objet_perdu", "parcouru_m": 10.0}


def test_reevaluation_repere_robot_jamais_une_cible():
    """Un objet vu en repère `robot` (sans odométrie) n'est jamais atteignable ni par_etapes
    (l'écrivain) : la suite s'arrête là."""
    vu = Objet(id="carte/banc", nom="banc", sources=("vu",), repere="robot", x=12.0, y=0.0, distance_m=12.0,
               azimut_deg=0.0, cote="devant", en_vue=True)
    s, out = _abandon_apres_etape_1([(20.0, tableau(vu)), (20.0, arrive(10.0))])
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s)["raison"] == "objet_perdu"


def test_sans_progres_arrete_la_suite():
    """Après l'étape 1, le banc n'est qu'à 0,9 m plus près (< 1 m) : la suite s'arrête."""
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(21.4))), (20.0, arrive(0.9))])
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s)["raison"] == "sans_progres"
    # Exactement 1 m : elle continue.
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(21.3))), (20.0, arrive(1.0)), (20.1, accepte(2))])
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2))]


def test_nombre_d_etapes_borne():
    """40 m, le régisseur ne dit jamais « dernière » : 5 étapes (ETAPES_MAX) et pas une de plus."""
    evs = [(0.0, scene), (0.0, tableau(banc(40.0))), (1.0, bouche(AV)), (1.1, accepte(1))]
    for k in range(1, 6):
        t = 10.0 * k
        evs += [(t, tableau(banc(40.0 - 5.0 * k))), (t, arrive(5.0))] + ([(t + 0.1, accepte(k + 1))] if k < 5 else [])
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 70.0, evs)
    assert moves(out) == [(1.0, etape(1))] + [(10.0 * k, etape(k + 1)) for k in range(1, 5)]
    assert geste(s) == {"demande": AV, "etat": "abandonne", "raison": "etapes_max", "parcouru_m": 25.0}


def test_duree_totale_bornee():
    """Des étapes lentes : aucune ne part plus de 300 s après le début (1,0 s) de la suite."""
    evs = [(0.0, scene), (0.0, tableau(banc(39.0))), (1.0, bouche(AV)), (1.1, accepte(1)),
           (150.0, tableau(banc(29.0))), (150.0, arrive(10.0)), (150.1, accepte(2)),
           (301.0, tableau(banc(19.0))), (301.0, arrive(10.0))]
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 305.0, evs)
    assert moves(out) == [(1.0, etape(1)), (150.0, etape(2))]
    assert geste(s)["raison"] == "etapes_duree"
    # 300 s moins un dixième : l'étape 3 part.
    evs[-2:] = [(300.9, tableau(banc(19.0))), (300.9, arrive(10.0)), (301.0, accepte(3))]
    out = jouer(fabriquer(pools={}), 0.0, 305.0, evs)
    assert moves(out)[-1] == (300.9, etape(3))


def test_route_coupee_par_david_entre_deux_etapes():
    s, out = _abandon_apres_etape_1([(15.0, lambda s, t: s.sur_route_cause("cmd", t)),
                                     (20.0, tableau(banc(12.3))), (20.0, arrive(10.0))])
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s)["raison"] == "arrete"


def test_corps_sur_verrouille_entre_deux_etapes():
    s, out = _abandon_apres_etape_1([(15.0, lambda s, t: s.sur_corps_sur(VERROU, t)),
                                     (20.0, tableau(banc(12.3))), (20.0, arrive(10.0))])
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s)["raison"] == "corps_sur"


def test_superviseur_parti_entre_deux_etapes():
    present = lambda s, t: s.sur_console({"presence": True}, t)            # noqa: E731
    battements = [(k / 2, present) for k in range(0, 30)]                  # jusqu'à 14,5 s, puis plus rien
    s, out = _abandon_apres_etape_1(battements + [(20.0, tableau(banc(12.3))), (20.0, arrive(10.0))],
                                    surcharges={"superviseur.mode": "exigeant"})
    assert moves(out) == [(1.0, etape(1)), (15.6, STOP_DAVID)]      # dernier battement à 14,5 s
    assert geste(s)["raison"] == "sans_superviseur"


def test_stop_de_david_coupe_toute_la_suite():
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2)),
                                     (25.0, bouche(STOP_DAVID)), (25.2, arrive(2.0, "cancelled"))], t1=60.0)
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2)), (25.0, STOP_DAVID)]
    assert geste(s)["etat"] == "abandonne" and geste(s)["raison"] == "annule"


def test_stop_de_didier_coupe_la_suite_sans_reprise():
    """Un stop de Didier pendant une étape coupe la suite : jamais suspendue (R4) ni rejouée, et
    — point 3 de la relecture Fable (décision prudence roues) — AUCUNE reprise de sa route : il est
    loin d'elle, David le relance. (Avant : « go » d'origine didier à 42,1 s.) Une issue « arrived »
    non finale de l'étape coupée, arrivée APRÈS le stop, ne relance rien."""
    for issue in (arrive(2.0, "cancelled"), arrive(2.0)):
        s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2)),
                                         (25.0, bouche(STOP_DIDIER)), (25.2, issue)], t1=60.0)
        assert moves(out) == [(1.0, etape(1)), (20.0, etape(2)), (25.0, STOP_DIDIER)]
        assert geste(s) == {"demande": AV, "etat": "abandonne", "raison": "annule", "parcouru_m": None}
        assert s.reprise is None
        assert [p["pourquoi"] for _, p in journal(out, "ordre_suspendu")] == [
            "suite d'étapes coupée (aller voir « le banc », étape 2) : jamais reprise seule"]
        assert [p["pourquoi"] for _, p in journal(out, "relais_stop")] == [
            "Didier « stop » → il s'arrête tout de suite, sans verrou ; loin de sa route après une approche "
            "par étapes : il attend le go de David"]


def test_regisseur_refuse_une_etape_abandon_avec_le_parcouru():
    """Refus d'une étape par le régisseur : abandon, raison PRÉFIXÉE (point 1 : « too_far » ou
    « no_pose » nus auraient pu poursuivre la tâche de la bouche), texte de la raison d'origine."""
    for effet in ("no_pose", "too_far"):
        refus = lambda s, t, effet=effet: s.sur_move_reply({"demande": etape(2), "effect": effet,  # noqa: E731
                                                            "reason": None, "name": None, "source": "director"}, t)
        s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, refus)],
                                        t1=60.0)
        assert geste(s) == {"demande": AV, "etat": "abandonne", "raison": f"etape_{effet}", "parcouru_m": 10.0}
        assert moves(out) == [(1.0, etape(1)), (20.0, etape(2))]
    assert corps_etat.raison_dite("etape_no_pose") == "tu ne savais pas où tu étais"
    assert corps_etat.raison_dite("etape_too_far") == "c'est trop loin"


def test_etape_abandonnee_par_la_route_ferme_la_tache_de_la_bouche():
    """Point 1 de la relecture Fable : une étape abandonnée par goto (calage, délai, détour, sortie de
    trajectoire, trop loin) finit la suite avec la raison PRÉFIXÉE — hors des raisons qui poursuivent
    la tâche de la bouche (didier_vision MoveTask.CONTINUE_REASONS : le LLM réémettait « aller voir »,
    ordre neuf, compteurs remis à zéro). Pas d'étape de plus, pas de reprise."""
    for raison in ("stalled", "timeout", "max_travel", "off_track", "too_far"):
        s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(4.0, "aborted", raison))],
                                        t1=60.0)
        assert moves(out) == [(1.0, etape(1))], raison
        assert geste(s) == {"demande": AV, "etat": "abandonne", "raison": f"etape_{raison}", "parcouru_m": 4.0}
        assert s.reprise is None and s.en_cours is None
    assert corps_etat.raison_etape("stalled") == "etape_stalled"
    assert corps_etat.raison_etape(None) == "etape_inconnue"
    assert corps_etat.raison_dite("etape_stalled") == "tu étais bloqué"
    assert corps_etat.raison_dite("etape_off_track") == "tu étais sorti de ta route"


def test_arrivee_finale_aucune_reprise_vers_la_route():
    """Point 3 (décision prudence roues) : arrivé au bout d'une suite, il est loin de sa route — il
    n'y repart JAMAIS seul (avant : « go » d'origine didier après le silence tiré). David le relance."""
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 90.0, DEBUT + [
        (20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2, derniere=True)),
        (30.0, tableau(banc(2.5))), (30.0, arrive(9.8))])
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2))]
    assert geste(s)["etat"] == "arrive" and s.reprise is None and s.loin_de_sa_route
    assert [p["pourquoi"] for _, p in journal(out, "reprise_annulee")] == [
        "geste terminé, loin de sa route après une approche par étapes → il ne repartira pas de lui-même, "
        "David le relance"]


def test_route_revenue_a_on_la_reprise_revient():
    """Le go de David remet la route à « on » : loin_de_sa_route tombe, un stop de Didier ré-arme
    sa reprise comme avant (17,1 s de silence tiré)."""
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 80.0, DEBUT + [
        (20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2, derniere=True)),
        (30.0, tableau(banc(2.5))), (30.0, arrive(9.8)),
        (40.0, bouche(GO_DAVID)), (40.5, lambda s, t: s.sur_route_state("on", t)),
        (50.0, bouche(STOP_DIDIER))])
    assert not s.loin_de_sa_route
    assert [m for t, m in moves(out) if t >= 40.0] == [GO_DAVID, STOP_DIDIER, GO_DIDIER]


def test_reprise_armee_avant_la_suite_tombe():
    """Une reprise déjà armée (stop de Didier) ne survit pas au départ d'une suite (sinon un geste
    qui coupe la suite sans réarmer — ordre de la console — la laisserait partir de loin) : à la fin
    de la suite, aucun « go » de lui-même."""
    s = fabriquer(pools={})
    jouer(s, 0.0, 1.05, [(0.0, scene), (0.5, bouche(STOP_DIDIER)), (1.0, bouche(AV))])
    assert s.reprise is None and s.en_cours is not None
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 60.0, [(0.0, scene), (0.5, bouche(STOP_DIDIER)), (1.0, bouche(AV)), (1.1, accepte(1)),
                               (5.0, tableau(banc(12.3))), (5.0, arrive(10.0, "aborted", "stalled"))])
    assert moves(out) == [(0.5, STOP_DIDIER), (1.0, etape(1))]
    assert s.reprise is None


def test_regarde_pendant_une_etape_coupe_la_suite_sans_reprise():
    """« Regarde » de la bouche pendant une étape : arrêt sans verrou, la suite tombe (« annule »),
    il regarde, et ne repart pas seul (point 3) ; l'issue « arrived » non finale de l'étape coupée,
    arrivée après, ne relance rien."""
    regarde = {"cmd": "pause", "origine": "david", "cote": "gauche"}
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2)),
                                     (25.0, bouche(regarde)), (25.2, arrive(2.0))], t1=60.0)
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2)), (25.0, STOP_DIDIER)]
    assert geste(s)["raison"] == "annule" and s.reprise is None and s.en_cours is None
    assert [p["pourquoi"] for _, p in journal(out, "pause_regard")] == [
        "« regarde » → il s'arrête et regarde, David le relancera (loin de sa route)"]


def test_nouvel_ordre_de_david_pendant_une_suite():
    """Un nouvel « aller voir » de David pendant une étape : la suite tombe (« annule »), le nouvel
    ordre part ; l'issue tardive de l'étape coupée n'enchaîne aucune étape de l'ancienne suite."""
    proche = Objet(id="carte/table", nom="table", alias=("table",), x=17.0, y=0.0, distance_m=3.0,
                   azimut_deg=0.0, cote="devant", atteignable=True)
    av_table = {"cmd": "aller_voir", "objet": "table", "id": "carte/table", "origine": "david", "n": 8}
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3), proche)), (20.0, arrive(10.0)),
                                     (20.1, accepte(2)), (25.0, bouche(av_table)), (25.2, arrive(2.0))], t1=40.0)
    # Le régisseur de ce banc ne répond pas au nouvel ordre : à 28,1 s il l'arrête (spec S1, 7 quinquies).
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2)), (25.0, av_table), (28.1, {"cmd": "stop", "origine": "didier"})]
    assert [p["pourquoi"] for _, p in journal(out, "annulation")][-1].startswith("David demande : aller voir")


def test_pivot_t95_pendant_une_suite():
    """« Regarde l'éléphant » (derrière lui, hors de la course du cou) pendant une étape : le corps
    pivote (ordre de David, T95), la suite tombe, et la fin du pivot n'arme aucune reprise (il est
    loin de sa route)."""
    elephant = Objet(id="carte/elephant", nom="elephant", alias=("éléphant",), x=12.0, y=3.0, distance_m=3.6,
                     azimut_deg=120.0, cote="gauche", atteignable=True)
    regarde = {"cmd": "pause", "origine": "david", "objet": "éléphant", "n": 9}
    pivot = {"cmd": "tourner_vers", "objet": "elephant", "id": "carte/elephant", "origine": "david", "n": 9}
    fin_pivot = lambda s, t: s.sur_goto_result({"name": "vers elephant", "result": "arrived",  # noqa: E731
                                                "reason": "arrived", "travelled": 0.0}, t)
    acc_pivot = lambda s, t: s.sur_move_reply({"demande": pivot, "effect": "accepted", "reason": None,  # noqa: E731
                                               "name": "vers elephant", "source": "director"}, t)
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3), elephant)), (20.0, arrive(10.0)),
                                     (20.1, accepte(2)), (25.0, bouche(regarde)), (25.1, acc_pivot),
                                     (25.2, arrive(2.0, "aborted", "goto_suivant")), (30.0, fin_pivot)], t1=70.0)
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2)), (25.0, pivot)]
    assert geste(s) == {"demande": pivot, "etat": "arrive", "raison": None, "parcouru_m": 0.0}
    assert s.reprise is None


def test_regisseur_muet_sur_une_etape():
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0))])
    # (aucune acceptation de l'étape 2 : 3 s plus tard, abandonnée « sans_suite »)
    assert geste(s)["raison"] == "sans_suite"
    assert [r for t, r in reponses(out) if t > 1.0] == []      # la bouche l'apprend par corps/etat


def test_derniere_non_dite_abandon_jamais_arrive():
    """Une réponse acceptée sans `derniere` (régisseur d'avant) : sens sûr, aucune étape de plus, et
    la suite finit ABANDONNÉE (relecture Fable T115) — jamais « arrivé » devant un objet qu'il n'a
    peut-être pas atteint."""
    s2 = fabriquer(pools={})
    out = jouer(s2, 0.0, 25.0, [(0.0, scene), (1.0, bouche(AV)), (1.1, accepte(1, derniere=None)),
                                (20.0, tableau(banc(12.3))), (20.0, arrive(10.0))])
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s2) == {"demande": AV, "etat": "abandonne", "raison": "derniere_inconnue", "parcouru_m": 10.0}
    assert corps_etat.raison_dite("derniere_inconnue") == "tu ne savais plus si tu étais arrivé"


def test_reemission_r4_ne_lance_jamais_une_suite():
    """Un aller voir ORDINAIRE suspendu par un stop de Didier, dont l'objet est passé au-delà de
    la portée à la reprise : refusé comme avant (pas_ici), jamais transformé en suite."""
    proche = banc(8.0)
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 25.0, [(0.0, scene), (0.0, tableau(proche)), (1.0, bouche(AV)),
                               (1.1, lambda s, t: s.sur_move_reply({"demande": AV, "effect": "accepted", "reason": None,
                                                                   "name": "banc", "source": "director"}, t)),
                               (3.0, bouche(STOP_DIDIER)), (10.0, tableau(banc(22.3)))])
    assert moves(out) == [(1.0, AV), (3.0, STOP_DIDIER), (20.1, GO_DIDIER)]
    assert [(t, r["effect"], r["reason"]) for t, r in reponses(out)] == [(1.0, "accepted", None),
                                                                         (20.1, "dropped", "pas_ici")]


def test_corps_etat_dit_l_abandon_en_clair():
    assert corps_etat.RAISONS_GESTE["objet_perdu"] == "tu ne sais plus où il est"
    assert corps_etat.RAISONS_GESTE["sans_progres"] == "tu ne t'en rapprochais plus"
    assert corps_etat.RAISONS_GESTE["etapes_max"] == corps_etat.RAISONS_GESTE["etapes_duree"] == \
        "c'était plus loin que prévu, tu t'es arrêté en route"


def test_s4f_etape_deja_la_part_marquee_et_finit_arrivee():
    """Lot S4-f (C2, décision du 14/12) : après l'étape 1, le tableau relu met le banc à 1,8 m (« déjà là »,
    décidé ICI seulement) : l'étape 2 part MARQUÉE deja_la (droit devant : « devant »), le régisseur en
    fait une arrivée à 0 m, la suite finit ARRIVÉE avec le parcours cumulé. Mutant : marquage oublié dans
    _envoyer_etape -> l'étape 2 part nue, rougit."""
    marquee = dict(etape(2), deja_la="devant")
    acc = lambda s, t: (s.sur_move_reply({"demande": marquee, "effect": "accepted", "reason": None,  # noqa: E731
                                          "name": "banc", "source": "director", "derniere": True}, t),
                        s.sur_route_state("goto", t))
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(1.8))), (20.0, arrive(10.0)), (20.1, acc),
                                     (25.0, arrive(0.0))], t1=40.0)
    assert moves(out) == [(1.0, etape(1)), (20.0, marquee)]
    assert s.geste_corps["etat"] == "arrive" and s.geste_corps["parcouru_m"] == 10.0


def test_s4f_arrivee_au_bord_du_chemin_dite_avec_ce_qui_reste():
    """Relecture adverse B1 : le régisseur a tronqué l'arrêt au bord du couloir (réponse « accepted » +
    bord_du_chemin = 2,0 m) ; l'arrivée garde ce reste, que corps/etat dit. Mutant : reste_m non retenu
    à l'acceptation -> rougit."""
    s = fabriquer(pools={})
    acc = lambda s, t: s.sur_move_reply({"demande": AV, "effect": "accepted", "reason": None, "name": "banc",  # noqa: E731
                                         "source": "director", "bord_du_chemin": 2.0}, t)
    jouer(s, 0.0, 12.0, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(AV)), (1.1, acc),
                         (1.1, lambda s, t: s.sur_route_state("goto", t)), (10.0, arrive(4.9))])
    assert geste(s) == {"demande": AV, "etat": "arrive", "raison": None, "parcouru_m": 4.9}
    assert s.geste_corps["reste_m"] == 2.0
    assert s.etat_corps(11.0).geste == corps_etat.Geste(AV, "arrive", None, 4.9, 2.0)


def test_t132_a14_avancer_raccourci_au_bord_du_chemin_garde_ce_qui_manquait():
    """T132 (A14) : « avancer 1 m » de David raccourci par le régisseur (réponse « accepted » +
    bord_du_chemin = 0,7, les mètres non faits) : l'arrivée garde ce reste, que corps/etat dit.
    Mutant : reste_m non retenu à l'acceptation -> rougit."""
    av = {"cmd": "avancer", "metres": 1.0, "origine": "david", "n": 8}
    s = fabriquer(pools={})
    acc = lambda s, t: s.sur_move_reply({"demande": av, "effect": "accepted", "reason": None,  # noqa: E731
                                         "name": "avancer 0.3 m", "source": "director", "bord_du_chemin": 0.7}, t)
    fin = lambda s, t: (s.sur_route_state("arrived", t),  # noqa: E731
                        s.sur_goto_result({"name": "avancer 0.3 m", "result": "arrived", "travelled": 0.3}, t))
    jouer(s, 0.0, 6.0, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(av)), (1.1, acc),
                        (1.1, lambda s, t: s.sur_route_state("goto", t)), (5.0, fin)])
    assert geste(s) == {"demande": av, "etat": "arrive", "raison": None, "parcouru_m": 0.3}
    assert s.geste_corps["reste_m"] == 0.7


def _proche(distance, azimut):
    return Objet(id="carte/banc", nom="banc", alias=("banc",), x=36.2, y=2.496, distance_m=distance,
                 azimut_deg=azimut, cote="devant", tour=True, atteignable=True)


def test_s4f_bouche_deja_la_repond_et_transmet_marque():
    """Relecture adverse C2 (décision du 14/12) : le sélecteur, SEUL juge, voit le banc à 1,8 m et à 60° :
    il répond « deja_la » (pivot) à la bouche au lieu de « accepted » — jamais un trajet annoncé — et
    transmet QUAND MÊME la demande, marquée « pivot » : le régisseur en fait une arrivée à 0 m (pivot face),
    dont l'issue finit le geste ARRIVÉ, dit « tu y étais déjà, tu t'es seulement tourné vers lui ».
    Mutants : réponse « accepted » gardée, demande transmise nue -> rougissent."""
    marquee = dict(AV, deja_la="pivot")
    acc = lambda s, t: (s.sur_move_reply({"demande": marquee, "effect": "accepted", "reason": None,  # noqa: E731
                                          "name": "banc", "source": "director"}, t), s.sur_route_state("goto", t))
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 12.0, [(0.0, scene), (0.5, tableau(_proche(1.8, 60.0))), (1.0, bouche(AV)), (1.1, acc),
                               (5.0, arrive(0.0))])
    assert reponses(out) == [(1.0, {"demande": AV, "effect": "deja_la", "reason": None, "source": "jeu",
                                    "distance_m": 1.8, "pivot": True})]
    assert moves(out) == [(1.0, marquee)]
    assert geste(s) == {"demande": marquee, "etat": "arrive", "raison": None, "parcouru_m": 0.0}
    assert corps_etat.phrase_geste(s.etat_corps(6.0).geste) == (
        "Ton dernier geste (aller voir « le banc ») est fini : tu y étais déjà, tu t'es seulement tourné vers lui.")


@pytest.mark.parametrize("distance, azimut, effet, marque", [
    (2.0, 30.0, "deja_la", "devant"),      # à 2,0 m pile, à 30° : déjà là, droit devant (pas de pivot)
    (2.01, 0.0, "accepted", None),         # au-delà de 2,0 m (distance au cm) : il y va
])
def test_s4f_seuil_deja_la_au_cm(distance, azimut, effet, marque):
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 2.0, [(0.0, scene), (0.5, tableau(_proche(distance, azimut))), (1.0, bouche(AV))])
    assert reponses(out)[0][1]["effect"] == effet
    assert moves(out) == [(1.0, AV if marque is None else dict(AV, deja_la=marque))]


# ================================================================ va_la de la console par étapes (T158, 22/12)
# Relecture adverse de T157 : un « va là » de la console vers un objet lointain partait d'une traite
# (budget de goto jusqu'à 392 s pour 40 m, calage aveugle à fader bas, T146). Il passe désormais par
# la même approche par étapes que la voix (même critère : objet `par_etapes` du tableau).
# Mutant vérifié à la main (22/12), il rougit : aiguillage retiré de _executer (seule la bouche part en
# étapes) -> test_t158_va_la_console_banc_a_22_m_par_etapes, test_t158_stop_de_didier_coupe_la_suite_du_va_la.
VA_LA = {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david"}


def console_va_la(s, t):
    s.sur_console({"cmd": "va_la", "cible": "le banc"}, t)


def accepte_va_la(rang, derniere=False):
    return lambda s, t: (s.sur_move_reply({"demande": dict(VA_LA, etape=rang), "effect": "accepted", "reason": None,
                                           "name": "banc", "source": "director", "derniere": derniere}, t),
                         s.sur_route_state("goto", t))


def test_t158_va_la_console_banc_a_22_m_par_etapes():
    """Banc à 22,3 m : étape 1 (le régisseur l'arrête à au plus 10 m de plus près), tableau relu, étape 2
    (la dernière), arrivée. Origine DAVID portée par chaque étape et par le geste ; rien dit à la bouche."""
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 40.0, [(0.0, scene), (1.0, console_va_la), (1.1, accepte_va_la(1)),
                               (20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte_va_la(2, True)),
                               (30.0, tableau(banc(2.5))), (30.0, arrive(9.8))])
    assert moves(out) == [
        (1.0, {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david", "etape": 1}),
        (20.0, {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david", "etape": 2})]
    assert geste(s) == {"demande": VA_LA, "etat": "arrive", "raison": None, "parcouru_m": 19.8}
    assert s.reprise is None and s.loin_de_sa_route
    assert reponses(out) == []
    assert [(p["origine"], p["action"], p["cible"]) for _, p in journal(out, "ordre")] == [
        ("david", "aller_voir", "banc")]
    assert [p["pourquoi"] for _, p in journal(out, "approche")] == [
        "« banc » est à 22 m devant toi, au-delà de 10 m : il y va par étapes d'au plus 10 m, "
        "et regarde où il en est à chaque arrêt",
        "étape 1 finie : « banc » est à 12 m devant toi, il repart vers lui (étape 2)"]


def test_t158_va_la_console_banc_proche_goto_direct():
    """Banc à 8 m (atteignable, pas par_etapes) : un seul « aller voir », sans `etape`, comme avant T158."""
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 3.0, [(0.0, scene), (0.5, tableau(banc(8.0))), (1.0, console_va_la)])
    assert moves(out) == [(1.0, {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david"})]
    assert journal(out, "approche") == []


def test_t158_stop_de_didier_coupe_la_suite_du_va_la():
    """Comme pour la voix : un stop de Didier coupe la suite du va_la, jamais suspendue ni rejouée (R4)."""
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 30.0, [(0.0, scene), (1.0, console_va_la), (1.1, accepte_va_la(1)),
                               (5.0, bouche(STOP_DIDIER)), (5.2, arrive(2.0, "cancelled"))])
    assert moves(out) == [
        (1.0, {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david", "etape": 1}),
        (5.0, STOP_DIDIER)]
    assert s.reprise is None
    assert [p["pourquoi"] for _, p in journal(out, "ordre_suspendu")] == [
        "suite d'étapes coupée (aller voir « banc », étape 1) : jamais reprise seule"]


def test_t158_initiative_de_didier_jamais_par_etapes():
    """Seul DAVID lance une suite : un « aller voir » d'origine didier (initiative, lancé par _executer)
    vers le banc à 22,3 m part en une seule demande, sans `etape`. Mutant : garde `origine == DAVID`
    de l'aiguillage retirée -> rougit."""
    from didier_jeu.scores import Candidat
    s = fabriquer(pools={})
    lance = lambda s, t: s._executer(Candidat("aller_voir", "banc", None, None, {}), t, "didier")  # noqa: E731
    out = jouer(s, 0.0, 3.0, [(0.0, scene), (1.0, lance)])
    assert moves(out) == [(1.0, {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "didier"})]
    assert journal(out, "approche") == []


def test_t158_reprise_de_lubie_armee_tombe_au_va_la_lointain():
    """Une reprise armée par SA lubie (arrêt à 4,3 s, 17,1 s de silence tiré) tombe au départ d'une
    suite lancée par la console : aucun « go » de lui-même ensuite. Mutant : désarmement de
    _commencer_approche limité à la bouche -> rougit."""
    arme, apres = [], []
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 60.0, [(0.0, marche), (0.0, lambda s, t: s.sur_corps_sur(ARME, t)), (1.0, _poi("anneaux")),
                               (6.0, tableau(banc(22.3))), (6.9, lambda s, t: arme.append(s.reprise is not None)),
                               (7.0, console_va_la), (7.1, lambda s, t: apres.append(s.reprise)),
                               (7.1, accepte_va_la(1)), (10.0, arrive(2.0, "aborted", "stalled"))])
    assert arme == [True] and apres == [None]
    assert moves(out) == [(4.3, PIVOT_LUBIE("anneaux")), (7.0, dict(VA_LA, etape=1))]
    assert s.reprise is None and s.loin_de_sa_route



def test_objet_en_travers_nomme_a_la_bouche_et_au_corps():
    """T166 : refus « obstacle » du régisseur ; l'objet est nommé dans la phrase du corps, geste simple ou étape."""
    refus = lambda s, t, d=AV: s.sur_move_reply({"demande": d, "effect": "obstacle", "obstacle": "table_basse",  # noqa: E731
                                                 "reason": None, "name": None, "source": "director"}, t)
    s = fabriquer(None, pools={})
    jouer(s, 0.0, 3.0, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(AV)), (1.1, refus)])
    assert (s.geste_corps["etat"], s.geste_corps["raison"]) == ("refuse", "obstacle")
    assert "« table basse » est en travers du chemin, et tu ne sais pas contourner" in s.etat_corps(1.2).phrase
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)),
                                     (20.1, lambda s, t: refus(s, t, etape(2)))], t1=60.0)
    assert s.geste_corps["raison"] == "etape_obstacle"
    assert "« table basse » est en travers du chemin" in s.etat_corps(20.2).phrase
    # T199 : loin, il est dit plus loin, avec ses mètres ; et ils traversent corps/etat.
    s = fabriquer(None, pools={})
    loin = lambda s, t: s.sur_move_reply({"demande": AV, "effect": "obstacle", "obstacle": "velo_cadenas",  # noqa: E731
                                          "obstacle_m": 14.6, "reason": None, "name": None, "source": "director"}, t)
    jouer(s, 0.0, 3.0, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(AV)), (1.1, loin)])
    assert "« velo cadenas » est sur le trajet, plus loin, à environ 15 m" in s.etat_corps(1.2).phrase
    assert corps_etat.decoder(corps_etat.encoder(s.etat_corps(1.2), 0)).geste.obstacle_m == 14.6
    # Le nom ne survit pas au geste suivant.
    s = fabriquer(None, pools={})
    jouer(s, 0.0, 5.5, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(AV)), (1.1, refus), (5.0, bouche(dict(AV, n=8)))])
    assert s.geste_corps.get("obstacle") is None


def _refus(demande, effet="obstacle"):
    return lambda s, t: s.sur_move_reply({"demande": demande, "effect": effet, "obstacle": "elephant", "reason": None,
                                          "name": None, "source": "director"}, t)


def test_t166_ordre_refuse_pendant_qu_un_autre_roule_il_s_arrete():
    """« Va voir le banc », puis « non, l'autre » refusé : l'ancien trajet ne continue pas sans engagement."""
    autre = dict(AV, n=8)
    ok = lambda s, t: (s.sur_move_reply({"demande": AV, "effect": "accepted", "reason": None, "name": "banc",  # noqa: E731
                                         "source": "director"}, t), s.sur_route_state("goto", t))
    for effet in ("obstacle", "too_far"):
        s = fabriquer(pools={})
        out = jouer(s, 0.0, 4.0, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(AV)), (1.1, ok),
                                  (3.0, bouche(autre)), (3.1, _refus(autre, effet)),
                                  (3.3, lambda s, t: s.sur_route_state("off", t))])
        assert moves(out) == [(1.0, AV), (3.0, autre), (3.1, STOP_DIDIER)]
        assert s.en_cours is None and s.geste_corps["etat"] == "refuse"
        assert s.reprise is not None                                  # comme tout geste échoué, il repartira


def test_t166_refus_sans_rien_qui_roule_aucun_stop():
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 3.0, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(AV)), (1.1, _refus(AV))])
    assert moves(out) == [(1.0, AV)]


def test_t166_premiere_etape_refusee_il_n_est_pas_loin_de_sa_route():
    """Rien n'a roulé : la reprise d'avant (son propre arrêt) revient, son silence recompté, et il repart seul."""
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 60.0, [(0.0, scene), (0.5, bouche(STOP_DIDIER)), (1.0, bouche(AV)), (1.1, _refus(etape(1)))])
    assert not s.loin_de_sa_route
    assert [m for _, m in moves(out)] == [STOP_DIDIER, etape(1), GO_DIDIER]
    s = fabriquer(pools={})
    jouer(s, 0.0, 2.0, [(0.0, scene), (0.5, bouche(STOP_DIDIER)), (1.0, bouche(AV)), (1.1, _refus(etape(1)))])
    assert s.reprise["silence_depuis"] == pytest.approx(1.1)


def test_t166_premiere_etape_refusee_deja_loin_il_le_reste():
    """Déjà loin après une suite précédente : un refus ne lui rend pas le droit de repartir seul."""
    s, _ = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(4.0, "aborted", "stalled")),
                                   (25.0, bouche(dict(AV, n=8))), (25.1, _refus(dict(AV, n=8, etape=1)))], t1=60.0)
    assert s.loin_de_sa_route and s.reprise is None


def test_t166_deuxieme_etape_refusee_il_reste_loin():
    s, _ = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, _refus(etape(2)))], t1=60.0)
    assert s.loin_de_sa_route and s.reprise is None


def test_t166_verrou_de_david_pendant_la_demande_aucune_reprise_rendue():
    s = fabriquer(pools={})
    jouer(s, 0.0, 3.0, [(0.0, scene), (0.5, bouche(STOP_DIDIER)), (1.0, bouche(AV)),
                        (1.05, lambda s, t: s.sur_route_cause("cmd", t)), (1.1, _refus(etape(1)))])
    assert s.verrou_david and s.reprise is None


def test_t166_ordre_sans_reponse_pendant_qu_un_autre_roule_il_s_arrete():
    ok = lambda s, t: (s.sur_move_reply({"demande": AV, "effect": "accepted", "reason": None, "name": "banc",  # noqa: E731
                                         "source": "director"}, t), s.sur_route_state("goto", t))
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 7.0, [(0.0, scene), (0.5, tableau(banc(6.0))), (1.0, bouche(AV)), (1.1, ok),
                              (3.0, bouche(dict(AV, n=8))),
                              (6.5, lambda s, t: s.sur_route_state("off", t))])
    assert [m for _, m in moves(out)] == [AV, dict(AV, n=8), STOP_DIDIER]
    assert s.en_cours is None


def test_t166_etape_suivante_refusee_sur_un_goto_perime_aucun_stop():
    """T77 : l'issue de l'étape 1 précède l'état ; « goto » est encore là quand l'étape 2 est refusée."""
    issue = lambda s, t: s.sur_goto_result({"name": "banc", "result": "arrived", "reason": None, "travelled": 10.0}, t)  # noqa: E731
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, issue), (20.0, _refus(etape(2))),
                                     (20.1, lambda s, t: s.sur_route_state("off", t))], t1=30.0)
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2))]


def test_t166_route_coupee_puis_remise_la_reprise_d_avant_ne_revient_pas():
    s = fabriquer(pools={})
    out = jouer(s, 0.0, 60.0, [(0.0, scene), (0.5, bouche(STOP_DIDIER)), (1.0, bouche(AV)),
                               (1.2, lambda s, t: (s.sur_route_cause("cmd", t), s.sur_route_state("off", t))),
                               (1.6, lambda s, t: s.sur_route_state("on", t)), (1.8, _refus(etape(1)))])
    assert [m for _, m in moves(out)] == [STOP_DIDIER, etape(1)]
