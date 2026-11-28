# Image de la machine sono (lot L3b, geste G8), la même pour le Pi (ARM) et la sim (x86), construite
# en natif des deux côtés. Base ros:jazzy-ros-base ; le contexte principal est ce dossier docker/
# et RIEN n'en est copié : tout arrive par contextes NOMMÉS — `conf` (machines/sono/ du dépôt,
# src/sono/conf/ du Pi) et un par package de la liste `packages` de machine.yml (même liste, mêmes
# contextes dans les compose, mêmes montages de sources : gravé par test_arborescence.py).
# Pas d'image sur le Hub (spec L3 §8) : le rôle conteneur la construit sur le Pi si elle manque.
# Aucun audio dans l'image : medias/ est monté (Ansible y copie les audios privés).
FROM ros:jazzy-ros-base
WORKDIR /home/ros2_ws/

# Dépendances AVANT toute copie (même règle que le robot, 16/11) : seules les deux LISTES de la
# conf entrent d'abord, l'apt et le pip ne se refont que si elles changent.
COPY --from=conf packages-docker.txt requirements.txt /home/ros2_ws/src/sono/conf/
RUN apt-get update && grep -vE '^\s*(#|$)' /home/ros2_ws/src/sono/conf/packages-docker.txt \
    | xargs apt-get install -y --no-install-recommends && rm -rf /var/lib/apt/lists/*
RUN ln -fs /usr/share/zoneinfo/Europe/Paris /etc/localtime && \
    dpkg-reconfigure -f noninteractive tzdata
# Ubuntu 24.04 (Jazzy) : pip refuse d'écrire dans l'environnement système sans ce flag.
ENV PIP_BREAK_SYSTEM_PACKAGES=1
RUN pip3 install --no-cache-dir -r /home/ros2_ws/src/sono/conf/requirements.txt

COPY --from=conf . /home/ros2_ws/src/sono/conf/
# Les 4 packages de machines/sono/machine.yml (jamais dadou_utils_ros : spec L3 décision 15).
COPY --from=theatre_contrats . /home/ros2_ws/src/theatre_contrats
COPY --from=theatre_interfaces . /home/ros2_ws/src/theatre_interfaces
COPY --from=theatre_gabarit . /home/ros2_ws/src/theatre_gabarit
COPY --from=sono_core . /home/ros2_ws/src/sono_core

# Sur le Pi, le launch tourne sans argument (pilote materiel par défaut) ; la sim passe les siens
# par son entrypoint (machines/sim/sono/entree.sh).
ENTRYPOINT ["/bin/bash", "-c", "source /home/ros2_ws/src/sono/conf/scripts/launch-ros-in-docker.sh"]
