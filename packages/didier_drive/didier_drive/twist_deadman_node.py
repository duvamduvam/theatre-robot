#!/usr/bin/env python3
"""LE maillon sécurité de la chaîne roues : coupe le mouvement si la source
(remote/anim, arbitrées par twist_mux sur cmd_vel_mux) s'est tue.

Republie cmd_vel_mux vers cmd_vel tel quel, mais un timer à 20 Hz vérifie en
continu qu'une commande est arrivée il y a moins de timeout_ms. Passé ce délai,
un Twist nul est publié À CHAQUE TICK tant que la source reste silencieuse :
le plugin DiffDrive de Gazebo (comme le vrai hardware) garde la dernière
consigne reçue, donc il faut insister pour être sûr que le robot s'arrête et
le reste. Sans ce nœud, un twist_mux ou un client qui se fige laisse le robot
foncer indéfiniment sur sa dernière consigne — voir feedback sécurité roues.
Seule exception au « tel quel » (T78, 06/12) : un Twist NaN ou infini ne ressort pas et ne
nourrit pas le deadman ; un Twist nul est publié à sa place, dans le même rappel.

Signal de vie (lot L4d-1a, spec L4 décision 26) : `roues/battement`, un std_msgs/Empty toutes les
200 ms (5 Hz), best effort, profondeur 1, nourri ou non, expiré ou non. Son minuteur est sur l'horloge
MONOTONE du système, pas celle du nœud : il dit « ce processus vit », et ne doit pas ralentir avec
Gazebo (sim à 0,49 du temps réel). La télécommande le lit (liaison périmée à 1,0 s) : ce nœud figé,
elle désarme. Personne côté robot ne l'écoute. Les deux rappels du deadman (listener_callback,
timer_callback) n'en dépendent pas. Nom : theatre_contrats.topics.ROUES_BATTEMENT, le contrat seul
depuis L5-2a (D4 ; avant, un littéral égal au contrat).

Horloge des délais (T18, lot L5-1) : la péremption de 400 ms et le tic de 50 ms qui la vérifie
comptent sur l'horloge MONOTONE hors sim, et sur celle du nœud (temps simulé) avec use_sim_time.
Avant L5-1, hors sim, ils comptaient sur l'heure système : un recul de l'heure (NTP sur le Pi)
suspendait le deadman pendant toute la durée du recul, sans arrêter le battement. Le choix est fait
UNE fois, à la construction, sur le paramètre use_sim_time (que rclpy déclare pour chaque nœud, et
que drive.launch.py passe) : la sim garde exactement son horloge d'avant. use_sim_time vrai hors
du domaine 43 est REFUSÉ au démarrage (T33, lot L5-1b) : le nœud sort en code 2 sans rien publier.
"""

import logging
import os
import sys

import rclpy
from geometry_msgs.msg import Twist
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import Empty

from didier_drive.deadman import TwistDeadman, choisir_horloge, refuser_sim_hors_43, twist_fini
from theatre_contrats import topics

CMD_VEL_MUX_TOPIC = "cmd_vel_mux"
CMD_VEL_TOPIC = "cmd_vel"
TICK_PERIOD_S = 0.05  # 20 Hz
# T307 (31/12) : UNE consigne en attente, la dernière. Avec dix, un nœud retardé rejouait à la reprise des
# consignes périmées, chacune réarmant les 400 ms. Reste au plus une ancienne, donc 400 ms de mouvement.
PROFONDEUR_CONSIGNES = 1
BATTEMENT_TOPIC = topics.ROUES_BATTEMENT
BATTEMENT_PERIOD_S = 0.2  # 5 Hz


class TwistDeadmanNode(Node):

    def __init__(self):
        super().__init__("twist_deadman_node")

        self.declare_parameter("timeout_ms", 400)
        self.deadman = TwistDeadman(timeout_ms=self.get_parameter("timeout_ms").value)

        refuser_sim_hors_43(self.get_parameter("use_sim_time").value, os.environ.get("ROS_DOMAIN_ID"))
        self.horloge = choisir_horloge(self.get_parameter("use_sim_time").value, self.get_clock(),
                                       Clock(clock_type=ClockType.STEADY_TIME))

        self.publisher = self.create_publisher(Twist, CMD_VEL_TOPIC, PROFONDEUR_CONSIGNES)
        self.subscription = self.create_subscription(Twist, CMD_VEL_MUX_TOPIC, self.listener_callback,
                                                     PROFONDEUR_CONSIGNES)
        self.timer = self.create_timer(TICK_PERIOD_S, self.timer_callback, clock=self.horloge)

        self.battement_publisher = self.create_publisher(
            Empty, BATTEMENT_TOPIC, QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
        self.battement_timer = self.create_timer(BATTEMENT_PERIOD_S, self.battement_callback,
                                                 clock=Clock(clock_type=ClockType.STEADY_TIME))

    def now_ms(self):
        # L'horloge des délais (T18) : monotone hors sim ; en sim celle du nœud, pour que le
        # deadman suive le temps simulé (sinon pause sim = faux timeout).
        return self.horloge.now().nanoseconds // 1_000_000

    def listener_callback(self, twist):
        if not twist_fini(twist):
            # T78 (06/12) : un Twist NaN ou infini ne réarme pas le deadman et ne ressort pas ; un
            # nul part TOUT DE SUITE à sa place. Plus sûr que l'ignorer seulement (le robot
            # garderait 400 ms la dernière consigne d'une source qu'on sait cassée), et sans
            # nourrir : si le flux ne porte plus que des NaN, le tic continue d'envoyer des nuls.
            self.publisher.publish(Twist())
            self.get_logger().warning("cmd_vel_mux : Twist non fini (NaN ou infini), remplacé par un "
                                      "nul sans réarmer (T78)", throttle_duration_sec=1.0)
            return
        self.deadman.feed(self.now_ms())
        self.publisher.publish(twist)

    def timer_callback(self):
        if self.deadman.is_expired(self.now_ms()):
            self.publisher.publish(Twist())

    def battement_callback(self):
        self.battement_publisher.publish(Empty())


def main(args=None):
    rclpy.init(args=args)
    try:
        node = TwistDeadmanNode()
    except ValueError as e:
        # T33 : refus au démarrage, avant toute publication (ni cmd_vel, ni battement).
        print(f"twist_deadman : démarrage REFUSÉ — {e}", file=sys.stderr, flush=True)
        rclpy.try_shutdown()
        sys.exit(2)
    try:
        rclpy.spin(node)
    except Exception as e:
        logging.error(e, exc_info=True)
    finally:
        rclpy.shutdown()


if __name__ == '__main__':
    main()
