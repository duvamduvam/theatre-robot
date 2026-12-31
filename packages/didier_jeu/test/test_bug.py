"""Bugs joués par le sélecteur (lot I1b réduit, 25/12) : fréquence, conditions, annonce, coupure, et ce
que corps/etat en dit. Les vrais bugs de data/, valeurs et instants GRAVÉS (ticks de 0,1 s) :
rotation dans l'ordre des noms, begaiement d'abord, ramené ici à 5 s sans paroles (`repos`). L'ennui choisit à 4,0 s (3,7 s de calme +
0,3 s d'hystérésis, comme une expression : test_selecteur), la séquence part 2 s plus tard."""
import ast
import dataclasses
import inspect
import json
import logging
import pathlib
import re
import shutil
import sys
import time
import types

import pytest

from conftest import MONO, PKG, SEQUENCES, fabriquer
from didier_jeu import bug
from didier_jeu.repertoire import COMMANDES_REGISSEUR, bugs_a_refaire, bugs_joues
from didier_jeu.scores import Candidat
from didier_jeu.selecteur import Engagement
from test_selecteur import decisions, journal, moves
from theatre_contrats import donnees
from theatre_contrats.console import CMDS

ARME = {"etat": "ARME", "cause": "", "zone": "LIBRE"}
VERROU = {"etat": "VERROU", "cause": "e_stop", "zone": "LIBRE"}
AVANCER = {"cmd": "avancer", "metres": 1.0, "origine": "david"}
ALLUMER, ETEINDRE = "on", "off"                # jeu/impro
BUGS = ["begaiement", "coupure", "court_circuit", "faux_redemarrage", "mise_a_jour", "tete_figee",
        "tic"]
DANSES = ["danse_reality", "danse_staying_alive"]
FICHIERS = sorted(BUGS + DANSES)              # tout bugs-joues/


def repos(surcharges=None, allume=True):
    """Impro allumée (ou telle qu'au démarrage), en séance, à l'arrêt (route quittée, sans verrou ni reprise), corps sûr armé, personne ne parle."""
    sel = fabriquer(surcharges, impro=allume)
    # Sons jugés au manifeste seul, comme en sim et en CI. Le premier de la rotation est court et muet : les
    # instants gravés ici ne suivent pas les retouches de sa scène.
    sel.bugs.inventaire = tuple(
        dataclasses.replace(b, duree_s=5.0, direction=None, direction_ms=None) if b.id == "begaiement" else b
        for b in bugs_joues(SEQUENCES, "/absent").acceptes)
    sel.sur_seance(EN_ROUTE, 0.0)
    sel.sur_route_state("off", 0.0)
    sel.sur_corps_sur(ARME, 0.0)
    sel.bugs.mesurer(0.0, 0.0, 0.0)
    if allume:
        sel.vider_sorties()
    return sel


def sur_sa_route(sel, t):
    """La route roule, sans arrêt posé."""
    sel.sur_seance(EN_ROUTE, t)
    sel.sur_route_state("on", t)


def jouer(sel, t1, evenements=(), t0=0.0, vitesse=lambda t: (0.003, 0.0)):
    """Ticks de 0,1 s ; animations_node simulé : il dit la séquence, puis "" à sa fin ou au `false`.
    `vitesse` : (m/s, rad/s) mesurée à t, None = pas de mesure ; par défaut le bruit relevé à l'arrêt."""
    durees = dict({b.id: b.duree_s for b in sel.bugs.inventaire}, **{"spont-a": 4.0, "spont-b": 4.0})
    evs, out, fin = sorted(evenements, key=lambda e: e[0]), [], None
    for i in range(int(round((t1 - t0) / 0.1)) + 1):
        t = round(t0 + i * 0.1, 6)
        if fin is not None and t >= fin - 1e-6:
            fin = None
            sel.sur_animation_state("", t)
        while evs and evs[0][0] <= t + 1e-9:
            evs.pop(0)[1](sel, t)
        if vitesse(t) is not None:
            sel.bugs.mesurer(*vitesse(t), t)
        sel.tick(t)
        sel.rafraichir_corps(t)
        sorties = sel.vider_sorties()
        out += [(t,) + s for s in sorties]
        for s in sorties:
            if s[0] == "animation":
                fin = None if s[1] is False else round(t + durees[s[1]], 6)
                sel.sur_animation_state(s[1] or "", t)
    return out


def animations(out, bugs_seuls=True):
    return [(o[0], o[2]) for o in out if o[1] == "animation" and (o[2] in BUGS + [False] or not bugs_seuls)]


def jeux(out):
    """[(t, etat | None)] à chaque changement du champ `jeu` de corps/etat."""
    vus = []
    for t, _, brut in (o for o in out if o[1] == "corps_etat"):
        jeu = json.loads(brut).get("jeu")
        etat = jeu and jeu["etat"]
        if not vus or vus[-1][1] != etat:
            vus.append((t, etat))
    return vus


# ================================================================ le cycle
def test_les_bugs_reels_sont_l_inventaire():
    assert [b.id for b in repos().bugs.inventaire] == FICHIERS


def test_annonce_deux_secondes_puis_joue_puis_fini():
    out = jouer(repos(), 40.0)
    assert decisions(out)[0] == (4.0, "bug", "begaiement")
    assert animations(out) == [(6.0, "begaiement")]
    annonce = next(o[2] for o in out if o[1] == "intention" and o[0] == 4.0)
    assert annonce["action"] == "bug"
    assert annonce["pourquoi"] == ("BUG JOUÉ dans 2 s : il s'ennuie (0,40) → jouer un faux bug (il bute sur une "
                                   "syllabe et tout son corps bute avec, deux fois) « begaiement »")
    assert [(t, p["pourquoi"], p["sequence"]) for t, p in journal(out, "bug_joue")] == [
        (6.0, "BUG JOUÉ : il bute sur une syllabe et tout son corps bute avec, deux fois", "begaiement")]
    # corps/etat : dit pendant (6,0 à 11,0), puis fini pendant 20 s, puis plus rien.
    assert jeux(out) == [(0.0, None), (6.1, "en_cours"), (11.0, "fini"), (31.0, None)]


def test_aucune_demande_au_regisseur_quand_il_est_deja_arrete():
    """SÉCURITÉ : annonce, jeu, fin ; annonce annulée ; coupure — aucune sortie vers le régisseur."""
    assert moves(jouer(repos(), 60.0)) == []
    parle = lambda s, t: s.sur_parole("dis donc", t)  # noqa: E731
    for instant in (5.0, 7.0):
        assert moves(jouer(repos(), 60.0, [(instant, parle)])) == []


# ================================================================ fréquence et rotation
def test_frequence_et_rotation():
    """180 s entre deux, 3 par 15 min : le quatrième attend que le premier ait 15 min."""
    out = jouer(repos(), 1700.0)
    joues = animations(out)
    assert [b for _, b in joues] == BUGS[:6]      # deux fenêtres de 3 : les deux derniers attendent
    t = [t for t, _ in joues]
    assert t[0] == 6.0
    assert all(180.0 <= b - a <= 200.0 for a, b in ((t[0], t[1]), (t[1], t[2]), (t[3], t[4]), (t[4], t[5])))
    assert 906.0 <= t[3] <= 926.0


def test_les_expressions_continuent_entre_deux_bugs():
    out = jouer(repos(), 60.0)
    assert [a for _, a, _ in decisions(out)][:3] == ["bug", "spontanee", "spontanee"]


def test_un_bug_lance_a_la_main_compte_et_se_dit():
    page = lambda s, t: s.sur_animation_state("coupure", t)  # noqa: E731
    fin = lambda s, t: s.sur_animation_state("", t)  # noqa: E731
    out = jouer(repos(), 181.0, [(1.0, page), (17.0, fin)])
    assert animations(out) == []                       # coupure dure 16 s ; 1,0 + 180 s : pas avant 181,0
    assert jeux(out)[:3] == [(0.0, None), (1.0, "en_cours"), (17.0, "fini")]


def test_jamais_deux_fois_le_meme_et_le_plus_ancien_d_abord():
    b = repos().bugs
    for t, nom in ((0.0, "begaiement"), (1.0, "tic"), (2.0, "coupure")):
        b.lancer(nom, t)
    assert b.suivant(float("inf"), {}).id == "court_circuit"
    b.inventaire = tuple(x for x in b.inventaire if x.id in ("begaiement", "coupure"))
    assert b.suivant(float("inf"), {}).id == "begaiement"
    b.inventaire = tuple(x for x in b.inventaire if x.id == "coupure")
    assert b.suivant(float("inf"), {}) is None


# ================================================================ conditions
@pytest.mark.parametrize("pose", [
    lambda s, t: s.sur_seance({"seance": "attente", "arret_vocal": True}, t),
    lambda s, t: sur_sa_route(s, t),                                                   # il roule
    lambda s, t: s.sur_route_state("goto", t),
    lambda s, t: s.sur_corps_sur(VERROU, t),                                           # arrêt d'urgence
    lambda s, t: s.sur_console({"cmd": "stop"}, t),                                    # verrou de David
    lambda s, t: s.sur_route_cause("cmd", t),                                          # Route OFF
    lambda s, t: s.sur_chat_state("thinking", t),
    lambda s, t: s.sur_chat_state("speaking", t),
    lambda s, t: s.sur_animation_state("parle", t),
    lambda s, t: s.sur_animation_state("moon-walk", t),
], ids=["hors_seance", "en_route", "goto", "arret_urgence", "stop", "route_off", "reflechit", "parle", "sequence_parole",
        "sequence"])
def test_condition_qui_manque_aucun_bug_et_annonce_annulee(pose):
    assert animations(jouer(repos(), 60.0, [(0.0, pose)])) == []
    # La même condition qui tombe en pleine annonce (4,0 à 6,0) : rien ne part.
    out = jouer(repos(), 60.0, [(5.0, pose)])
    assert decisions(out)[0] == (4.0, "bug", "begaiement")
    assert animations(out) == []
    assert "BUG JOUÉ annulé : " in journal(out, "annulation")[0][1]["pourquoi"]


def test_route_ou_corps_sur_jamais_recus_aucun_bug():
    for champ in ("route_state", "corps_sur"):
        sel = repos()
        setattr(sel, champ, None)
        assert animations(jouer(sel, 30.0)) == []


# ================================================================ immobile, d'après la vitesse mesurée
@pytest.mark.parametrize("mesure", [(0.031, 0.0), (0.0, 0.051), (0.0, -0.15), (float("nan"), 0.0), None],
                         ids=["avance", "pivote", "pivote_a_droite", "illisible", "sans_mesure"])
def test_il_bouge_ou_on_ne_sait_pas_aucun_bug(mesure):
    """La route dit « arrêté » : télécommande, pilotage web ou suivi le font rouler, elle l'ignore."""
    assert animations(jouer(repos(), 60.0, vitesse=lambda t: mesure)) == []
    out = jouer(repos(), 9.0, vitesse=lambda t: (0.0, 0.0) if t < 4.5 else mesure)
    assert decisions(out)[0] == (4.0, "bug", "begaiement")
    assert animations(out) == [] and "BUG JOUÉ annulé : " in journal(out, "annulation")[0][1]["pourquoi"]


@pytest.mark.parametrize("mesure, t_coupe, raison", [
    ((0.1, 0.0), 7.0, "il bouge"),
    (None, 7.9, "sa vitesse n'est pas mesurée"),        # dernière mesure à 6,9 s, vieille de plus de 1 s ensuite
], ids=["bouge", "perimee"])
def test_il_se_met_a_bouger_pendant_le_bug_il_est_coupe(mesure, t_coupe, raison):
    out = jouer(repos(), 20.0, vitesse=lambda t: (0.0, 0.0) if t < 7.0 else mesure)
    assert animations(out)[0] == (6.0, "begaiement") and animations(out)[1][1] is False
    assert animations(out)[1][0] == pytest.approx(t_coupe, abs=0.11)
    assert raison in journal(out, "annulation")[0][1]["pourquoi"]
    assert moves(out) == []


def test_vitesse_jamais_recue_aucun_bug():
    """Sans odométrie (vrai robot) : un refus propre, et les expressions continuent."""
    sel = repos()
    sel.bugs = bug.Bugs(sel.r)
    sel.bugs.inventaire = bugs_joues(SEQUENCES, "/absent").acceptes
    sel.sur_impro(ALLUMER, 0.0)
    assert sel.bugs.refus(1.0, sel._faits_bug()) == "sa vitesse n'est pas mesurée"
    out = jouer(sel, 30.0, vitesse=lambda t: None)
    assert animations(out) == [] and animations(out, False) != []


def test_le_bruit_a_l_arret_laisse_jouer():
    assert animations(jouer(repos(), 9.0, vitesse=lambda t: (0.03, -0.05))) == [(6.0, "begaiement")]


def test_la_mesure_ne_touche_qu_aux_bugs():
    """Reprise et expressions identiques, qu'il bouge, reste immobile ou que la mesure manque."""
    def sans_bugs():
        sel = repos()
        sel.bugs.inventaire = ()
        return sel
    armer = [(0.0, lambda s, t: s._armer_reprise(t, "essai", genre="didier_stop"))]
    sorties = [[s for s in jouer(sans_bugs(), 40.0, armer, vitesse=lambda t, m=m: m) if s[1] != "corps_etat"]
               for m in ((0.0, 0.0), (0.5, 0.0), None)]
    assert sorties[0] == sorties[1] == sorties[2]
    assert (17.1, {"cmd": "go", "origine": "didier"}) in moves(sorties[0]) and animations(sorties[0], False) != []


def test_un_bug_de_la_page_n_est_pas_coupe_par_un_mouvement():
    out = jouer(repos(), 9.0, [(1.0, lambda s, t: s.sur_animation_state("ecran_noir", t))],
                vitesse=lambda t: (0.5, 0.0))
    assert animations(out) == []


def test_chat_state_jamais_recu_ou_off_ne_bloque_pas():
    assert animations(jouer(repos(), 8.0)) == [(6.0, "begaiement")]
    assert animations(jouer(repos(), 8.0, [(0.0, lambda s, t: s.sur_chat_state("off", t))])) == [(6.0, "begaiement")]


def test_quatre_secondes_apres_une_parole():
    b, f = repos().bugs, repos()._faits_bug()
    b.parole(100.0)
    b.mesurer(0.0, 0.0, 103.9)
    assert b.refus(103.9, f) == "on lui parle"
    assert b.refus(104.0, f) is None


def test_dix_secondes_apres_un_stop_de_david_meme_leve():
    b, f = repos().bugs, repos()._faits_bug()
    b.stop(100.0, True)
    assert b.refus(100.0, f) == "David l'a arrêté"
    b.go()
    b.mesurer(0.0, 0.0, 109.9)
    assert b.refus(109.9, f) == "David l'a arrêté"
    assert b.refus(110.0, f) is None
    b.stop(200.0, False)                    # un arrêt de Didier n'impose pas de calme
    b.mesurer(0.0, 0.0, 200.1)
    assert b.refus(200.1, f) is None


def test_ordre_ou_parole_pendant_l_annonce_l_annule():
    for ev in (lambda s, t: s.sur_parole("attends", t), lambda s, t: s.sur_console({"cmd": "plus_lent"}, t)):
        out = jouer(repos(), 9.0, [(5.0, ev)])
        assert animations(out) == [] and journal(out, "annulation")[0][0] == 5.0


def test_ignore_annule_le_bug_sans_toucher_a_la_reprise():
    sel = repos()
    ignore = lambda s, t: s.sur_console({"cmd": "ignore"}, t)  # noqa: E731
    out = jouer(sel, 30.0, [(0.0, lambda s, t: s._armer_reprise(t, "essai", genre="didier_stop")),
                            (5.0, ignore)])
    assert animations(out) == []                       # et aucun autre bug pendant les 30 s d'« ignore »
    assert journal(out, "reprise_annulee") == []
    assert moves(out) == [(17.1, {"cmd": "go", "origine": "didier"})]


# ================================================================ coupure
@pytest.mark.parametrize("coupe, sorties", [
    (lambda s, t: s.sur_console({"cmd": "stop"}, t), [{"cmd": "stop", "origine": "david"}]),
    (lambda s, t: s.sur_chat_move_bouche("stop", t), [{"cmd": "stop", "origine": "david"}]),
    (lambda s, t: s.relayer_stop("didier", "regisseur", t), [{"cmd": "stop", "origine": "didier"}]),
    (lambda s, t: s.sur_corps_sur(VERROU, t), []),
    (lambda s, t: s.sur_parole("Didier ?", t), []),
    (lambda s, t: s.sur_chat_move_bouche(AVANCER, t), [AVANCER]),
    (lambda s, t: s.sur_chat_move_bouche({"cmd": "pause", "origine": "david", "cote": "gauche"}, t), []),   # hors route : sur place
    (lambda s, t: s.sur_console({"cmd": "go"}, t), [{"cmd": "go", "origine": "david"}]),
    (lambda s, t: s.sur_console({"cmd": "va_la", "cible": "licorne"}, t), []),          # ordre refusé : coupe aussi
    (lambda s, t: s.sur_console({"cmd": "ignore"}, t), []),
    (lambda s, t: sur_sa_route(s, t), []),                                              # il repart
    (lambda s, t: s.sur_route_cause("cmd", t), []),
], ids=["stop_console", "stop_voix", "stop_didier", "arret_urgence", "parole", "geste", "regarde", "go", "ordre_refuse",
        "ignore", "depart", "route_off"])
def test_coupure_une_seule_fois_et_rien_d_avale(coupe, sorties):
    out = jouer(repos(), 9.0, [(7.0, coupe)])
    assert animations(out) == [(6.0, "begaiement"), (7.0, False)]
    # Le stop ou l'ordre part au même instant, tel quel ; le bug n'y ajoute rien.
    assert moves(out) == [(7.0, m) for m in sorties]
    assert jeux(out)[-1][1] == "coupe"


def test_le_stop_part_avant_la_coupure():
    sel = repos()
    jouer(sel, 7.0)
    sel.sur_console({"cmd": "stop"}, 7.05)
    assert sel.vider_sorties()[0] == ("chat_move", {"cmd": "stop", "origine": "david"})


def test_t175_le_stop_dit_fait_taire_un_son_qui_deborde():
    """Aucune séquence en cours, le son joue encore : seul le « stop » de David le coupe, une fois,
    derrière l'arrêt."""
    for origine, attendu in (("david", [("audio", "stop")]), ("didier", [])):
        sel = repos()
        sel.vider_sorties()
        sel.sur_chat_move_bouche({"cmd": "stop", "origine": origine}, 7.0)
        sorties = sel.vider_sorties()
        assert sorties[0] == ("chat_move", {"cmd": "stop", "origine": origine})
        assert [s for s in sorties if s[0] == "audio"] == attendu


def test_t175_le_stop_dit_coupe_la_danse_lancee_par_la_page_celui_de_la_console_non():
    """Relecture du 28/12 : le son se taisait et les roues de la séquence continuaient. Le manche qui se
    désarme envoie un stop de console : il ne touche ni à la danse ni à la musique."""
    for demander, attendu in ((lambda s: s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 7.0),
                               [("animation", False), ("audio", "stop")]),
                              (lambda s: s.sur_console({"cmd": "stop"}, 7.0), [])):
        sel = repos()
        sel.sur_animation_state("trip", 6.0)
        sel.vider_sorties()
        demander(sel)
        sorties = sel.vider_sorties()
        assert sorties[0][0] == "chat_move"
        assert [s for s in sorties if s[0] in ("animation", "audio")] == attendu


def test_coupe_par_la_page_aucun_false_de_plus():
    out = jouer(repos(), 9.0, [(7.0, lambda s, t: s.sur_animation_state("", t))])
    assert animations(out) == [(6.0, "begaiement")]
    assert jeux(out)[-1] == (7.0, "coupe")


# ================================================================ corps sûr, croisements, fin de séance
def test_dix_secondes_de_calme_apres_la_levee_du_corps_sur():
    """corps_sur/etat n'est publié qu'au changement : verrouillé à 1,0 s, levé à 31,0 s, rien entre les
    deux. Le calme part de la LEVÉE : rien à 39,0 s (8 s après), annoncé une fois 41,0 s passées."""
    allumer = lambda s, t: s.sur_impro(ALLUMER, t)  # noqa: E731
    verrou, leve = (lambda s, t: s.sur_corps_sur(VERROU, t)), (lambda s, t: s.sur_corps_sur(ARME, t))
    out = jouer(repos(), 60.0, [(1.0, verrou), (31.0, leve), (31.0, allumer)])
    bugs = [t for t, a, _ in decisions(out) if a == "bug"]
    assert len(bugs) == 1 and 41.0 <= bugs[0] <= 50.0
    assert animations(out) == [(round(bugs[0] + 2.0, 1), "begaiement")]
    s, f = repos(), repos()._faits_bug()
    s.sur_corps_sur(VERROU, 100.0)
    s.sur_corps_sur(ARME, 200.0)
    s.sur_impro(ALLUMER, 200.0)
    s.bugs.mesurer(0.0, 0.0, 209.9)
    assert (s.bugs.refus(208.0, f), s.bugs.refus(209.9, f), s.bugs.refus(210.0, f)) == (
        "David l'a arrêté", "David l'a arrêté", None)


def lancer(sel):
    """Annoncé à 4,0 s, lancé à 6,0 s ; animation_state n'a encore rien dit."""
    for i in range(61):
        sel.bugs.mesurer(0.0, 0.0, round(i * 0.1, 6))
        sel.tick(round(i * 0.1, 6))
    assert [s for s in sel.vider_sorties() if s[0] == "animation"] == [("animation", "begaiement")]
    return sel


def anims(sel):
    return [s[1] for s in sel.vider_sorties() if s[0] == "animation"]


def test_stop_avant_le_premier_animation_state_coupe_le_bug():
    sel = lancer(repos())
    sel.sur_console({"cmd": "stop"}, 6.02)
    sel.tick(6.1)
    assert anims(sel) == [False]


def test_une_autre_sequence_en_scene_n_est_pas_coupee_a_l_aveugle():
    """« parle » occupe la scène et la nôtre n'a jamais été vue : aucun `false`, il tairait la parole."""
    sel = lancer(repos())
    sel.sur_animation_state("parle", 6.01)
    sel.sur_console({"cmd": "stop"}, 6.02)
    sel.tick(6.1)
    assert anims(sel) == []
    # Notre séquence, partie avant le stop, paraît enfin : coupée, une seule fois.
    sel.sur_animation_state("begaiement", 6.12)
    assert anims(sel) == [False]
    sel.tick(6.15)
    assert anims(sel) == []
    # Redit = relancé (animations_node ne republie que les départs), moins d'une seconde après le stop : coupé encore.
    sel.sur_animation_state("begaiement", 6.2)
    assert anims(sel) == [False]


@pytest.mark.parametrize("go,attendu", [(False, [False]), (True, [])], ids=["sans_go", "apres_son_go"])
def test_un_bug_lance_a_la_main_apres_l_annulation_attend_le_go_de_david(go, attendu):
    """Plus de 2 s après l'annulation, c'est celui de la page : surveillé comme tel, donc coupé sous le STOP de David."""
    sel = lancer(repos())
    sel.sur_animation_state("parle", 6.01)
    sel.sur_console({"cmd": "stop"}, 6.02)
    sel.tick(6.1)
    if go:
        sel.sur_console({"cmd": "go"}, 6.5)
    assert anims(sel) == []
    sel.sur_animation_state("begaiement", 8.5)
    sel.tick(8.6)
    assert anims(sel) == attendu


def test_un_etat_croise_au_lancement_n_empeche_pas_la_coupure():
    sel = lancer(repos())
    sel.sur_animation_state("parle", 6.01)
    sel.sur_animation_state("begaiement", 6.03)
    sel.tick(6.1)
    sel.sur_console({"cmd": "stop"}, 7.0)
    sel.tick(7.1)
    assert anims(sel) == [False]


@pytest.mark.parametrize("seance", [{"seance": "terminee", "arret_vocal": True}, "illisible"])
def test_fin_de_seance_coupe_son_bug_pas_celui_de_la_page(seance):
    finir = lambda s, t: s.sur_seance(seance, t)  # noqa: E731
    out = jouer(repos(), 9.0, [(7.0, finir)])
    assert animations(out) == [(6.0, "begaiement"), (7.0, False)]
    page = lambda s, t: s.sur_animation_state("coupure", t)  # noqa: E731
    assert animations(jouer(repos(), 9.0, [(1.0, page), (2.0, finir)])) == []
    assert animations(jouer(repos(), 9.0, [(0.0, finir), (1.0, page)])) == []


# ================================================================ ce qu'il en dit
def test_animations_node_mort_puis_relance_ne_rajeunit_pas_le_bug():
    """begaiement (5 s) vu à 0,0 ; animations_node meurt et redit "" à 15,0 : fini à 7,0 au plus tard."""
    b = repos().bugs
    b.observer("begaiement", 0.0)
    assert b.jeu(7.1) is None
    b.observer("", 15.0)
    assert b.jeu(26.9).etat == "fini"
    assert b.jeu(27.0) is None


def test_relance_a_la_main_sous_le_meme_nom_repart_de_zero():
    b = repos().bugs
    b.observer("begaiement", 0.0)
    b.observer("begaiement", 3.0)
    assert b.jeu(8.0).etat == "en_cours"
    b.observer("", 5.0)                     # 2 s sur 5 : coupé
    assert b.jeu(5.0).etat == "coupe"
    assert [t for t, _ in b._joues] == [0.0, 3.0]


def test_un_bug_de_la_page_refuse_ne_compte_pas_dans_la_frequence_coupe_plus_tard_oui():
    """T245 : trois clics refusés privaient Didier de tout bug spontané pendant 15 min."""
    sel = repos()
    for t in (0.5, 0.7):        # deux bugs joués avant : ils comptent toujours
        sel.bugs.observer("begaiement", t)
    sel.bugs.curseur(0.0, 1.0)
    sel.sur_animation_state("tic", 5.0)
    assert ("animation", False) in sel.vider_sorties()
    assert sel.bugs._joues == [(0.5, "begaiement"), (0.7, "begaiement")]
    sel = repos()
    sel.sur_animation_state("tic", 5.0)
    sel.bugs.curseur(0.0, 6.0)
    sel.tick(6.0)
    assert ("animation", False) in sel.vider_sorties() and sel.bugs._joues == [(5.0, "tic")]


# ================================================================ la reprise automatique
def test_la_reprise_part_a_son_heure_et_le_bug_finit_avant():
    """Reprise à 17,1 s (graine 3). À 4,0 s il reste 13,1 s : begaiement (2 + 5 + 2 s) tient."""
    armer = lambda s, t: s._armer_reprise(t, "essai", genre="didier_stop")  # noqa: E731
    out = jouer(repos(), 18.0, [(0.0, armer)])
    assert animations(out) == [(6.0, "begaiement")]
    assert moves(out) == [(17.1, {"cmd": "go", "origine": "didier"})]


def test_un_bug_trop_long_pour_la_reprise_laisse_sa_place():
    b = repos().bugs
    for t, nom in enumerate(("begaiement", "coupure", "court_circuit")):
        b.lancer(nom, float(t))
    assert b.suivant(24.0, {}).id == "faux_redemarrage"    # 2 + 20 + 2 = 24 s ; le plus ancien qui tient d'abord
    assert b.suivant(23.9, {}).id == "tic"                 # mise_a_jour et tete_figee : 24 s aussi, trop longs
    assert b.suivant(7.9, {}) is None


# ================================================================ B5b : jamais pendant qu'il roule
EN_ROUTE = {"seance": "en_cours", "arret_vocal": False}
STOP_DIDIER, GO_DIDIER = {"cmd": "stop", "origine": "didier"}, {"cmd": "go", "origine": "didier"}
HALTE = {"cmd": "halte", "origine": "didier"}


def repondre(sel, t, effet="accepted", reason=None):
    sel.sur_move_reply({"demande": HALTE, "effect": effet, "reason": reason, "source": "director",
                        "name": "halte" if effet == "accepted" else None}, t)


def arriver(sel, t):
    """Fin de la halte, dans l'ordre de route_driver : l'issue, puis l'état."""
    sel.sur_goto_result({"name": "halte", "result": "arrived", "reason": "arrived", "travelled": 0.0}, t)
    sel.sur_route_state("arrived", t)


def rouler(sel, t1, evenements=(), vitesse=0.5, freinage_s=0.5, pivot=(0.1, 0.7, 0.0), freine=None, halte=True):
    """`jouer` avec un régisseur et sa route : une halte la met en « goto » aussitôt, `arrived` 0,1 s après (`halte`
    faux : elle se perd) ; un go la remet « on ». Didier roule à `vitesse`
    (m/s), s'immobilise freinage_s après la demande (None : jamais ; `freine` : sa mesure d'ici là) ; pendant un bug, il mesure `pivot`
    (m/s, rad/s, m/s dans l'axe)."""
    sur_sa_route(sel, 0.0)
    etat = {"stop": None, "bug": False}
    mesurer = sel.bugs.mesurer

    def mesure(_lin, _ang, t):
        arrete = etat["stop"] is not None
        if arrete and sel.route_state == "goto" and t >= etat["stop"] + 0.1 - 1e-6:
            arriver(sel, t)
        if sel.animation_state in BUGS and arrete:
            mesurer(*pivot[:2], t, pivot[2])
        elif arrete and freinage_s is not None and t >= etat["stop"] + freinage_s - 1e-6:
            mesurer(0.0, 0.0, t, 0.0)
        else:
            mesurer(*((freine[:2] + (t, freine[2])) if arrete and freine else (vitesse, 0.0, t, vitesse)))
    sel.bugs.mesurer = mesure
    vider = sel.vider_sorties

    def vider_et_obeir():
        sorties = vider()
        for s in sorties:
            if s[0] == "chat_move" and s[1]["cmd"] == "halte" and halte:
                etat["stop"] = sel._now
                repondre(sel, sel._now)
                sel.sur_route_state("goto", sel._now)
            elif s[0] == "chat_move" and s[1]["cmd"] == "go":
                etat["stop"] = None
                sel.sur_route_state("on", sel._now)
        return sorties
    sel.vider_sorties = vider_et_obeir
    return jouer(sel, t1, evenements)


def test_en_route_il_annonce_s_arrete_attend_l_immobilite_joue_puis_repart():
    """Annonce 4,0 ; halte 6,0 ; immobile 6,5 : le bug part là, pas avant. Reprise tirée à 17,1 s (graine 3)."""
    out = rouler(repos(), 30.0)
    assert decisions(out)[0] == (4.0, "bug", "begaiement")
    assert animations(out) == [(6.5, "begaiement")]
    assert moves(out) == [(6.0, HALTE), (23.1, GO_DIDIER)]
    assert jeux(out)[1:3] == [(6.6, "en_cours"), (11.5, "fini")]


def test_la_reprise_attend_la_fin_du_bug():
    """Tirage à 10 s : elle tomberait à 16,0 pendant un bug de 20 s (6,5 à 26,5)."""
    sel = repos({"reprise.min_s": 10.0, "reprise.max_s": 10.0})
    sel.bugs.inventaire = tuple(b for b in sel.bugs.inventaire if b.id == "faux_redemarrage")
    out = rouler(sel, 30.0)
    assert animations(out) == [(6.5, "faux_redemarrage")]
    assert moves(out) == [(6.0, HALTE), (26.5, GO_DIDIER)]


def test_il_freine_en_tournant_on_attend_encore():
    """Avant le lancement, l'immobilité est complète : un pivot résiduel n'est pas « son bug qui pivote »."""
    assert animations(rouler(repos(), 9.0, freinage_s=1.0, freine=(0.02, 0.2, 0.0))) == [(7.0, "begaiement")]


def test_il_ne_s_arrete_pas_aucun_bug():
    out = rouler(repos(), 12.0, freinage_s=None)
    assert animations(out) == [] and moves(out) == [(6.0, HALTE)]
    t, ligne = journal(out, "annulation")[0]
    assert t == 9.0 and "BUG JOUÉ annulé : il ne s'est pas arrêté à temps" in ligne["pourquoi"]


@pytest.mark.parametrize("coupe", [
    lambda s, t: s.sur_console({"cmd": "stop"}, t),
    lambda s, t: s.sur_chat_move_bouche("stop", t),
    lambda s, t: s.sur_corps_sur(VERROU, t),
    lambda s, t: s.sur_impro(ETEINDRE, t),
    lambda s, t: s.sur_parole("attends", t),
    lambda s, t: (s.sur_chat_move_bouche(AVANCER, t), s.sur_route_state("goto", t)),
], ids=["stop_console", "stop_voix", "arret_urgence", "eteint", "parole", "geste"])
@pytest.mark.parametrize("instant", [5.0, 6.2])
def test_en_route_ce_qui_l_interdit_annule_avant_le_lancement(coupe, instant):
    """Pendant l'annonce (il roule encore) comme pendant qu'il freine."""
    out = rouler(repos(), 9.0, [(instant, coupe)])
    assert decisions(out)[0] == (4.0, "bug", "begaiement")
    assert animations(out) == [] and journal(out, "annulation")[0][0] == instant       # tout de suite
    assert ((6.0, HALTE) in moves(out)) is (instant > 6.0)


def test_une_manoeuvre_pendant_l_annonce_l_annule():
    """« goto » sans halte demandée : ce n'est pas la sienne."""
    out = rouler(repos(), 9.0, [(5.0, lambda s, t: s.sur_route_state("goto", t))])
    assert animations(out) == [] and journal(out, "annulation")[0][0] == 5.0
    assert moves(out) == [(6.1, {"cmd": "stop", "origine": "didier"})]      # aucun ordre ne l'explique : arrêtée (T270)


@pytest.mark.parametrize("pose", [
    lambda s, t: s.sur_route_state("goto", t),
    lambda s, t: (s.sur_chat_move_bouche(AVANCER, t), s.sur_route_state("goto", t)),
    lambda s, t: s.sur_corps_sur(VERROU, t),
    lambda s, t: s.sur_route_cause("cmd", t),
    lambda s, t: s.derniers.update(arret_didier=t),
], ids=["goto", "geste_de_david", "arret_urgence", "route_off", "arrete_il_y_a_peu"])
def test_en_route_ce_qui_interdit_de_choisir_un_bug(pose):
    out = rouler(repos(), 15.0, [(0.0, pose)])
    assert animations(out) == [] and HALTE not in [m for _, m in moves(out)]


def test_aucun_bug_pendant_qu_il_suit_david():
    """Relecture du 31/12 : « Suis-moi » coupe la route, le GO de la console levait le verrou, et il se croyait arrêté."""
    sel = repos()
    out = jouer(sel, 60, [(t, lambda s, t: s.suivi.recevoir("on", t)) for t in range(0, 60)])
    assert animations(out) == []
    assert sel._faits_bug().a_l_arret is False
    assert animations(jouer(sel, 120, t0=60)) != []         # le suiveur s'est tu : arrêté, il peut


def test_superviseur_exige_et_absent_aucun_bug():
    assert animations(jouer(repos({"superviseur.mode": "exigeant"}), 30.0)) == []


@pytest.mark.parametrize("mesure, coupe", [
    ((0.1, 1.0, 0.0), False),            # un pivot : base_link glisse de côté, 10 cm derrière l'essieu
    ((0.08, 0.7, 0.08), False),
    ((0.13, 0.7, 0.081), True),          # il avance en tournant
    ((0.13, 0.7, -0.081), True),         # il recule
    ((0.1, 0.7, float("nan")), True),
], ids=["pivot", "au_seuil", "avance", "recule", "illisible"])
def test_en_jeu_tourner_est_attendu_avancer_coupe(mesure, coupe):
    out = rouler(repos(), 10.0, pivot=mesure)
    assert animations(out) == [(6.5, "begaiement")] + ([(6.6, False)] if coupe else [])


def lancer_a_la_main(nom="coupure"):
    return lambda s, t: s.sur_animation_state(nom, t)


def test_une_danse_n_est_jamais_choisie_par_didier():
    """Seules restent les danses : rien, même interrupteur allumé, jamais jouées, tout le temps devant lui."""
    b = repos().bugs
    b.inventaire = tuple(x for x in b.inventaire if x.danse)
    assert [x.id for x in b.inventaire] == DANSES and b.suivant(float("inf"), {}) is None


@pytest.mark.parametrize("danse", DANSES)
def test_un_stop_coupe_une_danse_lancee_par_david(danse):
    """Tard dans la danse, au-delà des 30 s d'un bug : elle est encore surveillée."""
    stop = lambda s, t: s.sur_console({"cmd": "stop"}, t)  # noqa: E731
    out = jouer(repos(), 40.0, [(1.0, lancer_a_la_main(danse)), (38.0, stop)])
    assert animations(out, bugs_seuls=False) == [(38.0, False)]


@pytest.mark.parametrize("allume", [True, False])
def test_un_bug_de_la_page_en_route_arrete_didier_tout_de_suite(allume):
    """Séance du 26/12. Halte au message même, une seule fois ; il repart seul après le bug."""
    sel = repos(allume=allume)
    out = rouler(sel, 30.0, [(1.0, lancer_a_la_main()), (7.0, lancer_a_la_main(""))])
    assert moves(out) == [(1.0, HALTE), (18.1, GO_DIDIER)]
    assert (1.0, "coupure") not in animations(out) and False not in [a for _, a in animations(out)]
    sel = repos(allume=allume)
    sur_sa_route(sel, 0.0)
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 1.0)
    assert sel.vider_sorties()[0] == ("chat_move", HALTE)               # sans attendre le tick


def test_un_bug_de_la_page_suspend_un_geste_de_david():
    sel = repos()
    sel.sur_chat_move_bouche(AVANCER, 0.5)       # plus d'une seconde avant : l'ordre ne coupe pas le bug
    sel.sur_route_state("goto", 0.6)
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 2.0)
    assert sel.vider_sorties()[0] == ("chat_move", STOP_DIDIER)
    assert sel.en_cours is None


def test_un_bug_de_la_page_a_l_arret_ne_demande_rien():
    assert moves(jouer(repos(), 8.0, [(1.0, lancer_a_la_main()), (7.0, lancer_a_la_main(""))])) == []


def test_la_route_repart_pendant_un_bug_de_la_page_il_est_coupe():
    """David lève l'arrêt au curseur : jamais rouler en jouant, et la route obéit au curseur."""
    out = jouer(repos(), 5.0, [(1.0, lancer_a_la_main()), (3.0, sur_sa_route)])
    assert moves(out) == [] and animations(out) == [(3.0, False)]


@pytest.mark.parametrize("coupe", [
    lambda s, t: s.sur_console({"cmd": "stop"}, t),
    lambda s, t: s.sur_chat_move_bouche("stop", t),
    lambda s, t: s.relayer_stop("didier", "regisseur", t),
    lambda s, t: s.sur_corps_sur(VERROU, t),
    lambda s, t: s.sur_console({"cmd": "go"}, t),
    lambda s, t: s.sur_route_cause("cmd", t),
], ids=["stop_console", "stop_voix", "stop_didier", "arret_urgence", "go", "route_off"])
def test_un_bug_de_la_page_est_coupe_par_tout_stop_une_seule_fois(coupe):
    sel = repos()
    sel.sur_animation_state("coupure", 1.0)
    coupe(sel, 2.0)
    for t in (2.1, 2.2, 2.3):                    # animations_node n'a pas encore redit ""
        sel.bugs.mesurer(0.0, 0.0, t)
        sel.tick(t)
    assert anims(sel) == [False]


# ================================================================ relecture adverse de B5b : le bug de la page
def test_une_route_redemarree_ne_coupe_pas_un_bug():
    """La cause « boot » n'est pas un ordre de David."""
    sel = repos()
    sel.sur_animation_state("coupure", 1.0)
    sel.sur_route_cause("boot", 2.0)
    sel.tick(2.1)
    assert anims(sel) == []


@pytest.mark.parametrize("mesure, coupe", [
    ((0.13, 0.7, 0.08), False), ((0.13, 0.7, 0.081), True), ((0.13, 0.7, -0.081), True),
    ((0.1, 0.7, float("nan")), True), (None, False),
], ids=["au_seuil", "avance", "recule", "illisible", "sans_mesure"])
def test_a_l_arret_une_avance_coupe_aussi_le_bug_de_la_page(mesure, coupe):
    """Télécommande, pilotage web ou suivi : il roule sans que la route le dise."""
    sel = repos()
    sel.sur_animation_state("coupure", 1.0)
    for t in (2.0, 2.1, 2.2):
        if mesure is not None:
            sel.bugs.mesurer(*mesure[:2], t, mesure[2])
        sel.tick(t)
    assert anims(sel) == ([False] if coupe else [])


def freiner(vitesses):
    """Bug de la page lancé à 1,0 s à 0,5 m/s, une mesure par demi-seconde ensuite -> instant de la coupure."""
    sel = repos()
    sur_sa_route(sel, 0.0)
    sel.bugs.mesurer(0.5, 0.0, 0.9)
    sel.sur_animation_state("coupure", 1.0)
    sel.sur_route_state("goto", 1.05)
    arriver(sel, 1.1)
    assert [s for s in sel.vider_sorties() if s[0] in ("chat_move", "animation")] == [("chat_move", HALTE)]
    for i, v in enumerate(vitesses):
        t = 1.5 + 0.5 * i
        sel.bugs.mesurer(v, 0.0, t)
        sel.tick(t)
        if anims(sel) == [False]:
            return t
    return None


def test_le_freinage_demande_pour_le_bug_ne_le_coupe_pas():
    assert freiner([0.5, 0.2, 0.0, 0.0]) is None
    assert freiner([0.5, 0.0, 0.1]) == 2.5                      # arrêté, puis il repart
    assert freiner([0.5] * 8) == 4.0                            # pas arrêté 3 s après la demande


def test_un_stop_dans_la_seconde_d_avant_coupe_le_bug_de_la_page():
    for t_stop, coupe in ((1.0, [False]), (0.9, [])):
        sel = repos()
        sel.relayer_stop("didier", "regisseur", t_stop)         # celui de David dure jusqu'à son go (plus bas)
        sel.vider_sorties()
        sel.sur_animation_state("coupure", 2.0)
        assert anims(sel) == coupe                              # tout de suite, sans attendre le tick


def test_un_lancement_jamais_vu_se_perime():
    """Le même bug lancé de la page 2 s après : il n'est plus « le sien », tout stop le coupe."""
    for vu, a_la_main in ((7.9, False), (8.0, True)):
        b = repos().bugs
        b.lancer("coupure", 6.0)
        b.observer("coupure", vu)
        assert (b.a_la_main(vu) is not None) is a_la_main


def test_une_seule_halte_pour_deux_bugs_de_la_page_qui_se_suivent():
    """La seconde serait refusée (la route est déjà quittée) et couperait le second bug."""
    sel = en_marche("coupure", 1.0)
    sel.sur_animation_state("tic", 1.05)                        # la première halte n'a pas encore pris
    sel.sur_route_state("goto", 1.1)
    arriver(sel, 1.2)
    sel.sur_animation_state("coupure", 2.0)
    for t in (2.1, 2.2):
        sel.bugs.mesurer(0.0, 0.0, t)
        sel.tick(t)
    assert roues(sel) == [("chat_move", HALTE)]
    sel.sur_route_state("on", 60.0)                             # plus tard, il roule : un bug neuf, une halte neuve
    sel.sur_animation_state("", 61.0)
    sel.sur_animation_state("tic", 62.0)
    assert ("chat_move", HALTE) in roues(sel)


def test_la_reprise_attend_la_fin_d_un_bug_de_la_page():
    """Tirage à 2 s : elle tomberait à 3,0 pendant un bug qui va de 1,0 à 7,0."""
    sel = repos({"reprise.min_s": 2.0, "reprise.max_s": 2.0}, allume=False)
    out = rouler(sel, 9.0, [(1.0, lancer_a_la_main()), (7.0, lancer_a_la_main(""))])
    assert moves(out) == [(1.0, HALTE), (7.0, GO_DIDIER)]


def test_la_reprise_attend_qu_il_s_arrete_pour_son_bug():
    """Tirage à 1 s : elle tomberait à 7,0 ; il ne s'immobilise qu'à 8,5 et rien n'est encore en scène."""
    out = rouler(repos({"reprise.min_s": 1.0, "reprise.max_s": 1.0}), 14.0, freinage_s=2.5)
    assert animations(out) == [(8.5, "begaiement")]
    assert moves(out) == [(6.0, HALTE), (13.5, GO_DIDIER)]


# ================================================================ la halte (B5b, relecture adverse, lot 2)
def en_marche(page=None, t=None):
    """Didier sur sa route, interrupteur éteint ; `page` : bug lancé de la page à `t`."""
    sel = repos(allume=False)
    sur_sa_route(sel, 0.0)
    sel.bugs.mesurer(0.5, 0.0, 0.9)
    sel.vider_sorties()
    if page is not None:
        sel.sur_animation_state(page, t)
    return sel


def roues(sel):
    """Ce qui part vers le régisseur et animations_node, dans l'ordre."""
    return [s for s in sel.vider_sorties() if s[0] in ("chat_move", "animation")]


def demander_la_sienne():
    """Son bug (begaiement), annoncé à 4,0 en route, halte demandée à 6,0, sans réponse encore."""
    sel = repos()
    sur_sa_route(sel, 0.0)
    for i in range(61):
        sel.bugs.mesurer(0.5, 0.0, i / 10)
        sel.tick(i / 10)
    assert roues(sel) == [("chat_move", HALTE)] and sel.reprise is not None
    return sel


def suivre(sel, t0, t1, v=0.0):
    """Ticks de 0,1 s à la vitesse `v` ; -> (t, sortie) vers le régisseur et animations_node."""
    out = []
    for i in range(int(round((t1 - t0) * 10)) + 1):
        t = round(t0 + i / 10, 1)
        sel.bugs.mesurer(v, 0.0, t)
        sel.tick(t)
        out += [(t, s[1]) for s in roues(sel)]
    return out


@pytest.mark.parametrize("raison", ["origine", "route_off_par_david", "arret_pose", "pas_en_route", "manoeuvre"])
def test_halte_refusee_pas_de_bug_il_continue_sa_route(raison):
    sel = demander_la_sienne()
    repondre(sel, 6.05, "halte_refusee", raison)
    assert sel.en_cours is None and sel.reprise is None         # il roule : rien à reprendre
    assert not [m for _, m in suivre(sel, 6.1, 60.0, v=0.5) if m == HALTE or m in BUGS]
    sel = en_marche("coupure", 1.0)
    repondre(sel, 1.05, "halte_refusee", raison)
    assert roues(sel) == [("chat_move", HALTE), ("animation", False)] and sel.reprise is None


def test_loin_de_sa_route_aucun_bug_ne_l_arrete():
    """Dit loin de sa route alors qu'il y roule : sa halte n'aurait pas de reprise, il resterait planté."""
    sel = repos()
    sur_sa_route(sel, 0.0)
    sel.loin_de_sa_route = True
    assert [m for _, m in suivre(sel, 0.1, 60.0, v=0.5) if m == HALTE or m in BUGS] == []
    sel.sur_route_state("off", 60.05)
    assert [m for _, m in suivre(sel, 60.1, 90.0) if m == HALTE or m in BUGS] == ["begaiement"]     # à l'arrêt, si


def test_halte_sans_reponse_pas_de_bug_il_continue_sa_route():
    """Trois secondes, puis il renonce ; la route n'a jamais cessé de rouler."""
    sel = demander_la_sienne()
    assert suivre(sel, 6.1, 8.9, v=0.5) == [] and sel.en_cours is not None
    assert suivre(sel, 9.0, 9.0, v=0.5) == []
    assert sel.en_cours is None and sel.reprise is None
    sel = en_marche("coupure", 1.0)
    roues(sel)
    # Mesuré immobile (curseur à zéro) : c'est le silence qui coupe, pas l'avance.
    assert suivre(sel, 1.1, 5.0) == [(4.0, False)] and sel.reprise is None


def test_une_halte_perdue_est_oubliee_meme_sans_bug_en_attente():
    """Une parole annule son bug, puis la halte se perd : ni reprise à vide, ni bug suivant privé de halte."""
    sel = demander_la_sienne()
    sel.sur_parole("dis donc", 6.05)
    suivre(sel, 6.1, 9.0, v=0.5)
    assert sel.en_cours is None and sel.reprise is None
    sel.sur_animation_state("coupure", 9.05)
    assert roues(sel) == [("chat_move", HALTE)]


def test_la_halte_prend_malgre_une_reponse_perdue():
    sel = demander_la_sienne()
    sel.sur_route_state("goto", 6.05)
    arriver(sel, 6.15)
    assert suivre(sel, 6.2, 6.3) == [(6.2, "begaiement")] and sel.reprise is not None


def test_la_manoeuvre_de_la_halte_n_annule_pas_son_bug():
    sel = demander_la_sienne()
    sel.sur_route_state("goto", 6.05)
    assert suivre(sel, 6.1, 6.1, v=0.3) == [] and sel.en_cours.candidat.cible == "begaiement"


@pytest.mark.parametrize("ordre", [
    lambda s, t: s.sur_console({"cmd": "stop"}, t),
    lambda s, t: s.sur_chat_move_bouche("stop", t),
    lambda s, t: s.sur_route_cause("cmd", t),
], ids=["stop_console", "stop_voix", "route_off"])
@pytest.mark.parametrize("page", [False, True], ids=["le_sien", "la_page"])
@pytest.mark.parametrize("quand", ["avant_la_reponse", "avant_l_arrivee", "en_plein_bug"])
def test_un_stop_de_david_gagne_toujours_et_rien_ne_repart(ordre, page, quand):
    """SÉCURITÉ (H4) : où qu'il tombe, bug coupé ou jamais lancé, aucun « go », aucune halte, cinq minutes durant."""
    sel, t = (en_marche("coupure", 6.0), 6.0) if page else (demander_la_sienne(), 6.0)
    roues(sel)
    suite = [lambda: (repondre(sel, t + 0.2), sel.sur_route_state("goto", t + 0.2)), lambda: arriver(sel, t + 0.3)]
    if quand != "avant_la_reponse":
        suite.pop(0)()
    if quand == "en_plein_bug":
        suite.pop(0)()
        suivre(sel, 6.4, 6.6)
        if not page:
            sel.sur_animation_state("begaiement", 6.6)
        assert sel.animation_state
    t = 6.7
    ordre(sel, t)
    sorties = roues(sel)
    for etape in suite:
        etape()
    apres = [m for _, m in suivre(sel, 7.1, 300.0)]
    demandes = [s[1] for s in sorties if s[0] == "chat_move"] + [m for m in apres if isinstance(m, dict)]
    assert demandes in ([], [{"cmd": "stop", "origine": "david"}])
    coupures = [s for s in sorties if s == ("animation", False)] + [m for m in apres if m is False]
    assert len(coupures) == (1 if page or quand == "en_plein_bug" else 0)
    assert sel.reprise is None and sel.verrou is not None
    assert not [m for m in apres if isinstance(m, str) and m in BUGS]


@pytest.mark.parametrize("page", [False, True], ids=["le_sien", "la_page"])
def test_le_curseur_relance_la_route_en_plein_bug_il_est_coupe(page):
    """Le régisseur relance une route quittée quand David bouge le curseur (GotoPolicy.fader_rejoins) :
    la route obéit, le bug tombe, dès l'état, et aucune halte ne contre David."""
    sel = en_marche("coupure", 6.0) if page else demander_la_sienne()
    repondre(sel, 6.05)
    sel.sur_route_state("goto", 6.05)
    arriver(sel, 6.15)
    suivre(sel, 6.2, 6.5)
    if not page:
        sel.sur_animation_state("begaiement", 6.55)
    roues(sel)
    sel.sur_route_state("on", 7.0)
    assert suivre(sel, 7.0, 7.3) == [(7.0, False)]


@pytest.mark.parametrize("arrivee", [False, True], ids=["pendant_la_halte", "juste_apres"])
def test_route_rallumee_entre_deux_ticks_le_bug_de_la_page_est_coupe(arrivee):
    sel = en_marche("coupure", 1.0)
    roues(sel)
    sel.sur_route_state("goto", 1.01)
    if arrivee:
        arriver(sel, 1.02)
    sel.sur_route_state("on", 1.03)
    assert suivre(sel, 1.1, 1.3, v=0.5) == [(1.1, False)]


def test_un_on_redit_avant_la_halte_ne_la_finit_pas():
    """La salve de relance fait republier « on » : le refus qui suit doit encore annuler le bug."""
    sel = demander_la_sienne()
    sel.sur_route_state("on", 6.02)
    repondre(sel, 6.05, "halte_refusee", "arret_pose")
    assert sel.en_cours is None and sel.reprise is None


def test_un_geste_de_david_n_est_pas_pris_pour_la_halte():
    """Halte perdue, puis « avance » : un bug de la page doit encore l'arrêter."""
    sel = demander_la_sienne()
    sel.sur_chat_move_bouche(AVANCER, 6.05)
    sel.sur_route_state("goto", 6.1)
    roues(sel)
    sel.sur_animation_state("coupure", 7.5)
    assert roues(sel) == [("chat_move", STOP_DIDIER)]


def test_l_etat_on_disparait_pendant_le_freinage_le_bug_de_la_page_vit():
    """La route est quittée en 0,1 s, il roule encore une demi-seconde : c'est le freinage demandé pour lui."""
    sel = en_marche("coupure", 1.0)
    roues(sel)
    sel.sur_route_state("goto", 1.0)
    arriver(sel, 1.1)
    assert suivre(sel, 1.1, 1.6, v=0.3) == []
    assert suivre(sel, 1.7, 2.0) == []
    assert suivre(sel, 2.1, 2.2, v=0.1) == [(2.1, False)]       # arrêté, puis il avance (télécommande)


def test_l_arrivee_d_une_halte_n_est_l_arrivee_d_aucun_geste():
    """David demande « avance » juste derrière la halte : son issue ne finit pas ce geste, pas encore accepté."""
    sel = demander_la_sienne()
    sel.sur_chat_move_bouche(AVANCER, 6.05)
    arriver(sel, 6.1)
    assert sel.en_cours is not None and sel.geste_corps["etat"] == "en_cours"


def test_corps_etat_dit_un_arret_de_lui_meme_pas_une_arrivee():
    sel = demander_la_sienne()
    sel.sur_route_state("goto", 6.05)
    arriver(sel, 6.15)
    etat = sel.etat_corps(6.2)
    assert (etat.marche, etat.cause, etat.geste) == ("arrete", "didier_stop", None)


def test_une_lubie_en_attente_cede_a_la_halte_d_un_bug_de_la_page():
    """Sinon son pivot partirait en plein bug. Pivot déjà demandé : ce n'est plus sa route, un « stop »."""
    for demande, attendu in ((False, HALTE), (True, STOP_DIDIER)):
        sel = en_marche()
        sel.en_cours = Engagement(Candidat("lubie", "banc", None, "lubie"), 0.5, 20.0, "didier", stop_envoye=demande)
        sel.sur_animation_state("coupure", 1.0)
        assert roues(sel) == [("chat_move", attendu)] and sel.en_cours is None


# ================================================================ contre-relecture de B5b (26/12)
STOPS_DE_DAVID = [lambda s, t: s.sur_console({"cmd": "stop"}, t), lambda s, t: s.sur_chat_move_bouche("stop", t),
                  lambda s, t: (s.sur_route_cause("cmd", t), s.sur_chat_move_bouche("stop", t))]


@pytest.mark.parametrize("etat", ["on", "arrived", "off"])
@pytest.mark.parametrize("stop", STOPS_DE_DAVID, ids=["console", "voix", "voix_apres_route_off"])
def test_sous_un_stop_de_david_aucun_bug_de_la_page_avant_son_go(stop, etat):
    """SÉCURITÉ (R2) : coupé au message même, sans halte ni « stop », quel que soit l'état de la route."""
    sel = en_marche()
    stop(sel, 1.0)
    sel.sur_route_state(etat, 1.1)
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 60.0)
    sorties = sel.vider_sorties()
    assert [s for s in sorties if s[0] in ("chat_move", "animation")] == [("animation", False)]
    assert [s[2]["pourquoi"] for s in sorties if s[0] == "journal"] == [
        "BUG JOUÉ coupé : David l'a arrêté : son go d'abord"]
    sel.sur_animation_state("", 60.1)
    sel.sur_console({"cmd": "go"}, 70.0)
    roues(sel)
    sel.bugs.mesurer(0.0, 0.0, 71.9)
    sel.sur_animation_state("coupure", 72.0)
    assert roues(sel) == ([("chat_move", HALTE)] if etat == "on" else [])


def test_un_stop_tient_meme_si_la_route_revient():
    """Le verrou « route » tombe avec Route ON, pas le « stop » dit pendant qu'elle était éteinte."""
    sel = en_marche()
    sel.sur_route_cause("cmd", 1.0)
    sel.sur_route_state("off", 1.0)
    sel.sur_chat_move_bouche("stop", 2.0)
    sel.sur_route_state("on", 3.0)
    roues(sel)
    assert sel.verrou is None
    sel.sur_animation_state("coupure", 60.0)
    assert roues(sel) == [("animation", False)]
    sel.sur_impro(ALLUMER, 60.1)                              # ni le sien
    assert sel.bugs.arret(60.2, sel._faits_bug()) == "David l'a arrêté"


def test_route_off_seule_coupe_le_bug_en_cours_pas_le_suivant():
    sel = en_marche("coupure", 1.0)
    sel.sur_route_state("goto", 1.1)
    arriver(sel, 1.2)
    roues(sel)
    sel.sur_route_cause("cmd", 3.0)
    sel.sur_route_state("off", 3.0)
    assert suivre(sel, 3.1, 3.3) == [(3.1, False)]
    sel.sur_animation_state("", 3.4)
    sel.sur_animation_state("tic", 10.0)
    assert suivre(sel, 10.0, 12.0) == []


def test_le_verrou_du_corps_sur_n_est_pas_un_stop_de_david():
    """Levé, un bug de la page se rejoue sans go."""
    sel = en_marche()
    sel.sur_route_state("off", 0.5)
    sel.sur_corps_sur(VERROU, 1.0)
    sel.sur_corps_sur(ARME, 2.0)
    sel.sur_animation_state("coupure", 10.0)
    assert suivre(sel, 10.0, 10.5) == []


def curseur(sel, t, **valeur):
    sel.sur_move_reply({"demande": {"cmd": "curseur", "origine": "david"}, "effect": "accepted", "reason": None,
                        "name": None, "source": "director", **valeur}, t)


@pytest.mark.parametrize("page", [False, True], ids=["le_sien", "la_page"])
def test_le_curseur_bouge_en_plein_bug_le_coupe(page):
    """R3 : vers 0, la route quittée ne bouge pas, seul le régisseur le dit."""
    sel = en_marche("coupure", 6.0) if page else demander_la_sienne()
    sel.sur_route_state("goto", 6.05)
    arriver(sel, 6.15)
    suivre(sel, 6.2, 6.5)
    if not page:
        sel.sur_animation_state("begaiement", 6.55)
    assert suivre(sel, 6.6, 8.0) == []
    curseur(sel, 8.05)
    assert suivre(sel, 8.1, 8.5) == [(8.1, False)]


def test_le_curseur_bouge_pendant_l_annonce_annule_le_bug():
    sel = demander_la_sienne()
    curseur(sel, 6.05)
    sel.sur_route_state("goto", 6.1)
    arriver(sel, 6.2)
    assert suivre(sel, 6.3, 7.0) == [] and sel.en_cours is None and sel.reprise is not None


@pytest.mark.parametrize("page", [False, True], ids=["le_sien", "la_page"])
@pytest.mark.parametrize("reponse", [6.05, 10.9], ids=["pilote_gele", "regisseur_reveille_tard"])
def test_une_halte_en_retard_rend_la_reprise(page, reponse):
    """R4 : abandonnée à 9 s, elle arrive à 11 s. Il quitte sa route sans bug : il doit repartir seul."""
    sel = en_marche("coupure", 6.0) if page else demander_la_sienne()
    roues(sel)
    if reponse < 9.0:
        repondre(sel, reponse)
    assert suivre(sel, 6.1, 10.8, v=0.5) == ([(9.0, False)] if page else [])
    sel.sur_animation_state("", 10.8)
    assert sel.reprise is None
    if reponse > 9.0:
        repondre(sel, reponse)
    sel.sur_route_state("goto", 11.0)
    arriver(sel, 11.1)
    assert sel.reprise is not None
    demandes = [(t, m) for t, m in suivre(sel, 11.2, 60.0) if isinstance(m, dict)]     # expressions exclues
    assert [m for _, m in demandes] == [GO_DIDIER]


@pytest.mark.parametrize("ordre", STOPS_DE_DAVID + [lambda s, t: s.sur_route_cause("cmd", t)],
                         ids=["console", "voix", "voix_apres_route_off", "route_off"])
def test_une_halte_en_retard_sous_un_verrou_de_david_ne_rend_rien(ordre):
    sel = demander_la_sienne()
    suivre(sel, 6.1, 10.0, v=0.5)
    ordre(sel, 10.5)
    roues(sel)
    arriver(sel, 11.0)
    assert sel.reprise is None and not [m for _, m in suivre(sel, 11.1, 120.0) if isinstance(m, dict) or m in BUGS]


def test_une_halte_a_l_heure_ne_retire_pas_la_reprise():
    """Le délai de silence n'est tiré qu'une fois ; une halte abandonnée par la route n'arme rien."""
    sel = demander_la_sienne()
    avant = sel.reprise
    arriver(sel, 6.1)
    assert sel.reprise is avant
    sel._desarmer_reprise("essai")
    sel.sur_goto_result({"name": "halte", "result": "aborted", "reason": "route_off"}, 6.2)
    assert sel.reprise is None


def test_la_halte_oublie_l_ordre_de_la_page_en_attente():
    """R9 : un ordre en attente (tick bloqué), puis un bug de la page. L'ordre partirait en plein bug."""
    sel = en_marche()
    sel.ordre = {"action": "repartir", "cible": None, "cmd": "reviens", "pourquoi": "essai", "t": 0.5}
    sel.sur_animation_state("coupure", 2.0)
    assert roues(sel) == [("chat_move", HALTE)] and sel.ordre is None
    assert suivre(sel, 2.1, 2.5) == []


def test_ni_la_bouche_ni_la_page_ne_demandent_une_halte():
    for origine in ("david", "didier"):
        sel = en_marche()
        sel.sur_chat_move_bouche({"cmd": "halte", "origine": origine}, 1.0)
        sel.sur_console({"cmd": "halte"}, 2.0)
        assert roues(sel) == [] and sel.en_cours is None
    assert HALTE["cmd"] not in COMMANDES_REGISSEUR and HALTE["cmd"] not in CMDS


@pytest.mark.parametrize("redit", [False, True])
def test_son_bug_relance_de_la_page_n_est_coupe_qu_une_fois(redit):
    """Le même nom redit pendant son bug : « à la main » pour bug.py, toujours engagé pour le sélecteur."""
    sel = lancer(repos())
    sel.sur_animation_state("begaiement", 6.02)
    sel.sur_animation_state("begaiement", 6.5)
    sel.sur_console({"cmd": "stop"}, 7.0)
    if redit:
        sel.sur_animation_state("begaiement", 7.05)
    sel.tick(7.1)
    sel.tick(7.2)
    assert anims(sel) == [False]


# ================================================================ avis de David (B2 bis)
def test_un_bug_a_refaire_est_saute_et_l_avis_pris_sans_redemarrer():
    sel, ecartes = repos(), {"begaiement"}
    sel.bugs.a_refaire = lambda: ecartes
    # Posé après le premier bug, sans redémarrer : court_circuit n'est plus joué, faux_redemarrage prend sa place.
    out = jouer(sel, 420.0, [(100.0, lambda s, t: ecartes.add("court_circuit"))])
    assert [b for _, b in animations(out)] == ["coupure", "faux_redemarrage", "mise_a_jour"]


@pytest.mark.parametrize("a_refaire", [set(BUGS), None])
def test_plus_aucun_jouable_ou_registre_illisible_aucun_bug(a_refaire):
    sel = repos()
    sel.bugs.a_refaire = lambda: a_refaire
    out = jouer(sel, 60.0)
    assert animations(out) == []
    assert [a for _, a, _ in decisions(out)][:2] == ["spontanee", "spontanee"]     # il vit quand même


def test_a_refaire_se_joue_encore_a_la_main():
    sel = repos()
    sel.bugs.a_refaire = lambda: set(BUGS)
    out = jouer(sel, 20.0, [(1.0, lambda s, t: s.sur_animation_state("coupure", t)),
                            (17.0, lambda s, t: s.sur_animation_state("", t))])
    assert animations(out) == [] and jeux(out)[:3] == [(0.0, None), (1.0, "en_cours"), (17.0, "fini")]


def test_bugs_a_refaire_lus_au_registre(tmp_path):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    sequences, registre = tmp_path / "json" / "sequences", tmp_path / "json" / "validations-sim.json"

    def poser(**avis):
        registre.write_text(json.dumps({"version": 1, "sequence": {"bugs-joues/" + id_: {"avis": {
            "valeur": valeur, "note": "", "empreinte": donnees.empreinte_contenu("sequence", "bugs-joues/" + id_, tmp_path)}}
            for id_, valeur in avis.items()}}))
    poser(tic="a_refaire", coupure="garder")
    assert bugs_a_refaire(sequences, BUGS) == {"tic"}
    tic = sequences / "bugs-joues" / "tic.json"
    tic.write_text(json.dumps(dict(json.loads(tic.read_text()), duration=3000)))       # refait : à revoir
    assert bugs_a_refaire(sequences, BUGS) == set()
    registre.write_text("{")
    with pytest.raises(ValueError):
        bugs_a_refaire(sequences, BUGS)


# ================================================================ contrat du node
def test_le_node_lit_les_avis_et_dit_une_fois_un_registre_illisible(monkeypatch, tmp_path):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    registre = tmp_path / "json" / "validations-sim.json"
    registre.write_text(json.dumps({"version": 1, "sequence": {"bugs-joues/tic": {"avis": {
        "valeur": "a_refaire", "note": "", "empreinte": donnees.empreinte_contenu("sequence", "bugs-joues/tic", tmp_path)}}}}))
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    lignes = []
    monkeypatch.setattr(noeud, "_journaliser", lambda type_, payload: lignes.append((type_, payload["pourquoi"])))
    assert noeud.sel.bugs.a_refaire() == {"tic"} and lignes == []
    bon = registre.read_text()
    registre.write_text("[]")
    dit = ("refus", "avis de David sur les bugs illisibles : aucun bug joué seul "
                    "(json/validations-sim.json : objet JSON par famille attendu)")
    assert [noeud.sel.bugs.a_refaire() for _ in range(3)] == [None] * 3 and lignes == [dit]
    registre.write_text(bon)
    assert noeud.sel.bugs.a_refaire() == {"tic"}
    registre.write_text("[]")
    assert noeud.sel.bugs.a_refaire() is None and lignes == [dit, dit]


def lancer_node(monkeypatch, journal_dir, sequences=SEQUENCES):
    """Vrai jeu_node.main sous le rclpy factice -> le node."""
    monkeypatch.syspath_prepend(MONO + "/tests/factices")
    import rclpy_factice
    banc = rclpy_factice.installer(monkeypatch)
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    monkeypatch.setitem(sys.modules, "ament_index_python", types.ModuleType("ament_index_python"))
    monkeypatch.setitem(sys.modules, "ament_index_python.packages",
                        types.SimpleNamespace(get_package_share_directory=lambda paquet: PKG))
    # JeuNode a son propre attribut `journal`, que le factice rend comme journal ROS.
    monkeypatch.setattr(sys.modules["rclpy.node"].Node, "get_logger", lambda noeud: logging.getLogger("jeu"))
    banc.parametres.update({"sequences_dir": sequences, "journal_dir": str(journal_dir)})
    banc.importer("didier_jeu.jeu_node").main()
    return banc.noeuds[0]


def test_le_node_passe_la_vitesse_mesuree_aux_bugs(monkeypatch, tmp_path):
    """Avance, dérive latérale et pivot arrivent à mesurer()."""
    noeud = lancer_node(monkeypatch, tmp_path)
    abo = noeud.abonnements["ground_truth/odom"]
    recu = []
    noeud.sel.bugs.mesurer = lambda *a: recu.append(a[:2] + a[3:])
    v = types.SimpleNamespace(linear=types.SimpleNamespace(x=-0.3, y=0.4), angular=types.SimpleNamespace(z=-0.2))
    abo.rappel(types.SimpleNamespace(twist=types.SimpleNamespace(twist=v)))
    assert recu == [(0.5, -0.2, -0.3)]
    del noeud.sel.bugs                      # mode dégradé (RelaisSeul) : ignorée, sans exception
    abo.rappel(types.SimpleNamespace(twist=types.SimpleNamespace(twist=v)))


def test_le_node_branche_la_bouche_latchee_et_l_inventaire():
    with open(PKG + "/didier_jeu/jeu_node.py", encoding="utf-8") as f:
        noeuds = list(ast.walk(ast.parse(f.read())))
    affectations = {ast.unparse(n.targets[0]): ast.unparse(n.value) for n in noeuds if isinstance(n, ast.Assign)}
    abonnements = [[ast.unparse(a) for a in n.args] for n in noeuds
                   if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "create_subscription"]
    assert ["StringTime", "CHAT_STATE_TOPIC", "self._json(self.sel.sur_chat_state)", "qos.latched()"] in abonnements
    assert affectations["CHAT_STATE_TOPIC"] == "'chat_state'"
    with open(MONO + "/packages/didier_vision/didier_vision/nodes/chat_node.py", encoding="utf-8") as f:
        assert re.search(r'^CHAT_STATE_TOPIC = "chat_state"$', f.read(), re.M)
    assert ["Odometry", "ODOM_TOPIC", "self._on_odom", "1"] in abonnements
    assert affectations["self.sel.bugs.inventaire"] == "inventaire.acceptes"


# ================================================================ la parole pendant le bug (B5d, étude bugs §11.5)
# Mutations à voir rougir : consigne envoyée à l'annonce, sans l'avance, deux fois, après une coupure, une parole ou
# une fin ; le bug coupé par sa propre phrase.
def consignes(out):
    return [(o[0], o[3]) for o in out if o[1] == "consigne_bug"]


def seulement(nom, **kw):
    sel = repos(**kw)
    sel.bugs.inventaire = tuple(b for b in sel.bugs.inventaire if b.id == nom)
    return sel


@pytest.mark.parametrize("nom,instant", [
    ("coupure", 10.5),          # lancé à 6,0 ; voix à 6,5 s, 2 s d'avance
    ("tete_figee", 7.0), ("faux_redemarrage", 12.6),
    ("mise_a_jour", 6.1), ("tic", 6.1),      # l'avance passe avant le début : tout de suite (tick suivant)
])
def test_sa_consigne_part_a_l_avance_une_seule_fois(nom, instant):
    out = jouer(seulement(nom), 60.0)
    assert consignes(out) == [(instant, nom)]
    assert [o[4] for o in out if o[1] == "consigne_bug"] == [False]      # son initiative : « off » la coupe
    assert [(t, p["sequence"]) for t, p in journal(out, "consigne_bug")] == [(instant, nom)]


def test_la_consigne_du_bug_de_la_page_prend_le_meme_chemin():
    for allume in (True, False):
        out = jouer(repos(allume=allume), 18.0, [(1.0, lancer_a_la_main()), (17.0, lancer_a_la_main(""))])
        assert [o for o in out if o[1] == "consigne_bug"] == [(5.5, "consigne_bug", (
            "Tu as eu un trou noir. Tu ne sais plus où tu es, ni depuis quand. Tu soupçonnes quelqu'un du public de "
            "t'avoir débranché exprès."), "coupure", True)]         # due : David l'a lancé


def test_sans_consigne_il_se_joue_muet():
    out = jouer(repos(), 12.0)
    assert animations(out) == [(6.0, "begaiement")] and consignes(out) == []


@pytest.mark.parametrize("page", [False, True], ids=["le_sien", "la_page"])
@pytest.mark.parametrize("coupe", [
    lambda s, t: s.sur_console({"cmd": "stop"}, t),
    lambda s, t: s.sur_chat_move_bouche("stop", t),
    lambda s, t: s.sur_corps_sur(VERROU, t),
    lambda s, t: s.sur_parole("dis donc", t),            # ne coupe pas celui de la page, mais sa consigne tombe
    lambda s, t: s.sur_animation_state("moon-walk", t),
], ids=["stop_console", "stop_voix", "arret_urgence", "parole", "autre_sequence"])
def test_coupe_ou_interrompu_avant_l_heure_il_ne_dit_rien(page, coupe):
    """Au tick même où la consigne est due (10,5 ; 5,5 pour la page), la coupure passe devant."""
    evs = [(1.0, lancer_a_la_main()), (5.5, coupe)] if page else [(10.5, coupe)]
    assert consignes(jouer(repos(allume=False) if page else seulement("coupure"), 20.0, evs)) == []


def test_un_bug_de_la_page_sous_un_stop_ne_dit_rien():
    sel = repos(allume=False)
    out = jouer(sel, 20.0, [(1.0, lambda s, t: s.sur_console({"cmd": "stop"}, t)), (8.0, lancer_a_la_main("tic"))])
    assert animations(out) == [(8.0, False)] and consignes(out) == []


def test_relance_sous_le_meme_nom_la_consigne_repart_de_zero():
    out = jouer(repos(allume=False), 25.0, [(1.0, lancer_a_la_main()), (4.0, lancer_a_la_main())])
    assert consignes(out) == [(8.5, "coupure")]


@pytest.mark.parametrize("page", [False, True], ids=["le_sien", "la_page"])
def test_sa_propre_phrase_ne_coupe_pas_son_bug(page):
    """P8 : chat_state pendant le bug ne fait rien."""
    etats = [(t, lambda s, t, e=e: s.sur_chat_state(e, t)) for t, e in (
        (11.0, "thinking"), (12.5, "speaking"), (17.0, "listening"))]
    evs = etats + ([(8.0, lancer_a_la_main()), (24.0, lancer_a_la_main(""))] if page else [])
    out = jouer(repos(allume=False) if page else seulement("coupure"), 40.0, evs)
    assert False not in [a for _, a in animations(out)]
    assert jeux(out)[-1] == ((24.0 if page else 22.0), "fini")


def test_le_node_publie_la_consigne_sur_chat_prompt(monkeypatch, tmp_path):
    noeud = lancer_node(monkeypatch, tmp_path)
    noeud.sel.sorties += [("consigne_bug", "Tu râles.", "tic", False), ("consigne_bug", "Tu râles.", "tic", True)]
    noeud._vider()
    assert [m.msg for m in noeud.publishers["chat_prompt"].messages] == [
        '{"direction": "Tu râles.", "raison": "bug joué", "bug": "tic"}',
        '{"direction": "Tu râles.", "raison": "bug joué", "bug": "tic", "due": true}']


# ================================================================ dire vrai (T192)
# Mutations à voir rougir : le texte tu, ou dit sous le verrou ; le verrou des bugs levé sans go ; la cause du curseur
# oubliée, ou gardée après un autre ordre.
def coupures(sorties):
    return [s[2]["pourquoi"] for s in sorties if s[0] == "journal" and s[1] == "annulation"]


def test_route_off_stop_vocal_route_on_curseur_la_page_dit_que_les_bugs_attendent_le_go():
    sel = en_marche()
    sel.sur_route_cause("cmd", 1.0)
    sel.sur_route_state("off", 1.0)
    sel.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 2.0)
    sel.sur_seance(DAVID_ARRETE, 2.1)
    dit = sel.intention(2.5)        # sous le verrou, « arrêté jusqu'au go » est déjà sur la page
    assert (dit["verrou"], dit["pourquoi"]) == (True, "David « stop » : arrêté jusqu'à son go")
    sel.sur_route_state("on", 3.0)
    curseur(sel, 4.0, valeur=0.5)
    sel.sur_seance(EN_ROUTE, 4.1)
    dit = sel.intention(5.0)
    assert (dit["verrou"], dit["pourquoi"]) == (
        False, "bugs retenus : dire GO — David « stop » : arrêté jusqu'à son go")
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 30.0)        # toujours retenus : le dire ne lève rien
    sorties = sel.vider_sorties()
    assert sorties[0] == ("animation", False)
    assert coupures(sorties) == ["BUG JOUÉ coupé : David l'a arrêté : son go d'abord"]
    sel.sur_animation_state("", 30.1)
    sel.sur_chat_move_bouche({"cmd": "go", "origine": "david"}, 31.0)
    assert sel.intention(31.0)["pourquoi"] == "David « go »"


@pytest.mark.parametrize("ordres,raison", [
    ([lambda s, t: curseur(s, t, valeur=0.4)], "David a bougé le curseur de vitesse"),
    ([lambda s, t: s.sur_route_off(t)], "un stop ou un ordre est arrivé"),
    ([lambda s, t: curseur(s, t, valeur=0.4), lambda s, t: s.sur_route_off(t)], "un stop ou un ordre est arrivé"),
], ids=["curseur", "route_off", "curseur_puis_route_off"])
def test_un_bug_clique_juste_apres_un_ordre_est_coupe_pour_la_vraie_raison(ordres, raison):
    sel = repos(allume=False)
    for i, ordre in enumerate(ordres):
        ordre(sel, 10.0 + i / 10)
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 10.8)
    sorties = sel.vider_sorties()
    assert sorties[0] == ("animation", False) and coupures(sorties) == [f"BUG JOUÉ coupé : {raison}"]


def test_son_bug_coupe_par_le_curseur_dit_le_curseur():
    sel = lancer(repos())
    sel.sur_animation_state("begaiement", 6.02)
    sel.vider_sorties()
    curseur(sel, 7.0, valeur=0.4)
    sel.tick(7.1)
    assert coupures(sel.vider_sorties()) == [
        "BUG JOUÉ coupé : David a bougé le curseur de vitesse → il arrête de jouer un faux bug (il bute sur une "
        "syllabe et tout son corps bute avec, deux fois)"]


# ================================================================ curseur de vitesse à 0 : aucun bug (R10) [sécurité]
@pytest.mark.parametrize("route", ["on", "arrived", "off"])
def test_curseur_a_0_un_bug_de_la_page_est_coupe_des_qu_il_est_vu(route):
    """La route quittée, plus rien ne tenait ses roues. Coupé au message même, sans halte ni arrêt demandé."""
    sel = repos(allume=False)
    sel.sur_seance(EN_ROUTE, 0.0)
    sel.sur_route_state(route, 0.0)
    curseur(sel, 0.5, valeur=0.0)
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 30.0)
    sorties = sel.vider_sorties()
    assert sorties[0] == ("animation", False) and [s for s in sorties if s[0] == "chat_move"] == []
    assert [s[2]["pourquoi"] for s in sorties if s[0] == "journal"] == [
        "BUG JOUÉ coupé : le curseur de vitesse est à 0"]
    assert suivre(sel, 30.1, 30.5) == []


def test_curseur_a_0_il_n_en_choisit_aucun_jusqu_a_ce_que_david_le_remonte():
    out = jouer(repos(), 60.0, [(1.0, lambda s, t: curseur(s, t, valeur=0.0)),
                                (30.0, lambda s, t: curseur(s, t, valeur=0.4))])
    assert "bug" not in [a for t, a, _ in decisions(out) if t < 30.0]
    assert [b for _, b in animations(out)] == ["begaiement"] and animations(out)[0][0] > 30.0


@pytest.mark.parametrize("dernier", [{}, {"valeur": None}, {"valeur": "0,5"}, {"valeur": float("nan")}],
                         ids=["absente", "nulle", "texte", "nan"])
def test_curseur_illisible_la_derniere_valeur_connue_reste(dernier):
    for connue, coupe in ((0.0, True), (0.4, False)):
        sel = repos(allume=False)
        curseur(sel, 0.5, valeur=connue)
        curseur(sel, 1.0, **dernier)
        sel.vider_sorties()
        sel.sur_animation_state("coupure", 30.0)
        assert (("animation", False) in sel.vider_sorties()) is coupe


def test_curseur_jamais_dit_ne_bloque_pas():
    sel = repos(allume=False)
    curseur(sel, 0.5)               # un geste sans valeur : on ne sait pas où il est
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 30.0)
    assert ("animation", False) not in sel.vider_sorties()


def test_curseur_mis_a_0_en_plein_bug_puis_relance_de_la_page():
    """Le geste coupe celui qui joue ; relancé, il est coupé de nouveau."""
    sel = repos(allume=False)
    sel.sur_animation_state("coupure", 10.0)
    curseur(sel, 12.0, valeur=0.0)
    assert suivre(sel, 12.1, 12.5) == [(12.1, False)]
    sel.sur_animation_state("", 12.6)
    sel.vider_sorties()
    sel.sur_animation_state("coupure", 20.0)
    assert sel.vider_sorties()[0] == ("animation", False)


# ================================================================ Route OFF, pilote de route mort (T195) [sécurité]
@pytest.mark.parametrize("ordre", ["off", '"off"', "false", "0"])
@pytest.mark.parametrize("page", [True, False], ids=["page", "le_sien"])
def test_route_off_coupe_le_bug_sans_attendre_le_pilote_de_route(monkeypatch, tmp_path, page, ordre):
    """Seul l'ordre arrive : ni cause ni état, route_driver est mort. « on » et « restart » ne coupent rien."""
    noeud = lancer_node(monkeypatch, tmp_path)
    sel = repos(allume=not page)
    noeud.sel = sel
    if not page:
        jouer(sel, 7.0)                              # le sien, en scène depuis 6,0 s
    else:
        sel.sur_animation_state("begaiement", 6.0)
    sel.vider_sorties()
    monkeypatch.setattr(time, "monotonic", lambda: 7.0)
    abo = noeud.abonnements["route"]
    for autre in ("on", "restart"):
        abo.rappel(types.SimpleNamespace(msg=autre))
    assert suivre(sel, 7.1, 7.3) == []
    monkeypatch.setattr(time, "monotonic", lambda: 7.4)
    abo.rappel(types.SimpleNamespace(msg=ordre))
    assert suivre(sel, 7.5, 7.7) == [(7.5, False)]


def test_un_off_sur_route_ne_vient_jamais_de_didier():
    """La halte et l'abandon d'un geste passent par route_goto : dans le régisseur, seul le « off » de David redit
    (_redire_off) en publie un. Un second émetteur couperait les bugs de Didier. Seule exception, un ordre de David
    aussi : « suis-moi » dit ou tapé, en sim (chat_node ; « off » seulement, par Suivi : test_suivi.py)."""
    sources = {}
    for paquet in ("didier_rehearsal", "didier_jeu", "didier_vision", "didier_core", "telecommande_core"):
        for chemin in pathlib.Path(MONO, "packages", paquet, paquet).rglob("*.py"):
            texte = chemin.read_text(encoding="utf-8")
            if re.search(r'create_publisher\(\w+, (?:ROUTE_CMD_TOPIC\b|topics\.ROUTE\b|"route")', texte):
                sources[chemin.name] = texte
    assert sorted(sources) == ["chat_node.py", "director_node.py"]
    regisseur = ast.parse(sources["director_node.py"])
    emetteurs = {f.name: ast.unparse(a.keywords[0].value) for f in ast.walk(regisseur) if isinstance(f, ast.FunctionDef)
                 for c in ast.walk(f) if isinstance(c, ast.Call) and ast.unparse(c.func) == "self.pub_route.publish"
                 for a in c.args}
    assert emetteurs == {"_envoyer_on": "'on'", "_redire_off": "'off'"}


# ================================================================ fichier ajouté ou modifié en marche (T196) [sécurité]
def test_un_bug_ajoute_ou_modifie_apres_le_demarrage_est_surveille(monkeypatch, tmp_path):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    dossier = tmp_path / "json" / "sequences" / "bugs-joues"
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    lectures = []
    vraie = noeud._relire_bugs.__globals__["bugs_joues"]
    monkeypatch.setitem(noeud._relire_bugs.__globals__, "bugs_joues", lambda d: lectures.append(d) or vraie(d))
    bugs, joues = noeud.sel.bugs, []
    monkeypatch.setattr(time, "monotonic", lambda: 100.0)

    def en_scene(nom):
        noeud.abonnements["animation_state"].rappel(types.SimpleNamespace(msg=json.dumps(nom)))
        joues.append(nom)
        b = bugs.a_la_main(100.0)
        return b and (b.id, b.duree_s)
    assert en_scene("tic") == ("tic", 4.0) and en_scene("parle") is None and lectures == []     # rien n'a changé

    tic = json.loads((dossier / "tic.json").read_text())
    (dossier / "neuf.json").write_text(json.dumps(tic))
    (dossier / "tic.json").write_text(json.dumps(dict(tic, duration=8000, right_arm=[[0, "stop"]])))
    assert en_scene("neuf") == ("neuf", 4.0) and en_scene("tic") == ("tic", 8.0) and len(lectures) == 1

    (dossier / "neuf.json").unlink()                 # animations_node l'a encore en mémoire
    (dossier / "tic.json").write_text("{")
    assert en_scene("neuf") == ("neuf", 45.0) and en_scene("tic") == ("tic", 45.0) and len(lectures) == 2
    assert {"neuf", "tic"}.isdisjoint(b.id for b in bugs.inventaire)      # surveillés, plus jamais proposés


def test_un_bug_refuse_des_le_demarrage_est_coupe_comme_les_autres(monkeypatch, tmp_path):
    """Un son absent suffit à le faire refuser ; animations_node le joue quand même à la demande."""
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    fichier = tmp_path / "json" / "sequences" / "bugs-joues" / "tic.json"
    fichier.write_text(json.dumps(dict(json.loads(fichier.read_text()), audios=[[0, "absent.wav"]])))
    sel = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences")).sel
    assert "tic" not in [b.id for b in sel.bugs.inventaire]
    sel.bugs.stop(1.0, de_david=True)
    sel.vider_sorties()
    sel.sur_animation_state("tic", 10.0)
    sel.tick(10.1)
    assert ("animation", False) in sel.vider_sorties()


def test_un_inventaire_rate_au_demarrage_est_relu(monkeypatch, tmp_path):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    registre = tmp_path / "json" / "expressions.json"
    bon = registre.read_text()
    registre.write_text("{")
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    assert noeud.sel.bugs.inventaire == () and "tic" in noeud.sel.bugs.surveilles
    registre.write_text(bon)
    noeud.abonnements["animation_state"].rappel(types.SimpleNamespace(msg='"tic"'))
    assert [b.id for b in noeud.sel.bugs.inventaire] == FICHIERS


def test_dossier_des_bugs_illisible_l_etat_de_la_sequence_arrive_quand_meme(monkeypatch, tmp_path):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))

    def casse(_):
        raise RuntimeError("disque")
    monkeypatch.setitem(noeud._relire_bugs.__globals__, "fichiers_bugs", casse)
    noeud.abonnements["animation_state"].rappel(types.SimpleNamespace(msg='"tic"'))
    assert noeud.sel.animation_state == "tic" and [b.id for b in noeud.sel.bugs.inventaire] == FICHIERS


# ================================================================ sélecteur relancé (T194) [sécurité]
# Mutations à voir rougir : l'arrêt posé ou le curseur pas lu au premier état ; lu aux suivants aussi.
def relance(etat):
    """Sélecteur neuf, route quittée : il ne sait rien d'autre que l'état latché du régisseur."""
    sel = fabriquer()
    sel.bugs.inventaire = bugs_joues(SEQUENCES, "/absent").acceptes
    sel.sur_seance(etat, 0.0)
    sel.sur_route_state("arrived", 0.0)
    sel.sur_corps_sur(ARME, 0.0)
    return sel


def vu_en_scene(sel, t):
    sel.vider_sorties()
    sel.sur_animation_state("coupure", t)
    coupe = ("animation", False) in sel.vider_sorties()
    sel.sur_animation_state("", t + 0.1)
    return coupe


def test_relance_sous_un_arret_pose_aucun_bug_avant_le_go_de_david():
    sel = relance({"seance": "en_cours", "arret_vocal": True, "curseur_a_zero": False})
    assert vu_en_scene(sel, 10.0) is True
    sel.sur_seance({"seance": "en_cours", "arret_vocal": False, "curseur_a_zero": False}, 15.0)
    assert vu_en_scene(sel, 20.0) is True           # l'arrêt levé sans son go ne suffit pas
    sel.sur_console({"cmd": "go"}, 30.0)
    assert vu_en_scene(sel, 40.0) is False


def test_relance_curseur_a_0_aucun_bug_jusqu_a_ce_que_david_le_releve():
    sel = relance({"seance": "en_cours", "arret_vocal": False, "curseur_a_zero": True})
    assert vu_en_scene(sel, 10.0) is True
    sel.sur_console({"cmd": "go"}, 15.0)
    assert vu_en_scene(sel, 20.0) is True           # un go ne relève pas le curseur
    curseur(sel, 25.0, valeur=0.4)
    assert vu_en_scene(sel, 30.0) is False


def test_seul_le_premier_etat_lisible_vaut_un_stop_de_david():
    """Un arrêt posé ensuite, par Didier lui-même, ne l'interdit pas ; un état illisible ne compte pas."""
    libre = {"seance": "en_cours", "arret_vocal": False, "curseur_a_zero": False}
    pose = {"seance": "en_cours", "arret_vocal": True, "curseur_a_zero": False}
    sel = relance(libre)
    sel.sur_seance(pose, 5.0)
    assert vu_en_scene(sel, 10.0) is False
    sel = relance("illisible")
    sel.sur_seance(pose, 5.0)
    assert vu_en_scene(sel, 10.0) is True


def test_le_node_en_mode_degrade_connait_les_bugs_du_dossier(monkeypatch, tmp_path):
    """Un JSON illisible fait tomber le sélecteur, pas la liste des noms."""
    shutil.copytree(MONO + "/data/json/sequences/bugs-joues", tmp_path / "json" / "sequences" / "bugs-joues")
    (tmp_path / "json" / "sequences" / "casse.json").write_text("{")
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    assert type(noeud.sel).__name__ == "RelaisSeul" and sorted(noeud.sel.bugs_connus) == FICHIERS
    (tmp_path / "json" / "sequences" / "bugs-joues" / "neuf.json").write_text("{")
    noeud.abonnements["animation_state"].rappel(types.SimpleNamespace(msg='"neuf"'))
    assert "neuf" in noeud.sel.bugs_connus           # ajouté ensuite (T196)


def test_un_bug_de_la_page_coupe_n_est_pas_suivi_d_une_expression():
    """Fumée du 26/12 : l'ennui montait pendant le bug, une expression partait 1 s après le STOP de David."""
    sel = repos()
    out = jouer(sel, 14.0, [(1.0, lambda s, t: s.sur_animation_state("coupure", t)),
                            (9.0, lambda s, t: s.sur_console({"cmd": "stop"}, t))])
    noms = [(o[0], o[2]) for o in out if o[1] == "animation"]
    assert (9.0, False) in noms
    assert [t for t, n in noms if n] and min(t for t, n in noms if n) >= 12.0


# ================================================================ l'arrêt de David, à chaque état (T207) [sécurité]
# Mutations à voir rougir : arret_david lu au premier état seulement, oublié dans _interdit ou pour le bug de la page,
# gardé après que l'état l'a levé ; heure dite perdue entre le message et le go relayé.
DAVID_ARRETE = {"seance": "en_cours", "arret_vocal": True, "curseur_a_zero": False, "arret_david": True}
DIDIER_ARRETE = dict(DAVID_ARRETE, arret_david=False)


def test_un_arret_de_david_pose_apres_le_premier_etat_interdit_les_bugs_tant_qu_il_tient():
    """Trou 3 : sélecteur en train de redémarrer, le stop n'arrive que par l'état suivant."""
    sel = relance({"seance": "en_cours", "arret_vocal": False, "curseur_a_zero": False, "arret_david": False})
    assert vu_en_scene(sel, 10.0) is False
    sel.sur_seance(DAVID_ARRETE, 15.0)
    assert vu_en_scene(sel, 20.0) is True
    sel.sur_seance("illisible", 25.0)
    assert vu_en_scene(sel, 30.0) is True           # le dernier état LU reste
    sel.sur_seance(DIDIER_ARRETE, 35.0)
    assert vu_en_scene(sel, 40.0) is False          # tombé avec l'état : pas un verrou de plus


def test_un_arret_de_david_dit_par_l_etat_coupe_le_bug_de_la_page_en_scene():
    sel = relance(DIDIER_ARRETE | {"arret_vocal": False})
    sel.sur_animation_state("coupure", 10.0)
    sel.vider_sorties()
    sel.sur_seance(DAVID_ARRETE, 10.5)
    sel.tick(10.6)
    assert ("animation", False) in sel.vider_sorties()


def test_un_arret_de_david_dit_par_l_etat_coupe_le_sien_et_n_en_laisse_partir_aucun():
    def animations(evenements):
        return [(o[0], o[2]) for o in jouer(repos(), 60.0, evenements) if o[1] == "animation" and o[2] in (False, *BUGS)]
    [(t, nom), *_] = animations(())
    assert nom in BUGS
    pose = (t + 1.0, lambda s, t: s.sur_seance(DAVID_ARRETE, t))
    assert animations([pose]) == [(t, nom), (round(t + 1.0, 6), False)]
    assert animations([(t - 1.0, pose[1])]) == []


@pytest.mark.parametrize("topic, demande", [("rehearsal/chat_move", {"cmd": "go", "origine": "david"}),
                                            ("jeu/console", {"cmd": "go"})], ids=["bouche", "console"])
@pytest.mark.parametrize("degrade", [False, True], ids=["selecteur", "degrade"])
def test_le_node_relaie_le_go_de_david_avec_l_heure_ou_il_l_a_dit(monkeypatch, tmp_path, topic, demande, degrade):
    (tmp_path / "casse.json").write_text("{")
    noeud = lancer_node(monkeypatch, tmp_path / "journal", *([str(tmp_path)] if degrade else []))
    assert (type(noeud.sel).__name__ == "RelaisSeul") is degrade
    rappel, msg = noeud.abonnements[topic].rappel, types.SimpleNamespace(msg=json.dumps(demande))
    rappel(msg, {"source_timestamp": 1700000000250000000, "received_timestamp": 1700000009000000000})
    rappel(msg, {"source_timestamp": 0})
    assert [json.loads(m.msg) for m in noeud.publishers["jeu/chat_move"].messages] == [
        {"cmd": "go", "origine": "david", "dit_a": 1700000000.25}, {"cmd": "go", "origine": "david"}]
    # rclpy ne passe `info` qu'à un rappel qui refuse un seul argument.
    with pytest.raises(TypeError):
        inspect.signature(rappel).bind(msg)


# ================================================================ retenu sur sa route par un arrêt posé (T238) [sécurité]
# Mutations à voir rougir : `retenu` toujours faux ; vrai route quittée ; oublié pour le bug de la page.
def pose_sur_sa_route(sel, t):
    """Lubie trop proche pour pivoter : un « stop » de Didier, la route reste « on » et tient les roues à zéro."""
    sel.sur_seance(DIDIER_ARRETE, t)
    sel.sur_route_state("on", t)


def test_pose_sur_sa_route_aucun_bug_puis_reparti_halte_et_bug():
    out = rouler(repos(), 40.0, [(0.0, pose_sur_sa_route), (30.0, sur_sa_route)], vitesse=0.0)
    choix = [(t, a) for t, a, _ in decisions(out)]
    assert "bug" not in [a for t, a in choix if t < 30.0] and "spontanee" in [a for t, a in choix if t < 30.0]
    [(t_halte, demande)] = moves(out)
    [(t_bug, nom)] = animations(out)
    assert (demande, nom) == (HALTE, "begaiement") and 32.0 <= t_halte < t_bug <= t_halte + 0.6


def test_pose_sur_sa_route_pendant_l_annonce_le_bug_est_annule():
    out = jouer(repos(), 9.0, [(5.0, pose_sur_sa_route)])
    assert decisions(out)[0] == (4.0, "bug", "begaiement") and animations(out) == [] and moves(out) == []
    assert [(t, p["pourquoi"].split(" → ")[0]) for t, p in journal(out, "annulation")] == [
        (5.0, "BUG JOUÉ annulé : sa route retient ses roues : dire GO (impro allumée, il peut repartir seul)")]


@pytest.mark.parametrize("etat", ["off", "arrived"])
def test_arret_pose_route_quittee_le_bug_joue_sur_place(etat):
    """Le pilote de route se tait : les roues du bug passent."""
    quittee = lambda s, t: (s.sur_seance(DIDIER_ARRETE, t), s.sur_route_state(etat, t))  # noqa: E731
    out = jouer(repos(), 9.0, [(0.0, quittee)])
    assert animations(out) == [(6.0, "begaiement")] and moves(out) == []
    out = jouer(repos(allume=False), 9.0, [(0.0, quittee), (1.0, lancer_a_la_main())])
    assert animations(out) == [] and moves(out) == []


@pytest.mark.parametrize("nom", ["coupure", "danse_reality"])
def test_pose_sur_sa_route_un_bug_de_la_page_est_refuse_et_le_dit(nom):
    """Au message même, une fois, sans rien demander au régisseur ; reparti, le même bug joue après sa halte."""
    sel = repos(allume=False)
    pose_sur_sa_route(sel, 0.5)
    sel.vider_sorties()
    sel.sur_animation_state(nom, 10.0)
    sorties = sel.vider_sorties()
    assert [s for s in sorties if s[0] in ("chat_move", "animation")] == [("animation", False)]
    assert coupures(sorties) == ["BUG JOUÉ coupé : sa route retient ses roues : dire GO (impro allumée, il peut repartir seul)"]
    assert suivre(sel, 10.1, 12.0) == []
    sel.sur_animation_state("", 12.1)
    sur_sa_route(sel, 20.0)
    sel.sur_animation_state(nom, 25.0)
    assert roues(sel) == [("chat_move", HALTE)]


@pytest.mark.parametrize("stop", STOPS_DE_DAVID[:2], ids=["console", "voix"])
def test_pose_sur_sa_route_le_stop_de_david_tient_jusqu_a_son_go(stop):
    """Posé par Didier, puis par David : route quittée comprise, ni bug, ni go, ni halte, cinq minutes durant."""
    sel = repos()
    pose_sur_sa_route(sel, 0.5)
    sel._armer_reprise(0.5, "lubie", genre="didier_lubie")
    stop(sel, 1.0)
    sel.sur_seance(DAVID_ARRETE, 1.1)
    assert sel.reprise is None and roues(sel) == [("chat_move", {"cmd": "stop", "origine": "david"})]
    for route, t in (("on", 10.0), ("off", 320.0)):
        sel.sur_route_state(route, t)
        sel.sur_animation_state("coupure", t)
        sorties = sel.vider_sorties()
        assert [s for s in sorties if s[0] in ("chat_move", "animation")] == [("animation", False)]
        assert coupures(sorties) == ["BUG JOUÉ coupé : David l'a arrêté : son go d'abord"]
        sel.sur_animation_state("", t + 0.1)
        assert not [m for _, m in suivre(sel, t + 0.2, t + 300.0) if isinstance(m, dict) or m in BUGS]
        assert sel.verrou is not None and sel.bugs.arrete_par_david
