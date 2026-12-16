# machines/sim

Le PC de David : la simulation et ses épreuves (lot L1e-4c, 11/11 ; sim multi-conteneurs depuis
L2b, 14/11). Rien d'ici ne part sur un Pi. Domaine ROS **43** (le vrai robot est sur 42), posé en
littéral dans le compose et revérifié par chaque entrée de conteneur.

**Un conteneur par machine de Didier, construit avec le MÊME Dockerfile que son Pi**, plus le
`monde` (spec `docs/spec-L2-sim-multi-conteneurs.md`) :

| Service (conteneur `didier-sim-<service>`) | Image locale | Ce qui y tourne |
|---|---|---|
| `monde` | `monde/Dockerfile` (x86 seul) | Gazebo, pont gz, `relais_horloge` (`/clock` décimé à 200 Hz, 21/11 : à pleine fréquence il coûtait 38 à 62 % d'un cœur à chaque nœud Python en `use_sim_time`), matériel simulé (servos, LED), répétition, sélecteur de jeu, **épreuves** ; `GZ_IP=127.0.0.1` (A1 intermittent, 11/11) ; depuis A0-2 (19/11) le **lidar C1 simulé** (`scan`, 10 Hz, 500 rayons, son propre pont `pont_lidar`) et, dans le monde `stage`, l'obstacle (`sim/obstacle_pose`) et le passant (`passant_sim_node`, `sim/passant`) des épreuves du corps sûr |
| `robot` | `machines/robot/docker/Dockerfile` | le VRAI `robot_app.launch.py` (18 nœuds, chaîne roues en `use_sim_time`, corps sûr `corps_sur` devant `twist_mux` depuis A0-4) + `complement_sim.launch.py` (`face_sim`, `validation_sim_node`) |
| `vision` | `machines/vision/docker/Dockerfile` | `vision.launch.py`, `CHAT=false`, aucun secret ; sans webcam `person_tracker` s'arrête (L2c : caméra Gazebo) |
| `telecommande` | `machines/telecommande/docker/Dockerfile` (L4a-2, 29/11 : la télécommande NEUVE remplace l'ancienne `controller_node`, plus de `TELECOMMANDE_SANS_IHM`) | `/didier/telecommande`, pilote `sim` : l'écran est un PNG (`$DIDIER_SIM_JOURNAUX/log-telecommande/ecran.png`, à rouvrir dans un navigateur), le toucher se joue par `ros2 topic pub` sur `telecommande/sim/toucher`, le gant est muet ; aucun bureau, aucun `/dev` |

```
cd machines/sim
docker compose build                                   # 1re fois, ≈ 15 min (puis cache)
HEADLESS=true WORLD=chantiers REHEARSAL=true FACE=true docker compose up -d
docker compose down
```

| Chemin | Rôle |
|---|---|
| `docker-compose.yml` | les 5 services (`monde`, `robot`, `vision`, `telecommande` neuve depuis L4a-2, `sono` depuis L3b : le 1er appareil, pilote `sim`, vu sur la tuile « Appareils », jamais entendu) ; variables : `HEADLESS`, `WORLD`, `WEB_PORT`, `FACE`, `FACE_PORT`, `DATA_EDIT`, `DIDIER_LIDAR_POSE` (« x y z lacet » du lidar dans `base_link`, vide = face avant à 25 cm ; seul `couverture_poses.py` la change), et SIM-ONLY `WEB_DRIVE`, `REHEARSAL` |
| `docker-compose.banc.yml` | surcouche « Didier à l'arrêt » sur le service `vision` : webcam, son, secret de `~/.config/didier/`, variables `CHAT_*` (`docker compose -f docker-compose.yml -f docker-compose.banc.yml up -d`) |
| `docker-compose.tete.yml` | surcouche « tête » (16/11) sur le service `vision`, pour l'épreuve de conversation : chat au micro muet (`tete/arecord`, faux arecord qui rend du silence au rythme réel, T121) et sans son, mouvement à la voix, réflexion coupée, les deux secrets de la tête (`vision-conf-secret`, `secrets.env` → Anthropic en direct) en lecture seule ; la fumée ne la pose qu'après avoir trouvé les deux fichiers (`docker compose -f docker-compose.yml -f docker-compose.tete.yml up -d`) |
| `monde/` | Dockerfile et entrée du conteneur `monde` (garde 43, colcon de ses packages, `monde.launch.py`) |
| `robot/entree.sh` | entrée SIM du conteneur `robot` : garde 43, ménage SHM, arguments de la sim (dont `corps_sur_config:=/home/ros2_ws/sim/corps_sur.yaml`, A0-4), complément sim |
| `robot/corps_sur.yaml` | configuration du corps sûr pour la SIM (A0-4, colonne « sim » de la spec A0 §5.4), montée en lecture seule dans le conteneur `robot` ; refusée hors domaine 43 |
| `menage-shm.sh` | ménage de la mémoire partagée Fast DDS (18/11), appelé en tête des entrées de `monde` et `robot` : ports SHM vides de plus d'une minute (un seul bloquait sans fin un nœud du robot à chaque démarrage) puis `fastdds shm clean` (`docs/operations.md` § Mémoire partagée Fast DDS) |
| `banc-vision/` | `asound-pc.conf` (alias ALSA du banc), `audio_banc.py` (choix micro/sortie, automatique à chaque séance) et `audio_veille.py` (22/11 : veille HÔTE de l'onglet « Audio » de la page scène, 127.0.0.1:8767, lancée et arrêtée par `seance-chantiers.sh`, journal `$DIDIER_SIM_JOURNAUX/audio-veille.log`) |
| `validate-telecommande.sh` | épreuve TC de la télécommande neuve (L4a-2, 29/11) : elle TOUCHE l'écran simulé (GO, ENVOYER, COUPE, conduite, STOP, un ordre sous STOP, BUG) et vérifie ce qui part et ce que le robot en fait (TC1-TC24 : L4b la conduite, L4c la paire STOP / GO de la page lue dans le `state` du pont et le ticket écrit, aucun signal de présence ; L4d-1a le battement `roues/battement`, la liaison perdue quand le deadman est gelé par son pid, le lien qui revient sans reprise, un seul écrivain de `cmd_vel_remote` ; T6 : TC23-TC24, zéro après `route off` et la télécommande qui écrase la route, ex-`validate-rehearsal-route.sh`) ; sim NEUVE (le GO lance la séance), jouée avant `objets` |
| `telecommande/entree.sh` | entrée SIM du conteneur `telecommande` : garde 43, puis le script du Pi avec `pilote:=sim` |
| `validate-audio.sh` | épreuve AU de l'onglet « Audio » (22/11) : le pont devant une FAUSSE veille audio (127.0.0.1:8767), sans casque ; jouée par la fumée après `validate-machines` |
| `validate-*.sh` | épreuves rejouables, montées dans `/home/ros2_ws/` du conteneur `monde` : `docker exec didier-sim-monde bash /home/ros2_ws/<script>` ; `validate-corps-sur.sh` (CS, A0-4, 25 verdicts) exige le monde `stage` (`WORLD=stage`) ; `validate-conversation.sh` (CONV, 16/11) exige la surcouche tête |
| `capture_topics.py`, `captures.sh` | mesures des épreuves (16/11) : enregistreur rclpy (PRÊT avant l'épreuve, JSONL + dernières valeurs, arrêt propre) et sa bibliothèque bash, montés dans `monde` ; captures sous `$DIDIER_SIM_JOURNAUX/log/captures/` — plus aucune mesure par `ros2 topic echo` (`docs/operations.md` § Mesures des épreuves) |
| `publier_ordre.py` | ordres des épreuves `pannes` et `chantiers` (D29, 11/12) : un nœud rclpy publie UN `StringTime` quand l'abonné est découvert (délai borné 10 s, échec explicite sur stderr), monté dans `monde` ; remplace la salve `ros2 topic pub -t 10 -r 2` et l'ancien `pub.sh` (supprimé, sans appelant) ; les renvois qui restent (ROUTE, START, STOP/GO de T3) sont des boucles fermées sur un effet lu |
| `corps_sur_bringup.py` | contrôle de la fumée (A0-4, 21/11), lancé dans `monde` (montage `machines/`) : le corps sûr DU BRINGUP est ARME avant chaque épreuve qui fait rouler Didier ; réarme un VERROU `capteur_perdu` spontané, deux fois au plus par épreuve, jamais une autre cause |
| `fumee_page.py`, `coeurs_reserves.py` | pages HTML, `historique.jsonl`, purge et décision « due ? » de la fumée (importés par `fumee/`, `fumee_page.py due` pour la minuterie) ; pages et historique dans `docs/fumee/`, journaux bruts LOCAUX (`~/tmp/didier/fumee-brut/`) ; pendant la fumée, cœurs réservés (`coeurs_reserves.py`) |
| `fumee/` (`python3 -m fumee`) | **programme de fumée** (lot F1, 25/11 ; l'ancien `fumee.sh` est supprimé depuis F3, 29/11), Python bibliothèque standard : plan déclaratif `fumee/plan.toml`, trois verdicts (vert, rouge, invalide), rejeu seul d'une épreuve invalidée (chaleur, enregistreur), images réutilisées à empreinte égale, mode hors ligne, `--rev` dans son propre arbre `~/tmp/didier/fumee-arbre`, `--reprendre`, régime sobre fixe (06/12 : `balanced`, courbe forte des ventilateurs rendue à la fin, relevé de chaleur toutes les secondes ; `--profil`), `--famille logique` sans sonde rtf (F2, 28/11 : la fumée GitHub de chaque PR, `.github/workflows/fumee.yml`) ; F2 (29/11) : une branche ne joue que ses chemins touchés (`[selection]` du plan), statut `fumee-locale` sur la PR (`fumee/statut.py`, mis en file hors ligne), file d'attente, pages hors de `docs/fumee` si le checkout n'est pas sur `main` ; conteneurs déduits des services de `docker-compose.yml` (`didier-sim-<service>`, ordre du fichier, L3a 28/11 : un service ajouté au compose entre seul dans la fumée) ; depuis L3d (28/11), le compose est la liste UNIQUE : images (contexte du build + les deux listes de `conf`, ou la clé `x-empreinte` du service), dossiers de journaux et récolte (montages de `/home/ros2_ws/log`), cœurs réservés (`coeurs_reserves.CONTENEURS_SIM`), nombre de conteneurs de la page — lecteur stdlib `fumee/banc.py:lire_compose`, comparé à PyYAML par test ; **la minuterie de nuit le lance depuis F2** (28/11, `--minuterie`, `fumee/minuterie.py`) ; mode d'emploi `docs/operations.md` |
| `didier-fumee.{service,timer}`, `installer-fumee.sh` | minuterie systemd utilisateur, toutes les 30 min : `python3 -u -m fumee --minuterie` dans ce `machines/sim` (F2, 28/11) ; **relancer `installer-fumee.sh` depuis le checkout de main** après la fusion ou un déménagement |
| *(hors dépôt)* `$DIDIER_SIM_JOURNAUX`, défaut `~/tmp/didier/sim/` | journaux de la sim depuis le 16/11 (ni dans git ni sur Nextcloud) : `log/` partagé par `monde` et `robot` (`robot.log`, `rehearsal/`, `jeu/`, `tickets/`, `captures/`), `log-vision/`, `log-telecommande/`, `log-sono/` (L3b) ; le programme de fumée et `seance-chantiers.sh` créent ceux que monte le compose (`fumee.banc.journaux_du_compose`, L3d) ; à la main : `mkdir -p` avant `up` (sinon Docker le crée root) |

Fast DDS tourne en **UDP seul** dans les cinq services (`FASTDDS_BUILTIN_TRANSPORTS=UDPv4`, 21/11) : en mémoire partagée, des abonnés rclpy se figeaient 0,33 à 0,43 s et le corps sûr se verrouillait (`docs/operations.md` § Fast DDS en UDP seul).

Les épreuves tournent dans `monde`, qui partage son espace de processus avec les trois autres
(`pid: "service:monde"`, sim seulement) : leurs `pgrep`/`pkill` voient les nœuds du robot.

Mode d'emploi : `docs/operations.md` (sections Sim, Séance « Chantiers », Fumée automatique).
