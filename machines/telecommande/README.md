# machines/telecommande

Ce qui tourne sur cette machine : packages déployés, compose, launch, variables Ansible.

**Depuis L4d-1b (01/12), c'est la télécommande NEUVE qui est déployée sur le Pi `c`** (hostname
`control`, Ethernet 192.168.1.162) : `machine.yml` déclare ses quatre packages (spec L4 décision 38).
L'ancienne n'est plus déployée depuis L4d-1b ; elle est supprimée du dépôt depuis L4d-1c c-3 (spec L4 décision 66).
Commandes : [`docs/operations.md` § « Déployer la télécommande »](../../docs/operations.md).

Depuis L4a-2 (29/11), la même image sert la sim (spec L4 décision 24) :

| Chemin | Rôle |
|---|---|
| `docker/Dockerfile` | l'image de l'appareil (ROS Jazzy + Pillow, + `python3-evdev` depuis L4d-1b), la même pour le Pi `c` (ARM) et la sim (x86) ; contextes nommés = les 4 packages (`theatre_contrats`, `theatre_interfaces`, `theatre_gabarit`, `telecommande_core`) et `conf` |
| `docker/arm/docker-compose-arm.yml` | le compose du Pi `c` (L4d-1b) : `/dev` de l'hôte en lecture seule sous `/hote/dev`, trois classes de périphériques (`device_cgroup_rules`), jamais `privileged` ni `devices:` nommés ; depuis c-3, `/run/didier-extinction` sous `/hote/extinction`, le seul dossier de l'hôte où il écrit (la demande d'extinction) |
| `machine.yml` | ce qu'Ansible déploie (L4d-1b) : packages, launch, nœud attendu, `nom_hote`, `config_txt` (SPI + overlay `ads7846` du toucher XPT2046 sur CE0, axes redressés, jamais `pmax`), `cmdline_txt` (HDMI forcé en 720 × 480), règle udev, unités d'extinction (c-3) |
| `systemd/didier-extinction.path`, `systemd/didier-extinction.service` | « Éteindre la télécommande » (L4d-1c c-3, spec L4 décisions 40 et 58) : le `.path` voit `/run/didier-extinction/demande`, écrite par le conteneur (monté sous `/hote/extinction`), et déclenche le `.service`, qui efface la demande et lance `systemctl poweroff`. Le `.path` est dans `unites_systemd` (activé, démarré), le `.service` dans `unites_systemd_declenchees` : copié, **jamais démarré** par le déploiement. Ne s'essaie qu'avec un faux `systemctl` seul dans le PATH (`test_eteindre.py`) |
| `udev/99-didier-telecommande.rules` | `/dev/didier-gant`, `/dev/didier-manche` par numéro de série des deux Pico ; `/dev/input/didier-toucher` par le nom du toucher (« ADS7846 Touchscreen ») |
| `packages.txt` | paquets apt de l'hôte (`evtest`) |
| `scripts/calibrer.py` | le calibrage (spec L4 décision 51) : `toucher` (L4d-1c c-1 ; neuf croix, cinquante appuis comptés), `faders` (c-2, T4 : dix retours au repère par fader, sans regarder → `manche.centre` et `manche.zone_morte`), `gant` (c-4 : la touche de cinq actions → `gant.touches` ; ensuite, tout se change à l'écran, décision 79). Lancé nœud arrêté, dans un conteneur éphémère du compose ; appelle les pilotes du nœud, affiche les lignes YAML à recopier ici. Commandes : `docs/operations.md` § « Calibrer le toucher », « Calibrer les faders » et « Calibrer le gant ». L'écran est un KeDei KD0350AV02 (T42) : image par le HDMI (`/dev/fb0`), toucher XPT2046 par le SPI (pilote `ads7846`, lien `/dev/input/didier-toucher`) ; l'essai d'écran du 02/12 (`essai_ecran.py`, retiré) a ses mesures dans `operations.md` |
| `scripts/couper-liaison.sh` | les coupures C3 b et C3 c du protocole caméra (T305) : prévient le robot, attend son « ok », puis coupe 10 s l'interface qui mène à lui (`reseau`) ou arrête le conteneur (`service`) ; sans « ok », ne coupe rien. Lancé à la main, en sudo : `docs/operations.md` § « Protocole caméra de la chaîne roues » |
| `scripts/launch-ros-in-docker.sh` | l'entrée du conteneur : `colcon build` si besoin, puis `ros2 launch telecommande_core telecommande.launch.py` ; la sim y passe `pilote:=sim` (`machines/sim/telecommande/entree.sh`) |
| `telecommande.yaml` | le câblage de CETTE machine, lu par le nœud : le PNG courant de l'écran (pilote `sim` seulement), le framebuffer et le toucher du pilote matériel avec les coins de son calibrage (L4d-1c c-1), la période du rendu et, depuis L4b, le manche — `modele` (`faders` depuis L4d-1c c-2 ; `port`, `centre` et `zone_morte` posés ensemble après `calibrer.py faders`) et le **plafond de vitesse** (`lineaire_max` 0,25 m/s, borne dure 0,29 ; la rotation en est dérivée avec la voie du robot, D46 : un fader au centre laisse sa roue à 0). La vitesse se règle ICI (David, 29/11) ; rien ne part au-delà, quelle que soit la vitesse manuelle de l'écran |
| `packages-docker.txt`, `requirements.txt` | les dépendances de l'image (apt : `python3-evdev` pour le toucher, `python3-serial` pour le manche et le gant ; pip : `Pillow==13.0.0`, épinglé : les images de référence des tests sont comparées au pixel près) |
| `rpi/project_bash` | raccourcis du shell du Pi, posés au déploiement |

La machine est gravée dans `test_arborescence.py` ; `test_gabarit.py` de `telecommande_core` vérifie
qu'il ne reste aucun geste du gabarit.

**Arrêt (T3, L4d-1a)** : sur le Pi, le `ros2 launch` est le PID 1 du conteneur — le compose ARM n'a pas
de `pid:` et l'entrée finit par `exec ros2 launch` (deux conditions vérifiées par
`theatre_gabarit.essais.verifier_appareil`, geste G8). Tué, quel que soit le signal, il emporte le
conteneur entier : aucun nœud orphelin armé ; l'arrêt propre (`stop_signal: SIGINT`) publie les cinq
zéros. **Liaison** : la télécommande se sait entendue par `roues/battement`, le signal de vie du
deadman du robot (5 Hz) ; sans lui, rien ne part (spec L4 décisions 26 à 28).
