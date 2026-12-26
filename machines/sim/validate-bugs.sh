#!/bin/bash
# BUGS — les bugs joués, joués pour de vrai dans la sim (étude docs/etudes/etude-bugs-theatraux.md
# §8, étage 1), DANS le conteneur `monde` : vrai bringup du robot, jeu.launch.py route:=chantiers
# scenario:=jeu-a1, sim NEUVE (B7 compte sur un sélecteur qui n'a vu aucun bug), corps sûr armé.
# La mesure se prend sur le corps simulé (joint_states, ground_truth/odom), sur les topics `face`,
# `robot_lights`, `audio`, et au journal d'audio_node (robot.log) pour les sons réellement lancés.
# Les verdicts sont dans bugs_verdicts.py (Python pur, testé sans ROS).
#
#   B7 D'ABORD, une fois (les bugs joués ensuite compteraient dans sa fréquence : 3 par 15 min) :
#      séance lancée, route jamais mise (Didier arrêté sans verrou) ; rien ne sort interrupteur éteint
#      (20 s), ni allumé sous le « stop » de David (20 s) ; après « go », un bug sort
#      (arrêté par un « stop » qu'il propose lui-même) seul en 100 s au plus, annoncé 2 s avant. Puis interrupteur éteint.
#   Pour chacun des huit fichiers de json/sequences/bugs-joues/, lancé par le topic `animation` :
#   B1 le cou ou un bras parcourt au moins 10°
#   B2 chacun de ses sons est ordonné ET lancé par audio_node, sans erreur, 4 s au plus d'affilée
#      (le SON ENTENDU n'est pas vérifié : la sim de la fumée n'a pas de carte son)
#   B3 visage et rubans affichent autre chose que « default »
#   B4 aucune consigne de roue non nulle, position et cap inchangés
#   B5 durée tenue à 1 s près, puis cou au centre, bras au repos, visage et rubans à « default »
#   B6 rejoué, coupé vers le milieu (`animation` false) : « stop » au son, corps, visage et rubans
#      au repos en moins de 1 s
# Une séquence de repos lancée par le sélecteur par-dessus une mesure la rend non jugeable : le bug
# est rejoué (3 essais), puis banc faux (sortie 1 si un rouge a déjà été constaté). Durée : environ 5 min (1 à 2 min de B7, 4 min de bugs).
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
import glob, json, math, os, re, sys, time, wave
import rclpy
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
releve = v.Releve()
dit = {}                 # dernière valeur des états latchés
intentions = []          # (t, intention du sélecteur)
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
    if not releve.joints or t - releve.joints[-1][0] >= 0.02:
        releve.joints.append((t, {n: math.degrees(p) for n, p in zip(m.name, m.position)
                                  if n in v.ARTICULATIONS}))

def sur_odom(m):
    t = time.monotonic()
    if not releve.poses or t - releve.poses[-1][0] >= 0.05:
        p, q = m.pose.pose.position, m.pose.pose.orientation
        cap = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2))
        releve.poses.append((t, p.x, p.y, math.degrees(cap)))

def sur_roues(m):
    releve.roues.append((time.monotonic(), m.linear.x, m.angular.z))

def sur_intention(m):
    dit["intention"] = lire(m)
    intentions.append((time.monotonic(), dit["intention"]))

node.create_subscription(StringTime, "animation_state", noter(releve.etats), LATCHE)
node.create_subscription(StringTime, "face", noter(releve.faces), 50)
node.create_subscription(StringTime, "robot_lights", noter(releve.lumieres), 50)
node.create_subscription(StringTime, "audio", noter(releve.audios), 50)
node.create_subscription(JointState, "joint_states", sur_joints, 10)
node.create_subscription(Odometry, "ground_truth/odom", sur_odom, 10)
node.create_subscription(Twist, "cmd_vel", sur_roues, 50)
node.create_subscription(Twist, "cmd_vel_anim", sur_roues, 50)
node.create_subscription(StringTime, "jeu/intention", sur_intention, LATCHE)
node.create_subscription(StringTime, "route_state", garder("route"), LATCHE)
node.create_subscription(StringTime, "rehearsal/state", garder("seance"), LATCHE)
node.create_subscription(StringTime, "corps_sur/etat", garder("corps_sur"), LATCHE)
pubs = {n: node.create_publisher(StringTime, n, 10)
        for n in ("animation", "jeu/console", "rehearsal/cmd", "rehearsal/chat_move", "route", "face", "robot_lights")}
ECOUTES = ("face", "robot_lights")   # publiés ET écoutés ici : notre propre abonnement ne compte pas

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

def tourner(secondes, fini=None, chaque=None):
    """Écoute `secondes` au plus ; rend True dès que `fini()` l'est."""
    fin = time.monotonic() + secondes
    prochain = 0.0
    while time.monotonic() < fin:
        rclpy.spin_once(node, timeout_sec=0.01)
        lire_journal()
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
               and "intention" in dit and "corps_sur" in dit
               and all(p.get_subscription_count() >= (2 if n in ECOUTES else 1) for n, p in pubs.items())):
    banc_faux("joint_states, ground_truth/odom, animation_state, jeu/intention, corps_sur/etat ou un "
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

# --- B7 : il part seul --------------------------------------------------------------------
def presence():
    publier("jeu/console", {"presence": True})

def console(**ordre):
    publier("jeu/console", dict(ordre, presence=True))

def a_l_arret(quand):
    """Route jamais mise (off du démarrage) : Didier est arrêté SANS verrou. Ne jamais envoyer « off » :
    une route coupée par David vaut un « stop », et aucun bug ne part (vu en sim le 25/12)."""
    if not tourner(5.0, lambda: dit.get("route") == "off" and not (dit.get("intention") or {}).get("verrou"), presence):
        banc_faux("%s : Didier pas arrêté sans verrou (route_state %r, verrou %r) ; sim neuve ?"
                  % (quand, dit.get("route"), (dit.get("intention") or {}).get("verrou")))

def sortis(depuis):
    """Les bugs annoncés ou joués depuis `depuis`."""
    ids = [os.path.basename(f)[:-5] for f in fichiers]
    joues = [n for t, n in releve.etats if t >= depuis and n in ids]
    annonces = [i.get("cible") for t, i in intentions if t >= depuis and i and i.get("action") == "bug"]
    return sorted(set(joues + annonces))

eteint = (dit["intention"] or {}).get("bugs_seuls") is False
publier("rehearsal/cmd", "start")
if not tourner(20.0, lambda: (dit.get("seance") or {}).get("seance") == "en_cours", presence):
    banc_faux("la séance ne démarre pas (rehearsal/state %r)" % dit.get("seance"))
a_l_arret("séance lancée")
corps = corps_etat.lire_corps_sur(dit["corps_sur"])
if corps is None or corps.verrouille:
    banc_faux("corps sûr verrouillé ou illisible : %r" % dit["corps_sur"])
print("  %s B7 interrupteur éteint : 20 s d'écoute" % time.strftime("%T"), flush=True)
t = time.monotonic()
tourner(20.0, chaque=presence)
sortis_eteint = sortis(t)

console(cmd="stop")
if not tourner(5.0, lambda: (dit.get("intention") or {}).get("verrou"), presence):
    banc_faux("le « stop » de la console ne pose pas de verrou")
console(cmd="bugs_seuls", actif=True)
if not tourner(5.0, lambda: (dit.get("intention") or {}).get("bugs_seuls") is True, presence):
    banc_faux("l'interrupteur « bugs tout seuls » ne s'allume pas")
print("  %s B7 allumé sous « stop » : 20 s d'écoute" % time.strftime("%T"), flush=True)
t = time.monotonic()
tourner(20.0, chaque=presence)
sortis_verrou = sortis(t)

t = time.monotonic()
console(cmd="go")
if not tourner(5.0, lambda: not (dit.get("intention") or {}).get("verrou"), presence):
    banc_faux("le « go » de la console ne lève pas le verrou")
print("  %s B7 permis : un bug attendu en 100 s au plus" % time.strftime("%T"), flush=True)
ids = [os.path.basename(f)[:-5] for f in fichiers]
# Le « go » relance la route, et un bug ne part qu'à l'arrêt, s'il finit avant la reprise (tirée entre 10
# et 40 s). Attendre une envie de s'arrêter laissait le hasard décider : fumée du 25/12, arrêt de 5 s, aucun
# bug, à raison. Le « stop » qu'il propose lui-même l'arrête sans verrou ; redit toutes les 20 s, jamais
# pendant un bug annoncé (il le couperait).
for _ in range(5):
    if (dit.get("intention") or {}).get("action") != "bug" and etat() not in ids:
        publier("rehearsal/chat_move", {"cmd": "stop", "origine": "didier"})
    if tourner(20.0, lambda: etat() in ids, presence):
        break
t_jeu, nom = next(((q, n) for q, n in releve.etats if q >= t and n in ids), (None, None))
t_annonce = next((q for q, i in intentions if q >= t and i and i.get("action") == "bug"
                  and i.get("cible") == nom), None)
if t_jeu is None and etat() is None:
    banc_faux("animation_state jamais reçu")
bon, detail = v.b7_il_part_seul(eteint, sortis_eteint, sortis_verrou, t_annonce, t_jeu, nom)
verdict(bon, "B7 il part seul : " + detail)
console(cmd="bugs_seuls", actif=False)
# Après « go », Didier finit par repartir de lui-même : route coupée pour B1 à B6 (son verrou n'empêche
# pas un bug lancé par le topic).
for _ in range(5):
    publier("route", "off")
    if tourner(1.0, lambda: dit.get("route") == "off", presence):
        break
else:
    banc_faux("route OFF jamais confirmée (route_state %r)" % dit.get("route"))

# --- B1 à B6, bug par bug ------------------------------------------------------------------
def au_calme():
    """Coupe tout et attend le corps au repos, sans séquence, 0,5 s : la mesure part de là."""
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
    """Joué jusqu'au bout : les verdicts B1 à B5 (None = à rejouer)."""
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
        return [(False, "il n'a pas démarré")] * 5
    autre = v.tronque(releve, nom, t0, duree_s)
    if autre:
        return [(None, "remplacé par la séquence de repos « %s »" % autre)] * 5
    b5 = v.b5_il_finit_bien(releve, nom, t0, duree_s)
    fin = fin if fin is not None else debut + duree_s
    return [v.b1_il_bouge(releve, debut, fin), v.b2_il_fait_du_bruit(releve, attendus, durees, debut, fin),
            v.b3_il_s_eclaire(releve, debut, fin), v.b4_il_ne_roule_pas(releve, debut, fin), b5]

def couper(nom, duree_s):
    """Rejoué puis coupé au milieu : le verdict B6 (None = à rejouer)."""
    au_calme()
    t0 = publier("animation", nom)
    tourner(3.0, lambda: v.fenetre(releve, nom, t0)[0] is not None)
    debut = v.fenetre(releve, nom, t0)[0]
    if debut is None:
        return False, "il n'a pas démarré"
    # Vers le milieu, dès que le corps est loin du repos (entre 0,4 et 0,6 de la durée) : il y a
    # alors quelque chose à ramener.
    tourner(debut + 0.4 * duree_s - time.monotonic())
    tourner(0.2 * duree_s, lambda: any(abs(p - v.REPOS_DEG) >= v.MOUVEMENT_MIN_DEG
                                       for p in releve.joints[-1][1].values()))
    t_coupe = publier("animation", False)
    tourner(v.DELAI_COUPURE_S + v.TENUE_REPOS_S + 0.2)
    return v.b6_il_se_coupe(releve, nom, t0, t_coupe)

NOMS = ("B1 il bouge", "B2 il fait du bruit", "B3 il s'éclaire", "B4 il ne roule pas", "B5 il finit bien")
for chemin in fichiers:
    nom = os.path.basename(chemin)[:-5]
    with open(chemin, encoding="utf-8") as f:
        sequence = json.load(f)
    duree_s = sequence["duration"] / 1000.0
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
        banc_faux("%s : une séquence de repos a gâché %d essais" % (nom, ESSAIS))
    for titre, (bon, detail) in zip(NOMS, verdicts):
        verdict(bon, "%s %s : %s" % (titre, nom, detail))
    for essai in range(ESSAIS):
        bon, detail = couper(nom, duree_s)
        if bon is not None:
            break
        print("  ⚠️ %s B6 non jugeable (essai %d) : %s" % (nom, essai + 1, detail), flush=True)
    else:
        banc_faux("%s B6 : une séquence de repos a gâché %d essais" % (nom, ESSAIS))
    verdict(bon, "B6 il se coupe %s : %s" % (nom, detail))

publier("animation", False)
node.destroy_node()
rclpy.shutdown()
print("=== BUGS : %d OK, %d KO %s ===" % (ok, ko, time.strftime("%H:%M:%S")), flush=True)
sys.exit(0 if ko == 0 else 1)
PY
