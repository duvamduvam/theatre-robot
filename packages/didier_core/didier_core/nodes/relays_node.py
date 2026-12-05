#!/usr/bin/env python3
"""relays_node : nœud mince autour de RelaysManager (lot L5-5b, D13/D15).

RelaysManager (actions/relays.py) porte TOUT l'effet matériel : relais de la carte PCF8574 (I2C,
adresse 0x21 : récepteur HF, klaxon, effet de voix, sortie voix), et le repli « relais
désactivés, PCF8574 indisponible » (log ERROR, le nœud continue). Ce nœud ne fait que l'abonner
au StringTime `relay` (relatif : /<robot>/relay) et appeler `RelaysManager.process` à
TICK_PERIOD_S. La forme du message est dans `message_action` (pur). Avant L5-5b il héritait de
SubscriberNode (génération 1), dernier à le faire ; topic, QoS (10), nom de nœud, cadence et
effets sont inchangés, et la logique des relais n'a pas été touchée.
"""
import logging
import logging.config

import rclpy
from rclpy.node import Node

from dadou_utils_ros.logging_conf import LoggingConf
from theatre_contrats.organs import RELAY
from dadou_utils_ros.utils_static import LOGGING_FILE_NAME
from didier_core.actions.relays import RelaysManager
from didier_core.files.robot_json_manager import RobotJsonManager
from didier_core.nodes.message_action import construire_message_action
from didier_core.nodes.payload import decode
from didier_core.robot_config import config
from didier_core.robot_static import TICK_PERIOD_S
from theatre_interfaces.msg import StringTime


class RelaysNode(Node):
    def __init__(self):
        robot_json_manager = RobotJsonManager(config)
        self.relays = RelaysManager(config, robot_json_manager)

        self.action_type = RELAY
        node_name = RELAY + "_node"
        logging.config.dictConfig(LoggingConf.get(config[LOGGING_FILE_NAME], node_name))

        super().__init__(node_name)

        logging.info("Starting {} with topic {}".format(node_name, RELAY))

        self.subscription = self.create_subscription(StringTime, RELAY, self.listener_callback, 10)

        self.timer = self.create_timer(TICK_PERIOD_S, self.timer_callback)

    def listener_callback(self, ros_msg):
        msg = decode(ros_msg, self.action_type)
        if msg is None:
            return
        logging.info("input {} : ".format(ros_msg))
        self.relays.update(construire_message_action(self.action_type, msg, ros_msg.anim, ros_msg.time))

    def timer_callback(self):
        try:
            self.relays.process()
        except Exception as e:
            logging.error(e, exc_info=True)


def main(args=None):
    rclpy.init(args=args)
    node = RelaysNode()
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
