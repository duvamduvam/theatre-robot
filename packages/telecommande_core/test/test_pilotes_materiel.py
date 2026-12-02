"""L4d-1c c-1 : les pilotes matériels de l'écran (spec L4 décision 52) et du toucher (décision 53),
sur périphériques FACTICES (faux_materiel.py). Valeurs gravées de la spec ; horloge injectée ;
chaque règle contrôlée par mutation (rapportée dans la PR)."""
import sys

import pytest
from PIL import Image

import faux_materiel
from faux_materiel import APPUI_HAUT_GAUCHE, COINS
from telecommande_core.pilotes import ecran_fb, toucher_evdev
from telecommande_core.pilotes.toucher_evdev import brut_vers_pixel, contacts
from vues import vues


class Horloge:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


# ---------------------------------------------------------------- écran : la conversion
@pytest.mark.parametrize("couleur, octets", [((255, 0, 0), b"\x00\xf8"), ((0, 255, 0), b"\xe0\x07"),
                                             ((0, 0, 255), b"\x1f\x00"), ((255, 255, 255), b"\xff\xff")])
def test_rgb565_petit_boutiste_grave(couleur, octets):
    donnees = ecran_fb.convertir(Image.new("RGB", (480, 320), couleur), 720, 480, 1440)
    assert donnees[:2] == octets and donnees[-2:] == octets


def test_480_x_320_agrandi_donne_691_200_octets():
    assert len(ecran_fb.convertir(Image.new("RGB", (480, 320), "black"), 720, 480, 1440)) == 691200


def test_le_pas_complete_chaque_ligne():
    donnees = ecran_fb.convertir(Image.new("RGB", (480, 320), (255, 255, 255)), 720, 480, 1448)
    assert len(donnees) == 695040 and donnees[1438:1450] == b"\xff\xff" + b"\0" * 8 + b"\xff\xff"


# ---------------------------------------------------------------- écran : le pilote
def ecran_branche(tmp_path, monkeypatch, **geometrie):
    fb, sysfs = faux_materiel.framebuffer(tmp_path, **geometrie)
    monkeypatch.setattr(ecran_fb, "SYSFS", sysfs)
    horloge = Horloge()
    pilote = ecran_fb.EcranFb(horloge)
    pilote.preparer({"ecran": {"fb": str(fb)}})
    return pilote, fb, horloge


def test_ecran_ok_ecrit_chaque_rendu_dans_le_framebuffer(tmp_path, monkeypatch):
    pilote, fb, _ = ecran_branche(tmp_path, monkeypatch)
    assert pilote.sante() == "ok"
    pilote.afficher(vues()["jeu"])
    assert fb.stat().st_size == 691200
    fb.write_bytes(b"")
    pilote.afficher(vues()["jeu"])                       # le même rendu : écrit encore
    assert fb.stat().st_size == 691200 and pilote.sante() == "ok"


@pytest.mark.parametrize("geometrie", [{"taille": "1280,720"}, {"bpp": "32", "pas": "2880"},
                                       {"taille": "720,480", "bpp": "24"}])
def test_ecran_geometrie_refusee_erreur_et_rien_d_ecrit(tmp_path, monkeypatch, geometrie):
    pilote, fb, _ = ecran_branche(tmp_path, monkeypatch, **geometrie)
    pilote.afficher(vues()["jeu"])
    assert pilote.sante() == "erreur" and fb.stat().st_size == 0


def test_ecran_sans_fichier_stride_le_pas_vaut_la_largeur(tmp_path, monkeypatch):
    pilote, fb, _ = ecran_branche(tmp_path, monkeypatch, pas=None)
    pilote.afficher(vues()["jeu"])
    assert pilote.sante() == "ok" and fb.stat().st_size == 691200


@pytest.mark.parametrize("chemin", ["", "/nulle/part/fb0"])
def test_ecran_absent_afficher_ne_leve_pas(chemin):
    pilote = ecran_fb.EcranFb(Horloge())
    pilote.preparer({"ecran": {"fb": chemin}})
    pilote.afficher(vues()["jeu"])
    assert pilote.sante() == "absent"


def test_ecran_ecriture_qui_echoue_erreur_puis_ok_au_rendu_reussi_suivant(tmp_path, monkeypatch):
    pilote, fb, horloge = ecran_branche(tmp_path, monkeypatch)
    pilote._f.close()                                    # le fichier factice fermé sous le pilote
    pilote.afficher(vues()["jeu"])
    assert pilote.sante() == "erreur"
    horloge.t += 0.999
    pilote.afficher(vues()["jeu"])                       # un essai par seconde, pas plus
    assert pilote.sante() == "erreur" and fb.stat().st_size == 0
    horloge.t += 0.001
    pilote.afficher(vues()["jeu"])
    assert pilote.sante() == "ok" and fb.stat().st_size == 691200


def test_ecran_qui_apparait_est_ouvert_a_la_seconde(tmp_path, monkeypatch):
    """Décision 45 : nouvel essai une fois par seconde, sans redémarrer le nœud."""
    fb, sysfs = faux_materiel.framebuffer(tmp_path)
    fb.unlink()
    monkeypatch.setattr(ecran_fb, "SYSFS", sysfs)
    horloge = Horloge()
    pilote = ecran_fb.EcranFb(horloge)
    pilote.preparer({"ecran": {"fb": str(fb)}})
    fb.write_bytes(b"")
    horloge.t += 0.5
    pilote.afficher(vues()["jeu"])
    assert pilote.sante() == "absent"
    horloge.t += 0.5
    pilote.afficher(vues()["jeu"])
    assert pilote.sante() == "ok" and fb.stat().st_size == 691200


# ---------------------------------------------------------------- toucher : les fonctions pures
def test_un_appui_rend_un_contact():
    assert contacts(APPUI_HAUT_GAUCHE)[0] == [(427, 599)]


def test_doigt_pose_les_abs_et_syn_qui_suivent_ne_rendent_rien_puis_un_second_appui():
    _, etat = contacts(APPUI_HAUT_GAUCHE)
    glisse, etat = contacts([(3, 0, 500, 0.05), (3, 1, 650, 0.05), (0, 0, 0, 0.05), (3, 0, 520, 0.1),
                             (0, 0, 0, 0.1)], etat)
    assert glisse == []
    releve, etat = contacts([(1, 330, 0, 0.2), (0, 0, 0, 0.2)], etat)
    assert releve == []                                  # rien au relâchement
    second, _ = contacts([(1, 330, 1, 0.5), (3, 0, 3000, 0.5), (3, 1, 3000, 0.5), (0, 0, 0, 0.5)]
                         + trois_syn(0.51, 2), etat)
    assert second == [(3000, 3000)]


def trois_syn(t_s, n=3):
    """`n` SYN_REPORT à 10 ms d'écart, position inchangée (le noyau ne réémet pas un ABS identique)."""
    return [(0, 0, 0, round(t_s + 0.010 * i, 3)) for i in range(n)]


def test_btn_touch_sans_position_connue_ne_rend_rien():
    assert contacts([(1, 330, 1, 0.0), (0, 0, 0, 0.0)])[0] == []
    assert contacts([(3, 0, 427, 0.0), (1, 330, 1, 0.0), (0, 0, 0, 0.0)])[0] == []          # ABS_Y manque


def test_la_position_inchangee_n_est_pas_reemise_le_contact_garde_la_derniere():
    """Le noyau n'émet un ABS que s'il change : un appui au même endroit n'a que BTN_TOUCH et SYN."""
    _, etat = contacts(APPUI_HAUT_GAUCHE + [(1, 330, 0, 0.2), (0, 0, 0, 0.2)])
    assert contacts([(1, 330, 1, 0.5)] + trois_syn(0.5), etat)[0] == [(426, 600)]   # la dernière position lue


@pytest.mark.parametrize("coupe", [3, 4, 6, 8])
def test_un_appui_coupe_entre_deux_lectures_compte_une_fois(coupe):
    debut, etat = contacts(APPUI_HAUT_GAUCHE[:coupe])
    fin, _ = contacts(APPUI_HAUT_GAUCHE[coupe:], etat)
    assert (debut, fin) == ([], [(427, 599)])


# ---------------------------------------------------------------- D47 (décision 70) : trois échantillons proches
# Les coins de E1, gravés dans telecommande.yaml : le contact aberrant y a été mesuré.
COINS_E1 = {"haut_gauche": (392, 689), "haut_droite": (3715, 638), "bas_droite": (3694, 3583),
            "bas_gauche": (380, 3583)}


def _appui(echantillons, t0=0.0):
    """BTN_TOUCH 1 puis un échantillon (ABS_X, ABS_Y, SYN) toutes les 10 ms."""
    evenements = [(1, 330, 1, t0)]
    for i, (x, y) in enumerate(echantillons):
        t = round(t0 + 0.010 * i, 3)
        evenements += [(3, 0, x, t), (3, 1, y, t), (0, 0, 0, t)]
    return evenements


def test_d47_le_contact_aberrant_de_e1_ne_tombe_plus_sur_conduire():
    """E1, croix (460, 20) : un premier échantillon (1991, 676) — au premier échantillon, (232, 21),
    l'onglet « Conduire » ; puis trois justes : le contact est leur médiane, sur la croix."""
    assert brut_vers_pixel(1991, 676, COINS_E1) == (232, 21)                  # ce que c-1 rendait
    (brut,), _ = contacts(_appui([(1991, 676), (3713, 640), (3716, 637), (3714, 639)]))
    assert brut == (3714, 639)
    x, y = brut_vers_pixel(*brut, COINS_E1)
    assert abs(x - 460) <= 1 and abs(y - 20) <= 1


def test_d47_deux_aberrants_puis_trois_proches():
    """Les trois derniers doivent être PROCHES : la médiane d'un mélange n'est pas un contact."""
    bruts, _ = contacts(_appui([(1991, 676), (2005, 690), (3714, 639)]))
    assert bruts == []
    bruts, _ = contacts(_appui([(1991, 676), (2005, 690), (3714, 639), (3716, 637), (3713, 640)]))
    assert bruts == [(3714, 639)]


def test_d47_proches_a_100_bruts_pres():
    assert contacts(_appui([(1000, 1000), (1100, 1000), (1050, 1100)]))[0] == [(1050, 1000)]
    assert contacts(_appui([(1000, 1000), (1101, 1000), (1050, 1050)]))[0] == []
    assert contacts(_appui([(1000, 1000), (1000, 1101), (1000, 1050)]))[0] == []


def test_d47_rien_avant_trois_echantillons_ni_au_relachement():
    """Deux échantillons puis le relâchement (BTN_TOUCH 0 et son SYN) : aucun contact."""
    assert contacts(_appui([(1000, 1000), (1001, 1001)]))[0] == []
    assert contacts(_appui([(1000, 1000), (1001, 1001)]) + [(1, 330, 0, 0.030), (0, 0, 0, 0.030)])[0] == []


def test_d47_un_seul_contact_par_appui_meme_long():
    bruts, _ = contacts(_appui([(1000, 1000)] * 12))
    assert bruts == [(1000, 1000)]


def test_d47_une_heure_qui_recule_ne_fait_pas_un_rebond():
    """Revue 5 : l'heure du noyau est l'heure système ; un recul (NTP) faisait perdre l'appui suivant."""
    _, etat = contacts(APPUI_HAUT_GAUCHE + [(1, 330, 0, 10.000), (0, 0, 0, 10.000)])
    assert contacts([(1, 330, 1, 9.000)] + trois_syn(9.0), etat)[0] == [(426, 600)]


def deux_appuis(ecart_s):
    """Appui, relâchement à 0,100 s, second appui `ecart_s` après le relâchement : (heure noyau)."""
    second = 0.100 + ecart_s
    return APPUI_HAUT_GAUCHE + [(1, 330, 0, 0.100), (0, 0, 0, 0.100), (1, 330, 1, second)] + trois_syn(second)


@pytest.mark.parametrize("ecart_s, n", [(0.040, 1), (0.059, 1), (0.060, 2), (0.080, 2)])
def test_repli_60_ms_un_appui_trop_tot_apres_un_relachement_est_un_rebond(ecart_s, n):
    """Décision 53, repli appliqué après E1 (51 contacts pour 50 appuis le 02/12) : deux contacts à
    40 ms d'un relâchement -> un ; à 80 ms -> deux ; la borne : 59 ms ignoré, 60 ms compté."""
    assert len(contacts(deux_appuis(ecart_s))[0]) == n


def test_repli_le_rebond_ignore_ne_decale_pas_l_appui_suivant():
    """Après un rebond ignoré, un vrai appui (relâchement daté du rebond + 200 ms) compte."""
    _, etat = contacts(deux_appuis(0.040) + [(1, 330, 0, 0.150), (0, 0, 0, 0.150)])
    assert contacts([(1, 330, 1, 0.350)] + trois_syn(0.350), etat)[0] == [(426, 600)]


def test_repli_un_rebond_coupe_entre_deux_lectures_reste_un_rebond():
    _, etat = contacts(APPUI_HAUT_GAUCHE + [(1, 330, 0, 0.100), (0, 0, 0, 0.100)])
    assert contacts([(1, 330, 1, 0.140)] + trois_syn(0.140), etat)[0] == []


@pytest.mark.parametrize("nom, croix", [("haut_gauche", (20, 20)), ("haut_droite", (460, 20)),
                                        ("bas_droite", (460, 300)), ("bas_gauche", (20, 300))])
def test_chaque_coin_brut_rend_sa_croix_a_un_pixel_pres(nom, croix):
    x, y = brut_vers_pixel(*COINS[nom], COINS)
    assert abs(x - croix[0]) <= 1 and abs(y - croix[1]) <= 1


def test_la_moyenne_des_coins_rend_le_centre_a_un_pixel_pres():
    x, y = brut_vers_pixel(2080, 2006, COINS)
    assert abs(x - 240) <= 1 and abs(y - 160) <= 1


@pytest.mark.parametrize("brut, pixel", [((0, 0), (0, 0)), ((4095, 4095), (479, 319)), ((4095, 0), (479, 0)),
                                         ((0, 4095), (0, 319))])
def test_un_brut_hors_des_coins_est_ramene_a_l_ecran(brut, pixel):
    x, y = brut_vers_pixel(*brut, COINS)
    assert abs(x - pixel[0]) <= 1 and abs(y - pixel[1]) <= 1 and 0 <= x <= 479 and 0 <= y <= 319


# ---------------------------------------------------------------- toucher : le pilote
CONFIG_TOUCHER = {"toucher": {"peripherique": "/faux/toucher", "coins": COINS}}


def toucher_branche(monkeypatch, branche=True):
    toucher = faux_materiel.Toucher()
    toucher.branche = branche
    monkeypatch.setitem(sys.modules, "evdev", faux_materiel.evdev({"/faux/toucher": toucher}))
    horloge = Horloge()
    pilote = toucher_evdev.ToucherEvdev(horloge)
    pilote.preparer(CONFIG_TOUCHER)
    return pilote, toucher, horloge


def test_toucher_branche_rend_le_contact_en_pixels_une_fois(monkeypatch):
    pilote, toucher, _ = toucher_branche(monkeypatch)
    assert pilote.sante() == "ok" and pilote.lire() == []
    toucher.emettre(APPUI_HAUT_GAUCHE)
    assert pilote.lire() == [(20, 20)]
    assert pilote.lire() == []


@pytest.mark.parametrize("chemin", ["", "/nulle/part"])
def test_toucher_sans_chemin_ou_introuvable_absent(monkeypatch, chemin):
    monkeypatch.setitem(sys.modules, "evdev", faux_materiel.evdev({}))
    pilote = toucher_evdev.ToucherEvdev(Horloge())
    pilote.preparer({"toucher": {"peripherique": chemin, "coins": None}})
    assert pilote.sante() == "absent" and pilote.lire() == []


def test_toucher_branche_le_rebond_ne_sort_pas_du_pilote(monkeypatch):
    """L'heure est celle du NOYAU (`timestamp()` de l'évènement), pas celle de la lecture."""
    pilote, toucher, _ = toucher_branche(monkeypatch)
    toucher.emettre(deux_appuis(0.040))
    assert pilote.lire() == [(20, 20)]
    toucher.emettre([(1, 330, 0, 0.300), (0, 0, 0, 0.300), (1, 330, 1, 0.380)] + trois_syn(0.380))
    assert pilote.lire() == [(20, 20)]


def test_toucher_qui_disparait_en_lecture_absent_liste_vide_sans_exception(monkeypatch):
    pilote, toucher, _ = toucher_branche(monkeypatch)
    toucher.emettre(APPUI_HAUT_GAUCHE[:2])
    toucher.debrancher()
    assert pilote.lire() == [] and pilote.sante() == "absent" and toucher.ouvert is False


def test_toucher_rebranche_rouvert_a_la_seconde_sans_vieil_appui(monkeypatch):
    """Décision 45 : un essai par seconde ; l'appui à moitié lu avant la perte ne ressort pas."""
    pilote, toucher, horloge = toucher_branche(monkeypatch)
    toucher.emettre([(3, 0, 427, 0.0), (3, 1, 599, 0.0), (1, 330, 1, 0.0)])
    pilote.lire()
    toucher.debrancher()
    pilote.lire()
    toucher.branche, toucher.ouvert = True, True
    horloge.t += 0.999
    assert pilote.lire() == [] and pilote.sante() == "absent"
    horloge.t += 0.001
    toucher.emettre([(0, 0, 0, 0.0)])                         # le SYN de l'ancien appui : rien
    assert pilote.lire() == [] and pilote.sante() == "ok"
    toucher.emettre([(1, 330, 1, 0.0), (3, 0, 3752, 0.0), (3, 1, 3572, 0.0)] + trois_syn(0.0))
    assert pilote.lire() == [(460, 300)]


def test_toucher_branche_apres_le_demarrage(monkeypatch):
    pilote, toucher, horloge = toucher_branche(monkeypatch, branche=False)
    assert pilote.sante() == "absent"
    toucher.branche = True
    horloge.t += 1.0
    pilote.lire()
    assert pilote.sante() == "ok"
