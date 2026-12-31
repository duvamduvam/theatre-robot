"""Le robot triangle dans le monde Gazebo DÉJÀ lancé : le poser, le relier à ROS, le conduire.

    ros2 launch triangle_sim triangle.launch.py x:=0 y:=2 lacet:=0

Ne lance ni Gazebo ni /clock : c'est le monde qui les donne.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

ESPACE = "triangle"


def generate_launch_description():
    partage = FindPackageShare("triangle_sim")
    pose = [DeclareLaunchArgument(nom, default_value=defaut) for nom, defaut in
            (("x", "0.0"), ("y", "2.0"), ("z", "0.02"), ("lacet", "0.0"))]
    temps_simule = {"use_sim_time": True}
    conduite = Node(package="triangle_drive", executable="conduite", namespace=ESPACE,
                    parameters=[temps_simule], output="screen")
    return LaunchDescription([
        *pose,
        Node(package="ros_gz_sim", executable="create", output="screen", arguments=[
            "-name", "triangle",
            "-string", Command(["xacro ", PathJoinSubstitution([partage, "modele", "triangle.sdf.xacro"])]),
            "-x", LaunchConfiguration("x"), "-y", LaunchConfiguration("y"), "-z", LaunchConfiguration("z"),
            "-Y", LaunchConfiguration("lacet")]),
        Node(package="ros_gz_bridge", executable="parameter_bridge", name="pont", namespace=ESPACE, output="screen",
             parameters=[temps_simule, {"config_file": PathJoinSubstitution([partage, "config", "pont.yaml"])}]),
        conduite,
        # Gazebo garde la dernière vitesse reçue : sans conduite, on s'en va, et l'entrée du conteneur retire le robot.
        RegisterEventHandler(OnProcessExit(target_action=conduite, on_exit=[EmitEvent(event=Shutdown())])),
    ])
