"""Geste G4 : les règles de la télécommande (README § Comportement), valeurs GRAVÉES, horloge
injectée, bornes à leur limite. Chaque règle clé est contrôlée par mutation (rapportée dans la PR).
L'attendu est écrit EN DUR : jamais recalculé avec la fonction testée.
"""
import json
import types

import pytest

from telecommande_core import ecran, logique
from telecommande_core.pilotes import sim
from theatre_contrats import appareils, corps_etat, objets

CONFIG = {"ecran": {"png": ""}, "rendu_ms": 200,
          "manche": {"modele": "boitier", "lineaire_max": 0.25}}
FILS = [
    {"nom": "didier20_bis", "repliques": [
        {"label": "motivation long", "audio": "didier20/long.mp3", "animation": "move-speak", "duration": 5000},
        {"label": "lacrimosa", "audio": "didier20/lacrimosa.mp3", "duration": 9000},
        {"label": "oeil", "animation": "eye-left"},
        {"label": "bruit", "audio": "didier20/bruit.mp3"}]},
    {"nom": "pub1", "repliques": [{"label": "voulez vous finir", "audio": "pub1/v.mp3", "duration": 5000}]},
]


def corps(cause="aucune", marche="en_route"):
    return json.dumps({"v": 2, "t_ms": 0, "marche": marche, "cause": cause, "qui_relance": None,
                       "repart_dans_s": None, "geste": None, "ici": {"sur": None, "proches": []},
                       "phrase": "ok"})


def faire(corps_cause="aucune", seance="en_cours", avec_fils=True, battement=True):
    """Une télécommande qui a reçu l'état du robot à t = 1000 ms (`roues/battement` : liaison ok jusqu'à
    2000 ; `corps/etat` : jeu ok jusqu'à 4000) ; `sorties` = ce qu'elle publie."""
    sorties = []
    pilotes = sim.fabrique(CONFIG)
    tc = logique.Telecommande(pilotes, CONFIG, lambda t, v, d=0: sorties.append((t, v, d)),
                              heure=lambda t_ms: "20:31")
    if battement:
        tc.battement(1000)
    if avec_fils:
        tc.catalogue(json.dumps({"playlists": FILS}), 0)
    if corps_cause is not None:
        tc.corps(corps(corps_cause), 1000)
    if seance is not None:
        tc.seance(json.dumps({"seance": seance}), 1000)
    return tc, sorties, pilotes


def sans_jeu():
    """Le vrai robot depuis L4d-1a : il bat (liaison ok), sans didier_jeu (ni corps/etat ni séance)."""
    return faire(corps_cause=None, seance=None)


def sans_liaison():
    """Aucun battement jamais reçu (un robot sans L4d-1a, ou pas de robot) ; le jeu, lui, répond."""
    return faire(battement=False)


# ---------------------------------------------------------------- la liaison et le jeu (décision 27)
def test_liaison_sur_le_battement_ok_perdue_absente_a_une_seconde_pres():
    tc, _, _ = faire()                                                 # battement à 1000
    assert tc._liaison(1000) == "ok" and tc._liaison(2000) == "ok"      # 1,000 s : encore ok
    assert tc._liaison(2001) == "perdue"                               # 1,001 s : perdue
    assert logique.LIAISON_PERIMEE_MS == 1000
    tc2, _, _ = sans_liaison()
    assert tc2._liaison(1000) == "absente" and tc2._liaison(10 ** 9) == "absente"


def test_le_jeu_sur_corps_etat_ok_perdu_absent_a_trois_secondes_pres():
    tc, _, _ = faire()                                                 # corps/etat à 1000
    assert tc._jeu(1000) == "ok" and tc._jeu(4000) == "ok"
    assert tc._jeu(4001) == "perdu"
    tc2, _, _ = sans_jeu()
    assert tc2._jeu(1000) == "absent"


def test_corps_etat_ne_fait_plus_la_liaison_ni_le_battement_le_jeu():
    tc, _, _ = sans_liaison()
    tc.corps(corps(), 1500)
    assert tc._liaison(1500) == "absente" and tc._jeu(1500) == "ok"
    tc, _, _ = sans_jeu()
    tc.battement(1500)
    assert tc._liaison(1500) == "ok" and tc._jeu(1500) == "absent"


# Décision 63 (L4d-1c c-2, D34) : seule la CONDUITE exige le battement ; chaque ligne du tableau de la
# décision, liaison absente puis perdue. Avant c-2, tout était refusé « pas parti » (réécrit ici).
ENVOIS_SANS_LIAISON = ["audio", "animation", "jeu/console", "ticket", "designate", "designate", "jeu/console",
                       "robot_lights", "audio", "animation"]


def _tout_ce_qui_part(tc, t_ms):
    """Envoyer, GO, BUG, C'EST MOI, REGARD LIBRE, un ordre, la luminosité, une réplique touchée."""
    assert tc.action("envoyer", "ecran", None, t_ms) == ""
    assert tc.action("go", "ecran", None, t_ms) == ""
    assert tc.action("bug", "gant", None, t_ms) == ""
    assert tc.action("c_est_moi", "gant", None, t_ms) == ""
    assert tc.action("regard_libre", "gant", None, t_ms) == ""
    tc.onglet = "ordres"
    assert tc.action("choisir", "ecran", 1, t_ms) == ""                  # « Joue avec lui »
    tc.onglet = "reglages"
    assert tc.action("choisir", "ecran", 2, t_ms) == ""                  # la luminosité
    tc.onglet = "jeu"
    assert tc.action("choisir", "ecran", 0, t_ms) == ""                  # une réplique du fil touchée


def test_liaison_absente_tout_part_sauf_armer():
    """T2 + décision 63 : jamais aucun battement ; tout part (et se perd sans dommage si le robot
    n'écoute pas), sauf armer ; le point de l'en-tête et l'écran Conduire le disent."""
    tc, sorties, pilotes = sans_liaison()
    vue = tc.vue(1500)
    assert vue["ecran"] == "jeu" and vue["lien_ok"] is False
    assert vue["pied"] == {"classe": "go", "etat": "Go", "texte": "en route", "bouton": "stop"}   # le jeu répond
    _tout_ce_qui_part(tc, 1500)
    assert [t for t, _, _ in sorties] == ENVOIS_SANS_LIAISON
    sorties.clear()
    tc.action("onglet", "ecran", "conduire", 1500)
    pilotes.manche.injecter(0.0, 0.0)
    tc.tic(1500)
    assert tc.vue(1500)["corps"]["textes"][2] == "aucun signal des roues : pas de conduite"
    assert tc.action("armer", "ecran", None, 1500) == "refusé : aucun retour du robot"
    assert tc._refus["code"] == "liaison_absente" and not tc._arme
    assert [t for t, _, _ in sorties] == []
    tc.action("coupe", "ecran", None, 1500)
    tc.action("stop", "ecran", None, 1500)
    assert [t for t, _, _ in sorties] == ["audio", "animation", "animation", "jeu/console", "audio"]


def test_pas_de_jeu_n_est_pas_liaison_perdue():
    """Précisé le 29/11 (décision 8) : sans didier_jeu le fil marche, les ordres et GO sont refusés."""
    tc, sorties, _ = sans_jeu()
    vue = tc.vue(1500)
    assert vue["ecran"] == "jeu" and vue["lien_ok"] is True
    assert vue["pied"] == {"classe": "liaison", "etat": "Liaison", "texte": "aucun retour du robot",
                           "bouton": "stop"}
    assert tc.action("envoyer", "ecran", None, 1500) == ""
    assert sorties == [("audio", "didier20/long.mp3", 5000), ("animation", "move-speak", 5000)]
    assert tc.action("coupe", "ecran", None, 1501) == ""
    tc.onglet = "ordres"
    assert tc.vue(1502)["corps"]["mention"] == "pas de jeu sur ce robot"
    assert all(t["grise"] for t in tc.vue(1502)["corps"]["tuiles"] if t["label"] != "Bug")
    assert tc.action("go", "ecran", None, 1503) == "refusé : pas de jeu sur ce robot"
    assert tc.action("choisir", "ecran", 1, 1504) == "refusé : pas de jeu sur ce robot"


def test_jeu_perdu_refuse_ordres_et_go_pas_le_fil():
    """Décision 27 : jeu `perdu` (corps/etat reçu puis tu 3 s), liaison ok : refus neuf `jeu_perdu`."""
    tc, sorties, _ = faire()
    tc.battement(4001)
    assert tc.vue(4001)["ecran"] == "jeu" and tc.vue(4001)["lien_ok"] is True
    assert tc.action("go", "ecran", None, 4001) == "refusé : le jeu ne répond plus"
    assert tc._refus["code"] == "jeu_perdu"
    tc.onglet = "ordres"
    assert tc.action("choisir", "ecran", 1, 4001) == "refusé : le jeu ne répond plus"
    assert sorties == []
    tc.onglet = "jeu"
    assert tc.action("envoyer", "ecran", None, 4001) == ""
    assert tc.action("bug", "gant", None, 4001) == ""
    assert [t for t, _, _ in sorties] == ["audio", "animation", "ticket"]


def test_liaison_perdue_plus_de_voile_tout_part_sauf_armer():
    """Décisions 63 et 64 : le battement s'est tu, le jeu répond ; aucun voile, l'écran reste le sien ;
    tout part sauf armer, refusé `liaison_perdue` ; l'écran Conduire et le point le disent."""
    tc, sorties, pilotes = faire()
    tc.corps(corps(), 2500)                         # le jeu répond encore ; le battement s'est tu
    vue = tc.vue(2500)
    assert vue["ecran"] == "jeu" and vue["lien_ok"] is False
    assert vue["pied"] == {"classe": "go", "etat": "Go", "texte": "en route", "bouton": "stop"}
    _tout_ce_qui_part(tc, 2500)
    assert [t for t, _, _ in sorties] == ENVOIS_SANS_LIAISON
    sorties.clear()
    tc.action("onglet", "ecran", "conduire", 2500)
    pilotes.manche.injecter(0.0, 0.0)
    tc.tic(2500)
    assert tc.vue(2500)["ecran"] == "armer"
    assert tc.vue(2500)["corps"]["textes"][2] == "liaison perdue : pas de conduite"
    assert tc.action("armer", "ecran", None, 2500) == "refusé : liaison perdue"
    assert tc._refus["code"] == "liaison_perdue" and not tc._arme and sorties == []
    tc.action("stop", "ecran", None, 2500)          # STOP reste toujours possible
    assert len(sorties) == 3


def test_la_liaison_revient_avec_le_battement():
    tc, _, _ = faire()
    assert tc.vue(2500)["lien_ok"] is False
    tc.battement(2600)
    assert tc.vue(2700)["ecran"] == "jeu" and tc.vue(2700)["lien_ok"] is True


# ---------------------------------------------------------------- le pied : STOP / GO
def test_pied_go_stop_attente_et_verrou():
    tc, _, _ = faire()
    assert tc.vue(1500)["pied"] == {"classe": "go", "etat": "Go", "texte": "en route", "bouton": "stop"}
    tc.seance(json.dumps({"seance": "attente"}), 1100)
    assert tc.vue(1500)["pied"] == {"classe": "attente", "etat": "Séance", "texte": "pas lancée",
                                    "bouton": "go"}
    tc.seance(json.dumps({"seance": "terminee"}), 1100)
    assert tc.vue(1500)["pied"]["texte"] == "terminée"
    tc.seance(json.dumps({"seance": "en_cours"}), 1100)
    for cause, texte in (("david_stop_console", "console · 20:31"), ("david_stop_voix", "voix · 20:31"),
                         ("david_route_off", "route off · 20:31")):
        tc.corps(corps(cause, "arrete"), 1200)
        assert tc.vue(1500)["pied"] == {"classe": "stop", "etat": "Stop", "texte": texte, "bouton": "go"}
    tc.corps(corps("didier_pause", "arrete"), 1300)       # une pause de Didier n'est pas un STOP de David
    assert tc.vue(1500)["pied"] == {"classe": "attente", "etat": "Arrêté", "texte": "par Didier (pause)",
                                    "bouton": "stop"}      # … ni « en route » (séance du 09/12)
    brut = json.loads(corps("didier_lubie", "arrete"))
    brut.update(qui_relance="didier", repart_dans_s=3.4)
    tc.corps(json.dumps(brut), 1300)
    assert tc.vue(1500)["pied"] == {"classe": "attente", "etat": "Arrêté",
                                    "texte": "par Didier (lubie) · repart seul dans 4 s", "bouton": "stop"}
    tc.corps(corps("aucune", "arrete"), 1300)
    assert tc.vue(1500)["pied"] == {"classe": "attente", "etat": "Arrêté", "texte": "GO le relance", "bouton": "go"}
    tc.corps(corps("aucune", "geste"), 1300)
    assert tc.vue(1500)["pied"] == {"classe": "go", "etat": "Go", "texte": "en plein geste", "bouton": "stop"}
    for cause in ("corps_sur_verrou", "corps_sur_zone"):  # T59 : retenu par le corps sûr, le STOP reste
        tc.corps(corps(cause, "empeche"), 1400)
        assert tc.vue(1500)["pied"] == {"classe": "attente", "etat": "Retenu", "texte": "corps sûr",
                                        "bouton": "stop"}, cause


def test_l_heure_du_verrou_est_celle_de_sa_naissance():
    heures = iter(["20:31", "20:45"])
    tc, _, _ = faire()
    tc.heure = lambda t_ms: next(heures)
    tc.corps(corps("david_stop_console", "arrete"), 1200)
    tc.corps(corps("david_stop_console", "arrete"), 3200)      # republié : même verrou
    tc.battement(3300)
    assert tc.vue(3300)["pied"]["texte"] == "console · 20:31"
    tc.corps(corps(), 3400)
    tc.corps(corps("david_stop_console", "arrete"), 3600)      # un NOUVEAU verrou
    tc.battement(3700)
    assert tc.vue(3700)["pied"]["texte"] == "console · 20:45"


def test_le_verrou_suit_le_jeu_pas_la_liaison():
    """Décision 27 : le verrou de David et la coche « corps sûr » suivent le jeu ; « robot », la liaison."""
    tc, _, _ = faire(corps_cause="david_stop_console")
    assert tc._verrou_actif(1500) is True
    tc.battement(4001)
    assert tc._verrou_actif(4001) is False                      # jeu perdu : plus de verrou affiché
    tc, _, _ = faire(corps_cause="david_stop_console", battement=False)
    assert tc._verrou_actif(1500) is True                       # liaison absente : le jeu le dit encore
    tc, _, _ = faire(seance="attente", battement=False)
    assert tc.vue(1500)["corps"]["coches"][0] == ["robot", False]
    assert tc.vue(1500)["corps"]["coches"][2] == ["corps sûr", True]


# ---------------------------------------------------------------- STOP et GO : les messages
def test_stop_les_messages_du_stop_de_la_page_scene():
    from didier_web.web_protocol import scene_stop_commands
    tc, sorties, _ = faire()
    assert tc.action("stop", "gant", None, 1500) == ""
    assert sorties == [("animation", False, 0), ("jeu/console", {"cmd": "stop"}, 0), ("audio", "stop", 0)]
    # Robot suiveur (29/12) : la page ajoute `follow off`, en sim. La télécommande ne l'envoie pas : son
    # `jeu/console` stop coupe déjà le suivi (test_person_follower_node.py, cœur).
    assert [("follow", "off")] + [(t, v) for t, v, _ in sorties] == scene_stop_commands(True)


def test_stop_part_meme_sans_jeu_ni_liaison():
    for tc, t in (sans_jeu() and (sans_jeu()[0], 10 ** 6), (faire()[0], 10 ** 6)):
        sorties = []
        tc.publier = lambda topic, v, d=0: sorties.append((topic, v))
        tc.action("stop", "ecran", None, t)
        assert sorties == [("animation", False), ("jeu/console", {"cmd": "stop"}), ("audio", "stop")]


@pytest.mark.parametrize("seance", ["attente", "terminee"])
def test_go_lance_la_seance_en_attente_ou_terminee_puis_go(seance):
    """T114 : une séance terminée (Finir, STOP de la régie) est relancée par GO, comme sur la page scène
    (scene_jeu.js, envoyerJeu) : même `rehearsal/cmd` "start" puis le même `jeu/console` go."""
    tc, sorties, _ = faire(seance=seance)
    assert tc.action("go", "ecran", None, 1500) == ""
    assert sorties == [("rehearsal/cmd", "start", 0), ("jeu/console", {"cmd": "go"}, 0)]
    assert tc.vue(1600)["flash"] == "séance lancée"


@pytest.mark.parametrize("seance", ["en_cours", None])
def test_go_sans_start_hors_attente(seance):
    tc, sorties, _ = faire(seance=seance)
    tc.action("go", "gant", None, 1500)
    assert sorties == [("jeu/console", {"cmd": "go"}, 0)]


# ---------------------------------------------------------------- le fil
def test_envoyer_audio_et_animation_avec_la_duree_puis_avance():
    tc, sorties, _ = faire()
    assert tc.action("envoyer", "ecran", None, 1500) == ""
    assert tc.action("suivant", "gant", None, 1600) == ""
    assert tc.action("suivant", "gant", None, 1700) == ""       # animation seule, sans durée
    assert tc.action("suivant", "gant", None, 1800) == ""       # audio seul, sans durée
    assert sorties == [("audio", "didier20/long.mp3", 5000), ("animation", "move-speak", 5000),
                       ("audio", "didier20/lacrimosa.mp3", 9000),
                       ("animation", "eye-left", 0),
                       ("audio", "didier20/bruit.mp3", 0)]
    assert tc.i_fil == 4
    assert tc.action("envoyer", "ecran", None, 1900) == "fil terminé"
    assert len(sorties) == 5
    assert tc._refus == {"code": "fil_termine", "detail": "fil terminé", "t_ms": 1900}


def test_coupe_audio_stop_et_animation_false():
    tc, sorties, _ = faire()
    tc.action("coupe", "ecran", None, 1500)
    assert sorties == [("audio", "stop", 0), ("animation", False, 0)]


def test_haut_bas_bouclent_sur_le_fil():
    tc, _, _ = faire()
    tc.action("haut", "ecran", None, 1500)
    assert tc.i_fil == 3
    tc.action("bas", "ecran", None, 1500)
    assert tc.i_fil == 0
    tc.action("bas", "ecran", None, 1500)
    assert tc.i_fil == 1


def test_vue_du_fil_cinq_lignes():
    tc, _, _ = faire()
    tc.i_fil = 1
    assert tc.vue(1500)["corps"]["lignes"] == [
        {"n": "1", "label": "motivation long", "i": 0},
        {"n": "2/4", "label": "lacrimosa", "i": 1},
        {"n": "3", "label": "oeil", "i": 2},
        {"n": "4", "label": "bruit", "i": 3}, None]
    tc.i_fil = 4
    assert tc.vue(1500)["corps"]["lignes"][1] == {"n": "fin", "label": "fil terminé", "i": None}


def test_sans_fil_recu():
    tc, sorties, _ = faire(avec_fils=False)
    assert tc.vue(1500)["fil"] == "aucun fil"
    assert tc.vue(1500)["corps"]["lignes"][1] == {"n": "", "label": "aucun fil reçu", "i": None}
    assert tc.action("envoyer", "ecran", None, 1500) == "pas de fil reçu du robot" and sorties == []


def test_catalogue_garde_le_choix_et_les_precedents_si_illisible():
    tc, _, _ = faire()
    tc.action("envoyer", "ecran", None, 1500)
    tc.catalogue("pas du json", 2000)
    tc.catalogue(json.dumps({"autre": []}), 2000)
    assert (tc.fil, tc.i_fil) == ("didier20_bis", 1)
    tc.catalogue(json.dumps({"playlists": FILS[::-1]}), 2000)      # le fil choisi existe toujours
    assert (tc.fil, tc.i_fil) == ("didier20_bis", 1)
    tc.catalogue(json.dumps({"playlists": FILS[1:]}), 2000)        # il a disparu : le premier
    assert (tc.fil, tc.i_fil) == ("pub1", 0)


def test_une_replique_mal_formee_est_ignoree_et_dite_jamais_levee_d27():
    """D27 : une réplique sans label levait dans le rendu, donc dans le tic qui porte le STOP."""
    tc, sorties, pilotes = faire(avec_fils=False)
    vues = []
    pilotes.ecran.afficher = vues.append
    tc.catalogue(json.dumps({"playlists": [{"nom": "f", "repliques": [
        {"audio": "sans-label.mp3"}, "pas un objet", {"label": 42, "audio": "a.mp3"},
        {"label": "bonne", "audio": "b.mp3", "duration": "longue"}, {"label": "la seule", "audio": "c.mp3"}]}]}), 1000)
    assert tc.fils == [{"nom": "f", "repliques": [{"label": "la seule", "audio": "c.mp3"}]}]
    assert tc.etat(1000)[1] == {"code": "catalogue_mal_forme",
                                "detail": "catalogue : 4 fil(s) ou réplique(s) mal formé(s) ignoré(s)", "t_ms": 1000}
    assert tc.vue(1000)["flash"] == "catalogue : 4 fil(s) ou réplique(s) mal formé(s) ignoré(s)"
    for t in range(1000, 1500, 50):
        tc.tic(t)                                                  # le rendu ne lève plus
    assert vues and vues[-1]["corps"]["lignes"][1]["label"] == "la seule"
    assert tc.action("envoyer", "ecran", None, 1500) == "" and sorties == [("audio", "c.mp3", 0)]
    tc.catalogue(json.dumps({"playlists": [{"nom": "f", "repliques": [{"label": "ok", "audio": "c.mp3"}]}]}), 2000)
    assert tc.etat(2000)[1] is None          # Envoyer l'a remis à None ; un catalogue sain ne dit rien


# ---------------------------------------------------------------- les ordres
def test_ordres_payloads_de_la_page_scene():
    tc, sorties, _ = faire()
    tc.onglet = "ordres"
    for i in (1, 2, 3, 4):
        tc.action("choisir", "ecran", i, 1500)
    assert sorties == [("jeu/console", {"cmd": "joue_avec"}, 0),
                       ("jeu/console", {"cmd": "ignore"}, 0),
                       ("jeu/console", {"cmd": "reviens"}, 0),
                       ("jeu/console", {"cmd": "plus_lent"}, 0)]


def test_ignore_vise_la_cible_de_l_intention():
    tc, sorties, _ = faire()
    tc.intention(json.dumps({"action": "aller_voir", "cible": "banc"}), 1100)
    tc.onglet = "ordres"
    tc.action("choisir", "ecran", 2, 1500)
    tc.intention(json.dumps({"action": "rien", "cible": None}), 1200)
    tc.action("choisir", "ecran", 2, 1600)
    assert sorties == [("jeu/console", {"cmd": "ignore", "cible": "banc"}, 0),
                       ("jeu/console", {"cmd": "ignore"}, 0)]


def test_ignore_refuse_une_cible_d_intention_qui_n_est_pas_une_chaine():
    """T72 : une cible non chaîne (ou vide) n'est pas une cible ; elle efface la précédente, et
    « Ignore » part sans cible (mutant `isinstance(...) and cible` -> `or` : cible 5 envoyée)."""
    for cible in (5, ["banc"], {"nom": "banc"}, True, ""):
        tc, sorties, _ = faire()
        tc.intention(json.dumps({"action": "aller_voir", "cible": "banc"}), 1100)
        tc.intention(json.dumps({"action": "aller_voir", "cible": cible}), 1200)
        tc.onglet = "ordres"
        tc.action("choisir", "ecran", 2, 1500)
        assert sorties == [("jeu/console", {"cmd": "ignore"}, 0)], cible


def tableau(*noms, t_ms=1000):
    return objets.encoder([objets.Objet(id=f"{n}-1", nom=n) for n in noms], None, t_ms)


def test_va_la_cibles_depuis_scene_objets():
    tc, sorties, _ = faire()
    tc.objets(tableau("banc", "grue", "flaque"), 1100)
    tc.onglet = "ordres"
    assert tc.vue(1500)["corps"]["tuiles"][0] == {"label": "Va là", "sous": "banc, grue, flaque", "grise": False}
    assert tc.action("choisir", "ecran", 0, 1500) == "" and tc.sous == "cibles"
    assert tc.vue(1500)["ecran"] == "cibles"
    assert tc.vue(1500)["corps"]["lignes"] == [{"label": "Va là : banc", "val": "", "id": "banc-1", "nom": "banc"},
                                               {"label": "Va là : grue", "val": "", "id": "grue-1", "nom": "grue"},
                                               {"label": "Va là : flaque", "val": "", "id": "flaque-1", "nom": "flaque"}]
    assert tc.action("choisir", "ecran", 1, 1500) == "" and tc.sous is None
    assert sorties == [("jeu/console", {"cmd": "va_la", "cible": "grue-1"}, 0)]
    assert tc.vue(1600)["flash"] == "Va là : grue"


def test_d45_la_cible_touchee_est_celle_de_la_liste_affichee():
    """Relecture adverse de c-2 : liste affichée « banc, grue, flaque » (rendu à 1200) ; `scene/objets`
    réordonné à 1250 ; le doigt sur la 1re ligne à 1300 vise « banc », pas « flaque »."""
    tc, sorties, pilotes = faire()
    tc.objets(tableau("banc", "grue", "flaque"), 1100)
    tc.action("onglet", "ecran", "ordres", 1100)
    tc.action("choisir", "ecran", 0, 1100)                     # la tuile « Va là » : l'écran Cibles
    tc.tic(1200)
    assert tc._affichee["ecran"] == "cibles"
    tc.objets(tableau("flaque", "banc", "grue"), 1250)
    pilotes.toucher.injecter(240, 70)                          # la 1re ligne de la liste
    tc.tic(1300)
    assert sorties == [("jeu/console", {"cmd": "va_la", "cible": "banc-1"}, 0)]
    assert tc.vue(1300)["flash"] == "Va là : banc"


def test_cibles_cinq_au_plus_et_perimees_a_trois_secondes():
    tc, _, _ = faire()
    tc.objets(tableau("a", "b", "c", "d", "e", "f"), 1000)
    assert [c.nom for c in tc._cibles(1000)] == ["a", "b", "c", "d", "e"]
    assert len(tc._cibles(4000)) == 5 and tc._cibles(4001) == []
    tc.corps(corps(), 4900)                       # le robot est là, le tableau, lui, est périmé
    tc.battement(4900)
    tc.objets("illisible", 5000)                  # garde le tableau précédent, son âge aussi
    assert tc._cibles(5000) == []
    tc.onglet = "ordres"
    assert tc.action("choisir", "ecran", 0, 5000) == "aucune cible vue"


@pytest.mark.parametrize("etat, attendu", [
    (dict(corps_cause="aucune", seance="attente"), "refusé : séance pas lancée"),
    (dict(corps_cause="david_stop_console", seance="en_cours"), "refusé : STOP, GO d'abord"),
    (dict(corps_cause="david_stop_voix", seance="en_cours"), "refusé : STOP, GO d'abord"),
    (dict(corps_cause="david_route_off", seance="en_cours"), "refusé : STOP, GO d'abord"),
])
def test_un_ordre_est_refuse_et_le_refus_est_affiche(etat, attendu):
    tc, sorties, _ = faire(**etat)
    tc.onglet = "ordres"
    assert tc.action("choisir", "ecran", 3, 1500) == attendu
    assert sorties == []
    assert tc.vue(1600)["flash"] == attendu
    assert tc.vue(4200)["flash"] == ""                           # bandeau : 2,5 s
    assert all(t["grise"] for t in tc.vue(1600)["corps"]["tuiles"] if t["label"] != "Bug")
    organes, refus = tc.etat(1600)
    assert refus["detail"] == attendu and refus["t_ms"] == 1500


def test_le_refus_est_remis_a_none_par_la_premiere_action_acceptee():
    tc, _, _ = faire(seance="attente")
    tc.onglet = "ordres"
    tc.action("choisir", "ecran", 3, 1500)
    assert tc.etat(1500)[1] is not None
    tc.action("onglet", "ecran", "jeu", 1600)
    assert tc.etat(1600)[1] is None


def test_priorite_des_refus():
    tc, _, _ = faire(corps_cause="david_stop_console", seance="attente")
    assert tc._refus_ordre(1500) == ("seance_non_lancee", "refusé : séance pas lancée")   # avant le STOP
    assert tc._refus_ordre(9000) == ("jeu_perdu", "refusé : le jeu ne répond plus")     # la liaison n'y est plus (63)


# ---------------------------------------------------------------- hors L4a, réglages, gant
def test_bug_publie_un_ticket_depuis_le_gant_et_la_tuile():
    """L4c, décision 15 : un texte sur `ticket` (le pont l'écrit), ce que l'écran montrait dedans."""
    tc, sorties, _ = faire()
    assert tc.action("bug", "gant", None, 1500) == ""
    assert sorties == [("ticket", "noté depuis la télécommande (gant) : onglet jeu, fil didier20_bis, "
                                  "prochaine réplique 1", 0)]
    assert tc.vue(1600)["flash"] == "problème noté" and tc.etat(1600)[1] is None
    tc.onglet, tc.i_fil = "ordres", 2
    assert tc.action("choisir", "ecran", 5, 1700) == ""
    assert sorties[-1] == ("ticket", "noté depuis la télécommande (ecran) : onglet ordres, fil didier20_bis, "
                                     "prochaine réplique 3", 0)


def test_bug_part_sans_jeu_et_sans_liaison():
    """Décision 63 : BUG part toujours (avant c-2, liaison perdue = « pas parti »)."""
    tc, sorties, _ = sans_jeu()
    assert tc.action("bug", "gant", None, 1500) == ""
    assert [t for t, _, _ in sorties] == ["ticket"]
    tc, sorties, _ = faire()
    assert tc.action("bug", "gant", None, 4001) == ""
    assert [t for t, _, _ in sorties] == ["ticket"] and tc._refus is None


def test_stop_impro_sans_effet_et_action_inconnue():
    tc, sorties, _ = faire()
    assert tc.action("stop_impro", "gant", None, 1500) == "" and sorties == []
    assert tc.action("moi", "gant", None, 1500) == "moi"
    assert tc._refus["code"] == "action_inconnue"
    assert tc.action("_a_stop", "gant", None, 1500) == "_a_stop" and sorties == []


def test_c_est_moi_et_regard_libre_publient_designate():
    """Touches du gant (décidé le 29/11) : `designate` « on » puis « off », sans autre message ; elles
    ne se disent que sur le fil de l'écran (bandeau) ; elles partent sans liaison (décision 63)."""
    tc, sorties, _ = faire()
    assert tc.action("c_est_moi", "gant", None, 1500) == "" and sorties == [("designate", "on", 0)]
    assert tc.vue(1500)["flash"] == "c'est moi"
    assert tc.action("regard_libre", "gant", None, 1600) == "" and sorties[1:] == [("designate", "off", 0)]
    assert tc.vue(1600)["flash"] == "regard libre"
    sorties.clear()
    assert tc.action("c_est_moi", "gant", None, 9000) == "" and sorties == [("designate", "on", 0)]
    tc2, sorties2, _ = sans_jeu()                      # pas de jeu : le suivi reste joignable
    assert tc2.action("c_est_moi", "gant", None, 1500) == "" and sorties2 == [("designate", "on", 0)]


def test_onglets_et_reglages():
    tc, _, _ = faire()
    assert tc.action("onglet", "ecran", "conduire", 1500) == "" and tc.vue(1500)["ecran"] == "armer"
    assert tc.action("onglet", "ecran", "maison", 1500) == "maison"
    tc.action("onglet", "ecran", "reglages", 1500)
    assert tc.vue(1500)["corps"]["lignes"] == [{"label": "Fil", "val": "didier20_bis >"},
                                               {"label": "Vitesse manuelle", "val": "60 %"},
                                               {"label": "Luminosité du visage", "val": "—"},
                                               {"label": "Éteindre la télécommande", "val": ">", "danger": True},
                                               {"label": "Boutons du gant", "val": ">"}]
    for attendu in (80, 100, 20, 40, 60):
        tc.action("choisir", "ecran", 1, 1500)
        assert tc.vitesse == attendu
    tc.action("choisir", "ecran", 2, 1500)
    assert tc.lumiere == 80 and tc.vitesse == 60
    assert tc.vue(1500)["corps"]["lignes"][2] == {"label": "Luminosité du visage", "val": "80 %"}


def test_luminosite_jamais_envoyee_l_ecran_reste_sur_le_tiret():
    """T14 (décision 43) : le robot ne publie pas sa luminosité ; tant que rien n'est parti, « — » ;
    envoyée, même sans liaison (décision 63), l'écran dit ce qui est parti."""
    tc, sorties, _ = faire()
    tc.action("onglet", "ecran", "reglages", 1500)
    assert tc.vue(1500)["corps"]["lignes"][2] == {"label": "Luminosité du visage", "val": "—"} and sorties == []
    assert tc.action("choisir", "ecran", 2, 4001) == ""
    assert tc.vue(4001)["corps"]["lignes"][2] == {"label": "Luminosité du visage", "val": "80 %"}


def test_la_luminosite_part_sur_robot_lights_meme_liaison_perdue():
    """T8 (L4c) : le contrat existant `robot_lights` {"brightness"} ; 100 % = 0,3 (ancienne réglette)."""
    tc, sorties, _ = faire()
    tc.action("onglet", "ecran", "reglages", 1500)
    for _ in range(5):
        tc.action("choisir", "ecran", 2, 1500)
    assert sorties == [("robot_lights", {"brightness": 0.24}, 0), ("robot_lights", {"brightness": 0.3}, 0),
                       ("robot_lights", {"brightness": 0.06}, 0), ("robot_lights", {"brightness": 0.12}, 0),
                       ("robot_lights", {"brightness": 0.18}, 0)]
    assert tc.action("choisir", "ecran", 2, 4001) == ""                # décision 63 : part
    assert tc.lumiere == 80 and sorties[-1] == ("robot_lights", {"brightness": 0.24}, 0)
    tc.action("choisir", "ecran", 1, 4001)                  # la vitesse est locale : aucun envoi
    assert len(sorties) == 6


def test_changer_de_fil_par_les_reglages():
    tc, _, _ = faire()
    tc.i_fil = 2
    tc.action("onglet", "ecran", "reglages", 1500)
    tc.action("choisir", "ecran", 0, 1500)
    assert tc.vue(1500)["ecran"] == "fils"
    assert tc.vue(1500)["corps"]["lignes"] == [{"label": "didier20_bis", "val": "4 répliques", "cur": True},
                                               {"label": "pub1", "val": "1 répliques", "cur": False}]
    tc.action("choisir", "ecran", 1, 1500)
    assert (tc.fil, tc.i_fil, tc.sous) == ("pub1", 0, None)
    tc.action("choisir", "ecran", 0, 1500)
    tc.action("retour", "ecran", None, 1500)
    assert tc.sous is None and tc.fil == "pub1"


def test_pret_la_seance_pas_lancee():
    tc, _, _ = faire(seance="attente")
    vue = tc.vue(1500)
    assert vue["ecran"] == "pret"
    assert vue["corps"] == {"coches": [["robot", True], ["gant", True], ["corps sûr", True], ["séance", False]],
                            "titre": "GO", "ligne": "lance la séance", "aide": "touche ici, ou GO en bas"}
    tc.corps(corps("corps_sur_verrou", "empeche"), 1400)
    assert tc.vue(1500)["corps"]["coches"][2] == ["corps sûr", False]
    tc.seance(json.dumps({"seance": "terminee"}), 1400)
    assert tc.vue(1500)["corps"]["ligne"] == "relance la séance"           # T114 : GO la relance


# ---------------------------------------------------------------- tic : entrées, rendu, aucune présence
def test_aucun_signal_de_presence_ni_battement_d23():
    """D23, décision de David du 30/11 : la télécommande allumée ne dit plus « quelqu'un surveille »."""
    tc, sorties, _ = faire()
    for t in range(0, 5000, 50):
        tc.tic(t)
    assert sorties == []
    assert "superviseur/battement" not in logique.contrat.PUBLIES
    assert not hasattr(logique, "BATTEMENT_MS") and not hasattr(logique, "PRESENCE_MS")


def test_rendu_a_la_periode_des_reglages():
    tc, _, pilotes = faire()
    vues = []
    pilotes.ecran.afficher = vues.append
    for t in range(0, 1000, 50):
        tc.tic(t)
    assert len(vues) == 5 and vues[0]["ecran"] == "jeu"


def test_rien_ne_part_si_le_rendu_leve():
    tc, sorties, pilotes = faire()

    def casse(vue):
        raise RuntimeError("écran figé")
    pilotes.ecran.afficher = casse
    with pytest.raises(RuntimeError):
        tc.tic(0)
    assert sorties == []


def test_un_toucher_est_traduit_par_la_table_des_zones():
    tc, sorties, pilotes = faire()
    tc.tic(0)                                  # le premier rendu : le doigt vise ce qui est affiché (D45)
    pilotes.toucher.injecter(400, 80)          # le bouton Envoyer
    pilotes.toucher.injecter(400, 170)         # Coupe
    pilotes.toucher.injecter(300, 300)         # le pied : STOP (rien de ce côté-là, GO est à droite)
    tc.tic(10)
    assert [(t, v) for t, v, _ in sorties if t != "jeu/console"] == [
        ("audio", "didier20/long.mp3"), ("animation", "move-speak"), ("audio", "stop"), ("animation", False)]
    pilotes.toucher.injecter(440, 290)         # le bouton STOP du pied
    tc.tic(50)
    assert ("jeu/console", {"cmd": "stop"}, 0) in sorties


def test_un_toucher_hors_zone_ne_fait_rien():
    tc, sorties, pilotes = faire()
    pilotes.toucher.injecter(400, 5)           # le nom du fil, à droite des onglets
    pilotes.toucher.injecter(470, 20)          # le point de liaison
    tc.tic(0)
    assert [(t, v) for t, v, _ in sorties if t != "jeu/console"] == []


def test_toucher_sim_valide_ses_entrees():
    tc, _, pilotes = faire()
    tc.toucher_sim({"x": 10, "y": 20}, 1500)
    assert pilotes.toucher.lire() == [(10, 20)]
    for faux in ({"x": 480, "y": 0}, {"x": -1, "y": 0}, {"x": 0, "y": 320}, {"x": 1.5, "y": 0},
                 {"x": True, "y": 0}, {"x": 1}, {"x": 1, "y": 2, "z": 3}, "x", None):
        assert tc.toucher_sim(faux, 1500) != "" and pilotes.toucher.lire() == []
    assert tc._refus["code"] == "toucher_illisible"


def test_le_gant_agit_par_son_nom():
    tc, sorties, pilotes = faire()
    pilotes.gant.lire = lambda: ["suivant", "stop_impro", "c_est_moi", "regard_libre"]
    tc.tic(0)
    assert [(t, v) for t, v, _ in sorties if t != "jeu/console"][:2] == [
        ("audio", "didier20/long.mp3"), ("animation", "move-speak")]
    assert [v for t, v, _ in sorties if t == "designate"] == ["on", "off"]


def test_d78_un_stop_du_gant_efface_les_autres_touches_du_meme_tic():
    """Décision 78 : STOP lu avec d'autres touches au même tic -> seul STOP agit (avant : la réplique de
    SUIVANT partait juste après, et « STOP envoyé » était écrasé au bandeau)."""
    tc, sorties, pilotes = faire()
    pilotes.gant.lire = lambda: ["stop", "suivant", "c_est_moi", "regard_libre"]
    tc.tic(0)
    assert [(t, v) for t, v, _ in sorties] == [("animation", False), ("jeu/console", {"cmd": "stop"}), ("audio", "stop")]
    assert tc.vue(0)["flash"] == "STOP envoyé"


# ---------------------------------------------------------------- l'état publié
def test_etat_cinq_temoins_et_enveloppe_valide():
    """Décision 47 (L4d-1c) : après `liaison` et `manche`, la santé de l'écran, du toucher et du gant."""
    tc, _, _ = faire()
    organes, refus = tc.etat(1500)
    assert organes == [{"nom": "liaison", "type": "temoin", "valeur": True, "sante": "ok"},
                       {"nom": "manche", "type": "temoin", "valeur": False, "sante": "ok"},
                       {"nom": "ecran", "type": "temoin", "valeur": True, "sante": "ok"},
                       {"nom": "toucher", "type": "temoin", "valeur": True, "sante": "ok"},
                       {"nom": "gant", "type": "temoin", "valeur": True, "sante": "ok"}] and refus is None
    organes, _ = tc.etat(9000)
    assert organes[0]["valeur"] is False
    tc.pilotes.manche.sante = lambda: "absent"
    assert tc.etat(9000)[0][1] == {"nom": "manche", "type": "temoin", "valeur": False, "sante": "absent"}
    tc.onglet = "conduire"
    tc.action("armer", "ecran", None, 9000)
    texte = appareils.encoder_etat("telecommande", "sim", "dev", 9000, *tc.etat(9000))
    assert appareils.decoder_etat(texte, "telecommande")["refus"] == {
        "code": "liaison_perdue", "detail": "refusé : liaison perdue", "t_ms": 9000}


@pytest.mark.parametrize("famille, sante, i", [("ecran", "erreur", 2), ("toucher", "absent", 3),
                                               ("gant", "absent", 4)])
def test_chaque_famille_a_son_temoin_et_le_diagnostic_la_nomme(famille, sante, i):
    """Décision 47 : témoin faux et santé recopiée ; diagnostics en ERROR par la règle du gabarit."""
    from theatre_gabarit.noeud import niveau_diagnostic
    tc, _, pilotes = faire()
    getattr(pilotes, famille).sante = lambda: sante
    organes, refus = tc.etat(1500)
    assert organes[i] == {"nom": famille, "type": "temoin", "valeur": False, "sante": sante}
    assert [o["sante"] for o in organes].count("ok") == 4
    assert niveau_diagnostic(organes, refus, 1500)[1] == f"{famille} {sante}"


def test_seance_illisible_efface_la_seance():
    tc, _, _ = faire()
    for brut in ("pas du json", json.dumps({"seance": "autre"}), json.dumps([1]), "12"):
        tc.seance(json.dumps({"seance": "en_cours"}), 1000)
        tc.seance(brut, 1100)
        assert tc._seance is None


# ---------------------------------------------------------------- D45 : le doigt vise la vue AFFICHÉE (décision 69)
PIED = (418, 290)                       # le bouton du pied : STOP ou GO selon l'état du jeu


def _consoles(sorties):
    return [v["cmd"] for t, v, _ in sorties if t == "jeu/console" and isinstance(v, dict) and "cmd" in v]


def test_d45_un_verrou_arrive_le_stop_vise_50_ms_apres_part_en_stop():
    """Le scénario de la revue 5 : rendu à 1000 (« Go · en route », bouton STOP rouge) ; à 1100, un
    verrou venu d'ailleurs (mot d'arrêt) change le bouton en GO dans la logique, pas encore à l'écran ;
    le doigt qui visait STOP touche à 1150 : c'est STOP qui part, jamais GO."""
    tc, sorties, pilotes = faire()
    tc.tic(1000)
    assert tc._affichee["pied"]["bouton"] == "stop"
    tc.corps(corps("david_stop_voix"), 1100)
    assert tc.vue(1150)["pied"]["bouton"] == "go"               # ce que la logique dirait maintenant
    pilotes.toucher.injecter(*PIED)
    tc.tic(1150)
    assert _consoles(sorties) == ["stop"]
    tc.tic(1200)                                                # le rendu suivant montre GO…
    assert tc._affichee["pied"]["bouton"] == "go"


def test_d45_ecran_en_erreur_seul_le_pied_agit_et_c_est_stop():
    """Écran en `erreur`, toucher `ok`, séance en attente (le pied AFFICHÉ dit GO) : un contact au pied
    envoie STOP, jamais GO (avant c-2 : `rehearsal/cmd` start puis go ; décision 69 : rien ; décision 72 :
    STOP) ; les autres contacts ne font rien."""
    tc, sorties, pilotes = faire(seance="attente")
    tc.tic(1000)
    assert tc._affichee["pied"]["bouton"] == "go"
    pilotes.ecran.sante = lambda: "erreur"
    for xy in ((300, 140), (100, 15), (400, 80)):              # GO de l'écran Prêt, onglet, Envoyer
        pilotes.toucher.injecter(*xy)
    tc.tic(1050)
    assert sorties == [] and tc.onglet == "jeu"
    pilotes.toucher.injecter(*PIED)
    tc.tic(1100)
    assert sorties == [("animation", False, 0), ("jeu/console", {"cmd": "stop"}, 0), ("audio", "stop", 0)]


@pytest.mark.parametrize("xy", [(0, 262), (479, 319), (10, 300)])
def test_d45_ecran_en_erreur_toute_la_bande_du_pied_envoie_stop(xy):
    """Décision 72 : la bande du pied (y 262 à 319), toute sa largeur, pas seulement le bouton."""
    tc, sorties, pilotes = faire()
    tc.tic(1000)
    pilotes.ecran.sante = lambda: "erreur"
    pilotes.toucher.injecter(*xy)
    tc.tic(1050)
    assert _consoles(sorties) == ["stop"]


def test_d45_ecran_en_erreur_juste_au_dessus_du_pied_rien():
    tc, sorties, pilotes = faire()
    tc.tic(1000)
    pilotes.ecran.sante = lambda: "erreur"
    pilotes.toucher.injecter(418, 261)
    tc.tic(1050)
    assert sorties == []


def test_d45_avant_le_premier_rendu_seul_le_pied_agit_et_c_est_stop():
    tc, sorties, pilotes = faire()
    pilotes.toucher.injecter(400, 80)                           # Envoyer : rien n'est encore montré
    tc.tic(0)                                                   # le toucher est lu AVANT le premier rendu
    assert sorties == []
    tc2, sorties2, pilotes2 = faire()
    pilotes2.toucher.injecter(*PIED)
    tc2.tic(0)
    assert sorties2 == [("animation", False, 0), ("jeu/console", {"cmd": "stop"}, 0), ("audio", "stop", 0)]


# ---------------------------------------------------------------- D45 : GO refusé 1 s après son apparition (décision 71)
def test_d45_go_apparu_au_pied_refuse_a_50_ms_accepte_a_1000():
    """Verrou vocal à 1100 ; le rendu de 1200 montre GO au pied pour la première fois. Le doigt qui
    visait STOP touche à 1250 : GO trop tôt, rien ne part ; à 2199 encore refusé ; à 2200 GO part.
    Les rendus de 1400 à 2000 montrent GO encore : ils ne repoussent pas l'échéance."""
    tc, sorties, pilotes = faire()
    tc.tic(1000)
    tc.corps(corps("david_stop_voix"), 1100)
    tc.tic(1200)
    assert tc._affichee["pied"]["bouton"] == "go"
    pilotes.toucher.injecter(*PIED)
    tc.tic(1250)
    assert sorties == [] and tc.vue(1250)["flash"] == "refusé : GO trop tôt, retouche dans 1 s"
    for t in range(1300, 2200, 50):
        tc.tic(t)
    pilotes.toucher.injecter(*PIED)
    tc.tic(2199)
    assert sorties == []
    pilotes.toucher.injecter(*PIED)
    tc.tic(2200)
    assert _consoles(sorties) == ["go"]


def test_d45_tuile_lance_la_seance_apparue_refusee_1_s():
    """La tuile « lance la séance » (écran Prêt) envoie le même `jeu/console` go : même règle. Premier
    rendu à 1000 (tuile et pied GO apparaissent) : refusée à 1050 et 1999, acceptée à 2000."""
    tc, sorties, pilotes = faire(seance="attente")
    tc.tic(1000)
    assert tc._affichee["ecran"] == "pret"
    for t in (1050, 1999):
        pilotes.toucher.injecter(300, 140)
        tc.tic(t)
    assert sorties == []
    pilotes.toucher.injecter(300, 140)
    tc.tic(2000)
    assert sorties == [("rehearsal/cmd", "start", 0), ("jeu/console", {"cmd": "go"}, 0)]


def test_d45_go_du_gant_n_attend_pas_l_apparition():
    """Le gant ne vise rien à l'écran : la décision 71 ne le retient pas."""
    tc, sorties, _ = faire(seance="attente")
    tc.tic(1000)
    assert tc.action("go", "gant", None, 1050) == ""
    assert ("jeu/console", {"cmd": "go"}, 0) in sorties


def test_d45_go_reapparu_quand_l_ecran_revient():
    """Écran en erreur pendant que GO apparaît : son apparition date du premier rendu où l'écran est
    `ok` (1400), pas de 1200 où rien n'était montré."""
    tc, sorties, pilotes = faire()
    tc.tic(1000)
    tc.corps(corps("david_stop_voix"), 1100)
    pilotes.ecran.sante = lambda: "erreur"
    tc.tic(1200)
    pilotes.ecran.sante = lambda: "ok"
    tc.tic(1400)
    pilotes.toucher.injecter(*PIED)
    tc.tic(2300)
    assert sorties == []
    pilotes.toucher.injecter(*PIED)
    tc.tic(2400)
    assert _consoles(sorties) == ["go"]


@pytest.mark.parametrize("seance", ["attente", "terminee", None, "en_cours"])
def test_il_suit_david_hors_seance_le_pied_offre_stop(seance):
    """Relecture du 31/12 : le pied offrait GO pendant que ses roues tournent."""
    tc, _, _ = faire(corps_cause=None, seance=seance)
    tc.corps(json.dumps({**json.loads(corps()), "suit": True}), 1000)
    assert tc.vue(1500)["pied"] == {"classe": "go", "etat": "Go", "texte": "en route", "bouton": "stop"}


# ---------------------------------------------------------------- D37 : le pied juge comme la page scène (décision 65)
def _paire(corps_age_s, seance_val, cause, marche="en_route"):
    from didier_web import paire_jeu
    topics = {}
    if corps_age_s is not None:
        topics["corps/etat"] = {"msg": json.loads(corps(cause, marche)), "age_s": corps_age_s}
    if seance_val is not None:
        topics["rehearsal/state"] = {"msg": {"seance": seance_val}, "age_s": 0.0}
    return paire_jeu.etat(topics)["allume"]


def _pied_allume(corps_age_s, seance_val, cause, marche="en_route"):
    """Le pied de la télécommande, désarmé, SANS battement (il ne le lit plus) : ce qu'il allume."""
    tc, _, _ = faire(corps_cause=None, seance=None, battement=False)
    if corps_age_s is not None:
        tc.corps(corps(cause, marche), 20000 - int(corps_age_s * 1000))
    if seance_val is not None:
        tc.seance(json.dumps({"seance": seance_val}), 0)
    return {"go": "go", "stop": "stop"}.get(tc.vue(20000)["pied"]["classe"])


CAS_PIED = [  # (âge de corps/etat en s ou None = jamais reçu, séance, cause) -> ce qui est allumé
    ((None, "en_cours", "aucune"), None),                   # aucun retour du robot
    ((10.0, "en_cours", "aucune"), None),                   # corps/etat périmé : même chose
    ((10.0, "en_cours", "david_stop_voix"), None),          # un verrou périmé ne s'allume pas
    ((1.0, None, "aucune"), None),                          # séance inconnue : pas lancée
    ((1.0, "attente", "aucune"), None),
    ((1.0, "terminee", "aucune"), None),
    ((1.0, "en_cours", "david_stop_voix"), "stop"),
    ((1.0, "en_cours", "david_stop_console"), "stop"),
    ((1.0, "en_cours", "corps_sur_verrou"), None),          # T59 : retenu par le corps sûr, ni GO ni STOP
    ((1.0, "en_cours", "corps_sur_zone"), None),
    ((10.0, "en_cours", "corps_sur_verrou"), None),         # périmé : aucun retour du robot
    ((1.0, "en_cours", "aucune"), "go"),                    # sans battement : le jeu répond, GO
    ((1.0, "en_cours", "didier_pause", "arrete"), None),    # 09/12 : arrêté par Didier, jamais GO
    ((1.0, "en_cours", "aucune", "arrete"), None),          # arrêté sans cause : GO le relance, rien d'allumé
    ((1.0, "en_cours", "aucune", "geste"), "go"),           # en plein geste : il roule
]


@pytest.mark.parametrize("cas, allume", CAS_PIED)
def test_le_pied_et_la_page_scene_allument_la_meme_chose(cas, allume):
    assert _paire(*cas) == allume
    assert _pied_allume(*cas) == allume


# ---------------------------------------------------------------- T46 : le journal de l'essai E2
def _journal():
    lignes = []
    tc, sorties, pilotes = faire()
    tc.journal = lignes.append
    return tc, sorties, pilotes, lignes


def test_t46_chaque_contact_est_journalise_pixel_zone_ecran_resultat():
    tc, _, pilotes, lignes = _journal()
    tc.tic(0)
    pilotes.toucher.injecter(400, 80)          # Envoyer
    pilotes.toucher.injecter(188, 15)          # l'onglet Conduire
    pilotes.toucher.injecter(470, 20)          # le point de liaison : hors zone
    tc.tic(10)
    pilotes.toucher.injecter(165, 120)         # Armer, sur l'écran AFFICHÉ (encore Jeu) : la liste du fil
    tc.tic(20)
    assert lignes == [
        "contact (400, 80) -> envoyer None (écran jeu, onglet jeu) : accepté",
        "contact (188, 15) -> onglet conduire (écran jeu, onglet jeu) : accepté",
        "contact (470, 20) -> hors zone (écran jeu, onglet jeu)",
        "contact (165, 120) -> envoyer None (écran jeu, onglet jeu) : accepté"]


def test_t46_un_contact_ignore_est_journalise():
    tc, _, pilotes, lignes = _journal()
    pilotes.toucher.injecter(400, 80)
    tc.tic(0)
    pilotes.ecran.sante = lambda: "erreur"
    pilotes.toucher.injecter(400, 80)
    tc.tic(10)
    pilotes.toucher.injecter(418, 290)
    tc.tic(20)
    assert lignes == ["contact (400, 80) ignoré : écran ok, aucun rendu",
                      "contact (400, 80) ignoré : écran erreur, rien de montré",
                      "contact (418, 290) -> stop au pied, écran erreur (rien de montré) : accepté"]


def test_t46_le_refus_d_un_contact_est_journalise():
    tc, _, pilotes, lignes = _journal()
    tc.action("onglet", "ecran", "conduire", 0)
    tc.tic(0)
    pilotes.toucher.injecter(165, 120)         # Armer : un seul battement (faire), refusé
    tc.tic(10)
    assert lignes == ["contact (165, 120) -> armer None (écran armer, onglet conduire) : "
                      "refusé : liaison trop faible pour armer"]


def test_t46_les_trames_du_manche_quand_elles_changent_ou_arme():
    """Toutes les positions d'un tic sur une ligne ; rien quand la position ne bouge pas, désarmé."""
    tc, _, pilotes, lignes = _journal()
    pilotes.manche.injecter(0.0, 0.0)
    tc.tic(0)
    pilotes.manche.injecter(0.0, 0.0)
    tc.tic(50)                                 # même position, désarmé : rien
    pilotes.manche.injecter(0.25, -0.5)
    pilotes.manche.injecter(0.5, -1.0)
    tc.tic(100)
    assert lignes == ["manche (+0.000, +0.000)", "manche (+0.250, -0.500) (+0.500, -1.000)"]


# ---------------------------------------------------------------- revue externe du 31/12 (constats 3.2, 3.3, 3.7, 3.10)
def test_stop_passe_seul_devant_tout_le_lot_de_contacts():
    """3.3 : STOP puis Envoyer dans le même tic relançait l'animation que STOP venait de couper."""
    tc, sorties, pilotes = faire()
    tc.tic(1000)
    for lot in ([PIED, (400, 80)], [(400, 80), PIED]):
        sorties.clear()
        for contact in lot:
            pilotes.toucher.injecter(*contact)
        tc.tic(1050)
        assert [(t, v) for t, v, _ in sorties] == [
            ("animation", False), ("jeu/console", {"cmd": "stop"}), ("audio", "stop")]


def test_une_replique_ne_part_pas_dans_la_seconde_du_stop():
    tc, sorties, _ = faire()
    tc.action("stop", "ecran", None, 1000)
    sorties.clear()
    assert tc.action("envoyer", "ecran", None, 1999) == "refusé : arrêté à l'instant, retouche dans 1 s"
    assert sorties == []
    assert tc.action("envoyer", "ecran", None, 2000) != "refusé : arrêté à l'instant, retouche dans 1 s"
    assert sorties != []


def test_un_second_contact_sur_les_tuiles_ne_choisit_pas_une_cible_jamais_montree():
    """3.2 : « Va là » ouvre la liste ; le contact suivant visait encore la tuile 1 de l'ancienne image."""
    tc, sorties, pilotes = faire()
    tc._cibles = lambda t_ms: [types.SimpleNamespace(id=str(i), nom=f"chose {i}") for i in range(3)]
    tc.action("onglet", "ecran", "ordres", 1000)
    tc.tic(1000)
    pilotes.toucher.injecter(30, 70)            # « Va là »
    pilotes.toucher.injecter(180, 70)           # « Joue avec lui », sur la même image
    tc.tic(1050)
    assert tc.sous == "cibles" and _consoles(sorties) == []
    tc.tic(1300)                                # la liste est montrée : ce qu'on y touche compte
    x, y = next((z[0] + 5, z[1] + 5) for z in ecran.zones(tc._affichee) if z[4:] == ("choisir", 1))
    pilotes.toucher.injecter(x, y)
    tc.tic(1350)
    assert [v for t, v, _ in sorties if t == "jeu/console"] == [{"cmd": "va_la", "cible": "1"}]


def test_un_catalogue_republie_entre_l_image_et_le_doigt_ne_lance_pas_une_autre_replique():
    """Relecture du 31/12 : le numéro touché valait pour l'ancienne liste."""
    def fil(*noms):
        return json.dumps({"playlists": [{"nom": "f", "repliques": [{"label": n, "audio": n + ".mp3"} for n in noms]}]})
    tc, sorties, pilotes = faire()
    tc.catalogue(fil("oeil", "bruit"), 1000)
    tc.action("onglet", "ecran", "jeu", 1000)
    tc.tic(1000)
    x, y = next((z[0] + 5, z[1] + 5) for z in ecran.zones(tc._affichee) if z[4:] == ("choisir", 1))
    tc.catalogue(fil("bruit", "oeil"), 1020)
    pilotes.toucher.injecter(x, y)
    tc.tic(1050)
    assert [t for t, _, _ in sorties if t == "audio"] == []
    tc.tic(1300)
    pilotes.toucher.injecter(x, y)
    tc.tic(1350)
    assert [v for t, v, _ in sorties if t == "audio"] == ["oeil.mp3"]


@pytest.mark.parametrize("brut", ["illisible", "[" * 100000], ids=["illisible", "imbrication"])
def test_un_corps_illisible_ne_s_affiche_pas_arrete(brut):
    """3.7 et 3.10 : INCONNU, daté de maintenant, donnait « Arrêté · GO le relance » et acceptait les ordres."""
    tc, sorties, _ = faire(corps_cause="david_stop_voix")
    tc.corps(brut, 1100)
    pied = tc.vue(1100)["pied"]
    assert (pied["texte"], pied["bouton"]) == ("aucun retour du robot", "stop")
    assert tc.action("reviens", "ecran", None, 1100) and tc.action("go", "ecran", None, 1100)
    assert _consoles(sorties) == []
    assert tc._verrou[0] == "david_stop_voix"


def test_seance_intention_et_catalogue_imbriques_ne_levent_pas():
    tc, _, _ = faire()
    for rappel in (tc.seance, tc.objets, tc.intention, tc.catalogue):
        rappel("[" * 100000, 1100)
