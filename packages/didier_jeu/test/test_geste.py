"""Geste composé côté sélecteur (lot L2b, spec I3 R2 ter) : un test par ligne du tableau des refus et par cause de
coupure, l'ordre publié, la réponse dans corps/etat, et la surveillance d'un geste venu d'ailleurs. Codes, instants et
séquences attendus écrits EN DUR.

Mutations contrôlées (30/12), chacune vue rouge : STOP IMPRO ignoré à la proposition, puis pendant le geste ; corps sûr,
ordre de David (suspendu compris), calme, parole, route, occupation, regard demandé, immobilité ou 8 s oubliés ;
`geste-libre` retiré de `surveilles`, puis du mode dégradé ; coupure sans `false` ; recoupe en vol oubliée ; avance
ignorée ; reprise qui n'attend pas ; geste compté parmi les bugs ; refus écrasant un jeu en cours. Relecture adverse
(30/12) : marque « en vol » jamais périmée, ou périmée mais surveillance désarmée ; STOP IMPRO sans effet sur un geste
d'ailleurs, ou seulement impro allumée, ou coupant aussi un bug de David, ou deux `false` ; nom gardé après sans_suite."""
import json
import shutil
import time
import types

import pytest

from conftest import MONO, SEQUENCES, fabriquer
from didier_jeu import repertoire
from didier_jeu.relais import RelaisSeul
from didier_jeu.selecteur import Candidat, Engagement
from test_bug import ARME, AVANCER, EN_ROUTE, VERROU, curseur, lancer_node, repos
from theatre_contrats import donnees, geste_libre
from theatre_contrats.objets import Objet, Tableau

TETE = {"desc": "il cherche quelqu'un", "temps": [{"a": 0, "tete": 100}, {"a": 1.5, "tete": -100}]}
PIVOT = {"desc": "il se retourne", "temps": [{"a": 1, "tourne": 45}]}
# TETE composée : dernier temps à 1,5 s, vu 1,5 s, puis 200 ms de repos.
SEQ_TETE = {"name": "geste-libre", "types": ["geste-libre"], "duration": 3200, "desc": "il cherche quelqu'un",
            "neck": [[0.0, 0.66], [1500 / 3200, 0.33], [3000 / 3200, "stop"]]}
GO_DIDIER = {"cmd": "go", "origine": "didier"}


def pret(**kw):
    """À l'arrêt, impro allumée, en séance, immobile à 10,0 s."""
    sel = repos(**kw)
    sel.gestes.references = lambda: repertoire.references(SEQUENCES)
    sel.bugs.mesurer(0.0, 0.0, 10.0)
    sel._now = 10.0
    sel.vider_sorties()
    return sel


def proposer(sel, geste=TETE, t=10.0, n=7, **champs):
    sel.sur_proposition(json.dumps(dict({"n": n, "quoi": "jouer", "geste": geste, "cible": None, "pourquoi": "il s'ennuie"},
                                        **champs)), t)
    return sel.vider_sorties()


def ordres(sorties):
    """Ce qui part vers le corps, dans l'ordre."""
    return [s for s in sorties if s[0] in ("animation", "chat_move", "look", "audio")]


def codes(sorties, type_="refus"):
    return [(s[2]["n"], s[2]["code"]) for s in sorties if s[0] == "journal" and s[1] == type_ and "code" in s[2]]


def jeu(sel, t):
    v = sel.etat_corps(t).en_dict().get("jeu")
    return v and (v["genre"], v["desc"], v["etat"], v.get("n"), v.get("raison"))


def lance(geste=TETE, vu=True, **kw):
    """Accepté à 10,0 s, vu en scène à 10,1 s."""
    sel = pret(**kw)
    assert [s[0] for s in ordres(proposer(sel, geste))] == ["animation"]
    if vu:
        sel.sur_animation_state("geste-libre", 10.1)
        sel.vider_sorties()
    return sel


def ticks(sel, t0, t1, vitesse=(0.0, 0.0)):
    out = []
    for i in range(int(round((t1 - t0) / 0.1)) + 1):
        t = round(t0 + i * 0.1, 6)
        if vitesse is not None:
            sel.bugs.mesurer(*vitesse[:2], t, *vitesse[2:])
        sel.tick(t)
        out += [(t,) + s for s in sel.vider_sorties()]
    return out


# ================================================================ accepté
def test_accepte_il_part_dans_le_meme_passage_et_la_reponse_suit_la_scene():
    sel = pret()
    sorties = proposer(sel)
    assert sorties[0] == ("animation", {"geste_libre": SEQ_TETE})       # d'abord, et sans tick
    assert ordres(sorties) == sorties[:1]
    assert [(s[1], s[2]["n"], s[2]["pourquoi"], s[2]["motif"]) for s in sorties if s[0] == "journal"] == [
        ("geste_joue", 7, "GESTE INVENTÉ : il cherche quelqu'un", "il s'ennuie")]
    assert sel.intention(10.0)["action"] == "geste"
    assert jeu(sel, 10.0) is None                                      # publié n'est pas vu
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.1) == ("geste", "il cherche quelqu'un", "en_cours", 7, None)
    assert sel.etat_corps(10.1).phrase == "Tu es arrêté. Seul un go de David te relance. Tu es en train de jouer : il cherche quelqu'un."
    assert ordres(ticks(sel, 10.2, 13.2)) == []
    sel.sur_animation_state("", 13.3)
    assert jeu(sel, 13.3) == ("geste", "il cherche quelqu'un", "fini", 7, None)
    assert sel.etat_corps(13.3).phrase == "Tu es arrêté. Seul un go de David te relance. Tu viens de jouer : il cherche quelqu'un."
    assert sel.en_cours is None
    assert jeu(sel, 33.2)[2] == "fini" and jeu(sel, 33.3) is None


def test_un_pivot_part_immobile_et_il_a_le_droit_de_tourner():
    sel = pret()
    sequence = proposer(sel, PIVOT)[0][1]["geste_libre"]
    assert sequence["wheels"][0][1] == [-0.29, 0.29]
    sel.sur_animation_state("geste-libre", 10.1)
    assert ordres(ticks(sel, 10.2, 11.5, vitesse=(0.1, 0.7, 0.0))) == []


def test_ce_qui_ne_le_refuse_pas():
    """Bouche muette ou à l'écoute ; sans pivot, la vitesse mesurée ne compte pas ; après un bug, aucun délai."""
    sel = pret()
    sel.sur_chat_state("listening", 9.0)
    sel.bugs.mesurer(0.5, 0.5, 10.0)
    sel.bugs._joues = [(9.0, "tic")]
    assert ordres(proposer(sel))[0][0] == "animation"
    assert sel.bugs._joues == [(9.0, "tic")]                # et il ne compte pas parmi les bugs
    sel.sur_animation_state("geste-libre", 10.1)
    assert sel.bugs._joues == [(9.0, "tic")]


# ================================================================ refusé : le tableau, ligne par ligne
def banc(sel, t):
    sel.sur_tableau(Tableau((Objet(id="carte/banc", nom="banc", distance_m=3.0, azimut_deg=0.0, cote="devant"),)), t)


def suspendu(sel, t):
    """« Va voir le banc », puis un stop de Didier : l'ordre de David attend la reprise."""
    banc(sel, t)
    sel.sur_chat_move_bouche({"cmd": "aller_voir", "objet": "banc", "origine": "david"}, t)
    sel.relayer_stop("didier", "regisseur", t)
    assert sel.reprise["ordre"] is not None and sel.en_cours is None


def regard(sel, t):
    sel.sur_chat_move_bouche({"cmd": "pause", "cote": "gauche", "origine": "david"}, t)
    assert sel.en_cours is None


def arret_didier(sel, t):
    """Posé sur sa route par Didier lui-même : elle tient ses roues."""
    sel.sur_seance(dict(EN_ROUTE, arret_vocal=True), t)
    sel.sur_route_state("on", t)


REFUS = {
    "impro": (1, lambda s, t: s.sur_impro("off", t), "impro_coupee"),
    "corps_jamais_recu": (1, lambda s, t: setattr(s, "corps_sur", None), "corps"),
    "stop_console": (1, lambda s, t: s.sur_console({"cmd": "stop"}, t), "corps"),
    "stop_voix": (1, lambda s, t: s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, t), "corps"),
    "route_off": (1, lambda s, t: s.sur_route_cause("cmd", t), "corps"),
    "stop_du_regisseur": (1, lambda s, t: s.sur_seance(dict(EN_ROUTE, arret_david=True), t), "corps"),
    "curseur_a_0": (1, lambda s, t: curseur(s, t, valeur=0.0), "corps"),
    "hors_seance": (1, lambda s, t: s.sur_seance({"seance": "attente"}, t), "corps"),
    "seance_illisible": (1, lambda s, t: s.sur_seance("?", t), "corps"),
    "ordre_engage": (1, lambda s, t: s.sur_chat_move_bouche(AVANCER, t), "ordre_david"),
    "ordre_en_attente": (0.1, lambda s, t: (banc(s, t), s.sur_console({"cmd": "va_la", "cible": "banc"}, t)), "ordre_david"),
    "joue_avec": (1, lambda s, t: s.sur_console({"cmd": "joue_avec", "cible": "p1"}, t), "ordre_david"),
    "ordre_suspendu": (1, suspendu, "ordre_david"),
    "calme": (9.9, lambda s, t: (s.sur_console({"cmd": "stop"}, t), s.sur_console({"cmd": "go"}, t)), "calme"),
    "parle": (1, lambda s, t: s.sur_chat_state("speaking", t), "parole"),
    "reflechit": (1, lambda s, t: s.sur_chat_state("thinking", t), "parole"),
    "on_lui_parle": (3.9, lambda s, t: s.sur_parole("dis donc", t), "parole"),
    "manoeuvre": (1, lambda s, t: s.sur_route_state("goto", t), "en_route"),
    "route_jamais_recue": (1, lambda s, t: setattr(s, "route_state", None), "en_route"),
    "sequence": (1, lambda s, t: s.sur_animation_state("moon-walk", t), "occupe"),
    "bug_de_la_page": (1, lambda s, t: s.sur_animation_state("tic", t), "occupe"),
    "regard_demande": (2.9, regard, "occupe"),
}


@pytest.mark.parametrize("cas", REFUS)
def test_refuse_rien_ne_part_et_la_raison_revient(cas):
    avant, pose, code = REFUS[cas]
    sel = pret()
    pose(sel, round(10.0 - avant, 6))
    sel.vider_sorties()
    engage = sel.en_cours
    sorties = proposer(sel)
    assert ordres(sorties) == [] and codes(sorties) == [(7, code)]
    assert sel.en_cours is engage and sel.gestes._sien is None
    if cas != "bug_de_la_page":
        assert jeu(sel, 10.0) == ("geste", "il cherche quelqu'un", "refuse", 7, code)
        assert "jouer" not in sel.etat_corps(10.0).phrase


@pytest.mark.parametrize("pose,avant", [(REFUS["calme"][1], 10.0), (REFUS["on_lui_parle"][1], 4.0), (regard, 3.0)])
def test_au_bout_du_delai_il_part(pose, avant):
    sel = pret()
    pose(sel, 10.0 - avant)
    sel.vider_sorties()
    assert ordres(proposer(sel))[0][0] == "animation"


def test_corps_sur_verrouille_l_impro_s_eteint_et_lui_seul_suffirait():
    sel = pret()
    sel.sur_corps_sur(VERROU, 9.0)
    sel.vider_sorties()
    assert codes(proposer(sel)) == [(7, "impro_coupee")]
    sel.impro.allumee = True
    assert codes(proposer(sel)) == [(7, "corps")]
    sel.sur_corps_sur(ARME, 9.5)                             # la levée ouvre aussi un calme
    sel.impro.allumee = True
    assert codes(proposer(sel)) == [(7, "calme")]


def test_superviseur_exige_et_absent():
    sel = pret(surcharges={"superviseur.mode": "exigeant"})
    assert codes(proposer(sel)) == [(7, "corps")]


def test_une_action_a_lui_l_occupe():
    sel = pret()
    ticks(sel, 10.0, 14.0)
    assert sel.en_cours.candidat.action == "bug" and not sel.en_cours.lance         # annoncé
    assert codes(proposer(sel, t=14.0)) == [(7, "occupe")]


def ennui(origine="didier", action="spontanee", vue=True, en_scene="spont-a"):
    """Une expression à lui, partie à 9,0 s, que son corps joue à 10,0 s (sauf mention contraire)."""
    sel = pret()
    sel.en_cours = Engagement(Candidat(action, None, None, "ennui", {"sequence": "spont-a"}), 9.0, 15.0, origine, lance=True)
    sel._sa_sequence = "spont-a"
    if vue:
        sel.sur_animation_state(en_scene, 9.1)
    sel.vider_sorties()
    return sel


def test_son_mouvement_d_ennui_cede_la_place():
    """Essai sim du 30/12 : une expression de 5 s toutes les 9 s refusait un geste sur deux."""
    sel = ennui()
    assert ordres(proposer(sel)) == [("animation", {"geste_libre": SEQ_TETE})]     # animations_node la remplace seul
    assert sel.en_cours.candidat.action == "geste"
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.2) == ("geste", "il cherche quelqu'un", "en_cours", 7, None)
    sel.sur_animation_state("", 13.3)
    assert jeu(sel, 13.3) == ("geste", "il cherche quelqu'un", "fini", 7, None)


def test_l_ennui_qui_finit_pendant_le_depart_ne_finit_pas_le_geste():
    sel = ennui()
    proposer(sel)
    sel.sur_animation_state("", 10.05)
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.2)[2:4] == ("en_cours", 7)


def test_un_stop_juste_apres_le_remplacement_coupe_tout():
    sel = ennui()
    proposer(sel)
    sel.sur_console({"cmd": "stop"}, 10.02)
    sel.tick(10.1)
    assert ("animation", False) in ordres(sel.vider_sorties())
    sel.sur_animation_state("geste-libre", 10.12)            # croisé : paru après l'ordre de coupure, recoupé
    assert ("animation", False) in ordres(sel.vider_sorties())


@pytest.mark.parametrize("cas", [{"origine": "david"}, {"action": "accueil"}, {"vue": False}, {"en_scene": "moon-walk"}],
                         ids=["ordre", "accueil", "pas_encore_vue", "spectacle"])
def test_le_reste_ne_cede_pas(cas):
    sel = ennui(**cas)
    sorties = proposer(sel)
    assert ordres(sorties) == [] and codes(sorties) == [(7, "ordre_david" if "origine" in cas else "occupe")]


@pytest.mark.parametrize("mesure", [(0.031, 0.0), (0.0, 0.051), (float("nan"), 0.0), None],
                         ids=["avance", "pivote", "illisible", "perimee"])
def test_un_pivot_sans_immobilite_mesuree_est_refuse(mesure):
    sel = pret()
    if mesure is None:
        assert codes(proposer(sel, PIVOT, t=11.1)) == [(7, "mouvement")]       # dernière mesure à 10,0 s
    else:
        sel.bugs.mesurer(*mesure, 10.0)
        sorties = proposer(sel, PIVOT)
        assert ordres(sorties) == [] and codes(sorties) == [(7, "mouvement")]


def test_vitesse_jamais_mesuree_un_pivot_est_refuse():
    sel = pret()
    sel.bugs._vitesse = None
    assert codes(proposer(sel, PIVOT)) == [(7, "mouvement")]


def test_huit_secondes_depuis_la_fin_du_precedent():
    sel = lance()
    sel.sur_animation_state("", 13.3)
    sel.vider_sorties()
    assert codes(proposer(sel, t=21.2, n=8)) == [(8, "trop_tot")]
    assert ordres(proposer(sel, t=21.3, n=9))[0][0] == "animation"


def test_huit_secondes_aussi_apres_une_coupure():
    sel = lance()
    sel.sur_parole("dis donc", 11.0)
    sel.tick(11.0)
    sel.sur_animation_state("", 11.1)
    sel.vider_sorties()
    assert codes(proposer(sel, t=18.9, n=8)) == [(8, "trop_tot")]


@pytest.mark.parametrize("champs", [
    {"n": None}, {"n": "7"}, {"n": 7.0}, {"n": True}, {"geste": None}, {"geste": {}}, {"geste": "saute"},
    {"geste": {"desc": "x", "temps": []}}, {"geste": {"temps": [{"a": 0, "nez": 3}]}},
    {"geste": {"temps": [{"a": 0, "son": "absent.wav"}]}},
])
def test_sans_numero_ou_illisible_inconnu(champs):
    sel = pret()
    sorties = proposer(sel, **champs)
    n = 7 if "n" not in champs else None
    assert ordres(sorties) == [] and codes(sorties) == [(n, "inconnu")]


def test_l_ordre_des_refus_est_celui_du_tableau():
    """Tout s'oppose à la fois ; chaque cause levée laisse voir la suivante."""
    sel = pret()
    sel.bugs.mesurer(0.5, 0.0, 10.0)
    sel.gestes._fin = 9.0
    sel.sur_animation_state("moon-walk", 9.0)
    sel.sur_route_state("goto", 9.0)
    sel.sur_parole("hé", 9.0)
    sel.bugs._t_stop = 9.0
    sel.joue_avec = {"cible": "p1", "fin": 99.0}
    sel.en_seance = False
    sel.impro.allumee = False
    lever = [
        ("impro_coupee", lambda: setattr(sel.impro, "allumee", True)), ("corps", lambda: setattr(sel, "en_seance", True)),
        ("ordre_david", lambda: setattr(sel, "joue_avec", None)), ("calme", lambda: setattr(sel.bugs, "_t_stop", None)),
        ("parole", lambda: setattr(sel.bugs, "_t_parole", None)), ("en_route", lambda: sel.sur_route_state("off", 9.5)),
        ("occupe", lambda: sel.sur_animation_state("", 9.5)), ("mouvement", lambda: sel.bugs.mesurer(0.0, 0.0, 10.0)),
        ("trop_tot", lambda: setattr(sel.gestes, "_fin", None))]
    for code, suite in lever:
        assert codes(proposer(sel, PIVOT)) == [(7, code)]
        suite()
        sel.vider_sorties()
    assert ordres(proposer(sel, PIVOT))[0][0] == "animation"


def test_references_illisibles_tout_est_refuse():
    sel = pret()
    sel.gestes.references = lambda: None
    assert codes(proposer(sel)) == [(7, "inconnu")]
    assert codes(proposer(fabriquer())) == [(7, "inconnu")]         # jamais posées


def test_message_trop_long_ou_hostile_ignore():
    """16 Ko : au-delà, rien n'est décodé. Un demi-caractère ferait lever l'envoi du journal et tomber le node."""
    sel = pret()
    for raw in ('{"n": 1, "quoi": "jouer", "geste": {}, "x": "' + "é" * 8200 + '"}',
                '{"n": 1, "quoi": "jouer", "geste": {"desc": "\\ud800", "temps": [{"a": 0, "tete": 9}]}}', "[" * 9000):
        sel.sur_proposition(raw, 10.0)
        sorties = sel.vider_sorties()
        assert [s[:2] for s in sorties] == [("journal", "refus")] and len(sorties[0][2]["pourquoi"]) < 200


def test_sans_description_il_se_dit_quand_meme():
    sel = pret()
    proposer(sel, {"desc": " \n ", "temps": TETE["temps"]})
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.1)[1] == "un geste inventé"


# ================================================================ coupé en plein jeu
COUPES = {
    "stop_console": (lambda s, t: s.sur_console({"cmd": "stop"}, t), "corps"),
    "stop_voix": (lambda s, t: s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, t), "corps"),
    "stop_de_didier": (lambda s, t: s.relayer_stop("didier", "regisseur", t), "ordre"),
    "stop_du_regisseur": (lambda s, t: s.sur_seance(dict(EN_ROUTE, arret_david=True), t), "corps"),
    "route_off": (lambda s, t: s.sur_route_off(t), "ordre"),
    "ordre_refuse": (lambda s, t: s.sur_chat_move_bouche({"cmd": "aller_voir", "objet": "lune", "origine": "david"}, t), "ordre"),
    "ordre_console_refuse": (lambda s, t: s.sur_console({"cmd": "va_la", "cible": "lune"}, t), "ordre"),
    "ordre_accepte": (lambda s, t: s.sur_chat_move_bouche(AVANCER, t), "ordre"),
    "regarde": (regard, "ordre"),
    "corps_sur": (lambda s, t: s.sur_corps_sur(VERROU, t), "impro_coupee"),
    "corps_sur_perdu": (lambda s, t: setattr(s, "corps_sur", None), "corps"),
    "arret_urgence": (lambda s, t: s.sur_e_stop(True, t), "impro_coupee"),
    "curseur": (lambda s, t: curseur(s, t, valeur=0.4), "ordre"),
    "curseur_a_0": (lambda s, t: curseur(s, t, valeur=0.0), "corps"),
    "parole": (lambda s, t: s.sur_parole("dis donc", t), "parole"),
    "fin_de_seance": (lambda s, t: s.sur_seance({"seance": "terminee"}, t), "corps"),
    "stop_impro": (lambda s, t: s.sur_impro("off", t), "impro_coupee"),
}


@pytest.mark.parametrize("cas", COUPES)
def test_ce_qui_coupe_un_bug_coupe_le_geste_une_seule_fois(cas):
    cause, code = COUPES[cas]
    sel = lance()
    cause(sel, 11.0)
    sel.tick(11.1)
    sorties = sel.vider_sorties()
    assert [s for s in sorties if s[0] == "animation"] == [("animation", False)]
    assert codes(sorties, "annulation") == [(7, code)]
    assert jeu(sel, 11.1) == ("geste", "il cherche quelqu'un", "coupe", 7, code)
    sel.sur_animation_state("", 11.2)
    assert ("animation", False) not in [s[1:3] for s in ticks(sel, 11.3, 12.0)]
    assert jeu(sel, 12.0) == ("geste", "il cherche quelqu'un", "coupe", 7, code)


@pytest.mark.parametrize("pose", [
    lambda s, t: s.sur_route_state("on", t), lambda s, t: s.sur_route_state("goto", t), arret_didier,
], ids=["la_route_part", "manoeuvre", "la_route_le_retient"])
def test_la_route_coupe_un_geste_qui_pivote_et_lui_seul(pose):
    sel = lance(PIVOT)
    pose(sel, 11.0)
    sel.tick(11.0)
    sorties = sel.vider_sorties()
    assert ordres(sorties) == [("animation", False)] and codes(sorties, "annulation") == [(7, "en_route")]
    sel = lance()
    pose(sel, 11.0)
    assert ordres([s[1:] for s in ticks(sel, 11.0, 13.2)]) == []
    sel.sur_animation_state("", 13.3)
    assert jeu(sel, 13.3) == ("geste", "il cherche quelqu'un", "fini", 7, None)


def test_un_stop_part_avant_la_coupure_et_stop_impro_coupe_sans_attendre_le_tick():
    sel = lance()
    sel.sur_console({"cmd": "stop"}, 11.0)
    sel.tick(11.1)
    assert ordres(sel.vider_sorties()) == [("chat_move", {"cmd": "stop", "origine": "david"}), ("animation", False)]
    sel = lance()
    sel.sur_impro("off", 11.0)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


def test_superviseur_exige_disparu():
    sel = pret(surcharges={"superviseur.mode": "exigeant"})
    sel.sur_console({"presence": True}, 9.8)
    proposer(sel)
    sel.sur_animation_state("geste-libre", 10.1)
    out = ticks(sel, 10.2, 11.0)
    assert [(s[0], s[2]) for s in out if s[1] == "animation"] == [(10.9, False)] and jeu(sel, 11.0)[4] == "corps"


@pytest.mark.parametrize("geste,vitesse,coupe", [
    (PIVOT, (0.09, 0.7, 0.09), 11.0), (PIVOT, (0.09, 0.7, -0.0), None), (PIVOT, None, 11.2), (TETE, (0.5, 0.0, 0.5), None),
], ids=["il_avance", "il_pivote", "plus_de_mesure", "sans_pivot"])
def test_avance_mesuree_pendant_un_pivot(geste, vitesse, coupe):
    sel = lance(geste)
    ticks(sel, 10.2, 10.2)
    out = ticks(sel, 11.0, 12.5, vitesse)
    assert [(s[0], s[2]) for s in out if s[1] == "animation"] == ([] if coupe is None else [(coupe if vitesse else 11.3, False)])
    if coupe:
        assert jeu(sel, 12.5)[4] == "mouvement"


def test_relance_sous_le_meme_nom_par_la_page_il_est_tenu_pour_un_pivot():
    sel = lance(TETE)
    sel.sur_animation_state("geste-libre", 11.0)
    out = ticks(sel, 11.1, 11.2, (0.5, 0.0, 0.5))
    assert [(s[0], s[2]) for s in out if s[1] == "animation"] == [(11.1, False)]


def test_sa_propre_voix_ne_le_coupe_pas():
    sel = lance()
    sel.sur_chat_state("speaking", 11.0)
    assert ordres(ticks(sel, 11.0, 12.0)) == []


# ================================================================ en roulant, sur sa route (lot L4a)
# Mutations contrôlées (30/12), chacune vue rouge : route ou manœuvre qui refuse ou coupe un geste sans pivot, qui ne coupe
# plus un pivot ; `retenu` refusé, ou qui masquerait l'arrêt de David ; pivot gardé, ou retiré sans le dire ; `inconnu` au
# lieu de `en_route` ; manœuvre et halte admises ; relancé par la page tenu pour sans pivot.
TETE_ET_PIVOT = {"desc": "il fait un tour en saluant",
                 "temps": [{"a": 0, "tete": 100, "tourne": 180}, {"a": 1.5, "tete": -100}]}


def roule(geste=None, retenu=False, **kw):
    """Sur sa route depuis 9,0 s, à 0,5 m/s ; `retenu` : arrêté par Didier. `geste` : proposé à 10,0 s, vu à 10,1 s."""
    sel = pret(**kw)
    sel.sur_seance(EN_ROUTE, 9.0)
    sel.sur_route_state("on", 9.0)
    if retenu:
        sel.relayer_stop("didier", "regisseur", 9.0)
        sel.sur_seance(dict(EN_ROUTE, arret_vocal=True), 9.1)
    sel.bugs.mesurer(0.0 if retenu else 0.5, 0.0, 10.0)
    sel.vider_sorties()
    if geste is not None:
        assert [s[0] for s in ordres(proposer(sel, geste))] == ["animation"]
        sel.sur_animation_state("geste-libre", 10.1)
        sel.vider_sorties()
    return sel


@pytest.mark.parametrize("retenu", [False, True], ids=["il_roule", "arrete_par_didier"])
def test_en_route_il_joue_sans_un_mot_au_regisseur(retenu):
    sel = roule(retenu=retenu)
    assert ordres(proposer(sel)) == [("animation", {"geste_libre": SEQ_TETE})]
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.1) == ("geste", "il cherche quelqu'un", "en_cours", 7, None)
    vitesse = (0.0, 0.0) if retenu else (0.5, 0.2, 0.5)
    assert [s for s in ticks(sel, 10.2, 13.2, vitesse) if s[1] in ("animation", "chat_move", "look")] == []
    sel.sur_animation_state("", 13.3)
    assert ordres(sel.vider_sorties()) == [] and jeu(sel, 13.3) == ("geste", "il cherche quelqu'un", "fini", 7, None)


@pytest.mark.parametrize("retenu", [False, True], ids=["il_roule", "arrete_par_didier"])
def test_en_route_le_pivot_est_retire_et_la_description_tue(retenu):
    sel = roule(retenu=retenu)
    sorties = proposer(sel, TETE_ET_PIVOT)
    assert ordres(sorties) == [("animation", {"geste_libre": dict(SEQ_TETE, desc="il fait un tour en saluant")})]
    journal = [s[2] for s in sorties if s[:2] == ("journal", "geste_joue")]
    assert [(j["pourquoi"], j["corrections"]) for j in journal] == [("GESTE INVENTÉ : un geste inventé", (
        "description tue, le geste est amputé : il fait un tour en saluant", "sur sa route : « tourne » retiré"))]
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.1)[1:3] == ("un geste inventé", "en_cours")
    sel.sur_animation_state("", 13.3)
    assert jeu(sel, 13.3)[2:] == ("fini", 7, None)           # rien demandé aux roues : pas « empeche »


@pytest.mark.parametrize("retenu", [False, True], ids=["il_roule", "arrete_par_didier"])
@pytest.mark.parametrize("geste,code", [
    (PIVOT, "en_route"), ({"temps": [{"a": 0, "tourne": 90, "son": "absent.wav"}]}, "en_route"),
    ({"temps": [{"a": 0, "son": "absent.wav"}]}, "inconnu"), ({"temps": ["?", {"a": 0}]}, "inconnu")])
def test_en_route_rien_d_autre_a_jouer(retenu, geste, code):
    sel = roule(retenu=retenu)
    sorties = proposer(sel, geste)
    assert ordres(sorties) == [] and codes(sorties) == [(7, code)]


def test_un_pivot_nul_retire_n_ampute_rien():
    sel = roule()
    proposer(sel, dict(TETE, temps=TETE["temps"] + [{"a": 1.6, "tourne": 0}]))
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.1)[1] == "il cherche quelqu'un"


@pytest.mark.parametrize("etat", ["goto", None])
@pytest.mark.parametrize("geste", [TETE, TETE_ET_PIVOT])
def test_en_manoeuvre_ou_route_inconnue_refuse(etat, geste):
    sel = roule()
    sel.route_state = etat
    sorties = proposer(sel, geste)
    assert ordres(sorties) == [] and codes(sorties) == [(7, "en_route")]


@pytest.mark.parametrize("etat", ["on", "goto"])
def test_pendant_la_halte_demandee_pour_un_bug_refuse(etat):
    sel = roule()
    sel.bugs.halte_demandee(9.5)
    sel.route_state = etat
    assert codes(proposer(sel)) == [(7, "en_route")]


@pytest.mark.parametrize("etat", ["off", "arrived"])
def test_route_quittee_le_pivot_reste(etat):
    sel = roule()
    sel.sur_route_state(etat, 9.5)
    sel.bugs.mesurer(0.0, 0.0, 10.0)
    assert "wheels" in ordres(proposer(sel, TETE_ET_PIVOT))[0][1]["geste_libre"]


def tenu(**etat):
    return dict(EN_ROUTE, arret_vocal=True, **etat)


# L'arrêt de David, la route toujours « on » : `retenu` est vrai comme sous un arrêt de Didier.
ARRETS_DE_DAVID = {
    "console": lambda s: (s.sur_console({"cmd": "stop"}, 1.0), s.sur_seance(tenu(arret_david=True), 1.1)),
    "voix": lambda s: (s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 1.0),
                       s.sur_seance(tenu(arret_david=True), 1.1)),
    "console_etat_du_regisseur_en_retard": lambda s: s.sur_console({"cmd": "stop"}, 1.0),
    "voix_l_auteur_pas_redit": lambda s: (s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 1.0),
                                          s.sur_seance(tenu(), 1.1)),
    "pose_au_regisseur": lambda s: s.sur_seance(tenu(arret_david=True), 1.0),
    "par_dessus_celui_de_didier": lambda s: (s.relayer_stop("didier", "regisseur", 0.5), s.sur_seance(tenu(), 0.6),
                                             s.sur_seance(tenu(arret_david=True), 1.0)),
    "stop_puis_route_rallumee": lambda s: (s.sur_console({"cmd": "stop"}, 1.0), s.sur_route_cause("cmd", 1.1),
                                           s.sur_route_state("off", 1.1), s.sur_route_state("on", 1.2),
                                           s.sur_seance(tenu(), 1.3)),
    "curseur_a_0": lambda s: curseur(s, 1.0, valeur=0.0),
    "route_off": lambda s: s.sur_route_cause("cmd", 1.0),
}


@pytest.mark.parametrize("cas", ARRETS_DE_DAVID)
@pytest.mark.parametrize("geste", [TETE, TETE_ET_PIVOT, PIVOT], ids=["tete", "tete_et_pivot", "pivot"])
def test_sous_un_arret_de_david_en_route_corps(cas, geste):
    sel = pret()
    sel.sur_route_state("on", 0.0)
    ARRETS_DE_DAVID[cas](sel)
    sel.bugs._t_stop = None                              # le calme de 10 s ne doit pas être ce qui refuse
    sel.vider_sorties()
    sorties = proposer(sel, geste, t=20.0)
    assert sel.route_state == "on" and ordres(sorties) == [] and codes(sorties) == [(7, "corps")]


@pytest.mark.parametrize("etat", [{"arret_vocal": True, "arret_david": True}, {"arret_vocal": True}, {"curseur_a_zero": True}],
                         ids=["stop_de_david", "auteur_inconnu", "curseur_a_0"])
def test_selecteur_relance_l_arret_du_regisseur_est_celui_de_david(etat):
    """Il a tout oublié : son premier état lu est celui d'un arrêt posé."""
    sel = fabriquer()
    sel.gestes.references = lambda: repertoire.references(SEQUENCES)
    sel.sur_seance(dict(EN_ROUTE, **etat), 0.0)
    sel.sur_corps_sur(ARME, 0.0)
    sel.sur_route_state("on", 0.0)
    sel.vider_sorties()
    assert codes(proposer(sel, t=20.0)) == [(7, "corps")]
    sel.sur_console({"cmd": "go"}, 20.1)
    sel.sur_seance(EN_ROUTE, 20.2)
    sel.bugs.curseur(0.5, 20.2)
    sel.vider_sorties()
    assert ordres(proposer(sel, t=20.3))[0][0] == "animation"


def test_en_route_le_reste_du_tableau_refuse_encore():
    for cas in ("impro", "corps_jamais_recu", "hors_seance", "joue_avec", "calme", "parle", "on_lui_parle", "sequence",
                "regard_demande"):
        avant, pose, code = REFUS[cas]
        sel = roule()
        pose(sel, round(10.0 - avant, 6))
        sel.sur_route_state("on", 10.0)
        sel.vider_sorties()
        sorties = proposer(sel)
        assert (cas, ordres(sorties), codes(sorties)) == (cas, [], [(7, code)])
    sel = roule()
    sel.gestes._fin = 2.1
    assert codes(proposer(sel)) == [(7, "trop_tot")]


@pytest.mark.parametrize("retenu", [False, True], ids=["il_roule", "arrete_par_didier"])
@pytest.mark.parametrize("cas", COUPES)
def test_en_route_tout_ce_qui_coupait_coupe_encore(cas, retenu):
    cause, code = COUPES[cas]
    sel = roule(TETE, retenu)
    cause(sel, 11.0)
    sel.tick(11.1)
    sorties = sel.vider_sorties()
    assert [s for s in sorties if s[0] == "animation"] == [("animation", False)]
    assert codes(sorties, "annulation") == [(7, code)]
    assert jeu(sel, 11.1)[2:] == ("coupe", 7, code)


@pytest.mark.parametrize("stop", [lambda s: s.sur_console({"cmd": "stop"}, 11.0),
                                  lambda s: s.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 11.0)])
def test_stop_de_david_en_plein_geste_il_s_arrete_et_le_geste_est_coupe(stop):
    sel = roule(TETE)
    stop(sel)
    sel.tick(11.05)
    sorties = [s for s in ordres(sel.vider_sorties()) if s[0] != "audio"]
    assert sorties == [("chat_move", {"cmd": "stop", "origine": "david"}), ("animation", False)]


def test_stop_impro_en_roulant_coupe_le_geste_pas_la_route():
    sel = roule(TETE)
    sel.sur_impro("off", 11.0)
    assert ordres(sel.vider_sorties()) == [("animation", False)]
    assert [s for s in ticks(sel, 11.1, 12.0, (0.5, 0.0, 0.5)) if s[1] == "chat_move"] == []


def test_la_route_part_s_arrete_et_manoeuvre_sous_un_geste_sans_pivot():
    sel = lance()
    for t, etat in ((10.5, "on"), (11.0, "goto"), (11.5, "arrived"), (12.0, "on"), (12.5, "off")):
        sel.sur_route_state(etat, t)
        assert [s for s in ticks(sel, t, t + 0.4, (0.5, 0.0, 0.5)) if s[1] in ("animation", "chat_move")] == []
    sel.sur_animation_state("", 13.3)
    assert jeu(sel, 13.3)[2:] == ("fini", 7, None)


@pytest.mark.parametrize("retenu", [False, True], ids=["il_roule", "arrete_par_didier"])
def test_en_route_relance_par_la_page_il_compte_comme_un_pivot(retenu):
    sel = roule(TETE, retenu)
    sel.sur_animation_state("geste-libre", 11.0)
    sel.tick(11.05)
    sorties = sel.vider_sorties()
    assert ordres(sorties) == [("animation", False)] and codes(sorties, "annulation") == [(7, "en_route")]


def test_en_route_un_objet_croise_ne_fait_pas_quitter_la_route_en_plein_geste():
    """Le geste part justement à l'objet croisé : une lubie (0,80, sous le seuil de rupture) l'attend."""
    sel = roule()
    sel.sur_poi_event({"event": "enter", "poi": "flaque"}, 9.9)
    assert [s[0] for s in ordres(proposer(sel))] == ["animation"]
    sel.sur_animation_state("geste-libre", 10.1)
    assert ordres([s[1:] for s in ticks(sel, 10.2, 13.2, (0.5, 0.0, 0.5))]) == []


def test_en_route_la_reprise_armee_attend_la_fin_du_geste():
    sel = roule(retenu=True)
    sel.reprise["delai"] = 2.0                           # due à 11,0 s
    proposer(sel)
    sel.sur_animation_state("geste-libre", 10.1)
    assert ordres([s[1:] for s in ticks(sel, 10.1, 13.2)]) == []
    sel.sur_animation_state("", 13.3)
    assert [(s[0], s[2]) for s in ticks(sel, 13.3, 13.5) if s[1] == "chat_move"] == [(13.3, GO_DIDIER)]


def test_en_route_le_mouvement_d_ennui_cede_la_place():
    sel = roule()
    sel.en_cours = Engagement(Candidat("spontanee", None, None, "ennui", {"sequence": "spont-a"}), 9.0, 15.0, "didier")
    sel._sa_sequence = "spont-a"
    sel.sur_animation_state("spont-a", 9.1)
    sel.vider_sorties()
    assert ordres(proposer(sel)) == [("animation", {"geste_libre": SEQ_TETE})]
    assert sel.en_cours.candidat.action == "geste"


# ================================================================ pas encore vu en scène
def test_stop_juste_apres_le_geste_le_faux_suit_et_il_est_recoupe_s_il_parait():
    sel = lance(PIVOT, vu=False)
    sel.sur_chat_move_bouche({"cmd": "stop", "origine": "david"}, 10.02)
    sel.tick(10.1)
    assert ordres(sel.vider_sorties()) == [("chat_move", {"cmd": "stop", "origine": "david"}), ("audio", "stop"),
                                           ("animation", False)]
    sel.sur_animation_state("geste-libre", 10.12)
    assert ordres(sel.vider_sorties()) == [("animation", False)]
    assert jeu(sel, 10.12) == ("geste", "il se retourne", "coupe", 7, "corps")
    sel.sur_animation_state("", 10.2)
    assert [s for s in ticks(sel, 10.3, 11.0) if s[1] == "animation"] == []


def test_une_autre_sequence_en_scene_n_est_pas_coupee_a_l_aveugle():
    sel = lance(vu=False)
    sel.sur_animation_state("parle", 10.01)
    sel.sur_console({"cmd": "stop"}, 10.02)
    sel.tick(10.1)
    assert [s for s in ordres(sel.vider_sorties()) if s[0] == "animation"] == []
    sel.sur_animation_state("geste-libre", 10.12)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


def test_refuse_par_animations_node_le_scenariste_le_sait_en_deux_secondes():
    sel = lance(vu=False)
    out = ticks(sel, 10.1, 12.5)
    assert [(s[0], s[2]) for s in out if s[1] == "animation"] == [(12.0, False)]
    assert jeu(sel, 12.5) == ("geste", "il cherche quelqu'un", "coupe", 7, "sans_suite")


def test_arrete_ou_remplace_ailleurs_il_n_est_pas_fini():
    for suite in ("", "moon-walk"):
        sel = lance()
        sel.sur_animation_state(suite, 11.0)
        assert sel.en_cours is None and codes(sel.vider_sorties(), "fin") == [(7, "interrompu")]
        assert jeu(sel, 11.0) == ("geste", "il cherche quelqu'un", "coupe", 7, "interrompu")


# ================================================================ ce qui l'entoure
def test_un_refus_ne_remplace_pas_un_jeu_en_cours():
    sel = lance()
    assert codes(proposer(sel, t=11.0, n=8)) == [(8, "occupe")]
    assert jeu(sel, 11.0) == ("geste", "il cherche quelqu'un", "en_cours", 7, None)
    sel.sur_animation_state("", 13.3)
    assert jeu(sel, 13.3)[2:4] == ("fini", 7)
    sel = pret()
    sel.sur_animation_state("tic", 9.0)
    proposer(sel)
    assert jeu(sel, 10.0)[0::2] == ("bug", "en_cours", None)


def test_un_refus_ne_remplace_ni_un_geste_qui_part_ni_sa_coupure():
    sel = lance(vu=False)
    assert codes(proposer(sel, t=10.05, n=8)) == [(8, "occupe")] and jeu(sel, 10.05) is None
    sel.sur_animation_state("geste-libre", 10.1)
    sel.sur_parole("hé", 11.0)
    sel.tick(11.0)                              # coupé ; animation_state le dit encore
    assert codes(proposer(sel, t=11.05, n=9)) == [(9, "parole")] and jeu(sel, 11.05)[2:] == ("coupe", 7, "parole")


def test_la_reprise_armee_attend_la_fin_du_geste():
    sel = pret()
    sel._armer_reprise(0.0, "essai", genre="didier_stop")            # tirée à 17,1 s
    sel.bugs.mesurer(0.0, 0.0, 16.0)
    assert ordres(proposer(sel, t=16.0))[0][0] == "animation"
    assert ordres([s[1:] for s in ticks(sel, 16.1, 17.5)]) == []      # même pas encore vu
    sel.sur_animation_state("geste-libre", 17.6)
    assert ordres([s[1:] for s in ticks(sel, 17.6, 19.3)]) == []
    sel.sur_animation_state("", 19.4)
    assert [(s[0], s[2]) for s in ticks(sel, 19.4, 20.0) if s[1] == "chat_move"] == [(19.4, GO_DIDIER)]


def test_s_arreter_et_les_autres_propositions_ne_changent_pas():
    sel = pret()
    sel.sur_proposition('{"quoi": "tic", "cible": null, "pourquoi": "x"}', 10.0)
    sorties = sel.vider_sorties()
    assert ordres(sorties) == [] and sorties[0][2]["code"] == "inconnu"
    assert jeu(sel, 10.0) is None
    sel.sur_route_state("on", 10.0)
    sel.sur_proposition('{"quoi": "s_arreter", "cible": null, "pourquoi": "x"}', 10.0)
    assert ordres(sel.vider_sorties()) == [("chat_move", {"cmd": "stop", "origine": "didier"})]


# ================================================================ venu d'ailleurs (page, sélecteur relancé)
def ailleurs(**kw):
    sel = pret(**kw)
    sel.bugs.surveilles &= {"geste-libre"}              # dossier des bugs jamais lu
    return sel


@pytest.mark.parametrize("pose", [
    lambda s, t: s.sur_console({"cmd": "stop"}, t), lambda s, t: curseur(s, t, valeur=0.0), arret_didier,
    lambda s, t: s.sur_seance(dict(EN_ROUTE, arret_david=True), t),
], ids=["stop", "curseur_a_0", "route_tenue", "stop_du_regisseur"])
def test_geste_de_la_page_sous_un_arret_coupe_des_qu_il_parait(pose):
    sel = ailleurs()
    pose(sel, 5.0)
    sel.vider_sorties()
    sel.sur_animation_state("geste-libre", 10.0)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


def test_geste_de_la_page_a_l_arret_il_joue_se_dit_et_un_stop_le_coupe():
    sel = ailleurs(allume=False)
    sel.sur_animation_state("geste-libre", 10.0)
    assert ordres(ticks(sel, 10.1, 11.0)) == [] and jeu(sel, 11.0) == ("geste", "un geste inventé", "en_cours", None, None)
    assert sel.bugs._joues == []
    sel.sur_console({"cmd": "stop"}, 11.1)
    sel.tick(11.2)
    assert ordres(sel.vider_sorties())[-1] == ("animation", False) and sel.bugs._joues == []


def test_geste_de_la_page_en_route_halte_puis_coupe_si_la_route_repart():
    sel = ailleurs()
    sel.sur_seance(EN_ROUTE, 9.0)
    sel.sur_route_state("on", 9.0)
    sel.vider_sorties()
    sel.sur_animation_state("geste-libre", 10.0)
    assert ordres(sel.vider_sorties()) == [("chat_move", {"cmd": "halte", "origine": "didier"})]
    sel.sur_route_state("arrived", 10.3)
    sel.sur_route_state("on", 11.0)
    sel.tick(11.1)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


def test_geste_de_la_page_il_avance_il_est_coupe():
    sel = ailleurs()
    sel.sur_animation_state("geste-libre", 10.0)
    assert [(s[0], s[2]) for s in ticks(sel, 10.1, 10.5, (0.5, 0.0, 0.5)) if s[1] == "animation"] == [(10.1, False)]


def jamais_paru():
    """Le sien, parti à 10,0 s, déclaré « sans_suite » à 12,0 s : sa marque « en vol » a plus de 2 s à 15 s."""
    sel = lance(vu=False)
    assert [(s[0], s[2]) for s in ticks(sel, 10.1, 14.9) if s[1] == "animation"] == [(12.0, False)]
    return sel


def test_apres_un_geste_jamais_paru_celui_de_la_page_en_route_demande_la_halte():
    sel = jamais_paru()
    sel.sur_seance(EN_ROUTE, 14.9)
    sel.sur_route_state("on", 14.9)
    sel.vider_sorties()
    sel.sur_animation_state("geste-libre", 15.0)
    assert ordres(sel.vider_sorties()) == [("chat_move", {"cmd": "halte", "origine": "didier"})]


def test_apres_un_geste_jamais_paru_celui_de_la_page_sous_un_stop_est_coupe():
    sel = jamais_paru()
    sel.sur_console({"cmd": "stop"}, 13.0)
    sel.vider_sorties()
    sel.sur_animation_state("geste-libre", 15.0)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


@pytest.mark.parametrize("pose", [lambda s, t: curseur(s, t, valeur=0.0), lambda s, t: s.sur_route_off(t)],
                         ids=["curseur_a_0", "route_off"])
def test_apres_un_geste_jamais_paru_celui_de_la_page_reste_surveille(pose):
    sel = jamais_paru()
    sel.sur_animation_state("geste-libre", 15.0)
    assert ordres(ticks(sel, 15.1, 16.0)) == []
    pose(sel, 16.1)
    sel.tick(16.2)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


def test_le_sien_annule_par_un_stop_et_vu_plus_de_deux_secondes_apres_est_coupe():
    sel = lance(vu=False)
    sel.sur_console({"cmd": "stop"}, 10.02)
    sel.tick(10.1)
    sel.vider_sorties()
    sel.sur_animation_state("geste-libre", 13.0)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


def test_apres_un_geste_jamais_paru_regarde_n_a_rien_a_couper():
    sel = jamais_paru()
    sel.sur_chat_move_bouche({"cmd": "pause", "cote": "gauche", "origine": "david"}, 15.0)
    assert [s[0] for s in ordres(sel.vider_sorties())] == ["look"]


# ================================================================ STOP IMPRO coupe tout geste, jamais un bug de David
def test_stop_impro_coupe_un_geste_venu_d_ailleurs_une_seule_fois():
    """jeu_node relancé pendant son geste : impro déjà éteinte, et le geste passe pour celui de la page."""
    for sel in (ailleurs(allume=False), ailleurs(), jamais_paru()):
        sel.sur_animation_state("geste-libre", 15.0)
        sel.vider_sorties()
        sel.sur_impro("off", 15.5)
        assert ordres(sel.vider_sorties()) == [("animation", False)]
        sel.sur_impro("off", 15.6)
        assert ordres(sel.vider_sorties()) == [] and ordres(ticks(sel, 15.7, 16.5)) == []


def test_stop_impro_un_seul_faux_quand_la_page_a_relance_par_dessus_le_sien():
    sel = lance()
    sel.sur_animation_state("geste-libre", 11.0)            # le sien encore engagé
    sel.sur_impro("off", 11.5)
    assert ordres(sel.vider_sorties()) == [("animation", False)]
    sel = lance()
    sel.sur_parole("dis donc", 11.0)
    sel.tick(11.0)                                          # le sien coupé, puis celui de la page sans repos entre eux
    sel.sur_animation_state("geste-libre", 11.1)
    sel.vider_sorties()
    sel.sur_impro("off", 11.5)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


@pytest.mark.parametrize("allume", [False, True], ids=["deja_eteinte", "allumee"])
def test_stop_impro_ne_coupe_pas_un_bug_lance_par_david(allume):
    sel = pret(allume=allume)
    sel.sur_animation_state("coupure", 10.0)
    sel.sur_impro("off", 10.5)
    assert ordres(sel.vider_sorties()) == [] and ordres(ticks(sel, 10.6, 11.5)) == []


@pytest.mark.parametrize("pose", [
    lambda r: r.sur_console({"cmd": "stop"}, 1.0), lambda r: r.sur_route_state("on", 1.0),
    lambda r: r.sur_seance({"curseur_a_zero": True}, 1.0), lambda r: r.sur_seance({"arret_david": True}, 1.0),
], ids=["stop", "en_route", "curseur_a_0", "stop_du_regisseur"])
def test_mode_degrade_le_geste_est_surveille_des_le_demarrage(pose):
    r = RelaisSeul("x")
    r.sur_animation_state("geste-libre", 0.5)
    r.vider_sorties()
    pose(r)
    assert ("animation", False) in r.vider_sorties()
    r.sur_animation_state("", 2.0)
    r.sur_animation_state("geste-libre", 3.0)
    assert r.vider_sorties()[0] == ("animation", False)


# ================================================================ le vrai node
def recevoir(noeud, topic, texte, *infos):
    noeud.abonnements[topic].rappel(types.SimpleNamespace(msg=texte), *infos)


def en_seance(noeud):
    """Page présente, impro allumée, à l'arrêt, immobile."""
    recevoir(noeud, "jeu/console", '{"presence": true}', {"received_timestamp": time.time_ns()})
    recevoir(noeud, "rehearsal/state", json.dumps(EN_ROUTE))
    recevoir(noeud, "route_state", "off")
    recevoir(noeud, "corps_sur/etat", json.dumps(ARME))
    recevoir(noeud, "jeu/impro", "on")
    noeud.sel.bugs.mesurer(0.0, 0.0, time.monotonic())
    noeud.sel.bugs._t_stop = None


PROPOSE = json.dumps({"n": 3, "quoi": "jouer", "geste": TETE, "cible": None, "pourquoi": "x"})


def test_du_topic_au_topic_puis_un_stop(monkeypatch, tmp_path):
    noeud = lancer_node(monkeypatch, tmp_path)
    en_seance(noeud)
    noeud.publies.clear()
    recevoir(noeud, "jeu/proposition", PROPOSE)
    recevoir(noeud, "jeu/console", '{"cmd": "stop"}', {"received_timestamp": time.time_ns()})
    noeud.minuteurs[0].rappel()
    envois = [(t, json.loads(m.msg)) for t, m in noeud.publies if t in ("animation", "jeu/chat_move")]
    assert envois == [("animation", {"geste_libre": SEQ_TETE}), ("jeu/chat_move", {"cmd": "stop", "origine": "david"}),
                      ("animation", False)]
    derniere = [m for t, m in noeud.publies if t == "corps/etat"][-1]
    assert json.loads(derniere.msg)["jeu"] == {"genre": "geste", "quoi": "geste-libre", "desc": "il cherche quelqu'un",
                                               "etat": "coupe", "n": 3, "raison": "corps"}


def test_donnees_illisibles_relues_a_chaque_geste(monkeypatch, tmp_path):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    en_seance(noeud)
    registre = tmp_path / "json" / "expressions.json"
    bon = registre.read_text()
    for texte, part in (("{", False), (bon, True)):
        registre.write_text(texte)
        noeud.publies.clear()
        recevoir(noeud, "jeu/proposition", PROPOSE)
        assert [t for t, _ in noeud.publies if t == "animation"] == (["animation"] if part else [])


@pytest.mark.parametrize("illisible", [False, True])
@pytest.mark.parametrize("degrade", [False, True])
def test_le_node_surveille_le_geste_dossier_des_bugs_lu_ou_pas(monkeypatch, tmp_path, degrade, illisible):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    if degrade:
        (tmp_path / "json" / "sequences" / "casse.json").write_text("{")

    def casse(_):
        raise OSError("disque")
    if illisible:
        monkeypatch.setattr(repertoire, "fichiers_bugs", casse)
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    assert (type(noeud.sel).__name__ == "RelaisSeul") is degrade
    recevoir(noeud, "jeu/console", '{"cmd": "stop"}', {"received_timestamp": time.time_ns()})
    noeud.publies.clear()
    recevoir(noeud, "animation_state", '"geste-libre"')
    assert [m.msg for t, m in noeud.publies if t == "animation"] == ["false"]


# ---------------------------------------------------------------- pivot empêché (T253, lot L3)
def pivote(rads, t0=11.0, t1=12.0, geste=PIVOT, t_fin=13.0):
    """45 degrés demandés ; mesuré `rads` de t0 à t1, immobile sinon. -> (état, raison) dans corps/etat.jeu."""
    sel = lance(geste)
    for debut, fin, v in ((10.2, t0 - 0.1, 0.0), (t0, t1, rads), (t1 + 0.1, t_fin - 0.1, 0.0)):
        assert [s for s in ticks(sel, debut, fin, (0.0, v, 0.0)) if s[1] in ("animation", "chat_move")] == []
    sel.sur_animation_state("", t_fin)
    return jeu(sel, t_fin)[2:5:2], [s for s in sel.vider_sorties() if s[0] in ("animation", "chat_move")]


@pytest.mark.parametrize("rads,attendu", [
    (0.0, ("coupe", "empeche")),
    (0.35, ("coupe", "empeche")),           # 11 mesures à 0,1 s : 22,06 degrés, sous 22,5
    (0.36, ("fini", None)),                 # 22,69 degrés
    (-0.36, ("fini", None)),                # à droite aussi : c'est la quantité qui compte
    (0.8, ("fini", None))])
def test_pivot_tourne_de_moins_de_la_moitie_est_dit_empeche(rads, attendu):
    assert pivote(rads) == (attendu, [])                # un compte rendu : rien n'est coupé


def test_sans_pivot_demande_il_est_fini_sans_tourner():
    assert pivote(0.0, geste=TETE, t_fin=13.3) == (("fini", None), [])


def test_la_rotation_d_avant_le_geste_ne_compte_pas():
    sel = pret()
    ticks(sel, 10.1, 10.9, (0.0, 3.0, 0.0))             # 155 degrés
    sel.bugs.mesurer(0.0, 0.0, 11.0)
    proposer(sel, PIVOT, 11.0)
    sel.sur_animation_state("geste-libre", 11.1)
    ticks(sel, 11.2, 13.9)
    sel.sur_animation_state("", 14.0)
    assert jeu(sel, 14.0)[2:5:2] == ("coupe", "empeche")


def test_rotation_mesuree_trou_et_valeur_illisible_non_comptes():
    bugs = pret().bugs                                  # dernière mesure à 10,0 s ; périmée au bout de 1 s
    bugs.mesurer(0.0, 1.0, 10.5)
    assert round(bugs.tourne_deg, 1) == 28.6
    bugs.mesurer(0.0, 1.0, 11.6)
    bugs.mesurer(0.0, float("nan"), 11.7)
    assert round(bugs.tourne_deg, 1) == 28.6


# ---------------------------------------------------------------- relecture adverse de L3 (30/12)
# Mutations contrôlées, chacune vue rouge : `ampute` ignoré ; « encore en scène » ou « remplacé » oublié à la fin.
def test_ampute_il_joue_mais_ne_raconte_pas_ce_qui_a_ete_retire():
    sel = pret()
    sorties = proposer(sel, {"desc": "il fait un tour complet", "temps": [{"a": 0, "tete": 50}, {"a": 1, "tourne": "360"}]})
    assert ordres(sorties)[0][0] == "animation" and "wheels" not in ordres(sorties)[0][1]["geste_libre"]
    journal = [s[2] for s in sorties if s[:2] == ("journal", "geste_joue")]
    assert [(j["pourquoi"], j["corrections"][0]) for j in journal] == [
        ("GESTE INVENTÉ : un geste inventé", "description tue, le geste est amputé : il fait un tour complet")]
    sel.sur_animation_state("geste-libre", 10.1)
    assert jeu(sel, 10.1) == ("geste", "un geste inventé", "en_cours", 7, None)


@pytest.mark.parametrize("geste,attendu", [(TETE, None), (TETE_ET_PIVOT, True)])
def test_ampute_le_scenariste_le_sait_jusqu_a_la_fin(geste, attendu):
    sel = roule(geste)
    assert sel.etat_corps(10.1).en_dict()["jeu"].get("ampute") is attendu
    sel.sur_animation_state("", 13.3)
    fini = sel.etat_corps(13.3).en_dict()["jeu"]
    assert (fini["etat"], fini.get("ampute")) == ("fini", attendu)


def test_encore_en_scene_a_l_echeance_il_est_coupe_jamais_fini():
    """Échéance à 15,2 s : 3,2 s de geste et 2 s de marge. animations_node est mort, ou figé."""
    sel = lance()
    assert ordres([s[1:] for s in ticks(sel, 10.2, 15.1)]) == [] and jeu(sel, 15.1)[2] == "en_cours"
    ticks(sel, 15.2, 15.2)
    assert sel.en_cours is None and jeu(sel, 15.2) == ("geste", "il cherche quelqu'un", "coupe", 7, "interrompu")


def test_le_plus_long_geste_jamais_sorti_est_coupe_aussi_par_un_tick_en_retard():
    """10 s : Bugs.en_scene se périme 12 s après l'avoir vu, à 22,1 s ; l'échéance est à 22,0 s."""
    sel = lance({"desc": "il hoche", "temps": [{"a": 0, "tete": 50}, {"a": 9.4, "tete": -50}]})
    assert sel.en_cours.fin_prevue == 22.0
    ticks(sel, 10.2, 21.9)
    ticks(sel, 22.2, 22.2)
    assert jeu(sel, 22.2)[2:] == ("coupe", 7, "sans_suite")


@pytest.mark.parametrize("fin", [12.8, 13.3, 15.1])
def test_sorti_avant_l_echeance_il_est_fini_que_le_tick_passe_avant_ou_apres(fin):
    for tick_d_abord in (True, False):
        sel = lance()
        ticks(sel, 10.2, round(fin - 0.1, 1))
        if tick_d_abord:
            ticks(sel, fin, fin)
        sel.sur_animation_state("", fin)
        ticks(sel, fin, 16.0)
        assert jeu(sel, 16.0) == ("geste", "il cherche quelqu'un", "fini", 7, None)


@pytest.mark.parametrize("releve,sortie,attendu", [
    ((11.0,), 14.5, ("coupe", 7, "interrompu")),            # la page relance un geste par-dessus le sien
    ((11.0, 14.0), 14.5, ("coupe", 7, "interrompu")),       # deux fois : c'est la première qui compte
    ((13.4,), 14.5, ("fini", 7, None)),                     # le « "" » s'est perdu : le sien était allé au bout
])
def test_remplace_par_un_geste_de_la_page_sous_le_meme_nom(releve, sortie, attendu):
    sel = lance()
    for t in releve:
        sel.bugs.mesurer(0.0, 0.0, t)
        sel.sur_animation_state("geste-libre", t)
    sel.sur_animation_state("", sortie)
    assert jeu(sel, sortie)[2:] == attendu


def test_un_geste_neuf_oublie_qu_on_avait_remplace_le_precedent():
    sel = lance()
    sel.sur_animation_state("geste-libre", 11.0)
    sel.sur_animation_state("", 14.0)
    sel.vider_sorties()
    assert ordres(proposer(sel, t=22.0, n=8))[0][0] == "animation"
    sel.sur_animation_state("geste-libre", 22.1)
    sel.sur_animation_state("", 25.3)
    assert jeu(sel, 25.3)[2:] == ("fini", 8, None)


# ---------------------------------------------------------------- seconde relecture adverse de L3 (30/12)
def ennui_remplace():
    """« spont-a » en scène, le geste accepté à 10,0 s, pas encore paru."""
    sel = ennui()
    assert [s[0] for s in ordres(proposer(sel))] == ["animation"]
    return sel


def test_geste_refuse_par_animations_node_stop_impro_coupe_l_ennui_qui_continue():
    sel = ennui_remplace()
    sel.sur_animation_state("spont-a", 10.05)               # refusé : la séquence en cours est redite
    sel.sur_impro("off", 10.5)
    assert ordres(sel.vider_sorties()) == [("animation", False)]


def test_geste_refuse_l_ennui_qui_continue_tombe_avec_lui_une_seule_fois():
    sel = ennui_remplace()
    sel.sur_animation_state("spont-a", 10.05)
    assert [(s[0], s[2]) for s in ticks(sel, 10.1, 12.5) if s[1] == "animation"] == [(12.0, False)]


@pytest.mark.parametrize("entre", ["", "moon-walk", "spont-a"], ids=["fini", "remplace", "geste_refuse"])
def test_l_ennui_relance_ensuite_par_david_n_est_plus_le_sien(entre):
    for impro in (True, False):
        sel = ennui_remplace()
        sel.sur_animation_state(entre, 10.05)
        sel.sur_animation_state("spont-a", 10.3)
        if not impro:
            sel.sur_impro("off", 10.5)
        assert ordres(sel.vider_sorties()) == []
        assert [s for s in ticks(sel, 10.6, 12.5) if s[1] == "animation"] == []


def test_l_ennui_relance_par_david_sous_le_meme_nom_ne_cede_pas():
    """Annoncé une fois : le sien. Redit : quelqu'un d'autre vient de le lancer."""
    sel = ennui()
    sel.sur_animation_state("spont-a", 9.9)
    sorties = proposer(sel)
    assert ordres(sorties) == [] and codes(sorties) == [(7, "occupe")]


A_L_ARRET = "Tu es arrêté. Seul un go de David te relance."


def test_jamais_paru_il_n_est_pas_raconte_mais_le_scenariste_a_sa_reponse():
    sel = lance(vu=False)
    ticks(sel, 10.1, 12.5)
    assert jeu(sel, 12.5) == ("geste", "il cherche quelqu'un", "coupe", 7, "sans_suite")
    assert sel.etat_corps(12.5).phrase == A_L_ARRET


@pytest.mark.parametrize("vu,phrase", [
    (False, A_L_ARRET), (True, A_L_ARRET + " Tu jouais (il cherche quelqu'un), coupé avant la fin.")])
def test_coupe_par_une_parole_il_n_est_raconte_que_s_il_a_paru(vu, phrase):
    sel = lance(vu=vu)
    sel.sur_parole("dis donc", 10.2)
    sel.tick(10.2)
    assert jeu(sel, 10.2) == ("geste", "il cherche quelqu'un", "coupe", 7, "parole")
    assert sel.etat_corps(10.2).phrase == phrase


TOUR_RACCOURCI = {"desc": "il fait un tour complet", "temps": [{"a": 6.47, "tourne": 360}]}        # 190 degrés
QUART_RESTANT = {"desc": "il se retourne", "temps": [{"a": 0, "tete": 50}, {"a": 8.5, "tourne": 180}]}     # 74, amputé


@pytest.mark.parametrize("geste,rads,attendu", [
    (TOUR_RACCOURCI, 0.85, ("coupe", "empeche")),       # 21 mesures à 0,1 s : 102 degrés, plus de la moitié de 190
    (TOUR_RACCOURCI, 1.48, ("coupe", "empeche")),       # 178
    (TOUR_RACCOURCI, 1.52, ("fini", None)),             # 183 : la moitié de 360
    (QUART_RESTANT, 0.25, ("coupe", "empeche")),        # 30
    (QUART_RESTANT, 0.35, ("fini", None)),              # 42 : déjà privé de sa description, jugé sur les 74 qui restent
])
def test_la_moitie_se_compte_sur_la_rotation_du_formulaire(geste, rads, attendu):
    assert pivote(rads, 17.0, 19.0, geste, 20.2) == (attendu, [])


@pytest.mark.parametrize("sortie,attendu", [(13.0, ("coupe", 7, "interrompu")), (14.1, ("coupe", 7, "interrompu")),
                                            (14.3, ("fini", 7, None))])
def test_fini_se_compte_depuis_son_apparition(sortie, attendu):
    """3,2 s de geste, envoyé à 10,0 s, paru à 11,5 s seulement."""
    sel = lance(vu=False)
    sel.sur_animation_state("geste-libre", 11.5)
    sel.sur_animation_state("", sortie)
    assert jeu(sel, sortie)[2:] == attendu


def go_console(sel):
    sel.sur_console({"cmd": "go"}, 10.0)


def go_bouche(sel):
    sel.sur_chat_move_bouche({"cmd": "go", "origine": "david"}, 10.0)


def go_reprise(sel):
    sel._armer_reprise(-10.0, "essai", genre="didier_stop")          # tirée à 7,1 s
    sel.tick(10.0)


def go_de_reviens(sel):
    sel._arret_reviens = True
    sel.tick(10.0)


@pytest.mark.parametrize("go", [go_console, go_bouche, go_reprise, go_de_reviens])
@pytest.mark.parametrize("geste", [PIVOT, TETE], ids=["pivot", "tete"])
def test_un_go_parti_la_route_va_rouler_meme_si_elle_dit_encore_l_arret(go, geste):
    sel = pret()
    go(sel)
    assert [s[1]["cmd"] for s in sel.vider_sorties() if s[0] == "chat_move"] == ["go"]
    sel.bugs.mesurer(0.0, 0.0, 11.9)
    sel.sur_route_state("off", 11.9)                                # redit : rien n'a changé
    sorties = proposer(sel, geste, t=11.9)
    assert ordres(sorties) == [] and codes(sorties) == [(7, "en_route")]
    sel.bugs.mesurer(0.0, 0.0, 12.0)
    assert ordres(proposer(sel, geste, t=12.0))[0][0] == "animation"      # 2 s : ce go est resté sans effet


def test_apres_un_go_la_route_qui_repond_leve_l_attente():
    sel = pret()
    go_console(sel)
    sel.sur_route_state("on", 10.2)
    sel.sur_route_state("off", 10.8)
    sel.vider_sorties()
    sel.bugs.mesurer(0.0, 0.0, 11.0)
    assert ordres(proposer(sel, PIVOT, t=11.0))[0][0] == "animation"


# ---------------------------------------------------------------- la palette du scénariste (lot L3)
PALETTE = json.loads(open(MONO + "/data/json/palette-geste.json", encoding="utf-8").read())


@pytest.mark.parametrize("famille,piste,nom", [
    (famille, piste, nom) for famille, piste in (("visage", "faces"), ("lumieres", "robot_lights"), ("son", "audios"))
    for nom in PALETTE[famille]])
def test_chaque_nom_de_la_palette_est_joue_sans_correction(famille, piste, nom):
    sequence, corrections = geste_libre.composer({"temps": [{"a": 0, famille: nom}]}, donnees.charger_references(
        MONO + "/data", dossier_audios=donnees.dossier_audios_prives()))
    assert corrections == [] and sequence[piste][0] == [0.0, nom]


def test_la_palette_n_offre_ni_mire_ni_panne_ni_phrase():
    noms = [n for famille in PALETTE.values() for n in famille]
    assert not [n for n in noms if n.startswith(("calib", "speak/", "didier20/"))]
    assert not {"batterie", "warning", "attention", "404", "pas de reseau", "cherche reseau", "internet", "alerte", "off",
                "fuzz", "glitch total", "repos glitch", "redemarrage", "mise a jour", "bugs-joues/begaiement.wav",
                "bugs-joues/coupure-hein.wav", "bugs-joues/coupure-quoi.wav", "bugs-joues/mise-a-jour-phrase.wav"} & set(noms)


def test_le_node_publie_la_palette_une_fois_au_demarrage(monkeypatch, tmp_path):
    noeud = lancer_node(monkeypatch, tmp_path)
    noeud.minuteurs[0].rappel()
    assert [json.loads(m.msg) for t, m in noeud.publies if t == "jeu/repertoire"] == [PALETTE]
    assert vars(noeud.publishers["jeu/repertoire"].qos) == vars(noeud.publishers["corps/etat"].qos)


@pytest.mark.parametrize("texte", ["{", "{}", None])
def test_palette_illisible_rien_n_est_publie_et_le_jeu_vit(monkeypatch, tmp_path, texte):
    shutil.copytree(MONO + "/data/json", tmp_path / "json")
    fichier = tmp_path / "json" / "palette-geste.json"
    fichier.unlink() if texte is None else fichier.write_text(texte)
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    assert [t for t, _ in noeud.publies if t == "jeu/repertoire"] == []
    assert type(noeud.sel).__name__ == "Selecteur"
    demarrage = [json.loads(m.msg) for t, m in noeud.publies if t == "jeu/journal"][0]
    assert demarrage["type"] == "demarrage" and "palette_illisible" in demarrage["payload"]
