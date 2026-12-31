"""reglages : config/corps_sur.yaml GRAVÉ en entier, bornes dures (§5.6, §6.2)."""
import copy
import dataclasses
import math
import re

import pytest
import yaml

from conftest import CONFIG_YAML
from didier_corps_sur.balayage import Temoin
from didier_corps_sur.geometrie import Caisse, PoseLidar
from didier_corps_sur.reglages import ReglagesError, charger_reglages, refuser_sim_hors_43, reglages_depuis

ATTENDU = {
    "terrain": "reel",
    "caisse": {"x_avant": 0.30, "x_arriere": -0.57, "demi_largeur": 0.40, "x_essieu": 0.10,
               "rayon_balayage": 0.65},
    "lidar": {"x": 0.33, "y": 0.0, "lacet_rad": 0.0, "hauteur_plan_m": 0.25,
              "masques_deg": [[90.0, 270.0]],
              "temoin": {"exige": False, "secteur_deg": None, "distance_m": None, "points_min": 0}},
    "balayage": {"portee_min_m": 0.05, "portee_max_m": 12.0, "rayons_min": 300, "age_max_reception_s": 0.25,
                 "avance_max_s": 0.2},
    "zones": {"marge_arret_m": 0.60, "marge_ralenti_m": 1.20, "facteur_ralenti": 0.5, "hysteresis_m": 0.05,
              "balayages_de_sortie": 3, "w_max_pivot_arret": 0.3},
    "couverture": {"part_aveugle_max": 0.10, "angulaire_aveugle_autorise": False, "w_max_aveugle": 0.3},
    "canaux": {"anim": {"v_max": 0.25, "w_max": 0.5}, "follow": {"v_max": 0.25, "w_max": 0.5},
               "web": {"v_max": 0.25, "w_max": 0.5}},
    "capteur": {"perime_s": 0.30, "sante_s": 1.0},
    "superviseur": {"exige": True, "perime_s": 1.0},
    "duree": {"duree_max_mouvement_s": 4.0, "pause_s": 1.0, "duree_max_pivot_s": 12.0},
}


def donnees():
    with open(CONFIG_YAML, encoding="utf-8") as f:
        return yaml.safe_load(f)


def avec(chemin, valeur, data=None):
    data = copy.deepcopy(data or ATTENDU)
    node = data
    cles = chemin.split(".")
    for cle in cles[:-1]:
        node = node[cle]
    node[cles[-1]] = valeur
    return data


def test_config_gravee():
    assert donnees() == ATTENDU


def test_config_du_package_chargee():
    r = charger_reglages(CONFIG_YAML, "42")
    assert r.terrain == "reel"
    assert r.caisse == Caisse(0.30, -0.57, 0.40, 0.10, 0.65)
    assert r.lidar == PoseLidar(0.33, 0.0, 0.0)
    assert r.balayage.masques_deg == ((90.0, 270.0),)
    assert r.garde.superviseur_exige is True
    assert r.filtre.angulaire_aveugle_autorise is False
    assert r.filtre.plafonds["follow"].v_max == 0.25


# Les huit bornes dures du §5.6, chacune franchie d'un cran.
BORNES = [
    ("zones.marge_arret_m", 0.59, "marge_arret_m"),
    ("zones.marge_ralenti_m", 0.89, "marge_ralenti_m"),
    ("capteur.perime_s", 0.31, "capteur.perime_s"),
    ("superviseur.perime_s", 1.01, "superviseur.perime_s"),
    ("zones.facteur_ralenti", 0.51, "facteur_ralenti"),
    ("canaux.web.v_max", 0.91, "canaux.web.v_max"),
    ("couverture.part_aveugle_max", 0.11, "part_aveugle_max"),
    ("terrain", "sim", "hors ROS_DOMAIN_ID=43"),
]


@pytest.mark.parametrize("chemin, valeur, message", BORNES)
def test_borne_dure_franchie_refusee(chemin, valeur, message):
    with pytest.raises(ReglagesError, match=message):
        reglages_depuis(avec(chemin, valeur), "42")


def test_huit_messages_distincts():
    messages = set()
    for chemin, valeur, _ in BORNES:
        with pytest.raises(ReglagesError) as e:
            reglages_depuis(avec(chemin, valeur), "42")
        messages.add(str(e.value))
    assert len(messages) == 8


@pytest.mark.parametrize("chemin, valeur", [
    ("zones.marge_arret_m", 0.60), ("zones.marge_ralenti_m", 0.90), ("capteur.perime_s", 0.30),
    ("superviseur.perime_s", 1.0), ("zones.facteur_ralenti", 0.5), ("canaux.anim.v_max", 0.9),
    ("couverture.part_aveugle_max", 0.10),
])
def test_bornes_exactes_acceptees(chemin, valeur):
    reglages_depuis(avec(chemin, valeur), "42")


@pytest.mark.parametrize("domaine", ["43", " 43\n"])   # D12 (L5-2b) : lu par le contrat
def test_terrain_sim_en_domaine_43_accepte(domaine):
    assert reglages_depuis(avec("terrain", "sim"), domaine).terrain == "sim"
    refuser_sim_hors_43(True, domaine)


def test_terrain_reel_accepte_en_sim():
    # CS12 : la configuration du robot réel est jouée en sim.
    reglages_depuis(ATTENDU, "43")
    refuser_sim_hors_43(True, "43")          # T33 : et en use_sim_time, en domaine 43


@pytest.mark.parametrize("domaine", ["42", None, "", "44", "4_3", "+43", "043"])
def test_use_sim_time_refuse_hors_du_domaine_43(domaine):
    """T33 (L5-1b) : sur le vrai robot (42), sans /clock, le corps sûr ne compterait plus ses délais."""
    with pytest.raises(ReglagesError, match="use_sim_time refusé hors ROS_DOMAIN_ID=43"):
        refuser_sim_hors_43(True, domaine)
    refuser_sim_hors_43(False, domaine)


@pytest.mark.parametrize("chemin, valeur", [
    ("canaux.follow.v_max", -0.2),       # inverserait le sens
    ("canaux.follow.v_max", 0.0),
    ("canaux.web.w_max", -1.0),
    ("zones.facteur_ralenti", -0.5),
    ("couverture.w_max_aveugle", 0.0),
    ("zones.balayages_de_sortie", 0),
    ("zones.balayages_de_sortie", 2.5),
    ("balayage.rayons_min", "300"),
    ("superviseur.exige", "oui"),
    ("terrain", "rue"),
    ("caisse.x_essieu", 0.30),            # invariant du pivot : 0,65 > 0,55
    ("lidar.masques_deg", [[90.0]]),
    ("lidar.masques_deg", [[float("nan"), 10.0]]),
])
def test_valeurs_absurdes_refusees(chemin, valeur):
    with pytest.raises(ReglagesError):
        reglages_depuis(avec(chemin, valeur), "42")


def test_invariant_du_pivot_dans_le_message():
    with pytest.raises(ReglagesError, match="invariant du pivot"):
        reglages_depuis(avec("caisse.x_essieu", 0.30), "42")


def test_reglage_manquant_refuse():
    data = copy.deepcopy(ATTENDU)
    del data["capteur"]["perime_s"]
    with pytest.raises(ReglagesError, match="capteur.perime_s"):
        reglages_depuis(data, "42")


def test_temoin_exige_complet():
    temoin = {"exige": True, "secteur_deg": [175.0, 185.0], "distance_m": [0.06, 0.10], "points_min": 5}
    r = reglages_depuis(avec("lidar.temoin", temoin), "42")
    assert r.balayage.temoin.points_min == 5
    with pytest.raises(ReglagesError):
        reglages_depuis(avec("lidar.temoin", dict(temoin, points_min=0)), "42")


def test_fichier_absent_refuse(tmp_path):
    with pytest.raises(ReglagesError, match="illisible"):
        charger_reglages(str(tmp_path / "absent.yaml"), "42")


# --- T70 (T60 suite, 06/12) : chaque borne NUMÉRIQUE jouée des deux côtés ------------------------
# (chemin, dernière valeur acceptée, première refusée, fragment du message de refus, autres
# réglages posés avant), pour chaque canal. Les bornes à tolérance (EPS = 1e-9, « 0,60 + 0,30 =
# 0,8999… ») : la borne ± 1e-9 est encore acceptée, le flottant suivant (`math.nextafter`) refusé.
# Le fragment prouve que le refus vient de CE contrôle (pas de l'invariant du pivot qui suit).
# Hors tableau : les contrôles de TYPE (nombre, entier, booléen, paire, liste), joués plus haut
# et dans test_un_booleen_n_est_pas_un_nombre ; secteur_deg du témoin n'a pas de borne.

TEMOIN_EXIGE = [("lidar.temoin", {"exige": True, "secteur_deg": [175.0, 185.0],
                                  "distance_m": [0.06, 0.10], "points_min": 5})]
# Caisse réduite à presque rien autour d'un disque de pivot minuscule : seul le contrôle visé parle.
CAISSE_MINUSCULE = [("caisse.x_essieu", 0.30), ("caisse.rayon_balayage", 1e-9)]

BORNES_DEUX_COTES = [
    ("caisse.x_arriere", 0.30 - 1e-9, 0.30, "caisse : x_arriere doit être < x_avant", CAISSE_MINUSCULE),
    ("caisse.demi_largeur", 1e-9, 0.0, "demi_largeur et rayon_balayage", CAISSE_MINUSCULE),
    ("caisse.rayon_balayage", 1e-9, 0.0, "demi_largeur et rayon_balayage", []),
    ("lidar.temoin.distance_m", [1e-9, 0.10], [0.0, 0.10], "temoin.distance_m : 0 < min < max", TEMOIN_EXIGE),
    ("lidar.temoin.distance_m", [0.06, 0.06 + 1e-9], [0.06, 0.06], "temoin.distance_m : 0 < min < max",
     TEMOIN_EXIGE),
    ("lidar.temoin.points_min", 1, 0, "temoin.points_min : au moins 1", TEMOIN_EXIGE),
    ("balayage.portee_min_m", 0.0, -1e-9, "balayage.portee_min_m : entre 0 et 0.1 m", []),
    ("balayage.portee_min_m", 0.10, 0.11, "balayage.portee_min_m : entre 0 et 0.1 m", []),
    ("balayage.portee_max_m", 3.0, 2.99, "balayage.portee_max_m : au moins 3.0 m", []),
    ("balayage.rayons_min", 1, 0, "balayage.rayons_min : au moins 1", []),
    ("balayage.age_max_reception_s", 1e-9, 0.0, "balayage.age_max_reception_s : au plus 0.5 s et > 0", []),
    ("balayage.age_max_reception_s", 0.5, 0.51, "balayage.age_max_reception_s : au plus 0.5 s et > 0", []),
    ("balayage.avance_max_s", 0.5, 0.51, "balayage.avance_max_s : entre 0 et 0.5 s", []),
    ("balayage.avance_max_s", 0.0, -1e-9, "balayage.avance_max_s : entre 0 et 0.5 s", []),
    ("zones.marge_arret_m", 0.60 - 1e-9, math.nextafter(0.60 - 1e-9, -math.inf), "zones.marge_arret_m : au moins 0.6 m", []),
    ("zones.marge_ralenti_m", 0.60 + 0.30 - 1e-9, math.nextafter(0.60 + 0.30 - 1e-9, -math.inf), "zones.marge_ralenti_m : au moins", []),
    ("zones.marge_ralenti_m", 0.80 + 0.30 - 1e-9, 0.95, "zones.marge_ralenti_m : au moins",
     [("zones.marge_arret_m", 0.80)]),
    ("zones.hysteresis_m", 0.0, -1e-9, "zones.hysteresis_m : ≥ 0", []),
    ("zones.balayages_de_sortie", 1, 0, "zones.balayages_de_sortie : au moins 1", []),
    ("zones.facteur_ralenti", 0.0, -1e-9, "zones.facteur_ralenti : entre 0 et 0.5", []),
    ("zones.facteur_ralenti", 0.5 + 1e-9, math.nextafter(0.5 + 1e-9, math.inf), "zones.facteur_ralenti : entre 0 et 0.5", []),
    ("couverture.part_aveugle_max", 0.0, -1e-9, "couverture.part_aveugle_max : au plus 0.1", []),
    ("couverture.part_aveugle_max", 0.10 + 1e-9, math.nextafter(0.10 + 1e-9, math.inf), "couverture.part_aveugle_max : au plus 0.1", []),
    ("couverture.w_max_aveugle", 1e-9, 0.0, "couverture.w_max_aveugle : > 0", []),
    ("canaux.anim.v_max", 1e-9, 0.0, "canaux.anim.v_max : au plus 0.9 m/s et > 0", []),
    ("canaux.anim.v_max", 0.9 + 1e-9, math.nextafter(0.9 + 1e-9, math.inf), "canaux.anim.v_max : au plus 0.9 m/s et > 0",
     []),
    ("canaux.anim.w_max", 1e-9, 0.0, "canaux.anim.w_max : au plus 1.5 rad/s et > 0", []),
    ("canaux.anim.w_max", 1.5, 1.51, "canaux.anim.w_max : au plus 1.5 rad/s et > 0", []),
    ("canaux.follow.v_max", 1e-9, 0.0, "canaux.follow.v_max : au plus 0.9 m/s et > 0", []),
    ("canaux.follow.v_max", 0.9 + 1e-9, math.nextafter(0.9 + 1e-9, math.inf), "canaux.follow.v_max : au plus 0.9 m/s et > 0",
     []),
    ("canaux.follow.w_max", 1e-9, 0.0, "canaux.follow.w_max : au plus 1.5 rad/s et > 0", []),
    ("canaux.follow.w_max", 1.5, 1.51, "canaux.follow.w_max : au plus 1.5 rad/s et > 0", []),
    ("canaux.web.v_max", 1e-9, 0.0, "canaux.web.v_max : au plus 0.9 m/s et > 0", []),
    ("canaux.web.v_max", 0.9 + 1e-9, math.nextafter(0.9 + 1e-9, math.inf), "canaux.web.v_max : au plus 0.9 m/s et > 0",
     []),
    ("canaux.web.w_max", 1e-9, 0.0, "canaux.web.w_max : au plus 1.5 rad/s et > 0", []),
    ("canaux.web.w_max", 1.5, 1.51, "canaux.web.w_max : au plus 1.5 rad/s et > 0", []),
    ("capteur.perime_s", 1e-9, 0.0, "capteur.perime_s : au plus 0.3 s", []),
    ("capteur.perime_s", 0.30 + 1e-9, math.nextafter(0.30 + 1e-9, math.inf), "capteur.perime_s : au plus 0.3 s", []),
    ("superviseur.perime_s", 1e-9, 0.0, "superviseur.perime_s : au plus 1.0 s", []),
    ("superviseur.perime_s", 1.0 + 1e-9, math.nextafter(1.0 + 1e-9, math.inf), "superviseur.perime_s : au plus 1.0 s", []),
    ("capteur.sante_s", 0.0, -1e-9, "capteur.sante_s : ≥ 0", []),
    ("duree.duree_max_mouvement_s", 1e-9, 0.0, "duree.duree_max_mouvement_s : > 0 attendu", []),
    ("duree.duree_max_mouvement_s", 10.0, 10.01, "duree.duree_max_mouvement_s : au plus 10.0 s sur le robot", []),
    ("duree.pause_s", 0.5, 0.49, "duree.pause_s : au moins 0.5 s", []),
    # T90-a (06/12) : pivot pur en zone ARRET à 0,3 rad/s au plus ; pivot d'au plus 15 s.
    ("zones.w_max_pivot_arret", 1e-9, 0.0, "zones.w_max_pivot_arret : au plus 0.3 rad/s et > 0", []),
    ("zones.w_max_pivot_arret", 0.3 + 1e-9, math.nextafter(0.3 + 1e-9, math.inf),
     "zones.w_max_pivot_arret : au plus 0.3 rad/s et > 0", []),
    ("duree.duree_max_pivot_s", 1e-9, 0.0, "duree.duree_max_pivot_s : au plus 15.0 s et > 0", []),
    ("duree.duree_max_pivot_s", 15.0 + 1e-9, math.nextafter(15.0 + 1e-9, math.inf),
     "duree.duree_max_pivot_s : au plus 15.0 s et > 0", []),
]


def avec_tout(paires):
    data = ATTENDU
    for chemin, valeur in paires:
        data = avec(chemin, valeur, data)
    return data


@pytest.mark.parametrize("chemin, acceptee, refusee, fragment, autres", BORNES_DEUX_COTES,
                         ids=[f"{b[0]}={b[1]!r}|{b[2]!r}" for b in BORNES_DEUX_COTES])
def test_borne_jouee_des_deux_cotes(chemin, acceptee, refusee, fragment, autres):
    reglages_depuis(avec_tout(autres + [(chemin, acceptee)]), "42")
    with pytest.raises(ReglagesError, match=re.escape(fragment)):
        reglages_depuis(avec_tout(autres + [(chemin, refusee)]), "42")


def test_un_booleen_n_est_pas_un_nombre():
    # True vaut 1 en Python : sante_s = True passerait la borne (≥ 0) sans ce refus explicite.
    with pytest.raises(ReglagesError, match=re.escape("capteur.sante_s : nombre fini attendu (reçu True)")):
        reglages_depuis(avec("capteur.sante_s", True), "42")
    with pytest.raises(ReglagesError, match=re.escape("lidar.masques_deg[0] : paire [a, b] de nombres finis")):
        reglages_depuis(avec("lidar.masques_deg", [[True, 270.0]]), "42")


def test_hauteur_du_plan_lue_et_exigee():
    assert reglages_depuis(ATTENDU, "42").hauteur_plan_m == 0.25
    data = copy.deepcopy(ATTENDU)
    del data["lidar"]["hauteur_plan_m"]
    with pytest.raises(ReglagesError, match=re.escape("réglage manquant : lidar.hauteur_plan_m")):
        reglages_depuis(data, "42")


def test_temoin_non_exige_valeurs_neutres():
    assert reglages_depuis(ATTENDU, "42").balayage.temoin == Temoin(False, (0.0, 0.0), (0.0, 0.0), 0)


def test_message_de_l_invariant_du_pivot():
    # Disque de pivot (rayon 0,65) centré sur l'avant de la caisse : il en sort de 0,65 m, 0,55 admis.
    with pytest.raises(ReglagesError) as e:
        reglages_depuis(avec("caisse.x_essieu", 0.30), "42")
    assert str(e.value) == ("invariant du pivot violé : le disque balayé sort de 0.650 m de la caisse, "
                            "au plus 0.550 m admis")


def test_reglages_figes():
    r = reglages_depuis(ATTENDU, "42")
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.terrain = "sim"
