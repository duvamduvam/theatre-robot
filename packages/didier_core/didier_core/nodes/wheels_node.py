#!/usr/bin/env python3
"""wheels_node : le dernier maillon de la chaîne twist_mux -> twist_deadman -> cmd_vel, et le SEUL
chemin vers le PWM des roues depuis L5-1 (D13 : le nœud de génération 1, abonné au StringTime
`wheels`, et le drapeau WHEELS_CMD_VEL_ENABLED qui le choisissait sont supprimés).

S'abonne à geometry_msgs/Twist sur cmd_vel (relatif : /<robot>/cmd_vel) et applique la consigne aux
roues. Le deadman local 400 ms de Wheels reste actif comme ultime rempart si toute la chaîne ROS
amont se tait (voir Wheels.apply_twist / check_stop). Son minuteur de 100 ms est sur l'horloge
MONOTONE (T18), comme le deadman lui-même : sur l'heure système, un recul le suspendrait.
"""
import logging
import logging.config

import rclpy
from geometry_msgs.msg import Twist
from rclpy.clock import Clock, ClockType
from rclpy.node import Node

from dadou_utils_ros.logging_conf import LoggingConf
from dadou_utils_ros.utils_static import LOGGING_FILE_NAME
from didier_core.actions.wheels import Wheels
from didier_core.robot_config import config

CMD_VEL_TOPIC = "cmd_vel"


class WheelsCmdVelNode(Node):
    """Abonné à cmd_vel, sortie de twist_deadman ; Wheels pilote le PWM."""

    def __init__(self):
        logging.config.dictConfig(LoggingConf.get(config[LOGGING_FILE_NAME], "wheels_node"))
        super().__init__("wheels_node")

        self.wheels = Wheels(config)

        logging.info("Starting wheels_node en mode /cmd_vel (topic {})".format(CMD_VEL_TOPIC))

        self.subscription = self.create_subscription(
            Twist,
            CMD_VEL_TOPIC,
            self.cmd_vel_callback,
            10)

        self.timer = self.create_timer(0.1, self.timer_callback, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def cmd_vel_callback(self, twist):
        self.wheels.apply_twist(twist.linear.x, twist.angular.z)

    def timer_callback(self):
        try:
            self.wheels.process()
        except Exception as e:
            logging.error(e, exc_info=True)


def main(args=None):
    rclpy.init(args=args)
    node = WheelsCmdVelNode()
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
