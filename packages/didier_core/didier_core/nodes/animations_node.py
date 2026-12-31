#!/usr/bin/env python3
import json
import logging
import logging.config
import os

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String

from dadou_utils_ros.logging_conf import LoggingConf
from theatre_contrats.organs import RELAY, AUDIO, FACE, ROBOT_LIGHTS, NECK, LEFT_EYE, RIGHT_EYE, LEFT_ARM, \
    RIGHT_ARM, WHEELS
from theatre_contrats.topics import ANIMATION, ANIMATION_STATE
from theatre_contrats.keys import DURATION, STOP
from didier_core.robot_static import LOGGING_FILE_NAME
from didier_core.files.robot_json_manager import RobotJsonManager
from didier_core.nodes.payload import decode
from didier_core.robot_config import config
from didier_core.robot_static import TICK_PERIOD_S
from didier_core.move.gaze_control import parse_look
from didier_core.sequences.animation_manager import LAISSER_LE_SON, SONS_DE_FIN, AnimationManager, \
    exiger_validation_roues
from theatre_interfaces.msg._string_time import StringTime
from theatre_contrats import donnees, qos, topics


# Regard demandé (lot M2, contrat `look` de gaze_follower_node : même littéral).
LOOK_TOPIC = "look"

PUBLISHER_LIST = [AUDIO, FACE, ROBOT_LIGHTS, RELAY, NECK, LEFT_EYE, RIGHT_EYE, LEFT_ARM, RIGHT_ARM, WHEELS]

# Pistes dotées d'un deadman (arrêt de secours si ce node meurt en pleine
# animation) : elles reçoivent le temps RESTANT (remaining_ms) et non la durée
# figée, pour armer une échéance d'arrêt absolue côté action.
#  - WHEELS : sans ça, un crash laisserait les roues rouler (comportement
#    historique, INCHANGÉ).
#  - servos (cou/yeux/bras) : sans ça, un mode random tournerait pour toujours
#    (ajout 2026-07-11 -- les servos n'avaient aucun deadman).
DEADMAN_KEYS = (WHEELS, NECK, LEFT_EYE, RIGHT_EYE, LEFT_ARM, RIGHT_ARM)


class AnimationsNode(Node):
    def __init__(self):

        node_name = ANIMATION+"_node"
        super().__init__(node_name)
        logging.config.dictConfig(LoggingConf.get(config[LOGGING_FILE_NAME], node_name))

        robot_json_manager = RobotJsonManager(config)
        self.animations_manager = AnimationManager(config, robot_json_manager)

        # Lot L1d-2, barrière de jeu (décision 7 ter) : une piste roues non validée en sim n'est
        # pas jouée. Paramètre vrai par défaut ; mis à faux par la seule entrée sim (argument
        # exiger_validation_roues de robot_app.launch.py, machines/sim/robot/entree.sh), et ignoré
        # hors domaine 43 (refus loggué) : il faut bien jouer en sim ce qu'on vient y valider.
        self.declare_parameter("exiger_validation_roues", True)
        demande = self.get_parameter("exiger_validation_roues").value
        exiger = exiger_validation_roues(demande, os.environ)
        if demande is False and exiger:
            logging.error("exiger_validation_roues=false IGNORÉ : ROS_DOMAIN_ID=%r n'est pas la simulation (43)",
                          os.environ.get("ROS_DOMAIN_ID"))
        self.animations_manager.exiger_validation_roues = exiger
        logging.info("barrière roues (validation sim) : %s", "ACTIVE" if exiger else "levée (sim)")
        self.roues_refusees_pub = self.create_publisher(StringTime, topics.ROUES_REFUSEES, qos.volatile(10))

        self.action_publishers = {}
        for p in PUBLISHER_LIST:
            self.action_publishers[p] = self.create_publisher(StringTime, p, 10)

        # animation_state : topic d'ÉTAT (pas une piste d'actionneur) latché
        # TRANSIENT_LOCAL -- un abonné démarré en cours de spectacle (gaze
        # lancé à la main, cf. CLAUDE.md) reçoit l'état courant immédiatement
        # au lieu d'attendre la prochaine transition. depth=1 : seul le
        # dernier état compte, pas d'historique (docs/etude-arbitrage-actionneurs.md lot B).
        self.state_publisher = self.create_publisher(
            StringTime, ANIMATION_STATE,
            qos.latched())
        self._published_state = None  # mémorise le dernier état publié (anti-spam transition)

        logging.info("Starting {}".format(node_name))

        self.subscription = self.create_subscription(
            StringTime,
            ANIMATION,
            self.listener_callback,
            10)

        # Lot L1d (rechargement à chaud) : une séquence écrite par data_edit_node est relue du
        # disque, sans redémarrage. Abonnement seul : la publication des pistes ne change pas.
        self.create_subscription(StringTime, topics.DATA_EDIT_RESULT, self.data_edit_callback,
                                 qos.volatile(10))

        # Lot S4-b (T94) : un regard demandé passe au-dessus de la séquence de PAROLE (cou et yeux
        # rendus au regard le temps de sa tenue, AnimationManager.regard_demande). VOLATILE, comme
        # gaze_follower : un vieux regard rejoué n'a plus de sens scénique.
        self.create_subscription(StringTime, LOOK_TOPIC, self.look_callback, 10)

        # T177 : l'arrêt d'urgence coupe ici, sans passer par le sélecteur de jeu (qui peut être figé).
        # Jamais reçu = faux, comme le mux et le corps sûr (T84).
        self.e_stop = False
        self.create_subscription(Bool, topics.E_STOP, self.e_stop_callback, qos.volatile(10))

        self.timer = self.create_timer(TICK_PERIOD_S, self.timer_callback)

        # Publie l'état de repos "" dès le boot : un abonné latché voit
        # immédiatement qu'aucune séquence ne joue, sans attendre un premier
        # play/stop.
        self._publish_state()

    def listener_callback(self, ros_msg):
        logging.info("input : {}".format(ros_msg))
        value = decode(ros_msg, ANIMATION)
        if value is None:
            return
        if self.e_stop and value:      # false (arrêter) passe toujours
            logging.warning("animation {!r} REFUSÉE : arrêt d'urgence en cours".format(value))
            return
        animation_msg = {ANIMATION: value}
        if ros_msg.time != 0:
            animation_msg[DURATION] = ros_msg.time
        animations_msg = self.animations_manager.update(animation_msg)
        self._publier_refus_roues()
        self.send_msgs(animations_msg)
        # force=True : un (re)démarrage de séquence doit TOUJOURS être republié,
        # même à nom inchangé (ex. « parle » reproclamé par le chat à chaque
        # phrase) : les abonnés arment une PÉREMPTION sur msg.time (garde-fou
        # façon deadman si ce node meurt en pleine séquence) — sans
        # re-publication, leur garde-fou expirerait en pleine séquence vivante.
        self._publish_state(force=True)

    def e_stop_callback(self, ros_msg):
        """Arrêt d'urgence (T177) : même coupure que `animation false`. La levée ne relance rien."""
        arret = bool(ros_msg.data)
        if arret != self.e_stop:
            logging.warning("arrêt d'urgence {}".format(
                "REÇU : séquence coupée, toute séquence refusée" if arret else "levé : séquences de nouveau acceptées"))
        self.e_stop = arret
        if arret and self.animations_manager.state_name():
            self.send_msgs(self.animations_manager.update({ANIMATION: False}))
            self._publish_state()

    def look_callback(self, ros_msg):
        # Seule la tenue compte ici (l'angle est l'affaire de gaze_follower) : course quelconque.
        # Seul le regard DEMANDÉ rend le cou (T107) : une piste ou un coup d'œil de la réflexion
        # laisse « parle » dodeliner (gaze_follower les ignore pendant la parole).
        try:
            ordre = parse_look(ros_msg.msg, 1.0)
            if ordre is not None and ordre.demande:
                self.send_msgs(self.animations_manager.regard_demande(ordre.hold_ms))
        except Exception as e:   # un callback qui lève tue le node de PROD : jamais ici
            logging.error("look {!r} : {!r}".format(ros_msg.msg, e))

    def _publier_refus_roues(self):
        while self.animations_manager.refus_roues:
            refus = self.animations_manager.refus_roues.pop(0)
            self.roues_refusees_pub.publish(StringTime(msg=json.dumps(refus), time=0, anim=False))

    def data_edit_callback(self, ros_msg):
        recharge = donnees.verdict_a_recharger(ros_msg.msg, ("sequence",))
        if recharge:
            self.animations_manager.recharger_sequence(recharge[1])

    def timer_callback(self):
        # Logique à exécuter en continu ici
        try:
            animations_msg = self.animations_manager.process()
            if animations_msg:
                self.send_msgs(animations_msg)
            self._publish_state()
        except Exception as e:
            logging.error(e, exc_info=True)

    def _publish_state(self, force=False):
        # Publie l'état d'activité SEULEMENT sur transition (démarrage,
        # changement de séquence, arrêt) : le topic est latché, les abonnés
        # tardifs reçoivent le dernier état sans qu'on inonde à 20 Hz.
        # force (redémarrage à nom identique) ne vaut que pour un état ACTIF :
        # re-forcer le repos "" n'apporterait rien aux abonnés.
        state = self.animations_manager.state_name()
        if state == self._published_state and not (force and state):
            return
        msg = StringTime()
        msg.msg = json.dumps(state)
        if state:
            # remaining_ms : les abonnés s'en servent pour PÉRIMER l'état si la
            # fin de séquence (le "" attendu) ne vient jamais (crash du node).
            msg.time = self.animations_manager.remaining_ms()
        self.state_publisher.publish(msg)
        self._published_state = state

    def send_msgs(self, animations_msg):
        # debug : appelé à chaque tick actif (20 Hz) -> boucle chaude, écriture SD.
        logging.debug("animations msg to publish {}".format(animations_msg))

        if ANIMATION in animations_msg and not animations_msg[ANIMATION]:
            # Arrêt d'animation = événement rare : on le garde en info.
            logging.info("send animations stop")
            msg = StringTime()
            msg.msg = json.dumps(STOP)
            for p in self.action_publishers:
                if p == AUDIO and animations_msg.get(LAISSER_LE_SON):
                    continue   # ce son n'est pas à une séquence coupée : il finit seul (B2a)
                self.action_publishers[p].publish(msg)
            for son in animations_msg.get(SONS_DE_FIN, []):     # après l'arrêt des roues et des servos
                self.action_publishers[AUDIO].publish(StringTime(msg=json.dumps(son)))
            return

        if isinstance(animations_msg, dict):
            for k, v in animations_msg.items():
                if k in self.action_publishers:
                    # debug : une ligne par piste ET par tick actif -> boucle chaude.
                    logging.debug("publish {} in {}".format(v, k))
                    msg = StringTime()
                    if ANIMATION in animations_msg:
                        msg.anim = animations_msg[ANIMATION]
                    msg.msg = json.dumps(v)
                    if DURATION in animations_msg and animations_msg[DURATION] != 0:
                        msg.time = animations_msg[DURATION]
                    # Roues ET servos ont besoin du temps restant pour armer leur
                    # deadman : sans lui, un crash de ce node en pleine animation
                    # les laisserait tourner (roues qui roulent, random servo sans
                    # fin). La marge d'arrêt est ajoutée côté action.
                    if k in DEADMAN_KEYS and msg.anim:
                        msg.time = self.animations_manager.remaining_ms()
                    self.action_publishers[k].publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = AnimationsNode()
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
