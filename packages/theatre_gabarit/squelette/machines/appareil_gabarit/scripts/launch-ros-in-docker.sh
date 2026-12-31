#!/bin/bash
# Entrée du conteneur de appareil_gabarit (geste G8) : colcon build si la sentinelle a changé ou
# si le workspace est vide, puis `launch_cmd` de machine.yml. Les arguments (pilote:=sim en sim,
# par machines/sim/appareil_gabarit/entree.sh) sont passés au launch ; sur le Pi, aucun (pilote
# materiel). Modèle en service : machines/sono/scripts/launch-ros-in-docker.sh.

# ROS_DISTRO est fourni par l'image de base : ne pas coder la distro en dur.
source /opt/ros/${ROS_DISTRO}/setup.sh
cd /home/ros2_ws/

# Sentinelle dans le package (gitignorée), posée par Ansible (`sentinelle_build`).
CHANGE_FILE=/home/ros2_ws/src/appareil_gabarit_core/change
if [ -f "$CHANGE_FILE" ] || [ ! -f /home/ros2_ws/install/setup.bash ]; then
    echo "CHANGE file or empty workspace. Running colcon build..."
    if ! colcon build; then
        # Rien n'est lancé (T306). colcon pose install/setup.bash même raté : la sentinelle gardée,
        # ou posée sur un workspace vierge, fait recompiler au prochain démarrage.
        touch "$CHANGE_FILE"
        echo "ERREUR : colcon build a échoué, rien n'est lancé (sentinelle $CHANGE_FILE gardée)." >&2
        sleep 10    # le conteneur peut se relancer (restart:) : ne pas marteler
        exit 1
    fi
    rm -f "$CHANGE_FILE"
else
    echo "$CHANGE_FILE file not found. Skipping colcon build."
fi

source /home/ros2_ws/install/setup.bash
# `exec` : le launch reçoit lui-même le signal d'arrêt du conteneur (repos des pilotes).
exec ros2 launch appareil_gabarit_core appareil_gabarit.launch.py "$@"
