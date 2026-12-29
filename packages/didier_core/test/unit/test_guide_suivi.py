"""Suivre David, pas un passant (spec-suiveur-sim.md §3 bis) : la décision, sans ROS. Valeurs GRAVÉES,
angles en degrés ; contrôlé par mutation (rapportée dans la PR)."""
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from didier_core.move import guide_suivi as g
from didier_core.move.follow_control import FollowConfig

PACKAGES = Path(__file__).resolve().parents[3]


def _guide(degres=0.0, ms=0):
    """Didier en (0, 0), cap 0 ; David à 10 m, `degres` à sa gauche."""
    guide = g.GuideSuivi(max_ang=0.6, pas_ang=0.15)
    _placer(guide, degres, ms)
    return guide


def _placer(guide, degres, ms):
    guide.pose_didier(0.0, 0.0, 0.0, ms)
    guide.position_david(10 * math.cos(math.radians(degres)), 10 * math.sin(math.radians(degres)), ms)


def test_cas_releve_en_seance_david_derriere_a_gauche():
    """29/12 : David 7,9 m derrière Didier. Au plus court, c'est par la GAUCHE (anti-horaire, ω > 0), 164°."""
    didier, david = (-517.05, -264.25, -1.62), (-514.50, -256.74)
    assert math.degrees(g.ecart_de_cap(didier, david)) == pytest.approx(164.06, abs=0.1)
    guide = g.GuideSuivi(max_ang=0.6, pas_ang=0.15)
    guide.pose_didier(*didier, 0)
    guide.position_david(*david, 0)
    assert guide.avancer(0) == ("tourne", pytest.approx(0.15), ())


@pytest.mark.parametrize("lacet, david, attendu", [
    (0.0, (1, 1), 45.0), (0.0, (1, -1), -45.0), (0.0, (-1, 0.1), 174.29), (0.0, (-1, -0.1), -174.29),
    (3.0, (-1, -0.1), 13.82),      # de part et d'autre de ±180° : jamais le grand tour
    (-3.0, (-1, 0.1), -13.82), (6.0, (1, 0), 16.23),
])
def test_au_plus_court(lacet, david, attendu):
    assert math.degrees(g.ecart_de_cap((0.0, 0.0, lacet), david)) == pytest.approx(attendu, abs=0.01)


@pytest.mark.parametrize("z, w, degres", [(0.0, 1.0, 0.0), (0.70710678, 0.70710678, 90.0), (-0.70710678, 0.70710678, -90.0)])
def test_lacet(z, w, degres):
    assert math.degrees(g.lacet_depuis_quaternion(z, w)) == pytest.approx(degres, abs=1e-4)


def _tenu(ms=0):
    """David désigné et tenu : une boîte de lui acceptée à `ms`."""
    guide = _guide(0.0, ms)
    assert guide.avancer(ms) == ("face", 0.0, ("on",))
    assert guide.accepter(0.0, ms) is True
    return guide


def test_david_tenu_rotation_au_dela_de_20_degres_finie_sous_10():
    guide = _tenu()
    _placer(guide, 19.0, 0)
    assert guide.avancer(0) == ("face", 0.0, ())              # 19° : dans l'axe
    phases = []
    for degres in (21.0, 19.0, 11.0, 9.0, 11.0, 19.0, 21.0):
        _placer(guide, degres, 0)
        phases.append(guide.avancer(0)[0])
    assert phases == ["tourne", "tourne", "tourne", "face", "tourne", "tourne", "tourne"]   # désigné, pas encore tenu


@pytest.mark.parametrize("degres, phase, ordres", [
    (9.9, "face", ("on",)), (-9.9, "face", ("on",)), (10.1, "tourne", ()), (-10.1, "tourne", ()), (19.0, "tourne", ())])
def test_au_depart_il_va_jusque_sous_10_degres_avant_de_designer(degres, phase, ordres):
    """§3 bis, règle 8 a : à 15°, un passant plus centré serait désigné à la place de David."""
    guide = _guide(degres)
    assert guide.avancer(0)[::2] == (phase, ordres)


def test_avant_de_designer_de_nouveau_il_revient_sous_10_degres():
    """Tenu, à 15° : rien. Plus vu depuis 1 s : il tourne d'abord, et ne désigne que face à lui."""
    guide = _tenu()
    _placer(guide, 15.0, 999)
    assert guide.avancer(999) == ("face", 0.0, ())
    _placer(guide, 15.0, 1000)
    assert guide.avancer(1000) == ("tourne", pytest.approx(0.15), ())
    _placer(guide, 9.0, 1100)
    assert guide.avancer(1100) == ("face", 0.0, ("on",))


def test_le_temps_de_rotation_se_cumule_jusqu_a_une_boite_de_david():
    guide = _guide(90.0)
    cumuls = []
    # deux rotations, une désignation, la position perdue (à l'arrêt : pas compté), une troisième rotation
    for ms, degres in ((0, 90), (300, 90), (500, 0), (900, 0), (1000, 50), (1200, None), (3300, None), (3400, 50), (3500, 0)):
        if degres is None:
            guide._david = None
        else:
            _placer(guide, degres, ms)
        guide.avancer(ms)
        cumuls.append(guide.rotation_ms)
    assert cumuls == [0, 300, 500, 500, 500, 700, 700, 700, 800]
    assert guide.accepter(0.9, 3500) is False
    assert guide.rotation_ms == 800                            # un passant n'efface rien
    assert guide.accepter(0.0, 3500) is True
    assert guide.rotation_ms == 0


@pytest.mark.parametrize("degres, signe", [(90.0, 1), (-90.0, -1)])
def test_vitesse_de_rotation_en_rampe_et_bornee(degres, signe):
    guide = _guide(degres)
    assert [guide.avancer(0)[1] for _ in range(6)] == pytest.approx([signe * v for v in (0.15, 0.3, 0.45, 0.6, 0.6, 0.6)])


def test_designe_une_fois_face_a_lui_et_a_chaque_fin_de_rotation():
    guide = _guide(164.0)
    assert [guide.avancer(0)[2] for _ in range(3)] == [(), (), ()]
    _placer(guide, 5.0, 0)
    assert [guide.avancer(0)[2] for _ in range(3)] == [("on",), (), ()]
    _placer(guide, 40.0, 0)
    assert guide.avancer(0)[2] == ()
    _placer(guide, 5.0, 0)
    assert guide.avancer(0)[2] == ("on",)


def test_champ_de_la_camera_celui_du_modele():
    racine = ET.parse(PACKAGES / "didier_description" / "urdf" / "dadou_robot_gz.urdf.xacro").getroot()
    champs = [c.findtext("camera/horizontal_fov") for c in racine.iter("sensor") if c.get("name") == "camera"]
    assert (champs, g.CHAMP_CAMERA_RAD) == (["1.047"], 1.047)


@pytest.mark.parametrize("degres, azimut", [(0.0, 0.0), (10.0, -0.3055), (-10.0, 0.3055), (20.0, -0.6306), (-29.99, 0.9997)])
def test_azimut_attendu_en_tangente_et_a_gauche_negatif(degres, azimut):
    """Bord de l'image (30°) = 1 ; une projection linéaire dirait 0,333 à 10° et 0,667 à 20°."""
    assert g.azimut_attendu(math.radians(degres)) == pytest.approx(azimut, abs=0.0005)


@pytest.mark.parametrize("azimut, acceptee", [
    (-0.31, True), (-0.60, True), (-0.61, False), (-0.01, True), (0.0, False), (0.31, False)])
def test_une_boite_n_est_admise_qu_a_l_azimut_de_david(azimut, acceptee):
    """David à 10° à gauche : attendu -0,3055, à 0,3 près."""
    guide = _guide(0.0)
    guide.avancer(0)
    _placer(guide, 10.0, 0)
    assert guide.accepter(azimut, 0) is acceptee


def test_aucune_boite_avant_la_designation_pendant_la_rotation_ou_hors_de_l_axe():
    guide = _guide(0.0)
    assert guide.accepter(0.0, 0) is False                     # pas encore désigné
    guide.avancer(0)
    assert guide.accepter(0.0, 0) is True
    _placer(guide, 21.0, 0)
    guide.avancer(0)
    _placer(guide, 12.0, 0)
    assert guide.accepter(-0.368, 0) is False                  # il tourne encore (pas sous 10°)
    _placer(guide, 5.0, 0)
    guide.avancer(0)
    _placer(guide, 180.0, 0)                                   # tan(180°) = 0 : la personne d'en face n'est pas lui
    assert guide.accepter(0.0, 0) is False


def _passant(guide, debut, fin, pas=100):
    """Un passant tenu au bord droit, David en face -> [(instant, ordres)] non vides."""
    ordres = []
    for ms in range(debut, fin + 1, pas):
        _placer(guide, 0.0, ms)
        assert guide.accepter(0.9, ms) is False
        ordre = guide.avancer(ms)[2]
        if ordre:
            ordres.append((ms, ordre))
    return ordres


def test_mauvaise_personne_tenue_une_seconde_on_designe_de_nouveau_une_fois_par_seconde():
    guide = _guide(0.0)
    guide.avancer(0)
    assert _passant(guide, 100, 3400) == [(1000, ("off", "on")), (2000, ("off", "on")), (3000, ("off", "on"))]


def test_personne_a_l_image_meme_remede_une_fois_par_seconde():
    """§3 bis, règle 8 c : la vision muette, David dans l'axe."""
    guide = _tenu()
    ordres = []
    for ms in range(100, 3401, 100):
        _placer(guide, 0.0, ms)
        ordres.append((ms, guide.avancer(ms)[2]))
    assert [o for o in ordres if o[1]] == [(1000, ("off", "on")), (2000, ("off", "on")), (3000, ("off", "on"))]


def test_david_revu_remet_le_compte_de_la_mauvaise_personne_a_zero():
    guide = _guide(0.0)
    guide.avancer(0)
    assert _passant(guide, 100, 900) == []
    assert guide.accepter(0.0, 1050) is True
    assert _passant(guide, 1100, 2000) == []
    assert _passant(guide, 2100, 2100) == [(2100, ("off", "on"))]


def test_position_ou_cap_absents_ou_vieux_de_plus_de_2_s_inconnu():
    guide = g.GuideSuivi(0.6, 0.15)
    assert guide.avancer(0) == ("inconnu", 0.0, ())
    guide.position_david(-5.0, 0.0, 0)
    assert guide.avancer(0)[0] == "inconnu"                    # sans le cap de Didier
    guide = g.GuideSuivi(0.6, 0.15)
    guide.pose_didier(0.0, 0.0, 0.0, 0)
    assert guide.avancer(0)[0] == "inconnu"                    # sans la position de David
    for vieux in ("david", "didier"):
        guide = _guide(0.0)
        guide.avancer(0)
        if vieux == "david":
            guide.pose_didier(0.0, 0.0, 0.0, 2001)
        else:
            guide.position_david(10.0, 0.0, 2001)
        assert (guide.accepter(0.0, 2000), guide.avancer(2000)[0]) == (True, "face")
        assert (guide.accepter(0.0, 2001), guide.avancer(2001)[0]) == (False, "inconnu")


@pytest.mark.parametrize("pose", [(math.nan, 0.0, 0.0), (0.0, math.inf, 0.0), (0.0, 0.0, math.nan)])
def test_une_pose_illisible_ne_remplace_pas_la_derniere_et_ne_la_rajeunit_pas(pose):
    guide = _guide(90.0)
    guide.pose_didier(*pose, 1500)
    guide.position_david(0.0, 10.0, 1500)
    assert guide.avancer(2000)[0] == "tourne"
    assert guide.avancer(2001)[0] == "inconnu"


@pytest.mark.parametrize("phase, hauteur, texte", [
    ("tourne", 0.5, "il se tourne vers toi"), ("inconnu", None, "il ne te voit pas"), ("face", None, "il ne te voit pas"),
    ("face", 0.66, "il te suit"), ("face", 0.68, "il est assez près"), ("face", 0.95, "il est assez près")])
def test_texte_de_la_page(phase, hauteur, texte):
    assert g.texte_info(phase, hauteur, FollowConfig(target_height=0.75)) == texte
