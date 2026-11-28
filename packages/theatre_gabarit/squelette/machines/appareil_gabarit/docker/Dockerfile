# Image de la machine appareil_gabarit (geste G8), la même pour le Pi (ARM) et la sim (x86),
# construite en natif des deux côtés. Base ros:jazzy-ros-base ; le contexte principal est ce
# dossier docker/ et RIEN n'en est copié : tout arrive par contextes NOMMÉS — `conf`
# (machines/appareil_gabarit/ du dépôt, src/appareil_gabarit/conf/ du Pi) et un par package de la
# liste `packages` de machine.yml (même liste, mêmes contextes dans les deux compose, mêmes
# montages de sources : gravé par test_arborescence.py, CONTEXTES_DOCKERFILE et COPIES_EN_PLUS).
# Un package de plus = une ligne COPY ici, un contexte et un montage dans les deux compose, une
# entrée de `packages`. Pas d'image sur le Hub : le rôle conteneur la construit sur le Pi.
# Modèle en service : machines/sono/docker/Dockerfile.
FROM ros:jazzy-ros-base
WORKDIR /home/ros2_ws/

# Dépendances AVANT toute copie (même règle que le robot, 16/11) : seules les deux LISTES de la
# conf entrent d'abord, l'apt et le pip ne se refont que si elles changent.
COPY --from=conf packages-docker.txt requirements.txt /home/ros2_ws/src/appareil_gabarit/conf/
RUN apt-get update && grep -vE '^\s*(#|$)' /home/ros2_ws/src/appareil_gabarit/conf/packages-docker.txt \
    | xargs --no-run-if-empty apt-get install -y --no-install-recommends && rm -rf /var/lib/apt/lists/*
RUN ln -fs /usr/share/zoneinfo/Europe/Paris /etc/localtime && \
    dpkg-reconfigure -f noninteractive tzdata
# Ubuntu 24.04 (Jazzy) : pip refuse d'écrire dans l'environnement système sans ce flag.
ENV PIP_BREAK_SYSTEM_PACKAGES=1
RUN pip3 install --no-cache-dir -r /home/ros2_ws/src/appareil_gabarit/conf/requirements.txt

COPY --from=conf . /home/ros2_ws/src/appareil_gabarit/conf/
# Les 4 packages de machines/appareil_gabarit/machine.yml (jamais dadou_utils_ros : spec L3 §7).
COPY --from=theatre_contrats . /home/ros2_ws/src/theatre_contrats
COPY --from=theatre_interfaces . /home/ros2_ws/src/theatre_interfaces
COPY --from=theatre_gabarit . /home/ros2_ws/src/theatre_gabarit
COPY --from=appareil_gabarit_core . /home/ros2_ws/src/appareil_gabarit_core

# Sur le Pi, le launch tourne sans argument (pilote materiel par défaut) ; la sim passe les siens
# par son entrypoint (machines/sim/appareil_gabarit/entree.sh).
ENTRYPOINT ["/bin/bash", "-c", "source /home/ros2_ws/src/appareil_gabarit/conf/scripts/launch-ros-in-docker.sh"]
