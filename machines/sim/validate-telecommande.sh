#!/bin/bash
# La télécommande NEUVE de la sim (lots L4a-2, L4b, L4c et L4d-1a, spec docs/spec-L4-telecommande.md §4
# et §12.1) —
# preuve REJOUABLE, DANS le conteneur `monde` (domaine 43, réseau host).
# Le pilote est un client du robot comme la page scène : il TOUCHE l'écran simulé (topic
# telecommande/sim/toucher, coordonnées gravées par test_ecran.py), tient le manche d'essai
# (telecommande/sim/manche, 20 Hz, comme le boîtier) et regarde ce qui part et ce que le robot en
# fait. Il ne publie JAMAIS sur un topic de mouvement : les Twist viennent de la télécommande. Seule
# commande de régie en plus (T6, 05/12) : `route` on/off, comme la page scène, en TC23-TC24.
# Sim exigée : jeu_node et le régisseur (jeu-a1, séance en `attente`), jamais servie à une autre
# épreuve (`neuve`) : GO y lance la séance.
#   TC1  le nœud <ns>/telecommande est dans le graphe
#   TC2  telecommande/etat latché : v 1, telecommande, pilote sim, témoins liaison (vrai), manche (faux),
#        écran, toucher et gant (vrais en sim, décision 47) ;
#        L4d-1a : `roues/battement` (twist_deadman) arrive à 4 Hz au moins sur 3 s d'horloge murale
#   TC3  aucun signal de présence (D23, décision de David du 30/11) : en 3 s, rien sur
#        superviseur/battement et aucun `presence` sur jeu/console (une page scène ouverte avec la main
#        en envoie, elle : la fumée se joue sans page, comme SO10)
#   TC4  diagnostics : un statut `telecommande` de niveau OK
#   TC5  GO (pied de l'écran) : rehearsal/cmd "start", jeu/console go, rehearsal/state en_cours en ≤ 6 s
#   TC6  ENVOYER : audio et animation de la 1re réplique du 1er fil du catalogue, avec sa durée
#   TC7  COUPE : audio "stop" et animation false
#   TC8  vitesse manuelle à 100 % (Réglages), armer (onglet Conduire, manche au centre) puis pousser à
#        fond : témoin `manche` vrai, cmd_vel_remote à ~20 Hz EXACTEMENT au plafond 0,25 m/s de
#        machines/telecommande/telecommande.yaml ; cmd_vel du robot à 0,25 et Didier avance d'au moins
#        20 cm (vérité terrain)
#   TC9  « Lâcher », manche toujours poussé : 5 Twist nuls puis plus rien sur cmd_vel_remote, témoin
#        faux, cmd_vel nul en ≤ 1 s, jeu/console stop et corps/etat david_stop_console (décision 20)
#   TC10 rendu bloqué (telecommande/sim/figer 1 200 ms, manche tiré en arrière) : repère = l'instant de
#        la demande ; le dernier Twist poussé part au plus 300 ms après (le rendu suivant, 200 ms, + un tic
#        + le transport), puis un trou d'au moins 1 s, puis 5 nuls et plus rien ; cmd_vel nul en ≤ 1 s
#        après le dernier Twist poussé (deadman), désarmé en ≤ 1,5 s
#   TC11 manche muet (l'épreuve s'en tait, poussé) : 5 Twist nuls en ≤ 350 ms après sa dernière
#        position — au pire 300 ms (lue au tic suivant, ≤ 50 ms ; muette au 5e tic qui suit, 250 ms) +
#        une période de tic de gigue ; 274 ms mesurés le 29/11 — cmd_vel nul ensuite
#   TC12 GO (pied) lève le verrou des désarmements : jeu/console go, cause levée en ≤ 4 s
#   TC13 STOP (pied) : animation false, jeu/console stop, corps/etat david_stop_console en ≤ 3 s
#   TC14 un ordre sous STOP : rien ne part sur jeu/console, refus `stop_actif` dans l'état publié
#   TC15 la page scène (L4c) : sous ce STOP, `jeu_paire` du state du pont = STOP allumé, en ≤ 5 s
#   TC16 GO lève le verrou : jeu/console go, corps/etat sans david_stop_console en ≤ 4 s
#   TC17 la page scène : GO allumé (« en route », et l'impro dite éteinte, T288) en ≤ 5 s
#   TC18 BUG (tuile Bug de l'écran Ordres, L4c) : un ticket JSON écrit par le pont dans log/tickets/,
#        origine `telecommande`, en ≤ 5 s
#   TC19 liaison perdue (L4d-1a, 8e cause) : armé, tiré en arrière, le processus twist_deadman GELÉ
#        (SIGSTOP à son pid, lu par pgrep : UN SEUL exigé, sinon KO sans geler ; repère = cet instant) : 5 Twist nuls sur cmd_vel_remote
#        en ≤ 1,5 s puis plus rien ; témoins `manche` et `liaison` faux ; « Armer » touché pendant la
#        coupure, manche RAMENÉ AU CENTRE (seule la liaison peut alors empêcher l'armement ; après
#        l'anti-rebond, ≈ 3 s de gel) : refus `liaison_perdue` dans l'état publié, rien ne s'arme,
#        aucun Twist ; puis « Envoyer » touché pendant la même coupure PART (L4d-1c c-2, décision 63 :
#        seule la conduite exige le battement ; plus de voile, décision 64) : la réplique suivante du
#        fil reçue sur `audio` / `animation` ; retour à l'onglet Conduire, ≈ 5 s de gel en tout
#   TC20 le lien revient (SIGCONT), manche toujours tiré : témoin `liaison` vrai en ≤ 1 s, AUCUN Twist non
#        nul sur cmd_vel_remote pendant 3 s, cmd_vel nul à la fin ; puis manche au centre, « Armer »,
#        pousser : Didier avance (le réarmement à la main marche), « Lâcher »
#   TC21 un seul écrivain (D24) : le graphe ne connaît qu'un éditeur de cmd_vel_remote, <ns>/telecommande
#   TC23 route off -> zéro (T6, ex-V-R1 T4) : GO lève le verrou du dernier « Lâcher », route ON (boucle
#        fermée : `route` renvoyé toutes les 0,5 s jusqu'à lire route_state « on »), Didier roule
#        (cmd_vel non nul) ; route OFF de même : cmd_vel nul au plus 700 ms après la lecture de
#        route_state « off », plus rien de non nul pendant 2 s
#   TC24 la télécommande écrase la route (T6, ex-V-R1 T3) : route ON, Didier roule ; armé manche au
#        centre (Twist nuls à 20 Hz, priorité 100 du mux) : sur 2 s, cmd_vel tout nul alors que
#        cmd_vel_follow pousse encore (non nul) et route_state reste « on » ; « Lâcher », route OFF
#        (TC23 et TC24 : route OFF et télécommande relâchée TOUJOURS, finally, comme le gel de TC19)
#   (TC23-TC24 se jouent AVANT TC22, qui reste la dernière : la télécommande est arrêtée ensuite.)
#   TC22 arrêt du service (EN FIN : la sim n'a plus de télécommande ensuite) : armé, tiré en
#        arrière, SIGINT au `ros2 launch` de la télécommande (son `stop_signal`, qui le relaie au nœud) :
#        5 Twist nuls en ≤ 500 ms puis plus rien, cmd_vel nul, le nœud quitte le graphe en ≤ 10 s
# Artefact du banc (TC19) : geler le deadman fige aussi cmd_vel ; Gazebo garde la dernière consigne et
# Didier dérive le temps du gel. Sur le robot, le deadman LOCAL de wheels_node coupe (protocole caméra
# C4). L'épreuve ne juge pas la position pendant le gel ; le gel est TOUJOURS levé (finally).
# Entre deux essais, l'épreuve attend la fin de l'anti-rebond (1 s après un STOP ou un désarmement,
# logique.REBOND_MS) : armer et GO y sont refusés ; et GO, 1 s après l'image où il est apparu
# (décision 71 : TC16 attend depuis l'arrivée du verrou de TC13, rendu suivant compris).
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
import asyncio, glob, json, math, os, signal, subprocess, sys, threading, time
import aiohttp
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
ENVOYER, COUPE, TUILE_REVIENS, TUILE_BUG = (400, 90), (400, 170), (84, 203), (396, 203)
ONGLET_JEU, ONGLET_CONDUIRE, ARMER, LACHER = (30, 15), (188, 15), (165, 120), (400, 150)
RENDU_S = 0.3                          # D45 (décision 69) : le doigt vise l'écran AFFICHÉ, rendu toutes les 200 ms
ONGLET_REGLAGES, REGLAGE_VITESSE = (286, 15), (240, 93)
PLAFOND = 0.25                         # m/s : machines/telecommande/telecommande.yaml (vitesse manuelle à 100 %)
# Le modèle du manche, `manche.modele` de machines/telecommande/telecommande.yaml (gravé égal par
# telecommande_core/test/test_reglages.py) : faders depuis L4d-1c c-2 (spec L4 décision 55). « Pousser »
# = les deux faders ensemble, l'avance pure ; le centre = les deux au centre.
MODELE = "faders"
REBOND_S = 1.1                         # logique.REBOND_MS + une marge
WEB = "http://127.0.0.1:%s" % os.environ.get("WEB_PORT", "8765")     # le pont de la sim (réseau host)
TICKETS = "/home/ros2_ws/log/tickets"   # log/ est partagé par monde et robot (docker-compose.yml)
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
battements, battements_roues, diags = [], [], []
node.create_subscription(Empty, "superviseur/battement", lambda m: battements.append(time.monotonic()),
                         QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
# L4d-1a : le signal de vie de la chaîne roues, la QoS de son éditeur (best effort, profondeur 1).
node.create_subscription(Empty, "roues/battement", lambda m: battements_roues.append(time.monotonic()),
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
# cmd_vel_follow (T6) : ce que la route pousse vers le mux (priorité 20), en amont du corps sûr.
twists = {"cmd_vel_remote": [], "cmd_vel": [], "cmd_vel_follow": []}   # topic -> [(horloge, linear.x, angular.z)]
for t in twists:
    node.create_subscription(Twist, t, lambda m, t=t: twists[t].append((time.monotonic(), m.linear.x, m.angular.z)),
                             QoSProfile(depth=100))
# T6 : la route, comme la page scène (`route` on/off) ; son état latché est un texte BRUT (« on »,
# « off »…, route_driver_node), pas du JSON : abonnement à part.
pub_route = node.create_publisher(StringTime, "route", 10)
etats_route = []                       # [(horloge monotone, route_state)]
node.create_subscription(StringTime, "route_state",
                         lambda m: etats_route.append((time.monotonic(), m.msg)), LATCHE)
odom = []
node.create_subscription(Odometry, "ground_truth/odom",
                         lambda m: odom.append((time.monotonic(), m.pose.pose.position.x, m.pose.pose.position.y)),
                         QoSProfile(depth=10))
arret = threading.Event()
threading.Thread(target=lambda: [rclpy.spin_once(node, timeout_sec=0.05) for _ in iter(arret.is_set, True)],
                 daemon=True).start()
# Le manche d'essai : sa position part à 20 Hz tant que `tenu` est mis (comme le boîtier, 50 Hz) ; le
# lâcher en silence = manche muet. `derniere_position` : l'horloge de son dernier envoi.
manche = {"gauche": 0.0, "droite": 0.0} if MODELE == "faders" else {"x": 0.0, "y": 0.0}
def pousser(v):
    """Avance (v > 0) ou recul (v < 0) pur, en [-1, 1], selon le modèle."""
    if MODELE == "faders":
        manche.update(gauche=v, droite=v)
    else:
        manche.update(y=v)
def centrer():
    manche.update({k: 0.0 for k in manche})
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
    """Les `cmd` envoyés sur jeu/console depuis t0."""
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
dernier_arret = [0.0]                  # horloge du dernier STOP ou désarmement (l'anti-rebond)
dernier_go = [0.0]                     # horloge où le pied a pu passer à GO (décision 71)
def apres_rebond():
    time.sleep(max(0.0, dernier_arret[0] + REBOND_S - time.monotonic(),
                   dernier_go[0] + RENDU_S + REBOND_S - time.monotonic()))
def armer():
    """Manche au centre, tenu ; après l'anti-rebond, toucher ARMER ; vrai si le témoin passe à vrai en ≤ 2 s."""
    centrer()
    tenu.set()
    time.sleep(0.4)
    apres_rebond()
    toucher(ARMER)
    return attendre(arme, 2.0)
def ms(d):
    return "absent" if d is None else "%d ms" % round(d * 1000)
def route_vers(etat, delai=6.0):
    """T6 — boucle fermée, jamais un envoi unique (celui de la CLI ros2 se perdait à la découverte) :
    `route` <etat> renvoyé toutes les 0,5 s jusqu'à lire route_state = <etat> REÇU depuis le premier
    envoi (route_driver republie son état à chaque commande). Rend (horloge du 1er envoi, horloge de
    la lecture) ; la seconde est None si rien en `delai` s."""
    t_envoi = time.monotonic()
    while time.monotonic() < t_envoi + delai:
        pub_route.publish(StringTime(msg=etat, time=0, anim=False))
        if attendre(lambda: any(t >= t_envoi and v == etat for t, v in list(etats_route)), 0.5):
            return t_envoi, next(t for t, v in list(etats_route) if t >= t_envoi and v == etat)
    return t_envoi, None
def roule():
    """Didier roule : un cmd_vel non nul dans la dernière demi-seconde."""
    return any(v or w for _t, v, w in twists_depuis("cmd_vel", time.monotonic() - 0.5))
def paire_page(attendu, delai=5.0):
    """La paire STOP / GO de la page scène : `jeu_paire` du `state` du pont (toutes les 2 s), lu par
    un client en LECTURE SEULE (sans auth : il ne prend jamais la main). La première qui allume
    `attendu` en `delai` s, sinon la dernière lue (None : aucun state)."""
    async def lire():
        vu = None
        async with aiohttp.ClientSession() as s, s.ws_connect(WEB + "/ws") as ws:
            fin = time.monotonic() + delai
            while time.monotonic() < fin:
                try:
                    m = await asyncio.wait_for(ws.receive_json(), max(0.1, fin - time.monotonic()))
                except asyncio.TimeoutError:
                    break
                if m.get("type") == "state":
                    vu = m.get("jeu_paire")
                    if isinstance(vu, dict) and vu.get("allume") == attendu:
                        break
        return vu
    try:
        return asyncio.run(lire())
    except (aiohttp.ClientError, OSError) as e:
        return {"erreur": repr(e)}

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

# TC2 — état latché ; le battement de la chaîne roues (L4d-1a) à 4 Hz au moins, horloge murale
attendre(lambda: organes(dernier("telecommande/etat"))["liaison"]["valeur"], 5.0)
debut = time.monotonic(); time.sleep(3.0)
n_roues = sum(1 for t in battements_roues if debut <= t <= debut + 3.0)
e = dernier("telecommande/etat")
o = organes(e)
bon = ((e["v"], e["appareil"], e["pilote"], e["refus"], sorted(o))
       == (1, "telecommande", "sim", None, ["ecran", "gant", "liaison", "manche", "toucher"])
       and {n: x["valeur"] for n, x in o.items()}
       == {"liaison": True, "manche": False, "ecran": True, "toucher": True, "gant": True}
       and n_roues >= 12)
verdict(bon, "TC2 état latché : v=%s %s pilote=%s refus=%s témoins %s ; roues/battement %d en 3 s (≥ 12)"
        % (e["v"], e["appareil"], e["pilote"], e["refus"], {n: x["valeur"] for n, x in o.items()}, n_roues))

# TC3 — aucun signal de présence (D23)
debut = time.monotonic(); time.sleep(3.0)
n = sum(1 for t in battements if t >= debut)
presences = [v for _t, v, _d in depuis("jeu/console", debut) if isinstance(v, dict) and "presence" in v]
verdict(n == 0 and presences == [], "TC3 aucun signal de présence : %d battement(s), %d presence sur jeu/console en 3 s (0 et 0)"
        % (n, len(presences)))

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

# TC8 — vitesse manuelle à 100 %, armer puis pousser à fond : exactement le plafond
toucher(ONGLET_REGLAGES); time.sleep(0.4)
toucher(REGLAGE_VITESSE); time.sleep(0.3); toucher(REGLAGE_VITESSE); time.sleep(0.3)      # 60 -> 80 -> 100 %
toucher(ONGLET_CONDUIRE); time.sleep(0.4)
bon_arme = armer()
pousser(1.0)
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
bon = (bon_arme and len(pousses) >= 30 and all(v == PLAFOND and w == 0.0 for v, w in pousses)
       and robot and abs(robot[-1] - PLAFOND) < 1e-6 and pas >= 0.20)
verdict(bon, "TC8 armé %s ; cmd_vel_remote %d Twist en 2 s, linéaires %s (plafond %.2f) ; cmd_vel %s ; Didier a fait %.2f m"
        % (bon_arme, len(pousses), sorted({round(v, 4) for v, _w in pousses}), PLAFOND,
           robot[-1] if robot else None, pas))

# TC9 — « Lâcher », manche toujours poussé : 5 nuls puis plus rien, verrou posé (décision 20)
t0 = toucher(LACHER)
dernier_arret[0] = t0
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
pousser(-1.0)                                    # en arrière : Didier revient vers son départ
time.sleep(1.0)
t_fige = time.monotonic()                                # le repère : la demande, pas un Twist reçu
pub_figer.publish(StringTime(msg=json.dumps({"ms": 1200}), time=0, anim=False))
desarme = attendre(lambda: not arme(), 3.0)
time.sleep(0.5)
recus_remote = twists_depuis("cmd_vel_remote", t_fige)
pousses = [t for t, v, w in recus_remote if v != 0.0 or w != 0.0]
d_dernier = pousses[-1] - t_fige if pousses else None    # ≤ 0,3 s : le blocage a pris au rendu suivant
d_zero = premier_zero("cmd_vel_remote", t_fige)
d_zero = d_zero and d_zero - t_fige
d_robot = premier_zero("cmd_vel", t_fige + (d_dernier or 0.0))
d_robot = d_robot and d_robot - t_fige
forme = apres_le_zero("cmd_vel_remote", t_fige)
bon = (bon_arme and desarme and d_dernier is not None and d_dernier <= 0.3 and forme == [(0.0, 0.0)] * 5
       and d_zero is not None and d_zero - d_dernier >= 1.0 and d_zero - d_dernier <= 1.5
       and d_robot is not None and d_robot - d_dernier <= 1.0)
verdict(bon, "TC10 rendu bloqué : armé %s ; depuis la demande : dernier Twist poussé à %s, cmd_vel nul à %s, "
        "désarmé (1er nul) à %s, puis %s" % (bon_arme, ms(d_dernier), ms(d_robot), ms(d_zero), forme))
dernier_arret[0] = time.monotonic()

# TC11 — manche muet : l'épreuve s'en tait, poussé
bon_arme = armer()
pousser(1.0)
time.sleep(1.0)
tenu.clear()
time.sleep(0.06)
t_tu = derniere_position[0]
desarme = attendre(lambda: not arme(), 2.0)
time.sleep(0.5)
d_zero, d_robot = premier_zero("cmd_vel_remote", t_tu), premier_zero("cmd_vel", t_tu)
forme = apres_le_zero("cmd_vel_remote", t_tu)
bon = (bon_arme and desarme and forme == [(0.0, 0.0)] * 5 and d_zero is not None and d_zero - t_tu <= 0.35
       and d_robot is not None)
verdict(bon, "TC11 manche muet : armé %s ; 1er nul %s après sa dernière position (≤ 350), "
        "cmd_vel nul %s, puis %s" % (bon_arme, ms(d_zero and d_zero - t_tu), ms(d_robot and d_robot - t_tu), forme))
dernier_arret[0] = time.monotonic()

# TC12 — GO lève le verrou que les désarmements ont posé
apres_rebond()
t0 = toucher(PIED)
levee = attendre(lambda: dernier("corps/etat").get("cause") != corps_etat.DAVID_STOP_CONSOLE, 4.0)
verdict(levee and "go" in commandes(t0),
        "TC12 GO après la conduite : jeu/console %s, cause %s" % (commandes(t0), dernier("corps/etat").get("cause")))

# TC13 — STOP au pied de l'écran (une fois DESSINÉ : juste après GO, l'écran montre encore GO, D45)
time.sleep(RENDU_S)
t0 = toucher(PIED)
dernier_arret[0] = t0
posee = attendre(lambda: dernier("corps/etat").get("cause") == corps_etat.DAVID_STOP_CONSOLE, 3.0)
dernier_go[0] = time.monotonic()                 # le verrou est là : le pied passe à GO au rendu suivant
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

# TC15 — la page scène : STOP allumé sous ce STOP (L4c, affichage seul)
paire = paire_page("stop")
verdict(paire == {"allume": "stop", "texte": "arrêté (console) jusqu'au GO"}, "TC15 page scène sous STOP : jeu_paire %s" % paire)

# TC16 — GO lève le verrou
apres_rebond()
t0 = toucher(PIED)
levee = attendre(lambda: dernier("corps/etat").get("cause") != corps_etat.DAVID_STOP_CONSOLE, 4.0)
verdict(levee and "go" in commandes(t0),
        "TC16 GO après STOP : jeu/console %s, cause %s" % (commandes(t0), dernier("corps/etat").get("cause")))

# TC17 — la page scène : GO allumé
paire = paire_page("go")
verdict(paire == {"allume": "go", "texte": "en route · IMPRO éteinte, il n'invente rien"}, "TC17 page scène après GO : jeu_paire %s" % paire)

# TC18 — BUG : la tuile Bug de l'écran Ordres, le pont écrit le ticket (origine telecommande)
def tickets_telecommande():
    trouves = []
    for f in sorted(glob.glob(TICKETS + "/*.json")):
        try:
            with open(f, encoding="utf-8") as fh:
                t = json.load(fh)
        except (OSError, ValueError):
            continue
        if t.get("origine") == "telecommande":
            trouves.append((f, t))
    return trouves
avant = {f for f, _t in tickets_telecommande()}
toucher(ONGLET_ORDRES); time.sleep(0.4)
toucher(TUILE_BUG)
attendre(lambda: [f for f, _t in tickets_telecommande() if f not in avant], 5.0)
neufs = [(f, t) for f, t in tickets_telecommande() if f not in avant]
texte = neufs[0][1].get("texte", "") if neufs else ""
verdict(len(neufs) == 1 and texte.startswith("noté depuis la télécommande (ecran) : onglet ordres")
        and neufs[0][1].get("domain_id") == 43 and isinstance(neufs[0][1].get("topics"), dict),
        "TC18 BUG : %d ticket(s) neuf(s) %s, texte %r" % (len(neufs), [os.path.basename(f) for f, _t in neufs], texte))

# TC19 — liaison perdue : le deadman GELÉ (son pid seul), armé et tiré en arrière (8e cause, L4d-1a)
def liaison():
    return organes(dernier("telecommande/etat"))["liaison"]["valeur"]
toucher(ONGLET_CONDUIRE); time.sleep(0.4)
bon_arme = armer()
pousser(-1.0)
time.sleep(1.0)
deadman = [int(p) for p in subprocess.run(["pgrep", "-f", "/twist_deadman( |$)"],
                                          capture_output=True, text=True).stdout.split()]
gele = len(deadman) == 1
t_gel = t_cont = None
arme_coupe, desarme, temoins, twists_coupe, refus_coupe, envoi_coupe = None, False, None, None, None, None
suivante = fil["repliques"][1] if len(fil["repliques"]) > 1 else {}   # TC6 a envoyé la 1re
attendus_envoi = [c for c in ("audio", "animation") if c in suivante]
try:
    if gele:
        t_gel = time.monotonic()
        os.kill(deadman[0], signal.SIGSTOP)
        desarme = attendre(lambda: not arme(), 3.0)
        dernier_arret[0] = premier_zero("cmd_vel_remote", t_gel) or time.monotonic()
        attendre(lambda: not liaison(), 2.0)
        temoins = {n: x["valeur"] for n, x in organes(dernier("telecommande/etat")).items()}
        # Manche AU CENTRE avant le toucher (relecture adverse C1) : sinon « manche pas au centre »
        # suffirait à refuser, et l'épreuve ne prouverait rien de la liaison.
        centrer()
        time.sleep(0.3)
        apres_rebond()
        t_armer = toucher(ARMER)
        time.sleep(0.5)
        arme_coupe = arme()
        twists_coupe = len(twists_depuis("cmd_vel_remote", t_armer))
        refus_coupe = (dernier("telecommande/etat")["refus"] or {}).get("code")
        # Décision 63 : Envoyer part pendant la coupure (avant c-2 : « pas parti », sous le voile).
        toucher(ONGLET_JEU); time.sleep(RENDU_S + 0.1)
        t_envoi = toucher(ENVOYER)
        envoi_coupe = attendre(lambda: bool(attendus_envoi) and all(depuis(c, t_envoi) for c in attendus_envoi), 2.0)
        toucher(ONGLET_CONDUIRE); time.sleep(RENDU_S + 0.1)
        pousser(-1.0)                            # TC20 : le lien revient manche tiré
        time.sleep(0.3)
finally:
    if gele:
        t_cont = time.monotonic()
        os.kill(deadman[0], signal.SIGCONT)                  # TOUJOURS levé, même si l'épreuve casse
avant_gel = [t for t in battements_roues if t_gel is not None and t <= t_gel]
d_zero = premier_zero("cmd_vel_remote", t_gel) if gele else None
forme = apres_le_zero("cmd_vel_remote", t_gel) if gele else []
d_bat = (d_zero - avant_gel[-1]) if d_zero is not None and avant_gel else None
bon = (bon_arme and gele and desarme and d_zero is not None and d_zero - t_gel <= 1.5
       and forme == [(0.0, 0.0)] * 5 and temoins == {"liaison": False, "manche": False, "ecran": True, "toucher": True, "gant": True}
       and arme_coupe is False and twists_coupe == 0 and refus_coupe == "liaison_perdue" and envoi_coupe)
verdict(bon, "TC19 liaison perdue : armé %s, deadman %s gelé %s ; 1er nul %s après le gel (≤ 1 500), %s après "
        "le dernier battement reçu, puis %s ; témoins %s ; Armer touché pendant la coupure : armé %s, %s Twist, "
        "refus %s ; Envoyer pendant la coupure : %s parti(s) %s ; gel tenu %s"
        % (bon_arme, deadman, gele, ms(d_zero and d_zero - t_gel), ms(d_bat), forme,
           temoins, arme_coupe, twists_coupe, refus_coupe, attendus_envoi, envoi_coupe,
           ms(t_cont and t_gel and t_cont - t_gel)))

# TC20 — le lien revient, manche toujours tiré : rien ne repart seul ; réarmer à la main marche
revenu = attendre(liaison, 1.0) if gele else False
d_revenu = time.monotonic() - t_cont if t_cont else None
time.sleep(3.0)
non_nuls = [(v, w) for _t, v, w in twists_depuis("cmd_vel_remote", t_cont or time.monotonic()) if v or w]
d_robot = premier_zero("cmd_vel", t_cont) if t_cont else None
robot_fin = twists_depuis("cmd_vel", time.monotonic() - 0.5)
nul_fin = bool(robot_fin) and all(v == 0.0 and w == 0.0 for _t, v, w in robot_fin)
rearme = armer()
pousser(1.0)
t0 = time.monotonic()
time.sleep(0.3)
with verrou:
    x0 = odom[-1] if odom else None
time.sleep(2.0)
with verrou:
    x1 = odom[-1] if odom else None
robot = [v for _t, v, w in twists_depuis("cmd_vel", t0 + 0.3)]
pas = math.hypot(x1[1] - x0[1], x1[2] - x0[2]) if x0 and x1 else 0.0
dernier_arret[0] = toucher(LACHER)
attendre(lambda: not arme(), 1.0)
bon = (revenu and non_nuls == [] and nul_fin and rearme and robot and abs(robot[-1] - PLAFOND) < 1e-6
       and pas >= 0.20)
verdict(bon, "TC20 le lien revient : témoin liaison vrai %s (en %s) ; Twist non nuls sur cmd_vel_remote en 3 s %s ; "
        "cmd_vel nul %s après SIGCONT, nul à la fin %s ; réarmé à la main %s, cmd_vel %s, Didier a fait %.2f m"
        % (revenu, ms(d_revenu), non_nuls[:3], ms(d_robot and d_robot - t_cont), nul_fin, rearme,
           robot[-1] if robot else None, pas))

# TC21 — un seul écrivain de cmd_vel_remote (D24) : la télécommande
editeurs = sorted((i.node_namespace.rstrip("/") + "/" + i.node_name)
                  for i in node.get_publishers_info_by_topic(NS + "/cmd_vel_remote"))
verdict(editeurs == [NS + "/telecommande"], "TC21 éditeurs de cmd_vel_remote : %s (seul %s/telecommande)" % (editeurs, NS))

# TC23 — route OFF -> cmd_vel nul en ≤ 700 ms (T6 : versé de validate-rehearsal-route.sh, supprimé)
if not attendre(lambda: pub_route.get_subscription_count() >= 1, 10.0):
    print("PRÉCONDITION : route_driver n'écoute pas `route` (régie lancée ?)", flush=True)
    sys.exit(2)
# Le « Lâcher » de TC20 a posé le verrou console (décision 20) : le pied montre GO. Sans ce verrou,
# toucher le pied serait un STOP : on ne touche pas, le verdict le dit.
pose = attendre(lambda: dernier("corps/etat").get("cause") == corps_etat.DAVID_STOP_CONSOLE, 3.0)
dernier_go[0] = time.monotonic()       # décision 71 : le pied passe à GO au rendu suivant
apres_rebond()
if pose:
    toucher(PIED)
leve = pose and attendre(lambda: dernier("corps/etat").get("cause") != corps_etat.DAVID_STOP_CONSOLE, 4.0)
lu_on, roulait, t_envoi, t_off = None, False, None, None
try:
    _t, lu_on = route_vers("on")
    roulait = attendre(roule, 10.0)
    t_envoi, t_off = route_vers("off")
finally:
    if t_off is None:
        route_vers("off")              # TOUJOURS remise à off (boucle fermée bornée), même si l'épreuve casse
time.sleep(2.0)
d_zero = premier_zero("cmd_vel", t_envoi) if t_envoi is not None else None
suite = [(v, w) for t, v, w in twists_depuis("cmd_vel", d_zero)] if d_zero is not None else []
bon = (leve and lu_on is not None and roulait and t_off is not None and d_zero is not None
       and d_zero - t_off <= 0.7 and all(v == 0.0 and w == 0.0 for v, w in suite))
verdict(bon, "TC23 route off : verrou levé %s, route on lue %s, Didier roulait %s ; route off lue %s après le 1er "
        "envoi ; cmd_vel nul %s après la lecture (≤ 700), %d Twist ensuite, non nuls %s"
        % (leve, lu_on is not None, roulait, ms(t_off and t_off - t_envoi), ms(d_zero and t_off and d_zero - t_off),
           len(suite), [x for x in suite if x != (0.0, 0.0)][:3]))

# TC24 — la télécommande (priorité 100) écrase la route ON (T6 : versé de validate-rehearsal-route.sh)
lu_on, roulait, bon_arme, t_armer, d_zero = None, False, False, None, None
robot, route_pousse, remote, etat_route, lu_off = [], [], [], None, None
try:
    _t, lu_on = route_vers("on")
    roulait = attendre(roule, 10.0)
    t_armer = time.monotonic()
    bon_arme = armer()                 # manche au centre : Twist nuls à 20 Hz sur cmd_vel_remote
    d_zero = premier_zero("cmd_vel", t_armer)
    time.sleep(0.5)                    # le mux bascule au premier Twist de la télécommande
    t0 = time.monotonic()
    time.sleep(2.0)
    robot = twists_depuis("cmd_vel", t0)
    route_pousse = [(v, w) for _t, v, w in twists_depuis("cmd_vel_follow", t0) if v or w]
    remote = twists_depuis("cmd_vel_remote", t0)
    etat_route = etats_route[-1][1] if etats_route else None
finally:
    # TOUJOURS, même si l'épreuve casse (comme le gel de TC19) : télécommande relâchée (« Lâcher »
    # repose le verrou console, comme après TC20) puis route OFF. TC22 retrouve la télécommande seule
    # sur le mux, verrou posé ; PAS la sim d'avant TC23 : Didier a avancé sur la route.
    dernier_arret[0] = toucher(LACHER)
    attendre(lambda: not arme(), 1.0)
    _t, lu_off = route_vers("off")
bon = (lu_on is not None and roulait and bon_arme and robot and all(v == 0.0 and w == 0.0 for _t, v, w in robot)
       and route_pousse and len(remote) >= 30 and all(v == 0.0 and w == 0.0 for _t, v, w in remote)
       and etat_route == "on" and lu_off is not None)
verdict(bon, "TC24 la télécommande écrase la route : route on lue %s, Didier roulait %s, armé %s ; cmd_vel nul %s "
        "après l'armement ; sur 2 s : cmd_vel %d Twist tous nuls %s, cmd_vel_follow %d non nul(s), cmd_vel_remote "
        "%d Twist nuls, route_state %s ; route off lue %s"
        % (lu_on is not None, roulait, bon_arme, ms(d_zero and d_zero - t_armer), len(robot),
           all(v == 0.0 and w == 0.0 for _t, v, w in robot), len(route_pousse), len(remote), etat_route,
           lu_off is not None))

# TC22 — arrêt du service télécommande (EN FIN : la sim n'en a plus ensuite)
bon_arme = armer()
pousser(-1.0)
time.sleep(1.0)
lanceurs = [int(p) for p in subprocess.run(["pgrep", "-f", "ros2 launch telecommande_core"],
                                           capture_output=True, text=True).stdout.split()]
t_sig = time.monotonic()
for p in lanceurs:
    os.kill(p, signal.SIGINT)                            # le stop_signal du service : launch le relaie au nœud
parti = attendre(lambda: not vu(), 10.0)
time.sleep(0.5)
d_zero, forme = premier_zero("cmd_vel_remote", t_sig), apres_le_zero("cmd_vel_remote", t_sig)
d_robot = premier_zero("cmd_vel", t_sig)
bon = (bon_arme and len(lanceurs) == 1 and forme == [(0.0, 0.0)] * 5 and d_zero is not None
       and d_zero - t_sig <= 0.5 and d_robot is not None and d_robot - t_sig <= 0.5 and parti)
verdict(bon, "TC22 arrêt du service : armé %s, lanceur(s) %s ; 1er nul %s après SIGINT, puis %s ; cmd_vel nul %s ; "
        "nœud parti %s" % (bon_arme, lanceurs, ms(d_zero and d_zero - t_sig), forme, ms(d_robot and d_robot - t_sig), parti))

arret.set()
time.sleep(0.3)
node.destroy_node()
rclpy.shutdown()
print("=== TELECOMMANDE : %d OK, %d KO %s ===" % (ok, ko, time.strftime("%H:%M:%S")), flush=True)
sys.exit(0 if ko == 0 else 1)
PY
