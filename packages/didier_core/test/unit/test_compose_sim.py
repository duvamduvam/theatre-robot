"""Sim multi-conteneurs (spec L2, lot L2b, décisions 1, 2, 7, 8, 10, 11, 14, 17, 18) — la
STRUCTURE de machines/sim/docker-compose.yml et de ce qu'il lance, gravée en littéral.

Ce que la porte prouve en vrai (docker compose up, fumée) ne se teste pas ici ; ce qui est
gravé, c'est ce qui rendrait la sim dangereuse ou fausse sans bruit : un domaine lu dans
l'environnement, un conteneur privilégié ou relancé seul, gz-transport hors de `monde`, un
conteneur robot qui n'est plus celui du Pi, l'échafaudage pid partagé passé dans un compose ARM.
"""
import ast
import os
import pathlib
import re

import yaml

from test.unit.parc_sim import JOURNAUX_PROPRES, MACHINES_SIM, SCRIPTS, SERVICES_SIM

MONO = pathlib.Path(__file__).resolve().parents[4]
MACHINES = MONO / "machines"
SIM = MACHINES / "sim"
PACKAGES = MONO / "packages"
COMPOSE = SIM / "docker-compose.yml"
BANC = SIM / "docker-compose.banc.yml"

# Décision 1 : service -> (conteneur, image locale, Dockerfile relatif au dépôt). Chaque machine est
# construite avec le Dockerfile de son Pi (L3b la sono, spec L3 décision 20 ; L4a-2 la télécommande
# neuve), `monde` avec le sien. Les services : parc_sim.SERVICES_SIM, gravés une fois (D6).
SERVICES = {s: (f"didier-sim-{s}", f"didier-sim/{s}:local",
                "machines/sim/monde/Dockerfile" if s == "monde" else f"machines/{s}/docker/Dockerfile")
            for s in SERVICES_SIM}
# Les packages du conteneur `monde` (décision 18 : Dockerfile-sim moins bringup, drive, web).
# A0-4 (20/11) : + didier_corps_sur, que les épreuves CS relancent depuis monde (aucun launch de
# monde ne le démarre).
PACKAGES_MONDE = ["dadou_utils_ros", "didier_core", "didier_corps_sur", "didier_description", "didier_jeu",
                  "didier_rehearsal", "didier_sim", "theatre_contrats", "theatre_interfaces"]
INTERDITS_MONDE = {"didier_core", "didier_drive", "didier_web"}   # aucun de leurs exécutables dans monde
EPREUVES = sorted(SCRIPTS)          # les scripts du plan de fumée (parc_sim.EPREUVES_PLAN, D6)
# Décision 2 : la dernière commande de l'entrée du robot, mot pour mot.
EXEC_ROBOT = ('exec /bin/bash /home/ros2_ws/src/robot/conf/scripts/launch-ros-in-docker.sh '
              'use_sim_time:=true camera_topic:=camera/image_raw camera_compressed:=false '
              'perception_topic:=camera/image_raw/compressed exterior_topic:=camera_ext/image_raw '
              'web_port:=${WEB_PORT:-8765} web_drive:=${WEB_DRIVE:-false} rehearsal:=${REHEARSAL:-false} '
              'exiger_validation_roues:=false corps_sur_config:=/home/ros2_ws/sim/corps_sur.yaml '
              # Lot A0-6 : pas de pilote du lidar réel en sim (le `scan` vient du pont Gazebo).
              'lidar_materiel:=false')


def _compose(chemin=COMPOSE):
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))


def _services():
    return _compose()["services"]


def _env(service):
    return dict(e.split("=", 1) for e in service.get("environment", []))


def _cibles(service):
    """cible -> source ; la source peut contenir des « : » (défaut ${A:-…}, 16/11)."""
    cibles = {}
    for v in service.get("volumes", []):
        v = v[:-3] if v.endswith((":ro", ":rw")) else v
        source, cible = v.rsplit(":", 1)
        cibles[cible] = source
    return cibles


def _machine(nom):
    return yaml.safe_load((MACHINES / nom / "machine.yml").read_text(encoding="utf-8"))


def test_quatre_services_un_projet():
    compose = _compose()
    assert compose["name"] == "didier-sim"
    assert sorted(compose["services"]) == sorted(SERVICES)
    for nom, (conteneur, image, dockerfile) in SERVICES.items():
        s = compose["services"][nom]
        assert (s["container_name"], s["image"]) == (conteneur, image), nom
        assert (COMPOSE.parent / s["build"]["context"] / s["build"]["dockerfile"]).resolve() == MONO / dockerfile, nom


def test_domaine_43_en_litteral_partout_et_jamais_lu_dans_l_environnement():
    for nom, s in _services().items():
        assert _env(s)["ROS_DOMAIN_ID"] == "43", nom
        assert _env(s)["ROBOT_NAME"] == "${ROBOT_NAME:-didier}", nom
    for f in sorted(SIM.glob("*.yml")):
        assert "${ROS_DOMAIN_ID" not in f.read_text(encoding="utf-8"), f.name
        assert "ROS_DOMAIN_ID=42" not in f.read_text(encoding="utf-8"), f.name


def test_fast_dds_en_udp_seul_dans_les_quatre_services():
    """21/11 : en mémoire partagée, des abonnés rclpy se figeaient 0,33-0,43 s (le corps sûr se
    verrouillait) ; en UDP seul, zéro gel sur le même essai. Gravé : aucun service sans."""
    for nom, s in _services().items():
        assert _env(s)["FASTDDS_BUILTIN_TRANSPORTS"] == "UDPv4", nom


def test_reseau_et_ipc_de_l_hote_partout():
    for nom, s in _services().items():
        assert (s["network_mode"], s["ipc"]) == ("host", "host"), nom


def test_aucun_service_privilegie_relance_ou_avec_dev():
    for nom, s in _services().items():
        assert "privileged" not in s and "restart" not in s and "devices" not in s, nom
        cibles = _cibles(s)
        assert "/dev" not in cibles and "/dev/snd" not in cibles, nom
        dev = sorted(c for c in cibles if c.startswith("/dev"))
        assert dev == (["/dev/dri"] if nom == "monde" else []), nom


def test_surcouche_rtx_ne_donne_que_la_carte_graphique_a_monde():
    """28/12 : la carte NVIDIA et la cadence des vues, rien d'autre, et jamais dans le compose de base."""
    assert _compose(SIM / "docker-compose.rtx.yml") == {"services": {"monde": {
        "devices": ["nvidia.com/gpu=all"],
        "environment": ["NVIDIA_DRIVER_CAPABILITIES=all", "__NV_PRIME_RENDER_OFFLOAD=1",
                        "__GLX_VENDOR_LIBRARY_NAME=nvidia", "DIDIER_VUES_HZ=20"]}}}
    assert "DIDIER_VUES_HZ" not in COMPOSE.read_text(encoding="utf-8")


def test_gz_transport_confine_a_monde():
    for nom, s in _services().items():
        gz = {k: v for k, v in _env(s).items() if k.startswith("GZ_")}
        assert gz == ({"GZ_IP": "127.0.0.1"} if nom == "monde" else {}), nom


def test_espace_de_processus_partage_avec_monde_en_sim_seulement():
    services = _services()
    assert "pid" not in services["monde"]
    for nom in MACHINES_SIM:
        assert services[nom]["pid"] == "service:monde", nom
    # Échafaudage de TEST : absent de tout compose qui part sur un Pi.
    arm = sorted(MACHINES.glob("*/docker/arm/*.yml"))
    assert len(arm) >= 3
    for f in arm:
        for s in _compose(f)["services"].values():
            assert "pid" not in s, f


def test_journaux_partages_par_monde_et_robot_et_colcon_par_service():
    services = _services()
    # 16/11 (décision de David) : journaux HORS du dépôt et de Nextcloud, UNE variable.
    J = "${DIDIER_SIM_JOURNAUX:-${HOME}/tmp/didier/sim}"
    assert _cibles(services["monde"])["/home/ros2_ws/log"] == J + "/log"
    assert _cibles(services["robot"])["/home/ros2_ws/log"] == J + "/log"
    for nom in JOURNAUX_PROPRES:
        assert _cibles(services[nom])["/home/ros2_ws/log"] == J + f"/log-{nom}", nom
    assert not [v for s in services.values() for v in s.get("volumes", []) if "workspace" in v]
    # Même défaut dans les scripts qui créent le dossier avant `up` (sinon Docker le crée root).
    defaut = 'DIDIER_SIM_JOURNAUX:-$HOME/tmp/didier/sim}"'
    src = (SIM / "seance-chantiers.sh").read_text(encoding="utf-8")
    assert defaut in src and "mkdir -p" in src
    for nom, s in services.items():
        assert _env(s)["COLCON_LOG_PATH"] == f"/home/ros2_ws/log/colcon-{nom}", nom
        # build/ et install/ jamais persistés (colcon à chaque up).
        assert not [c for c in _cibles(s) if c in ("/home/ros2_ws/build", "/home/ros2_ws/install")], nom
    assert "machines/sim/workspace/" in (MONO / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_robot_et_vision_construisent_le_dockerfile_du_pi_avec_leur_liste_de_packages():
    services = _services()
    for machine, plus in (("robot", ["conf", "data"]), ("vision", ["conf"])):
        s, paquets = services[machine], sorted(_machine(machine)["packages"])
        contextes = s["build"]["additional_contexts"]
        assert sorted(contextes) == sorted(paquets + plus), machine
        for p in paquets:
            assert (COMPOSE.parent / contextes[p]).resolve() == PACKAGES / p, (machine, p)
        assert (COMPOSE.parent / contextes["conf"]).resolve() == MACHINES / machine
        montes = sorted(c.removeprefix("/home/ros2_ws/src/") for c in _cibles(s)
                        if c.startswith("/home/ros2_ws/src/") and "/" not in c.removeprefix("/home/ros2_ws/src/"))
        assert [m for m in montes if m not in ("robot", "vision")] == paquets, machine
    assert (COMPOSE.parent / services["robot"]["build"]["additional_contexts"]["data"]).resolve() == MONO / "data"


def test_monde_porte_ses_packages_ni_bringup_ni_drive_ni_web():
    s = _services()["monde"]
    assert sorted(set(s["build"]["additional_contexts"]) - {"data"}) == PACKAGES_MONDE
    montes = sorted(c.removeprefix("/home/ros2_ws/src/") for c in _cibles(s)
                    if c.startswith("/home/ros2_ws/src/") and "/" not in c.removeprefix("/home/ros2_ws/src/"))
    assert montes == PACKAGES_MONDE
    copies = sorted(l.split()[1].removeprefix("--from=") for l in
                    (SIM / "monde" / "Dockerfile").read_text(encoding="utf-8").splitlines()
                    if l.startswith("COPY --from=") and not l.startswith("COPY --from=data"))
    assert copies == PACKAGES_MONDE
    entree = (SIM / "monde" / "entree.sh").read_text(encoding="utf-8").replace("\\\n", " ")
    colcon = re.search(r"colcon build --packages-select ([^\n]+)", entree).group(1)
    assert sorted(colcon.split()) == PACKAGES_MONDE


def _executables_lances(launch):
    return {(ast.literal_eval(k.value) if isinstance(k.value, ast.Constant) else ast.unparse(k.value))
            for c in ast.walk(ast.parse(launch.read_text(encoding="utf-8")))
            if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "Node"
            for k in c.keywords if k.arg == "package"}


def test_aucun_launch_de_monde_ne_demarre_un_executable_du_robot():
    for launch in (PACKAGES / "didier_sim/launch/monde.launch.py",
                   PACKAGES / "didier_rehearsal/launch/rehearsal.launch.py"):
        assert not _executables_lances(launch) & INTERDITS_MONDE, launch.name
    entree = (SIM / "monde" / "entree.sh").read_text(encoding="utf-8")
    assert [l for l in entree.splitlines() if "ros2 launch" in l and not l.lstrip().startswith("#")] == [
        "exec ros2 launch didier_sim monde.launch.py world:=${WORLD:-stage} headless:=${HEADLESS:-false}"
        " ${DEPART:+depart:=$DEPART}"]


def test_seul_monde_porte_gazebo():
    """Aucun autre conteneur ne lance de processus gz : ni ros_gz dans leurs Dockerfiles, ni gz
    dans ce que lance le robot (robot_app, drive, complement_sim)."""
    for rel in ("machines/robot/docker/Dockerfile", "machines/vision/docker/Dockerfile",
                "machines/telecommande/docker/Dockerfile"):
        assert "ros-gz" not in (MONO / rel).read_text(encoding="utf-8"), rel
    for launch in ("didier_bringup/launch/robot_app.launch.py", "didier_bringup/launch/complement_sim.launch.py",
                   "didier_drive/launch/drive.launch.py"):
        assert not {p for p in _executables_lances(PACKAGES / launch) if p.startswith("ros_gz")}, launch
    assert "ros-jazzy-ros-gz" in (SIM / "monde" / "Dockerfile").read_text(encoding="utf-8")


def test_les_epreuves_sont_montees_dans_monde_en_lecture_seule():
    cibles = _cibles(_services()["monde"])
    assert sorted(p.name for p in SIM.glob("validate-*.sh")) == EPREUVES
    for script in EPREUVES:
        assert cibles[f"/home/ros2_ws/{script}"] == f"./{script}", script
        assert f"./{script}:/home/ros2_ws/{script}:ro" in _services()["monde"]["volumes"]
    assert "..:/home/ros2_ws/machines:ro" in _services()["monde"]["volumes"]
    # Mêmes données que le robot, aux chemins que lisent les nœuds de sim et les épreuves.
    assert cibles["/home/ros2_ws/json"] == cibles["/home/ros2_ws/src/robot/json"] == "../../data/json"
    assert cibles["/home/ros2_ws/src/robot/medias"] == "../../data/medias"


def test_l_entree_du_robot_refuse_hors_43_et_lance_le_vrai_bringup_avec_les_arguments_de_la_sim():
    robot = _services()["robot"]
    assert robot["entrypoint"] == ["/bin/bash", "/home/ros2_ws/sim/entree-robot.sh"]
    assert "./robot/entree.sh:/home/ros2_ws/sim/entree-robot.sh:ro" in robot["volumes"]
    lignes = [l.strip() for l in (SIM / "robot" / "entree.sh").read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    assert lignes[0] == 'if [ "${ROS_DOMAIN_ID:-}" != 43 ]; then'
    assert " ".join(l.rstrip("\\").strip() for l in lignes[lignes.index(
        "exec /bin/bash /home/ros2_ws/src/robot/conf/scripts/launch-ros-in-docker.sh \\"):]) == EXEC_ROBOT
    assert ("exec ros2 launch didier_bringup complement_sim.launch.py face:=${FACE:-false} "
            "face_port:=${FACE_PORT:-8766}") in lignes


def test_l_entree_de_la_sono_refuse_hors_43_et_pose_le_pilote_sim():
    """L3b (spec L3 décision 20) : pilote:=sim posé par l'entrée de la SIM, jamais lu côté
    appareil ; aucun audio monté (on voit la sono, on ne l'entend pas), aucun /dev."""
    sono = _services()["sono"]
    assert sono["entrypoint"] == ["/bin/bash", "/home/ros2_ws/sim/entree-sono.sh"]
    assert sono["stop_signal"] == "SIGINT"        # ros2 launch en PID 1 ignore SIGTERM (28/11)
    assert "./sono/entree.sh:/home/ros2_ws/sim/entree-sono.sh:ro" in sono["volumes"]
    assert ("../../data/json/audios-prives.json:/home/ros2_ws/src/sono/medias/audios-prives.json:ro"
            in sono["volumes"])
    assert not [v for v in sono["volumes"] if "audios:" in v or "medias-prives" in v]
    lignes = [l.strip() for l in (SIM / "sono" / "entree.sh").read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    assert lignes[0] == 'if [ "${ROS_DOMAIN_ID:-}" != 43 ]; then'
    assert lignes[-1] == "exec /bin/bash /home/ros2_ws/src/sono/conf/scripts/launch-ros-in-docker.sh pilote:=sim"


def test_la_telecommande_de_la_sim_est_l_appareil_neuf_sans_ancien_ni_dev():
    """L4a-2 (spec L4 décision 23) : pilote:=sim posé par l'entrée de la SIM ; l'écran est un PNG dans le
    dossier des journaux (aucun /dev, aucun bureau) ; plus rien de `legacy/` ; mêmes contextes nommés et
    mêmes montages que les quatre packages de l'appareil."""
    tc = _services()["telecommande"]
    assert tc["entrypoint"] == ["/bin/bash", "/home/ros2_ws/sim/entree-telecommande.sh"]
    assert tc["stop_signal"] == "SIGINT"
    assert "./telecommande/entree.sh:/home/ros2_ws/sim/entree-telecommande.sh:ro" in tc["volumes"]
    assert "../telecommande:/home/ros2_ws/src/telecommande/conf:ro" in tc["volumes"]
    paquets = ["telecommande_core", "theatre_contrats", "theatre_gabarit", "theatre_interfaces"]
    assert sorted(tc["build"]["additional_contexts"]) == sorted(paquets + ["conf"])
    for p in paquets:
        assert (COMPOSE.parent / tc["build"]["additional_contexts"][p]).resolve() == PACKAGES / p, p
        assert f"../../packages/{p}:/home/ros2_ws/src/{p}" in tc["volumes"], p
    assert not [v for v in tc["volumes"] if "legacy" in v] and "TELECOMMANDE_SANS_IHM" not in str(tc)
    lignes = [l.strip() for l in (SIM / "telecommande" / "entree.sh").read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    assert lignes[0] == 'if [ "${ROS_DOMAIN_ID:-}" != 43 ]; then'
    assert lignes[-1] == ("exec /bin/bash /home/ros2_ws/src/telecommande/conf/scripts/launch-ros-in-docker.sh "
                          "pilote:=sim")
    assert _cibles(tc)["/home/ros2_ws/log"].endswith("/log-telecommande")      # le PNG sort du conteneur


def test_l_entree_du_monde_refuse_hors_43_avant_tout():
    lignes = [l for l in (SIM / "monde" / "entree.sh").read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    assert lignes[:2] == ["set -e", 'if [ "${ROS_DOMAIN_ID:-}" != 43 ]; then']


def test_monde_launch_refuse_hors_43_avant_toute_action():
    # D12 (L5-2b) : le domaine se lit par le contrat (theatre_contrats.domaine, testé chez lui).
    module = ast.parse((PACKAGES / "didier_sim/launch/monde.launch.py").read_text(encoding="utf-8"))
    fonction = next(n for n in module.body
                    if isinstance(n, ast.FunctionDef) and n.name == "generate_launch_description")
    assert [ast.unparse(n).splitlines()[0] for n in fonction.body[:2]] == [
        "domaine = os.environ.get('ROS_DOMAIN_ID')", "if not est_sim(domaine):"]
    assert isinstance(fonction.body[1].body[0], ast.Raise)
    assert any(isinstance(n, ast.ImportFrom) and n.module == "theatre_contrats.domaine"
               and [a.name for a in n.names] == ["est_sim"] for n in module.body)


def test_la_vision_de_la_sim_n_a_ni_secret_ni_conversation():
    vision = _services()["vision"]
    env = _env(vision)
    assert (env["CHAT"], env["VISION_SIM_CAMERA_TOPIC"]) == ("false", "camera/image_raw")
    # Lot T101 : le partenaire de scène au tableau, en sim SEULEMENT (le Pi n'a pas la variable :
    # paramètre vide, jamais de partenaire) ; la base ne donne pas de partenaire à la bouche.
    assert env["VISION_SIM_PARTENAIRE"] == "${CHAT_PARTENAIRE:-David}" and "CHAT_PARTENAIRE" not in env
    pi = (MACHINES / "vision" / "docker" / "arm" / "docker-compose-arm.yml").read_text(encoding="utf-8")
    assert "PARTENAIRE" not in pi
    assert not [v for v in vision["volumes"] if "secret" in v or ".config/didier" in v]
    # Seul le script de démarrage du Pi est monté de la conf (pas un éventuel secret local).
    assert _cibles(vision)["/home/ros2_ws/src/vision/conf/scripts"] == "../vision/scripts"
    assert "/home/ros2_ws/src/vision/conf" not in _cibles(vision)
    for nom, s in _services().items():
        assert not [v for v in s.get("volumes", []) if ".config/didier" in v], nom


def test_la_surcouche_banc_ne_touche_que_la_vision_et_le_son_du_robot():
    banc = _compose(BANC)["services"]
    assert sorted(banc) == ["robot", "vision"]
    # Lot B1 : le robot ne reçoit que le son (ni /dev, ni privilège, ni secret), en lecture seule.
    assert banc["robot"] == {
        "environment": ["PULSE_SERVER=unix:/run/pulse/native"],
        "volumes": ["./robot/mpg123:/usr/local/bin/mpg123:ro",
                    "./banc-vision/asound-pc.conf:/etc/asound.conf:ro",
                    "/run/user/1000/pulse:/run/pulse:ro"]}
    v = banc["vision"]
    assert v["privileged"] is True
    assert "${HOME}/.config/didier/vision-conf-secret:/home/ros2_ws/src/vision/conf/secret:ro" in v["volumes"]
    assert "./banc-vision/asound-pc.conf:/etc/asound.conf:ro" in v["volumes"]
    assert "/dev:/dev" in v["volumes"]
    assert "ROS_DOMAIN_ID" not in "\n".join(v["environment"])   # le domaine reste celui de la base
    assert _env(v)["CHAT"] == "${CHAT:-false}"


TETE = SIM / "docker-compose.tete.yml"


def test_la_surcouche_tete_ne_touche_que_la_vision_et_monte_les_deux_secrets_en_lecture_seule():
    """16/11 : la tête ne tourne en sim que pour l'épreuve CONV — chat sans réflexion, mouvement à
    la voix, et les DEUX secrets de la tête, source unique ~/.config/didier/, lecture seule."""
    tete = _compose(TETE)["services"]
    assert sorted(tete) == ["vision"]
    v = tete["vision"]
    assert _env(v) == {"CHAT": "true", "CHAT_MOUVEMENT": "true", "CHAT_SUIVI": "true", "CHAT_REFLEXION": "false",
                       "CHAT_LLM_FOURNISSEUR": "${CHAT_LLM_FOURNISSEUR:-auto}"}
    assert v["volumes"] == [
        "${HOME}/.config/didier/vision-conf-secret:/home/ros2_ws/src/vision/conf/secret:ro",
        "${HOME}/.config/didier/secrets.env:/run/secrets/didier.env:ro",
        "./tete/arecord:/usr/local/bin/arecord:ro"]
    # Le banc monte la même clé au même endroit.
    assert "${HOME}/.config/didier/secrets.env:/run/secrets/didier.env:ro" in _compose(BANC)["services"]["vision"]["volumes"]


def test_suis_moi_a_la_voix_n_est_pose_que_dans_la_sim():
    """T230 (spec-suiveur-sim.md §3 ter, règle 3) : CHAT_SUIVI met des roues en mouvement. Posé par les
    deux surcouches qui portent CHAT_MOUVEMENT, nulle part dans la conf d'un appareil ni le déploiement."""
    assert _env(_compose(BANC)["services"]["vision"])["CHAT_SUIVI"] == "${CHAT_SUIVI:-true}"
    assert _env(_compose(TETE)["services"]["vision"])["CHAT_SUIVI"] == "true"
    autres = [d for d in MACHINES.iterdir() if d.is_dir() and d != SIM] + [MONO / "deploy"]
    assert {"robot", "vision", "deploy"} <= {d.name for d in autres}
    fichiers = [f for d in autres for f in d.rglob("*") if f.is_file()]
    assert [str(f) for f in fichiers if b"CHAT_SUIVI" in f.read_bytes()] == []


def test_t121_le_micro_muet_de_la_tete_rend_du_silence_au_rythme_reel():
    """T121 (16/12) : le faux arecord de la tête débite du silence à 16 kHz S16 mono, soit
    32 000 octets par seconde, pas plus (un ALSA `null` débitait 9 Go en 3 s)."""
    import subprocess
    import time
    arecord = SIM / "tete" / "arecord"
    assert os.access(arecord, os.X_OK)
    p = subprocess.Popen([str(arecord), "-q", "-D", "casque_mic", "-f", "S16_LE", "-r", "16000",
                          "-c", "1", "-t", "raw"], stdout=subprocess.PIPE)
    lu, fin = b"", time.monotonic() + 1.0
    while time.monotonic() < fin:
        lu += os.read(p.stdout.fileno(), 65536)
    p.terminate()
    assert p.wait(timeout=2) == 0                    # SIGTERM de mic.stop : sortie propre
    assert 28_000 <= len(lu) <= 36_000, len(lu)      # 1 s à 32 000 octets/s, à ±12 %
    assert lu.count(0) == len(lu)                    # que du silence
