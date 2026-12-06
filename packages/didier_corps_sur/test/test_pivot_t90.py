"""T90-a « le cercle de pivot » (étude docs/etudes/etude-t90-impasse-arret.md §4, §6, §9).

Un pivot pur et lent est permis en zone ARRET si aucun point vu n'est dans le CERCLE DE PIVOT :
le disque centré sur l'essieu (0,10 ; 0), de rayon rayon_balayage + garde = 0,65 + 0,05 = 0,70 m,
soit 0,50 m de vide pile devant la caisse (face avant à x = 0,30). Avancer reste coupé à 0,60 m,
le recul reste exclu. Durée bornée propre aux pivots purs : 12 s sur le robot.

Attendus écrits EN DUR (spec A0 §6.2). Balayages synthétiques comme test_moteur.py : 500 rayons,
rayon 0 = devant ; le lidar est en (0,33 ; 0), donc un point à r devant lui est à
x = 0,33 + r, soit à (0,03 + r) de la caisse et à (0,23 + r) de l'essieu.
"""
import math

import pytest

from conftest import MONO  # noqa: F401  (chemins de test_moteur)
from didier_corps_sur.filtre import EtatFiltre, ParametresFiltre, Plafond, filtrer
from didier_corps_sur.geometrie import Caisse, distance_essieu, rayon_cercle_pivot
from didier_corps_sur.moteur import Sortie
from didier_corps_sur.zones import CerclePivot
from test_moteur import ROBOT_YAML, armer, balayage, corps

# Objet pile devant, distance à la CAISSE (distance à l'essieu) → rayon 0 à r = d − 0,03.
A_0_55 = [(0, 0.52)]   # 0,55 (0,75) : zone ARRET, cercle libre
A_0_50 = [(0, 0.47)]   # 0,50 (0,70) : bord du cercle, libre
A_0_49 = [(0, 0.46)]   # 0,49 (0,69) : dans le cercle
A_0_40 = [(0, 0.37)]   # 0,40 (0,60) : dans le cercle


def corps_arret(chemin=None, objet=A_0_55, **surcharges):
    """Corps armé (sim par défaut), puis un balayage qui montre l'objet à 1,1 s."""
    c = corps(**surcharges) if chemin is None else corps(chemin, **surcharges)
    armer(c)
    balayage(c, 1.1, objet)
    return c


# --- géométrie ------------------------------------------------------------------------------

def test_cercle_de_pivot_70_cm_autour_de_l_essieu():
    assert rayon_cercle_pivot(Caisse()) == pytest.approx(0.70, abs=1e-12)
    # Pile devant à 0,55 m de la caisse (x = 0,85) : 0,75 m de l'essieu.
    assert distance_essieu(Caisse(), 0.85, 0.0) == pytest.approx(0.75, abs=1e-12)
    # Sur le flanc à hauteur de l'essieu : (0,10 ; 0,70) est à 0,70 m, la caisse n'est qu'à 0,30.
    assert distance_essieu(Caisse(), 0.10, 0.70) == pytest.approx(0.70, abs=1e-12)


# --- le cercle, seul ------------------------------------------------------------------------

def test_cercle_occupe_tout_de_suite_libre_au_troisieme_balayage_valide():
    c = CerclePivot(0.70, 3)
    assert c.libre is False                                      # occupé avant tout balayage
    assert [c.observer(d) for d in (0.80, 0.80, 0.80)] == [False, False, True]
    assert c.observer(0.69) is False                             # un point, un balayage
    assert [c.observer(d) for d in (0.70, 0.75)] == [False, False]
    assert c.observer(0.75, valide=False) is False               # un invalide remet à zéro
    assert [c.observer(d) for d in (math.inf, 0.80, 0.80)] == [False, False, True]
    assert c.observer(0.75, valide=False) is True                # libre : un invalide ne l'occupe pas
    assert c.observer(math.nan) is False                         # illisible = occupé


# --- le filtre ------------------------------------------------------------------------------

def _params(w_pivot=0.3):
    p = Plafond(v_max=0.25, w_max=0.5)
    return ParametresFiltre({"anim": p, "follow": p, "web": p}, 0.5, 1.0, True, w_pivot)


def _arret(cercle_libre):
    return EtatFiltre("ARME", "ARRET", False, {"avant": True, "arriere": False, "flanc_g": False,
                                                "flanc_d": False}, cercle_libre)


def test_filtre_pivot_pur_en_arret_cercle_libre_plafonne_a_0_3():
    assert filtrer(0.0, 0.5, "follow", _arret(True), _params()) == (0.0, 0.3, None)
    assert filtrer(0.0, -0.2, "follow", _arret(True), _params()) == (0.0, -0.2, None)


@pytest.mark.parametrize("v, w", [(0.0, 0.5), (0.2, 0.0), (0.2, 0.5), (-0.2, 0.0), (-0.2, 0.5)])
def test_filtre_cercle_occupe_tout_a_zero(v, w):
    assert filtrer(v, w, "follow", _arret(False), _params()) == (0.0, 0.0, "ARRET")


@pytest.mark.parametrize("v, w", [(0.2, 0.0), (0.2, 0.5), (0.01, 0.5), (-0.2, 0.0), (-0.2, 0.5)])
def test_filtre_en_arret_seul_le_pivot_pur_passe(v, w):
    """Règle gravée de la courbure : un arc n'est jamais transformé en pivot, il est coupé."""
    assert filtrer(v, w, "follow", _arret(True), _params()) == (0.0, 0.0, "ARRET")


# --- le corps sûr assemblé (configuration de la SIM : pivots ouverts) ------------------------

def test_objet_a_0_55_pivot_pur_passe_plafonne_a_0_3():
    c = corps_arret()
    assert c.etat(1.1)["zone"] == "ARRET"
    # Canal anim (w_max 3,2, w_max_aveugle 1,0) : c'est le plafond du pivot en ARRET qui tient.
    assert c.consigne("anim", 1.15, 0.0, 1.0) == [Sortie("anim", 0.0, 0.3, None)]
    assert c.consigne("follow", 1.16, 0.0, -0.2) == [Sortie("follow", 0.0, -0.2, None)]
    assert c.etat(1.16)["pivot_possible"] is True


def test_objet_a_0_55_arc_avance_et_recul_a_zero():
    c = corps_arret()
    assert c.consigne("anim", 1.15, 0.2, 0.5) == [Sortie("anim", 0.0, 0.0, "ARRET")]
    assert c.consigne("anim", 1.16, 0.2, 0.0) == [Sortie("anim", 0.0, 0.0, "ARRET")]
    assert c.consigne("anim", 1.17, -0.2, 0.0) == [Sortie("anim", 0.0, 0.0, "ARRET")]


def test_recul_refuse_partout():
    c = corps()
    armer(c)
    assert c.consigne("anim", 1.05, -0.2, 0.0) == [Sortie("anim", 0.0, 0.0, "recul_aveugle")]
    assert c.consigne("anim", 1.06, -0.2, 0.5) == [Sortie("anim", 0.0, 0.0, "recul_aveugle")]


def test_objet_a_0_49_pivot_a_zero_a_0_50_il_passe():
    c = corps_arret(objet=A_0_49)
    assert c.consigne("anim", 1.15, 0.0, 1.0) == [Sortie("anim", 0.0, 0.0, "ARRET")]
    assert c.etat(1.15)["pivot_possible"] is False
    d = corps_arret(objet=A_0_50)
    assert d.consigne("anim", 1.15, 0.0, 1.0) == [Sortie("anim", 0.0, 0.3, None)]


def test_le_cercle_se_mesure_a_l_essieu_pas_a_la_caisse():
    """Rayon 95 (68,4°) à 0,60 m : point (0,551 ; 0,558), à 0,296 m de la caisse (zone ARRET) mais
    à 0,717 m de l'essieu (cercle libre) — devant un coin avant, il ne faut que 20 cm (étude §3)."""
    c = corps_arret(objet=[(95, 0.60)])
    assert c.etat(1.1)["zone"] == "ARRET"
    assert c.etat(1.1)["d_min_m"] == 0.3
    assert c.consigne("follow", 1.15, 0.0, 0.5) == [Sortie("follow", 0.0, 0.3, None)]


def test_entree_dans_le_cercle_pendant_le_pivot_zero_anticipe_reprise_au_troisieme_balayage():
    c = corps_arret()
    assert c.consigne("follow", 1.15, 0.0, 0.3) == [Sortie("follow", 0.0, 0.3, None)]
    assert c.consigne("web", 1.16, 0.0, 0.3) == [Sortie("web", 0.0, 0.3, None)]
    # Un point à 0,60 m de l'essieu, sur UN balayage : zéro anticipé sur les canaux actifs.
    assert balayage(c, 1.2, A_0_40) == [Sortie("follow", 0.0, 0.0, "ARRET"),
                                        Sortie("web", 0.0, 0.0, "ARRET")]
    assert c.etat(1.2)["pivot_possible"] is False
    balayage(c, 1.3, A_0_55)                                          # 1er balayage libre
    assert c.consigne("follow", 1.31, 0.0, 0.3) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    balayage(c, 1.4, A_0_55)                                          # 2e : pas encore
    assert c.consigne("follow", 1.41, 0.0, 0.3) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    balayage(c, 1.5, A_0_55)                                          # 3e : reprise
    assert c.consigne("follow", 1.51, 0.0, 0.3) == [Sortie("follow", 0.0, 0.3, None)]


def test_entree_en_arret_pendant_un_pivot_libre_un_zero_puis_il_reprend():
    """Entrer en ARRET aggrave le blocage (l'avance est coupée) : le zéro anticipé part aussi
    au pivot en cours ; cercle libre, la consigne suivante le relance."""
    c = corps()
    armer(c)
    assert c.consigne("follow", 1.05, 0.0, 0.3) == [Sortie("follow", 0.0, 0.3, None)]
    assert balayage(c, 1.1, A_0_55) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    assert c.consigne("follow", 1.15, 0.0, 0.3) == [Sortie("follow", 0.0, 0.3, None)]


# --- le vrai robot : pivots FERMÉS tant que angulaire_aveugle_autorise est faux ----------------

def test_robot_pivots_fermes():
    c = corps_arret(ROBOT_YAML)
    assert c.consigne("follow", 1.15, 0.0, 0.3) == [Sortie("follow", 0.0, 0.0, "tour_aveugle")]
    assert c.etat(1.15)["pivot_possible"] is False


def test_robot_pivots_ouverts_a_la_maison_0_3_en_arret():
    c = corps_arret(ROBOT_YAML, couverture__angulaire_aveugle_autorise=True)
    assert c.consigne("follow", 1.15, 0.0, 0.5) == [Sortie("follow", 0.0, 0.3, None)]
    assert c.consigne("follow", 1.16, 0.2, 0.0) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    assert c.etat(1.16)["pivot_possible"] is True


# --- durée bornée propre aux pivots purs (robot : 12 s ; avance : 4 s) ----------------------

def _rouler(c, de_k, a_k, v, w):
    """Balayage vide puis consigne toutes les 0,07 s à partir de 1,03 → [(t, sortie)]."""
    suite = []
    for k in range(de_k, a_k + 1):
        t = round(1.03 + 0.07 * k, 2)
        balayage(c, t)
        suite.append((t, c.consigne("follow", t, v, w)[-1]))
    return suite


def _robot_pivots_ouverts():
    c = corps(ROBOT_YAML, couverture__angulaire_aveugle_autorise=True)
    armer(c)
    return c


def test_pivot_pur_de_11_s_passe_de_13_s_pause():
    c = _robot_pivots_ouverts()
    suite = _rouler(c, 0, 186, 0.0, 0.3)                       # 1,03 → 14,05
    passes = [t for t, s in suite if s == Sortie("follow", 0.0, 0.3, None)]
    coupees = [t for t, s in suite if s.motif == "PAUSE_DUREE"]
    # 12,04 s après la première sortie (1,03 + 12,04 = 13,07) : au-delà de 12 s, pause.
    assert (passes[0], passes[-1], coupees[0], len(passes)) == (1.03, 13.0, 13.07, 172)


def test_avance_apres_un_pivot_la_borne_de_4_s_vaut_depuis_le_debut():
    c = _robot_pivots_ouverts()
    pivot = _rouler(c, 0, 56, 0.0, 0.3)                        # 1,03 → 4,95 : 3,92 s de pivot
    assert {s for _, s in pivot} == {Sortie("follow", 0.0, 0.3, None)}
    avance = _rouler(c, 57, 58, 0.2, 0.0)
    assert avance == [(5.02, Sortie("follow", 0.2, 0.0, None)),            # 3,99 s
                      (5.09, Sortie("follow", 0.0, 0.0, "PAUSE_DUREE"))]  # 4,06 s


def test_avance_seule_toujours_4_s():
    c = _robot_pivots_ouverts()
    suite = _rouler(c, 0, 61, 0.2, 0.0)
    coupees = [t for t, s in suite if s.motif == "PAUSE_DUREE"]
    assert coupees[0] == 5.09


def test_duree_desactivee_en_sim_pivot_et_avance():
    c = corps()                       # duree_max_mouvement_s = 0 : rien n'est borné
    armer(c)
    suite = _rouler(c, 0, 200, 0.0, 0.3)
    assert {s for _, s in suite} == {Sortie("follow", 0.0, 0.3, None)}
