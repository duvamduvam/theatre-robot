"""Verdicts B1 à B7 de l'épreuve `bugs` de la fumée (machines/sim/bugs_verdicts.py, lot B2 bis),
sans ROS : un cas vert et un cas rouge pour chacun, valeurs écrites à la main.

Le bug d'essai `essai` dure 4 s, de t = 10 à t = 14 ; il joue un son de 1 s à t = 10,5.
"""
import sys
from pathlib import Path

import pytest

SIM = Path(__file__).resolve().parents[4] / "machines" / "sim"
sys.path.insert(0, str(SIM))

import bugs_verdicts as v  # noqa: E402

REPOS = {"neck": 0.9, "left_arm": 0.9, "right_arm": 0.9}
PARTI = {"neck": 30.0, "left_arm": 0.9, "right_arm": -82.0}


def releve(retour=14.3, fin=14.0, son_lance=True, corps=PARTI):
    """Un bug réussi : corps parti de 10,2 jusqu'à `retour`, visage et rubans à l'alerte jusqu'à la fin."""
    r = v.Releve()
    r.etats = [(5.0, ""), (10.0, "essai"), (fin, "")]
    pas = [9.0 + i * 0.05 for i in range(160)]                      # 9 s à 17 s, à 20 Hz
    r.joints = [(t, dict(corps) if 10.2 <= t < retour else dict(REPOS)) for t in pas]
    r.faces = [(9.0, "stop"), (10.1, "warning"), (fin, "stop")]
    r.lumieres = [(9.0, "stop"), (10.1, "color cycle"), (fin, "stop")]
    r.audios = [(10.5, "a.wav")]
    r.charges = [(10.52, "a.wav")] if son_lance else []
    r.poses = [(t, 1.0, 2.0, 90.0) for t in pas]
    return r


def test_b1_vert_et_rouge():
    assert v.b1_il_bouge(releve(), 10.0, 14.0)[0] is True
    # 8° de cou seulement : sous les 10°.
    peu = releve(corps={"neck": 8.9, "left_arm": 0.9, "right_arm": 0.9})
    assert v.b1_il_bouge(peu, 10.0, 14.0)[0] is False


def test_b2_vert():
    bon, detail = v.b2_il_fait_du_bruit(releve(), ["a.wav"], {"a.wav": 1.0}, 10.0, 14.0)
    assert bon is True, detail


@pytest.mark.parametrize("attendus, durees, motif", [
    (["a.wav", "a.wav"], {"a.wav": 1.0}, "a.wav lancé 1 fois sur 2"),   # le 2e « bzzt » avalé
    (["a.wav"], {"a.wav": 4.5}, "4.5 s de son d'affilée"),
    (["a.wav", "b.wav"], {"a.wav": 1.0, "b.wav": 1.0}, "b.wav ordonné 0 fois sur 1"),
    (["a.wav"], {}, "durée illisible"),
    ([], {}, "aucun son dans le fichier"),
])
def test_b2_rouge(attendus, durees, motif):
    bon, detail = v.b2_il_fait_du_bruit(releve(), attendus, durees, 10.0, 14.0)
    assert bon is False and motif in detail


def test_b2_rouge_son_non_lance_ou_erreur():
    assert v.b2_il_fait_du_bruit(releve(son_lance=False), ["a.wav"], {"a.wav": 1.0}, 10.0, 14.0)[0] is False
    r = releve()
    r.erreurs = [(10.52, "audio_node AudioManager play_sound: ERROR audio a.wav don't exist")]
    bon, detail = v.b2_il_fait_du_bruit(r, ["a.wav"], {"a.wav": 1.0}, 10.0, 14.0)
    assert bon is False and "don't exist" in detail


def test_son_d_affilee_de_deux_sons_qui_se_touchent():
    assert v.plus_long_son([(0.0, 3.0), (2.5, 5.0), (6.0, 7.0)]) == 5.0


def test_b3_vert_et_rouge():
    assert v.b3_il_s_eclaire(releve(), 10.0, 14.0)[0] is True
    r = releve()
    r.lumieres = [(9.0, "stop"), (10.1, "default")]                  # visage seul : rouge
    bon, detail = v.b3_il_s_eclaire(r, 10.0, 14.0)
    assert bon is False and "rubans : rien" in detail


def test_b4_vert_et_rouge():
    r = releve()
    r.roues = [(11.0, 0.0, 0.0)]
    assert v.b4_il_ne_roule_pas(r, 10.0, 14.0)[0] is True
    r.roues = [(11.0, 0.0, 0.2)]                                     # une consigne de pivot
    assert v.b4_il_ne_roule_pas(r, 10.0, 14.0)[0] is False
    r = releve()
    r.poses.append((12.0, 1.05, 2.0, 90.0))                          # 5 cm
    assert v.b4_il_ne_roule_pas(r, 10.0, 14.0)[0] is False
    r.poses = [(11.0, 1.0, 2.0, 179.0), (12.0, 1.0, 2.0, -178.0)]    # 3° de cap
    assert v.b4_il_ne_roule_pas(r, 10.0, 14.0)[0] is False
    r.poses = []
    assert v.b4_il_ne_roule_pas(r, 10.0, 14.0)[0] is False


def test_b5_vert():
    bon, detail = v.b5_il_finit_bien(releve(), "essai", 9.9, 4.0)
    assert bon is True, detail


@pytest.mark.parametrize("r, motif", [
    (releve(fin=12.5, retour=12.6), "2.5 s au lieu de 4 s"),
    (releve(retour=99.0), "neck=30°"),                               # le cou reste de travers
    (releve(retour=15.8), "pas au repos"),                           # revenu 1,8 s après : trop tard
])
def test_b5_rouge(r, motif):
    bon, detail = v.b5_il_finit_bien(r, "essai", 9.9, 4.0)
    assert bon is False and motif in detail


def test_b5_rouge_visage_reste_allume():
    r = releve()
    r.faces = [(9.0, "stop"), (10.1, "warning")]
    bon, detail = v.b5_il_finit_bien(r, "essai", 9.9, 4.0)
    assert bon is False and "visage=warning" in detail


def test_b5_un_cou_qui_ne_fait_que_passer_au_centre_n_est_pas_au_repos():
    r = releve(retour=99.0)
    r.joints = [(t, dict(REPOS) if 14.5 <= t < 14.6 else p) for t, p in r.joints]
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is False


def test_b5_sequence_de_repos():
    # Arrivée après le repos tenu : le vert reste acquis.
    r = releve()
    r.etats.append((14.8, "eye-left"))
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is True
    # Arrivée avant que le repos soit vu : non jugeable, jamais vert — même si elle recentre le cou.
    r = releve(retour=14.4)
    r.etats.append((14.2, "neck-side-to-side"))
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is None
    # Arrivée tard, le cou encore de travers : rouge, elle n'excuse rien.
    r = releve(retour=99.0)
    r.etats.append((16.5, "eye-left"))
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is False


def test_tronque_par_une_sequence_de_repos():
    r = releve()
    r.etats = [(5.0, ""), (10.0, "essai"), (11.0, "eye-left")]
    assert v.tronque(r, "essai", 9.9, 4.0) == "eye-left"
    assert v.tronque(releve(), "essai", 9.9, 4.0) is None
    court = releve(fin=11.0)                                        # fini trop tôt sans remplaçant
    assert v.tronque(court, "essai", 9.9, 4.0) is None


def coupe(retour=12.4, son_coupe=True, etats_apres=()):
    """Coupé à t = 12 : « stop » au son, corps revenu à `retour`."""
    r = releve(retour=retour, fin=12.05)
    r.etats.extend(etats_apres)
    if son_coupe:
        r.audios.append((12.02, "stop"))
    return r


def test_b6_vert():
    bon, detail = v.b6_il_se_coupe(coupe(), "essai", 9.9, 12.0)
    assert bon is True, detail


@pytest.mark.parametrize("r, motif", [
    (coupe(retour=13.3), "pas au repos en 1 s"),                     # 1,3 s : trop lent
    (coupe(son_coupe=False), "aucun « stop »"),
    (releve(fin=11.0, retour=11.1), "fini avant la coupure"),
    (v.Releve(), "il n'a pas démarré"),
])
def test_b6_rouge(r, motif):
    bon, detail = v.b6_il_se_coupe(r, "essai", 9.9, 12.0)
    assert bon is False and motif in detail


def test_b6_sequence_de_repos():
    assert v.b6_il_se_coupe(coupe(etats_apres=[(12.3, "eye-left")]), "essai", 9.9, 12.0)[0] is None
    # Le son non coupé reste un rouge, séquence de repos ou pas.
    r = coupe(son_coupe=False, etats_apres=[(12.3, "eye-left")])
    assert v.b6_il_se_coupe(r, "essai", 9.9, 12.0)[0] is False


def test_b7_vert():
    bon, detail = v.b7_il_part_seul(True, [], [], 100.0, 102.05, "tic")
    assert bon is True, detail


@pytest.mark.parametrize("args, motif", [
    ((False, [], [], 100.0, 102.0, "tic"), "pas éteint au démarrage"),
    ((True, ["tic"], [], 100.0, 102.0, "tic"), "interrupteur éteint, il sort"),
    ((True, [], ["coupure"], 100.0, 102.0, "tic"), "sous le verrou"),
    ((True, [], [], None, None, None), "aucun bug n'est sorti"),
    ((True, [], [], None, 102.0, "tic"), "sans annonce"),
    ((True, [], [], 101.8, 102.0, "tic"), "annoncé 0.2 s avant"),
])
def test_b7_rouge(args, motif):
    bon, detail = v.b7_il_part_seul(*args)
    assert bon is False and motif in detail
