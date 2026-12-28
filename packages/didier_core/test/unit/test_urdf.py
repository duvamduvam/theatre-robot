"""Validation structurelle de l'URDF (généré depuis le xacro).

Garantit que le modèle reste chargeable (RViz/Gazebo) et que les joints
portent les noms attendus par le code robot (neck, left_arm, ...).
"""

import os
import xml.etree.ElementTree as ET

import pytest
import xacro

# legacy/dadou_robot_ros (ancien dépôt du robot) ; le test vit dans packages/didier_core/test/unit (L1e-3c).
REPO_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))), "legacy", "dadou_robot_ros")
# packages/ du mono-dépôt (L1e-1) : didier_description y a déménagé de conf/ du robot.
PACKAGES_DIR = os.path.join(REPO_ROOT, "..", "..", "packages")
XACRO_PATH = os.path.join(PACKAGES_DIR, "didier_description",
                          "urdf", "dadou_robot.urdf.xacro")

SERVO_JOINTS = {"neck", "left_arm", "right_arm", "left_eye", "right_eye"}
WHEEL_JOINTS = {"wheel_left_joint", "wheel_right_joint"}


@pytest.fixture(scope="module")
def urdf():
    return ET.fromstring(xacro.process_file(XACRO_PATH).toxml())


def test_xacro_generates_valid_urdf(urdf):
    assert urdf.tag == "robot"
    assert urdf.get("name") == "dadou_robot"


def test_joints_reference_existing_links(urdf):
    links = {l.get("name") for l in urdf.findall("link")}
    for joint in urdf.findall("joint"):
        parent = joint.find("parent").get("link")
        child = joint.find("child").get("link")
        assert parent in links, "joint {} : parent {} inconnu".format(joint.get("name"), parent)
        assert child in links, "joint {} : child {} inconnu".format(joint.get("name"), child)


def test_tree_has_single_root(urdf):
    links = {l.get("name") for l in urdf.findall("link")}
    children = {j.find("child").get("link") for j in urdf.findall("joint")}
    roots = links - children
    assert roots == {"base_link"}, "racines de l'arbre : {}".format(roots)


def test_servo_joints_exist_with_limits(urdf):
    joints = {j.get("name"): j for j in urdf.findall("joint")}
    assert SERVO_JOINTS <= set(joints), "joints servo manquants : {}".format(SERVO_JOINTS - set(joints))
    for name in SERVO_JOINTS:
        joint = joints[name]
        assert joint.get("type") == "revolute"
        limit = joint.find("limit")
        assert limit is not None and float(limit.get("lower")) < float(limit.get("upper"))


def test_wheel_joints_are_continuous(urdf):
    joints = {j.get("name"): j for j in urdf.findall("joint")}
    for name in WHEEL_JOINTS:
        assert joints[name].get("type") == "continuous"


def test_links_have_positive_mass(urdf):
    for link in urdf.findall("link"):
        inertial = link.find("inertial")
        if inertial is not None:
            assert float(inertial.find("mass").get("value")) > 0, link.get("name")


def test_didier_a_sa_taille_reelle(urdf):
    """T206 : cotes MESURÉES par David (etude-interieur-etages-cablage.md §7 bis), sol à z = -0,23.
    La voie ne bouge pas : le code des roues la lit aussi. 28/12, MESURÉ : bas de la caisse à 18 cm
    du sol devant et 8 derrière, Didier penche donc en arrière ; trois roues identiques, Ø 230."""
    import math
    def boite(lien):
        c = next(l for l in urdf.findall("link") if l.get("name") == lien).find("collision")
        origine = c.find("origin")          # absente = au centre du lien (URDF)
        return ([0.0, 0.0, 0.0] if origine is None else [float(v) for v in origine.get("xyz").split()],
                [float(v) for v in c.find("geometry/box").get("size").split()])

    def place(joint):
        j = next(j for j in urdf.findall("joint") if j.get("name") == joint)
        return [float(v) for v in j.find("origin").get("xyz").split()]
    assert next(l for l in urdf.findall("link") if l.get("name") == "base_link").find("collision") is None
    assert boite("caisse_link")[1] == [0.40, 0.40, 0.15]
    assert boite("torso_link")[1] == [0.356, 0.356, 0.56]            # 320 entre pans + 2 x 18 de bois
    caisse = next(j for j in urdf.findall("joint") if j.get("name") == "caisse_joint").find("origin")
    roulis, tangage, lacet = (float(v) for v in caisse.get("rpy").split())
    assert (roulis, lacet) == (0.0, 0.0) and math.degrees(tangage) == pytest.approx(-14.4775, abs=1e-3)
    cx, _, cz = place("caisse_joint")

    def au_sol(x, z):       # point de la caisse (repère penché) -> hauteur au-dessus du sol
        return 0.23 + cz + 0.25 * x + 0.968246 * z
    assert au_sol(0.20, -0.075) == pytest.approx(0.18, abs=1e-5)      # avant
    assert au_sol(-0.20, -0.075) == pytest.approx(0.08, abs=1e-5)     # arrière
    assert cx + 0.968246 * 0.20 + 0.25 * 0.075 == pytest.approx(0.145, abs=1e-5)
    # Tout le corps suit la caisse : torse posé dessus, sans autre rotation.
    torse = next(j for j in urdf.findall("joint") if j.get("name") == "torso_joint")
    assert torse.find("parent").get("link") == "caisse_link"
    assert place("torso_joint") == pytest.approx([0.0, 0.0, 0.075]) and torse.find("origin").get("rpy") is None
    assert place("left_arm")[2] == 0.48                               # épaules
    for cote, y in (("left", 0.29), ("right", -0.29)):
        assert place("wheel_%s_joint" % cote) == pytest.approx([0.1, y, -0.115])
    assert place("caster_rear_joint") == pytest.approx([-0.45, 0.0, -0.115])
    rayon = {l.get("name"): float(l.find("collision/geometry")[0].get("radius")) for l in urdf.findall("link")
             if l.get("name") in ("wheel_left_link", "wheel_right_link", "caster_rear_link")}
    assert set(rayon.values()) == {0.115} and len(rayon) == 3
    # Haut des yeux à 1,10 m du sol (1,17 avant qu'il penche).
    assert au_sol(0.0, 0.075 + place("left_eye")[2]) + 0.05 == pytest.approx(1.0998, abs=1e-3)


def _penche(x, y, z):
    """Point donné dans le repère du torse -> base_link (torse incliné de 14,5°, valeurs gravées)."""
    return -0.08615 + 0.968246 * x - 0.25 * z, y, 0.04524 + 0.25 * x + 0.968246 * z


def test_gz_camera_du_buste_reste_horizontale(gz_urdf):
    """Le buste penche, pas l'image : la caméra est recalée (calage réel non relevé), à 0,895 m du sol."""
    o = next(j for j in gz_urdf.findall("joint") if j.get("name") == "camera_joint").find("origin")
    assert [float(v) for v in o.get("rpy").split()] == pytest.approx([0, 0.252680, 0], abs=1e-5)
    x, _, z = _penche(*(float(v) for v in o.get("xyz").split()))
    assert (x, 0.23 + z) == pytest.approx((-0.0468, 0.8948), abs=1e-3)


# ======== Extension Gazebo (dadou_robot_gz.urdf.xacro) ========

GZ_XACRO_PATH = os.path.join(PACKAGES_DIR, "didier_description",
                             "urdf", "dadou_robot_gz.urdf.xacro")


@pytest.fixture(scope="module")
def gz_urdf():
    return ET.fromstring(xacro.process_file(GZ_XACRO_PATH).toxml())


def _gz_plugins(gz_urdf):
    return [p for g in gz_urdf.findall("gazebo") for p in g.findall("plugin")]


def test_gz_xacro_includes_full_robot(gz_urdf):
    """L'include relatif ramène bien tout le modèle nominal."""
    links = {l.get("name") for l in gz_urdf.findall("link")}
    assert {"base_link", "torso_link", "head_link"} <= links


def test_gz_diff_drive_matches_wheel_joints(gz_urdf):
    """Le plugin DiffDrive référence les vrais joints de roues."""
    plugins = {p.get("name"): p for p in _gz_plugins(gz_urdf)}
    dd = plugins.get("gz::sim::systems::DiffDrive")
    assert dd is not None, "plugin DiffDrive absent"
    joints = {j.get("name") for j in gz_urdf.findall("joint")}
    assert dd.find("left_joint").text in joints
    assert dd.find("right_joint").text in joints
    # Géométrie cohérente avec le modèle (propriétés xacro partagées)
    assert float(dd.find("wheel_separation").text) == pytest.approx(0.58)
    assert float(dd.find("wheel_radius").text) == pytest.approx(0.115)


def test_gz_one_position_controller_per_servo(gz_urdf):
    """Chaque servo du code a son contrôleur gz, topic /<servo>/position."""
    controllers = {
        p.find("joint_name").text: p
        for p in _gz_plugins(gz_urdf)
        if p.get("name") == "gz::sim::systems::JointPositionController"
    }
    assert set(controllers) == SERVO_JOINTS
    for name, plugin in controllers.items():
        assert plugin.find("topic").text == "/{}/position".format(name)


def test_gz_servo_freine_sur_sa_cible(gz_urdf):
    """Sans cmd_max, gz demande erreur/pas de temps : le cou montait à 85° pour 30° demandés
    (mesuré le 25/12). La borne reste SOUS la vitesse limite du joint (3 et 5 rad/s)."""
    bornes = {p.find("joint_name").text: (float(p.find("cmd_min").text), float(p.find("cmd_max").text))
              for p in _gz_plugins(gz_urdf)
              if p.get("name") == "gz::sim::systems::JointPositionController"}
    assert bornes == {"neck": (-2.9, 2.9), "left_arm": (-2.9, 2.9), "right_arm": (-2.9, 2.9),
                      "left_eye": (-4.8, 4.8), "right_eye": (-4.8, 4.8)}
    limites = {j.get("name"): float(j.find("limit").get("velocity"))
               for j in gz_urdf.findall("joint") if j.get("name") in bornes}
    assert all(bornes[nom][1] < limites[nom] for nom in SERVO_JOINTS)


# ======== Lidar simulé (spec A0 §8.1) : caractéristiques du RPLIDAR C1, GRAVÉES ========

def _capteur_lidar(gz_urdf):
    capteurs = [s for g in gz_urdf.findall("gazebo") for s in g.findall("sensor")
                if s.get("type") == "gpu_lidar"]
    assert len(capteurs) == 1
    return capteurs[0]


def test_gz_lidar_pose_par_defaut_face_avant_plan_a_25_cm(gz_urdf):
    """Défauts xacro = pose A de la spec (face avant, plan à 0,25 m : sol à z = −0,23)."""
    joint = next(j for j in gz_urdf.findall("joint") if j.get("name") == "laser_joint")
    assert joint.find("parent").get("link") == "base_link"
    assert joint.find("child").get("link") == "laser_frame"
    xyz = [float(v) for v in joint.find("origin").get("xyz").split()]
    rpy = [float(v) for v in joint.find("origin").get("rpy").split()]
    assert xyz == [0.19, 0.0, 0.02]
    assert rpy == [0.0, 0.0, 0.0]
    lien = next(l for l in gz_urdf.findall("link") if l.get("name") == "laser_frame")
    assert lien.find("collision") is None          # sans collision (spec §8.1)


def test_gz_lidar_pose_en_arguments():
    doc = ET.fromstring(xacro.process_file(
        GZ_XACRO_PATH, mappings={"lidar_x": "0.27", "lidar_z": "0.22", "lidar_lacet": "3.14159"}).toxml())
    joint = next(j for j in doc.findall("joint") if j.get("name") == "laser_joint")
    assert joint.find("origin").get("xyz") == "0.27 0.0 0.22"
    assert joint.find("origin").get("rpy") == "0 0 3.14159"


def test_gz_lidar_caracteristiques_c1(gz_urdf):
    s = _capteur_lidar(gz_urdf)
    assert s.findtext("topic") == "scan"
    assert s.findtext("gz_frame_id") == "laser_frame"
    assert float(s.findtext("update_rate")) == 10.0          # ne se baisse pas (porte des 200 ms)
    h = s.find("lidar/scan/horizontal")
    assert int(h.findtext("samples")) == 720              # message du pilote réel (banc 23/11)
    assert float(h.findtext("min_angle")) == -3.14159265
    assert float(h.findtext("max_angle")) == 3.14159265     # +π compris, comme sllidar_ros2 : pas 2π/719
    assert int(s.findtext("lidar/scan/vertical/samples")) == 1
    assert float(s.findtext("lidar/range/min")) == 0.05
    assert float(s.findtext("lidar/range/max")) == 12.0
    assert float(s.findtext("lidar/range/resolution")) == 0.015
    assert s.findtext("lidar/noise/type") == "gaussian"
    assert float(s.findtext("lidar/noise/stddev")) == 0.01


def test_gz_lidar_pose_egale_a_celle_du_corps_sur_de_la_sim(gz_urdf):
    """Spec A0 §8.1 : les défauts du xacro gz et la pose lue par le corps sûr de la sim
    (machines/sim/robot/corps_sur.yaml) sont les mêmes — sinon le filtre placerait les points
    ailleurs que là où le lidar simulé les voit."""
    import yaml
    conf = os.path.join(PACKAGES_DIR, "..", "machines", "sim", "robot", "corps_sur.yaml")
    with open(conf, encoding="utf-8") as f:
        lidar = yaml.safe_load(f)["lidar"]
    joint = next(j for j in gz_urdf.findall("joint") if j.get("name") == "laser_joint")
    x, y, z = (float(v) for v in joint.find("origin").get("xyz").split())
    lacet = float(joint.find("origin").get("rpy").split()[2])
    assert (lidar["x"], lidar["y"], lidar["lacet_rad"]) == (x, y, lacet) == (0.19, 0.0, 0.0)
    # Plan de balayage : z du lidar + 0,23 (base_link au-dessus du sol) = 0,25 m.
    assert lidar["hauteur_plan_m"] == round(z + 0.23, 2) == 0.25


def _projeter(point, origine, horizontal_fov):
    """Pixel (u, v) d'un point du repère base_link dans une caméra 640x480 posée en `origine`
    (élément URDF) : elle regarde le +x de son lien, tourné du lacet puis de la plongée."""
    import math
    pos = [float(v) for v in origine.get("xyz").split()]
    roulis, plongee, lacet = (float(v) for v in origine.get("rpy").split())
    assert roulis == 0.0
    dx, dy, dz = (p - q for p, q in zip(point, pos))
    avant = math.cos(lacet) * dx + math.sin(lacet) * dy
    gauche = -math.sin(lacet) * dx + math.cos(lacet) * dy
    profondeur = math.cos(plongee) * avant - math.sin(plongee) * dz
    haut = math.sin(plongee) * avant + math.cos(plongee) * dz
    focale = 320 / math.tan(horizontal_fov / 2)
    assert profondeur > 0
    return 320 - focale * gauche / profondeur, 240 - focale * haut / profondeur


def test_gz_camera_de_face_cadre_la_tete_les_yeux_et_les_bras(gz_urdf):
    """Vue « De face » (25/12) : pose gravée, et projection calculée des points à voir."""
    import math
    joint = next(j for j in gz_urdf.findall("joint") if j.get("name") == "face_camera_joint")
    assert joint.find("parent").get("link") == "base_link"
    origine = joint.find("origin")
    assert (origine.get("xyz"), origine.get("rpy")) == ("2.34 0 1.0", "0 0.27 3.14159")
    capteur = next(g for g in gz_urdf.findall("gazebo")
                   if g.get("reference") == "face_camera_link").find("sensor")
    fov = float(capteur.findtext("camera/horizontal_fov"))
    assert (fov, capteur.findtext("topic"), capteur.findtext("update_rate")) == (
        0.8, "camera_face/image_raw", "5")
    tete = [_penche(0.093 * math.cos(i * math.pi / 8), 0.093 * math.sin(i * math.pi / 8), z)
            for i in range(16) for z in (0.58, 0.735)]
    yeux = [_penche(x, cote * 0.133 + dy, 0.80 + dz) for cote in (1, -1) for x in (-0.075, 0.035)
            for dy in (-0.05, 0.05) for dz in (-0.05, 0.05)]
    # Bouts de bras : pendants, puis à l'horizontale devant et derrière (course du servo).
    bras = [_penche(x, cote * 0.23, z) for cote in (1, -1)
            for x, z in ((0, 0.165), (0.315, 0.48), (-0.315, 0.48))]
    base = [_penche(x, y, 0) for x in (-0.2, 0.2) for y in (-0.2, 0.2)]
    roues = [(0.1, y, -0.23) for y in (-0.33, 0.33)]
    for point in tete + yeux + bras + base + roues:
        u, v = _projeter(point, origine, fov)
        assert 20 <= u <= 620 and 20 <= v <= 460, "{} hors cadre : ({:.0f}, {:.0f})".format(point, u, v)


def test_gz_autres_vues_cadrent_didier_sans_lien_ni_masse(gz_urdf):
    """Vues du 27/12 : capteurs sur base_link ; Didier (ou sa tête, en gros plan) tient dans l'image."""
    import math
    vues = {s.findtext("topic").split("/")[0]: s for g in gz_urdf.findall("gazebo")
            if g.get("reference") == "base_link" for s in g.findall("sensor") if s.get("type") == "camera"}
    assert set(vues) == {"camera_" + v for v in ("visage", "gauche", "droite", "large", "dessus")}
    corps = ([(x, y, z) for x in (-0.565, 0.215) for y in (-0.33, 0.33) for z in (-0.23, 0.0)]
             + [_penche(x, y, z) for x in (-0.20, 0.18) for y in (-0.24, 0.24) for z in (0.0, 0.86)])
    tete = [_penche(x, y, z) for x in (-0.095, 0.095) for y in (-0.19, 0.19) for z in (0.58, 0.85)]
    for nom, capteur in vues.items():
        px, py, pz, roulis, plongee, lacet = capteur.findtext("pose").split()
        origine = ET.Element("origin", xyz=" ".join((px, py, pz)), rpy=" ".join((roulis, plongee, lacet)))
        for point in tete if nom == "camera_visage" else corps:
            u, v = _projeter(point, origine, float(capteur.findtext("camera/horizontal_fov")))
            assert 15 <= u <= 625 and 15 <= v <= 465, "{} : {} hors cadre ({:.0f}, {:.0f})".format(nom, point, u, v)
    assert math.isclose(float(vues["camera_dessus"].findtext("pose").split()[4]), math.pi / 2, abs_tol=1e-3)


def test_gz_vues_de_devant_ne_cachent_aucun_bras(gz_urdf):
    """T217 : vus de trois quarts, le torse (demi-largeur 0,178, pans de 0,074) couvrait le bras du fond."""
    import math
    face = next(j for j in gz_urdf.findall("joint") if j.get("name") == "face_camera_joint").find("origin").get("xyz")
    large = next(s for s in gz_urdf.iter("sensor") if s.get("name") == "camera_large").findtext("pose")
    for pose in (face, large):
        x, y = (float(v) for v in pose.split()[:2])
        angle = abs(math.atan2(y, x))
        assert 0.208 * math.cos(angle) > 0.178 * math.cos(angle) + 0.074 * math.sin(angle), pose


def test_gz_vues_hz_ne_touche_que_les_vues_exterieures(gz_urdf):
    """28/12 : la caméra de Didier reste à 5 (perception, V-R3) quand les vues passent à 20."""
    def cadences(doc):
        return {s.findtext("topic"): s.findtext("update_rate")
                for s in doc.iter("sensor") if s.get("type") == "camera"}
    assert set(cadences(gz_urdf).values()) == {"5"}
    rapides = cadences(ET.fromstring(xacro.process_file(GZ_XACRO_PATH, mappings={"vues_hz": "20"}).toxml()))
    assert len(rapides) == 8 and rapides.pop("camera/image_raw") == "5"
    assert set(rapides.values()) == {"20"}


def test_gz_les_cameras_exterieures_sont_paresseuses():
    """Sans `lazy`, le pont abonne gz en permanence et toutes les caméras sont rendues."""
    import yaml
    conf = os.path.join(PACKAGES_DIR, "didier_sim", "config", "gz_bridge.yaml")
    with open(conf, encoding="utf-8") as f:
        ponts = {p["ros_topic_name"]: p for p in yaml.safe_load(f)}
    for topic in ["camera_{}/image_raw".format(v) for v in
                  ("ext", "face", "visage", "gauche", "droite", "large", "dessus", "public")]:
        assert (ponts[topic]["gz_topic_name"], ponts[topic]["lazy"]) == (topic, True)


def test_yeux_en_lacet_comme_le_vrai_robot(urdf):
    """T36 : les yeux tournent autour de z (gauche-droite), pas de y (haut-bas)."""
    joints = {j.get("name"): j for j in urdf.findall("joint")}
    for nom in ("left_eye", "right_eye"):
        axe = [float(v) for v in joints[nom].find("axis").get("xyz").split()]
        assert axe == [0.0, 0.0, 1.0], "{} : axe {}".format(nom, axe)


def test_cou_consigne_haute_tourne_a_droite_comme_le_vrai_robot(urdf):
    """T117 : au vrai robot, consigne haute = tête à DROITE (caméra, 12/07). En sim, la face de la
    tête (+x au repos) doit donc finir vers −y (droite, x devant / y à gauche) à la consigne 99."""
    import math
    from didier_core.move.gaze_control import consigne_to_radians
    joint = next(j for j in urdf.findall("joint") if j.get("name") == "neck")
    ax, ay, az = (float(v) for v in joint.find("axis").get("xyz").split())
    assert (ax, ay) == (0.0, 0.0) and abs(az) == 1.0
    angle = az * consigne_to_radians(99)          # rotation équivalente autour de +z
    face = (round(math.cos(angle), 3), round(math.sin(angle), 3))
    assert face == (0.0, -1.0)                    # gravé : droite
    angle = az * consigne_to_radians(0)
    assert (round(math.cos(angle), 3), round(math.sin(angle), 3)) == (0.0, 1.0)   # gauche


# ======== Didier dessiné (maillages:=true, monde `nantes`) ========

def test_didier_dessine_ne_change_que_le_dessin():
    """Hors <visual> et place des LED (joints fixes), l'URDF est le même : masses, collisions, axes, capteurs."""
    def physique(**options):
        doc = ET.fromstring(xacro.process_file(GZ_XACRO_PATH, mappings=options).toxml())
        for lien in doc.iter("link"):
            for v in lien.findall("visual"):
                lien.remove(v)
        for j in doc.iter("joint"):
            if j.get("name").endswith("_leds_joint"):
                assert j.get("type") == "fixed"
                j.remove(j.find("origin"))
        return ET.canonicalize(ET.tostring(doc, encoding="unicode"), strip_text=True)
    assert physique(maillages="true") == physique()


def test_didier_dessine_a_toutes_ses_pieces_et_le_defaut_aucune(gz_urdf):
    doc = ET.fromstring(xacro.process_file(GZ_XACRO_PATH, mappings={"maillages": "true"}).toxml())
    pieces = {m.get("filename") for m in doc.iter("mesh")}
    assert len(pieces) == 11
    for p in pieces:
        assert os.path.isfile(p.replace("model://", os.path.join(PACKAGES_DIR, "didier_sim", "models") + "/")), p
    assert list(gz_urdf.iter("mesh")) == []
    # Contrat de leds_sim_node : UN visual par lien de LED, nommé <lien>_visual par gz.
    for lien in doc.iter("link"):
        if lien.get("name").endswith("_leds_link"):
            assert len(lien.findall("visual")) == 1
