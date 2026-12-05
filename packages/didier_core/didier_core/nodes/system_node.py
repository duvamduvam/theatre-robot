#!/usr/bin/env python3
"""system_node : nœud mince autour de Status (lot L5-5a, D13/D15).

Status (dadou_utils_ros) porte TOUT l'effet matériel : boutons d'extinction et de redémarrage
(SHUTDOWN_PIN, RESTART_PIN), LED de statut, mesures CPU/mémoire/disque/température. Ce nœud ne
fait que l'abonner au StringTime `system` (relatif : /<robot>/system, `Status.update` rend le
message tel quel) et appeler `Status.process` à TICK_PERIOD_S. La forme du message est dans
`message_action` (pur). Avant L5-5a il héritait de SubscriberNode (génération 1) ; topic, QoS (10),
nom de nœud, cadence et effets sont inchangés, et la logique des broches n'a pas été touchée.
"""
import logging
import logging.config

import rclpy
from rclpy.node import Node

from dadou_utils_ros.logging_conf import LoggingConf
from dadou_utils_ros.utils.status import Status
from theatre_contrats.topics import SYSTEM
from dadou_utils_ros.utils_static import LOGGING_FILE_NAME
from didier_core.nodes.message_action import construire_message_action
from didier_core.nodes.payload import decode
from didier_core.robot_config import config
from didier_core.robot_static import TICK_PERIOD_S
from theatre_interfaces.msg import StringTime


class SystemNode(Node):
    def __init__(self):
        self.system = Status(config)

        self.action_type = SYSTEM
        node_name = SYSTEM + "_node"
        logging.config.dictConfig(LoggingConf.get(config[LOGGING_FILE_NAME], node_name))

        super().__init__(node_name)

        logging.info("Starting {} with topic {}".format(node_name, SYSTEM))

        self.subscription = self.create_subscription(StringTime, SYSTEM, self.listener_callback, 10)

        self.timer = self.create_timer(TICK_PERIOD_S, self.timer_callback)

    def listener_callback(self, ros_msg):
        msg = decode(ros_msg, self.action_type)
        if msg is None:
            return
        logging.info("input {} : ".format(ros_msg))
        self.system.update(construire_message_action(self.action_type, msg, ros_msg.anim, ros_msg.time))

    def timer_callback(self):
        try:
            self.system.process()
        except Exception as e:
            logging.error(e, exc_info=True)


def main(args=None):
    rclpy.init(args=args)
    node = SystemNode()
    try:
        while rclpy.ok():
            try:
                rclpy.spin_once(node)
            except Exception as e:
                logging.error(e, exc_info=True)
    except Exception as e:
        logging.error(e, exc_info=True)
    finally:
        rclpy.shutdown()


if __name__ == '__main__':
    main()
