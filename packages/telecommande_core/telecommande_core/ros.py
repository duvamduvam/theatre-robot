"""La plomberie ROS de la télécommande vers les topics du ROBOT (spec L4 décisions 8 à 14) : un
éditeur (`publier`) et des abonnements latchés. Aucune règle : le nœud (noeud.py) l'appelle, la
logique (logique.py) décide. rclpy et les messages sont importés À L'APPEL (le module s'importe
sur le PC).

Codec StringTime : `theatre_contrats.stringtime.encode` (msg = JSON de la valeur nue, `time` = la
durée en ms) ; le battement est un `std_msgs/Empty`, best effort profondeur 1 (contrat de
topics.SUPERVISEUR_BATTEMENT, lu par didier_corps_sur) ; `cmd_vel_remote` est un
`geometry_msgs/Twist` (valeur = (linéaire x en m/s, angulaire z en rad/s)), fiable profondeur 10.
"""
from theatre_contrats import stringtime

from telecommande_core import contrat


def editeur(ros):
    """`publier(topic, valeur, duree_ms=0)` pour les topics de contrat.PUBLIES."""
    from geometry_msgs.msg import Twist
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from std_msgs.msg import Empty
    from theatre_contrats import qos
    from theatre_interfaces.msg import StringTime

    publieurs = {t: ros.create_publisher(StringTime, t, qos.volatile(10))
                 for t in contrat.PUBLIES if t not in (contrat.BATTEMENT, contrat.CMD_VEL_REMOTE)}
    publieurs[contrat.BATTEMENT] = ros.create_publisher(
        Empty, contrat.BATTEMENT, QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
    publieurs[contrat.CMD_VEL_REMOTE] = ros.create_publisher(Twist, contrat.CMD_VEL_REMOTE, qos.volatile(10))

    def twist(valeur, duree_ms):
        message = Twist()
        message.linear.x, message.angular.z = float(valeur[0]), float(valeur[1])
        return message
    fabriques = {contrat.BATTEMENT: lambda valeur, duree_ms: Empty(), contrat.CMD_VEL_REMOTE: twist}

    def publier(topic, valeur, duree_ms=0):
        fabrique = fabriques.get(topic, lambda v, d: stringtime.encode(v, d, msg_type=StringTime))
        publieurs[topic].publish(fabrique(valeur, duree_ms))
    return publier


def lire(ros, rappels, horloge_ms):
    """Abonne chaque `rappel(texte du msg, t_ms)` à son topic latché (qos.latched() des DEUX côtés)."""
    from theatre_contrats import qos
    from theatre_interfaces.msg import StringTime

    for topic, rappel in rappels.items():
        ros.create_subscription(StringTime, topic,
                                lambda msg, r=rappel: r(msg.msg, horloge_ms()), qos.latched())
