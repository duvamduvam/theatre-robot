"""Launch de l'appareil : namespace absolu /<ROBOT_NAME>/, arguments pilote (défaut materiel) et
config (theatre_gabarit.lancement)."""
from launch import LaunchDescription
from theatre_gabarit.lancement import config_defaut, groupe_appareil


def generate_launch_description():
    return LaunchDescription(groupe_appareil(
        "telecommande_core", "telecommande_node", "telecommande",
        config_defaut("telecommande", "telecommande")))
