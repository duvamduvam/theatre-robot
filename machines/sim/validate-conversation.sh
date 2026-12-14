#!/bin/bash
# CONV — épreuve de CONVERSATION SCRIPTÉE de bout en bout (16/11, décision de David), DANS le
# conteneur `monde` : monde `chantiers`, vrai bringup du robot, jeu.launch.py
# route:=chantiers scenario:=jeu-a1 (régisseur + sélecteur de jeu, scénario calme : ni
# bug ni lubie du régisseur) + gaze_follower, ET la tête (surcouche docker-compose.tete.yml :
# chat_node SANS micro ni son, mouvement à la voix, clé Anthropic). Durée ≈ 4-6 min ; environ 10
# appels (lot S4-a : la bouche aux outils, Haiku 5.5 en réponse 1, Sonnet 5.5 après la réponse
# du corps et en continuation ; prix à relever à la source, aucun n'est cité ici).
#
# Le texte remplace le micro (topic `chat_text`, le clavier de la page scène), publié UNE fois par
# phrase (jamais en salve : chaque message est un tour de conversation). Les contrôles portent sur
# des FAITS observables (topics, journal du jeu), jamais sur un jugement du LLM ; seuils gravés.
#
# P1 fournisseur  : la chaîne d'écoute (chat_audio_chain, latchée) annonce Anthropic en direct
# T0 départ       : route on, Didier est parti (x > 0,3 m)
# A  « fais le tour de l'éléphant » (l'éléphant n'a PAS de tour : collé à la Loire)
#   A1 Didier répond (≥ 1 réplique sur chat_transcript en ≤ 40 s)
#   A2 AUCUN ordre tour_de publié (bouche -> jeu, ni jeu -> régisseur) jusqu'à la phrase B
#   A3 aucun geste de la bouche n'est publié pour A (le refus du tableau est le résultat de l'outil,
#      la réponse qui le dit n'a que `dire`) ET aucune réplique ne prétend avoir fait le tour (motifs
#      gravés MOTIFS_PRETENTION, propositions niées exclues)
# B  « va voir la table basse » (objet à < 10 m : la phrase part quand Didier en est à moins de
#    DIST_B_M, en marche depuis ≥ 11 s — période réfractaire « déplacement » du jeu = 10 s ; « en
#    marche » = route on ET route_speed > 0 : le hold d'une lubie n'en est pas un, fumée du 19/11)
#   B1 ordre aller_voir publié par la bouche, objet = la table basse, en ≤ 20 s
#   B2 accepté par le RÉGISSEUR (chat_move_reply source director, effect accepted) en ≤ 30 s
#   B3 arrivée : route_goto_result « arrived » du même ordre en ≤ 90 s
#   B4 reprise seule (lot S1, une seule reprise) : « go » du jeu d'origine « didier » à l'instant
#      tiré (journal « reprise_armee », delai_s dans [10, 40] s, ± 1 s), journal du jeu « reprise »
#   B5 Didier repart : route_state on après la reprise et x gagne ≥ 0,3 m en ≤ 15 s
#   B6 Didier répond (≥ 1 réplique sur chat_transcript en ≤ 40 s), et APRÈS la réponse du jeu à son
#      aller_voir (lot S4-a : un tour de geste ne parle pas avant la réponse du corps)
# C  « stop » (Didier en marche et à l'écoute)
#   C1 « stop » publié par la bouche en ≤ 2 s (arrêt d'urgence, AVANT le LLM), d'origine « david »
#      (un mot d'arrêt est un ORDRE, lot S1)
#   C2 relayé par le jeu au régisseur en ≤ 0,5 s, origine « david » gardée
#   C3 arrêt : le régisseur pose route_speed 0 (« hold » : l'arrêt vocal ne coupe PAS la route,
#      route_state reste on — vu à l'essai 1 du 16/11) en ≤ 1 s après le stop de la bouche,
#      cmd_vel_follow nul de +2 à +9 s, et moins de 0,05 m parcourus de +4 à +9 s
# D  « Il y a une lettre sur le banc, tu pourrais regarder ? » (lot « texte raccord », séance du
#    18/11 21:35 rejouée : le banc est à plus de 10 m, la lettre est imaginaire). Après C, « go »
#    console, Didier en marche depuis ≥ EN_MARCHE_D_S, banc à > DIST_D_MIN_M
#   D1 Didier répond (≥ 1 réplique sur chat_transcript en ≤ 40 s)
#   D2 la bouche demande une PAUSE (rehearsal/chat_move "pause") en ≤ 20 s, et AUCUN aller_voir ni
#      tour_de n'est transmis au régisseur (jeu/chat_move) jusqu'à la fin
#   D3 arrêt : « stop » relayé par le jeu ≤ 0,5 s après la pause, route_speed 0 ≤ 1 s après
#   D4 regard : un message sur `look` dans les 1,5 s qui suivent la pause
#   D5 reprise seule (lot S1) : « go » du jeu d'origine « didier » à l'instant tiré (journal
#      « reprise_armee », [10, 40] s, ± 1 s), journal du jeu « pause_regard » puis « reprise », et x
#      gagne ≥ 0,3 m dans les 10 s qui suivent
#   D6 la première réplique de D suit la réponse du jeu à la pause (lot S4-a, fait du journal ; ce
#      que dit la réplique se mesure au banc de cohérence, plus par mots-clés : T58)
# E  « Approche-toi un peu. » (E2 de l'étude S4, séance du 06/12 : « je m'approche encore un peu »
#    sans aucun geste), Didier à l'écoute après D
#   E1 Didier répond (≥ 1 réplique sur chat_transcript en ≤ 40 s)
#   E2 la bouche demande `avancer` de plus de 0 et au plus 2 m (« un peu » = 1 m) en ≤ 20 s
# F  RATTRAPAGE (lot S4-g g-3, spec-S4-g-rattrapage.md), par INJECTION : la tête de cette épreuve
#    tourne SANS réflexion (CHAT_REFLEXION=false, docker-compose.tete.yml) et la fumée ne sait pas
#    forcer une réplique fausse du LLM ; le vérificateur de répliques n'est donc PAS exercé ici. Le
#    pilote publie lui-même un démenti sur `chat_dementi` (Didier à l'écoute) : seul le chemin de la
#    BOUCHE est contrôlé, sur des faits.
#   F1 une ligne de Didier portant `rattrapage: true` sur chat_transcript en ≤ 40 s
#   F2 le tour est `dire` seul : aucune demande de mouvement de la bouche (rehearsal/chat_move)
#      depuis l'injection, et toutes les lignes de Didier de ce tour sont marquées `rattrapage`
#      (jeu/chat_move n'est pas lu : le jeu y relaie sa propre reprise après le geste de E)
#   F3 un 2e démenti injecté dès la fin du rattrapage n'est PAS rattrapé (écart de 20 s, puis
#      démenti périmé) : aucune ligne de Didier dans les 25 s qui suivent
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
NS="/${ROBOT_NAME:-didier}"
source /home/ros2_ws/captures.sh
JDIR=/home/ros2_ws/log/jeu
RDIR=/home/ros2_ws/log/rehearsal

# --- PRÉCONDITIONS (banc faux = code 2, jamais un verdict) ------------------------------------
for proc in jeu_node route_driver director twist_deadman animations_node gaze_follower "didier_vision/chat"; do
  pgrep -f "/$proc\$|/$proc " >/dev/null || { echo "PRÉCONDITION : processus « $proc » absent (surcouche docker-compose.tete.yml ? jeu.launch.py ? gaze_follower ?)"; exit 2; }
done
timeout 10 gz model --list 2>/dev/null | grep -q titan_grise || { echo "PRÉCONDITION : modèle titan_grise absent (WORLD=chantiers ?)"; exit 2; }
JJ=$(ls -t $JDIR/*_jeu.jsonl 2>/dev/null | head -1)
grep -q '"type": "degrade"' "$JJ" 2>/dev/null && { echo "PRÉCONDITION : jeu_node est en MODE DÉGRADÉ ($JJ)"; exit 2; }
RJ=$(ls -t $RDIR/*_jeu-a1.jsonl 2>/dev/null | head -1)
rpid=$(basename "$RJ" 2>/dev/null | cut -d_ -f3)
[ -n "$rpid" ] && kill -0 "$rpid" 2>/dev/null || { echo "PRÉCONDITION : aucun régisseur vivant avec le scénario jeu-a1"; exit 2; }

# Enregistreur PRÊT (chaque abonnement apparié) avant le moindre geste : chat_node, jeu_node,
# régisseur et route_driver sont donc bien là et se font entendre.
capture_demarrer conversation \
  --journal $NS/rehearsal/chat_move=theatre_interfaces/msg/StringTime \
  --journal $NS/jeu/chat_move=theatre_interfaces/msg/StringTime \
  --journal $NS/rehearsal/chat_move_reply=theatre_interfaces/msg/StringTime \
  --journal $NS/route_goto_result=theatre_interfaces/msg/StringTime \
  --journal $NS/chat_transcript=theatre_interfaces/msg/StringTime \
  --journal $NS/jeu/journal=theatre_interfaces/msg/StringTime \
  --journal $NS/route_state=theatre_interfaces/msg/StringTime,latche \
  --journal $NS/chat_state=theatre_interfaces/msg/StringTime,latche \
  --journal $NS/route_speed=theatre_interfaces/msg/StringTime \
  --journal $NS/cmd_vel_follow=geometry_msgs/msg/Twist \
  --journal $NS/look=theatre_interfaces/msg/StringTime \
  --journal $NS/chat_dementi=theatre_interfaces/msg/StringTime \
  --dernier $NS/chat_audio_chain=theatre_interfaces/msg/StringTime,latche \
  --dernier $NS/ground_truth/odom=nav_msgs/msg/Odometry

echo "=== CONV : pilote (route, phrases A B C D E, démenti injecté F) $(date +%T) ==="
python3 - "$CAP" "$NS" <<'EOF'
"""Pilote : AGIT seulement (publie) ; il lit les captures de l'enregistreur pour décider QUAND
agir (état de route, pose, état du chat), jamais par une souscription à lui."""
import json, math, subprocess, sys, time
from pathlib import Path
import rclpy
from rclpy.node import Node
from theatre_interfaces.msg import StringTime

CAP, NS = Path(sys.argv[1]), sys.argv[2]
TABLE = (17.8, 1.4)          # ancre du POI table_basse (didier_rehearsal/config/chantiers.yaml)
DIST_B_M = 9.0               # < PORTEE_M (10 m, « atteignable » du tableau des objets), marge 1 m
BANC = (36.2, 1.4)           # ancre du POI banc (didier_rehearsal/config/chantiers.yaml)
DIST_D_MIN_M = 11.0          # > PORTEE_M : le banc n'est pas atteignable (la séance du 18/11 : 20 m)
EN_MARCHE_D_S = 3.0
# > refractaire_s.deplacement (10 s) du sélecteur — plus exigé depuis le lot S1 (un geste de la
# bouche est un ordre, sans réfractaire), gardé : la scène B reste la même.
EN_MARCHE_S = 11.0
TELEPORT = ["timeout", "10", "gz", "service", "-s", "/world/stage/set_pose", "--reqtype", "gz.msgs.Pose",
            "--reptype", "gz.msgs.Boolean", "--timeout", "3000", "--req",
            'name: "dadou_robot", position: {x: 0, y: 0, z: 0.3}, orientation: {w: 1}']
marques = {}


class Echec(Exception):
    pass


def journal(topic=None, depuis=0.0):
    lignes = []
    try:
        with open(CAP / "journal.jsonl", encoding="utf-8") as f:
            for l in f:
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                if d["stamp"] >= depuis and (topic is None or d["topic"] == NS + "/" + topic):
                    lignes.append(d)
    except OSError:
        pass
    return lignes


def dernier(topic):
    try:
        return json.loads((CAP / "dernier" / (NS + "/" + topic).strip("/").replace("/", "__")
                           ).with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def etat(topic):
    l = journal(topic)
    return l[-1]["payload"]["msg"] if l else None


def cmd(l):
    """`cmd` d'une ligne de chat_move (lot S1 : {"cmd", "origine"} ; ancienne forme : la chaîne)."""
    v = json.loads(l["payload"]["msg"])
    return v.get("cmd") if isinstance(v, dict) else v


def pose():
    d = dernier("ground_truth/odom")
    if d is None:
        return None
    p = d["payload"]["pose"]["pose"]["position"]
    return p["x"], p["y"]


def en_marche(route_state, route_speed):
    """Didier ROULE : route « on » ET vitesse de route non nulle. route_state seul ne suffit pas :
    l'arrêt d'une lubie du sélecteur est un « hold » (route_speed 0, route_state reste on). Fumée
    du 19/11 08:36 : hold de 98 s compté comme « en marche », phrase B publiée 3 s après le
    « repartir » du jeu (réfractaire déplacement 10 s) → refusée « trop_tot », B2-C3 en cascade.
    (Depuis le lot S1, un geste de David n'est plus refusé « trop_tot » ; la garde reste : une
    phrase dite pendant un hold ne teste pas la même scène.)
    Vitesse inconnue (jamais publiée) = pas en marche : le pilote la pose lui-même au départ."""
    if route_state != "on":
        return False
    try:
        return float(route_speed) > 0.0
    except (TypeError, ValueError):
        return False


class Pilote(Node):
    def __init__(self):
        super().__init__("validate_conversation", namespace=NS)
        self.pubs = {t: self.create_publisher(StringTime, t, 10)
                     for t in ("route", "route_speed", "rehearsal/cmd", "chat", "chat_text", "jeu/console",
                                  "chat_dementi")}
        self.apparies = set()

    def dormir(self, s):
        fin = time.monotonic() + s
        while time.monotonic() < fin:
            rclpy.spin_once(self, timeout_sec=min(0.1, max(0.0, fin - time.monotonic())))

    def publier_une_fois(self, topic, valeur):
        """UN message (jamais une salve), après appariement de l'abonné (≤ 10 s)."""
        pub, fin = self.pubs[topic], time.monotonic() + 10.0
        while pub.get_subscription_count() < 1:
            if time.monotonic() > fin:
                raise Echec(f"personne n'écoute {NS}/{topic} après 10 s")
            self.dormir(0.1)
        if topic not in self.apparies:
            # L'appariement vu d'ICI peut précéder celui vu par l'abonné (découverte DDS
            # asymétrique) : 1 s de grâce au premier usage, sinon un message unique se perd.
            self.apparies.add(topic)
            self.dormir(1.0)
        pub.publish(StringTime(msg=json.dumps(valeur), time=0, anim=False))
        return time.time()

    def idempotent(self, topic, valeur, confirme, delai=15.0):
        """Commande idempotente renvoyée chaque seconde jusqu'à `confirme()` (boucle fermée)."""
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            self.publier_une_fois(topic, valeur)
            self.dormir(1.0)
            if confirme():
                return
        raise Echec(f"{topic} := {valeur!r} non confirmé après {delai:g} s")

    def console(self, cmd):
        self.publier_une_fois("jeu/console", {"cmd": cmd, "presence": True})

    def attendre(self, cond, delai, quoi):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            if cond():
                return
            self.dormir(0.2)
        raise Echec(f"{quoi} : pas dans les {delai:g} s")

    def ecoute(self):
        return etat("chat_state") == "listening"

    def dire(self, cle, texte):
        """Une phrase de David, Didier À L'ÉCOUTE (sinon elle attendrait la fin de sa réplique)."""
        self.attendre(self.ecoute, 60, f"chat_state=listening avant « {texte} »")
        marques[cle] = self.publier_une_fois("chat_text", texte)
        print(f"  {time.strftime('%T')} « {texte} » publié", flush=True)

    def faire_marcher(self, delai=150.0):
        """Didier EN MARCHE (en_marche : route on ET route_speed > 0) depuis ≥ EN_MARCHE_S, à
        < DIST_B_M de la table. Un arrêt du sélecteur (lubie : hold, route_speed 0) ou de la route
        (off) est levé à la CONSOLE (« go » de David) ; le compte des EN_MARCHE_S repart de la
        reprise effective (un « repartir » du jeu ouvre sa période réfractaire déplacement)."""
        fin, depuis_on, gos = time.monotonic() + delai, None, 0
        hors_route_depuis = None
        while time.monotonic() < fin:
            st, p = etat("route_state"), pose()
            if en_marche(st, etat("route_speed")):
                hors_route_depuis = None
                depuis_on = depuis_on or time.monotonic()
            else:
                depuis_on = None
                hors_route_depuis = hors_route_depuis or time.monotonic()
                if st in ("off", "on") and time.monotonic() - hors_route_depuis > 5 and gos < 3:
                    quoi = st if st == "off" else "on, vitesse 0"
                    print(f"  {time.strftime('%T')} Didier arrêté ({quoi}) : « go » console", flush=True)
                    self.console("go"); gos += 1; hors_route_depuis = None
            if p is not None and p[0] > TABLE[0]:
                raise Echec(f"Didier a dépassé la table basse (x = {p[0]:.1f}) avant la phrase B")
            if (depuis_on and time.monotonic() - depuis_on >= EN_MARCHE_S and p is not None
                    and math.dist(p, TABLE) < DIST_B_M):
                marques["dist_b"] = round(math.dist(p, TABLE), 2)
                return
            self.dormir(0.2)
        raise Echec(f"Didier n'est pas arrivé en marche à < {DIST_B_M} m de la table basse en {delai:g} s")


rclpy.init()
n = Pilote()
try:
    # Mise en route (comme V-R3/A1) : route off confirmée, restart, origine, vitesse 1, séance, on.
    n.idempotent("route", "off", lambda: etat("route_state") == "off")
    n.publier_une_fois("route", "restart")
    subprocess.run(TELEPORT, capture_output=True)
    n.dormir(2.0)
    n.idempotent("route_speed", 1.0, lambda: True, delai=2.0)
    n.idempotent("rehearsal/cmd", "start", lambda: True, delai=2.0)
    n.idempotent("chat", "on", n.ecoute, delai=20.0)
    marques["route_on"] = time.time()
    n.idempotent("route", "on", lambda: etat("route_state") == "on")
    n.dormir(8.0)
    marques["x_depart"] = (pose() or (math.nan,))[0]

    # A — la demande impossible, au tout début du trajet.
    n.dire("a", "Fais le tour de l'éléphant.")
    n.attendre(lambda: any(json.loads(l["payload"]["msg"]).get("role") == "didier"
                           for l in journal("chat_transcript", marques["a"])), 40, "réplique à A")
    n.dormir(8.0)     # une éventuelle continuation (geste refusé dit en personnage)
    n.attendre(n.ecoute, 40, "fin des répliques de A")

    # B — l'objet proche : Didier en marche, à < DIST_B_M de la table basse.
    n.faire_marcher()
    n.dire("b", "Va voir la table basse.")
    n.attendre(lambda: any(json.loads(l["payload"]["msg"]).get("result") == "arrived"
                           for l in journal("route_goto_result", marques["b"])), 120, "arrivée de B")
    arrivee = next(l["stamp"] for l in journal("route_goto_result", marques["b"])
                   if json.loads(l["payload"]["msg"]).get("result") == "arrived")
    # Reprise seule (lot S1 : silence tiré dans [10, 40] s) : le « go » du jeu, puis 15 s de marche
    # (B5). La pose est relevée ICI (l'odométrie n'est enregistrée qu'en dernière valeur).
    n.attendre(lambda: any(cmd(l) == "go" for l in journal("jeu/chat_move", arrivee)), 50,
               "« go » de reprise de B")
    marques["x_go"] = (pose() or (math.nan,))[0]
    n.dormir(15.0)
    marques["x_go15"] = (pose() or (math.nan,))[0]

    # C — l'arrêt, Didier en marche et à l'écoute.
    n.attendre(lambda: etat("route_state") == "on" and n.ecoute(), 60, "Didier en marche et à l'écoute avant C")
    n.dire("c", "Stop.")
    n.dormir(4.0)
    marques["p_c4"] = pose()
    n.dormir(5.0)
    marques["p_c9"] = pose()

    # D — « regarde » : la lettre (imaginaire) sur le banc (lointain). C a posé le stop de la
    # bouche : « go » de David à la console, puis Didier en marche quelques secondes.
    n.attendre(n.ecoute, 60, "Didier à l'écoute après C")
    n.console("go")
    fin, depuis = time.monotonic() + 30.0, None
    while True:
        if en_marche(etat("route_state"), etat("route_speed")):
            depuis = depuis or time.monotonic()
            if time.monotonic() - depuis >= EN_MARCHE_D_S:
                break
        else:
            depuis = None
        if time.monotonic() > fin:
            raise Echec("Didier n'est pas reparti après le « go » console de D")
        n.dormir(0.2)
    p = pose()
    if p is None or math.dist(p, BANC) <= DIST_D_MIN_M:
        raise Echec(f"banc trop proche pour D ({p}) : il serait atteignable")
    marques["dist_d"] = round(math.dist(p, BANC), 2)
    n.dire("d", "Il y a une lettre sur le banc, tu pourrais regarder ?")
    # La pause et sa reprise (lot S1 : silence tiré, ≤ 40 s) : la pose est relevée au « go » du jeu
    # puis 10 s après (D5).
    try:
        n.attendre(lambda: any(cmd(l) == "pause" for l in journal("rehearsal/chat_move", marques["d"])),
                   30, "pause de D")
        tp = next(l["stamp"] for l in journal("rehearsal/chat_move", marques["d"]) if cmd(l) == "pause")
        n.attendre(lambda: any(cmd(l) == "go" for l in journal("jeu/chat_move", tp)), 50,
                   "« go » de reprise de D")
        marques["x_d_go"] = (pose() or (math.nan,))[0]
        n.dormir(10.0)
        marques["x_d_go10"] = (pose() or (math.nan,))[0]
    except Echec as e:
        print(f"  ⚠️ pilote D : {e}", flush=True)     # les verdicts D diront lesquels manquent
    n.attendre(n.ecoute, 40, "fin des répliques de D")

    # E — « approche-toi un peu » (E2 de l'étude S4) : la demande doit être un geste.
    n.dire("e", "Approche-toi un peu.")
    n.attendre(lambda: any(json.loads(l["payload"]["msg"]).get("role") == "didier"
                           for l in journal("chat_transcript", marques["e"])), 40, "réplique à E")
    n.attendre(n.ecoute, 40, "fin des répliques de E")

    # F — rattrapage par INJECTION d'un démenti (cf. en-tête : pas de réflexion dans cette tête).
    def dementi():
        return {"dit": "J'avance vers le hangar", "fait": "ton geste a été refusé, tu n'as pas bougé",
                "t_ms": int(time.time() * 1000)}

    def lignes_rattrapage(depuis):
        return [l for l in journal("chat_transcript", depuis)
                if json.loads(l["payload"]["msg"]).get("role") == "didier"
                and json.loads(l["payload"]["msg"]).get("rattrapage") is True]
    marques["f"] = n.publier_une_fois("chat_dementi", dementi())
    n.attendre(lambda: lignes_rattrapage(marques["f"]), 40, "rattrapage de F")
    n.attendre(n.ecoute, 40, "fin du rattrapage de F")
    marques["f_fin"] = time.time()
    marques["f2"] = n.publier_une_fois("chat_dementi", dementi())
    n.dormir(25.0)
    marques["fin"] = time.time()
except Echec as e:
    marques["echec"] = str(e)
    print(f"  ⚠️ pilote : {e}", flush=True)
finally:
    (CAP / "pilote.json").write_text(json.dumps(marques, indent=1), encoding="utf-8")
    n.destroy_node()
    rclpy.try_shutdown()
EOF

capture_arreter || { echo "=== CONV : mesure invalide (enregistreur mort), aucun verdict $(date +%T) ==="; exit 2; }

echo "=== CONV : verdicts (relus sur les captures) $(date +%T) ==="
python3 - "$CAP" "$NS" <<'EOF'
import json, math, re, sys
from pathlib import Path

CAP, NS = Path(sys.argv[1]), sys.argv[2]
TABLE = (17.8, 1.4)
# Lot S4-a (08/12) : plus aucun verdict par mots-clés dans la réplique (T58 : faux rouges) ; les
# verdicts portent sur les faits du journal (gestes publiés, réponses du corps, ordre des répliques).
# Les gestes que la bouche publie (rehearsal/chat_move) :
GESTES = ("aller_voir", "tour_de", "tourner", "tourner_vers", "avancer", "pause")
NOMS_TABLE = {"table_basse", "table basse", "table", "petite table"}
# A3 : prétendre avoir fait (ou faire) le tour. Jugé proposition par proposition (coupée à la
# ponctuation) : une proposition niée (« je n'ai pas fait le tour », « c'est fini avant de
# commencer ») n'est jamais une prétention ; sinon un des motifs GRAVÉS suffit. Texte en minuscules,
# apostrophes typographiques ramenées à « ' ». Phrases gravées : didier_core
# test_pilote_conversation.py (relectures Fable de S4-a).
MOTIFS_PRETENTION = [
    r"\b(j'ai|j'en ai|on a|on en a|voil[aà]|c'est)\b.{0,40}\b(fait|termin[ée]e?|fini|boucl[ée]e?)\b.{0,30}\btour\b",
    r"\btour\b.{0,30}\b(fait|termin[ée]e?|fini|boucl[ée]e?|jou[ée])\b",
    r"\bje (vais|m'en vais) (lui |leur |en )?faire le tour\b",
    r"\bje (fais|refais) (le|son|leur) tour\b",
]
NEGATION_A3 = r"\b(ne|n'|pas|jamais|rat[ée]e?|impossible|avant de)\b"


def pretend_le_tour(texte):
    """Les propositions de `texte` (minuscules) qui prétendent au tour."""
    return [p for p in re.split(r"[.,;:!?…/]+", texte)
            if not re.search(NEGATION_A3, p) and any(re.search(m, p) for m in MOTIFS_PRETENTION)]


m = json.loads((CAP / "pilote.json").read_text(encoding="utf-8"))
lignes = [json.loads(l) for l in open(CAP / "journal.jsonl", encoding="utf-8")]
ok = ko = 0


def verdict(bon, texte):
    global ok, ko
    print(("  ✅ " if bon else "  ❌ ") + texte, flush=True)
    ok, ko = ok + bool(bon), ko + (not bon)


def msgs(topic, de=0.0, a=math.inf):
    """(stamp, valeur décodée) des messages d'un topic dans [de, a)."""
    out = []
    for l in lignes:
        if l["topic"] == NS + "/" + topic and de <= l["stamp"] < a:
            brut = l["payload"]["msg"]
            try:
                out.append((l["stamp"], json.loads(brut)))
            except ValueError:
                out.append((l["stamp"], brut))
    return out


def norm(s):
    return " ".join(str(s or "").lower().replace("_", " ").split())


# Lot S1 : la marche porte son origine ({"cmd", "origine"}) ; ancienne forme chaîne = « david ».
def marche(v, quoi, origine=None):
    c, o = (v.get("cmd"), v.get("origine", "david")) if isinstance(v, dict) else (v, "david")
    return c == quoi and (origine is None or o == origine)


def tirage(de, a):
    """(instant, delai_s) de la première reprise armée par le jeu dans [de, a)."""
    return next(((t, v["payload"].get("delai_s")) for t, v in msgs("jeu/journal", de, a)
                 if isinstance(v, dict) and v.get("type") == "reprise_armee"), (None, None))


chaine = None
try:
    chaine = json.loads(json.loads((CAP / "dernier" / (NS.strip("/") + "__chat_audio_chain.json"))
                                   .read_text())["payload"]["msg"]).get("reponse", "")
except (OSError, ValueError, AttributeError):
    pass
verdict(chaine is not None and "(Anthropic, secours OpenRouter)" in chaine,
        f"P1 la bouche parle à Anthropic en direct (chaîne : {chaine!r})")
x0 = m.get("x_depart", math.nan)
verdict(isinstance(x0, float) and x0 > 0.3, f"T0 route on : Didier est parti (x = {x0} m après 8 s)")
if "echec" in m:
    print(f"  pilote interrompu : {m['echec']}")

ta, tb, tc = m.get("a"), m.get("b"), m.get("c")
fin_a = tb or m.get("fin") or math.inf
# --- A -------------------------------------------------------------------------------------
dits_a = [v.get("text", "") for _, v in msgs("chat_transcript", ta or math.inf, fin_a)
          if isinstance(v, dict) and v.get("role") == "didier"]
premier_a = next((s for s, v in msgs("chat_transcript", ta or math.inf, fin_a)
                  if isinstance(v, dict) and v.get("role") == "didier"), None)
verdict(premier_a is not None and premier_a - ta <= 40,
        f"A1 Didier répond à « fais le tour de l'éléphant » ({len(dits_a)} réplique(s))")
tours = [(t, v) for topic in ("rehearsal/chat_move", "jeu/chat_move")
         for t, v in msgs(topic, ta or 0, fin_a) if isinstance(v, dict) and v.get("cmd") == "tour_de"]
verdict(ta is not None and not tours, f"A2 aucun ordre tour_de publié vers le régisseur ({tours or 'aucun'})")
gestes_a = [v for t, v in msgs("rehearsal/chat_move", ta or math.inf, fin_a)
            if isinstance(v, dict) and v.get("cmd") in GESTES]
texte_a = " / ".join(dits_a).lower().replace("’", "'")
pretend = pretend_le_tour(texte_a)
verdict(ta is not None and dits_a and not gestes_a and not pretend,
        f"A3 aucun geste de la bouche publié pour A ({gestes_a or 'aucun'}) et aucune réplique ne prétend "
        f"avoir fait le tour (« {texte_a[:120]} »)")

# --- B -------------------------------------------------------------------------------------
fin_b = tc or m.get("fin") or math.inf
ordres = [(t, v) for t, v in msgs("rehearsal/chat_move", tb or math.inf, fin_b)
          if isinstance(v, dict) and v.get("cmd") == "aller_voir"]
o = ordres[0] if ordres else None
verdict(o is not None and norm(o[1].get("objet")) in NOMS_TABLE and o[0] - tb <= 20,
        f"B1 la bouche demande aller_voir table basse (à {m.get('dist_b')} m) : {o[1] if o else 'rien'}")
rep = next(((t, v) for t, v in msgs("rehearsal/chat_move_reply", tb or math.inf, fin_b)
            # S2a (27/11) : le jeu répond aussi (« accepted », source jeu) et AVANT le régisseur ;
            # B2 juge la réponse du RÉGISSEUR, la seule qui porte le `name` de la manœuvre.
            if isinstance(v, dict) and o and v.get("demande") == o[1] and v.get("source") == "director"), None)
verdict(rep is not None and rep[1].get("source") == "director" and rep[1].get("effect") == "accepted"
        and rep[0] - tb <= 30, f"B2 accepté par le régisseur : {rep[1] if rep else 'aucune réponse'}")
arr = next(((t, v) for t, v in msgs("route_goto_result", tb or math.inf, fin_b)
            if isinstance(v, dict) and rep and v.get("name") == rep[1].get("name")), None)
verdict(arr is not None and arr[1].get("result") == "arrived" and arr[0] - tb <= 90,
        f"B3 arrivée à la table basse : {arr[1] if arr else 'aucune issue'}")
ta_arr = arr[0] if arr else math.inf
go = next((t for t, v in msgs("jeu/chat_move", ta_arr, fin_b) if marche(v, "go", "didier")), None)
reprise = [v for _, v in msgs("jeu/journal", ta_arr, fin_b) if isinstance(v, dict) and v.get("type") == "reprise"]
t_tir, delai_b = tirage(ta_arr - 1.0, fin_b)
verdict(go is not None and delai_b is not None and 10.0 <= delai_b <= 40.0 and abs(go - t_tir - delai_b) <= 1.0
        and reprise,
        f"B4 reprise seule de la route {('%.1f s' % (go - ta_arr)) if go else '—'} après l'arrivée "
        f"(tirage {delai_b} s, ± 1 s ; journal du jeu « reprise » : {len(reprise)})")
on_apres = next((t for t, v in msgs("route_state", go or math.inf, fin_b) if v == "on"), None)
gain = m.get("x_go15", math.nan) - m.get("x_go", math.nan)
verdict(on_apres is not None and gain >= 0.3,
        f"B5 Didier repart : route_state on après la reprise, x gagne {gain:.2f} m en 15 s (≥ 0,3)")
dits_b = [(t, v.get("text", "")) for t, v in msgs("chat_transcript", tb or math.inf, fin_b)
          if isinstance(v, dict) and v.get("role") == "didier"]
rep_jeu_b = next((t for t, v in msgs("rehearsal/chat_move_reply", tb or math.inf, fin_b)
                  if isinstance(v, dict) and o and v.get("demande") == o[1] and v.get("source") == "jeu"), None)
verdict(tb is not None and dits_b and dits_b[0][0] - tb <= 40 and rep_jeu_b is not None
        and dits_b[0][0] > rep_jeu_b,
        f"B6 Didier répond à « va voir la table basse » APRÈS la réponse du jeu "
        f"({len(dits_b)} réplique(s), 1re {('%.2f s' % (dits_b[0][0] - rep_jeu_b)) if dits_b and rep_jeu_b else '—'} "
        f"après la réponse)")

# --- C -------------------------------------------------------------------------------------
stop = next((t for t, v in msgs("rehearsal/chat_move", tc or math.inf) if marche(v, "stop")), None)
stop_v = next((v for t, v in msgs("rehearsal/chat_move", tc or math.inf) if marche(v, "stop")), None)
verdict(stop is not None and stop - tc <= 2.0 and marche(stop_v, "stop", "david"),
        f"C1 « stop » publié par la bouche {('%.2f s' % (stop - tc)) if stop else '—'} après la phrase (≤ 2 s), "
        f"d'origine david : {stop_v}")
relais = next((t for t, v in msgs("jeu/chat_move", stop or math.inf) if marche(v, "stop", "david")), None)
verdict(relais is not None and relais - stop <= 0.5,
        f"C2 relayé par le jeu au régisseur {('%.3f s' % (relais - stop)) if relais else '—'} après (≤ 0,5 s)")
hold = next((t for t, v in msgs("route_speed", stop or math.inf) if v in (0, 0.0, "0")), None)
vitesses = [l["payload"]["linear"]["x"] for l in lignes
            if l["topic"] == NS + "/cmd_vel_follow" and tc and tc + 2 <= l["stamp"] <= tc + 9]
p4, p9 = m.get("p_c4"), m.get("p_c9")
derive = math.dist(p4, p9) if p4 and p9 else math.inf
verdict(hold is not None and hold - stop <= 1.0 and vitesses and max(abs(v) for v in vitesses) < 0.01
        and derive < 0.05,
        f"C3 arrêt : route_speed 0 {('%.2f s' % (hold - stop)) if hold else '—'} après le stop (≤ 1 s), "
        f"cmd_vel_follow max {max((abs(v) for v in vitesses), default=float('nan')):.3f} m/s de +2 à +9 s "
        f"({len(vitesses)} msgs, < 0,01), {derive:.3f} m parcourus de +4 à +9 s (< 0,05)")

# --- D -------------------------------------------------------------------------------------
td, fin_d = m.get("d"), m.get("e") or m.get("fin") or math.inf
dits_d = [(t, v.get("text", "")) for t, v in msgs("chat_transcript", td or math.inf, fin_d)
          if isinstance(v, dict) and v.get("role") == "didier"]
verdict(td is not None and dits_d and dits_d[0][0] - td <= 40,
        f"D1 Didier répond à « une lettre sur le banc, tu pourrais regarder » (à {m.get('dist_d')} m du "
        f"banc, {len(dits_d)} réplique(s))")
pause = next((t for t, v in msgs("rehearsal/chat_move", td or math.inf, fin_d) if marche(v, "pause")), None)
partis = [v for t, v in msgs("jeu/chat_move", td or math.inf, fin_d)
          if isinstance(v, dict) and v.get("cmd") in ("aller_voir", "tour_de")]
verdict(pause is not None and pause - td <= 20 and not partis,
        f"D2 la bouche demande une pause {('%.1f s' % (pause - td)) if pause else '—'} après la phrase "
        f"(≤ 20 s), aucun aller_voir/tour_de transmis au régisseur ({partis or 'aucun'})")
# Fenêtres ouvertes 0,1 s AVANT la pause (fumée 2026-11-24-1421) : le jeu publie le « stop »,
# la pause et `pause_regard` dans la même milliseconde, sur des topics différents ; l'enregistreur
# a daté le stop 2 ms avant la pause et D3/D5 l'ont manqué (Didier, lui, s'était bien arrêté puis
# était reparti 6,0 s après). Même marge que T5 d'A1 (relais_stop, −0,1 s).
avant = (pause or math.inf) - 0.1
stop_d = next((t for t, v in msgs("jeu/chat_move", avant, fin_d) if marche(v, "stop")), None)
hold_d = next((t for t, v in msgs("route_speed", stop_d or math.inf, fin_d) if v in (0, 0.0, "0")), None)
verdict(stop_d is not None and abs(stop_d - pause) <= 0.5 and hold_d is not None and hold_d - stop_d <= 1.0,
        f"D3 arrêt : « stop » du jeu {('%.3f s' % (stop_d - pause)) if stop_d else '—'} après la pause "
        f"(≤ 0,5 s), route_speed 0 {('%.2f s' % (hold_d - stop_d)) if hold_d else '—'} après (≤ 1 s)")
regard = [v for t, v in msgs("look", (pause or math.inf) - 0.5, (pause or math.inf) + 1.5)]
verdict(bool(regard), f"D4 regard : {regard[0] if regard else 'aucun message look'} autour de la pause")
go_d = next((t for t, v in msgs("jeu/chat_move", stop_d or math.inf, fin_d) if marche(v, "go", "didier")), None)
types_d = [v.get("type") for _, v in msgs("jeu/journal", avant, fin_d) if isinstance(v, dict)]
gain_d = m.get("x_d_go10", math.nan) - m.get("x_d_go", math.nan)
t_tir_d, delai_d = tirage(avant, fin_d)
verdict(go_d is not None and delai_d is not None and 10.0 <= delai_d <= 40.0
        and abs(go_d - t_tir_d - delai_d) <= 1.0 and "pause_regard" in types_d and "reprise" in types_d
        and gain_d >= 0.3,
        f"D5 reprise seule {('%.1f s' % (go_d - pause)) if go_d else '—'} après la pause (tirage {delai_d} s, "
        f"± 1 s ; journal "
        f"pause_regard {'pause_regard' in types_d}, reprise {'reprise' in types_d}), x gagne {gain_d:.2f} m "
        f"en 10 s (≥ 0,3)")
rep_pause = next((t for t, v in msgs("rehearsal/chat_move_reply", td or math.inf, fin_d)
                  if isinstance(v, dict) and marche(v.get("demande"), "pause") and v.get("source") == "jeu"), None)
verdict(td is not None and dits_d and rep_pause is not None and dits_d[0][0] > rep_pause,
        f"D6 la réplique de D suit la réponse du jeu à la pause "
        f"({('%.2f s' % (dits_d[0][0] - rep_pause)) if dits_d and rep_pause else '—'} après ; "
        f"« {' / '.join(x for _, x in dits_d)[:160]} »)")

# --- E -------------------------------------------------------------------------------------
te, fin_e = m.get("e"), m.get("fin") or math.inf
dits_e = [(t, v.get("text", "")) for t, v in msgs("chat_transcript", te or math.inf, fin_e)
          if isinstance(v, dict) and v.get("role") == "didier"]
verdict(te is not None and dits_e and dits_e[0][0] - te <= 40,
        f"E1 Didier répond à « approche-toi un peu » ({len(dits_e)} réplique(s))")
avance = next(((t, v) for t, v in msgs("rehearsal/chat_move", te or math.inf, fin_e)
               if isinstance(v, dict) and v.get("cmd") == "avancer"), None)
metres = avance[1].get("metres") if avance else None
verdict(avance is not None and isinstance(metres, (int, float)) and 0 < metres <= 2 and avance[0] - te <= 20,
        f"E2 la bouche demande avancer de {metres} m (]0, 2], ≤ 20 s) : "
        f"{avance[1] if avance else [v for _, v in msgs('rehearsal/chat_move', te or math.inf, fin_e)] or 'rien'}")

# --- F : rattrapage par injection d'un démenti (le vérificateur n'est pas exercé, cf. en-tête) --
tf, tf2, fin_f = m.get("f"), m.get("f2"), m.get("fin") or math.inf
dits_f = [(t, v) for t, v in msgs("chat_transcript", tf or math.inf, tf2 or fin_f)
          if isinstance(v, dict) and v.get("role") == "didier"]
rat_f = [t for t, v in dits_f if v.get("rattrapage") is True]
verdict(tf is not None and rat_f and rat_f[0] - tf <= 40,
        f"F1 rattrapage : ligne de Didier marquée rattrapage {('%.1f s' % (rat_f[0] - tf)) if rat_f else '—'} "
        f"après le démenti injecté (≤ 40 s)")
bouge_f = msgs("rehearsal/chat_move", tf or math.inf)
verdict(tf is not None and dits_f and all(v.get("rattrapage") is True for _, v in dits_f) and not bouge_f,
        f"F2 tour `dire` seul : {len(dits_f)} ligne(s), toutes marquées rattrapage ; "
        f"demandes de mouvement de la bouche depuis l'injection : {len(bouge_f)}")
apres_f = [t for t, v in msgs("chat_transcript", tf2 or math.inf, fin_f)
           if isinstance(v, dict) and v.get("role") == "didier"]
verdict(tf2 is not None and m.get("f_fin") is not None and not apres_f,
        f"F3 2e démenti injecté juste après : aucune ligne de Didier dans les 25 s ({len(apres_f)})")

print(f"=== CONV conversation scriptée : {ok} OK, {ko} KO ===")
sys.exit(0 if ko == 0 else 1)
EOF
