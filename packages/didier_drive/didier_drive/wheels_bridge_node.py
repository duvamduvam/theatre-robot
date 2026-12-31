#!/usr/bin/env python3
"""Bridge entre le topic roues legacy (theatre_interfaces/StringTime) et cmd_vel.

S'abonne au topic `wheels` (constante WHEELS) des séquences JSON et publie sur cmd_vel_anim les
messages d'animation (StringTime.anim), arbitrés par twist_mux après le corps sûr. Depuis L5-1
(D13), c'est le SEUL chemin d'une séquence vers les roues : plus aucun nœud ne pose ce StringTime
directement sur le PWM (wheels_node n'écoute que cmd_vel).

Lot L4d-1a (spec L4 décision 29, D24) : un `wheels` dont `anim` est faux est IGNORÉ
et dit au journal (un avertissement par seconde au plus), SAUF `"stop"` : animations_node
l'envoie avec `anim` faux à chaque fin de séquence et à chaque `animation false` ; il donne
un Twist nul immédiat sur cmd_vel_anim, le canal qui faisait bouger les roues (décision de
David du 30/11, relecture adverse B1). Le pont n'a plus
d'éditeur sur cmd_vel_remote : l'entrée 100 du mux, qui contourne le corps sûr, n'a
qu'un écrivain, la télécommande neuve (telecommande_core). L'ancienne télécommande
ne fait donc plus tourner les roues, et son réglage de vitesse ({WHEELS: {SPEED}})
n'a plus d'effet : les animations sortent à pleine échelle.
"""

import json
import logging
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node

from didier_drive.diff_drive import DiffDrive
from didier_drive.wheels_payload import STOP, WHEELS, payload_to_pair
from theatre_interfaces.msg import StringTime

CMD_VEL_ANIM_TOPIC = "cmd_vel_anim"
IGNORE_LOG_PERIOD_S = 1.0  # un avertissement par seconde au plus pour les `wheels` hors animation


class WheelsBridgeNode(Node):

    def __init__(self):
        super().__init__("wheels_bridge_node")

        self.declare_parameter("wheel_separation", 0.58)
        self.declare_parameter("max_wheel_speed", 1.0)  # m/s à consigne 1.0, calibration physique à venir

        self.diff_drive = DiffDrive(
            wheel_separation=self.get_parameter("wheel_separation").value,
            max_wheel_speed=self.get_parameter("max_wheel_speed").value,
        )

        self.ignore_logged_at = None  # time.monotonic() du dernier avertissement « hors animation »

        self.anim_pub = self.create_publisher(Twist, CMD_VEL_ANIM_TOPIC, 10)

        self.subscription = self.create_subscription(StringTime, WHEELS, self.listener_callback, 10)

    def listener_callback(self, ros_msg):
        if not ros_msg.anim and ros_msg.msg != json.dumps(STOP):
            now = time.monotonic()
            if self.ignore_logged_at is None or now - self.ignore_logged_at >= IGNORE_LOG_PERIOD_S:
                self.ignore_logged_at = now
                logging.warning("wheels hors animation ignoré (L4d-1a : seule la télécommande neuve "
                                "conduit, sur cmd_vel_remote) : {}".format(ros_msg.msg))
            return

        try:
            raw = json.loads(ros_msg.msg)
        except (TypeError, ValueError, RecursionError) as e:   # jamais la mort du pont : il n'est pas relancé (T310)
            logging.warning("payload roues illisible ({}) : {}".format(ros_msg.msg, e))
            return

        # Sur le fil, StringTime.msg ne porte que la VALEUR de la clé WHEELS
        # (main_no_gui.publish fait json.dumps(v)). On ré-emballe {WHEELS: valeur}
        # comme les nœuds du cœur (didier_core.nodes.message_action, ex-SubscriberNode
        # supprimé en L5-5b), pour réutiliser payload_to_pair sans divergence.
        pair = payload_to_pair({WHEELS: raw})
        if pair is None:
            return

        twist = Twist()
        if isinstance(pair, tuple):
            twist.linear.x, twist.angular.z = self.diff_drive.wheels_to_twist(pair[0], pair[1])
        # pair == STOP : on publie un Twist nul (déjà la valeur par défaut).

        self.anim_pub.publish(twist)


def main(args=None):
    rclpy.init(args=args)
    node = WheelsBridgeNode()
    try:
        rclpy.spin(node)
    except Exception as e:
        logging.error(e, exc_info=True)
    finally:
        rclpy.shutdown()


if __name__ == '__main__':
    main()
