#!/usr/bin/env python3
"""Publie UN ordre StringTime, une seule fois, quand son abonné est découvert (D29).

POURQUOI : la CLI `ros2 topic pub -t 10 -r 2` (dix envois répétés) se perdait à la découverte
quand le processus mourait trop tôt, et la répétition masquait les défauts d'idempotence des
nœuds. Ici : un nœud rclpy, on attend `get_subscription_count() >= 1` (délai borné), PUIS que ce
compte ne bouge plus pendant CALME_S, on publie UNE fois, on attend l'accusé de réception (reliable).
Le calme : un topic a souvent PLUSIEURS abonnés (`route` : route_driver ET le régisseur, qui
écoute les ON/OFF de David) ; publier au premier découvert perdait l'ordre pour les suivants,
l'accusé n'attendant que les lecteurs déjà appariés (vécu le 14/12 : `route on` lu par le seul
régisseur, route_driver jamais allumé, Didier à x = 0 pendant toute l'épreuve chantiers). Échec EXPLICITE (stderr, code 1) si
personne n'écoute ou si l'ordre n'est pas acquitté : le banc est faux, pas Didier.
Chaque envoi DIT qui l'a reçu (T124, une ligne sur stdout : les nœuds abonnés au moment de
l'envoi). Et le calme ne suffit pas : le pont web est abonné à ces topics lui aussi, il est
parfois découvert seul plus de CALME_S avant les autres (vu le 16/12 : « off » sur `route` reçu
par le seul pont web ; le 15/12, un « start » acquitté jamais arrivé au régisseur). L'ordre
attend donc ses DESTINATAIRES par leur nom, puis le calme ; un destinataire absent au bout du
délai est un échec explicite.

Usage : publier_ordre.py <namespace /didier> <topic relatif> <msg> [délai s, défaut 10]
Monté dans le conteneur `monde` (/home/ros2_ws/publier_ordre.py), appelé par P() des épreuves
validate-rehearsal-chantiers.sh et validate-rehearsal-faults.sh.
"""
import sys
import time

from rclpy.duration import Duration

ACCUSE_S = 3.0   # attente de l'accusé de réception après l'envoi
CALME_S = 1.5    # compte d'abonnés inchangé aussi longtemps avant d'envoyer (découverte DDS ≈ 1 s)


def attendre(condition, delai, pas=0.05):
    """Vrai dès que `condition()` l'est, faux passé `delai` secondes."""
    fin = time.monotonic() + delai
    while not condition():
        if time.monotonic() >= fin:
            return False
        time.sleep(pas)
    return True


def compte_stable(pub, calme, fin, pas=0.05):
    """Attend que le compte d'abonnés reste le même `calme` secondes (borné par `fin`, horloge
    monotone) : les abonnés encore en découverte reçoivent l'ordre eux aussi."""
    vu, depuis = pub.get_subscription_count(), time.monotonic()
    while time.monotonic() - depuis < calme and time.monotonic() < fin:
        time.sleep(pas)
        n = pub.get_subscription_count()
        if n != vu:
            vu, depuis = n, time.monotonic()


# Nœuds qui DOIVENT recevoir l'ordre, par topic relatif (T124). Topic absent : aucun nom exigé.
DESTINATAIRES = {
    "route": ("route_driver", "director"),
    "route_speed": ("route_driver", "director"),
    "rehearsal/cmd": ("director",),
    "rehearsal/chat_move": ("jeu_node",),
    # T128 (17/12) : les phrases et le bouton GO de la séance synthétique ; sans nom exigé, le pont
    # web acquittait seul, et « go » et « tourne à gauche » n'arrivaient jamais à la tête.
    "chat_text": ("chat",),
    "jeu/console": ("jeu_node",),
}


def manquants(noms, attendus):
    """Destinataires attendus dont aucun abonné ne porte le nom (`noms` : ceux d'abonnes())."""
    return [a for a in attendus if not any(n.rsplit("/", 1)[-1] == a for n in noms)]


def publier(pub, msg, delai, message, calme=CALME_S, absents=lambda: []):
    """Attend un abonné, puis les destinataires (`absents()` vide), puis que le compte d'abonnés
    se stabilise, et publie une fois. Rend None si tout va bien, sinon la raison de l'échec."""
    debut = time.monotonic()
    if not attendre(lambda: pub.get_subscription_count() >= 1, delai):
        return f"aucun abonné sur {pub.topic_name} après {delai:g} s"
    if not attendre(lambda: not absents(), max(0.0, debut + delai - time.monotonic())):
        return f"destinataire absent sur {pub.topic_name} après {delai:g} s : {', '.join(absents())}"
    compte_stable(pub, calme, debut + delai + calme)
    pub.publish(message)
    if not pub.wait_for_all_acked(Duration(seconds=ACCUSE_S)):
        return f"ordre « {msg} » non acquitté sur {pub.topic_name} après {ACCUSE_S:g} s"
    return None


def abonnes(noeud, sujet):
    """Noms complets, triés, des nœuds abonnés à `sujet` (graphe ROS vu par `noeud`)."""
    return sorted(f"{i.node_namespace.rstrip('/')}/{i.node_name}"
                  for i in noeud.get_subscriptions_info_by_topic(sujet))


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
        raison = publier(pub, msg, delai, StringTime(msg=msg, time=0, anim=False),
                         absents=lambda: manquants(abonnes(noeud, pub.topic_name),
                                                   DESTINATAIRES.get(topic, ())))
        qui = abonnes(noeud, pub.topic_name)
    finally:
        noeud.destroy_node()
        rclpy.shutdown()
    if raison:
        print(f"publier_ordre : {raison}", file=sys.stderr)
        return 1
    print(f"  ordre « {msg} » sur {topic} : reçu par {', '.join(qui) or 'personne'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
