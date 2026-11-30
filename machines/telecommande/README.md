# machines/telecommande

Ce qui tourne sur cette machine : packages déployés, compose, launch, variables Ansible.

Depuis L1e-4c (11/11) : `machine.yml` = ce qu'Ansible déploie sur l'hôte, repris tel quel de
l'ancien `deploy/hosts` (convention : `../README.md`). Le code et la conf ne sont pas encore ici
(projet resté hors de `machines/`, copié en entier par Ansible depuis `legacy/`).

**Depuis L4a-2 (29/11), la machine NEUVE y est écrite, pour la sim seulement** (spec L4 décision 24) :

| Chemin | Rôle |
|---|---|
| `docker/Dockerfile` | l'image de l'appareil (ROS Jazzy + Pillow), la même pour le Pi `c` (ARM) et la sim (x86) ; contextes nommés = les 4 packages (`theatre_contrats`, `theatre_interfaces`, `theatre_gabarit`, `telecommande_core`) et `conf` |
| `docker/arm/docker-compose-arm.yml` | le compose du Pi `c` : PAS UTILISÉ avant L4d (aucun `devices:` : l'écran, le toucher et les séries sont déclarés alors) |
| `scripts/launch-ros-in-docker.sh` | l'entrée du conteneur : `colcon build` si besoin, puis `ros2 launch telecommande_core telecommande.launch.py` ; la sim y passe `pilote:=sim` (`machines/sim/telecommande/entree.sh`) |
| `telecommande.yaml` | le câblage de CETTE machine, lu par le nœud : le PNG courant de l'écran (pilote `sim` seulement), la période du rendu et, depuis L4b, le manche — `modele` (`boitier` ou `faders`) et le **plafond de vitesse** (`lineaire_max` 0,25 m/s, `angulaire_max` 1,0 rad/s ; bornes dures 0,5 et 1,0, les maxima du robot). La vitesse se règle ICI (David, 29/11) ; rien ne part au-delà, quelle que soit la vitesse manuelle de l'écran |
| `packages-docker.txt`, `requirements.txt` | les dépendances de l'image (apt ; `Pillow==13.0.0`, épinglé : les images de référence des tests sont comparées au pixel près) |
| `rpi/project_bash` | raccourcis du shell du Pi, posés au déploiement (L4d) |

`machine.yml` reste celui de l'ancienne télécommande, pas touché en L4d-1a : le Pi `c` la garde comme
repli du fil, des animations et du visage, **plus de la conduite** depuis L4d-1a (le pont du robot
ignore ses `wheels` hors animation, D24), jusqu'à sa suppression en fin de L4d-1b (David, 30/11). L4d-1b
le réécrit (packages, `noeuds_attendus`, `sentinelle_build`, `launch_cmd`) et grave la machine dans
`test_arborescence.py` ; `test_gabarit.py` de `telecommande_core` liste les gestes qui restent.

**Arrêt (T3, L4d-1a)** : sur le Pi, le `ros2 launch` est le PID 1 du conteneur — le compose ARM n'a pas
de `pid:` et l'entrée finit par `exec ros2 launch` (deux conditions vérifiées par
`theatre_gabarit.essais.verifier_appareil`, geste G8). Tué, quel que soit le signal, il emporte le
conteneur entier : aucun nœud orphelin armé ; l'arrêt propre (`stop_signal: SIGINT`) publie les cinq
zéros. **Liaison** : la télécommande se sait entendue par `roues/battement`, le signal de vie du
deadman du robot (5 Hz) ; sans lui, rien ne part (spec L4 décisions 26 à 28).
