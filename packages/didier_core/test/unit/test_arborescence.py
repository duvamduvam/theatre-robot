"""Arborescence du mono-dépôt : les 6 packages ROS autonomes du robot ont déménagé de
legacy/dadou_robot_ros/conf/ros2_dependencies/ vers packages/ (lot L1e-1, 06/11),
puis ont été renommés robot_* -> didier_* (lot L1e-2, 07/11) ; les messages
robot_interfaces sont devenus theatre_interfaces (lot L1e-3b, 07/11), et le cœur
`robot` est devenu le package packages/didier_core (lot L1e-3c, 07/11). Ce test grave le
résultat, la liste que le rôle Ansible `synchronise` pousse sur le Pi robot, et la
liste des anciens noms qu'il efface des Pi (packages_retires).

Pourquoi graver la liste de l'hôte robot : le `colcon build` d'un Pi compile TOUT
ros2_ws/src/ ; un package en trop (sim-only) ou en moins (chaîne roues) se découvre
sinon sur le robot. Les listes sont lues dans les VRAIS fichiers : depuis L1e-4c (11/11), le
contenu de chaque machine est machines/<machine>/machine.yml (deploy/hosts ne garde que
l'inventaire et `machine:`).
"""
import pathlib
import re
import xml.etree.ElementTree as ET

import yaml

from test.unit.parc_sim import SCRIPTS as SCRIPTS_DU_PLAN

ROBOT = pathlib.Path(__file__).resolve().parents[4] / "legacy" / "dadou_robot_ros"
LEGACY = ROBOT.parent
MONO = LEGACY.parent
PACKAGES = MONO / "packages"
# L1e-4a (08/11) : Ansible a quitté legacy/dadou_utils_ros/ansible/ pour deploy/ à la racine.
DEPLOY = MONO / "deploy"
HOSTS = DEPLOY / "hosts"
VARS = DEPLOY / "vars" / "main.yml"
# L1e-4c (11/11) : la conf et le contenu de chaque machine (ex conf/ des projets legacy, ex variables
# de contenu de hosts) vivent dans machines/<machine>/.
MACHINES = MONO / "machines"

SIX_DEMENAGES = ["didier_bringup", "didier_description", "didier_drive",
                 "didier_rehearsal", "didier_sim", "didier_web"]
# Anciens noms (avant L1e-2) : ne doivent plus exister dans packages/, et sont la
# liste `packages_retires` que le rôle synchronise efface des Pi. Écrits en dur
# (pas dérivés des nouveaux) : un test qui recalcule l'attendu ne teste rien.
ANCIENS_NOMS = ["robot_bringup", "robot_description", "robot_drive",
                "robot_rehearsal", "robot_sim", "robot_web"]
# Parmi les six, ceux en ament_python (marqueur resource/<nom> obligatoire) ; les
# trois autres sont ament_cmake (pas de marqueur).
SIX_AMENT_PYTHON = ["didier_drive", "didier_rehearsal", "didier_web"]
# L1e-3b : ancien nom des messages, ajouté à `packages_retires` (même nettoyage des Pi que
# les six de L1e-2). Écrit en dur, comme ANCIENS_NOMS.
ANCIEN_NOM_INTERFACES = "robot_interfaces"
COMMUNS = ["theatre_contrats", "theatre_interfaces", "dadou_utils_ros"]
# Liste GRAVÉE de l'hôte robot : exactement ce que le Pi reçoit depuis avant L1e-1,
# sous les noms de L1e-2 (aucun changement de comportement ; le tri « sim-only hors
# du Pi » est L1e-4). didier_jeu (sim-only) n'y figure PAS, et ne doit jamais y
# figurer sans décision. dadou_utils_ros (lib partagée) y est depuis L1e-3a ;
# theatre_interfaces y remplace robot_interfaces depuis L1e-3b ; didier_core (le cœur, qui
# vivait dans src/robot/) y entre au L1e-3c ; didier_corps_sur (le corps sûr, lancé par
# drive.launch.py devant twist_mux) y entre au lot A0-4 (20/11).
HOTE_ROBOT_GRAVE = ["dadou_utils_ros", "didier_bringup", "didier_core", "didier_corps_sur", "didier_description",
                    "didier_drive", "didier_rehearsal", "didier_sim", "didier_web",
                    "theatre_contrats", "theatre_interfaces"]
# L1e-3a : chemins (sous ros2_ws/) des copies embarquées de la lib, effacés des Pi par la
# liste `chemins_retires_lib`. Écrits en dur, comme ANCIENS_NOMS.
CHEMINS_RETIRES_LIB = ["src/robot/dadou_utils_ros", "src/vision/dadou_utils_ros",
                       "src/controller/dadou_utils_ros",
                       # + build/install des 3 packages qui embarquaient la lib : une copie
                       # périmée dans install/<pkg> masquerait packages/dadou_utils_ros.
                       "build/robot", "install/robot", "build/vision", "install/vision",
                       "build/controller", "install/controller"]


def _hosts():
    return yaml.safe_load(HOSTS.read_text(encoding="utf-8"))


def _machine(nom):
    """Contenu de la machine `nom` : machines/<nom>/machine.yml (L1e-4c)."""
    return yaml.safe_load((MACHINES / nom / "machine.yml").read_text(encoding="utf-8"))


def _machines():
    """{nom: contenu} de toutes les machines qui portent un machine.yml."""
    return {p.parent.name: yaml.safe_load(p.read_text(encoding="utf-8"))
            for p in sorted(MACHINES.glob("*/machine.yml"))}


def _listes_packages():
    """Toutes les listes de packages ROS déclarées : (origine, liste)."""
    trouvees = []
    for nom, variables in _machines().items():
        if variables and "packages" in variables:
            trouvees.append((f"machines/{nom}/machine.yml", variables["packages"]))
    defaut = yaml.safe_load(VARS.read_text(encoding="utf-8")).get("packages_default")
    if defaut is not None:
        trouvees.append(("vars/main.yml:packages_default", defaut))
    return trouvees


def test_l_ancien_dossier_n_existe_plus():
    assert not (ROBOT / "conf" / "ros2_dependencies").exists()


def test_les_six_packages_sont_dans_packages_avec_leur_package_xml():
    for nom in SIX_DEMENAGES:
        assert (PACKAGES / nom / "package.xml").is_file(), nom


def test_l_hote_robot_pousse_exactement_les_onze_packages_graves():
    robot = _machine("robot")
    assert sorted(robot["packages"]) == HOTE_ROBOT_GRAVE
    assert len(robot["packages"]) == len(set(robot["packages"])), "doublon dans la liste"


def test_les_communs_sont_la_liste_par_defaut():
    defaut = yaml.safe_load(VARS.read_text(encoding="utf-8"))["packages_default"]
    assert sorted(defaut) == sorted(COMMUNS)


def test_tout_package_cite_dans_une_liste_existe_dans_packages():
    listes = _listes_packages()
    assert listes, "aucune liste de packages trouvée : le test ne vérifierait rien"
    for origine, liste in listes:
        for nom in liste:
            assert (PACKAGES / nom / "package.xml").is_file(), f"{origine} cite {nom!r}, absent de packages/"


def test_la_variable_packages_n_est_plus_une_liste_apt():
    """Les gants déclaraient `packages: [vim, ...]` (paquets apt, jamais lus) : le rôle
    synchronise aurait tenté de rsync-er un dossier « vim »."""
    for origine, liste in _listes_packages():
        assert "vim" not in liste, origine


# --- L1e-2 : renommage robot_* -> didier_* -------------------------------------

def _nom_declare(package_xml):
    return ET.parse(package_xml).getroot().findtext("name")


def _build_type(package_xml):
    return ET.parse(package_xml).getroot().findtext("export/build_type")


def test_les_six_ont_un_package_xml_dont_le_nom_est_celui_du_dossier():
    for nom in SIX_DEMENAGES:
        assert _nom_declare(PACKAGES / nom / "package.xml") == nom, nom


def test_aucun_ancien_nom_ne_subsiste_dans_packages():
    for ancien in ANCIENS_NOMS:
        assert not (PACKAGES / ancien).exists(), ancien


def test_packages_retires_est_la_liste_gravee_des_sept_anciens_noms():
    retires = yaml.safe_load(VARS.read_text(encoding="utf-8"))["packages_retires"]
    assert sorted(retires) == ["robot_bringup", "robot_description", "robot_drive",
                               "robot_interfaces", "robot_rehearsal", "robot_sim", "robot_web"]
    assert len(retires) == len(set(retires)), "doublon dans packages_retires"


def test_la_tache_de_nettoyage_precede_la_copie_des_packages():
    """Le nettoyage doit passer AVANT le rsync (sinon colcon compile anciens et
    nouveaux au build qui suit) et couvrir src/, build/ et install/."""
    taches = yaml.safe_load((DEPLOY / "roles" / "synchronise"
                             / "tasks" / "main.yml").read_text(encoding="utf-8"))
    noms = [t.get("name", "") for t in taches]
    nettoyage = next(i for i, t in enumerate(taches) if "packages_retires" in str(t.get("loop", "")))
    copie = next(i for i, n in enumerate(noms) if n.startswith("Synchronize mono-repo package"))
    assert nettoyage < copie
    t = taches[nettoyage]
    assert t["file"]["state"] == "absent" and t.get("become") is True
    assert "['src', 'build', 'install']" in t["loop"]


def test_l_hote_robot_lance_le_bringup_renomme():
    assert _machine("robot")["launch_cmd"] == "ros2 launch didier_bringup robot_app.launch.py"


def test_le_marqueur_resource_de_chaque_ament_python_porte_le_nom_du_package():
    ament_python = sorted(p.parent.name for p in PACKAGES.glob("*/package.xml")
                          if _build_type(p) == "ament_python")
    # Garde-fou : la recherche doit trouver les trois des six (sinon le test ne vérifie rien).
    assert set(SIX_AMENT_PYTHON) <= set(ament_python), ament_python
    for nom in ament_python:
        ressources = sorted(f.name for f in (PACKAGES / nom / "resource").iterdir())
        assert ressources == [nom], (nom, ressources)


# --- L1e-3a : la lib partagée dadou_utils_ros devient un package de packages/ ----

def test_aucun_lien_symbolique_dadou_utils_ros_ne_subsiste_dans_legacy():
    """Les 3 dépôts embarquaient la lib par un symlink (copié par le rsync copy_links) :
    s'il revenait, le Pi aurait deux copies de la lib et la vieille pourrait masquer la neuve."""
    liens = [str(p.relative_to(MONO)) for p in LEGACY.rglob("dadou_utils_ros")
             if p.is_symlink() and ".venv" not in p.parts]
    assert liens == [], liens


def test_la_lib_est_un_package_dont_le_nom_est_celui_du_dossier():
    xml = PACKAGES / "dadou_utils_ros" / "package.xml"
    assert xml.is_file()
    assert _nom_declare(xml) == "dadou_utils_ros"
    assert _build_type(xml) == "ament_python"
    assert (PACKAGES / "dadou_utils_ros" / "dadou_utils_ros" / "__init__.py").is_file()


def test_la_lib_est_dans_packages_default():
    defaut = yaml.safe_load(VARS.read_text(encoding="utf-8"))["packages_default"]
    assert "dadou_utils_ros" in defaut


def test_chemins_retires_lib_est_la_liste_gravee_des_trois_copies_embarquees():
    retires = yaml.safe_load(VARS.read_text(encoding="utf-8"))["chemins_retires_lib"]
    assert sorted(retires) == sorted(CHEMINS_RETIRES_LIB)
    assert len(retires) == len(set(retires)), "doublon dans chemins_retires_lib"


def test_la_tache_de_nettoyage_de_la_lib_precede_la_copie_des_packages():
    taches = yaml.safe_load((DEPLOY / "roles" / "synchronise"
                             / "tasks" / "main.yml").read_text(encoding="utf-8"))
    noms = [t.get("name", "") for t in taches]
    nettoyage = next(i for i, t in enumerate(taches) if "chemins_retires_lib" in str(t.get("loop", "")))
    copie = next(i for i, n in enumerate(noms) if n.startswith("Synchronize mono-repo package"))
    assert nettoyage < copie
    t = taches[nettoyage]
    assert t["file"]["state"] == "absent" and t.get("become") is True
    assert t["file"]["path"].startswith("{{ ansible_env.HOME }}/{{ ros2_ws }}/")


# --- L1e-3b : robot_interfaces -> theatre_interfaces ------------------------------

def test_les_interfaces_sont_un_package_cmake_dont_le_nom_est_celui_du_dossier():
    xml = PACKAGES / "theatre_interfaces" / "package.xml"
    assert xml.is_file()
    assert _nom_declare(xml) == "theatre_interfaces"
    assert _build_type(xml) == "ament_cmake"
    cmake = (PACKAGES / "theatre_interfaces" / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "project(theatre_interfaces)" in cmake
    # Noms de MESSAGES inchangés : StringTime reste généré (le type de tous les topics).
    assert '"msg/StringTime.msg"' in cmake


def test_l_ancien_dossier_des_interfaces_n_existe_plus():
    assert not (PACKAGES / ANCIEN_NOM_INTERFACES).exists()


def test_plus_aucun_fichier_de_code_ni_de_conf_ne_cite_l_ancien_nom():
    """Imports, `<depend>`, compose, Dockerfiles, scripts CLI : un oubli ne se voit qu'au
    `colcon build` (dépendance introuvable) ou au démarrage d'un nœud (ImportError).
    Seule exception : la liste `packages_retires` d'Ansible, qui DOIT le citer."""
    suffixes = {".py", ".sh", ".yml", ".yaml", ".xml", ".txt", ".cfg", ".launch"}
    exclus = {".venv", "venv", ".git", "build", "install", "log", "__pycache__", "node_modules"}
    fautes = []
    for p in MONO.rglob("*"):
        if exclus & set(p.relative_to(MONO).parts) or not p.is_file():
            continue
        if p.suffix not in suffixes and not p.name.startswith("Dockerfile") \
                and p.name not in ("hosts", "Makefile") and p.parent.name != "scripts":
            continue
        if p in (VARS, pathlib.Path(__file__).resolve()):
            continue
        if ANCIEN_NOM_INTERFACES in p.read_text(encoding="utf-8", errors="ignore"):
            fautes.append(str(p.relative_to(MONO)))
    assert fautes == [], fautes


# --- L1e-3c : le cœur robot -> packages/didier_core ---------------------------------

CORE = PACKAGES / "didier_core"
# Chemins (sous ros2_ws/) de l'ancienne forme du package robot, effacés des Pi par la liste
# `chemins_retires_robot`. Écrits en dur, comme ANCIENS_NOMS.
CHEMINS_RETIRES_ROBOT = ["src/robot/robot", "src/robot/dadou_utils_ros", "src/robot/setup.py",
                         "src/robot/package.xml", "src/robot/setup.cfg", "src/robot/resource",
                         "src/robot/test", "build/robot", "install/robot",
                         # Restes sous conf/ que colcon trouve depuis que src/robot/ n'est plus un
                         # package (déploiement du 08/11) : ils recompilaient `robot` et les robot_*.
                         "src/robot/conf/ros2/setup.py", "src/robot/conf/ros2/package.xml",
                         "src/robot/conf/ros2/setup.cfg", "src/robot/conf/ros2/resource",
                         "src/robot/conf/ros2/test", "src/robot/conf/ros2_dependencies"]
# Exécutables du cœur : NOMS INCHANGÉS par le déménagement (décision 9 : aucun exécutable
# renommé — launch, scripts et ros2 run les tapent). Liste gravée, cibles comprises.
EXECUTABLES_CORE = {
    "animations_node": "didier_core.nodes.animations_node:main",
    "audio_node": "didier_core.nodes.audio_node:main",
    "face_sim": "didier_core.nodes.face_sim_node:main",
    "gaze_follower": "didier_core.nodes.gaze_follower_node:main",
    "lights_node": "didier_core.nodes.lights_node:main",
    "person_follower": "didier_core.nodes.person_follower_node:main",
    "relays_node": "didier_core.nodes.relays_node:main",
    "servo_node": "didier_core.nodes.servo_node:main",
    "system_node": "didier_core.nodes.system_node:main",
    "wheels_node": "didier_core.nodes.wheels_node:main",
}
SYNCHRONISE = DEPLOY / "roles" / "synchronise" / "tasks" / "main.yml"
# L1e-4c : compose ARM dans la conf de la machine robot. L2b : la sim = le service `robot` du
# compose multi-conteneurs (l'ancien banc mono-conteneur banc-robot/ est supprimé).
COMPOSES = [(MACHINES / "robot" / "docker" / "arm" / "docker-compose-arm.yml", None),
            (MACHINES / "sim" / "docker-compose.yml", "robot")]


def test_le_coeur_est_un_package_ament_python_dont_le_nom_est_celui_du_dossier():
    assert _nom_declare(CORE / "package.xml") == "didier_core"
    assert _build_type(CORE / "package.xml") == "ament_python"
    assert (CORE / "didier_core" / "__init__.py").is_file()
    assert (CORE / "didier_core" / "nodes" / "wheels_node.py").is_file()
    assert (CORE / "test" / "conftest.py").is_file() and (CORE / "pytest.ini").is_file()
    # Les tests ne sont PAS dans le module (ils seraient installés sur le Pi).
    assert not (CORE / "didier_core" / "tests").exists()


def test_l_ancien_module_robot_et_sa_forme_ament_ont_quitte_legacy():
    assert not (ROBOT / "robot").exists()
    for nom in ("setup.py", "package.xml", "setup.cfg", "resource", "test"):
        assert not (MACHINES / "robot" / "ros2" / nom).exists(), nom   # ex conf/ros2 (L1e-4c)


def test_les_executables_du_coeur_gardent_leur_nom():
    import re
    setup = (CORE / "setup.py").read_text(encoding="utf-8")
    actifs = dict(re.findall(r'^\s*"(\w+) = ([\w.:]+)"', setup, re.M))
    assert actifs == EXECUTABLES_CORE
    assert "package_name = 'didier_core'" in setup
    cfg = (CORE / "setup.cfg").read_text(encoding="utf-8")
    assert "$base/lib/didier_core" in cfg and "lib/robot" not in cfg


def test_les_dependants_du_coeur_le_declarent_sous_son_nouveau_nom():
    # L5-2b : le régisseur et le jeu ne dépendent plus du cœur (journal dans theatre_contrats) ;
    # l'ancien nom `robot` ne doit revenir chez aucun des trois.
    for nom, depend_du_coeur in (("didier_bringup", True), ("didier_rehearsal", False), ("didier_jeu", False)):
        deps = [d.text for d in ET.parse(PACKAGES / nom / "package.xml").getroot().iter("exec_depend")]
        assert ("didier_core" in deps) is depend_du_coeur and "robot" not in deps, (nom, deps)


def test_chemins_retires_robot_est_la_liste_gravee_de_l_ancienne_forme():
    retires = yaml.safe_load(VARS.read_text(encoding="utf-8"))["chemins_retires_robot"]
    assert sorted(retires) == sorted(CHEMINS_RETIRES_ROBOT)
    assert len(retires) == len(set(retires)), "doublon dans chemins_retires_robot"
    # Les DONNÉES de src/robot/ ne doivent jamais y entrer.
    for donnee in ("src/robot/json", "src/robot/medias", "src/robot/conf", "src/robot/db", "src/robot"):
        assert donnee not in retires, donnee


def _source_robot(rel):
    """Fichier du PC que les copies de l'hôte robot (L1e-4b) poseraient en src/robot/<rel> —
    None si aucune copie n'y écrit : data/{json,medias,db}/ → src/robot/{json,medias,db}/,
    machines/robot/ → src/robot/conf/ (L1e-4c), rien d'autre (plus de copie « projet »)."""
    tete = rel.split("/")[0]
    if tete in ("json", "medias", "db"):
        return MONO / "data" / rel
    if tete == "conf":
        return MACHINES / "robot" / rel[len("conf/"):]
    return None


def test_aucun_chemin_retire_du_coeur_n_existe_dans_l_arbre_rsynce():
    """Idempotence : une entrée de la liste encore présente dans ce que les copies du robot
    poussent reviendrait à chaque passage — effacée puis recopiée, « changed » sans fin
    (ecart-pi.sh rouge) et, pour un descripteur, un package fantôme compilé par colcon. Depuis
    L1e-4b, l'hôte robot ne reçoit plus que data/{json,medias,db} et conf/ (voir _source_robot) ;
    L1e-4c y ajoute la partie sim de l'ancienne conf/ (chemins_retires_sim)."""
    variables = yaml.safe_load(VARS.read_text(encoding="utf-8"))
    retires = (variables["chemins_retires_robot"] + variables["chemins_retires_legacy_robot"]
               + variables["chemins_retires_sim"])
    sources = [p[len("src/robot/"):] for p in retires if p.startswith("src/robot/")]
    assert sources, "aucune entrée src/robot/ : le test ne vérifierait rien"
    for rel in sources:
        source = _source_robot(rel)
        assert source is None or not source.exists(), rel


def test_le_nettoyage_du_coeur_est_conditionnel_et_precede_la_copie_des_packages():
    taches = yaml.safe_load(SYNCHRONISE.read_text(encoding="utf-8"))
    noms = [t.get("name", "") for t in taches]
    nettoyage = next(i for i, t in enumerate(taches) if "chemins_retires_robot" in str(t.get("loop", "")))
    detection = next(i for i, t in enumerate(taches)
                     if "chemins_retires_robot" in str(t.get("shell", "")))
    copie = next(i for i, n in enumerate(noms) if n.startswith("Synchronize mono-repo package"))
    assert detection < nettoyage < copie
    t = taches[nettoyage]
    assert t["file"]["state"] == "absent" and t.get("become") is True
    assert t["file"]["path"].startswith("{{ ansible_env.HOME }}/{{ ros2_ws }}/")
    # Idempotent : seules les entrées détectées sont effacées ; la détection ne change rien
    # et tourne aussi en --check (ecart-pi.sh).
    registre = taches[detection]["register"]
    assert t["when"] == f"item in {registre}.stdout_lines"
    assert taches[detection]["changed_when"] is False and taches[detection]["check_mode"] is False


def test_la_sentinelle_du_coeur_est_dans_le_package_et_gitignoree():
    assert _machine("robot")["sentinelle_build"] == "src/didier_core/change"
    script = (MACHINES / "robot" / "scripts" / "launch-ros-in-docker.sh").read_text(encoding="utf-8")
    assert "CHANGE_FILE=/home/ros2_ws/src/didier_core/change\n" in script
    ignores = (MONO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "packages/didier_core/change" in ignores


def test_les_compose_montent_le_coeur_a_plat_et_posent_la_racine_des_donnees():
    for compose, nom in COMPOSES:
        service = _service(compose, nom)
        volumes = service["volumes"]
        coeur = [v for v in volumes if v.endswith(":/home/ros2_ws/src/didier_core")]
        assert len(coeur) == 1 and coeur[0].split(":")[0].endswith("/didier_core"), (compose.name, coeur)
        assert not [v for v in volumes if v.endswith("/src/robot/robot") or "/src/robot/setup.py" in v
                    or v.endswith(":/home/ros2_ws/src/robot")], compose.name
        assert "DIDIER_DATA_DIR=/home/ros2_ws/src/robot/" in service["environment"], compose.name
        assert service["build"]["additional_contexts"]["didier_core"].endswith("/didier_core"), compose.name


def test_plus_aucun_fichier_de_code_ni_de_conf_ne_cite_le_package_robot():
    """`package="robot"`, `ros2 run robot`, `src/robot/robot`, `from robot.`, `import robot` :
    un oubli ne se voit qu'au lancement (package introuvable) ou à l'import d'un nœud. Seule
    exception : la liste de nettoyage d'Ansible (vars/main.yml), qui DOIT citer l'ancienne forme."""
    import re
    motif = re.compile(r'package=["\']robot["\']|ros2 run robot\b|src/robot/robot\b'
                       r'|^\s*from robot[. ]|^\s*import robot\b', re.M)
    suffixes = {".py", ".sh", ".yml", ".yaml", ".xml", ".txt", ".cfg", ".launch", ".ini"}
    exclus = {".venv", "venv", ".git", "build", "install", "log", "__pycache__", "node_modules"}
    fautes = []
    for p in MONO.rglob("*"):
        if exclus & set(p.relative_to(MONO).parts) or not p.is_file():
            continue
        if p.suffix not in suffixes and not p.name.startswith("Dockerfile") \
                and p.name not in ("hosts", "Makefile", "Jenkinsfile") and p.parent.name != "scripts":
            continue
        if p in (VARS, pathlib.Path(__file__).resolve()):
            continue
        if motif.search(p.read_text(encoding="utf-8", errors="ignore")):
            fautes.append(str(p.relative_to(MONO)))
    assert fautes == [], fautes


# --- L1e-3d : la vision -> packages/didier_vision ----------------------------------------

import pytest  # noqa: E402  (bloc ajouté par lot : garde chaque lot lisible d'un tenant)

VISION = LEGACY / "dadou_vision_ros"
VISION_PKG = PACKAGES / "didier_vision"
EXECUTABLES_VISION = {
    "vision_status": "didier_vision.nodes.vision_status_node:main",
    "person_tracker": "didier_vision.nodes.person_tracker_node:main",
    "chat": "didier_vision.nodes.chat_node:main",
    "reflection": "didier_vision.nodes.reflection_node:main",
}


def test_la_vision_est_un_package_ament_python_dont_le_nom_est_celui_du_dossier():
    assert _nom_declare(VISION_PKG / "package.xml") == "didier_vision"
    assert _build_type(VISION_PKG / "package.xml") == "ament_python"
    assert (VISION_PKG / "didier_vision" / "__init__.py").is_file()
    assert (VISION_PKG / "didier_vision" / "nodes" / "chat_node.py").is_file()
    assert (VISION_PKG / "test" / "conftest.py").is_file() and (VISION_PKG / "pytest.ini").is_file()
    assert (VISION_PKG / "launch" / "vision.launch.py").is_file()
    assert (VISION_PKG / "resource" / "didier_vision").is_file()
    # Les tests ne sont PAS dans le module (ils seraient installés sur le Pi) ; la sentinelle
    # de build est gitignorée et ne vit jamais dans le module.
    assert not (VISION_PKG / "didier_vision" / "tests").exists()
    assert not (VISION_PKG / "didier_vision" / "change").exists()


def test_l_ancien_module_vision_et_sa_forme_ament_ont_quitte_legacy():
    assert not (VISION / "vision").exists()
    for nom in ("setup.py", "package.xml", "setup.cfg", "resource", "launch"):
        assert not (MACHINES / "vision" / "ros2" / nom).exists(), nom   # ex conf/ros2 (L1e-4c)
    for nom in ("conftest.py", "pytest.ini"):
        assert not (VISION / nom).exists(), nom


def test_les_executables_de_la_vision_gardent_leur_nom():
    import re
    setup = (VISION_PKG / "setup.py").read_text(encoding="utf-8")
    actifs = dict(re.findall(r"^\s*'(\w+) = ([\w.:]+)'", setup, re.M))
    assert actifs == EXECUTABLES_VISION
    assert "package_name = 'didier_vision'" in setup
    assert "(os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py'))" in setup
    cfg = (VISION_PKG / "setup.cfg").read_text(encoding="utf-8")
    assert "$base/lib/didier_vision" in cfg and "lib/vision" not in cfg


def test_le_launch_de_la_vision_cible_le_package_renomme():
    launch = (VISION_PKG / "launch" / "vision.launch.py").read_text(encoding="utf-8")
    assert launch.count('package="didier_vision"') == 4
    assert 'package="vision"' not in launch


def test_la_sentinelle_de_la_vision_est_dans_le_package_et_gitignoree():
    script = (MACHINES / "vision" / "scripts" / "launch-ros-in-docker.sh").read_text(encoding="utf-8")
    assert "CHANGE_FILE=/home/ros2_ws/src/didier_vision/change\n" in script
    assert "ros2 launch didier_vision vision.launch.py" in script
    ignores = (MONO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "packages/didier_vision/change" in ignores


def test_les_compose_de_la_vision_montent_le_package_a_plat_et_posent_la_racine_des_donnees():
    # L1e-4c : compose ARM dans machines/vision/. L2b : le PC = le service `vision` de la sim
    # multi-conteneurs (l'ancien banc x86 banc-vision/docker-compose-x86.yml est supprimé).
    for nom, build, compose, service_nom in (
            ("arm", True, MACHINES / "vision" / "docker" / "arm" / "docker-compose-arm.yml", None),
            ("x86", True, MACHINES / "sim" / "docker-compose.yml", "vision")):
        service = _service(compose, service_nom)
        volumes = service["volumes"]
        code = [v for v in volumes if v.endswith(":/home/ros2_ws/src/didier_vision")]
        assert len(code) == 1 and code[0].split(":")[0].endswith("/didier_vision"), (nom, code)
        # Plus de montage du module, de setup.py, de package.xml ni de launch sous src/vision/ ;
        # conf/ et medias/ (ARM) restent montés : ce sont les données.
        assert not [v for v in volumes if "/src/vision/vision" in v or "/src/vision/setup.py" in v
                    or "/src/vision/package.xml" in v or "/src/vision/launch" in v], nom
        assert "DIDIER_VISION_DATA_DIR=/home/ros2_ws/src/vision/" in service["environment"], nom
        if build:
            assert service["build"]["additional_contexts"]["didier_vision"].endswith("/didier_vision")
    dockerfile = (MACHINES / "vision" / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY --from=didier_vision . /home/ros2_ws/src/didier_vision\n" in dockerfile
    actives = [ligne for ligne in dockerfile.splitlines() if not ligne.lstrip().startswith("#")]
    assert not [ligne for ligne in actives if ligne.startswith("COPY vision/") or "conf/ros2" in ligne]


def test_plus_aucun_fichier_de_code_ni_de_conf_ne_cite_le_package_vision():
    """`package="vision"`, `ros2 run|launch vision`, `src/vision/vision`, `from vision.`,
    `import vision` : un oubli ne se voit qu'au lancement ou à l'import d'un nœud. `hosts` et
    `vars/main.yml` (moitié Ansible, test suivant) sont traités à part."""
    import re
    motif = re.compile(r'package=["\']vision["\']|ros2 (?:run|launch) vision\b|src/vision/vision\b'
                       r'|^\s*from vision[. ]|^\s*import vision\b', re.M)
    suffixes = {".py", ".sh", ".yml", ".yaml", ".xml", ".txt", ".cfg", ".launch", ".ini"}
    exclus = {".venv", "venv", ".git", "build", "install", "log", "__pycache__", "node_modules"}
    fautes = []
    for p in MONO.rglob("*"):
        if exclus & set(p.relative_to(MONO).parts) or not p.is_file():
            continue
        if p.suffix not in suffixes and not p.name.startswith("Dockerfile") \
                and p.name not in ("Makefile", "Jenkinsfile") and p.parent.name != "scripts":
            continue
        if p in (HOSTS, VARS, pathlib.Path(__file__).resolve()):
            continue
        if motif.search(p.read_text(encoding="utf-8", errors="ignore")):
            fautes.append(str(p.relative_to(MONO)))
    assert fautes == [], fautes


def test_l_hote_vision_pousse_son_package_et_lit_sa_sentinelle_renommee():
    vision = _machine("vision")
    assert "didier_vision" in vision["packages"]
    assert vision["sentinelle_build"] == "src/didier_vision/change"
    assert vision["launch_cmd"] == "ros2 run didier_vision vision_status --ros-args -r __ns:=/didier"


# Ancienne forme de la vision sur le Pi (L1e-3d, 08/11), écrite en dur comme CHEMINS_RETIRES_ROBOT.
CHEMINS_RETIRES_VISION = [
    "src/vision/vision", "src/vision/setup.py", "src/vision/package.xml", "src/vision/setup.cfg",
    "src/vision/resource", "src/vision/launch", "src/vision/conftest.py", "src/vision/pytest.ini",
    "src/vision/conf/ros2", "build/vision", "install/vision",
]


def _source_vision(rel):
    """Fichier du PC que les copies de l'hôte vision poseraient en src/vision/<rel> — None si aucune
    copie n'y écrit. Depuis L1e-4c : machines/vision/ → src/vision/conf/, rien d'autre (plus de
    copie « projet » de legacy/dadou_vision_ros/ ; le code arrive par packages/didier_vision)."""
    if rel.split("/")[0] == "conf":
        return MACHINES / "vision" / rel[len("conf/"):]
    return None


def test_chemins_retires_vision_est_la_liste_gravee_et_epargne_les_donnees():
    retires = yaml.safe_load(VARS.read_text(encoding="utf-8"))["chemins_retires_vision"]
    assert sorted(retires) == sorted(CHEMINS_RETIRES_VISION)
    assert len(retires) == len(set(retires))
    for donnee in ("src/vision", "src/vision/conf", "src/vision/medias", "src/vision/mediamtx",
                   "src/vision/db", "src/vision/tools", "src/vision/conf/secret"):
        assert donnee not in retires, donnee
    # Idempotence : rien de la liste ne doit exister dans l'arbre rsyncé (sinon recopié à chaque passage).
    for rel in (p[len("src/vision/"):] for p in retires if p.startswith("src/vision/")):
        source = _source_vision(rel)
        assert source is None or not source.exists(), rel


def test_le_nettoyage_couvre_aussi_la_vision():
    taches = yaml.safe_load(SYNCHRONISE.read_text(encoding="utf-8"))
    assert any("chemins_retires_vision" in str(t.get("loop", "")) for t in taches)
    assert any("chemins_retires_vision" in str(t.get("shell", "")) for t in taches)


# --- L1e-4a : Ansible -> deploy/ à la racine, épuré -----------------------------------------

# Écrits en dur (un test qui recalcule l'attendu ne teste rien). Rôles GARDÉS : tout ce qui restait
# après le ménage décidé par l'étude (§5.8) — y compris des rôles que plus aucun playbook courant
# n'appelle (nginx, ros_humble_*…), que la spec n'a pas listés : leur sort se tranche ailleurs.
ROLES_GARDES = [
    "activate-i2c", "colcon_build", "command_root", "config-hote", "conteneur",
    "desktop_lunch", "dir_struct",
    "download-install-deb-from-url", "linux-package", "logging",
    "python", "ros_humble_base", "ros_humble_desktop", "secrets", "services",
    "set-bashrc", "start-scripts", "synchronise", "usb-audio",
]
ROLES_SUPPRIMES = ["activate-spi", "download-install-docker-from-url", "root_ssh",
                   "ros_dependencies", "waveshare-screen", "set-vim", "jenkins", "sonar",
                   "nginx",   # nginx : aucun playbook ne l'appelle (git grep, L1e-4e)
                   # L5-6 : ni playbook (même en commentaire), ni doc, ni script ne les nomme ;
                   # l'installation de Docker passe par les .deb de `download-install-deb-from-url`.
                   "docker-compose", "docker-install", "docker-prune",
                   # D44 : seules des lignes en commentaire des install-pios-*.yml les nommaient.
                   "blinka", "docker-arm64", "info", "screen-config"]
PLAYBOOKS_GARDES = ["deploy-pios.yml", "install-pios-lite.yml", "install-pios-full.yml",
                    "install-controller-ubuntu.yml",
                    # L1d-4 (13/11) : retour des éditions du robot vers data/ du PC.
                    "rapatrier-editions.yml"]
PLAYBOOKS_SUPPRIMES = ["install-ci.yml", "install-ci-github-actions.yml", "configure-local-ci.yml",
                       "install-test-pios.yml", "deploy-test-pios.yml"]


def test_ansible_vit_dans_deploy_et_plus_dans_legacy():
    assert (DEPLOY / "deploy-pios.yml").is_file()
    for f in ("hosts", "ecart-pi.sh", "vars/main.yml", "attendu/robot.txt", "attendu/vision.txt"):
        assert (DEPLOY / f).is_file(), f
    # Nextcloud ressuscite parfois un dossier après `git mv` : même vide, il ne doit pas revenir.
    assert not (LEGACY / "dadou_utils_ros" / "ansible").exists()
    assert not (LEGACY / "dadou_utils_ros" / "jenkins").exists()
    assert not (DEPLOY / "legacy").exists()
    assert not (DEPLOY / "group_vars" / "jenkins_server").exists()


def test_les_roles_de_deploy_sont_exactement_la_liste_gravee():
    presents = sorted(p.name for p in (DEPLOY / "roles").iterdir() if p.is_dir())
    assert presents == sorted(ROLES_GARDES)
    for role in ROLES_SUPPRIMES:
        assert not (DEPLOY / "roles" / role).exists(), role


def test_les_playbooks_ci_et_test_sont_supprimes():
    for pb in PLAYBOOKS_GARDES:
        assert (DEPLOY / pb).is_file(), pb
    for pb in PLAYBOOKS_SUPPRIMES:
        assert not (DEPLOY / pb).exists(), pb


def test_tout_role_appele_par_les_deux_playbooks_courants_existe():
    for pb in ("deploy-pios.yml", "install-pios-lite.yml"):
        roles = [r["role"] for r in yaml.safe_load((DEPLOY / pb).read_text(encoding="utf-8"))[0]["roles"]]
        assert roles, pb
        for role in roles:
            assert (DEPLOY / "roles" / role / "tasks" / "main.yml").is_file(), (pb, role)


def test_les_chemins_du_depot_se_deduisent_de_deploy_en_un_seul_dirname():
    variables = yaml.safe_load(VARS.read_text(encoding="utf-8"))
    # L4d-1c c-3 (spec L4 décision 66) : plus rien ne part de legacy/ (`local_projects_dir` supprimé).
    assert "local_projects_dir" not in variables
    assert variables["packages_dir"] == "{{ playbook_dir | dirname }}/packages"
    # L1e-4b : la racine elle-même (git status du sha déployé).
    assert variables["depot_dir"] == "{{ playbook_dir | dirname }}"
    # L1e-4c : les machines.
    assert variables["machines_dir"] == "{{ playbook_dir | dirname }}/machines"
    assert (DEPLOY.parent / "machines" / "robot" / "machine.yml").is_file()
    # Ce que ces gabarits donnent depuis deploy/ doit exister.
    assert (DEPLOY.parent / "legacy" / "dadou_robot_ros").is_dir()
    assert (DEPLOY.parent / ".git").exists()
    assert (DEPLOY.parent / "packages" / "didier_core").is_dir()


def test_le_groupe_integration_a_quitte_l_inventaire():
    assert "integration" not in _hosts()


# --- L1e-4b : données du robot -> data/ à la racine ------------------------------------------

DONNEES = MONO / "data"
# Écrits en dur. Déchets de l'ancienne copie « projet » relevés sur le Pi robot le 08/11.
CHEMINS_RETIRES_LEGACY_ROBOT = [
    "src/robot/.claude", "src/robot/.github", "src/robot/.pytest_cache", "src/robot/.vscode",
    "src/robot/CLAUDE.md", "src/robot/README.md", "src/robot/ci", "src/robot/ci_test",
    "src/robot/conftest.py", "src/robot/dadou_robot_ros.code-workspace", "src/robot/docs",
    "src/robot/essais", "src/robot/firmware", "src/robot/launch.txt", "src/robot/pytest.ini",
    "src/robot/requirements-test.txt", "src/robot/requirements.txt", "src/robot/todo.txt",
]
# Chemins (relatifs à la racine du dépôt) qui décident du suffixe -dirty du sha déployé.
# L1e-4c : machines/ remplace legacy/dadou_robot_ros/conf et legacy/dadou_vision_ros.
CHEMINS_DEPLOYES = ["packages", "data", "machines", "deploy"]
# L2b : la sim multi-conteneurs (services robot et monde) ; l'ancien banc mono-conteneur est supprimé.
COMPOSE_SIM = MACHINES / "sim/docker-compose.yml"
COMPOSE_ARM = MACHINES / "robot/docker/arm/docker-compose-arm.yml"


def _service(compose, nom=None):
    """Le service `nom` du compose, ou son seul (premier) service."""
    services = yaml.safe_load(compose.read_text(encoding="utf-8"))["services"]
    return services[nom] if nom else next(iter(services.values()))


def _taches():
    return yaml.safe_load(SYNCHRONISE.read_text(encoding="utf-8"))


def test_les_donnees_sont_dans_data_et_ont_quitte_legacy():
    for nom in ("json", "medias", "db"):
        assert (DONNEES / nom).is_dir(), nom
        # Nextcloud ressuscite parfois un dossier après `git mv` : même vide, il ne revient pas.
        assert not (ROBOT / nom).exists(), nom
    assert (DONNEES / "json" / "sequences").is_dir()
    assert (DONNEES / "medias" / "visuals" / "mouth").is_dir()
    assert (DONNEES / "db" / "sequences.db").is_file()


def test_les_compose_du_pc_montent_et_copient_depuis_data():
    # L2b : machines/sim/docker-compose.yml, deux niveaux sous la racine ; robot ET monde.
    for nom in ("robot", "monde"):
        service = _service(COMPOSE_SIM, nom)
        assert service["build"]["additional_contexts"]["data"] == "../../data", nom
        sources = {v.split(":")[1]: v.split(":")[0] for v in service["volumes"]}
        assert sources["/home/ros2_ws/src/robot/json"] == "../../data/json", nom
        assert sources["/home/ros2_ws/src/robot/medias"] == "../../data/medias", nom
    assert (COMPOSE_SIM.parent / "../../data/json").resolve() == DONNEES / "json"
    # Le monde monte AUSSI json/ pour leds_sim_node.
    assert "../../data/json:/home/ros2_ws/json" in _service(COMPOSE_SIM, "monde")["volumes"]


def test_le_compose_arm_garde_la_disposition_du_pi():
    """Le compose ARM tourne SUR LE PI (src/robot/conf/docker/arm/) : les données y sont dans
    src/robot/ (chemin Pi inchangé, décision L1e-4), soit ../../.. — pas data/."""
    service = _service(COMPOSE_ARM)
    assert service["build"]["additional_contexts"]["data"] == "../../.."
    assert "../../../json:/home/ros2_ws/src/robot/json" in service["volumes"]
    assert "../../../medias:/home/ros2_ws/src/robot/medias" in service["volumes"]


def test_les_dockerfiles_copient_les_donnees_depuis_le_contexte_data():
    for nom in ("robot/docker/Dockerfile", "sim/monde/Dockerfile"):
        lignes = (MACHINES / nom).read_text(encoding="utf-8").splitlines()
        copies = [l for l in lignes if l.startswith("COPY ")]
        assert not [l for l in copies if l.split()[1] in ("json/", "medias/", "db/")], nom
        assert "COPY --from=data json/ /home/ros2_ws/src/robot/json/" in copies, nom


def test_aucun_audio_prive_n_entre_dans_l_image_publiee_du_robot():
    """SÉCURITÉ (image dadouuu/dadou-robot-arm publiée sur le Hub, dépôt public ; audios privés du
    14/11). Sur le Pi, le contexte `data` est src/robot/, dont medias/audios/ est rempli par Ansible
    avec les sons du dossier privé : la SEULE copie de medias/ de l'image les exclut."""
    lignes = (MACHINES / "robot/docker/Dockerfile").read_text(encoding="utf-8").splitlines()
    medias = [l for l in lignes if l.startswith("COPY ") and "medias" in l]
    assert medias == ["COPY --from=data --exclude=audios/* medias/ /home/ros2_ws/src/robot/medias/"]
    # Aucune autre copie ne peut ramasser medias/ (copie de tout le contexte data, ADD).
    assert not [l for l in lignes if l.startswith("COPY --from=data .") or l.startswith("ADD ")]


def test_seule_la_machine_robot_porte_donnees_dir():
    machines = _machines()
    porteurs = sorted(m for m, v in machines.items() if v and "donnees_dir" in v)
    assert porteurs == ["robot"]
    assert machines["robot"]["donnees_dir"] == "{{ playbook_dir | dirname }}/data"


def test_plus_aucune_copie_projet_depuis_legacy():
    """L1e-4c : robot et vision ne recevaient plus la copie « projet » (ni celle, à plat, de conf/ros2/) ;
    L4d-1c c-3 (spec L4 décision 66) : la branche entière part avec l'ancienne télécommande, sa dernière
    utilisatrice — aucune tâche ne lit `local_project_dir`, aucune machine ne le déclare."""
    assert "local_project" not in (DEPLOY / "roles" / "synchronise" / "tasks" / "main.yml").read_text(encoding="utf-8")
    for nom, contenu in _machines().items():
        assert "local_project_dir" not in (contenu or {}), nom


def test_l_hote_robot_recoit_data_et_conf_par_deux_copies_explicites():
    taches = _taches()
    donnees = next(t for t in taches if str(t.get("name", "")).startswith("Synchronize robot data"))
    assert donnees["when"] == "donnees_dir is defined"
    assert donnees["loop"] == ["json", "medias", "db"]
    assert donnees["synchronize"]["src"] == "{{ donnees_dir }}/{{ item }}/"
    assert donnees["synchronize"]["dest"] == "{{ ros2_ws }}/src/{{ project_ros_dir }}/{{ item }}/"
    # L1e-4c : la conf vient de machines/<machine>/ (robot ET vision), plus de legacy/.
    conf = next(t for t in taches if str(t.get("name", "")).startswith("Synchronize machine conf"))
    assert "when" not in conf          # L4d-1c c-3 : toutes les machines (plus de copie « projet »)
    assert conf["synchronize"]["src"] == "{{ conf_machine_dir }}/"
    assert conf["synchronize"]["dest"] == "{{ ros2_ws }}/src/{{ project_ros_dir }}/conf/"
    # Jamais un secret par le rsync ; ni le contenu ni la doc de la machine (lus sur le PC).
    for exclu in ("--exclude=/secret", "--exclude=.venv/", "--exclude=/machine.yml",
                  "--exclude=/README.md"):
        assert exclu in conf["synchronize"]["rsync_opts"], exclu
    copie = next(i for i, t in enumerate(taches) if str(t.get("name", "")).startswith("Synchronize mono-repo package"))
    assert taches.index(donnees) < copie and taches.index(conf) < copie


def test_chemins_retires_legacy_robot_est_la_liste_gravee_et_epargne_les_donnees():
    variables = yaml.safe_load(VARS.read_text(encoding="utf-8"))
    retires = variables["chemins_retires_legacy_robot"]
    assert sorted(retires) == sorted(CHEMINS_RETIRES_LEGACY_ROBOT)
    assert len(retires) == len(set(retires))
    for donnee in ("src/robot", "src/robot/json", "src/robot/medias", "src/robot/db", "src/robot/conf"):
        assert donnee not in retires, donnee
    assert not [p for p in retires if not p.startswith("src/robot/") or p.count("/") != 2], retires
    # Détection et effacement conditionnels : même tâche que l'ancienne forme du cœur.
    taches = _taches()
    assert any("chemins_retires_legacy_robot" in str(t.get("shell", "")) for t in taches)
    assert any("chemins_retires_legacy_robot" in str(t.get("loop", "")) for t in taches)
    assert "conf/docker/sim/workspace" in variables["dechets_rsync"]


def test_le_sha_deploye_ne_depend_que_des_chemins_deployes():
    variables = yaml.safe_load(VARS.read_text(encoding="utf-8"))
    assert variables["chemins_deployes"] == CHEMINS_DEPLOYES
    for chemin in CHEMINS_DEPLOYES:
        assert (MONO / chemin).is_dir(), chemin
    sha = next(t for t in _taches() if str(t.get("name", "")).startswith("Write the deployed git sha"))
    contenu = sha["copy"]["content"]
    assert ("lookup('pipe', 'git -C ' ~ depot_dir ~ ' status --porcelain -- ' ~ "
            "(chemins_deployes | join(' ')))") in contenu
    assert "rev-parse HEAD" in contenu and "local_projects_dir" not in contenu


def test_un_journal_de_fumee_non_suivi_ne_salit_pas_le_sha(tmp_path):
    """Comportement de la commande du rôle (git status --porcelain -- <chemins_deployes>) sur un
    dépôt jetable : un fichier non suivi sous docs/ (fumée en cours) n'y apparaît pas ; une
    modification d'un chemin déployé, si (vécu le 08/11 : sha faussement -dirty)."""
    import subprocess

    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True,
                              text=True, env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                              "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                                              "HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}).stdout

    chemins = yaml.safe_load(VARS.read_text(encoding="utf-8"))["chemins_deployes"]
    git("init", "-q")
    for rel in [*chemins, "docs"]:
        (tmp_path / rel).mkdir(parents=True, exist_ok=True)
        (tmp_path / rel / "suivi.txt").write_text("x\n")
    git("add", ".")
    git("commit", "-q", "-m", "init")
    (tmp_path / "docs" / "fumee" / "journaux" / "2026-11-08-1923").mkdir(parents=True)
    (tmp_path / "docs" / "fumee" / "journaux" / "2026-11-08-1923" / "resultat.json").write_text("{}")
    (tmp_path / "docs" / "suivi.txt").write_text("modifié\n")
    assert git("status", "--porcelain", "--", *chemins) == ""
    for rel in chemins:
        (tmp_path / rel / "suivi.txt").write_text("modifié\n")
        assert git("status", "--porcelain", "--", *chemins) != "", rel
        git("checkout", "-q", "--", rel)


# --- L1e-4c : conf des machines -> machines/<machine>/, contenu -> machine.yml -----------------

# Écrits en dur. Ce que la sim prend de l'ancienne conf/ du robot (machines/sim/, à plat), le banc
# x86 du robot et celui de la vision.
SIM_A_PLAT = sorted([# 25/12 (B2 bis) : les verdicts purs de l'épreuve des bugs joués.
                     "bugs_verdicts.py",
                     # 16/11 (lot fiabilité des épreuves) : l'enregistreur des mesures et sa bibliothèque bash.
                     "capture_topics.py", "captures.sh",
                     "coeurs_reserves.py",
                     # 21/11 (A0-4) : contrôle de fumée « corps sûr du bringup armé ».
                     "corps_sur_bringup.py",
                     # 31/12 (T305) : les mesures pures de validate-corps-sur.sh (nan = pas mesuré).
                     "corps_sur_mesures.py",
                     # 07/12 (T90-a) : CS14 et CS15 de validate-corps-sur.sh (cliquet de taille).
                     "corps_sur_pivot.py", "corps_sur_banc.py",
                     "didier-fumee.service", "didier-fumee.timer", "docker-compose.banc.yml",
                     # 17/12 : surcouche « muet » des séances jouées au bureau (faux arecord et aplay).
                     "docker-compose.muet.yml",
                     "docker-compose.rtx.yml",
                     # 16/11 : surcouche « tête » de l'épreuve de conversation (seule, avec le banc, à monter
                     # des secrets).
                     "docker-compose.tete.yml",
                     "docker-compose.yml",
                     "fumee_page.py", "installer-fumee.sh",
                     # 18/11 : ménage des ports SHM Fast DDS morts, appelé par les entrées monde et robot.
                     "menage-shm.sh",
                     # 11/12 (D29) : ordres des épreuves pannes/chantiers publiés une fois par rclpy ;
                     # pub.sh (CLI, plus aucun appelant) supprimé.
                     "publier_ordre.py", "rejouer-modifiees.sh",
                     # 15/11 (567382b) : séance « Chantiers » en une commande.
                     "seance-chantiers.sh",
                     # 17/12 : séance jouée par l'agent (scénarios dans seances/).
                     "seance-synthetique.py",
                     # 29/12 (T219) : la vraie télécommande à la place de la simulée.
                     "telecommande-reelle.sh",
                     # Les validate-*.sh : les scripts des épreuves du plan de fumée (parc_sim.EPREUVES_PLAN, D6).
                     *SCRIPTS_DU_PLAN])
# L2b : le conteneur `monde` (Dockerfile + entrée) et l'entrée du conteneur `robot` de la sim.
SIM_MONDE = ["Dockerfile", "entree.sh"]
# A0-4 (20/11) : + la configuration du corps sûr pour la sim, montée dans le conteneur robot.
# B1 : le lecteur des sons de séquence du banc, et son pendant muet.
SIM_ROBOT = ["corps_sur.yaml", "entree.sh", "mpg123", "mpg123-muet"]
# L2b : l'ancien banc mono-conteneur (banc-robot/) et le compose x86 du banc vision sont supprimés ;
# banc-vision/ ne garde que l'alias ALSA et l'outil de réglage du casque.
BANC_VISION = ["asound-pc.conf", "audio_banc.py", "audio_veille.py"]   # + veille de l'onglet Audio (22/11)
# Hôte de l'inventaire -> machine (dossier machines/<machine>/). L4d-1a (D26) : plus de gants, un gant
# est un périphérique USB de la télécommande.
HOTES_MACHINES = {"r": "robot", "ai": "vision", "c": "telecommande", "s": "sono"}
# Variables de CONTENU (spec L1e-4, décision 5) : jamais dans hosts.
VARIABLES_DE_CONTENU = ["packages", "sentinelle_build", "launch_cmd", "noeuds_attendus",
                        "dossiers_montes", "secrets_hote", "telechargements_hote", "fichiers_etc",
                        "unites_systemd", "paquets_hote", "project_ros_dir", "project_name",
                        "donnees_dir", "conf_machine_dir", "apt_packages",
                        "edition_donnees",
                        # L3c (spec L3 décision 23) : audios privés et sha déployé, par machine.
                        "audios_prives", "sha_deploye",
                        # L4d-1b (spec L4 décision 38) : nom de l'hôte et lignes de config.txt.
                        "nom_hote", "config_txt", "cmdline_txt",
                        # L4d-1c c-3 (décision 58) : unités copiées sans être démarrées (extinction).
                        "unites_systemd_declenchees"]
CHEMINS_RETIRES_SIM = [
    "src/robot/conf/docker/sim", "src/robot/conf/docker/x8664",
    *(f"src/robot/conf/scripts/{f}" for f in (
        "coeurs_reserves.py", "fumee.sh", "fumee_page.py", "launch-sim-in-docker.sh", "pub.sh",
        "validate-catalogue.sh", "validate-jeu-a1.sh", "validate-namespace.sh",
        "validate-rehearsal-chantiers.sh", "validate-rehearsal-faults.sh",
        "validate-rehearsal-route.sh")),
    "src/robot/conf/systemd/didier-fumee.service", "src/robot/conf/systemd/didier-fumee.timer",
    "src/robot/conf/systemd/installer-fumee.sh", "src/vision/conf/docker/x86",
]
CHEMINS_RETIRES_LEGACY_VISION = [
    "src/vision/.github", "src/vision/ARCHITECTURE.md", "src/vision/CLAUDE.md", "src/vision/README.md",
    "src/vision/mediamtx", "src/vision/requirements-test.txt", "src/vision/requirements.txt",
    "src/vision/tools",
]


def test_la_conf_des_machines_a_quitte_legacy():
    # Nextcloud ressuscite parfois un dossier après `git mv` : même vide, il ne doit pas revenir.
    for ancien in (ROBOT / "conf", VISION / "conf", VISION / "mediamtx", VISION / "tools",
                   VISION / ".dockerignore"):
        assert not ancien.exists(), ancien
    for neuf in ("robot/docker/arm/docker-compose-arm.yml", "robot/scripts/launch-ros-in-docker.sh",
                 "robot/systemd/avahi-alias-didier.service", "vision/docker/Dockerfile",
                 "vision/rpi/asound.conf", "vision/secret.example", "vision/mediamtx/mediamtx.yml"):
        assert (MACHINES / neuf).is_file(), neuf
    # S4-a (08/12) : banc_bouche.py et banc_coherence.py (protocole GESTE) sont partis ;
    # banc_s4_0.py les remplace (mêmes phrases, rejeu de la cohérence sur le code de prod).
    assert (PACKAGES / "didier_vision" / "tools" / "banc_s4_0.py").is_file()


def test_la_sim_vit_dans_machines_sim():
    sim = MACHINES / "sim"
    assert sorted(p.name for p in sim.iterdir() if p.is_file() and p.name != "README.md") == SIM_A_PLAT
    # L2b : banc-robot/ supprimé ; seul son workspace/ gitignoré peut rester sur un PC.
    assert not [p for p in (sim / "banc-robot").rglob("*") if p.is_file() and "workspace" not in p.parts] \
        if (sim / "banc-robot").exists() else True
    assert not (sim / "launch-sim-in-docker.sh").exists()
    assert not (PACKAGES / "didier_sim" / "launch" / "sim.launch.py").exists()
    assert sorted(p.name for p in (sim / "monde").iterdir() if p.is_file()) == SIM_MONDE
    assert sorted(p.name for p in (sim / "robot").iterdir() if p.is_file()) == SIM_ROBOT
    assert sorted(p.name for p in (sim / "banc-vision").iterdir()
                  if p.is_file() and p.suffix != ".pyc") == BANC_VISION
    # T121 (16/12) : le micro muet de la surcouche tête ; 17/12 : le faux aplay de la séance muette.
    assert sorted(p.name for p in (sim / "tete").iterdir() if p.is_file()) == ["aplay", "arecord"]
    # Rien de la sim n'est resté dans la conf du robot (elle part sur le Pi)…
    for nom in SIM_A_PLAT:
        assert not list((MACHINES / "robot").rglob(nom)), nom
    assert not (MACHINES / "robot" / "docker" / "sim").exists()
    assert not (MACHINES / "robot" / "docker" / "x8664").exists()
    assert not (MACHINES / "vision" / "docker" / "x86").exists()
    # … sauf le protocole caméra, qui tourne dans le conteneur du VRAI robot.
    assert (MACHINES / "robot" / "scripts" / "validate-cmdvel-protocol.sh").is_file()


def test_chaque_hote_de_l_inventaire_designe_une_machine_qui_a_son_machine_yml():
    hotes = {h: v for g in _hosts().values() for h, v in (g.get("hosts") or {}).items()}
    assert {h: v["machine"] for h, v in hotes.items()} == HOTES_MACHINES
    for machine in set(HOTES_MACHINES.values()):
        assert (MACHINES / machine / "machine.yml").is_file(), machine


def test_hosts_ne_garde_que_l_inventaire():
    inventaire = _hosts()
    for groupe, contenu in inventaire.items():
        assert set(contenu) <= {"hosts", "children", "vars"}, groupe
        assert set(contenu.get("vars") or {}) <= {"ansible_user", "ansible_ssh_private_key_file"}, groupe
        for hote, variables in (contenu.get("hosts") or {}).items():
            assert set(variables) <= {"ansible_host", "machine"}, (groupe, hote, sorted(variables))
    texte = HOSTS.read_text(encoding="utf-8")
    for nom in VARIABLES_DE_CONTENU:
        assert f"{nom}:" not in texte, nom


def test_les_playbooks_chargent_machine_yml_avant_les_roles():
    for pb in ("deploy-pios.yml", "install-pios-lite.yml"):
        jeu = yaml.safe_load((DEPLOY / pb).read_text(encoding="utf-8"))[0]
        premiere = jeu["pre_tasks"][0]
        assert premiere["ansible.builtin.include_vars"]["file"] == \
            "{{ machines_dir }}/{{ machine }}/machine.yml", pb
        # Plus aucun chemin legacy/<projet>/conf dans les playbooks courants.
        assert "local_project_dir }}/conf" not in (DEPLOY / pb).read_text(encoding="utf-8"), pb


def test_robot_et_vision_prennent_leur_conf_dans_machines():
    for nom in ("robot", "vision"):
        contenu = _machine(nom)
        assert contenu["conf_machine_dir"] == "{{ machines_dir }}/" + nom
        assert contenu["project_ros_dir"] == nom and contenu["project_name"] == nom
    # Chemins Pi INCHANGÉS (décision L1e-4) : le compose ARM reste lu dans src/<projet>/conf/.
    defauts = yaml.safe_load((DEPLOY / "roles/conteneur/defaults/main.yml").read_text(encoding="utf-8"))
    assert defauts["conteneur_compose"] == ("{{ ansible_env.HOME }}/{{ ros2_ws }}/src/{{ project_ros_dir }}"
                                            "/conf/docker/arm/docker-compose-arm.yml")
    assert _machine("robot")["unites_systemd"] == ["{{ machines_dir }}/robot/systemd/avahi-alias-didier.service"]
    assert _machine("vision")["fichiers_etc"][0]["source"] == "{{ machines_dir }}/vision/rpi/asound.conf"
    assert _machine("vision")["secrets_hote"][0]["modele"] == "{{ machines_dir }}/vision/secret.example"
    # L4d-1b (01/12) : plus aucune machine ne prend sa copie « projet » dans legacy/ (la télécommande
    # neuve vient de machines/telecommande/, spec L4 décision 38).
    for nom in HOTES_MACHINES.values():
        assert "local_project_dir" not in _machine(nom), nom
    assert _machine("telecommande")["conf_machine_dir"] == "{{ machines_dir }}/telecommande"


def test_chemins_retires_sim_et_legacy_vision_sont_les_listes_gravees_et_epargnent_l_essentiel():
    variables = yaml.safe_load(VARS.read_text(encoding="utf-8"))
    assert sorted(variables["chemins_retires_sim"]) == sorted(CHEMINS_RETIRES_SIM)
    assert sorted(variables["chemins_retires_legacy_vision"]) == sorted(CHEMINS_RETIRES_LEGACY_VISION)
    tous = variables["chemins_retires_sim"] + variables["chemins_retires_legacy_vision"]
    assert len(tous) == len(set(tous))
    for garde in ("src/robot/conf/scripts/validate-cmdvel-protocol.sh", "src/robot/conf",
                  "src/robot/conf/docker", "src/robot/conf/docker/arm", "src/vision/conf",
                  "src/vision/conf/docker/arm", "src/vision/medias", "src/vision/db",
                  "src/vision/.dockerignore", "src/vision/conf/secret"):
        assert garde not in tous, garde
    # Idempotence : aucune copie ne recrée ce que la liste efface.
    for chemin in tous:
        projet, rel = chemin.split("/")[1], chemin.split("/", 2)[2]
        source = (_source_robot if projet == "robot" else _source_vision)(rel)
        assert source is None or not source.exists(), chemin
    taches = _taches()
    for liste in ("chemins_retires_sim", "chemins_retires_legacy_vision"):
        assert any(liste in str(t.get("shell", "")) for t in taches), liste
        assert any(liste in str(t.get("loop", "")) for t in taches), liste


def test_le_secret_de_la_vision_ne_peut_entrer_ni_dans_l_image_ni_dans_git():
    """SÉCURITÉ (image publiée sur le Hub, dépôt public ; spec L2, décision 6). La conf de la vision
    entre dans l'image par le contexte nommé `conf` ; deux verrous dans le dépôt : (a) le
    .dockerignore à la racine de ce contexte (machines/vision/, src/vision/conf/ sur le Pi) et (b)
    le --exclude de la copie. Le verrou (c), contrôle de l'image construite, est le rôle conteneur."""
    # (a) motif `secret` à la racine du contexte, et le fichier part bien sur le Pi avec la conf.
    assert "secret" in (MACHINES / "vision/.dockerignore").read_text(encoding="utf-8").splitlines()
    copie_conf = next(t for t in _taches() if "conf_machine_dir" in str(t.get("name", "")))
    assert not [o for o in copie_conf["synchronize"]["rsync_opts"] if "dockerignore" in o]
    # (b) la seule copie de la conf exclut `secret`.
    lignes = (MACHINES / "vision/docker/Dockerfile").read_text(encoding="utf-8").splitlines()
    conf = [l for l in lignes if l.startswith("COPY ") and "--from=conf" in l]
    assert conf == ["COPY --from=conf --exclude=secret . /home/ros2_ws/src/vision/conf/"]
    # Les deux compose donnent bien CE dossier comme contexte `conf` (Pi : src/vision/conf/ =
    # ../.. de conf/docker/arm/ ; banc : machines/vision/ du dépôt).
    arm = _service(MACHINES / "vision/docker/arm/docker-compose-arm.yml")["build"]
    assert (arm["context"], arm["dockerfile"], arm["additional_contexts"]["conf"]) == ("..", "Dockerfile", "../..")
    sim = MACHINES / "sim/docker-compose.yml"
    assert (sim.parent / _service(sim, "vision")["build"]["additional_contexts"]["conf"]).resolve() == MACHINES / "vision"
    ignores = (MONO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "machines/*/secret" in ignores and "machines/robot/DEPLOY_SHA" in ignores


def test_la_sim_garde_gz_ip_et_la_minuterie_pointe_le_banc():
    """GZ_IP=127.0.0.1 = correctif de l'A1 intermittent (11/11) : il doit survivre au déménagement."""
    # L2b : la fumée pilote le compose multi-conteneurs ; GZ_IP vit sur `monde`.
    compose = MACHINES / "sim" / "docker-compose.yml"
    assert "GZ_IP=127.0.0.1" in _service(compose, "monde")["environment"]
    # F2 (28/11) : la minuterie lance le programme F1 (machines/sim/fumee/), plus fumee.sh.
    assert 'SIM="$ICI"\n' in (MACHINES / "sim" / "installer-fumee.sh").read_text(encoding="utf-8")
    volumes = _service(compose, "monde")["volumes"]
    for script in ("validate-namespace.sh", "validate-catalogue.sh", "validate-machines.sh",
                   "validate-rehearsal-chantiers.sh", "validate-jeu-a1.sh"):
        montage = next(v for v in volumes if v.startswith(f"./{script}:"))
        assert (compose.parent / montage.split(":")[0]).resolve() == MACHINES / "sim" / script


# --- L1e-4e (11/11) : le ménage de L1e. Chemins gravés en dur, pas dérivés. -------------------------

def test_la_doc_est_a_la_racine_et_a_quitte_legacy():
    docs = MONO / "docs"
    for f in ("chantiers.md", "operations.md", "architecture.md", "interfaces.md", "README.md",
              "etude-architecture-globale.md", "incidents/README.md", "software/overview.md",
              "hardware/overview.md", "etudes/etude-standards-robotique.md"):
        assert (docs / f).is_file(), f
    assert not (ROBOT / "docs").exists()
    # 29/11 : les règles de sécurité roues vivent dans le CLAUDE.md de la RACINE (seul fichier de
    # règles) ; l'ancien CLAUDE.md du robot est archivé, il ne doit pas revenir comme 2e source.
    assert not (ROBOT / "CLAUDE.md").exists()
    assert "Sécurité roues" in (ROBOT.parents[1] / "CLAUDE.md").read_text(encoding="utf-8")
    assert (docs / "archives" / "claude-md" / "dadou_robot_ros.md").is_file()


def test_essais_et_firmwares_sont_dans_atelier():
    atelier = MONO / "atelier"
    for f in ("essais/voix/bench.py", "firmware/pico_odometry/odom_protocol.py", "outils/releve_pi.sh"):
        assert (atelier / f).is_file(), f
    # L4d-1c c-2 (spec L4 décision 54) : le protocole de la télécommande a déménagé, une seule copie.
    assert not (atelier / "firmware/remote_usb/remote_protocol.py").exists()
    assert (MONO / "packages/telecommande_core/telecommande_core/pilotes/trames.py").is_file()
    assert not (ROBOT / "essais").exists() and not (ROBOT / "firmware").exists()


def test_l_outillage_mort_de_legacy_est_supprime():
    utils = LEGACY / "dadou_utils_ros"
    for ancien in (ROBOT / "ci", ROBOT / "ci_test", utils / "conf", utils / "docs", utils / "scripts",
                   utils / "jenkins", ROBOT / "requirements.txt", VISION / "requirements.txt",
                   ROBOT / "requirements-test.txt", VISION / "requirements-test.txt"):
        assert not ancien.exists(), ancien


def test_les_requirements_de_test_sont_a_la_racine_et_dans_la_vision():
    racine = (MONO / "requirements-test.txt").read_text(encoding="utf-8").splitlines()
    actifs = [ligne for ligne in racine if ligne and not ligne.startswith("#")]
    assert actifs == ["pytest", "filetype", "colorlog", "psutil", "xacro", "imageio", "py_trees==2.6.0",
                      "aiohttp", "Pillow==13.0.0", "pyyaml"]   # pyyaml : didier_corps_sur.reglages (A0-3, 19/11) ;
    # Pillow épinglé (L4a, 29/11) : les images de référence de telecommande_core sont comparées au pixel près
    vision = (PACKAGES / "didier_vision" / "requirements-test.txt").read_text(encoding="utf-8").splitlines()
    assert [ligne for ligne in vision if ligne and not ligne.startswith("#")] == [
        "pytest", "sqlobject", "numpy<2", "anthropic>=2.9,<3"]
    # Même borne que l'image de la vision (16/11 : SDK Anthropic de la tête).
    image = (MACHINES / "vision" / "requirements.txt").read_text(encoding="utf-8").splitlines()
    assert "anthropic>=2.9,<3" in image and "openai>=1.50.0" in image


# --- L1d-4 : les deux gardes du déploiement, le rapatriement, le drapeau DATA_EDIT ------------
# Spec L1d, décisions 7 ter, 10 et 13. Noms des tâches GRAVÉS : la place des gardes (avant toute
# copie) se lit dans le vrai rôle.

GARDE_1 = "Count robot data edits not brought back to git (L1d guard 1)"
REFUS_1 = "Refuse to deploy over robot data edits not brought back"
ECRASER = "Archive the overwritten edits journal (ecraser_editions=true)"
GARDE_2 = "Check that every data element passed the sim gate (L1d guard 2)"
REFUS_2 = "Refuse to deploy data that did not pass the sim gate"


def _tache(taches, nom):
    return next(t for t in taches if t.get("name") == nom)


def test_les_deux_gardes_ouvrent_le_role_avant_toute_copie():
    taches = _taches()
    noms = [t.get("name") for t in taches]
    assert noms[:5] == [GARDE_1, REFUS_1, ECRASER, GARDE_2, REFUS_2]
    premiere_copie = next(i for i, t in enumerate(taches) if "synchronize" in t)
    assert premiere_copie > 4
    for nom in (GARDE_1, GARDE_2):
        tache = _tache(taches, nom)
        assert tache["check_mode"] is False, nom      # jouée aussi par ecart-pi.sh (--check)
        assert tache["changed_when"] is False, nom
        assert tache["when"] == "donnees_dir is defined", nom


def test_la_garde_des_editions_a_une_echappatoire_explicite_et_celle_de_la_porte_sim_aucune():
    taches = _taches()
    assert _tache(taches, REFUS_1)["when"] == [
        "donnees_dir is defined", "(editions_en_attente.stdout | int) > 0",
        "not (ecraser_editions | default(false) | bool)"]
    assert "rapatrier-editions.yml" in _tache(taches, REFUS_1)["fail"]["msg"]
    assert "ecraser_editions | default(false) | bool" in _tache(taches, ECRASER)["when"]
    assert "not ansible_check_mode" in _tache(taches, ECRASER)["when"]
    assert _tache(taches, REFUS_2)["when"] == ["donnees_dir is defined", "porte_sim.rc != 0"]
    assert _tache(taches, GARDE_2)["command"]["argv"] == [
        "{{ ansible_playbook_python }}", "-m", "theatre_contrats.donnees", "non-validees", "{{ donnees_dir }}"]
    assert _tache(taches, GARDE_2)["delegate_to"] == "localhost"
    assert "ecraser" not in yaml.safe_dump([_tache(taches, GARDE_2), _tache(taches, REFUS_2)])


def _compter_editions(tmp_path):
    """Joue le shell VRAI de la garde 1 sur un faux Pi (variables Jinja remplacées)."""
    import subprocess
    script = _tache(_taches(), GARDE_1)["shell"].replace(
        "{{ ansible_env.HOME }}/{{ ros2_ws }}/src/{{ project_ros_dir }}", str(tmp_path))
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout.strip()


def test_la_garde_des_editions_compte_chaque_ligne_de_chaque_journal_en_attente(tmp_path):
    assert _compter_editions(tmp_path) == "0"            # Pi sans json/backup/
    backup = tmp_path / "json" / "backup"
    backup.mkdir(parents=True)
    (backup / "EDITIONS-EN-ATTENTE.jsonl").write_text('{"id":"a"}\n{"id":"b"}\n', encoding="utf-8")
    assert _compter_editions(tmp_path) == "2"
    # Un rapatriement interrompu laisse son journal mis de côté : il compte aussi.
    (backup / "EDITIONS-EN-ATTENTE.rapatriement.jsonl").write_text('{"id":"c"}\n\n', encoding="utf-8")
    assert _compter_editions(tmp_path) == "3"
    # Les journaux archivés (rapatriés, écrasés) ne comptent plus.
    for nom in ("EDITIONS-EN-ATTENTE.jsonl", "EDITIONS-EN-ATTENTE.rapatriement.jsonl"):
        (backup / nom).rename(backup / nom.replace("EN-ATTENTE", "rapatriees-210507"))
    assert _compter_editions(tmp_path) == "0"


def test_la_copie_des_donnees_exclut_les_sauvegardes_et_temporaires_de_l_ecrivain():
    donnees_copie = next(t for t in _taches() if str(t.get("name", "")).startswith("Synchronize robot data"))
    options = donnees_copie["synchronize"]["rsync_opts"]
    assert "--exclude=/backup/" in options
    assert "--exclude=/.tmp/" in options


def test_le_drapeau_data_edit_est_faux_dans_le_depot_et_passe_au_conteneur():
    assert _machine("robot")["edition_donnees"] is False
    assert "DATA_EDIT=${DATA_EDIT:-false}" in _service(COMPOSE_ARM)["environment"]
    conteneur = yaml.safe_load((DEPLOY / "roles" / "conteneur" / "tasks" / "main.yml").read_text(encoding="utf-8"))
    recreer = next(t for t in conteneur if t.get("name") == "Recreate the project container")
    assert recreer["environment"] == {
        "DATA_EDIT": "{{ 'true' if (edition_donnees | default(false) | bool) else 'false' }}"}


def test_l_ecrivain_est_attendu_sur_le_robot_et_l_observateur_sim_jamais():
    attendus = _machine("robot")["noeuds_attendus"]
    assert "/didier/data_edit_node" in attendus
    assert not [n for n in attendus if "validation_sim" in n]


def test_le_rapatriement_ne_commite_jamais_et_verifie_git_avant_de_tirer():
    texte = (DEPLOY / "rapatrier-editions.yml").read_text(encoding="utf-8")
    jeu = yaml.safe_load(texte)[0]
    assert jeu["pre_tasks"][0]["ansible.builtin.include_vars"]["file"] == "{{ machines_dir }}/{{ machine }}/machine.yml"
    for interdit in ("git commit", "git add", "git push", "git checkout", "git stash", "git reset"):
        assert interdit not in texte, interdit
    taches = jeu["tasks"][-1]["block"]
    noms = [t["name"] for t in taches]
    assert noms.index("Check the journal and the git state of every target") \
        < noms.index("Refuse when the journal is unreadable or a target is modified in git") \
        < noms.index("Pull the edited files from the Pi") \
        < noms.index("Bring the edits into data/ and run the data tests") \
        < noms.index("Stop when the data tests are red (data/ restored, journal left pending)") \
        < noms.index("Archive the brought-back journal (the deployment guard no longer sees it)")
    assert (DEPLOY / "rapatrier_editions.py").is_file()


def test_ecart_pi_porte_le_volet_des_editions_non_rapatriees():
    texte = (DEPLOY / "ecart-pi.sh").read_text(encoding="utf-8")
    assert "json/backup/EDITIONS-EN-ATTENTE*.jsonl" in texte
    assert "ROUGE (c) éditions non rapatriées" in texte
    assert "rapatrier-editions.yml" in texte


# --- L2a (spec L2, décisions 4, 5, 6, 16) : un Dockerfile par machine ----------------------------
# Valeurs GRAVÉES en littéral (pas dérivées des fichiers testés).

# Contextes nommés du Dockerfile de chaque machine = sa liste `packages` + conf (+ data, robot).
CONTEXTES_DOCKERFILE = {
    "robot": sorted(HOTE_ROBOT_GRAVE + ["conf", "data"]),
    # Lot O1 (18/11) : + didier_perception (objets_node, lancé par vision.launch.py).
    "vision": ["conf", "dadou_utils_ros", "didier_perception", "didier_vision", "theatre_contrats", "theatre_interfaces"],
    # Lot L3b (28/11) : la sono, 1re machine sans dadou_utils_ros (spec L3 décision 15).
    "sono": ["conf", "sono_core", "theatre_contrats", "theatre_gabarit", "theatre_interfaces"],
    # Lot L4d-1b (01/12, spec L4 décision 38) : la télécommande neuve, même forme que la sono.
    "telecommande": ["conf", "telecommande_core", "theatre_contrats", "theatre_gabarit", "theatre_interfaces"],
}
# Copies en plus d'une par contexte : robot, data en deux (json/ + medias/) et conf en deux ; sono,
# conf en deux (ses deux listes de dépendances d'abord, pour le cache apt/pip, puis le tout).
COPIES_EN_PLUS = {"robot": 2, "vision": 0, "sono": 1, "telecommande": 1}
# Les compose qui construisent chaque Dockerfile ; « fichier#service » = le service d'un compose
# à plusieurs services (L2b : la sim multi-conteneurs).
COMPOSES_DOCKERFILE = {
    "robot": ["robot/docker/arm/docker-compose-arm.yml", "sim/docker-compose.yml#robot"],
    "vision": ["vision/docker/arm/docker-compose-arm.yml", "sim/docker-compose.yml#vision"],
    "sono": ["sono/docker/arm/docker-compose-arm.yml", "sim/docker-compose.yml#sono"],
    "telecommande": ["telecommande/docker/arm/docker-compose-arm.yml", "sim/docker-compose.yml#telecommande"],
}
CHEMINS_RETIRES_L2 = [
    "src/robot/conf/docker/arm/Dockerfile-arm", "src/robot/conf/docker/arm/.dockerignore",
    "src/robot/conf/docker/.dockerignore", "src/robot/conf/docker/Dockerfile-bak",
    "src/robot/conf/docker/docker_bashrc", "src/robot/conf/docker/jenkins",
    "src/robot/conf/docker/scripts", "src/vision/conf/docker/arm/Dockerfile-arm",
    "src/vision/conf/docker/arm/Dockerfile-arm.dockerignore",
]
CONTENEUR = DEPLOY / "roles" / "conteneur" / "tasks" / "main.yml"


def _copies(machine):
    lignes = (MACHINES / machine / "docker" / "Dockerfile").read_text(encoding="utf-8").splitlines()
    return [l for l in lignes if l.startswith(("COPY ", "ADD "))]


def test_un_dockerfile_par_machine_qui_ne_copie_que_des_contextes_nommes():
    for machine, contextes in CONTEXTES_DOCKERFILE.items():
        copies = _copies(machine)
        # Rien du contexte principal (le dossier docker/) : chaque copie vient d'un contexte nommé.
        assert copies and all(l.startswith("COPY --from=") for l in copies), machine
        assert sorted({l.split()[1].removeprefix("--from=") for l in copies}) == contextes, machine
        # Exactement une copie par contexte nommé ; robot : data en deux (json/ + medias/) et conf en
        # deux (ses deux listes de dépendances d'abord, pour le cache apt/pip — 16/11 — puis le tout).
        assert len(copies) == len(contextes) + COPIES_EN_PLUS[machine], machine
        if machine == "robot":
            assert copies[0] == "COPY --from=conf packages-docker.txt requirements.txt /home/ros2_ws/src/robot/conf/"
        if machine == "sono":
            assert copies[0] == "COPY --from=conf packages-docker.txt requirements.txt /home/ros2_ws/src/sono/conf/"
        # Le contexte nommé de chaque package = sa liste dans machine.yml.
        assert sorted(_machine(machine)["packages"] + ["conf"] + (["data"] if machine == "robot" else [])) == contextes
        for paquet in _machine(machine)["packages"]:
            assert f"COPY --from={paquet} . /home/ros2_ws/src/{paquet}" in copies, (machine, paquet)
        assert not (MACHINES / machine / "docker" / "arm" / "Dockerfile-arm").exists(), machine


def test_les_compose_donnent_les_memes_contextes_et_montent_les_memes_packages():
    for machine, composes in COMPOSES_DOCKERFILE.items():
        paquets = sorted(_machine(machine)["packages"])
        for rel in composes:
            fichier, _, nom = rel.partition("#")
            compose = MACHINES / fichier
            service = _service(compose, nom or None)
            build = service["build"]
            # Le Dockerfile de la machine, construit avec son dossier docker/ comme contexte.
            assert (compose.parent / build["context"]).resolve() == MACHINES / machine / "docker", rel
            assert build["dockerfile"] == "Dockerfile", rel
            assert sorted(build["additional_contexts"]) == CONTEXTES_DOCKERFILE[machine], rel
            montes = sorted(v.split(":")[1].removeprefix("/home/ros2_ws/src/") for v in service["volumes"]
                            if v.split(":")[1].removeprefix("/home/ros2_ws/src/") in paquets + ["didier_jeu"])
            assert montes == paquets, rel
            for paquet in paquets:
                source = build["additional_contexts"][paquet]
                if "/arm/" in rel:
                    # Compose du Pi : disposition ros2_ws/src/<package>, quatre niveaux au-dessus.
                    assert source == f"../../../../{paquet}", (rel, paquet)
                else:
                    assert (compose.parent / source).resolve() == PACKAGES / paquet, (rel, paquet)
        # Les compose ARM : la conf de la machine = src/<projet>/conf/, ../.. de conf/docker/arm/.
        assert _service(MACHINES / composes[0])["build"]["additional_contexts"]["conf"] == "../.."


def test_le_script_du_robot_construit_un_workspace_vierge_et_passe_ses_arguments():
    """Décision 16 : build aussi sans install/ ; `exec` du launch avec "$@" — l'ENTRYPOINT n'en passe
    aucun, donc sur le Pi le launch tourne sans argument (comportement identique)."""
    script = (MACHINES / "robot/scripts/launch-ros-in-docker.sh").read_text(encoding="utf-8").splitlines()
    assert 'if [ -f "$CHANGE_FILE" ] || [ ! -f /home/ros2_ws/install/setup.bash ]; then' in script
    actives = [l for l in script if l.strip() and not l.lstrip().startswith("#")]
    assert actives[-1] == 'exec ros2 launch didier_bringup robot_app.launch.py "$@"'
    assert [l for l in actives if "ros2 launch" in l] == [actives[-1]]
    entree = [l for l in (MACHINES / "robot/docker/Dockerfile").read_text(encoding="utf-8").splitlines()
              if l.startswith("ENTRYPOINT")]
    assert entree == ['ENTRYPOINT ["/bin/bash", "-c", "source /home/ros2_ws/src/robot/conf/scripts/launch-ros-in-docker.sh"]']


def test_chemins_retires_l2_est_la_liste_gravee_et_epargne_le_dockerfile_et_le_verrou_du_secret():
    variables = yaml.safe_load(VARS.read_text(encoding="utf-8"))
    retires = variables["chemins_retires_l2"]
    assert sorted(retires) == sorted(CHEMINS_RETIRES_L2)
    assert len(retires) == len(set(retires))
    for garde in ("src/robot/conf/docker", "src/robot/conf/docker/Dockerfile", "src/robot/conf/docker/arm",
                  "src/robot/conf/docker/arm/docker-compose-arm.yml", "src/vision/conf/docker",
                  "src/vision/conf/docker/Dockerfile", "src/vision/conf/docker/arm",
                  "src/vision/conf/.dockerignore", "src/vision/conf/secret"):
        assert garde not in retires, garde
    # Idempotence : aucune copie ne recrée ce que la liste efface.
    for chemin in retires:
        projet, rel = chemin.split("/")[1], chemin.split("/", 2)[2]
        source = (_source_robot if projet == "robot" else _source_vision)(rel)
        assert source is None or not source.exists(), chemin
    assert any("chemins_retires_l2" in str(t.get("shell", "")) for t in _taches())
    assert any("chemins_retires_l2" in str(t.get("loop", "")) for t in _taches())


def test_le_role_conteneur_refuse_une_image_qui_contient_un_secret_de_l_hote():
    """Décision 6, verrou (c) : après le `up`, chaque `secrets_hote` est cherché DANS l'image
    (/home/<dest>) ; présent ou contrôle impossible = playbook rouge."""
    taches = yaml.safe_load(CONTENEUR.read_text(encoding="utf-8"))
    noms = [t["name"] for t in taches]
    controle = taches[noms.index("Check that no host secret is inside the image")]
    echec = taches[noms.index("Fail if a host secret is inside the image (or could not be checked)")]
    assert noms.index("Recreate the project container") < noms.index(controle["name"]) < noms.index(echec["name"])
    assert controle["loop"] == "{{ secrets_hote | default([]) }}"
    assert "--entrypoint test" in controle["ansible.builtin.shell"]
    assert controle["ansible.builtin.shell"].endswith(
        '! -e "{{ item.image | default(\'/home/\' ~ item.dest) }}"')
    assert controle["check_mode"] is False and controle["failed_when"] is False
    assert echec["when"] == "item.rc != 0"
    # Le chemin contrôlé est bien celui où le Dockerfile copie la conf de la vision.
    assert "/home/" + _machine("vision")["secrets_hote"][0]["dest"] == "/home/ros2_ws/src/vision/conf/secret"
    assert "/home/ros2_ws/src/vision/conf/" in _copies("vision")[0]
    # secrets.env (16/11) : contrôlé là où le compose ARM le MONTE (pas sous /home : il est hors ros2_ws).
    assert _machine("vision")["secrets_hote"][1]["image"] == "/run/secrets/didier.env"


def test_la_cle_anthropic_de_la_tete_reste_hors_du_build_et_du_rsync():
    """16/11 : la clé Anthropic (ANTHROPIC_API_KEY de ~/.config/didier/secrets.env, source unique)
    arrive sur le Pi vision par le rôle secrets HORS de ros2_ws — donc hors de tout contexte de build
    et du rsync —, montée en LECTURE SEULE là où vision_config la lit ; son modèle versionné n'a
    qu'une valeur factice."""
    entree = _machine("vision")["secrets_hote"][1]
    assert entree == {"source": "secrets.env", "dest": ".config/didier/secrets.env",
                      "modele": "{{ machines_dir }}/vision/secrets.env.example",
                      "image": "/run/secrets/didier.env"}
    assert not entree["dest"].startswith("ros2_ws")
    volumes = _service(MACHINES / "vision/docker/arm/docker-compose-arm.yml")["volumes"]
    assert "../../../../../../.config/didier/secrets.env:/run/secrets/didier.env:ro" in volumes
    # Le chemin relatif part de src/vision/conf/docker/arm/ et remonte au HOME (6 niveaux).
    assert "../../../../../build:/home/ros2_ws/build" in volumes
    modele = (MACHINES / "vision" / "secrets.env.example").read_text(encoding="utf-8").splitlines()
    assert [l for l in modele if l and not l.startswith("#")] == ["ANTHROPIC_API_KEY=sk-ant-VOTRE_CLE_ICI"]
    # Le code lit ce chemin par défaut (pas d'import : vision_config vit dans un autre venv).
    config = (PACKAGES / "didier_vision" / "didier_vision" / "vision_config.py").read_text(encoding="utf-8")
    assert 'ANTHROPIC_SECRETS_FILE_DEFAUT = "/run/secrets/didier.env"' in config


def test_docker_et_les_fichiers_docker_morts_sont_supprimes():
    """Décision 4 : pas d'image de base commune, docker/ supprimé ; et les fichiers morts du §1."""
    assert not (MONO / "docker").exists()
    for mort in ("robot/docker/Dockerfile-bak", "robot/docker/.dockerignore", "robot/docker/arm/.dockerignore",
                 "robot/docker/docker_bashrc", "robot/docker/jenkins", "robot/docker/scripts",
                 "sim/banc-robot/Dockerfile-x86", "sim/banc-robot/docker-compose-x86.yml",
                 "sim/banc-vision/build-x86.sh", "vision/docker/arm/Dockerfile-arm.dockerignore",
                 # L2b : l'ancienne sim mono-conteneur et le banc x86 de la vision.
                 "sim/banc-robot/Dockerfile-sim", "sim/banc-robot/docker-compose-sim.yml",
                 "sim/launch-sim-in-docker.sh", "sim/banc-vision/docker-compose-x86.yml"):
        assert not (MACHINES / mort).exists(), mort
    assert "| `docker/` |" not in (MONO / "README.md").read_text(encoding="utf-8")


# --- L3b (28/11, spec L3 décisions 15, 22, 24) : la sono, 1re machine du gabarit -------------------
def test_la_machine_sono_est_gravee():
    sono = _machine("sono")
    assert sono["packages"] == ["theatre_contrats", "theatre_interfaces", "theatre_gabarit", "sono_core"]
    assert "dadou_utils_ros" not in sono["packages"]      # aucun appareil n'embarque la lib partagée
    assert (sono["project_ros_dir"], sono["project_name"]) == ("sono", "sono")
    assert sono["launch_cmd"] == "ros2 launch sono_core sono.launch.py"
    assert sono["sentinelle_build"] == "src/sono_core/change"
    assert sono["noeuds_attendus"] == ["/didier/sono"]
    assert (sono["audios_prives"], sono["sha_deploye"], sono["dossiers_montes"]) == (True, True, ["medias"])
    assert sono["fichiers_etc"] == [{"source": "{{ machines_dir }}/sono/rpi/asound.conf",
                                     "dest": "/etc/asound.conf"}]
    assert "donnees_dir" not in sono


def test_l_hote_s_est_un_pi_de_didier_sans_adresse_avant_l3c():
    hotes = _hosts()
    assert hotes["sono"]["hosts"] == {"s": {"machine": "sono"}}
    assert "sono" in hotes["didier_pi"]["children"]


def test_le_compose_arm_de_la_sono_n_est_ni_privilegie_ni_publie():
    service = _service(MACHINES / "sono/docker/arm/docker-compose-arm.yml")
    assert "privileged" not in service and "/dev:/dev" not in service["volumes"]
    assert service["devices"] == ["/dev/snd:/dev/snd", "/dev/i2c-1:/dev/i2c-1"]
    assert service["image"] == "didier/sono-arm:local"      # jamais sur le Hub (spec L3 §8)
    assert service["container_name"] == "dadou-sono-container"
    # ros2 launch en PID 1 ignore SIGTERM : sans SIGINT, docker stop tue sans repos des relais.
    assert service["stop_signal"] == "SIGINT"
    assert "ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-42}" in service["environment"]


def test_le_conteneur_du_robot_s_arrete_par_sigint():
    """T303 : SIGTERM ignoré par le launch, puis SIGKILL : wheels_node mourait sans couper les roues."""
    assert _service(MACHINES / "robot/docker/arm/docker-compose-arm.yml")["stop_signal"] == "SIGINT"


def test_le_script_de_la_sono_lance_le_launch_de_l_appareil():
    script = (MACHINES / "sono/scripts/launch-ros-in-docker.sh").read_text(encoding="utf-8").splitlines()
    assert 'if [ -f "$CHANGE_FILE" ] || [ ! -f /home/ros2_ws/install/setup.bash ]; then' in script
    actives = [l for l in script if l.strip() and not l.lstrip().startswith("#")]
    assert actives[-1] == 'exec ros2 launch sono_core sono.launch.py "$@"'


# --- L4d-1b (01/12, spec L4 décision 38) : la télécommande neuve sur le Pi `c` --------------------
def test_la_machine_telecommande_est_gravee():
    tc = _machine("telecommande")
    assert tc["packages"] == ["theatre_contrats", "theatre_interfaces", "theatre_gabarit", "telecommande_core"]
    assert (tc["project_ros_dir"], tc["project_name"]) == ("telecommande", "telecommande")
    assert tc["launch_cmd"] == "ros2 launch telecommande_core telecommande.launch.py"
    assert tc["sentinelle_build"] == "src/telecommande_core/change"
    assert tc["noeuds_attendus"] == ["/didier/telecommande"]
    assert tc["sha_deploye"] is True and "audios_prives" not in tc
    assert tc["nom_hote"] == "control"
    # KeDei KD0350AV02 (02/12, T42) : image en HDMI (720 × 480 posé par cmdline.txt, KMS), toucher
    # XPT2046 sur SPI0 CE0, PENIRQ GPIO25, mesuré au Pi ; axes redressés (brut X = verticale inversée :
    # invx, appliqué AVANT swapxy par le noyau) ; JAMAIS pmax (255 = tous les appuis rejetés).
    (spi, overlay) = tc["config_txt"]
    assert spi == "dtparam=spi=on"
    nom, _, params = overlay.removeprefix("dtoverlay=").partition(",")
    assert nom == "ads7846"
    assert dict(p.split("=") for p in params.split(",")) == {
        "cs": "0", "penirq": "25", "penirq_pull": "2", "speed": "50000", "swapxy": "1", "invx": "1", "xohms": "150"}
    assert tc["cmdline_txt"] == ["video=HDMI-A-1:720x480@60"]
    assert tc["ecran_hdmi"] is True
    assert tc["fichiers_etc"] == [{"source": "{{ machines_dir }}/telecommande/udev/99-didier-telecommande.rules",
                                   "dest": "/etc/udev/rules.d/99-didier-telecommande.rules"}]
    regles = (MACHINES / "telecommande/udev/99-didier-telecommande.rules").read_text(encoding="utf-8")
    # Numéro de série -> lien, lus règle par règle (relevés sur le Pi le 01/12).
    liens = dict(re.findall(r'ATTRS\{serial\}=="(\w+)", SYMLINK\+="([\w-]+)"', regles))
    assert liens == {"E462785763442E33": "didier-gant", "E66138935F269628": "didier-manche"}
    # Toucher de l'écran (02/12) : lien vers le nœud evdev, par le nom du périphérique d'entrée.
    toucher = re.findall(r'^SUBSYSTEM=="input", KERNEL=="event\*", ATTRS\{name\}=="([\w ]+)", '
                         r'SYMLINK\+="([\w/-]+)"$', regles, re.M)
    assert toucher == [("ADS7846 Touchscreen", "input/didier-toucher")]
    # Le rôle rejoue udev sur `input` aussi : sans lui, le lien n'apparaîtrait qu'au redémarrage.
    taches = yaml.safe_load((DEPLOY / "roles/config-hote/tasks/main.yml").read_text(encoding="utf-8"))
    (recharge,) = [t["ansible.builtin.shell"] for t in taches if t["name"] == "Reload udev after a rule change"]
    assert re.findall(r"--subsystem-match=(\w+)", recharge) == ["tty", "input"]


def test_l_hote_c_est_un_pi_de_didier_a_son_adresse():
    hotes = _hosts()
    assert hotes["control"]["hosts"] == {"c": {"ansible_host": "192.168.1.162", "machine": "telecommande"}}
    assert "control" in hotes["didier_pi"]["children"]


def test_le_compose_arm_de_la_telecommande_voit_les_peripheriques_par_classe():
    service = _service(MACHINES / "telecommande/docker/arm/docker-compose-arm.yml")
    # Ni privileged, ni devices nommés (un absent empêcherait le conteneur de démarrer), ni pid.
    assert not {"privileged", "devices", "pid"} & set(service)
    assert service["device_cgroup_rules"] == ["c 13:* rmw", "c 29:* rmw", "c 166:* rmw"]
    assert "/dev:/hote/dev:ro" in service["volumes"]
    assert not [v for v in service["volumes"] if v.split(":")[1] == "/dev"]
    assert service["stop_signal"] == "SIGINT"
    assert service["image"] == "didier/telecommande-arm:local"


def test_config_hote_pose_le_nom_et_config_txt_sans_jamais_redemarrer():
    taches = yaml.safe_load((DEPLOY / "roles/config-hote/tasks/main.yml").read_text(encoding="utf-8"))
    noms = [t["name"] for t in taches]
    for nom in ("Set the hostname (nom_hote)", "Write the machine lines of /boot/firmware/config.txt (config_txt)",
                "Refuse a kernel command line without root=", "Write /boot/firmware/cmdline.txt (cmdline_txt)",
                "Announce the reboot required by config.txt or cmdline.txt"):
        assert nom in noms, nom
    bloc = next(t for t in taches if t["name"].startswith("Write the machine lines"))
    assert bloc["ansible.builtin.blockinfile"]["path"] == "/boot/firmware/config.txt"
    assert bloc["ansible.builtin.blockinfile"]["block"].startswith("[all]\n")
    # Liste vide = bloc RETIRÉ (02/12), sans condition sur la tâche : sinon l'ancien bloc resterait.
    assert bloc["ansible.builtin.blockinfile"]["state"] == "{{ 'present' if config_txt | length > 0 else 'absent' }}"
    assert "when" not in bloc
    # cmdline.txt sans root= = Pi qui ne démarre plus : le refus passe AVANT l'écriture.
    assert noms.index("Refuse a kernel command line without root=") < \
        noms.index("Write /boot/firmware/cmdline.txt (cmdline_txt)")
    # Le playbook annonce le redémarrage, il ne le fait jamais (décision 39).
    assert not [t for t in taches if {"reboot", "ansible.builtin.reboot"} & set(t)]


# --- L3c (29/11, spec L3 décision 23) : audios privés et sha déployé par variable, image construite -
# Valeurs GRAVÉES en littéral : qui porte quoi, et les conditions exactes des tâches.
AUDIOS_PRIVES_1 = "Check the private audios folder against the manifest on the PC (audios privés 1/3)"
AUDIOS_PRIVES_REFUS = "Refuse to deploy private audios that do not match the manifest"
AUDIOS_PRIVES_MEDIAS = 'Ensure "{{ ros2_ws }}/src/{{ project_ros_dir }}/medias" exists for the private audios'
AUDIOS_PRIVES_MANIFESTE = ('Copy the audios manifest to "{{ ros2_ws }}/src/{{ project_ros_dir }}/medias/'
                           'audios-prives.json" (machine without data)')
AUDIOS_PRIVES_2 = ('Synchronize private audios "{{ medias_prives_dir }}/audios/" with "{{ ros2_ws }}/src/'
                   '{{ project_ros_dir | default(\'\') }}/medias/audios/" (audios privés 2/3)')
AUDIOS_PRIVES_3 = "Read the sha256 of the audios on the Pi (audios privés 3/3)"
AUDIOS_PRIVES_COMPARE = "Compare the audios of the Pi with the manifest on the PC"
SHA_DEPLOYE = "Write the deployed git sha (sha_deploye machines, read by catalogue_node and the device nodes)"
SI_AUDIOS = "audios_prives | default(false) | bool"


def test_audios_prives_et_sha_deploye_sont_portes_par_les_seules_machines_gravees():
    machines = _machines()
    assert sorted(m for m, v in machines.items() if v and v.get("audios_prives") is True) == ["robot", "sono"]
    # L4d-1b (spec L4 décision 38) : la télécommande neuve montre aussi sa version (tuile « Appareils »).
    assert sorted(m for m, v in machines.items() if v and v.get("sha_deploye") is True) == \
        ["robot", "sono", "telecommande"]
    # Aucune machine ne les porte à une autre valeur (un `false` explicite serait du bruit).
    assert not [m for m, v in machines.items() if v and "audios_prives" in v and m not in ("robot", "sono")]
    assert not [m for m, v in machines.items() if v and "sha_deploye" in v
                and m not in ("robot", "sono", "telecommande")]


def test_les_audios_prives_suivent_la_variable_et_plus_le_nom_de_la_machine():
    taches = _taches()
    noms = [t.get("name") for t in taches]
    ordre = [AUDIOS_PRIVES_1, AUDIOS_PRIVES_REFUS, AUDIOS_PRIVES_MEDIAS, AUDIOS_PRIVES_MANIFESTE,
             AUDIOS_PRIVES_2, AUDIOS_PRIVES_3, AUDIOS_PRIVES_COMPARE]
    assert [noms.index(n) for n in ordre] == sorted(noms.index(n) for n in ordre)
    assert noms.index(AUDIOS_PRIVES_COMPARE) - noms.index(AUDIOS_PRIVES_1) == 6   # contiguës
    for nom in (AUDIOS_PRIVES_1, AUDIOS_PRIVES_MEDIAS, AUDIOS_PRIVES_2, AUDIOS_PRIVES_3, AUDIOS_PRIVES_COMPARE):
        assert _tache(taches, nom)["when"] == SI_AUDIOS, nom
    assert _tache(taches, AUDIOS_PRIVES_REFUS)["when"] == [SI_AUDIOS, "audios_pc.rc != 0"]
    # Le manifeste est TOUJOURS celui du dépôt (data/json/), pour le robot comme pour la sono.
    assert _tache(taches, AUDIOS_PRIVES_1)["command"]["argv"][-2:] == [
        "{{ depot_dir }}/data", "{{ medias_prives_dir }}/audios"]
    assert _tache(taches, AUDIOS_PRIVES_COMPARE)["command"]["argv"][-1] == "{{ depot_dir }}/data"
    # Plus aucune tâche audio ne dépend de donnees_dir (sauf la copie du manifeste, qui l'EXCLUT).
    for nom in ordre:
        assert "donnees_dir }}" not in yaml.safe_dump(_tache(taches, nom)), nom


def test_une_machine_sans_donnees_recoit_le_manifeste_la_ou_l_appareil_le_lit():
    copie = _tache(_taches(), AUDIOS_PRIVES_MANIFESTE)
    assert copie["when"] == [SI_AUDIOS, "donnees_dir is not defined"]
    assert copie["copy"] == {"src": "{{ depot_dir }}/data/json/audios-prives.json",
                             "dest": "{{ ros2_ws }}/src/{{ project_ros_dir }}/medias/audios-prives.json",
                             "mode": "0644"}
    # Chemin du conteneur de la sono (sono.yaml) = la destination, vue de /home.
    reglages = yaml.safe_load((MACHINES / "sono" / "sono.yaml").read_text(encoding="utf-8"))
    assert reglages["audio"]["manifeste"] == "/home/ros2_ws/src/sono/medias/audios-prives.json"
    # medias/ créé avant le premier rsync (rsync ne crée que le dernier niveau).
    medias = _tache(_taches(), AUDIOS_PRIVES_MEDIAS)
    assert medias["file"] == {"path": "{{ ansible_env.HOME }}/{{ ros2_ws }}/src/{{ project_ros_dir }}/medias",
                              "state": "directory"}
    assert (MONO / "data" / "json" / "audios-prives.json").is_file()


def test_le_sha_deploye_suit_la_variable():
    taches = _taches()
    sha = _tache(taches, SHA_DEPLOYE)
    assert sha["when"] == "sha_deploye | default(false) | bool"
    assert sha["copy"]["dest"] == "{{ ros2_ws }}/src/{{ project_ros_dir }}/conf/DEPLOY_SHA"
    assert "project_ros_dir == 'robot'" not in SYNCHRONISE.read_text(encoding="utf-8")
    # Il est écrit APRÈS la copie de conf/ (qui n'efface rien : pas de --delete).
    noms = [t.get("name") for t in taches]
    conf = next(i for i, n in enumerate(noms) if str(n).startswith("Synchronize machine conf"))
    assert conf < noms.index(SHA_DEPLOYE)
    # Lu par le nœud de l'appareil là où le compose ARM de la sono monte conf/.
    # (Texte lu, pas d'import : theatre_gabarit n'est pas sur le chemin de cette suite.)
    noeud = (PACKAGES / "theatre_gabarit" / "theatre_gabarit" / "noeud.py").read_text(encoding="utf-8")
    assert 'return f"/home/ros2_ws/src/{projet}/conf/DEPLOY_SHA"' in noeud
    assert "../../../conf:/home/ros2_ws/src/sono/conf" in _service(
        MACHINES / "sono/docker/arm/docker-compose-arm.yml")["volumes"]


def _volet_d(machine):
    """Joue les deux lignes VRAIES du volet (d) d'ecart-pi.sh sur machines/<machine>/machine.yml :
    (porte des audios privés ?, projet lu)."""
    import subprocess
    lignes = (DEPLOY / "ecart-pi.sh").read_text(encoding="utf-8").splitlines()
    test_d = next(l for l in lignes if l.startswith("elif ! grep -qE '^audios_prives:"))
    projet_d = next(l.strip() for l in lignes if l.strip().startswith("PROJET_D=$("))
    script = ("cd \"$1\" && MACHINE=$2\nif false; then :\n" + test_d +
              "\n  echo non\nelse\n  " + projet_d + "\n  echo \"oui $PROJET_D\"\nfi\n")
    sortie = subprocess.run(["bash", "-c", script, "volet_d", str(DEPLOY), machine],
                            check=True, capture_output=True, text=True).stdout.split()
    return (sortie[0] == "oui", sortie[1] if len(sortie) > 1 else None)


def test_le_volet_d_d_ecart_pi_suit_audios_prives_et_le_projet_de_la_machine():
    assert _volet_d("robot") == (True, "robot")
    assert _volet_d("sono") == (True, "sono")
    assert _volet_d("vision") == (False, None)
    assert _volet_d("telecommande") == (False, None)
    texte = (DEPLOY / "ecart-pi.sh").read_text(encoding="utf-8")
    assert "^donnees_dir:" not in texte and "src/*/medias/audios" not in texte
    assert 'ros2_ws/src/$PROJET_D/medias/audios' in texte


def test_le_role_conteneur_construit_l_image_absente_avant_de_lire_son_id():
    """L3c : image absente → build avant la lecture de son id. L4d-1c c-2 (T45, spec L4 décision 67) : le
    même build sert aussi une recette changée, l'empreinte se lit entre les deux (test_recette_image.py)."""
    taches = yaml.safe_load(CONTENEUR.read_text(encoding="utf-8"))
    noms = [t["name"] for t in taches]
    cherche = taches[noms.index("Look for the compose image on the Pi")]
    construit = taches[noms.index("Build the compose image (missing, or its recipe changed)")]
    assert noms.index(cherche["name"]) < noms.index(construit["name"]) \
        < noms.index("Read the image id the compose will run") < noms.index("Recreate the project container")
    assert cherche["ansible.builtin.shell"] == (
        'docker image inspect "$(docker compose -f "{{ conteneur_compose }}" config --images | head -1)" > /dev/null')
    assert (cherche["check_mode"], cherche["changed_when"], cherche["failed_when"]) == (False, False, False)
    assert construit["ansible.builtin.command"]["cmd"] == 'docker compose -f "{{ conteneur_compose }}" build'
    # Jamais en --check : ecart-pi.sh ne construit rien sur le Pi.
    assert construit["when"][0].startswith("image_presente.rc != 0 or ")
    assert construit["when"][1] == "not ansible_check_mode"


def test_chemins_retires_l5_efface_du_pi_les_scripts_de_pwm_roues_direct():
    """L5-1b (T30) : les deux scripts d'atelier qui posaient du PWM sur les canaux roues 0-3 sont
    supprimés du dépôt ET effacés du Pi (le rsync n'efface rien). Écrits en dur."""
    retires = yaml.safe_load(VARS.read_text(encoding="utf-8"))["chemins_retires_l5"]
    assert retires == ["src/didier_core/test/sandbox/elec/test_16pwm_motor.py",
                       "src/didier_core/test/sandbox/elec/16channel_relay.py",
                       # L5-5d (D15) : code mort supprimé du dépôt, effacé des Pi.
                       "src/didier_core/test/sandbox",
                       "src/didier_core/test/without-ros",
                       "src/didier_core/didier_core/db",
                       "src/dadou_utils_ros/dadou_utils_ros/lcd",
                       "src/dadou_utils_ros/dadou_utils_ros/fonts",
                       "src/dadou_utils_ros/dadou_utils_ros/com",
                       "src/dadou_utils_ros/dadou_utils_ros/static_value.py",
                       "src/dadou_utils_ros/dadou_utils_ros/utils/thread_with_exception.py",
                       "src/dadou_utils_ros/dadou_utils_ros/utils/thread_with_trace.py",
                       "src/dadou_utils_ros/dadou_utils_ros/utils/shutdown_restart.py",
                       "src/dadou_utils_ros/test/test_input_messages.py",
                       # L5-5e (D13/D15) : le shim utils_static, plus importé, effacé des Pi.
                       "src/dadou_utils_ros/dadou_utils_ros/utils_static.py"]
    taches = yaml.safe_load((DEPLOY / "roles/synchronise/tasks/main.yml").read_text(encoding="utf-8"))
    effacement = [t for t in taches if t.get("file", {}).get("state") == "absent"
                  and "chemins_retires_l5" in str(t.get("loop", ""))]
    assert len(effacement) == 1 and "robot_ancien" in str(effacement[0].get("when", ""))
    detection = [t for t in taches if t.get("register") == "robot_ancien"]
    assert len(detection) == 1 and "chemins_retires_l5" in detection[0]["shell"]
    for chemin in retires:
        assert not (MONO / "packages" / chemin.removeprefix("src/")).exists(), chemin


def test_cloud_init_eteint_sur_une_machine_qui_porte_un_nom_d_hote():
    """L4d-1c c-0 (02/12) : un fichier de cloud.cfg.d ne suffit pas, les user-data de l'imageur
    réécrivaient /etc/hosts à chaque démarrage. cloud-init est éteint par /etc/cloud/cloud-init.disabled."""
    taches = yaml.safe_load((DEPLOY / "roles/config-hote/tasks/main.yml").read_text(encoding="utf-8"))
    eteint = [t for t in taches if t.get("ansible.builtin.copy", {}).get("dest") == "/etc/cloud/cloud-init.disabled"]
    assert len(eteint) == 1 and "nom_hote" in eteint[0]["when"]
    assert not [t for t in taches if t.get("ansible.builtin.copy", {}).get("dest", "").startswith("/etc/cloud/cloud.cfg.d/")]
