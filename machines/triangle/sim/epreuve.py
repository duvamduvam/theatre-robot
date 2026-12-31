"""Épreuve du robot triangle, dans la sim : il avance, va de côté, tourne, s'arrête seul, penche sans tomber.

    docker exec triangle-sim bash -c '. install/setup.sh && python3 epreuve.py'

Il lui faut 3 m libres devant lui et à sa gauche. Mesuré sur la pose vraie de Gazebo, en temps simulé.
"""
import math
import sys
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64

CORPS = ("roulis", "tangage", "visage", "bras", "epaule_gauche", "coude_gauche", "epaule_droite", "coude_droite")


class Epreuve(Node):
    def __init__(self):
        super().__init__("epreuve", namespace="triangle")
        self.pose, self.angles, self.rates = None, {}, 0
        self.cmd = self.create_publisher(Twist, "cmd_vel", 1)
        self.corps = {n: self.create_publisher(Float64, f"{n}/position", 1) for n in CORPS}
        self.create_subscription(Odometry, "verite/odom", self._sur_pose, 1)
        self.create_subscription(JointState, "joint_states", lambda m: self.angles.update(zip(m.name, m.position)), 1)

    def _sur_pose(self, m):
        p, q = m.pose.pose.position, m.pose.pose.orientation
        lacet = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2))
        penche = math.acos(max(-1.0, min(1.0, 1 - 2 * (q.x ** 2 + q.y ** 2))))
        self.pose = (m.header.stamp.sec + m.header.stamp.nanosec / 1e9, p.x, p.y, lacet, penche)

    def jouer(self, duree, ordre=None, corps=None):
        """`duree` s de temps simulé. Rend (avancé, de côté, tourné, inclinaison maximale de la base)."""
        _, x0, y0, l0, _ = self.pose
        fin, limite, penche = self.pose[0] + duree, time.monotonic() + 20 * duree, 0.0
        for nom, valeur in (corps or {}).items():
            self.corps[nom].publish(Float64(data=valeur))
        while self.pose[0] < fin:
            if time.monotonic() > limite:
                sys.exit("temps simulé arrêté")
            if ordre:
                m = Twist()
                m.linear.x, m.linear.y, m.angular.z = ordre
                self.cmd.publish(m)
            rclpy.spin_once(self, timeout_sec=0.05)
            penche = max(penche, self.pose[4])
        dx, dy = self.pose[1] - x0, self.pose[2] - y0
        tourne = math.remainder(self.pose[3] - l0, 2 * math.pi)
        return (dx * math.cos(l0) + dy * math.sin(l0), dy * math.cos(l0) - dx * math.sin(l0), tourne, penche)

    def verifier(self, nom, bon, mesure):
        self.rates += not bon
        print(f"{'OK ' if bon else 'KO '} {nom} : {mesure}", flush=True)


def main():
    rclpy.init()
    e = Epreuve()
    limite = time.monotonic() + 20
    while e.pose is None or "tangage" not in e.angles or not e.corps["tangage"].get_subscription_count():
        if time.monotonic() > limite:
            sys.exit("KO  le robot ne répond pas (pose, articulations ou pont absents)")
        rclpy.spin_once(e, timeout_sec=0.1)
    e.jouer(2.0)

    def dit(m):
        return f"devant {m[0]:+.2f} m, à gauche {m[1]:+.2f} m, tourné {math.degrees(m[2]):+.0f}°, base penchée {math.degrees(m[3]):.1f}°"

    m = e.jouer(4.0, (0.4, 0.0, 0.0))
    e.verifier("avance", 1.2 < m[0] < 1.7 and abs(m[1]) < 0.1 and abs(m[2]) < 0.1, dit(m))
    m = e.jouer(1.5)
    e.verifier("s'arrête seul sans ordre", m[0] < 0.35, dit(m))
    m = e.jouer(1.0)
    e.verifier("ne bouge plus", math.hypot(m[0], m[1]) < 0.01, dit(m))
    m = e.jouer(6.0, (0.0, 0.4, 0.0))
    e.verifier("va de côté sans tourner", 1.2 < m[1] < 2.2 and abs(m[0]) < 0.25 and abs(m[2]) < 0.1, dit(m))
    e.jouer(1.5)
    e.jouer(3.0, (0.0, 0.0, 0.6))                # le temps d'orienter les roues et d'atteindre la vitesse
    m = e.jouer(2.0, (0.0, 0.0, 0.6))
    e.verifier("tourne sur place à la vitesse demandée (69° en 2 s)", abs(m[2] - 1.2) < 0.06 and math.hypot(m[0], m[1]) < 0.05, dit(m))
    e.jouer(1.5)
    m = e.jouer(3.0, corps={"tangage": 0.2, "roulis": 0.2})
    atteint = e.angles["tangage"], e.angles["roulis"]
    e.verifier("penche des deux axes sans décoller", min(atteint) > 0.17 and m[3] < 0.05, f"{atteint[0]:.2f} et {atteint[1]:.2f} rad, {dit(m)}")
    e.jouer(4.0, corps={"tangage": 0.0, "roulis": 0.0, "visage": 2 * math.pi, "epaule_gauche": -1.5, "coude_droite": -1.0})
    vus = e.angles["visage"], e.angles["epaule_gauche"], e.angles["coude_droite"]
    e.verifier("tourne le visage d'un tour, lève un bras", vus[0] > 6.1 and vus[1] < -1.4 and vus[2] < -0.9, "%.2f, %.2f, %.2f rad" % vus)
    e.jouer(1.0, corps={"visage": 0.0, "epaule_gauche": 0.0, "coude_droite": 0.0})
    print("ÉPREUVE RÉUSSIE" if not e.rates else f"{e.rates} échec(s)")
    sys.exit(bool(e.rates))


if __name__ == "__main__":
    main()
