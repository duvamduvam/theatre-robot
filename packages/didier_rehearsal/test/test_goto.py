"""Manœuvre « aller voir » (didier_rehearsal.goto, lot M1, spec-aller-voir.md
§4) — logique PURE, valeurs GRAVÉES à la main (règle du 14/09 : un test qui
recalcule l'attendu avec la fonction testée ne teste rien).

Passe de mutation du lot M1 (chaque ligne doit rougir) :
  - cancel() sans effet -> test_cancel_zero_franc_immediat_et_terminal
  - retirer la condition odom_stale -> test_odometrie_perimee_zero_sans_abandon
  - retirer le délai max -> test_delai_60_s_abandon
  - retirer la borne de distance parcourue -> test_distance_parcourue_1_5_fois
  - retirer les min(…) du constructeur -> test_plafonds_absolus
  - démarrer en DRIVE (sauter ALIGN) -> test_demi_tour_passe_par_align
Revue M1 (31/10) :
  - retirer `* heading_factor` -> test_drive_erreur_de_cap_annule_la_vitesse
  - pose non finie acceptée -> test_pose_non_finie_ignoree*
  - borne écrite `>` (NaN la désactive) -> test_distance_parcourue_nan_abandonne
  - retirer le détecteur de calage -> test_calage_abandon_stalled
  - plancher du standoff retiré -> test_parse_order_refuse_explicitement[standoff 0,79]
T132 lot B (17/12) :
  - contrôle de calage retiré en ALIGN -> test_b1_pivot_d_align_fige_cale_en_2_s
  - contrôle gardé pour TurnOrder seul en FACE -> test_b4_pivot_final_face_fige_cale_en_2_s
  - référence non reprise quand la pose tourne -> test_b2_pivot_d_align_qui_tourne_lentement_ne_cale_pas
  - contrôle retiré à l'entrée d'orbite -> test_goto_tour.py::test_b5_pivot_d_entree_d_orbite_fige_cale_en_2_s
Relecture adverse T132 (17/12), mutants qui survivaient, chacun rougit désormais :
  - DRIVE dont l'erreur de cap annule v ramené à `_stalled` seul -> test_c2a_drive_cap_pousse_pivot_fige_cale
  - même mutation dans `_forward` -> test_c2b_avancer_cap_pousse_pivot_fige_cale
  - `_turn_stall_ref = None` retiré de la branche « avance » de _checked
    -> test_c2c_reference_de_pivot_effacee_pendant_l_avance
  - `_stall_ref = None` retiré de la branche « pivot » de _checked
    -> test_c2d_reference_d_avance_effacee_pendant_le_pivot
  - ang_slew monté au-dessus de stall_ang_rads (0,25) -> test_m4_reprise_apres_retenue_sans_faux_calage
T146 (28/12, calage relatif à la consigne) :
  - stall_ang_min_rads monté à 0,2 (l'ancien trou) -> test_b3_pivot_d_align_a_fader_bas_cale_en_2_s
  - stall_lin_min_ms monté à 0,1 -> test_t146_avance_lente_figee_calee_en_2_s
  - stall_part_min retiré (seuil plein partout) -> test_t146_avance_lente_reduite_par_le_corps_sur
  - stall_part_min abaissé à 0,02 -> test_t146_un_pas_d_odometrie_ne_cache_pas_le_calage
  - seuil relatif au-dessus de 0,1 m/s -> test_t146_consigne_deja_couverte_garde_son_seuil
  - `_ang_etabli` / `_lin_etabli` ignorés -> test_t146_depart_la_rampe_ne_compte_pas
  - `_turn_stall_ref = None` retiré de « held » -> test_t146_retenue_pivot_lent_fenetre_neuve
  - `_turn_stall_ref = None` retiré de « odom_stale » -> test_t146_trou_d_odometrie_pivot_fenetre_neuve
  - branche « avance lente » de _checked rendue au pivot -> test_t146_avance_lente_figee_calee_en_2_s
T157 (22/12, budget de l'aller voir proportionnel à la distance) :
  - budget fixe remis (timeout_s) -> test_t157_etape_10_m_budget_100_s_en_roulant
  - max(…, timeout_s) retiré -> test_t157_goto_3_m_plancher_60_s
  - budget compté depuis la première pose -> test_t157_budget_compte_depuis_l_ordre
  - budget de distance appliqué à « tourner » / « avancer » -> test_t157_tourner_avancer_inchanges
"""
import math

import pytest

from didier_rehearsal.contracts import ABS_MAX_LIN, GOTO_MAX_ANG
from didier_rehearsal.goto import (ABORTED, ALIGN, ARRIVED, DRIVE, FACE, ForwardOrder, GotoConfig, GotoError,
                                  GotoManeuver, GotoOrder, TurnOrder, parse_order)

ANNEAUX = GotoOrder("anneaux", 10.0, 0.0, 1.5)   # P = (8,5 ; 0) depuis l'origine


def _goto(order=ANNEAUX, pose=(0.0, 0.0, 0.0), **cfg):
    g = GotoManeuver(order, 0, GotoConfig(**cfg))
    g.update_pose(*pose, 0)
    return g


def _r(out):
    return (round(out.lin, 6), round(out.ang, 6), out.phase, out.reason)


# --- ordre ----------------------------------------------------------------------

def test_parse_order_valide():
    assert parse_order({"name": "anneaux", "x": 78.42, "y": 4.19, "standoff": 1.5}) == \
        GotoOrder("anneaux", 78.42, 4.19, 1.5)
    assert parse_order({"name": "a", "x": 1, "y": 2, "standoff": 0.8}).standoff == 0.8   # plancher inclus


@pytest.mark.parametrize("value, fragment", [
    ("anneaux", "objet JSON"),
    ({"x": 1, "y": 2, "standoff": 1.5}, "name"),
    ({"name": "a", "x": "1", "y": 2, "standoff": 1.5}, "x"),
    ({"name": "a", "x": 1, "y": float("nan"), "standoff": 1.5}, "y"),
    ({"name": "a", "x": 1, "y": 2, "standoff": -0.1}, "standoff"),
    ({"name": "a", "x": 1, "y": 2, "standoff": 0.79}, "entre 0.8 et"),
    ({"name": "a", "x": 1, "y": 2, "standoff": 41}, "standoff"),
    ({"name": "a", "x": 1, "y": 2, "standoff": True}, "standoff"),
    # Revue O1 (19/11) : entier géant -> GotoError (route_driver n'attrape QUE GotoError).
    ({"name": "a", "x": 10 ** 400, "y": 2, "standoff": 1.5}, "hors bornes"),
])
def test_parse_order_refuse_explicitement(value, fragment):
    with pytest.raises(GotoError) as exc:
        parse_order(value)
    assert fragment in str(exc.value)


# --- machine à états --------------------------------------------------------------

def test_point_d_arret_a_standoff_le_long_de_l_axe():
    g = _goto(GotoOrder("x", 3.0, 4.0, 1.5))     # d = 5, P à 3,5 m sur l'axe
    g.tick(10, 1.0)
    assert tuple(round(v, 6) for v in g.stop_point) == (2.1, 2.8)


def test_cible_devant_drive_avec_rampe_du_suivi_et_fader():
    g = _goto()
    outs = [g.tick(t, 0.5) for t in range(10, 80, 10)]
    # cap déjà bon : ALIGN franchi au 1er tick ; slew 0,05 jusqu'à 0,5 × ABS_MAX_LIN
    assert [round(o.lin, 6) for o in outs] == [0.05, 0.1, 0.15, 0.2, 0.25, 0.25, 0.25]
    assert {o.ang for o in outs} == {0.0} and {o.phase for o in outs} == {DRIVE}
    h = _goto()
    lins = [h.tick(t, 1.0).lin for t in range(10, 130, 10)]
    assert round(max(lins), 6) == ABS_MAX_LIN == 0.5   # fader 1 : jamais plus


def test_facteur_hors_bornes_borne():
    g = _goto()
    lins = [g.tick(t, 7.0).lin for t in range(10, 130, 10)]
    assert round(max(lins), 6) == 0.5


def test_demi_tour_passe_par_align():
    g = _goto(GotoOrder("flaque", -5.0, 0.0, 1.5))   # cible DERRIÈRE
    outs = [g.tick(t, 1.0) for t in range(10, 60, 10)]
    # pivot sur place, v = 0, |ω| plafonné à 0,6 (slew 0,15)
    assert [_r(o) for o in outs] == [(0.0, 0.15, ALIGN, "ok"), (0.0, 0.3, ALIGN, "ok"),
                                     (0.0, 0.45, ALIGN, "ok"), (0.0, 0.6, ALIGN, "ok"),
                                     (0.0, 0.6, ALIGN, "ok")]
    assert tuple(round(v, 6) for v in g.stop_point) == (-3.5, 0.0)
    g.update_pose(0.0, 0.0, math.pi - 0.05, 60)       # aligné
    assert g.tick(70, 1.0).phase == DRIVE


def test_deja_a_distance_de_jeu_pivote_face_puis_arrive():
    g = _goto(pose=(8.5, 0.0, math.pi / 2))           # à 1,5 m, regarde +y
    assert _r(g.tick(10, 1.0)) == (0.0, -0.15, FACE, "ok")
    assert g.stop_point == (8.5, 0.0)                 # pas de recul
    g.update_pose(8.5, 0.0, 0.05, 20)
    assert _r(g.tick(30, 1.0)) == (0.0, 0.0, ARRIVED, "arrived")
    assert g.finished
    g.update_pose(8.5, 0.0, 1.0, 40)                  # arrivé : plus rien ne tourne
    assert _r(g.tick(50, 1.0)) == (0.0, 0.0, ARRIVED, "arrived")


def test_trajet_complet_arrive_face_a_la_cible():
    """Intégration grossière (unicycle, 10 Hz) : ALIGN -> DRIVE -> ARRIVED. FACE se
    boucle dans le tick d'arrivée : en ligne droite, Didier arrive à P déjà face à
    la cible (le pivot FACE est gravé par test_deja_a_distance_de_jeu…)."""
    g = _goto(GotoOrder("anneaux", 6.0, 3.0, 1.5), pose=(0.0, 0.0, math.pi / 2))
    x, y, yaw, phases = 0.0, 0.0, math.pi / 2, []
    for k in range(1, 400):
        out = g.tick(k * 100, 1.0)
        phases.append(out.phase)
        if g.finished:
            break
        yaw += out.ang * 0.1
        x += out.lin * 0.1 * math.cos(yaw)
        y += out.lin * 0.1 * math.sin(yaw)
        g.update_pose(x, y, yaw, k * 100)
    assert g.phase == ARRIVED
    assert [p for i, p in enumerate(phases) if i == 0 or p != phases[i - 1]] == [ALIGN, DRIVE, ARRIVED]
    assert 1.2 < math.hypot(6.0 - x, 3.0 - y) < 1.9   # ~ distance de jeu


# --- sûreté (spec §4) -----------------------------------------------------------------

def test_cancel_zero_franc_immediat_et_terminal():
    g = _goto()
    for t in range(10, 60, 10):
        g.tick(t, 1.0)
    assert round(g.tick(60, 1.0).lin, 6) == 0.3
    g.cancel()
    assert _r(g.tick(70, 1.0)) == (0.0, 0.0, ABORTED, "cancelled")   # pas 0,25 : FRANC
    assert g.finished
    g.update_pose(0.0, 0.0, 0.0, 80)
    assert _r(g.tick(90, 1.0)) == (0.0, 0.0, ABORTED, "cancelled")   # jamais de reprise


def test_odometrie_perimee_zero_sans_abandon():
    g = _goto()
    assert g.tick(600, 1.0).reason == "ok"
    assert _r(g.tick(601, 1.0)) == (0.0, 0.0, DRIVE, "odom_stale")
    assert not g.finished
    g.update_pose(0.0, 0.0, 0.0, 700)
    assert _r(g.tick(710, 1.0)) == (0.05, 0.0, DRIVE, "ok")          # repart du zéro


def test_sans_pose_zero():
    g = GotoManeuver(ANNEAUX, 0)
    assert _r(g.tick(10, 1.0)) == (0.0, 0.0, ALIGN, "no_pose")


def test_delai_60_s_abandon():
    # P à 3,5 m : budget = le plancher de 60 s (T157 : 28,5 m auraient 285 s,
    # cf. test_t157_*).
    g = _goto(GotoOrder("x", 5.0, 0.0, 1.5))
    g.update_pose(0.0, 0.0, 0.0, 59990)
    assert g.tick(60000, 1.0).reason == "ok"
    assert _r(g.tick(60001, 1.0)) == (0.0, 0.0, ABORTED, "timeout")
    assert g.finished


def test_distance_parcourue_1_5_fois():
    g = _goto()                      # P à 8,5 m -> borne 12,75 m
    g.tick(10, 1.0)
    g.update_pose(6.0, 0.0, 0.0, 20)
    g.update_pose(0.0, 0.0, 0.0, 30)
    assert round(g.travelled, 6) == 12.0
    assert g.tick(40, 1.0).reason == "ok"
    g.update_pose(0.8, 0.0, 0.0, 50)
    assert _r(g.tick(60, 1.0)) == (0.0, 0.0, ABORTED, "max_travel")


def test_distance_parcourue_plancher_d_un_metre():
    g = _goto(pose=(8.5, 0.0, math.pi / 2))     # déjà en place : 1,5 × 0 -> plancher 1 m
    g.tick(10, 1.0)
    g.update_pose(8.5, 0.9, math.pi / 2, 20)
    assert g.tick(30, 1.0).reason == "ok"
    g.update_pose(8.5, 0.0, math.pi / 2, 40)
    assert g.tick(50, 1.0).reason == "max_travel"


def test_trop_loin_abandon_ceinture():
    g = _goto(GotoOrder("x", 40.1, 0.0, 1.5))
    assert _r(g.tick(10, 1.0)) == (0.0, 0.0, ABORTED, "too_far")


def test_fader_a_zero_aucun_pivot():
    g = _goto(GotoOrder("flaque", -5.0, 0.0, 1.5))
    assert _r(g.tick(10, 0.0)) == (0.0, 0.0, ALIGN, "held")
    assert _r(g.tick(20, 1.0)) == (0.0, 0.15, ALIGN, "ok")


def test_plafonds_absolus():
    g = GotoManeuver(ANNEAUX, 0, GotoConfig(max_lin=5.0, max_ang=3.0))
    assert g.config.max_lin == ABS_MAX_LIN == 0.5
    assert g.config.max_ang == GOTO_MAX_ANG == 0.6


# --- revue M1 (31/10) ------------------------------------------------------------------

def test_drive_erreur_de_cap_annule_la_vitesse():
    g = _goto()
    for t in range(10, 110, 10):
        g.tick(t, 1.0)
    assert round(g.tick(110, 1.0).lin, 6) == 0.5
    g.update_pose(0.0, 0.0, 0.9, 115)        # cap à 0,9 rad > heading_slow 0,8 : cible v = 0
    out = g.tick(120, 1.0)
    assert (round(out.lin, 6), out.phase) == (0.45, DRIVE)    # sans le facteur : 0,5
    for t in range(130, 220, 10):
        out = g.tick(t, 1.0)
    assert (round(out.lin, 6), round(out.ang, 6)) == (0.0, -0.6)   # roule plus, corrige le cap
    g.update_pose(0.0, 0.0, 0.4, 225)        # cap à 0,4 rad : cible v = 0,5 × 0,5 = 0,25
    lins = [round(g.tick(t, 1.0).lin, 6) for t in range(230, 300, 10)]
    assert lins == [0.05, 0.1, 0.15, 0.2, 0.25, 0.25, 0.25]


def test_pose_non_finie_ignoree_meme_la_premiere():
    g = GotoManeuver(ANNEAUX, 0)
    g.update_pose(float("nan"), 0.0, 0.0, 0)
    assert _r(g.tick(10, 1.0)) == (0.0, 0.0, ALIGN, "no_pose")
    assert g.stop_point is None
    g.update_pose(0.0, 0.0, float("inf"), 10)
    assert g.tick(20, 1.0).reason == "no_pose"
    g.update_pose(0.0, 0.0, 0.0, 20)
    assert g.tick(30, 1.0).reason == "ok" and g.stop_point == (8.5, 0.0)


def test_pose_non_finie_ignoree_devient_perimee():
    g = _goto()
    g.tick(10, 1.0)
    g.update_pose(float("nan"), float("nan"), 0.0, 500)
    assert g.travelled == 0.0                 # jamais de NaN dans la somme
    assert g.tick(600, 1.0).reason == "ok"    # la bonne pose (0 ms) tient 600 ms
    assert _r(g.tick(601, 1.0)) == (0.0, 0.0, DRIVE, "odom_stale")


def test_distance_parcourue_nan_abandonne():
    """Boîte blanche : update_pose filtre déjà les NaN ; la borne écrite
    « not <= » est la ceinture si un NaN entrait quand même dans la somme."""
    g = _goto()
    g.tick(10, 1.0)
    g._travelled = float("nan")
    assert _r(g.tick(20, 1.0)) == (0.0, 0.0, ABORTED, "max_travel")


def test_calage_abandon_stalled():
    g = _goto()
    for t in range(100, 2300, 100):          # pose figée (contre un objet), toujours fraîche
        g.update_pose(0.0, 0.0, 0.0, t - 50)
        assert g.tick(t, 1.0).reason == "ok", t   # v > 0,1 dès 300 ms : référence à 300
    g.update_pose(0.0, 0.0, 0.0, 2250)
    assert _r(g.tick(2300, 1.0)) == (0.0, 0.0, ABORTED, "stalled")


@pytest.mark.parametrize("cible", [ANNEAUX, GotoOrder("flaque", -10.0, 0.0, 1.5)], ids=["avance", "pivot"])
def test_une_odometrie_illisible_repart_d_une_fenetre_neuve(cible):
    g = _goto(cible)
    for t in range(100, 1100, 100):
        g.update_pose(0.0, 0.0, 0.0, t - 50)
        assert g.tick(t, 1.0).reason == "ok", t
    g.invalider_pose()
    for t in range(1100, 2600, 100):
        assert g.tick(t, 1.0).reason == "no_pose", t
    g.update_pose(0.0, 0.0, 0.0, 2550)
    assert g.tick(2600, 1.0).reason == "ok"


def test_pas_de_calage_si_didier_avance():
    g = _goto(GotoOrder("x", 30.0, 0.0, 1.5))
    x = 0.0
    for t in range(100, 4000, 100):
        out = g.tick(t, 1.0)
        assert out.reason == "ok", t
        x += out.lin * 0.1
        g.update_pose(x, 0.0, 0.0, t + 10)


# --- T132 lot B (17/12) : un pivot de goto qui ne tourne pas est calé en 2 s ----------
# Ticks toutes les 100 ms, pose figée et fraîche (50 ms avant le tick). Remplace
# test_pas_de_calage_en_pivot, qui gravait l'inverse (« pivots : pas de calage »,
# supprimé par la spec T132 §3.4).

def test_b1_pivot_d_align_fige_cale_en_2_s():
    g = _goto(GotoOrder("flaque", -10.0, 0.0, 1.5))   # cible DERRIÈRE : ALIGN
    outs = {}
    for t in range(100, 2200, 100):
        g.update_pose(0.0, 0.0, 0.0, t - 50)
        outs[t] = g.tick(t, 1.0)
        assert (outs[t].phase, outs[t].reason) == (ALIGN, "ok"), t
    assert [round(outs[t].ang, 6) for t in (100, 200, 300, 400)] == [0.15, 0.3, 0.45, 0.6]
    g.update_pose(0.0, 0.0, 0.0, 2150)
    # |ω| > 0,2 dès 200 ms : référence à 200, calé à 2200 (code d'avant : timeout à 60 100)
    assert _r(g.tick(2200, 1.0)) == (0.0, 0.0, ABORTED, "stalled")


def test_b2_pivot_d_align_qui_tourne_lentement_ne_cale_pas():
    g = _goto(GotoOrder("flaque", -10.0, 0.0, 1.5))
    for k in range(1, 101):                    # 0,06 rad/s : 0,12 rad par fenêtre de 2 s
        g.update_pose(0.0, 0.0, 0.006 * k, 100 * k - 50)
        assert g.tick(100 * k, 1.0).reason == "ok", 100 * k


def test_b3_pivot_d_align_a_fader_bas_cale_en_2_s():
    # Remplace test_b3_…_sous_le_seuil_attend_le_delai, qui gravait le trou de T146
    # (abandon « timeout » à 60 s). Fader 0,1 : |ω| = plancher 0,15, établi dès 100 ms.
    g = _goto(GotoOrder("flaque", -5.0, 0.0, 1.5))
    for t in range(100, 2100, 100):
        g.update_pose(0.0, 0.0, 0.0, t - 50)
        out = g.tick(t, 0.1)
        assert (round(out.ang, 6), out.reason) == (0.15, "ok"), t
    g.update_pose(0.0, 0.0, 0.0, 2050)
    assert _r(g.tick(2100, 0.1)) == (0.0, 0.0, ABORTED, "stalled")


def test_b4_pivot_final_face_fige_cale_en_2_s():
    g = _goto(pose=(8.5, 0.0, math.pi / 2))   # déjà au point d'arrêt : FACE
    for t in range(100, 2200, 100):
        g.update_pose(8.5, 0.0, math.pi / 2, t - 50)
        out = g.tick(t, 1.0)
        assert (out.phase, out.reason) == (FACE, "ok"), t
        if t == 200:
            assert round(out.ang, 6) == -0.3       # |ω| > 0,2 : référence à 200
    g.update_pose(8.5, 0.0, math.pi / 2, 2150)
    assert _r(g.tick(2200, 1.0)) == (0.0, 0.0, ABORTED, "stalled")


# --- relecture adverse T132 (17/12) : mutants survivants du lot B ----------------------
# Ticks toutes les 100 ms, pose fraîche (50 ms avant le tick), fader 1 sauf mention.

def test_c2a_drive_cap_pousse_pivot_fige_cale():
    # DRIVE vers P (8,5 ; 0), puis Didier poussé à 1 rad du cap : v retombe à 0 (erreur > 0,8),
    # c'est un pivot (ω plafonné à 0,6), figé -> calé 2 s après |ω| > 0,2 (300 ms). Mutant : timeout à 60 s.
    g = _goto()
    assert _r(g.tick(100, 1.0)) == (0.05, 0.0, DRIVE, "ok")
    outs = {}
    for t in range(200, 2300, 100):
        g.update_pose(0.0, 0.0, 1.0, t - 50)
        outs[t] = _r(g.tick(t, 1.0))
        assert outs[t][2:] == (DRIVE, "ok"), t
    assert [outs[t][:2] for t in (200, 300, 400, 500)] == [(0.0, -0.15), (0.0, -0.3), (0.0, -0.45), (0.0, -0.6)]
    g.update_pose(0.0, 0.0, 1.0, 2250)
    assert _r(g.tick(2300, 1.0)) == (0.0, 0.0, ABORTED, "stalled")


def test_c2b_avancer_cap_pousse_pivot_fige_cale():
    # Même chose en ligne droite (ordre sans cap : cap de la première pose, 0).
    g = _goto(ForwardOrder("avancer 3 m", 3.0))
    assert _r(g.tick(100, 1.0)) == (0.05, 0.0, DRIVE, "ok")
    for t in range(200, 2300, 100):
        g.update_pose(0.0, 0.0, 1.0, t - 50)
        out = g.tick(t, 1.0)
        assert (round(out.lin, 6), out.phase, out.reason) == (0.0, DRIVE, "ok"), t
        if t == 300:
            assert round(out.ang, 6) == -0.3       # |ω| > 0,2 : référence à 300
    g.update_pose(0.0, 0.0, 1.0, 2250)
    assert _r(g.tick(2300, 1.0)) == (0.0, 0.0, ABORTED, "stalled")


def test_c2c_reference_de_pivot_effacee_pendant_l_avance():
    # Ligne droite poussée de 0,3 rad (jamais corrigée : aucune rotation). Fader 0,2 : v ≤ 0,1, c'est
    # un pivot, |ω| > 0,2 à 300 ms -> référence de pivot. Fader 1 : il AVANCE 3 s (référence effacée).
    # Fader 0,2 : v repasse sous 0,1 à 4000 ms, ω déjà à 0,45 : fenêtre NEUVE, calé à 6000, pas à 4000.
    g = _goto(ForwardOrder("avancer 5 m", 5.0))
    x, outs = 0.0, {}
    for t in range(100, 6100, 100):
        if 600 <= t < 3600:
            x += 0.03
        elif t >= 3600:
            x += 0.01
        g.update_pose(x, 0.0, 0.0 if t == 100 else 0.3, t - 50)
        outs[t] = _r(g.tick(t, 0.2 if t < 600 or t >= 3600 else 1.0))
    assert outs[300] == (0.0625, -0.3, DRIVE, "ok") and outs[3500] == (0.3125, -0.45, DRIVE, "ok")
    assert outs[4000] == (0.0625, -0.45, DRIVE, "ok")
    assert all(outs[t][3] == "ok" for t in range(100, 6000, 100))
    assert outs[6000] == (0.0, 0.0, ABORTED, "stalled")


def test_c2d_reference_d_avance_effacee_pendant_le_pivot():
    # Il avance (0,3 m/s) jusqu'à 1000 ms, puis est poussé à 1 rad du cap : v redescend, pivot dès
    # 1800 ms (v ≤ 0,1) ; il revient à 0,1 rad/s, SANS bouger de place. v repasse au-dessus de 0,1 à
    # 4800 ms : fenêtre d'avance NEUVE (l'ancienne date d'avant 1000 ms), puis il avance de nouveau.
    g = _goto(ForwardOrder("avancer 5 m", 5.0))
    x, yaw, outs = 0.0, 0.0, {}
    for t in range(100, 7000, 100):
        if t <= 1000:
            x += 0.03
        elif t == 1100:
            yaw = 1.0
        elif yaw > 0.505:
            yaw -= 0.01
        else:
            x += 0.03
        g.update_pose(x, 0.0, yaw, t - 50)
        outs[t] = _r(g.tick(t, 1.0))
    assert outs[1800][:2] == (0.1, -0.6) and outs[4700][:2] == (0.1, -0.6)
    assert outs[4800] == (0.10625, -0.6, DRIVE, "ok")
    assert all(o[3] == "ok" for o in outs.values())


def test_m4_reprise_apres_retenue_sans_faux_calage():
    # Pivot d'ALIGN qui TOURNE (0,06 rad par tick), retenu 3 s (fader 0, pose figée), puis repris : la
    # retenue a effacé la référence (T146), et le 1er tick sort |ω| = ang_slew 0,15 ≤ 0,2, en rampe.
    assert GotoConfig().ang_slew <= GotoConfig().stall_ang_rads
    g = _goto(GotoOrder("flaque", -10.0, 0.0, 1.5))
    yaw = 0.0
    for t in range(100, 1100, 100):
        yaw -= 0.06
        g.update_pose(0.0, 0.0, yaw, t - 50)
        assert g.tick(t, 1.0).reason == "ok", t
    for t in range(1100, 4100, 100):
        g.update_pose(0.0, 0.0, yaw, t - 50)
        assert _r(g.tick(t, 0.0)) == (0.0, 0.0, ALIGN, "held"), t
    g.update_pose(0.0, 0.0, yaw, 4050)
    assert _r(g.tick(4100, 1.0)) == (0.0, -0.15, ALIGN, "ok")
    for t in range(4200, 5000, 100):
        yaw -= 0.06
        g.update_pose(0.0, 0.0, yaw, t - 50)
        assert g.tick(t, 1.0).reason == "ok", t


# --- T146 (28/12) : une consigne lente se juge à sa mesure ------------------------------
# Attendu en 2 s : 0,2 × consigne × 2 s (au plus 0,05 m ou 0,05 rad). Ticks toutes les
# 100 ms, pose fraîche (50 ms avant le tick).

def _roule(g, fader, t0, t1, part=0.0, fige_a=None):
    """Didier fait `part` de la consigne (0 = figé, ou figé dès fige_a ms). -> {t: sortie}."""
    x, y, yaw = g._pose
    outs, v, w = {}, 0.0, 0.0
    for t in range(t0, t1, 100):
        k = 0.0 if fige_a is not None and t >= fige_a else part
        yaw += k * w * 0.1
        x, y = x + k * v * 0.1 * math.cos(yaw), y + k * v * 0.1 * math.sin(yaw)
        g.update_pose(x, y, yaw, t - 50)
        out = g.tick(t, fader)
        outs[t], v, w = _r(out), out.lin, out.ang
        if g.finished:
            break
    return outs


@pytest.mark.parametrize("fader, omega, cale_ms", [(0.2, 0.15, 2100), (0.3, 0.18, 2200), (0.33, 0.198, 2200)])
def test_t146_pivot_fader_bas_fige_cale(fader, omega, cale_ms):
    outs = _roule(_goto(GotoOrder("flaque", -10.0, 0.0, 1.5)), fader, 100, 5000)
    assert outs[2000] == (0.0, omega, ALIGN, "ok")
    assert max(outs) == cale_ms and outs[cale_ms] == (0.0, 0.0, ABORTED, "stalled")


def test_t146_petit_ecart_de_cap_fige_cale_en_2_s():
    # Fader 1, écart de 0,12 rad : ω = 1,5 × 0,12 = 0,18, sous 0,2. Avant : ~10,5 s, le délai.
    g = _goto(ForwardOrder("avancer 0.1 m", 0.1, 0.12))
    outs = _roule(g, 1.0, 100, 5000)
    assert outs[2100] == (0.0, 0.18, ALIGN, "ok")
    assert max(outs) == 2200 and outs[2200] == (0.0, 0.0, ABORTED, "stalled")


def test_t146_avance_lente_figee_calee_en_2_s():
    # Fader 0,15 : v = 0,075 (établie à 200 ms) ; avant : 60 s et plus.
    outs = _roule(_goto(), 0.15, 100, 5000)
    assert outs[2100] == (0.075, 0.0, DRIVE, "ok")
    assert max(outs) == 2200 and outs[2200] == (0.0, 0.0, ABORTED, "stalled")


def test_t146_planchers_graves():
    assert (GotoConfig().stall_lin_min_ms, GotoConfig().stall_ang_min_rads) == (0.05, 0.1)


def test_t146_plancher_0_05_ms_pas_juge():
    outs = _roule(_goto(), 0.1, 100, 10000)        # v = 0,05 : le délai couvre
    assert outs[9900] == (0.05, 0.0, DRIVE, "ok")


def test_t146_un_pas_d_odometrie_ne_cache_pas_le_calage():
    # Près du plancher (v = 0,055 : 0,022 m attendus), la pose figée saute d'un pas (19,6 mm) à 1 s.
    g = _goto()
    for t in range(100, 2200, 100):
        g.update_pose(0.0196 if t >= 1000 else 0.0, 0.0, 0.0, t - 50)
        assert g.tick(t, 0.11).reason == "ok", t
    g.update_pose(0.0196, 0.0, 0.0, 2150)
    assert _r(g.tick(2200, 0.11)) == (0.0, 0.0, ABORTED, "stalled")


def test_t146_consigne_deja_couverte_garde_son_seuil():
    # v = 0,11 (> 0,1), Didier patine à 0,0225 m/s : 0,045 m en 2 s, sous 0,05 -> calé comme
    # avant T146 (le seuil relatif, 0,044, l'aurait laissé passer).
    outs = _roule(_goto(), 0.22, 100, 5000, part=0.2045)
    assert outs[300] == (0.11, 0.0, DRIVE, "ok")
    assert max(outs) == 2300 and outs[2300] == (0.0, 0.0, ABORTED, "stalled")


def test_t146_avance_lente_reduite_par_le_corps_sur():
    # Un quart de la consigne (RALENTI × 0,5, sim à mi-vitesse) : 0,0375 m en 2 s. Seuil plein
    # (0,05 m) : faux calage. Puis bloqué à 10 s : calé 2 s après la dernière référence.
    outs = _roule(_goto(), 0.15, 100, 20000, part=0.25, fige_a=10000)
    assert all(outs[t][3] == "ok" for t in range(100, 10000, 100))
    assert outs[max(outs)][3] == "stalled" and 10000 < max(outs) <= 12000


@pytest.mark.parametrize("fader", [0.05, 0.1, 0.2, 0.33, 0.34, 0.5, 1.0])
@pytest.mark.parametrize("order", [GotoOrder("flaque", -3.0, 0.5, 1.5), TurnOrder("pivot +20°", math.radians(20)),
                                   ForwardOrder("avancer 1 m", 1.0, 0.12)])
def test_t146_aucun_faux_calage_a_mi_consigne(order, fader):
    # Départ, avance, fin de pivot qui ralentit : corps sûr en RALENTI (× 0,5) du début à la fin.
    g = _goto(order)
    _roule(g, fader, 100, 200000, part=0.5)
    assert g.reason in ("arrived", "timeout")      # lent, il peut manquer de temps ; jamais « bloqué »
    if fader >= 0.5:
        assert g.reason == "arrived"


def test_t146_depart_la_rampe_ne_compte_pas():
    # Fader 1 : 0,15 rad/s au 1er tick (rampe), 0,05 et 0,1 m/s aux deux premiers. La fenêtre
    # s'ouvre à la même consigne qu'avant : 0,3 rad/s à 200 ms, 0,15 m/s à 300 ms.
    assert max(_roule(_goto(GotoOrder("flaque", -10.0, 0.0, 1.5)), 1.0, 100, 5000)) == 2200
    assert max(_roule(_goto(), 1.0, 100, 5000)) == 2300


def test_t146_retenue_pivot_lent_fenetre_neuve():
    # Pivot à 0,15 rad/s qui tourne, retenu 3 s : à la reprise, la consigne est lente d'emblée.
    g = _goto(GotoOrder("flaque", -10.0, 0.0, 1.5))
    _roule(g, 0.1, 100, 1100, part=1.0)
    assert set(o[3] for o in _roule(g, 0.0, 1100, 4100).values()) == {"held"}
    outs = _roule(g, 0.1, 4100, 9000)              # figé cette fois : 2 s pleines
    assert outs[4100][3] == "ok" and max(outs) == 6100 and outs[6100][3] == "stalled"


def test_t146_trou_d_odometrie_pivot_fenetre_neuve():
    g = _goto(GotoOrder("flaque", -10.0, 0.0, 1.5))
    _roule(g, 0.1, 100, 1100, part=1.0)
    for t in range(1800, 4100, 100):
        assert g.tick(t, 0.1).reason == "odom_stale", t
    outs = _roule(g, 0.1, 4100, 9000)
    assert outs[4100][3] == "ok" and max(outs) == 6100 and outs[6100][3] == "stalled"


# --- T157 (22/12) : budget de l'aller voir = max(60 s, |pose − P| / 0,1 m/s) ----------------
# Séance s1g du 19/12 : étape d'~10 m abandonnée « timeout » à 9,53 m, à 60 s. Ticks toutes
# les 100 ms, pose fraîche (50 ms avant le tick). Budgets GRAVÉS à la main.

TABLE_BASSE = GotoOrder("table basse", 11.5, 0.0, 1.5)   # P = (10 ; 0) depuis l'origine


def test_t157_etape_10_m_budget_100_s_en_roulant():
    g = _goto(TABLE_BASSE)
    assert g.tick(100, 1.0).phase == DRIVE          # première pose (0 ; 0) : P à 10 m
    assert g.approach_timeout_s == 100.0
    for t in range(200, 100100, 100):               # roule droit à 0,09 m/s : 9 m à 100 s
        g.update_pose(0.09 * (t - 50) / 1000.0, 0.0, 0.0, t - 50)
        out = g.tick(t, 1.0)
        assert (out.phase, out.reason) == (DRIVE, "ok"), t
    g.update_pose(9.0, 0.0, 0.0, 100001)
    assert _r(g.tick(100001, 1.0)) == (0.0, 0.0, ABORTED, "timeout")


def test_t157_goto_3_m_plancher_60_s():
    g = _goto(GotoOrder("banc", 4.5, 0.0, 1.5))     # P à 3 m : 30 s à 0,1 m/s, plancher 60 s
    assert g.tick(100, 0.1).reason == "ok"
    assert g.approach_timeout_s == 60.0
    for t in range(200, 60100, 100):                # fader 0,1 : v ≤ 0,05, sous le seuil de calage
        g.update_pose(0.0, 0.0, 0.0, t - 50)
        assert g.tick(t, 0.1).reason == "ok", t
    g.update_pose(0.0, 0.0, 0.0, 60001)
    assert _r(g.tick(60001, 0.1)) == (0.0, 0.0, ABORTED, "timeout")


def test_t157_avant_la_premiere_pose_60_s():
    g = GotoManeuver(TABLE_BASSE, 0)
    assert g.approach_timeout_s == 60.0
    assert g.tick(60000, 1.0).reason == "no_pose"
    assert _r(g.tick(60001, 1.0)) == (0.0, 0.0, ABORTED, "timeout")


def test_t157_budget_compte_depuis_l_ordre():
    g = GotoManeuver(TABLE_BASSE, 0)
    g.update_pose(0.0, 0.0, 0.0, 50000)             # première pose 50 s après l'ordre
    assert g.tick(50000, 0.1).reason == "ok"
    assert g.approach_timeout_s == 100.0
    for t in range(50100, 100100, 100):
        g.update_pose(0.0, 0.0, 0.0, t - 50)
        assert g.tick(t, 0.1).reason == "ok", t
    g.update_pose(0.0, 0.0, 0.0, 100001)
    assert _r(g.tick(100001, 0.1)) == (0.0, 0.0, ABORTED, "timeout")   # pas à 150 s


def test_t157_tourner_avancer_inchanges():
    # Pivot de 90° : 15 s ; avancer 5 m : 10 + 4 × 5 = 30 s — pas 50 s (5 m / 0,1).
    for order, budget_ms in ((TurnOrder("pivot +90°", math.pi / 2), 15000),
                             (ForwardOrder("avancer 5 m", 5.0), 30000)):
        g = _goto(order)
        assert g.tick(100, 0.1).reason == "ok"
        assert g.approach_timeout_s * 1000.0 == budget_ms
        # Fader 0,1. Pivot : il tourne à 0,09 rad/s, sans finir (T146 : figé, il calerait en 2 s) ;
        # avance : 0,05 m/s, sous le plancher de calage.
        w = 0.09 if isinstance(order, TurnOrder) else 0.0
        for t in range(200, budget_ms + 100, 100):
            g.update_pose(0.0, 0.0, w * (t - 50) / 1000.0, t - 50)
            assert g.tick(t, 0.1).reason == "ok", (order, t)
        g.update_pose(0.0, 0.0, w * budget_ms / 1000.0, budget_ms + 1)
        assert _r(g.tick(budget_ms + 1, 0.1)) == (0.0, 0.0, ABORTED, "timeout")


def test_t157_calage_pendant_une_longue_approche():
    # Avance de 0,1 m par seconde (référence de calage reprise au tick qui suit chaque pas),
    # puis bloqué à 3 m : calé 2 s après le dernier pas vu (30,1 s), loin des 100 s du budget.
    g = _goto(TABLE_BASSE)
    assert g.tick(100, 1.0).reason == "ok"
    for t in range(200, 32100, 100):
        g.update_pose(0.1 * min(30, (t - 50) // 1000), 0.0, 0.0, t - 50)
        assert g.tick(t, 1.0).reason == "ok", t
    g.update_pose(3.0, 0.0, 0.0, 32050)
    assert _r(g.tick(32100, 1.0)) == (0.0, 0.0, ABORTED, "stalled")


def test_t157_distance_parcourue_bornee_pendant_une_longue_approche():
    # Borne 1,5 × 10 = 15 m. Immobile (fader 0,1) jusqu'à 70 s, au-delà des 60 s d'avant,
    # puis poussé d'avant en arrière (0,5 m par pose) : 15 m pile à 73,0 s, abandon à 73,1 s.
    g = _goto(TABLE_BASSE)
    assert g.tick(100, 0.1).reason == "ok"
    for t in range(200, 70100, 100):
        g.update_pose(0.0, 0.0, 0.0, t - 50)
        assert g.tick(t, 0.1).reason == "ok", t
    for k in range(1, 31):
        g.update_pose(0.5 * (k % 2), 0.0, 0.0, 70000 + 100 * k - 50)
        assert g.tick(70000 + 100 * k, 0.1).reason == "ok", k
    assert g.travelled == 15.0
    g.update_pose(0.5, 0.0, 0.0, 73050)
    assert _r(g.tick(73100, 0.1)) == (0.0, 0.0, ABORTED, "max_travel")
