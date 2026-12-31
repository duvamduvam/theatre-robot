"""L'outil des masques parle la même langue que le corps sûr (T309, relecture adverse du 31/12)."""
import importlib.util
import math
import pathlib
import sys

import pytest

from didier_corps_sur.balayage import ParametresBalayage, Temoin, lire_balayage
from didier_corps_sur.geometrie import Caisse, PoseLidar

OUTIL = pathlib.Path(__file__).resolve().parents[1] / "tools" / "mesurer_masques.py"
N = 720
INC = 2 * math.pi / N


@pytest.fixture
def outil():
    spec = importlib.util.spec_from_file_location("mesurer_masques", OUTIL)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module     # les dataclasses de l'outil s'y cherchent
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("contact", [0.03, 0.0, -math.inf])
def test_le_corps_colle_au_lidar_est_masque(outil, contact):
    """Un retour du corps sous la portée minimale n'était pas masqué : obstacle au contact pour toujours."""
    ranges = [contact if 260 <= i <= 460 else math.inf for i in range(N)]
    balayage = outil.Balayage(ranges=ranges, angle_min=0.0, angle_increment=INC, range_min=0.05, range_max=12.0)
    caisse, pose = Caisse(), PoseLidar(0.33, 0.0, 0.0)
    masques = [tuple(m) for m in outil.analyser([balayage] * 5, caisse, pose).masques_deg]
    assert masques
    params = ParametresBalayage(portee_min_m=0.05, portee_max_m=12.0, rayons_min=300, age_max_reception_s=0.25,
                                avance_max_s=0.2, masques_deg=tuple(masques),
                                temoin=Temoin(False, (0.0, 0.0), (0.0, 0.0), 0))
    lecture = lire_balayage(params, caisse, pose, 10.0, 9.9, 10.05, 0.0, INC, ranges)
    assert (lecture.valide, lecture.points_valides, lecture.d_min_m) == (True, 0, math.inf)


def test_un_retour_trop_pres_survit_a_la_capture(outil):
    """T311 : -inf devenait None, relu +inf : « rien vu », donc jamais masqué."""
    assert [outil.en_json(r) for r in (1.5, -math.inf, math.inf, math.nan)] == [1.5, 0.0, None, None]


@pytest.mark.parametrize("vus, attendu", [(711, [-2.0, -3.0]), (712, [-2.0, -2.5]), (713, [-180.0, 180.0]), (720, [-180.0, 180.0])])
def test_un_masque_d_un_tour_presque_entier_reste_un_tour(outil, vus, attendu):
    """T311 : élargi à 359,99°, il s'arrondissait en [a, a], qui ne masque rien."""
    assert outil._indices_en_masques(range(vus), N, 0.0, INC) == [attendu]


def test_l_arrondi_ne_vide_pas_un_masque(outil):
    pas = math.radians(355.998 / 700)
    assert outil._indices_en_masques(range(701), N, 0.0, pas) == [[-180.0, 180.0]]


def test_un_temoin_tout_pres_donne_une_distance_que_corps_sur_accepte(outil):
    """T311 : à 5,02 cm, le minimum s'écrivait 0,0 et corps_sur.yaml était refusé au lancement."""
    ranges = [0.0502 if 300 <= i <= 420 else math.inf for i in range(N)]
    b = outil.Balayage(ranges=ranges, angle_min=0.0, angle_increment=INC, range_min=0.05, range_max=12.0)
    temoin = outil.analyser([b] * 5, Caisse(), PoseLidar(0.33, 0.0, 0.0)).temoin
    assert temoin["exige"] and temoin["distance_m"] == [0.001, 0.1]
