"""Le MONDE de la sim multi-conteneurs (spec L2, décision 18) — remplace sim.launch.py.

Conteneur `monde` (machines/sim/docker-compose.yml) : tout ce qui n'est pas une machine de Didier.
Lance : serveur gz (+ GUI si headless:=false), spawn du robot depuis robot_description,
robot_state_publisher, le pont ros_gz et le MATÉRIEL SIMULÉ (servos_sim_node, leds_sim_node),
abonné aux mêmes topics de commande que les nœuds matériels du vrai robot.

    ros2 launch didier_sim monde.launch.py                       # avec GUI
    ros2 launch didier_sim monde.launch.py headless:=true world:=chantiers

Le robot lui-même (robot_app.launch.py, animations_node, catalogue, data_edit, web_bridge, chaîne
roues) tourne dans le conteneur `robot`, avec le Dockerfile du Pi : AUCUN exécutable de
didier_core, didier_drive ou didier_web n'est lancé ici (gravé par test_compose_sim.py).

Première action : REFUS si ROS_DOMAIN_ID ≠ 43. Tout tourne en use_sim_time (horloge /clock
bridgée depuis gz). Namespace (lot L1b) : tout vit sous /<ROBOT_NAME>/ ; la CLI ne suit PAS
(préfixer /didier/… dans `ros2 topic pub`).
"""
import math
import os

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, AppendEnvironmentVariable, GroupAction, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (Command, EnvironmentVariable, LaunchConfiguration, PathJoinSubstitution,
                                  PythonExpression)
from launch_ros.actions import Node, PushRosNamespace
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare
from theatre_contrats.domaine import est_sim

# base_link est à 0,23 m du sol (sol_z du xacro), plus 1 cm de marge pour poser le robot sans le coincer.
SPAWN_Z = "0.24"

# Pose du lidar simulé (spec A0 §8.1, §8.3) : « x y z lacet » dans base_link, lue dans la
# variable DIDIER_LIDAR_POSE (posée par le compose de la sim, vide = défauts du xacro : face
# avant, plan à 0,25 m du sol). Sert à comparer les emplacements candidats
# (didier_corps_sur/tools/couverture_poses.py) sans toucher au fichier.
POSE_LIDAR_DEFAUT = ("0.19", "0.0", "0.02", "0.0")

# Mondes qui ont le modèle `partenaire` (lot T101) : partenaire_sim_node n'est lancé que là (`rue` ne
# l'a pas). Gravé contre les fichiers worlds/*.sdf par didier_core/test/unit/test_partenaire_logic.py.
MONDES_AVEC_PARTENAIRE = ("chantiers", "stage", "nantes")
# Sa place au départ, dans le repère du robot (m : devant, à gauche). À `nantes`, le monde des séances, il est
# DEVANT : parti dans son dos, « Suis-moi » verrouillait Didier sur des passants au fond (vu en sim, 29/12).
PLACE_PARTENAIRE = {"nantes": (3.0, 0.0)}
PLACE_PARTENAIRE_DEFAUT = (-3.0, -3.0)


def _pose_depart(monde, depart):
    """Pose de départ (x, y, lacet) lue dans worlds/<monde>.departs.yaml ; (0, 0, 0) sans fichier.

    Un nom inconnu est REFUSÉ avec la liste : partir ailleurs que demandé tromperait la séance."""
    fichier = os.path.join(get_package_share_directory("didier_sim"), "worlds", monde + ".departs.yaml")
    if not os.path.exists(fichier):
        if depart:
            raise RuntimeError("depart:=%s : le monde %s n'a pas de points de départ" % (depart, monde))
        return 0.0, 0.0, 0.0
    with open(fichier, encoding="utf8") as f:
        departs = yaml.safe_load(f)
    nom = depart or next(iter(departs))
    if nom not in departs:
        raise RuntimeError("depart:=%s inconnu ; choix : %s" % (nom, ", ".join(departs)))
    return tuple(float(departs[nom][k]) for k in ("x", "y", "lacet"))


def _spawn(context):
    monde = LaunchConfiguration("world").perform(context)
    x, y, lacet = _pose_depart(monde, LaunchConfiguration("depart").perform(context))
    noeuds = [Node(
        package="ros_gz_sim",
        executable="create",
        arguments=["-topic", "robot_description", "-name", "dadou_robot",
                   "-x", str(x), "-y", str(y), "-z", SPAWN_Z, "-Y", str(lacet)],
        output="screen",
    )]
    if monde in MONDES_AVEC_PARTENAIRE:
        # Partenaire de scène simulé (lot T101) : déplace le modèle `partenaire` à la direction tenue aux
        # flèches de la page scène (sim/partenaire_cmd), publie sa position sur scene/partenaire. Refus hors
        # domaine 43 dans le nœud. Il part à la même place PAR RAPPORT au robot (PLACE_PARTENAIRE).
        c, s = math.cos(lacet), math.sin(lacet)
        devant, gauche = PLACE_PARTENAIRE.get(monde, PLACE_PARTENAIRE_DEFAUT)
        noeuds.append(Node(
            package="didier_sim",
            executable="partenaire_sim_node",
            parameters=[{"use_sim_time": True, "depart_x": x + devant * c - gauche * s,
                         "depart_y": y + devant * s + gauche * c}],
            output="screen",
        ))
    return noeuds


def _pose_lidar():
    brut = os.environ.get("DIDIER_LIDAR_POSE", "").split()
    if not brut:
        return POSE_LIDAR_DEFAUT
    if len(brut) != 4:
        raise RuntimeError("DIDIER_LIDAR_POSE=%r : attendu « x y z lacet » (4 nombres)" % " ".join(brut))
    for v in brut:
        float(v)            # refuse tout ce qui n'est pas un nombre AVANT de lancer gz
    return tuple(brut)


def generate_launch_description():
    # Garde 43 AVANT toute action (même règle que machines/sim/monde/entree.sh).
    # Domaine lu par le contrat (theatre_contrats.domaine, D12).
    domaine = os.environ.get("ROS_DOMAIN_ID")
    if not est_sim(domaine):
        raise RuntimeError("monde.launch.py : ROS_DOMAIN_ID=%r, refusé (simulation = 43 seulement)" % domaine)

    headless = LaunchConfiguration("headless")
    lidar_x, lidar_y, lidar_z, lidar_lacet = _pose_lidar()

    # ⚠️ `robot_description` (variable, paramètre de robot_state_publisher, topic du
    # spawn) = nom STANDARD ROS de l'URDF, PAS le package (didier_description depuis
    # L1e-2) : ne jamais le renommer — le robot disparaîtrait de la sim sans erreur claire.
    robot_description = ParameterValue(
        Command([
            "xacro ",
            PathJoinSubstitution([
                FindPackageShare("didier_description"), "urdf", "dadou_robot_gz.urdf.xacro",
            ]),
            " lidar_x:=", lidar_x, " lidar_y:=", lidar_y, " lidar_z:=", lidar_z, " lidar_lacet:=", lidar_lacet,
            " camera_far:=", PythonExpression(["'1500.0' if '", LaunchConfiguration("world"), "' == 'nantes' else '100.0'"]),
            # Cadence des vues extérieures : posée par docker-compose.rtx.yml, 5 sans carte dédiée.
            " vues_hz:=", str(int(os.environ.get("DIDIER_VUES_HZ") or 5)),
            # Didier dessiné d'après ses photos, dans `nantes` seul : les mondes des épreuves gardent leurs formes simples.
            " maillages:=", PythonExpression(["'true' if '", LaunchConfiguration("world"), "' == 'nantes' else 'false'"]),
        ]),
        value_type=str,
    )

    # Dossier des mondes ; le nom de fichier est assemblé ci-dessous. On concatène
    # dans la LISTE gz_args (le launch concatène les substitutions d'une liste)
    # plutôt que d'imbriquer une sous-liste dans PathJoinSubstitution, dont le
    # support des éléments composites n'est pas garanti en Jazzy.
    worlds_dir = PathJoinSubstitution([FindPackageShare("didier_sim"), "worlds"])

    # -r : la simulation démarre en lecture (pas en pause) ; -s : serveur seul.
    # Seul le FICHIER change avec `world` : le nom interne du monde reste `stage`
    # dans stage.sdf ET rue.sdf (contrat : bridge et leds_sim_node ciblent
    # /world/stage/material_color).
    gz_args = [
        worlds_dir, "/", LaunchConfiguration("world"), ".sdf", " -r",
        PythonExpression(["' -s' if '", headless, "' == 'true' else ''"]),
    ]

    return LaunchDescription([
        DeclareLaunchArgument("world", default_value="stage",
                              description="Monde gz : nom du fichier SANS extension dans worlds/"
                                           " (stage = scène de théâtre, rue = rue de la répétition, chantiers = Nefs → Titan grise"
                                           " simulée). Le nom interne du monde reste `stage`."),
        DeclareLaunchArgument("depart", default_value="",
                              description="Point de départ nommé dans worlds/<world>.departs.yaml (vide = le premier)"),
        DeclareLaunchArgument("headless", default_value="false",
                              description="true = serveur gz seul, sans GUI"),
        DeclareLaunchArgument("robot_name",
                              default_value=EnvironmentVariable("ROBOT_NAME", default_value="didier"),
                              description="Nom du robot = namespace ABSOLU de tous les nœuds"
                                          " (défaut : variable ROBOT_NAME, sinon didier)"),

        # Lot L1b : UN groupe, UN PushRosNamespace absolu (/didier/... par défaut),
        # jamais de namespace= par nœud. Le bridge (gz_bridge.yaml : noms ROS
        # relatifs sauf /tf ; /clock vient de relais_horloge), robot_state_publisher (robot_description,
        # joint_states) et le spawn (-topic robot_description) sont DANS le groupe :
        # ils se suivent. Les noms côté gz ne changent pas (le monde ignore ROS).
        GroupAction([
            PushRosNamespace(["/", LaunchConfiguration("robot_name")]),

            # model://nantes/… : les maillages du monde à l'échelle 1 (sans effet sur les autres mondes).
            AppendEnvironmentVariable("GZ_SIM_RESOURCE_PATH", PathJoinSubstitution([FindPackageShare("didier_sim"), "models"])),

            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    PathJoinSubstitution([FindPackageShare("ros_gz_sim"), "launch", "gz_sim.launch.py"])
                ),
                launch_arguments={"gz_args": gz_args}.items(),
            ),

            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                parameters=[{"robot_description": robot_description, "use_sim_time": True}],
            ),

            OpaqueFunction(function=_spawn),

            Node(
                package="ros_gz_bridge",
                executable="parameter_bridge",
                parameters=[{
                    "config_file": PathJoinSubstitution([
                        FindPackageShare("didier_sim"), "config", "gz_bridge.yaml",
                    ]),
                    "use_sim_time": True,
                }],
                output="screen",
            ),

            # Horloge simulée vers ROS (21/11) : /clock DÉCIMÉ à 200 Hz d'horloge simulée (pas de
            # 5 ms ; la physique reste à 1 ms). À pleine fréquence (≈ 954 Hz par le pont), chaque
            # nœud Python en use_sim_time y laissait 38 à 62 % d'un cœur, et le corps sûr, figé
            # sous la charge, se verrouillait (fumée 2026-11-21-1929). Ce nœud EST l'horloge :
            # use_sim_time FAUX. Fréquence gravée par test_relais_horloge.py.
            Node(
                package="didier_sim",
                executable="relais_horloge",
                name="relais_horloge",
                parameters=[{"use_sim_time": False, "frequence_hz": 200.0}],
                output="screen",
            ),

            # Lidar simulé (spec A0 §8.1) : SON PROPRE pont, PAS dans gz_bridge.yaml. Les épreuves
            # du corps sûr figent ou tuent le lidar seul (SIGSTOP de ce processus) sans figer
            # /clock, sur lequel vivent le deadman et le chien de garde. Nom de nœud fixe
            # (`pont_lidar`) : c'est par lui que les épreuves trouvent le processus.
            Node(
                package="ros_gz_bridge",
                executable="parameter_bridge",
                name="pont_lidar",
                parameters=[{
                    "config_file": PathJoinSubstitution([
                        FindPackageShare("didier_sim"), "config", "pont_lidar.yaml",
                    ]),
                    "use_sim_time": True,
                }],
                output="screen",
            ),

            # Passant simulé (spec A0 §8.4) : déplace le cylindre `passant` du monde stage le long
            # d'un segment demandé sur sim/passant. Refus hors domaine 43 dans le nœud.
            Node(
                package="didier_sim",
                executable="passant_sim_node",
                parameters=[{"use_sim_time": True}],
                output="screen",
            ),

            # Matériel simulé — LED (matériaux émissifs gz, cf. didier_sim_lib/leds_logic.py) :
            # écoute robot_lights/face côté ROS, publie material_color (relatif, bridgé vers
            # /world/stage/material_color, système gz UserCommands du monde `stage`).
            Node(
                package="didier_sim",
                executable="leds_sim_node",
                # LED éteinte = diffuseur blanc sur le Didier dessiné, noir sur le Didier en formes simples.
                parameters=[{"use_sim_time": True, "gris_eteint": ParameterValue(
                    PythonExpression(["0.8 if '", LaunchConfiguration("world"), "' == 'nantes' else 0.0"]), value_type=float)}],
                output="screen",
            ),

            # Matériel simulé — servos (neck/left_arm/right_arm/left_eye/right_eye, cf.
            # didier_sim_lib/servos_logic.py) : écoute les 5 topics StringTime que les
            # servo_node du robot (inertes hors Pi) écoutent aussi, publie <servo>/position
            # (relatif, radians) sur les JointPositionController gz.
            Node(
                package="didier_sim",
                executable="servos_sim_node",
                parameters=[{"use_sim_time": True}],
                output="screen",
            ),
        ]),
    ])
