#!/usr/bin/env python3
"""Node `person_follower` : le robot suit une personne AUX ROUES.

SÉCURITÉ (cf. CLAUDE.md — ce node commande les 50 kg du robot) :
 - Sortie UNIQUE : Twist sur `cmd_vel_follow`, entrée du twist_mux à
   priorité 20 — STRUCTURELLEMENT sous la télécommande (100) et le web (50) :
   reprendre la main physique écrase toujours le suivi. Il ne touche JAMAIS
   e_stop/wheels/neck — aucun de ces topics n'apparaît ici.
 - Démarre DÉSACTIVÉ (enabled=False) : télécommande > autonome, toujours.
   Activation en direct via le topic `follow` ("on"/"off" — même contrat que
   `gaze` et `chat`) ; état réel publié, latché, sur `follow_state`.
 - JAMAIS DEUX CONDUCTEURS sur `cmd_vel_follow` : route_driver y publie aussi.
   Le suivi n'est permis que si `route_state` dit "off" ou "arrived" ; "on" ou
   "goto" le coupe, et un état jamais reçu le refuse (même règle que la cause
   de la route côté régisseur : inconnu = refus).
 - TOUT STOP le coupe, d'où qu'il vienne, et il ne repart que sur un nouveau
   `follow on` : `follow off` (les deux STOP du pont web), le STOP de la
   console (`jeu/console`, page et télécommande), un « stop » dit ou tapé
   (`rehearsal/chat_move`, quelle qu'en soit l'origine : un arrêt n'est
   jamais refusé).
 - Personne perdue / désactivation -> zéro franc puis silence (le twist_mux
   retombe sur les autres entrées ; le twist_deadman aval reste l'ultime
   rempart). Toute la logique de décision (deadzones, plafonds durs, slew,
   timeout) vit dans didier_core.move.follow_control.FollowControl (pure, testée).

SIMULATION SEULEMENT : lancé, désactivé, par complement_sim.launch.py (garde
domaine 43), jamais par le launch de prod (robot_app.launch.py). Le sens
(direction_sign=+1) est vu en sim le 29/12/2026 ; sur le vrai robot, relecture
adverse et protocole caméra roues hors sol d'abord.

Node volontairement FIN (I/O seulement), même pattern que gaze_follower_node :
pas d'import robot_config ni didier_core.actions.* — il tourne tel quel dans le
conteneur de simulation.
"""

import time

import rclpy
from geometry_msgs.msg import PointStamped, Twist
from rclpy.node import Node
from theatre_interfaces.msg import StringTime
from theatre_contrats import console, qos, stringtime, topics
from theatre_contrats.chat_move import CHAT_MOVE_STOP, lire_chat_move

from didier_core.move.follow_control import FollowConfig, FollowControl

# Contrats de topics (ne pas dévier — interfaces existantes).
# PointStamped : x=azimut, y=HAUTEUR silhouette, z=confiance. Nom RELATIF depuis le
# lot L1a (theatre_contrats.topics) : sans namespace il se résout en /vision/person_box.
VISION_BOX_TOPIC = topics.VISION_PERSON_BOX
FOLLOW_CMD_TOPIC = topics.FOLLOW         # StringTime "on"/"off" : activation en direct
CMD_VEL_TOPIC = "cmd_vel_follow"         # Twist -> twist_mux priorité 20
# Les états de la route où route_driver ne conduit pas (il est muet sur cmd_vel_follow).
ROUTE_LIBRE = ("off", "arrived")


def _now_ms():
    """Horloge MONOTONE en millisecondes (même choix que gaze_follower : les
    timeouts de cible ne dépendent pas du temps ROS/sim, et une horloge
    monotone est insensible aux sauts d'horloge)."""
    return int(time.monotonic() * 1000)


class PersonFollowerNode(Node):
    def __init__(self):
        super().__init__("person_follower")

        # --- Paramètres ROS déclarés (défauts = FollowConfig, jamais dupliqués
        # en dur ici — la dataclass est la source unique de vérité) ---
        defaults = FollowConfig()
        self.declare_parameter("enabled", False)  # DÉSACTIVÉ par défaut
        self.declare_parameter("direction_sign", defaults.direction_sign)
        self.declare_parameter("confidence_min", defaults.confidence_min)
        self.declare_parameter("az_deadzone", defaults.az_deadzone)
        self.declare_parameter("ang_gain", defaults.ang_gain)
        self.declare_parameter("max_ang", defaults.max_ang)
        self.declare_parameter("target_height", defaults.target_height)
        self.declare_parameter("height_deadzone", defaults.height_deadzone)
        self.declare_parameter("lin_gain", defaults.lin_gain)
        self.declare_parameter("max_lin", defaults.max_lin)
        self.declare_parameter("allow_reverse", defaults.allow_reverse)
        self.declare_parameter("timeout_ms", defaults.timeout_ms)
        self.declare_parameter("tick_hz", 10.0)

        config = FollowConfig(
            direction_sign=int(self.get_parameter("direction_sign").value),
            confidence_min=float(self.get_parameter("confidence_min").value),
            az_deadzone=float(self.get_parameter("az_deadzone").value),
            ang_gain=float(self.get_parameter("ang_gain").value),
            max_ang=float(self.get_parameter("max_ang").value),
            target_height=float(self.get_parameter("target_height").value),
            height_deadzone=float(self.get_parameter("height_deadzone").value),
            lin_gain=float(self.get_parameter("lin_gain").value),
            max_lin=float(self.get_parameter("max_lin").value),
            allow_reverse=bool(self.get_parameter("allow_reverse").value),
            timeout_ms=int(self.get_parameter("timeout_ms").value),
        )
        enabled = bool(self.get_parameter("enabled").value)
        tick_hz = float(self.get_parameter("tick_hz").value)

        self.follow = FollowControl(config, enabled=enabled)

        # --- Sortie : Twist vers le mux (sim et réel : même topic, c'est le
        # twist_mux qui arbitre partout) ---
        self.pub = self.create_publisher(Twist, CMD_VEL_TOPIC, 10)
        self.state_pub = self.create_publisher(StringTime, topics.FOLLOW_STATE, qos.latched())
        self.route_state = None   # dernier route_state reçu ; None = jamais reçu

        # --- Entrées ---
        self.create_subscription(PointStamped, VISION_BOX_TOPIC, self._on_person_box, 10)
        self.create_subscription(StringTime, FOLLOW_CMD_TOPIC, self._on_follow_cmd, 10)
        self.create_subscription(StringTime, topics.ROUTE_STATE, self._on_route_state, qos.latched())
        self.create_subscription(StringTime, topics.JEU_CONSOLE, self._on_console, 10)
        self.create_subscription(StringTime, topics.REHEARSAL_CHAT_MOVE, self._on_chat_move, 10)

        self._publish_state()
        self.create_timer(1.0 / tick_hz, self._on_tick)

        self.get_logger().info(
            "person_follower démarré : enabled={} direction_sign={} max_lin={} max_ang={}"
            " -> {} (mux prio 20, télécommande > web > suivi)".format(
                enabled, config.direction_sign, self.follow.max_lin,
                self.follow.max_ang, CMD_VEL_TOPIC))

    def _on_person_box(self, msg):
        # x=azimut [-1..1], y=hauteur de silhouette [0..1], z=confiance [0..1]
        # (contrat /vision/person_box, cf. dadou_vision_ros target_picker.py).
        self.follow.update(msg.point.x, msg.point.y, msg.point.z, _now_ms())

    def _on_follow_cmd(self, ros_msg):
        # Même contrat que gaze/chat : "on"/"off", json ou brut tolérés.
        raw = ros_msg.msg
        value = stringtime.decode_or_raw(raw, FOLLOW_CMD_TOPIC)
        if value in ("on", True, 1, "1"):
            if self.route_state not in ROUTE_LIBRE:
                self.get_logger().warning(f"follow ON refusé : route_state={self.route_state!r}, la route conduit"
                                          " (ou son état est inconnu)")
                return
            self.follow.set_enabled(True)
            self._publish_state()
            self.get_logger().info("follow ON : suivi aux roues activé")
        elif value in ("off", False, 0, "0"):
            self._couper("follow OFF")
        else:
            self.get_logger().warning(f"commande follow inconnue : {raw!r}")

    def _couper(self, cause):
        """Coupe le suivi : zéro franc au prochain tick, puis silence, jusqu'au prochain `follow on`."""
        if not self.follow.enabled:
            return
        self.follow.set_enabled(False)
        self._publish_state()
        self.get_logger().info(f"suivi coupé ({cause}) : zéro publié")

    def _publish_state(self):
        self.state_pub.publish(StringTime(msg="on" if self.follow.enabled else "off", time=0, anim=False))

    def _on_route_state(self, ros_msg):
        self.route_state = ros_msg.msg   # brut, comme le régisseur et la page le lisent
        if self.route_state not in ROUTE_LIBRE:
            self._couper(f"route {self.route_state}")

    def _on_console(self, ros_msg):
        ordre = stringtime.decode_or_raw(ros_msg.msg, topics.JEU_CONSOLE)
        if isinstance(ordre, dict) and ordre.get("cmd") == console.STOP:
            self._couper("STOP de la console")

    def _on_chat_move(self, ros_msg):
        cmd, origine = lire_chat_move(stringtime.decode_or_raw(ros_msg.msg.strip(), topics.REHEARSAL_CHAT_MOVE))
        if cmd == CHAT_MOVE_STOP:
            self._couper(f"« stop », origine {origine}")

    def _on_tick(self):
        command = self.follow.tick(_now_ms())
        if command is None:
            return  # IDLE/désactivé : silence total (le mux retombe ailleurs)
        lin, ang = command
        twist = Twist()
        twist.linear.x = lin
        twist.angular.z = ang
        self.pub.publish(twist)


def main(args=None):
    rclpy.init(args=args)
    node = PersonFollowerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass  # arrêt normal (Ctrl-C / SIGINT), pas une erreur à tracer
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
