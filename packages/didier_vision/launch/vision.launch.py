"""Launch V1/V2 : heartbeat (vision_status) + suivi de personne
(person_tracker) + tableau des objets (objets_node, didier_perception, lot O1)
+ conversation temps réel (chat, V2 — OFF par défaut).

    ros2 launch didier_vision vision.launch.py
    ros2 launch didier_vision vision.launch.py score_threshold:=0.5 ema_alpha:=0.3
    ros2 launch didier_vision vision.launch.py chat_enabled:=true

Namespace (lot L1b) : tous les nœuds vivent sous /<ROBOT_NAME>/ (défaut
/didier/, variable posée par les docker-compose) : /didier/vision/person,
/didier/vision/status… — le MÊME nom que le robot qu'ils servent, sinon le
robot n'entend pas sa vision. La CLI doit préfixer (`ros2 topic echo
/didier/vision/person_box`).

POURQUOI un launch file plutôt que deux `ros2 run ... &` dans
conf/scripts/launch-ros-in-docker.sh (option envisagée par la mission V1) :
un seul process `ros2 launch` supervise proprement l'arrêt de tous les nodes
(un SIGINT sur le conteneur arrête les deux proprement, pas de wait manuel à
bash à maintenir), et les paramètres de person_tracker (camera_device,
model_path, score_threshold, ema_alpha) sont déclarés ici avec leurs défauts
plutôt qu'éparpillés en arguments CLI dans le script bash. Pattern déjà en
place côté robot pour la chaîne roues (packages/didier_drive/
launch/drive.launch.py du mono-dépôt) : même choix pour rester cohérent dans le parc.

Défauts alignés sur person_tracker_node.py (DEFAULT_MODEL_PATH etc.) — s'ils
divergent un jour, ce fichier prime au runtime (les défauts du node ne
servent que pour un lancement direct hors launch, ex. tests manuels).

POURQUOI chat_enabled=false PAR DÉFAUT (contrairement à person_tracker,
toujours lancé) : person_tracker est le SERVICE PRINCIPAL de ce dépôt
(perception, toujours utile) ; le node chat consomme un micro/haut-parleur
physiques et un budget LLM (API payante via OpenRouter) — il ne doit
s'activer qu'explicitement pour une séquence de spectacle qui en a besoin,
jamais par défaut au démarrage du conteneur.

POURQUOI aucun paramètre chat_* (llm_model, whisper_model...) n'est exposé
ICI contrairement à camera_device/model_path pour person_tracker : ces
valeurs viennent TOUTES de vision_config.config, lu directement par
ChatNode.__init__ via didier_vision.nodes._chat_wiring.default_chat_parameters —
les redéclarer ici en DeclareLaunchArgument imposerait soit de dupliquer les
défauts en dur (interdit par vision_config.py : "aucun autre fichier ne doit
coder une valeur par défaut en dur"), soit de les laisser vides par défaut
("") ce qui CASSERAIT le node au démarrage pour les paramètres non-string
(refresh_ms/beep_seconds : ROS2 rejette un override de type incompatible
avec le type déclaré côté node, ex. chaîne vide face à un entier). Pour un
réglage ponctuel, le pattern déjà établi dans ce dépôt (cf. docstring de
person_tracker_node.py) est `ros2 run didier_vision chat --ros-args -p
whisper_model:=tiny` — un lancement direct hors launch, pas un argument de
ce fichier.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction
from launch.conditions import IfCondition
from launch.substitutions import EnvironmentVariable, LaunchConfiguration
from launch_ros.actions import Node, PushRosNamespace
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    camera_device = LaunchConfiguration("camera_device")
    model_path = LaunchConfiguration("model_path")
    score_threshold = LaunchConfiguration("score_threshold")
    ema_alpha = LaunchConfiguration("ema_alpha")
    video_fps = LaunchConfiguration("video_fps")
    sim_camera_topic = LaunchConfiguration("sim_camera_topic")
    source_initiale = LaunchConfiguration("source_initiale")
    chat_enabled = LaunchConfiguration("chat_enabled")
    reflection_enabled = LaunchConfiguration("reflection_enabled")
    partenaire_nom = LaunchConfiguration("partenaire_nom")

    return LaunchDescription([
        DeclareLaunchArgument(
            "camera_device", default_value="/dev/video0",
            description="Périphérique V4L2 de la webcam USB (Jieli validée le 2026-07-04)",
        ),
        DeclareLaunchArgument(
            "model_path",
            default_value="/home/ros2_ws/models/efficientdet_lite0.tflite",
            description="Modèle MediaPipe EfficientDet-Lite0 int8 (téléchargé DANS l'image Docker, cf. machines/vision/docker/Dockerfile)",
        ),
        DeclareLaunchArgument(
            "score_threshold", default_value="0.4",
            description="Seuil de confiance MediaPipe pour retenir une détection 'person'",
        ),
        DeclareLaunchArgument(
            "ema_alpha", default_value="0.4",
            description="Coefficient de lissage exponentiel azimut/élévation (didier_vision/tracking/target_picker.py)",
        ),
        DeclareLaunchArgument(
            "video_fps", default_value="5.0",
            description="Cadence (i/s) du retour vidéo JPEG camera/image_raw/compressed"
                        " pour la console de régie (web_bridge) — 0 = désactivé",
        ),
        DeclareLaunchArgument(
            "sim_camera_topic", default_value="",
            description="Topic sensor_msgs/Image (rgb8) de la caméra Gazebo, proposée comme"
                        " source d'images à chaud (topic camera_source). Vide = option"
                        " INDISPONIBLE : défaut du robot réel ; renseigné par le seul banc PC x86"
                        " (VISION_SIM_CAMERA_TOPIC dans docker-compose-x86.yml)",
        ),
        DeclareLaunchArgument(
            "source_initiale", default_value="webcam",
            description="Source d'images au démarrage : webcam (défaut, robot réel) | gazebo"
                        " (accepté seulement si sim_camera_topic est posé ; la webcam n'est alors"
                        " PAS ouverte). VISION_SOURCE_INITIALE dans les compose de sim",
        ),
        DeclareLaunchArgument(
            "chat_enabled", default_value="false",
            description="Active le node de conversation temps réel (micro -> LLM -> voix) — OFF par défaut, cf. docstring de module",
        ),
        DeclareLaunchArgument(
            "reflection_enabled", default_value="false",
            description="Active le metteur en scène intérieur (reflection : réflexion LLM asynchrone,"
                        " tableau de situation, tours spontanés) — OFF par défaut comme chat_enabled"
                        " (budget LLM + images vers le cloud) ; la parole ne l'écoute que si"
                        " CHAT_REFLEXION est aussi posé",
        ),
        DeclareLaunchArgument(
            "partenaire_nom", default_value="",
            description="Nom du partenaire de scène au tableau des objets (lot T101, objets_node)."
                        " VIDE par défaut = jamais de partenaire (robot réel) ; renseigné par la seule"
                        " sim (VISION_SIM_PARTENAIRE du compose de sim)",
        ),

        DeclareLaunchArgument("robot_name",
                              default_value=EnvironmentVariable("ROBOT_NAME", default_value="didier"),
                              description="Nom du robot = namespace ABSOLU de tous les nœuds"
                                          " (défaut : variable ROBOT_NAME, sinon didier)"),

        # Lot L1b : UN groupe, UN PushRosNamespace absolu (/didier/... par défaut),
        # jamais de namespace= par nœud (on l'oublierait au prochain).
        GroupAction([
            PushRosNamespace(["/", LaunchConfiguration("robot_name")]),

            # V0 : heartbeat, preuve de vie ROS bout-en-bout (déjà validé sur le
            # Pi 5, gardé tel quel — vision/status ne doit jamais disparaître,
            # même si person_tracker échoue à démarrer faute de caméra/modèle).
            Node(package="didier_vision", executable="vision_status", name="vision_status"),

            # V1 : suivi de personne -> vision/person (silence = personne perdue,
            # cf. ARCHITECTURE.md et person_tracker_node.py).
            Node(
                package="didier_vision",
                executable="person_tracker",
                name="person_tracker",
                parameters=[{
                    "camera_device": camera_device,
                    "model_path": model_path,
                    "score_threshold": score_threshold,
                    "ema_alpha": ema_alpha,
                    "video_fps": video_fps,
                    # ParameterValue(str) : sans lui, launch_ros relit la chaîne comme du
                    # YAML et une valeur vide (robot réel) deviendrait None -> rejet.
                    "sim_camera_topic": ParameterValue(sim_camera_topic, value_type=str),
                    "source_initiale": ParameterValue(source_initiale, value_type=str),
                }],
            ),

            # V2 : conversation temps réel -> topics face/animation existants du
            # robot (cf. ARCHITECTURE.md, chat_node.py). Lancé UNIQUEMENT si
            # chat_enabled:=true — sinon ce Node n'apparaît même pas dans la
            # description résolue (IfCondition), pas de tentative de démarrage
            # avortée qui polluerait les logs. Aucun paramètre transmis : le node
            # construit ses propres défauts depuis vision_config.config (cf.
            # POURQUOI en tête de fichier) — un réglage ponctuel passe par
            # `ros2 run didier_vision chat --ros-args -p <param>:=<valeur>`.
            Node(
                package="didier_vision",
                executable="chat",
                name="chat",
                condition=IfCondition(chat_enabled),
            ),

            # Tableau des objets (lots O0-O1, 18/11, étude docs/etudes/etude-objets-vus-et-carte.md) :
            # SEUL écrivain de scene/objets, lu par la bouche, la réflexion, le sélecteur et la
            # régie. Toujours lancé, comme person_tracker : sans carte ni pose (Pi en rue) il
            # publie un tableau VIDE, sans réseau ni coût ; la caméra y entrera au lot O2.
            # partenaire_nom (T101) : ParameterValue(str), même raison que sim_camera_topic.
            Node(package="didier_perception", executable="objets_node", name="objets_node",
                 parameters=[{"partenaire_nom": ParameterValue(partenaire_nom, value_type=str)}]),

            # Metteur en scène intérieur (boucle de réflexion, étude dadou_robot_ros
            # docs/etude-niveaux-reflexion.md) : lancé UNIQUEMENT si
            # reflection_enabled:=true. Ne commande jamais le corps. Défauts
            # (destination, modèles) : vision_config.config, comme pour chat.
            Node(
                package="didier_vision",
                executable="reflection",
                name="reflection",
                condition=IfCondition(reflection_enabled),
            ),
        ]),
    ])
