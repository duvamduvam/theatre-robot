"""Monde `nantes` (l'île à l'échelle 1) : ce que la régie et le launch attendent de ses fichiers GÉNÉRÉS
(didier_sim/outils/monde_nantes/gen.py)."""
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

PACKAGES = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PACKAGES / "didier_rehearsal"))
sys.path.insert(0, str(PACKAGES / "didier_rehearsal" / "tools"))
from didier_rehearsal.route import load_route, load_tours  # noqa: E402
import compute_tours  # noqa: E402

CONFIG = PACKAGES / "didier_rehearsal" / "config"
SDF = PACKAGES / "didier_sim" / "worlds" / "nantes.sdf"


@pytest.fixture(scope="module")
def route():
    return load_route(yaml.safe_load((CONFIG / "nantes.yaml").read_text(encoding="utf-8")))


def _ecart_trace(route, x, y):
    return min(math.dist((x, y), (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
               for a, b in zip(route.waypoints, route.waypoints[1:])
               for t in [max(0.0, min(1.0, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / math.dist(a, b) ** 2))])


def test_les_vingt_neuf_objets_se_declenchent_en_suivant_la_route(route):
    assert len(route.pois) == 29
    assert (route.pois[0].name, route.pois[-1].name) == ("nefs", "titan_grise")
    for p in route.pois:
        assert _ecart_trace(route, p.x, p.y) <= p.radius - 0.9, p.name


def test_les_tours_sont_a_jour():
    texte = compute_tours.render(compute_tours.compute_tours(SDF, CONFIG / "nantes.yaml"))
    assert texte == (CONFIG / "nantes_tours.yaml").read_text(encoding="utf-8")


def test_les_tours_sont_acceptes_par_le_regisseur(route):
    assert len(load_tours(yaml.safe_load((CONFIG / "nantes_tours.yaml").read_text(encoding="utf-8")), route.pois)) >= 5


def test_les_sept_departs_sont_sur_le_trace(route):
    departs = yaml.safe_load((SDF.parent / "nantes.departs.yaml").read_text(encoding="utf-8"))
    assert list(departs) == ["nefs", "elephant", "mail", "grue_jaune", "anneaux", "hangar_bananes", "titan_grise"]
    for nom, d in departs.items():
        assert _ecart_trace(route, d["x"], d["y"]) <= 5.5, nom


def test_les_maillages_et_textures_du_monde_existent():
    sdf = SDF.read_text(encoding="utf-8")
    fichiers = set(re.findall(r"model://nantes/([\w./-]+)", sdf))
    assert len(fichiers) > 30
    assert [f for f in sorted(fichiers) if not (PACKAGES / "didier_sim" / "models" / "nantes" / f).is_file()] == []
    assert '<world name="stage">' in sdf        # contrat du pont LED


def test_les_passants_restent_hors_du_chemin(route):
    sdf = SDF.read_text(encoding="utf-8")
    ou = re.findall(r'<model name="passant_\d+"><static>true</static><pose>(\S+) (\S+) 0 0 0 \S+</pose>.*?<collision', sdf)
    assert len(ou) == 36
    # 4,2 m du tracé : le ralentissement du corps sûr n'y voit personne quand Didier suit la route.
    assert min(_ecart_trace(route, float(x), float(y)) for x, y in ou) > 4.2


def test_la_camera_public_est_fixe_et_cadre_didier_au_depart_anneaux():
    """T218 : seule caméra du monde, 5 m devant le départ par défaut ; Didier et 2 m autour dans l'image, rien devant."""
    monde = ET.parse(SDF).getroot().find("world")
    assert len(list(monde.iter("sensor"))) == 1
    modele = next(m for m in monde.findall("model") if m.get("name") == "camera_public")
    assert modele.findtext("static") == "true"
    assert modele.find(".//collision") is None and modele.find(".//inertial") is None
    capteur = modele.find("link/sensor")
    assert capteur.findtext("topic") == "camera_public/image_raw"
    assert [capteur.findtext(c) for c in ("camera/image/width", "camera/image/height", "update_rate")] == ["640", "480", "20"]

    cx, cy, cz, roulis, plongee, lacet = (float(v) for v in modele.findtext("pose").split())
    depart = yaml.safe_load((SDF.parent / "nantes.departs.yaml").read_text(encoding="utf-8"))["anneaux"]
    assert (roulis, cz) == (0.0, 1.6)
    assert math.dist((cx, cy), (depart["x"], depart["y"])) == pytest.approx(5.0, abs=0.02)
    assert math.cos(lacet - depart["lacet"]) == pytest.approx(-1.0, abs=1e-4)      # face à lui

    focale = 320 / math.tan(float(capteur.findtext("camera/horizontal_fov")) / 2)
    for k in range(36):
        for z in (0.0, 1.4):                    # du sol au-dessus de sa tête (1,09 m)
            dx = depart["x"] + 2 * math.cos(k * math.pi / 18) - cx
            dy = depart["y"] + 2 * math.sin(k * math.pi / 18) - cy
            avant, gauche = math.cos(lacet) * dx + math.sin(lacet) * dy, -math.sin(lacet) * dx + math.cos(lacet) * dy
            profondeur = math.cos(plongee) * avant - math.sin(plongee) * (z - cz)
            haut = math.sin(plongee) * avant + math.cos(plongee) * (z - cz)
            assert abs(focale * gauche / profondeur) <= 300 and abs(focale * haut / profondeur) <= 220

    # Ni obstacle, ni passant, ni arbre à moins de 2 m de l'axe caméra-Didier (sols et maillages fusionnés à part).
    for m in monde.findall("model"):
        if m.get("name") in ("esplanade", "bordure_quai", "camera_public"):
            continue
        mx, my, _, _, _, ml = (float(v) for v in (m.findtext("pose") or "0 0 0 0 0 0").split())
        for e in (*m.iter("collision"), *(v for v in m.iter("visual") if m.get("name") != "nantes")):
            ex, ey = (float(v) for v in (e.findtext("pose") or "0 0").split()[:2])
            x, y = mx + ex * math.cos(ml) - ey * math.sin(ml), my + ex * math.sin(ml) + ey * math.cos(ml)
            t = max(0.0, min(1.0, ((x - cx) * (depart["x"] - cx) + (y - cy) * (depart["y"] - cy)) / 25))
            ecart = math.dist((x, y), (cx + t * (depart["x"] - cx), cy + t * (depart["y"] - cy)))
            assert ecart > 2.0, (m.get("name"), e.get("name"), ecart)


def _boites(modele):
    """[(x, y, cap, longueur, largeur, dessus)] des boîtes solides d'un modèle du monde."""
    corps = re.search(rf'<model name="{modele}">.*?</model>', SDF.read_text(encoding="utf-8"), re.S).group(0)
    return [(x, y, cap, lg, la, z + h / 2) for x, y, z, cap, lg, la, h in (
        map(float, m) for m in re.findall(r"<pose>(\S+) (\S+) (\S+) 0 0 (\S+)</pose><geometry><box><size>(\S+) (\S+) (\S+)</size>", corps))]


def test_du_sol_solide_jusque_sous_la_bordure_du_quai():
    """T242 : Didier a basculé dans 2 m de pavés sans rien dessous, au pied des Anneaux."""
    sols = _boites("esplanade")
    assert {round(s[5], 3) for s in sols} == {0.0}            # toutes les dalles au même niveau : aucune marche

    def porte(x, y):
        return any(abs((x - sx) * math.cos(c) + (y - sy) * math.sin(c)) <= lg / 2
                   and abs((y - sy) * math.cos(c) - (x - sx) * math.sin(c)) <= la / 2 for sx, sy, c, lg, la, _ in sols)

    assert porte(-523.52, -257.71) and porte(-524.4, -256.1)  # où il a basculé, et plus près de la bordure
    vides = []
    for bx, by, cap, lg, _, _ in _boites("bordure_quai"):
        # Côté terre : celui des deux où une dalle porte à 3 m.
        cotes = [s for s in (1, -1) if porte(bx - math.sin(cap) * 3 * s, by + math.cos(cap) * 3 * s)]
        for s in cotes[:1] or [0]:
            for d in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0):
                for k in range(int(lg) + 1):
                    u = -lg / 2 + lg * (k + 0.5) / (int(lg) + 1)
                    x, y = bx + math.cos(cap) * u - math.sin(cap) * d * s, by + math.sin(cap) * u + math.cos(cap) * d * s
                    if s == 0 or not porte(x, y):
                        vides.append((round(x, 1), round(y, 1)))
    assert vides == []


def test_les_dix_huit_anneaux_sont_solides():
    assert [(lg, la, z) for *_, lg, la, z in _boites("anneaux_solides")] == [(4.4, 0.4, 2.0)] * 18
