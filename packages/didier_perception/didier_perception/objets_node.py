#!/usr/bin/env python3
"""Node `objets_node` — l'ÉCRIVAIN du tableau des objets (lot O1, 18/11), I/O ROS SEULEMENT.

Étude docs/etudes/etude-objets-vus-et-carte.md §6. Toute la logique est dans tableau.py (pure,
testée sans ROS) ; le contrat du topic dans theatre_contrats/objets.py.

Lit   : rehearsal/objects (LATCHÉ, la carte de la régie : sim ou lieu préparé),
        ground_truth/odom (pose vérité terrain, SIM ; périmée après POSE_TTL_S -> plus de
        distance, rien d'atteignable — jamais une vieille pose prise pour vraie),
        scene/partenaire (lot T101 : position du partenaire de scène, sim seulement dans ce lot ;
        n'entre au tableau que si le paramètre `partenaire_nom` est renseigné — VIDE par défaut,
        seul le lancement de la sim le pose — et qu'elle a moins de 2 s, cf. tableau.py).
        vision/personnes (T282 : les gens que la caméra voit ; caméra de la sim seulement, la pose
        n'existe que là, et image oubliée si Didier a tourné depuis).
Écrit : scene/objets (LATCHÉ), toutes les `periode_s` (1 s) et à chaque changement de carte.
        Les lecteurs (bouche, réflexion) périment le tableau s'il se tait 3 s. Le partenaire qui
        marche y est donc vu avec au plus 1 s de retard (et figé à la décision d'« aller voir »).

Pas de garde de domaine : ce nœud ne commande RIEN (aucun Twist, aucun ordre) ; il tourne
aussi sur le Pi vision, où, sans carte ni pose, il publie un tableau vide. Le chemin roues ne
passe pas ici : le tableau fournit une CIBLE, la régie et route_driver décident et bornent.
"""
import json
import math
import time
from collections import deque
from typing import Optional

from theatre_contrats import objets as contrat
from theatre_contrats import partenaire, personnes, topics

from didier_perception.tableau import CHAMP_DEMI_DEG, VUE_MAX_M, TableauObjets, carte_depuis_payload

# Littéraux gravés avec didier_rehearsal.contracts (OBJECTS_TOPIC, ODOM_TOPIC) par
# test/test_objets_node.py : pas d'import du package de la régie, absent du Pi vision.
CARTE_TOPIC = "rehearsal/objects"
ODOM_TOPIC = "ground_truth/odom"
# Pose plus vieille que ça : oubliée (la régie juge « pose fraîche » à 1 s aussi).
POSE_TTL_S = 1.0
PERIODE_S = 1.0
# Nom du partenaire de scène (paramètre `partenaire_nom`, lot T101) : VIDE par défaut = jamais de
# partenaire au tableau (robot réel) ; seul le lancement de la sim le renseigne.
PARTENAIRE_NOM = ""
# Source d'images de la sim : littéral gravé avec didier_vision.tracking.camera_source (test_objets_node.py).
CAMERA_SIM = "gazebo"
# Trajet de l'image avant la vision (5 Hz en sim), en plus de son âge ; tourner de plus que ça depuis la prise de vue
# déplacerait les gens de 0,5 m à 10 m.
TRAJET_IMAGE_S = 0.4
ROTATION_MAX_RAD = math.radians(3.0)
POSES_S = 3.0


def cap_depuis_quaternion(q) -> float:
    """Lacet (rad) d'une orientation 2D."""
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Poses:
    """Les dernières poses (x, y, cap en rad) : où était Didier quand l'image a été prise."""

    def __init__(self):
        self._poses = deque()

    def poser(self, x: float, y: float, cap: float, t: float) -> None:
        self._poses.append((t, x, y, cap))
        while self._poses[0][0] < t - POSES_S:
            self._poses.popleft()

    def au_moment(self, t: float) -> Optional[contrat.Pose]:
        """La pose d'alors ; None si on ne sait pas (rien d'aussi vieux) ou s'il a tourné depuis : l'heure exacte de
        l'image n'est pas connue."""
        if not self._poses or self._poses[0][0] > t:
            return None
        depuis = [p for i, p in enumerate(self._poses) if i + 1 == len(self._poses) or self._poses[i + 1][0] > t]
        _, x, y, cap = depuis[0]
        if any(abs(math.remainder(p[3] - depuis[-1][3], math.tau)) > ROTATION_MAX_RAD for p in depuis):
            return None
        return contrat.Pose("monde", x, y, math.degrees(cap))


def main(args=None):
    import rclpy
    from nav_msgs.msg import Odometry
    from rclpy.node import Node
    from theatre_interfaces.msg import StringTime
    from theatre_contrats import qos

    class ObjetsNode(Node):
        def __init__(self):
            super().__init__("objets_node")
            self.declare_parameter("champ_demi_deg", CHAMP_DEMI_DEG)
            self.declare_parameter("vue_max_m", VUE_MAX_M)
            self.declare_parameter("periode_s", PERIODE_S)
            self.declare_parameter("partenaire_nom", PARTENAIRE_NOM)
            p = lambda n: self.get_parameter(n).value  # noqa: E731
            self.tableau = TableauObjets(float(p("champ_demi_deg")), float(p("vue_max_m")),
                                         partenaire_nom=str(p("partenaire_nom")))
            self._pose_t = None
            self._poses = Poses()
            self.pub = self.create_publisher(StringTime, topics.SCENE_OBJETS, qos.latched())
            self.create_subscription(StringTime, CARTE_TOPIC, self._on_carte, qos.latched())
            self.create_subscription(Odometry, ODOM_TOPIC, self._on_odom, 1)   # T307 : la dernière mesure seule
            self.create_subscription(StringTime, topics.SCENE_PARTENAIRE, self._on_partenaire, 10)
            self.create_subscription(StringTime, topics.VISION_PERSONNES, self._on_personnes, 1)
            self.create_timer(float(p("periode_s")), self._publier)
            self.get_logger().info(f"tableau des objets -> {topics.SCENE_OBJETS} (carte : {CARTE_TOPIC}, "
                                   f"pose : {ODOM_TOPIC}, partenaire : "
                                   f"{self.tableau.partenaire_nom or 'aucun'})")

        def _on_carte(self, msg):
            try:
                carte = carte_depuis_payload(json.loads(msg.msg))
            except (ValueError, TypeError) as e:
                self.get_logger().warning(f"{CARTE_TOPIC} illisible, carte précédente gardée : {e!r}")
                return
            self.tableau.poser_carte(carte)
            self.get_logger().info(f"carte : {len(carte)} objet(s)")
            self._publier()

        def _on_odom(self, msg):
            pose = msg.pose.pose
            cap = cap_depuis_quaternion(pose.orientation)
            self.tableau.poser_pose("monde", pose.position.x, pose.position.y, cap)
            self._pose_t = time.monotonic()
            self._poses.poser(pose.position.x, pose.position.y, cap, self._pose_t)

        def _on_partenaire(self, msg):
            try:
                x, y = partenaire.lire_position(msg.msg)
            except ValueError as e:
                self.get_logger().warning(f"{topics.SCENE_PARTENAIRE} illisible : {e}")
                return
            self.tableau.poser_partenaire(x, y, time.monotonic())

        def _on_personnes(self, msg):
            try:
                boites, age, source = personnes.lire(msg.msg)
            except ValueError as e:
                self.get_logger().warning(f"{topics.VISION_PERSONNES} illisible : {e}", throttle_duration_sec=5.0)
                return
            now = time.monotonic()
            prise = self._poses.au_moment(now - age - TRAJET_IMAGE_S)
            if source == CAMERA_SIM and prise is not None and self._pose_t is not None \
                    and now - self._pose_t <= POSE_TTL_S:
                self.tableau.voir_passants(boites, now, prise)

        def _publier(self):
            now = time.monotonic()
            if self._pose_t is not None and now - self._pose_t > POSE_TTL_S:
                self.tableau.oublier_pose()
                self._pose_t = None
                self.get_logger().warning(f"{ODOM_TOPIC} muet depuis {POSE_TTL_S:g} s : pose oubliée")
            try:
                objets = self.tableau.instantane(now)
                self.pub.publish(StringTime(msg=contrat.encoder(objets, self.tableau.pose, int(time.time() * 1000)),
                                            time=0, anim=False))
            except Exception as e:  # noqa: BLE001 — un timer qui lève tuerait le node
                self.get_logger().error(f"publication du tableau : {e!r}")

    rclpy.init(args=args)
    node = ObjetsNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
