# atelier/

Essais, firmwares de microcontrôleurs et scripts d'atelier — **jamais déployé** sur un Pi.

- `essais/` : bancs d'essai (ex `legacy/dadou_robot_ros/essais`, lot L1e-4e) — voix, etc.
- `firmware/` : firmwares du Pico d'odométrie, de la télécommande USB, etc. (ex `legacy/dadou_robot_ros/firmware`). La logique PURE du protocole d'odométrie (`odom_protocol.py`) est importée par les tests de `packages/didier_core` (`test/conftest.py` pose `atelier/firmware/pico_odometry` dans `sys.path`) ; celle de la télécommande (trames du boîtier et des faders) vit depuis L4d-1c c-2 dans `packages/telecommande_core/telecommande_core/pilotes/trames.py`, copiée sur le Pico par `firmware/faders/poser.sh`.
- `outils/` : scripts d'atelier (`banc_pointage.py`, banc de la voie vision-pointage, lit des fichiers de plusieurs paquets ; étiqueteuse, relevé de Pi, schémas du banc témoin ; `compter_nuls.py`, la mesure de T3 depuis le PC, essai E3 de `docs/operations.md`).
- `seances/` : traces brutes de séances.
