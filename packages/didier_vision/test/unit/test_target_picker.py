"""Tests de didier_vision/tracking/target_picker.py — logique PURE, aucune caméra ni
mediapipe requis (le module cible n'importe que dataclasses/typing en tête).

QUOI : ce fichier n'importe QUE didier_vision.tracking.target_picker — volontairement
       PAS didier_vision.tracking.detector (qui n'a pas besoin de mediapipe non plus
       en tête de module, mais le découplage est plus propre et documente
       l'intention : TargetPicker fonctionne avec n'importe quel objet
       duck-typé x1/y1/x2/y2/score, pas seulement detector.Detection).
       `.venv/bin/pytest -q` doit rester vert SANS mediapipe/opencv installés.
"""
from collections import namedtuple

import pytest

from didier_vision.tracking.target_picker import TargetPicker

# Stub minimal de détection (duck-typing : seuls x1/y1/x2/y2/score sont lus
# par TargetPicker, cf. target_picker.py). Named tuple plutôt que la vraie
# dataclass Detection : garde ce test totalement indépendant de detector.py.
Det = namedtuple("Det", "x1 y1 x2 y2 score")

IMG_W = 100.0
IMG_H = 100.0


def _det(x1, y1, x2, y2, score=0.9):
    return Det(x1, y1, x2, y2, score)


# --------------------------------------------------------------------------
# Mapping bbox -> azimut/élévation, y compris les bords de l'image.
# --------------------------------------------------------------------------

def test_bbox_centered_maps_to_zero_azimuth_and_elevation():
    picker = TargetPicker()
    result = picker.update([_det(45, 45, 55, 55, score=0.8)], IMG_W, IMG_H)
    assert result is not None
    azimuth, elevation, confidence, height = result
    assert azimuth == pytest.approx(0.0)
    assert elevation == pytest.approx(0.0)
    assert confidence == pytest.approx(0.8)
    assert height == pytest.approx(0.1)  # boîte de 10 px de haut / image de 100


def test_bbox_at_left_edge_maps_to_azimuth_minus_one():
    # Boîte collée au bord GAUCHE de l'image (x1=x2=0, cas dégénéré mais
    # valide) -> azimut = -1 (bord gauche vu de la caméra, cf. contrat).
    picker = TargetPicker()
    azimuth, _, _, _ = picker.update([_det(0, 45, 0, 55)], IMG_W, IMG_H)
    assert azimuth == pytest.approx(-1.0)


def test_bbox_at_right_edge_maps_to_azimuth_plus_one():
    # Boîte collée au bord DROIT (x1=x2=largeur image) -> azimut = +1, SANS
    # mirroring (contrat ARCHITECTURE.md : +1 = bord droit VU DE LA CAMÉRA).
    picker = TargetPicker()
    azimuth, _, _, _ = picker.update([_det(IMG_W, 45, IMG_W, 55)], IMG_W, IMG_H)
    assert azimuth == pytest.approx(1.0)


def test_bbox_at_top_maps_to_elevation_plus_one():
    picker = TargetPicker()
    _, elevation, _, _ = picker.update([_det(45, 0, 55, 0)], IMG_W, IMG_H)
    assert elevation == pytest.approx(1.0)


def test_bbox_at_bottom_maps_to_elevation_minus_one():
    picker = TargetPicker()
    _, elevation, _, _ = picker.update([_det(45, IMG_H, 55, IMG_H)], IMG_W, IMG_H)
    assert elevation == pytest.approx(-1.0)


# --------------------------------------------------------------------------
# Lissage exponentiel (EMA).
# --------------------------------------------------------------------------

def test_first_measurement_after_reset_is_not_smoothed():
    # Après un reset (état initial ou perte de cible), la première mesure doit
    # être la valeur BRUTE, pas mélangée à un état inexistant (pas de ramping
    # artificiel depuis 0 quand une personne apparaît sur le bord de l'image).
    picker = TargetPicker(ema_alpha=0.4)
    azimuth, _, _, _ = picker.update([_det(0, 45, 20, 55)], IMG_W, IMG_H)  # centre x=10 -> azimut -0.8
    assert azimuth == pytest.approx(-0.8)


def test_ema_smooths_toward_new_value_without_jumping_to_it():
    picker = TargetPicker(ema_alpha=0.4)
    # Frame 1 : centre x=25 -> azimut brut -0.5.
    az1, _, _, _ = picker.update([_det(20, 45, 30, 55)], IMG_W, IMG_H)
    assert az1 == pytest.approx(-0.5)
    # Frame 2 : la même personne s'est déplacée, centre x=75 -> azimut brut +0.5.
    az2, _, _, _ = picker.update([_det(70, 45, 80, 55)], IMG_W, IMG_H)
    # EMA attendu : 0.4*0.5 + 0.6*(-0.5) = -0.1 — ni la valeur brute (+0.5),
    # ni la valeur précédente (-0.5) : preuve que le lissage a bien lieu.
    assert az2 == pytest.approx(-0.1)
    assert az2 != pytest.approx(0.5)


# --------------------------------------------------------------------------
# Reset de l'état quand la cible est perdue.
# --------------------------------------------------------------------------

def test_no_detections_returns_none_and_resets_state():
    picker = TargetPicker(ema_alpha=0.4)
    picker.update([_det(20, 45, 30, 55)], IMG_W, IMG_H)  # azimut -0.5, établit un état

    result = picker.update([], IMG_W, IMG_H)  # personne perdue

    assert result is None


def test_next_person_after_loss_starts_fresh_not_blended_with_ghost():
    # Sans reset, la prochaine personne détectée hériterait d'un lissage EMA
    # qui n'a rien à voir avec elle (fantôme de la personne précédente).
    picker = TargetPicker(ema_alpha=0.4)
    picker.update([_det(20, 45, 30, 55)], IMG_W, IMG_H)  # personne A, azimut -0.5
    assert picker.update([], IMG_W, IMG_H) is None  # A disparaît

    # Personne B apparaît à l'opposé de l'image (azimut brut +0.5) : si l'état
    # n'avait pas été réinitialisé, le résultat serait mélangé à -0.5 (comme
    # dans test_ema_smooths_toward_new_value_without_jumping_to_it : -0.1).
    azimuth, _, _, _ = picker.update([_det(70, 45, 80, 55)], IMG_W, IMG_H)
    assert azimuth == pytest.approx(0.5)


# --------------------------------------------------------------------------
# Adhérence à la cible précédente (évite de sauter d'une personne à l'autre).
# --------------------------------------------------------------------------

def test_adherence_prefers_detection_close_to_previous_target():
    # Bonus fort et alpha=1 (pas de lissage) pour un calcul déterministe :
    # ce test vérifie la logique d'adhérence isolément de l'EMA.
    picker = TargetPicker(ema_alpha=1.0, adherence_radius=0.3, adherence_bonus=3.0)

    # Frame 1 : une seule personne, au centre (azimut 0) -> établit la cible.
    picker.update([_det(45, 45, 55, 55, score=0.5)], IMG_W, IMG_H)

    # Frame 2 : deux détections de même score.
    #   A : proche de la cible précédente (azimut 0), petite boîte (aire 200 -> ratio 0.02)
    #       poids brut = 0.02*0.5 = 0.01 ; avec bonus d'adhérence (distance 0 <= 0.3) : 0.01*3 = 0.03
    #   B : loin de la cible précédente (azimut 0.7), boîte plus grande (aire 500 -> ratio 0.05)
    #       poids brut = 0.05*0.5 = 0.025 ; pas de bonus (distance 0.7 > 0.3)
    # Sans adhérence, B (0.025) l'emporterait sur A (0.01) malgré la même
    # confiance — c'est précisément ce que l'adhérence doit empêcher ici :
    # avec le bonus, A (0.03) l'emporte sur B (0.025).
    det_a_near_previous = _det(40, 45, 60, 55, score=0.5)  # centre x=50 -> azimut 0
    det_b_far_bigger = _det(70, 40, 95, 60, score=0.5)     # centre x=82.5 -> azimut 0.65

    azimuth, _, _, _ = picker.update([det_a_near_previous, det_b_far_bigger], IMG_W, IMG_H)

    assert azimuth == pytest.approx(0.0)  # A choisie, pas B (0.65)


# --------------------------------------------------------------------------
# Hauteur de silhouette (proxy de distance pour le suivi roues, 2026-07-11).
# --------------------------------------------------------------------------

def test_height_ratio_proche_et_loin():
    # Personne PROCHE : boîte qui remplit presque l'image en hauteur.
    picker = TargetPicker()
    target = picker.update([_det(40, 5, 60, 95)], IMG_W, IMG_H)
    assert target.height == pytest.approx(0.9)

    # Personne LOIN : petite silhouette (nouveau picker : pas de lissage hérité).
    picker = TargetPicker()
    target = picker.update([_det(45, 40, 55, 60)], IMG_W, IMG_H)
    assert target.height == pytest.approx(0.2)


def test_height_est_lissee_par_ema_comme_l_azimut():
    picker = TargetPicker(ema_alpha=0.4)
    t1 = picker.update([_det(40, 10, 60, 90)], IMG_W, IMG_H)  # hauteur brute 0.8
    assert t1.height == pytest.approx(0.8)  # 1re mesure : brute (pas de ramping depuis 0)
    t2 = picker.update([_det(40, 30, 60, 70)], IMG_W, IMG_H)  # hauteur brute 0.4
    # EMA : 0.4*0.4 + 0.6*0.8 = 0.64 — ni brute ni précédente.
    assert t2.height == pytest.approx(0.64)


def test_height_bornee_boite_aberrante():
    # y2 < y1 (boîte inversée) -> 0, pas de valeur négative qui ferait
    # reculer le robot sur une détection corrompue.
    picker = TargetPicker()
    target = picker.update([_det(40, 80, 60, 20)], IMG_W, IMG_H)
    assert target.height == pytest.approx(0.0)


# --------------------------------------------------------------------------
# Désignation par bouton (2026-09-14, cf. étude identification-acteur).
# --------------------------------------------------------------------------

def test_designate_choisit_la_plus_centree_pas_la_plus_grosse():
    # Une détection GROSSE mais décentrée, une PETITE mais bien centrée :
    # sans désignation area_ratio*score ferait gagner la grosse (cf. non-
    # régression plus bas) ; désignée, seule la centration compte.
    picker = TargetPicker()
    picker.designate()
    grosse_decentree = _det(60, 10, 95, 90, score=0.9)  # centre x=77.5 -> azimut 0.55, très grande
    petite_centree = _det(45, 45, 55, 55, score=0.3)    # centre x=50 -> azimut 0.0, petite
    azimuth, _, _, _ = picker.update([grosse_decentree, petite_centree], IMG_W, IMG_H)
    assert azimuth == pytest.approx(0.0)


def test_designation_pending_retombe_sur_designated_apres_choix():
    # Après le premier update() qui arme la désignation, l'état interne doit
    # être passé en "verrouillé" (pas encore testé ci-dessus via l'API
    # publique) — vérifié indirectement : une frame suivante avec une
    # personne plus grosse ailleurs ne doit PAS voler la cible (cf. test
    # suivant, qui couvre ce même point plus explicitement).
    picker = TargetPicker()
    picker.designate()
    picker.update([_det(45, 45, 55, 55, score=0.3)], IMG_W, IMG_H)  # verrouille sur azimut 0
    assert picker._designated is True
    assert picker._designation_pending is False


def test_apres_designation_une_personne_plus_grosse_ne_vole_pas_la_cible():
    # ema_alpha=1.0 (pas de lissage) : calcul déterministe sur la 2e frame,
    # même raison que test_adherence_prefers_detection_close_to_previous_target.
    picker = TargetPicker(ema_alpha=1.0, designated_radius=0.3)
    picker.designate()
    # Verrouille sur la personne centrée (azimut 0).
    picker.update([_det(45, 45, 55, 55, score=0.3)], IMG_W, IMG_H)

    # Frame suivante : la cible désignée bouge un peu (toujours dans la
    # fenêtre), une personne BEAUCOUP plus grosse apparaît loin (hors fenêtre).
    cible_toujours_proche = _det(42, 45, 52, 55, score=0.2)  # centre x=47 -> azimut -0.06
    grosse_intruse = _det(70, 5, 95, 95, score=0.9)          # centre x=82.5 -> azimut 0.65, énorme
    azimuth, _, _, _ = picker.update([cible_toujours_proche, grosse_intruse], IMG_W, IMG_H)
    assert azimuth == pytest.approx(-0.06)


def test_designation_survit_a_une_frame_vide_puis_reacquiert():
    picker = TargetPicker(designated_radius=0.3)
    picker.designate()
    picker.update([_det(45, 45, 55, 55, score=0.3)], IMG_W, IMG_H)  # verrouille sur azimut 0

    # Frame sans aucune détection : David momentanément hors champ/masqué.
    assert picker.update([], IMG_W, IMG_H) is None
    # La désignation ne doit PAS avoir disparu.
    assert picker._designated is True

    # David revient près du même azimut -> ré-acquis.
    azimuth, _, _, _ = picker.update([_det(43, 45, 53, 55, score=0.3)], IMG_W, IMG_H)
    assert azimuth == pytest.approx(-0.04)


def test_personne_loin_de_l_azimut_memorise_n_est_pas_reacquise():
    picker = TargetPicker(designated_radius=0.3)
    picker.designate()
    picker.update([_det(45, 45, 55, 55, score=0.3)], IMG_W, IMG_H)  # verrouille sur azimut 0

    # Une seule détection cette frame, LOIN de l'azimut mémorisé (écart 0.7 > 0.3).
    loin = _det(90, 45, 100, 55, score=0.9)  # centre x=95 -> azimut 0.9
    assert picker.update([loin], IMG_W, IMG_H) is None
    # La désignation reste en place pour une éventuelle ré-acquisition ultérieure.
    assert picker._designated is True


def test_release_restaure_le_comportement_historique():
    # ema_alpha=1.0 : même raison que ci-dessus, calcul déterministe sur la
    # 2e frame (celle qui suit release()).
    picker = TargetPicker(ema_alpha=1.0)
    picker.designate()
    picker.update([_det(45, 45, 55, 55, score=0.3)], IMG_W, IMG_H)  # verrouille

    picker.release()
    assert picker._designated is False
    assert picker._designation_pending is False

    # Comportement historique restauré : la GROSSE boîte doit maintenant
    # gagner (area_ratio*score), même si elle est décentrée.
    grosse_decentree = _det(60, 10, 95, 90, score=0.9)
    petite_centree = _det(45, 45, 55, 55, score=0.3)
    azimuth, _, _, _ = picker.update([grosse_decentree, petite_centree], IMG_W, IMG_H)
    assert azimuth == pytest.approx(0.55)


def test_sans_designation_comportement_identique_a_avant():
    # Non-régression explicite : un TargetPicker jamais désigné (donc jamais
    # passé par designate()/release()) se comporte EXACTEMENT comme avant
    # cette fonctionnalité — même cas que test_designate_choisit_la_plus_
    # centree_pas_la_plus_grosse, mais SANS désignation : c'est cette fois la
    # GROSSE boîte décentrée qui doit gagner (area_ratio*score), preuve que
    # le régime (c) n'a pas changé.
    picker = TargetPicker()
    grosse_decentree = _det(60, 10, 95, 90, score=0.9)  # centre x=77.5 -> azimut 0.55, très grande
    petite_centree = _det(45, 45, 55, 55, score=0.3)    # centre x=50 -> azimut 0.0, petite
    azimuth, _, _, _ = picker.update([grosse_decentree, petite_centree], IMG_W, IMG_H)
    assert azimuth == pytest.approx(0.55)


# --------------------------------------------------------------------------
# Désignation à un azimut (T241 : le suiveur dit où est David).
# --------------------------------------------------------------------------

PASSANT = _det(45, 10, 55, 90)       # azimut 0, le plus centré
DAVID = _det(57.5, 30, 67.5, 70)     # azimut +0,25


def test_designe_a_l_azimut_de_david_pas_le_passant_plus_centre():
    picker = TargetPicker(ema_alpha=1.0)
    picker.designate(0.25)
    assert picker.update([PASSANT, DAVID], IMG_W, IMG_H).azimuth == pytest.approx(0.25)
    # Verrouillé sur lui : il s'éloigne jusqu'à +0,65, hors du rayon de l'azimut demandé.
    assert picker.update([PASSANT, _det(67.5, 30, 77.5, 70)], IMG_W, IMG_H).azimuth == pytest.approx(0.45)
    assert picker.update([PASSANT, _det(77.5, 30, 87.5, 70)], IMG_W, IMG_H).azimuth == pytest.approx(0.65)


def test_l_ordre_des_detections_ne_change_pas_le_choix():
    picker = TargetPicker()
    picker.designate(0.25)      # le passant, à 0,25 de là, est lui aussi dans le rayon
    assert picker.update([DAVID, PASSANT], IMG_W, IMG_H).azimuth == pytest.approx(0.25)


def test_david_absent_personne_n_est_choisi_puis_il_revient():
    picker = TargetPicker()
    picker.designate(0.5)
    assert picker.update([PASSANT], IMG_W, IMG_H) is None       # à 0,5 de là : hors du rayon (0,3)
    assert picker.update([], IMG_W, IMG_H) is None
    assert picker.update([PASSANT], IMG_W, IMG_H) is None       # l'attente survit à une frame vide
    assert picker.update([PASSANT, _det(70, 30, 80, 70)], IMG_W, IMG_H).azimuth == pytest.approx(0.5)


@pytest.mark.parametrize("x, choisi", [(64.5, True), (65.5, False)])
def test_rayon_de_la_designation_a_un_azimut(x, choisi):
    """Boîte à +0,29 puis +0,31 de l'azimut demandé (0) : admise jusqu'à 0,3."""
    picker = TargetPicker()
    picker.designate(0.0)
    assert (picker.update([_det(x - 5, 30, x + 5, 70)], IMG_W, IMG_H) is not None) is choisi


@pytest.mark.parametrize("ordre, azimut", [("designate", 0.0), ("release", 0.55)])
def test_gant_ou_relache_effacent_l_azimut_demande(ordre, azimut):
    picker = TargetPicker()
    picker.designate(-0.9)
    getattr(picker, ordre)()
    # Rien à -0,9 : le gant prend la plus centrée, le choix libre la plus grosse.
    grosse, petite = _det(60, 10, 95, 90), _det(45, 45, 55, 55)
    assert picker.update([grosse, petite], IMG_W, IMG_H).azimuth == pytest.approx(azimut)


def test_redesigner_a_un_azimut_oublie_la_personne_tenue():
    picker = TargetPicker()
    picker.designate()
    assert picker.update([PASSANT, DAVID], IMG_W, IMG_H).azimuth == pytest.approx(0.0)
    picker.designate(0.25)
    assert picker.update([PASSANT, DAVID], IMG_W, IMG_H).azimuth == pytest.approx(0.25)


@pytest.mark.parametrize("alpha", [2.0, 0.0, -0.1, float("nan"), float("inf")])
def test_un_lissage_hors_bornes_est_refuse(alpha):
    # Revue externe 6.2 : à 2.0, des hauteurs 0.8 puis 0.1 publiaient -0.6.
    with pytest.raises(ValueError):
        TargetPicker(ema_alpha=alpha)
