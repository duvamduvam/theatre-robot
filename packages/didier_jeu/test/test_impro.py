"""STOP IMPRO (lot I1a, 28/12) [sécurité] : l'unique interrupteur des initiatives (didier_jeu/impro.py).

Valeurs et instants GRAVÉS (ticks de 0,1 s, vrais réglages). Mutations contrôlées le 28/12, chacune rougit ici :
allumée au démarrage ; délai de 3 s porté à 30 ; e_stop ignoré ; verrou du corps sûr ignoré ; « on » accepté sans
battement ; coupure d'une expression retirée ; « joue avec » compté comme une initiative ; un stop, ou un go, envoyé
au régisseur en éteignant ; étape suivante d'une approche gardée ; reprise d'une lubie gardée ; proposition pesée
quand même ; séquence de David coupée aussi. Le 29/12, pivot de sa lubie : jamais coupé ; coupé sans regarder la
reprise, le geste engagé, l'engagement qui roule ou l'accusé ; « dis go » écrit pendant un ordre de David."""
import json

import pytest

from conftest import fabriquer
from didier_jeu.relais import RelaisSeul
from test_bug import animations, arriver, decisions, demander_la_sienne, jeux, repos, suivre
from test_bug import jouer as jouer_en_scene
from test_selecteur import (BANC, GO_DAVID, GO_DIDIER, PIVOT_LUBIE, STOP_DAVID, STOP_DIDIER, boite, journal, jouer, marche,
                            moves, reponse_pivot)

ARME = {"etat": "ARME", "cause": "", "zone": "LIBRE"}
VERROU = {"etat": "VERROU", "cause": "capteur_perdu", "zone": "LIBRE"}
VERROU_E_STOP = {"etat": "VERROU", "cause": "e_stop", "zone": "LIBRE"}
PRESENCE = {"presence": True}


def on(s, t):
    s.sur_impro('"on"', t)


def off(s, t):
    s.sur_impro('"off"', t)


def bat(s, t):
    s.sur_console(PRESENCE, t)


def etats(out):
    """[(t, impro, cause)] de jeu/impro_state."""
    return [(o[0], e["impro"], e["cause"]) for o in out if o[1] == "impro_state" for e in [json.loads(o[2])]]


def sequences(out):
    return [(o[0], o[2]) for o in out if o[1] == "animation"]


def etat(sel):
    return ("on" if sel.impro.allumee else "off", sel.impro.cause)


# ================================================================ l'interrupteur
def test_eteinte_au_demarrage_et_dite():
    sel = fabriquer(impro=False)
    assert sel.vider_sorties()[0] == ("impro_state", '{"impro": "off", "cause": "demarrage", "t_ms": 0}')
    # Page ouverte, personne n'a rien allumé : une minute d'ennui, un visiteur, deux objets, aucune initiative.
    out = jouer(sel, 0.0, 60.0, [(0.0, marche), (20.0, lambda s, t: s.sur_poi_event({"event": "enter", "poi": "banc"}, t))],
                continu=lambda s, t: (bat(s, t), boite(5.0, 15.0)(s, t)))
    assert sequences(out) == [] and moves(out) == []
    # Suivre quelqu'un du regard n'est pas une initiative.
    assert {a for _, a, _ in decisions(out)} <= {"regarder", "rien"} and [o for o in out if o[1] == "look"]
    assert [p["pourquoi"] for _, p in journal(out, "maintien") if p["reaction_a"] == ["banc"]] == [
        "il continue (rester tranquille) : impro coupée"]


def test_david_l_allume_et_l_eteint():
    sel = fabriquer(impro=False)
    sel.vider_sorties()
    out = jouer(sel, 0.0, 6.0, [(1.0, on), (5.0, off)], continu=bat)
    assert etats(out) == [(1.0, "on", "cmd"), (5.0, "off", "cmd")]
    assert [p["pourquoi"] for _, p in journal(out, "interrupteur")] == [
        "David allume l'impro : il peut prendre des initiatives",
        "impro coupée (David l'a éteinte) : plus aucune initiative"]


def test_trois_secondes_sans_battement_l_eteignent_et_elle_ne_se_rallume_pas_seule():
    page = lambda s, t: bat(s, t) if t <= 5.0 or t >= 20.0 else None  # noqa: E731
    sel = fabriquer(impro=False)
    sel.vider_sorties()
    out = jouer(sel, 0.0, 60.0, [(1.0, on)], continu=page)
    assert etats(out) == [(1.0, "on", "cmd"), (8.0, "off", "sans_superviseur")]
    assert [t for t, _ in sequences(out) if t > 8.0] == []


def test_un_trou_de_moins_de_trois_secondes_ne_l_eteint_pas():
    sel = fabriquer(impro=False)
    sel.vider_sorties()
    out = jouer(sel, 0.0, 10.0, [(1.0, on)], continu=lambda s, t: bat(s, t) if t <= 5.0 or t >= 7.9 else None)
    assert etats(out) == [(1.0, "on", "cmd")]


@pytest.mark.parametrize("arret, cause", [
    (lambda s, t: s.sur_e_stop(True, t), "e_stop"),
    (lambda s, t: s.sur_corps_sur(VERROU_E_STOP, t), "e_stop"),
    (lambda s, t: s.sur_corps_sur(VERROU, t), "corps_sur"),
], ids=["e_stop", "e_stop_vu_par_le_corps_sur", "verrou_du_corps_sur"])
def test_arret_d_urgence_et_verrou_l_eteignent_a_la_reception_la_levee_ne_la_rallume_pas(arret, cause):
    sel = fabriquer()
    arret(sel, 1.0)                          # sans attendre un tick
    assert etat(sel) == ("off", cause)
    assert json.loads([s[1] for s in sel.vider_sorties() if s[0] == "impro_state"][0]) == {
        "impro": "off", "cause": cause, "t_ms": 1000}
    sel.sur_impro("on", 2.0)                 # refusé tant que la cause dure
    assert etat(sel) == ("off", cause)
    assert [s[2]["code"] for s in sel.vider_sorties() if s[:2] == ("journal", "refus")] == [cause]
    sel.sur_e_stop(False, 3.0)
    sel.sur_corps_sur(ARME, 3.0)
    sel.tick(3.1)
    assert etat(sel) == ("off", cause)
    sel.sur_impro("on", 4.0)
    assert etat(sel) == ("on", "cmd")


def test_l_etat_bat_toutes_les_2_s_et_dit_l_etat_du_moment():
    sel = fabriquer(impro=False)
    sel.vider_sorties()
    vus = []
    for i in range(80):                      # 8 s de ticks, « on » à 1 s, plus de page après 3 s
        t = round(i * 0.1, 1)
        if t <= 3.0:
            bat(sel, t)
        if t == 1.0:
            on(sel, t)
        sel.tick(t)
        sel.impro.rafraichir(t)
        vus += [(t,) + s for s in sel.vider_sorties()]
    assert etats(vus) == [(1.0, "on", "cmd"), (3.0, "on", "cmd"), (5.0, "on", "cmd"), (6.0, "off", "sans_superviseur")]


def test_on_refuse_sans_page_et_la_cause_se_lit():
    sel = fabriquer(impro=False)
    sel.sur_impro("on", 1.0)                 # jamais de battement
    assert etat(sel) == ("off", "sans_superviseur")
    bat(sel, 2.0)
    sel.sur_impro("on", 5.0)                 # le dernier a 3 s
    assert etat(sel) == ("off", "sans_superviseur")
    bat(sel, 6.0)
    sel.sur_impro("on", 6.1)
    assert etat(sel) == ("on", "cmd")


def test_off_toujours_accepte_et_illisible_ne_change_rien():
    for poser in (lambda s: None, lambda s: s.sur_e_stop(True, 0.5), lambda s: s.sur_corps_sur(VERROU, 0.5)):
        sel = fabriquer(impro=False)
        poser(sel)
        sel.vider_sorties()
        sel.sur_impro("off", 1.0)
        assert etat(sel) == ("off", "cmd") and [s[0] for s in sel.vider_sorties()] == ["impro_state"]
    for brut in ("", "oui", "true", "1", '{"impro": "off"}', None):
        sel = fabriquer()
        sel.sur_impro(brut, 1.0)
        assert etat(sel) == ("on", "cmd") and [s[1] for s in sel.vider_sorties()] == ["refus"]


# ================================================================ ce qu'elle coupe
def test_une_expression_en_cours_est_coupee_tout_de_suite():
    out = jouer_en_scene(repos(), 30.0, [(0.0, lambda s, t: setattr(s.bugs, "inventaire", ())), (6.0, off)])
    assert sequences(out) == [(4.0, "spont-a"), (6.0, False)]
    assert journal(out, "annulation")[0][0] == 6.0 and moves(out) == []


def test_une_expression_lancee_mais_pas_encore_vue_est_coupee():
    """animations_node n'a encore rien dit, ou dit un état plus ancien."""
    sel = fabriquer()
    assert sequences(jouer(sel, 0.0, 4.0)) == [(4.0, "spont-a")]
    off(sel, 4.05)
    assert [s[1] for s in sel.vider_sorties() if s[0] == "animation"] == [False]
    sel = fabriquer()
    jouer(sel, 0.0, 4.0)
    sel.sur_animation_state("moon-walk", 4.02)           # lancée par David juste avant la sienne : pas coupée
    off(sel, 4.05)
    assert [s for s in sel.vider_sorties() if s[0] == "animation"] == []
    sel.sur_animation_state("spont-a", 4.1)              # la sienne paraît enfin
    assert [s for s in sel.vider_sorties() if s[0] == "animation"] == [("animation", False)]


def test_une_expression_dont_un_ordre_a_pris_la_place_est_coupee_aussi_pas_l_ordre():
    sel = fabriquer()
    jouer(sel, 0.0, 4.0)
    sel.sur_animation_state("spont-a", 4.1)
    sel.sur_chat_move_bouche({"cmd": "avancer", "metres": 1.0, "origine": "david"}, 4.5)
    engage = sel.en_cours
    sel.vider_sorties()
    off(sel, 5.0)
    assert sel.en_cours is engage and engage.origine == "david"
    assert [s for s in sel.vider_sorties() if s[0] in ("animation", "chat_move")] == [("animation", False)]


def test_l_annonce_d_un_bug_et_un_bug_en_jeu_sont_coupes():
    out = jouer_en_scene(repos(), 30.0, [(5.0, off)])
    assert decisions(out) == [(4.0, "bug", "begaiement")] and sequences(out) == []
    assert journal(out, "annulation")[0][1]["pourquoi"].startswith("BUG JOUÉ annulé : impro coupée")
    out = jouer_en_scene(repos(), 30.0, [(7.0, off)])
    assert animations(out) == [(6.0, "begaiement"), (7.0, False)] and moves(out) == []
    assert jeux(out)[-2:] == [(7.1, "coupe"), (27.0, None)]


def test_rallumer_pendant_son_bug_ne_le_coupe_pas():
    """Un « on » redit n'est pas un ordre qui coupe : le bug parti à 6 s va au bout."""
    out = jouer_en_scene(repos(), 30.0, [(7.0, on)])
    assert animations(out)[0] == (6.0, "begaiement") and False not in [n for _, n in animations(out)]
    assert "coupe" not in [quoi for _, quoi in jeux(out)]


def test_le_verrou_de_la_console_survit_a_l_interrupteur():
    """Ni « off » ni « on » ne lèvent le « stop » de David : seul son « go » le fait."""
    sel = fabriquer()
    out = jouer(sel, 0.0, 60.0, [(0.0, marche), (1.0, lambda s, t: s.sur_console({"cmd": "stop"}, t)),
                                 (2.0, off), (3.0, on)], continu=bat)
    assert moves(out) == [(1.0, STOP_DAVID)] and sel.verrou is not None
    assert etat(sel) == ("on", "cmd")
    sel.sur_console({"cmd": "go"}, 61.0)
    assert sel.verrou is None


def test_ce_que_david_a_lance_continue():
    # Une séquence, un bug et une danse de la page.
    for nom in ("moon-walk", "coupure", "danse_reality"):
        out = jouer_en_scene(repos(), 10.0, [(1.0, lambda s, t, n=nom: s.sur_animation_state(n, t)), (2.0, off)])
        assert sequences(out) == [], nom
    # « Joue avec » : son accueil n'est pas coupé, et il continue de s'occuper d'elle, éteinte comprise.
    sel = fabriquer({"gains.accueil": 3.0})
    visiteur = boite(1.0, 40.0)
    out = jouer(sel, 0.0, 1.2, continu=visiteur)
    out = jouer(sel, 1.3, 30.0, [(1.3, lambda s, t: s.sur_console({"cmd": "joue_avec"}, t)), (3.0, off)],
                continu=visiteur)
    assert sequences(out) == [(1.3, "bonjour-a")]
    assert {a for t, a, _ in decisions(out) if t > 3.0} == {"regarder", "approcher"}


def test_proposition_du_scenariste_refusee_s_arreter_compris():
    for quoi in ("s_arreter", "tic"):
        sel = fabriquer()
        marche(sel, 0.0)
        off(sel, 1.0)
        sel.vider_sorties()
        sel.sur_proposition(json.dumps({"quoi": quoi, "cible": None, "pourquoi": "x"}), 2.0)
        assert [(s[1], s[2]["code"]) for s in sel.vider_sorties()] == [("refus", "impro_coupee")]
    sel = fabriquer()                        # témoin : allumée, elle l'arrête
    marche(sel, 0.0)
    sel.vider_sorties()
    sel.sur_proposition('{"quoi": "s_arreter", "cible": null, "pourquoi": "x"}', 2.0)
    assert sel.vider_sorties()[0] == ("chat_move", STOP_DIDIER)


# ================================================================ ce qui reste, impro éteinte
def test_les_ordres_de_david_passent():
    sel = fabriquer(impro=False)
    sel.presence_t = None
    out = jouer(sel, 0.0, 40.0, [
        (0.0, marche),
        (1.0, lambda s, t: s.sur_chat_move_bouche("stop", t)),
        (2.0, lambda s, t: s.sur_chat_move_bouche("go", t)),
        (3.0, lambda s, t: s.sur_chat_move_bouche({"cmd": "avancer", "metres": 1.0, "origine": "david"}, t)),
        (5.0, lambda s, t: s.sur_console({"cmd": "stop"}, t)),
        (6.0, lambda s, t: s.sur_console({"cmd": "go"}, t)),
        (7.0, lambda s, t: s.sur_chat_move_bouche({"cmd": "stop", "origine": "didier"}, t)),
    ])
    assert moves(out) == [(1.0, STOP_DAVID), (2.0, GO_DAVID), (3.0, {"cmd": "avancer", "metres": 1.0, "origine": "david"}),
                          (5.0, STOP_DAVID), (6.0, GO_DAVID), (7.0, STOP_DIDIER), (24.1, GO_DIDIER)]


def test_regarde_puis_repart():
    """« Regarde » est une demande de David : son arrêt garde sa reprise, impro éteinte ou qu'on éteint."""
    for evenements in ([], [(4.0, off)]):
        sel = fabriquer(impro=bool(evenements))
        out = jouer(sel, 0.0, 30.0, [(0.0, marche), (2.0, lambda s, t: s.sur_chat_move_bouche(
            {"cmd": "pause", "origine": "david", "cote": "gauche"}, t))] + evenements)
        assert moves(out) == [(2.0, STOP_DIDIER), (19.1, GO_DIDIER)]


# ================================================================ les roues : le pivot de sa lubie, rien d'autre
def lubie(jusqu_a, evenements=(), **options):
    """Sur sa route, un objet passe à 1 s : lubie réclamée, puis arrêt (pivot) 3 s plus tard."""
    sel = fabriquer(**options)
    return sel, jouer(sel, 0.0, jusqu_a, [(0.0, marche), (1.0, lambda s, t: s.sur_poi_event(
        {"event": "enter", "poi": "banc"}, t))] + list(evenements))


def test_temoin_la_lubie_s_arrete_puis_repart_seule():
    _, out = lubie(40.0, [(4.5, reponse_pivot("banc"))])
    assert moves(out) == [(4.3, PIVOT_LUBIE("banc")), (21.4, GO_DIDIER)]


def test_eteindre_ne_touche_pas_a_la_route():
    sel, out = lubie(60.0, [(3.0, off)])     # lubie réclamée, pas encore arrêtée : il continue sa route
    assert [a for _, a, _ in decisions(out)] == ["lubie"] and moves(out) == []
    assert sel.route_state == "on" and sel.verrou is None
    sel = fabriquer()
    marche(sel, 0.0)
    sel.vider_sorties()
    off(sel, 1.0)
    assert [s[0] for s in sel.vider_sorties()] == ["impro_state", "journal", "intention"]


def route(etat):
    return lambda s, t: s.sur_route_state(etat, t)


def pivot_fini(s, t):
    """Dans l'ordre de route_driver : l'issue, puis l'état."""
    s.sur_goto_result({"name": "pivot +45°", "result": "arrived", "reason": "arrived", "travelled": 0.0}, t)
    s.sur_route_state("arrived", t)


ACCEPTE, ROULE = (4.5, reponse_pivot("banc")), (4.6, route("goto"))


@pytest.mark.parametrize("quand, evenements, stop", [
    (4.35, [], [(4.4, STOP_DIDIER)]),                       # demandé : le régisseur l'exécuterait après
    (4.35, [(4.5, reponse_pivot("banc", "deja_face"))], [(4.4, STOP_DIDIER)]),     # refusé ensuite : il s'est arrêté (T222)
    (4.55, [ACCEPTE], [(4.6, STOP_DIDIER)]),
    (6.0, [ACCEPTE, ROULE], [(6.0, STOP_DIDIER)]),
    (9.0, [ACCEPTE, ROULE], [(9.0, STOP_DIDIER)]),          # l'engagement a fini à 7,4 s, le pivot non
    (9.0, [ACCEPTE, ROULE, (8.0, pivot_fini)], []),         # déjà arrêté : rien à dire aux roues
], ids=["demande", "demande_puis_refuse", "accepte", "roule", "roule_encore", "fini"])
def test_eteindre_coupe_le_pivot_de_sa_lubie_et_l_arret_reste_pose(quand, evenements, stop):
    """Un « stop » d'origine « didier », ni go ni verrou : arrêté, il le reste jusqu'au go de David."""
    sel, out = lubie(60.0, evenements + [(quand, off)])
    assert moves(out) == [(4.3, PIVOT_LUBIE("banc"))] + stop
    assert sel.verrou is None and sel.reprise is None
    assert sel.intention(60.0)["pourquoi"] == "impro coupée — dis go"
    sel.sur_console({"cmd": "go"}, 61.0)
    assert sel.vider_sorties()[0] == ("chat_move", GO_DAVID)


VERS_LE_BANC = {"cmd": "aller_voir", "objet": BANC.nom, "id": BANC.id, "origine": "david"}


@pytest.mark.parametrize("evenements, ordres", [
    # Son « go » pendant le pivot : le régisseur le retient et relance à l'arrivée, un « stop » le perdrait.
    ([(5.0, lambda s, t: s.sur_console({"cmd": "go"}, t))], [(5.0, GO_DAVID)]),
    # Son geste roule à la place du pivot, vu ou pas encore.
    ([(5.0, lambda s, t: s.sur_chat_move_bouche(VERS_LE_BANC, t))], [(5.0, VERS_LE_BANC)]),
    ([(5.0, lambda s, t: s.sur_chat_move_bouche(VERS_LE_BANC, t)), (5.2, route("goto"))], [(5.0, VERS_LE_BANC)]),
    ([(5.0, route("on"))], []),                             # il a remis la route
    ([(5.0, lambda s, t: s.sur_console({"cmd": "stop"}, t))], [(5.0, STOP_DAVID)]),
], ids=["go", "geste", "geste_vu", "route_on", "stop"])
def test_eteindre_ne_coupe_jamais_un_ordre_de_david(evenements, ordres):
    _sel, out = lubie(6.5, [ACCEPTE, ROULE, (6.0, off)] + evenements)
    assert moves(out) == [(4.3, PIVOT_LUBIE("banc"))] + ordres


def test_pendant_un_ordre_de_david_la_page_ne_dit_pas_dis_go():
    """T222 : la reprise de sa lubie tombe toujours, mais il roule pour David."""
    sel, _out = lubie(6.5, [ACCEPTE, ROULE, (5.0, lambda s, t: s.sur_chat_move_bouche(VERS_LE_BANC, t)), (6.0, off)])
    assert sel.reprise is None and sel.en_cours.origine == "david"
    assert sel.intention(6.5)["pourquoi"] == "David : aller voir « banc » → il y va tout de suite"


def test_son_approche_finit_l_etape_en_cours_sans_la_suivante():
    """Se tourner puis avancer : éteinte pendant le pivot, il n'avance pas ; aucun stop, aucun go."""
    sel = fabriquer({"gains.approcher": 5.0})
    sel.sur_seance({"seance": "en_cours", "arret_vocal": False}, 0.0)
    sel.sur_route_state("on", 0.0)
    out = jouer(sel, 0.0, 3.0, continu=boite(1.0, 3.0, azimut=0.5))
    assert [m for _, m in moves(out)] == [{"cmd": "tourner", "angle_deg": -15.0, "origine": "didier"}]
    sel.sur_route_state("goto", 3.1)
    off(sel, 3.2)
    assert sel.en_cours is not None           # suivie jusqu'à son terme
    sel.sur_goto_result({"name": None, "result": "arrived"}, 4.0)
    sel.sur_route_state("arrived", 4.0)
    assert moves(jouer(sel, 4.1, 60.0)) == [] and sel.en_cours is None


def test_un_ordre_de_david_suspendu_par_son_arret_lui_est_rendu():
    sel = fabriquer()
    marche(sel, 0.0)
    ordre = {"cmd": "aller_voir", "objet": BANC.nom, "id": BANC.id, "origine": "david"}
    sel.sur_chat_move_bouche(ordre, 1.0)
    sel.relayer_stop("didier", "regisseur", 2.0)
    sel.vider_sorties()
    out = jouer(sel, 2.1, 30.0, [(3.0, off)])
    # Rendu, puis arrêté : le régisseur de ce banc ne répond pas (spec S1, 7 quinquies).
    assert [m for _, m in moves(out)] == [ordre, {"cmd": "stop", "origine": "didier"}]
    # Devenu trop ancien (on lui a parlé plus d'une minute), il tombe, et son arrêt à lui reste posé : pas de go.
    sel = fabriquer()
    marche(sel, 0.0)
    sel.sur_chat_move_bouche(ordre, 1.0)
    sel.relayer_stop("didier", "regisseur", 2.0)
    sel.vider_sorties()
    out = jouer(sel, 2.1, 100.0, [(3.0, off)] + [(t, lambda s, t: s.sur_parole("et puis", t)) for t in (15.0, 30.0, 45.0, 60.0)])
    assert moves(out) == [] and sel.reprise is None


@pytest.mark.parametrize("arrivee", [6.3, 11.0], ids=["en_vol", "en_retard"])
def test_eteinte_pendant_la_halte_de_son_bug_il_reste_arrete(arrivee):
    """La halte est déjà chez le régisseur : elle s'exécute, aucun bug ne part, et aucun go ne la suit."""
    sel = demander_la_sienne()
    off(sel, 6.1)
    sel.vider_sorties()
    assert suivre(sel, 6.2, arrivee, v=0.5) == []
    sel.sur_route_state("goto", arrivee)
    arriver(sel, arrivee)
    assert suivre(sel, arrivee + 0.1, 70.0) == [] and sel.reprise is None


# ================================================================ mode dégradé
def test_mode_degrade_la_dit_eteinte_et_ignore_l_interrupteur():
    r = RelaisSeul("x")
    assert r.vider_sorties()[0] == ("impro_state", '{"impro": "off", "cause": "demarrage", "t_ms": 0}')
    r.sur_impro("on", 1.0)
    r.sur_e_stop(True, 1.0)
    assert r.vider_sorties() == []
