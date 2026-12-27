"""Répétition simulée AVEC le sélecteur de jeu — le seul point d'entrée (SIM-ONLY, lot L5-3).

    ros2 launch didier_jeu jeu.launch.py route:=chantiers scenario:=jeu-a1
    ros2 launch didier_jeu jeu.launch.py route:=chantiers scenario:=chantiers   # séance Chantiers
    (arguments : ceux de didier_rehearsal/launch/rehearsal.launch.py, transmis tels quels)

UN SEUL CHEMIN DE DÉCISION (décision du 02/11 « le sélecteur seul décideur du corps », lot
L5-3 du 05/12) : le régisseur écoute TOUJOURS `jeu/chat_move` ; de la bouche (`rehearsal/chat_move`)
il ne lit en direct que le « stop » de David, pour arrêter même sélecteur mort (T190). Ce launch démarre donc ENSEMBLE la répétition (inclusion de
rehearsal.launch.py) et le sélecteur `jeu_node` (respawn) : jamais de régisseur sans celui qui
relaie les ordres de la bouche (revue A1, bloquant 2). Assemblé ICI et non dans le launch du
régisseur : didier_jeu dépend déjà de didier_rehearsal (contrats importés), l'inverse faisait
un cycle (supprimé en L5-3, tests/architecture/architecture.toml).
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import EnvironmentVariable, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node, PushRosNamespace
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("robot_name",
                              default_value=EnvironmentVariable("ROBOT_NAME", default_value="didier"),
                              description="Nom du robot = namespace ABSOLU de tous les nœuds"
                                          " (défaut : variable ROBOT_NAME, sinon didier)"),
        # Lot L1b : UN groupe, UN PushRosNamespace absolu (idempotent : le launch inclus pousse le même).
        GroupAction([
            PushRosNamespace(["/", LaunchConfiguration("robot_name")]),
            # Les arguments de la ligne de commande (route, scenario, speed…) sont lus par le launch
            # inclus, qui les déclare : une seule définition.
            IncludeLaunchDescription(PythonLaunchDescriptionSource(
                PathJoinSubstitution([FindPackageShare("didier_rehearsal"), "launch", "rehearsal.launch.py"]))),
            # Répertoire illisible -> il démarre quand même en relais stop/go seul (mode dégradé).
            Node(package="didier_jeu", executable="jeu_node", name="jeu_node", output="screen",
                 respawn=True, respawn_delay=2.0),
        ]),
    ])
