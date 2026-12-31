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


@pytest.mark.parametrize("contact", [0.03, 0.0, -math.inf])
def test_le_corps_colle_au_lidar_est_masque(contact):
    """Un retour du corps sous la portée minimale n'était pas masqué : obstacle au contact pour toujours."""
    spec = importlib.util.spec_from_file_location("mesurer_masques", OUTIL)
    outil = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = outil      # les dataclasses de l'outil s'y cherchent
    spec.loader.exec_module(outil)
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
