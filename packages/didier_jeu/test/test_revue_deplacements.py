"""Déplacements engagés : ce qui les arrête, et ce qui ne les fait jamais avancer (revue externe du 31/12) [sécurité].
Instants et ordres GRAVÉS (ticks de 0,1 s)."""
import pytest

from conftest import fabriquer
from test_bug import ARME, VERROU, anims, repos
from test_impro import ACCEPTE, ROULE, lubie, off, pivot_fini
from test_selecteur import BANC, GO_DAVID, PIVOT_LUBIE, STOP_DAVID, STOP_DIDIER, boite, jouer, journal, marche, moves
from test_trajet import ordres

EXIGEANT = {"superviseur.mode": "exigeant"}
TOURNER = {"cmd": "tourner", "angle_deg": -15.0, "origine": "david"}
AVANCER = {"cmd": "avancer", "metres": 1.0, "origine": "david"}
VOIR = {"cmd": "aller_voir", "objet": BANC.nom, "id": BANC.id, "origine": "david"}
VA_LA_P1 = {"cmd": "va_la", "cible": "p1"}
PIVOT = "pivot -15°"


def console(**ordre):
    return lambda s, t: s.sur_console(ordre, t)


def battements(debut, fin):
    """La page, deux fois par seconde."""
    return [(debut + k / 2, console(presence=True)) for k in range(int((fin - debut) * 2) + 1)]


def bouche(demande):
    return lambda s, t: s.sur_chat_move_bouche(demande, t)


def route(etat):
    return lambda s, t: s.sur_route_state(etat, t)


def accepte(demande, nom):
    return lambda s, t: s.sur_move_reply({"demande": demande, "effect": "accepted", "reason": None, "name": nom,
                                          "source": "director"}, t)


def issue(nom, resultat="arrived"):
    return lambda s, t: s.sur_goto_result({"name": nom, "result": resultat, "reason": resultat, "travelled": 0.0}, t)


# ================================================================ 1. le superviseur exigé disparaît
GESTE = [(1.0, bouche(VOIR)), (1.2, accepte(VOIR, "banc")), (1.3, route("goto"))]
VA_LA = [(1.0, console(cmd="va_la", cible="banc")), (1.2, accepte(VOIR, "banc")), (1.3, route("goto"))]


@pytest.mark.parametrize("depart", [GESTE[:1], GESTE[:2], GESTE, VA_LA],
                         ids=["demande", "accepte", "roule", "va_la"])
def test_1_superviseur_perdu_un_seul_stop_et_rien_ne_repart_a_son_retour(depart):
    """Dernier battement à 1,5 s, silence toléré 1 s : arrêt à 2,6 s. La page revient à 10 s : seul le go de David relance."""
    sel = fabriquer(EXIGEANT, pools={})
    out = jouer(sel, 0.0, 90.0, [(0.0, marche)] + battements(0.0, 1.5) + depart + battements(10.0, 90.0) + [
        (2.8, issue("banc", "aborted")), (2.8, route("off")), (80.0, console(cmd="go"))])
    assert moves(out) == [(1.0, VOIR), (2.6, STOP_DAVID), (80.0, GO_DAVID)]
    assert sel.en_cours is None and sel.reprise is None


def test_1_la_raison_dite_est_l_absence_du_superviseur():
    sel = fabriquer(EXIGEANT, pools={})
    out = jouer(sel, 0.0, 5.0, [(0.0, marche)] + battements(0.0, 1.5) + GESTE)
    assert (sel.geste_corps["etat"], sel.geste_corps["raison"]) == ("abandonne", "sans_superviseur")
    assert [(t, p["pourquoi"]) for t, p in journal(out, "superviseur")] == [
        (2.6, "personne ne surveille plus (page fermée) pendant un déplacement → comme un « stop » de David")]


def test_1_joue_avec_ne_repart_pas_au_retour():
    """« Joue avec » dure encore quand la page revient : l'approche ne se relance pas d'elle-même."""
    sel = fabriquer(dict(EXIGEANT, **{"console.joue_avec_s": 60.0, "refractaire_s.deplacement": 0.0}), pools={})
    out = jouer(sel, 0.0, 40.0, [(0.0, marche), (1.0, console(cmd="joue_avec", cible="p1"))] + battements(0.0, 3.0)
                + [(t / 10, accepte(AVANCER, "avance 1 m")) for t in range(11, 40)] + battements(10.0, 40.0),
                continu=boite(0.0, 40.0, azimut=0.0))
    assert [m for _, m in moves(out)] == [AVANCER, STOP_DAVID] and moves(out)[1][0] == 4.1


def test_1_le_pivot_de_sa_lubie_s_arrete_meme_son_engagement_fini():
    """L'engagement a fini à 7,4 s, le pivot roule encore."""
    sel = fabriquer(EXIGEANT)
    out = jouer(sel, 0.0, 60.0, [(0.0, marche), (1.0, lambda s, t: s.sur_poi_event({"event": "enter", "poi": "banc"}, t)),
                                 ACCEPTE, ROULE] + battements(0.0, 8.0) + battements(12.0, 60.0))
    assert moves(out) == [(4.3, PIVOT_LUBIE("banc")), (9.1, STOP_DAVID)]


def test_1_un_reviens_en_attente_ne_part_pas_au_retour():
    """Il attend que la manœuvre annulée finisse : la page disparaît, puis revient avant."""
    sel = fabriquer(EXIGEANT, pools={})
    out = jouer(sel, 0.0, 60.0, [(0.0, marche)] + battements(0.0, 2.0) + GESTE + [(2.5, console(cmd="reviens"))]
                + battements(4.0, 60.0) + [(4.2, route("off"))])
    assert "go" not in [m["cmd"] for _, m in moves(out)]


def test_1_superviseur_suppose_rien_ne_change():
    out = jouer(fabriquer(pools={}), 0.0, 20.0, [(0.0, marche)] + battements(0.0, 1.5) + GESTE)
    assert moves(out) == [(1.0, VOIR)]


def test_1_a_l_arret_le_superviseur_perdu_n_arrete_rien():
    """Route arrêtée, aucun déplacement engagé : ni stop, ni verrou, il parle et bouge la tête comme avant."""
    sel = fabriquer(EXIGEANT, pools={})
    assert moves(jouer(sel, 0.0, 20.0, [(0.0, route("off"))] + battements(0.0, 1.5))) == [] and sel.verrou is None


def test_1_sur_sa_route_sans_geste_un_seul_stop():
    sel = fabriquer(EXIGEANT, pools={})
    out = jouer(sel, 0.0, 30.0, [(0.0, marche)] + battements(0.0, 1.5) + battements(10.0, 30.0))
    assert moves(out) == [(2.6, STOP_DAVID)] and sel.verrou == "voix"


@pytest.mark.parametrize("page_revient, attendu", [(False, [(2.6, STOP_DAVID)]), (True, [(2.6, STOP_DAVID), (20.0, GO_DAVID)])])
def test_1_un_go_dit_ne_relance_que_sous_surveillance(page_revient, attendu):
    sel = fabriquer(EXIGEANT, pools={})
    out = jouer(sel, 0.0, 30.0, [(0.0, marche)] + battements(0.0, 1.5) + (battements(10.0, 30.0) if page_revient else [])
                + [(20.0, bouche(GO_DAVID))])
    assert moves(out) == attendu
    reponses = [(o[1]["effect"], o[1]["reason"]) for _, *o in out if o[0] == "chat_move_reply"]
    assert reponses == [("accepted", None) if page_revient else ("dropped", "sans_superviseur")]


def test_1_sa_reprise_ne_part_pas_au_retour_de_la_page():
    """Il s'est arrêté de lui-même, la page meurt puis revient : il attend un go."""
    sel = fabriquer(EXIGEANT, pools={})
    out = jouer(sel, 0.0, 110.0, [(0.0, marche), (1.0, bouche(STOP_DIDIER))] + battements(0.0, 1.5)
                + [(1.1, lambda s, t: s.sur_route_state("on", t))] + battements(60.0, 110.0))
    assert "go" not in [m["cmd"] for _, m in moves(out)] and sel.reprise is None


# ================================================================ 2. « tourner » fini : avancer se revérifie
def approche(sel, pivot_fini_a, evenements=(), vu=(0.0, 30.0), hauteur=0.4, t1=30.0):
    """« Va là p1 » à 2,5 s : le pivot, puis son issue."""
    return jouer(sel, 0.0, t1, [(0.0, marche), (2.5, console(**VA_LA_P1)), (2.6, accepte(TOURNER, PIVOT)),
                                (2.7, route("goto")), (pivot_fini_a, issue(PIVOT)), (pivot_fini_a, route("arrived"))]
                 + list(evenements), continu=boite(*vu, azimut=0.5, hauteur=hauteur))


def renonce(out):
    return [(t, p["pourquoi"]) for t, p in journal(out, "refus")]


def test_2_toujours_la_et_loin_il_avance():
    out = approche(fabriquer(pools={}), 4.0, t1=5.0)
    assert moves(out) == [(2.5, TOURNER), (4.0, AVANCER)]


@pytest.mark.parametrize("fait, vu, pourquoi", [
    ([(3.95, lambda s, t: s.sur_person_box(0.0, 0.55, 0.9, t))], (0.0, 3.8), "déjà trop près de p1"),
    ([], (0.0, 2.6), "il ne voit plus p1"),
    ([(3.95, lambda s, t: s.pistes._courante.__setattr__("id", "p2"))], (0.0, 30.0), "il ne voit plus p1"),
    ([(3.95, lambda s, t: s.sur_route_off(t))], (0.0, 30.0), "il est arrêté jusqu'au go de David"),
], ids=["trop_pres", "perdue", "une_autre", "route_off"])
def test_2_apres_le_pivot_il_renonce_et_dit_pourquoi(fait, vu, pourquoi):
    """La piste : reprise comprise, test_boucle_trajet (test_5_*)."""
    out = approche(fabriquer({"pistes.perte_s": 1.0}, pools={}), 4.0, fait, vu, t1=60.0)
    assert moves(out) == [(2.5, TOURNER)]
    assert renonce(out) == [(4.0, f"tourné vers p1, il n'avance pas : {pourquoi}")]


def test_2_route_coupee_pendant_le_pivot_le_geste_est_abandonne_sans_reprise():
    """Pas « arrivé » : David l'a arrêté, et l'arrêt que Didier avait décidé avant n'est plus repris."""
    sel = fabriquer(pools={})
    approche(sel, 4.0, t1=3.9)
    sel.sur_route_off(3.95)
    issue(PIVOT)(sel, 4.0)
    assert (sel.en_cours, sel.reprise, sel.geste_corps["etat"]) == (None, None, "abandonne")


def test_2_le_superviseur_perdu_depuis_le_dernier_tick_compte():
    sel = fabriquer(EXIGEANT, pools={})
    out = jouer(sel, 0.0, 3.5, [(0.0, marche)] + battements(0.0, 2.5) + [
        (2.5, console(**VA_LA_P1)), (2.6, accepte(TOURNER, PIVOT)), (2.7, route("goto"))], continu=boite(0.0, 3.5, azimut=0.5))
    assert moves(out) == [(2.5, TOURNER)]
    issue(PIVOT)(sel, 3.55)                     # 1,05 s de silence, le tick suivant n'est pas passé
    assert ordres(sel.vider_sorties()) == [STOP_DAVID] and sel.en_cours is None


AVANCE = [(4.2, accepte(AVANCER, "avance 1 m")), (4.3, route("goto"))]


@pytest.mark.parametrize("fait, vu, quand", [
    ([(5.0, lambda s, t: s.sur_person_box(0.0, 0.95, 0.9, t))], (0.0, 4.9), 5.0),
    ([], (0.0, 5.0), 7.0),              # plus vue depuis 2 s
], ids=["trop_pres", "perdue"])
def test_2_pendant_qu_il_avance_la_personne_reste_surveillee(fait, vu, quand):
    out = approche(fabriquer(pools={}), 4.0, AVANCE + fait, vu, t1=12.0)
    assert moves(out) == [(2.5, TOURNER), (4.0, AVANCER), (quand, STOP_DIDIER)]


def test_2_un_trou_de_detection_d_une_seconde_ne_l_arrete_pas():
    sel = fabriquer(pools={})
    out = approche(sel, 4.0, AVANCE + [(6.0 + k / 10, lambda s, t: s.sur_person_box(0.0, 0.4, 0.9, t)) for k in range(30)],
                   (0.0, 5.0), t1=8.5)
    assert moves(out) == [(2.5, TOURNER), (4.0, AVANCER)]


# ================================================================ 4. une issue ne vaut qu'appariée au nom accepté
def test_4_l_issue_d_un_ancien_ordre_avant_l_accord_n_avance_rien():
    sel = fabriquer(pools={})
    out = jouer(sel, 0.0, 5.0, [(0.0, marche), (2.5, console(**VA_LA_P1)), (2.6, issue("ancien-ordre")),
                                (2.8, accepte(TOURNER, PIVOT)), (4.0, issue(PIVOT))], continu=boite(0.0, 5.0, azimut=0.5))
    assert moves(out) == [(2.5, TOURNER), (4.0, AVANCER)]


def test_4_la_sienne_lue_avant_l_accord_attend_son_nom():
    sel = fabriquer(pools={})
    out = jouer(sel, 0.0, 3.5, [(0.0, marche), (2.5, console(**VA_LA_P1)), (2.6, issue(PIVOT)),
                                (2.8, accepte(TOURNER, PIVOT))], continu=boite(0.0, 5.0, azimut=0.5))
    assert moves(out) == [(2.5, TOURNER), (2.8, AVANCER)]


def test_4_une_issue_en_double_ne_vaut_pas_pour_le_meme_ordre_redit():
    """Relue pendant qu'« avancer » attend, puis « avancer » est refusé : le « va là » suivant attend la sienne."""
    refus = lambda s, t: s.sur_move_reply({"demande": AVANCER, "effect": "obstacle", "reason": None, "source": "director"}, t)
    out = jouer(fabriquer(pools={}), 0.0, 21.0, [
        (0.0, marche), (2.5, console(**VA_LA_P1)), (2.6, accepte(TOURNER, PIVOT)), (2.7, route("goto")), (4.0, issue(PIVOT)),
        (4.0, route("arrived")), (4.05, issue(PIVOT)), (4.2, refus), (20.0, console(**VA_LA_P1)),
        (20.2, accepte(TOURNER, PIVOT)), (20.3, route("goto"))], continu=boite(0.0, 30.0, azimut=0.5))
    assert [m for _, m in moves(out)] == [TOURNER, AVANCER, TOURNER]


# ================================================================ 5. ignoré ou échu : l'arrêt est demandé
def test_5_ignore_un_geste_de_david_qui_roule_il_s_arrete():
    out = jouer(fabriquer(pools={}), 0.0, 3.0, [(0.0, marche)] + GESTE + [(2.0, console(cmd="ignore", cible="banc"))])
    assert moves(out) == [(1.0, VOIR), (2.0, STOP_DIDIER)]


def test_5_echeance_sans_issue_il_s_arrete():
    """480 s, la route dit toujours « goto »."""
    out = jouer(fabriquer(pools={}), 0.0, 482.0, [(0.0, marche)] + GESTE)
    assert moves(out) == [(1.0, VOIR), (481.0, STOP_DIDIER)]


@pytest.mark.parametrize("quand, evenements", [(4.35, []), (4.55, [ACCEPTE]), (6.0, [ACCEPTE, ROULE]), (9.0, [ACCEPTE, ROULE])],
                         ids=["demande", "accepte", "roule", "engagement_fini"])
@pytest.mark.parametrize("cible", ["banc", None])
def test_5_ignore_le_pivot_de_sa_lubie_il_s_arrete_jusqu_au_go(quand, evenements, cible):
    _, out = lubie(60.0, evenements + [(quand, console(cmd="ignore", cible=cible))])
    assert moves(out) == [(4.3, PIVOT_LUBIE("banc")), (pytest.approx(quand, abs=0.051), STOP_DIDIER)]


def test_5_ignore_sans_cible_arrete_aussi_le_pivot_quand_il_regarde_quelqu_un():
    boites = [(8.0 + k / 10, lambda s, t: s.sur_person_box(0.3, 0.4, 0.9, t)) for k in range(30)]
    _, out = lubie(60.0, [ACCEPTE, ROULE] + boites + [(10.0, console(cmd="ignore"))])
    assert moves(out) == [(4.3, PIVOT_LUBIE("banc")), (10.0, STOP_DIDIER)]


@pytest.mark.parametrize("quand, evenements, cible", [(6.0, [ACCEPTE, ROULE], "grue"), (9.0, [ACCEPTE, ROULE, (8.0, pivot_fini)], "banc")],
                         ids=["autre_chose", "deja_arrete"])
def test_5_ignorer_autre_chose_ou_un_pivot_fini_n_arrete_rien(quand, evenements, cible):
    _, out = lubie(10.0, evenements + [(quand, console(cmd="ignore", cible=cible))])
    assert moves(out) == [(4.3, PIVOT_LUBIE("banc"))]


def test_5_remplacer_un_geste_par_un_autre_n_envoie_aucun_stop():
    out = jouer(fabriquer(pools={}), 0.0, 3.0, [(0.0, marche)] + GESTE + [(2.0, bouche(AVANCER))])
    assert moves(out) == [(1.0, VOIR), (2.0, AVANCER)]


# ================================================================ 6. Route OFF, pilote mort
def test_6_route_off_seule_desarme_la_reprise_et_la_cause_qui_suit_ne_change_rien():
    for apres in ([], [(2.5, lambda s, t: s.sur_route_cause("cmd", t))]):
        sel = fabriquer(pools={})
        out = jouer(sel, 0.0, 60.0, [(0.0, marche), (1.0, bouche(STOP_DIDIER)), (2.0, lambda s, t: s.sur_route_off(t))] + apres)
        assert moves(out) == [(1.0, STOP_DIDIER)] and (sel.reprise, sel.ordre, sel.verrou) == (None, None, "route")


# ================================================================ 8. bug lancé à la main, corps sûr déjà verrouillé
def test_8_bug_a_la_main_sous_un_verrou_ancien_coupe_a_chaque_lancement():
    sel = repos()
    sel.sur_corps_sur(VERROU, 0.0)
    for t in (5.0, 9.0):                        # bien après la fenêtre d'une seconde
        sel.sur_animation_state("coupure", t)
        assert anims(sel) == [False]
        sel.sur_animation_state("", t + 0.2)
    sel.sur_corps_sur(ARME, 12.0)
    sel.bugs.mesurer(0.0, 0.0, 20.0)
    sel.sur_animation_state("coupure", 20.0)
    sel.tick(20.1)
    assert anims(sel) == []                     # levé : David le joue


def test_8_bug_a_la_main_page_fermee_coupe():
    sel = repos({"superviseur.mode": "exigeant"})
    sel.sur_console({"presence": True}, 5.0)
    sel.sur_animation_state("coupure", 5.0)
    sel.tick(5.1)
    assert anims(sel) == []
    sel.tick(6.2)
    assert anims(sel) == [False]
