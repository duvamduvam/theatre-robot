# didier_vision — le cerveau perceptif de Didier (Pi vision)

Le code qui tourne sur le Pi 5 « vision » : suivi de personne (webcam → MediaPipe → `vision/person`),
conversation temps réel (micro → VAD → STT → LLM streamé → voix Piper + expressions du visage),
metteur en scène intérieur (réflexion LLM asynchrone) et heartbeat `vision/status`. Il PUBLIE des
perceptions et des demandes d'animation ; il ne commande jamais les moteurs (la sécurité mouvement
reste dans `didier_drive`/`didier_core`). Le metteur en scène PROPOSE au sélecteur, qui décide (`jeu/proposition`) :
s'arrêter, jouer un geste, aller voir un objet ou quelqu'un (il le nomme, jamais une distance). Package ament_python depuis le lot **L1e-3d** (08/11) :
c'était le package `vision`, code dans `legacy/dadou_vision_ros/vision/` et `setup.py`/`package.xml`
dans `legacy/dadou_vision_ros/conf/ros2/`, assemblés à plat dans `ros2_ws/src/vision/` par Docker
et Ansible. Seul le CODE a bougé ; noms de nœuds, de topics et d'exécutables sont inchangés.

## Contrat

- **Nom** : `didier_vision` (package et module). Code dans `didier_vision/didier_vision/`
  (`nodes/` I/O ROS seulement, `ai/` logique pure, `audio/`, `tracking/`, `db/`, `status.py`,
  `vision_config.py`). Tests hôte dans `test/` (jamais installés). Launch dans `launch/`.
- **Exécutables** (gravés par `didier_core/test/unit/test_arborescence.py`) : `vision_status`,
  `person_tracker`, `chat`, `reflection`. Lancés par `launch/vision.launch.py`
  (`ros2 launch didier_vision vision.launch.py chat_enabled:=true`) ; `chat` et `reflection`
  sont OFF par défaut. À la main : `ros2 run didier_vision <exécutable> --ros-args -r __ns:=/didier`.
- **Dépend de** `theatre_interfaces` (StringTime), `theatre_contrats` (contrat, codec),
  `dadou_utils_ros` (lib partagée) — tous trois dans le même `src/`. Aucune dépendance vers
  `didier_core`.

## Données attendues

Hors du package, dans le dossier désigné par **`DIDIER_VISION_DATA_DIR`** (lu par
`vision_config.py`) :

| Sous-dossier | Contenu | Lu par |
|---|---|---|
| `conf/` | `secret` (clés API, **posé par le rôle Ansible `secrets`, gitignoré, jamais affiché**), `secret.example` (le modèle) | `get_secret` |
| `medias/` | `voices/didier.onnx` + `.json` (voix Piper, **téléchargée par Ansible**, absente du dépôt), `pictures/` | TTS Piper, caméra |
| `db/` | historique de conversation (SQLite, gitignoré) | `db/chat_db.py` |
| `models/` | modèle de détection (téléchargé dans l'image) | détecteur |

`conf/` (et l'ancien flux vidéo `conf/mediamtx/`) = `machines/vision/` du dépôt depuis L1e-4c (11/11),
copié par Ansible ; `medias/` et `db/` sont des fichiers d'exécution du Pi (voix téléchargée,
historique), absents du dépôt. L'outil `tools/banc_s4_0.py` (banc de la bouche : formes d'appel du
08/12, et rejeu du banc de cohérence sur le code de prod, étape `prod`) vit dans ce package, non
installé ; `banc_bouche.py` et `banc_coherence.py` (protocole GESTE) sont partis au lot S4-a. `banc_pointage.py` (17/11 : un modèle de vision sait-il montrer l'objet nommé, et où
tombe-t-il au sol ? — `docs/etudes/etude-objets-vus-et-carte.md` §4 et §14) en est sorti en L5 (T15) :
il lit les fichiers de `didier_rehearsal` et `didier_sim`, c'est donc un outil d'assemblage,
`atelier/outils/banc_pointage.py` ; son test reste ici.

## Les textes donnés à l'IA (30/12)

Ils sont en français dans `didier_vision/textes/`, plus dans le code :

| Fichier | Ce qu'il dit |
|---|---|
| `caractere.md` | qui est Didier |
| `personnalites.md` | les personnalités au choix (naïf, bougon, vantard, mauvaise foi) |
| `parler.md` | comment il parle, et quoi faire dans un silence, un bug joué, un refus |
| `gestes.md` | ce que son corps sait faire, et quand |
| `mise-en-scene.md` | le metteur en scène intérieur, l'invention des gestes |
| `verificateur.md` | le contrôle d'une réplique contre ce que le corps a fait |

Une section = `## nom` puis le texte ; le haut du fichier est pour nous, jamais envoyé. Modifier un texte = relancer la
vision (sur le Pi : redéployer). Restent dans le code les bouts de phrase assemblés avec des mesures (« ce qui t'entoure »)
et les raisons de refus du corps (`ai/move_task.py`).

## La bouche aux outils (lot S4-a, 08/12)

La bouche (`ai/conversation.py`, `ai/llm_stream.py`) ne rend plus de texte libre : à chaque réponse,
le LLM remplit UN outil de la liste fermée de `ai/outils.py` — un geste (`aller_voir`, `faire_le_tour`,
`tourner_vers`, `tourner`, `avancer`, `regarder`, `s_arreter`, `repartir`), ou `dire` (la réplique, lue
au fil de l'eau, et l'émotion). Étude : `docs/etudes/etude-s4-regisseur-bouche.md` §3-§4, banc S4-0.

| Réponse | Modèle | Outils offerts | Choix |
|---|---|---|---|
| 1, David parle | Haiku 5.5, réflexion coupée (`chat_llm_model`) | gestes + `dire` + `se_taire` | outil forcé (`any`) |
| après la réponse du corps | Sonnet 5.5 sans réflexion (`chat_llm_apres_corps_model`) | `dire` seul | `auto` (Sonnet refuse l'outil forcé) |
| continuation d'une tâche (M4) | Sonnet 5.5 | gestes + `dire` | `auto` |
| tour spontané | Haiku 5.5 | `dire` seul | `dire` forcé |
| secours OpenRouter, réponse 1 | même modèle | `dire` + `se_taire` (David parle) + « ton corps redémarre » | outil forcé (`any`) |

**Se taire (T202)** : sur les seuls tours où quelqu'un a parlé (micro, parole coupée, texte tapé),
`se_taire` = « ce n'était pas pour moi » : ni voix, ni geste, visage au repos, la phrase reste dans
l'historique marquée comme telle, ligne « Pas pour lui » au journal. Accompagné d'une réplique ou d'un
geste, Didier répond. Sans mouvement à la voix, `dire` + `se_taire`. Son silence est
vérifié par une question à part (`outils.JUGE_CONSIGNE`) ; doute ou panne, il répond. Mesures : banc
`tools/banc_t202.py`, `docs/etudes/etude-a-qui-on-parle.md`.

Un geste part au corps (`rehearsal/chat_move`) AVANT toute parole ; la bouche attend la réponse du
jeu, puis le verdict du régisseur pour un geste (T164 ; 0,5 s au plus en tout), et la lit comme RÉSULTAT de l'outil (phrases de `theatre_contrats.reponse_corps` :
parti / fait / refusé + raison / sans réponse). Sans mouvement à la voix (vrai robot), aucun geste.
L'historique garde les appels d'outils. Interface d'attente pour S4-b (fin du geste remise à la
bouche) : `llm_stream.Tour.resultat(phrase)` pour un geste du tour, et le tour de continuation
(`mode=SUITE`) servi par `MoveTask` pour la fin d'un geste — rien d'autre n'est ajouté ici.

## Variables d'environnement

| Variable | Défaut | Qui la pose |
|---|---|---|
| `DIDIER_VISION_DATA_DIR` | `/home/ros2_ws/src/vision/` (barre finale ajoutée si absente ; vide = défaut) | les compose ARM/x86 (valeur = le défaut) ; `test/conftest.py` → `legacy/dadou_vision_ros/` |
| `ROBOT_NAME` | `didier` | les compose (namespace des nœuds, lot L1b) |
| `CHAT_*` (`CHAT_VAD_FACTOR`, `CHAT_WHISPER_MODEL`, `CHAT_PARTENAIRE`, `CHAT_MOUVEMENT`, `CHAT_SUIVI`, `CHAT_REFLEXION`, `CHAT_LLM_MODEL`) | absentes = réglages du robot | le compose x86 (banc PC) seulement ; lues au démarrage de `chat`, détail dans `vision_config.py` |

La racine remplace l'ancien calcul « parent du dossier du package » (qui cassait en install-space :
symlinks provisoires `install/vision/.../conf` et `medias`, devenus inutiles). **La voix** :
`chat_piper_voice` = `<DIDIER_VISION_DATA_DIR>medias/voices/didier.onnx`, soit
`/home/ros2_ws/src/vision/medias/voices/didier.onnx` dans le conteneur (chemin final inchangé ;
valeurs gravées par `test/unit/test_didier_vision_data_dir.py`).

## Où il entre

| Contexte | Comment |
|---|---|
| Hôte (tests) | `test/conftest.py` : la racine du package et les packages frères (`theatre_contrats`, `dadou_utils_ros`) dans `sys.path`, `DIDIER_VISION_DATA_DIR` posé |
| Images ARM / x86 | contexte nommé `didier_vision` (compose ARM `additional_contexts`, compose du banc `machines/sim/banc-vision/docker-compose-x86.yml`) + `COPY --from=didier_vision . /home/ros2_ws/src/didier_vision` |
| Conteneurs (volumes) | `packages/didier_vision` → `/home/ros2_ws/src/didier_vision` (sur le Pi : `../../../../didier_vision`) ; données sous `/home/ros2_ws/src/vision/` |
| Sentinelle de build | `packages/didier_vision/change` (gitignorée) → `/home/ros2_ws/src/didier_vision/change`, lue puis effacée par `launch-ros-in-docker.sh` après `colcon build` |
| Pi (Ansible) | liste `packages` de l'hôte vision — **à faire (moitié Ansible de 3d, voir chantiers.md)** |

## Tester

Le venv robot n'a pas `sqlobject` : la vision a SON venv (`packages/didier_vision/.venv`, `requirements-test.txt` à côté).

```bash
cd packages/didier_vision && .venv/bin/python -m pytest -q -o addopts=
```
