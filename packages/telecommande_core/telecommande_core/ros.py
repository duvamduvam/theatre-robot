"""La plomberie ROS de la télécommande vers les topics du ROBOT (spec L4 décisions 8 à 14) : un
éditeur (`publier`) et des abonnements latchés. Aucune règle : le nœud (noeud.py) l'appelle, la
logique (logique.py) décide. rclpy et les messages sont importés À L'APPEL (le module s'importe
sur le PC).

La liaison se lit sur `roues/battement` (`ecouter_battement`, L4d-1a). Codec StringTime : `theatre_contrats.stringtime.encode` (msg = JSON de la valeur nue, `time` = la
durée en ms) ; `cmd_vel_remote` est un `geometry_msgs/Twist` (valeur = (linéaire x en m/s, angulaire z en rad/s)), fiable
profondeur 1 (T307 : au retour du lien, la dernière consigne seule part, pas dix anciennes).
"""
from theatre_contrats import stringtime

from telecommande_core import contrat


def editeur(ros):
    """`publier(topic, valeur, duree_ms=0)` pour les topics de contrat.PUBLIES."""
    from geometry_msgs.msg import Twist
    from theatre_contrats import qos
    from theatre_interfaces.msg import StringTime

    publieurs = {t: ros.create_publisher(StringTime, t, qos.volatile(10))
                 for t in contrat.PUBLIES if t != contrat.CMD_VEL_REMOTE}
    publieurs[contrat.CMD_VEL_REMOTE] = ros.create_publisher(Twist, contrat.CMD_VEL_REMOTE, qos.volatile(1))

    def twist(valeur, duree_ms):
        message = Twist()
        message.linear.x, message.angular.z = float(valeur[0]), float(valeur[1])
        return message
    fabriques = {contrat.CMD_VEL_REMOTE: twist}

    def publier(topic, valeur, duree_ms=0):
        fabrique = fabriques.get(topic, lambda v, d: stringtime.encode(v, d, msg_type=StringTime))
        publieurs[topic].publish(fabrique(valeur, duree_ms))
    return publier


def ecouter_battement(ros, rappel, horloge_ms):
    """`rappel(t_ms)` à chaque `roues/battement` (std_msgs/Empty) : best effort, profondeur 1, la QoS
    de son éditeur (twist_deadman, didier_drive).

    `t_ms` est l'heure MONOTONE du TRAITEMENT du rappel, pas de la réception : rclpy ne donne l'heure
    de réception (MessageInfo) qu'en heure système, la logique compte en monotone. Un battement resté
    dans la file (un au plus : profondeur 1) compte donc comme frais quand il est traité. L'écart est
    borné par l'exécuteur : `rclpy.spin` à un seul fil (theatre_gabarit.noeud), le même que le tic —
    un exécuteur en retard retarde aussi la surveillance qui lirait la liaison."""
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from std_msgs.msg import Empty

    ros.create_subscription(Empty, contrat.ROUES_BATTEMENT, lambda msg: rappel(horloge_ms()),
                            QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))


def lire(ros, rappels, horloge_ms):
    """Abonne chaque `rappel(texte du msg, t_ms)` à son topic latché (qos.latched() des DEUX côtés)."""
    from theatre_contrats import qos
    from theatre_interfaces.msg import StringTime

    for topic, rappel in rappels.items():
        ros.create_subscription(StringTime, topic,
                                lambda msg, r=rappel: r(msg.msg, horloge_ms()), qos.latched())
