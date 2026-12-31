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
 - IL SUIT DAVID, pas un passant (spec-suiveur-sim.md §3 bis) : sa position (`scene/partenaire`) et celle de
   Didier (`ground_truth/odom`, sim seulement) disent où le chercher. Hors de l'axe : rotation sur place,
   avance nulle. Dans l'axe : la caméra seule conduit, et seulement sur la boîte qui est à sa place et à sa
   taille. L'une des deux absente ou périmée : il ne roule pas. SANS_BOITE_MAX_MS sans une seule boîte de
   David, rotation comprise : suivi coupé. Toute la décision vit dans didier_core.move.guide_suivi.
 - LA CAMÉRA DE DIDIER, pas une autre : la page peut passer la vision sur la webcam du PC. Si
   `camera_source_state` dit autre chose que "gazebo", ou n'a jamais rien dit : `follow on` refusé, suivi
   coupé. Y revenir ne relance rien.
 - DAVID REPREND LA CONDUITE (T240) : un ordre de la télécommande, ou un ordre non nul de la page web, coupe
   le suivi ; masqué par le mux, il repartait seul au relâchement. Refusé aussi tant qu'elle conduit.
 - SURVEILLÉ (T235) : une page ouverte bat sur `jeu/console` (2 Hz). Battement perdu PRESENCE_MAX_MS : suivi
   coupé (pont web mort, page fermée). Jamais de battement (suivi lancé à la voix) : accepté, sim seulement.
 - LUI-MÊME FIGÉ (T236) plus de FIGE_MAX_MS : il se coupe au dégel, un STOP a pu être évincé de sa file.
   `follow_state` est republié toutes les BATTEMENT_S : muet, ses lecteurs le tiennent pour mort.
 - LA PERSONNE LIBÉRÉE PAR UN AUTRE (T237 : « regard libre », « c'est moi ») : suivi coupé.
 - TOUT STOP le coupe, demande en attente comprise, d'où qu'il vienne, et il ne
   repart que sur un nouveau `follow on` : `follow off` (les deux STOP du pont
   web, le pilote perdu), le STOP de la console (`jeu/console`, page et
   télécommande), « Finir » (`rehearsal/cmd`), un « stop » dit ou tapé
   (`rehearsal/chat_move`, quelle qu'en soit l'origine : un arrêt n'est
   jamais refusé).
 - Personne perdue / désactivation -> zéro franc puis silence (le twist_mux
   retombe sur les autres entrées ; le twist_deadman aval reste l'ultime
   rempart). Perdue PERSONNE_PERDUE_MS d'affilée (ou jamais vue), compte
   suspendu pendant la rotation et repris de zéro à sa fin : suivi coupé,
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
from nav_msgs.msg import Odometry
from rclpy.node import Node
from theatre_interfaces.msg import StringTime
from theatre_contrats import console, partenaire, qos, stringtime, topics
from theatre_contrats.chat_move import CHAT_MOVE_STOP, dates, lire_chat_move
from theatre_contrats.corps_etat import lire_corps_sur
from theatre_contrats.domaine import est_sim

from didier_core.move.follow_control import FollowConfig, FollowControl
from didier_core.move.guide_suivi import (
    FACE, TOURNE, GuideSuivi, lacet_depuis_quaternion, texte_info)

# Contrats de topics (ne pas dévier — interfaces existantes).
# PointStamped : x=azimut, y=HAUTEUR silhouette, z=confiance. Nom RELATIF depuis le
# lot L1a (theatre_contrats.topics) : sans namespace il se résout en /vision/person_box.
VISION_BOX_TOPIC = topics.VISION_PERSON_BOX
FOLLOW_CMD_TOPIC = topics.FOLLOW         # StringTime "on"/"off" : activation en direct
CMD_VEL_TOPIC = "cmd_vel_follow"         # Twist -> twist_mux priorité 20
CMD_VEL_WEB_TOPIC = "cmd_vel_web"        # conduite de la page, avant le corps sûr
ODOM_TOPIC = "ground_truth/odom"         # vérité terrain de gz : n'existe qu'en sim
# Source d'images de la vision, latchée par person_tracker, et sa valeur quand c'est la caméra de Didier en sim
# (didier_vision.tracking.camera_source, égalité gravée par test).
CAMERA_SOURCE_STATE_TOPIC = "camera_source_state"
CAMERA_DE_DIDIER = "gazebo"
# Les états de la route où route_driver ne conduit pas (il est muet sur cmd_vel_follow).
ROUTE_LIBRE = ("off", "arrived")
# Un `follow on` attend au plus ce délai que la route soit coupée, puis il est oublié.
ATTENTE_ROUTE_MS = 5000
# Personne vue nulle part depuis ce délai (jamais vue comprise) : le suivi se coupe.
PERSONNE_PERDUE_MS = 10000
# Aucune boîte de David acceptée depuis ce délai, rotation comprise : le suivi se coupe, quoi qu'il fasse.
SANS_BOITE_MAX_MS = 30000
# La télécommande publie à 20 Hz, manche armé, même au centre : muette depuis ce délai, elle ne conduit plus.
CONDUITE_RECENTE_MS = 500
PRESENCE_MAX_MS = 3000   # comme theatre_contrats.corps_etat.PEREMPTION_S ; la page bat à 2 Hz
FIGE_MAX_MS = 2000
BATTEMENT_S = 1.0        # follow_state ; ses lecteurs le périment à theatre_contrats.suivi.PEREMPTION_S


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
        self.guide = GuideSuivi(self.follow.max_ang, config.ang_slew)
        self.phase = FACE         # dernière décision du guide

        # --- Sortie : Twist vers le mux (sim et réel : même topic, c'est le
        # twist_mux qui arbitre partout) ---
        self.pub = self.create_publisher(Twist, CMD_VEL_TOPIC, 10)
        self.state_pub = self.create_publisher(StringTime, topics.FOLLOW_STATE, qos.latched())
        self.info_pub = self.create_publisher(StringTime, topics.FOLLOW_INFO, qos.latched())
        # Le suivi verrouille la vision sur la personne vue là où est David (theatre_contrats.designation) : sans lui, elle
        # prend la plus sûre et la plus grosse boîte, donc parfois un passant (vu en sim, 29/12, à 4 m).
        self.designate_pub = self.create_publisher(StringTime, topics.DESIGNATE, 10)
        self.route_state = None   # dernier route_state reçu ; None = jamais reçu
        self.corps_arme = False   # corps_sur/etat dit ARME ; faux tant qu'il n'a rien dit
        self.camera_ok = False    # camera_source_state dit la caméra de Didier ; faux tant qu'il n'a rien dit
        self.demande_ms = None    # heure d'un `follow on` qui attend la route coupée ; None = aucun
        self.vue_ms = 0           # dernière détection retenue, fin de rotation ou départ du suivi
        self.boite_ms = 0         # dernière boîte de David acceptée, ou départ du suivi
        self.info = None          # dernier follow_info publié
        self.conduite_ms = None   # dernier ordre de roues donné à la main
        self.presence_ms = None   # dernier battement d'une page ; None = la demande en cours n'est pas surveillée
        self.tick_ms = 0          # dernier tick, ou début de la demande
        self.mes_designations = []   # (valeur, heure d'envoi), dont l'écho n'est pas encore revenu

        # --- Entrées ---
        self.create_subscription(PointStamped, VISION_BOX_TOPIC, self._on_person_box, 1)   # T307 : la dernière mesure seule
        self.create_subscription(StringTime, topics.SCENE_PARTENAIRE, self._on_partenaire, 10)
        self.create_subscription(Odometry, ODOM_TOPIC, self._on_odom, 1)   # T307 : la dernière mesure seule
        self.create_subscription(StringTime, FOLLOW_CMD_TOPIC, self._on_follow_cmd, 10)
        self.create_subscription(StringTime, topics.ROUTE_STATE, self._on_route_state, qos.latched())
        self.create_subscription(StringTime, topics.JEU_CONSOLE, self._on_console, 10)
        self.create_subscription(StringTime, topics.REHEARSAL_CHAT_MOVE, self._on_chat_move, 10)
        self.create_subscription(StringTime, topics.REHEARSAL_CMD, self._on_rehearsal_cmd, 10)
        self.create_subscription(StringTime, topics.CORPS_SUR_ETAT, self._on_corps_sur, qos.latched())
        self.create_subscription(StringTime, CAMERA_SOURCE_STATE_TOPIC, self._on_camera_source, qos.latched())

        self.create_subscription(Twist, topics.CMD_VEL_REMOTE, self._on_conduite, 1)
        self.create_subscription(Twist, CMD_VEL_WEB_TOPIC, self._on_conduite_web, 1)
        self.create_subscription(StringTime, topics.DESIGNATE, self._on_designate, 10)

        self._publish_state()
        self._publish_info("")
        self.create_timer(1.0 / tick_hz, self._on_tick)
        self.create_timer(BATTEMENT_S, self._publish_state)

        self.get_logger().info(
            "person_follower démarré, désactivé : direction_sign={} max_lin={} max_ang={}"
            " -> {} (mux prio 20, télécommande > web > suivi)".format(
                config.direction_sign, self.follow.max_lin,
                self.follow.max_ang, CMD_VEL_TOPIC))

    def _on_person_box(self, msg):
        # x=azimut [-1..1], y=hauteur de silhouette [0..1], z=confiance [0..1]
        # (contrat /vision/person_box, cf. dadou_vision_ros target_picker.py).
        now = _now_ms()
        # Une détection douteuse n'est pas une boîte de David : elle ne doit remettre aucun compte à zéro.
        if not self.follow.enabled or msg.point.z < self.follow.config.confidence_min:
            return
        if not self.guide.accepter(msg.point.x, msg.point.y, msg.point.z, now):
            return   # un autre que David : ni avance, ni rotation, ni suivi prolongé
        self.follow.update(msg.point.x, msg.point.y, msg.point.z, now)
        self.vue_ms = self.boite_ms = now

    def _on_partenaire(self, ros_msg):
        try:
            x, y = partenaire.lire_position(ros_msg.msg)
        except ValueError as exc:   # l'ancienne position se périme seule
            self.get_logger().warning(f"position de David refusée : {exc}", throttle_duration_sec=5.0)
            return
        self.guide.position_david(x, y, _now_ms())

    def _on_odom(self, msg):
        pose = msg.pose.pose
        self.guide.pose_didier(pose.position.x, pose.position.y,
                               lacet_depuis_quaternion(pose.orientation.z, pose.orientation.w), _now_ms())

    def _on_follow_cmd(self, ros_msg, info):
        # Même contrat que gaze/chat : "on"/"off", json ou brut tolérés.
        raw = ros_msg.msg
        value = stringtime.decode_or_raw(raw, FOLLOW_CMD_TOPIC)
        if value in ("on", True, 1, "1"):
            if self._trop_vieux(info):
                self.get_logger().warning("follow ON refusé : resté en file pendant un gel (ou heure d'arrivée inconnue)")
                self._publish_info("refusé : demande trop vieille, redemande")
                return
            if not self.corps_arme:
                self.get_logger().warning("follow ON refusé : le corps sûr n'est pas armé (ou son état est inconnu)")
                self._publish_info("refusé : le corps sûr n'est pas armé")
                return
            if not self.camera_ok:
                self.get_logger().warning("follow ON refusé : la vision n'est pas sur la caméra de Didier (ou l'état est inconnu)")
                self._publish_info("refusé : la vision n'est pas sur la caméra de Didier (Gazebo)")
                return
            if self.conduite_ms is not None and _now_ms() - self.conduite_ms <= CONDUITE_RECENTE_MS:
                self.get_logger().warning("follow ON refusé : David conduit à la main")
                self._publish_info("refusé : tu conduis à la main")
                return
            if self.follow.enabled or self.demande_ms is not None:
                return   # déjà en route : une demande répétée ne prolonge pas l'attente
            self.demande_ms = self.tick_ms = now = _now_ms()
            if self.presence_ms is not None and now - self.presence_ms > PRESENCE_MAX_MS:
                self.presence_ms = None      # la page d'avant n'est plus là : elle ne surveille pas cette demande
            self._servir_demande()
            if self.demande_ms is not None:
                self._publish_state()
                self._publish_info("")
                self.get_logger().info(f"follow ON en attente : route_state={self.route_state!r}, pas encore coupée")
        elif value in ("off", False, 0, "0"):
            self._couper("arrêt demandé")
        else:
            self.get_logger().warning(f"commande follow inconnue : {raw!r}")

    def _servir_demande(self):
        """La demande en attente part dès que la route ne conduit plus, ou tombe après ATTENTE_ROUTE_MS."""
        if self.demande_ms is None:
            return
        now = _now_ms()
        if now - self.demande_ms > ATTENTE_ROUTE_MS:
            self._couper("la route n'a pas été coupée à temps")
        elif now - self.tick_ms > FIGE_MAX_MS:
            self._couper("il s'est figé un moment")
        elif self.route_state in ROUTE_LIBRE:
            self.demande_ms = None
            self.vue_ms = self.boite_ms = self.tick_ms = now
            self.guide.demarrer()
            self.phase = FACE
            self.follow.set_enabled(True)
            self._publish_state()
            self.get_logger().info("follow ON : suivi aux roues activé")

    @staticmethod
    def _trop_vieux(info):
        """Lu trop longtemps après son arrivée : pendant le gel, le STOP qui le suivait a pu être évincé de sa file."""
        arrive = dates(info).arrive
        return arrive is None or time.time() - arrive > FIGE_MAX_MS / 1000

    def _couper(self, cause, liberer=True):
        """Coupe le suivi (zéro franc au prochain tick, puis silence) et oublie la demande en attente,
        jusqu'au prochain `follow on`. `liberer` faux : la vision tient déjà le choix d'un autre, on le lui laisse."""
        if not self.follow.enabled and self.demande_ms is None:
            return
        self.demande_ms = None
        self.follow.set_enabled(False)   # d'abord les roues, ensuite les messages
        self._publish_state()
        if self.guide.designe:
            self.guide.demarrer()
            if liberer:
                self._designer("off")
        self._publish_info(f"suivi coupé : {cause}")
        self.get_logger().info(f"suivi coupé : {cause}")

    def _designer(self, valeur):
        self.mes_designations.append((valeur, _now_ms()))
        self.designate_pub.publish(StringTime(msg=valeur, time=0, anim=False))

    def _publish_state(self):
        etat = "on" if self.follow.enabled else "off" if self.demande_ms is None else "attente"
        self.state_pub.publish(StringTime(msg=etat, time=0, anim=False))

    def _publish_info(self, texte):
        if texte != self.info:
            self.info = texte
            self.info_pub.publish(StringTime(msg=texte, time=0, anim=False))

    def _on_route_state(self, ros_msg):
        self.route_state = ros_msg.msg   # brut, comme le régisseur et la page le lisent
        if self.route_state in ROUTE_LIBRE:
            self._servir_demande()
        elif self.follow.enabled:   # une demande en attente, elle, attend justement la fin de la route
            self._couper(f"la route conduit ({self.route_state})")

    def _on_corps_sur(self, ros_msg):
        corps = lire_corps_sur(stringtime.decode_or_raw(ros_msg.msg, topics.CORPS_SUR_ETAT))
        self.corps_arme = corps is not None and not corps.verrouille   # illisible = pas armé
        if not self.corps_arme:
            self._couper("le corps sûr n'est pas armé")

    def _on_camera_source(self, ros_msg):
        self.camera_ok = stringtime.decode_or_raw(ros_msg.msg, CAMERA_SOURCE_STATE_TOPIC) == CAMERA_DE_DIDIER
        if not self.camera_ok:
            self._couper("la vision n'est pas sur la caméra de Didier (Gazebo)")

    def _on_conduite(self, _twist):
        self.conduite_ms = _now_ms()
        self._couper("tu as repris la conduite")

    def _on_conduite_web(self, twist):
        # Un zéro n'est pas une conduite : le pont en envoie un à chaque STOP et à chaque pilote perdu.
        if twist.linear.x or twist.angular.z:
            self._on_conduite(twist)

    def _on_designate(self, ros_msg):
        """Une désignation qui n'est pas la sienne : la vision ne tient plus forcément David."""
        now = _now_ms()     # un écho perdu ne doit pas masquer plus tard la même désignation, venue d'un autre
        self.mes_designations = [d for d in self.mes_designations if now - d[1] <= FIGE_MAX_MS]
        mienne = next((d for d in self.mes_designations if d[0] == ros_msg.msg), None)
        if mienne is not None:
            self.mes_designations.remove(mienne)
        else:
            self._couper("quelqu'un d'autre a choisi qui regarder", liberer=False)

    def _on_console(self, ros_msg):
        ordre = stringtime.decode_or_raw(ros_msg.msg, topics.JEU_CONSOLE)
        if isinstance(ordre, dict) and ordre.get("presence") is True:
            self.presence_ms = _now_ms()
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
        fige, self.tick_ms = now - self.tick_ms > FIGE_MAX_MS, now
        cause = None
        if self.follow.enabled or self.demande_ms is not None:
            cause = ("il s'est figé un moment" if fige else
                     "plus aucune page ne le surveille" if self._sans_surveillance(now) else
                     self._cause_perdu(now) if self.follow.enabled else None)
        if cause:
            self._couper(cause)
        self._servir_demande()
        command = self._suivre(now) if self.follow.enabled else self.follow.tick(now)
        if command is None:
            return  # IDLE/désactivé : silence total (le mux retombe ailleurs)
        lin, ang = command
        twist = Twist()
        twist.linear.x = lin
        twist.angular.z = ang
        self.pub.publish(twist)

    def _sans_surveillance(self, now):
        return self.presence_ms is not None and now - self.presence_ms > PRESENCE_MAX_MS

    def _cause_perdu(self, now):
        """Pourquoi couper, faute d'avoir vu David à temps ; None s'il reste du temps."""
        if now - self.boite_ms >= SANS_BOITE_MAX_MS:
            if self.phase == TOURNE:
                return "il n'arrive pas à se tourner vers toi"
            limite = SANS_BOITE_MAX_MS
        elif now - self.vue_ms >= PERSONNE_PERDUE_MS:
            limite = PERSONNE_PERDUE_MS
        else:
            return None
        if self.guide.ecart(now) is None:
            return "position de David ou cap de Didier inconnu"
        return f"personne perdue depuis {limite // 1000} s"

    def _suivre(self, now):
        """Un tick du suivi actif -> (lin, ang), ou None pour se taire."""
        phase, rotation, ordres = self.guide.avancer(now)
        if TOURNE in (phase, self.phase):
            self.vue_ms = now   # les 10 s sans le voir ne courent pas pendant la rotation, sa fin comprise
        if phase not in (FACE, self.phase):
            # La caméra ne conduit plus : l'avance et le lissage repartent de zéro, et un zéro franc attend
            # la fin de la rotation (tout de suite si la position manque).
            self.follow.set_enabled(False)
            self.follow.set_enabled(True)
        self.phase = phase
        for ordre in ordres:
            self._designer(ordre)
        command = (0.0, rotation) if phase == TOURNE else self.follow.tick(now)
        self._publish_info(texte_info(phase, self.follow.ema_height, self.follow.config))
        return command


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
