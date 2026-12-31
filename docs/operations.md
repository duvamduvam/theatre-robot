# Operations & Rehearsal Checklist

## Déployer / réinstaller un Pi (lot « Ansible nickel », 07/11)

Tout part de `deploy/` du checkout à déployer (ex `legacy/dadou_utils_ros/ansible/` jusqu'au
lot L1e-4a du 08/11 ; main ou un worktree :
les chemins sont déduits du playbook, le sha publié est celui de CE checkout). Rien à faire
avant ni après : pas de `chown`, pas de sentinelle, pas de `docker restart`.

```bash
cd deploy
ansible-playbook -i hosts deploy-pios.yml -e target_group=vision   # puis robot
./ecart-pi.sh vision                                                 # vert = code 0
```

- Le playbook : système de l'hôte (alias `didier.local`, `/etc/asound.conf`, `.asoundrc`,
  `.bashrc`), rsync du code, sentinelle de build, secrets depuis `~/.config/didier/` du PC
  (échec clair s'il en manque un), `docker compose up -d --force-recreate`, attente des nœuds
  attendus (`noeuds_attendus` du `machines/<machine>/machine.yml`) puis `running` + `restarts=0` — sinon il échoue.
- Compilation ratée au démarrage (T306) : le conteneur ne lance RIEN (pas même l'ancien `install/`),
  garde la sentinelle, sort en erreur après 10 s ; `restart: unless-stopped` le relance, qui
  recompile. La cause : `sudo docker logs <conteneur>`, ligne « ERREUR : colcon build a échoué ».
  `~/scripts/compose-up-pi.sh` rend le code d'échec de Docker (service en échec, plus « actif »).
  Durée : ≈ 1 min vision, ≈ 2-3 min robot (build incrémental).
- IP par défaut dans `hosts` (robot .131, vision .151 ; mDNS cassé côté PC) ; une autre IP :
  `-e ansible_host=192.168.1.x`. Utilisateur `pi` et clé `~/.ssh/keys/didier` : dans `hosts`.
- `ecart-pi.sh <groupe>` : (a) le playbook en `--check --diff` doit ne rien changer ; (b) les
  paquets apt manuels, unités activées, entrées de `~`, crontabs et images Docker du Pi doivent
  égaler `attendu/<groupe>.txt` (`?` = toléré). Rouge = écart nommé. Après un changement voulu
  (paquet ajouté par Ansible…) : `./ecart-pi.sh <groupe> --graver`, relire, commiter. (e) depuis
  L4d-1c c-0 (D41) : rouge tant que `/var/run/reboot-required` existe sur le Pi — redémarrer le Pi.
- **Image reconstruite d'office quand sa recette change** (T45, L4d-1c c-2, spec L4 décision 67) :
  le rôle `conteneur` calcule l'empreinte sha256 de `conf/docker/Dockerfile`, `conf/packages-docker.txt`
  et `conf/requirements.txt` et la compare à l'**étiquette** `didier.recette` de l'image du compose
  (posée au build par le compose ARM, `DIDIER_RECETTE`) ; image absente ou étiquette différente →
  `docker compose build`, puis l'étiquette de l'image en service est revérifiée (sinon le jeu échoue),
  puis `build/` et `install/` vidés (colcon complet). Jamais à chaque déploiement. Un `pull` ou un build
  à la main (étiquette vide) se voient au déploiement suivant ; en `--check`, l'écart rougit le volet
  (a) d'`ecart-pi.sh`. Différence avec la fumée, qui hache tout `docker/` : le compose ARM n'entre pas
  dans la recette (rien n'en est copié dans l'image). Premier passage après c-2 : chaque Pi reconstruit
  une fois.
- **Réinstallation d'un Pi reflashé** : `install-pios-lite.yml` (Docker, I²C, service) puis
  `deploy-pios.yml` comme ci-dessus. ⚠️ Tant que les images ARM ne sont pas republiées sur le
  Hub, l'image tirée est la Humble de 2024 : reconstruire sur le Pi
  (`~/scripts/compose-up-pi.sh build`, ≈ 35 min Pi 4) avant le `deploy-pios.yml`.
- Jamais sur le robot aux roues câblées avant le protocole caméra (verrou L1b).
- **Où est quoi (L1e-4c, 11/11)** : `deploy/hosts` = inventaire seul (IP, utilisateur, clé,
  `machine:`) ; ce qui tourne sur la machine = `machines/<machine>/machine.yml` (packages, launch,
  nœuds attendus, secrets, fichiers système) ; sa conf = `machines/<machine>/`, copiée dans
  `~/ros2_ws/src/<robot|vision>/conf/` (chemin Pi inchangé). Convention : `machines/README.md`.
- Historique (gestes manuels d'avant ce lot, et pourquoi chacun existe) : sections
  « Premier déploiement d'une branche… », « Déploiement de main… », « Déploiement de 3b… »
  ci-dessous, et `docs/ansible-ecarts.md` à la racine.
- SSH : alias `r` = pi@robot, `ai` = pi@vision (ils visent `.local`, cassé côté PC : passer
  par l'IP). Log applicatif : `/home/ros2_ws/log/robot.log` DANS le conteneur.

### Déployer la sono (hôte `s`, spec L3 décision 25, L3c du 29/11)

La sono est un appareil du gabarit : aucun rôle propre, tout vient de `machines/sono/machine.yml`
(`audios_prives: true` : audios privés + manifeste dans `src/sono/medias/` ; `sha_deploye: true` :
`conf/DEPLOY_SHA`, la version de la tuile « Appareils »). L'image `didier/sono-arm:local` n'est sur
aucun Hub : elle est **construite sur le Pi** au premier passage (service systemd de
`install-pios-lite.yml`, ou à défaut rôle `conteneur`, image absente → `docker compose build`),
compter la durée d'une construction d'image sur Pi 4. Cible par défaut (spec §11, question 2) : un
Pi 4 sain de l'atelier, sans carte relais (organe `absent`, nœud vivant).

```bash
cd deploy
# 0. une fois : l'adresse du Pi dans hosts (hôte s, ligne ansible_host:), et le test
#    test_l_hote_s_est_un_pi_de_didier_sans_adresse_avant_l3c regravé avec elle.
ansible-playbook -i hosts install-pios-lite.yml -e target_group=sono   # Pi vierge seulement
ansible-playbook -i hosts deploy-pios.yml -e target_group=sono         # LA commande de déploiement
./ecart-pi.sh sono --graver    # premier passage seulement : attendu/sono.txt, relu puis commité
./ecart-pi.sh sono             # vert = code 0 ; (d) = 238 audios au manifeste
```

Tant que l'adresse n'est pas dans `hosts`, l'hôte `s` ne se joint pas (Ansible chercherait un hôte
nommé `s`) ; un essai ponctuel passe par `-e ansible_host=<IP>` sur chaque commande. Contrôle du
nœud : `noeuds_attendus` (`/didier/sono`) vu par le rôle `conteneur` ; page scène du PC : la sono
« matériel », son sha = celui du dépôt.

### Déployer la télécommande (hôte `c`, spec L4 §12.2, L4d-1b du 01/12)

Appareil du gabarit, comme la sono : tout vient de `machines/telecommande/machine.yml`. En plus, trois
variables génériques du rôle `config-hote` (aucun rôle par appareil) : `nom_hote` (le Pi s'appelle
`control`), `config_txt` (lignes de `/boot/firmware/config.txt`, dans un bloc balisé ; **vide** pour la
télécommande : SPI + overlay `ads7846` du toucher, jamais `pmax` ; une liste vide RETIRE le bloc) et
`cmdline_txt` (options de `/boot/firmware/cmdline.txt` : le HDMI forcé en 720 × 480 à 60 Hz,
`video=HDMI-A-1:720x480@60` ; une option remplace celle de même préfixe). Le calcul est le filtre
`deploy/filter_plugins/cmdline.py` (L4d-1c c-0, D40), gravé par `test_cmdline_txt.py` : une option sans
`=` (`quiet`), une entrée de deux mots, un `cmdline.txt` du Pi sur plusieurs lignes ou une ligne sans
`root=` valué sont **refusés**, rien n'est écrit. **Limite** : une option retirée de la liste, ou dont le
connecteur change (`video=HDMI-A-1:` → `video=HDMI-A-2:`), **reste sur le Pi** ; l'ôter se fait à la
main sur le Pi (le fichier reste sur une seule ligne), puis un redémarrage. **Copie de secours** : avant
toute écriture qui change `cmdline.txt`, l'ancien est copié dans `/boot/firmware/cmdline.txt.precedent`
(une seule copie, la précédente). **Pi qui ne démarre plus après un changement de `cmdline.txt`** :
éteindre, sortir la carte SD, la lire sur n'importe quel PC (la partition de démarrage, FAT, s'appelle
`bootfs`), supprimer `cmdline.txt` puis renommer `cmdline.txt.precedent` en `cmdline.txt`, remettre la
carte ; corriger ensuite `cmdline_txt` dans `machine.yml` avant de redéployer. L'écran est un KeDei KD0350AV02 (02/12, T42), enfiché sur le GPIO : l'image
passe par le HDMI (`/dev/fb0`), le toucher XPT2046 par SPI0 CE0 (PENIRQ GPIO25, pilote `ads7846`, axes
redressés par `swapxy=1,invx=1`), sans câble USB. Un `config.txt` ou un `cmdline.txt`
modifié (bloc posé ou retiré), comme la liste noire de `vc4`, n'agit qu'au redémarrage : le playbook
pose `/var/run/reboot-required` et l'**annonce** (« REDÉMARRAGE NÉCESSAIRE », rejoué en dernière ligne
du déploiement tant que le témoin existe), `ecart-pi.sh` reste rouge jusque-là (volet e) ; il ne
redémarre jamais le Pi. Règle udev :
`/dev/didier-gant` et `/dev/didier-manche` par numéro de série des deux Pico, `/dev/input/didier-toucher`
par le nom du toucher (« ADS7846 Touchscreen ») ; le rôle rejoue udev sur `tty` et `input`.

```bash
cd deploy
ansible-playbook -i hosts install-pios-lite.yml -e target_group=control   # Pi vierge seulement
ansible-playbook -i hosts deploy-pios.yml -e target_group=control         # LA commande
ssh -i ~/.ssh/keys/didier pi@192.168.1.162 sudo reboot                      # si annoncé
./ecart-pi.sh control --graver   # premier passage seulement : attendu/control.txt, relu puis commité
./ecart-pi.sh control            # vert = code 0
```

Le conteneur voit le `/dev` de l'hôte en **lecture seule sous `/hote/dev`** (pas sur `/dev` : il
masquerait le `/dev/shm` de DDS) et n'ouvre que trois classes de périphériques (`device_cgroup_rules` :
entrées 13, framebuffers 29, séries USB 166) ; jamais `privileged`, aucun `devices:` nommé (un absent
empêcherait le conteneur de démarrer). Domaine 42 : le nœud tourne sur le vrai réseau. Depuis L4d-1c
c-1, il dessine dans `/dev/fb0` et lit le toucher ; depuis c-2, il lit les faders (`/dev/didier-manche`) ;
depuis c-4, le gant (`/dev/didier-gant`), dès que `gant.port` et `gant.touches` sont écrits (E4) — avant,
il est `absent`, coche « gant » décochée. Un gant absent ou muet ne bloque rien : on ne conduit pas au
gant, il ne désarme pas et n'empêche pas d'armer (décision 57) ; le STOP de l'écran reste.
Santé des familles : témoins `ecran`, `toucher`, `gant` de l'enveloppe, `diagnostics` en ERROR
(« toucher absent ») dès qu'une n'est pas `ok`. Écran ou toucher en panne = « écran figé » : armé, le
manche se désarme en 1 s au plus. Ce que le logiciel ne voit pas : un câble HDMI débranché ou une dalle
éteinte (le framebuffer existe toujours), une dalle tactile qui ne répond plus (elle n'émet rien).

**Éteindre la télécommande** (L4d-1c c-3, spec L4 décisions 40, 58 et 73) : Réglages, 4e ligne « Éteindre la
télécommande », puis « Éteindre » sur l'écran de confirmation (« Retour » pour renoncer). Le STOP part
d'abord, armé ou non (Didier s'arrête, il repart au GO d'une autre console), puis le conteneur écrit `/run/didier-extinction/demande` (monté sous `/hote/extinction`,
seul dossier de l'hôte où il écrit) ; l'unité `didier-extinction.path` de l'hôte la voit, le service
qu'elle déclenche efface la demande et lance `systemctl poweroff` ; Docker arrête le conteneur par
SIGINT. Pour rallumer : débrancher puis rebrancher l'alimentation du Pi. Le déploiement copie le service
sans jamais le démarrer (`unites_systemd_declenchees`) et active le `.path` (`ecart-pi.sh` l'attend :
`service:didier-extinction.path`). **Jamais essayée par un agent** : la commande de l'unité ne se joue
qu'avec un faux `systemctl` seul dans le PATH (`test_eteindre.py`) ; la vraie extinction, c'est le doigt
de David (E3). Contrôle sans éteindre, sur le Pi : `systemctl status didier-extinction.path` (actif,
« Waiting »), `ls /run/didier-extinction/` (vide).

**Mesures de l'essai d'écran du 02/12** (décision 34 ; script `essai_ecran.py` de #106, retiré en L4d-1c
c-1, son code est dans les pilotes `ecran_fb` et `toucher_evdev`) :

| Mesure (Pi `c`, Pi 4 Rev 1.5, KeDei KD0350AV02) | Valeur |
|---|---|
| Framebuffer | `/dev/fb0`, `vc4drmfb`, 720 × 480, 16 bits (la télécommande dessine en 480 × 320, agrandi × 1,5) |
| Rendu complet (dessin, conversion RGB565, copie) | **26 images/s** ; les dix vues identiques aux références |
| Toucher, de l'évènement à l'image affichée | **33 ms en moyenne, 60 ms au pire** (110 appuis en 30 s) |
| Coins bruts, croix à 20 px des bords | haut-gauche 427, 599 ; haut-droite 3764, 507 ; bas-droite 3752, 3572 ; bas-gauche 378, 3345 |
| Verdict (décision 34) | `rendu_ms: 200` (5 images/s ou plus, toucher sous 200 ms) |

Le premier essai du 01/12 (« 31 images/s » en `fb1`, `fb_ili9486`, overlay `piscreen`) visait un écran
SPI qui n'existe pas : il est **nul**, rien n'était affiché.

**Calibrer le toucher** (spec L4 décisions 51 et 53), nœud ARRÊTÉ (deux lecteurs du toucher, deux
écrivains de l'écran), dans un conteneur éphémère du même compose (même image, mêmes montages, mêmes
classes de périphériques) :

```bash
ssh -i ~/.ssh/keys/didier pi@192.168.1.162
sudo docker stop dadou-telecommande-container          # SIGINT : pilotes au repos
cd ~/ros2_ws/src/telecommande/conf/docker/arm
sudo docker compose -f docker-compose-arm.yml run --rm --name calibrage-telecommande \
    --entrypoint python3 dadou-telecommande /home/ros2_ws/src/telecommande/conf/scripts/calibrer.py toucher
sudo docker start dadou-telecommande-container
```

Neuf croix (colonnes 20, 240, 460 ; lignes 20, 160, 300), trois appuis par croix (médiane) ; les quatre
coins donnent `toucher.coins`, les cinq autres croix contrôlent la conversion (10 px d'écart au plus,
sinon arrêt, code 1) ; puis cinquante appuis francs comptés en gros à l'écran : **50, ni 49 ni 51**.
Le pilote ignore un appui qui suit un relâchement de moins de 60 ms (repli de la décision 53, appliqué
après E1) ; un compte faux malgré lui est hors règle : à rapporter. Le
script lit les chemins dans `telecommande.yaml`, appelle les pilotes du nœud, affiche les lignes
`coins:` à recopier dans `machines/telecommande/telecommande.yaml` (commit, puis déploiement), et
n'écrit rien d'autre que l'écran et `~/ros2_ws/log/calibrage-toucher.json`.

**Calibrage du 02/12 (E1, 16 h 45)** : contrôle à **6,3 px** au plus ; coins haut-gauche 392, 689 ;
haut-droite 3715, 638 ; bas-droite 3694, 3583 ; bas-gauche 380, 3583 (gravés dans `telecommande.yaml`) ;
**51 contacts pour 50 appuis**, d'où l'anti-rebond de 60 ms ; compte à refaire avec lui. Une croix,
(460, 20), a reçu un premier contact aberrant (1991, 676) avant deux justes : la médiane de trois appuis
l'écarte. Depuis L4d-1c c-2 (D47, décision 70), le pilote ne prend plus le premier échantillon : un
contact est la médiane de trois échantillons consécutifs proches (100 bruts par axe, ≈ 30 ms), le
contact aberrant de E1 ne tombe plus sur un autre onglet ; ce qui reste se compte en E2 au journal.

**Poser le firmware des faders** (L4d-1c c-2, spec L4 décision 54 ; David devant, jamais un agent seul) :
Pico des faders branché sur le PC, volume `CIRCUITPY` monté, puis
`atelier/firmware/faders/poser.sh /media/$USER/CIRCUITPY` (refuse un Pico dont l'UID n'est pas
`E66138935F269628`), débrancher, rebrancher sur le Pi `c`. Contrôle sur le Pi :
`ls /dev/serial/by-id/` (un seul port pour ce Pico) et `udevadm info -q property -n /dev/didier-manche`.
Détail : `atelier/firmware/faders/README.md`.

**Calibrer les faders** (T4, spec L4 décision 55), firmware neuf posé, repère du centre tracé sur le
boîtier, nœud ARRÊTÉ, même conteneur éphémère que le toucher, sous-commande `faders` :

```bash
sudo docker stop dadou-telecommande-container
cd ~/ros2_ws/src/telecommande/conf/docker/arm
sudo docker compose -f docker-compose-arm.yml run --rm --name calibrage-telecommande \
    --entrypoint python3 dadou-telecommande /home/ros2_ws/src/telecommande/conf/scripts/calibrer.py faders
sudo docker start dadou-telecommande-container
```

Pour chaque fader, dix fois : le pousser, le ramener au repère **sans regarder**, toucher l'écran. Le
brut lu à cet instant, par le pilote du nœud, est noté ; `centre` = la médiane, `zone_morte` = le plus
grand écart + 50, 100 au moins ; au-delà de 300, arrêt (code 1) : à trancher. Le script affiche
`port`, `centre` et `zone_morte` à recopier ENSEMBLE dans `manche` de `telecommande.yaml` (commit, puis
déploiement) et écrit `~/ros2_ws/log/calibrage-faders.json`. Le port vient de `manche.port`, sinon
`/hote/dev/didier-manche` (`--port` pour un autre). Les 10 % de zone morte de la logique restent
par-dessus.

**Poser le firmware du gant** (L4d-1c c-4, spec L4 décision 57 ; David devant, jamais un agent seul) :
Pico du gant branché sur le PC (tenir BOOT en le branchant si `CIRCUITPY` n'apparaît pas), puis
`atelier/firmware/gant/poser.sh /media/$USER/CIRCUITPY` (refuse un Pico dont l'UID n'est pas
`E462785763442E33`), débrancher, rebrancher sur le Pi `c`. Contrôle sur le Pi :
`ls /dev/serial/by-id/` (un seul port pour ce Pico, plus de « Pico Keyboard » : T26) et
`udevadm info -q property -n /dev/didier-gant`. Détail : `atelier/firmware/gant/README.md`.

**Calibrer le gant** (spec L4 décisions 51 et 57), firmware neuf posé, nœud ARRÊTÉ, même conteneur
éphémère, sous-commande `gant` :

```bash
sudo docker stop dadou-telecommande-container
cd ~/ros2_ws/src/telecommande/conf/docker/arm
sudo docker compose -f docker-compose-arm.yml run --rm --name calibrage-telecommande \
    --entrypoint python3 dadou-telecommande /home/ros2_ws/src/telecommande/conf/scripts/calibrer.py gant
sudo docker start dadou-telecommande-container
```

L'écran nomme les cinq actions l'une après l'autre (SUIVANT, STOP, STOP IMPRO, C'EST MOI, REGARD LIBRE) ;
à chacune, appuyer UNE touche du gant, celle qui la fera. Le script lit les touches par le pilote du
nœud (une touche tenue au lancement ne compte pas) ; cinq touches distinctes, sinon arrêt (code 1, à
refaire). Le gant n'est pris pour prêt qu'après une trame valide : sans firmware neuf (l'ancien n'émet
que `<n>` à l'appui), arrêt en 3 s (code 2). Il affiche `port` et `touches` à recopier ENSEMBLE dans `gant` de `telecommande.yaml` (commit,
puis déploiement) et écrit `~/ros2_ws/log/calibrage-gant.json`. Le port vient de `gant.port`, sinon
`/hote/dev/didier-gant`. Un bouton en panne : ôter sa ligne de `touches` (seul `stop` est obligatoire).

**Réassigner un bouton du gant** (spec L4 décision 79), sans rien arrêter ni redéployer :

1. Réglages, « Boutons du gant » : chaque action avec son bouton (« bouton 4 · majeur 2e », compté depuis la
   paume) ou « aucun ».
2. Toucher l'action, puis appuyer sur le bouton voulu du gant. Il n'agit pas ; s'il servait déjà, l'autre
   action passe à « aucun » et le bandeau le dit. « Aucun » libère l'action ; « Retour » abandonne, et
   l'attente se ferme seule 10 s après son ouverture. Bandeau « trop tôt » : l'écran vient de s'afficher,
   retoucher après 1 s. « Abandonné, rien de changé » : les 10 s sont passées. « Gant débranché » : le rebrancher, l'attente le reprend.
3. Le bouton de STOP fait toujours STOP, même là : pour l'utiliser ailleurs, donner d'abord un autre bouton à
   STOP. STOP demande DEUX appuis du même bouton : appuyer, relâcher, attendre « appuie ENCORE », appuyer ;
   d'ici là l'ancien bouton reste STOP. **Après avoir changé STOP, appuyer dessus et voir « STOP envoyé »** avant de s'en servir.

C'est gardé dans `~/ros2_ws/log/gant-touches.json` du Pi, qui PRIME sur `gant.touches` de
`telecommande.yaml`, même après un déploiement ou un nouveau calibrage. Revenir à la table du dépôt :
`sudo rm ~/ros2_ws/log/gant-touches.json` puis `sudo docker restart dadou-telecommande-container`. Le journal du
nœud dit au démarrage si ce fichier est en service ou refusé. Bandeau « gant : réglage perdu, boutons
d'origine » : fichier refusé, les boutons sont ceux du dépôt, **STOP compris** ; refaire le réglage ou effacer
le fichier. Bandeau « changé, mais perdu au redémarrage » :
le fichier n'a pas pu être écrit (carte SD pleine ou en lecture seule).

**Bandeau « bouton N collé »** : la touche N est enfoncée depuis plus de 5 s ; la décoincer. Le reste du gant
marche. **« STOP du gant collé : STOP à l'écran »** : le STOP du gant n'envoie plus rien tant qu'il est coincé,
n'arrêter qu'à l'écran, ou donner un autre bouton à STOP (ci-dessus).

### Essai E2 — les faders jusqu'à `cmd_vel` (L4d-1c c-2, spec L4 §13.7, T46)

Vingt-cinq minutes, Pi `c` sur l'établi (écran monté, faders en USB), **Pi robot allumé HORS du
robot, aucun moteur relié** (rien ne roule : E2 prouve la chaîne jusqu'à `cmd_vel`, pas les roues ;
c'est C1). Aucun agent ne publie : la main de David est sur les faders, le PC LIT seulement
(`ROS_DOMAIN_ID=42 ros2 topic echo /didier/cmd_vel_remote`, puis `/didier/cmd_vel` du Pi robot).
Le compte se fait **par le journal du nœud**, pas à l'œil : chaque contact y écrit une ligne
`contact (x, y) -> <action> <arg> (écran …, onglet …) : accepté|refusé : …` (ou `hors zone`, ou
`ignoré`), et les trames du manche `manche (+g, +d) …` (toutes celles d'un tic, quand la position
change ou manche armé). Avant de commencer, noter l'heure : `T0=$(date -Iseconds)` sur le Pi `c`.

Les consignes ci-dessous sont à lire à David **une par une, en gros**, mains sur le boîtier.

| # | Consigne (en gros) | Ce qu'on compte, ce qu'on attend |
|---|---|---|
| 0 | **POSE LE FIRMWARE**, puis **TRACE LE REPÈRE DU CENTRE** | « Poser le firmware des faders » ci-dessus ; `ls /dev/serial/by-id/` : un seul port pour ce Pico |
| 1 | **CALIBRE LES FADERS** : dix retours au repère par fader, sans regarder | « Calibrer les faders » ; centre et zone morte (≤ 300) recopiés, commit, redéploiement, `./ecart-pi.sh control` vert |
| 2 | **TOUCHE CHAQUE ONGLET CINQ FOIS** (Jeu, Ordres, Conduire, Réglages) | 20 lignes `-> onglet <le bon>`, aucune `hors zone` ni autre cible : **20 sur 20** |
| 3 | **TOUCHE « RÉGLAGES » CINQUANTE FOIS**, franchement | 50 lignes `-> onglet reglages` : **50, ni 49 ni 51** (D47 et anti-rebond) |
| 4 | **ARME, PUIS TOUCHE « LÂCHER »**, cinq fois | 5 lignes `-> armer … : accepté` puis 5 `-> lacher … : accepté` ; bandeau « manche désarmé : lâché » ; PC : cinq Twist nuls chaque fois |
| 5 | **ARME, PUIS TOUCHE STOP FRANCHEMENT**, cinq fois | 5 lignes `-> stop None (écran conduite …) : accepté` ; PC : cinq nuls puis `jeu/console` stop chaque fois. Un STOP ou un Lâcher tombé ailleurs = **à rapporter** |
| 5 bis | **ARME, PUIS FRAPPE STOP D'UN COUP SEC**, cinq fois | Décision 70 : un appui de moins de trois échantillons (≈ 30 ms) ne rend RIEN, c'est voulu ; l'essai le MESURE : compter les lignes `-> stop` sur ces cinq coups (et les désarmements vus du PC). Le nombre est le résultat, à rapporter tel quel ; un STOP sec perdu se rattrape par un appui franc ou en ramenant les faders |
| 6 | **ARME, FADERS AU REPÈRE** | journal `manche (+0.000, +0.000)` ; écran « au centre : désarmé dans 10 s » ; PC : (0, 0) |
| 7 | **BOUGE UN FADER À PEINE, DANS LA ZONE MORTE** | le journal écrit la position APRÈS la zone morte du pilote : `manche (+0.000, +0.000)` tant que le fader reste dedans, c'est le succès ; PC : toujours (0, 0). La première valeur non nulle dit où la zone finit : la noter |
| 8 | **POUSSE LES DEUX FADERS À FOND** (vitesse manuelle 60 %) | PC : linéaire **0,15**, angulaire **0** ; puis `cmd_vel` du Pi robot pareil. Linéaire **négatif**, ou une rotation au lieu d'une avance : **ARRÊT DE L'ESSAI**, signe faux (firmware `echelle.py`, sens du fader droit) — à corriger et reposer avant tout C1 |
| 9 | **LE FADER GAUCHE SEUL, À FOND** | PC : linéaire **0,075**, angulaire **−0,259** (vers la droite ; D46 : la roue droite resterait à 0) |
| 10 | **CROISE : GAUCHE EN AVANT, DROIT EN ARRIÈRE** | PC : linéaire **0**, angulaire **−0,517** (pivot à droite) |
| 11 | **LÂCHE, DIX RETOURS AU CENTRE, PUIS ATTENDS** | l'écran dit « au centre » dix fois ; à 10 s, « manche désarmé : 10 s au centre » |
| 12 | **ARME, POUSSE, DÉBRANCHE LES FADERS** | « manche désarmé : manche muet », cinq nuls vus du PC ; rebranché : témoin `manche` sain sans redémarrage, toujours désarmé |
| 13 | **ÉTEINS LE PI ROBOT**, puis **TOUCHE « ARMER »**, puis **ENVOIE UNE RÉPLIQUE** | point rouge ; `-> armer … : refusé : liaison perdue` ; la réplique part (`-> envoyer … : accepté`, le PC la lit sur `audio`) |

Compter, sur le Pi `c` :

```bash
sudo docker logs --since "$T0" dadou-telecommande-container 2>&1 \
    | grep -o 'contact ([0-9]*, [0-9]*) -> [a-z_]* [^ ]*' | awk '{print $5, $6}' | sort | uniq -c
sudo docker logs --since "$T0" dadou-telecommande-container 2>&1 | grep -c 'hors zone\|ignoré'
sudo docker logs --since "$T0" dadou-telecommande-container 2>&1 | grep 'manche (' | tail -20
```

À relever aussi (revue 5 §5) : l'ouverture du port ne relance pas `code.py` (le `seq` des trames ne
repart pas de 0 à l'ouverture) ; Pico à moitié enfiché, le tic ne gèle pas (l'écran continue de
répondre). Tout changement du chemin roues après E2 oblige à la rejouer avant C1.

### Essai E3 — la télécommande tuée, manche armé (T3, L4d-1c c-3, spec L4 décisions 59, 73 et 74)

Dix minutes, même banc que E2 (Pi `c` avec écran et faders, **Pi robot allumé HORS du robot, aucun
moteur relié**), E2 passé. C'est la répétition à blanc de C3 (b) et (c). Décision 74 : manche ARMÉ,
David conduit, on TUE le conteneur de la télécommande ; après sa mort, **plus aucun Twist non nul**
(cinq nuls si le chemin propre a le temps de partir, sinon rien : le deadman de 400 ms du robot coupe)
et **aucun processus de la télécommande vivant sur le Pi**. Aucun agent ne publie ; le PC LIT, par
`atelier/outils/compter_nuls.py` (un abonnement à `/didier/cmd_vel_remote`, rien d'autre), lancé dans
l'image de la télécommande de la sim, sur le domaine 42 :

```bash
cd ~/Nextcloud/dev/didier/python/theatre-robot
docker run --rm -it --network host -e ROS_DOMAIN_ID=42 -e ROBOT_NAME=didier \
    -v "$PWD/atelier/outils:/outils:ro" --entrypoint bash didier-sim/telecommande:local \
    -c 'source /opt/ros/$ROS_DISTRO/setup.bash && python3 /outils/compter_nuls.py'
```

Il écrit une ligne par rafale finie (des Twist à moins d'une seconde d'intervalle, puis plus d'une
seconde de silence) : `OK` si elle finit par zéro à cinq nuls après un Twist non nul (« chemin
propre », « chemin propre interrompu », « coupée net vu du PC »), `KO` si plus de cinq nuls ou aucun
Twist non nul (à lire : faders au centre, le test ne prouve rien). Au Ctrl-C, `KO  des Twist arrivent
encore` si un nœud publie toujours (orphelin : cette rafale n'est jamais comptée bonne), puis le bilan ;
code de sortie 1 dès un KO. « Coupée net » est vu DU PC : un silence du réseau donne la même chose,
**la preuve de la mort est le `ps` vide** sur le Pi. Les faders restent POUSSÉS à chaque coupure.

Depuis le PC (`c` = `pi@192.168.1.162`, clé `~/.ssh/keys/didier`) :

```bash
C="ssh -i ~/.ssh/keys/didier pi@192.168.1.162"
$C sudo docker kill dadou-telecommande-container                          # SIGKILL
$C sudo docker stop --signal SIGTERM dadou-telecommande-container         # SIGTERM (puis SIGKILL à 10 s)
$C "ps -eo pid,args | grep -E 'ros2 launch telecommande|telecommande_core' | grep -v grep"   # vide
$C sudo docker start dadou-telecommande-container
```

`docker stop` SANS `--signal` envoie SIGINT (le `stop_signal` du compose) : c'est l'arrêt propre, éprouvé
chaque nuit par TC22, pas ce que mesure E3.

| # | Consigne (en gros) | Ce qu'on attend |
|---|---|---|
| 1 | **ARME, POUSSE LES DEUX FADERS, DÉBRANCHE L'ETHERNET DU PI `c` DIX SECONDES**, puis rebranche, faders toujours poussés | écran : « manche désarmé : liaison perdue », point rouge ; au retour, rien ne réarme. PC : une rafale `OK … coupée net` à la coupure, puis, au retour, une rafale de nuls gardés par la QoS fiable (dix Twist au plus). Rien au retour : **à rapporter** (le robot s'est arrêté par son deadman, la télécommande ne l'a pas dit) |
| 2 | **ARME, POUSSE, ON LA TUE** (`docker kill`, SIGKILL) | PC : une rafale **`OK`** (« coupée net » attendu : rien ne part) ; plus aucun Twist ensuite ; `ps` vide. Puis `docker start` |
| 3 | **ARME, POUSSE, ON LA TUE PAR SIGTERM** (`docker stop --signal SIGTERM`) | la télécommande conduit encore ~10 s (le `ros2 launch` en PID 1 ignore SIGTERM), puis Docker la tue : PC, une rafale **`OK`**, plus aucun Twist ensuite ; `ps` vide. Un arrêt propre (cinq nuls) au lieu de 10 s : **à noter** (SIGTERM n'est plus ignoré). Puis `docker start` |
| 4 | **DÉSARMÉ : TOUCHE « RÉGLAGES », « ÉTEINDRE LA TÉLÉCOMMANDE », PUIS « ÉTEINDRE »** | décision 73 : le STOP part d'abord (`jeu/console` stop, `animation` false), puis le Pi `c` s'éteint (écran noir, LED verte éteinte). PC : aucun Twist (désarmé) |

Rallumer le Pi `c` : débrancher puis rebrancher son alimentation. Le résultat (lignes `OK`, `ps` vides, ou
ce qui a manqué) se note dans `docs/tickets.md`, ligne T3.

### Essai E4 — le gant (L4d-1c c-4, spec L4 décisions 57, 77, 78 et 79)

Dix minutes, même banc que E2 (Pi `c` avec écran, faders et gant en USB ; **Pi robot allumé HORS du
robot, aucun moteur relié**). Aucun agent ne publie ; le PC LIT (`ROS_DOMAIN_ID=42 ros2 topic echo
/didier/cmd_vel_remote`). Ce que fait le gant se lit à l'écran (bandeau) et aux topics ; les touches du
gant n'écrivent pas de ligne au journal du nœud (les contacts de l'écran, si).

| # | Consigne (en gros) | Ce qu'on attend |
|---|---|---|
| 0 | **TIENS BOOT EN REBRANCHANT LE GANT**, puis on pose le firmware | « Poser le firmware du gant » ci-dessus ; `ls /dev/serial/by-id/` : un seul port pour ce Pico |
| 1 | **MONTRE LES CINQ TOUCHES** | « Calibrer le gant » ; `touches` et `port` recopiés, commit, redéploiement, `./ecart-pi.sh control` vert ; coche « gant » cochée (écran Prêt), témoin `gant` sain |
| 2 | **CHAQUE TOUCHE UNE FOIS** (SUIVANT, STOP IMPRO, C'EST MOI, REGARD LIBRE ; STOP au point 3) | SUIVANT : la réplique suivante du fil part, comme « Envoyer » (PC : `audio`) ; C'EST MOI, REGARD LIBRE : bandeau « c'est moi », « regard libre », PC : `designate` « on » puis « off ». STOP IMPRO : **rien**, ni bandeau ni envoi (touche réservée, décision 16). Une touche tenue n'agit qu'une fois ; une touche hors table ne fait rien |
| 3 | **ARME, POUSSE LES FADERS, STOP DU GANT** | « STOP envoyé » ; PC : cinq Twist nuls puis `jeu/console` stop ; désarmé, plus aucun Twist ensuite. Un STOP du gant qui ne désarme pas : **ARRÊT DE L'ESSAI**, à rapporter |
| 4 | **ARME, POUSSE, DÉBRANCHE LE GANT** | la coche « gant » tombe, témoin `gant` `absent` (`diagnostics` en ERROR) ; **le manche reste armé** et conduit (décision 57 : on ne conduit pas au gant). Lâcher |
| 5 | **REBRANCHE LE GANT EN TENANT UNE TOUCHE** | coche « gant » de nouveau cochée sans redémarrage ; la touche tenue au branchement n'envoie RIEN ; relâchée puis renfoncée, elle agit |
| 6 | **DIX STOP EN TAPES SÈCHES**, manche désarmé | décision 77 : le gant retient tout appui jusqu'à sa trame suivante, une tape même sèche part. Compté AU PC sur `/didier/jeu/console` : **dix `{"cmd": "stop"}`**, autant que de vibrations. Moins : **à rapporter** (une tape vibrée et jamais partie, c'est le défaut que la décision 77 ferme) |
| 7 | **SUIVANT ET STOP ENSEMBLE**, d'une seule main | décision 78 : seul le STOP agit — « STOP envoyé » reste au bandeau, aucune réplique ne part (PC : rien sur `audio`) |
| 8 | **DIX SUIVANT FRANCS**, en comptant | compté au PC sur `/didier/audio` : **dix répliques**. Une de plus est un REBOND de la touche (trames `001`, `000`, `001` : deux fronts, deux répliques ; il n'y a pas d'anti-rebond côté hôte) : **le noter** (combien sur dix), ne rien corriger pendant l'essai |
| 9 | **CHANGE LE BOUTON DE SUIVANT, PUIS CELUI DE STOP** | « Réassigner un bouton du gant » ci-dessus. Le bouton retenu n'envoie rien (PC : rien sur `audio`) ; pendant l'attente de SUIVANT, le bouton de STOP fait « STOP envoyé » ; STOP ne change qu'au second appui, l'ancien fait STOP entre les deux ; le nouveau STOP désarme comme au point 3, l'ancien ne fait plus rien ; après `docker restart`, la table est gardée |

Le résultat se note dans `docs/tickets.md` (T26 pour le gant) et dans `chantiers.md` (porte de c-4).

**Après E4, avant C1 : rejouer E2.** c-4 a modifié `packages/telecommande_core/telecommande_core/pilotes/serie.py`
(le lecteur et la santé y sont désormais partagés avec le gant), qui est sur le chemin des roues : la spec
(§13.7, fin) impose de rejouer E2 après tout changement de `logique.py`, `serie.py` ou du firmware des
faders fait après lui, avant le protocole caméra.

## Namespace par robot — `ROBOT_NAME` (lot L1b, 04/11)
- Tous les nœuds (robot, vision, télécommande, sim) vivent sous
  `/<ROBOT_NAME>/`, défaut **`/didier/`** : `/didier/face`, `/didier/cmd_vel`,
  `/didier/vision/person_box`… La variable est posée par chaque docker-compose
  (`ROBOT_NAME=${ROBOT_NAME:-didier}`) ; robot, vision et télécommande d'un même
  Didier doivent porter le même nom. Restent globaux : `/clock`, `/tf`,
  `/tf_static`, `/rosout`, `/parameter_events`.
- **La CLI ne suit pas** : un nom relatif tapé dans `ros2 topic pub/echo` se
  résout à la racine. Toujours préfixer (`ros2 topic pub /didier/face …`) et
  lancer les `ros2 run` avec `--ros-args -r __ns:=/didier`. Les scripts CLI de
  `machines/<machine>/scripts/` et `machines/sim/` posent `NS="/${ROBOT_NAME:-didier}"` et préfixent tout.
- Vérif en sim (démarrer la sim avec `ROBOT_NAME=didier2`, puis sans ; épreuves dans le conteneur `monde`) :
  `docker exec didier-sim-monde bash /home/ros2_ws/validate-namespace.sh`
  — tout topic/nœud sous le namespace, twist_mux configuré, bridge relayé.
- ⚠️ **Vrai robot** : les topics roues ont changé de nom (namespace, pas le
  code) — **protocole caméra à rejouer** (§ « Protocole caméra de la chaîne roues » ci-dessous, C1 à C4
  aux faders de la télécommande neuve, roues hors sol) AVANT tout usage au sol. Validé en sim seulement au 04/11.

## Version déployée et catalogue publié (lot L1c, 04/11)
- Le robot publie, latchés, `catalogue` (ce qu'il sait jouer : faces, audios,
  animations, relais, lumières, visuels) et `deploy_sha` (sa version). Nœud
  `catalogue_node`, lancé par `robot_app.launch.py` (sur le Pi comme dans le conteneur `robot` de la sim).
- **Badge version** dans le bandeau de la console et de la page scène : `dev` en
  sim, sinon les 7 premiers caractères du sha. **`-dirty`** (badge orange) = l'arbre
  rsyncé n'était PAS un commit propre : le sha seul mentirait, il faut lire le
  `git status` du PC au moment du déploiement pour savoir ce qui tourne. Depuis L1e-4b
  (08/11), seuls les chemins DÉPLOYÉS comptent (`chemins_deployes` de `deploy/vars/main.yml` :
  `packages data machines deploy` depuis L1e-4c) — les journaux
  non suivis d'une fumée en cours ne salissent plus le sha (et depuis le 16/11 les journaux
  bruts de fumée ne sont plus du tout dans le dépôt).
  Pas de badge = le robot n'a rien publié (nœud absent, ancien déploiement).
- Tâche Ansible (rôle `synchronise`, machines `sha_deploye: true` du `machine.yml` — robot et
  sono depuis L3c, 29/11 ; robot seul avant) : écrit `conf/DEPLOY_SHA` au rsync. Les appareils du
  gabarit le lisent par `theatre_gabarit.noeud.lire_sha` (tuile « Appareils »).
  `conf/DEPLOY_SHA` est dans le `.gitignore` : il ne doit jamais exister côté PC (la
  sim afficherait un faux sha).
- Vérif en sim : `docker exec didier-sim-monde bash /home/ros2_ws/validate-catalogue.sh`
  (7 familles non vides, `playlists` comprise depuis L4a, sha `dev`, une séquence déposée apparaît en <= 5 s).
  À la main : `ros2 topic echo /didier/catalogue --once --qos-durability transient_local --field msg`.

## Édition des données à travers le robot (lot L1d, 12-13/11 — L1d-1 à L1d-5 faits)
- **Un seul écrivain** : `data_edit_node` (`didier_web`), toujours lancé (robot et sim),
  **désactivé par défaut** (`DATA_EDIT`) — il répond alors `edition_desactivee`. Sur le vrai
  robot, l'activer est une décision de David (après L1d-4 et une relecture adverse). Contrat,
  codes et ordre d'écriture : `docs/interfaces.md` § « Data editing through the robot ».
- **Retoucher une séquence, une expression, une lumière ou une brique (sim)** : sim lancée avec
  `DATA_EDIT=true FACE=true` ; publier sur `/didier/data_edit` un StringTime dont
  `msg` est `{"id", "kind", "mode": "create"|"replace", "name", "content", "base_sha256"?}` et
  lire le verdict sur `/didier/data_edit_result` (rclpy plutôt que la CLI, qui perd des messages ;
  modèle : `machines/sim/validate-data-edit.sh`). En `replace`, `base_sha256` = sha256 des octets
  du fichier (séquence, image) ou du JSON canonique de l'entrée. La retouche tombe dans `data/`
  du PC (`git diff` la montre), la sauvegarde dans `data/json/backup/<date>/` (non versionné),
  et le robot la rejoue **sans redémarrage** (rechargement à chaud sur verdict `ok`).
  **Rechargement déterministe (18/11)** : une commande arrivée APRÈS le verdict `ok` joue toujours
  la version écrite, même si le verdict n'est pas encore traité par le nœud. Au départ de chaque
  séquence, expression ou lumière, le robot compare la signature disque du fichier (inode,
  mtime_ns, taille ; data_edit_node écrit par `os.replace` avant de publier son verdict) à celle
  de sa dernière lecture, et relit si elle a changé. Une séquence créée mais pas encore au
  catalogue est trouvée par son nom de fichier (une seule correspondance sous `sequences/`). Les
  **images** restent relues sur verdict seulement. Pourquoi : fumée du 18/11, épreuve `edition` 3
  à 12/13 — le play était arrivé 1 ms avant le verdict, et l'ancienne séquence (cou 0,5) avait été
  jouée ; banc de 100 retouches sur sim épinglée : 5 versions périmées avant, 0 après.
- **Envoyer une image** : `kind: "image"`, `name: "mouth/<nom>"` ou `"eye/<nom>"`, `content` =
  les octets du PNG en base64 ; le robot juge (24x16 ou 8x8, RVB 8 bits, ≤ 16 384 octets) ; une
  image refusée l'est avec sa raison dans `detail`.
- **Roues** : une piste `wheels` est une donnée bornée par le contrat (consigne ≤ 0.89, tenue ≤ 60 s,
  durée ≤ 300 s, dernière image `[0, 0]`) ; le verdict d'une séquence à roues porte
  `roues_a_valider_en_sim` (voir « La porte sim » ci-dessous). Ces bornes n'autorisent aucun roulage
  au sol. **Constat mesuré le 12/11 (épreuve 7)** : en mode `cmd_vel`, une image roues tenue 1,6 s
  ne produit qu'UN `cmd_vel` non nul, coupé 0,41 s plus tard par `twist_deadman` — les pistes
  roues jouent des impulsions. Non corrigé (chemin roues intouché) ; à traiter avant le premier
  roulage au sol.
- **Épreuve sim** : `docker exec didier-sim-monde bash /home/ros2_ws/validate-data-edit.sh`
  (13 épreuves, la 13e = porte sim ; ≈ 50 s ; la chaîne roues tourne dans le conteneur `robot` depuis L2b ; restaure ce
  qu'elle touche dans `data/`, registre compris — code 1 si un résidu reste). Jouée aussi par la
  fumée (`ATTENDU_EDITION=13`).

### La porte sim : rejouer, valider les roues (lot L1d-2)
Rien de modifié n'atteint le vrai robot sans avoir été joué en sim. **Registre** :
`data/json/validations-sim.json` (versionné, part sur le Pi avec `data/`, ne s'écrit qu'en sim) —
un tampon `rejeu` par séquence, expression et lumière (empreinte de ce qui a été joué jusqu'au
bout), un tampon `roues` par piste roues (`origine_roues` : `sim` = vue à l'œil, `heritee` = sur
le robot avant L1d, jamais regardée en sim). **Ne jamais le retoucher à la main.**
- **Qui tamponne** : l'observateur `validation_sim_node` (`didier_web`), lancé par
  `complement_sim.launch.py` seul (conteneur `robot` de la sim, L2b ; refus hors domaine 43). Il regarde ce qui se joue, quel que soit le déclencheur (page,
  régisseur, script, `ros2 topic pub`) : séquence jouée jusqu'au bout (entre 0,95 × `duration` et
  `duration` + 5 s), sans ERROR au journal du robot, nœuds toujours là, et pour une piste roues
  chaque consigne demandée (`cmd_vel_anim`) ressortie du corps sûr (`cmd_vel_anim_sur`), comptée par sens de
  marche (une seule peut manquer par sens, jamais la seule : file de profondeur 1, T307), corps sûr jamais
  verrouillé, au moins un `cmd_vel` non nul si l'une est sortie (une télécommande de sim armée au centre masque
  la piste), puis `cmd_vel`
  nul de 1 à 2,5 s après la fin (chaîne roues lancée) ; expression / lumière tenue
  min(`duration`, 10 s) sans autre commande. Verdict sur `/didier/validation_sim`.
- **`recul_jamais_vu`** (T305) : le corps sûr ne voit pas derrière et retient les reculs (`bug1`,
  `moon-walk`). La piste est tamponnée quand même, mais l'avertissement est dit par la page (au rejeu et à
  la validation des roues), par `rejouer-modifiees.sh`, et gardé à côté du tampon
  (ajouté au prochain rejeu si la séquence était déjà tamponnée : le registre change alors sans retouche) : **ce recul n'a jamais été
  vu en sim**. Une avance ou une rotation retenue, elle, refuse le tampon.
- **Retouche à la main dans git, ou rapatriée du robot** : UNE commande, depuis le PC :
  `machines/sim/rejouer-modifiees.sh`. Elle démarre la sim sans écran si besoin (depuis CET arbre
  — elle refuse une sim lancée d'un autre arbre), lance la chaîne roues si elle manque, rejoue un
  par un ce qui a changé, affiche OK / KO, puis ce qui reste : `à rejouer` (KO à regarder) et
  `roues à valider`. La sim est laissée en marche (pour la page).
- **Valider une piste roues** (le seul geste à l'œil) : la regarder jouer en sim jusqu'au bout,
  puis publier `{"id", "name": "<dossier>/<nom>"}` sur `/didier/validation_sim_demande` — bouton
  « Valider les roues pour le robot » de la page scène (L1d-3). Refusé (`non_rejouee`) si la
  version actuelle n'a pas été jouée jusqu'au bout.
- **Où ça bloque** : `test_validations_sim.py` (suite du cœur, CI) est rouge tant qu'un élément
  de `data/` n'est pas rejoué ou qu'une piste roues n'est pas validée ; la garde Ansible (L1d-4)
  refusera le déploiement. Sur le robot, une piste roues non validée n'est PAS jouée (le reste de
  la séquence joue) : WARNING au journal et `{name, raison: "non_validee_sim"}` sur
  `roues_refusees` (paramètre `exiger_validation_roues` d'`animations_node`, levé en sim seule).
- **Liste à la main** : `PYTHONPATH=packages/theatre_contrats python3 -m theatre_contrats.donnees
  non-validees data` (code 1 si quelque chose attend).
- **Limites dites** : un nom de séquence présent dans deux dossiers (cas levé le 13/11 : `eternel-show/appel-eternel-life` renommé `appel-eternel-life-show`) n'est
  jamais tamponné (`homonyme`) — `animation_state` ne dit pas lequel a joué ; les erreurs de
  `leds_sim_node` (qui journalise par `/rosout`, pas dans `robot.log`) ne sont pas vues.

- **Piège** : un script de vérification monté en fichier seul (`validate-*.sh`) ne suit pas une
  édition qui REMPLACE le fichier (sed -i, la plupart des éditeurs) — le conteneur garde l'ancien
  inode. Recréer le conteneur, ou `docker cp` le script dans `/tmp` pour itérer.

### L'éditeur de la page scène (lot L1d-3, 13/11)
L'outil de **réglage** (pas l'éditeur final) : texte JSON + Envoyer + verdict, envoi d'image,
Rejouer, validation des roues. Il n'existe que si le pont relaie les retouches (drapeau
`DATA_EDIT=true`, le même que l'écrivain) ; sinon le panneau n'apparaît pas.
- **Ouvrir** : sim lancée avec `DATA_EDIT=true FACE=true` (pont web, animations et chaîne roues
  tournent d'office depuis L2b), http://localhost:8765/scene, prendre la main, puis
  **« Éditer les données »** en bas de la colonne de droite (il prend la place du fil de
  conversation ; STOP reste au centre).
- **Retoucher une séquence, une expression, une lumière ou une brique** : choisir la famille, un
  élément de la liste, **Charger** (le JSON arrive dans la zone de texte, le nom dans le champ),
  modifier, **Envoyer**. Même nom que celui chargé = remplacement (avec le sha chargé : si le
  robot a changé entre-temps, refus `conflit`, recharger) ; autre nom = création (séquence :
  `dossier/nom`, dossier existant). La ligne de verdict dit le code du robot (`ok`, `contrat`,
  `cle_inconnue`…), ses détails et ses avertissements, en vert ou en rouge ; « pas de réponse du
  robot » au bout de 5 s. Un JSON illisible est signalé tout de suite et **rien n'est envoyé**.
- **Rejouer** : joue l'élément nommé (`animation` avec le nom nu pour une séquence, `face`,
  `robot_lights` ; rien pour une brique — rejouer une lumière qui la chaîne). Jouée jusqu'au
  bout, la séquence est tamponnée par l'observateur : « porte sim : tamponnee » s'affiche et la
  liste passe à « rejouée ».
- **États (sim seulement)** : chaque nom porte « rejouée » / « à rejouer », et pour une piste
  roues « roues à valider » ou « roues héritées ». **Valider les roues pour le robot** n'apparaît
  que pour une séquence rejouée dont la piste roues attend ; un clic = tampon `roues` au registre.
- **Envoyer une image du visage** : choisir un PNG (fabriqué ailleurs : pas d'outil de dessin), la
  zone (bouche 24×16, œil 8×8), un nom, **Envoyer l'image** ; l'aperçu agrandi montre chaque pixel.
  La page ne juge rien : le robot refuse avec sa raison (taille, format, poids). Une image du même
  nom est remplacée. Pour la voir : une expression qui la cite, puis Rejouer.
- **Après une séance de réglage** : `git diff data/` montre les retouches, `git status` les
  créations ; commiter AVEC `data/json/validations-sim.json` (les tampons posés). Les sauvegardes
  et le journal des éditions sont dans `data/json/backup/` (non versionné).
- **Sur le vrai robot** : panneau absent tant que `edition_donnees` est faux (décision de David) ;
  activé, pas d'états ni de bouton de validation (la porte sim n'existe qu'en domaine 43).
- **Détails** : protocole dans `docs/interfaces.md` § « API web » (types `data_edit`,
  `valider_roues`, `GET /api/data`) ; vérifié dans un navigateur sur la sim le 13/11 (création,
  retouche, Rejouer tamponné, JSON illisible, refus de contrat, roues validées, PNG refusé puis
  accepté et affiché par `face_sim`, panneau absent drapeau OFF).

### Rapatrier avant de déployer (lot L1d-4, 13/11)
Une retouche faite SUR le robot (édition activée) n'existe que sur le Pi : le déploiement suivant
l'écraserait. Chaque écriture y laisse une ligne au journal `json/backup/EDITIONS-EN-ATTENTE.jsonl`.
- **Le déploiement refuse** tant que ce journal n'est pas vide (« N édition(s) non rapatriée(s) »),
  et `./ecart-pi.sh robot` est rouge (volet c). Alors, depuis `deploy/` :
  ```bash
  ansible-playbook -i hosts rapatrier-editions.yml -e target_group=robot
  # depuis un worktree sans .venv : -e python_tests=<checkout principal>/.venv/bin/python
  ```
  Il ramène dans `data/` du PC chaque séquence et image retouchée, et pour `expressions.json`,
  `robot_lights.json`, `lights_base.json` SEULEMENT les entrées retouchées (une entrée commitée
  sur le PC et pas encore déployée n'est pas écrasée). Il refuse sans rien copier si un fichier
  visé a une modification locale non commitée. Il lance les tests de `data/` : rouges, `data/` est
  remis tel qu'il était et le journal reste en attente. Verts : copie de chaque élément et archive
  du journal dans `json/backup/<date>/` du Pi, puis `git status` et ce qui reste à rejouer.
  **Il ne commite pas.**
- **Ensuite** : relire `git diff data/`, `machines/sim/rejouer-modifiees.sh` (la seconde garde
  refuse sinon, sans échappatoire), valider à l'œil les pistes roues touchées, commiter avec
  `data/json/validations-sim.json`, déployer.
- **Écraser quand même** (retouches d'essai) : `deploy-pios.yml -e ecraser_editions=true` — le
  journal est archivé en `json/backup/<date>/EDITIONS-ecrasees-<HHMMSS>.jsonl`, les sauvegardes
  restent sur le Pi.
- **Activer l'édition sur le robot** : `edition_donnees: false` dans `machines/robot/machine.yml`
  (décision de David) ; essai ponctuel `deploy-pios.yml -e edition_donnees=true`, puis
  redéploiement par défaut. Un `docker compose up` lancé à la main la remet à faux.
- **Limite** : une image CRÉÉE sur le robot fait rougir `test_visuels_png.py` (il grave le compte
  des images) — le rapatriement la refuse tant que ce compte n'est pas revu (relevé au L1d-4).

## Premier déploiement d'une branche sur les Pi hors robot (vécu le 2026-11-04, L1b+L1c)

> Historique. Depuis le 07/11, tous les gestes ci-dessous (`-e …`, `chown`, sentinelle,
> recréation) sont faits par le playbook : voir « Déployer / réinstaller un Pi » en tête.

- Déployer une BRANCHE sans la fusionner : Ansible rsync l'arbre de travail du checkout
  pointé par `local_projects_dir`. Depuis une copie de travail git (worktree) :
  `ansible-playbook deploy-pios.yml -i hosts -e target_group=robot -e local_projects_dir=<worktree>/legacy
  -e packages_dir=<worktree>/packages -e ansible_host=192.168.1.162` (mDNS cassé côté PC :
  passer l'IP ; clé `~/.ssh/keys/didier`). Le sha écrit dans `conf/DEPLOY_SHA` est celui du
  worktree, suffixé `-dirty` si l'arbre diffère du commit.
- ⚠️ **Droits sur un Pi réinstallé** : Docker crée en ROOT les dossiers de montage absents au
  premier `compose up` (`json/`, `medias/`, `robot/`) ; le rsync suivant,
  en `pi`, échoue en code 23 (« Permission denied »). Remède avant tout déploiement :
  `sudo chown -R pi:pi ~/ros2_ws/src` (le conteneur tourne en root, il lit tout).
  À ajouter au playbook d'installation (pas fait).
- ⚠️ **`docker restart` ne relit PAS le compose** : si le déploiement change les volumes ou
  l'environnement (L1a : montage `theatre_contrats` ; L1b : `ROBOT_NAME`), il faut RECRÉER
  le conteneur : `cd ~/ros2_ws/src/<projet>/conf/docker/arm && sudo docker compose -f
  docker-compose-arm.yml up -d` (avec la sentinelle de build posée). Vécu sur le Pi vision :
  après `restart`, colcon n'a compilé que 2 packages et les nœuds sont tombés sur
  `No module named 'theatre_contrats'`.
- ⚠️ `ros2 topic echo --once` sur un topic latché rend souvent VIDE sur le Pi (piège CLI
  connu) : utiliser `--spin-time 6` sans `--once`, ou `curl localhost:8765/api/catalog`.
- Résultat du 04/11 (Pi 4 à 192.168.1.162 en filaire, Pi 5 vision à .151, tous deux HORS
  robot, aucun actionneur) : 16 nœuds sous `/didier/`, `deploy_sha` = sha de la branche,
  catalogue 6 familles via HTTP, twist_mux chargé (remote 100, anim 10, verrou `e_stop` 255,
  `use_stamped` false) et abonné à `/didier/e_stop`, seuls `/rosout` et `/parameter_events`
  hors namespace, `/didier/vision/status` publié par le Pi 5 et vu du Pi 4. `relays_node`
  sans PCF8574 et `person_tracker` sans webcam : attendus hors robot.

## Déploiement de main (L1e-1/2/3a) sur les deux Pi hors robot — 2026-11-07

Pi 4 robot de rechange (4 Go Rev 1.5, série 10000000bec1ed98, carte SD du robot) en 192.168.1.131
**sur le switch** (sur la box il n'était même pas vu en ARP), Pi 5 vision en .151. Aucun
périphérique I²C : aucun actionneur. Séquence : `chown -R pi:pi ~/ros2_ws/src` sur les deux,
`ansible-playbook deploy-pios.yml -e target_group=… -e ansible_host=…`, puis `docker compose up -d`
(recréation, pas restart). Résultat : nettoyage `packages_retires` et `chemins_retires_lib` effectif
(6 anciens `robot_*` et la lib embarquée effacés de src/build/install), 13 packages compilés côté
robot et 4 côté vision, `restarts=0` ; 16 nœuds sous `/didier/`, seuls `/rosout` et
`/parameter_events` hors namespace ; mux : remote 100, anim 10, verrou e_stop 255 ; `deploy_sha` =
`de0ca88…-dirty` (la sentinelle vision posée pendant le rsync, le suffixe dit vrai) ; catalogue 6
familles ; lib importée depuis `install/dadou_utils_ros` sur les deux Pi. Images ARM : ce sont
celles du 04/11, le code est monté ; aucune reconstruction n'a été nécessaire.

## Déploiement de 3b (`theatre_interfaces`) sur les deux Pi hors robot — 2026-11-07 au soir

Même séquence que le matin, plus trois leçons (toutes à intégrer au playbook, voir
`docs/ansible-ecarts.md` à la racine) :
- `hosts` ne donne ni utilisateur ni clé pour robot/vision : `-e ansible_user=pi --private-key
  ~/.ssh/keys/didier`.
- `chemins_retires_lib` efface `build/` et `install/` de robot ET vision à CHAQUE passage : la
  sentinelle est donc obligatoire à chaque déploiement, et son nom diffère — robot
  `src/robot/robot/change`, vision `src/vision/vision/CHANGE` (majuscules). Sans elle, la vision
  est morte au démarrage (`Package 'vision' not found`).
- L'image ARM du robot (04/11) précédait le renommage L1e-2 : elle COPIAIT encore les anciens
  `robot_*` dans `src/`, compilés à côté des `didier_*` (déjà vrai au déploiement du matin, passé
  inaperçu). Remède : `sudo docker compose -f docker-compose-arm.yml build` sur le Pi (≈ 25 min),
  puis rejouer le playbook (`packages_retires` nettoie `build/`/`install/` de l'hôte), sentinelle,
  `up -d --force-recreate`. Contrôle : `ls /home/ros2_ws/src /home/ros2_ws/install` dans le
  conteneur ne montre aucun `robot_*` (seul `robot` = le cœur, jusqu'à 3c).

Résultat : robot 10 packages compilés, 17 nœuds sous `/didier/` (vision comprise), seuls
`/rosout` et `/parameter_events` hors namespace, mux remote 100 + verrou e_stop 255, catalogue 6
familles, `deploy_sha` = `143ff37…-dirty` (un fichier non commité dans l'arbre, le suffixe dit
vrai), `restarts=0` ; vision 4 packages (`dadou_utils_ros`, `theatre_contrats`,
`theatre_interfaces`, `vision`), `vision_status` vu du robot. Secrets de la vision sauvegardés
sur le PC dans `~/.config/didier/` (ils n'existaient que sur le Pi).

## Réinstallation d'un Pi vierge (vécu le 2026-11-04)

> Historique : la procédure actuelle est « Déployer / réinstaller un Pi » en tête de fichier.
- `ansible-playbook -i hosts install-pios-lite.yml -e target_group=robot` depuis
  `dadou_utils_ros/ansible`, puis retirer l'ancienne empreinte SSH de `robot.local`.
- ⚠️ Le service tire `dadouuu/dadou-robot-arm:latest` du Hub : image Humble de 2024, inutilisable.
  Construire ensuite sur le Pi : `~/scripts/compose-up-pi.sh build` (environ 35 min), puis
  `sudo` pour créer `robot/change` (fichier root) si la compilation doit être relancée.
- Avant de remettre le Pi sur le robot : fiches servos débranchées, moteurs de roues coupés.

## Tests hôte de la lib partagée `dadou_utils_ros` (lot L1e-3a, 07/11)

La lib est un package de `packages/` (plus de symlink dans les dépôts legacy) ; ses tests
et son `conftest.py` sont dans `packages/dadou_utils_ros/test/`. Depuis la racine du
mono-dépôt, avec le venv du robot :

```bash
cd packages/dadou_utils_ros && ../../.venv/bin/python -m pytest -q -o addopts=
```

Les `conftest.py` des dépôts legacy (vision, télécommande), de `packages/didier_core/test/` (le
cœur, depuis L1e-3c) et de `packages/didier_jeu` y ajoutent
`packages/dadou_utils_ros` au `sys.path` : pour vérifier que c'est bien CETTE copie qui est
importée, `python -c 'import conftest, dadou_utils_ros; print(dadou_utils_ros.__file__)'`
depuis chaque dépôt doit afficher `packages/dadou_utils_ros/dadou_utils_ros/__init__.py`.
Au déploiement, Ansible efface les anciennes copies `src/{robot,vision,controller}/dadou_utils_ros`
(liste gravée `chemins_retires_lib`) ; si un Pi garde un `build/` ou `install/` d'avant, un
`colcon build` complet les reconstruit.

## Messages ROS : `theatre_interfaces` (lot L1e-3b, 07/11)

Le package des messages s'appelle `theatre_interfaces` (ex `robot_interfaces`, renommé en
L1e-3b ; `StringTime` et les autres noms de messages sont inchangés). En CLI :
`ros2 topic pub --once /didier/face theatre_interfaces/msg/StringTime "{msg: '\"calib\"'}"`.
Au déploiement, Ansible efface `src/`, `build/` et `install/robot_interfaces` des Pi
(`packages_retires`) avant de pousser `src/theatre_interfaces` ; les compose ARM montent
un nouveau dossier : **recréer** le conteneur (`docker compose up -d`, pas `restart`) avec la
sentinelle de build posée, sinon `theatre_interfaces` est absent du conteneur et les nœuds
tombent à l'import (même piège que `theatre_contrats` au 04/11 ; pas encore vécu ici).
Tests hôte : les modules ROS sont factices (`sys.modules["theatre_interfaces.msg"]`), rien
à installer ; le garde-fou `test_arborescence.py` rougit si un fichier de code ou de conf
cite encore l'ancien nom.

## La vision `didier_vision` (lot L1e-3d, 08/11)

L'ex-package `vision` est `packages/didier_vision/` (code `didier_vision/`, tests `test/`,
launch `launch/vision.launch.py`, outil `tools/banc_s4_0.py` — ex-`banc_bouche.py`, parti au lot S4-a) ; exécutables,
nœuds et topics inchangés. Sa conf (ex `conf/` et `mediamtx/`) est `machines/vision/` depuis
L1e-4c (copiée dans `src/vision/conf/` du Pi) ; `DIDIER_VISION_DATA_DIR` des tests hôte vise
toujours `legacy/dadou_vision_ros/` (`db/`, `medias/` d'exécution, non suivis). Il exige SON venv (le venv robot n'a pas `sqlobject`) :

```bash
cd packages/didier_vision && .venv/bin/python -m pytest -q -o addopts=
```

Banc PC : `cd machines/sim && docker compose build vision` (le Dockerfile du Pi 5,
`machines/vision/docker/Dockerfile`, contextes nommés — L2a) ; depuis L2b la vision du PC est le
service `vision` de la sim (`build/` et `install/` non persistés : colcon à chaque `up`).

## Fournisseur LLM de la tête : Anthropic en direct, OpenRouter en secours (16/11)

Décision de David (16/11) : la bouche (`chat_node`, `StreamingBrain`) et le metteur en scène
intérieur (`reflection_node`, `Reflector`) parlent **directement à l'API Anthropic** avec la clé de
David (crédit prépayé) pour les modèles Claude ; OpenRouter reste le **secours automatique** et le
fournisseur de ce qu'Anthropic ne fait pas (STT Voxtral, modèles non Claude). Code :
`packages/didier_vision/didier_vision/ai/llm_providers.py` (SDK officiel `anthropic>=2.9,<3`, dans
`machines/vision/requirements.txt` et les exigences de test de la vision).

- **Choix** : `vision_config.config["chat_llm_provider"]` = `auto` (défaut) — Anthropic si la clé
  est montée ET que le modèle est un Claude connu, sinon OpenRouter (comportement d'avant, sans
  clé rien ne change) ; `anthropic` / `openrouter` forcent. Surcharge par
  `CHAT_LLM_FOURNISSEUR=auto|anthropic|openrouter` (liste fermée ; `anthropic` sans clé = échec de
  démarrage explicite). Vaut pour la bouche ET la réflexion.
- **Modèles** : la config garde les noms OpenRouter ; table `ANTHROPIC_MODEL_IDS` vérifiée dans la
  doc officielle et par `models.retrieve` le 16/11 : `anthropic/claude-haiku-5.5` →
  **`claude-haiku-5-5`**, `anthropic/claude-sonnet-5.5` → `claude-sonnet-5-5` (sans suffixe de date).
- **Réflexion coupée** (panne « Didier muet » du 22/10) : `chat_llm_extra_body`
  `{"reasoning": {"enabled": false}}` devient `thinking: {"type": "disabled"}` (Haiku 5.5) ou
  `between_tools` (Sonnet 5.5, qui refuse `disabled`) ; `effort` medium de la réflexion →
  `thinking adaptive` + `output_config.effort` medium. Un seul réglage, traduit par fournisseur.
- **Bouche en Sonnet 5.5 depuis le 30/12** (Haiku : `CHAT_LLM_MODEL=anthropic/claude-haiku-5.5`). Le texte
  fixe est mis en cache, par OpenRouter aussi : environ 0,005 $ la réplique, contre 0,011 $ sans cache.
- **La bouche voit** (`chat_use_image`) : la dernière image de `camera/image_raw/compressed`, si elle a moins de
  3 s, est jointe à chaque réponse et jamais gardée dans l'historique. Sans image, elle parle avec le tableau des
  objets seul, comme avant.
- **Lubies du soir** : au démarrage et à chaque changement de personnalité, l'IA en invente dix, trois sont tirées
  au sort (journal : `lubies du soir`) et rappelées à la bouche une réplique sur quatre. Consigne :
  `packages/didier_vision/didier_vision/textes/lubies.md`.
- **Secours** : bascule sur OpenRouter AVANT le premier mot seulement (après, des mots sont déjà
  partis), sur réseau/délai (15 s pour la bouche, 40 s pour la réflexion, 0 nouvelle tentative
  côté Anthropic), 429, 5xx, clé refusée (401/403), compte suspendu ou **crédit épuisé** ; une
  autre 400/404 (requête fausse) remonte. Journal : `LLM anthropic (claude-haiku-5-5) en échec :
  APIConnectionError — bascule de secours sur openrouter (…)` — classe et code HTTP seulement,
  jamais le corps ni la clé (test au vrai client, journaux du SDK en débogage compris).
  **Crédit épuisé (T140)** : le 400 « credit balance » est journalisé UNE fois en WARNING
  (`crédit Anthropic épuisé`), puis les appels (bouche et réflexion, état commun au processus)
  vont directement à OpenRouter pendant 15 min (`DELAI_CREDIT_EPUISE_S`) ; ensuite un seul essai
  Anthropic : réussi = retour normal (INFO), échec pour crédit = nouveau délai. Les 429/5xx/réseau
  restent décidés par appel ; sans secours configuré, rien ne change.
- **Où on le voit** : ligne `chat démarré (… llm=anthropic:claude-haiku-5-5 puis
  openrouter:anthropic/claude-haiku-5.5 …)`, page scène (chaîne `chat_audio_chain` :
  « claude-haiku-5-5 (Anthropic, secours OpenRouter) »), `reflection prêt : … fournisseur=…`.
- **Clé** : source UNIQUE `~/.config/didier/secrets.env` du PC (`ANTHROPIC_API_KEY=…`, hors
  dépôt, 600 ; modèle versionné `machines/vision/secrets.env.example`). Le conteneur la lit dans
  `/run/secrets/didier.env` (`DIDIER_SECRETS_ENV` pour un autre chemin), monté en lecture seule :
  Pi vision = rôle `secrets` vers `~/.config/didier/secrets.env` (HORS de `ros2_ws` : hors de tout
  contexte de build et du rsync ; verrou (c) du rôle `conteneur` étendu : le chemin monté est
  cherché dans l'image) ; sim = surcouches `docker-compose.tete.yml` et `docker-compose.banc.yml`.
  `openrouter_key` (`conf/secret`) reste exigée au démarrage du chat (secours + STT).
  ⚠️ Le rôle `secrets` copie le fichier ENTIER : toute clé ajoutée plus tard à
  `~/.config/didier/secrets.env` partirait aussi sur le Pi vision (au 17/11 il ne porte que
  `ANTHROPIC_API_KEY`).
- **Pi vision : PAS ENCORE DÉPLOYÉ (17/11)**. Le déploiement (`deploy-pios.yml -e
  target_group=vision`, puis `./ecart-pi.sh vision`) doit apporter : (1) le secret
  `~/.config/didier/secrets.env` (0600, rôle `secrets`, entrée de `machines/vision/machine.yml`) ;
  (2) l'image vision reconstruite avec `anthropic>=2.9,<3` (`machines/vision/requirements.txt` :
  le rôle `conteneur` vide build/install quand l'image change) ; (3) le compose ARM qui monte le
  secret sur `/run/secrets/didier.env` (recréer le conteneur, pas `restart`) ; (4) le verrou (c)
  étendu (champ `image`), qui doit trouver l'image SANS `/run/secrets/didier.env`. À vérifier
  ensuite : ligne `chat démarré (… llm=anthropic:claude-haiku-5-5 puis openrouter:…)` dans le
  journal du conteneur, page scène « Anthropic, secours OpenRouter », `ecart-pi.sh vision` vert.
- **Latence mesurée** (16/11, ex-`tools/banc_bouche.py` — protocole GESTE, parti au lot S4-a ; la mesure
  de la forme à outils est celle du banc S4-0, `tools/banc_s4_0.py`, étude S4 §3.4 —, persona
  bougon, 15 scénarios × 2, Haiku 5.5, hors conteneur) : premier mot médian **0,62 s** (max 1,74 s)
  par OpenRouter, **0,53 s** (max 0,59 s) en direct ; mêmes gestes 27/30, JSON 30/30.
  Hors conteneur : `PYTHONPATH=packages/didier_vision:packages/dadou_utils_ros:packages/theatre_contrats`,
  `DIDIER_VISION_DATA_DIR` (un dossier dont `conf/secret` porte `openrouter_key`),
  `DIDIER_SECRETS_ENV=~/.config/didier/secrets.env`.
- **Coût** : ≈ 3 900 jetons d'entrée par réplique (persona + gestes + objets), soit ≈ 0,0004 $ la
  réplique au tarif Haiku 5.5 lu le 16/11 (0,10 $ / 0,50 $ par million, entrée / sortie).

## Le cœur `didier_core` (lot L1e-3c, 07/11)

L'ex-package `robot` est `packages/didier_core/` (code `didier_core/`, tests `test/`) ;
exécutables, nœuds et topics inchangés. Tests hôte, depuis la racine du mono-dépôt :

```bash
cd packages/didier_core && ../../.venv/bin/python -m pytest -q -o addopts=
```

(il n'y a plus de tests ni de `conftest.py` à la racine de `legacy/dadou_robot_ros/`). Les
DONNÉES `json/`, `medias/`, `db/` sont dans `data/` à la racine du mono-dépôt depuis L1e-4b
(08/11, voir « Données du robot » ci-dessous), `conf/` reste dans `legacy/dadou_robot_ros/` ;
tout est sous `/home/ros2_ws/src/robot/` sur le Pi et dans les conteneurs ; `robot_config.py` en
lit la racine dans `DIDIER_DATA_DIR` (posée par les compose, et par le `conftest.py` vers `data/`). En CLI :
`ros2 run didier_core gaze_follower --ros-args -r __ns:=/didier`. Sentinelle de build :
`src/didier_core/change` (sur le PC `packages/didier_core/change`, gitignorée ; `make build` de
`conf/Makefile` la pose). Au déploiement, Ansible efface l'ancienne forme (`src/robot/robot`,
`src/robot/{setup.py,package.xml,setup.cfg,resource,test}`, `build/robot`, `install/robot` —
liste gravée `chemins_retires_robot`, seulement si présente) AVANT de pousser `src/didier_core`.
⚠️ L'image ARM COPIE le code : après ce lot, la reconstruire sur le Pi
(`sudo docker compose -f docker-compose-arm.yml build`) puis la pousser sur le Hub. Contrôle
dans le conteneur : `ls /home/ros2_ws/src /home/ros2_ws/install` ne montre plus aucun `robot`.

## Données du robot : `data/` (lot L1e-4b, 08/11)

`data/{json,medias,db}` à la racine du mono-dépôt (ex-`legacy/dadou_robot_ros/{json,medias,db}`,
déplacés tels quels ; voir `data/README.md`). **Rien ne change sur le Pi ni dans les conteneurs** :
`~/ros2_ws/src/robot/{json,medias,db,conf}`, `DIDIER_DATA_DIR=/home/ros2_ws/src/robot/`.

- **Ansible** (rôle `synchronise`) : la machine robot (variable `donnees_dir` de
  `machines/robot/machine.yml`) ne reçoit plus le projet `legacy/dadou_robot_ros/` entier, mais
  des copies explicites : `data/{json,medias,db}` → `src/robot/{json,medias,db}` et sa conf
  (`machines/robot/` depuis L1e-4c) → `src/robot/conf/`. Les anciens déchets (docs 139 Mo, essais, firmware,
  `CLAUDE.md`, réglages d'éditeur, `launch.txt`…) sont effacés du Pi s'ils y sont encore (liste
  `chemins_retires_legacy_robot`). Depuis L1e-4c la vision ne reçoit plus que `machines/vision/`
  (déchets de son ancienne copie « projet » : `chemins_retires_legacy_vision`).
- **Compose et images** : la sim (`machines/sim/docker-compose.yml` depuis L2b, services `robot` et
  `monde`) monte `../../data/{json,medias}` et copie
  par un contexte nommé `data` (`COPY --from=data json/ …`). Le compose ARM tourne SUR LE PI :
  `data: ../../..` (= `src/robot/`, où Ansible a posé les données), montages `../../../json`
  inchangés. ⚠️ Après ce lot, l'image ARM du robot a été reconstruite sur le Pi puis poussée.
- **Tests hôte** : `DIDIER_DATA_DIR` → `data/` (conftest du cœur) ; jeu et télécommande lisent
  `data/json`. Éditer une séquence pour la sim = éditer `data/json/sequences/…` (monté).

## Audios privés — les sons hors du dépôt public (14/11)

Décision de David du 13/11 : aucun fichier sonore dans ce dépôt public (des chansons du commerce y
étaient). Historique git non réécrit.

- **Où ils sont** : `~/Nextcloud/dev/didier/medias-prives/audios/` (variable
  `DIDIER_MEDIAS_PRIVES` pour une autre racine), hors git, synchronisé par Nextcloud, même
  arborescence que l'ancien `data/medias/audios/` (254 audios au 14/11, 257 au 22/11, **238 au
  29/11, 265 au 26/12, 267 au 27/12**). Le dépôt n'en garde que le manifeste `data/json/audios-prives.json` (chemin, sha256,
  taille, durée des wav) ; `data/medias/audios/` est ignoré par git, sauf son README.
- **Archives** : un audio retiré est DÉPLACÉ (jamais effacé) sous
  `~/Nextcloud/dev/didier/medias-prives/archives/audios-retires-<date>/`, même arborescence. Le
  29/11 (ménage demandé par David) : `audios-retires-2026-11-29/` reçoit les 19 audios retirés,
  soit tout `random/` (10, avec les 8 séquences qui les jouaient), tout `song/` (6), la copie
  Nextcloud `didier20/.attachments.372811/`, l'enregistrement brut `eternel-short/voice_0435…` et
  le doublon `effects/applause.wav` (le `.mp3` reste).
- **Sim** : `machines/sim/docker-compose.yml` monte le dossier privé en lecture seule sur
  `/home/ros2_ws/src/robot/medias/audios` des conteneurs `monde` et `robot`. Dossier absent : Docker
  le crée vide et `monde/entree.sh` affiche « AVERTISSEMENT audios privés » en tête du journal de
  `monde`. Depuis L2b `audio_node` tourne dans le conteneur `robot` (vrai bringup, sans carte son :
  aucun son joué) ; l'écrivain des données y juge les séquences à audio contre ce dossier.
- **Pi robot et Pi sono** (machines `audios_prives: true`, L3c du 29/11 ; robot seul avant) :
  Ansible (rôle `synchronise`) vérifie le dossier privé contre le manifeste, le copie dans
  `src/<projet>/medias/audios/` (robot : chemin inchangé), relit les sha sur le Pi ; la sono, sans
  `data/`, reçoit aussi le manifeste dans `src/sono/medias/audios-prives.json`. `ecart-pi.sh
  robot|sono`, volet (d). Détail : `docs/ansible-ecarts.md`.
- **Tests** : un audio cité par une séquence doit être au manifeste ; dossier privé présent (PC de
  David) : présent aussi, avec son sha. La CI GitHub (sans dossier privé) ne juge que
  l'inscription. Simuler la CI : `DIDIER_MEDIAS_PRIVES=/nulle-part` devant la commande de la suite.
  `test_audios_prives.py` rougit si un fichier du manifeste entre dans l'arbre git, même renommé.

**Ajouter (ou remplacer, retirer) un audio** :

```bash
cp mon-son.mp3 ~/Nextcloud/dev/didier/medias-prives/audios/speak/   # jamais dans le dépôt
PYTHONPATH=packages/theatre_contrats python3 -m theatre_contrats.donnees manifeste-audios data
PYTHONPATH=packages/theatre_contrats python3 -m theatre_contrats.donnees verifier-audios data   # 0 faute
# puis regraver le nombre de test_le_manifeste_porte_les_267_audios (test_audios_prives.py)
# et celui de test_manifeste_du_depot_lu (sono_core/test/test_reglages.py),
# citer l'audio (speak/mon-son.mp3) dans la séquence, commiter le manifeste ; déployer le robot.
```

Autre machine de David : attendre que Nextcloud ait synchronisé `medias-prives/` avant une sim
ou un déploiement (le rôle refuse un dossier privé incomplet).

## Venvs et commandes de test (lot L1e-4e, 11/11)

Deux venvs gitignorés, à créer une fois (`uv`, Python 3.12) :

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements-test.txt
uv venv --python 3.12 packages/didier_vision/.venv && \
  uv pip install --python packages/didier_vision/.venv/bin/python -r packages/didier_vision/requirements-test.txt
```

Les quinze suites (depuis la racine du dépôt ; la vue d'architecture depuis le 29/11 ; `didier_perception` depuis le lot O0 et `didier_corps_sur` depuis A0-3, 18-19/11 ; `theatre_gabarit` (L3a) et `sono_core` (L3b) depuis le 28/11 ; `telecommande_core` (L4a) depuis le 29/11 ; `didier_drive` (L5-1) depuis le 01/12 ; `didier_web` (L5-4a) et `didier_rehearsal` (L5-4b) depuis le 05/12 ; `-o addopts=` neutralise le `-q` des `pytest.ini`) :

```bash
R=$PWD
(cd packages/didier_core       && $R/.venv/bin/python -m pytest -q -o addopts=)   # cœur + arborescence + liens Markdown
(cd packages/dadou_utils_ros   && $R/.venv/bin/python -m pytest -q -o addopts=)
(cd packages/didier_jeu        && $R/.venv/bin/python -m pytest -q -o addopts=)
(cd packages/theatre_contrats  && $R/.venv/bin/python -m pytest -q -o addopts=)
(cd packages/didier_perception && $R/.venv/bin/python -m pytest -q -o addopts=)   # tableau des objets (O0)
(cd packages/didier_corps_sur  && $R/.venv/bin/python -m pytest -q -o addopts=)   # corps sûr (A0) : logique, moteur, contrat du nœud, horloges (L5-1)
(cd packages/didier_drive      && $R/.venv/bin/python -m pytest -q -o addopts=)   # chaîne roues (L5-1) : deadman, pont, twist_mux, nœuds sous rclpy factice
(cd packages/didier_web        && $R/.venv/bin/python -m pytest -q -o addopts=)   # pont web, catalogue, édition des données, panneaux (L5-4)
(cd packages/didier_rehearsal  && $R/.venv/bin/python -m pytest -q -o addopts=)   # salle de répétition (L5-4b) : régisseur, suiveur de route, « aller voir », relais de pannes
(cd packages/theatre_gabarit   && $R/.venv/bin/python -m pytest -q -o addopts=)   # gabarit d'appareil (L3a)
(cd packages/sono_core         && $R/.venv/bin/python -m pytest -q -o addopts=)   # la sono (L3b) : logique, pilotes, contrat du nœud
(cd tests/architecture         && $R/.venv/bin/python -m pytest -q -o addopts=)   # vue d'architecture : carte, package.xml, cliquets
(cd packages/telecommande_core && $R/.venv/bin/python -m pytest -q -o addopts=)   # la télécommande (L4) : logique, chemin roues, rendu au pixel près, pilotes, « Éteindre »
(cd packages/didier_vision     && $R/packages/didier_vision/.venv/bin/python -m pytest -q -o addopts=)
```

La vision a son venv à part (`sqlobject`, `numpy<2`). Ses tests posent `DIDIER_VISION_DATA_DIR`
sur un dossier temporaire jetable (la vision n'a aucune donnée suivie). Le test
`test_liens_markdown.py` échoue sur tout lien Markdown relatif mort du dépôt : après avoir déplacé
une page, corriger les liens, pas le test.

## CI à la racine — les tests unitaires à chaque poussée (11/11)

`.github/workflows/tests.yml` (racine du mono-dépôt) rejoue sur GitHub, à chaque poussée et
chaque demande de fusion, quatorze suites « hôte » : `didier_core`, `dadou_utils_ros`,
`didier_jeu`, `theatre_contrats`, `didier_perception` (O0, 18/11), `didier_corps_sur` (A0, 19/11), `didier_drive` (L5-1, 01/12), `didier_web` (L5-4a, 05/12), `didier_rehearsal` (L5-4b, 05/12), `theatre_gabarit` et `sono_core` (L3, 28/11), `telecommande_core` (L4a, 29/11), `didier_vision` et `architecture` (`tests/architecture`, 29/11) ;
celle de l'ancienne télécommande est partie avec elle (L4d-1c c-3). Ubuntu 24.04, Python 3.12, aucun ROS (modules factices), `requirements-test.txt` de la racine
(la vision : celui de son package), la commande de la section précédente : `python -m pytest -q -o addopts=` depuis le dossier de la suite.
Pas de build colcon ni de sim : la fumée nocturne s'en charge.

- Voir le résultat : `gh run list --workflow tests --limit 5`, puis `gh run view <id> --log-failed`.
- Ajouter une suite : une entrée dans `matrix.include` (dossier + fichier d'exigences).
- Rejouer comme la CI, hors de l'arbre de travail : `git archive HEAD | tar -x -C /tmp/x`,
  un venv neuf, `pip install -r <exigences>`. ⚠️ Dans une telle copie,
  `test_arborescence.py` et `test_liens_markdown.py` rougissent sur l'absence de `.git` : attendu, GitHub en a un.
- Les anciens `legacy/*/.github/workflows/tests.yml` sont supprimés : GitHub ne lit que la
  racine, ils ne tournaient plus depuis le lot L0 (02/11).

## Mutation du code de sécurité (T60, étape 1, 06/12)

Un test affaibli après coup ne se voit pas : les mutants (casser une ligne exprès, un test doit
rougir) n'étaient faits qu'à la main, à l'écriture d'un lot. `tests/mutation/mutation_securite.py`
les rejoue avec `mutmut` (2.5.1, épinglé dans `tests/mutation/requirements.txt`, à poser dans le
venv de test en plus de `requirements-test.txt`, dont la liste est gravée) sur une **liste fermée** :
`tests/mutation/securite.toml` (les deux étages de l'homme-mort des roues, les modules purs du corps
sûr, le STOP de la télécommande avec son accusé et le désarmement ; ce qui est hors liste y est dit).

```bash
nice -n 15 .venv/bin/python tests/mutation/mutation_securite.py              # toute la liste, sur HEAD
.venv/bin/python tests/mutation/mutation_securite.py --rev origin/main      # une autre révision
.venv/bin/python tests/mutation/mutation_securite.py --module "corps sûr : garde (verrous, e_stop, superviseur)"
```

- **Où** : `~/tmp/didier/mutation/<date_heure>/rapport.md` (par module : mutants, tués,
  **survivants** avec `fichier:ligne` et diff) et `mutmut.log` (sortie brute). mutmut mute EN
  PLACE : il travaille dans `copie/`, la révision entière extraite par `git archive` (des tests
  lisent `machines/`, `atelier/`, `.github/`), effacée à la fin ; jamais dans l'arbre de travail,
  dont les modifications non commitées ne sont donc pas lues. Rien dans le dépôt.
- **Garde-fous** : chaque mutmut sous `nice -n 15` ; plafond par module (`plafond_min`) et global
  (`plafond_global_min`, 60 min) ; arrêt de tout à 85 °C du paquet CPU (`sensors`, comme la fumée).
  Les mutants non joués sont comptés comme tels.
- **Codes** : 0 = tout joué, aucun survivant ; 1 = au moins un survivant ; 2 = incomplet sans
  survivant (plafond, chaleur, suite rouge sans mutant).
- **Lire un survivant** : soit un test manque (une ligne de ticket, lot « T60 suite »), soit le
  mutant est équivalent (le comportement ne change pas) et se justifie dans le ticket. Ajouter un
  module à la liste = une entrée `[[module]]` (paquet, fichier, fonctions, commande de tests).
- Premier passage (06/12, `634c667`) : ≈ 16 min sur le PC (paquet CPU ≤ 79 °C), 1 204 mutants,
  235 survivants dont 137 réels ; tickets T61 à T72 de [`tickets.md`](tickets.md). Le code de
  sortie restera 1 tant qu'ils sont ouverts (les équivalents comptent aussi : liste dans T60).
  Pas encore branché sur la fumée de nuit (T60, étape 2).

## Avant le premier roulage au sol (liste unique, D38, 01/12 ; réécrite en L5-1b, D39, 02/12)

La SEULE liste de ce qui doit passer avant que Didier roule au sol, **dans cet ordre** ; chaque
ligne renvoie à son ticket ([`tickets.md`](tickets.md)) et à son lot. Une ligne ajoutée l'est ici,
nulle part ailleurs. L'ordre compte : tout ce qui change le chemin roues (lignes 1 à 3) passe
**avant** le redéploiement et le protocole caméra ; fait après, il oblige à les rejouer.

1. [x] **L5-1** : T18 (horloge monotone hors sim dans `twist_deadman`, `wheels`, le corps sûr) et
   D13 (génération 1 des roues supprimée) — fusionné (#104, 01/12).
2. [x] **L5-1b** : T30 (script de PWM direct sur les canaux roues supprimé), T31 (PWM gravé canal
   par canal ; une roue commandée à 0 reçoit 0, plus `MIN_PWM`), D42 (entrées d'essai
   `telecommande/sim/*` créées avec le pilote `sim` seulement) — vaut à la fusion de L5-1b.
3. [x] **`use_sim_time` refusé au démarrage hors du domaine 43** (`twist_deadman` et le corps sûr
   sortent en code 2) : T33 — L5-1b, vaut à sa fusion. Le recul de l'heure, lui, reste en sens sûr,
   à ne pas contourner : un recul NTP verrouille le corps sûr et le réarmement reste refusé tant que
   l'heure n'a pas rattrapé.
4. [x] **Robot redéployé avec la chaîne roues fusionnée** (L5-1 + L5-1b), hors robot :
   `ansible-playbook -i hosts deploy-pios.yml -e target_group=robot`, `./ecart-pi.sh robot` vert,
   `roues/battement` revu à 5 Hz : D39 — fait le 02/12 sur `90e056a0` (scripts de PWM direct
   effacés du Pi, battement 5,000 Hz, `twist_deadman` et `corps_sur` démarrés en domaine 42).
5. **Pilotes matériels de la télécommande** (écran, toucher, faders) : le protocole caméra se joue
   aux faders : D43 — **L4d-1c**, sous-lots c-0 à c-3 ([spec L4 §13](spec-L4-telecommande.md) ; le
   gant, c-4, n'est pas sur ce chemin).
6. **T22 et D34 tranchés** (armer sur un seul battement ; tout envoi suspendu au seul
   `twist_deadman`) : T22, D34 — **décidés le 02/12** (spec L4 décisions 62 et 63 : trois battements
   pour armer ; seule la conduite exige le battement), à appliquer en L4d-1c c-2.
7. **Protocole caméra C1 à C4 ci-dessous, 4/4** (T20 corrigé, pas encore joué ; T4 mesuré en C2 ;
   en C1, un seul fader poussé, l'autre au centre : la roue à l'arrêt ne bouge pas, T31) : T20, T4 — après L4d-1c, quand le Pi robot est remonté sur le robot.
8. **Le coup-de-poing** : un éditeur d'`e_stop` qui **coupe aussi la puissance des moteurs** — un
   PCA9685 figé (bus I2C bloqué) garde son dernier PWM et aucun logiciel ne l'arrête (revue 4 §2) :
   D19 — lot W1.
9. **Le superviseur du corps sûr tranché** si le roulage sort de la maison : D33 — avant A0-8.
10. **La refonte électrique** et ce que [`chantiers.md`](chantiers.md) y attache.

## Protocole caméra de la chaîne roues (spec L4 décision 33, réécrit en L4d-1a le 30/11)

Le verrou L1b : aucun roulage du vrai robot avant ce protocole, 4/4. Il se joue en L4d-1b, avec les
**faders de la télécommande neuve** : depuis L4d-1a, plus aucun script ni aucun agent ne publie de
mouvement sur le vrai robot (l'ancien protocole passait par la branche `cmd_vel_remote` de
`wheels_bridge`, supprimée, D24). `machines/robot/scripts/validate-cmdvel-protocol.sh`, lancé DANS le
conteneur robot, est le **guide et le lecteur de preuves** : il annonce chaque geste, David le fait,
le script lit `robot.log` (`cmd left …` = PWM posé, `wheels stopped` = coupure) et les topics, et rend
le verdict. Il garde ce qui n'est pas un mouvement : le verrou `e_stop` (C3 a) et la mort du deadman (C4).
Précondition (C0) : `roues/battement` vu à 5 Hz (12 battements au moins dans les 3 s qui suivent le
premier reçu). C3 a ne lève le verrou que s'il a été reçu et que tout est OK jusque-là (un NON CONCLU ne
l'est pas) ; sinon le
script s'arrête, `e_stop` **laissé verrouillé**, et affiche la commande pour le lever à la main (T20).

**Le lancer le jour même du démarrage du conteneur** : chaque nœud tourne `robot.log` à minuit de son côté, et
certains peuvent continuer dans l'ancien fichier. Conteneur démarré la veille, ou journal tourné depuis : le
script refuse de commencer (`sudo systemctl restart robot.service`, puis le relancer). Minuit passé en route :
NON CONCLU à la fin.

**Roues pas arrêtées** (arrêt jamais vu, reprise, journal illisible) en C3 (b) ou (c) : le script pose `e_stop`,
affiche « COUPER LA PUISSANCE » et finit là, sans jouer C4. En C4, `e_stop` agit avant le `twist_deadman` tué :
il n'arrête rien, **couper la puissance** est le seul geste. Garder la main sur la coupure pendant C3 et C4.

**Un délai d'arrêt se compte depuis la coupure de la source, jamais depuis le dernier PWM** (T305, 31/12 :
des PWM posés encore 4,9 s après la coupure s'affichaient « 100 ms »). C4 coupe lui-même et date son
signal. En C3 (b) et (c), la coupure se fait sur le Pi de la télécommande, par UNE commande que le script
affiche avec l'IP du robot, à préparer avant d'armer :

```bash
sudo ~/ros2_ws/src/telecommande/conf/scripts/couper-liaison.sh reseau  IP_DU_ROBOT   # C3 b
sudo ~/ros2_ws/src/telecommande/conf/scripts/couper-liaison.sh service IP_DU_ROBOT   # C3 c
```

Elle attend 5 s (pousser les faders), se connecte au robot (TCP 8799, ouvert pendant l'étape seulement) ; le
robot note **sa** propre heure puis répond « ok » ; elle ne coupe qu'après ce ok, et rien sans lui. Le robot n'écoute
que l'adresse de la télécommande, demandée avant C3 b (ou donnée d'avance : `IP_TELECOMMANDE=…`) ; tout
appelant est affiché. `reseau`
coupe l'interface qui mène réellement au robot (`ip route get`) et la rétablit après 10 s, même lancée en
SSH à travers elle ; si une SECONDE interface mène aussi au robot, la liaison tient et C3 b est KO : n'en
garder qu'une. `service` arrête le conteneur (`docker start dadou-telecommande-container` avant C4).

**Pas mesuré = NON CONCLU**, jamais réussi : sortie en erreur, aucun roulage. C'est le cas sans coupure
annoncée ; roues déjà à l'arrêt à la coupure ; C3 (b) si l'arrêt vient moins de 390 ms après le dernier PWM
(un zéro reçu : faders lâchés, pas la liaison perdue) ou si rien n'arrive de la télécommande après le retour ; C2 et C3 (a) sans `cmd_vel_remote` reçu (non nul en C3 a) ou
sans `wheels_node` vivant ; C3 (c) à 1 s ou plus (l'arrêt du service prend lui-même un temps inconnu) ; C4 si
l'arrêt vient moins de 390 ms après le dernier PWM ou si `twist_deadman` vit encore (ce n'est pas le garde
local de 400 ms qu'on a vu). Une reprise, un arrêt jamais vu, un journal illisible, ou tourné à minuit
pendant une étape, est un KO.

| | Geste de David (roues hors sol, caméra en face) | Attendu |
|---|---|---|
| **C1** conduire | armer, pousser les deux faders, les croiser, lâcher ; puis un seul fader poussé, l'autre au centre, et l'inverse (T31) ; les deux à fond, à 40 % de vitesse manuelle | sens des roues juste (avant, arrière, gauche, droite) ; la roue dont le fader est au centre ne bouge pas (PWM 0) ; à 40 %, PWM le plus grand de chaque roue sous le plafond calculé depuis celui à 100 % (5 000 + 40 % de ce qui dépasse 5 000, + 160 d'arrondis : 8 591 pour 13 579) ; arrêt au lâcher |
| **C2** repos des faders (T4) | armer, dix allers et retours au centre sans regarder, puis ne plus toucher et valider aussitôt | aucune roue ne tourne faders lâchés, dix fois sur dix ; « 10 s au centre » désarme |
| **C3** on coupe, faders poussés | (a) `e_stop` verrouillé puis levé ; (b) réseau de la télécommande coupé 10 s, faders tenus jusqu'au retour ; (c) service de la télécommande arrêté | (a) aucune roue sous verrou ; (b) arrêt en moins de 1 s après la coupure, « manche désarmé : liaison perdue » au bandeau et point rouge en tête d'écran (plus de voile depuis L4d-1c c-2), **pas de reprise au retour** ; (c) arrêt en moins de 1 s après la coupure |
| **C4** en dernier, destructif | `twist_deadman` tué en plein mouvement | coupure locale de `wheels_node` en moins de 1 s ; télécommande désarmée « liaison perdue » ; puis service du robot relancé (`systemctl restart robot.service`) |

**Repli : la page scène** (corrigé en L4d-1c c-0, 02/12 ; l'ancien paragraphe décrivait une machine qui
n'existe plus). L'ancienne télécommande ne conduisait plus depuis L4d-1a ; elle est supprimée du dépôt
depuis L4d-1c c-3 (spec L4 décision 66) — le Pi `c` porte la neuve (`machines/telecommande/machine.yml`). Tant que les pilotes matériels de la
neuve manquent (L4d-1c : ses quatre familles sont `absent`), **aucune télécommande physique ne marche** :
le fil, les animations et le visage passent par la page scène, qui garde STOP et Coupe, éprouvée chaque
nuit par la fumée. Il n'y a pas de repli de conduite : on ne roule qu'aux faders de la neuve, après le
protocole ci-dessus.

## Calibration & verification tooling
- **Face LED patterns** (expressions, publish on `face`): `"calib"` (digits
  123 + E + eye F — fine orientation), `"calib-couleurs"` (one colour per
  matrix — wiring permutation), `"calib-bords"` (border rings — any start
  offset breaks a ring, no left/right interpretation needed). The wiring is
  locked by `test_image_mapping.py`; re-run the patterns after ANY change on
  the face path. Publish example:
  `ros2 topic pub --once /didier/face theatre_interfaces/msg/StringTime "{msg: '\"calib\"', time: 0, anim: false}"`
- **Brightness** (non-persistent, default 0.05):
  `{msg: '{"brightness": 0.15}'}` on `robot_lights` — 0.15 is comfortable to
  read patterns, LED patterns are unreadable on webcams (fixed-focus + PWM
  flicker): read them with human eyes.
- **Wheels**: camera protocol `conf/scripts/validate-cmdvel-protocol.sh` (run inside the robot
  container, wheels OFF the ground, David at the faders of the new remote — it publishes no motion;
  see « Protocole caméra de la chaîne roues » above).
- Before any face calibration session: **stop `chat_node`** on the vision Pi
  (it overwrites `face` on any ambient noise):
  `ssh pi@192.168.1.151 'sudo docker restart dadou-vision-container'` restores it.

## Web interface in sim (W0 + W3 sim)
- `cd machines/sim && docker compose up -d` then open `http://localhost:8765`
  (`WEB_PORT` overrides it — the containers run on host networking, 8088 was already
  taken by Superset on the dev PC). Since L2b the `robot` container runs the REAL
  bringup: the web bridge and `animations_node` always run (no more `WEB`/`ANIMATIONS`).
- Console = colonne DIRECT (vidéo caméra embarquée + pad de pilotage + manette +
  STOP) et colonne CONTENUS (recherche + animation/face/audio/lumières, panneau
  technique servos/relais/gaze/système/calibration). La whitelist `cmd` n'expose
  ni roues ni e_stop — voir [`interfaces.md`](interfaces.md) §"API web".
- **Conduire dans Gazebo (SIM-ONLY, W3)** : lancer la sim AVEC le pilotage,
  `WEB_DRIVE=true docker compose up -d`. `WEB_DRIVE` active le publisher `cmd_vel_web`
  (twist_mux prio 50) ; sans lui le pad reste grisé. Depuis L2b la chaîne roues fait
  partie du vrai bringup du conteneur `robot` (`use_sim_time:=true`) : elle tourne dès le
  démarrage, mais rien ne bouge sans commande (pad, manette, route, séquence). Le
  pad/la manette bougent alors Didier dans Gazebo (la télécommande physique, prio 100,
  garderait la main).
- ⚠️ **SIM-ONLY** : rien de ce chemin ne s'active sur le vrai robot. Le passage
  au réel (roues au sol) reste conditionné au test scénique au sol (feuille de
  route §1) PUIS au protocole caméra roues hors sol (etude-interface-web.md §6,
  W3). `ROS_DOMAIN_ID=43` isole la sim du vrai Didier (domain 42).
- ⚠️ **Ne pas fermer la fenêtre Gazebo** : elle porte AUSSI le serveur de
  simulation (gz tourne serveur+GUI dans le même process). La fermer tue la
  sim : plus de robot, plus de caméra (la console web affiche « pas de vidéo »
  et réessaie toutes les 5 s). Relance : `docker compose down` puis `up -d` avec
  les mêmes variables (les quatre conteneurs : robot, vision et télécommande partagent
  l'espace de processus de `monde`).

## La télécommande neuve dans la sim (lot L4a-2, 29/11)

Le conteneur `didier-sim-telecommande` fait tourner `/didier/telecommande` (paquet `telecommande_core`,
pilote `sim`) ; il REMPLACE l'ancien `controller_node`, plus présent dans la sim (la télécommande
physique de l'ancienne génération garde le Pi `c`). Pas de fenêtre : l'écran 480 × 320 est un PNG,
`~/tmp/didier/sim/log-telecommande/ecran.png` (`$DIDIER_SIM_JOURNAUX`), réécrit toutes les 200 ms —
l'ouvrir dans un navigateur et le rafraîchir. On « touche » par un message de sim (domaine 43 seulement) :

```bash
docker exec didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash &&
  ros2 topic pub --once /didier/telecommande/sim/toucher theatre_interfaces/msg/StringTime "{msg: \"{\\\"x\\\": 418, \\\"y\\\": 290}\"}"'
```

(418, 290 = le bouton GO / STOP du pied ; les zones de chaque écran sont gravées dans
`packages/telecommande_core/test/test_ecran.py`. Le CLI `ros2` perd parfois un message : réessayer.)
La liaison se lit sur `roues/battement` (le deadman du robot, 5 Hz, L4d-1a) : sans lui (robot pas
lancé, ou déployé sans L4d-1a), l'écran dit « aucun retour du robot » et rien ne part sauf STOP et
Coupe. Sans `didier_jeu` (sim sans régisseur, vrai robot aujourd'hui) le pied dit aussi « aucun retour du
robot » et les ordres sont grisés, mais le fil et la conduite marchent. L'épreuve de fumée `telecommande` (`validate-telecommande.sh`, TC1-TC24)
vérifie qu'aucun signal de présence ne part (TC3, D23), rejoue GO, ENVOYER, COUPE, la conduite (L4b, TC8-TC12 : vitesse manuelle à 100 %, armer et pousser —
Didier avance exactement au plafond —, lâcher, rendu bloqué, manche muet, GO qui lève le verrou des
désarmements), STOP, un ordre refusé sous STOP, la paire STOP / GO de la page scène lue dans le
`state` du pont (TC15, TC17), le BUG qui écrit un ticket (TC18, L4c), la liaison perdue (TC19 : le
processus `twist_deadman` GELÉ par son pid, la télécommande désarme, « Armer » touché est refusé
`liaison_perdue` et « Envoyer » part quand même — L4d-1a, puis L4d-1c c-2 décisions 63 et 64), le lien
qui revient sans que rien ne reparte seul (TC20), un seul éditeur de `cmd_vel_remote` (TC21), la route
(T6, 05/12, ex-V-R1, `route` en boucle fermée jusqu'à lire `route_state`) : `cmd_vel` nul au plus 700 ms
après « route off » (TC23) et la télécommande armée au centre qui écrase la route ON (TC24 : `cmd_vel`
nul alors que `cmd_vel_follow` pousse), puis EN DERNIER l'arrêt du service télécommande, manche armé (TC22 : SIGINT au `ros2 launch`, cinq Twist nuls
reçus ; la sim n'a plus de télécommande ensuite) ; pendant le gel de TC19, Gazebo garde la dernière
consigne et Didier dérive (artefact du banc : sur le robot, le deadman local de `wheels_node` coupe, C4) ;
elle exige une sim NEUVE du scénario
`jeu-a1` (le GO lance la séance) : jamais la sim d'une autre épreuve. Seuls le PNG et les topics de sim
(`telecommande/sim/toucher`, `…/manche`, `…/figer`) sont propres à la sim : tout le reste du nœud est
celui du Pi.

**Conduire en sim** : le manche d'essai doit être TENU — une position toutes les 50 ms sur
`telecommande/sim/manche`, sans trou de plus de 200 ms, sinon il est muet et désarme (c'est voulu).
La CLI `ros2 topic pub` ne sait pas changer de position sans se relancer, donc sans trou : on conduit
avec un publieur rclpy qui change la position en continu, comme le fait `validate-telecommande.sh`
(fonction `tenir`, TC8-TC11), puis onglet Conduire (188, 15) et ARMER (165, 120) au toucher, LÂCHER
(400, 150) pour finir. Après un STOP ou un désarmement, armer et GO sont refusés 1 s (anti-rebond). Si le
battement du robot se tait plus d'une seconde, le manche désarme (« liaison perdue ») et ne se réarme
qu'à la main. À la vitesse manuelle par défaut (60 %), manche poussé à fond = 0,15 m/s
(plafond 0,25 de `machines/telecommande/telecommande.yaml`). Domaine 43 seulement : le pilote `sim`
est refusé ailleurs.

**La vraie télécommande sur la sim (T219, 29/12)** : sim lancée, `machines/sim/telecommande-reelle.sh`
arrête la simulée et recrée le conteneur du Pi `c` en domaine 43 : écran, faders et gant conduisent
Didier dans Gazebo. Le script attend un état de la vraie télécommande dans la sim avant de le dire. `--fin`
la rend au vrai robot (domaine 42, son écran redémarre) et relance la simulée. Les attentes (60 s pour le Pi,
90 s pour le nœud) sont annoncées. Interrompu (Ctrl-C), le script ne défait rien : le Pi est peut-être en 43,
lancer `--fin`. En échec, il montre les dernières lignes de docker compose, gardées sur le Pi dans
`/tmp/telecommande-domaine-43.log` (ou `-42`).

- **Regarder la pastille bleue « SIM »**, en tête de tous les écrans : sans elle, la télécommande conduit le
  VRAI robot. **Un redémarrage du Pi (coupure, faux contact) ou un déploiement la rend au vrai robot, même en
  pleine séance de sim.**
- Jamais les deux télécommandes ensemble : si le retour en 42 n'est pas confirmé, la simulée reste arrêtée et
  le script le dit. Pi éteint, vérifié : `telecommande-reelle.sh --fin --simulee` la relance quand même.
- `seance-chantiers.sh`, au lancement et à `--stop`, rend d'abord le Pi en 42 si le témoin
  `~/tmp/didier/sim/telecommande-reelle` existe ; sans témoin, aucun accès au Pi. Pi injoignable : `--stop` va
  au bout, le lancement se fait sans télécommande simulée. La fumée, elle, ne lit pas ce témoin (T221) :
  `--fin` avant de la lancer.

## Banc PC — parole et caméra RÉELLES, corps simulé (créé 2026-09-13)

Créé pendant l'immobilisation du robot (Pi 4 fumé le 12/09, convertisseurs
24V→5V en commande) : la perception et la conversation tournent avec le VRAI
code du Pi 5 sur le PC (webcam USB ; **micro = le ReSpeaker du robot branché
sur le PC, sortie = casque Bluetooth de retour**, cf. `asound-pc.conf` du dépôt
vision — câblage du 13/09 au soir, corrigé ici le 14/10 : le texte parlait
encore de la Scarlett), le corps est le Didier de Gazebo. Tout est sur
`ROS_DOMAIN_ID=43` : rien ne peut atteindre le vrai robot.

⚠️ Ce banc ne REMPLACE pas le protocole physique chat_node V2 (chantier 0) :
les seuils audio sont absolus et dépendent de la machine (le gate calibré ici
ne vaut pas sur le Pi 5), et le ronflement secteur du Pi reste à régler par
l'alim batterie. Le banc sert à travailler CONTENU et COMPORTEMENT
(conversation, personas, didascalies, suivi) en attendant le matériel.

**1 + 2. La sim (corps) ET la tête réelle** — depuis `machines/sim/` du mono-dépôt, la
surcouche banc sur le service `vision` (webcam, son, secret ; L2b) :
```bash
FACE=true docker compose -f docker-compose.yml -f docker-compose.banc.yml build vision   # 1re fois (long)
CHAT=true FACE=true docker compose -f docker-compose.yml -f docker-compose.banc.yml up -d
```
- `FACE=true` : aperçu web du visage LED sur `http://localhost:8766` — c'est le
  rendu des didascalies de la conversation, invisible dans Gazebo (les matrices
  n'y sont pas modélisées). Exécute le vrai pipeline `Face`/`ImageMapping`.
- Console de régie `http://localhost:8765` (fenêtre sur la sim en HEADLESS, boutons
  animations/face/gaze) : le pont web tourne toujours (vrai bringup du robot).
- Gaze, à lancer À LA MAIN dans le conteneur `robot` (le suivi aux roues, `person_follower`, y tourne
  déjà depuis le 29/12, désactivé : ne pas en lancer un second) :
```bash
docker exec -d didier-sim-robot bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 run didier_core gaze_follower --ros-args -r __ns:=/didier'
```
  (le suivi roues s'active par « Suis-moi » sur la page scène, voir plus bas.)

**La perception + la parole (tête)** — le service `vision` avec la surcouche ci-dessus :
- MÊME image que le Pi 5 (`machines/vision/docker/Dockerfile`, le Dockerfile unique de la
  vision depuis L2a, construit en x86 natif ; base multi-arch) ;
  `person_tracker` lit la webcam `/dev/video0`, publie `/didier/vision/person` (gaze)
  et `/didier/vision/person_box` (suivi roues) ; `CHAT=true` lance `chat_node`
  (micro → whisper → Claude Haiku [Anthropic direct, OpenRouter en secours] → piper → sortie audio).
- Les alias ALSA `casque_mic`/`mixette` sont fournis par `asound-pc.conf`
  (monté dans le conteneur) : `casque_mic` = ReSpeaker en `hw:Array` (direct,
  sans PipeWire, pour mesurer la même chose que le robot), `mixette` = casque
  Bluetooth via le plugin `pulse` (nœud bluez par adresse MAC). AUCUN
  paramètre du code ne change entre le Pi et le banc.
- ⚠️ Ne PAS arrêter PipeWire : c'est lui qui sert le casque Bluetooth (la
  sortie). Si le casque n'est pas connecté, `aplay` échoue et le tour est
  abandonné proprement (le texte reste visible sur la page scène, §Séance).
  « Device or resource busy » sur le micro = une appli hôte tient le ReSpeaker.
- Sans ReSpeaker branché, le micro est « mort » (backoff 5 s en boucle, log
  WARNING) mais le **clavier de la page scène** (`chat_text`) fonctionne quand
  même : c'est le mode de secours pour travailler le texte sans matériel.
- ⚠️ Clés : `openrouter_key` (`~/.config/didier/vision-conf-secret`, monté en `conf/secret`) est
  exigée au démarrage du chat ; `ANTHROPIC_API_KEY` (`~/.config/didier/secrets.env`, monté en
  `/run/secrets/didier.env`) fait parler Didier à Anthropic en direct (§ « Fournisseur LLM de la
  tête »). Les deux sont déjà en place sur le PC de dev.
- ⚠️ Bug REPO_ROOT (le même que sur le Pi, cf. CLAUDE.md vision) : en install
  colcon, la config cherche conf/ et medias/ dans site-packages. Contournement
  appliqué au banc le 13/09 — mêmes symlinks que sur le Pi, dans l'install
  space (persistant, c'est le workspace monté ; à REFAIRE si un colcon build
  les efface — symptôme : chat meurt sur « Secret LLM manquant ») :
  `docker exec didier-sim-vision bash -c 'sp=/home/ros2_ws/install/vision/lib/python3.12/site-packages; ln -sfn /home/ros2_ws/src/vision/conf $sp/conf; ln -sfn /home/ros2_ws/src/vision/medias $sp/medias'`
  **Obsolète depuis L1e-3d (08/11)** : `vision_config` lit la racine des données dans
  `DIDIER_VISION_DATA_DIR` (posée par le compose), plus de calcul depuis l'emplacement du
  package — ces symlinks ne servent plus à rien (l'install-space est `install/didier_vision`).
- ⚠️ **Le code qui tourne est celui de `install/`, pas des sources montées**
  (ament_python COPIE les sources au build) : depuis L2b `build/` et `install/` ne sont plus
  persistés, colcon tourne à chaque `up` — après un changement de `packages/didier_vision/`,
  `docker compose … up -d --force-recreate vision` suffit (vécu le 14/10 avec l'ancien banc :
  chat_node tournait avec le code du 13/09 malgré les sources à jour).

**Ce qu'on voit alors** : on se place devant la webcam → le Didier de Gazebo
tourne la tête (gaze) et pivote/avance (suivi, si activé) ; on parle dans le
micro → réponse dans les enceintes, gestes « parle » dans Gazebo, didascalies sur
l'aperçu visage 8766 (`FACE=true`).

## Journaux de la sim : hors du dépôt et de Nextcloud (16/11)

Les quatre conteneurs écrivent leurs journaux (`robot.log`, `rehearsal/`, `jeu/`, `tickets/`,
`captures/`, colcon) dans **`$DIDIER_SIM_JOURNAUX`**, défaut
**`~/tmp/didier/sim/`** : `log/` (partagé par `monde` et `robot`),
`log-vision/`, `log-telecommande/`. Avant, c'était `machines/sim/workspace/` dans le checkout,
donc synchronisé par Nextcloud (décision de David, 16/11 : pas besoin des journaux ni sur Nextcloud
ni sur GitHub ; `~/tmp` plutôt que `~/.local/state`, précision du même soir). UNE variable, le même défaut dans `docker-compose.yml` et
`seance-chantiers.sh` (gravé par `test_compose_sim.py`) ; le programme de fumée et
`seance-chantiers.sh` créent le dossier et les sous-dossiers que monte le compose
(`fumee/banc.py:journaux_du_compose`, L3d 28/11).
**À la main : `mkdir -p ~/tmp/didier/sim/{log,log-vision,log-telecommande,log-sono}` avant
`docker compose up`**, sinon Docker le crée root. Fichiers écrits par les conteneurs = root :
effacer via un conteneur (`docker run --rm -v ~/tmp/didier/sim:/j alpine rm -rf /j/log/…`).

## Horloge simulée : `/clock` décimé à 200 Hz (21/11)

**Le piège.** Gazebo publie son horloge à CHAQUE pas de physique (1 ms). Le pont ros_gz la relayait
telle quelle : ≈ 954 Hz mesurés, avec des trous jusqu'à 258 ms vus par un abonné. Chaque nœud
Python en `use_sim_time` traite chaque message : 38 à 62 % d'un cœur CHACUN (corps_sur 62 %,
servos_sim 55 %, deadman 38 %), contre ≈ 1 % pour un nœud Python sans horloge simulée. Sous
charge, un nœud ainsi occupé se fige plus de 0,30 s. Le corps sûr se verrouillait alors seul
(`capteur_perdu`), et la fumée 2026-11-21-1929 est tombée en V-R3.

**La parade, côté sim seulement** (décision du 21/11 : ni la règle ni son seuil de 0,30 s ne
bougent). `/clock` n'est plus dans `gz_bridge.yaml`. Le nœud C++ `relais_horloge`
(`packages/didier_sim/src/relais_horloge.cpp`, lancé par `monde.launch.py`) s'abonne au topic gz
`/clock` par gz-transport. Il publie `/clock` côté ROS une fois par 5 ms d'horloge SIMULÉE (200 Hz,
gravé par `test_relais_horloge.py`), au temps exact du pas. La physique reste à 1 ms : la
diff-drive et les contacts ne changent pas. Mesuré sur une sim chantiers au repos : 199 Hz, pas de
5,00 ms, aucun trou ; corps_sur 15 %, servos_sim 13 %, deadman 10 % ; le relais 7 %.

**Ce que ça change pour les minuteries** : l'horloge des nœuds ROS avance par pas de 5 ms. Une
minuterie sur horloge simulée part donc jusqu'à 5 ms en retard. C'est le cas du tic de 50 ms du
corps sûr, de son chien de garde de 0,30 s, du deadman de 0,40 s et des chronos des épreuves
(porte de l'étude : 200 ms). Les horodatages des capteurs gz restent exacts : un `scan` peut
paraître jusqu'à 5 ms « en avance » sur l'horloge du nœud, ce qui est sans effet sur `trop_vieux`
ni sur `stamp_futur` (avance tolérée jusqu'à 0,2 s, T86).

- Le relais est **facultatif à la construction** : didier_sim se construit aussi dans le
  conteneur robot et sur le Pi, qui n'ont pas gz-transport. Le CMakeLists le saute alors. Sans le
  relais, `monde.launch.py` échoue bruyamment.
- Figé ou mort, le relais arrête l'horloge simulée pour TOUS, comme une pause de Gazebo. Aucun
  verrou n'en naît. Le SIGSTOP de `pont_lidar` (CS8) ne touche pas `/clock`.
- Mesurer : un abonné rclpy fiable compte `/clock` pendant 20 s ; `top` dans `monde` voit tous
  les conteneurs (espace de processus partagé).

## Lidar du robot (A0-6, 23/11)

Le RPLIDAR C1 se branche en USB sur le Pi 4 du robot ; rien à faire à la main.
- **Pilote** : `sllidar_ros2`, compilé dans l'image (`machines/robot/docker/Dockerfile`, commit
  épinglé, `/opt/lidar_ws`) ; nœud `/didier/lidar_node`, topic `/didier/scan`, 10 Hz, 720 rayons
  (0,5°, `angle_compensate`), `frame_id` `laser_frame`.
- **Port** : `/dev/didier-lidar`, lien posé par la règle `machines/robot/udev/99-didier-lidar.rules`
  (numéro de série de CET adaptateur). Lidar remplacé : `udevadm info -a -n /dev/ttyUSB0 | grep serial`
  sur le Pi, nouveau numéro dans la règle et dans `test_lidar_deploiement.py`, redéployer.
- **USB arraché ou pilote mort** : `lidar_node` se relance toutes les 5 s ; entre-temps le corps
  sûr se verrouille (`capteur_perdu`). Après rebranchement : `~/ros2_ws/src/robot/conf/scripts/rearmer-corps-sur.sh`.
  Relancer le pilote à la main : `…/scripts/relancer-lidar.sh` (tue par PID, le respawn reprend).
- **Image sans pilote** (ancienne image) : le bringup tourne quand même, le journal dit
  « sllidar_ros2 absent de l'image », le corps sûr reste en `capteur_absent`. Vérifié le 23/11.
- **Lire le scan** depuis le Pi : `sudo docker exec dadou-robot-container bash -c 'source
  /opt/ros/jazzy/setup.sh && source install/setup.bash && ros2 topic hz /didier/scan'`.

## Fast DDS en UDP seul dans la sim (21/11)

**Le piège.** En mémoire partagée (le transport par défaut de Fast DDS entre participants du même
hôte), un abonné rclpy se FIGE de 0,33 à 0,43 s, sans perte de message, une dizaine de fois en
4 min de répétition. Les gels tombent sur une grille de 3 s (période des annonces de Fast DDS). Le
corps sûr en faisait les frais : `capteur_perdu`, verrou, V-R3 rouge (fumées 2026-11-21-1929 et
-2042). Ce n'était ni le capteur (aucun trou dans les horodatages gz des scans), ni l'horloge
(aucun trou dans le temps simulé de `/clock`), ni l'ordonnanceur : une boucle Python nue, sans
ROS, dans les mêmes conteneurs, n'a eu AUCUN réveil en retard de plus de 50 ms sur 300 s.

**La parade.** `FASTDDS_BUILTIN_TRANSPORTS=UDPv4` dans les quatre services de
`machines/sim/docker-compose.yml` (gravé par `test_compose_sim.py`). Même essai, même charge :
zéro gel, aucun verrou. Sim seulement : le Pi n'est pas touché. Sur le robot, la fréquence de ces
gels est à MESURER en A0-7 avant tout roulage autonome (corps sûr et lidar réel ; le pilote
est sur le Pi depuis A0-6, voir § Lidar du robot).
Une commande `docker exec … ros2 …` dans un conteneur hérite de l'UDP. Un participant SHM (sans
la variable) parle encore aux autres, par UDP.

## Mémoire partagée Fast DDS : le ménage au démarrage (18/11)

Toute la sim est en `ipc: host` (décision 8) : les ports et segments SHM de Fast DDS vivent dans
`/dev/shm` **de l'hôte** et survivent d'une sim à l'autre, jusqu'au redémarrage du PC. Un processus
tué entre la création de son port d'entrée et son dimensionnement (vécu : `docker compose down` du
18/11 à 00:50:15) laisse un **port de 0 octet** (`fastrtps_port18175`). boost attend SANS FIN qu'un
segment existant soit initialisé : tout participant qui tire ce port (identifiant 7 du domaine 43 :
18150 + 11 + 2×7) reste bloqué dans `rmw_create_node`. Symptôme : la sim « incomplète après
600 s », **un** nœud du robot manquant, différent à chaque démarrage (fumées 2026-11-18-0051 et
-0104 : `data_edit_node` puis `audio_node` ; banc : 5 démarrages sur 5). Pile prise au gdb dans le
conteneur : `rclpy Node()` → `rcl_node_init` → `rmw_create_node` → `create_participant` →
`SharedMemTransport::CreateInputChannelResource` → `SharedMemGlobal::open_port_internal(18175,
ReadExclusive)` → boost `managed_open_or_create_impl::priv_open_or_create` → `spin_wait` (5 ms).
`fastdds shm clean` ne retire PAS ce fichier (il ne sait pas le classer).

Correction : `machines/sim/menage-shm.sh`, en tête des entrées de `monde` et de `robot` (après le
refus hors 43, avant tout nœud) : retire les `fastrtps_port*` **vides de plus d'une minute** (un
port vivant est dimensionné dans la microseconde de sa création ; jamais les verrous `*_el`), puis
`fastdds shm clean` (zombies, sûr en présence de participants vivants). Il écrit son bilan en tête
du journal du conteneur (`docker logs didier-sim-monde | grep "ménage SHM"`) et ne fait jamais
échouer le démarrage. Prouvé : poison retiré → 4/4 démarrages, poison reposé exprès → 3/3 (ménage
qui le retire, ≈ 46 ports zombies par `down` nettoyés au passage). Diagnostic à la main d'un nœud
qui ne naît pas : `find /dev/shm -maxdepth 1 -name 'fastrtps_port*' ! -name '*_el' -size 0`.
**Robot réel** : `docker-compose-arm.yml` n'est pas en `ipc: host` (SHM privée au conteneur) ;
reste à vérifier si elle survit à un `restart` du même conteneur (sinon le risque est nul).

## Mesures des épreuves : l'enregistreur rclpy (lot fiabilité des épreuves, 16/11)

**Règle (David, 16/11) : une épreuve rouge veut dire un vrai défaut de Didier, jamais un raté de
mesure.** Le 15/11, V-R3 a rougi à 20/21 sur « une consigne chat_instruction par lubie démarrée »,
capture faite par `ros2 topic echo` en arrière-plan (découverte en 2 à 4 s, best-effort par
défaut, pertes sous charge) et disparue avec `/tmp` : impossible de dire si Didier ou la mesure
était en tort. Depuis, **aucune épreuve de la sim ne mesure avec la CLI** (gravé par
`test_capture_topics.py`) :

- `machines/sim/capture_topics.py` : UN enregistreur rclpy par épreuve, monté dans `monde`
  (`/home/ros2_ws/capture_topics.py`). Type et QoS **explicites** (reliable, KEEP_LAST 1000,
  `transient_local` seulement pour un topic latché — sinon l'historique d'avant l'épreuve
  fausserait les comptes). Deux modes : `--journal /t=pkg/msg/T` (chaque message, une ligne JSONL
  `{"stamp", "topic", "payload"}`, vidée aussitôt) et `--dernier /t=pkg/msg/T[,latche]` (seule la
  dernière valeur, `dernier/<topic>.json`, pour les lectures ponctuelles : odométrie, vitesse,
  état). Il écrit **`PRET`** quand chaque abonnement est apparié à au moins un éditeur et à tous
  ceux du graphe ; sinon **`ECHEC`** (ce qui manque) et l'épreuve sort en **code 2 — banc faux**.
  SIGTERM/SIGINT (ou mort de l'épreuve) : arrêt propre, **`FIN`** écrit en dernier (tout est sur
  disque).
- `machines/sim/captures.sh`, sourcé par les épreuves : `capture_demarrer <épreuve> …` (lance,
  attend PRÊT — fin de la course au démarrage —, s'ajoute au trap EXIT de l'épreuve sans
  l'écraser), `capture_lire <topic> <champ> [délai]` (première valeur reçue APRÈS l'appel ;
  `--tout-age --valeur V` pour un état latché), `capture_extraire <topic> <champ>` (une valeur
  par ligne, le format de `--field` : les `grep` de comptage de V-R3 sont restés tels quels),
  `capture_arreter` (code 1 si l'enregistreur était mort : l'épreuve imprime « mesure invalide »
  et sort en code 2, la fumée l'affiche « MESURE INVALIDE », jamais comme un rouge de Didier).
- Converties : V-R3 (3 captures + odométrie, `cmd_vel_follow`, `route_state`), V-R2
  (`cmd_vel_follow`), V-R1 (odométrie, `cmd_vel` ; supprimé le 05/12, T6), `validate-catalogue` (catalogue et sha latchés :
  avant, CHAQUE lecture coûtait ≥ 5 s de découverte, plus que le délai de 5 s mesuré). Les
  verdicts, seuils et budgets d'attente sont inchangés. A1 et `validate-machines` étaient déjà en
  rclpy. Restent en CLI, hors mesure : les **commandes** (salves idempotentes `ros2 topic pub`,
  vérifiées par l'effet), `validate-namespace` (`topic info`, graphe via le démon réchauffé), et
  hors sim `calibre-distance.sh`, `validate-cmdvel-protocol.sh` (robot réel), `collect-incident.sh`.

**Où lire les captures** : sous `/home/ros2_ws/log/captures/<épreuve>-<date>/` dans `monde`, soit
`~/tmp/didier/sim/log/captures/` sur le PC (`$DIDIER_SIM_JOURNAUX`, § Journaux de la sim ;
fichiers root : effacer via un conteneur) ; en fumée, chaque épreuve a son dossier, **copié dans
le brut LOCAL de la fumée, `~/tmp/didier/fumee-brut/<id>/captures-<épreuve>/`**
(`journal.jsonl[.gz]`, `dernier/`, `PRET`, `FIN`, `enregistreur.log` ; pour A1 `capture.json[.gz]`
et `verdicts.txt`). Relire un compte : `zcat journal.jsonl.gz | python3 -c 'import json,sys;
[print(json.loads(l)["payload"]["msg"]) for l in sys.stdin if "chat_instruction" in l]'`.

## V-R3 : pourquoi il a baissé le 06/11, et ce qui l'a rendu fiable (élucidé le 06/11 au soir)

Trois séances à 18-19/21 (avant ET après le déménagement L1e-1) là où le 04/11 donnait 21/21.
Deux causes distinctes, toutes deux mesurées :

1. **Gazebo tournait à 0,49 du temps réel** (sim headless sans GPU : les deux caméras 640×480 à
   15 et 10 Hz sont rendues par le CPU, le serveur gz à 150 % de CPU). Or le régisseur déroule le
   scénario à l'HORLOGE MURALE (voulu : c'est l'horloge du vrai robot) alors que Didier avance à
   l'horloge simulée → à moitié vitesse il manquait l'arrivée de ~7 m. Mesures : caméras à 5 Hz
   chacune → 0,88 ; pas de physique 4 ms seul → 0,54 (inutile, et risqué pour les servos).
   **Correctif : caméras à 5 Hz** (`dadou_robot_gz.urdf.xacro`).
   **Depuis le 28/12**, `seance-chantiers.sh` fait dessiner Gazebo par la carte NVIDIA quand Docker
   la connaît (`docker-compose.rtx.yml`) : vues extérieures à 20 images/s, caméra de Didier
   toujours à 5. La fumée et la CI gardent 5 partout.
   Le facteur dépend de la charge du PC : vérifier qu'il reste ≥ 0,8 si le test rebaisse (sonde
   rclpy sur /clock, 20 s).
2. **Les captures `ros2 topic echo` sans TYPE restaient vides** : le CLI interroge d'abord le graphe,
   ne voit pas encore l'éditeur, sort aussitôt. Avec le type explicite il s'abonne tout de suite
   (premier message en 0,8 s). Et un topic LATCHÉ exige en plus `--qos-reliability reliable` : un
   lecteur best-effort (défaut du CLI avec type) ne reçoit pas l'historique. **Correctif :** type
   sur chaque `echo` de `validate-rehearsal-chantiers.sh` + reliable sur `route_state`.
   **Remplacé le 16/11** par l'enregistreur rclpy (section précédente), aussi dans V-R1 et V-R2.

Résultat : 21/21 le 06/11 à 23:16 (x final 142,1 m en 575 s, 9 arrêts-lubies sur 9 capturés).
Rappel : le script EXIGE que rehearsal (scenario chantiers) et gaze_follower soient lancés
AVANT (sinon « PRÉCONDITION … absent », code 2) ; la chaîne roues tourne dans le conteneur
`robot` depuis L2b.

## Séance « Chantiers » — répétition simulée complète (lot R3, 14/10)

Le trajet des Nefs à la grue Titan grise (`docs/etude-repetition-simulee.md`
§13) : Didier chemine seul, 20 bugs réels tombent au hasard, ses lubies devant les
30 objets du chemin viennent du sélecteur (les 30 lubies écrites au scénario sont
supprimées depuis L5-3b, T55), David joue au casque et à la page scène.
Tout sur le domaine **43**.

**En une commande (15/11)** : `machines/sim/seance-chantiers.sh` lance corps, tête (chat ON,
surcouche banc), régie (régisseur + sélecteur, `didier_jeu jeu.launch.py`) et regard ; `--stop` garde d'abord les journaux des
conteneurs, de la régie et du regard dans `~/tmp/didier/sim/seances/<date_heure>/` (25/11), puis éteint tout. Puis page scène
http://localhost:8765/scene : **Route ON**, puis **GO** (sous l'image) — depuis le 09/12 (décision 7 de
l'étude UX télécommande), GO lance la séance qui ne tourne pas (en attente ou terminée) ; sans séance lancée, le régisseur ignore
« go » et tout geste demandé (`hors_seance`). Le détail pas à pas suit.

**Deux sortes de pannes, jamais mélangées (David, 25/12)** :

| | Panne théâtrale (« bug joué ») | Panne technique |
|---|---|---|
| Pour qui | David et le public | les tests de fiabilité en sim |
| Ce qu'on voit | visible, lisible, annoncée 2 s avant, 30 s au plus, Didier sait qu'il la joue (`corps/etat`, champ `jeu`) | parfois rien : réseau, retard, micro sourd, pilote mort |
| Où | `data/json/sequences/bugs-joues/` (8, mouvement + pivots des roues + son + lumière ; **hors sim, refusés par `animations_node`** tant que leur marque `apres_protocole_camera` est vraie ou que David ne les a pas marqués « garder »), déclenchées par le sélecteur quand Didier s'ennuie, à l'arrêt ou sur sa route (**il s'arrête d'abord**, B5b), si l'impro est allumée (I1b, 25/12 ; 3 min entre deux, 3 par quart d'heure), ou à la main sur la page scène | scénarios `chantiers` (20) et `chantiers-conversation` (10) de la régie |
| Quand | en séance avec David | séance synthétique et fumée ; avec David seulement s'il le demande : `--scenario chantiers` |

**IMPRO** : page scène, sous STOP / GO. L'unique interrupteur de ce que Didier fait de lui-même (bugs, lubies,
expressions, prises de parole). **Éteint au démarrage**, après tout arrêt d'urgence ou verrou du corps sûr, et dès que
plus aucune page visible n'a la main depuis 3 s ; à rallumer à la main. Il n'arrête pas la route : c'est le STOP. Il coupe
seulement les roues que Didier bouge de lui-même sur place (bug, pivot d'une lubie), jamais un ordre de David. Éteint
pendant que Didier s'était arrêté de lui-même, il reste arrêté : GO le relance. Les boutons des bugs marchent dans tous les cas.
Éteindre pendant qu'il s'approche de quelqu'un de lui-même : il finit l'étape en cours (1 m au plus) et s'arrête là ;
pour l'arrêter net, STOP. Une phrase déjà commencée se termine, aucune autre ne suit, même pendant un bug qu'il a lancé
seul ; un bug lancé du bouton garde toutes ses phrases. La réponse promise à quelqu'un est dite quand même, après la
séquence en cours s'il y en a une. Si on parle à Didier avant, il la donne dans sa
réplique (T225) ; deux réponses promises se disent ensemble (T247). Elle est perdue sur un « stop » ou un « suis-moi »,
s'il ne peut pas la dire dans les 8 s où l'écoute est libre, ou si le chat est éteint. Cliquer deux fois vite allume puis éteint : au doute, la page éteint.
**Sur le vrai robot, le sélecteur de jeu (`jeu_node`) ne tourne pas** (il refuse tout domaine autre que 43) : personne n'y
publie `jeu/impro_state`, donc l'impro y vaut éteinte et **Didier ne prend plus la parole de lui-même**. Il répond toujours
quand on lui parle. Le sélecteur mort ou figé en sim : même effet en 3 s.
Lancé pendant qu'il roule, un bug arrête Didier, seul ou par le bouton, puis bouge ses roues ; il repart seul après.
Bouger le curseur de vitesse pendant un bug le coupe, vers 0 comme ailleurs (un seul cran de 0,05 ne compte pas, sauf
pour arriver à 0) ; s'il avait quitté sa route et que le curseur n'est pas à 0, elle repart. Curseur à 0 :
aucun bug, même du bouton et route éteinte. Après un « stop » de David (bouton ou voix), aucun bug ne joue avant son go, même lancé du bouton ;
après Route OFF seule, le bouton marche. Un « stop », un
ordre, Route OFF ou un arrêt d'urgence coupe tout bug, celui du bouton aussi, même reçu dans la seconde d'avant ; en sim,
une avance ou un recul mesuré de même. Didier n'en lance pas seul tant qu'il bouge encore, ni si sa vitesse n'est pas
mesurée (`ground_truth/odom` muet depuis 1 s) ; le journal du jeu dit la raison quand un bug est annulé ou coupé.

**Il le dit** (B5d) : pendant un bug, Didier décrit ce qui lui arrive, se plaint, exagère ; la phrase est inventée,
deux secondes après la consigne. Il faut la bouche allumée et la réflexion (`CHAT_REFLEXION`) ; sinon le bug joue sans
paroles. Pendant `court_circuit`, la voix grésille et saute (T200).
Une phrase commencée va au bout si le bug est coupé par la page ; un mot d'arrêt dit à Didier la coupe aussi.

**Garder ou refaire** (B2 bis) : sous chaque bug, écrire une note si besoin, puis « Garder » ou « À refaire ».
Didier ne joue plus de lui-même un bug « à refaire », tout de suite ; son bouton le joue toujours. L'avis va dans
`data/json/validations-sim.json` : le commiter après la séance. Dès que le fichier du bug change, il redevient
« pas encore vu ». Pour le vrai robot, passer `apres_protocole_camera` à `false` change aussi le fichier :
rejouer le bug en sim (porte sim) et recliquer « Garder » **après** ce changement, puis déployer.

Sans `--scenario`, `seance-chantiers.sh` joue donc `jeu-a1` : aucune panne technique (T163).
Sans `--monde`, elle ouvre **Nantes**, quai des Antilles (`--depart anneaux`), depuis le 28/12 ; `--monde chantiers`
rend l'ancien décor, que gardent la fumée et la séance synthétique.

**1. Le corps + la régie** (`machines/sim/`, HEADLESS recommandé ; la chaîne roues tourne dans le
conteneur `robot`, la répétition se lance dans `monde`, le regard dans `robot`) :
```bash
WORLD=chantiers REHEARSAL=true FACE=true HEADLESS=true docker compose up -d
docker exec -d didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 launch didier_jeu jeu.launch.py route:=chantiers scenario:=chantiers'
docker exec -d didier-sim-robot bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 run didier_core gaze_follower --ros-args -r __ns:=/didier'
```
- `REHEARSAL=true` : la page scène obtient les boutons route / vitesse /
  séance (SIM-ONLY, jamais sur le robot). `seed:=N` sur le launch rehearsal
  pour rejouer exactement la même séance (même tirage de bugs).
- Page scène, deux caméras : « Caméra de Didier » = le rendu du monde
  simulé (`camera/image_raw`) ; « Ce qu'il voit (webcam) » = l'image que
  person_tracker analyse (webcam du PC, `camera/image_raw/compressed`) et sur
  laquelle le LLM de réflexion raisonne. Ce 2e panneau (lecture seule, paramètre
  `perception_topic`) n'apparaît que si le pont l'annonce ; en sim l'entrée du conteneur
  `robot` (`machines/sim/robot/entree.sh`) le passe d'office.
- Page scène, quelle vue montre quoi : « Extérieur » = Didier vu par une caméra Gazebo qui
  tourne avec lui, sauf « Public » (`/exterior`, SIM-ONLY, lecture seule) pour juger comment il bouge ;
  « Caméra de Didier » = ce que voit son buste (`/video`) ; « Ce qu'il voit » = l'image
  analysée par la perception (`/perception`). Les boutons de la tuile « Extérieur » (en grand) choisissent :
  - **Dos** : poursuite, 3 m derrière et 2 m au-dessus (`camera_ext/image_raw`,
    paramètre `exterior_topic`). Les bras s'y voient, la tête non : un cou tourné de près de
    150° y est invisible (essai du 25/12) ;
  - **Face** : trois quarts avant gauche, 2,2 m devant et 0,8 m sur le côté
    (`camera_face/image_raw`), pour la tête et le visage ;
  - **Visage** (gros plan), **Gauche** et **Droite** (profils), **Large** (défaut : trois quarts avant,
    Didier dans son décor),
    **Dessus** (sa trajectoire) : `camera_<vue>/image_raw`, 27/12. Un mur ou un arbre peut passer
    devant : elles suivent Didier sans contourner le décor ;
  - **Public** (T218) : caméra FIXE du monde `nantes`, à 1,6 m du sol et 5 m devant Didier à son départ
    `anneaux` (`camera_public/image_raw`). Un demi-tour ou un « dos au public » s'y voit ; elle ne le
    suit pas s'il s'en va. Dans un autre monde, la page affiche « pas de vue Public dans ce décor ».

  Le choix est gardé dans le navigateur. Il vaut pour le pont, donc pour tous les onglets : le
  dernier clic gagne ; l'autre onglet reste sur son image figée (⟳ reprend sa vue). Après un
  changement, « pas de vidéo » quelques secondes est normal (la page réessaie toute seule).
  **Une seule de ces caméras est rendue** : le pont
  `gz_bridge.yaml` est `lazy` pour toutes et `web_bridge_node` n'est abonné qu'à la vue
  choisie. S'abonner à la main à un autre topic (`ros2 topic hz`…) la fait rendre aussi.
  Ces vues exigent un REDÉMARRAGE de la sim entière (links et capteurs sont dans le robot
  spawné).
- **Le partenaire (David) aux flèches** (lot T101, 15/12 ; repère et allures, 29/12 ; SIM-ONLY) : le
  cylindre VERT des mondes `chantiers` et `stage`, un vrai bonhomme dans `nantes` (départ derrière
  Didier, à sa droite), marche tant qu'une flèche du clavier est tenue sur la page scène — dans
  l'image affichée : haut = s'éloigne de la caméra, gauche = vers la gauche de l'image (vue choisie, et cap
  de Didier au moment où la direction change ; image de Didier en grand : haut = devant lui) ; 0,5 m/s, ou
  1,2 m/s avec **Maj** ; il regarde où il marche et s'arrête 0,3 s après la touche relâchée. Il faut la répétition
  (`REHEARSAL=true`) et la main (écriture) ; rien ne part quand le curseur est dans un champ de
  saisie (on y tape du texte). Didier connaît sa position (tableau des objets, nom
  `CHAT_PARTENAIRE`, « David » par défaut, alias « moi ») : « viens par ici », « rejoins-moi » =
  un « aller voir » de lui, arrêt à 1,65 m de son centre ; sa position est lue au départ et
  figée pour le trajet (s'il bouge pendant que Didier vient, Didier arrive où il était).
- **Le robot suiveur** (29/12, SIM-ONLY, [`spec-suiveur-sim.md`](spec-suiveur-sim.md)) :
  `machines/sim/seance-chantiers.sh --muet --monde nantes --depart anneaux`, puis la page scène,
  « Prendre la main » si besoin.
  1. Le personnage peut être n'importe où, derrière Didier compris : Didier connaît sa position, se tourne
     vers lui sur place, puis ne suit que la boîte vue à cet endroit et de la taille qui va avec sa distance.
     Un passant dans le même axe et à peu près à la même distance peut encore être pris pour lui ; le personnage
     à moins de 3 m, un passant plus près aussi (il s'arrête alors). Un passant plus centré que le
     personnage n'est plus choisi à sa place (T241) ; pris un instant à quelques degrés de lui, il est lâché en
     une seconde environ, dès que la caméra voit de nouveau le personnage. À `nantes`, le personnage part sur la
     route : s'écarter avant un GO.
  2. **« Suis-moi »** (sous l'image, bloc Route) : la route est coupée, puis Didier suit le
     personnage : il s'arrête vers 3 m et roule à 0,5 m/s au plus, l'allure des flèches (avec **Maj**, on le sème). Le bouton est vert quand il suit VRAIMENT
     (`follow_state`) : compter 2 à 4 s après le clic ; « Suis-moi (attente) » = la route n'est pas encore
     coupée, la demande tombe après 5 s. Rappuyer l'arrête, ou annule l'attente.
  3. **Tout STOP l'arrête** (STOP de la page, de la régie, de la télécommande, « stop » dit ou tapé), et
     seul un nouveau « Suis-moi » le relance. **GO ne remet pas la route** : « Suis-moi » l'a coupée, et le
     régisseur ne la rallume jamais contre une coupure de David. Pour repartir sur la route : **Route
     ON**, qui coupe le suivi. « Finir », la page fermée ou la main prise ailleurs, le corps sûr
     verrouillé, 10 s sans voir le personnage (hors rotation : le compte repart de zéro quand elle finit) et
     30 s sans l'avoir vu une fois, rotation comprise, le coupent aussi : recliquer « Suis-moi ». Choisir
     « Webcam PC » le coupe, et le refuse au départ : Didier ne suit que par sa propre caméra.
     **Dit ou tapé** (T230). *Partir* : « suis-moi » ou « suivez-moi » font comme le bouton. La phrase ne doit
     contenir que ça (« Didier », « allez », « s'il te plaît » sont admis) : une question, un mot de plus ou « tu me
     suis », et c'est une phrase ordinaire. *Arrêter* : « ne me suis plus », « ne me suis pas », « arrête de me
     suivre », « cesse de nous suivre » coupent le suivi, même au milieu d'une phrase ou en question ; les deux
     dans la même phrase = arrêt. Dit pendant que Didier parle, « ne me suis plus » coupe le suivi sans le faire
     taire ; « arrête de me suivre » contient « arrête » : il se tait et s'arrête, comme sur « stop ».
     « Suis-moi » dit pendant qu'il parle ne part pas : attendre qu'il se taise, ou le taper. Un ordre en attente est
     oublié (redire « suis-moi ») au bout de 30 s, par tout STOP, **Route ON**, la pause du chat ou le corps sûr
     pas armé, et si Didier n'a pas fini en 5 s de transcrire ce qu'il a entendu en parlant. Sim seulement
     (`CHAT_SUIVI`, surcouches banc et tête, avec `CHAT_MOUVEMENT`).
  4. Au clavier : **Entrée** met le curseur dans le champ de texte (« Dire » envoie) ; **Échap** en
     sort, les flèches marchent de nouveau ; **Échap** partout ailleurs = **STOP**. Un « stop » tapé
     (« Didier, arrête ! » aussi, mais rien d'autre dans la phrase) arrête tout de suite, même pendant que Didier
     parle ou réfléchit : il se tait, puis répond (T231). Chat OFF aussi ; la réponse attend alors la reprise. « Ne me suis plus » tapé coupe le suivi
     tout de suite aussi, sans le faire taire. Ce que tu avais tapé AVANT le « stop » ne fait plus rien partir.
  À côté du bouton, un texte (`follow_info`) dit ce qu'il fait, ou pourquoi il s'est arrêté. « refusé : le
  corps sûr n'est pas armé » : « Réarmer ». « la route n'a pas été coupée à temps » : elle conduit encore.
  « la vision n'est pas sur la caméra de Didier (Gazebo) » : bouton « Gazebo » du panneau caméra, puis
  recliquer ; s'il est déjà choisi, la vision n'a pas encore démarré.
  « personne perdue depuis 10 s » (ou 30 s, s'il a tourné entre-temps) : se montrer, puis recliquer.
  « il n'arrive pas à se tourner vers toi » : 30 s sans l'avoir vu, et il tournait encore ; cesser de tourner autour de lui, ou chercher ce qui retient les roues.
  « position de David ou cap de Didier inconnu » : `scene/partenaire` ou `ground_truth/odom` est muet.

**2. La tête** (`machines/sim/`, surcouche banc) :
`CHAT=true docker compose -f docker-compose.yml -f docker-compose.banc.yml up -d vision` — puis,
depuis la page scène, persona **mauvaisefoi**.
- Au **casque Bluetooth** (M50, profil HFP — réglages du 22/10, banc PC
  seulement, le Pi n'est pas touché) : micro atténué de 12 dB dans
  `asound-pc.conf` (sinon le gate anti-sono bloque la voix) et
  `CHAT_VAD_FACTOR=6` (le souffle du micro BT fluctue, à 1,3 la fin de phrase
  n'est jamais détectée). `CHAT_PARTENAIRE=David` : Didier sait qu'il parle à
  David, pas à un passant.
  **08/11** : atténuation passée à **×0,075** (la voix dépassait encore le seuil
  « sono » du gate) et `CHAT_MICRO_CONFIANCE=true` (défaut du compose x86) : au
  casque c'est David qui parle, le gate « source audio vivante » n'est pas construit —
  sinon chaque geste muet du sélecteur de jeu fermait le micro (1 phrase sur 10).
  Ligne attendue au démarrage : « micro de confiance : gate … désactivé ».
- ⚠️ Tant que l'image vision n'est pas rebâtie avec `av>=14,<15`, chaque
  `compose up` qui RECRÉE le conteneur remet PyAV 19 (whisper casse, STT
  vide) : `docker exec didier-sim-vision pip install
  --break-system-packages --only-binary=:all: "av>=14,<15"` puis
  `docker restart didier-sim-vision`.

**Depuis un téléphone ou une tablette** : `python3 machines/robot/scripts/rehearsal/publier_nom_sim.py`
(sur le PC, laisser tourner) publie **`didier-sim.local`** → la page devient
http://didier-sim.local:8765/scene sur tout le réseau. Sans sudo ni avahi-utils
(D-Bus direct vers le démon avahi). ⚠️ Jamais `didier.local` : c'est le nom du
VRAI robot (alias publié par le Pi, visé par la télécommande) — le script le refuse.

**Son et micro de Didier** — choisis AUTOMATIQUEMENT à chaque `seance-chantiers.sh` (18/11) :
```bash
python3 machines/sim/banc-vision/audio_banc.py               # état : qui est branché à quoi
python3 machines/sim/banc-vision/audio_banc.py choisir auto  # ce que fait la séance (~40 s si aucun casque)
python3 machines/sim/banc-vision/audio_banc.py choisir M50   # forcer un casque, ou « defaut »
```
`auto` essaie les casques Bluetooth appairés, ÉCOUTE chaque micro 2 s et écarte les muets
(Scarlett sans micro branché, carte USB vide), puis prend : ReSpeaker > micro du casque > micro
USB > micro interne du PC ; sortie : casque > sortie son d'Ubuntu. Le choix est affiché, avec
un ⚠️ si le micro du PC peut entendre Didier. Ensuite il redémarre la tête (`--sans-redemarrer`
pour l'éviter). Vécu le 18/11 : sans ce choix, le M50 éteint faisait retomber PipeWire EN
SILENCE sur un micro muet ou sur le micro du PC (transcription lente, tours vides).

**Sons des séquences (lot B1, 25/12)** — en séance, ils sortent sur la MÊME sortie que la voix.
La surcouche banc donne au conteneur `robot` le socket PipeWire, `asound-pc.conf` et un faux
`mpg123` (`machines/sim/robot/mpg123`, qui joue par `ffplay`) : le lecteur du robot vise une carte
écrite en dur (`alsa:hw:0,0`) et ne décode pas le WAV. Un changement de sortie (`audio_banc.py`)
est suivi au son suivant, sans redémarrer `robot`. Séance muette (`--muet`) : `robot/mpg123-muet`,
rien ne sort. Sans surcouche banc (fumée) : inchangé, aucun son.
Limites :
- un « stop », dit ou cliqué, coupe le son en moins d'une demi-seconde (mesuré en sim le 25/12 pour la
  page) ; dit à voix haute, il coupe aussi la séquence en scène, même lancée depuis la page (T175) ;
- avec le micro de confiance (défaut du banc, `CHAT_MICRO_CONFIANCE=true`), un son de séquence ne
  ferme PAS le micro : sur haut-parleurs, Didier peut s'entendre ; au casque, sans effet ;
- ce n'est pas le son du robot réel : le Pi garde `mpg123` et sa carte.

Vérifier à la main, séance lancée (ce son doit s'entendre ; en `--muet`, silence) :
```bash
docker exec didier-sim-robot mpg123 -q /home/ros2_ws/src/robot/medias/audios/bugs-joues/demarrage.wav
```

**Onglet « Audio » de la page scène (22/11)** — « suis-je branché, le son entre-t-il et sort-il ? »
sans ouvrir de terminal. Bouton **🟢/🟠/🔴 Audio** dans le bandeau (clic = ouvre l'onglet, colonne de
droite) : verdict + action à faire (« casque « M50 » déconnecté : allume-le, puis Re-détecter »,
« micro coupé (muet) », « micro plat depuis 3 s », « Parole OFF », « pas de casque : le micro peut
entendre Didier »…), micro et sortie utilisés, vumètre, témoins « Didier m'entend » / « Didier
parle », et deux boutons (avoir la main) :
- **Tester le son** : bip de 0,35 s joué par la tête (`aplay -D mixette` dans `didier-sim-vision`,
  la chaîne exacte de sa voix) ;
- **Re-détecter** : `audio_banc.py choisir auto --sans-redemarrer`, puis Parole OFF → ON pour que
  la tête rouvre son micro sur le nouveau choix (~5 à 40 s selon les casques à essayer ; la tête
  n'est PAS redémarrée, la personnalité reste). Parole OFF au départ : rien n'est rallumé.
Derrière : la veille HÔTE `machines/sim/banc-vision/audio_veille.py` (127.0.0.1:8767, lancée et
arrêtée par `seance-chantiers.sh`, journal `~/tmp/didier/sim/audio-veille.log`) ; « veille
injoignable » en rouge = la relancer : `python3 machines/sim/banc-vision/audio_veille.py`.
Le vumètre montre le niveau brut du micro (avant l'atténuation ×0,075 de la tête).
Vécu le 22/11 au premier essai : M50 connecté, mais la tête écoutait le micro interne (muet) — le
choix automatique du début de séance avait écarté le micro du casque parce qu'il était SILENCIEUX
pendant la mesure (un micro BT en HFP rend des zéros quand personne ne parle). Corrigé : le micro
d'un casque connecté n'est plus jugé au silence, `auto` attend la carte et l'entrée Bluetooth de
PipeWire, et l'onglet dit la vraie cause : « casque « M50 » connecté mais son micro n'est pas
utilisé → Re-détecter » (de même pour la sortie).

**3. La page scène** : http://localhost:8765/scene — un poste de jeu qui tient
dans l'écran (disposition du 27/12, `packages/didier_web/README.md`, « la disposition ») :
- **à gauche, la scène** : une grande vue, les autres en vignettes. **Cliquer une vignette
  l'agrandit** ; le choix est retenu par le navigateur. ⟳ recharge un flux, ⚙ (visage) change
  l'adresse du flux visage ;
- **sous l'image, la barre de jeu**, toujours visible : ce que Didier fait et pourquoi, les ordres,
  la **route** et sa vitesse, **GO** et le gros **STOP rouge**. Le corps sûr en alerte s'y affiche aussi ;
- **à droite, cinq onglets** : **Jouer** (conversation, « Dire », consigne de jeu), **Bugs**,
  **Réglages** (personnalité, vision, corps sûr, appareils), **Coulisses**, **Technique** (audio,
  oreille de Didier, éditeur, liaison). Une pastille signale ce qui bouge dans un onglet fermé ;
- chaque paire ON/OFF est un contrôle segmenté : le segment **vert est l'état réel** (il arrive
  avec ~2 s de retard), pas le dernier clic ;
- **bandeau** : mode, connexion, prise de main, **Séance** (Finir et son
  badge — depuis le 09/12, c'est le **GO** sous l'image qui lance la séance qui attend, sim seulement — dans le bandeau depuis le 28/11, lot S3, pour l'avoir sans
  défiler), un **⚠ n** quand des erreurs récentes existent (clic = liste), et le ticket ;
- sur **téléphone** : une colonne (vues, barre de jeu, onglets) et **STOP collé en bas de l'écran**.

Puis **Route ON**, vitesse au curseur (ou au fader de la vraie télécommande en
`ROS_DOMAIN_ID=43 SLIDERS_PROFILE=repetition`), **GO** (il lance la séance, 09/12). La page
n'affiche **pas** les pannes tirées : David joue sans savoir.
- **Badges de retour (31/10)** : à côté de Séance (bandeau), « séance : en attente /
  en cours / terminée » (topic latché `rehearsal/state`, publié par le
  régisseur) — inutile de recliquer GO tant qu'il ne dit pas « en cours ».
  À côté de « route en marche », un badge orange **« arrêt vocal — bouger le
  curseur ou dire « avance » en séance »** apparaît quand un « stop » dit à voix
  haute retient Didier (route_speed 0) : le « go » vocal est ignoré hors
  séance, d'où un Didier figé sous un « route en marche » trompeur. Il se lève
  en bougeant le curseur, par un « avance » en séance, ou à la fin/abort de la
  séance. Ces badges ne portent jamais d'info de panne ni de lubie.
- **Vision (31/10)** : groupe « Vision » (sim seulement) — boutons ON/OFF de la webcam
  (`camera_enable`) et badge d'état réel (`camera_state`, latché par la tête
  vision). Caméra coupée : la vue « Ce qu'il voit » affiche « caméra
  coupée » au lieu d'une image figée. **Source des images** : boutons « Webcam
  PC » / « Gazebo » (`camera_source`, à chaud), surlignage d'après la
  source réellement utilisée (`camera_source_state`) ; le bouton Gazebo n'apparaît
  que si la vision annonce « gazebo » (`camera_sources`, ex. `["webcam","gazebo"]`).
  Le titre de la vue indique la source courante : « (webcam) » ou « (Gazebo) ».
- Deux bugs demandent une **réaction de David** : après un *reboot sans
  reprise* (Didier reste planté, route OFF après le respawn), c'est lui qui
  relance (**route on**) — et tant que la route est OFF, un reboot suivant ne
  relance pas non plus (politique du régisseur : jamais contre une route OFF).
  Tué **en plein geste** (ou pendant le pivot d'une lubie), le pilote de route ne dit jamais l'issue : à sa renaissance (cause
  « boot ») le jeu déclare le geste abandonné (« ton corps redémarrait ») et n'arme aucune reprise (T160).
  Régisseur mort ou figé plus de 1 s : le pilote coupe de lui-même (« régisseur muet » dans son journal, cause
  « muet »). C'est comme un STOP de David : rien ne repart sans son GO, même au retour du régisseur. Figé, il revient de
  lui-même ; **mort, il ne renaît pas seul** : relancer la répétition, puis GO (T274).
  Relancé seul, il reprend du pilote la vitesse que David avait réglée, et son arrêt s'il y en avait un (T280).
  Si le GO ne suffit pas (STOP en plein trajet, puis régisseur relancé : T281), remettre **Route ON**, puis GO.
  Un arrêt vocal se lève en **bougeant** le fader/slider (une valeur identique ne
  lève rien : le régisseur remet aussitôt le pilote à 0), ou par « go ».

**Ticket « Noter un problème » (08/11)** : champ du bandeau de la page scène, utilisable sans
la main. Le pont écrit un JSON dans `log/tickets/` (texte, heure, topics visibles — jamais
les topics masqués). Depuis L4c, la tuile **Bug** de la télécommande (écran Ordres) ou la touche du
gant en écrit un aussi, par le topic `ticket` (origine `telecommande`, même pare-rafale de 2 s). En sim, `log/` est monté sur le PC : `~/tmp/didier/sim/log/`
(gitignoré, partagé par `monde` et `robot` depuis L2b), il survit aux recréations des conteneurs. Le ramasseur qui les range avec les
journaux reste à faire (`docs/seances/2026-11-08-a1-casque.md` #11).

**4. Après** : le journal JSONL de la séance est dans
`/home/ros2_ws/log/rehearsal/` du conteneur `monde` (`~/tmp/didier/sim/log/rehearsal/` sur le PC ; ce qui a été tiré, quand) ;
`machines/robot/scripts/rehearsal/carte_seance.py` en fait la carte.

**Vérification technique rejouable** (sans la tête, dans le conteneur `monde`, étapes 1
faites, route OFF) : `docker exec didier-sim-monde bash /home/ros2_ws/validate-rehearsal-chantiers.sh`
(≈ 15 min, 12 verdicts depuis L5-3b : départ, arrivée au pied de la Titan, POI dans
l'ordre, pannes chat publiées, couverture des 20 bugs ; les verdicts des lubies écrites du
scénario sont partis avec elles, T55. Son va-et-vient du fader fausse la mesure : T57).

**Vue 3D à la demande** : `docker exec -d didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && gz sim -g'`
(clic droit sur Didier → Follow ; ne pas fermer la fenêtre pendant la séance).

⚠️ **Piège du PC de dev (14/10) : le CLI `ros2` est capricieux, les nodes non.**
Avec ~50 conteneurs et autant d'interfaces, FastDDS logue des erreurs
multicast (`Error setting socket option (IP_ADD_MEMBERSHIP)`) et un
`ros2 topic pub -1` / `ros2 topic echo --once` lancé à la main (topic préfixé
`/didier/…` depuis L1b) part souvent
AVANT d'être découvert : `route on` perdu, Didier immobile, `ros2 topic list`
incomplet — alors que les nodes entre eux (régisseur, route_driver, chat_node,
pont web) se parlent sans perte. Règles : commander la séance depuis la **page
scène** ou la télécommande (publieurs longue durée), pas au CLI ; dans un
script, envoyer des **salves** (`-t 10 -r 2`) de commandes idempotentes et
vérifier **par l'effet** (odométrie, journal), jamais par un `echo --once` —
les épreuves lisent par l'enregistreur rclpy depuis le 16/11 (§ Mesures des épreuves).

## Séance A1 — le sélecteur de jeu décide (lot A1, 02/11, SIM-ONLY)

Le sélecteur de jeu (`theatre-robot/packages/didier_jeu`, spec
`theatre-robot/docs/spec-A1-selecteur-de-jeu.md`) est **le seul décideur du
corps**. La bouche dépose des intentions, son « stop » est relayé sans arbitrage,
et le régisseur arbitre puis ordonne. Même monde, même page scène que la séance
Chantiers (même launch : depuis L5-3, le régisseur écoute toujours `jeu/chat_move`) ; une
différence : un **scénario vide** `jeu-a1` (0 bug, 0 lubie : les lubies viennent du
sélecteur). Tout se passe sur le domaine **43** ; `jeu_node` refuse de démarrer ailleurs.

```bash
cd machines/sim
WORLD=chantiers REHEARSAL=true FACE=true HEADLESS=true docker compose up -d
docker exec -d didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 launch didier_jeu jeu.launch.py route:=chantiers scenario:=jeu-a1'
docker exec -d didier-sim-robot bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 run didier_core gaze_follower --ros-args -r __ns:=/didier'
```
- `jeu.launch.py` démarre le sélecteur (`jeu_node`, respawn) avec la répétition qu'il
  inclut ; c'est le seul point d'entrée (lot L5-3) : jamais `rehearsal.launch.py` seul, le
  régisseur n'entendrait que le « stop » de David (T190), ni son go ni un geste. Si le répertoire de séquences est illisible, il
  démarre en **mode dégradé** (relais stop/go seul, ligne `degrade` au journal) :
  l'arrêt vocal passe toujours, et coupe aussi la séquence en cours.
- L'image `monde` contient `ros-jazzy-py-trees` ; le code de `didier_jeu` est monté en volume et
  rebâti à chaque démarrage.
- Page scène http://localhost:8765/scene : **Route ON**, **GO** (lance la séance qui attend, 09/12). La séance
  doit être lancée, car le régisseur ignore un « go » hors séance, et c'est par
  ce « go » que Didier repart après SES arrêts. Le panneau **« Jeu »** (sim
  seulement) montre l'intention en cours avec son pourquoi et le temps restant,
  les jauges, les 20 dernières lignes du journal (repliées sous « Journal du
  jeu »), et sept boutons : va là
  (objet, ou dernière piste vue), joue avec lui, ignore, reviens, plus lent,
  STOP et GO (deux boutons distincts ; depuis L4c, la touche **allumée** dit l'état : STOP à
  anneau blanc = retenu par David jusqu'au GO, GO vert = en route ou en plein geste, aucune = pas
  de retour du robot, séance pas lancée (« GO la lance »), retenu par le corps sûr, ou **arrêté par
  Didier** avec sa raison et « repart seul dans N s » (09/12 : c'était « en route ») — affichage seul, `didier_web/paire_jeu.py`). La page envoie un battement (`presence`)
  tant que l'onglet est visible et qu'elle a la main (la télécommande n'en envoie plus : D23). **Deux boutons STOP, à ne pas
  confondre** (28/11, roues d'abord pour les deux ; détail dans `docs/interfaces.md`,
  `stop_all` et `scene_stop`) :
  - le **gros STOP rouge du panneau « Jeu »** (page scène, `scene_stop`) : Twist nul,
    `animation=false` (coupe les pistes roues des séquences), stop du sélecteur
    (verrou console de David), puis arrêt du son. Rien d'autre : la route reste ON, la séance continue, et
    **GO** fait repartir Didier. Un « go » dit à voix haute ne relance jamais ce stop :
    seul GO le fait ;
  - le **STOP de la régie** (page `/`, `stop_all`) : arrêt GÉNÉRAL — Twist nul, Route OFF,
    stop du sélecteur, fin de séance, `animation=false`, puis audio, visage, servos et
    appareils. Pour repartir : Route ON, GO (la séance est « terminée » : GO de la page la rejoue).
  Si un envoi rate, le bouton flashe en échec et le journal d'erreurs nomme les topics.
- **Reprise** : après un arrêt de sa part, Didier repart seul après **90 s de
  silence**, et toute parole entendue relance le compte. Jamais après un stop ni
  une Route OFF de David.
- **Geste refusé** (15/11) : une demande de geste que le régisseur refuse
  (objet sans tour, inconnu, trop loin…), que le sélecteur ne transmet pas
  (ligne `refus` au journal du jeu : arrêté, fatigué, « trop tôt » moins de
  10 s après un autre déplacement…) ou qui reste sans réponse 8 s : Didier **dit** qu'il
  ne l'a pas fait, en personnage, et n'affirme jamais l'avoir fait. Le chat
  journalise `tâche : geste refusé (<effet>/<raison>, <source>)`. Le prompt
  ne propose plus de faire le tour que des objets qui en ont un
  (`chantiers_tours.yaml`).
- **Route après un geste** (15/11 ; lot S1, 25/11 : une seule reprise) : après un geste
  demandé par la bouche (aller voir, tour, pivot, avancer), fini ou échoué, Didier
  **rejoint sa route tout seul** après un silence tiré entre 10 et 40 s (`reprise.min_s`
  / `max_s`) ; toute parole de David remet ce silence à zéro. Journal du jeu :
  « … → il repartira après 23,4 s de silence » (`reprise_armee`) puis « reprise : il
  repart de lui-même (geste terminé, après 23,4 s de silence) ». Un STOP de David (voix
  ou console), une Route OFF ou un `go` de David l'annule ; un nouveau geste le fait
  attendre. « En route » dit par David repart tout de suite. Inutile de recliquer
  Route ON, mais la séance doit être **démarrée** (hors séance, le sélecteur ne relance
  pas un arrêt de fin de geste : journal du jeu `reprise_annulee … hors séance`, R2).
- **Ordres et propositions** (lot S1, 25/11, `docs/spec-S1-ordres-propositions.md`) :
  un mot d'arrêt (« stop », « arrête ») est un **ordre** de David : il verrouille
  jusqu'à SON « go » (console, ou « en route » dit à Didier). Un STOP de la console ne
  se lève QUE par le GO de la console ; une Route OFF se lève en remettant la route
  ON (R3). Le « stop » que le
  LLM décide de lui-même (clé `marche`, tour humain ou continuation) est une
  **proposition** : Didier s'arrête, sans verrou, et repart seul après le silence —
  s'il exécutait un geste demandé par David, ce geste repart à la place (R4). Un
  ordre de la console part au tick suivant, même pendant une expression (R6). Hors
  séance, Didier ne prend aucune initiative (R2), mais tout « stop » s'applique et
  ce que David demande s'exécute (R1) ; la fin de séance garde l'arrêt vocal, le
  « go » de David le lève. Un tour spontané ne bouge plus jamais le corps. Le
  sélecteur tournant toujours (L5-3), il est le seul à produire des lubies : celles écrites
  au scénario sont supprimées (L5-3b, T55).
- **« Regarde ça »** (lot « texte raccord », 18/11) : « regarde », « tu as vu ? »,
  « il y a une lettre sur le banc, tu pourrais regarder » → Didier s'arrête, tourne
  la tête, puis **repart seul** après le silence tiré (même reprise, lot S1) ; journal
  du jeu : `pause_regard`, `reprise_armee`, puis « reprise : il repart de lui-même
  (regard terminé, après … de silence) ». Il ne part jamais « aller voir » pour un simple « regarde ». Après un
  geste refusé, sa réplique est contrôlée avant d'être dite (journal du chat :
  `Réplique contrôlée REJETÉE …` puis la régénérée, ou le repli « Non, je n'ai pas
  pu : je n'ai pas bougé d'ici. ») et la tâche se ferme `échec : geste refusé ou abandonné`.
- **Tableau des objets** (lot O1, 18/11 ; remplace les « distances » du 15/11) :
  `didier_perception/objets_node` (conteneur `vision`) publie `scene/objets`, la seule
  vérité sur les objets — distance, côté, « en vue » (champ ±30°, 15 m), `atteignable`
  (≤ 10 m). La bouche reçoit « ce qui t'entoure » (ce qu'elle voit, ce qui est autour,
  un résumé de ce qui est plus loin) ; un « aller voir » ou « faire le tour » vers un
  objet pas ici ou hors d'atteinte n'est jamais publié, Didier dit où il est (« il est
  à 22 m devant toi »). Chaque geste porte l'`id` de l'objet (`carte/banc`), lu par le
  sélecteur et la régie. La console (« va là ») n'est pas soumise à `atteignable`.
  Revue O1 (19/11) : Didier s'arrête à une distance qui tient compte de la TAILLE de
  l'objet (banc 2,1 m du centre, 2,5 m si la taille est inconnue) ; un tableau muet 3 s
  (ou jamais reçu) vaut tableau vide chez TOUS les lecteurs. Épreuve sim isolée :
  `docker exec didier-sim-monde bash /home/ros2_ws/validate-objets.sh` (13 verdicts : E1a-e,
  E2a-e, E4a-c ; `jeu.launch.py` et `objets_node` lancés ; aussi phase `objets` de la
  fumée). Voir le tableau : `ros2 topic echo --qos-durability transient_local /didier/scene/objets
  theatre_interfaces/msg/StringTime --once` (CLI : préfixer, type explicite).
- **Perception** : en A1, elle est **scriptée**. Une personne se simule à la main :
  `ros2 topic pub -r 16 /didier/vision/person_box geometry_msgs/msg/PointStamped "{point: {x: 0.3, y: 0.4, z: 0.9}}"`.
  On peut aussi brancher la tête vision et sa webcam.
- **Journal « pourquoi »** (à relire avec David, ligne par ligne) :
  `/home/ros2_ws/log/jeu/<horodatage>_<pid>_jeu.jsonl` dans le conteneur `monde`
  (format boîte noire, une ligne par décision, maintien, refus ou relais).
- Les réglages (`packages/didier_jeu/config/reglages.yaml`) sont des valeurs de
  départ, gravées en test : un réglage se change donc en touchant
  `test_reglages.py`.

**Vérification rejouable** (dans le conteneur `monde`, les commandes ci-dessus
lancées ; ≈ 17 min ; le script fait lui-même la mise en route et échoue s'il
ne lit pas `route_state`) :
`docker exec didier-sim-monde bash /home/ros2_ws/validate-jeu-a1.sh`.
Le script contient sa propre perception scriptée et joue la console et la bouche ;
il rend T1-T7 (spec §6) et un code de retour. T2 vérifie aussi que l'impro reste
allumée tout le jeu, puis qu'éteinte à la fin elle ne laisse passer aucune initiative en 60 s. La séance Chantiers est vérifiée par
`validate-rehearsal-chantiers.sh` (V-R3), elle aussi avec le sélecteur depuis L5-3 ; ses
verdicts sur les lubies du scénario sont supprimés avec elles (L5-3b, `docs/tickets.md`, T55).

## Corps sûr — le filtre des roues autonomes (lot A0-4, 20/11)

Spec `docs/spec-A0-corps-sur.md` ; package `packages/didier_corps_sur` (son README : contrat,
conventions, mutants, points ouverts). Le nœud `/didier/corps_sur` est lancé par
`drive.launch.py` (sans relance) DEVANT `twist_mux` : `cmd_vel_anim`, `cmd_vel_follow` et
`cmd_vel_web` sont des DEMANDES, le mux lit `cmd_vel_*_sur`. `cmd_vel_remote` n'y passe pas.

- **Configurations** : sim = `machines/sim/robot/corps_sur.yaml` (passée par l'entrée du conteneur
  `robot`, refusée hors domaine 43) ; robot = `machines/robot/corps_sur.yaml` (défaut du lancement,
  `src/robot/conf/corps_sur.yaml` sur le Pi). Toute valeur changée = son test gravé
  (`test_configs_machines.py`) dans le même commit.
- **Lire l'état** (latché, `--qos-durability transient_local` obligatoire, sinon rien) :
  `ros2 topic echo --qos-durability transient_local --qos-reliability reliable /didier/corps_sur/etat theatre_interfaces/msg/StringTime`
  ; diagnostics à 1 Hz sur `/didier/diagnostics` (âge du dernier balayage, rayons, points
  valides, dernier refus par canal, durée du rappel `scan`).
- **Réarmer** après un VERROU (capteur perdu, superviseur perdu, `e_stop`) : la cause doit avoir
  disparu et le lidar être sain depuis 1 s, sinon refus journalisé —
  `ros2 topic pub --once /didier/corps_sur/rearmer std_msgs/msg/Empty "{}"`. Relâcher `e_stop`
  rend la télécommande, PAS l'autonomie. **Depuis la page scène (A0-5, 24/11)** : groupe « Corps
  sûr » (robot ET sim), badge d'état (armé / démarrage / VERROU / pause, avec la cause), ligne
  zone · obstacle le plus proche · régions vues, bouton **Réarmer** actif seulement en VERROU et
  avec la main — inactif, la page dit pourquoi sous le bouton (S3, 28/11) : « prends la main
  d'abord pour réarmer », ou « rien à réarmer : … » hors VERROU ; 2,5 s après, la page dit « réarmé » ou « refusé : cause encore là ». Sur le Pi :
  `~/ros2_ws/src/robot/conf/scripts/rearmer-corps-sur.sh`. La page montre le DERNIER état publié
  (à chaque changement) : elle ne voit pas un nœud mort.
- **Sur le robot sans lidar** (aujourd'hui) : DEMARRAGE `capteur_absent` permanent, aucune
  source autonome ne fait tourner les roues ; la télécommande conduit comme avant.
- **Épreuves CS** (monde `stage` OBLIGATOIRE : obstacle et passant scriptés) :
  `HEADLESS=true WORLD=stage docker compose up -d` puis
  `docker exec didier-sim-monde bash /home/ros2_ws/validate-corps-sur.sh` (25 verdicts, ≈ 15 min ;
  sous-ensemble : `docker exec -e CS_SEULEMENT=CS2,CS3 …`). L'épreuve relance le nœud depuis
  `monde` (journal : `log/corps-sur-cs.log`), fige `pont_lidar` (SIGSTOP), tue le filtre : en fin
  d'épreuve la configuration de la sim est remise et vérifiée, mais c'est le nœud relancé par
  l'épreuve qui tourne — pour retrouver le bringup intact, relancer la sim.
- **Pièges** : un `ros2 topic pub` sur `cmd_vel_follow` ne fait plus bouger Didier sans lidar
  sain (sim : `pont_lidar` vivant) ; pour conduire sans filtre, `cmd_vel_remote` (la
  télécommande). Une pause des conteneurs (garde thermique) fige l'horloge simulée ET le pilote :
  sans conséquence sur les mesures, mais une fumée rouge après des pauses se RELANCE.
- **Le corps sûr du bringup dans la fumée** (21/11) : avant edition, V-R3, A1, OBJ et CONV,
  `machines/sim/corps_sur_bringup.py` (lancé dans `monde`) exige ARME sur le terrain `sim`. Il
  réarme un VERROU `capteur_perdu` spontané (nœud figé par la charge du PC), lui seul, deux fois
  au plus par épreuve, et le dit sur la page. Tout autre état rend l'épreuve rouge, avec l'état lu
  (`corps-sur-bringup.log`). Un verrou né pendant l'épreuve est dit sur la page. Le journal
  complet du conteneur robot d'un rouge est dans `conteneur-<phase>.tar.gz` (`robot-docker.log`).
  Les `docker-didier-sim-*.log` du brut ne sont que la capture du DÉMARRAGE : ils s'arrêtent dès
  que colcon a fini.

## Fumée automatique — la sim rejouée toute seule (lot F, 07/11)

**Sur GitHub Actions : la fumée de LOGIQUE, à chaque PR (F2, 28/11).** `.github/workflows/fumee.yml`
se déclenche sur toute PR vers `main` et tout push sur `main` (sauf doc seule : `docs/**`,
`**/*.md`), et à la main (`gh workflow run fumee.yml --ref <branche> [-f ref=<sha>]`) ; une
nouvelle poussée annule la passe en cours de la même ref. Il lance le programme F1
(`python3 -u -m fumee --rev <commit extrait> --famille logique --profil aucun`) sur un runner
gratuit (4 vCPU, sans carte graphique, Gazebo sous Xvfb). Pourquoi la famille seulement : ces
runners tournent à RTF 0,68-0,76 (28/11), sous le seuil de 0,8 ; la sonde rtf arrêtait tout et
aucune épreuve n'était jouée. `--famille logique` joue les épreuves qui ne dépendent ni de
l'horloge simulée ni de la conduite — **namespace, catalogue, parle, machines, audio** (champ
`famille = "logique"` de `plan.toml`, scripts relus le 28/11) — avec `image` et `demarrage`,
**sans sonde rtf** (ni exigée ni bloquante). `edition` en est exclue (corps sûr armé exigé, piste de
roues jouée par la chaîne roues en `use_sim_time`), comme `corps_sur`, `chantiers`, `a1`, `objets`
et `conversation` : le **comportement** se juge sur le PC, qui reste la fumée de référence.
Verdict : **vert** = job vert ; **rouge** = job en échec ; **invalide** (un gardien a parlé :
registre Docker injoignable, enregistreur mort…) = avertissement, job non en échec ; refus ou
échec du banc = job en échec. Le résumé du run donne le tableau des épreuves ; page,
`resultat.json` et journaux bruts sont dans l'artefact `fumee-<run>` (30 jours). Adaptations du
runner (toutes par variable, en tête du workflow) : chemins sous `RUNNER_TEMP` (arbre de travail
compris), `FUMEE_COEURS=` vide, `FUMEE_PROFIL=0`, `FUMEE_COMMIT=0`, médias privés vides, frontend
Dockerfile « labs » ; sans `sensors` le thermomètre est absent (gardien de chaleur muet). Aucun
secret n'est posé (aucune épreuve jouée ici n'en consomme) ; les valeurs de `ANTHROPIC_API_KEY` et
`OPENROUTER_API_KEY`, si elles existent, servent seulement à fouiller les artefacts avant
publication. Historique : fumée complète verte le 22/11 (RTF 0,896, 13/13), à la main seulement
du 28/11 au matin jusqu'à F2. Étude : `docs/etudes/etude-fumee.md` §8 bis.

Un programme (`python3 -m fumee`, `machines/sim/fumee/`, zéro token) rejoue sur `origin/main` toutes
les épreuves de la sim et compare chaque compteur à une valeur **gravée dans son plan**
(`machines/sim/fumee/plan.toml`) : namespace 5, catalogue 4, `parle` 3 états, édition 13, machines 6,
sono 12, audio 10, corps sûr 25, pannes 12, V-R3 12 (21 avant L5-3b), A1 18, bugs 73, objets 13, conversation 20. Il
**mesure, il ne juge pas** ; un agent n'intervient que pour lire une page rouge. Pourquoi :
l'environnement bouge sans commit (paquets Gazebo, Docker, charge du PC — V-R3 est tombé de 21/21 à
18/21 le 06/11 sans régression du code) et chaque lot payait ≈ 1 h d'épreuves. L'ancien script
bash `fumee.sh` (1 180 lignes) a été supprimé en F3 (29/11).

### Le programme : `python3 -m fumee` (lot F1, 25/11 ; seul programme depuis F3, 29/11)

Il a remplacé `fumee.sh` (spec `docs/spec-F1-programme-fumee.md`, §8). **La minuterie de nuit le lance**
(`--minuterie`, depuis F2 le 28/11 ; ci-dessous). Python 3.12, bibliothèque standard
seule, code dans `machines/sim/fumee/`, plan d'épreuves dans `machines/sim/fumee/plan.toml`
(valeurs attendues, motifs, délais, sim de chaque épreuve, bloquants).

```bash
cd machines/sim && python3 -m fumee                   # tout le plan, sur origin/main à jour
python3 -m fumee --rev ma-branche                     # une branche : les épreuves de ses chemins touchés (F2), statut sur la PR
python3 -m fumee --rev ma-branche --tout              # une branche, tout le plan (reste un essai)
python3 -m fumee --rev ma-branche --epreuves a1       # une révision, une épreuve (+ image, demarrage, rtf)
python3 -m fumee --rev ma-branche --famille logique   # la fumée du runner GitHub : SANS sonde rtf (F2)
systemd-run --user -p KillMode=mixed --working-directory=$PWD python3 -u -m fumee --rev ma-branche   # détachée ; « systemctl --user stop » arrête aussi la sim
# Journal dans un fichier : -p StandardOutput=file:<fichier> -p StandardError=file:<fichier>, JAMAIS « bash -c "… > fichier" » :
# KillMode=mixed envoie SIGTERM au bash seul, le programme reçoit SIGKILL, et sim, verrou et cœurs restent (vu le 28/11)
python3 -m fumee --rev '#42'                          # une PR
python3 -m fumee --reprendre                          # même sha : vertes gardées, le reste rejoué
python3 -m fumee --hors-ligne                         # aussi détecté seul (DNS de github.com)
python3 -m fumee --profil performance                 # profil fixe (défaut balanced) ; aucun = ni profil ni ventilateurs touchés
python3 -m fumee --minuterie                          # la fumée de nuit (didier-fumee.service) : seulement si due
```

- **`--minuterie`** (F2, 28/11 ; `didier-fumee.service`, toutes les 30 min) : tout le plan sur
  `origin/main`, jamais une autre révision ni une sélection (refusé). Décision « due ? » (règles plus
  bas) de `fumee_page.py due`, **sur `origin/main` à jour** (`git fetch` d'abord, `--ref origin/main` :
  la branche `main` locale du checkout n'avance pas hors de main) ; pas due ou bloquée → rien ; banc pas sain (autre fumée,
  verrou « sim occupée », conteneur vivant, charge, RTF, **plage sans commit** du fichier local
  `~/.config/didier/plages-sans-commit`, `FUMEE_PLAGES`) → « reporté » au journal, sans page, code 0 ;
  rappel `notify-send` + ligne RAPPEL si elle est due depuis plus de 2 jours et reportée, ou bloquée
  (au plus toutes les 12 h, `dernier-rappel` commun) ; notification du verdict à la fin. **Ce qui
  change** : le checkout de David peut être sur n'importe quelle branche (l'arbre de la fumée porte
  la révision) ; la page s'écrit dans son `docs/fumee`, commitée, **seulement s'il est sur la
  branche `main`** — sinon (F2, 29/11) sous `~/tmp/didier/fumee-essais/`, où « due ? » la relit.
  Rouge (1) et invalide (3) ne mettent pas l'unité en échec. Le programme n'éteint jamais le PC.

- **Arbre de travail à lui** : `~/tmp/didier/fumee-arbre` (worktree git, `FUMEE_ARBRE`), remis
  exactement sur la révision à chaque fumée ; jamais le checkout de David (seul `docs/fumee` y est
  écrit, et commité seulement si ce checkout est sur `main`, pour une fumée complète sur main).
- **Trois verdicts** par épreuve : **vert** (compteur = valeur gravée, code 0), **rouge** (compteur
  faux, banc sain : c'est Didier), **invalide** (pastille orange : un gardien a parlé — paquet CPU
  ≥ 85 °C, temps réel < 0,8 deux fois à 2 min d'écart, enregistreur des captures mort, image à
  reconstruire hors ligne, registre Docker injoignable, page scène ouverte — T116 : un client web
  extérieur tient l'écriture du pont web, sono et audio sortent « invalide : une page scène est
  ouverte (… connecté à HH:MM) », sans rejeu, et la fumée l'annonce dès le démarrage ; depuis le 29/12 son
  pont web est sur 8764, une page oubliée sur 8765 ne le rejoint plus). Une fumée est rouge dès une rouge, invalide
  s'il y a une invalide et aucune rouge ; une invalide n'est jamais la « dernière verte » et ne
  compte pas comme rouge dans « due ? ». Codes : 0 vert, 1 rouge, 2 refus, 3 invalide.
- **Rejeu** : une épreuve invalidée par la chaleur ou l'enregistreur est tuée, la sim arrêtée
  (journaux récoltés avant), le PC attendu sous 70 °C (20 min au plus ; 80 °C jusqu'au 06/12), puis
  elle est **rejouée seule** sur une sim neuve, deux fois au plus. Un rouge n'est pas rejoué, sauf celui d'une **bloquante** (T11, 30/11, ci-dessous). À **88 °C**, toute la
  fumée s'arrête (jamais au-delà de 90 °C). `FUMEE_THERMOMETRE=<fichier>` (un nombre) remplace
  `sensors`, pour l'essai du §8 seulement.
- **Pauses de chaleur** (06/12, décision de David : « jamais d'impasse, une étape sautée se paie
  deux fois » ; la nuit du 06/12, partie à 73 °C, avait atteint 88 °C pendant `namespace` et tout
  sauté). Une seule valeur de « froid », 70 °C : 60 °C au départ, d'abord retenu, était hors de
  portée au repos (68-74 °C relevés le 06/12, T73). `gardiens.py`, `epreuve._pause` :

  | Paquet CPU | Moment | Action |
  |---|---|---|
  | > 70 °C | avant la 1re épreuve | sim pas lancée, attente **sous 70 °C** |
  | > 80 °C | entre deux épreuves | **sim arrêtée** (journaux récoltés), attente **sous 70 °C**, sim neuve |
  | ≥ 85 °C | pendant une épreuve (relevé **toutes les secondes** depuis le 06/12, T76) | épreuve tuée, sim arrêtée, attente sous 70 °C, **rejeu** (deux au plus) |
  | ≥ 88 °C | n'importe quand | **arrêt de toute la fumée** (inchangé) |
  | 20 min d'attente | toute pause | **invalide** : « PC pas redescendu sous X °C en 20 min (ventilateur en panne ?) » |

  La pause arrête la sim plutôt que de mettre Gazebo en pause : la pause Gazebo figeait les horloges
  (faux rouges, F1) et laissait tourner les nœuds ; sim arrêtée, la charge tombe vraiment, et
  l'épreuve suivante repart sur une sim neuve sondée (temps réel). Chaque décision (départ, début et
  fin de pause avec température et durée, interruption, rejeu et son issue, plafond, arrêt 88 °C)
  est écrite au fil de l'eau au journal de la fumée : `chaleur HH:MM:SS : …`, même format que les
  lignes « profil d'énergie ».
- **Bilan thermique** (06/12, hors verdict vert/rouge) : calculé sur ces mêmes événements
  (`gardiens.bilan`), dans `resultat.json` (`thermique`), sur la page (section « Bilan thermique »)
  et résumé dans `historique.jsonl` (champ `thermique`, absent des fumées d'avant). Mesures :
  température de départ et maximum, pauses (nombre, durée) au départ / entre épreuves / avant
  rejeu, part du temps passé à refroidir, rejeux thermiques et leur issue, plafond, arrêt 88 °C,
  **régime** (profil, courbe forte des ventilateurs posée ou non, cœurs de la sim ; 06/12, champ
  `regime` à la place de `profil` et `bascules_profil`), RTF minimal lu. Verdict : **à adapter** si arrêt 88 °C,
  attente plafonnée ou épreuve encore invalide après ses rejeux (avec une recommandation : ventilateurs
  ou moins de cœurs pour la sim, seuil de pause plus bas ou départ plus froid, épreuve qui chauffe toujours) ;
  **à surveiller** si un rejeu thermique a abouti ou si les pauses font ≥ 10 % de la durée ;
  sinon **efficace** ; sans thermomètre, **non mesuré**.
- **Un rouge n'arrête plus la fumée** : seuls `image`, `demarrage`, `rtf` et `corps_sur` bloquent
  la suite ; toutes les autres rendent leur compteur.
- **Bloquante rouge : rejeu, puis « non probante »** (T11, 30/11 ; le 30/11 à 00:33 `corps_sur` rouge
  avait fait finir la fumée de nuit en 13 min au lieu de 65). Une bloquante rouge est **rejouée une
  fois seule** (mêmes gardes de température qu'un rejeu d'invalide). Verte : la fumée continue,
  la page et les notes disent « rouge puis verte au rejeu (instable) ». Encore rouge : avec
  **`--tout`** (donc `dodo`), les épreuves bloquées sont **quand même lancées** et marquées
  **« non probante (bloquée par corps_sur) »** : jamais comptées vertes, verdict global rouge, rien
  de validé (spec A0 : pas de répétition sur un corps sûr en défaut). Sans `--tout` (ciblée,
  minuterie, branche) : « non lancée » comme avant. Le socle (`image`, `demarrage`, `rtf`) rouge ou
  invalide bloque toujours sans rien lancer. Le résumé de statut ajoute « N non probantes » quand il y en a.
- **Images** : chacune porte l'étiquette `didier.empreinte` (sha256 de ses fichiers de
  `CHEMINS_IMAGES` et du compose ; depuis L3d, 28/11, `images.PAR_IMAGE` est lu dans le compose :
  le contexte du build et les deux listes de `conf`, ou la clé `x-empreinte` du service) ; même empreinte = réutilisée, sinon seule elle est reconstruite
  (`FUMEE_BUILD_ARGS` conservé). Hors ligne : jamais de build, image manquante = invalide.
- **Hors ligne** : pas de `git fetch` (la révision doit être locale), `conversation` « non lancée
  (hors ligne) », jamais rouge.
- Une **sélection** (`--epreuves`, `--famille`) est marquée essai : elle ne devient jamais la référence.
  **Règle (F2, 29/11) : une fumée partielle est toujours un essai ; seule une fumée complète de
  `origin/main` (sha testé = `origin/main`) fait référence.** Une branche, même complète, est un essai.
- **Choix par chemins touchés** (F2, 29/11) : `--rev <branche>` sans `--tout` ni sélection joue les
  épreuves que demandent les fichiers de `git diff origin/main...<sha>` (`[selection]` et `chemins` de
  `fumee/plan.toml`, spec §3 bis) : le script d'une épreuve → elle seule ; le banc (`machines/sim/`,
  dockers, `didier_sim`) ou un chemin inconnu → **tout le plan** ; doc, consignes, CI → rien (que des
  neutres : refus, code 2). Le choix est noté sur la page.
- **Statut sur la PR** (F2, 29/11) : à la fin d'une fumée d'une révision autre que `origin/main`, statut
  de commit `fumee-locale` sur son sha (`gh api`, compte `gh` du PC) : `success` / `failure` / `error`
  et « `vert : 5 vertes, 0 rouges, 0 invalides, 0 non lancées (5 sur 16 du plan), 23 min` ». Public :
  verdict, comptes, durée, **rien d'autre** (ni chemin, ni note, ni lien). Hors ligne ou en échec : en
  file dans `~/.local/state/didier-fumee/statuts/`, envoyé au prochain passage en ligne (la minuterie
  passe toutes les 30 min), abandonné au dixième échec en ligne. Jamais sur GitHub Actions ;
  `FUMEE_STATUT=0` le coupe.
- **File d'attente** (F2, 29/11) : une fumée lancée pendant qu'une autre tourne **attend son tour**
  (ticket dans `~/.local/state/didier-fumee/file/`, premier arrivé premier servi, annoncé une fois),
  jusqu'à 6 h (`FUMEE_VERROU_ATTENTE`, en secondes), puis refuse ; elle ne touche jamais la fumée en
  cours. La minuterie n'attend pas et ne passe jamais devant une fumée en attente (« reporté »).
- **Pages hors du dépôt** : un essai, ou toute fumée quand le dépôt (`FUMEE_DEPOT`, le checkout de
  David par défaut) n'est pas sur la branche `main`, écrit sous `~/tmp/didier/fumee-essais/`, jamais
  dans son `docs/fumee` (28/11 : des pages y étaient tombées sur `etude-visage`). **T12 (30/11)** :
  la page de la fumée de nuit du 30/11 (sha de `origin/main`, `essai` faux : ce n'était PAS un essai)
  est tombée sous `fumee-essais/`, non commitée, parce que `FUMEE_DEPOT` (le dépôt où la page se
  commite) vaut par défaut le checkout de David, qui est sur sa branche de travail et non sur `main`.
  Le checkout où tourne la fumée (`dodo` : `~/dev-local/theatre-robot-fumee-main`) n'y est pour rien.
  Le programme dit désormais la branche lue (« le checkout … n'est pas sur la branche main (<branche>) »)
  au lieu d'un « essai, … ou checkout hors main » pour toutes les causes. Décision de David (30/11) :
  comme avant le 24/11, `dodo` passe `FUMEE_DEPOT` = son worktree de fumée, sur `main`, et pousse.
- **`--famille logique`** (F2, 28/11) : les épreuves `famille = "logique"` du plan, précédées de
  `image` et `demarrage` seuls ; la sonde rtf n'est **ni jouée ni exigée** (`rtf` absent du
  résultat, note sur la page). Toute autre fumée garde la porte rtf intacte. Le plan refuse une
  famille logique sur une épreuve à `corps_sur_arme` ou à régisseur (chaîne roues en horloge
  simulée) ; une seule famille existe.
- **Règles du banc** : domaine 43 revérifié dans chaque conteneur (sinon arrêt), sim de quelqu'un
  d'autre jamais touchée, verrou `~/tmp/didier/sim-occupee` (`--forcer-verrou`), flock, cœurs
  réservés, variables `FUMEE_*`, page et `historique.jsonl` (format : `fumee_page.py`).
- **Régime sobre** (06/12, décision de David : « prévenir plutôt que réagir » ; les pauses de
  chaleur restent en filet de secours). Trois réglages FIXES pour toute la fumée, rendus dans le
  `finally` de `main` quelle que soit la sortie (verte, rouge, invalide, exception, Ctrl-C, SIGTERM,
  arrêt à 88 °C, et même si l'arrêt de la sim lève) :
  - **relevé du paquet CPU toutes les secondes** pendant une épreuve (`gardiens.PERIODE_S`, 5 s
    jusqu'au 06/12 : T76) ;
  - **profil `balanced`** (`banc.ProfilEnergie`) : le réglage « auto » du 28/11 (`performance` à
    partir de 78 °C) est supprimé — il donnait plus de ventilation MAIS aussi plus de puissance CPU.
    Le profil d'origine est noté puis rendu tel quel. Sur secteur seulement ; `powerprofilesctl`
    absent ou en échec (CI, autre PC) : une ligne au journal, jamais d'échec de fumée. Droits :
    polkit `switch-profile` = `allow_active` (vérifié le 22/11) ;
  - **courbe forte des ventilateurs** (`banc.Ventilateurs`, accord de David pour la durée de la
    fumée SEULEMENT) : `30c:20%,50c:30%,60c:45%,70c:70%,75c:90%,80c:100%,85c:100%,90c:100%` sur
    les ventilateurs `cpu` et `gpu` du profil `balanced` d'`asusctl` (`mid` jamais touché ;
    progressive depuis le 06/12 au soir, l'ancienne à 100 % dès 60 °C était bruyante pour rien :
    pleine à partir de 80 °C, seuil de la première garde de chaleur). Au départ, les
    courbes d'origine sont relevées en valeurs BRUTES 0-255 (`asusctl fan-curve --mod-profile
    balanced` ; `--get-enabled` arrondit en %, pas réinscriptible à l'identique) AVANT toute
    écriture ; à la fin, valeurs puis activation d'origine réécrites (écrire une courbe peut
    l'activer), relues et comparées. Écart : `ÉCHEC : courbes des ventilateurs NON rendues — à
    remettre à la main : …` au journal, avec les commandes exactes. asusctl absent ou en échec : une
    ligne au journal, la fumée continue sans courbe.

  `--profil performance|balanced` : autre profil fixe pour un essai (la courbe, posée sur le profil
  `balanced` d'asusctl, n'agit pas en `performance`) ; `--profil aucun` ou `FUMEE_PROFIL=0` (sans
  l'option) : **ni profil ni ventilateurs touchés**. Fumée tuée net (SIGKILL, PC arrêté, T88 du
  06/12) : la fumée SUIVANTE rend d'abord, avant de rien prendre, les courbes d'origine notées dans
  `~/.local/state/didier-fumee/ventilateurs.json` (effacé une fois rendues ; gardé, et courbe forte
  non posée, si asusctl manque) et les cœurs des conteneurs que la tuée a bridés (`coeurs.json`,
  cpuset d'origine). Le profil d'énergie, lui, reste à rendre à la main : `powerprofilesctl set
  <origine>` ; à la main aussi, pour un ventilateur, la ligne « ventilateurs : origine relevée » du
  journal donne `asusctl fan-curve --mod-profile balanced --fan <cpu|gpu> --data <valeurs>` puis
  `--enable-fan-curve <true|false>`. Le bilan thermique dit le régime
  (profil, courbe posée ou non, cœurs de la sim). Tests : faux `powerprofilesctl` et faux `asusctl`
  SEULS dans le PATH, le faux système refuse le vrai (`test_fumee_programme.py`, § 10). **Limite** :
  la température n'est lue qu'aux pauses de la fumée ; une reconstruction d'image (un seul appel
  bloquant) n'est pas surveillée.

  **Plafond CPU de la sim : aucun nouveau** (mesure T75 du 06/12, 10:13-10:32, bureau ouvert,
  `--epreuves namespace` = socle + namespace, courbe forte posée, relevé indépendant toutes les
  secondes, une sim à la fois). Les cœurs réservés (`FUMEE_COEURS`, défaut `8-15` = 8 fils) sont
  déjà un plafond ; 4 fils n'ont rien changé, sans épinglage à peine plus chaud :

  | Cœurs de la sim | Départ | T max | T moyenne (sim) | RTF |
  |---|---|---|---|---|
  | `8-15` (défaut, 8 fils) | 67 °C / 58 °C | 81 °C (colcon, départ chaud) / 70 °C | 66,7 / 62,4 °C | 0,928 / 0,930 |
  | `8-11` (4 fils) | 59 °C / 60 °C | 70 °C / 70 °C | 63,8 / 64,1 °C | 0,936 / 0,937 |
  | aucun épinglage (32 fils) | 62 °C / 60 °C | 74 °C / 72 °C | 62,3 / 59,9 °C | 0,899 / 0,936 |
  | `8-15` **sans** courbe forte (témoin) | 55 °C | 74 °C | 65,0 °C | 0,936 |

  Namespace vert 5/5 partout, aucune pause, sentinelle (84 °C) jamais déclenchée. L'épreuve est
  légère : à refaire sur une épreuve de conduite (a1) si un bilan dit « à adapter ».

**Ordre du plan** (un rouge de `image`, `demarrage`, `rtf` ou `corps_sur` arrête la suite, qui reste « non lancée » sur la page) :
les 4 images de la sim (reconstruites seulement si un chemin de `CHEMINS_IMAGES` — `machines/sim/`,
`machines/{robot,vision}/docker/`, leurs listes de paquets — a
changé depuis la dernière fumée verte, ou si l'une manque) → sim multi-conteneurs headless (L2b :
domaine 43 lu dans les 4 conteneurs, colcon ×4 sans échec, pont gz, `noeuds_attendus` des
`machine.yml` robot et vision vus depuis `monde`, 600 s au plus) → **sonde RTF 20 s** (rouge si
< 0,8 : le reste ne serait pas fiable) → `validate-namespace.sh` → `validate-catalogue.sh` →
animation `parle` (`animation_state` `""` → `"parle"` → `""`, jouée en rclpy) →
`validate-data-edit.sh` (L1d, 13 épreuves ; sim lancée avec `DATA_EDIT=true`) →
`validate-machines.sh` (L2b, M1-M4 et M6) → `validate-audio.sh` (onglet « Audio », 22/11, AU1-AU10 :
contrat de `/api/audio`, page, Tester / Re-détecter devant une FAUSSE veille sur 127.0.0.1:8767 —
aucun casque ; une vraie veille qui tourne rend l'épreuve « banc faux ») → **sim relancée sur le monde `stage`,
`validate-corps-sur.sh` (CS, A0-4, 25 verdicts, rouge BLOQUANT, ≈ 15 min ; section « Corps sûr »)**
→ **sim relancée sur `chantiers`, régisseur de pannes (scénario `demo`) puis `validate-rehearsal-faults.sh`
(V-R2, au plan depuis F2 le 28/11, 13 verdicts ≈ 3 min : régisseur gelé → route coupée jusqu'au GO de David, reboot sous un STOP de David
— relance retenue, Didier immobile — puis GO, couverture des pannes ; épreuve `pannes`)**
→ sim relancée sur `chantiers`, régisseur (`monde`) + regard (`robot`) puis
`validate-rehearsal-chantiers.sh` (V-R3) → sim relancée, `validate-jeu-a1.sh` (A1) → sim relancée,
`validate-bugs.sh` (BUGS, 73 verdicts ≈ 16 min, épreuve `bugs`, ci-dessous) → sim relancée
AVEC LA TÊTE, `validate-conversation.sh` (CONV, 16/11, ci-dessous). La chaîne roues n'est plus
lancée par la fumée : elle fait partie du bringup du robot (corps sûr compris). ≈ 80-85 min.

**Épreuve des bugs joués (BUGS, lot B2 bis, refaite au lot B5e le 26/12)** — `machines/sim/validate-bugs.sh`,
verdicts en Python pur dans `machines/sim/bugs_verdicts.py` (testés sans ROS), étude
[`etudes/etude-bugs-theatraux.md`](etudes/etude-bugs-theatraux.md) §8 et §11.6. Sim NEUVE (`chantiers`,
régie `jeu-a1`, corps sûr armé), sans modèle ni voix. Durées et instants de pivot sont lus dans les
fichiers. Les roues se jugent sur `cmd_vel` (la consigne finale des moteurs) et sur la vitesse vraie,
dérivée des positions de `ground_truth/odom` ; « à zéro » = 0,03 m/s et 0,05 rad/s au plus.

- **B7** d'abord (les bugs joués ensuite compteraient dans sa limite de 3 par quart d'heure), Didier sur sa
  route : impro éteinte, aucune initiative en 60 s (séquence, lubie, approche, bug, geste, parole spontanée ;
  l'ennui est plein en 10 s, plusieurs manqueraient) ; allumée sous le « stop » de David, aucun bug en 20 s ;
  après « go » un bug sort seul (200 s au plus), annoncé 2 s avant sa halte. Le bug seul suivant (3 min après) est
  coupé en plein pivot par « off » : roues à zéro en 0,5 s, puis 60 s sans reprise ni initiative.
- **B8**, deux fois (le bug parti seul, puis le plus court lancé de la page) : à zéro en moins de 1 s et
  avant le premier pivot, pivote vraiment (≥ 20°), repart seul en 45 s au plus.
- Route éteinte, chaque fichier de `bugs-joues/` lancé par `animation` : **B1** cou ou bras ≥ 10° ; **B2**
  chaque son ordonné et lancé sans erreur, 4 s d'affilée au plus (43 s pour une danse) ; **B3** visage et rubans hors
  `default` ; **B4** tourne d'au moins 20°, essieu (10 cm devant `base_link`) à 0,15 m au plus, finit à
  20° au plus de son cap (modulo 360° ; 10 % de la rotation nette pour `mise_a_jour`), à l'arrêt ; **B5** durée à 1 s près, puis cou et bras au repos,
  visage et rubans rendus ; **B9** sa consigne sur `chat_prompt`, une fois, à l'heure ± 0,5 s (aucune
  pour un bug sans `direction`) ; **B6** rejoué, « stop » de la console en plein pivot : roues à zéro en
  moins de 0,5 s, le reste au repos en moins de 1 s.
- **R1** route « on » et **R2** route « off » : pivots purs (ni consigne d'avance, ni avance mesurée) ;
  **R3** pendant un geste « avancer » : à zéro avant le premier pivot, puis pivots purs ; **R4** Route OFF et **R5**
  curseur à 0 en plein pivot : zéro en 0,5 s jusqu'à la fin prévue ; **R6** bug de la page sous un
  « stop » : aucune rotation.
- **B10** : un cylindre posé 0,62 m devant Didier (dans son cercle de pivot, retiré ensuite) : la piste
  demande (`cmd_vel_anim`), les moteurs ne reçoivent rien, le bug va au bout.

Une séquence de repos lancée par le sélecteur par-dessus une mesure, ou une mesure absente, rend le
verdict non jugeable : rejoué (3 essais) ou banc faux (code 2 ; code 1 si un rouge a déjà été
constaté), jamais un vert. Un bug ajouté change le nombre attendu (7 par bug + 10). Seule :
`docker exec didier-sim-monde bash /home/ros2_ws/validate-bugs.sh` (sim neuve, régie `jeu-a1`
lancée), ou `python3 -m fumee --rev <branche> --epreuves bugs`.
**Ce que l'épreuve ne dit pas** : qu'un son s'entend (la sim de la fumée n'a pas de carte son) ; que la
phrase est dite (B9 juge la consigne) ; la rotation lente à 0,3 rad/s d'un obstacle en zone d'arrêt
hors du cercle ; rien du vrai robot.

**Épreuve de conversation scriptée (CONV, 16/11)** — `machines/sim/validate-conversation.sh`,
19 contrôles gravés, seule épreuve où la tête tourne : la sim est relancée avec la surcouche
`docker-compose.tete.yml` (chat_node SANS micro ni son, mouvement à la voix, réflexion coupée, les
deux secrets de la tête en lecture seule), route Chantiers, scénario `jeu-a1` (calme : ni bug ni
lubie du régisseur) + sélecteur de jeu. Le texte remplace le micro (`chat_text`, publié UNE fois
par phrase, abonné apparié), mesures par l'enregistreur rclpy (journal : `rehearsal/chat_move`,
`jeu/chat_move`, `rehearsal/chat_move_reply`, `route_goto_result`, `chat_transcript`,
`jeu/journal`, `route_state`, `chat_state`, `look`). P1 la chaîne d'écoute dit « Anthropic, secours
OpenRouter » ; T0 départ ; **A** « Fais le tour de l'éléphant » (pas de tour possible) : Didier
répond, AUCUN `tour_de` publié, aucune réplique ne prétend l'avoir fait (motifs gravés) ;
**B** « Va voir la table basse », dite à moins de 9 m de l'objet, en marche depuis ≥ 11 s :
`aller_voir` table basse ≤ 20 s, accepté par le régisseur ≤ 30 s, arrivée ≤ 90 s, « go » de
reprise du jeu (origine `didier`) à l'instant tiré ± 1 s (`reprise_armee`, 10-40 s, lot S1),
Didier repart (≥ 0,3 m en 15 s) ; **C** « Stop. » : stop de la bouche ≤ 2 s (arrêt d'urgence,
avant le LLM, origine `david`), relais du jeu
≤ 0,5 s, `route_speed` 0 ≤ 1 s après le stop de la bouche (l'arrêt vocal est un « hold » du
régisseur : `route_state` reste on), `cmd_vel_follow` nul de +2 à +9 s et < 0,05 m parcourus de
+4 à +9 s ; **D** (lot « texte raccord », la séance du 18/11 21:35 rejouée) : « go » console,
Didier en marche, banc à plus de 11 m, « Il y a une lettre sur le banc, tu pourrais regarder ? » :
Didier répond ≤ 40 s, la bouche demande une `pause` ≤ 20 s et aucun `aller_voir`/`tour_de` n'est
transmis au régisseur, `stop` du jeu ≤ 0,5 s puis `route_speed` 0 ≤ 1 s, un regard sur `look`,
« go » de reprise du jeu à l'instant tiré ± 1 s (lot S1, 10-40 s) et ≥ 0,3 m en 10 s,
aucune réplique ne prétend être allée au banc (ni, après un refus, avoir vu la lettre : motifs
gravés) . Coût ≈ 0,005 $ par fumée (8-10 répliques Haiku). **FACULTATIVE** : sans `ANTHROPIC_API_KEY` dans
`~/.config/didier/secrets.env` (ou sans `vision-conf-secret`), elle est « non lancée (pas de clé) »
et ne rougit jamais la fumée (`facultative = true` dans `plan.toml`) ; seul un vrai rouge compte. Les
bascules de secours vues dans le journal de chat_node sont notées sur la page. À la main (sim
lancée avec la surcouche, `jeu.launch.py` scénario `jeu-a1` et `gaze_follower` lancés) :
`docker exec didier-sim-monde bash /home/ros2_ws/validate-conversation.sh`.

**Cœurs réservés (08/11)** : pendant la fumée, la sim (les 4 conteneurs depuis L2b) est seule sur
les CPU **8-15** (4 cœurs rapides) ; tes processus et tes autres conteneurs sont poussés sur les 28 autres fils, puis tout
est rendu à la fin (`machines/sim/coeurs_reserves.py`, sans sudo : `sched_setaffinity` sur
**chaque fil** de tes processus — depuis le 16/11 : l'affinité est par fil, seul le fil principal
partait avant, et le RTF était retombé à 0,69-0,73 sous charge le 15/11 —, `docker update
--cpuset-cpus` sur les conteneurs). La boucle de maintien (toutes les 15 s) ne garde pas le
verrou de la fumée et meurt avec ses fils avant la libération. Mesuré sous un pic artificiel sur
les 32 fils : RTF 0,76 sim libre, 0,987 sim sur cœurs réservés. `FUMEE_COEURS=` (vide) la
désactive. Fumée tuée sans ménage : `python3 machines/sim/coeurs_reserves.py liberer` rend tout.
Limite : les processus root hors conteneur ne sont pas déplacés.

**Façons de la lancer**
- **Fumée complète : au coucher de David, plus de minuterie (29/11).** Le 29/11, la minuterie a
  lancé cinq fumées complètes de 65 min en journée, une après chaque fusion, et occupé la sim plus
  de 5 h. David : « quand je me couche, je le dis ; il faudrait que le PC s'éteigne à la suite ».
  `didier-fumee.timer` est donc **désactivé** (`systemctl --user disable --now didier-fumee.timer`,
  réversible par `enable --now`). En journée, chaque lot rejoue seulement ses épreuves
  (`--epreuves`, 10 à 20 min, décision du 25/11) ; la fusion reste gardée par la CI GitHub. Quand
  David dit qu'il se couche, l'agent lui rend la ligne ci-dessous (« Fumée puis extinction »), que
  David lance lui-même ; un agent ne la lance jamais. L'agent rappelle en fin de séance qu'une
  fumée complète est due (code entré dans `main` depuis la dernière page verte).
- **La minuterie** (désactivée le 29/11, ci-dessus ; décrite pour la réactiver) (toutes les 30 min : `python3 -u -m fumee --minuterie`). Ne fait RIEN
  si rien n'est dû ; dû = un commit touchant un **chemin TESTÉ** est entré dans `main` après le
  sha de la dernière page VERTE, OU 7 jours sans fumée verte. Chemins testés (règle du 10/11,
  liste gravée `CHEMINS_TESTES` en tête de `fumee_page.py`) : `packages/`, `data/`, `deploy/`,
  `machines/`, `legacy/dadou_robot_ros/{json,medias,db}/` (les `conf/` legacy sont devenues
  `machines/` au L1e-4c). La doc (`docs/`, README, CLAUDE.md, `docs/fumee/` elle-même)
  ne déclenche rien : le 08/11, 14 commits d'étude du torse avaient lancé des sims pour rien.
  **Après un rouge** sur un « sha de code » (dernier commit de `main` touchant un chemin testé) :
  UNE relance de confirmation, puis plus rien sur ce même code (« bloquée ») tant qu'aucun commit
  de code n'arrive — le 08/11 un rouge avait été rejoué toutes les 30 min. Les essais provoqués
  ne comptent pas ; une fumée forcée à la main, si. Bloquée depuis plus de 2 jours → même rappel
  qu'en cas de report (ci-dessous), avec la cause. Dû mais PC occupé → note « reporté » dans
  `~/.local/state/didier-fumee/journal.log` et sort 0 : **jamais de plage à réserver**, l'essai
  de 30 min plus tard réessaie. Sont reportés : charge 1 min > nb de cœurs × 0,5 (seuil
  `FUMEE_CHARGE_MAX`, 16 sur ce PC de 32 cœurs ; le RTF reste le vrai juge), RTF < 0,8 après
  démarrage de la sim, **un conteneur de la sim déjà présent** (`didier-sim-*` — la sim de
  quelqu'un : jamais touchée), **le verrou `~/tmp/didier/sim-occupee`** (18/11, ci-dessous), checkout qui
  n'est pas sur la branche `main`, **plage sans commit** (11/11 :
  fichier LOCAL hors dépôt `~/.config/didier/plages-sans-commit`, une ligne « JOURS DEBUT FIN »,
  jours ISO 1 = lundi, heures pleines, FIN exclue ; la fumée ne démarre ni dedans ni dans l'heure
  d'avant, puisqu'elle commite sa page ; fichier absent = aucune plage ; même fichier lu par une
  garde `pre-commit`/`pre-merge-commit` locale du dépôt, non versionnée). Due depuis plus de 2 jours et
  toujours reportée → `notify-send` + ligne « RAPPEL » au journal (au plus toutes les 12 h).
- **Verrou « sim occupée » (18/11)** : `~/tmp/didier/sim-occupee` (`FUMEE_SIM_OCCUPEE`), une ligne
  « <qui> <heure> », posé par les agents et par David pendant LEUR sim. Présent et âgé de moins
  de **6 h** (date du fichier : le contenu n'a pas de jour) → la minuterie reporte, une fumée
  lancée à la main **refuse** (code 2) sauf `--forcer-verrou` (lève le verrou de fichier
  seul : un conteneur vivant refuse toujours ; interdit avec `--minuterie`). Plus vieux : ignoré,
  noté au journal, jamais effacé. La fumée qui démarre pose elle-même « fumee <heure> » si le
  fichier est absent (une fumée lancée à la main n'est pas `didier-fumee.service` : un agent ne la
  verrait sinon qu'une fois ses conteneurs nés) et le retire à la fin ; un « fumee … » trouvé au
  départ est le reste d'une fumée tuée (le flock est à nous) : retiré. Un agent qui lance SA
  fumée retire d'abord son propre verrou (la fumée posera le sien).
- **À la main** : `python3 -m fumee` (options ci-dessus), même si pas due. Le RTF reste juge (rouge si
  < 0,8). Si une autre fumée tient le verrou, elle attend son tour (file, 6 h au plus) puis **refuse en
  le disant** (code 2).
- **Fumée puis extinction du PC (`dodo`)**, en allant se coucher. David tape `dodo` (fonction de son
  `~/.bashrc`, 29/11), ou l'écrit à l'agent, qui la lance détachée (`systemd-run --user`) : c'est le
  **seul** cas où un agent éteint le poste, et seulement sur demande écrite de David (règle du 29/11,
  `CLAUDE.md` ; le 07/11 à 21:07, un essai « à blanc » avait éteint le PC). Ce que fait `dodo` :
  `cd ~/dev-local/theatre-robot-fumee-main && git fetch -q origin && git checkout -q main && git reset -q --hard origin/main && cd machines/sim && FUMEE_DEPOT=~/dev-local/theatre-robot-fumee-main python3 -m fumee --tout; git -C ~/dev-local/theatre-robot-fumee-main push -q origin main; systemctl poweroff`
  — la page et l'historique de la nuit sont commités dans `docs/fumee` de ce worktree (sur `main`) et poussés, comme les fumées nocturnes jusqu'au 24/11 (décision de David, 30/11, ticket T12).
  (`;` et non `&&` : le PC s'éteint même sur une fumée rouge ; la page est écrite avant, mais **pas
  commitée** tant que le checkout est détaché, T12 ci-dessus). Depuis T11 (30/11), une bloquante rouge
  est rejouée puis, `--tout` oblige, la suite est jouée « non probante » : une nuit rouge couvre
  quand même tout le plan. Le
  programme de fumée lui-même n'éteint jamais le PC. Pour tester une extinction : un faux
  `systemctl` en tête du PATH, jamais le vrai.

**Lire une page** : `docs/fumee/index.html` (la plus récente en tête) → `AAAA-MM-JJ.html` : sha
testé (`-dirty` = l'arbre de David n'était pas propre, ce qui a été testé n'est pas un commit),
durée, RTF, charge, le bilan des ÉPREUVES (« 18 épreuves sur 18 vertes » : une épreuve = une ligne du
tableau), puis une ligne par épreuve avec ses VÉRIFICATIONS internes (les « N OK » de son script :
`21 vérifications sur 21`, ou `16 vérifications sur 20, 4 KO`) et son journal. Une épreuve est verte
quand toutes ses vérifications le sont.

**Ce qui est dans git, ce qui ne l'est pas (décision de David, 16/11 : « je n'ai besoin des
journaux ni sur Nextcloud ni sur GitHub »).** Dans `docs/fumee/` (versionné) : les pages, `index.html`
et **`historique.jsonl`**, une ligne par fumée gardée POUR TOUJOURS (id, début, fin, sha testé,
branche, mode, essai, verdict, épreuve bloquante, RTF, durée, page, et le score de chaque épreuve
— `"chantiers": "vert 21/21"`, `"rouge 20/21 1KO"`, `"rtf": "vert 0.998"`) : c'est lui que lisent
la décision « due ? », le « dernier vert » et le sommaire, et lui qui montre les tendances (une
épreuve instable, une sim qui ralentit). Lire les tendances :
`python3 -c 'import json; [print(r["id"], r["rtf"], r["epreuves"]["chantiers"]) for r in map(json.loads, open("docs/fumee/historique.jsonl"))]'`.
Amorcé le 16/11 avec les 32 fumées du 07/11 au 16/11. Les journaux bruts versionnés jusque-là
ont été retirés (`git rm --cached`, historique NON réécrit : `git show <commit>:docs/fumee/journaux/…`
les retrouve) ; leurs anciennes pages gardent des liens morts.

**Le brut est LOCAL** (`FUMEE_BRUT`, défaut `~/tmp/didier/fumee-brut/<id>/`, jamais
dans git ni sur Nextcloud). **Purge** à la fin de chaque fumée (`fumee_page.purger`) : brut d'une
fumée **verte** supprimé au-delà de **30 jours** ; brut d'une fumée **rouge JAMAIS purgé** tant que
son dossier ne porte pas le marqueur **`TRAITE`** (`touch ~/tmp/didier/fumee-brut/<id>/TRAITE`
une fois la conclusion écrite dans `docs/incidents/`), puis 30 jours comme une verte.
Les journaux sont COPIÉS hors des conteneurs avant leur arrêt, dans ce brut
(`<épreuve>.log`, `conteneur-<épreuves>.tar.gz` = logs ROS + journaux de séance + sortie de chaque
conteneur (`<service>-docker.log`, dont `vision-docker.log` : le journal du nœud chat) ; l'archive
porte les épreuves que la sim a servies (`conteneur-rtf+conversation.tar.gz`, suffixe `-2` au rejeu ;
avant le 29/11, elle portait le nom de l'épreuve SUIVANTE),
les fichiers > 1 Mo réduits à leurs 3000 dernières lignes), **`captures-<épreuve>/`** (mesures
de l'enregistreur, ENTIÈRES, gzippées au-delà de 64 ko — § Mesures des épreuves ; une ligne
« MESURE INVALIDE » sur la page = l'enregistreur est mort, défaut du banc) et **`resultat.json`**, qui est la vérité
(la page n'en est que le rendu, refait à chaque fumée ; le sommaire se refait depuis `historique.jsonl`). **Avant d'accuser une épreuve rouge, regarder le RTF** : sous 0,8 le régisseur
(horloge murale) manque l'arrivée. Un arrêt propre (Ctrl-C, SIGTERM) en cours de route laisse une page
rouge « interrompue » ; un SIGKILL ou une coupure de courant n'en laisse aucune.

**Ce que le programme ne fait jamais** : modifier l'arbre de travail hors `docs/fumee/` (le seul
commit est `git commit -- docs/fumee`, sans `-a` ni `add .`, sans push) ; lancer quoi que ce soit
hors du domaine ROS 43 (posé en littéral par le compose, revérifié dans les quatre conteneurs) ; laisser la sim
tourner (arrêt dans un `finally`, quoi qu'il arrive) ; éteindre le PC. Traces transitoires : `validate-catalogue.sh`
dépose puis supprime `json/sequences/tmp-l1c/` dans l'arbre ; `validate-data-edit.sh` écrit par
le robot dans `data/` puis restaure tout (empreinte de `json/` et `medias/visuals/` vérifiée).

**Pièges connus**
- La sim « headless » a quand même besoin d'une **autorité X valide** (le compose monte
  `XAUTHORITY`) : sans elle Gazebo segfault au rendu (« Authorization required », exit 139, aucun
  `/clock`). Sous la minuterie, GNOME importe `DISPLAY`/`XAUTHORITY` dans l'environnement
  utilisateur de systemd ; à défaut le script cherche `/run/user/UID/.mutter-Xwaylandauth.*`.
  Session fermée = démarrage rouge, avec la cause dans `demarrage.log`.
- **Le démon ros2 ment sur un conteneur neuf** : il naît vide et, sous charge (démarrage du PC,
  cœurs réservés chauds), sa vue du graphe reste PARTIELLE plusieurs secondes — le 19/11, deux
  fumées à 07:50 et 07:52 (PC démarré à 07:48) ont rendu namespace 4/5 (« bridge gz namespacé » :
  0 publisher lu par le démon) alors que le pont était sain ; reproduit au banc 2 fois sur 5 :
  démon « Unknown topic », `--no-daemon` 1 publisher à la même seconde. Le réchauffement du démon
  ajouté le 07/11 ne suffisait pas : il est retiré, et TOUTE lecture du graphe des épreuves passe
  `--no-daemon --spin-time 5`, avec reprises (gravé par `test_fumee.py`).
- **La CLI ros2 écrit les erreurs de Fast DDS sur STDOUT** : le 20/11 (fumée 2026-11-20-1025),
  `ros2 topic list` et `ros2 node list` ont rendu, au milieu des noms, « [RTPS_TRANSPORT_SHM
  Error] Failed init_port fastrtps_port7015: open_and_lock_file failed » (port SHM d'un
  participant mort, sans effet sur le graphe) : namespace 3/5, la ligne lue comme un topic ET un
  nœud « intrus ». `validate-namespace.sh` ne garde plus que les lignes qui commencent par « / »
  (`noms_ros`) et affiche le reste comme bruit (`bruit_cli`, ⚠️ dans le journal, jamais compté ;
  gravé par `test_namespace_contract.py`). Toute nouvelle lecture d'une liste de la CLI fait de même.
- Seule une fumée complète de `origin/main` fait référence. La minuterie fume `origin/main` dans son
  arbre, quelle que soit la branche du checkout de David, et ne commite sa page que si ce checkout est
  sur `main`.
- **Jamais `docker logs … | grep -q` (ni `docker ps … | grep -q`) sous `pipefail`** : grep -q sort
  au premier motif, l'écrivain meurt de SIGPIPE (141) dès que la sortie dépasse un tampon, la
  pipeline échoue alors que le motif est là. Vu le 16/11 23:30 : avec la tête, chat_node (micro
  absent en sim, réessai toutes les 0,5 s) gonfle le journal vision de 350 Ko en 10 min ; le
  « Summary » colcon n'était plus compté (3/4 pendant 600 s) et CONV tombait rouge sans avoir
  tourné. Reproduit 0/20 avec le vrai docker logs. Le programme Python capture d'abord (pas de tube) ;
  `test_fumee.py` garde les scripts shell de `machines/sim/` (aucun tel tube sous pipefail).
- **Panne réseau pendant la reconstruction des images** (18/11 10:36 : DNS de Docker Hub en
  timeout sur le `FROM ros:jazzy-ros-base`, buildx résolvant les métadonnées même en cache) : la
  fumée rougissait en 11 s sans rien tester. Depuis le 18/11, un échec dont le journal montre le
  registre ou le DNS injoignable est rejoué UNE fois après `FUMEE_ATTENTE_RESEAU` (60 s) ; s'il
  persiste, le rouge porte « PANNE RÉSEAU … pas de Didier ». Un Dockerfile cassé n'est jamais
  rejoué (`fumee/images.py`).
- **PC éteint pendant une fumée** (17/11 00:39 : bouton d'alimentation pendant la relance A1) :
  le démon docker s'arrête, la relance échoue. Depuis le 17/11 la page le dit (note « le PC
  s'éteignait », lue dans `systemctl is-system-running`) et `demarrage.log` donne l'état du
  conteneur `monde` au lieu d'un « Gazebo mort » trompeur. Un tel rouge ne dit rien de Didier.

**Minuterie systemd utilisateur** (`machines/sim/`, sans sudo) :
```bash
machines/sim/installer-fumee.sh                 # copie didier-fumee.{service,timer} dans ~/.config/systemd/user/, active
systemctl --user cat didier-fumee.service       # F2 : ExecStart=/usr/bin/python3 -u -m fumee --minuterie, WorkingDirectory=…/machines/sim
systemctl --user list-timers didier-fumee.timer # prochain essai (toutes les :00 et :30 ; Persistent=true rattrape un PC éteint)
journalctl --user -u didier-fumee.service -e    # sortie du dernier essai
tail ~/.local/state/didier-fumee/journal.log    # reporté / début / fin
machines/sim/installer-fumee.sh --desinstaller  # arrête, désactive, supprime les unités
```
Le `machines/sim` écrit dans l'unité (`WorkingDirectory`, d'où vient le CODE du programme ; la
révision fumée reste `origin/main`) est celui du checkout d'où l'on lance l'installeur : **le
relancer depuis le checkout de `main`** une fois le lot fusionné (un worktree peut disparaître).
**Première page réelle** : la fumée complète a été jouée une fois à la main le 07/11 (verte :
RTF 0,979 ; namespace 5/5, catalogue 4/4, parle 3/3, V-R3 21/21, A1 14/14 ; 35 min), mais sa page
a été perdue avec /tmp lors de l'extinction accidentelle ci-dessus. Aucune page n'existe donc
dans `docs/fumee/` : la fumée est « due » et c'est la minuterie qui écrira la première page réelle.
Tests hôte : `packages/didier_core/test/unit/test_fumee.py` (décision « due ? », pages, historique, purge) et
`test_fumee_programme.py` (le programme, avec un faux système).

**A1 rouge à 7/14 par intermittence (08-11/11) — cause et correctif.** La sim tourne en réseau
`host` ; sans `GZ_IP`, la découverte gz-transport part sur toutes les interfaces du PC (ponts
docker, VPN `wg-maison`…), perd des milliers de paquets UDP (port 10317) et, une fois sur trois à
six, `ground_truth/odom` n'est jamais relayé vers ROS : la 2e sim de la fumée ne publie alors
aucun `cmd_vel`. Mesures (10 démarrages par série) : sans `GZ_IP` 3/10 ratés PC calme, 6/10 PC
chargé ; avec `GZ_IP=127.0.0.1` 0/20, puis 5 passes A1 complètes à 14/14. Correctif : `GZ_IP=127.0.0.1`
dans le compose de la sim (11/11 ; depuis L2b sur le service `monde` SEUL de
`machines/sim/docker-compose.yml`, gravé par `test_compose_sim.py`). Si `ground_truth` se tait à nouveau, regarder d'abord
`GZ_IP` dans le conteneur `monde`. Outils et journaux du diagnostic : `~/.local/state/didier-fumee/diag-a1/` (PC).

## Salle de répétition simulée — Didier chemine seul dans la rue (lot R1, 2026-10-07)

Monde `rue` + package SIM-ONLY `didier_rehearsal` (étude
[`etude-repetition-simulee.md`](etude-repetition-simulee.md) §12). Mode d'emploi
complet et règles de séance : `packages/didier_rehearsal/README.md` (racine du mono-dépôt).

```bash
cd machines/sim && WORLD=rue HEADLESS=true FACE=true docker compose up -d
# cheminement (OFF au démarrage) + régisseur + sélecteur (L5-3), même prudence que follow/gaze ;
# la chaîne roues tourne (robot) :
docker exec -d didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 launch didier_jeu jeu.launch.py'
# partir / s'arrêter / reprendre au début : topic `route` = "on" | "off" | "restart" ; vitesse 0..1 : topic `route_speed`
docker exec didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 topic pub -1 /didier/route theatre_interfaces/msg/StringTime "{msg: \"on\"}"'
```
V-R1 (`validate-rehearsal-route.sh`) est supprimé (T6, 05/12) : « la télécommande écrase la route »
et « zéro franc < 700 ms après `route off` » sont TC24 et TC23 de l'épreuve `telecommande` ; départ,
POI et arrivée sont vérifiés par V-R3 sur le monde `chantiers`.

- **Régisseur de pannes** (lot R2) : lancé par `jeu.launch.py` (qui inclut `rehearsal.launch.py`) avec le scénario
  `demo` (chargé, en attente) ; `ros2 topic pub -1 /didier/rehearsal/cmd … "{msg: \"start\"}"`
  pour dérouler, `abort` pour tout révoquer ; journal JSONL dans
  `/home/ros2_ws/log/rehearsal/` (conteneur `monde`). Vérif : `validate-rehearsal-faults.sh`.
- La route publie sur `cmd_vel_follow` (prio 20), comme le suivi de personne : `person_follower` se
  coupe dès que la route conduit et attend qu'elle soit coupée pour partir ; la télécommande (prio 100) écrase toujours.
- La pose vient de la **vérité terrain** gz (`/ground_truth/odom`), pas de
  `/odom` : téléporter Didier au départ se fait par
  `gz service -s /world/stage/set_pose …` (voir `validate-rehearsal-faults.sh`, T1) — `/odom`,
  lui, ne verrait pas la téléportation.
- Le monde s'appelle `stage` même dans `rue.sdf` (contrat bridge LED) ; seul le
  fichier change (`WORLD=rue` ↔ `world:=rue`).

## Web interface on the REAL robot (sim → réel)

**Une seule console, un sélecteur de cible** : la page (ouverte depuis
n'importe quel pont, typiquement la sim sur le PC) choisit la machine qu'elle
contrôle via le menu du bandeau — « Sim locale » / « Didier réel »
(192.168.1.2:8765, bascule confirmée) / « Autre adresse… ». On peut aussi
ouvrir directement `http://192.168.1.2:8765`. Dans tous les cas le bandeau
reflète la machine RÉELLEMENT connectée : **vert SIMULATION** = Gazebo,
**rouge ROBOT RÉEL (domain 42)** = les commandes partent sur le vrai Didier
(sons réels, servos réels, relais réels). Le libellé du sélecteur n'est
jamais la vérité, le badge oui.

Différences avec la sim, voulues :
- **Pas de pilotage** : `robot_app.launch.py` ne passe pas `drive_enabled` →
  le pad est grisé (« pilotage désactivé »). SIM-ONLY tant que test scénique
  au sol + protocole caméra ne sont pas faits — ne PAS contourner en passant
  le paramètre à la main.
- **Pas de retour vidéo** pour l'instant : aucune source d'image ne publie sur
  le robot (la webcam est sur le Pi vision et ne publie pas d'Image ROS) —
  panneau « pas de vidéo », c'est normal. Chantier retour caméra réel à part.
- Contenus/servos/relais/système : fonctionnels, mêmes payloads que la
  télécommande physique (qui reste prioritaire sur les roues, et
  indépendante pour le reste — deux sources peuvent se marcher dessus,
  règle d'usage : la télécommande a raison sur scène).

Déploiement (fait le 2026-07-11 — pont web actif sur le robot) :
1. Rebuild image ARM fait (`python3-aiohttp`/`python3-pil`) ; un prochain
   changement de `packages-docker.txt`/`requirements.txt` demandera le même
   (`docker compose ... build` sur le Pi).
2. Déploiement habituel : Ansible depuis `../dadou_utils_ros` (rsync du
   checkout — `didier_web` part avec la liste `packages` de l'hôte, `ansible/hosts`, depuis L1e-1), sentinelle
   `robot/change` pour déclencher le colcon build au redémarrage.
   **Premier déploiement après L1e-2 (renommage `robot_*` → `didier_*`, 07/11)** : le rôle
   `synchronise` efface d'abord des Pi les anciens `src/`, `build/`, `install/` `robot_*`
   (liste `packages_retires`, vars/main.yml — sinon `colcon build` compile anciens ET nouveaux) ;
   la sentinelle est obligatoire, le conteneur (`launch-ros-in-docker.sh`) lance `ros2 launch didier_bringup
   robot_app.launch.py`. Jamais exécuté sur un Pi à ce jour (seul `--syntax-check` l'a vu) ;
   sur le robot, verrou inchangé : protocole caméra d'abord (L1b).
3. **Supervision (assainie le 2026-07-11)** : le conteneur est relancé par le
   **démon Docker** (`restart: unless-stopped` dans le compose — crashs et
   boot couverts, vérifié par crash-test `docker kill`) ; `robot.service`
   n'est plus qu'un interrupteur `up -d` / `stop`. Porte d'entrée habituelle :
   `sudo systemctl restart robot.service` — mais un `docker compose` manuel
   ne casse plus la supervision (l'ancien montage à `compose up` attaché +
   Restart=always laissait un client orphelin au premier recreate manuel).
4. Vérif : `http://192.168.1.2:8765` répond, badge ROUGE, un clic « visage »
   s'affiche sur le vrai visage LED, et le journal `robot.log` trace la
   commande (`cmd web id=... topic=face`).

### Alias didier.local (fait le 2026-07-12)

La console répond aussi sur `http://didier.local:8765` (alias mDNS publié par
le Pi robot). Pratique depuis un téléphone/une tablette ; le **PC de dev a un
mDNS cassé** → y garder l'entrée IP du sélecteur. Mécanique : service systemd
`avahi-alias-didier.service` (source versionnée :
`machines/robot/systemd/avahi-alias-didier.service`) qui lance `avahi-publish` —
`/etc/avahi/hosts` ne publie PAS sur le réseau (résolution locale seulement,
vérifié). L'IP est relue au démarrage du service : le redémarrer si l'adresse
du Pi change (réseau 4G de tournée). Depuis le 07/11, paquet et service sont posés par
Ansible à chaque déploiement (rôle `config-hote`, variables `paquets_hote` / `unites_systemd`
de l'hôte robot) : plus de geste à la main après un reflash.

### Parole IA depuis la console (fait le 2026-07-12)

Panneau Technique → « Parole IA » : boutons ON/OFF publient `"on"`/`"off"` sur
le topic `chat` (whitelist technique), consommé par `chat_node` sur le Pi
vision — même contrat que le toggle `gaze`. OFF coupe le micro et bloque les
tours suivants sans couper une réplique en cours (Didier finit sa phrase) ;
ON = reprise instantanée (modèles restés chargés). Sans effet si `chat_node`
ne tourne pas (`chat_enabled` défaut false côté vision).

### Personnalité de Didier depuis la console (fait le 2026-07-13, lot D3)

Panneau Technique → « Personnalité » : trois boutons (Bougon / Naïf /
Vantard) publient le nom de variante sur le topic `persona`, consommé par
`chat_node` (Pi vision, cf. `packages/didier_vision/didier_vision/textes/personnalites.md` — brouillons d'atelier à
valider avec David). Chaque changement recompose le system prompt et ouvre
une **nouvelle session de conversation** (l'historique de l'ancien
personnage est abandonné — sinon Didier serait schizophrène) ; re-cliquer la
personnalité déjà active est sans effet. Défaut au démarrage : `naif` (choix de David le 22/11, avant : `bougon`)
(config `chat_persona` côté vision, surchargeable par paramètre ROS
`persona`). Nom inconnu = warning loggué avec la liste, jamais un crash.

### Alias audio du Pi 5 vision — `/etc/asound.conf` (micro changé le 2026-08-26)

**Versionné depuis le 07/11** dans `machines/vision/rpi/asound.conf` (L1e-4c ; copie
exacte du Pi ; l'ancien fichier du même nom était une version périmée en `card 0` que rien ne
posait) et posé par Ansible à chaque déploiement (rôle `config-hote`, `fichiers_etc` de
`machines/vision/machine.yml`). **Modifier le fichier du dépôt, puis déployer** — le déploiement recrée le conteneur,
ce qui règle aussi le piège d'inode ci-dessous.

Les index ALSA (`card 0`, `card 1`…) dépendent de l'ordre de branchement : les
alias ciblent les cartes **par nom**. Trois alias, sur trois cartes USB :

| Alias | Carte | Rôle |
| --- | --- | --- |
| `mixette` | `CARD=Device` (C-Media Unitek Y-247A) | sortie audio vers la mixette du spectacle |
| `casque_mic` | `CARD=Array` (ReSpeaker XVF3800) | **micro de conversation** — depuis le 26/08 |
| `webcam_mic` | `CARD=U20` (webcam USB) | ancien micro, gardé pour la comparaison A/B de la campagne D0 |

**Le nom `casque_mic` est un contrat, pas une description.** Il a désigné
successivement un casque Logitech, puis la webcam (11/07 → 26/08), puis le
ReSpeaker. `vision_config.py::chat_mic_device` le référence et les tests
unitaires de `dadou_vision_ros` l'attendent tel quel : **on change l'esclave,
jamais le nom.**

**⚠️ Piège à l'édition : le fichier est BIND-MONTÉ (ro) dans
`dadou-vision-container`.** Un bind-mount de *fichier* suit l'**inode**, donc
`sed -i` ou un éditeur qui écrit-puis-renomme casse le lien en silence : le
conteneur continuerait de voir l'ancien contenu jusqu'au prochain
`docker restart`. Éditer **en place** (`sudo tee`, `cat >`), puis vérifier :

```bash
# depuis le PC — les deux md5 doivent être identiques
ssh -i ~/.ssh/keys/didier pi@192.168.1.151 \
  'md5sum /etc/asound.conf; sudo docker exec dadou-vision-container md5sum /etc/asound.conf'
```

**Vérifier qu'un alias pointe vraiment où on croit** (depuis le conteneur,
donc par le même chemin que `chat_node`) — enregistrer et regarder quelle
carte passe en `RUNNING`, plutôt que se fier au fichier :

```bash
sudo docker exec dadou-vision-container bash -c \
 'arecord -D casque_mic -f S16_LE -r 16000 -c 1 -d 4 /tmp/t.wav & sleep 2;
  for c in Array U20; do echo "$c : $(head -1 /proc/asound/$c/pcm0c/sub0/status)"; done; wait'
# attendu : Array : state: RUNNING   /   U20 : closed
```

Sauvegarde de la version précédente sur le Pi :
`/etc/asound.conf.bak-20260826`.

## Pre-show checklist
1. Inspect hardware (wheels locked, arms secure, LED strips intact).
2. Power on robot and remote controller (Pi 5 vision needs the 27 W PSU).
3. The robot app autostarts with the container; check
   `ros2 topic info /didier/face` shows a subscriber (namespace since L1b).
4. Remote controller GUI: quick input test (eyes, mouth, wheels, audio cue).
5. Test one full animation (`ros2 topic pub --once /didier/animation ... '"parle"'`).

## During the show
- Stage tech monitors the GUI.
- Wheels: remote input always overrides animations (twist_mux priority);
  releasing all inputs stops the wheels strictly AFTER 400 ms, at the next tick (deadman):
  within ]400, 450] ms through the ROS stage (`twist_deadman`, 20 Hz tick), within
  ]400, 500] ms if only the local stage is left (`wheels_node`, 100 ms tick). ⚠️ There is no
  wired `e_stop` source yet — the deadman IS the emergency stop.
- Manual overrides: `face`/`animation` `"stop"` payloads; servos return to
  rest on animation stop or deadman.

## Post-show
- Archive `/home/ros2_ws/log/robot.log` for diagnostics — or better, run the
  incident collector (below) which bundles it with everything else.
- **Read the latched throttling flag BEFORE powering down**:
  `ssh r 'vcgencmd get_throttled'` (and the same on the vision Pi). Bits 16-19
  mean "under-voltage / thermal throttling *has occurred* since boot". This is
  the one measurement that still tells the truth on a cold robot — a
  temperature read after the show does not. Non-zero ⟹ the closed chassis hit
  its limits during the show, whatever the CPU graphs say.
- Recharge batteries / power down safely.

### Load study over a whole show (`log-charge.sh`)
`robot.log` only records threshold *alerts* (CPU > 80 %, temp > 55 °C) and the
incident collector is a snapshot — neither gives the **curve** needed to size
the Pi 5 (does the TTS still fit once the vision load is there?).

Start before the show, stop after (Ctrl-C):
```bash
ssh pi@192.168.1.151 '~/ros2_ws/src/*/conf/scripts/log-charge.sh'   # → ~/charge-<stamp>.csv
DOCKER=1 ./conf/scripts/log-charge.sh                               # + per-container attribution
```
Samples every second from `/proc` only (no fork per sample — a sampler that
perturbs its own measurement is worthless). Columns include per-core %, freq,
temp, the latched `throttled_ever`, available RAM and load. `DOCKER=1` adds a
second CSV attributing CPU/RAM per container — that is what answers "is it the
vision or the speech?".

⚠️ Measure with the chassis **closed** and the target vision load running: a
run on an open bench proves nothing about a sealed body holding an amplifier,
outdoors, in summer. Feeds lot V0b of
[`etude-voix-didier.md`](etude-voix-didier.md) and D0 of
[`etude-declenchement-conversation.md`](etude-declenchement-conversation.md).

## Incident investigation (télédiagnostic, étape « trousse d'atelier »)
- **Collect** (on the Pi HOST, works even if the container is dead):
  `ssh r '~/ros2_ws/src/*/conf/scripts/collect-incident.sh'` → timestamped
  tarball in `~/incidents/` (logs tail, docker logs/inspect, ROS graph,
  temperatures, disk, dmesg). Testable against the sim:
  `CONTAINER=didier-sim-robot LOG_DIR=~/tmp/didier/sim/log ./collect-incident.sh`.
- **Investigate**: open a Claude session on the workstation and invoke
  `/diag` (skill in `.claude/skills/diag/` — read-only rules, reading-points
  map, known traps). Feed it the tarball.
- **Post-mortem**: every investigation ends with a short entry in
  [`incidents/`](incidents/README.md) — the robot's failure memory, synced to
  the Pi for the future embedded agent.
- Full plan: [`etude-telediagnostic.md`](etude-telediagnostic.md) (black box
  recorder + START button + embedded agent are the next stages).

## Troubleshooting
- Message published but nothing happens → check the payload is JSON
  (`'"name"'` with embedded quotes). Invalid payloads are logged as ERROR with
  the topic name since 2026-07-11 (before: silently dropped).
- Face changes by itself → `chat_node` (vision Pi) reacts to ambient sound.
- mDNS `.local` may fail from some terminals: use the IPs above.
- Topic mapping reference: [`interfaces.md`](interfaces.md).

## Accès à distance aux Pi : VPN WireGuard de la Freebox (11/11/2026)

Serveur VPN **WireGuard** de la Freebox Pop activé (Freebox OS → Paramètres → Mode avancé →
Serveur VPN ; port UDP 33664 ; PPTP/OpenVPN/IPsec restent désactivés). Un utilisateur par
appareil : `david` (téléphone, IP tunnel 192.168.27.65) et `pc` (portable, 192.168.27.66).
Validé le 11/11 depuis le téléphone en 4G (console `http://192.168.1.131:8765` affichée).
- **Portable** : profil NetworkManager `wg-maison`, en tunnel SÉPARÉ (seuls `192.168.1.0/24` et
  le réseau du tunnel passent par la maison ; le reste sort directement ; pas de DNS imposé),
  **jamais allumé automatiquement** (à la maison il ferait doublon avec le réseau local).
  Hors de chez soi : `nmcli connection up wg-maison` (ou l'icône réseau), puis ssh, Ansible et la
  console comme à la maison ; `nmcli connection down wg-maison` en partant.
  **Allumé SEULEMENT quand c'est nécessaire** (consigne du 24/11) : hors du réseau de la maison ET
  pour une tâche qui touche les Pi ; coupé dès la fin de cette tâche, jamais laissé allumé
  « au cas où ». Pour un agent : allumage avec l'accord de David, règle détaillée dans le skill
  `/diag` (`.claude/skills/diag/SKILL.md`, « Droits et interdits »).
- **Clés** : jamais dans le dépôt. Fichier d'origine du portable dans `~/.config/didier/`
  (mode 600) ; à garder aussi dans un gestionnaire de mots de passe. Révoquer un appareil perdu =
  supprimer son utilisateur dans Freebox OS.
- Le VPN donne l'ACCÈS, pas l'allumage : les Pi doivent rester sous tension. Verrou inchangé :
  aucune action à distance sur un robot aux roues câblées avant le protocole caméra.
