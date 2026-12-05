"""T56 (décision de David du 05/12) : l'accusé du STOP lu sur `corps/etat`, dit par la COULEUR du bouton
STOP du pied — rouge au repos, clignote (rouge / éteint) tant qu'aucun accusé n'est arrivé, gris une
fois accusé et jusqu'à ce que Didier reparte. Valeurs GRAVÉES, horloge injectée, bornes à leur limite ;
contrôlé par mutation (rapportée dans la PR). Les messages publiés par le STOP ne changent pas
(test_logique, test_roues)."""
import json

from PIL import Image

from telecommande_core import ecran, logique
from theatre_contrats import corps_etat
from vues import vues
from test_logique import corps, faire, sans_jeu


def _stop(tc, t_ms, origine="ecran"):
    assert tc.action("stop", origine, None, t_ms) == ""


def test_valeurs_gravees():
    assert corps_etat.CAUSES_ACCUSE_STOP == ("david_stop_console", "david_stop_voix", "david_route_off",
                                            "corps_sur_verrou")
    assert logique.CLIGNOTE_MS == 500
    assert logique.STOP_NON_RECU == "STOP non reçu · retente"


def test_rouge_au_repos():
    tc, _, _ = faire()
    assert tc.vue(1500)["stop_bouton"] == "rouge"


def test_touche_il_clignote_par_demi_seconde_sans_limite():
    tc, _, _ = faire()
    _stop(tc, 1500)
    assert [tc.vue(t)["stop_bouton"] for t in (1500, 1999, 2000, 2499, 2500)] == \
        ["rouge", "rouge", "eteint", "eteint", "rouge"]
    assert tc.vue(61500)["stop_bouton"] == "rouge" and tc.vue(62000)["stop_bouton"] == "eteint"


def test_le_bandeau_dit_non_recu_apres_trois_secondes():
    """« STOP envoyé » (2,5 s), puis rien jusqu'à 3,000 s, puis STOP_NON_RECU tant qu'il clignote."""
    tc, _, _ = faire()
    _stop(tc, 1500)
    assert tc.vue(3999)["flash"] == "STOP envoyé"
    assert tc.vue(4500)["flash"] == ""
    assert tc.vue(4501)["flash"] == "STOP non reçu · retente"
    assert tc.vue(61500)["flash"] == "STOP non reçu · retente"


def test_un_bandeau_plus_recent_passe_devant_deux_secondes_et_demie():
    tc, _, _ = faire()
    _stop(tc, 1500)
    tc.action("bug", "gant", None, 5000)
    assert tc.vue(7499)["flash"] == "problème noté"
    assert tc.vue(7500)["flash"] == "STOP non reçu · retente"


def test_accuse_par_un_verrou_de_david_le_pied_passe_a_go():
    """Le pied remplace STOP par GO (décision 65, inchangée) : le gris est calculé mais ne se voit pas."""
    tc, _, _ = faire()
    _stop(tc, 1500)
    tc.corps(corps("david_stop_console", "arrete"), 1600)
    vue = tc.vue(2000)
    assert vue["pied"] == {"classe": "stop", "etat": "Stop", "texte": "console · 20:31", "bouton": "go"}
    assert vue["stop_bouton"] == "gris" and vue["flash"] == "STOP envoyé"
    assert tc.vue(4601)["flash"] == ""                  # accusé : jamais « non reçu »


def test_chaque_verrou_accuse():
    for cause in ("david_stop_console", "david_stop_voix", "david_route_off", "corps_sur_verrou"):
        tc, _, _ = faire()
        _stop(tc, 1500)
        tc.corps(corps(cause, "arrete"), 1600)
        assert tc.vue(2000)["stop_bouton"] == "gris", cause


def test_un_etat_qui_laisse_avancer_n_accuse_pas():
    """En route, pause de Didier, zone du corps sûr (il repart dès qu'elle le laisse), séance pas lancée."""
    for cause, marche in (("aucune", "en_route"), ("didier_pause", "arrete"), ("corps_sur_zone", "empeche"),
                          ("seance_non_lancee", "arrete"), ("aucune", "empeche")):
        tc, _, _ = faire()
        _stop(tc, 1500)
        tc.corps(corps(cause, marche), 1600)
        assert tc.vue(2000)["stop_bouton"] == "eteint", cause


def test_un_verrou_recu_avant_le_toucher_n_accuse_pas():
    """corps_sur_verrou déjà là (le pied montre STOP) : seul un corps/etat reçu APRÈS le toucher compte."""
    tc, _, _ = faire(corps_cause="corps_sur_verrou")       # reçu à 1000
    _stop(tc, 1500)
    assert tc.vue(2000)["stop_bouton"] == "eteint"
    tc.corps(corps("corps_sur_verrou", "empeche"), 2100)   # la republication suivante : l'accusé
    assert tc.vue(2100)["stop_bouton"] == "gris"


def test_gris_jusqu_a_ce_que_didier_reparte():
    tc, _, _ = faire()
    _stop(tc, 1500)
    tc.corps(corps("corps_sur_verrou", "empeche"), 1600)
    tc.corps(corps("corps_sur_verrou", "empeche"), 3600)   # republié : toujours gris
    assert tc.vue(3700)["stop_bouton"] == "gris" and tc.vue(3700)["pied"]["bouton"] == "stop"
    tc.corps(corps(), 3800)                                # il repart : rouge
    assert tc.vue(3900)["stop_bouton"] == "rouge"
    tc.corps(corps("corps_sur_verrou", "empeche"), 4000)   # sans nouveau STOP : rouge
    assert tc.vue(4100)["stop_bouton"] == "rouge"


def test_gris_redevient_rouge_quand_le_jeu_ne_repond_plus():
    tc, _, _ = faire()
    _stop(tc, 1500)
    tc.corps(corps("corps_sur_verrou", "empeche"), 1600)
    assert tc.vue(4600)["stop_bouton"] == "gris"
    assert tc.vue(4601)["stop_bouton"] == "rouge"


def test_jeu_absent_au_toucher_aucun_accuse():
    tc, _, _ = sans_jeu()
    assert tc.vue(1500)["pied"]["bouton"] == "stop"
    _stop(tc, 1500)
    tc.corps(corps("david_stop_console", "arrete"), 1600)
    tc.seance(json.dumps({"seance": "en_cours"}), 1600)
    tc.corps(corps(), 1700)                                # le pied revient à STOP : il clignote encore
    assert tc.vue(2000)["stop_bouton"] == "eteint"
    assert tc.vue(4501)["flash"] == "STOP non reçu · retente"


def test_jeu_perdu_au_toucher_aucun_accuse():
    tc, _, _ = faire()                                     # corps/etat à 1000 : perdu à 4001
    _stop(tc, 4001)
    tc.corps(corps("corps_sur_verrou", "empeche"), 4100)
    assert tc.vue(4501)["stop_bouton"] == "eteint"
    tc2, _, _ = faire()
    _stop(tc2, 4000)                                       # encore ok à 4000 : l'accusé compte
    tc2.corps(corps("corps_sur_verrou", "empeche"), 4100)
    assert tc2.vue(4501)["stop_bouton"] == "gris"


def test_pied_deja_a_go_aucun_cycle():
    """Didier déjà arrêté par David, STOP du gant : rien ne change (aucun cycle ouvert)."""
    tc, _, _ = faire(corps_cause="david_stop_console")
    _stop(tc, 1500, "gant")
    tc.corps(corps(), 1600)                                # GO : le pied revient à STOP
    assert tc.vue(2000)["stop_bouton"] == "rouge"


def test_manche_arme_le_stop_ouvre_le_cycle():
    tc, _, pilotes = faire()
    tc.onglet = "conduire"
    for t in (1100, 1200):
        tc.battement(t)
    pilotes.manche.injecter(0.0, 0.0)
    tc.tic(1200)
    assert tc.action("armer", "ecran", None, 1200) == "" and tc.vue(1200)["pied"]["classe"] == "manuel"
    _stop(tc, 1500)
    assert tc.vue(2000)["stop_bouton"] == "eteint"


def test_un_nouveau_stop_relance_le_cycle():
    tc, _, _ = faire()
    _stop(tc, 1500)
    tc.corps(corps("corps_sur_verrou", "empeche"), 1600)
    assert tc.vue(2900)["stop_bouton"] == "gris"
    _stop(tc, 3000)
    assert tc.vue(3000)["stop_bouton"] == "rouge" and tc.vue(3500)["stop_bouton"] == "eteint"
    assert tc.vue(6001)["flash"] == "STOP non reçu · retente"


def test_eteindre_passe_par_le_stop_et_ouvre_le_cycle():
    tc, _, _ = faire()
    tc.onglet, tc.sous = "reglages", "eteindre"
    assert tc.action("eteindre", "ecran", None, 1500) == ""
    assert tc.vue(2000)["stop_bouton"] == "eteint"


# ---------------------------------------------------------------- le dessin
BOUTON = (360, 316)        # un pixel du bouton du pied, hors du mot


def test_le_bouton_stop_rouge_eteint_gris():
    vue = vues()["jeu"]
    assert vue["pied"]["bouton"] == "stop"
    attendu = {"rouge": (216, 31, 38), "eteint": (28, 22, 23), "gris": (93, 84, 79)}
    for valeur, couleur in attendu.items():
        assert ecran.rendre(dict(vue, stop_bouton=valeur)).getpixel(BOUTON) == couleur, valeur


def test_le_mot_stop_se_lit_dans_chaque_etat():
    """Le mot reste lisible : clair sur rouge et gris, rouge sur le fond éteint."""
    vue = vues()["jeu"]
    for valeur, encre in (("rouge", (255, 255, 255)), ("eteint", (216, 31, 38)), ("gris", (244, 237, 226))):
        image = ecran.rendre(dict(vue, stop_bouton=valeur))
        couleurs = {c for _, c in image.crop((356, 262, 480, 320)).getcolors(maxcolors=124 * 58)}
        assert encre in couleurs, valeur


def test_un_pied_a_go_ignore_la_couleur_du_stop():
    vue = vues()["stop"]
    assert vue["pied"]["bouton"] == "go"
    images = [ecran.rendre(dict(vue, stop_bouton=v)).tobytes() for v in ("rouge", "eteint", "gris")]
    assert images[0] == images[1] == images[2]
    assert Image.frombytes("RGB", (480, 320), images[0]).getpixel(BOUTON) == (70, 209, 127)
