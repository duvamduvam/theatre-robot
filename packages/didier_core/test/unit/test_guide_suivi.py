"""Suivre David, pas un passant (spec-suiveur-sim.md §3 bis) : la décision, sans ROS. Valeurs GRAVÉES,
angles en degrés ; contrôlé par mutation (rapportée dans la PR)."""
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from didier_core.move import guide_suivi as g
from didier_core.move.follow_control import FollowConfig

PACKAGES = Path(__file__).resolve().parents[3]
DEVANT = '{"azimut": -0.0}'      # `designate`, David pile dans l'axe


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
    assert guide.avancer(ms) == ("face", 0.0, (DEVANT,))
    assert guide.accepter(0.0, 0.217, 0.9, ms) is True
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


def test_la_distance_part_de_didier_pas_de_l_origine_du_monde():
    """Positions de `nantes` : David 5 m devant Didier, boîte attendue 2,17 / 5 = 0,434 de l'image."""
    guide = g.GuideSuivi(max_ang=0.6, pas_ang=0.15)
    guide.pose_didier(-517.0, -264.0, 0.0, 0)
    guide.position_david(-512.0, -264.0, 0)
    assert guide.avancer(0) == ("face", 0.0, (DEVANT,))
    assert guide.accepter(0.0, 0.434, 0.9, 0) is True


@pytest.mark.parametrize("degres, phase, designations", [
    (9.9, "face", 1), (-9.9, "face", 1), (10.1, "tourne", 0), (-10.1, "tourne", 0), (19.0, "tourne", 0)])
def test_au_depart_il_va_jusque_sous_10_degres_avant_de_designer(degres, phase, designations):
    """§3 bis, règle 8 a."""
    guide = _guide(degres)
    vue, _, ordres = guide.avancer(0)
    assert (vue, len(ordres)) == (phase, designations)


@pytest.mark.parametrize("degres, azimut", [(9.0, -0.2744), (-9.0, 0.2744), (5.0, -0.1516)])
def test_david_est_designe_a_son_azimut_a_gauche_negatif(degres, azimut):
    """T241 : au départ, puis à chaque redésignation, à l'azimut de CET instant."""
    guide = _guide(degres)
    (ordre,) = guide.avancer(0)[2]
    assert json.loads(ordre) == {"azimut": pytest.approx(azimut, abs=0.0001)}
    _placer(guide, -degres, 1000)
    off, ordre = guide.avancer(1000)[2]
    assert (off, json.loads(ordre)) == ("off", {"azimut": pytest.approx(-azimut, abs=0.0001)})


def test_avant_de_designer_de_nouveau_il_revient_sous_10_degres():
    """Tenu, à 15° : rien. Plus vu depuis 1 s : il tourne d'abord, et ne désigne que face à lui."""
    guide = _tenu()
    _placer(guide, 15.0, 999)
    assert guide.avancer(999) == ("face", 0.0, ())
    _placer(guide, 15.0, 1000)
    assert guide.avancer(1000) == ("tourne", pytest.approx(0.15), ())
    _placer(guide, 9.0, 1100)
    phase, rotation, ordres = guide.avancer(1100)
    assert (phase, rotation, len(ordres)) == ("face", 0.0, 1)


@pytest.mark.parametrize("degres, signe", [(90.0, 1), (-90.0, -1)])
def test_vitesse_de_rotation_en_rampe_et_bornee(degres, signe):
    guide = _guide(degres)
    assert [guide.avancer(0)[1] for _ in range(6)] == pytest.approx([signe * v for v in (0.15, 0.3, 0.45, 0.6, 0.6, 0.6)])


def test_designe_une_fois_face_a_lui_et_a_chaque_fin_de_rotation():
    guide = _guide(164.0)
    assert [guide.avancer(0)[2] for _ in range(3)] == [(), (), ()]
    _placer(guide, 5.0, 0)
    assert [len(guide.avancer(0)[2]) for _ in range(3)] == [1, 0, 0]
    _placer(guide, 40.0, 0)
    assert guide.avancer(0)[2] == ()
    _placer(guide, 5.0, 0)
    assert len(guide.avancer(0)[2]) == 1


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
    assert guide.accepter(azimut, 0.217, 0.9, 0) is acceptee


# Relevé en sim le 29/12 : distance de David (m) -> hauteur de sa boîte. Les deux « en mouvement » portent le retard
# du lissage ; les trois dernières sont celles du personnage de 1,70 m.
MESURES = [(3.00, 0.72), (3.26, 0.66), (3.45, 0.66), (3.95, 0.57), (4.33, 0.51), (4.69, 0.43), (2.05, 0.97),
           (2.7, 0.76), (4.0, 0.52), (6.0, 0.35)]


def _en_face(distance):
    """David désigné, droit devant, à `distance`."""
    guide = _guide(0.0)
    guide.avancer(0)
    guide.position_david(distance, 0.0, 0)
    return guide


@pytest.mark.parametrize("distance, hauteur", MESURES)
def test_les_boites_mesurees_sont_admises(distance, hauteur):
    assert _en_face(distance).accepter(0.0, hauteur, 0.9, 0) is True


@pytest.mark.parametrize("distance, hauteur", [
    (8.0, 0.72),      # David à 8 m, masqué par un passant à 3 m : « il est assez près », immobile
    (1.5, 0.24),      # David à 1,5 m non détecté, un passant à 9 m derrière lui : il accélérait vers David
])
def test_un_passant_dans_l_axe_mais_pas_a_la_distance_de_david_est_refuse(distance, hauteur):
    guide = _en_face(distance)
    assert guide.accepter(0.0, hauteur, 0.9, 0) is False
    assert guide._tenu is False


@pytest.mark.parametrize("distance, hauteur", [(0.0, 1.0), (1.0, 1.0), (2.17, 1.0), (3.1, 0.7), (4.34, 0.5), (8.0, 0.27125)])
def test_hauteur_attendue_saturee_de_pres(distance, hauteur):
    assert g.hauteur_attendue(distance) == pytest.approx(hauteur)


@pytest.mark.parametrize("distance, hauteur, admise", [
    (4.34, 0.356, False), (4.34, 0.358, True), (4.34, 0.699, True), (4.34, 0.701, False),
    (1.5, 0.72, True), (1.5, 0.71, False), (1.5, 1.0, True)])
def test_tolerance_de_hauteur_un_rapport_de_1_4(distance, hauteur, admise):
    """À 4,34 m, attendue 0,5 : de 0,357 à 0,7. De près, attendue 1 : à partir de 0,714."""
    assert _en_face(distance).accepter(0.0, hauteur, 0.9, 0) is admise


@pytest.mark.parametrize("distance, vue_a", [(2.2, 3.0), (3.0, 3.8), (5.0, 5.8), (8.0, 8.8), (2.2, 1.7), (3.0, 2.2), (8.0, 7.2)])
def test_la_boite_en_retard_de_david_qui_marche_est_admise(distance, vue_a):
    """0,8 m de retard, qu'il vienne ou qu'il s'éloigne : la boîte dit encore où il était."""
    hauteur = {3.0: 0.72, 3.8: 0.571, 5.8: 0.374, 8.8: 0.247, 1.7: 1.0, 2.2: 0.986, 7.2: 0.301}[vue_a]
    assert _en_face(distance).accepter(0.0, hauteur, 0.9, 0) is True


def test_david_a_moins_de_2_3_m_aucune_boite_admise_ne_fait_avancer():
    """Réglages de la sim : cible 0,75, zone morte 0,08 : il n'avance que sous 0,67."""
    assert _en_face(2.3).accepter(0.0, 0.67, 0.9, 0) is False


@pytest.mark.parametrize("boite", [
    tuple(valeur if i == champ else bon for i, bon in enumerate((0.0, 0.217, 0.9)))
    for champ in range(3) for valeur in (math.nan, math.inf, -math.inf)])
def test_une_boite_dont_un_champ_n_est_pas_fini_est_refusee(boite):
    guide = _guide(0.0)
    guide.avancer(0)
    assert guide.accepter(*boite, 0) is False


def test_aucune_boite_avant_la_designation_pendant_la_rotation_ou_hors_de_l_axe():
    guide = _guide(0.0)
    assert guide.accepter(0.0, 0.217, 0.9, 0) is False                     # pas encore désigné
    guide.avancer(0)
    assert guide.accepter(0.0, 0.217, 0.9, 0) is True
    _placer(guide, 21.0, 0)
    guide.avancer(0)
    _placer(guide, 12.0, 0)
    assert guide.accepter(-0.368, 0.217, 0.9, 0) is False                  # il tourne encore (pas sous 10°)
    _placer(guide, 5.0, 0)
    guide.avancer(0)
    _placer(guide, 180.0, 0)                                   # tan(180°) = 0 : la personne d'en face n'est pas lui
    assert guide.accepter(0.0, 0.217, 0.9, 0) is False


def _passant(guide, debut, fin, pas=100):
    """Un passant tenu au bord droit, David en face -> [(instant, ordres)] non vides."""
    ordres = []
    for ms in range(debut, fin + 1, pas):
        _placer(guide, 0.0, ms)
        assert guide.accepter(0.9, 0.217, 0.9, ms) is False
        ordre = guide.avancer(ms)[2]
        if ordre:
            ordres.append((ms, ordre))
    return ordres


def test_mauvaise_personne_tenue_une_seconde_on_designe_de_nouveau_une_fois_par_seconde():
    guide = _guide(0.0)
    guide.avancer(0)
    assert _passant(guide, 100, 3400) == [(1000, ("off", DEVANT)), (2000, ("off", DEVANT)), (3000, ("off", DEVANT))]


def test_un_passant_admis_a_cote_de_david_n_est_pas_garde():
    """À 6° de lui et de sa taille, sa boîte passe ; au bout d'une seconde on désigne de nouveau, puis David est gardé."""
    guide = _tenu(0)
    for ms in range(100, 1000, 100):
        _placer(guide, 0.0, ms)
        assert guide.accepter(0.18, 0.217, 0.9, ms) is True
        assert guide.avancer(ms) == ("face", 0.0, ())
    _placer(guide, 0.0, 1000)
    assert guide.avancer(1000) == ("face", 0.0, ("off", DEVANT))
    for ms in range(1100, 4000, 100):
        _placer(guide, 0.0, ms)
        assert guide.accepter(0.09, 0.217, 0.9, ms) is True
        assert guide.avancer(ms) == ("face", 0.0, ())


def test_personne_a_l_image_meme_remede_une_fois_par_seconde():
    """§3 bis, règle 8 c : la vision muette, David dans l'axe."""
    guide = _tenu()
    ordres = []
    for ms in range(100, 3401, 100):
        _placer(guide, 0.0, ms)
        ordres.append((ms, guide.avancer(ms)[2]))
    assert [o for o in ordres if o[1]] == [(1000, ("off", DEVANT)), (2000, ("off", DEVANT)), (3000, ("off", DEVANT))]


def test_david_revu_remet_le_compte_de_la_mauvaise_personne_a_zero():
    guide = _guide(0.0)
    guide.avancer(0)
    assert _passant(guide, 100, 900) == []
    assert guide.accepter(0.0, 0.217, 0.9, 1050) is True
    assert _passant(guide, 1100, 2000) == []
    assert _passant(guide, 2100, 2100) == [(2100, ("off", DEVANT))]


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
        assert (guide.accepter(0.0, 0.217, 0.9, 2000), guide.avancer(2000)[0]) == (True, "face")
        assert (guide.accepter(0.0, 0.217, 0.9, 2001), guide.avancer(2001)[0]) == (False, "inconnu")


@pytest.mark.parametrize("pose", [(math.nan, 0.0, 0.0), (0.0, math.inf, 0.0), (0.0, 0.0, math.nan)])
def test_une_pose_illisible_ne_remplace_pas_la_derniere_et_ne_la_rajeunit_pas(pose):
    guide = _guide(90.0)
    guide.pose_didier(*pose, 400)
    guide.position_david(0.0, 10.0, 400)
    assert guide.avancer(500)[0] == "tourne"                # celle de 0 ms : une rotation veut un cap de 0,5 s au plus
    assert guide.avancer(501)[0] == "inconnu"


@pytest.mark.parametrize("phase, hauteur, texte", [
    ("tourne", 0.5, "il se tourne vers toi"), ("inconnu", None, "il attend : ta position ou la sienne manque"), ("face", None, "il ne te voit pas"),
    ("face", 0.66, "il te suit"), ("face", 0.68, "il est assez près"), ("face", 0.95, "il est assez près")])
def test_texte_de_la_page(phase, hauteur, texte):
    assert g.texte_info(phase, hauteur, FollowConfig(target_height=0.75)) == texte
