"""Launch de la sono : namespace absolu /<ROBOT_NAME>/, arguments pilote (défaut materiel ; la sim
passe pilote:=sim) et config (défaut : src/sono/conf/sono.yaml, copié de machines/sono/ par
Ansible) — tout par theatre_gabarit.lancement."""
from launch import LaunchDescription
from theatre_gabarit.lancement import config_defaut, groupe_appareil


def generate_launch_description():
    return LaunchDescription(groupe_appareil(
        "sono_core", "sono_node", "sono",
        config_defaut("sono", "sono")))
