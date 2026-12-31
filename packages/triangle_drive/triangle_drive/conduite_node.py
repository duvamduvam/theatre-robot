"""Nœud `conduite` du robot triangle : cmd_vel (Twist, y compris linear.y) -> angles et vitesses des roues.

Toute la règle est dans conduite.py. Noms RELATIFS : le lancement pose l'espace de noms.
Reçoit  cmd_vel, joint_states (articulations direction_0..2).
Publie  direction_<i>/position (rad, tours compris), roue_<i>/vitesse (rad/s).

Les délais (silence de cmd_vel, des angles) sont comptés sur l'horloge MONOTONE, qu'un temps simulé lent ou
un changement d'heure ne rallonge pas ; les rampes suivent l'horloge du nœud, celle de la physique en sim.
"""
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64

from triangle_drive.conduite import Conduite, Reglages

PERIODE_S = 0.02
DIRECTIONS = tuple(f"direction_{i}" for i in range(3))


class ConduiteNode(Node):

    def __init__(self):
        super().__init__("conduite")
        self.declare_parameter("vitesse_max", Reglages.vitesse_max)
        self._conduite = Conduite(Reglages(vitesse_max=self.get_parameter("vitesse_max").value))
        self._directions = [self.create_publisher(Float64, f"{d}/position", 1) for d in DIRECTIONS]
        self._roues = [self.create_publisher(Float64, f"roue_{i}/vitesse", 1) for i in range(3)]
        self.create_subscription(Twist, "cmd_vel", self._sur_ordre, 1)
        self.create_subscription(JointState, "joint_states", self._sur_mesure, 1)
        self.create_timer(PERIODE_S, self._tic)

    def _sur_ordre(self, m):
        self._conduite.ordre(m.linear.x, m.linear.y, m.angular.z, time.monotonic())

    def _sur_mesure(self, m):
        angles = dict(zip(m.name, m.position))
        if all(d in angles for d in DIRECTIONS):
            self._conduite.mesure([angles[d] for d in DIRECTIONS], time.monotonic())

    def _tic(self):
        consigne = self._conduite.pas(time.monotonic(), PERIODE_S)
        if consigne is None:
            return
        for pub, valeur in zip(self._directions + self._roues, [*consigne[0], *consigne[1]]):
            pub.publish(Float64(data=float(valeur)))


def main():
    rclpy.init()
    noeud = ConduiteNode()
    try:
        rclpy.spin(noeud)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == "__main__":
    main()
