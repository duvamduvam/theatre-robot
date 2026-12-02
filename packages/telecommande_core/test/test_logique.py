"""Geste G4 : les règles de la télécommande (README § Comportement), valeurs GRAVÉES, horloge
injectée, bornes à leur limite. Chaque règle clé est contrôlée par mutation (rapportée dans la PR).
L'attendu est écrit EN DUR : jamais recalculé avec la fonction testée.
"""
import json

import pytest

from telecommande_core import logique
from telecommande_core.pilotes import sim
from theatre_contrats import appareils, corps_etat, objets

CONFIG = {"ecran": {"png": ""}, "rendu_ms": 200,
          "manche": {"modele": "boitier", "lineaire_max": 0.25, "angulaire_max": 1.0}}
FILS = [
    {"nom": "didier20_bis", "repliques": [
        {"label": "motivation long", "audio": "didier20/long.mp3", "animation": "move-speak", "duration": 5000},
        {"label": "lacrimosa", "audio": "didier20/lacrimosa.mp3", "duration": 9000},
        {"label": "oeil", "animation": "eye-left"},
        {"label": "bruit", "audio": "didier20/bruit.mp3"}]},
    {"nom": "pub1", "repliques": [{"label": "voulez vous finir", "audio": "pub1/v.mp3", "duration": 5000}]},
]


def corps(cause="aucune", marche="en_route"):
    return json.dumps({"v": 1, "t_ms": 0, "marche": marche, "cause": cause, "qui_relance": None,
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


def test_liaison_absente_rien_ne_part_sauf_stop_et_coupe():
    """T2 : jamais aucun battement = refus `liaison_absente` partout, sans voile ; STOP et Coupe partent."""
    tc, sorties, _ = sans_liaison()
    vue = tc.vue(1500)
    assert vue["ecran"] == "jeu" and vue["lien_ok"] is False
    assert vue["pied"] == {"classe": "liaison", "etat": "Liaison", "texte": "aucun retour du robot",
                           "bouton": "stop"}
    assert tc.action("envoyer", "ecran", None, 1500) == "refusé : aucun retour du robot"
    assert tc._refus["code"] == "liaison_absente"
    assert tc.action("go", "ecran", None, 1500) == "refusé : aucun retour du robot"
    assert tc.action("bug", "gant", None, 1500) == "refusé : aucun retour du robot"
    assert tc.action("c_est_moi", "gant", None, 1500) == "refusé : aucun retour du robot"
    assert tc.action("regard_libre", "gant", None, 1500) == "refusé : aucun retour du robot"
    tc.onglet = "ordres"
    assert tc.action("choisir", "ecran", 1, 1500) == "refusé : aucun retour du robot"
    tc.onglet = "reglages"
    assert tc.action("choisir", "ecran", 2, 1500) == "refusé : aucun retour du robot"
    assert sorties == []
    tc.action("coupe", "ecran", None, 1500)
    tc.action("stop", "ecran", None, 1500)
    assert [t for t, _, _ in sorties] == ["audio", "animation", "animation", "jeu/console"]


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


def test_liaison_perdue_voile_et_rien_ne_part():
    tc, sorties, _ = faire()
    tc.corps(corps(), 2500)                         # le jeu répond encore ; le battement s'est tu
    vue = tc.vue(2500)
    assert vue["ecran"] == "voile" and vue["lien_ok"] is False
    assert vue["corps"]["titre"] == "Liaison perdue"
    assert vue["pied"] == {"classe": "liaison", "etat": "Liaison", "texte": "perdue · rien ne part",
                           "bouton": "stop"}
    assert tc.action("envoyer", "ecran", None, 2500) == "pas parti : liaison perdue"
    assert tc.action("go", "ecran", None, 2500) == "refusé : liaison perdue"
    assert tc.action("choisir", "ecran", 1, 2500) == "pas parti : liaison perdue"   # un item du fil = envoyer
    tc.onglet = "ordres"
    assert tc.action("choisir", "ecran", 1, 2500) == "refusé : liaison perdue"
    assert sorties == []
    tc.action("stop", "ecran", None, 2500)          # STOP reste toujours possible
    assert len(sorties) == 2


def test_la_liaison_revient_avec_le_battement():
    tc, _, _ = faire()
    assert tc.vue(2500)["ecran"] == "voile"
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
    assert tc.vue(1500)["pied"]["classe"] == "go"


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
    assert sorties == [("animation", False, 0), ("jeu/console", {"cmd": "stop"}, 0)]
    assert [(t, v) for t, v, _ in sorties] == scene_stop_commands(True)


def test_stop_part_meme_sans_jeu_ni_liaison():
    for tc, t in (sans_jeu() and (sans_jeu()[0], 10 ** 6), (faire()[0], 10 ** 6)):
        sorties = []
        tc.publier = lambda topic, v, d=0: sorties.append((topic, v))
        tc.action("stop", "ecran", None, t)
        assert sorties == [("animation", False), ("jeu/console", {"cmd": "stop"})]


def test_go_lance_la_seance_en_attente_puis_go():
    tc, sorties, _ = faire(seance="attente")
    assert tc.action("go", "ecran", None, 1500) == ""
    assert sorties == [("rehearsal/cmd", "start", 0), ("jeu/console", {"cmd": "go"}, 0)]
    assert tc.vue(1600)["flash"] == "séance lancée"


@pytest.mark.parametrize("seance", ["en_cours", "terminee", None])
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


def tableau(*noms, t_ms=1000):
    return objets.encoder([objets.Objet(id=f"{n}-1", nom=n) for n in noms], None, t_ms)


def test_va_la_cibles_depuis_scene_objets():
    tc, sorties, _ = faire()
    tc.objets(tableau("banc", "grue", "flaque"), 1100)
    tc.onglet = "ordres"
    assert tc.vue(1500)["corps"]["tuiles"][0] == {"label": "Va là", "sous": "banc, grue, flaque", "grise": False}
    assert tc.action("choisir", "ecran", 0, 1500) == "" and tc.sous == "cibles"
    assert tc.vue(1500)["ecran"] == "cibles"
    assert tc.vue(1500)["corps"]["lignes"] == [{"label": "Va là : banc", "val": ""},
                                               {"label": "Va là : grue", "val": ""},
                                               {"label": "Va là : flaque", "val": ""}]
    assert tc.action("choisir", "ecran", 1, 1500) == "" and tc.sous is None
    assert sorties == [("jeu/console", {"cmd": "va_la", "cible": "grue-1"}, 0)]
    assert tc.vue(1600)["flash"] == "Va là : grue"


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
    assert tc._refus_ordre(9000) == ("liaison_perdue", "refusé : liaison perdue")          # avant tout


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


def test_bug_sans_jeu_part_et_liaison_perdue_ne_part_pas():
    tc, sorties, _ = sans_jeu()
    assert tc.action("bug", "gant", None, 1500) == ""
    assert [t for t, _, _ in sorties] == ["ticket"]
    tc, sorties, _ = faire()
    assert tc.action("bug", "gant", None, 4001) == "pas parti : liaison perdue"
    assert sorties == [] and tc._refus["code"] == "liaison_perdue"


def test_stop_impro_sans_effet_et_action_inconnue():
    tc, sorties, _ = faire()
    assert tc.action("stop_impro", "gant", None, 1500) == "" and sorties == []
    assert tc.action("moi", "gant", None, 1500) == "moi"
    assert tc._refus["code"] == "action_inconnue"
    assert tc.action("_a_stop", "gant", None, 1500) == "_a_stop" and sorties == []


def test_c_est_moi_et_regard_libre_publient_designate():
    """Touches du gant (décidé le 29/11) : `designate` « on » puis « off », sans autre message ; elles
    ne se disent que sur le fil de l'écran (bandeau), jamais refusées sans liaison (rien ne part)."""
    tc, sorties, _ = faire()
    assert tc.action("c_est_moi", "gant", None, 1500) == "" and sorties == [("designate", "on", 0)]
    assert tc.vue(1500)["flash"] == "c'est moi"
    assert tc.action("regard_libre", "gant", None, 1600) == "" and sorties[1:] == [("designate", "off", 0)]
    assert tc.vue(1600)["flash"] == "regard libre"
    sorties.clear()
    assert tc.action("c_est_moi", "gant", None, 9000) == "pas parti : liaison perdue" and sorties == []
    assert tc._refus["code"] == "liaison_perdue"
    tc2, sorties2, _ = sans_jeu()                      # pas de jeu : le suivi reste joignable
    assert tc2.action("c_est_moi", "gant", None, 1500) == "" and sorties2 == [("designate", "on", 0)]


def test_onglets_et_reglages():
    tc, _, _ = faire()
    assert tc.action("onglet", "ecran", "conduire", 1500) == "" and tc.vue(1500)["ecran"] == "armer"
    assert tc.action("onglet", "ecran", "maison", 1500) == "maison"
    tc.action("onglet", "ecran", "reglages", 1500)
    assert tc.vue(1500)["corps"]["lignes"] == [{"label": "Fil", "val": "didier20_bis >"},
                                               {"label": "Vitesse manuelle", "val": "60 %"},
                                               {"label": "Luminosité du visage", "val": "—"}]
    for attendu in (80, 100, 20, 40, 60):
        tc.action("choisir", "ecran", 1, 1500)
        assert tc.vitesse == attendu
    tc.action("choisir", "ecran", 2, 1500)
    assert tc.lumiere == 80 and tc.vitesse == 60
    assert tc.vue(1500)["corps"]["lignes"][2] == {"label": "Luminosité du visage", "val": "80 %"}


def test_luminosite_refusee_l_ecran_reste_sur_le_tiret():
    """T14 (décision 43) : le robot ne publie pas sa luminosité ; rien n'est parti, l'écran montre « — »."""
    tc, sorties, _ = faire()
    tc.action("onglet", "ecran", "reglages", 1500)
    assert tc.action("choisir", "ecran", 2, 4001) == "pas parti : liaison perdue" and sorties == []
    assert tc.vue(1500)["corps"]["lignes"][2] == {"label": "Luminosité du visage", "val": "—"}


def test_la_luminosite_part_sur_robot_lights_et_rien_liaison_perdue():
    """T8 (L4c) : le contrat existant `robot_lights` {"brightness"} ; 100 % = 0,3 (ancienne réglette)."""
    tc, sorties, _ = faire()
    tc.action("onglet", "ecran", "reglages", 1500)
    for _ in range(5):
        tc.action("choisir", "ecran", 2, 1500)
    assert sorties == [("robot_lights", {"brightness": 0.24}, 0), ("robot_lights", {"brightness": 0.3}, 0),
                       ("robot_lights", {"brightness": 0.06}, 0), ("robot_lights", {"brightness": 0.12}, 0),
                       ("robot_lights", {"brightness": 0.18}, 0)]
    assert tc.action("choisir", "ecran", 2, 4001) == "pas parti : liaison perdue"
    assert tc.lumiere == 60 and len(sorties) == 5
    tc.action("choisir", "ecran", 1, 4001)                  # la vitesse est locale : aucun envoi
    assert len(sorties) == 5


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
    pilotes.toucher.injecter(400, 80)          # le bouton Envoyer
    pilotes.toucher.injecter(400, 170)         # Coupe
    pilotes.toucher.injecter(300, 300)         # le pied : STOP (rien de ce côté-là, GO est à droite)
    tc.tic(0)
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
    pilotes.gant.lire = lambda: ["suivant", "stop_impro", "stop", "c_est_moi", "regard_libre"]
    tc.tic(0)
    assert [(t, v) for t, v, _ in sorties if t != "jeu/console"][:2] == [
        ("audio", "didier20/long.mp3"), ("animation", "move-speak")]
    assert ("jeu/console", {"cmd": "stop"}, 0) in sorties
    assert [v for t, v, _ in sorties if t == "designate"] == ["on", "off"]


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
