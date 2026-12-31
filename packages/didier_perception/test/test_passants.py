"""Les gens que la caméra voit, au tableau des objets (T282). La boîte est PROJETÉE ici, puis relue par le code."""
import json
import math
import pathlib
import xml.etree.ElementTree as ET

import pytest
import rclpy_factice

from didier_perception import passants
from didier_perception.tableau import ObjetCarte, TableauObjets
from theatre_contrats import objets
from theatre_contrats.objets import Pose
from theatre_contrats.personnes import Boite, encoder

PACKAGES = pathlib.Path(__file__).resolve().parents[2]
FACE = Pose("monde", 0.0, 0.0, 0.0)


def boite(devant, gauche=0.0, taille=1.70, confiance=0.9, cache=0.0):
    """Ce que voit une caméra horizontale à 0,895 m (demi-champ 0,5773 sur 0,433) d'une personne debout, le bas caché."""
    bas = min(1.0, 0.5 + (0.895 - cache) / devant / 0.433 / 2)
    haut = max(0.0, 0.5 - (taille - 0.895) / devant / 0.433 / 2)
    return Boite(-gauche / devant / 0.5773, bas, bas - haut, confiance)


def place(b, pose=FACE):
    r = passants.placer(b, pose)
    return None if r is None else tuple(round(v, 1) for v in r)


@pytest.mark.parametrize("devant, gauche, attendu", [
    (3.0, 0.0, (3.0, 0.0, 0.3)), (5.0, 1.0, (5.0, 1.0, 0.5)), (8.0, -2.0, (8.0, -2.0, 0.8)), (10.1, 0.0, None)])
def test_une_personne_de_1m70_est_a_sa_place(devant, gauche, attendu):
    assert place(boite(devant, gauche)) == attendu


def test_dans_le_repere_du_monde():
    assert place(boite(4.0, 1.0), Pose("monde", 10.0, 20.0, 90.0)) == (9.0, 24.0, 0.4)


@pytest.mark.parametrize("taille", [1.20, 1.88])
def test_un_enfant_ou_un_grand_n_est_jamais_place_plus_loin_qu_il_n_est(taille):
    """La taille seule mettrait l'enfant de 1,20 m, à 5 m, à 7,1 m : Didier roulerait jusqu'à lui."""
    x, _, _ = passants.placer(boite(5.0, taille=taille), FACE)
    assert 4.4 <= x <= 5.01


@pytest.mark.parametrize("devant", [0.5, 1.0, 1.5, 2.0])
@pytest.mark.parametrize("bord", [0.0, 0.55])
def test_pieds_coupes_il_est_deja_la(devant, bord):
    """Au-delà de 2 m (DEJA_LA_M), Didier avancerait vers quelqu'un de tout près."""
    x, y, _ = passants.placer(boite(devant, bord * devant), FACE)
    assert math.hypot(x, y) <= 1.75 < objets.DEJA_LA_M


@pytest.mark.parametrize("devant, cache", [(5.0, 0.45), (4.0, 0.50), (5.0, 0.30), (8.0, 0.30)])
def test_jambes_cachees_il_serait_cru_trop_loin_donc_refuse(devant, cache):
    """Adulte à 5 m derrière un banc : placé à 6,80 m, l'arrêt visé tombait sur lui."""
    assert passants.placer(boite(devant, cache=cache), FACE) is None


@pytest.mark.parametrize("b", [
    boite(5.0, confiance=0.39), Boite(0.0, 0.7, 0.0, 0.9),
    Boite(0.0, 0.45, 0.2, 0.9),                             # pieds au-dessus de l'horizon
    Boite(0.0, 0.60, 0.75, 0.9),                            # grand et loin à la fois
    Boite(0.0, 0.90, 0.20, 0.9)])                           # tout près et minuscule
def test_ce_qui_n_est_pas_quelqu_un_debout_est_ignore(b):
    assert passants.placer(b, FACE) is None


def _tableau(**plus):
    t = TableauObjets(**plus)
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    return t


def test_va_voir_les_gens_a_une_cible():
    t = _tableau()
    t.voir_passants([boite(6.0, 1.5), boite(4.0, -1.0)], 0.0)
    recu = objets.decoder(objets.encoder(t.instantane(0.0), t.pose, 0))
    for dit in ("les gens", "Des gens", "quelqu'un", "le monsieur", "passant"):
        garde = objets.garde_geste(recu, {"cmd": "aller_voir", "objet": dit})
        assert garde.effect is None and garde.objet.nom == "passant", dit
        assert (round(garde.objet.x, 1), round(garde.objet.y, 1)) == (4.0, -1.0)
        assert garde.objet.atteignable and garde.objet.vu_de_ses_yeux and garde.objet.emprise_m == 0.3
    assert sorted(o.nom for o in recu.objets) == ["passant", "passant 2"]


def test_personne_de_vu_c_est_un_refus_qui_le_dit():
    recu = objets.decoder(objets.encoder(_tableau().instantane(0.0), FACE, 0))
    assert objets.garde_geste(recu, {"cmd": "aller_voir", "objet": "les gens"}).reason == "gens_pas_situes"


def test_revu_c_est_le_meme_parti_il_disparait_en_4_s():
    t = _tableau()
    t.voir_passants([boite(4.0)], 0.0)
    t.voir_passants([boite(4.5)], 1.0)
    assert [(o.nom, round(o.x, 1)) for o in t.instantane(5.0)] == [("passant", 4.5)]
    assert t.instantane(5.1) == []


def test_un_objet_vu_autre_qu_un_passant_garde_ses_120_s():
    t = _tableau()
    t.observer("vélo", "monde", 3.0, 0.0, 0.3, 0.0)
    assert len(t.instantane(120.0)) == 1


def test_le_partenaire_n_est_pas_un_passant():
    t = _tableau(partenaire_nom="David")
    t.poser_partenaire(5.0, 0.0, 0.0)
    t.voir_passants([boite(5.0, taille=1.88), boite(5.0, 2.0)], 0.5)
    assert sorted((o.nom, round(o.y, 1)) for o in t.instantane(0.5)) == [("David", 0.0), ("passant", 2.0)]
    t.voir_passants([boite(5.0, taille=1.88)], 3.0)         # position de David périmée : on ne sait plus que c'est lui
    assert 0.0 in [round(o.y, 1) for o in t.instantane(3.0)]


@pytest.mark.parametrize("autre", [1.2, -0.6])
def test_quelqu_un_a_cote_de_david_reste_un_passant(autre):
    """Tous ceux à moins de 1,5 m de lui disparaissaient, et « va voir les gens » visait plus loin."""
    t = _tableau(partenaire_nom="David")
    t.poser_partenaire(5.0, 0.0, 0.0)
    t.voir_passants([boite(4.9, autre), boite(5.0, taille=1.88)], 0.5)
    assert _noms_places(t, 0.5) == {"David": (5.0, 0.0), "passant": (4.9, autre)}


def _noms_places(t, quand):
    return {o.nom: (round(o.x, 1), round(o.y, 1)) for o in t.instantane(quand)}


def test_deux_personnes_proches_restent_deux_et_la_plus_proche_reste_en_place():
    """Elles fusionnaient, à la place de la plus lointaine : l'arrêt visé tombait sur la première."""
    t = _tableau()
    for quand in (0.0, 1.0):
        t.voir_passants([boite(7.6, 0.3), boite(9.3, -0.3)], quand)
        assert _noms_places(t, quand) == {"passant": (7.6, 0.3), "passant 2": (9.3, -0.3)}


@pytest.mark.parametrize("confiance, vue", [(0.41, True), (0.39, False)])
def test_les_gens_de_loin_sont_vus_a_la_confiance_du_detecteur(confiance, vue):
    """À 8 m, le détecteur les note de 0,41 à 0,52 : à 0,5 ils disparaissaient de la liste avant l'ordre."""
    assert (passants.placer(boite(8.0, confiance=confiance), FACE) is not None) is vue


def test_deux_boites_sur_la_meme_personne_n_en_font_qu_une_la_plus_proche():
    t = _tableau()
    t.voir_passants([boite(5.3), boite(5.0)], 0.0)
    assert _noms_places(t, 0.0) == {"passant": (5.0, 0.0)}


def test_chacun_garde_son_nom_meme_quand_l_autre_passe_devant():
    t = _tableau()
    t.voir_passants([boite(4.0, 1.0), boite(4.2, -1.0)], 0.0)
    t.voir_passants([boite(4.3, 0.8), boite(4.0, -0.8)], 1.0)
    assert _noms_places(t, 1.0) == {"passant": (4.3, 0.8), "passant 2": (4.0, -0.8)}
    for quand in (4.0, 5.5):                                 # le premier est parti : l'autre garde le sien
        t.voir_passants([boite(4.0, -0.8)], quand)
    assert _noms_places(t, 5.5) == {"passant 2": (4.0, -0.8)}
    # Un nouveau ne prend pas tout de suite le nom du disparu : une demande préparée pour lui irait vers l'autre.
    t.voir_passants([boite(4.0, -0.8), boite(7.0, 2.0)], 6.0)
    assert _noms_places(t, 6.0) == {"passant 2": (4.0, -0.8), "passant 3": (7.0, 2.0)}
    t.voir_passants([boite(6.0)], 16.0)
    assert _noms_places(t, 16.0) == {"passant": (6.0, 0.0)}


def test_celui_qui_arrive_contre_un_autre_ne_prend_pas_son_nom():
    t = _tableau()
    t.voir_passants([boite(4.0)], 0.0)
    t.voir_passants([boite(4.0), boite(4.0, 0.7)], 0.2)
    assert _noms_places(t, 0.2) == {"passant": (4.0, 0.0), "passant 2": (4.0, 0.7)}


def test_deux_personnes_immobiles_n_echangent_pas_leurs_noms():
    """La plus proche des deux est aussi à portée de l'autre nom : chacune garde le sien."""
    t = _tableau()
    t.voir_passants([boite(4.3)], 0.0)
    for k in (1, 2):
        t.voir_passants([boite(4.3), boite(4.0, 0.7)], 0.2 * k)
    assert _noms_places(t, 0.4) == {"passant": (4.3, 0.0), "passant 2": (4.0, 0.7)}


def test_son_nom_exact_passe_avant_le_plus_proche():
    t = _tableau()
    t.voir_passants([boite(6.0)], 0.0)
    t.voir_passants([boite(6.0), boite(3.0, -1.0)], 0.2)
    recu = objets.decoder(objets.encoder(t.instantane(0.2), FACE, 0))
    assert [round(recu.resoudre(nom).objet.x, 1) for nom in ("passant", "passant 2", "les gens")] == [6.0, 3.0, 3.0]


def test_une_foule_trois_au_plus_les_plus_proches():
    t = _tableau()
    t.voir_passants([boite(4.0 + k, 1.0 - 0.8 * (k % 3)) for k in range(6)], 0.0)
    assert sorted(round(o.x, 1) for o in t.instantane(0.0)) == [4.0, 5.0, 6.0]


def test_les_gens_c_est_le_plus_proche_meme_moins_en_face():
    t = _tableau()
    t.voir_passants([boite(3.0, -1.1), boite(9.0, 0.0)], 0.0)
    recu = objets.decoder(objets.encoder(t.instantane(0.0), t.pose, 0))
    for dit, x in (("les gens", 3.0), ("un passant", 3.0), ("passant 2", 9.0)):
        assert round(recu.resoudre(dit).objet.x, 1) == x, dit


def test_un_objet_de_la_carte_nomme_passant_ne_casse_rien():
    t = _tableau()
    t.poser_carte([ObjetCarte("statue", 4.0, 0.0, alias=("passant",))])
    t.voir_passants([boite(4.0)], 0.0)
    assert sorted(o.nom for o in t.instantane(0.0)) == ["passant", "statue"]


def test_sans_pose_personne_au_tableau():
    t = TableauObjets()
    t.voir_passants([boite(4.0)], 0.0)
    assert t.instantane(0.0) == []


def test_geometrie_de_la_camera_celle_du_modele():
    xacro = pytest.importorskip("xacro")
    urdf = ET.fromstring(xacro.process_file(str(PACKAGES / "didier_description/urdf/dadou_robot_gz.urdf.xacro")).toxml())
    camera = next(c for c in urdf.iter("sensor") if c.get("name") == "camera").find("camera")
    assert [camera.findtext(c) for c in ("horizontal_fov", "image/width", "image/height")] == ["1.047", "640", "480"]
    joints = {j.find("child").get("link"): j for j in urdf.iter("joint")}
    x = z = tangage = 0.0
    lien = "camera_link"
    while lien != "base_link":                               # tout est dans le plan (x, z), rotations autour de y
        o = joints[lien].find("origin")
        dx, _, dz = map(float, o.get("xyz").split())
        a = float((o.get("rpy") or "0 0 0").split()[1])
        x, z, tangage = dx + x * math.cos(a) + z * math.sin(a), dz - x * math.sin(a) + z * math.cos(a), tangage + a
        lien = joints[lien].find("parent").get("link")
    assert tangage == pytest.approx(0.0, abs=1e-6)
    assert z + 0.23 == pytest.approx(passants.CAMERA_HAUTEUR_M, abs=0.002)      # sol à -0,23
    assert abs(x) < 0.06


# ---------------------------------------------------------------- le nœud
@pytest.fixture
def noeud(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    module = banc.importer("didier_perception.objets_node")
    horloge = {"t": 100.0}
    monkeypatch.setattr(module.time, "monotonic", lambda: horloge["t"])
    module.main()
    n = banc.noeuds[-1]
    n.horloge = horloge
    return n


def _odom(n, cap_deg=0.0, x=0.0):
    a = math.radians(cap_deg) / 2
    N = rclpy_factice.types.SimpleNamespace
    n.abonnements["ground_truth/odom"].rappel(N(pose=N(pose=N(
        position=N(x=x, y=0.0), orientation=N(x=0.0, y=0.0, z=math.sin(a), w=math.cos(a))))))


def _rouler(n, secondes, deg_s=0.0, m_s=0.0):
    for k in range(int(secondes * 20) + 1):
        _odom(n, deg_s * k / 20, m_s * k / 20)
        n.horloge["t"] += 0.05


def _voir(n, source="gazebo", age_ms=100):
    n.abonnements["vision/personnes"].rappel(rclpy_factice.StringTime(msg=encoder([boite(4.0)], age_ms, source)))


def _noms(n):
    n._publier()
    return [o["nom"] for o in json.loads(n.publies[-1][1].msg)["objets"]]


def test_vu_par_la_camera_de_didier_il_entre_au_tableau(noeud):
    _rouler(noeud, 1.0)
    _voir(noeud)
    assert _noms(noeud) == ["passant"]


def test_la_webcam_du_pc_ne_place_personne_dans_la_rue(noeud):
    _rouler(noeud, 1.0)
    _voir(noeud, source="webcam")
    assert _noms(noeud) == []


@pytest.mark.parametrize("deg_s, noms", [(4.0, ["passant"]), (10.0, [])])
def test_il_a_tourne_depuis_l_image_elle_est_oubliee(noeud, deg_s, noms):
    """0,5 s entre la prise de vue et sa lecture : à 10°/s, 5° d'écart, 0,9 m à 10 m."""
    _rouler(noeud, 1.0, deg_s)
    _voir(noeud)
    assert _noms(noeud) == noms


def test_en_roulant_il_est_place_depuis_la_prise_de_vue(noeud):
    """À 0,4 m/s, 0,6 s entre la prise de vue et sa lecture : 0,24 m trop loin, l'arrêt visé d'autant trop près."""
    _rouler(noeud, 2.0, m_s=0.4)
    _voir(noeud, age_ms=100)
    noeud._publier()
    o = json.loads(noeud.publies[-1][1].msg)["objets"][0]
    from didier_perception import objets_node
    prise = 0.4 * (2.05 - 0.1 - objets_node.TRAJET_IMAGE_S)
    assert o["x"] == pytest.approx(4.0 + prise, abs=0.03) and o["x"] < 4.65


def test_pas_assez_de_recul_ou_pose_muette_on_ne_sait_pas(noeud):
    _rouler(noeud, 0.3)
    _voir(noeud)
    assert _noms(noeud) == []
    _rouler(noeud, 1.0)
    noeud.horloge["t"] += 1.1
    _voir(noeud)
    assert _noms(noeud) == []


def test_image_illisible_dite_et_ignoree(noeud):
    _rouler(noeud, 1.0)
    noeud.abonnements["vision/personnes"].rappel(rclpy_factice.StringTime(msg="pas du json"))
    assert _noms(noeud) == [] and noeud.abonnements["vision/personnes"].qos == 1


def test_source_de_la_sim_celle_que_nomme_la_vision():
    source = (PACKAGES / "didier_vision/didier_vision/tracking/camera_source.py").read_text(encoding="utf-8")
    from didier_perception import objets_node
    assert f'SOURCE_GAZEBO = "{objets_node.CAMERA_SIM}"' in source
