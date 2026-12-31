"""Tests de la logique pure du partenaire simulé (didier_sim_lib.partenaire_logic, lot T101).

Valeurs attendues GRAVÉES, calculées à la main (1,2 m/s ; diagonale : 1,2 / √2 = 0,848528 par axe) :
aucune n'est recalculée par la fonction testée.
"""
import ast
import math
import pathlib
import re

import pytest

from didier_sim_lib.partenaire_logic import DEPART, SILENCE_ARRET_S, VITESSE_M_S, Marche

MONDES = pathlib.Path(__file__).resolve().parents[3] / "didier_sim" / "worlds"


def test_constantes_gravees():
    assert (VITESSE_M_S, SILENCE_ARRET_S, DEPART) == (1.2, 0.3, (-3.0, -3.0))


def test_immobile_sans_commande():
    m = Marche((1.0, 2.0), t=10.0)
    assert m.avancer(25.0) == (1.0, 2.0)


def test_marche_a_1_2_m_s_tant_que_la_commande_est_fraiche():
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(1, 0, 0.0)
    assert m.avancer(0.25) == pytest.approx((0.3, 0.0))
    m.commander(1, 0, 0.25)                             # renvoyée (10 Hz à la page)
    assert m.avancer(0.5) == pytest.approx((0.6, 0.0))


def test_arret_0_3_s_apres_la_derniere_commande():
    """Touche relâchée ou page fermée : il marche encore 0,3 s, puis plus jamais."""
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(0, 1, 0.0)
    assert m.avancer(1.0) == pytest.approx((0.0, 0.36))   # 1,2 × 0,3, pas 1,2 × 1
    assert m.avancer(5.0) == pytest.approx((0.0, 0.36))


def test_diagonale_a_la_vitesse_de_marche():
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(-1, 1, 0.0)
    assert m.avancer(0.1) == pytest.approx((-0.0848528, 0.0848528))


def test_changement_de_direction_et_arret_explicite():
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(1, 0, 0.0)
    m.commander(0, -1, 0.2)                                # 0,24 m en x d'abord
    assert m.avancer(0.3) == pytest.approx((0.24, -0.12))
    m.commander(0, 0, 0.3)                                 # (0, 0) : arrêt immédiat
    assert m.avancer(0.6) == pytest.approx((0.24, -0.12))


# ---------------------------------------------------------------- spec-suiveur-sim.md §2
NORD = 1.5707963267948966          # cap de Didier : il regarde vers +y du monde


def test_il_regarde_ou_il_marche_et_garde_son_lacet_a_l_arret():
    m = Marche((0.0, 0.0), t=0.0)
    assert m.lacet == 0.0
    m.commander(0, 1, 0.0)
    assert m.lacet == pytest.approx(1.570796)
    m.commander(-1, -1, 0.1)
    assert m.lacet == pytest.approx(-2.356194)
    m.commander(0, 0, 0.2)
    m.avancer(9.0)
    assert m.lacet == pytest.approx(-2.356194)


@pytest.mark.parametrize("dx, dy, attendu", [(1, 0, (0.0, 0.12)), (0, 1, (-0.12, 0.0)),
                                             (-1, 0, (0.0, -0.12)), (0, -1, (0.12, 0.0))])
def test_fleches_dans_le_repere_de_didier(dx, dy, attendu):
    """Didier regarde vers +y : devant lui = +y, à sa gauche = -x."""
    m = Marche((0.0, 0.0), t=0.0)
    assert m.commander(dx, dy, 0.0, repere="didier", cap=NORD) is True
    assert m.avancer(0.1) == pytest.approx(attendu)


def test_cap_fige_tant_que_la_direction_est_tenue():
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(1, 0, 0.0, repere="didier", cap=0.0)
    m.commander(1, 0, 0.1, repere="didier", cap=NORD)                   # Didier tourne : la marche reste droite
    m.commander(1, 0, 0.2, repere="didier", allure="lente", cap=NORD)   # Maj relâchée : toujours la même direction
    assert m.avancer(0.3) == pytest.approx((0.29, 0.0))                 # 0,24 à 1,2 m/s puis 0,05 à 0,5 m/s
    m.commander(0, 1, 0.3, repere="didier", cap=NORD)                   # direction changée : cap relu
    assert m.avancer(0.4) == pytest.approx((0.17, 0.0))


def test_cap_relu_apres_la_touche_lachee():
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(1, 0, 0.0, repere="didier", cap=0.0)
    m.avancer(2.0)                                                      # 0,36 m puis arrêt
    m.commander(1, 0, 2.0, repere="didier", cap=NORD)
    assert m.avancer(2.1) == pytest.approx((0.36, 0.12))


def test_cap_inconnu_il_ne_bouge_pas_puis_part_des_qu_il_est_connu():
    m = Marche((1.0, 2.0), t=0.0)
    assert m.commander(1, 0, 0.0, repere="didier", cap=None) is False
    assert m.avancer(0.1) == (1.0, 2.0)
    assert m.commander(1, 0, 0.1, repere="didier", cap=0.0) is True
    assert m.avancer(0.2) == pytest.approx((1.12, 2.0))
    assert m.commander(0, 1, 0.2, repere="didier", cap=None) is False   # en marche : il s'arrête
    assert m.avancer(0.3) == pytest.approx((1.12, 2.0))
    assert Marche((0.0, 0.0), t=0.0).commander(1, 0, 0.0, cap=None) is True   # repère du monde : sans cap


def test_deux_allures():
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(1, 0, 0.0, allure="lente")
    assert m.avancer(0.2) == pytest.approx((0.1, 0.0))                  # 0,5 m/s
    m.commander(1, 0, 0.2, allure="normale")
    assert m.avancer(0.4) == pytest.approx((0.34, 0.0))                 # 1,2 m/s


@pytest.mark.parametrize("monde", ["chantiers.sdf", "stage.sdf"])
def test_le_modele_part_de_depart_dans_les_deux_mondes(monde):
    sdf = (MONDES / monde).read_text(encoding="utf-8")
    bloc = sdf[sdf.index('<model name="partenaire">'):]
    assert re.search(r"<pose>-3 -3 0\.85 0 0 0</pose>", bloc[:600])
    assert bloc.count("<radius>0.25</radius>") >= 2          # collision et visuel : la demi-taille du contrat


@pytest.mark.parametrize("domaine", ["42", "", "430", None])
def test_le_noeud_refuse_hors_du_domaine_43(domaine):
    """Spec T101 §3 : la cible « personne » n'existe qu'en sim. Le nœud sort AVANT tout import ROS."""
    import os
    import subprocess
    import sys
    env = {k: v for k, v in os.environ.items() if k != "ROS_DOMAIN_ID"}
    if domaine is not None:
        env["ROS_DOMAIN_ID"] = domaine
    script = MONDES.parent / "scripts" / "partenaire_sim_node"
    r = subprocess.run([sys.executable, str(script)], env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "43 seulement" in r.stderr


def test_le_noeud_n_est_lance_que_dans_les_mondes_qui_ont_le_modele():
    """Monde `rue` : pas de modèle, pas de nœud (il retenterait set_pose sans fin). La liste du lancement
    est confrontée aux fichiers : un monde qui gagne ou perd le modèle sans elle rougit."""
    launch = MONDES.parent / "launch" / "monde.launch.py"
    arbre = ast.parse(launch.read_text(encoding="utf-8"))
    liste = next(ast.literal_eval(n.value) for n in arbre.body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", None) == "MONDES_AVEC_PARTENAIRE")
    avec = sorted(f.stem for f in MONDES.glob("*.sdf") if re.search(r'<model name="partenaire">', f.read_text(encoding="utf-8")))
    assert sorted(liste) == avec == ["chantiers", "nantes", "stage"]


def test_a_nantes_il_part_devant_didier_ailleurs_a_sa_place_d_avant():
    """Dans le repère du robot (devant, à gauche). Parti dans son dos, « Suis-moi » suivait un passant."""
    arbre = ast.parse((MONDES.parent / "launch" / "monde.launch.py").read_text(encoding="utf-8"))
    valeurs = {n.targets[0].id: n.value for n in arbre.body
               if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    assert ast.literal_eval(valeurs["PLACE_PARTENAIRE"]) == {"nantes": (3.0, 0.0)}
    assert ast.literal_eval(valeurs["PLACE_PARTENAIRE_DEFAUT"]) == (-3.0, -3.0) == DEPART


def test_l_angle_de_la_vue_tourne_la_marche():
    # Vue « Face » (la caméra regarde Didier) : haut s'éloigne de la caméra, donc va derrière lui.
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(1, 0, 0.0, repere="didier", allure="normale", cap=0.0, angle=math.pi)
    assert m.avancer(0.25) == pytest.approx((-0.3, 0.0))
    # Vue changée flèche tenue : la direction suit la nouvelle image.
    m.commander(1, 0, 0.25, repere="didier", allure="normale", cap=0.0, angle=0.0)
    assert m.avancer(0.5) == pytest.approx((0.0, 0.0), abs=1e-9)
    # Caméra fixe : repère du monde, le cap de Didier ne compte pas.
    m = Marche((0.0, 0.0), t=0.0)
    m.commander(1, 0, 0.0, allure="normale", cap=1.0, angle=math.pi / 2)
    assert m.avancer(0.25) == pytest.approx((0.0, 0.3))
