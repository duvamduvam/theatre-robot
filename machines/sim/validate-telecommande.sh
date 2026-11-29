#!/bin/bash
# La télécommande NEUVE de la sim (lots L4a-2 et L4b, spec docs/spec-L4-telecommande.md §4, sans le
# BUG qui est L4c) — preuve REJOUABLE, DANS le conteneur `monde` (domaine 43, réseau host).
# Le pilote est un client du robot comme la page scène : il TOUCHE l'écran simulé (topic
# telecommande/sim/toucher, coordonnées gravées par test_ecran.py), tient le manche d'essai
# (telecommande/sim/manche, 20 Hz, comme le boîtier) et regarde ce qui part et ce que le robot en
# fait. Il ne publie JAMAIS sur un topic de mouvement : les Twist viennent de la télécommande.
# Sim exigée : jeu_node et le régisseur (jeu-a1, séance en `attente`), jamais servie à une autre
# épreuve (`neuve`) : GO y lance la séance.
#   TC1  le nœud <ns>/telecommande est dans le graphe
#   TC2  telecommande/etat latché : v 1, telecommande, pilote sim, témoins liaison (vrai) et manche (faux)
#   TC3  superviseur/battement : 12 à 18 messages en 3 s (5 Hz)
#   TC4  diagnostics : un statut `telecommande` de niveau OK
#   TC5  GO (pied de l'écran) : rehearsal/cmd "start", jeu/console go, rehearsal/state en_cours en ≤ 6 s
#   TC6  ENVOYER : audio et animation de la 1re réplique du 1er fil du catalogue, avec sa durée
#   TC7  COUPE : audio "stop" et animation false
#   TC8  armer (onglet Conduire, manche au centre) puis pousser : témoin `manche` vrai, cmd_vel_remote à
#        ~20 Hz, 0,15 m/s (60 % du plafond 0,25 de machines/telecommande/telecommande.yaml), jamais
#        au-delà du plafond ; cmd_vel du robot à 0,15 et Didier avance d'au moins 10 cm (vérité terrain)
#   TC9  « Lâcher », manche toujours poussé : 5 Twist nuls puis plus rien sur cmd_vel_remote, témoin
#        faux, cmd_vel nul en ≤ 1 s, jeu/console stop et corps/etat david_stop_console (décision 20)
#   TC10 rendu bloqué (telecommande/sim/figer 1 200 ms, manche poussé) : plus aucun Twist poussé après
#        le blocage, cmd_vel nul en ≤ 1 s (deadman), désarmé (5 nuls) en ≤ 1,5 s
#   TC11 manche muet (l'épreuve s'en tait, poussé) : 5 Twist nuls en ≤ 400 ms après sa dernière
#        position (200 ms + un tic de 50 ms + un rendu + le transport ; mesure imprimée), cmd_vel nul ensuite
#   TC12 GO (pied) lève le verrou des désarmements : jeu/console go, cause levée en ≤ 4 s
#   TC13 STOP (pied) : animation false, jeu/console stop, corps/etat david_stop_console en ≤ 3 s
#   TC14 un ordre sous STOP : rien ne part sur jeu/console, refus `stop_actif` dans l'état publié
#   TC15 GO lève le verrou : jeu/console go, corps/etat sans david_stop_console en ≤ 4 s
# rclpy seulement (jamais la CLI ros2, qui perd des messages sur ce PC). Ligne finale :
# « === TELECOMMANDE : N OK, K KO ». Sortie 0 = OK ; 1 = KO ; 2 = banc faux. Refus hors domaine 43.
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
NS="/${ROBOT_NAME:-didier}"
export NS
[ "${ROS_DOMAIN_ID:-}" = 43 ] || { echo "REFUS : ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-absent}, ce script ne tourne qu'en simulation (43)"; exit 2; }
pgrep -f "/jeu_node( |\$)" >/dev/null || { echo "PRÉCONDITION : jeu_node absent (sim jeu-a1 ?)"; exit 2; }

echo "=== telecommande sous $NS/ $(date +%T) ==="
python3 - <<'PY'
import json, math, os, sys, threading, time
import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Empty
from theatre_contrats import corps_etat, seance
from theatre_interfaces.msg import StringTime

NS = os.environ["NS"]
# Où toucher (écran 480 x 320 ; table des zones gravée par test_ecran.py).
PIED, ONGLET_ORDRES = (418, 290), (100, 15)
ENVOYER, COUPE, TUILE_REVIENS = (400, 90), (400, 170), (84, 203)
ONGLET_CONDUIRE, ARMER, LACHER = (188, 15), (240, 120), (400, 150)
PLAFOND, ATTENDU = 0.25, 0.15          # m/s : la conf de la machine ; × 60 %, la vitesse manuelle par défaut
ok = ko = 0
def verdict(bon, texte):
    global ok, ko
    print(("  ✅ " if bon else "  ❌ ") + texte, flush=True)
    ok, ko = (ok + 1, ko) if bon else (ok, ko + 1)

rclpy.init()
node = rclpy.create_node("validate_telecommande", namespace=NS)
verrou = threading.Lock()
recus = {}                     # topic -> [(horloge monotone, valeur décodée, champ time)]
LATCHE = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
def ecouter(topic, qos):
    recus[topic] = []
    def rappel(m):
        with verrou:
            recus[topic].append((time.monotonic(), json.loads(m.msg), m.time))
    node.create_subscription(StringTime, topic, rappel, qos)
for t in ("telecommande/etat", "corps/etat", "rehearsal/state", "catalogue"):
    ecouter(t, LATCHE)
for t in ("audio", "animation", "jeu/console", "rehearsal/cmd"):
    ecouter(t, 10)
battements, diags = [], []
node.create_subscription(Empty, "superviseur/battement", lambda m: battements.append(time.monotonic()),
                         QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
def sur_diag(m):
    for s in m.status:
        if s.name == "telecommande":
            with verrou:
                diags.append(s.level[0] if isinstance(s.level, bytes) else int(s.level))
node.create_subscription(DiagnosticArray, "diagnostics", sur_diag, 10)
pub_toucher = node.create_publisher(StringTime, "telecommande/sim/toucher", 10)
pub_manche = node.create_publisher(StringTime, "telecommande/sim/manche", 10)
pub_figer = node.create_publisher(StringTime, "telecommande/sim/figer", 10)
twists = {"cmd_vel_remote": [], "cmd_vel": []}        # topic -> [(horloge monotone, linear.x, angular.z)]
for t in twists:
    node.create_subscription(Twist, t, lambda m, t=t: twists[t].append((time.monotonic(), m.linear.x, m.angular.z)),
                             QoSProfile(depth=100))
odom = []
node.create_subscription(Odometry, "ground_truth/odom",
                         lambda m: odom.append((time.monotonic(), m.pose.pose.position.x, m.pose.pose.position.y)),
                         QoSProfile(depth=10))
arret = threading.Event()
threading.Thread(target=lambda: [rclpy.spin_once(node, timeout_sec=0.05) for _ in iter(arret.is_set, True)],
                 daemon=True).start()
# Le manche d'essai : sa position part à 20 Hz tant que `tenu` est mis (comme le boîtier, 50 Hz) ; le
# lâcher en silence = manche muet. `derniere_position` : l'horloge de son dernier envoi.
manche = {"x": 0.0, "y": 0.0}
tenu = threading.Event()
derniere_position = [0.0]
def tenir():
    while not arret.is_set():
        if tenu.is_set():
            pub_manche.publish(StringTime(msg=json.dumps(manche), time=0, anim=False))
            derniere_position[0] = time.monotonic()
        time.sleep(0.05)
threading.Thread(target=tenir, daemon=True).start()

def dernier(topic):
    with verrou:
        return recus[topic][-1][1] if recus[topic] else None
def depuis(topic, t0):
    with verrou:
        return [(t, v, d) for t, v, d in recus[topic] if t >= t0]
def attendre(cond, delai):
    """Vrai dès que `cond()` l'est, en `delai` s."""
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if cond():
            return True
        time.sleep(0.05)
    return False
def toucher(xy):
    pub_toucher.publish(StringTime(msg=json.dumps({"x": xy[0], "y": xy[1]}), time=0, anim=False))
    return time.monotonic()
def commandes(t0):
    """Les `cmd` envoyés sur jeu/console depuis t0 (le battement `presence` seul n'en a pas)."""
    return [v["cmd"] for _t, v, _d in depuis("jeu/console", t0) if isinstance(v, dict) and "cmd" in v]
def organes(e):
    return {o["nom"]: o for o in e["organes"]}
def arme():
    return organes(dernier("telecommande/etat"))["manche"]["valeur"]
def twists_depuis(topic, t0):
    with verrou:
        return [x for x in twists[topic] if x[0] >= t0]
def premier_zero(topic, t0):
    """Horloge du premier Twist nul reçu sur `topic` depuis t0, ou None."""
    return next((t for t, v, w in twists_depuis(topic, t0) if v == 0.0 and w == 0.0), None)
def apres_le_zero(topic, t0):
    """Les Twist reçus depuis le premier nul (lui compris) : la forme « 5 nuls puis plus rien »."""
    tz = premier_zero(topic, t0)
    return [] if tz is None else [(v, w) for t, v, w in twists_depuis(topic, tz)]
def armer():
    """Manche au centre, tenu ; toucher ARMER ; vrai si le témoin passe à vrai en ≤ 2 s."""
    manche.update(x=0.0, y=0.0)
    tenu.set()
    time.sleep(0.4)
    toucher(ARMER)
    return attendre(arme, 2.0)
def ms(d):
    return "absent" if d is None else "%d ms" % round(d * 1000)

# TC1 — le nœud est dans le graphe
cible = NS + "/telecommande"
def vu():
    return cible in {(ns.rstrip("/") + "/" + nom) for nom, ns in node.get_node_names_and_namespaces()}
present = attendre(vu, 20.0)
verdict(present, "TC1 nœud %s : %s" % (cible, "présent" if present else "ABSENT"))
if not (present and attendre(lambda: dernier("telecommande/etat") and dernier("corps/etat")
                             and dernier("rehearsal/state") and dernier("catalogue"), 20.0)):
    print("PRÉCONDITION : nœud absent, ou le robot ne publie pas corps/etat, rehearsal/state, catalogue", flush=True)
    sys.exit(2)
if not attendre(lambda: pub_toucher.get_subscription_count() >= 1, 10.0):
    print("PRÉCONDITION : le nœud n'écoute pas telecommande/sim/toucher", flush=True)
    sys.exit(2)
if dernier("rehearsal/state").get("seance") != seance.ATTENTE:
    print("PRÉCONDITION : la séance n'est pas en attente (sim déjà servie ?)", flush=True)
    sys.exit(2)

# TC2 — état latché
e = dernier("telecommande/etat")
o = organes(e)
bon = ((e["v"], e["appareil"], e["pilote"], e["refus"], sorted(o))
       == (1, "telecommande", "sim", None, ["liaison", "manche"])
       and o["liaison"]["valeur"] is True and o["manche"]["valeur"] is False)
verdict(bon, "TC2 état latché : v=%s %s pilote=%s refus=%s témoins %s"
        % (e["v"], e["appareil"], e["pilote"], e["refus"], {n: x["valeur"] for n, x in o.items()}))

# TC3 — battement
debut = time.monotonic(); time.sleep(3.0)
n = sum(1 for t in battements if t >= debut)
verdict(12 <= n <= 18, "TC3 battement : %d messages en 3 s (12 à 18)" % n)

# TC4 — diagnostics
niveau = None
if attendre(lambda: diags, 5.0):
    with verrou:
        niveau = diags[-1]
verdict(niveau == 0, "TC4 diagnostics : statut telecommande niveau %s (0 = OK)" % niveau)

# TC5 — GO au pied de l'écran : la séance part
t0 = toucher(PIED)
lancee = attendre(lambda: dernier("rehearsal/state").get("seance") == seance.EN_COURS, 6.0)
starts = [v for _t, v, _d in depuis("rehearsal/cmd", t0)]
verdict(lancee and starts == ["start"] and "go" in commandes(t0),
        "TC5 GO : rehearsal/cmd %s, jeu/console %s, séance %s" % (starts, commandes(t0), dernier("rehearsal/state")))
time.sleep(0.6)                      # l'écran passe sur « jeu » : ENVOYER n'existe pas sur l'écran « prêt »

# TC6 — ENVOYER : la 1re réplique du 1er fil
fil = dernier("catalogue")["playlists"][0]
replique = fil["repliques"][0]
t0 = toucher(ENVOYER)
attendre(lambda: ("audio" not in replique or depuis("audio", t0)) and ("animation" not in replique or depuis("animation", t0)), 3.0)
duree = replique.get("duration", 0)
attendu = {t: (replique[c], duree) for t, c in (("audio", "audio"), ("animation", "animation")) if c in replique}
obtenu = {t: (v, d) for t in ("audio", "animation") for _x, v, d in depuis(t, t0)[:1]}
verdict(bool(attendu) and obtenu == attendu,
        "TC6 envoyer « %s » du fil %s : attendu %s, reçu %s" % (replique["label"], fil["nom"], attendu, obtenu))

# TC7 — COUPE
t0 = toucher(COUPE)
attendre(lambda: depuis("audio", t0) and depuis("animation", t0), 3.0)
obtenu = {t: [v for _x, v, _d in depuis(t, t0)][:1] for t in ("audio", "animation")}
verdict(obtenu == {"audio": ["stop"], "animation": [False]}, "TC7 coupe : %s" % obtenu)

# TC8 — armer puis pousser : Didier avance, jamais au-delà du plafond
toucher(ONGLET_CONDUIRE); time.sleep(0.4)
bon_arme = armer()
manche.update(y=1.0)
t0 = time.monotonic()
time.sleep(0.3)
with verrou:
    x0 = odom[-1] if odom else None
time.sleep(2.0)
with verrou:
    x1 = odom[-1] if odom else None
pousses = [(v, w) for _t, v, w in twists_depuis("cmd_vel_remote", t0 + 0.3)]
robot = [v for _t, v, w in twists_depuis("cmd_vel", t0 + 0.3)]
pas = math.hypot(x1[1] - x0[1], x1[2] - x0[2]) if x0 and x1 else 0.0
bon = (bon_arme and len(pousses) >= 30 and all(abs(v - ATTENDU) < 1e-6 and w == 0.0 for v, w in pousses)
       and max(abs(v) for v, _w in pousses) <= PLAFOND and robot and abs(robot[-1] - ATTENDU) < 1e-6 and pas >= 0.10)
verdict(bon, "TC8 armé %s ; cmd_vel_remote %d Twist en 2 s, linéaires %s (plafond %.2f) ; cmd_vel %s ; Didier a fait %.2f m"
        % (bon_arme, len(pousses), sorted({round(v, 4) for v, _w in pousses}), PLAFOND,
           robot[-1] if robot else None, pas))

# TC9 — « Lâcher », manche toujours poussé : 5 nuls puis plus rien, verrou posé (décision 20)
t0 = toucher(LACHER)
desarme = attendre(lambda: not arme(), 1.0)
time.sleep(1.5)
forme = apres_le_zero("cmd_vel_remote", t0)
d_robot = premier_zero("cmd_vel", t0)
verrou_pose = attendre(lambda: dernier("corps/etat").get("cause") == corps_etat.DAVID_STOP_CONSOLE, 3.0)
bon = (desarme and forme == [(0.0, 0.0)] * 5 and d_robot is not None and d_robot - t0 <= 1.0
       and "stop" in commandes(t0) and verrou_pose)
verdict(bon, "TC9 lâcher : désarmé %s, après le 1er nul %s, cmd_vel nul après %s, jeu/console %s, cause %s"
        % (desarme, forme, ms(d_robot and d_robot - t0), commandes(t0), dernier("corps/etat").get("cause")))

# TC10 — rendu bloqué 1,2 s, manche poussé : le robot s'arrête (deadman), la télécommande désarme
bon_arme = armer()
manche.update(y=1.0)
time.sleep(1.0)
pub_figer.publish(StringTime(msg=json.dumps({"ms": 1200}), time=0, anim=False))
t_fige = time.monotonic()
desarme = attendre(lambda: not arme(), 3.0)
time.sleep(0.5)
recus_remote = twists_depuis("cmd_vel_remote", t_fige)
pousses = [t for t, v, w in recus_remote if v != 0.0 or w != 0.0]
t_bloc = pousses[-1] if pousses else t_fige              # le dernier Twist parti avant le rendu qui bloque
d_robot, d_zero = premier_zero("cmd_vel", t_bloc), premier_zero("cmd_vel_remote", t_bloc)
forme = apres_le_zero("cmd_vel_remote", t_bloc)
bon = (bon_arme and desarme and forme == [(0.0, 0.0)] * 5 and d_robot is not None and d_robot - t_bloc <= 1.0
       and d_zero is not None and d_zero - t_bloc <= 1.5)
verdict(bon, "TC10 rendu bloqué : armé %s ; cmd_vel nul %s après le dernier Twist, désarmé (1er nul) %s, puis %s"
        % (bon_arme, ms(d_robot and d_robot - t_bloc), ms(d_zero and d_zero - t_bloc), forme))

# TC11 — manche muet : l'épreuve s'en tait, poussé
bon_arme = armer()
manche.update(y=1.0)
time.sleep(1.0)
tenu.clear()
time.sleep(0.06)
t_tu = derniere_position[0]
desarme = attendre(lambda: not arme(), 2.0)
time.sleep(0.5)
d_zero, d_robot = premier_zero("cmd_vel_remote", t_tu), premier_zero("cmd_vel", t_tu)
forme = apres_le_zero("cmd_vel_remote", t_tu)
bon = (bon_arme and desarme and forme == [(0.0, 0.0)] * 5 and d_zero is not None and d_zero - t_tu <= 0.40
       and d_robot is not None)
verdict(bon, "TC11 manche muet : armé %s ; 1er nul %s après sa dernière position (seuil 200 ms + marge, ≤ 400), "
        "cmd_vel nul %s, puis %s" % (bon_arme, ms(d_zero and d_zero - t_tu), ms(d_robot and d_robot - t_tu), forme))

# TC12 — GO lève le verrou que les désarmements ont posé
t0 = toucher(PIED)
levee = attendre(lambda: dernier("corps/etat").get("cause") != corps_etat.DAVID_STOP_CONSOLE, 4.0)
verdict(levee and "go" in commandes(t0),
        "TC12 GO après la conduite : jeu/console %s, cause %s" % (commandes(t0), dernier("corps/etat").get("cause")))

# TC13 — STOP au pied de l'écran
t0 = toucher(PIED)
posee = attendre(lambda: dernier("corps/etat").get("cause") == corps_etat.DAVID_STOP_CONSOLE, 3.0)
verdict(posee and commandes(t0) == ["stop"] and [v for _x, v, _d in depuis("animation", t0)][:1] == [False],
        "TC13 STOP : jeu/console %s, animation %s, cause %s"
        % (commandes(t0), [v for _x, v, _d in depuis("animation", t0)], dernier("corps/etat").get("cause")))

# TC14 — un ordre sous STOP est refusé et le refus est dit
toucher(ONGLET_ORDRES); time.sleep(0.4)
t0 = toucher(TUILE_REVIENS)
dit = attendre(lambda: (dernier("telecommande/etat")["refus"] or {}).get("code") == "stop_actif", 3.0)
time.sleep(0.5)
verdict(dit and "reviens" not in commandes(t0),
        "TC14 ordre sous STOP : refus %s, ordres partis %s" % (dernier("telecommande/etat")["refus"], commandes(t0)))

# TC15 — GO lève le verrou
t0 = toucher(PIED)
levee = attendre(lambda: dernier("corps/etat").get("cause") != corps_etat.DAVID_STOP_CONSOLE, 4.0)
verdict(levee and "go" in commandes(t0),
        "TC15 GO après STOP : jeu/console %s, cause %s" % (commandes(t0), dernier("corps/etat").get("cause")))

arret.set()
time.sleep(0.3)
node.destroy_node()
rclpy.shutdown()
print("=== TELECOMMANDE : %d OK, %d KO %s ===" % (ok, ko, time.strftime("%H:%M:%S")), flush=True)
sys.exit(0 if ko == 0 else 1)
PY
