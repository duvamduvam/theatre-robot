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
"""
from conftest import fabriquer

from theatre_contrats import corps_etat
from theatre_contrats.objets import Objet, Tableau

from test_selecteur import GO_DIDIER, STOP_DAVID, STOP_DIDIER, jouer, journal, moves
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
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(21.3))), (20.0, arrive(1.0))])
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2))]


def test_nombre_d_etapes_borne():
    """40 m, le régisseur ne dit jamais « dernière » : 5 étapes (ETAPES_MAX) et pas une de plus."""
    evs = [(0.0, scene), (0.0, tableau(banc(40.0))), (1.0, bouche(AV)), (1.1, accepte(1))]
    for k in range(1, 6):
        t = 10.0 * k
        evs += [(t, tableau(banc(40.0 - 5.0 * k))), (t, arrive(5.0)), (t + 0.1, accepte(k + 1))]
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
    evs[-2:] = [(300.9, tableau(banc(19.0))), (300.9, arrive(10.0))]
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
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s)["raison"] == "sans_superviseur"


def test_stop_de_david_coupe_toute_la_suite():
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2)),
                                     (25.0, bouche(STOP_DAVID)), (25.2, arrive(2.0, "cancelled"))], t1=60.0)
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2)), (25.0, STOP_DAVID)]
    assert geste(s)["etat"] == "abandonne" and geste(s)["raison"] == "annule"


def test_stop_de_didier_coupe_la_suite_sans_reprise():
    """Un stop de Didier pendant une étape coupe la suite : jamais suspendue (R4) ni rejouée ; la
    reprise de SA route (go après le silence tiré, 17,1 s) seulement."""
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, accepte(2)),
                                     (25.0, bouche(STOP_DIDIER)), (25.2, arrive(2.0, "cancelled"))], t1=60.0)
    assert moves(out) == [(1.0, etape(1)), (20.0, etape(2)), (25.0, STOP_DIDIER), (42.1, GO_DIDIER)]
    assert [p["pourquoi"] for _, p in journal(out, "ordre_suspendu")] == [
        "suite d'étapes coupée (aller voir « le banc », étape 2) : jamais reprise seule"]


def test_regisseur_refuse_une_etape_abandon_avec_le_parcouru():
    refus = lambda s, t: s.sur_move_reply({"demande": etape(2), "effect": "no_pose", "reason": None,  # noqa: E731
                                           "name": None, "source": "director"}, t)
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0)), (20.1, refus)])
    assert geste(s) == {"demande": AV, "etat": "abandonne", "raison": "no_pose", "parcouru_m": 10.0}


def test_regisseur_muet_sur_une_etape():
    s, out = _abandon_apres_etape_1([(20.0, tableau(banc(12.3))), (20.0, arrive(10.0))])
    # (aucune acceptation de l'étape 2 : 3 s plus tard, abandonnée « sans_suite »)
    assert geste(s)["raison"] == "sans_suite"
    assert [r for t, r in reponses(out) if t > 1.0] == []      # la bouche l'apprend par corps/etat


def test_derniere_non_dite_vaut_derniere():
    """Une réponse acceptée sans `derniere` (régisseur d'avant) : sens sûr, aucune étape de plus."""
    s2 = fabriquer(pools={})
    out = jouer(s2, 0.0, 25.0, [(0.0, scene), (1.0, bouche(AV)), (1.1, accepte(1, derniere=None)),
                                (20.0, tableau(banc(12.3))), (20.0, arrive(10.0))])
    assert moves(out) == [(1.0, etape(1))]
    assert geste(s2)["etat"] == "arrive"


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
