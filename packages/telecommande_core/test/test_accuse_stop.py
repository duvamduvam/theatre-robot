"""T56 (décisions de David du 05/12) : l'accusé du STOP lu sur `jeu/intention` (son `verrou`, le
verrou de David), dit par la COULEUR du bouton STOP du pied — rouge au repos, clignote (rouge /
éteint) tant que l'accusé n'est pas arrivé, gris une fois accusé et jusqu'à ce que Didier reparte.
Cycle ouvert seulement pied à STOP et jeu `ok`, après les envois ; fermé par GO ou un nouveau STOP.
Valeurs GRAVÉES, horloge injectée, bornes à leur limite ; contrôlé par mutation (rapportée dans la
PR). Les messages publiés par le STOP ne changent pas (test_logique, test_roues, et ici leur ordre)."""
import json

from PIL import Image

from telecommande_core import ecran, logique
from vues import vues
from test_logique import corps, faire, sans_jeu


def intention(verrou):
    return json.dumps({"action": "attendre", "cible": None, "pourquoi": "", "t_ms": 0, "fin_prevue_ms": None,
                       "reste_ms": None, "verrou": verrou, "jauges": {}})


def _stop(tc, t_ms, origine="ecran"):
    assert tc.action("stop", origine, None, t_ms) == ""


def test_valeurs_gravees():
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
    tc.corps(corps(), 61000)                               # le jeu vit, rien n'accuse
    assert tc.vue(61500)["stop_bouton"] == "rouge" and tc.vue(62000)["stop_bouton"] == "eteint"


def test_la_phase_part_du_stop_meme_hors_multiple_d_une_periode():
    """T72 : STOP à 1750 ms (2 × 1750 = 7 demi-périodes : le mutant `t_ms + _stop_ms` y inverse la
    phase) ; rouge la première demi-seconde, puis éteint, à la milliseconde."""
    tc, _, _ = faire()
    _stop(tc, 1750)
    assert [tc.vue(t)["stop_bouton"] for t in (1750, 2249, 2250, 2749, 2750, 3249, 3250)] == \
        ["rouge", "rouge", "eteint", "eteint", "rouge", "rouge", "eteint"]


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


def test_accuse_par_l_intention_le_pied_passe_a_go():
    """Le pied remplace STOP par GO (décision 65, inchangée) : le gris est calculé mais ne se voit pas."""
    tc, _, _ = faire()
    _stop(tc, 1500)
    tc.intention(intention(True), 1550)
    tc.corps(corps("david_stop_console", "arrete"), 1600)
    vue = tc.vue(2000)
    assert vue["pied"] == {"classe": "stop", "etat": "Stop", "texte": "console · 20:31", "bouton": "go"}
    assert vue["stop_bouton"] == "gris" and vue["flash"] == "STOP envoyé"
    assert tc.vue(4501)["flash"] == ""                     # accusé : jamais « non reçu »


def test_l_etat_du_corps_n_accuse_pas():
    """C2/C3 de la relecture : corps/etat dit le corps, pas la réception du STOP (zone, verrou du corps
    sûr d'un jeu relancé) ; seule l'intention accuse."""
    for cause, marche in (("corps_sur_zone", "empeche"), ("corps_sur_verrou", "empeche"),
                          ("david_stop_console", "arrete")):
        tc, _, _ = faire()
        _stop(tc, 1500)
        tc.corps(corps(cause, marche), 1600)
        assert tc.vue(2000)["stop_bouton"] == "eteint", cause


def test_sous_la_zone_du_corps_sur_l_intention_accuse():
    tc, _, _ = faire(corps_cause="corps_sur_zone")
    _stop(tc, 1500)
    tc.intention(intention(True), 1600)
    assert tc.vue(2000)["stop_bouton"] == "gris" and tc.vue(2000)["pied"]["bouton"] == "stop"


def test_une_intention_sans_verrou_ou_illisible_n_accuse_pas():
    for brut in (intention(False), intention(None), intention("console"), intention(1), "pas du json", "[]"):
        tc, _, _ = faire()
        _stop(tc, 1500)
        tc.intention(brut, 1600)
        assert tc.vue(2000)["stop_bouton"] == "eteint", brut


def test_une_intention_d_avant_le_stop_n_accuse_pas():
    tc, _, _ = faire(corps_cause="corps_sur_zone")
    tc.intention(intention(True), 1400)                    # traitée AVANT le STOP
    _stop(tc, 1500)
    assert tc.vue(2000)["stop_bouton"] == "eteint"


def test_gris_jusqu_a_ce_que_didier_reparte():
    tc, _, _ = faire(corps_cause="corps_sur_zone")
    _stop(tc, 1500)
    tc.intention(intention(True), 1600)
    tc.intention(intention(True), 2100)                    # republiée : toujours gris
    assert tc.vue(2200)["stop_bouton"] == "gris"
    tc.intention(intention(None), 2300)                    # illisible : ne lève rien
    assert tc.vue(2400)["stop_bouton"] == "gris"
    tc.intention(intention(False), 2500)                   # verrou levé : rouge
    assert tc.vue(2600)["stop_bouton"] == "rouge"
    tc.intention(intention(True), 2700)                    # sans nouveau STOP : rouge
    assert tc.vue(2800)["stop_bouton"] == "rouge"


def test_gris_redevient_rouge_quand_le_jeu_ne_repond_plus():
    tc, _, _ = faire(corps_cause="corps_sur_zone")        # corps/etat à 1000 : perdu à 4001
    _stop(tc, 1500)
    tc.intention(intention(True), 1600)
    assert tc.vue(4000)["stop_bouton"] == "gris"
    assert tc.vue(4001)["stop_bouton"] == "rouge"
    tc.corps(corps("corps_sur_zone", "empeche"), 4100)     # le jeu revient : gris
    assert tc.vue(4200)["stop_bouton"] == "gris"


def test_jeu_absent_au_toucher_aucun_cycle():
    """C1 : vrai robot sans didier_jeu, ou mode dégradé sans corps/etat : le STOP reste rouge."""
    tc, sorties, _ = sans_jeu()
    assert tc.vue(1500)["pied"]["bouton"] == "stop"
    _stop(tc, 1500)
    assert [t for t, _, _ in sorties] == ["animation", "jeu/console", "audio"]
    assert [tc.vue(t)["stop_bouton"] for t in (2000, 2500, 3600000)] == ["rouge"] * 3
    assert tc.vue(3600000)["flash"] == ""
    tc.intention(intention(True), 3600001)
    assert tc.vue(3600002)["stop_bouton"] == "rouge"


def test_jeu_perdu_au_toucher_aucun_cycle_a_la_milliseconde():
    tc, _, _ = faire()                                     # corps/etat à 1000 : ok jusqu'à 4000
    _stop(tc, 4001)
    assert tc.vue(4501)["stop_bouton"] == "rouge"
    tc2, _, _ = faire()
    _stop(tc2, 4000)
    assert tc2.vue(4500)["stop_bouton"] == "eteint"


def test_pied_deja_a_go_aucun_cycle():
    """Didier déjà arrêté par David, STOP du gant : rien ne change (aucun cycle ouvert)."""
    tc, _, _ = faire(corps_cause="david_stop_console")
    _stop(tc, 1500, "gant")
    tc.corps(corps(), 1600)                                # le pied revient à STOP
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


def test_go_ferme_le_cycle():
    """C4 : GO envoyé (écran ou gant), plus d'alarme ; un GO refusé ne ferme rien."""
    for origine in ("ecran", "gant"):
        tc, sorties, _ = faire()
        _stop(tc, 1500)
        assert tc.action("go", origine, None, 2000) != ""          # anti-rebond : refusé
        assert tc.vue(2000)["stop_bouton"] == "eteint"
        assert tc.action("go", origine, None, 2500) == ""
        assert sorties[-1][:2] == ("jeu/console", {"cmd": "go"})
        assert tc.vue(3000)["stop_bouton"] == "rouge" and tc.vue(4999)["flash"] == "GO envoyé"
        assert tc.vue(5001)["flash"] == ""                          # plus de « non reçu »


def test_go_ferme_aussi_le_gris():
    tc, _, _ = faire(corps_cause="corps_sur_zone")
    _stop(tc, 1500)
    tc.intention(intention(True), 1600)
    assert tc.action("go", "gant", None, 2600) == ""
    tc.intention(intention(True), 2700)
    assert tc.vue(2800)["stop_bouton"] == "rouge"


def test_un_nouveau_stop_relance_le_cycle():
    tc, _, _ = faire(corps_cause="corps_sur_zone")
    _stop(tc, 1500)
    tc.intention(intention(True), 1600)
    assert tc.vue(2900)["stop_bouton"] == "gris"
    _stop(tc, 3000)
    assert tc.vue(3000)["stop_bouton"] == "rouge" and tc.vue(3500)["stop_bouton"] == "eteint"
    tc.corps(corps("corps_sur_zone", "empeche"), 5000)
    assert tc.vue(6001)["flash"] == "STOP non reçu · retente"


def test_un_nouveau_stop_pied_a_go_ferme_le_cycle():
    tc, _, _ = faire()
    _stop(tc, 1500)
    tc.corps(corps("david_stop_voix", "arrete"), 1600)    # le pied passe à GO, sans accusé
    _stop(tc, 2000, "gant")
    tc.corps(corps(), 2100)                                # le pied revient à STOP
    # 2200 : l'ancien cycle (ouvert à 1500) y serait dans sa demi-période éteinte.
    assert [tc.vue(t)["stop_bouton"] for t in (2200, 2500, 4501)] == ["rouge"] * 3
    assert tc.vue(4501)["flash"] == ""


def test_retente_dans_le_vide_ne_ferme_pas_le_cycle():
    """N1 (seconde relecture) : jeu mort, STOP à 2000 (jeu encore ok jusqu'à 4000), retente à 5500
    (jeu perdu) : il clignote encore, sur le cycle de 2000, et le bandeau dit « non reçu »."""
    tc, sorties, _ = faire()
    _stop(tc, 2000)
    _stop(tc, 5500)
    assert [t for t, _, _ in sorties] == ["animation", "jeu/console", "audio"] * 2
    assert tc.vue(5500)["flash"] == "STOP non reçu · retente"
    assert [tc.vue(t)["stop_bouton"] for t in (5500, 6000, 6499)] == ["eteint", "rouge", "rouge"]
    assert tc.vue(8001)["flash"] == "STOP non reçu · retente"


def test_retente_dans_le_vide_avant_trois_secondes_dit_envoye():
    tc, _, _ = faire()
    _stop(tc, 3000)
    _stop(tc, 4500)                                        # jeu perdu à 4001 ; 1,5 s après le premier
    assert tc.vue(4500)["flash"] == "STOP envoyé"
    assert [tc.vue(t)["stop_bouton"] for t in (4500, 5000)] == ["eteint", "rouge"]   # le cycle de 3000
    assert tc.vue(6999)["flash"] == "STOP envoyé" and tc.vue(7000)["flash"] == "STOP non reçu · retente"


def test_sans_jeu_et_sans_cycle_un_stop_ne_change_rien():
    tc, _, _ = faire()
    _stop(tc, 5000)                                        # jeu perdu à 4001
    assert tc.vue(5000)["flash"] == "STOP envoyé" and tc.vue(5500)["stop_bouton"] == "rouge"


def test_manche_arme_sous_verrou_de_david_aucun_cycle():
    """N3 (seconde relecture) : le pied est lu APRÈS le désarmement. Armé, il montre STOP (« Manuel ») ;
    désarmé sous un verrou de David déjà posé, il montre GO : aucun cycle."""
    tc, _, pilotes = faire(corps_cause="david_stop_console")
    tc.onglet = "conduire"
    for t in (1100, 1200):
        tc.battement(t)
    pilotes.manche.injecter(0.0, 0.0)
    tc.tic(1200)
    assert tc.action("armer", "ecran", None, 1200) == "" and tc.vue(1200)["pied"]["bouton"] == "stop"
    _stop(tc, 1500)
    assert tc.vue(1500)["pied"]["bouton"] == "go"
    tc.corps(corps(), 1600)                                # GO d'ailleurs : le pied revient à STOP
    assert tc.vue(2000)["stop_bouton"] == "rouge" and tc.vue(5000)["flash"] == ""


def test_eteindre_passe_par_le_stop_et_ouvre_le_cycle():
    tc, _, _ = faire()
    tc.onglet, tc.sous = "reglages", "eteindre"
    assert tc.action("eteindre", "ecran", None, 1500) == ""
    assert tc.vue(2000)["stop_bouton"] == "eteint"


def test_r1_les_envois_partent_avant_l_accuse_et_malgre_une_erreur():
    """Relecture R1 : `_pied` qui lève (cause de verrou sans son heure) n'empêche aucun envoi ; le STOP
    est accepté, l'erreur journalisée, le bouton reste rouge."""
    tc, sorties, _ = faire(corps_cause="david_stop_console")
    journal = []
    tc.journal = journal.append
    tc._verrou = ("", "")
    assert tc.action("stop", "gant", None, 1500) == ""
    assert [(t, v) for t, v, _ in sorties] == [("animation", False), ("jeu/console", {"cmd": "stop"}), ("audio", "stop")]
    assert journal == ["accusé du STOP non suivi : KeyError('')"]
    assert tc._stop is None                                # (vue() lèverait aussi : état forgé)


def test_r1_le_pied_est_lu_apres_les_envois():
    tc, sorties, _ = faire()
    vus = []
    pied = tc._pied
    tc._pied = lambda t: vus.append(len(sorties)) or pied(t)
    _stop(tc, 1500)
    assert vus == [3]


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
