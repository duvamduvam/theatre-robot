#!/usr/bin/env python3
"""Node rclpy + serveur aiohttp (HTTP + WebSocket) du pont web : supervision,
contenus (animation/face/audio/robot_lights), panneau technique, retour vidéo
MJPEG (/video) et pilotage roues W3 SIM-ONLY (message "drive" -> Twist sur
cmd_vel_web, UNIQUEMENT si drive_enabled=true -- défaut false, publisher non
créé sinon). Toujours AUCUN verrou e_stop (W1). La whitelist des contenus vit
dans web_protocol.py (import unique de vérité, testé en isolation) ; le drive
est un canal séparé, hors whitelist, avec plafond dur drive_to_twist.
Page « scène » (/scene) : mêmes WebSocket et sessions que la console ; ses
topics de répétition (route...) n'existent que si rehearsal_enabled (SIM-ONLY).

PIÈGE DEUX BOUCLES D'ÉVÉNEMENTS : rclpy.spin() est une boucle bloquante propre
à rclpy ; aiohttp a besoin de SA PROPRE boucle asyncio pour servir les
WebSockets. On ne les mélange PAS dans le même thread (rclpy.spin() ne rend
jamais la main à un event loop asyncio, et inversement) :
 - rclpy.spin(node) tourne dans un thread dédié (daemon, démarré dans main()) ;
 - aiohttp (web.run_app, boucle asyncio) tourne dans le thread principal.
Les deux communiquent par trois canaux, chacun protégé pour son usage :
 - `publisher.publish()` est thread-safe côté rclpy (documenté) : les
   handlers WebSocket (thread asyncio) appellent directement
   WebBridgeNode.publish_cmd(), aucune synchronisation nécessaire ;
 - `self.last_topics` (dernier payload par topic, pour la supervision) est
   ÉCRIT par les callbacks d'abonnement (thread spin) et LU par le timer
   asyncio qui construit le message "state" (thread aiohttp) : protégé par
   `self.lock` (threading.Lock, PAS asyncio.Lock -- les deux accès ne sont
   pas dans la même boucle d'événements).
 - les messages "feed" (TOPICS_FLUX, ex. chat_transcript) font le chemin
   INVERSE : reçus par un callback d'abonnement (thread spin), ils doivent être
   diffusés aux WebSockets (thread asyncio) IMMÉDIATEMENT et dans l'ordre. On
   n'y touche JAMAIS app["clients"] depuis le thread spin (dict muté par les
   handlers asyncio) : le callback ne fait que `loop.call_soon_threadsafe` vers
   une file asyncio, qu'un consommateur UNIQUE (_feed_loop) vide et diffuse.
   Une file + un consommateur plutôt qu'une tâche par message : c'est ce qui
   garantit l'ORDRE des répliques d'une conversation.
`SessionManager`, lui, n'est touché QUE depuis le thread asyncio (tous les
handlers WS + le timer de diffusion y tournent) : pas besoin de le protéger.
"""

import asyncio
import io
import json
import logging
import os
import pathlib
import threading
import time
import uuid
from datetime import datetime, timezone

import aiohttp
import rclpy
from aiohttp import web, WSMsgType
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from PIL import Image as PILImage
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import Empty

from theatre_interfaces.msg import StringTime
# Codec StringTime commun (lot L1a) : `loads` et non decode_or_raw — le pont
# n'attrape que TypeError/JSONDecodeError (pas tout ValueError) et sa
# sémantique générique est gardée à l'identique.
from theatre_contrats import donnees, qos, stringtime, topics as contrats_topics
from didier_web import apercu_lumieres, lecture_donnees, panneau_appareils, panneau_audio
from didier_web.web_catalog import build_catalog
from didier_web.web_protocol import (
    DATA_EDIT_TOPIC, DRIVE_TIMEOUT_S, TOPICS_FLUX, TOPICS_LECTURE,
    VALIDATION_SIM_DEMANDE_TOPIC, WRITE_TIMEOUT_S, DriveFlow,
    ProtocolError, SessionManager, build_ack, build_err, build_feed,
    build_hb_ack, build_hello, build_lumieres, build_state, drive_to_twist,
    effective_whitelist, mode_from_domain_id, parse_client_message,
    ordres_hors_stop, rehearsal_allowed, scene_stop_commands, snapshot_visible, stop_all_commands,
)
from didier_web.tickets import PareRafale, construire_ticket, nom_fichier

STATE_PERIOD_S = 2.0  # cadence de diffusion du message "state" à tous les clients
# Topic de l'aperçu des bandes LED (lot I0) : littéral de la whitelist (WHITELIST_SPECTACLE).
ROBOT_LIGHTS_TOPIC = "robot_lights"
FACE_TOPIC = "face"
# Relecture de l'aperçu : 10 Hz, ne pousse qu'au changement (quelques messages par bug).
LUMIERES_PERIOD_S = 0.1


def _maintenant_ms() -> float:
    """Horloge de l'aperçu des lumières : monotone, en ms (le modèle ne compare que des écarts)."""
    return time.monotonic() * 1000.0
NODES_REFRESH_PERIOD_S = 5.0  # get_node_names_and_namespaces() : évite de le refaire à 2 Hz
# Boucle de zéro pilotage : 20 Hz, comme le twist_deadman des roues -- assez
# fin pour publier l'arrêt franc peu après DRIVE_TIMEOUT_S (0.3 s) de silence.
DRIVE_TICK_S = 0.05
# Une frame vidéo plus vieille que ce délai = "flux tari" : l'endpoint /video
# répond 503 (l'UI affiche "pas de vidéo") au lieu de servir une image figée.
VIDEO_STALE_S = 2.0
# Profondeur de la file de flux (thread spin -> boucle asyncio). Une conversation
# produit quelques messages par minute : 256 ne sature que si la boucle asyncio
# est bloquée ; on jette alors (avec un WARNING) plutôt que de grossir sans fin.
FEED_QUEUE_MAX = 256
# Raison de refus commune aux messages qui exigent l'écriture (cmd/drive/stop) :
# l'UI s'en sert telle quelle dans son journal d'erreurs.
ERR_LECTURE_SEULE = "écriture non détenue"
# Onglet « Audio » (22/11) : la veille audio du banc PC (machines/sim/banc-vision/audio_veille.py)
# répond en local ; au-delà de ce délai elle est déclarée injoignable (la page le dit en rouge).
AUDIO_BANC_TIMEOUT_S = 0.8
AUDIO_BANC_ACTION_TIMEOUT_S = 12.0   # > délai du bip côté veille (10 s)
# Re-détection : `audio_banc.py choisir auto` essaie chaque casque (~8 s) et écoute chaque micro
# (2 s) ; le pont attend sa fin (sondage 1 s) au plus ce temps avant de rouvrir le micro.
AUDIO_BANC_REDETECTION_MAX_S = 200.0
AUDIO_BANC_SONDE_S = 1.0
# Parole OFF -> ON : le temps que le arecord de la tête meure avant d'en relancer un.
AUDIO_BANC_PAUSE_MICRO_S = 0.5


class WebBridgeNode(Node):

    def __init__(self):
        super().__init__("web_bridge_node")

        # 8765 et pas 8088 : 8088 est le port par défaut de Superset, collision
        # RÉELLE constatée sur le PC de dev (réseau host, bind refusé au premier
        # lancement). Surchargable via le paramètre (WEB_PORT côté compose sim).
        self.declare_parameter("web_port", 8765)
        self.declare_parameter("token", "")
        self.declare_parameter("json_dir", "/home/ros2_ws/json")
        # SÉCURITÉ (SIM-ONLY) : le pilotage roues est derrière ce drapeau, FALSE
        # par défaut. Sans lui, le publisher cmd_vel_web n'est même pas créé --
        # aucune ligne de code ne PEUT publier de mouvement (même garantie
        # structurelle que la whitelist pour les topics de contenu).
        self.declare_parameter("drive_enabled", False)
        # Plafonds DURS appliqués côté serveur (drive_to_twist) : un navigateur
        # bugué/compromis ne peut pas les outrepasser. Valeurs prudentes par
        # défaut ; à caler après calibration max_wheel_speed (feuille de route §3).
        self.declare_parameter("max_linear", 0.5)
        self.declare_parameter("max_angular", 1.0)
        # Retour vidéo (caméra embarquée) : topic sensor_msgs/Image et cadence
        # max d'encodage JPEG (le Pi ne doit pas encoder plus vite que servi).
        self.declare_parameter("camera_topic", "camera/image_raw")
        self.declare_parameter("video_fps", 10)
        # true = le topic caméra porte du sensor_msgs/CompressedImage DÉJÀ en
        # JPEG (vrai robot : person_tracker du Pi vision publie
        # camera/image_raw/compressed, ~125 Ko/s — cf. dadou_vision_ros) :
        # les octets sont servis TELS QUELS en MJPEG, zéro ré-encodage.
        # false (défaut) = sensor_msgs/Image brut à encoder ici (sim : caméra gz).
        self.declare_parameter("camera_compressed", False)
        # Second flux vidéo, LECTURE SEULE : ce que la perception de Didier (person_tracker
        # du conteneur vision) voit et republie en CompressedImage JPEG -- en sim, la
        # webcam du PC, alors que camera_topic est la caméra Gazebo. Vide (défaut) =
        # désactivé : aucun abonnement, /perception répond 404, hello.perception=false
        # (rien ne change sur le vrai robot). Jamais inscriptible : ce topic n'est
        # pas dans la whitelist, le pont n'y publie rien.
        self.declare_parameter("perception_topic", "")
        # Troisième flux, LECTURE SEULE : « Didier vu de l'extérieur » (caméra de
        # poursuite Gazebo, SIM-ONLY, sensor_msgs/Image BRUT encodé ici comme
        # camera_topic). Vide (défaut) = désactivé : aucun abonnement, /exterior
        # répond 404, hello.exterior=false (le vrai robot n'a pas cette caméra).
        # Hors whitelist : le pont n'y publie rien.
        self.declare_parameter("exterior_topic", "")
        # SÉCURITÉ (SIM-ONLY) : topics de répétition simulée (route, route_speed,
        # rehearsal/cmd) de la page « scène ». FALSE par défaut ; même true, ignoré
        # hors domaine 43 (cf. plus bas) -- le vrai robot n'a jamais ces topics.
        self.declare_parameter("rehearsal_enabled", False)
        # Tickets « Noter un problème » (08/11) : un fichier JSON par ticket, dans le
        # dossier de log du conteneur — monté sur le PC en sim, ramassé par
        # conf/scripts/ramasser_traces.py (voir didier_web/tickets.py).
        self.declare_parameter("tickets_dir", "/home/ros2_ws/log/tickets")
        # Édition des données à travers le robot (lot L1d-3). data_edit_enabled suit le
        # drapeau DATA_EDIT (même valeur que `enabled` de data_edit_node), FALSE par
        # défaut : sans lui, le publisher `data_edit` n'est même pas créé et la page ne
        # montre pas son éditeur. data_dir : racine des données (json/ + medias/), la
        # même que data_edit_node, lue par GET /api/data (lecture seule).
        self.declare_parameter("data_edit_enabled", False)
        self.declare_parameter("data_dir", "/home/ros2_ws/src/robot")
        # Onglet « Audio » (22/11, SIM-ONLY) : port LOCAL de la veille audio du banc PC
        # (audio_veille.py, lancée par seance-chantiers.sh sur l'hôte). Le pont (réseau host)
        # la relaie à la page ; hors domaine 43 elle n'est jamais contactée.
        self.declare_parameter("audio_banc_port", 8767)

        self.web_port = self.get_parameter("web_port").value
        self.json_dir = self.get_parameter("json_dir").value
        self.tickets_dir = pathlib.Path(str(self.get_parameter("tickets_dir").value))
        self.pare_rafale_tickets = PareRafale()
        token = self.get_parameter("token").value or None
        self.drive_enabled = bool(self.get_parameter("drive_enabled").value)
        self.max_linear = float(self.get_parameter("max_linear").value)
        self.max_angular = float(self.get_parameter("max_angular").value)
        self.camera_topic = self.get_parameter("camera_topic").value
        self.video_fps = max(1, int(self.get_parameter("video_fps").value))
        self.camera_compressed = bool(self.get_parameter("camera_compressed").value)
        self.perception_topic = str(self.get_parameter("perception_topic").value or "")
        self.exterior_topic = str(self.get_parameter("exterior_topic").value or "")
        self.data_edit_enabled = bool(self.get_parameter("data_edit_enabled").value)
        self.data_dir = str(self.get_parameter("data_dir").value)
        self.audio_banc_url = "http://127.0.0.1:{}".format(int(self.get_parameter("audio_banc_port").value))

        # ROS_DOMAIN_ID n'est pas exposé comme paramètre de node par rclpy :
        # c'est une variable d'environnement du PROCESSUS, lue une fois au
        # démarrage (elle ne change jamais en cours de vie du node).
        try:
            self.domain_id = int(os.environ.get("ROS_DOMAIN_ID", "-1"))
        except ValueError:
            self.domain_id = -1

        # Répétition : demandée ET domaine 43. Demandée sur un autre domaine = refus
        # LOGGUÉ en ERROR (jamais silencieux : l'opérateur croirait avoir les
        # boutons), et le node continue sans eux.
        rehearsal_demandee = bool(self.get_parameter("rehearsal_enabled").value)
        self.rehearsal_enabled = rehearsal_demandee and rehearsal_allowed(self.domain_id)
        if rehearsal_demandee and not self.rehearsal_enabled:
            self.get_logger().error(
                "rehearsal_enabled IGNORÉ : domain_id={} n'est pas la simulation (43)"
                " -- topics de répétition désactivés.".format(self.domain_id))
        # Whitelist EFFECTIVE : source unique pour les publishers ET pour le
        # parseur des cmd (handle_client_message).
        self.whitelist = effective_whitelist(self.rehearsal_enabled)

        self.sessions = SessionManager(token)

        # last_topics : topic -> {"msg": <valeur brute décodée>, "at_s": horloge monotone}.
        self.lock = threading.Lock()
        self.last_topics = {}
        # Aperçu des bandes LED (lot I0) : nourri par le listener de robot_lights (topic de la
        # whitelist, donc déjà écouté), lu à chaque `state`. Sous self.lock (deux threads).
        self.apercu_lumieres = apercu_lumieres.Apercu(self.json_dir, _maintenant_ms())
        self.node_names_cache = []

        # Un publisher/subscriber par topic whitelisté : IMPOSSIBLE de publier
        # ailleurs (pas de create_publisher générique côté handlers WS).
        self.publishers_by_topic = {
            topic: self.create_publisher(StringTime, topic, 10) for topic in sorted(self.whitelist)
        }
        for topic in sorted(self.whitelist):
            self.create_subscription(StringTime, topic, self._make_listener(topic), 10)

        # Topics d'ÉTAT en lecture seule (surbrillance des options actives,
        # 2026-07-13) : publiés LATCHÉS par chat_node (Pi vision) — l'abonné
        # DOIT être TRANSIENT_LOCAL lui aussi, sinon un pont démarré après le
        # chat ne verrait l'état qu'à la PROCHAINE transition (piège déjà vécu
        # sur animation_state). Aucun publisher créé : impossibles à publier
        # depuis le web (hors WHITELIST, cf. web_protocol.TOPICS_LECTURE).
        for topic in sorted(TOPICS_LECTURE):
            self.create_subscription(
                StringTime, topic, self._make_listener(topic),
                QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))

        # Topics de FLUX (chat_transcript) : chaque message est diffusé tel quel
        # à tous les clients, sans passer par last_topics (qui n'en garde que le
        # dernier, lu à 2 Hz). QoS par défaut VOLATILE depth 10 : compatible avec
        # un publieur volatile comme avec un latché ; on ne rejoue PAS l'historique
        # (une page rechargée repart d'une conversation vide -- voulu, un
        # transcript périmé n'est pas un état). Aucun publisher : hors WHITELIST.
        # feed_sink : posé par la boucle asyncio quand elle démarre (voir
        # _background_loops_ctx) ; None avant, donc les messages d'avant sont
        # jetés -- personne n'est connecté pour les recevoir.
        self.feed_sink = None
        for topic in sorted(TOPICS_FLUX):
            self.create_subscription(StringTime, topic, self._make_feed_listener(topic), 10)

        # --- Édition des données (L1d-3) -------------------------------------------
        # Deux publishers DÉDIÉS, hors whitelist (un `cmd` générique ne les atteint pas),
        # qos.volatile(10) comme leurs abonnés (jamais latché : une demande rejouée à un
        # écrivain redémarré réécrirait une vieille retouche). Chacun n'existe que sous
        # sa condition ; None = refus explicite du handler, rien ne peut partir.
        self.data_edit_pub = self.create_publisher(StringTime, DATA_EDIT_TOPIC, qos.volatile(10)) \
            if self.data_edit_enabled else None
        # La porte sim n'existe qu'en simulation : même garde que la répétition.
        self.validation_sim = rehearsal_allowed(self.domain_id)
        self.validation_demande_pub = self.create_publisher(
            StringTime, VALIDATION_SIM_DEMANDE_TOPIC, qos.volatile(10)) if self.validation_sim else None
        # Onglet « Audio » : le banc PC n'existe qu'en simulation (même garde). Le dernier tour
        # entendu (flux chat_hearing) est gardé ici pour le témoin « Didier m'entend ».
        self.audio_banc = rehearsal_allowed(self.domain_id)
        self.dernier_entendu = None   # (payload décodé, horloge monotone) sous self.lock
        self.redetection_en_cours = False   # touché seulement depuis la boucle asyncio

        # --- Réarmement du corps sûr (lot A0-5, 24/11) ------------------------------
        # Publisher DÉDIÉ, hors whitelist (un `cmd` générique ne l'atteint pas), sur le robot
        # comme en sim : un verrou en pleine rue doit pouvoir se lever depuis la page (spec A0
        # §15). Fiable, profondeur 10 = la QoS de l'abonné (didier_corps_sur/contrat.py).
        # Sans danger par construction : le nœud refuse tant que la cause est là.
        self.rearmer_pub = self.create_publisher(
            Empty, contrats_topics.CORPS_SUR_REARMER,
            QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE))

        # --- Pilotage roues (SIM-ONLY, W3) --------------------------------------
        # Le publisher cmd_vel_web N'EXISTE que si drive_enabled : quand il vaut
        # None, publish_twist() est un no-op -- aucun mouvement possible, quoi
        # que fasse un client. DriveFlow décide quand publier l'arrêt franc.
        self.twist_pub = self.create_publisher(Twist, "cmd_vel_web", 10) \
            if self.drive_enabled else None
        self.drive_flow = DriveFlow()
        self._drive_active = False  # salve en cours ? (log INFO début/fin une seule fois)

        # --- Retour vidéo (caméra embarquée + perception) ------------------------
        # Une DerniereFrameJpeg par flux (écrite par le callback thread spin, lue par
        # l'endpoint HTTP thread asyncio) ; le throttle y est fait AVANT encodage.
        self.flux_camera = DerniereFrameJpeg(self.video_fps)
        if self.camera_compressed:
            self.create_subscription(
                CompressedImage, self.camera_topic, self._on_camera_compressed, 10)
        else:
            self.create_subscription(Image, self.camera_topic, self._on_camera, 10)

        self.flux_perception = DerniereFrameJpeg(self.video_fps)
        if self.perception_topic:
            # Best effort depth 1 : compatible avec un éditeur capteur (best effort)
            # comme fiable ; on ne garde que la dernière frame de toute façon.
            self.create_subscription(
                CompressedImage, self.perception_topic, self._on_perception,
                QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))

        self.flux_exterieur = DerniereFrameJpeg(self.video_fps)
        if self.exterior_topic:
            # Même QoS que perception (best effort depth 1 : seule la dernière
            # frame compte) ; le capteur gz publie du brut, donc encodage ici.
            self.create_subscription(
                Image, self.exterior_topic, self._on_exterior,
                QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))

        self.get_logger().info(
            "web_bridge_node prêt : port={} domain_id={} token_required={} json_dir={}"
            " drive_enabled={} max_linear={} max_angular={} camera_topic={}"
            " camera_compressed={} video_fps={} rehearsal_enabled={} perception_topic={!r}"
            " exterior_topic={!r} data_edit_enabled={} validation_sim={} data_dir={}".format(
                self.web_port, self.domain_id, self.sessions.token_required, self.json_dir,
                self.drive_enabled, self.max_linear, self.max_angular,
                self.camera_topic, self.camera_compressed, self.video_fps,
                self.rehearsal_enabled, self.perception_topic, self.exterior_topic,
                self.data_edit_enabled, self.validation_sim, self.data_dir))
        # Relecture adverse de L3a (28/11) : un ordre d'appareil que le STOP n'enverra pas (type
        # d'organe inconnu ou hors whitelist) est dit au démarrage, jamais écarté en silence.
        for appareil, type_organe, topic in ordres_hors_stop(self.whitelist):
            self.get_logger().error(
                "STOP : l'ordre {} de l'appareil {} (type {!r}) n'est PAS arrêté par STOP"
                " (type d'organe inconnu ou hors whitelist)".format(topic, appareil, type_organe))
        if self.drive_enabled:
            # Trace explicite au démarrage : le pilotage roues est ACTIF (sim).
            self.get_logger().warning(
                "PILOTAGE ROUES WEB ACTIF (drive_enabled=true) -- cmd_vel_web publié,"
                " plafonds lin={} m/s ang={} rad/s. SIM-ONLY : protocole caméra requis"
                " avant tout usage sur le vrai robot.".format(self.max_linear, self.max_angular))

    def _make_listener(self, topic):
        """Une closure par topic : le callback doit savoir sous quelle clé
        ranger la valeur reçue dans last_topics."""
        def _on_message(msg):
            try:
                value = stringtime.loads(msg.msg)
            except (TypeError, json.JSONDecodeError):
                # Payload non-JSON (ne devrait pas arriver, cf. décodage StringTime
                # commun côté nodes robot) : republié tel quel, la supervision ne
                # doit jamais planter sur un topic externe au bridge.
                value = msg.msg
            with self.lock:
                self.last_topics[topic] = {"msg": value, "at_s": time.monotonic()}
                if topic == ROBOT_LIGHTS_TOPIC:
                    # msg.time compte : il remplace la durée de l'entrée (fin -> repos).
                    self.apercu_lumieres.recevoir(value, msg.time, _maintenant_ms())
                elif topic == FACE_TOPIC:
                    # Le corps suit le visage (même règle que lights_node, étude visage §12.6).
                    self.apercu_lumieres.recevoir_visage(value, msg.time, _maintenant_ms())
        return _on_message

    def instant_lumieres(self) -> dict:
        with self.lock:
            return self.apercu_lumieres.instant(_maintenant_ms())

    def _make_feed_listener(self, topic):
        """Callback d'un topic de flux (thread SPIN). Décode comme _make_listener
        (JSON, sinon chaîne brute), puis confie le message à feed_sink -- qui
        traverse vers le thread asyncio. Surtout PAS de send direct ici : les
        WebSockets appartiennent à la boucle asyncio, pas au thread rclpy."""
        def _on_feed(msg):
            try:
                value = stringtime.loads(msg.msg)
            except (TypeError, json.JSONDecodeError):
                value = msg.msg
            if topic == "chat_hearing":
                # Témoin « Didier m'entend » de l'onglet Audio : gardé même sans client connecté.
                with self.lock:
                    self.dernier_entendu = (value, time.monotonic())
            sink = self.feed_sink  # une seule lecture : l'attribut peut passer à None en arrêt
            if sink is None:
                return
            sink(build_feed(topic, value))
        return _on_feed

    def publish_cmd(self, topic: str, value, time_ms: int = 0) -> None:
        """Publie une commande web. Sérialisation EXACTEMENT comme la
        télécommande (main_no_gui) : msg.msg = json.dumps(valeur nue) --
        "joie" -> '"joie"', False -> 'false' -- pas de ré-emballage {topic: valeur}
        sur le fil (voir docs/interfaces.md)."""
        ros_msg = StringTime()
        ros_msg.msg = json.dumps(value)
        ros_msg.time = time_ms
        ros_msg.anim = False
        self.publishers_by_topic[topic].publish(ros_msg)

    @staticmethod
    def publier_brut(publisher, brut: str) -> None:
        """Publie une demande déjà sérialisée (data_edit, valider_roues) TELLE QUELLE :
        la chaîne mesurée par le parseur est celle qui part, sans re-sérialisation."""
        publisher.publish(StringTime(msg=brut, time=0, anim=False))

    # --- Pilotage roues (SIM-ONLY) ------------------------------------------

    def publish_twist(self, lin_x: float, ang_z: float) -> None:
        """Publie un Twist sur cmd_vel_web. No-op si le publisher n'existe pas
        (drive_enabled=false) : garantie structurelle qu'aucun mouvement ne
        peut partir tant que le pilotage n'est pas explicitement activé."""
        if self.twist_pub is None:
            return
        msg = Twist()
        msg.linear.x = float(lin_x)
        msg.angular.z = float(ang_z)
        self.twist_pub.publish(msg)

    def on_drive_received(self, x: float, z: float, now_s: float) -> None:
        """Applique une consigne de drive : plafonne (drive_to_twist), publie,
        et arme le zéro. Log INFO SEULEMENT au premier drive d'une salve (15 Hz
        de messages -> pas de log par message, motif anti-spam wheels_node)."""
        lin, ang = drive_to_twist(x, z, self.max_linear, self.max_angular)
        self.publish_twist(lin, ang)
        if not self._drive_active:
            self._drive_active = True
            self.get_logger().info("pilotage web : début de mouvement")
        self.drive_flow.on_drive(now_s)

    def publish_drive_zero(self) -> None:
        """Publie UN Twist nul (arrêt franc) et clôt la salve. Idempotent :
        appelé par la boucle 20 Hz (fin de salve) ET par les chemins d'arrêt
        immédiat (déconnexion/perte d'écriture/take_control/STOP). Le log de fin
        et le reset ne se produisent qu'une fois par salve."""
        self.publish_twist(0.0, 0.0)
        self.drive_flow.reset()
        if self._drive_active:
            self._drive_active = False
            self.get_logger().info("pilotage web : fin de mouvement")

    # --- Retour vidéo (caméra embarquée) ------------------------------------

    def _on_camera(self, msg: Image) -> None:
        """Callback abonnement caméra (thread spin). Throttle AVANT encodage :
        le Pi ne doit pas encoder de JPEG pour des frames qui seront jetées
        (au plus video_fps encodages/s). Garde la dernière frame JPEG sous lock."""
        self._encoder_et_garder(self.flux_camera, msg)

    def _on_exterior(self, msg: Image) -> None:
        """Callback du flux « vu de l'extérieur » (thread spin) : même chemin
        que la caméra embarquée (throttle puis encodage), lecture seule."""
        self._encoder_et_garder(self.flux_exterieur, msg)

    @staticmethod
    def _encoder_et_garder(flux: "DerniereFrameJpeg", msg: Image) -> None:
        now = time.monotonic()
        if not flux.admettre(now):
            return  # frame excédentaire : jetée AVANT tout encodage
        jpeg = _encode_jpeg(msg)
        if jpeg is None:
            return
        flux.poser(jpeg, now)

    def _on_camera_compressed(self, msg: CompressedImage) -> None:
        """Callback abonnement caméra en mode camera_compressed (thread spin) :
        le payload est DÉJÀ du JPEG (person_tracker du Pi vision, format
        "jpeg") — on le stocke tel quel, aucun décodage/ré-encodage."""
        self._garder_jpeg(self.flux_camera, msg)

    def _on_perception(self, msg: CompressedImage) -> None:
        """Callback du flux perception (thread spin) : même traitement que la
        caméra compressée -- JPEG servi tel quel, lecture seule."""
        self._garder_jpeg(self.flux_perception, msg)

    @staticmethod
    def _garder_jpeg(flux: "DerniereFrameJpeg", msg: CompressedImage) -> None:
        if "jpeg" not in (msg.format or "").lower():
            return  # format inattendu : on ignore (l'UI affichera "pas de vidéo")
        now = time.monotonic()
        if flux.admettre(now):
            flux.poser(bytes(msg.data), now)

    def snapshot_jpeg(self) -> tuple:
        """(bytes JPEG | None, horodatage monotone) de la dernière frame caméra."""
        return self.flux_camera.snapshot()

    def snapshot_topics(self) -> dict:
        """Copie protégée de last_topics, âge recalculé à l'instant présent."""
        now = time.monotonic()
        with self.lock:
            items = dict(self.last_topics)
        # Topics masqués (lubies, vitesse) retirés AVANT diffusion : cf.
        # web_protocol.TOPICS_MASQUES -- David ne doit pas voir le tirage.
        return {
            topic: {"msg": info["msg"], "age_s": round(now - info["at_s"], 1)}
            for topic, info in snapshot_visible(items).items()
        }

    def ecrire_ticket(self, texte: str) -> pathlib.Path:
        """Écrit le ticket et rend son chemin. Écriture atomique (fichier .tmp puis
        rename) : le ramasseur, qui passe toutes les 15 min, ne lit jamais un ticket
        à moitié écrit."""
        t_wall = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        ticket = construire_ticket(texte, t_wall, self.domain_id,
                                   mode_from_domain_id(self.domain_id), self.snapshot_topics())
        self.tickets_dir.mkdir(parents=True, exist_ok=True)
        chemin = self.tickets_dir / nom_fichier(t_wall, self.pare_rafale_tickets.compteur)
        provisoire = chemin.with_suffix(".tmp")
        provisoire.write_text(json.dumps(ticket, ensure_ascii=False, indent=2), encoding="utf-8")
        provisoire.replace(chemin)
        return chemin

    def tete_audio(self) -> tuple:
        """(chat_state, dernier tour entendu, il y a combien de s) pour l'onglet « Audio »."""
        now = time.monotonic()
        with self.lock:
            etat = self.last_topics.get("chat_state")
            entendu = self.dernier_entendu
        chat_state = etat["msg"] if etat is not None and isinstance(etat["msg"], str) else None
        if entendu is None:
            return chat_state, None, None
        return chat_state, entendu[0], now - entendu[1]

    def refresh_node_names(self) -> None:
        self.node_names_cache = sorted(
            name for name, _namespace in self.get_node_names_and_namespaces())

    def hello_message(self, client_id: str) -> dict:
        return self._hello(writer=self.sessions.is_writer(client_id))

    def hello_readonly(self) -> dict:
        """hello forcé en lecture seule -- pour notifier un client qui vient de
        PERDRE l'écriture (ancien writer supplanté, ou libéré par timeout)."""
        return self._hello(writer=False)

    def _hello(self, writer: bool) -> dict:
        return build_hello(self.domain_id, writer=writer,
                           token_required=self.sessions.token_required,
                           drive_enabled=self.drive_enabled,
                           max_linear=self.max_linear, max_angular=self.max_angular,
                           rehearsal=self.rehearsal_enabled,
                           perception=bool(self.perception_topic),
                           exterior=bool(self.exterior_topic),
                           data_edit=self.data_edit_enabled,
                           validation_sim=self.validation_sim,
                           audio_banc=self.audio_banc)


# --- Encodage vidéo (JPEG) : fonction pure, hors du node -------------------

class DerniereFrameJpeg:
    """Dernière frame JPEG d'un flux + horodatage monotone, sous lock (écrite
    par le callback ROS, lue par l'endpoint MJPEG). `admettre` est le throttle :
    à appeler AVANT tout encodage, pour ne rien encoder qui serait jeté."""

    def __init__(self, fps: int):
        self._intervalle_s = 1.0 / fps
        self._lock = threading.Lock()
        self._jpeg = None
        self._at_s = 0.0
        self._dernier_admis_s = 0.0

    def admettre(self, now_s: float) -> bool:
        if now_s - self._dernier_admis_s < self._intervalle_s:
            return False
        self._dernier_admis_s = now_s
        return True

    def poser(self, jpeg: bytes, now_s: float) -> None:
        with self._lock:
            self._jpeg = jpeg
            self._at_s = now_s

    def snapshot(self) -> tuple:
        with self._lock:
            return self._jpeg, self._at_s


def _encode_jpeg(msg: Image) -> bytes | None:
    """sensor_msgs/Image (rgb8 ou bgr8) -> bytes JPEG qualité 70, ou None si
    l'encodage échoue (encodage non géré, taille incohérente...) -- l'endpoint
    /video répond alors 503, l'UI affiche "pas de vidéo", rien ne plante.

    bgr8 : on s'appuie sur le décodeur brut de PIL avec le rawmode "BGR"
    (frombytes(..., "raw", "BGR")) -- il lit des octets ordonnés B,G,R dans une
    image RGB, c'est la voie la plus simple ET correcte (pas de recopie octet à
    octet). On suppose des lignes JOINTIVES (step == width*3), ce que fournit la
    caméra gz ; sinon la taille ne correspondrait pas et on renvoie None."""
    if msg.encoding == "rgb8":
        rawmode = "RGB"
    elif msg.encoding == "bgr8":
        rawmode = "BGR"
    else:
        return None
    if len(msg.data) < msg.width * msg.height * 3:
        return None
    try:
        img = PILImage.frombytes("RGB", (msg.width, msg.height),
                                 bytes(msg.data), "raw", rawmode)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=70)
        return buf.getvalue()
    except (ValueError, OSError):
        return None


# --- Serveur HTTP / WebSocket (thread asyncio) ------------------------------

async def _send_json_safe(ws: web.WebSocketResponse, payload: dict) -> None:
    """Best-effort : un client qui a fermé sa socket entre-temps ne doit pas
    faire planter le diffuseur d'état ni un handler de commande."""
    if ws.closed:
        return
    try:
        await ws.send_json(payload)
    except ConnectionResetError:
        pass


async def catalog_handler(request: web.Request) -> web.Response:
    node = request.app["node"]
    # CORS ouvert : la console est UNE page (souvent servie par le pont de la
    # sim sur le PC) qui peut viser un AUTRE pont via son sélecteur de cible --
    # le fetch du catalogue est alors cross-origin. Les WebSocket et <img>
    # n'y sont pas soumis ; seul ce fetch l'exige. Pas de donnée sensible ici
    # (liste de noms), l'écriture reste protégée par la session WS.
    return web.json_response(build_catalog(node.json_dir),
                             headers={"Access-Control-Allow-Origin": "*"})


async def data_handler(request: web.Request) -> web.Response:
    """GET /api/data?kind=<kind>[&name=<nom>] (L1d-3) : LECTURE SEULE des données
    éditables, pour l'éditeur de la page scène. Sans name : liste triée des noms avec
    leurs états de porte sim ; avec name : {name, content, sha256}. Kind hors liste ou
    nom hors forme/absent = 404. Pas de CORS : la page scène reste sur son origine."""
    node = request.app["node"]
    kind = request.query.get("kind", "")
    if kind not in donnees.KINDS:
        return web.Response(status=404, text="kind inconnu")
    try:
        if "name" not in request.query:
            return web.json_response(lecture_donnees.lister(node.data_dir, kind))
        element = lecture_donnees.lire(node.data_dir, kind, request.query["name"])
    except (OSError, ValueError) as e:
        node.get_logger().warning("lecture /api/data {} : {}".format(kind, e))
        return web.Response(status=500, text="lecture impossible : {}".format(e))
    if element is None:
        return web.Response(status=404, text="absent ou nom hors forme")
    return web.json_response(element)


async def bugs_joues_handler(request: web.Request) -> web.Response:
    """GET /api/bugs-joues (lot I0) : la liste des bugs joués pour les boutons de la page scène.
    Relue à chaque appel (une retouche se voit au rechargement de la page)."""
    node = request.app["node"]
    try:
        return web.json_response(lecture_donnees.bugs_joues(node.data_dir))
    except (OSError, ValueError) as e:
        node.get_logger().warning("lecture /api/bugs-joues : {}".format(e))
        return web.Response(status=500, text="lecture impossible : {}".format(e))


async def _handle_auth(node, app, client_id, ws, msg):
    if not node.sessions.authenticate(client_id, msg["token"], time.monotonic()):
        node.get_logger().warning("auth web refusée id={} (mauvais token)".format(client_id))
        await _send_json_safe(ws, build_err("token invalide"))
        return
    node.get_logger().info("auth web acceptée id={} writer={}".format(
        client_id, node.sessions.is_writer(client_id)))
    await _send_json_safe(ws, node.hello_message(client_id))


async def _handle_hb(node, app, client_id, ws, msg):
    node.sessions.heartbeat(client_id, time.monotonic())
    await _send_json_safe(ws, build_hb_ack(msg["t"]))


async def _handle_take_control(node, app, client_id, ws, msg):
    previous_writer = node.sessions.writer_id
    if not node.sessions.take_control(client_id, time.monotonic()):
        await _send_json_safe(ws, build_err("non authentifié"))
        return
    node.get_logger().info("prise de main écriture id={}".format(client_id))
    # Passation d'écriture = perte d'écriture pour l'ancien writer : on coupe
    # tout mouvement web en cours par prudence (cf. spec §3, "zéro immédiat").
    node.publish_drive_zero()
    await _send_json_safe(ws, node.hello_message(client_id))
    # L'ancien writer (autre onglet/opérateur) doit voir son bandeau repasser
    # en lecture seule sans attendre le prochain "state".
    if previous_writer and previous_writer != client_id and previous_writer in app["clients"]:
        await _send_json_safe(app["clients"][previous_writer], node.hello_readonly())


def _envoyer_stop(node, commands) -> list:
    """Roues d'abord (décision de David du 28/11) : le Twist nul en tout premier, puis
    `commands` dans leur ordre. Chaque envoi isolé : un envoi qui lève est journalisé et
    n'empêche pas les suivants. Rend les topics ratés (le Twist nul : `cmd_vel_web`), que l'ack
    porte à la page."""
    rates = []
    try:
        node.publish_drive_zero()
    except Exception as erreur:  # noqa: BLE001 — le STOP doit aller au bout
        node.get_logger().error("STOP : Twist nul impossible : {!r}".format(erreur))
        rates.append("cmd_vel_web")
    for topic, value in commands:
        try:
            node.publish_cmd(topic, value)
        except Exception as erreur:  # noqa: BLE001 — le STOP doit aller au bout
            node.get_logger().error("STOP : arrêt de {} impossible : {!r}".format(topic, erreur))
            rates.append(topic)
    return rates


async def _handle_stop_all(node, app, client_id, ws, msg):
    """STOP général de la régie (page `/`) : stop_all_commands, cf. sa docstring."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("stop_all refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    rates = _envoyer_stop(node, stop_all_commands(node.rehearsal_enabled, node.whitelist))
    node.get_logger().info("STOP déclenché id={} ratés={}".format(client_id, rates))
    await _send_json_safe(ws, build_ack("stop_all", rates))


async def _handle_scene_stop(node, app, client_id, ws, msg):
    """Gros STOP du panneau « Jeu » de la page scène : scene_stop_commands, cf. sa docstring
    (pas un arrêt général : un GO console fait repartir Didier, règle S1)."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("scene_stop refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    rates = _envoyer_stop(node, scene_stop_commands(node.rehearsal_enabled))
    node.get_logger().info("STOP de la scène déclenché id={} ratés={}".format(client_id, rates))
    await _send_json_safe(ws, build_ack("scene_stop", rates))


async def _handle_cmd(node, app, client_id, ws, msg):
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("cmd web refusée (lecture seule) id={} topic={}".format(
            client_id, msg["topic"]))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    node.publish_cmd(msg["topic"], msg["value"], msg["time"])
    node.get_logger().info("cmd web id={} topic={} payload={!r}".format(
        client_id, msg["topic"], msg["value"]))
    await _send_json_safe(ws, build_ack(msg["topic"]))


async def _handle_drive(node, app, client_id, ws, msg):
    """Consigne de pilotage roues (SIM-ONLY). Refusée si non-writer (WARNING) ou
    si le pilotage est désactivé (err "pilotage désactivé"). PAS d'ack ni de log
    par message : 15 Hz de drive spammeraient le journal ET la WebSocket -- le
    node log seulement début/fin de salve (on_drive_received/publish_drive_zero),
    et l'UI affiche localement la consigne qu'elle envoie."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("drive web refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if not node.drive_enabled:
        await _send_json_safe(ws, build_err("pilotage désactivé"))
        return
    node.on_drive_received(msg["x"], msg["z"], time.monotonic())


async def _handle_ticket(node, app, client_id, ws, msg):
    """Ticket de la page scène. Accepté SANS la main (lecture seule comprise) : il
    n'actionne rien. Refus d'une rafale et échec d'écriture répondent un err (le
    bouton flashe rouge) : un ticket perdu en silence serait pire que pas de bouton."""
    if not node.pare_rafale_tickets.admettre(time.monotonic()):
        await _send_json_safe(ws, build_err("ticket refusé : un autre vient d'être noté"))
        return
    try:
        chemin = node.ecrire_ticket(msg["texte"])
    except OSError as e:
        node.get_logger().error("ticket NON écrit id={} : {}".format(client_id, e))
        await _send_json_safe(ws, build_err("ticket non écrit : {}".format(e)))
        return
    node.get_logger().info("ticket noté id={} : {}".format(client_id, chemin))
    await _send_json_safe(ws, build_ack("ticket"))


async def _handle_data_edit(node, app, client_id, ws, msg):
    """Retouche de données (L1d-3) : writer seul, publisher présent seulement si
    data_edit_enabled. L'ack dit « demande publiée », PAS « acceptée » : le verdict
    du robot arrive par le flux data_edit_result, corrélé par l'id. Journal : id,
    kind, nom -- jamais le contenu (même règle que data_edit_node)."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("data_edit refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if node.data_edit_pub is None:
        await _send_json_safe(ws, build_err("édition des données désactivée (DATA_EDIT)"))
        return
    node.publier_brut(node.data_edit_pub, msg["brut"])
    node.get_logger().info("data_edit relayé client={} demande={} {} {}".format(
        client_id, msg["id"], msg["kind"], msg["name"]))
    await _send_json_safe(ws, build_ack("data_edit"))


async def _handle_valider_roues(node, app, client_id, ws, msg):
    """« Valider les roues pour le robot » (L1d-3) : writer seul, domaine 43 seul
    (publisher absent ailleurs). Verdict par le flux validation_sim, même id."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("valider_roues refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if node.validation_demande_pub is None:
        await _send_json_safe(ws, build_err("validation des roues : simulation seulement (domaine 43)"))
        return
    node.publier_brut(node.validation_demande_pub, msg["brut"])
    node.get_logger().info("valider_roues relayé client={} demande={} {}".format(
        client_id, msg["id"], msg["name"]))
    await _send_json_safe(ws, build_ack("valider_roues"))


async def _handle_corps_sur_rearmer(node, app, client_id, ws, msg):
    """« Réarmer » le corps sûr (lot A0-5) : writer seul (il rend le mouvement autonome
    possible), robot ET sim. L'ack dit « demande publiée » ; le verdict se lit dans
    corps_sur/etat (ARME, ou toujours VERROU avec sa cause : refus du nœud, journalisé)."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("corps_sur_rearmer refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    node.rearmer_pub.publish(Empty())
    node.get_logger().info("corps_sur_rearmer relayé client={}".format(client_id))
    await _send_json_safe(ws, build_ack("corps_sur_rearmer"))


# --- Onglet « Audio » (22/11, SIM-ONLY) : relais de la veille audio du banc PC ---------

async def _veille_audio(app: web.Application, methode: str, chemin: str,
                        delai_s: float = AUDIO_BANC_TIMEOUT_S) -> dict | None:
    """Appel à la veille audio de l'hôte ; None si elle est injoignable ou répond mal."""
    node = app["node"]
    try:
        async with app["audio_http"].request(methode, node.audio_banc_url + chemin,
                                             timeout=aiohttp.ClientTimeout(total=delai_s)) as rep:
            corps = await rep.json(content_type=None)
            return corps if isinstance(corps, dict) else None
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
        return None


async def audio_handler(request: web.Request) -> web.Response:
    """GET /api/audio : le verdict de l'onglet « Audio » (panneau_audio.synthese). 404 hors
    simulation. Lecture seule : la page l'interroge ~4 fois/s, onglet ouvert."""
    node = request.app["node"]
    if not node.audio_banc:
        return web.Response(status=404, text="onglet audio : banc PC en simulation seulement")
    hote = await _veille_audio(request.app, "GET", "/etat")
    chat_state, entendu, age = node.tete_audio()
    return web.json_response(panneau_audio.synthese(hote, chat_state, entendu, age))


async def _rouvrir_micro_apres_redetection(node: WebBridgeNode, app: web.Application) -> None:
    """Attend la fin de `choisir auto`, puis coupe et rouvre le micro de la tête (Parole OFF ->
    ON) : son arecord suivant relit asound.conf, sans redémarrer la tête (personnalité,
    conversation et vision gardées). Rien si la parole était coupée. Le drapeau
    redetection_en_cours est levé par le handler, baissé ici."""
    try:
        debut = time.monotonic()
        while time.monotonic() - debut < AUDIO_BANC_REDETECTION_MAX_S:
            await asyncio.sleep(AUDIO_BANC_SONDE_S)
            etat = await _veille_audio(app, "GET", "/etat")
            if etat is not None and not (etat.get("redetection") or {}).get("en_cours"):
                break
        else:
            node.get_logger().warning("re-détection audio : pas finie après {:.0f} s".format(
                AUDIO_BANC_REDETECTION_MAX_S))
            return
        chat_state, _entendu, _age = node.tete_audio()
        if not panneau_audio.faut_rouvrir_micro(chat_state):
            node.get_logger().info("re-détection audio finie ; micro non rouvert (parole {})".format(chat_state))
            return
        node.publish_cmd("chat", "off")
        await asyncio.sleep(AUDIO_BANC_PAUSE_MICRO_S)
        node.publish_cmd("chat", "on")
        node.get_logger().info("re-détection audio finie : micro de la tête rouvert (Parole OFF -> ON)")
    finally:
        node.redetection_en_cours = False


async def _handle_audio_banc(node, app, client_id, ws, msg):
    """« Tester le son » / « Re-détecter » : writer seul, simulation seule. Relayé dans une
    TÂCHE à part : la boucle de réception du writer ne doit jamais attendre la veille (le bip
    passe par `docker exec`, jusqu'à 10 s), sinon ses battements de cœur prendraient du retard
    et l'écriture serait libérée (WRITE_TIMEOUT_S = 3 s)."""
    if not node.sessions.is_writer(client_id):
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if not node.audio_banc:
        await _send_json_safe(ws, build_err("onglet audio : simulation seulement (domaine 43)"))
        return
    if msg["action"] == "redetecter":
        if node.redetection_en_cours:
            await _send_json_safe(ws, build_err("re-détection déjà en cours"))
            return
        node.redetection_en_cours = True   # levé ICI (synchrone) : un double clic est refusé
    tache = asyncio.ensure_future(_relayer_audio_banc(node, app, ws, msg["action"]))
    app["audio_taches"].add(tache)
    tache.add_done_callback(app["audio_taches"].discard)


async def _relayer_audio_banc(node, app, ws, action: str) -> None:
    """Relaie l'action à la veille ; ack = bip joué / re-détection lancée, err sinon. Le
    résultat détaillé arrive par /api/audio. Re-détection lancée : attend sa fin et rouvre
    le micro de la tête (_rouvrir_micro_apres_redetection baisse le drapeau)."""
    rep = await _veille_audio(app, "POST", "/" + action, delai_s=AUDIO_BANC_ACTION_TIMEOUT_S)
    if rep is None or not rep.get("ok"):
        if action == "redetecter":
            node.redetection_en_cours = False
        raison = (rep or {}).get("message") or "veille audio du banc injoignable"
        node.get_logger().warning("audio_banc {} refusé : {}".format(action, raison))
        await _send_json_safe(ws, build_err("audio : {}".format(raison)))
        return
    node.get_logger().info("audio_banc {} : {}".format(action, rep.get("message")))
    await _send_json_safe(ws, build_ack("audio_banc"))
    if action == "redetecter":
        await _rouvrir_micro_apres_redetection(node, app)


# Dispatch par type : chaque handler applique et répond son propre message.
# Table plutôt qu'une cascade if/elif -- garde handle_client_message sous le
# seuil de complexité et isole chaque règle (motif de web_protocol._PARSERS).
_HANDLERS = {
    "auth": _handle_auth,
    "hb": _handle_hb,
    "take_control": _handle_take_control,
    "stop_all": _handle_stop_all,
    "scene_stop": _handle_scene_stop,
    "cmd": _handle_cmd,
    "drive": _handle_drive,
    "ticket": _handle_ticket,
    "data_edit": _handle_data_edit,
    "valider_roues": _handle_valider_roues,
    "audio_banc": _handle_audio_banc,
    "corps_sur_rearmer": _handle_corps_sur_rearmer,
}


async def handle_client_message(node: WebBridgeNode, app: web.Application,
                                 client_id: str, ws: web.WebSocketResponse, raw: str) -> None:
    """Décode puis applique un message client. Refus de parsing loggué en
    WARNING + err renvoyé (connexion JAMAIS fermée -- motif du décodage
    StringTime commun) ; l'application est déléguée au handler du type."""
    try:
        msg = parse_client_message(raw, node.whitelist)
    except ProtocolError as e:
        node.get_logger().warning("message web rejeté id={} : {}".format(client_id, e.raison))
        await _send_json_safe(ws, build_err(e.raison))
        return
    await _HANDLERS[msg["type"]](node, app, client_id, ws, msg)


async def websocket_handler(request: web.Request) -> web.WebSocketResponse:
    node = request.app["node"]
    ws = web.WebSocketResponse()
    await ws.prepare(request)

    client_id = str(uuid.uuid4())
    request.app["clients"][client_id] = ws
    node.get_logger().info("client web connecté id={}".format(client_id))

    # hello immédiat, AVANT toute auth : le bandeau (mode SIMULATION/ROBOT RÉEL/
    # INCONNU) doit s'afficher même pendant que l'opérateur choisit son token.
    await _send_json_safe(ws, node.hello_message(client_id))

    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                await handle_client_message(node, request.app, client_id, ws, msg.data)
            elif msg.type == WSMsgType.ERROR:
                node.get_logger().warning("erreur WebSocket id={} : {}".format(
                    client_id, ws.exception()))
    finally:
        released = node.sessions.remove_client(client_id)
        request.app["clients"].pop(client_id, None)
        # Déconnexion du writer -> arrêt franc immédiat du mouvement web (ne pas
        # attendre le zéro par timeout DriveFlow : le lien est déjà rompu).
        if released:
            node.publish_drive_zero()
        node.get_logger().info("client web déconnecté id={} (écriture libérée: {})".format(
            client_id, released))

    return ws


async def _broadcast(app: web.Application, payload: dict) -> None:
    # list() volontaire (pas une scorie) : chaque send est un point d'await où
    # un client peut se (dé)connecter et muter app["clients"] -- itérer le
    # dict vivant lèverait RuntimeError, on fige donc un instantané.
    for ws in list(app["clients"].values()):
        await _send_json_safe(ws, payload)


async def _state_loop(app: web.Application) -> None:
    """Boucle de fond (une par process, démarrée par cleanup_ctx) : toutes les
    STATE_PERIOD_S, vérifie le timeout heartbeat puis diffuse l'état à tous
    les clients connectés."""
    node = app["node"]
    last_nodes_refresh = 0.0
    while True:
        await asyncio.sleep(STATE_PERIOD_S)

        now_s = time.monotonic()
        released_id = node.sessions.check_timeouts(now_s)
        if released_id is not None:
            node.get_logger().warning(
                "écriture libérée par timeout heartbeat (> {:.1f}s) id={}".format(
                    WRITE_TIMEOUT_S, released_id))
            # Perte d'écriture (heartbeat mort) -> arrêt franc du mouvement web.
            node.publish_drive_zero()
            if released_id in app["clients"]:
                await _send_json_safe(app["clients"][released_id], node.hello_readonly())

        if now_s - last_nodes_refresh > NODES_REFRESH_PERIOD_S:
            node.refresh_node_names()
            last_nodes_refresh = now_s

        topics = node.snapshot_topics()
        # Lot L3a : un état d'appareil hostile ne doit jamais tuer cette boucle (elle porte aussi
        # « perte d'écriture -> Twist nul ») : la tuile est vide ce tour-là, c'est journalisé.
        try:
            lignes_appareils = panneau_appareils.lignes(topics)
        except Exception as erreur:  # noqa: BLE001
            node.get_logger().error("tuile Appareils non jugée : {!r}".format(erreur))
            lignes_appareils = []
        await _broadcast(app, build_state(
            topics=topics,
            nodes=node.node_names_cache,
            clients=len(app["clients"]),
            writer_present=node.sessions.writer_present(),
            lumieres=node.instant_lumieres(),
            # Lot L3a : la tuile « Appareils », jugée ici (module pur), affichée par la page.
            appareils_lignes=lignes_appareils,
        ))


async def _lumieres_loop(app: web.Application) -> None:
    """Boucle de fond (lot I0) : toutes les LUMIERES_PERIOD_S, l'aperçu des bandes LED est
    relu ; s'il a CHANGÉ de brique (ou de luminosité, de repos), il part tout de suite à tous
    les clients. Les fins d'entrée (retour au repos) n'ont pas de message : c'est d'ici
    qu'elles se voient, au plus 0,1 s après."""
    node = app["node"]
    dernier = None
    while True:
        await asyncio.sleep(LUMIERES_PERIOD_S)
        instant = node.instant_lumieres()
        cle = (instant["sequence"], instant["brique"], instant["luminosite"], instant["repos"])
        # Une nouvelle activation de la même brique (relance) remet depuis_ms à ~0 : à pousser aussi.
        if cle != dernier or instant["depuis_ms"] < LUMIERES_PERIOD_S * 1000:
            dernier = cle
            await _broadcast(app, build_lumieres(instant))


async def _drive_zero_loop(app: web.Application) -> None:
    """Boucle 20 Hz (SIM-ONLY) : publie l'arrêt franc quand une salve de drive
    se tait au-delà de DRIVE_TIMEOUT_S. Distincte de _state_loop (2 Hz, bien
    trop lente pour un arrêt roues) mais même motif cleanup_ctx. No-op tant
    qu'aucun drive n'a été reçu (should_zero renvoie False)."""
    node = app["node"]
    while True:
        await asyncio.sleep(DRIVE_TICK_S)
        if node.drive_flow.should_zero(time.monotonic()):
            node.publish_drive_zero()


def _enqueue_feed(node: WebBridgeNode, queue: asyncio.Queue, payload: dict) -> None:
    """Dépose un message de flux dans la file. Tourne DANS la boucle asyncio
    (appelé via call_soon_threadsafe) : la file n'est donc jamais touchée
    depuis deux threads. File pleine = boucle asyncio bloquée : on jette."""
    try:
        queue.put_nowait(payload)
    except asyncio.QueueFull:
        node.get_logger().warning("flux web saturé : message {} jeté".format(payload["topic"]))


def _make_feed_sink(node: WebBridgeNode, loop: asyncio.AbstractEventLoop, queue: asyncio.Queue):
    """Puits thread-safe appelé par les callbacks d'abonnement (thread SPIN).
    PIÈGE : asyncio.Queue n'est PAS thread-safe -- put_nowait depuis le thread
    rclpy ne réveillerait pas la boucle (et corromprait la file). Seul
    loop.call_soon_threadsafe passe d'un thread à l'autre : il planifie
    _enqueue_feed dans la boucle ET la réveille, d'où une diffusion immédiate."""
    def _sink(payload: dict) -> None:
        try:
            loop.call_soon_threadsafe(_enqueue_feed, node, queue, payload)
        except RuntimeError:
            pass  # boucle déjà fermée (arrêt du process) : plus personne à servir
    return _sink


async def _feed_loop(app: web.Application, queue: asyncio.Queue) -> None:
    """Consommateur UNIQUE de la file de flux : diffuse chaque message à tous
    les clients, dans l'ordre d'arrivée. Une erreur d'envoi ne doit pas tuer la
    boucle (les répliques suivantes seraient perdues en silence) : loggée, puis
    on continue."""
    node = app["node"]
    while True:
        payload = await queue.get()
        try:
            await _broadcast(app, payload)
        except Exception as e:  # noqa: BLE001 -- la boucle de flux doit survivre
            node.get_logger().warning("diffusion du flux {} échouée : {}".format(
                payload["topic"], e))


async def _background_loops_ctx(app: web.Application):
    """cleanup_ctx aiohttp : démarre les boucles de fond au premier `up`, les
    coupe proprement au `cleanup` (sinon les tasks fuient au redémarrage)."""
    node = app["node"]
    feed_queue = asyncio.Queue(maxsize=FEED_QUEUE_MAX)
    tasks = [asyncio.ensure_future(_state_loop(app)),
             asyncio.ensure_future(_drive_zero_loop(app)),
             asyncio.ensure_future(_lumieres_loop(app)),
             asyncio.ensure_future(_feed_loop(app, feed_queue))]
    # Branché APRÈS la création de la file et de son consommateur : le thread
    # spin ne peut pas déposer dans une file sans lecteur.
    node.feed_sink = _make_feed_sink(node, asyncio.get_running_loop(), feed_queue)
    yield
    node.feed_sink = None  # d'abord couper l'alimentation, puis les consommateurs
    for task in tasks:
        task.cancel()


async def _audio_http_ctx(app: web.Application):
    """Client HTTP de la veille audio (une session pour toutes les requêtes, délai court)."""
    app["audio_http"] = aiohttp.ClientSession()
    app["audio_taches"] = set()
    yield
    for task in list(app["audio_taches"]):
        task.cancel()
    await app["audio_http"].close()


async def _servir_mjpeg(request: web.Request, flux: DerniereFrameJpeg) -> web.StreamResponse:
    """Flux MJPEG (multipart/x-mixed-replace) de la dernière frame
    du flux donné, servi à video_fps. Aucune frame fraîche (ou flux tari > VIDEO_STALE_S)
    -> 503, l'UI affiche "pas de vidéo". Chaque client a son propre rythme
    d'envoi ; l'encodage, lui, est mutualisé (fait une seule fois par frame dans
    le callback ROS, cf. _on_camera). Partagé par /video, /perception et /exterior."""
    node = request.app["node"]
    interval = 1.0 / node.video_fps

    jpeg, at_s = flux.snapshot()
    if jpeg is None or (time.monotonic() - at_s) > VIDEO_STALE_S:
        return web.Response(status=503, text="pas de vidéo")

    resp = web.StreamResponse(status=200, headers={
        "Content-Type": "multipart/x-mixed-replace; boundary=frame",
        "Cache-Control": "no-cache",
    })
    await resp.prepare(request)
    try:
        while True:
            jpeg, at_s = flux.snapshot()
            if jpeg is None or (time.monotonic() - at_s) > VIDEO_STALE_S:
                break  # flux tari : on ferme, le client réessaiera (bouton ⟳)
            await resp.write(
                b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
            await asyncio.sleep(interval)
    except (ConnectionResetError, asyncio.CancelledError):
        pass  # client parti en cours de flux : normal, rien à logger
    return resp


async def video_handler(request: web.Request) -> web.StreamResponse:
    """GET /video : caméra embarquée (Gazebo en sim, Pi vision sur le robot)."""
    return await _servir_mjpeg(request, request.app["node"].flux_camera)


async def perception_handler(request: web.Request) -> web.StreamResponse:
    """GET /perception : ce que voit la perception, LECTURE SEULE. 404 si le
    paramètre perception_topic est vide (flux désactivé)."""
    node = request.app["node"]
    if not node.perception_topic:
        return web.Response(status=404, text="flux perception désactivé")
    return await _servir_mjpeg(request, node.flux_perception)


async def exterior_handler(request: web.Request) -> web.StreamResponse:
    """GET /exterior : Didier vu de l'extérieur (caméra de poursuite, SIM-ONLY),
    LECTURE SEULE. 404 si exterior_topic est vide (flux désactivé)."""
    node = request.app["node"]
    if not node.exterior_topic:
        return web.Response(status=404, text="flux extérieur désactivé")
    return await _servir_mjpeg(request, node.flux_exterieur)


def build_app(node: WebBridgeNode) -> web.Application:
    app = web.Application()
    app["node"] = node
    app["clients"] = {}  # client_id -> WebSocketResponse, pour le broadcast d'état

    static_dir = pathlib.Path(get_package_share_directory("didier_web")) / "static"

    async def index_handler(_request):
        return web.FileResponse(static_dir / "index.html")

    async def scene_handler(_request):
        # Page « scène » : servie à TOUT instant, même sans répétition -- ses
        # boutons de route/séance sont masqués par hello.rehearsal côté page, et
        # refusés côté serveur par la whitelist effective. Parole/persona/texte
        # marchent aussi sur le vrai robot.
        return web.FileResponse(static_dir / "scene.html")

    app.router.add_get("/", index_handler)
    app.router.add_get("/scene", scene_handler)
    app.router.add_get("/api/catalog", catalog_handler)
    app.router.add_get("/api/data", data_handler)
    app.router.add_get("/api/bugs-joues", bugs_joues_handler)
    app.router.add_get("/api/audio", audio_handler)
    app.router.add_get("/ws", websocket_handler)
    app.router.add_get("/video", video_handler)
    app.router.add_get("/perception", perception_handler)
    app.router.add_get("/exterior", exterior_handler)
    app.router.add_static("/static/", static_dir)

    app.cleanup_ctx.append(_background_loops_ctx)
    app.cleanup_ctx.append(_audio_http_ctx)
    return app


def main(args=None):
    rclpy.init(args=args)
    node = WebBridgeNode()
    try:
        # rclpy.spin dans un thread daemon : voir le pourquoi en tête de fichier.
        # daemon=True -> pas besoin de join() explicite, le thread meurt avec
        # le process (web.run_app est la boucle principale, bloquante).
        spin_thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
        spin_thread.start()
        web.run_app(build_app(node), host="0.0.0.0", port=node.web_port)
    except Exception as e:
        logging.error(e, exc_info=True)
    finally:
        rclpy.shutdown()


if __name__ == '__main__':
    main()
