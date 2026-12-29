#!/bin/bash
# BUGS — les bugs joués, joués pour de vrai dans la sim (étude docs/etudes/etude-bugs-theatraux.md
# §8 étage 1 et §11.6), DANS le conteneur `monde` : vrai bringup du robot, jeu.launch.py
# route:=chantiers scenario:=jeu-a1, sim NEUVE (B7 compte sur un sélecteur qui n'a vu aucun bug),
# corps sûr armé. La mesure se prend sur le corps simulé (joint_states, ground_truth/odom), sur la
# consigne finale des moteurs (`cmd_vel`), sur `face`, `robot_lights`, `audio`, `chat_prompt`, et au
# journal d'audio_node (robot.log). Ni modèle ni voix (CHAT=false suffit). Les verdicts sont dans
# bugs_verdicts.py (Python pur, testé sans ROS). Les durées et les pivots sont LUS dans les fichiers.
#
#   B7 D'ABORD, une fois (les bugs joués ensuite compteraient dans sa fréquence : 3 par 15 min),
#      Didier SUR SA ROUTE : aucune initiative impro éteinte (60 s : séquence, lubie, approche, bug,
#      geste, parole spontanée), aucun bug allumée sous le « stop » de David (20 s) ; après « go », un
#      bug sort seul (200 s au plus), annoncé 2 s avant sa halte. Puis le bug seul suivant (180 s au
#      moins après le premier) est coupé en plein pivot par « off » : roues à zéro en 0,5 s, et 60 s
#      sans reprise ni initiative ; David le relance par un « go ».
#      B8 (seul) : il s'arrête avant le premier pivot, pivote, repart seul.
#   B8 (page) : la même chose avec le bug le plus court lancé de la page ; R1 (route on) s'y mesure.
#   Route éteinte, pour chacun des fichiers de json/sequences/bugs-joues/, lancé par `animation` :
#   B1 le cou ou un bras parcourt au moins 10°
#   B2 chacun de ses sons est ordonné ET lancé par audio_node, sans erreur, 4 s au plus d'affilée
#      (43 s pour une danse, qui se joue sur une chanson)
#      (le SON ENTENDU n'est pas vérifié : la sim de la fumée n'a pas de carte son)
#   B3 visage et rubans affichent autre chose que « default »
#   B4 il tourne d'au moins 20°, l'essieu à 0,15 m au plus, finit à 20° au plus de son cap (modulo
#      360°, ramené à l'heure vraie si la sim traîne ; 10 % de la rotation nette s'il ne revient pas), à l'arrêt
#   B5 durée tenue à 1 s près, puis cou au centre, bras au repos, visage et rubans à « default »
#   B9 sa consigne arrive sur `chat_prompt`, une fois, à l'heure (aucune s'il n'en a pas d'écrite)
#   B6 rejoué, « stop » de la console en plein pivot : roues à zéro en moins de 0,5 s, le reste au
#      repos en moins de 1 s ; puis « go » et route coupée
#   Les roues, bug lancé de la page : R2 route off (mesuré sur le premier bug) ; R3 pendant un geste
#   (« avancer ») : arrêté d'abord, puis pivots purs ; R4 Route OFF et R5 curseur à 0 en plein pivot : zéro en 0,5 s
#   jusqu'à la fin prévue ; R6 sous un « stop » : aucune rotation ; B10 obstacle (cylindre posé puis
#   retiré) dans le cercle de pivot : la piste demande, les moteurs ne reçoivent rien.
# Une séquence de repos lancée par le sélecteur par-dessus une mesure la rend non jugeable : le bug
# est rejoué (3 essais). Une mesure absente est non jugeable aussi ; puis banc faux (sortie 1 si un
# rouge a déjà été constaté). Durée attendue : environ 16 min (7 bugs, 2 danses).
# Ligne finale : « === BUGS : N OK, K KO ». Sortie 0 = OK ; 1 = KO ; 2 = banc faux. Domaine 43.
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
NS="/${ROBOT_NAME:-didier}"
export NS
[ "${ROS_DOMAIN_ID:-}" = 43 ] || { echo "REFUS : ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-absent}, ce script ne tourne qu'en simulation (43)"; exit 2; }
for proc in jeu_node route_driver director animations_node audio_node servos_sim_node; do
  pgrep -f "/$proc\$|/$proc " >/dev/null || { echo "PRÉCONDITION : processus « $proc » absent (jeu.launch.py ?)"; exit 2; }
done

echo "=== bugs joués sous $NS/ $(date +%T) ==="
python3 - <<'PY'
import glob, json, math, os, re, subprocess, sys, time, wave
from itertools import takewhile
import rclpy, yaml
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.qos import DurabilityPolicy, QoSProfile
from sensor_msgs.msg import JointState
from theatre_interfaces.msg import StringTime
from theatre_contrats import corps_etat

sys.path.insert(0, "/home/ros2_ws/machines/sim")
import bugs_verdicts as v

NS = os.environ["NS"]
BUGS = "/home/ros2_ws/src/robot/json/sequences/bugs-joues"
AUDIOS = "/home/ros2_ws/src/robot/medias/audios"
JOURNAL = "/home/ros2_ws/log/robot.log"
ESSAIS = 3
ok = ko = 0
def verdict(bon, texte):
    global ok, ko
    print(("  ✅ " if bon else "  ❌ ") + texte, flush=True)
    ok, ko = (ok + 1, ko) if bon else (ok, ko + 1)

def banc_faux(texte):
    print("PRÉCONDITION : " + texte, flush=True)
    if ko:   # un rouge déjà constaté (un bras resté coincé, p. ex.) ne devient jamais un « banc faux »
        print("=== BUGS : %d OK, %d KO, interrompue ===" % (ok, ko), flush=True)
        sys.exit(1)
    sys.exit(2)

rclpy.init()
node = rclpy.create_node("validate_bugs", namespace=NS)
LATCHE = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
with open(os.path.join(get_package_share_directory("didier_jeu"), "config", "reglages.yaml"), encoding="utf-8") as f:
    AVANCE_PAROLE_S = yaml.safe_load(f)["bug"]["avance_parole_s"]
CURSEUR_REPOS = 0.5      # vitesse de route du launch, rendue après R5
OBSTACLE = "bug_obstacle"
releve = v.Releve()
haltes = []              # t des haltes demandées par le sélecteur (jeu/chat_move)
traces = []              # (ns de sim, (x, y, cap)) pour dériver la vitesse
t_ordre = [0.0]          # dernier ordre envoyé : un bug lancé dans la seconde qui suit serait coupé
dit = {}                 # dernière valeur des états latchés
journal = open(JOURNAL, encoding="utf-8", errors="replace")
journal.seek(0, os.SEEK_END)
reste = ""

def lire(m):
    try:
        return json.loads(m.msg)
    except ValueError:
        return m.msg.strip()   # route_state est un texte nu (« off »), comme le lit jeu_node

def noter(liste):
    return lambda m: liste.append((time.monotonic(), lire(m)))

def garder(cle):
    return lambda m: dit.__setitem__(cle, lire(m))

def sur_joints(m):
    t = time.monotonic()
    if tours:
        tours[-1][2] += 1
    if not releve.joints or t - releve.joints[-1][0] >= 0.02:
        releve.joints.append((t, {n: math.degrees(p) for n, p in zip(m.name, m.position)
                                  if n in v.ARTICULATIONS}))

def sur_odom(m):
    t = time.monotonic()
    p, q = m.pose.pose.position, m.pose.pose.orientation
    cap = math.degrees(math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2)))
    releve.poses.append((t, p.x, p.y, cap))
    ts_ns = m.header.stamp.sec * 10**9 + m.header.stamp.nanosec
    releve.temps_sim.append((t, ts_ns * 1e-9))
    vitesse = v.vitesse_derivee(traces, ts_ns, (p.x, p.y, cap))
    if vitesse:
        releve.vitesses.append((t,) + vitesse)

def sur_twist(liste):
    return lambda m: liste.append((time.monotonic(), m.linear.x, m.angular.z))

def sur_consigne(m):
    direction = lire(m) or {}
    releve.prompts.append((time.monotonic(), direction))
    dit_bug = direction.get("bug")
    if dit_bug:
        releve.consignes.append((time.monotonic(), dit_bug))

def sur_jeu_move(m):
    geste = lire(m) or {}
    releve.gestes.append((time.monotonic(), geste))
    if geste.get("cmd") == "halte":
        haltes.append(time.monotonic())

def sur_intention(m):
    dit["intention"] = lire(m) or {}
    releve.intentions.append((time.monotonic(), dit["intention"]))

node.create_subscription(StringTime, "animation_state", noter(releve.etats), LATCHE)
node.create_subscription(StringTime, "face", noter(releve.faces), 50)
node.create_subscription(StringTime, "robot_lights", noter(releve.lumieres), 50)
node.create_subscription(StringTime, "audio", noter(releve.audios), 50)
node.create_subscription(JointState, "joint_states", sur_joints, 10)
node.create_subscription(Odometry, "ground_truth/odom", sur_odom, 50)
node.create_subscription(Twist, "cmd_vel", sur_twist(releve.cmd), 50)
node.create_subscription(Twist, "cmd_vel_anim", sur_twist(releve.demande), 50)
node.create_subscription(StringTime, "chat_prompt", sur_consigne, 10)
node.create_subscription(StringTime, "jeu/chat_move", sur_jeu_move, 10)
node.create_subscription(StringTime, "jeu/intention", sur_intention, LATCHE)
node.create_subscription(StringTime, "jeu/impro_state", garder("impro"), LATCHE)
node.create_subscription(StringTime, "route_state", garder("route"), LATCHE)
node.create_subscription(StringTime, "rehearsal/state", garder("seance"), LATCHE)
node.create_subscription(StringTime, "corps_sur/etat", garder("corps_sur"), LATCHE)
pubs = {n: node.create_publisher(StringTime, n, 10)
        for n in ("animation", "jeu/console", "jeu/impro", "rehearsal/cmd", "rehearsal/chat_move", "route", "route_speed",
                  "face", "robot_lights")}
ABONNES = {"face": 2, "robot_lights": 2,   # publiés ET écoutés ici : notre propre abonnement ne compte pas
           "rehearsal/chat_move": 2}      # le sélecteur, et le régisseur pour le seul « stop » de David (T190)

def lire_journal():
    global reste
    t = time.monotonic()
    morceaux = (reste + journal.read()).split("\n")
    reste = morceaux.pop()
    for ligne in morceaux:
        ligne = re.sub(r"\x1b\[[0-9;]*m", "", ligne)
        if " audio_node " not in ligne:
            continue
        son = re.search(r"load sound .*/medias/audios/(\S+)", ligne)
        if son:
            releve.charges.append((t, son.group(1)))
        if " ERROR " in ligne:
            releve.erreurs.append((t, ligne))

tours = []               # [seconde, tours de boucle, joint_states reçus, plus long tour (s)] : l'épreuve suit-elle ?

def compter(debut_tour):
    fin_tour = time.monotonic()
    if not tours or tours[-1][0] != int(fin_tour):
        tours.append([int(fin_tour), 0, 0, 0.0])
    tours[-1][1] += 1
    tours[-1][3] = max(tours[-1][3], fin_tour - debut_tour)

def tourner(secondes, fini=None, chaque=None):
    """Écoute `secondes` au plus ; rend True dès que `fini()` l'est."""
    fin = time.monotonic() + secondes
    prochain = 0.0
    while time.monotonic() < fin:
        debut_tour = time.monotonic()
        rclpy.spin_once(node, timeout_sec=0.01)
        lire_journal()
        compter(debut_tour)
        if chaque and time.monotonic() >= prochain:
            chaque()
            prochain = time.monotonic() + 0.5
        if fini and fini():
            return True
    return False

def publier(topic, valeur):
    pubs[topic].publish(StringTime(msg=json.dumps(valeur), time=0, anim=False))
    return time.monotonic()

def etat():
    return releve.etats[-1][1] if releve.etats else None

# --- préconditions ------------------------------------------------------------------------
if not tourner(30.0, lambda: releve.joints and releve.poses and etat() is not None
               and "intention" in dit and "impro" in dit and "corps_sur" in dit and node.count_publishers(NS + "/chat_prompt")
               and all(p.get_subscription_count() >= ABONNES.get(n, 1) for n, p in pubs.items())):
    banc_faux("joint_states, ground_truth/odom, animation_state, jeu/intention, jeu/impro_state, corps_sur/etat, chat_prompt ou un "
              "abonné manquant en 30 s")
if not all(a in releve.joints[-1][1] for a in v.ARTICULATIONS):
    banc_faux("articulations absentes de joint_states : %s" % sorted(releve.joints[-1][1]))
fichiers = sorted(glob.glob(BUGS + "/*.json"))
if not fichiers:
    banc_faux("aucun bug dans " + BUGS)
# Visage et rubans posés au repos : sinon rien n'en dit l'état avant le premier bug, et « au repos »
# resterait faux (une séquence de repos ne touche ni l'un ni l'autre).
publier("face", "default")
publier("robot_lights", "default")
tourner(1.0)

# --- outils --------------------------------------------------------------------------------
fichiers = {os.path.basename(f)[:-5]: f for f in fichiers}
sequences = {}
for nom, chemin in fichiers.items():
    with open(chemin, encoding="utf-8") as f:
        sequences[nom] = json.load(f)
ids = list(fichiers)
duree = {n: s["duration"] / 1000.0 for n, s in sequences.items()}

def presence():
    publier("jeu/console", {"presence": True})

def ordre(topic, valeur):
    t_ordre[0] = publier(topic, valeur)
    return t_ordre[0]

def console(**o):
    return ordre("jeu/console", dict(o, presence=True))

def impro():
    return (dit.get("impro") or {}).get("impro")

def verrou():
    return (dit.get("intention") or {}).get("verrou")

def vx(sur_s=1.0):
    """Vitesses d'avance mesurées des `sur_s` dernières secondes."""
    depuis = time.monotonic() - sur_s
    # Par la fin : relire toute la liste à chaque tour affamait l'écoute sur un PC chargé (27/12).
    return [a for _, a, _ in takewhile(lambda r: r[0] >= depuis, reversed(releve.vitesses))][::-1]

def stop_console():
    t = console(cmd="stop")
    if not tourner(5.0, verrou, presence):
        banc_faux("le « stop » de la console ne pose pas de verrou")
    return t

def go_console():
    console(cmd="go")
    if not tourner(5.0, lambda: not verrou(), presence):
        banc_faux("le « go » de la console ne lève pas le verrou")
    tourner(1.0, chaque=presence)   # que le régisseur l'ait traité : sinon son « on » suivrait notre « off »

def couper_route():
    for _ in range(5):
        ordre("route", "off")
        tourner(1.0, chaque=presence)
        if dit.get("route") == "off":
            break
    else:
        banc_faux("route OFF jamais confirmée (route_state %r)" % dit.get("route"))

def attendre_qu_il_roule(secondes=60.0):
    """Sur sa route, vitesse mesurée, depuis une seconde pleine."""
    t0 = time.monotonic()
    def roule():
        recentes = vx()
        return dit.get("route") == "on" and len(recentes) >= 5 and min(recentes) >= v.ROULE_MS
    if not tourner(secondes, roule, presence):
        # Seconde par seconde, nombre de mesures et vitesse minimale : dit si Didier s'arrête sans
        # cesse ou si c'est l'épreuve qui n'entend plus rien.
        par_s = {}
        for t, a, _ in releve.vitesses:
            if t >= t0:
                par_s.setdefault(int(t - t0), []).append(a)
        print("  l'épreuve, par seconde, tours/joint_states/plus long tour (ms) : " + " ".join(
            "%d/%d/%.0f" % (n, j, 1000 * d) for _, n, j, d in tours[-20:]), flush=True)
        banc_faux("Didier ne roule pas sur sa route (route_state %r, verrou %r ; par seconde, mesures:vx min %s)"
                  % (dit.get("route"), verrou(),
                     " ".join("%d:%.2f" % (len(par_s.get(i, [])), min(par_s.get(i, [0.0])))
                              for i in range(int(secondes)))))

def rouler():
    ordre("route", "on")
    attendre_qu_il_roule()

def sortis(depuis):
    """Les bugs annoncés ou joués depuis `depuis`."""
    joues = [n for t, n in releve.etats if t >= depuis and n in ids]
    annonces = [i.get("cible") for t, i in releve.intentions if t >= depuis and i.get("action") == "bug"]
    return sorted(set(joues + annonces))

def jouer_route(nom, t0):
    """Attend la fin du bug puis sa reprise (au plus v.REPRISE_MAX_S), sans rien commander."""
    tourner(duree[nom] + 10.0, lambda: v.fenetre(releve, nom, t0)[1] is not None, presence)
    fin = v.fenetre(releve, nom, t0)[1]
    if fin is not None:
        tourner(v.REPRISE_MAX_S, lambda: any(t > fin and a >= v.ROULE_MS for t, a, _ in releve.vitesses), presence)

def attendre_pivot(nom, t0):
    """Jusqu'au milieu d'un pivot écrit dans le fichier, puis jusqu'à le mesurer. -> début du bug."""
    tourner(3.0, lambda: v.fenetre(releve, nom, t0)[0] is not None)
    debut = v.fenetre(releve, nom, t0)[0]
    if debut is None:
        return None
    instant, fin_pivot = v.instant_pivot(sequences[nom])
    tourner(debut + instant - time.monotonic(), chaque=presence)
    tourner(max(0.0, debut + fin_pivot + 1.0 - time.monotonic()),
            lambda: bool(releve.vitesses) and abs(releve.vitesses[-1][2]) >= v.W_PIVOT_RADS)
    return debut

def juge(titre, paire):
    """Un verdict non jugeable hors de la boucle des bugs : banc faux."""
    bon, detail = paire
    if bon is None:
        banc_faux(titre + " : " + detail)
    verdict(bon, titre + " : " + detail)

# --- B7 et B8 : il part seul, en route ------------------------------------------------------
eteint = impro() == "off"
ordre("rehearsal/cmd", "start")
if not tourner(20.0, lambda: (dit.get("seance") or {}).get("seance") == "en_cours", presence):
    banc_faux("la séance ne démarre pas (rehearsal/state %r)" % dit.get("seance"))
corps = corps_etat.lire_corps_sur(dit["corps_sur"])
if corps is None or corps.verrouille:
    banc_faux("corps sûr verrouillé ou illisible : %r" % dit["corps_sur"])
rouler()
print("  %s B7 impro éteinte : %g s d'écoute" % (time.strftime("%T"), v.ECOUTE_ETEINTE_S), flush=True)
t = time.monotonic()
tourner(v.ECOUTE_ETEINTE_S, chaque=presence)
sortis_eteint = v.initiatives(releve, t, time.monotonic())

stop_console()
# Le sélecteur refuse un « on » sans battement de présence : stop_console vient d'en envoyer.
ordre("jeu/impro", "on")
if not tourner(5.0, lambda: impro() == "on", presence):
    banc_faux("l'impro ne s'allume pas (jeu/impro_state %r)" % dit.get("impro"))
print("  %s B7 allumée sous « stop » : 20 s d'écoute" % time.strftime("%T"), flush=True)
t = time.monotonic()
tourner(20.0, chaque=presence)
sortis_verrou = sortis(t)

for essai in range(3):   # une visite d'objet finie (`arrived`) l'arrête aussi : un bug y part sans halte, à bon droit
    t = time.monotonic()
    go_console()
    attendre_qu_il_roule()
    print("  %s B7 permis, sur sa route : un bug attendu en 200 s au plus" % time.strftime("%T"), flush=True)
    tourner(200.0, lambda: any(n in ids for q, n in releve.etats if q >= t), presence)
    arrivee = dit.get("route") == "arrived"
    t_jeu, nom = next(((q, n) for q, n in releve.etats if q >= t and n in ids), (None, None))
    t_annonce = next((q for q, i in releve.intentions if q >= t and i.get("action") == "bug"
                      and i.get("cible") == nom), None)
    t_halte = next((q for q in haltes if t <= q <= t_jeu), None) if t_jeu else None
    if nom is None or t_halte is not None or not arrivee:
        break
paires = [v.b7_il_part_seul(eteint, sortis_eteint, sortis_verrou, t_annonce, t_halte, nom,
                              arrivee=arrivee)]
if t_halte is not None:
    jouer_route(nom, t_halte)
    print("  %s B7 le bug seul suivant, à couper par « off » : 300 s au plus" % time.strftime("%T"), flush=True)
    t = time.monotonic()
    tourner(300.0, lambda: any(q >= t and n in ids for q, n in releve.etats[-5:]), presence)
    coupe = next((n for q, n in releve.etats if q >= t and n in ids), None)
    if coupe is not None:
        attendre_pivot(coupe, t)
t_off = ordre("jeu/impro", "off")
if not tourner(5.0, lambda: impro() == "off", presence):
    paires.append((False, "« off » jamais confirmé (jeu/impro_state %r)" % dit.get("impro")))
if t_halte is not None:
    tourner(t_off + v.ECOUTE_ETEINTE_S + 0.3 - time.monotonic(), chaque=presence)
    paires.append(v.b7_eteinte_en_pivot(releve, coupe, t, t_off, t_off + v.ECOUTE_ETEINTE_S))
bons = [bon for bon, _ in paires]
juge("B7 il part seul", (False if False in bons else None if None in bons else True, " ; ".join(d for _, d in paires)))
if t_halte is None:
    verdict(False, "B8 il pile (seul) : aucun bug parti seul de sa route")
else:
    juge("B8 il pile (seul, %s)" % nom, v.b8_il_pile(releve, nom, t_halte, v.pivots(sequences[nom])[0][0]))
go_console()   # éteinte, un arrêt qu'il avait décidé seul n'a plus de reprise : c'est à David de le relancer
print("  l'épreuve suit : %s tours par seconde (médiane), %s au pire" % (
    sorted(n for _, n, _, _ in tours)[len(tours) // 2], min(n for _, n, _, _ in tours[1:-1])), flush=True)

court = min(ids, key=duree.get)
attendre_qu_il_roule()
tourner(1.5, chaque=presence)
t0 = publier("animation", court)
jouer_route(court, t0)
juge("B8 il pile (page, %s)" % court, v.b8_il_pile(releve, court, t0, v.pivots(sequences[court])[0][0]))
debut, fin = v.fenetre(releve, court, t0)
juge("R1 route on (%s)" % court, (None, "le bug n'a pas été vu en entier") if fin is None
     else v.roues_pivotent(releve, debut + v.pivots(sequences[court])[0][0], fin))

# --- B1 à B6 et B9, bug par bug, route éteinte ----------------------------------------------
couper_route()

def au_calme():
    """Coupe tout et attend le corps au repos, sans séquence, 0,5 s : la mesure part de là."""
    tourner(t_ordre[0] + v.STOP_AVANT_PILOTE_S - time.monotonic())
    for _ in range(ESSAIS):
        t = publier("animation", False)
        if tourner(10.0, lambda: etat() == "" and v.repos(releve, t + 0.1, t + 10.0, 0.5) is not None):
            return
    banc_faux("corps jamais au repos avant un bug (animation_state %r, %s)"
              % (etat(), releve.joints[-1][1]))

def durees_des(attendus):
    durees = {}
    for f in set(attendus):
        try:
            with wave.open(os.path.join(AUDIOS, f)) as w:
                durees[f] = w.getnframes() / w.getframerate()
        except (OSError, EOFError, wave.Error):
            pass
    return durees

def jouer(nom, duree_s):
    """Joué jusqu'au bout, route éteinte."""
    au_calme()
    t0 = publier("animation", nom)
    tourner(3.0, lambda: v.fenetre(releve, nom, t0)[0] is not None)
    debut = v.fenetre(releve, nom, t0)[0]
    if debut is not None:
        tourner(duree_s + 3.0, lambda: v.fenetre(releve, nom, t0)[1] is not None)
        tourner(v.DELAI_REPOS_FIN_S + v.TENUE_REPOS_S + 0.2)
    return t0

def juger(nom, t0, duree_s, attendus, durees):
    debut, fin = v.fenetre(releve, nom, t0)
    if debut is None:
        return [(False, "il n'a pas démarré")] * len(NOMS)
    autre = v.tronque(releve, nom, t0, duree_s)
    if autre:
        return [(None, "remplacé par la séquence de repos « %s »" % autre)] * len(NOMS)
    b5 = v.b5_il_finit_bien(releve, nom, t0, duree_s)
    fin = fin if fin is not None else debut + duree_s
    return [v.b1_il_bouge(releve, debut, fin), v.b2_il_fait_du_bruit(releve, attendus, durees, debut, fin,
                                  danse="danse" in sequences[nom]["types"]),
            v.b3_il_s_eclaire(releve, debut, fin), v.b4_les_roues_jouent(releve, debut, fin, v.rotation_nette(sequences[nom])), b5,
            v.b9_il_en_parle(releve, nom, t0, sequences[nom].get("direction_ms"), AVANCE_PAROLE_S, duree_s)]

def couper(nom):
    """Rejoué puis coupé en plein pivot par le « stop » de David : le verdict B6 (None = à rejouer)."""
    au_calme()
    t0 = publier("animation", nom)
    if attendre_pivot(nom, t0) is None:
        return False, "il n'a pas démarré"
    t_coupe = console(cmd="stop")
    tourner(v.DELAI_COUPURE_S + v.TENUE_REPOS_S + 0.2, chaque=presence)
    paire = v.b6_il_se_coupe(releve, nom, t0, t_coupe)
    # Sous son « stop » aucun bug ne joue : go, puis route éteinte pour la suite.
    tourner(1.0, verrou, presence)
    go_console()
    couper_route()
    return paire

NOMS = ("B1 il bouge", "B2 il fait du bruit", "B3 il s'éclaire", "B4 ses roues jouent", "B5 il finit bien",
        "B9 il en parle")
premier = None
for nom in ids:
    sequence = sequences[nom]
    duree_s = duree[nom]
    attendus = [a[1] for a in sequence.get("audios", []) if a[1] != "stop"]
    durees = durees_des(attendus)
    print("=== %s (%g s) %s ===" % (nom, duree_s, time.strftime("%T")), flush=True)
    for essai in range(ESSAIS):
        t0 = jouer(nom, duree_s)
        verdicts = juger(nom, t0, duree_s, attendus, durees)
        if all(bon is not None for bon, _ in verdicts):
            break
        print("  ⚠️ %s non jugeable (essai %d) : %s" % (nom, essai + 1,
              next(d for bon, d in verdicts if bon is None)), flush=True)
    else:
        banc_faux("%s : %d essais non jugeables" % (nom, ESSAIS))
    for titre, (bon, detail) in zip(NOMS, verdicts):
        verdict(bon, "%s %s : %s" % (titre, nom, detail))
    if premier is None:
        debut, fin = v.fenetre(releve, nom, t0)
        premier = True
        juge("R2 route off (%s)" % nom, (None, "le bug n'a pas été vu en entier") if fin is None
             else v.roues_pivotent(releve, debut, fin))
    for essai in range(ESSAIS):
        bon, detail = couper(nom)
        if bon is not None:
            break
        print("  ⚠️ %s B6 non jugeable (essai %d) : %s" % (nom, essai + 1, detail), flush=True)
    else:
        banc_faux("%s B6 : %d essais non jugeables" % (nom, ESSAIS))
    verdict(bon, "B6 il se coupe %s : %s" % (nom, detail))

# --- les roues : geste, Route OFF, curseur, stop, obstacle ----------------------------------
print("=== les roues %s ===" % time.strftime("%T"), flush=True)
# Le bug qui a le plus à pivoter après l'instant de la coupure : la fin prévue dit le plus.
long_ = max(ids, key=lambda n: v.reste_a_pivoter(sequences[n], v.instant_pivot(sequences[n])[0]))

au_calme()
rouler()
tourner(1.5, chaque=presence)
ordre("rehearsal/chat_move", {"cmd": "avancer", "metres": 3.0, "origine": "david"})
if not tourner(15.0, lambda: dit.get("route") == "goto" and vx(0.5) and min(vx(0.5)) >= v.V_NULLE_MS, presence):
    banc_faux("le geste « avancer » ne roule pas (route_state %r)" % dit.get("route"))
tourner(1.5, chaque=presence)     # plus de STOP_AVANT_S après son ordre : sinon il couperait le bug
t0 = publier("animation", court)
tourner(duree[court] + 2.0, chaque=presence)
juge("R3 pendant un geste (%s)" % court, v.r3_geste(releve, court, t0, duree[court],
                                                          v.pivots(sequences[court])[0][0]))
stop_console()          # le geste suspendu ne doit pas repartir derrière
go_console()
couper_route()

def coupe_en_pivot(titre, topic, valeur):
    au_calme()
    rouler()
    tourner(1.5, chaque=presence)
    t0 = publier("animation", long_)
    debut = attendre_pivot(long_, t0)
    if debut is None:
        banc_faux(titre + " : le bug n'a pas démarré")
    t_coupe = ordre(topic, valeur)
    tourner(debut + duree[long_] - time.monotonic() + 0.3, chaque=presence)
    juge("%s (%s)" % (titre, long_), v.r_coupe_en_pivot(releve, t_coupe, debut + duree[long_]))

coupe_en_pivot("R4 Route OFF en plein pivot", "route", "off")
coupe_en_pivot("R5 curseur à 0 en plein pivot", "route_speed", 0.0)
ordre("route_speed", CURSEUR_REPOS)
couper_route()

au_calme()
stop_console()
tourner(t_ordre[0] + v.STOP_AVANT_PILOTE_S - time.monotonic(), chaque=presence)
t0 = publier("animation", court)
tourner(duree[court] + 1.0, chaque=presence)
juge("R6 sous un « stop » (%s)" % court, v.r6_sous_stop(releve, court, t0, t0 + duree[court]))
go_console()
couper_route()

# B10 : un cylindre posé 0,62 m devant base_link (dans le cercle de pivot, hors de la caisse).
def gz(service, type_, requete):
    r = subprocess.run(["gz", "service", "-s", "/world/stage/" + service, "--reqtype", type_,
                        "--reptype", "gz.msgs.Boolean", "--timeout", "3000", "--req", requete],
                       capture_output=True, text=True, timeout=15)
    return "data: true" in r.stdout

def pivot_possible(attendu):
    return (dit.get("corps_sur") or {}).get("pivot_possible") is attendu

au_calme()
_, x, y, cap = releve.poses[-1]
forme = "<geometry><cylinder><radius>0.08</radius><length>0.5</length></cylinder></geometry>"
sdf = ("<sdf version='1.9'><model name='%s'><static>true</static><link name='l'><collision name='c'>%s</collision>"
       "<visual name='v'>%s</visual></link></model></sdf>" % (OBSTACLE, forme, forme))
try:
    if not gz("create", "gz.msgs.EntityFactory", 'sdf: "%s", pose: {position: {x: %f, y: %f, z: 0.25}}'
              % (sdf, x + 0.62 * math.cos(math.radians(cap)), y + 0.62 * math.sin(math.radians(cap)))):
        banc_faux("B10 : gz refuse de poser l'obstacle")
    if not tourner(10.0, lambda: pivot_possible(False), presence):
        banc_faux("B10 : le corps sûr ne voit pas l'obstacle (pivot_possible %r)"
                  % (dit.get("corps_sur") or {}).get("pivot_possible"))
    t0 = publier("animation", court)
    tourner(duree[court] + 2.0, chaque=presence)
    juge("B10 il ne force pas (%s)" % court, v.b10_il_ne_force_pas(releve, court, t0, duree[court]))
finally:
    gz("remove", "gz.msgs.Entity", 'name: "%s", type: MODEL' % OBSTACLE)

publier("animation", False)
node.destroy_node()
rclpy.shutdown()
print("=== BUGS : %d OK, %d KO %s ===" % (ok, ko, time.strftime("%H:%M:%S")), flush=True)
sys.exit(0 if ko == 0 else 1)
PY
