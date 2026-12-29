"""Le rendu et la table des zones (spec L4 §5) : une image de référence par écran de la maquette qui
est dans L4a et L4b (10), plus la confirmation « Éteindre » (L4d-1c c-3, décision 58) et les deux des boutons du gant (décision 79 : 13), comparée AU PIXEL PRÈS ; la table des zones gravée, et testée contre ces images.
Les références sont dans test/references/ (regénérées par `python3 test/vues.py`, relues à l'œil)."""
import itertools

import pytest
from PIL import Image, ImageChops

from telecommande_core import ecran
from vues import REFERENCES, vues

NOMS = ("jeu", "pret", "ordres", "cibles", "stop", "reglages", "fils", "eteindre", "boutons", "appui", "armer",
        "conduite", "coupe")
VUES = vues()
PIED_ET_ONGLETS = [(0, 0, 60, 34, "onglet", "jeu"), (60, 0, 140, 34, "onglet", "ordres"),
                   (140, 0, 236, 34, "onglet", "conduire"), (236, 0, 336, 34, "onglet", "reglages")]


def test_les_treize_ecrans():
    assert set(VUES) == set(NOMS) and len(VUES) == 13


@pytest.mark.parametrize("nom", NOMS)
def test_image_de_reference_au_pixel_pres(nom):
    obtenue = ecran.rendre(VUES[nom])
    attendue = Image.open(REFERENCES / f"{nom}.png").convert("RGB")
    assert obtenue.size == attendue.size == (480, 320) and obtenue.mode == "RGB"
    assert obtenue.tobytes() == attendue.tobytes(), f"{nom} : le dessin a changé (python3 test/vues.py, relire à l'œil)"


def test_les_treize_references_sont_toutes_differentes():
    octets = {n: Image.open(REFERENCES / f"{n}.png").convert("RGB").tobytes() for n in NOMS}
    assert len(set(octets.values())) == 13


def test_le_rendu_est_pur():
    assert ecran.rendre(VUES["jeu"]).tobytes() == ecran.rendre(VUES["jeu"]).tobytes()


def test_le_point_de_liaison_et_l_onglet_allume_se_voient():
    ok, perdu = ecran.rendre(VUES["jeu"]), ecran.rendre(VUES["coupe"])
    assert ok.getpixel((467, 17)) == (70, 209, 127) and perdu.getpixel((467, 17)) == (216, 31, 38)
    assert ok.getpixel((5, 5)) == (251, 139, 36) and ok.getpixel((100, 5)) == (23, 18, 19)      # Jeu allumé, Ordres non


# ---------------------------------------------------------------- la réplique en cours sur 2 lignes
def _replique(texte):
    return ecran._lignes(texte, ecran._police("sans", 27, 800), 264)      # la largeur de la ligne courante


def test_la_replique_en_cours_passe_a_la_ligne_au_mot():
    assert _replique("c'est quoi ce merdier") == ["c'est quoi ce", "merdier"]
    assert _replique("motivation long") == ["motivation long"]            # elle tient : une seule ligne
    assert _replique("") == []


def test_au_dela_de_deux_lignes_l_ellipse_clot_la_deuxieme():
    assert _replique("la réplique vraiment très longue qui ne tient jamais sur deux lignes de toute façon") == [
        "la réplique vraiment", "très longue qui ne…"]
    assert _replique("superlongmotsansespaceaucun_pourvoirletronquage_xxxxxxx suite") == ["superlongmotsan…", "suite"]


def test_la_deuxieme_ligne_de_la_replique_est_dessinee():
    """Dans la référence « jeu », la ligne courante (y 74 à 150) a du texte clair sur ses DEUX lignes."""
    image = Image.open(REFERENCES / "jeu.png").convert("RGB")
    for y0, y1 in ((84, 104), (113, 139)):
        couleurs = {c: n for n, c in image.crop((50, y0, 320, y1)).getcolors(maxcolors=480 * 320)}
        assert couleurs.get((255, 246, 232), 0) > 100, (y0, y1)


# ---------------------------------------------------------------- la table des zones
def test_zones_de_l_ecran_jeu_gravees():
    assert ecran.zones(VUES["jeu"]) == PIED_ET_ONGLETS + [
        (356, 262, 480, 320, "stop", None),
        (10, 38, 322, 72, "choisir", 1), (10, 74, 322, 150, "envoyer", None), (10, 152, 322, 186, "choisir", 3),
        (10, 188, 322, 222, "choisir", 4), (10, 224, 322, 258, "choisir", 5),
        (330, 40, 472, 136, "envoyer", None), (330, 142, 472, 196, "coupe", None),
        (330, 202, 398, 256, "haut", None), (404, 202, 472, 256, "bas", None)]


def test_zones_de_l_ecran_ordres_gravees():
    assert ecran.zones(VUES["ordres"]) == PIED_ET_ONGLETS + [
        (356, 262, 480, 320, "stop", None),
        (10, 42, 158, 144, "choisir", 0), (166, 42, 314, 144, "choisir", 1), (322, 42, 470, 144, "choisir", 2),
        (10, 152, 158, 254, "choisir", 3), (166, 152, 314, 254, "choisir", 4), (322, 152, 470, 254, "choisir", 5)]


def test_zones_armer_et_conduite_gravees():
    """Armer : le gros bouton ; conduite (manche armé) : « Lâcher » à droite, STOP au pied."""
    assert ecran.zones(VUES["armer"])[4:] == [(356, 262, 480, 320, "stop", None), (35, 68, 295, 178, "armer", None)]
    assert ecran.zones(VUES["conduite"])[4:] == [(356, 262, 480, 320, "stop", None),
                                                 (330, 40, 472, 256, "lacher", None)]


def test_armer_n_est_jamais_sous_lacher():
    """Un second contact sur « Lâcher » tombe sur l'écran suivant : jamais sur « Armer » (relecture L4b)."""
    (ax0, ay0, ax1, ay1, *_), = [z for z in ecran.zones(VUES["armer"]) if z[4] == "armer"]
    (lx0, ly0, lx1, ly1, *_), = [z for z in ecran.zones(VUES["conduite"]) if z[4] == "lacher"]
    assert ax1 <= lx0 or lx1 <= ax0 or ay1 <= ly0 or ly1 <= ay0


def test_zones_reglages_et_eteindre_gravees():
    """Réglages : cinq lignes, la 4e ouvre la confirmation (décision 40), la 5e les boutons du gant (79) ; la confirmation : « Retour »
    et « Éteindre » côte à côte, en bas du corps (relecture adverse de c-3)."""
    assert ecran.zones(VUES["reglages"])[4:] == [
        (356, 262, 480, 320, "stop", None), (10, 40, 470, 74, "choisir", 0), (10, 76, 470, 110, "choisir", 1),
        (10, 112, 470, 146, "choisir", 2), (10, 148, 470, 182, "choisir", 3),
        (10, 184, 470, 218, "choisir", 4)]
    assert ecran.zones(VUES["eteindre"])[4:] == [(356, 262, 480, 320, "stop", None),
                                                 (64, 220, 234, 256, "retour", None),
                                                 (246, 220, 416, 256, "eteindre", None)]


def test_zones_des_boutons_du_gant_gravees():
    """Décision 79 : neuf actions et « Retour » ; l'attente : « Retour » et « Aucun »."""
    assert ecran.zones(VUES["boutons"])[4:] == [
        (356, 262, 480, 320, "stop", None),
        (10, 40, 236, 76, "reassigner", "stop"), (244, 40, 470, 76, "reassigner", "suivant"),
        (10, 78, 236, 114, "reassigner", "c_est_moi"), (244, 78, 470, 114, "reassigner", "regard_libre"),
        (10, 116, 236, 152, "reassigner", "stop_impro"), (244, 116, 470, 152, "reassigner", "coupe"),
        (10, 154, 236, 190, "reassigner", "haut"), (244, 154, 470, 190, "reassigner", "bas"),
        (10, 192, 236, 228, "reassigner", "bug"), (244, 192, 470, 228, "retour", None)]
    assert ecran.zones(VUES["appui"])[4:] == [(356, 262, 480, 320, "stop", None),
                                              (10, 192, 236, 256, "retour", None),
                                              (244, 192, 470, 256, "liberer", None)]


def test_aucun_n_est_sous_aucune_action_du_gant():
    """Un second contact sur une action de la liste ne lui retire jamais son bouton."""
    (ax0, ay0, ax1, ay1, *_), = [z for z in ecran.zones(VUES["appui"]) if z[4] == "liberer"]
    actions = [z for z in ecran.zones(VUES["boutons"]) if z[4] == "reassigner"]
    assert len(actions) == 9
    for x0, y0, x1, y1, *_ in actions:
        assert ax1 <= x0 or x1 <= ax0 or ay1 <= y0 or y1 <= ay0, (x0, y0, x1, y1)


@pytest.mark.parametrize("nom", NOMS)
def test_la_pastille_sim_est_sur_chaque_ecran_hors_de_toute_zone(nom):
    """T219 : la même télécommande conduit la sim ou le vrai robot. Rien d'autre que l'en-tête, à droite des
    onglets, ne change : ni le STOP, ni une zone, ni le point de liaison."""
    sans, avec = ecran.rendre(VUES[nom]), ecran.rendre({**VUES[nom], "sim": True})
    assert (53, 182, 255) not in {c for _, c in sans.getcolors(maxcolors=480 * 320)}
    assert avec.getpixel((345, 7)) == avec.getpixel((392, 27)) == (53, 182, 255)
    assert ecran.zones({**VUES[nom], "sim": True}) == ecran.zones(VUES[nom])
    x0, y0, x1, y1 = ImageChops.difference(sans, avec).getbbox()
    assert 336 <= x0 and 0 <= y0 and x1 <= 457 and y1 <= 34


def test_pastille_en_domaine_43_seulement():
    from telecommande_core import logique
    from telecommande_core.pilotes import sim
    from vues import CONFIG
    dit = {d: logique.Telecommande(sim.fabrique(CONFIG), CONFIG, None, domaine=d).vue(0)["sim"]
           for d in ("43", "42", "0", "", None)}
    assert dit == {"43": True, "42": False, "0": False, "": False, None: False}


def test_le_bandeau_se_voit_aussi_sur_l_ecran_pret():
    """L'écran du démarrage : la table du gant refusée s'y dit, entière."""
    image = ecran.rendre({**VUES["pret"], "flash": "gant : réglage perdu, boutons d'origine"})
    assert image.getpixel((15, 235)) == (251, 139, 36)
    assert ecran._tronque("gant : réglage perdu, boutons d'origine", ecran._police("sans", 15, 700), 290) == (
        "gant : réglage perdu, boutons d'origine")          # 290 px : l'écran Jeu, le plus étroit


def test_les_consignes_de_l_attente_tiennent():
    police = ecran._police("sans", 21, 700)
    for texte in ("Appuie DEUX FOIS sur le même bouton", "Appuie sur le bouton du gant", "Bouton 10 : relâche, attends",
                  "Bouton 10 : appuie ENCORE", "Le gant ne répond plus", "Gant débranché"):
        assert police.getlength(texte) <= 460


def test_eteindre_n_est_sous_aucune_ligne_de_reglages():
    """Décision 40 (leçon de Lâcher / Armer) et relecture adverse de c-3 : un contact de plus sur
    N'IMPORTE QUELLE ligne de Réglages (une rafale sur Vitesse ou Luminosité) ne tombe jamais sur
    « Éteindre »."""
    (ex0, ey0, ex1, ey1, *_), = [z for z in ecran.zones(VUES["eteindre"]) if z[4] == "eteindre"]
    lignes = [z for z in ecran.zones(VUES["reglages"]) if z[4] == "choisir"]
    assert len(lignes) == 5
    for lx0, ly0, lx1, ly1, *_ in lignes:
        assert ex1 <= lx0 or lx1 <= ex0 or ey1 <= ly0 or ly1 <= ey0, (lx0, ly0, lx1, ly1)


def test_le_pied_manuel_est_ambre():
    image = Image.open(REFERENCES / "conduite.png").convert("RGB")
    assert image.getpixel((5, 316)) == (251, 139, 36) and image.getpixel((476, 316)) == (216, 31, 38)


def test_zones_pret_et_coupe_gravees():
    """« coupe » : l'écran Conduire pendant une coupure (décision 64 : plus de voile, l'écran reste
    touchable ; « Armer » y est refusé par la logique, `liaison_perdue`)."""
    assert ecran.zones(VUES["pret"])[4:] == [(356, 262, 480, 320, "go", None), (194, 46, 468, 250, "go", None)]
    assert ecran.zones(VUES["coupe"])[4:] == [(356, 262, 480, 320, "stop", None), (35, 68, 295, 178, "armer", None)]
    assert VUES["coupe"]["corps"]["textes"][2] == "liaison perdue : pas de conduite"


@pytest.mark.parametrize("nom, nombre", [("jeu", 14), ("pret", 6), ("ordres", 11), ("cibles", 11), ("stop", 11),
                                         ("reglages", 10), ("fils", 11), ("eteindre", 7), ("boutons", 15), ("appui", 7), ("armer", 6), ("conduite", 6),
                                         ("coupe", 6)])
def test_nombre_de_zones_par_ecran(nom, nombre):
    assert len(ecran.zones(VUES[nom])) == nombre


@pytest.mark.parametrize("nom", NOMS)
def test_zones_dans_l_ecran_sans_recouvrement(nom):
    z = ecran.zones(VUES[nom])
    for x0, y0, x1, y1, *_ in z:
        assert 0 <= x0 < x1 <= 480 and 0 <= y0 < y1 <= 320
    for a, b in itertools.combinations(z, 2):
        assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)


@pytest.mark.parametrize("nom", NOMS)
def test_chaque_zone_recouvre_quelque_chose_de_dessine(nom):
    """Une zone touchable vide sur l'image = la table et le dessin ne disent plus la même chose."""
    image = Image.open(REFERENCES / f"{nom}.png").convert("RGB")
    for x0, y0, x1, y1, action, arg in ecran.zones(VUES[nom]):
        couleurs = image.crop((x0, y0, x1, y1)).getcolors(maxcolors=480 * 320)
        assert len(couleurs) > 1, (nom, action, arg)


def test_le_toucher_au_centre_d_une_tuile_donne_son_action():
    for i in range(6):
        x0, y0, x1, y1, *_ = ecran.zones(VUES["ordres"])[5 + i]
        assert ecran.zone_touchee(VUES["ordres"], (x0 + x1) // 2, (y0 + y1) // 2) == ("choisir", i)
    assert ecran.zone_touchee(VUES["ordres"], 400, 5) is None                  # le nom du fil : rien
    assert ecran.zone_touchee(VUES["ordres"], 161, 100) is None                # l'écart entre deux tuiles
    assert ecran.zone_touchee(VUES["ordres"], 100, 5) == ("onglet", "ordres")
    assert ecran.zone_touchee(VUES["pret"], 479, 319) == ("go", None)
    assert ecran.zone_touchee(VUES["pret"], 480, 319) is None


def test_la_liste_compacte_fait_tenir_huit_rangees():
    """7 fils + « Retour » : rangées de 25 px dans les 228 du corps (6 rangées au plus à pleine hauteur)."""
    assert ecran._compact(6) == (34, 36, 19)
    h, pas, police = ecran._compact(8)
    assert (h, pas, police) == (25, 27, 16)
    rangees = ecran._rangees(7)
    assert len(rangees) == 8 and rangees[-1][1] <= ecran.CORPS_Y1
