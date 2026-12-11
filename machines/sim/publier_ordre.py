#!/usr/bin/env python3
"""Publie UN ordre StringTime, une seule fois, quand son abonné est découvert (D29).

POURQUOI : la CLI `ros2 topic pub -t 10 -r 2` (dix envois répétés) se perdait à la découverte
quand le processus mourait trop tôt, et la répétition masquait les défauts d'idempotence des
nœuds. Ici : un nœud rclpy, on attend `get_subscription_count() >= 1` (délai borné), on publie
UNE fois, on attend l'accusé de réception (reliable). Échec EXPLICITE (stderr, code 1) si
personne n'écoute ou si l'ordre n'est pas acquitté : le banc est faux, pas Didier.

Usage : publier_ordre.py <namespace /didier> <topic relatif> <msg> [délai s, défaut 10]
Monté dans le conteneur `monde` (/home/ros2_ws/publier_ordre.py), appelé par P() des épreuves
validate-rehearsal-chantiers.sh et validate-rehearsal-faults.sh.
"""
import sys
import time

from rclpy.duration import Duration

ACCUSE_S = 3.0   # attente de l'accusé de réception après l'envoi


def attendre(condition, delai, pas=0.05):
    """Vrai dès que `condition()` l'est, faux passé `delai` secondes."""
    fin = time.monotonic() + delai
    while not condition():
        if time.monotonic() >= fin:
            return False
        time.sleep(pas)
    return True


def publier(pub, msg, delai, message):
    """Attend un abonné puis publie une fois. Rend None si tout va bien, sinon la raison de l'échec."""
    if not attendre(lambda: pub.get_subscription_count() >= 1, delai):
        return f"aucun abonné sur {pub.topic_name} après {delai:g} s"
    pub.publish(message)
    if not pub.wait_for_all_acked(Duration(seconds=ACCUSE_S)):
        return f"ordre « {msg} » non acquitté sur {pub.topic_name} après {ACCUSE_S:g} s"
    return None


def main(argv):
    if len(argv) not in (4, 5):
        print(__doc__.split("Usage : ")[1].split("\n")[0], file=sys.stderr)
        return 2
    ns, topic, msg = argv[1], argv[2], argv[3]
    delai = float(argv[4]) if len(argv) == 5 else 10.0
    import rclpy
    from theatre_interfaces.msg import StringTime
    rclpy.init()
    noeud = rclpy.create_node("publier_ordre")
    try:
        pub = noeud.create_publisher(StringTime, f"{ns}/{topic}", 10)
        raison = publier(pub, msg, delai, StringTime(msg=msg, time=0, anim=False))
    finally:
        noeud.destroy_node()
        rclpy.shutdown()
    if raison:
        print(f"publier_ordre : {raison}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
