#!/bin/bash
# Entrée du service `appareil_gabarit` de la sim (geste G9, spec L3 décision 20) — fichier de la
# SIM, monté en lecture seule par machines/sim/docker-compose.yml ; l'image est celle du Pi
# (machines/appareil_gabarit/docker/Dockerfile) et son script de démarrage est le même que sur le Pi.
#  1. REFUS hors domaine 43 (le nœud refuse aussi `pilote:=sim` ailleurs, code 2) ;
#  2. le script du Pi, avec `pilote:=sim` posé ICI, jamais par une variable lue côté appareil :
#     sur le Pi, l'ENTRYPOINT n'en passe aucun (pilote materiel par défaut).
if [ "${ROS_DOMAIN_ID:-}" != 43 ]; then
    echo "REFUS : ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-absent}, appareil_gabarit simulé ne tourne qu'en 43"
    exit 2
fi
exec /bin/bash /home/ros2_ws/src/appareil_gabarit/conf/scripts/launch-ros-in-docker.sh pilote:=sim
