"""Valeurs attendues écrites à la main, jamais recalculées par le code testé."""
import math

import pytest

from triangle_drive.conduite import Conduite, orientation, vitesses_aux_roues

PI = math.pi
DT = 0.02


def roule(c, ordre, duree, t=0.0, angles=None, braquage=1.0):
    """Joue `duree` s ; les roues tournent vers l'angle visé à `braquage` rad/s. (t, angles, vitesses)."""
    angles = list(angles or (0.0, 0.0, 0.0))
    vitesses = [0.0] * 3
    for _ in range(round(duree / DT)):
        t += DT
        c.mesure(angles, t)
        if ordre:
            c.ordre(*ordre, t)
        vises, vitesses = c.pas(t, DT)
        angles = [a + max(-braquage * DT, min(braquage * DT, v - a)) for a, v in zip(angles, vises)]
    return t, angles, vitesses


def test_tout_droit():
    assert vitesses_aux_roues(0.5, 0, 0, 1.0) == [(0.5, 0), (0.5, 0), (0.5, 0)]


def test_tourner_sur_place():
    avant, gauche, droite = vitesses_aux_roues(0, 0, 1.0, 1.0)
    assert avant == pytest.approx((0.0, 0.37), abs=1e-4)
    assert gauche == pytest.approx((-0.3204, -0.185), abs=1e-4)
    assert droite == pytest.approx((0.3204, -0.185), abs=1e-4)


def test_trop_vite_tout_est_reduit_ensemble():
    assert vitesses_aux_roues(3.0, 4.0, 0, 1.0)[0] == pytest.approx((0.6, 0.8))


@pytest.mark.parametrize("vecteur, angle, attendu", [
    ((1, 0), 0.0, (0.0, 1.0)),
    ((-1, 0), 0.0, (0.0, -1.0)),                       # recule sans se retourner
    ((0, 1), 0.1, (PI / 2, 1.0)),
    ((0, 1), -0.1, (-PI / 2, -1.0)),                   # le plus proche, en marche arrière
    ((1, 0), 2 * PI + 0.2, (2 * PI, 1.0)),             # les tours comptent
    ((0.8, 0.6), 4 * PI - 0.5, (3 * PI + 0.6435, -1.0)),       # 4 pi + 0,64 est plus proche, mais tordrait trop
    ((0.8, -0.6), -4 * PI + 0.5, (-3 * PI - 0.6435, -1.0)),
    ((0, 0), 1.3, (1.3, 0.0)),
])
def test_orientation(vecteur, angle, attendu):
    assert orientation(vecteur, angle) == pytest.approx(attendu, abs=1e-4)


def test_muet_tant_que_les_angles_sont_inconnus():
    c = Conduite()
    c.ordre(1, 0, 0, 0.0)
    assert c.pas(0.0, DT) is None


def test_pas_de_traction_roues_de_travers_puis_plein():
    c = Conduite()
    t, _, vitesses = roule(c, (0, 0.5, 0), 0.5)                            # 0,5 rad braqués sur 1,57
    assert vitesses == [0, 0, 0]
    _, angles, vitesses = roule(c, (0, 0.5, 0), 3.0, t, (0.5, 0.5, 0.5))
    assert angles == pytest.approx([PI / 2] * 3)
    assert vitesses == pytest.approx([3.125] * 3)                          # 0,5 m/s sur un rayon de 0,16


def test_demarrage_en_rampe():
    _, _, vitesses = roule(Conduite(), (1.0, 0, 0), 0.5)
    assert vitesses == pytest.approx([2.5] * 3)                            # 0,8 m/s² pendant 0,5 s


def test_silence_arrete():
    c = Conduite()
    t, angles, _ = roule(c, (0.6, 0, 0), 2.0)
    t, angles, vitesses = roule(c, None, 0.3, t, angles)
    assert vitesses == pytest.approx([3.75] * 3)                           # encore sous 0,4 s
    _, _, vitesses = roule(c, None, 0.6, t, angles)                        # 0,5 s de freinage à 1,5 m/s²
    assert vitesses == [0, 0, 0]


def test_angles_perdus_arret_sec():
    c = Conduite()
    t, _, _ = roule(c, (0.6, 0, 0), 2.0)
    c.ordre(0.6, 0, 0, t + 0.6)
    assert c.pas(t + 0.6, DT)[1] == [0, 0, 0]


@pytest.mark.parametrize("mauvais", [math.nan, math.inf])
def test_ordre_illisible_arrete(mauvais):
    c = Conduite()
    t, angles, _ = roule(c, (0.6, 0, 0), 2.0)
    assert roule(c, (mauvais, 0, 0), 0.5, t, angles)[2] == [0, 0, 0]


def test_l_arret_arrete_aussi_la_direction():
    c = Conduite()
    t, angles, _ = roule(c, (0, 0.5, 0), 0.5)
    _, apres, _ = roule(c, (0, 0, 0), 1.0, t, angles)
    assert apres == pytest.approx([0.5] * 3, abs=0.03)


def test_les_fils_se_detordent_a_l_arret():
    c = Conduite()
    t, angles, _ = roule(c, (0, 0, 0), 1.5, angles=(7.0, 3.0, 0.4))
    assert angles == [7.0, 3.0, 0.4]                                       # pas avant 2 s
    _, angles, vitesses = roule(c, (0, 0, 0), 10.0, t, angles)
    assert angles == pytest.approx([0.71681, 3.0, 0.4], abs=1e-4)          # 7 - 2 pi ; sous un demi-tour : rien
    assert vitesses == [0, 0, 0]
