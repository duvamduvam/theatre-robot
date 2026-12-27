#!/bin/bash
# OBJ — épreuves du TABLEAU DES OBJETS (lot O1, 18/11 ; étude docs/etudes/etude-objets-vus-et-carte.md
# §10, épreuves 1, 2 et 4), DANS le conteneur `monde` : monde `chantiers`, vrai bringup du robot,
# jeu.launch.py route:=chantiers scenario:=jeu-a1 (régisseur + sélecteur de jeu),
# objets_node dans le conteneur `vision` (vision.launch.py). ZÉRO jeton : pas de tête ; le pilote
# joue la BOUCHE en publiant sur rehearsal/chat_move ce que chat_node publierait : le geste passe
# par LA garde de la bouche, theatre_contrats.objets.garde_geste — le code même qu'appelle
# chat_node (ConversationEngine._local_refusal), pas une copie (revue O1, 19/11) — sur le tableau
# capturé ; l'id résolu est joint comme le fait chat_node. Séance NON
# démarrée, route jamais coupée par commande (cause « boot ») : le régisseur accepte les gestes,
# et le « go » de reprise du sélecteur est ignoré hors séance — Didier ne repart pas seul.
#
# E1 « montre-moi le banc », il est là : Didier à (32,5 ; 0), cap 25° ; aller_voir banc
#   Lot S4-f (14/12, T118) : distances et arrêt se prennent au BORD de l'emprise rectangle du banc
#   (chantiers.yaml : x de 35,28 à 37,12, y de 2,155 à 2,665) ; vu de (32,5 ; 0) comme de (14 ; 0), le
#   point du bord le plus proche est son coin (35,28 ; 2,155). Avant : au centre (36,2 ; 2,496).
#   E1a le tableau dit le banc ICI, atteignable, à 3,5 m (± 0,3) de son bord, emprise publiée 0
#   E1b la garde de la bouche le laisse passer ; l'ordre du sélecteur (jeu/chat_move) et la réponse
#       du régisseur portent l'id « carte/banc », accepté ; route_goto vise le coin (35,28 ; 2,155),
#       standoff 1,5 = max(plancher 1,5 ; garde du corps sûr 0,90 + marge 0,5) depuis le bord
#       (A0-4, 22/11 : hors de la bande ARRET)
#   E1c arrivée (route_goto_result « arrived » du même ordre) en ≤ 60 s
#   E1d arrêt à 1,5 m ± 0,3 du bord du banc ET SANS CONTACT : au moins 0,2 m de jeu entre le bord et
#       le rayon balayé de Didier (0,5), soit ≥ 0,7 m du bord — à 0,5 m ils se touchent, KO.
#       Pose FINALE : goto.py ne recule jamais et finit par un pivot sur place (FACE) — le centre
#       de Didier n'est jamais plus près de l'objet qu'à l'arrêt.
#   E1e face au point visé (± 10°)
# E2 « le banc », il est loin (séance du 15/11, puis du 09/12) : Didier à (14 ; −1,7), cap 0 — de
#    (14 ; 0), la ligne droite frôle la poubelle et T166 la refuse, à raison (fumée du 27/12). Jusqu'au
#    09/12 le banc à 22 m était refusé « connu, pas ici », zéro roue. DÉCISION DU 09/12 AU SOIR (T115,
#    étude S4 §9) : plus de refus a priori, Didier y va PAR ÉTAPES d'au plus 10 m et réévalue à chaque
#    arrêt. E2 grave ce contrat-là ; les roues restent bornées par étape et par goto.py, inchangés.
#   E2a le tableau dit le banc connu, PAS ICI, 21,6 m (± 0,3, au bord) devant, ni en vue ni
#       atteignable, mais `par_etapes` (position sûre, au-delà de 10 m, en deçà de 40 m)
#   E2b la GARDE de la bouche (garde_geste, le code de chat_node) le laisse passer (id carte/banc) ; le
#       sélecteur répond « accepted » + par_etapes, distance_m 21,6 (± 0,3), en ≤ 1 s — jamais « dropped »
#   E2c UNE première étape : aller_voir carte/banc marqué etape 1 au régisseur, accepté avec
#       derniere = false ; route_goto vise le coin du banc avec un arrêt ≥ distance au bord − 10 m
#       (11,6 ± 0,3 attendu) — une étape ne fait que RACCOURCIR le geste ; un seul ordre de roues
#       jusqu'à la fin de cette étape
#   E2d roues bornées POUR CETTE ÉTAPE : arrivée (route_goto_result « arrived ») en ≤ 75 s, Didier
#       s'est rapproché du banc de 5 à 10,5 m (10 m + tolérance d'arrivée 0,3 + lecture 0,2), déplacé
#       d'au plus 10,5 m, parcours de goto ≤ 10,5 m, et reste au moins à l'arrêt visé − 0,5 m du banc
#   E2e réévaluation : l'étape 2 (etape 2) ne part qu'APRÈS la fin de l'étape 1 (tableau relu), en
#       ≤ 3 s (tolérance de 50 ms sur l'ordre de réception, T127). (E4 la coupe ensuite par un nouvel ordre.)
#   E2f-E2h AU-DELÀ DE 40 m (relecture Fable T115, point 2 : la borne de goto.py) — « le vélo »,
#       44,3 m devant (au bord), depuis (14 ; 0) ; la demande part quand même sur rehearsal/chat_move (une
#       bouche dont la garde aurait sauté : on éprouve la SECONDE ligne, le sélecteur) :
#   E2f le tableau le dit connu, pas ici, ni atteignable NI par_etapes ; la garde de la bouche refuse :
#       dropped / pas_ici (jamais « j'y vais »)
#   E2g réponse du sélecteur : dropped / pas_ici, distance_m 44,3 (± 0,3), en ≤ 1 s, jamais accepted
#   E2h zéro ordre (jeu/chat_move, route_goto) et zéro roue : cmd_vel_follow nul, < 0,05 m en 8 s
# E4 une seule vérité, 10 gestes (aller_voir et tour_de, noms et alias), Didier replacé à (14 ; 0)
#    avant chacun, un geste toutes les 12 s (lot S1 : un geste de la bouche est un ordre, sans
#    réfractaire ; l'écart de 12 s est gardé)
#   E4a les 10 gestes acceptés par le régisseur
#   E4b même id dans la demande de la bouche, l'ordre du sélecteur (jeu/chat_move) et la réponse du
#       régisseur, pour les 10
#   E4c même id dans le journal du sélecteur (ordre, lot S1 ; « offre » avant) et celui du régisseur
#       (aller_voir / tour_de)
# E5 « viens par ici » (lot T101, 15/12) : le partenaire de scène mené en (4 ; -3) par sim/partenaire_cmd
#    (le chemin des flèches de la page), Didier en (0 ; 0) cap 0, aller_voir « moi » par la garde de la bouche
#   E5a le tableau porte l'objet `partenaire` (emprise 0,25, atteignable) à la position PUBLIÉE sur
#       scene/partenaire (± 0,05), « moi » résolu, garde passée
#   E5b id `partenaire` porté par le sélecteur et le régisseur (accepted) ; route_goto vers sa position,
#       arrêt 1,65 m (0,25 + garde du corps sûr 0,90 + 0,5)
#   E5c arrivée en ≤ 60 s, centre de Didier à 1,2 à 2,1 m du centre du partenaire (attendu 1,65 à 1,95)
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
NS="/${ROBOT_NAME:-didier}"
source /home/ros2_ws/captures.sh
RDIR=/home/ros2_ws/log/rehearsal

# --- PRÉCONDITIONS (banc faux = code 2, jamais un verdict) ------------------------------------
for proc in jeu_node route_driver director twist_deadman objets_node partenaire_sim_node; do
  pgrep -f "/$proc\$|/$proc " >/dev/null || { echo "PRÉCONDITION : processus « $proc » absent (jeu.launch.py ? vision.launch.py ?)"; exit 2; }
done
MODELES=$(timeout 10 gz model --list 2>/dev/null)
grep -q titan_grise <<<"$MODELES" || { echo "PRÉCONDITION : modèle titan_grise absent (WORLD=chantiers ?)"; exit 2; }
grep -q partenaire <<<"$MODELES" || { echo "PRÉCONDITION : modèle partenaire absent (monde d'avant T101 ?)"; exit 2; }
RJ=$(ls -t $RDIR/*_jeu-a1.jsonl 2>/dev/null | head -1)
rpid=$(basename "$RJ" 2>/dev/null | cut -d_ -f3)
[ -n "$rpid" ] && kill -0 "$rpid" 2>/dev/null || { echo "PRÉCONDITION : aucun régisseur vivant avec le scénario jeu-a1"; exit 2; }

capture_demarrer objets \
  --journal $NS/jeu/chat_move=theatre_interfaces/msg/StringTime \
  --journal $NS/rehearsal/chat_move_reply=theatre_interfaces/msg/StringTime \
  --journal $NS/route_goto=theatre_interfaces/msg/StringTime \
  --journal $NS/route_goto_result=theatre_interfaces/msg/StringTime \
  --journal $NS/jeu/journal=theatre_interfaces/msg/StringTime \
  --journal $NS/cmd_vel_follow=geometry_msgs/msg/Twist \
  --dernier $NS/scene/objets=theatre_interfaces/msg/StringTime,latche \
  --dernier $NS/scene/partenaire=theatre_interfaces/msg/StringTime \
  --dernier $NS/route_state=theatre_interfaces/msg/StringTime,latche \
  --dernier $NS/ground_truth/odom=nav_msgs/msg/Odometry

echo "=== OBJ : pilote (E1, E2, E4, E5) $(date +%T) ==="
python3 - "$CAP" "$NS" <<'EOF'
"""Pilote : AGIT seulement (téléporte, publie comme la bouche) ; il lit les captures de
l'enregistreur pour décider QUAND agir, jamais par une souscription à lui."""
import json, math, subprocess, sys, time
from pathlib import Path
import rclpy
from rclpy.node import Node
from theatre_interfaces.msg import StringTime
from theatre_contrats import objets
from theatre_contrats import partenaire as partenaire_contrat

CAP, NS = Path(sys.argv[1]), sys.argv[2]
ESPACEMENT_S = 12.0          # > refractaire_s.deplacement (10 s) du sélecteur
# 10 gestes vus de (14 ; 0) cap 0 : objets à portée (carrousel 2,2 m, table_basse 4,3, elephant 5,6,
# poster_bizarre 8,8 ; tours : table_basse, poster_bizarre), noms ET alias de chantiers.yaml.
GESTES = [("aller_voir", "carrousel", None), ("aller_voir", "la table basse", None),
          ("tour_de", "table_basse", "gauche"), ("aller_voir", "éléphant", None),
          ("aller_voir", "poster", None), ("tour_de", "poster_bizarre", "droite"),
          ("aller_voir", "manège", None), ("aller_voir", "petite table", None),
          ("aller_voir", "affiche", None), ("tour_de", "la table basse", "droite")]
# E5 (T101) : le partenaire part de (-3 ; -3) (partenaire_logic.DEPART) et longe y = -3 jusqu'ici : 5 m
# devant-droite de Didier en (0 ; 0), à 3 m du tracé (couloir 5 m), loin des autres objets, jamais sur Didier.
PARTENAIRE_CIBLE = (4.0, -3.0)
# 0,5 m : la position lue a jusqu'à ~0,35 s de retard (5 Hz + capture) ; plus serré, il oscillerait. La
# mesure se fait contre la position PUBLIÉE, pas contre la cible.
PARTENAIRE_TOL_M = 0.5
marques = {"gestes": []}


class Echec(Exception):
    pass


def dernier(topic):
    try:
        return json.loads((CAP / "dernier" / (NS + "/" + topic).strip("/").replace("/", "__")
                           ).with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def pose():
    d = dernier("ground_truth/odom")
    if d is None:
        return None
    p = d["payload"]["pose"]["pose"]
    q = p["orientation"]
    cap = math.atan2(2.0 * (q["w"] * q["z"] + q["x"] * q["y"]), 1.0 - 2.0 * (q["y"] ** 2 + q["z"] ** 2))
    return p["position"]["x"], p["position"]["y"], math.degrees(cap)


def tableau():
    d = dernier("scene/objets")
    return objets.decoder(d["payload"]["msg"]) if d else None


def partenaire():
    """Dernière position PUBLIÉE du partenaire (scene/partenaire : ce que son nœud vient de poser)."""
    d = dernier("scene/partenaire")
    return list(partenaire_contrat.lire_position(d["payload"]["msg"])) if d else None


def issues(nom, depuis):
    """Les route_goto_result de `nom` depuis `depuis`, lus dans le journal de l'enregistreur (vidé à
    chaque ligne) : [(stamp, payload)]."""
    out = []
    try:
        with open(CAP / "journal.jsonl", encoding="utf-8") as f:
            for l in f:
                try:
                    d = json.loads(l)
                    v = json.loads(d["payload"]["msg"])
                except (ValueError, KeyError, TypeError):
                    continue
                if d["topic"] == NS + "/route_goto_result" and d["stamp"] >= depuis and isinstance(v, dict) \
                        and v.get("name") == nom:
                    out.append((d["stamp"], v))
    except OSError:
        pass
    return out


class Pilote(Node):
    def __init__(self):
        super().__init__("validate_objets", namespace=NS)
        self.pub = self.create_publisher(StringTime, "rehearsal/chat_move", 10)
        self.fleches = self.create_publisher(StringTime, "sim/partenaire_cmd", 10)
        self.pret = False

    def dormir(self, s):
        fin = time.monotonic() + s
        while time.monotonic() < fin:
            rclpy.spin_once(self, timeout_sec=min(0.1, max(0.0, fin - time.monotonic())))

    def attendre(self, cond, delai, quoi):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            if cond():
                return
            self.dormir(0.2)
        raise Echec(f"{quoi} : pas dans les {delai:g} s")

    def bouche(self, intent):
        """UN message sur rehearsal/chat_move (comme chat_node), après appariement du sélecteur."""
        if not self.pret:
            # Deux abonnés : le sélecteur, et le régisseur qui n'y retient que le « stop » de David (T190).
            self.attendre(lambda: self.pub.get_subscription_count() >= 2, 10, f"abonnés de {NS}/rehearsal/chat_move")
            self.dormir(1.0)    # découverte DDS asymétrique : 1 s de grâce au premier usage
            self.pret = True
        self.pub.publish(StringTime(msg=json.dumps(intent, ensure_ascii=False), time=0, anim=False))
        return time.time()

    def mener_partenaire(self, x, y, delai=40.0):
        """Le partenaire mené en (x ; y) comme aux flèches de la page (10 Hz, direction par axe), en
        relisant la position qu'il PUBLIE ; arrivé à PARTENAIRE_TOL_M près : {0, 0}, arrêt immédiat."""
        self.attendre(lambda: self.fleches.get_subscription_count() >= 1 and partenaire() is not None, 10,
                      f"partenaire_sim_node abonné à {NS}/sim/partenaire_cmd et scene/partenaire publié")
        fin = time.monotonic() + delai
        while True:
            px, py = partenaire()
            dx = 0 if abs(x - px) <= PARTENAIRE_TOL_M else (1 if x > px else -1)
            dy = 0 if abs(y - py) <= PARTENAIRE_TOL_M else (1 if y > py else -1)
            self.fleches.publish(StringTime(msg=partenaire_contrat.encoder_commande(dx, dy), time=0, anim=False))
            if dx == dy == 0:
                break
            if time.monotonic() > fin:
                raise Echec(f"partenaire pas mené en ({x} ; {y}) en {delai:g} s (il est en ({px} ; {py}))")
            self.dormir(0.1)
        self.dormir(1.5)        # le tableau republie (1 Hz) la position posée

    def placer(self, x, y, cap_deg):
        """Téléporte Didier puis attend que la pose ET le tableau l'aient vu (≤ 10 s)."""
        yaw = math.radians(cap_deg)
        req = (f'name: "dadou_robot", position: {{x: {x}, y: {y}, z: 0.3}}, '
               f'orientation: {{z: {math.sin(yaw / 2)}, w: {math.cos(yaw / 2)}}}')
        subprocess.run(["timeout", "10", "gz", "service", "-s", "/world/stage/set_pose", "--reqtype", "gz.msgs.Pose",
                        "--reptype", "gz.msgs.Boolean", "--timeout", "3000", "--req", req], capture_output=True)

        def vu():
            p, t = pose(), tableau()
            return (p is not None and math.hypot(p[0] - x, p[1] - y) < 0.3 and t is not None and t.pose is not None
                    and math.hypot(t.pose.x - x, t.pose.y - y) < 0.3)
        self.attendre(vu, 10, f"Didier placé en ({x} ; {y}) et vu par le tableau")
        self.dormir(1.5)        # le tableau republie (1 Hz) une pose posée


def resolu(texte, cmd, sens=None):
    """LA garde de la bouche (objets.garde_geste, appelée telle quelle par chat_node) sur le
    tableau capturé ; l'id est joint si elle laisse passer — exactement ce que publie chat_node."""
    t = tableau()
    intent = {"cmd": cmd, "objet": texte}
    if sens:
        intent["sens"] = sens
    garde = objets.garde_geste(t, intent)
    o = garde.objet
    if garde.effect is None:
        intent["id"] = o.id
    return intent, {"statut": t.resoudre(texte).statut, "garde": [garde.effect, garde.reason],
                    "id": o and o.id, "nom": o and o.nom, "x": o and o.x, "y": o and o.y, "distance_m": o and o.distance_m, "cote": o and o.cote,
                    "en_vue": o and o.en_vue, "atteignable": o and o.atteignable, "par_etapes": o and o.par_etapes,
                    "tour": o and o.tour, "emprise_m": o and o.emprise_m}


rclpy.init()
n = Pilote()
try:
    n.attendre(lambda: tableau() is not None and len(tableau().objets) >= 20, 30, "tableau des objets (carte reçue)")
    # E1 — le banc est là.
    n.placer(32.5, 0.0, 25.0)
    intent, vu = resolu("banc", "aller_voir")
    marques["e1_tableau"] = vu
    if "id" not in intent:
        raise Echec(f"E1 « banc » : la garde de la bouche le refuse ({vu})")
    marques["e1"] = n.bouche(intent)
    marques["e1_intent"] = intent
    print(f"  {time.strftime('%T')} E1 aller_voir banc publié ({vu})", flush=True)
    n.attendre(lambda: dernier("route_state") and dernier("route_state")["payload"]["msg"].strip('"') == "arrived",
               70, "arrivée devant le banc")
    n.dormir(2.0)
    marques["e1_pose"] = pose()
    marques["e1_fin"] = time.time()

    # E2f-h — au-delà de 40 m : « le vélo » (44 m au bord), refusé d'emblée, zéro roue (x = 14).
    n.dormir(max(0.0, ESPACEMENT_S - (time.time() - marques["e1"])))
    n.placer(14.0, 0.0, 0.0)
    _intent, vu = resolu("le vélo", "aller_voir")
    marques["e2_loin_tableau"] = vu
    marques["e2_loin_p0"] = pose()
    marques["e2_loin"] = n.bouche({"cmd": "aller_voir", "objet": "le vélo", "id": "carte/velo_cadenas"})
    print(f"  {time.strftime('%T')} E2 aller_voir le vélo publié depuis x = 14 ({vu})", flush=True)
    n.dormir(8.0)
    marques["e2_loin_p8"] = pose()
    marques["e2_loin_fin"] = time.time()

    # E2a-e — le banc à 21 m (au bord) : par étapes, d'un point d'où aucun objet connu ne gêne (T166).
    n.placer(14.0, -1.7, 0.0)
    _intent, vu = resolu("le banc", "aller_voir")
    marques["e2_tableau"] = vu
    marques["e2_p0"] = pose()
    marques["e2"] = n.bouche({"cmd": "aller_voir", "objet": "le banc", "id": "carte/banc"})
    print(f"  {time.strftime('%T')} E2 aller_voir le banc publié depuis x = 14 ({vu})", flush=True)
    try:
        n.attendre(lambda: issues("banc", marques["e2"]), 75, "fin de la première étape vers le banc")
        marques["e2_p1"] = pose()          # lue au plus 0,2 s après l'issue (l'étape 2 démarre à peine)
    except Echec as e:
        print(f"  ⚠️ pilote : {e}", flush=True)
    n.dormir(3.0)                          # l'étape 2 part (tableau relu) ; E4 la coupera
    marques["e2_fin"] = time.time()

    # E4 — dix gestes, une seule vérité.
    for cmd, texte, sens in GESTES:
        n.placer(14.0, 0.0, 0.0)
        intent, vu = resolu(texte, cmd, sens)
        if "id" not in intent:
            raise Echec(f"E4 « {texte} » : la garde de la bouche le refuse ({vu})")
        t = n.bouche(intent)
        marques["gestes"].append({"t": t, "intent": intent})
        print(f"  {time.strftime('%T')} E4 {cmd} « {texte} » -> {intent['id']}", flush=True)
        n.dormir(max(0.0, ESPACEMENT_S - (time.time() - t)))
    n.dormir(4.0)
    marques["fin"] = time.time()

    # E5 — « viens par ici » (T101) : le partenaire mené aux flèches en PARTENAIRE_CIBLE, puis Didier en
    # (0 ; 0) cap 0, aller_voir « moi ». Le partenaire marche par sim/partenaire_cmd (le chemin de la page) :
    # un set_pose direct ne changerait pas la position que publie son nœud.
    n.mener_partenaire(*PARTENAIRE_CIBLE)
    n.placer(0.0, 0.0, 0.0)
    intent, vu = resolu("moi", "aller_voir")
    marques["e5_tableau"], marques["e5_partenaire"] = vu, partenaire()
    if "id" not in intent:
        raise Echec(f"E5 « moi » : la garde de la bouche le refuse ({vu})")
    marques["e5"] = n.bouche(intent)
    print(f"  {time.strftime('%T')} E5 aller_voir moi publié ({vu}, partenaire en {marques['e5_partenaire']})", flush=True)
    n.attendre(lambda: issues(vu["nom"], marques["e5"]), 70, "fin de l'aller voir du partenaire")
    n.dormir(2.0)
    marques["e5_pose"], marques["e5_partenaire_fin"] = pose(), partenaire()
    marques["e5_fin"] = time.time()
except Echec as e:
    marques["echec"] = str(e)
    print(f"  ⚠️ pilote : {e}", flush=True)
finally:
    (CAP / "pilote.json").write_text(json.dumps(marques, indent=1, ensure_ascii=False), encoding="utf-8")
    n.destroy_node()
    rclpy.try_shutdown()
EOF

capture_arreter || { echo "=== OBJ : mesure invalide (enregistreur mort), aucun verdict $(date +%T) ==="; exit 2; }

echo "=== OBJ : verdicts (relus sur les captures) $(date +%T) ==="
python3 - "$CAP" "$NS" "$RJ" <<'EOF'
import json, math, sys
from pathlib import Path

CAP, NS, RJ = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
# Lot S4-f (14/12, T118) : le banc est son EMPRISE rectangle (chantiers.yaml, gravée ici, cap 0).
BANC_X, BANC_Y = (35.28, 37.12), (2.155, 2.665)
BANC_COIN = (35.28, 2.155)     # point du bord le plus proche, vu de (32,5 ; 0) comme de (14 ; 0)
RAYON_DIDIER = 0.5            # contracts.GOTO_DIDIER_RAYON_M (roulette arrière à 0,45 m)
# A0-4 (22/11), depuis le BORD : max(GOTO_STANDOFF_M 1,5 ; garde du corps sûr (x_avant 0,30 + bande
# ARRET 0,60, lus par le régisseur dans machines/sim/robot/corps_sur.yaml) + GOTO_MARGE_M 0,5) — gravé.
STANDOFF_BANC = 1.5
JEU_MIN = 0.2                 # jeu minimal Didier ↔ banc à l'arrêt (m)


def au_banc(p):
    """Distance (m) du point p au rectangle du banc (0 dedans) — calcul propre à l'épreuve."""
    return math.hypot(max(BANC_X[0] - p[0], 0.0, p[0] - BANC_X[1]), max(BANC_Y[0] - p[1], 0.0, p[1] - BANC_Y[1]))

m = json.loads((CAP / "pilote.json").read_text(encoding="utf-8"))
lignes = [json.loads(l) for l in open(CAP / "journal.jsonl", encoding="utf-8")]
regie = []
for l in open(RJ, encoding="utf-8"):
    try:
        regie.append(json.loads(l))
    except ValueError:
        pass
ok = ko = 0


def verdict(bon, texte):
    global ok, ko
    print(("  ✅ " if bon else "  ❌ ") + texte, flush=True)
    ok, ko = ok + bool(bon), ko + (not bon)


def msgs(topic, de=0.0, a=math.inf):
    out = []
    for l in lignes:
        if l["topic"] == NS + "/" + topic and de <= l["stamp"] < a:
            p = l["payload"]
            if "msg" in p:
                try:
                    p = json.loads(p["msg"])
                except ValueError:
                    p = p["msg"]
            out.append((l["stamp"], p))
    return out


def proche(v, cible, tol):
    return isinstance(v, (int, float)) and abs(v - cible) <= tol


if "echec" in m:
    print(f"  pilote interrompu : {m['echec']}")

# --- E1 -------------------------------------------------------------------------------------
t1, f1 = m.get("e1", math.inf), m.get("e1_fin", math.inf)
v1 = m.get("e1_tableau") or {}
verdict(v1.get("statut") == "ici" and v1.get("atteignable") and proche(v1.get("distance_m"), 3.5, 0.3)
        and v1.get("emprise_m") == 0.0,
        f"E1a le tableau dit le banc ici et atteignable : {v1}")
ordre_jeu = next((v for _, v in msgs("jeu/chat_move", t1, f1) if isinstance(v, dict) and v.get("cmd") == "aller_voir"), None)
rep1 = next((v for _, v in msgs("rehearsal/chat_move_reply", t1, f1)
             if isinstance(v, dict) and v.get("source") == "director"), None)
goto1 = next((v for _, v in msgs("route_goto", t1, f1) if isinstance(v, dict)), None)
verdict(v1.get("garde") == [None, None] and ordre_jeu is not None and ordre_jeu.get("id") == "carte/banc"
        and rep1 is not None
        and rep1.get("effect") == "accepted" and (rep1.get("demande") or {}).get("id") == "carte/banc"
        and goto1 is not None and goto1.get("name") == "banc" and proche(goto1.get("x"), BANC_COIN[0], 0.01)
        and proche(goto1.get("y"), BANC_COIN[1], 0.01) and goto1.get("standoff") == STANDOFF_BANC,
        f"E1b garde de la bouche {v1.get('garde')}, id porté par le sélecteur ({ordre_jeu}) et le régisseur ({rep1 and rep1.get('effect')}), "
        f"ordre au coin du banc ({goto1})")
arr = next(((t, v) for t, v in msgs("route_goto_result", t1, f1) if isinstance(v, dict) and v.get("name") == "banc"),
           None)
verdict(arr is not None and arr[1].get("result") == "arrived" and arr[0] - t1 <= 60,
        f"E1c arrivée : {arr and arr[1]} en {('%.1f s' % (arr[0] - t1)) if arr else '—'} (≤ 60 s)")
p = m.get("e1_pose")
d = au_banc(p) if p else math.nan
jeu = d - RAYON_DIDIER
verdict(p is not None and proche(d, STANDOFF_BANC, 0.3) and jeu >= JEU_MIN,
        f"E1d arrêt à {d:.2f} m du bord du banc ({STANDOFF_BANC:g} ± 0,3), jeu {jeu:.2f} m "
        f"(≥ {JEU_MIN:g}){' — CONTACT' if jeu <= 0 else ''}")
ecart = abs((math.degrees(math.atan2(BANC_COIN[1] - p[1], BANC_COIN[0] - p[0])) - p[2] + 180) % 360 - 180) if p else math.nan
verdict(p is not None and ecart <= 10.0, f"E1e face au point visé du banc : écart de cap {ecart:.1f}° (≤ 10)")

# --- E2 -------------------------------------------------------------------------------------
# Le banc à 21 m de son bord, PAR ÉTAPES (décision du 09/12 au soir, T115).
ETAPE_MAX = 10.0              # objets.ETAPE_MAX_M : une étape avance d'au plus 10 m
ROUES_TOL = 0.5               # tolérance d'arrivée de goto.py (0,3) + lecture de la pose (0,2)
t2, f2 = m.get("e2", math.inf), m.get("e2_fin", math.inf)
v2 = m.get("e2_tableau") or {}
verdict(v2.get("statut") == "pas_ici" and proche(v2.get("distance_m"), 21.6, 0.3) and v2.get("cote") == "devant"
        and not v2.get("en_vue") and not v2.get("atteignable") and v2.get("par_etapes") is True,
        f"E2a le tableau dit le banc connu, pas ici, par étapes : {v2}")
reps_jeu = [(t, v) for t, v in msgs("rehearsal/chat_move_reply", t2, f2) if isinstance(v, dict) and v.get("source") == "jeu"]
rep2 = reps_jeu[0] if reps_jeu else None
verdict(v2.get("garde") == [None, None] and v2.get("id") == "carte/banc"
        and rep2 is not None and rep2[1].get("effect") == "accepted" and rep2[1].get("par_etapes") is True
        and proche(rep2[1].get("distance_m"), 21.6, 0.3) and rep2[0] - t2 <= 1.0
        and not any(v.get("effect") == "dropped" for _, v in reps_jeu),
        f"E2b la garde de la bouche le laisse passer ({v2.get('garde')}) ; le sélecteur : {rep2 and rep2[1]} "
        f"({('%.2f s' % (rep2[0] - t2)) if rep2 else '—'}, ≤ 1 s)")
fin1 = next(((t, v) for t, v in msgs("route_goto_result", t2, f2) if isinstance(v, dict) and v.get("name") == "banc"),
            None)
t_fin1 = fin1[0] if fin1 else f2
etapes2 = [(t, v) for t, v in msgs("jeu/chat_move", t2, f2) if isinstance(v, dict) and v.get("cmd") == "aller_voir"]
e1_ordre = etapes2[0][1] if etapes2 else None
rep_e1 = next((v for _, v in msgs("rehearsal/chat_move_reply", t2, f2) if isinstance(v, dict)
               and v.get("source") == "director" and (v.get("demande") or {}).get("etape") == 1), None)
gotos1 = [v for _, v in msgs("route_goto", t2, t_fin1) if isinstance(v, dict)]
p0, p1 = m.get("e2_p0"), m.get("e2_p1")
d0 = au_banc(p0) if p0 else math.nan
arret = gotos1[0].get("standoff") if gotos1 else None
verdict(e1_ordre is not None and e1_ordre.get("id") == "carte/banc" and e1_ordre.get("etape") == 1
        and rep_e1 is not None and rep_e1.get("effect") == "accepted" and rep_e1.get("derniere") is False
        and len(gotos1) == 1 and gotos1[0].get("name") == "banc" and proche(gotos1[0].get("x"), BANC_COIN[0], 0.01)
        and proche(gotos1[0].get("y"), BANC_COIN[1], 0.01) and isinstance(arret, (int, float))
        and arret >= d0 - ETAPE_MAX - 0.01 and proche(arret, 11.6, 0.3),
        f"E2c première étape : {e1_ordre} ; régisseur {rep_e1 and (rep_e1.get('effect'), rep_e1.get('derniere'))} ; "
        f"ordres de roues {gotos1} (arrêt ≥ {d0:.2f} − 10 m, 11,6 ± 0,3)")
rapproche = d0 - au_banc(p1) if p0 and p1 else math.nan
deplace = math.dist(p0[:2], p1[:2]) if p0 and p1 else math.nan
fait = fin1[1].get("travelled") if fin1 else None
verdict(fin1 is not None and fin1[1].get("result") == "arrived" and fin1[0] - t2 <= 75
        and 5.0 <= rapproche <= ETAPE_MAX + ROUES_TOL and deplace <= ETAPE_MAX + ROUES_TOL
        and isinstance(fait, (int, float)) and fait <= ETAPE_MAX + ROUES_TOL
        and isinstance(arret, (int, float)) and au_banc(p1) >= arret - ROUES_TOL,
        f"E2d roues bornées pour l'étape 1 : {fin1 and fin1[1]} en {('%.1f s' % (fin1[0] - t2)) if fin1 else '—'} "
        f"(≤ 75 s) ; rapproché de {rapproche:.2f} m (5 à {ETAPE_MAX + ROUES_TOL:g}), déplacé de {deplace:.2f} m, "
        f"parcours {fait} (≤ {ETAPE_MAX + ROUES_TOL:g})")
# Ordre de RÉCEPTION de l'enregistreur, pas de publication : le sélecteur publie l'étape 2 en réponse
# à route_goto_result, mais deux topics distincts peuvent arriver inversés de quelques dixièmes de
# ms (fumée 2026-12-16-2339 : étape 2 reçue 0,2 ms avant la fin, T127). 50 ms reste très en deçà
# d'une étape 2 partie sans attendre la fin (l'étape 1 dure ~60 s).
ORDRE_RECU_S = 0.05
e2_ordre = [(t, v) for t, v in etapes2 if v.get("etape") == 2]
verdict(fin1 is not None and len(etapes2) == 2 and len(e2_ordre) == 1 and fin1[0] - ORDRE_RECU_S <= e2_ordre[0][0] <= fin1[0] + 3.0,
        f"E2e réévaluation : étape 2 {('%.2f s après la fin de l’étape 1' % (e2_ordre[0][0] - fin1[0])) if fin1 and e2_ordre else '—'} "
        f"(−0,05 à 3 s) ; aller voir envoyés : {[v.get('etape') for _, v in etapes2]}")
# Au-delà de 40 m : « le vélo » (relecture Fable T115, point 2).
tl, fl = m.get("e2_loin", math.inf), m.get("e2_loin_fin", math.inf)
vl = m.get("e2_loin_tableau") or {}
verdict(vl.get("statut") == "pas_ici" and vl.get("id") == "carte/velo_cadenas" and proche(vl.get("distance_m"), 44.3, 0.3)
        and not vl.get("atteignable") and vl.get("par_etapes") is False and vl.get("garde") == ["dropped", "pas_ici"],
        f"E2f au-delà de 40 m : le tableau dit le vélo ni atteignable ni par étapes, la garde de la bouche refuse : {vl}")
repl = [(t, v) for t, v in msgs("rehearsal/chat_move_reply", tl, fl) if isinstance(v, dict) and v.get("source") == "jeu"]
verdict(len(repl) == 1 and repl[0][1].get("effect") == "dropped" and repl[0][1].get("reason") == "pas_ici"
        and proche(repl[0][1].get("distance_m"), 44.3, 0.3) and repl[0][0] - tl <= 1.0,
        f"E2g réponse du sélecteur au-delà de 40 m : {repl and repl[0][1]} "
        f"({('%.2f s' % (repl[0][0] - tl)) if repl else '—'}, ≤ 1 s, jamais accepted)")
# Ordres de GESTE seulement : le « go » de reprise du sélecteur (10 s après l'arrivée d'E1) peut
# tomber ici ; hors séance le régisseur l'ignore (la mesure des roues le prouve).
ordresl = [v for _, v in msgs("jeu/chat_move", tl, fl) if isinstance(v, dict)] + \
          [v for _, v in msgs("route_goto", tl, fl) if isinstance(v, dict)]
vit = [max(abs(v["linear"]["x"]), abs(v["angular"]["z"])) for _, v in msgs("cmd_vel_follow", tl, fl)]
pl0, pl8 = m.get("e2_loin_p0"), m.get("e2_loin_p8")
derive = math.dist(pl0[:2], pl8[:2]) if pl0 and pl8 else math.inf
verdict(not ordresl and max(vit, default=0.0) < 0.01 and derive < 0.05,
        f"E2h au-delà de 40 m, zéro ordre ({ordresl or 'aucun'}) et zéro roue : cmd_vel_follow max "
        f"{max(vit, default=0.0):.3f} ({len(vit)} msgs, < 0,01), {derive:.3f} m en 8 s (< 0,05)")

# --- E4 -------------------------------------------------------------------------------------
gestes = m.get("gestes", [])
bornes = [g["t"] for g in gestes] + [m.get("fin", math.inf)]
acceptes = verites = journaux = 0
for i, g in enumerate(gestes):
    de, a, intent = bornes[i], bornes[i + 1], g["intent"]
    id_ = intent["id"]
    jeu = next((v for _, v in msgs("jeu/chat_move", de, a) if isinstance(v, dict) and v.get("cmd") == intent["cmd"]),
               None)
    rep = next((v for _, v in msgs("rehearsal/chat_move_reply", de, a)
                if isinstance(v, dict) and v.get("source") == "director"), None)
    # Lot S1 : le geste de la bouche est journalisé « ordre » (exécuté tout de suite, sans score).
    offre = next((v for _, v in msgs("jeu/journal", de, a) if isinstance(v, dict) and v.get("type") == "ordre"
                  and isinstance((v.get("payload") or v).get("demande"), dict)), None)
    offre_id = ((offre.get("payload") or offre).get("demande") or {}).get("id") if offre else None
    reg = [e for e in regie if e.get("type") == intent["cmd"] and (e.get("payload") or {}).get("id") == id_]
    acceptes += bool(rep and rep.get("effect") == "accepted")
    verites += bool(jeu and rep and jeu.get("id") == id_ and (rep.get("demande") or {}).get("id") == id_)
    journaux += bool(offre_id == id_ and reg)
    print(f"#  {intent['cmd']} « {intent['objet']} » {id_} : jeu {jeu and jeu.get('id')} ; régisseur "
          f"{rep and rep.get('effect')} {rep and (rep.get('demande') or {}).get('id')} ; journal jeu {offre_id} ; "
          f"journal régisseur {len(reg)} ligne(s)")
verdict(len(gestes) == 10 and acceptes == 10, f"E4a {acceptes}/10 gestes acceptés par le régisseur")
verdict(len(gestes) == 10 and verites == 10, f"E4b {verites}/10 : même id bouche, sélecteur, régisseur")
verdict(len(gestes) == 10 and journaux == 10, f"E4c {journaux}/10 : même id au journal du sélecteur et du régisseur")

# --- E5 (T101) ------------------------------------------------------------------------------
# Arrêt d'« aller voir » le partenaire, gravé : emprise 0,25 (theatre_contrats.partenaire) + garde du corps
# sûr 0,90 + marge 0,5 = 1,65 m de son CENTRE. Bornes de l'épreuve, centre de Didier -> centre du
# partenaire (décision du 15/12) : au moins 1,2 m (marge de sécurité), au plus 2,1 m (il est bien venu).
STANDOFF_PARTENAIRE = 1.65
PARTENAIRE_MIN_M, PARTENAIRE_MAX_M = 1.2, 2.1
t5, f5 = m.get("e5", math.inf), m.get("e5_fin", math.inf)
v5, pp = m.get("e5_tableau") or {}, m.get("e5_partenaire")
verdict(v5.get("id") == "partenaire" and v5.get("garde") == [None, None] and v5.get("atteignable")
        and v5.get("emprise_m") == 0.25 and pp is not None
        and proche(v5.get("x"), pp[0], 0.05) and proche(v5.get("y"), pp[1], 0.05),
        f"E5a le tableau porte le partenaire là où il est publié ({pp}), « moi » résolu, garde passée : {v5}")
ordre5 = next((v for _, v in msgs("jeu/chat_move", t5, f5) if isinstance(v, dict) and v.get("cmd") == "aller_voir"), None)
rep5 = next((v for _, v in msgs("rehearsal/chat_move_reply", t5, f5)
             if isinstance(v, dict) and v.get("source") == "director"), None)
goto5 = next((v for _, v in msgs("route_goto", t5, f5) if isinstance(v, dict)), None)
verdict(ordre5 is not None and ordre5.get("id") == "partenaire" and rep5 is not None
        and rep5.get("effect") == "accepted" and goto5 is not None and goto5.get("name") == v5.get("nom")
        and proche(goto5.get("x"), v5.get("x"), 0.01) and proche(goto5.get("y"), v5.get("y"), 0.01)
        and goto5.get("standoff") == STANDOFF_PARTENAIRE,
        f"E5b id porté par le sélecteur ({ordre5}) et le régisseur ({rep5 and rep5.get('effect')}), ordre vers le "
        f"partenaire, arrêt {STANDOFF_PARTENAIRE:g} m ({goto5})")
arr5 = next(((t, v) for t, v in msgs("route_goto_result", t5, f5) if isinstance(v, dict) and v.get("name") == v5.get("nom")),
            None)
p5 = m.get("e5_pose")
d5 = math.dist(p5[:2], pp) if p5 and pp else math.nan
verdict(arr5 is not None and arr5[1].get("result") == "arrived" and arr5[0] - t5 <= 60
        and PARTENAIRE_MIN_M <= d5 <= PARTENAIRE_MAX_M,
        f"E5c arrivée {arr5 and arr5[1]} en {('%.1f s' % (arr5[0] - t5)) if arr5 else '—'} (≤ 60 s), arrêt à {d5:.2f} m "
        f"du centre du partenaire ({PARTENAIRE_MIN_M:g} à {PARTENAIRE_MAX_M:g})")

print(f"=== OBJ tableau des objets : {ok} OK, {ko} KO ===")
sys.exit(0 if ko == 0 else 1)
EOF
