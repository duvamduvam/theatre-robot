# didier_core — le cœur embarqué de Didier

Le code qui tourne sur le Pi du robot et anime le corps : servos (cou, bras, yeux), roues,
LED du visage et de la tête, relais, audio, rejeu des séquences JSON, regard et suivi de
personne, bouton système. Package ament_python depuis le lot **L1e-3c** (07/11) : c'était le
package `robot`, code dans `legacy/dadou_robot_ros/robot/` et `setup.py`/`package.xml` dans
`legacy/dadou_robot_ros/conf/ros2/`, assemblés à plat dans `ros2_ws/src/robot/` par Docker et
Ansible. Seul le CODE a bougé ; les noms de nœuds, de topics et d'exécutables sont inchangés.

## Contrat

- **Nom** : `didier_core` (package et module). Code dans `didier_core/didier_core/`
  (`nodes/`, `actions/`, `visual/`, `sequences/`, `move/`, `diagnostic/`, `files/`,
  `audios/`, `robot_config.py`, `robot_static.py`). Tests hôte dans `test/` (jamais installés).
- **Exécutables** (gravés par `test/unit/test_arborescence.py`) : `animations_node`,
  `audio_node`, `face_sim` (SIM-ONLY), `gaze_follower`, `lights_node`, `person_follower`
  (SIM-ONLY, lancé désactivé par `complement_sim.launch.py`), `relays_node`, `servo_node`, `system_node`, `wheels_node`.
  Lancés par `didier_bringup/launch/robot_app.launch.py` (robot, et conteneur robot de la sim depuis
  L2b ; `face_sim` par `complement_sim.launch.py`, sim seulement) ; à la main : `ros2 run didier_core <exécutable>
  --ros-args -r __ns:=/didier`.
- **Dépend de** `theatre_interfaces` (StringTime), `theatre_contrats` (contrat, codec),
  `dadou_utils_ros` (lib partagée) — tous trois dans le même `src/`.
- **Dépendants** : `didier_bringup` (le launch importe `robot_static`/`robot_config`).
  `didier_rehearsal` et `didier_jeu` n'importent plus rien du cœur depuis L5-2b : le journal
  JSONL est `theatre_contrats.journal` (gravé par leurs tests).
- **Nœuds minces** (L5-5a, L5-5b) : `audio_node`, `system_node` et `relays_node` n'héritent plus de
  `SubscriberNode` ; ils abonnent le StringTime (`audio`, `system`, `relay`, profondeur 10), appellent
  `update`/`process` de leur action à `TICK_PERIOD_S`, et la forme du message d'action est dans le
  module pur `nodes/message_action.py`. `SubscriberNode` (`nodes/abstract_subscriber.py`) est
  supprimé depuis L5-5b. `servo_node` (un nœud par servo, topic = paramètre NAME) passe par le même
  module depuis L5-5c : ANIMATION et DURATION y arment le deadman servo (`Servo.update`).
- **Fin d'une séquence** : jouée jusqu'au bout, elle arrête toutes les pistes, puis émet une fois les
  sons pas encore partis (keyframe à 100 % de la durée, T178). Les autres pistes ne sont pas soldées :
  leur keyframe à 100 % peut ne jamais partir. Séquence coupée ou remplacée : rien de plus n'est émis.
- **Arrêt d'urgence** (`e_stop`, `std_msgs/Bool`, T177) : à vrai, `animations_node` coupe la séquence en
  cours et refuse les suivantes ; chaque `servo_node` se fige (PWM maintenu) et ignore tout ordre. À la
  levée, rien ne bouge avant un ordre neuf. Aucun éditeur à ce jour (W1). En sim, `servos_sim_node`
  (`didier_sim`) suit la même règle, à la dernière cible envoyée (il n'a pas de rampe).
- **Chemin roues** : `nodes/wheels_node.py` + `actions/wheels.py`. Règles de sécurité de
  `CLAUDE.md` (racine) : toute modification passe par la sim puis le protocole
  caméra. PWM : `MIN_PWM` 5 000 + |pourcent| × (`MAX_PWM` 39 318 − 5 000) / 100 ; une roue
  commandée à 0 reçoit 0 (L5-1b), valeurs gravées canal par canal dans `test/unit/test_wheels.py`.

## Données attendues

Hors du package, dans le dossier désigné par **`DIDIER_DATA_DIR`** (lu par `robot_config.py`) :

| Sous-dossier | Contenu | Lu par |
|---|---|---|
| `json/` | séquences, expressions, lumières, couleurs, relais, mappings | animations, LED, catalogue |
| `medias/` | `audios/`, `visuals/{mouth,eye}` (PNG du visage) | audio, visage |
| `db/` | anciennes bases SQLite audio/séquences | personne (le code qui les lisait, `didier_core/db/`, est supprimé en L5-5d) |
| `conf/` | `logging/`, `DEPLOY_SHA` (posé par Ansible) | journalisation, catalogue |

`json/`, `medias/` et `db/` vivent dans [`data/`](../../data/README.md) depuis L1e-4b (08/11) ;
`conf/` reste dans `legacy/dadou_robot_ros/` jusqu'à L1e-4c. Sur le Pi et dans les conteneurs, tout
est sous `/home/ros2_ws/src/robot/` (inchangé).

## Variables d'environnement

| Variable | Défaut | Qui la pose |
|---|---|---|
| `DIDIER_DATA_DIR` | `/home/ros2_ws/src/robot/` (barre finale ajoutée si absente ; vide = défaut) | les compose ARM/x86/sim (valeur = le défaut) ; `test/conftest.py` → `data/` |
| `ROBOT_NAME` | `didier` | les compose (namespace des nœuds, lot L1b) |

## Où il entre

| Contexte | Comment |
|---|---|
| Hôte (tests) | `test/conftest.py` : la racine du package, les packages frères et les firmwares de `legacy/` dans `sys.path`, `DIDIER_DATA_DIR` posé |
| Sim, x86, ARM (images) | contexte nommé `didier_core` du compose + `COPY --from=didier_core . /home/ros2_ws/src/didier_core` |
| Conteneurs (volumes) | `packages/didier_core` → `/home/ros2_ws/src/didier_core` (sur le Pi : `../../../../didier_core`) ; données sous `/home/ros2_ws/src/robot/` |
| Pi (Ansible) | liste `packages` de l'hôte robot ; `chemins_retires_robot` efface l'ancienne forme (`src/robot/{robot,setup.py,package.xml,…}`, `build/robot`, `install/robot`) avant la copie |
| Sentinelle de build | `packages/didier_core/change` (gitignorée) → `/home/ros2_ws/src/didier_core/change`, posée par Ansible (`sentinelle_build`) ou `make build`, effacée par `launch-ros-in-docker.sh` après `colcon build` |

## Tester

```bash
cd packages/didier_core && ../../.venv/bin/python -m pytest -q -o addopts=
```
