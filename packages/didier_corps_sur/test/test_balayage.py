"""balayage : validité des points et des balayages, masques, témoin (§4.2-4.3, §6.2)."""
import dataclasses
import math

import pytest

from didier_corps_sur.balayage import (ParametresBalayage, Temoin, dans_arc, lire_balayage)
from didier_corps_sur.geometrie import Caisse, PoseLidar
from didier_corps_sur.zones import ARRET, ParametresZones, Zones

CAISSE = Caisse(0.30, -0.57, 0.40, 0.10, 0.65)
POSE = PoseLidar(0.33, 0.0, 0.0)
SANS_TEMOIN = Temoin(False, (0.0, 0.0), (0.0, 0.0), 0)
# Témoin : auto-retours du support, secteur 175-185°, entre 0,06 et 0,10 m, 5 points.
TEMOIN = Temoin(True, (175.0, 185.0), (0.06, 0.10), 5)
N = 500
INC = 2 * math.pi / N   # 0,72°, rayon 0 = angle 0 (devant)


def params(masques=(), temoin=SANS_TEMOIN):
    return ParametresBalayage(portee_min_m=0.05, portee_max_m=12.0, rayons_min=300,
                              age_max_reception_s=0.25, avance_max_s=0.2, masques_deg=tuple(masques), temoin=temoin)


def lire(distances, p=None, stamp=10.0, precedent=9.9, maintenant=10.05):
    return lire_balayage(p or params(), CAISSE, POSE, stamp, precedent, maintenant,
                         0.0, 2 * math.pi / max(1, len(distances)), distances)


def vide():
    return [math.inf] * N


def zone_de(lecture):
    z = Zones(ParametresZones(0.60, 1.20, 0.05, 3))
    return z.observer(lecture.d_min_m, lecture.valide)


def test_un_point_devant_a_0_56_arrete():
    d = vide()
    d[0] = 0.56
    lecture = lire(d)
    assert lecture.valide
    assert lecture.points_valides == 1
    assert lecture.d_min_m == pytest.approx(0.59, abs=1e-9)
    assert zone_de(lecture) == ARRET


def test_le_meme_dans_un_masque_est_ignore():
    d = vide()
    d[0] = 0.56
    lecture = lire(d, params(masques=[(-5.0, 5.0)]))
    assert lecture.points_valides == 0
    assert lecture.d_min_m == math.inf


@pytest.mark.parametrize("r", [0.049, 0.0, -0.3, -math.inf])
def test_plus_pres_que_la_portee_minimale_est_un_obstacle_au_contact(r):
    """T309 : collé au lidar (ou `-inf`), l'obstacle était jugé « libre »."""
    d = vide()
    d[0] = r
    lecture = lire(d)
    assert (lecture.valide, lecture.points_valides) == (True, 1)
    assert lecture.d_min_m == pytest.approx(0.08, abs=1e-9)     # 0,33 + 0,05 − 0,30
    assert zone_de(lecture) == ARRET
    assert lire(d, params(masques=[(-5.0, 5.0)])).points_valides == 0      # le corps, masqué, reste ignoré


def test_des_nan_ne_disent_jamais_libre():
    """T304 : un balayage tout NaN était valide et vide, donc « voie libre »."""
    assert lire([math.nan] * N).motifs == ("rayons_insuffisants", "rayons_illisibles")
    assert lire([math.nan] * 10 + [math.inf] * 490).valide                              # 2 % : admis
    assert lire([math.nan] * 11 + [math.inf] * 489).motifs == ("rayons_illisibles",)
    derriere = [math.inf] * 150 + [math.nan] * 200 + [math.inf] * 150
    assert lire(derriere, params(masques=[(90.0, 270.0)])).valide                       # sous le masque
    assert lire([math.nan] * 201 + [math.inf] * 299, params(masques=[(-180.0, 180.0)])).motifs == (
        "rayons_insuffisants",)


@pytest.mark.parametrize("increment, valide", [
    (0.0, False), (INC * 0.94, False), (INC * 0.96, True), (INC * 1.04, True), (INC * 1.06, False), (-INC, True)])
def test_seul_un_tour_complet_est_cru(increment, valide):
    """T304 : un incrément nul plaçait tous les rayons au même angle, le reste du tour passait pour vu."""
    d = vide()
    lecture = lire_balayage(params(), CAISSE, POSE, 10.0, 9.9, 10.05, 0.0, increment, d)
    assert lecture.motifs == (() if valide else ("geometrie_invalide",))


def test_un_tour_incomplet_montre_encore_l_obstacle_qu_il_voit():
    """Relecture adverse du 31/12 : refusé, le balayage jetait un point à 0,30 m et Didier avançait encore."""
    lecture = lire_balayage(params(), CAISSE, POSE, 10.0, 9.9, 10.05, 0.0, INC, [0.30] + [math.inf] * 449)
    assert lecture.motifs == ("geometrie_invalide",)
    assert lecture.d_min_m == pytest.approx(0.33, abs=1e-9)
    assert zone_de(lecture) == ARRET


@pytest.mark.parametrize("r", [math.nan, 12.5, math.inf])
def test_points_trop_loin_ou_un_nan_isole_ne_font_pas_d_obstacle(r):
    d = vide()
    d[0] = r
    lecture = lire(d)
    assert lecture.points_valides == 0
    assert lecture.d_min_m == math.inf


def test_portee_bornes_comprises():
    d = vide()
    d[0] = 0.05
    d[N // 2] = 12.0
    assert lire(d).points_valides == 2


def test_retour_dans_la_caisse_hors_masque():
    d = vide()
    d[N // 2] = 0.20     # vers l'arrière, à 0,20 m : x = 0,13, dans la caisse
    lecture = lire(d)
    assert lecture.retour_dans_caisse
    assert lecture.d_min_m == 0.0


def test_299_rayons_invalide():
    assert lire([math.inf] * 299).motifs == ("rayons_insuffisants",)
    assert lire([math.inf] * 300).valide


def test_stamp_egal_au_precedent_invalide():
    assert lire(vide(), stamp=10.0, precedent=10.0).motifs == ("stamp_non_croissant",)
    assert lire(vide(), stamp=10.0, precedent=None).valide


def test_age_0_26_invalide():
    assert lire(vide(), stamp=10.0, maintenant=10.26).motifs == ("trop_vieux",)
    assert lire(vide(), stamp=10.0, maintenant=10.24).valide


def test_temoin_exige_et_absent_invalide():
    assert lire(vide(), params(temoin=TEMOIN)).motifs == ("temoin_absent",)


def test_temoin_present_valide():
    d = vide()
    for i in range(246, 254):      # 177,1° à 182,2° : 8 rayons à 0,08 m
        d[i] = 0.08
    lecture = lire(d, params(masques=[(90.0, 270.0)], temoin=TEMOIN))
    assert lecture.valide
    assert lecture.temoin_points == 8
    assert lecture.points_valides == 0     # le témoin est masqué : jamais un obstacle


def test_temoin_trop_peu_de_points_invalide():
    d = vide()
    for i in range(248, 252):      # 4 points < 5
        d[i] = 0.08
    assert lire(d, params(masques=[(90.0, 270.0)], temoin=TEMOIN)).motifs == ("temoin_absent",)


def test_quatre_motifs_distincts():
    motifs = {lire([math.inf] * 299).motifs, lire(vide(), stamp=10.0, precedent=10.0).motifs,
              lire(vide(), stamp=10.0, maintenant=10.26).motifs, lire(vide(), params(temoin=TEMOIN)).motifs}
    assert len(motifs) == 4


def test_un_balayage_invalide_porte_quand_meme_son_obstacle():
    d = [math.inf] * 299
    d[0] = 0.56
    lecture = lire(d)
    assert not lecture.valide
    assert lecture.d_min_m == pytest.approx(0.59, abs=1e-9)


@pytest.mark.parametrize("angle, debut, fin, attendu", [
    (180.0, 90.0, 270.0, True),
    (0.0, 90.0, 270.0, False),
    (-90.0, 90.0, 270.0, True),     # −90 ≡ 270, borne comprise
    (-150.0, 100.0, -100.0, True),  # [100 ; −100] traverse ±180° : l'arrière
    (0.0, 100.0, -100.0, False),
    (0.0, 350.0, 10.0, True),       # traverse 0
    (5.0, -10.0, 10.0, True),
    (180.0, 270.0, 90.0, False),    # [270 ; 90] = l'avant, l'ordre compte
    (45.0, 0.0, 360.0, True),       # tour complet
    (45.0, 30.0, 30.0, False),
    (30.0, 30.0, 30.0, True),
])
def test_convention_des_masques(angle, debut, fin, attendu):
    assert dans_arc(angle, debut, fin) is attendu


# --- T65 : survivants de la mutation (T60), comportement gravé ------------------------------

@pytest.mark.parametrize("angle, debut, fin, attendu", [
    (10.0, 350.0, 10.0, True),      # étendue 20° (−340 modulo 360), borne comprise
    (10.5, 350.0, 10.0, False),     # un demi-degré au-delà : hors de l'arc
    (-100.0, 100.0, -100.0, True),  # étendue 160°
    (-99.5, 100.0, -100.0, False),
])
def test_etendue_d_un_arc_qui_traverse_zero_ou_180(angle, debut, fin, attendu):
    assert dans_arc(angle, debut, fin) is attendu


def test_age_exactement_au_maximum_valide():
    # 10,25 − 10,0 = 0,25 pile : « âge ≤ age_max » (§4.3) ; un cheveu au-delà, trop vieux.
    assert lire(vide(), stamp=10.0, maintenant=10.25).valide
    assert lire(vide(), stamp=10.0, maintenant=10.2501).motifs == ("trop_vieux",)


@pytest.mark.parametrize("angle_min, increment", [
    (math.nan, INC), (-math.inf, INC), (0.0, math.nan), (0.0, math.inf),
])
def test_geometrie_illisible_invalide_sans_aucun_point(angle_min, increment):
    # Un seul des deux non fini suffit ; le balayage est invalide, rien n'est placé, même
    # pas le point à 0,56 m, ni compté (ni obstacle, ni témoin, ni retour dans la caisse).
    d = vide()
    d[0] = 0.56
    for i in range(248, 253):
        d[i] = 0.08
    lecture = lire_balayage(params(temoin=TEMOIN), CAISSE, POSE, 10.0, 9.9, 10.05,
                            angle_min, increment, d)
    assert lecture.motifs == ("geometrie_invalide",)
    assert not lecture.valide
    assert lecture.d_min_m == math.inf
    assert lecture.retour_dans_caisse is False
    assert (lecture.rayons, lecture.points_valides, lecture.temoin_points) == (N, 0, 0)


@pytest.mark.parametrize("angle_min, gauche, droite", [
    (0.0, N // 4, 3 * N // 4),          # rayon 0 devant : 125 = +90°, 375 = 270°
    (-math.pi, 3 * N // 4, N // 4),     # LaserScan de −180° : 375 = +90°, 125 = −90°
])
def test_les_angles_des_rayons_croissent_avec_l_indice(angle_min, gauche, droite):
    # Masque à GAUCHE seulement [80 ; 100] : le point de gauche (0,70 m) est masqué, celui de
    # droite (1,00 m) compte : (0,33 ; −1,00), dx 0,03, dy 0,60 → 0,60075. Un sens des rayons
    # inversé masquerait la droite et verrait la gauche à 0,30150.
    d = vide()
    d[gauche] = 0.70
    d[droite] = 1.00
    lecture = lire_balayage(params(masques=[(80.0, 100.0)]), CAISSE, POSE, 10.0, 9.9, 10.05,
                            angle_min, INC, d)
    assert lecture.points_valides == 1
    assert lecture.d_min_m == pytest.approx(0.60075, abs=1e-5)


def test_un_point_hors_portee_n_arrete_pas_la_lecture_des_suivants():
    d = vide()
    d[0] = math.nan              # illisible : sauté
    d[1] = 12.5                  # trop loin : sauté
    d[N // 2] = 2.0              # derrière, (−1,67 ; 0) : 1,10 de l'arrière
    d[N - 1] = 0.56              # dernier rayon, −0,72° : (0,889956 ; −0,00704) → 0,589956
    lecture = lire(d)
    assert lecture.points_valides == 2
    assert lecture.d_min_m == pytest.approx(0.589956, abs=1e-6)


@pytest.mark.parametrize("r", [0.06, 0.10])
def test_temoin_bornes_de_distance_comprises(r):
    d = vide()
    for i in range(248, 253):      # 5 points (178,6° à 181,4°), pile le minimum
        d[i] = r
    lecture = lire(d, params(masques=[(90.0, 270.0)], temoin=TEMOIN))
    assert lecture.temoin_points == 5
    assert lecture.valide


@pytest.mark.parametrize("r", [0.0599, 0.1001])
def test_temoin_hors_bornes_de_distance_absent(r):
    d = vide()
    for i in range(248, 253):
        d[i] = r
    lecture = lire(d, params(masques=[(90.0, 270.0)], temoin=TEMOIN))
    assert lecture.temoin_points == 0
    assert lecture.motifs == ("temoin_absent",)


def test_temoin_ne_compte_que_son_secteur_et_sa_distance():
    # 4 vrais points du témoin (< 5) ; autour, des retours qui n'en sont pas : à 0,08 m hors
    # du secteur (devant, côtés), à 0,50 m dans le secteur, et des obstacles lointains.
    d = vide()
    for i in range(248, 252):
        d[i] = 0.08
    for i in (0, N // 4, 3 * N // 4, 240, 260):    # 0°, 90°, 270°, 172,8°, 187,2°
        d[i] = 0.08
    d[250 + 3] = 0.50                               # 182,2°, dans le secteur, trop loin
    for i in range(100, 110):
        d[i] = 3.0
    lecture = lire(d, params(masques=[(90.0, 270.0)], temoin=TEMOIN))
    assert lecture.temoin_points == 4
    assert lecture.motifs == ("temoin_absent",)


def test_temoin_juste_au_minimum_puis_un_de_moins_flux_repete():
    # Balayages successifs (stamps croissants) : 5, 4, 5, 6 points du témoin → valide,
    # absent, valide, valide : le seuil est `≥ points_min`, rejugé à chaque balayage.
    attendus = []
    for k, n in enumerate((5, 4, 5, 6)):
        d = vide()
        for i in range(248, 248 + n):
            d[i] = 0.08
        stamp = 10.0 + 0.1 * k
        lecture = lire(d, params(masques=[(90.0, 270.0)], temoin=TEMOIN),
                       stamp=stamp, precedent=stamp - 0.1, maintenant=stamp + 0.05)
        attendus.append((lecture.temoin_points, lecture.motifs))
    assert attendus == [(5, ()), (4, ("temoin_absent",)), (5, ()), (6, ())]


# --- Relecture du lot corps sûr A (06/12) : mutants écrits à la main, comportement gravé ------

# Lidar décalé à gauche (y = 0,10) et tourné de +90° : son « devant » regarde la gauche de Didier.
POSE_TOURNEE = PoseLidar(0.33, 0.10, math.pi / 2)


def test_lidar_decale_et_tourne_obstacles_masques_et_temoin_dans_laser_frame():
    # Rayon 0 (devant le LIDAR) à 0,50 m → (0,33 ; 0,60) dans base_link : dx 0,03, dy 0,20 →
    # 0,202237. Lacet ignoré : (0,83 ; 0,10) → 0,53 ; y ignoré : (0,33 ; 0,50) → 0,104403.
    # Rayon 125 (+90° du lidar = l'arrière de Didier), 0,50 m : masqué par [80 ; 100], pris
    # dans laser_frame (dans base_link il serait à 180°, hors masque, et dans la caisse).
    # Témoin [175 ; 185] du LIDAR (= la droite de Didier), 5 points à 0,08 m, masqués [170 ; 190].
    d = vide()
    d[0] = 0.50
    d[125] = 0.50
    for i in range(248, 253):
        d[i] = 0.08
    p = params(masques=[(80.0, 100.0), (170.0, 190.0)], temoin=TEMOIN)
    lecture = lire_balayage(p, CAISSE, POSE_TOURNEE, 10.0, 9.9, 10.05, 0.0, INC, d)
    assert lecture.motifs == ()
    assert lecture.temoin_points == 5
    assert lecture.points_valides == 1
    assert lecture.d_min_m == pytest.approx(0.202237, abs=1e-6)
    assert lecture.retour_dans_caisse is False


def test_temoin_secteur_dissymetrique():
    # Secteur [100 ; 120] : rayons 150 à 154 (108,0° à 110,9°) ; en miroir (−110°) il serait vide.
    temoin = Temoin(True, (100.0, 120.0), (0.06, 0.10), 5)
    d = vide()
    for i in range(150, 155):
        d[i] = 0.08
    lecture = lire(d, params(masques=[(95.0, 125.0)], temoin=temoin))
    assert (lecture.temoin_points, lecture.motifs) == (5, ())


def test_temoin_plus_proche_que_la_portee_minimale_compte():
    # Comportement actuel gravé : le témoin est cherché parmi les rayons BRUTS, portée non
    # appliquée ; à 0,03 m (< portee_min 0,05) il compte, et n'est pas un obstacle.
    temoin = Temoin(True, (175.0, 185.0), (0.02, 0.10), 5)
    d = vide()
    for i in range(248, 253):
        d[i] = 0.03
    lecture = lire(d, params(masques=[(170.0, 190.0)], temoin=temoin))      # le témoin est sous un masque
    assert (lecture.temoin_points, lecture.points_valides, lecture.motifs) == (5, 0, ())
    assert lire(d, params(temoin=temoin)).points_valides == 5               # sans masque : obstacle (T309)


# T86 (décidé le 06/12) : un stamp en avance sur l'horloge du nœud est accepté jusqu'à 0,2 s
# (avance_max_s), refusé au-delà avec son propre motif. Avant T86 : toujours valide (1 s d'avance
# passait). Bornes en puissances de deux, exactes en binaire : 10,0 − 9,8 n'est pas 0,2 pile.
@pytest.mark.parametrize("maintenant, motifs", [
    (9.0, ("stamp_futur",)),                         # 1 s d'avance
    (9.75, ("stamp_futur",)),                        # 0,25 s d'avance
    (9.8125, ()),                                    # 0,1875 s d'avance : accepté
    (10.0, ()),                                      # pile à l'heure
])
def test_t86_balayage_date_dans_le_futur(maintenant, motifs):
    assert lire(vide(), stamp=10.0, precedent=9.9, maintenant=maintenant).motifs == motifs


def test_t86_borne_d_avance_incluse():
    # La borne elle-même, avec une avance exacte : avance_max_s 0,25 (représentable) pour la
    # tester sans arrondi ; 0,25 pile passe (≤), un flottant de plus est refusé.
    p = dataclasses.replace(params(), avance_max_s=0.25)
    assert lire(vide(), p=p, stamp=10.0, precedent=9.0, maintenant=9.75).motifs == ()
    assert lire(vide(), p=p, stamp=math.nextafter(10.0, 11.0), precedent=9.0,
                maintenant=9.75).motifs == ("stamp_futur",)


def test_t86_avance_max_nulle_refuse_toute_avance():
    p = dataclasses.replace(params(), avance_max_s=0.0)
    assert lire(vide(), p=p, stamp=10.0, precedent=9.0, maintenant=10.0).motifs == ()
    assert lire(vide(), p=p, stamp=math.nextafter(10.0, 11.0), precedent=9.0,
                maintenant=10.0).motifs == ("stamp_futur",)
