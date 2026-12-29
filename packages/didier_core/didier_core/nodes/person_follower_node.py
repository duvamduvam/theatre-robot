#!/usr/bin/env python3
"""Node `person_follower` : le robot suit une personne AUX ROUES.

SÉCURITÉ (cf. CLAUDE.md — ce node commande les 50 kg du robot) :
 - Sortie UNIQUE : Twist sur `cmd_vel_follow`, entrée du twist_mux à
   priorité 20 — STRUCTURELLEMENT sous la télécommande (100) et le web (50) :
   reprendre la main physique écrase toujours le suivi. Il ne touche JAMAIS
   e_stop/wheels/neck — aucun de ces topics n'apparaît ici.
 - Démarre DÉSACTIVÉ, sans paramètre pour faire autrement : télécommande >
   autonome, toujours. Activation en direct via le topic `follow` ("on"/"off" —
   même contrat que `gaze` et `chat`) ; état réel publié, latché, sur
   `follow_state` ("on", "off", ou "attente").
 - JAMAIS DEUX CONDUCTEURS sur `cmd_vel_follow` : route_driver y publie aussi.
   Le suivi ne roule que si `route_state` dit "off" ou "arrived" ; "on" ou
   "goto" le coupe. Un `follow on` reçu avant cela (ou état jamais reçu) ATTEND
   ici, ATTENTE_ROUTE_MS au plus : la page envoie `route off` et `follow on`
   ensemble, sur deux topics sans ordre garanti.
 - CORPS SÛR : il doit se dire ARME (`corps_sur/etat`). Verrouillé, pas encore
   armé, illisible ou jamais reçu : `follow on` refusé, suivi coupé. Réarmer ne
   relance rien.
 - TOUT STOP le coupe, demande en attente comprise, d'où qu'il vienne, et il ne
   repart que sur un nouveau `follow on` : `follow off` (les deux STOP du pont
   web, le pilote perdu), le STOP de la console (`jeu/console`, page et
   télécommande), « Finir » (`rehearsal/cmd`), un « stop » dit ou tapé
   (`rehearsal/chat_move`, quelle qu'en soit l'origine : un arrêt n'est
   jamais refusé).
 - Personne perdue / désactivation -> zéro franc puis silence (le twist_mux
   retombe sur les autres entrées ; le twist_deadman aval reste l'ultime
   rempart). Perdue PERSONNE_PERDUE_MS d'affilée (ou jamais vue) : suivi coupé,
   il ne repart pas sur le prochain passant. Toute la logique de décision (deadzones, plafonds durs, slew,
   timeout) vit dans didier_core.move.follow_control.FollowControl (pure, testée).

SIMULATION SEULEMENT : le nœud refuse de démarrer hors domaine 43 ; lancé par
complement_sim.launch.py, jamais par le launch de prod (robot_app.launch.py). Le sens
(direction_sign=+1) est vu en sim le 29/12/2026 ; sur le vrai robot, relecture
adverse et protocole caméra roues hors sol d'abord.

Node volontairement FIN (I/O seulement), même pattern que gaze_follower_node :
pas d'import robot_config ni didier_core.actions.* — il tourne tel quel dans le
conteneur de simulation.
"""

import os
import time

import rclpy
from geometry_msgs.msg import PointStamped, Twist
from rclpy.node import Node
from theatre_interfaces.msg import StringTime
from theatre_contrats import console, qos, stringtime, topics
from theatre_contrats.chat_move import CHAT_MOVE_STOP, lire_chat_move
from theatre_contrats.corps_etat import lire_corps_sur
from theatre_contrats.domaine import est_sim

from didier_core.move.follow_control import FollowConfig, FollowControl

# Contrats de topics (ne pas dévier — interfaces existantes).
# PointStamped : x=azimut, y=HAUTEUR silhouette, z=confiance. Nom RELATIF depuis le
# lot L1a (theatre_contrats.topics) : sans namespace il se résout en /vision/person_box.
VISION_BOX_TOPIC = topics.VISION_PERSON_BOX
FOLLOW_CMD_TOPIC = topics.FOLLOW         # StringTime "on"/"off" : activation en direct
CMD_VEL_TOPIC = "cmd_vel_follow"         # Twist -> twist_mux priorité 20
# Les états de la route où route_driver ne conduit pas (il est muet sur cmd_vel_follow).
ROUTE_LIBRE = ("off", "arrived")
# Un `follow on` attend au plus ce délai que la route soit coupée, puis il est oublié.
ATTENTE_ROUTE_MS = 5000
# Personne vue nulle part depuis ce délai (jamais vue comprise) : le suivi se coupe.
PERSONNE_PERDUE_MS = 10000


def _now_ms():
    """Horloge MONOTONE en millisecondes (même choix que gaze_follower : les
    timeouts de cible ne dépendent pas du temps ROS/sim, et une horloge
    monotone est insensible aux sauts d'horloge)."""
    return int(time.monotonic() * 1000)


class PersonFollowerNode(Node):
    def __init__(self):
        domaine = os.environ.get("ROS_DOMAIN_ID")
        if not est_sim(domaine):
            raise RuntimeError(f"person_follower : ROS_DOMAIN_ID={domaine!r}, refusé (simulation = 43 seulement)")
        super().__init__("person_follower")

        # --- Paramètres ROS déclarés (défauts = FollowConfig, jamais dupliqués
        # en dur ici — la dataclass est la source unique de vérité) ---
        defaults = FollowConfig()
        self.declare_parameter("direction_sign", defaults.direction_sign)
        self.declare_parameter("confidence_min", defaults.confidence_min)
        self.declare_parameter("az_deadzone", defaults.az_deadzone)
        self.declare_parameter("ang_gain", defaults.ang_gain)
        self.declare_parameter("max_ang", defaults.max_ang)
        self.declare_parameter("target_height", defaults.target_height)
        self.declare_parameter("height_deadzone", defaults.height_deadzone)
        self.declare_parameter("lin_gain", defaults.lin_gain)
        self.declare_parameter("max_lin", defaults.max_lin)
        self.declare_parameter("allow_reverse", defaults.allow_reverse)
        self.declare_parameter("timeout_ms", defaults.timeout_ms)
        self.declare_parameter("tick_hz", 10.0)

        config = FollowConfig(
            direction_sign=int(self.get_parameter("direction_sign").value),
            confidence_min=float(self.get_parameter("confidence_min").value),
            az_deadzone=float(self.get_parameter("az_deadzone").value),
            ang_gain=float(self.get_parameter("ang_gain").value),
            max_ang=float(self.get_parameter("max_ang").value),
            target_height=float(self.get_parameter("target_height").value),
            height_deadzone=float(self.get_parameter("height_deadzone").value),
            lin_gain=float(self.get_parameter("lin_gain").value),
            max_lin=float(self.get_parameter("max_lin").value),
            allow_reverse=bool(self.get_parameter("allow_reverse").value),
            timeout_ms=int(self.get_parameter("timeout_ms").value),
        )
        tick_hz = float(self.get_parameter("tick_hz").value)

        self.follow = FollowControl(config)   # désactivé

        # --- Sortie : Twist vers le mux (sim et réel : même topic, c'est le
        # twist_mux qui arbitre partout) ---
        self.pub = self.create_publisher(Twist, CMD_VEL_TOPIC, 10)
        self.state_pub = self.create_publisher(StringTime, topics.FOLLOW_STATE, qos.latched())
        # Le suivi verrouille la vision sur la personne d'en face (comme « c'est moi » du gant) : sans lui, elle
        # prend la plus sûre et la plus grosse boîte, donc parfois un passant (vu en sim, 29/12, à 4 m).
        self.designate_pub = self.create_publisher(StringTime, topics.DESIGNATE, 10)
        self.route_state = None   # dernier route_state reçu ; None = jamais reçu
        self.corps_arme = False   # corps_sur/etat dit ARME ; faux tant qu'il n'a rien dit
        self.demande_ms = None    # heure d'un `follow on` qui attend la route coupée ; None = aucun
        self.vue_ms = 0           # dernière détection retenue, ou départ du suivi

        # --- Entrées ---
        self.create_subscription(PointStamped, VISION_BOX_TOPIC, self._on_person_box, 10)
        self.create_subscription(StringTime, FOLLOW_CMD_TOPIC, self._on_follow_cmd, 10)
        self.create_subscription(StringTime, topics.ROUTE_STATE, self._on_route_state, qos.latched())
        self.create_subscription(StringTime, topics.JEU_CONSOLE, self._on_console, 10)
        self.create_subscription(StringTime, topics.REHEARSAL_CHAT_MOVE, self._on_chat_move, 10)
        self.create_subscription(StringTime, topics.REHEARSAL_CMD, self._on_rehearsal_cmd, 10)
        self.create_subscription(StringTime, topics.CORPS_SUR_ETAT, self._on_corps_sur, qos.latched())

        self._publish_state()
        self.create_timer(1.0 / tick_hz, self._on_tick)

        self.get_logger().info(
            "person_follower démarré, désactivé : direction_sign={} max_lin={} max_ang={}"
            " -> {} (mux prio 20, télécommande > web > suivi)".format(
                config.direction_sign, self.follow.max_lin,
                self.follow.max_ang, CMD_VEL_TOPIC))

    def _on_person_box(self, msg):
        # x=azimut [-1..1], y=hauteur de silhouette [0..1], z=confiance [0..1]
        # (contrat /vision/person_box, cf. dadou_vision_ros target_picker.py).
        self.follow.update(msg.point.x, msg.point.y, msg.point.z, _now_ms())
        if self.follow.last_update_ms is not None:   # une détection douteuse n'y touche pas
            self.vue_ms = self.follow.last_update_ms

    def _on_follow_cmd(self, ros_msg):
        # Même contrat que gaze/chat : "on"/"off", json ou brut tolérés.
        raw = ros_msg.msg
        value = stringtime.decode_or_raw(raw, FOLLOW_CMD_TOPIC)
        if value in ("on", True, 1, "1"):
            if not self.corps_arme:
                self.get_logger().warning("follow ON refusé : le corps sûr n'est pas armé (ou son état est inconnu)")
                return
            if self.follow.enabled or self.demande_ms is not None:
                return   # déjà en route : une demande répétée ne prolonge pas l'attente
            self.demande_ms = _now_ms()
            self._servir_demande()
            if self.demande_ms is not None:
                self._publish_state()
                self.get_logger().info(f"follow ON en attente : route_state={self.route_state!r}, pas encore coupée")
        elif value in ("off", False, 0, "0"):
            self._couper("follow OFF")
        else:
            self.get_logger().warning(f"commande follow inconnue : {raw!r}")

    def _servir_demande(self):
        """La demande en attente part dès que la route ne conduit plus, ou tombe après ATTENTE_ROUTE_MS."""
        if self.demande_ms is None:
            return
        now = _now_ms()
        if now - self.demande_ms > ATTENTE_ROUTE_MS:
            self._couper(f"route pas coupée à temps, route_state={self.route_state!r}")
        elif self.route_state in ROUTE_LIBRE:
            self.demande_ms = None
            self.vue_ms = now
            self.follow.set_enabled(True)
            self._designer("on")
            self._publish_state()
            self.get_logger().info("follow ON : suivi aux roues activé")

    def _couper(self, cause):
        """Coupe le suivi (zéro franc au prochain tick, puis silence) et oublie la demande en attente,
        jusqu'au prochain `follow on`."""
        if not self.follow.enabled and self.demande_ms is None:
            return
        self.demande_ms = None
        suivait = self.follow.enabled
        self.follow.set_enabled(False)   # d'abord les roues, ensuite les messages
        self._publish_state()
        if suivait:
            self._designer("off")
        self.get_logger().info(f"suivi coupé : {cause}")

    def _designer(self, valeur):
        self.designate_pub.publish(StringTime(msg=valeur, time=0, anim=False))

    def _publish_state(self):
        etat = "on" if self.follow.enabled else "off" if self.demande_ms is None else "attente"
        self.state_pub.publish(StringTime(msg=etat, time=0, anim=False))

    def _on_route_state(self, ros_msg):
        self.route_state = ros_msg.msg   # brut, comme le régisseur et la page le lisent
        if self.route_state in ROUTE_LIBRE:
            self._servir_demande()
        elif self.follow.enabled:   # une demande en attente, elle, attend justement la fin de la route
            self._couper(f"route {self.route_state}")

    def _on_corps_sur(self, ros_msg):
        corps = lire_corps_sur(stringtime.decode_or_raw(ros_msg.msg, topics.CORPS_SUR_ETAT))
        self.corps_arme = corps is not None and not corps.verrouille   # illisible = pas armé
        if not self.corps_arme:
            self._couper("corps sûr pas armé")

    def _on_console(self, ros_msg):
        ordre = stringtime.decode_or_raw(ros_msg.msg, topics.JEU_CONSOLE)
        if isinstance(ordre, dict) and ordre.get("cmd") == console.STOP:
            self._couper("STOP de la console")

    def _on_chat_move(self, ros_msg):
        cmd, origine = lire_chat_move(stringtime.decode_or_raw(ros_msg.msg.strip(), topics.REHEARSAL_CHAT_MOVE))
        if cmd == CHAT_MOVE_STOP:
            self._couper(f"« stop », origine {origine}")

    def _on_rehearsal_cmd(self, ros_msg):
        # Les deux fins de séance, décodées comme le régisseur (director_node._on_cmd).
        if ros_msg.msg.strip().strip('"') in ("stop", "abort"):
            self._couper("fin de la séance")

    def _on_tick(self):
        now = _now_ms()
        self._servir_demande()
        if self.follow.enabled and now - self.vue_ms >= PERSONNE_PERDUE_MS:
            self._couper(f"personne perdue depuis {PERSONNE_PERDUE_MS // 1000} s")
        command = self.follow.tick(now)
        if command is None:
            return  # IDLE/désactivé : silence total (le mux retombe ailleurs)
        lin, ang = command
        twist = Twist()
        twist.linear.x = lin
        twist.angular.z = ang
        self.pub.publish(twist)


def main(args=None):
    rclpy.init(args=args)
    node = PersonFollowerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass  # arrêt normal (Ctrl-C / SIGINT), pas une erreur à tracer
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
