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

MODE FLUX (T129, 17/12) : `publier_ordre.py --flux <namespace> [délai s]` reste ouvert et lit sur
stdin UN ordre JSON par ligne, {"topic": "chat_text", "msg": "<texte envoyé>"} ; il répond UNE ligne
JSON par ordre, {"ok": true, "qui": [abonnés]} ou {"erreur": "..."} (première ligne : {"pret": true}).
Même garde (destinataires nommés, accusé de réception) ; la découverte et le calme ne se paient
qu'au PREMIER ordre de chaque topic, les suivants partent dès l'accusé (séance synthétique : 3 à 8 s
par phrase avant, un processus neuf par ordre).
Il tient aussi la page scène ouverte : tant que stdin l'est, un battement {"presence": true} part sur
jeu/console à 2 Hz, comme la page ; sans lui le sélecteur éteint l'impro au bout de 3 s (28/12).

Usage : publier_ordre.py <namespace /didier> <topic relatif> <msg> [délai s, défaut 10]
         publier_ordre.py --flux <namespace /didier> [délai s, défaut 10]
Monté dans le conteneur `monde` (/home/ros2_ws/publier_ordre.py), appelé par P() des épreuves
validate-rehearsal-chantiers.sh et validate-rehearsal-faults.sh.
"""
import sys
import threading
import time

from rclpy.duration import Duration

ACCUSE_S = 3.0   # attente de l'accusé de réception après l'envoi
PRESENCE_S = 0.5   # battement de la page scène (scene_jeu.js), en mode flux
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


class Flux:
    """Un éditeur gardé par topic : le premier ordre d'un topic paie découverte et calme, les
    suivants non. `creer(topic)` -> éditeur, `message(msg)` -> message ROS, `qui(topic)` -> noms
    des abonnés (graphe vu maintenant)."""

    def __init__(self, creer, message, qui, delai=10.0):
        self.creer, self.message, self.qui, self.delai = creer, message, qui, delai
        self.pubs = {}

    def envoyer(self, topic, msg):
        """Rend la réponse JSON-able : {"ok": True, "qui": [...]} ou {"erreur": raison}."""
        premier = topic not in self.pubs
        if premier:
            self.pubs[topic] = self.creer(topic)
        pub = self.pubs[topic]
        raison = publier(pub, msg, self.delai, self.message(msg), calme=CALME_S if premier else 0.0,
                         absents=lambda: manquants(self.qui(topic), DESTINATAIRES.get(topic, ())))
        return {"erreur": raison} if raison else {"ok": True, "qui": self.qui(topic)}


def servir(lignes, flux, sortie):
    """Boucle du mode flux : une ligne d'ordre JSON en entrée, une ligne de réponse en sortie."""
    import json
    for ligne in lignes:
        if not ligne.strip():
            continue
        try:
            ordre = json.loads(ligne)
            reponse = flux.envoyer(ordre["topic"], ordre["msg"])
        except (ValueError, KeyError, TypeError) as e:
            reponse = {"erreur": f"ordre illisible : {e!r}"}
        sortie.write(json.dumps(reponse, ensure_ascii=False) + "\n")
        sortie.flush()


def battre(emettre, fini, periode=PRESENCE_S):
    """`emettre()` tout de suite puis à chaque période, jusqu'à ce que `fini` (Event) soit posé."""
    while True:
        emettre()
        if fini.wait(periode):
            return


def main_flux(argv):
    if len(argv) not in (3, 4):
        print(__doc__.split("Usage : ")[1].split("\n")[1].strip(), file=sys.stderr)
        return 2
    ns = argv[2]
    delai = float(argv[3]) if len(argv) == 4 else 10.0
    import rclpy
    from theatre_interfaces.msg import StringTime
    rclpy.init()
    noeud = rclpy.create_node("publier_ordre_flux")
    page, fini = noeud.create_publisher(StringTime, f"{ns}/jeu/console", 10), threading.Event()
    # Un fil à part : la boucle des ordres bloque sur stdin et sur chaque accusé.
    presence = threading.Thread(target=battre, daemon=True, args=(
        lambda: page.publish(StringTime(msg='{"presence": true}', time=0, anim=False)), fini))
    presence.start()
    try:
        flux = Flux(lambda t: noeud.create_publisher(StringTime, f"{ns}/{t}", 10),
                    lambda m: StringTime(msg=m, time=0, anim=False),
                    lambda t: abonnes(noeud, f"{ns}/{t}"), delai)
        sys.stdout.write('{"pret": true}\n')
        sys.stdout.flush()
        servir(sys.stdin, flux, sys.stdout)
    finally:
        fini.set()
        presence.join()
        noeud.destroy_node()
        rclpy.shutdown()
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "--flux":
        return main_flux(argv)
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
