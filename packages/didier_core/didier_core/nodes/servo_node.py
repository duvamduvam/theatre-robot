#!/usr/bin/env python3
"""servo_node : un nœud par servo (cou, bras, yeux), autour de `actions/servo.py` (lot L5-5c, D13).

Le servo est choisi au lancement par les paramètres NAME (= le topic StringTime relatif, profondeur
10), HEAD_PWM_NB, DEFAULT_POS et MAX_POS ; `Servo.process` tourne à TICK_PERIOD_S. La forme du
message d'action est dans `message_action` (pur), comme pour audio, system et relays : ANIMATION et
DURATION y alimentent le deadman servo (`Servo.update`, échéance d'arrêt de secours). Avant L5-5c,
ce nœud recopiait cette règle ; nom, paramètres, topic, QoS, cadence et `Servo` sont inchangés.

Arrêt d'urgence (`e_stop`, T177) : à vrai, le servo se fige où il est (`Servo.figer`, PWM maintenu) et
tout ordre est ignoré jusqu'à la levée, « stop » compris (il ramènerait au repos, donc bougerait).
"""
import logging
import logging.config

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool

from dadou_utils_ros.logging_conf import LoggingConf
from theatre_contrats import qos, topics
from theatre_contrats.keys import NAME
from didier_core.robot_static import LOGGING_FILE_NAME
from didier_core.actions.servo import Servo
from didier_core.nodes.message_action import construire_message_action
from didier_core.nodes.payload import decode
from didier_core.robot_config import config
from didier_core.robot_static import HEAD_PWM_NB, DEFAULT_POS, I2C_ENABLED, PWM_CHANNELS_ENABLED, MAX_POS, \
    TICK_PERIOD_S
from theatre_interfaces.msg import StringTime


class ServosNode(Node):
    def __init__(self):

        super().__init__("servo_node")

        self.declare_parameter(NAME, rclpy.Parameter.Type.STRING)
        self.declare_parameter(HEAD_PWM_NB, rclpy.Parameter.Type.INTEGER)
        self.declare_parameter(DEFAULT_POS, rclpy.Parameter.Type.INTEGER)
        self.declare_parameter(MAX_POS, rclpy.Parameter.Type.INTEGER)

        self.servo_type = self.get_parameter(NAME).get_parameter_value().string_value
        servo_pwm_nb = self.get_parameter(HEAD_PWM_NB).get_parameter_value().integer_value
        servo_default_pos = self.get_parameter(DEFAULT_POS).get_parameter_value().integer_value
        servo_max = self.get_parameter(MAX_POS).get_parameter_value().integer_value

        logging.config.dictConfig(LoggingConf.get(config[LOGGING_FILE_NAME], self.servo_type))

        logging.info("Starting {} on pwm channel {} default servo pos {} max servo pos {}".format(
            self.servo_type, servo_pwm_nb, servo_default_pos, servo_max))

        self.servo = Servo(servo_type=self.servo_type, pwm_channel_nb=servo_pwm_nb, default_pos=servo_default_pos,
                           servo_max=servo_max, i2c_enabled=config[I2C_ENABLED],
                           pwm_channels_enabled=config[PWM_CHANNELS_ENABLED])

        self.subscription = self.create_subscription(
            StringTime,
            self.servo_type,
            self.listener_callback,
            10)

        # Jamais reçu = faux, comme le mux et le corps sûr (T84).
        self.e_stop = False
        self.create_subscription(Bool, topics.E_STOP, self.e_stop_callback, qos.volatile(10))

        self.timer = self.create_timer(TICK_PERIOD_S, self.timer_callback)

    def e_stop_callback(self, ros_msg):
        arret = bool(ros_msg.data)
        if arret != self.e_stop:
            logging.warning("{} : arrêt d'urgence {}".format(
                self.servo_type, "REÇU, figé, ordres ignorés" if arret else "levé, attend un ordre neuf"))
        self.e_stop = arret
        if arret:
            self.servo.figer()

    def listener_callback(self, ros_msg):
        if self.e_stop:
            return
        msg = decode(ros_msg, self.servo_type)
        if msg is None:
            return
        # ANIMATION + DURATION alimentent le deadman servo (Servo.update) : une keyframe d'animation
        # annonce anim=True et le temps restant dans time. Sans ces deux clés, l'échéance d'arrêt de
        # secours ne s'arme pas.
        logging.info("{} input {} : ".format(self.servo_type, ros_msg))
        self.servo.update(construire_message_action(self.servo_type, msg, ros_msg.anim, ros_msg.time))

    def timer_callback(self):
        try:
            self.servo.process()
        except Exception as e:
            logging.error(e, exc_info=True)


def main(args=None):
    rclpy.init(args=args)
    node = ServosNode()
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
