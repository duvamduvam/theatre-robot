"""« Aller voir » proposé par le scénariste (lot L4c, spec I3 R3 quinquies) : une ligne par porte et par cause de fin,
l'ordre publié, les stops aux trois moments, des suites au hasard. Codes, instants et ordres attendus écrits EN DUR.

Mutations contrôlées (30/12), 37, chacune vue rouge : chaque porte retirée ; 120 s oubliés ou appliqués partout ; reprise
d'autrui admise ; compte au départ ou rendu oublié ; `n` absent de la demande ; STOP IMPRO sans stop, ou qui garde la reprise ;
« regarde » et « ignore » qui laissent rouler."""
import json
import random

import pytest

from didier_jeu.scores import ARRET_DIDIER
from test_bug import ARME, EN_ROUTE, VERROU, curseur, repos
from theatre_contrats import impro
from theatre_contrats.objets import Objet, Tableau

ALLER = {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "didier", "n": 7}
TOURNER = {"cmd": "tourner", "angle_deg": -15.0, "origine": "didier", "n": 7}
AVANCER = {"cmd": "avancer", "metres": 1.0, "origine": "didier", "n": 7}
STOP_DIDIER, GO_DIDIER = {"cmd": "stop", "origine": "didier"}, {"cmd": "go", "origine": "didier"}
SOUS_ARRET = dict(EN_ROUTE, arret_vocal=True)
ZONE_ARRET = {"etat": "ARME", "cause": "", "zone": "ARRET", "pivot_possible": True}


def objet(nom="banc", distance_m=6.0, **champs):
    return Objet(**{**dict(id="carte/" + nom, nom=nom, distance_m=distance_m, azimut_deg=20.0, cote="gauche", emprise_m=0.0,
                           atteignable=distance_m <= 10.0, par_etapes=distance_m > 10.0), **champs})


def tableau(sel, t, *objets):
    sel.sur_tableau(Tableau(objets or (objet(), objet("grue", 25.0), objet("table", 1.5))), t)


def pret(route="on", **kw):
    """En séance, il roule sur sa route, impro allumée, un banc à 6 m ; il est 200 s."""
    sel = repos(**kw)
    sel.sur_route_state(route, 199.0)
    tableau(sel, 200.0)
    sel._now = 200.0
    sel.vider_sorties()
    return sel


def arrete(genre="didier_stop", sienne=True, route="arrived"):
    """Il s'est arrêté de lui-même, sa reprise est armée."""
    sel = pret(route)
    sel._armer_reprise(199.0, "essai", genre=genre, sienne=sienne)
    sel.vider_sorties()
    return sel


def proposer(sel, cible="banc", t=200.0, **champs):
    sel.sur_proposition(json.dumps({"n": 7, "quoi": "aller_voir", "cible": cible, "pourquoi": "il l'intrigue", **champs}), t)
    return sel.vider_sorties()


def ordres(sorties):
    return [s[1] for s in sorties if s[0] == "chat_move"]


def codes(sorties):
    return [s[2]["code"] for s in sorties if s[:2] == ("journal", "refus")]


def repondre(sel, t, effet="accepted", demande=ALLER, nom="banc"):
    sel.sur_move_reply({"demande": demande, "effect": effet, "reason": None, "source": "director",
                        "name": nom if effet == "accepted" else None}, t)


def finir(sel, t, resultat="arrived", raison="arrived", nom="banc", route="arrived"):
    sel.sur_goto_result({"name": nom, "result": resultat, "reason": raison, "travelled": 4.5}, t)
    sel.sur_route_state(route, t)


def ticks(sel, t0, t1):
    out = []
    for i in range(int(round((t1 - t0) * 10)) + 1):
        t = round(t0 + i / 10, 1)
        sel.sur_tableau(sel.tableau_recu, t)
        sel.tick(t)
        out += [(t, o) for o in ordres(sel.vider_sorties())]
    return out


def geste(sel, t):
    g = sel.etat_corps(t).en_dict()["geste"]
    return g and (g["demande"]["n"], g["etat"], g["raison"])


def parti(moment="en_route", sel=None):
    """Sa demande est partie à 200,0 ; accusée ; il roule."""
    sel = sel or pret()
    assert ordres(proposer(sel)) == [ALLER]
    if moment != "demandee":
        repondre(sel, 200.1)
    if moment == "en_route":
        sel.sur_route_state("goto", 200.2)
    sel.vider_sorties()
    return sel


# ================================================================ accepté
def test_contrat():
    assert (impro.PROPOSITION_ALLER_VOIR, impro.CIBLE_PERSONNE, impro.REFUS_CIBLE) == ("aller_voir", "personne", "cible")


def test_il_y_va_regarde_et_reprend_sa_route():
    sel = pret()
    sorties = proposer(sel)
    assert ordres(sorties) == [ALLER] and not [s for s in sorties if s[0] in ("animation", "look", "chat_move_reply")]
    assert [(s[2]["n"], s[2]["pourquoi"], s[2]["motif"]) for s in sorties if s[:2] == ("journal", "trajet_propose")] == [
        (7, "TRAJET INVENTÉ : aller voir « banc »", "il l'intrigue")]
    assert sel.intention(200.0)["action"] == "aller_voir" and geste(sel, 200.0) == (7, "en_cours", None)
    repondre(sel, 200.1)
    sel.sur_route_state("goto", 200.2)
    assert ticks(sel, 200.3, 290.0) == []               # plus long que 70 s : c'est la route qui dit la fin
    finir(sel, 290.1)
    assert geste(sel, 290.1) == (7, "arrive", None)
    assert (sel.reprise["genre"], sel.reprise["sienne"], sel.reprise["delai"]) == ("geste_fini", True, 17.1)
    assert ticks(sel, 290.2, 330.0) == [(307.2, GO_DIDIER)]


def test_vers_quelqu_un_il_se_tourne_puis_avance():
    sel = pret()
    sel.sur_person_box(0.5, 0.3, 0.9, 200.0)
    assert ordres(proposer(sel, "personne")) == [TOURNER]
    repondre(sel, 200.1, demande=TOURNER, nom="tourner")
    sel.sur_route_state("goto", 200.2)
    for t in (201.0, 202.0, 203.0):
        sel.sur_person_box(0.0, 0.54, 0.9, t)               # relue avant d'avancer
    finir(sel, 203.0, nom="tourner")
    assert ordres(sel.vider_sorties()) == [AVANCER] and geste(sel, 203.0) == (7, "en_cours", None)
    repondre(sel, 203.1, demande=AVANCER, nom="avancer")
    finir(sel, 206.0, nom="avancer")
    assert geste(sel, 206.0) == (7, "arrive", None) and sel.reprise["sienne"]


@pytest.mark.parametrize("route", ["arrived", "off", "on"])
def test_arrete_de_lui_meme_il_peut_aller_voir(route):
    sel = arrete(route=route)
    if route == "on":
        sel.sur_seance(SOUS_ARRET, 199.5)
    assert ordres(proposer(sel)) == [ALLER]


def test_arrete_de_lui_meme_hors_de_sa_route_avant_120_s():
    sel = arrete("geste_fini")
    sel.derniers[ARRET_DIDIER] = 199.0
    assert ordres(proposer(sel)) == [ALLER]


@pytest.mark.parametrize("resultat", ["arrived", "aborted"])
def test_apres_un_trajet_il_reprend_sa_route_avant_d_en_inventer_un_autre(resultat):
    """Arrivé ou renoncé à 210,0 : refusé jusqu'à son « go », puis jusqu'à 120 s de son départ (200,0)."""
    sel = parti()
    finir(sel, 210.0, resultat, "stalled" if resultat == "aborted" else "arrived", route="off" if resultat == "aborted" else "arrived")
    assert codes(proposer(sel, t=211.0)) == ["trop_tot"]
    assert ticks(sel, 211.1, 228.0) == [(227.1, GO_DIDIER)]
    sel.sur_route_state("on", 228.0)
    sel.en_cours = None                                     # son mouvement d'ennui
    tableau(sel, 319.0)
    assert codes(proposer(sel, t=319.9)) == ["trop_tot"] and ordres(proposer(sel, t=320.0)) == [ALLER]


# ================================================================ refusé : une ligne par porte
def refuser(evenement):
    return lambda: (lambda s: (evenement(s), s)[1])(pret())


def etat(**champs):
    return refuser(lambda s: s.__dict__.update(champs))


def bouche(sel, demande, t):
    sel.sur_chat_move_bouche(demande, t)


def stop_puis_go(sel):
    sel.sur_console({"cmd": "stop"}, 195.0)
    sel.sur_console({"cmd": "go"}, 196.0)
    sel._t_go = None


PORTES = {
    "impro_coupee": (refuser(lambda s: s.sur_impro("off", 199.0)), "impro_coupee"),
    "corps_jamais_recu": (etat(corps_sur=None), "corps"),
    "corps_verrouille": (refuser(lambda s: (s.sur_corps_sur(VERROU, 150.0), setattr(s.impro, "allumee", True))), "corps"),
    "stop_de_david": (refuser(lambda s: s.sur_console({"cmd": "stop"}, 100.0)), "corps"),
    "route_off_de_david": (refuser(lambda s: s.sur_route_off(100.0)), "corps"),
    "arret_de_david_au_regisseur": (refuser(lambda s: s.sur_seance(dict(EN_ROUTE, arret_david=True), 199.0)), "corps"),
    "calme_apres_un_stop": (refuser(stop_puis_go), "calme"),
    "curseur_a_0": (refuser(lambda s: curseur(s, 150.0, valeur=0.0)), "corps"),
    "hors_seance": (refuser(lambda s: s.sur_seance({"seance": "attente"}, 199.0)), "corps"),
    "sans_superviseur": (lambda: pret(surcharges={"superviseur.mode": "exigeant"}), "corps"),
    "on_lui_parle": (refuser(lambda s: s.sur_parole("dis", 196.1)), "parole"),
    "ordre_en_attente": (etat(ordre={"action": "aller_voir"}), "ordre_david"),
    "joue_avec": (etat(joue_avec={"cible": "p1", "fin": 999.0}), "ordre_david"),
    "ordre_engage": (refuser(lambda s: bouche(s, {"cmd": "avancer", "metres": 1.0, "origine": "david"}, 199.0)), "ordre_david"),
    "il_parle": (refuser(lambda s: s.sur_chat_state("speaking", 199.0)), "parole"),
    "il_reflechit": (refuser(lambda s: s.sur_chat_state("thinking", 199.0)), "parole"),
    "en_manoeuvre": (lambda: pret("goto"), "en_route"),
    "route_inconnue": (etat(route_state=None), "en_route"),
    "route_quittee_sans_reprise": (lambda: pret("off"), "en_route"),
    "arrive_sans_reprise": (lambda: pret("arrived"), "en_route"),
    "retenu_sans_reprise": (refuser(lambda s: s.sur_seance(SOUS_ARRET, 199.0)), "en_route"),
    "reprise_due_a_david": (lambda: arrete("geste_fini", sienne=False), "en_route"),
    "pause_demandee_par_david": (lambda: arrete("didier_pause", sienne=False, route="on"), "en_route"),
    "manoeuvre_en_cours_reprise_armee": (lambda: arrete(route="goto"), "en_route"),
    "halte_en_cours": (refuser(lambda s: s.bugs.halte_demandee(199.0)), "en_route"),
    "go_a_peine_parti": (etat(_t_go=198.1), "en_route"),
    "loin_de_sa_route": (etat(loin_de_sa_route=True), "en_route"),
    "sequence_en_scene": (refuser(lambda s: s.sur_animation_state("moon-walk", 199.0)), "occupe"),
    "regard_tenu": (refuser(lambda s: s._attente_regard.retenir({"angle_deg": 0, "hold_ms": 3000}, 199.0)), "occupe"),
    "fatigue": (refuser(lambda s: setattr(s.pulsions, "fatigue", 0.81)), "trop_tot"),
    "arret_recent": (refuser(lambda s: s.derniers.update({ARRET_DIDIER: 80.1})), "trop_tot"),
    "arret_recent_sous_son_arret": (lambda: (lambda s: (s.derniers.update({ARRET_DIDIER: 80.1}), s)[1])(arrete(route="on")), "trop_tot"),
    "zone_arret": (refuser(lambda s: s.sur_corps_sur(ZONE_ARRET, 199.0)), "corps"),
}


@pytest.mark.parametrize("cas", PORTES)
def test_refuse_rien_ne_part_et_corps_etat_n_en_dit_rien(cas):
    debut, code = PORTES[cas]
    sel = debut()
    sel.vider_sorties()
    avant = sel.etat_corps(200.0)
    comptes = (dict(sel.derniers), sel.pulsions.fatigue, sel.reprise)
    sorties = proposer(sel)
    assert (ordres(sorties), codes(sorties)) == ([], [code])
    assert sel.etat_corps(200.0) == avant and (dict(sel.derniers), sel.pulsions.fatigue, sel.reprise) == comptes


def test_ordre_de_david_suspendu_par_son_arret():
    sel = pret()
    bouche(sel, {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david"}, 190.0)
    sel.relayer_stop("didier", "regisseur", 191.0)
    sel.sur_route_state("off", 191.1)
    sel.vider_sorties()
    assert codes(proposer(sel)) == ["ordre_david"]


def test_une_action_a_lui_engagee():
    sel = pret()
    sel.sur_person_box(0.0, 0.3, 0.9, 199.0)
    for t in (199.1, 199.5, 199.9):
        sel.sur_person_box(0.0, 0.3, 0.9, t)
        sel.tick(t)
    assert sel.en_cours.candidat.action == "regarder"
    sel.vider_sorties()
    assert codes(proposer(sel)) == ["occupe"]


@pytest.mark.parametrize("champs,code", [({"cible": None}, "inconnu"), ({"cible": "  "}, "inconnu"), ({"n": None}, "inconnu"),
                                         ({"n": "7"}, "inconnu"), ({"n": True}, "inconnu")])
def test_sans_numero_ou_sans_cible(champs, code):
    sorties = proposer(pret(), **champs)
    assert (ordres(sorties), codes(sorties)) == ([], [code])


@pytest.mark.parametrize("cible", ["licorne", "grue", "table", "Banc", "carte/banc", "personne"])
def test_cible_absente_hors_d_atteinte_deja_la_ou_inexacte(cible):
    """La grue est à 25 m : jamais par étapes, c'est réservé à David. La table à 1,5 m : il y est déjà."""
    sorties = proposer(pret(), cible)
    assert (ordres(sorties), codes(sorties)) == ([], ["cible"])


@pytest.mark.parametrize("distance_m,part", [(2.0, False), (2.1, True), (10.0, True), (10.1, False)])
def test_les_bornes_de_la_portee(distance_m, part):
    sel = pret()
    tableau(sel, 200.0, objet(distance_m=distance_m))
    assert bool(ordres(proposer(sel))) is part


def test_tableau_perime():
    assert codes(proposer(pret(), t=206.0)) == ["cible"]


def test_un_passant_du_tableau_n_est_une_cible_que_pour_david():
    """De lui-même, il n'approche des gens que par « personne », avec ses gardes (T282)."""
    sel = pret()
    tableau(sel, 200.0, objet(), objet("passant", id="passant/1"))
    sorties = proposer(sel, "passant")
    assert (ordres(sorties), codes(sorties)) == ([], ["cible"])


def test_cible_ignoree_par_david():
    sel = pret()
    sel.sur_console({"cmd": "ignore", "cible": "banc"}, 199.0)
    sel.vider_sorties()
    assert codes(proposer(sel)) == ["cible"]


@pytest.mark.parametrize("hauteur,ignoree,code", [(0.55, False, "cible"), (0.3, True, "cible"), (0.54, False, None)])
def test_quelqu_un_trop_pres_ou_ignore(hauteur, ignoree, code):
    sel = pret()
    sel.sur_person_box(0.0, hauteur, 0.9, 200.0)
    if ignoree:
        sel.ignores["p1"] = 230.0
    sorties = proposer(sel, "personne")
    assert (codes(sorties), ordres(sorties)) == (([code], []) if code else ([], [AVANCER]))


def test_quelqu_un_en_zone_arret_il_n_avancerait_pas():
    sel = pret()
    sel.sur_corps_sur(ZONE_ARRET, 199.0)
    sel.sur_person_box(0.5, 0.3, 0.9, 200.0)
    assert codes(proposer(sel, "personne")) == ["corps"]


def test_a_la_borne_il_part():
    for champ in ({"derniers": {ARRET_DIDIER: 80.0}}, {"_t_go": 198.0}):
        sel = pret()
        sel.__dict__.update(champ)
        assert ordres(proposer(sel)) == [ALLER]
    sel = pret()
    sel.sur_parole("dis", 196.0)
    assert ordres(proposer(sel)) == [ALLER]


# ================================================================ compté au départ, rendu s'il n'a pas eu lieu
def test_compte_au_depart_et_une_seconde_proposition_attend():
    sel = parti()
    assert (sel.derniers["deplacement"], sel.derniers[ARRET_DIDIER], sel.pulsions.fatigue) == (200.0, 200.0, 0.3)
    assert codes(proposer(sel, t=201.0)) == ["en_route"]


@pytest.mark.parametrize("effet", ["obstacle", "route_off_by_david", "too_far", "hors_seance", "arret_de_david",
                                   "corps_indisponible", "no_pose", "unknown"])
def test_refuse_par_le_regisseur_la_route_continue_et_tout_est_rendu(effet):
    sel = pret()
    sel.derniers[ARRET_DIDIER] = 50.0
    proposer(sel)
    repondre(sel, 200.1, effet)
    assert geste(sel, 200.1) == (7, "refuse", effet)
    assert sel.derniers == {ARRET_DIDIER: 50.0} and sel.pulsions.fatigue == 0.0
    assert (sel.en_cours, sel.reprise) == (None, None) and ordres(sel.vider_sorties()) == []


def test_refuse_alors_qu_il_etait_arrete_il_repartira_quand_meme():
    sel = arrete()
    proposer(sel)
    repondre(sel, 200.1, "obstacle")
    assert sel.reprise["sienne"] and [m for _, m in ticks(sel, 200.2, 245.0)] == [GO_DIDIER]


def test_regisseur_muet_3_s():
    sel = parti("demandee")
    assert ticks(sel, 200.1, 203.0) == [] and geste(sel, 203.0) == (7, "en_cours", None)
    ticks(sel, 203.1, 203.1)
    assert geste(sel, 203.1) == (7, "refuse", "sans_suite") and sel.pulsions.fatigue < 0.01


@pytest.mark.parametrize("raison", ["stalled", "timeout", "distance", "odom"])
def test_abandonne_en_route_il_reprendra_sa_route(raison):
    sel = parti()
    finir(sel, 210.0, "aborted", raison, route="off")
    assert geste(sel, 210.0) == (7, "abandonne", raison)
    assert sel.reprise["sienne"] and [m for _, m in ticks(sel, 210.1, 255.0)] == [GO_DIDIER]


def test_la_seance_finit_pendant_le_trajet_aucune_reprise():
    sel = parti()
    sel.sur_seance({"seance": "terminee"}, 205.0)
    finir(sel, 210.0, "aborted", "cancelled", route="off")
    assert sel.reprise is None and ticks(sel, 210.1, 270.0) == []


def test_le_pilote_de_route_meurt_en_chemin():
    sel = parti()
    sel.sur_route_cause("boot", 205.0)
    sel.sur_route_state("off", 205.1)
    assert geste(sel, 205.1) == (7, "abandonne", "corps_indisponible")
    assert sel.reprise is None and ticks(sel, 205.2, 270.0) == []


def test_une_parole_ne_le_coupe_pas():
    sel = parti()
    sel.sur_parole("où tu vas ?", 201.0)
    assert ticks(sel, 201.1, 215.0) == [] and geste(sel, 215.0) == (7, "en_cours", None)


# ================================================================ stops, aux trois moments
MOMENTS = ["demandee", "accusee", "en_route"]
STOPS = {"console": lambda s, t: s.sur_console({"cmd": "stop"}, t),
         "voix": lambda s, t: s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, t),
         "route_off": lambda s, t: s.sur_route_off(t)}


@pytest.mark.parametrize("arrive", [False, True], ids=["sur_sa_route", "depuis_un_arret"])
@pytest.mark.parametrize("moment", MOMENTS)
@pytest.mark.parametrize("stop", STOPS)
def test_stop_de_david_rien_ne_repart_sans_son_go(stop, moment, arrive):
    sel = parti(moment, arrete() if arrive else None)
    STOPS[stop](sel, 200.5)
    assert ordres(sel.vider_sorties()) == ([] if stop == "route_off" else [{"cmd": "stop", "origine": "david"}])
    if moment == "demandee":
        repondre(sel, 200.55)       # lu avant l'arrêt : l'issue porte le nom de son accord
    finir(sel, 200.6, "aborted", "cancelled", route="off")      # stop et Route OFF annulent la manœuvre au régisseur
    assert sel.reprise is None and ticks(sel, 200.7, 260.0) == []
    tableau(sel, 260.0)
    assert codes(proposer(sel, t=260.1)) == ["corps"]


@pytest.mark.parametrize("arrive", [False, True], ids=["sur_sa_route", "depuis_un_arret"])
@pytest.mark.parametrize("moment", MOMENTS)
def test_stop_impro_un_seul_stop_et_il_reste_arrete(moment, arrive):
    sel = parti(moment, arrete() if arrive else None)
    sel.sur_impro("off", 200.5)
    sorties = sel.vider_sorties()
    assert ordres(sorties) == [STOP_DIDIER]
    assert [s[0] for s in sorties if s[0] in ("chat_move", "impro_state")] == ["chat_move", "impro_state"]
    assert sel.intention(200.5)["pourquoi"] == "impro coupée — dis go" and geste(sel, 200.5) == (7, "abandonne", "annule")
    sel.sur_impro("on", 200.5)                  # rallumée avant même un tick : la reprise est déjà tombée
    finir(sel, 200.6, "aborted", "cancelled", route="off")
    assert sel.reprise is None and ticks(sel, 200.7, 260.0) == []
    tableau(sel, 260.0)
    assert codes(proposer(sel, t=260.1)) == ["en_route"]


def test_stop_impro_apres_l_arrivee_sa_reprise_tombe():
    sel = parti()
    finir(sel, 210.0)
    sel.sur_impro("off", 211.0)
    assert ordres(sel.vider_sorties()) == [] and ticks(sel, 211.1, 270.0) == []


@pytest.mark.parametrize("arret", [lambda s, t: s.sur_e_stop(True, t), lambda s, t: s.sur_corps_sur(VERROU, t)],
                         ids=["arret_d_urgence", "corps_sur"])
def test_ce_qui_eteint_l_impro_arrete_le_trajet(arret):
    sel = parti()
    arret(sel, 200.5)
    assert ordres(sel.vider_sorties()) == [STOP_DIDIER]


# ================================================================ un ordre de David passe devant
@pytest.mark.parametrize("moment", MOMENTS)
def test_un_geste_de_david_remplace_le_trajet(moment):
    sel = parti(moment)
    ordre = {"cmd": "avancer", "metres": 1.0, "origine": "david"}
    bouche(sel, ordre, 200.5)
    assert ordres(sel.vider_sorties()) == [ordre] and sel.en_cours.origine == "david"
    sel.sur_impro("off", 200.6)                 # c'est un ordre de David qui roule
    assert ordres(sel.vider_sorties()) == []


@pytest.mark.parametrize("depuis", [None, "arrived"], ids=["sur_sa_route", "depuis_un_arret"])
@pytest.mark.parametrize("moment", MOMENTS)
def test_regarde_l_arrete_meme_parti_d_un_arret(moment, depuis):
    sel = parti(moment, arrete() if depuis else None)
    bouche(sel, {"cmd": "pause", "origine": "david", "cote": "gauche"}, 200.5)
    assert ordres(sel.vider_sorties()) == [STOP_DIDIER]
    assert sel.en_cours is None and (sel.reprise["genre"], sel.reprise["sienne"]) == ("didier_pause", False)


@pytest.mark.parametrize("cible", ["banc", None])
@pytest.mark.parametrize("moment", MOMENTS)
def test_ignore_sa_cible_l_arrete_jusqu_au_go(moment, cible):
    sel = parti(moment)
    sel.sur_console({"cmd": "ignore", "cible": cible}, 200.5)
    assert ordres(sel.vider_sorties()) == [STOP_DIDIER]
    finir(sel, 200.6, "aborted", "cancelled", route="off")
    assert ticks(sel, 200.7, 260.0) == []


def test_ignore_autre_chose_il_continue():
    sel = parti()
    sel.sur_console({"cmd": "ignore", "cible": "grue"}, 200.5)
    assert ordres(sel.vider_sorties()) == [] and sel.en_cours is not None


def test_ignore_pendant_un_ordre_de_david_rien_n_a_change():
    sel = pret()
    bouche(sel, dict(ALLER, origine="david"), 200.1)
    sel.vider_sorties()
    sel.sur_console({"cmd": "ignore", "cible": "banc"}, 200.5)
    assert ordres(sel.vider_sorties()) == [] and sel.en_cours is None


def test_t264_regarde_ca_ne_relance_pas_un_didier_tenu_arrete():
    """Tenu sur sa route sans reprise (STOP IMPRO, « ignore ») : il regarde, et attend toujours le go de David."""
    sel = pret()
    sel.sur_seance(dict(EN_ROUTE, arret_vocal=True), 201.0)
    bouche(sel, {"cmd": "pause", "origine": "david", "cote": "gauche"}, 202.0)
    sorties = sel.vider_sorties()
    assert ordres(sorties) == [] and sel.reprise is None
    assert [s[0] for s in sorties].count("look") == 1
    for t in range(203, 263):
        sel.tick(float(t))
    assert ordres(sel.vider_sorties()) == []


@pytest.mark.parametrize("retard", [0.5, 1.9, 2.1, 30.0])
def test_t268_stop_de_la_bouche_ne_relance_pas_un_didier_qui_attend_un_go(retard):
    """STOP IMPRO l'a arrêté en plein trajet ; « stop » compris par la bouche ensuite : le stop part, aucune reprise."""
    sel = pret()
    sel.sur_seance(dict(EN_ROUTE, arret_vocal=True), 201.0)
    bouche(sel, {"cmd": "stop", "origine": "didier"}, 201.0 + retard)
    assert [o["cmd"] for o in ordres(sel.vider_sorties())] == ["stop"] and sel.reprise is None
    for t in range(1, 61):
        sel.tick(201.0 + retard + t)
    assert ordres(sel.vider_sorties()) == []


def test_t268_stop_de_la_bouche_en_roulant_il_repart_toujours():
    sel = pret()
    bouche(sel, {"cmd": "stop", "origine": "didier"}, 202.0)
    assert sel.reprise is not None
    bouche(sel, {"cmd": "stop", "origine": "didier"}, 202.5)       # redit : la reprise d'avant reste
    assert sel.reprise is not None


def test_t264_regarde_ca_juste_apres_un_go_l_arrete_encore():
    """Le go est parti, l'état du régisseur dit encore « tenu » : il va rouler, le regard l'arrête et il repartira."""
    sel = pret()
    sel.sur_seance(dict(EN_ROUTE, arret_vocal=True), 201.0)
    sel.sur_console({"cmd": "go"}, 202.0)
    sel.vider_sorties()
    bouche(sel, {"cmd": "pause", "origine": "david", "cote": "gauche"}, 202.1)
    assert [o["cmd"] for o in ordres(sel.vider_sorties())] == ["stop"] and sel.reprise is not None


def test_t264_stop_puis_go_puis_regarde_ca_dans_la_seconde():
    """Le go a suivi le stop : il va rouler, le regard l'arrête et il repartira."""
    sel = pret()
    sel.sur_console({"cmd": "stop"}, 201.8)
    sel.sur_console({"cmd": "go"}, 202.0)
    sel.vider_sorties()
    bouche(sel, {"cmd": "pause", "origine": "david", "cote": "gauche"}, 202.1)
    assert [o["cmd"] for o in ordres(sel.vider_sorties())] == ["stop"] and sel.reprise is not None


# ================================================================ au hasard
ACTES = (["propose"] * 8 + ["fin"] * 3 + ["tick"] * 6 + ["go", "allume"] * 2
         + ["stop", "voix", "off", "on", "impro", "parole", "regarde", "ignore"])


def suite_au_hasard(graine):
    """-> trajets partis. Un régisseur factice accepte tout, puis arrive ou abandonne, et pose l'arrêt d'un « stop » reçu
    sur la route. `libre` : tenu par le TEST, faux après un stop de David, une Route OFF, un « ignore » de sa cible ou un STOP
    IMPRO qui l'a trouvé arrêté de lui-même ou en trajet ; seul un go (ou une Route ON) de David le rend."""
    h, sel, t, libre, roule, departs = random.Random(graine), pret(), 200.0, True, None, 0

    def route(etat, arret=False):
        sel.sur_route_state(etat, t)
        sel.sur_seance(dict(EN_ROUTE, arret_vocal=arret), t)
    for _ in range(400):
        t = round(t + h.choice((0.1, 0.1, 0.5, 3.0, 20.0)), 1)
        sel.sur_tableau(sel.tableau_recu, t)
        acte = h.choice(ACTES)
        arrete_seul = sel.route_state != "on" or sel.arret_vocal
        if acte == "propose":
            sel.sur_proposition(json.dumps({"n": 7, "quoi": "aller_voir", "cible": "banc", "pourquoi": ""}), t)
        elif acte == "fin" and roule is not None:
            ok, roule = h.random() < 0.7, None
            finir(sel, t, *(("arrived", "arrived") if ok else ("aborted", "stalled")), route="arrived" if ok else "off")
        elif acte in ("stop", "voix", "off"):
            STOPS[{"stop": "console", "voix": "voix", "off": "route_off"}[acte]](sel, t)
            libre = False
            if acte == "off":
                roule = None
                route("off")
        elif acte == "on":
            sel.sur_route_on(t)
            roule = None
            route("on")
            libre = libre or sel.verrou is None
        elif acte == "go":
            sel.sur_console({"cmd": "go"}, t)
            libre = True
        elif acte == "ignore":
            libre = libre and roule is None
            sel.sur_console({"cmd": "ignore", "cible": "banc"}, t)
        elif acte == "impro":
            due_a_david = roule is None and sel.reprise is not None and not sel.reprise["sienne"]
            libre = libre and (due_a_david or not arrete_seul)
            sel.sur_impro("off", t)
        elif acte == "allume":
            sel.sur_impro("on", t)
        elif acte == "parole":
            sel.sur_parole("dis", t)
        elif acte == "regarde":
            bouche(sel, {"cmd": "pause", "origine": "david", "cote": "gauche"}, t)
        sel.tick(t)
        for o in ordres(sel.vider_sorties()):
            if o["cmd"] == "stop":
                if roule is not None:
                    roule = None
                    finir(sel, t, "aborted", "cancelled", route="off")
                elif sel.route_state == "on":
                    route("on", arret=True)
            elif o["cmd"] == "go":
                if o["origine"] == "didier" and sel.bugs.sous_stop:
                    continue        # le vrai régisseur l'ignore : l'arrêt qu'il tient est de David
                assert o["origine"] == "david" or libre, (graine, t, o)
                roule = None
                route("on")
            else:
                assert libre and not sel.bugs.sous_stop, (graine, t, o)
                departs, roule = departs + 1, o
                repondre(sel, t, demande=o)
                route("goto")
        sel.vider_sorties()
    return departs


def test_au_hasard_aucun_depart_invente_sans_go_de_david():
    assert sum(suite_au_hasard(graine) for graine in range(100)) > 300
