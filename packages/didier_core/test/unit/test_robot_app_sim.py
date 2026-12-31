"""Décision 15 de la spec L2 (lot L2b) — robot_app.launch.py gagne 7 arguments pour la SIM, et le
robot ne voit AUCUNE différence. Plus un 8e (décision de David du 15/11) : `exiger_validation_roues`,
VRAI par défaut, lu par animations_node seul, mis à faux par la seule entrée sim. Valeurs GRAVÉES en littéral (relevées sur main 8065be0, avant
L2b) : jamais recalculées avec le fichier testé.

Lu par AST (le venv de l'hôte n'a pas `launch`) :
  - sans argument, les paramètres effectifs de chaque nœud sont ceux d'avant ;
  - les sept arguments ne paramètrent QUE web_bridge_node ;
  - les blocs roues (wheels_node, drive_launch) et les 5 servos sont intouchés ; use_sim_time
    n'est pas déclaré (il passe par héritage jusqu'à drive.launch.py, fait 12 de la spec) ;
  - aucun fichier de configuration d'un Pi ne passe web_drive, rehearsal ou use_sim_time, ni ne
    cite complement_sim.launch.py.
"""
import ast
import pathlib
import re

MONO = pathlib.Path(__file__).resolve().parents[4]
ROBOT_APP = MONO / "packages" / "didier_bringup" / "launch" / "robot_app.launch.py"
COMPLEMENT = MONO / "packages" / "didier_bringup" / "launch" / "complement_sim.launch.py"
WEB_BRIDGE = MONO / "packages" / "didier_web" / "didier_web" / "web_bridge_node.py"

# Les sept arguments et leur défaut (= la valeur d'avant L2b), décision 15, et la vue de face
# (25/12), huitième argument du pont.
ARGUMENTS_SIM = {
    "web_port": "8765", "web_drive": "false", "rehearsal": "false",
    "camera_topic": "camera/image_raw/compressed", "camera_compressed": "true",
    "perception_topic": "", "exterior_topic": "",
}
# Le 8e argument (15/11) : la barrière roues, vraie par défaut, pour animations_node seul.
ARGUMENT_BARRIERE = {"exiger_validation_roues": "true"}
# Lot A0-6 (23/11) : le pilote du lidar réel, vrai par défaut ; seule l'entrée sim passe faux.
ARGUMENT_LIDAR = {"lidar_materiel": "true"}
# Paramètres de lidar_node, GRAVÉS (spec A0 §7 ; sllidar_c1_launch.py du pilote 3430009, sauf le
# port udev stable et frame_id = le lien laser_frame de l'URDF).
LIDAR_PARAMETRES = {"channel_type": "serial", "serial_port": "/dev/didier-lidar",
                    "serial_baudrate": 460800, "frame_id": "laser_frame", "inverted": False,
                    "angle_compensate": True, "scan_mode": "Standard"}
# Paramètres EFFECTIFS de web_bridge_node sans argument. Avant L2b : json_dir, camera_topic,
# camera_compressed, data_edit_enabled ; les cinq clés neuves valent le défaut du nœud.
WEB_BRIDGE_SANS_ARGUMENT = {
    "json_dir": "/home/ros2_ws/src/robot/json",
    "camera_topic": "camera/image_raw/compressed",
    "camera_compressed": True,
    "data_edit_enabled": "env DATA_EDIT (défaut false)",
    "web_port": 8765,
    "drive_enabled": False,
    "rehearsal_enabled": False,
    "perception_topic": "",
    "exterior_topic": "",
}
# Défauts déclarés par le nœud pour les cinq clés neuves (web_bridge_node.py).
DEFAUTS_DU_NOEUD = {"web_port": "8765", "drive_enabled": "False", "rehearsal_enabled": "False",
                    "perception_topic": '""', "exterior_topic": '""'}
# Tous les autres appels, texte normalisé (ast.unparse) relevé sur main 8065be0.
AUTRES_APPELS = {
    "ai_server_node": "Node(package='didier_core', executable='ai_node', name='ai_node')",
    # Seul appel changé (15/11) : la barrière roues passe par l'argument exiger_validation_roues.
    "animations_server_node": "Node(package='didier_core', executable='animations_node', name='animations_node', "
                              "parameters=[{'exiger_validation_roues': ParameterValue(LaunchConfiguration("
                              "'exiger_validation_roues'), value_type=bool)}])",
    "audio_server_node": "Node(package='didier_core', executable='audio_node', name='audio_node')",
    "face_server_node": "Node(package='didier_core', executable='face_node', name='face_node')",
    "lights_server_node": "Node(package='didier_core', executable='lights_node', name='lights_node')",
    "relays_server_node": "Node(package='didier_core', executable='relays_node', name='relays_node')",
    "system_server_node": "Node(package='didier_core', executable='system_node', name='system_node')",
    "wheels_server_node": "Node(package='didier_core', executable='wheels_node', name='wheels_node', respawn=True, respawn_delay=0.5)",
    "neck_server_node": "Node(package='didier_core', executable='servo_node', name='{}_node'.format(NECK), "
                        "parameters=[{NAME: NECK}, {HEAD_PWM_NB: config[HEAD_PWM_NB]}, {DEFAULT_POS: 50}, {MAX_POS: 180}])",
    "left_arm_server_node": "Node(package='didier_core', executable='servo_node', name='{}_node'.format(LEFT_ARM), "
                            "parameters=[{NAME: LEFT_ARM}, {HEAD_PWM_NB: config[LEFT_ARM_NB]}, {DEFAULT_POS: 90}, "
                            "{MAX_POS: 180}])",
    "right_arm_server_node": "Node(package='didier_core', executable='servo_node', name='{}_node'.format(RIGHT_ARM), "
                             "parameters=[{NAME: RIGHT_ARM}, {HEAD_PWM_NB: config[RIGHT_ARM_NB]}, "
                             "{DEFAULT_POS: 180}, {MAX_POS: 180}])",
    "left_eye_server_node": "Node(package='didier_core', executable='servo_node', name='{}_node'.format(LEFT_EYE), "
                            "parameters=[{NAME: LEFT_EYE}, {HEAD_PWM_NB: config[LEFT_EYE_NB]}, {DEFAULT_POS: 70}, "
                            "{MAX_POS: 180}])",
    "right_eye_server_node": "Node(package='didier_core', executable='servo_node', name='{}_node'.format(RIGHT_EYE), "
                             "parameters=[{NAME: RIGHT_EYE}, {HEAD_PWM_NB: config[RIGHT_EYE_NB]}, "
                             "{DEFAULT_POS: 45}, {MAX_POS: 180}])",
    "catalogue_node": "Node(package='didier_web', executable='catalogue', name='catalogue_node', "
                      "parameters=[{'json_dir': '/home/ros2_ws/src/robot/json', "
                      "'deploy_sha_file': '/home/ros2_ws/src/robot/conf/DEPLOY_SHA'}])",
    "data_edit_node": "Node(package='didier_web', executable='data_edit', name='data_edit_node', "
                      "parameters=[{'enabled': ParameterValue(EnvironmentVariable('DATA_EDIT', "
                      "default_value='false'), value_type=bool)}])",
    "drive_launch": "IncludeLaunchDescription(PythonLaunchDescriptionSource(PathJoinSubstitution("
                    "[FindPackageShare('didier_drive'), 'launch', 'drive.launch.py'])))",
}
# Ordre de lancement (group.append), inchangé.
GROUPE = ["animations_server_node", "audio_server_node", "lights_server_node", "relays_server_node",
          "system_server_node", "wheels_server_node", "neck_server_node", "left_arm_server_node",
          "right_arm_server_node", "left_eye_server_node", "right_eye_server_node", "web_bridge_node",
          "catalogue_node", "data_edit_node", "drive_launch"]
BOOLEENS = {"true": True, "false": False}


def _arbre():
    return ast.parse(ROBOT_APP.read_text(encoding="utf-8"))


def _appels_affectes(arbre):
    return {n.targets[0].id: n.value for n in ast.walk(arbre)
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
            and getattr(n.value.func, "id", None) in ("Node", "IncludeLaunchDescription")}


def _arguments_declares(arbre):
    declares = {}
    for c in ast.walk(arbre):
        if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "DeclareLaunchArgument":
            defaut = next(k.value for k in c.keywords if k.arg == "default_value")
            declares[c.args[0].value] = defaut.value if isinstance(defaut, ast.Constant) else ast.unparse(defaut)
    return declares


def _valeur_effective(noeud, declares):
    """Valeur d'un paramètre sans argument de launch : constante, ou défaut de l'argument typé."""
    if isinstance(noeud, ast.Constant):
        return noeud.value
    texte = ast.unparse(noeud)
    if texte == "ParameterValue(EnvironmentVariable('DATA_EDIT', default_value='false'), value_type=bool)":
        return "env DATA_EDIT (défaut false)"
    m = re.fullmatch(r"ParameterValue\(LaunchConfiguration\('(\w+)'\), value_type=(str|int|bool)\)", texte)
    assert m, texte
    brut = declares[m.group(1)]
    return {"str": str, "int": int, "bool": BOOLEENS.__getitem__}[m.group(2)](brut)


def test_les_sept_arguments_sont_declares_avec_les_defauts_d_avant():
    declares = _arguments_declares(_arbre())
    assert declares == {"robot_name": "EnvironmentVariable('ROBOT_NAME', default_value='didier')", **ARGUMENTS_SIM,
                        **ARGUMENT_BARRIERE, **ARGUMENT_LIDAR}


def _noeud_lance(arbre, nom):
    (appel,) = [c for c in ast.walk(arbre) if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "Node"
                and any(k.arg == "name" and isinstance(k.value, ast.Constant) and k.value.value == nom
                        for k in c.keywords)]
    return {k.arg: k.value for k in appel.keywords}


def test_le_lidar_reel_a_ses_parametres_graves_et_se_relance_seul():
    k = _noeud_lance(_arbre(), "lidar_node")
    assert ast.literal_eval(k["package"]) == "sllidar_ros2"
    assert ast.literal_eval(k["executable"]) == "sllidar_node"
    assert ast.literal_eval(k["parameters"]) == [LIDAR_PARAMETRES]
    assert ast.literal_eval(k["respawn"]) is True
    assert ast.literal_eval(k["respawn_delay"]) == 5.0
    assert ast.unparse(k["condition"]) == "IfCondition(LaunchConfiguration('lidar_materiel'))"


def test_le_noeud_des_roues_mort_est_relance_vite():
    """Relecture du 31/12 : mort seul, il laissait la dernière consigne au PCA9685 ; il coupe en démarrant."""
    k = _noeud_lance(_arbre(), "wheels_node")
    assert (ast.literal_eval(k["respawn"]), ast.literal_eval(k["respawn_delay"])) == (True, 0.5)


def test_pilote_absent_de_l_image_le_bringup_continue_sans_lidar():
    """Un Node d'un package introuvable fait échouer TOUT le launch : le lidar est sauté, dit."""
    src = ROBOT_APP.read_text(encoding="utf-8")
    assert 'get_package_share_directory("sllidar_ros2")' in src
    assert "except PackageNotFoundError:" in src
    assert "group.extend(lidar)" in src


def test_use_sim_time_n_est_pas_declare():
    assert "use_sim_time" not in _arguments_declares(_arbre())


def test_sans_argument_le_pont_web_garde_ses_parametres_d_avant():
    arbre = _arbre()
    declares = _arguments_declares(arbre)
    web = _appels_affectes(arbre)["web_bridge_node"]
    params = next(k.value for k in web.keywords if k.arg == "parameters").elts
    assert len(params) == 1
    effectifs = {k.value: _valeur_effective(v, declares) for k, v in zip(params[0].keys, params[0].values)}
    assert effectifs == WEB_BRIDGE_SANS_ARGUMENT


def test_les_cles_neuves_valent_le_defaut_declare_par_le_noeud():
    src = WEB_BRIDGE.read_text(encoding="utf-8")
    for cle, defaut in DEFAUTS_DU_NOEUD.items():
        assert f'self.declare_parameter("{cle}", {defaut})' in src, cle


def _arguments_lus(appel):
    return {c.args[0].value for c in ast.walk(appel)
            if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "LaunchConfiguration"}


def test_les_sept_arguments_ne_parametrent_que_le_pont_web_et_la_barriere_qu_animations_node():
    appels = _appels_affectes(_arbre())
    lus = {nom: _arguments_lus(appel) for nom, appel in appels.items()}
    assert {n: a for n, a in lus.items() if a} == {"web_bridge_node": set(ARGUMENTS_SIM),
                                                   "animations_server_node": set(ARGUMENT_BARRIERE)}


def test_sans_argument_la_barriere_roues_est_active():
    arbre = _arbre()
    animations = _appels_affectes(arbre)["animations_server_node"]
    params = next(k.value for k in animations.keywords if k.arg == "parameters").elts[0]
    effectifs = {k.value: _valeur_effective(v, _arguments_declares(arbre)) for k, v in zip(params.keys, params.values)}
    assert effectifs == {"exiger_validation_roues": True}


def test_les_autres_noeuds_les_roues_et_les_servos_sont_intouches():
    appels = _appels_affectes(_arbre())
    assert {n: ast.unparse(a) for n, a in appels.items() if n != "web_bridge_node"} == AUTRES_APPELS


def test_l_ordre_de_lancement_est_inchange():
    lances = [c.args[0].id for c in ast.walk(_arbre()) if isinstance(c, ast.Call)
              and getattr(c.func, "attr", None) == "append" and getattr(c.func.value, "id", None) == "group"]
    assert lances == GROUPE


def _fichiers_des_pi():
    """Les fichiers de configuration qui partent sur un Pi et y décident du lancement."""
    machines = MONO / "machines"
    return [*sorted(machines.glob("*/machine.yml")), *sorted(machines.glob("*/docker/arm/*.yml"))]


def test_aucun_fichier_d_un_pi_ne_passe_les_drapeaux_sim():
    fichiers = _fichiers_des_pi()
    assert len(fichiers) >= 4
    interdit = re.compile(r"\b(web_drive|rehearsal|use_sim_time|exiger_validation_roues)\s*:=|\b(WEB_DRIVE|REHEARSAL)\b"
                          r"|complement_sim|exiger_validation_roues")
    for f in fichiers:
        assert not interdit.search(f.read_text(encoding="utf-8")), f


def test_le_pi_robot_lance_le_bringup_sans_argument():
    src = (MONO / "machines" / "robot" / "machine.yml").read_text(encoding="utf-8")
    assert "\nlaunch_cmd: ros2 launch didier_bringup robot_app.launch.py\n" in src


def test_le_complement_sim_refuse_hors_43_avant_toute_action():
    # D12 (L5-2b) : le domaine se lit par le contrat (theatre_contrats.domaine, testé chez lui).
    module = ast.parse(COMPLEMENT.read_text(encoding="utf-8"))
    fonction = next(n for n in module.body
                    if isinstance(n, ast.FunctionDef) and n.name == "generate_launch_description")
    premiers = [ast.unparse(n).splitlines()[0] for n in fonction.body[:2]]
    assert premiers == ["domaine = os.environ.get('ROS_DOMAIN_ID')",
                        "if not est_sim(domaine):"]
    assert isinstance(fonction.body[1].body[0], ast.Raise)
    assert any(isinstance(n, ast.ImportFrom) and n.module == "theatre_contrats.domaine"
               and [a.name for a in n.names] == ["est_sim"] for n in module.body)


def test_le_suivi_aux_roues_n_est_lance_qu_en_sim_et_desactive():
    """spec-suiveur-sim.md §3.1 : person_follower conduit les ROUES. Lancé par le complément sim SEUL
    (garde 43 ci-dessus) ; ses deux réglages (§3 bis, règle 6) ne l'activent pas : il démarre toujours désactivé ; ni un autre launch, ni un fichier d'un Pi ne le cite."""
    noeuds = [c for c in ast.walk(ast.parse(COMPLEMENT.read_text(encoding="utf-8"))) if isinstance(c, ast.Call)
              and getattr(c.func, "id", None) == "Node"]
    suiveurs = [n for n in noeuds if any(k.arg == "executable" and ast.unparse(k.value) == "'person_follower'"
                                         for k in n.keywords)]
    assert [{k.arg: ast.unparse(k.value) for k in n.keywords} for n in suiveurs] == [
        {"package": "'didier_core'", "executable": "'person_follower'", "output": "'screen'",
         "parameters": "[{'target_height': 0.75, 'max_lin': 0.5}]"}]
    launchs = [f for f in sorted((MONO / "packages").glob("*/launch/*.py")) if f != COMPLEMENT]
    assert len(launchs) >= 5
    for f in launchs:
        assert "'person_follower'" not in ast.unparse(ast.parse(f.read_text(encoding="utf-8"))), f
    for f in _fichiers_des_pi():
        assert "person_follower" not in f.read_text(encoding="utf-8"), f


def test_les_epreuves_attendent_le_nom_du_vrai_bringup():
    """Le vrai robot fait foi (15/11) : `animations_node` (name= de robot_app.launch.py), plus
    l'« animation_node » de l'ancienne sim — dans l'épreuve d'édition et le rejeu par lot."""
    sim = MONO / "machines" / "sim"
    assert "name='animations_node'" in AUTRES_APPELS["animations_server_node"]
    edition = (sim / "validate-data-edit.sh").read_text(encoding="utf-8")
    assert "  for n in data_edit_node animations_node face_sim_node catalogue_node validation_sim_node; do\n" in edition
    rejeu = (sim / "rejouer-modifiees.sh").read_text(encoding="utf-8")
    assert 'ATTENTE_NOEUDS = ("animations_node", "face_sim_node", "leds_sim_node", "validation_sim_node", "twist_deadman")' in rejeu
    for src in (edition, rejeu):
        code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))
        assert not re.search(r"\banimation_node\b", code)
