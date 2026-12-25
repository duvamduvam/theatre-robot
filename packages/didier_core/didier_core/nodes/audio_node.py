#!/usr/bin/env python3
"""audio_node : nœud mince autour d'AudioManager (lot L5-5a, D13/D15).

Abonné au StringTime `audio` (relatif : /<robot>/audio), il transmet chaque message décodé à
`AudioManager.update` et appelle `AudioManager.process` à TICK_PERIOD_S. La logique de forme du
message est dans `message_action` (pur) ; la lecture, le fondu et le volume sont dans AudioManager.
Avant L5-5a ce nœud héritait de SubscriberNode (génération 1) ; topic, QoS (10), nom de nœud,
cadence et effets sont inchangés.
"""
import logging
import logging.config

import rclpy
from rclpy.node import Node

from dadou_utils_ros.logging_conf import LoggingConf
from theatre_contrats.organs import AUDIO
from didier_core.robot_static import LOGGING_FILE_NAME
from didier_core.actions.audio_manager import AudioManager
from didier_core.files.robot_json_manager import RobotJsonManager
from didier_core.nodes.message_action import construire_message_action
from didier_core.nodes.payload import decode
from didier_core.robot_config import config
from didier_core.robot_static import TICK_PERIOD_S
from theatre_interfaces.msg import StringTime


class AudioNode(Node):
    def __init__(self):
        robot_json_manager = RobotJsonManager(config)
        self.audio = AudioManager(config, robot_json_manager)

        self.action_type = AUDIO
        node_name = AUDIO + "_node"
        logging.config.dictConfig(LoggingConf.get(config[LOGGING_FILE_NAME], node_name))

        super().__init__(node_name)

        logging.info("Starting {} with topic {}".format(node_name, AUDIO))

        self.subscription = self.create_subscription(StringTime, AUDIO, self.listener_callback, 10)

        self.timer = self.create_timer(TICK_PERIOD_S, self.timer_callback)

    def listener_callback(self, ros_msg):
        msg = decode(ros_msg, self.action_type)
        if msg is None:
            return
        logging.info("input {} : ".format(ros_msg))
        self.audio.update(construire_message_action(self.action_type, msg, ros_msg.anim, ros_msg.time))

    def timer_callback(self):
        try:
            self.audio.process()
        except Exception as e:
            logging.error(e, exc_info=True)


def main(args=None):
    rclpy.init(args=args)
    node = AudioNode()
    try:
        while rclpy.ok():
            try:
                rclpy.spin_once(node)
            except Exception as e:
                logging.error(e, exc_info=True)
    except Exception as e:
        logging.error(e, exc_info=True)
    finally:
        node.audio.stop_sound()     # mpg123 est un processus à part : il jouerait encore après nous
        rclpy.shutdown()


if __name__ == '__main__':
    main()
