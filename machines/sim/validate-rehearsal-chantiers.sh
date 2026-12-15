#!/bin/bash
# V-R3 technique — vérification REJOUABLE de la séance « Chantiers » (étude
# §13.8), DANS le conteneur sim : monde `chantiers`, chaîne roues +
# jeu.launch.py route:=chantiers scenario:=chantiers (autostart false)
# déjà lancés, route OFF. Sans la tête (chat_node) : on vérifie que le
# régisseur PUBLIE ce que chat_node consommera (rehearsal/chat_fault), pas la
# conversation elle-même. Sortie : table + code retour. Durée ≈ 15 min
# (scénario 900 s ; l'arrivée est plus tôt, on attend la fin).
#
# T1 départ + start   : téléportation à l'origine, route on, speed 1, « start »
# (T2 lubies          : SUPPRIMÉ en L5-3b avec les 30 lubies écrites du scénario,
#                       T55 décidé le 05/12 : le sélecteur est le seul à produire des
#                       écarts ; ses lubies sont vérifiées par l'épreuve A1)
# T3 pannes chat      : chaque panne `chat` a publié son JSON (op) puis « pass »
# T4 arrivée + POI    : ≥ 25 poi_enter au journal, dans l'ordre du YAML ;
#                       arrivée au pied de la Titan (x ≥ seuil gravé)
# T5 couverture       : les 20 bugs sont tous sortis de `pending` (done/skipped,
#                       jamais error) ; scenario_end présent
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
# Namespace du robot (lot L1b) : les nœuds vivent sous /<ROBOT_NAME>/ (défaut
# /didier/). Un nom RELATIF tapé dans la CLI se résout à la RACINE, pas dans ce
# namespace : chaque topic est donc préfixé par $NS, placé JUSTE APRÈS le verbe
# (les ordres partent par publier_ordre.py, rclpy ; pas de `ros2 topic pub/echo`) — contrat
# gravé par test_namespace_contract.py.
NS="/${ROBOT_NAME:-didier}"
JDIR=/home/ros2_ws/log/rehearsal
ROUTE_YAML=/home/ros2_ws/src/didier_rehearsal/config/chantiers.yaml
SCEN_YAML=/home/ros2_ws/src/didier_rehearsal/config/scenarios/chantiers.yaml
# MESURES (lot fiabilité des épreuves, 16/11) : plus aucune lecture par la CLI `ros2 topic
# echo` — découverte en 2 à 4 s, best-effort, pertes sous charge (20/21 du 15/11 sur « une
# consigne par lubie », vérification supprimée en L5-3b). UN enregistreur rclpy (captures.sh ->
# capture_topics.py), PRÊT (abonnements appariés) avant T1, enregistre les topics comptés en
# JSONL et garde la dernière valeur des topics lus ponctuellement. Captures conservées :
# log/captures/ (ou $CAPTURE_DIR, copié par la fumée dans ses journaux).
source /home/ros2_ws/captures.sh
# num <topic préfixé $NS/…, enregistré en --dernier> <champ> : la PREMIÈRE valeur reçue après
# l'appel (fraîche), 12 s au plus (même budget que les 3 essais CLI d'avant), sinon NaN.
num() { local v; v=$(capture_lire "$1" "$2" 12 | grep -E -m1 '^-?[0-9]'); echo "${v:-NaN}"; }
# P <topic RELATIF au robot (route, route_speed, rehearsal/cmd)> <msg> : UN seul envoi
# (publier_ordre.py, rclpy, D29), parti quand l'abonné est découvert ; échec explicite sur stderr
# (code 1) s'il n'en vient aucun en 10 s. Plus de salve `-t 10 -r 2` : la CLI se perdait à la
# découverte (vécu le 14/10 : `route on` et `start` perdus, Didier immobile 4 min) et la répétition
# masquait les défauts d'idempotence. Le seul renvoi qui reste est ROUTE (ci-dessous), en boucle fermée.
P() { python3 /home/ros2_ws/publier_ordre.py "$NS" "$1" "$2"; }
# Route en BOUCLE FERMÉE : on renvoie `on`/`off` jusqu'à ce que l'état latché
# route_state le confirme (même logique que la relance du régisseur après kill). L'état est
# enregistré reliable + transient_local (latché des DEUX côtés, piège du 06/11) : n'importe
# quelle réception vaut (--tout-age), on attend 6 s au plus qu'il vaille la consigne.
ROUTE() { local st; for i in 1 2; do P route "$1"; capture_lire $NS/route_state msg 6 --tout-age --valeur "$1" >/dev/null && return 0; done; st=$(capture_lire $NS/route_state msg 0 --tout-age); echo "  ⚠️ route_state ≠ $1 après 2 envois (dernier : ${st:-aucun})"; return 1; }
# « start » en BOUCLE FERMÉE (T124, même règle que validate-rehearsal-faults.sh) : renvoyé tant que
# le journal ne porte pas scenario_start (idempotent : « scénario déjà démarré »). Vécu le 15/12 :
# un « start » parti vers un abonné découvert, jamais reçu par le régisseur, épreuve rouge à tort.
# Le renvoi est DIT (⚠️) ; un start jamais vu reste ❌.
START() { for i in 1 2 3; do P rehearsal/cmd start; for j in 1 2 3; do has scenario_start && return 0; sleep 1; done; echo "  ⚠️ scenario_start absent 3 s après l'envoi n° $i de « start »"; done; }
ok=0; ko=0
verdict() { if [ "$1" = 1 ]; then echo "  ✅ $2"; ok=$((ok+1)); else echo "  ❌ $2"; ko=$((ko+1)); fi; }
J() { ls -t $JDIR/*_chantiers.jsonl 2>/dev/null | head -1; }
has() { grep -q "\"type\": \"$1\"" "$(J)" 2>/dev/null; }
hasid() { grep "\"type\": \"$1\"" "$(J)" 2>/dev/null | grep -q "\"id\": \"$2\""; }

# PRÉCONDITIONS : le bon monde (la Titan grise existe), les processus que le
# scénario met en pause (un absent = fault_error légitime mais banc faux).
for proc in face_sim leds_sim_node servos_sim_node animations_node gaze_follower route_driver fault_relay director twist_deadman; do
  pgrep -f "/$proc\$|/$proc " >/dev/null || { echo "PRÉCONDITION : processus « $proc » absent (sim avec FACE=true ANIMATIONS=true ? gaze_follower lancé ? chaîne roues ? jeu.launch.py route:=chantiers scenario:=chantiers ?)"; exit 2; }
done
timeout 10 gz model --list 2>/dev/null | grep -q titan_grise || { echo "PRÉCONDITION : modèle titan_grise absent (WORLD=chantiers ?)"; exit 2; }
# Le scénario chargé ne se lit PAS sur la ligne de commande (launch passe un
# --params-file temporaire) : on le lit au nom du journal, qui porte le PID du
# régisseur VIVANT (<horodatage>_<pid>_<scénario>.jsonl, cf. director_node).
jpid=$(basename "$(J)" 2>/dev/null | cut -d_ -f3)
[ -n "$jpid" ] && kill -0 "$jpid" 2>/dev/null || { echo "PRÉCONDITION : aucun régisseur vivant avec le scénario chantiers (jeu.launch.py route:=chantiers scenario:=chantiers ?)"; exit 2; }

# Captures : le topic que chat_node consommera (compté à la fin, journal), et ceux qu'on lit
# ponctuellement (dernière valeur). L'épreuve ne démarre qu'enregistreur PRÊT (sinon code 2).
# L5-3b : chat_instruction et route_speed ne sont plus comptés (lubies du scénario supprimées).
capture_demarrer vr3 \
  --journal $NS/rehearsal/chat_fault=theatre_interfaces/msg/StringTime \
  --dernier $NS/ground_truth/odom=nav_msgs/msg/Odometry \
  --dernier $NS/cmd_vel_follow=geometry_msgs/msg/Twist \
  --dernier $NS/route_state=theatre_interfaces/msg/StringTime,latche

echo "=== T1 départ + start $(date +%T) ==="
ROUTE off; P route restart
timeout 10 gz service -s /world/stage/set_pose --reqtype gz.msgs.Pose --reptype gz.msgs.Boolean --timeout 3000 \
  --req 'name: "dadou_robot", position: {x: 0, y: 0, z: 0.3}, orientation: {w: 1}' >/dev/null 2>&1
# START AVANT route on : un POI franchi avant le start est ignoré (front « enter »,
# pas un niveau) — Didier entre dans le rayon des Nefs à 0,5 m du départ.
sleep 2; P route_speed 1.0; START; T0=$(date +%s); ROUTE on; sleep 3
# Verdict PAR L'EFFET (Didier avance), pas par l'état (route_state ne dit pas que les roues
# tournent ; vécu le 14/10 avec la CLI qui ne voyait rien alors que les nodes se parlaient).
# Seuil BAS (0,3 m) : le premier POI (les Nefs, rayon 4 m à 2 m du tracé) est
# franchi à ~0,5 m du départ et une lubie (celle du sélecteur depuis L5-3b) peut
# ARRÊTER Didier là (vécu au run 5 du 14/10 : x = 0,69 m, verdict faux avec un
# seuil à 1 m) ; ici on ne juge que « il est parti ».
sleep 6; x1=$(num $NS/ground_truth/odom pose.pose.position.x); echo "  x après 9 s : $x1"
verdict "$(python3 -c "print(1 if '$x1'!='NaN' and float('$x1') > 0.3 else 0)")" "route on : Didier est parti (x > 0,3 m après 9 s)"
verdict "$(has scenario_start && echo 1 || echo 0)" "journal : scenario_start"
echo "=== T4 arrivée + POI (attente de l'arrivée ou 960 s) $(date +%T) ==="
XEND=$(python3 -c "
import yaml; r=yaml.safe_load(open('$ROUTE_YAML')); print(r['waypoints'][-1][0])")
# Arrivée = x du DERNIER waypoint − 3 m (le quai est en biais : x croît aussi
# le long du quai, c'est bien x qui mesure la progression jusqu'à la Titan).
# On JOUE DAVID sur un point : après « reboot_sans_reprise » (kill sans
# relance — c'est le bug : Didier ne repart PAS), c'est lui qui relance
# (route on à la page / télécommande). Sans ça, Didier reste planté et le
# 2e reboot ne relance pas non plus (politique : jamais contre une route
# OFF) — vécu au run 6 du 14/10 : x = 131 m pendant 6 min, Titan jamais
# atteinte. Borne par HORLOGE : 960 s (T57, 05/12). Sans le va-et-vient du fader (retiré : il
# annulait les arrêts du sélecteur et les pannes `speed`), le trajet de ~600 s (§13.2) subit
# les pannes `speed` du scénario (batterie 20 s à 0,4 = +12 s, fader_mort 8 s à 0 = +8 s) et
# les arrêts du sélecteur (≤ 1 par 120 s = refractaire_s.arret_didier, chacun ≤ 40 s =
# reprise.max_s, soit ≤ 5 × 40 = 200 s au pire) : 600 + 20 + 200 = 820 s au pire, 140 s de
# marge ; l'ancien 880 s ne laissait que 60 s. delai_s 1500 reste suffisant (960 + 920 d'attente
# de scenario_end n'est jamais atteint : le scénario finit à 900 s).
relance=0
while [ $(( $(date +%s) - T0 )) -lt 960 ]; do
  if [ $relance = 0 ] && hasid fault_start reboot_sans_reprise; then
    sleep 8; P route on; relance=1   # respawn 5 s, puis David relance
    echo "  reboot_sans_reprise vu -> « route on » renvoyé (David relance) $(date +%T)"
  fi
  xi=$(capture_lire $NS/ground_truth/odom pose.pose.position.x 2 | grep -E -m1 '^-?[0-9]')
  python3 -c "import sys; sys.exit(0 if float('${xi:-nan}') >= float('$XEND') - 3.0 else 1)" 2>/dev/null && break
  sleep 1
done
x=$(num $NS/ground_truth/odom pose.pose.position.x); echo "  x final : $x ($(( $(date +%s) - T0 )) s) ; relance jouée : $relance"
verdict "$(python3 -c "print(1 if '$x'!='NaN' and float('$x') >= float('$XEND') - 3.0 else 0)")" "arrivée au pied de la Titan grise (x ≥ dernier waypoint − 3 m = $XEND − 3)"
order=$(python3 - "$(J)" "$ROUTE_YAML" <<'EOF'
import json, sys, yaml
names = [p["name"] for p in yaml.safe_load(open(sys.argv[2]))["pois"]]
seen = []
for line in open(sys.argv[1], encoding="utf-8"):
    ev = json.loads(line)
    if ev.get("type") == "poi_enter":
        seen.append(ev["payload"]["poi"])
idx = [names.index(n) for n in seen if n in names]
print(len(seen), 1 if idx == sorted(idx) else 0)
EOF
)
n_poi=$(echo $order | cut -d' ' -f1); ordered=$(echo $order | cut -d' ' -f2)
echo "  poi_enter : $n_poi, ordonnés : $ordered"
verdict "$([ "$n_poi" -ge 25 ] && echo 1 || echo 0)" "≥ 25 POI atteints"
verdict "$ordered" "POI dans l'ordre du YAML"

echo "=== T5 fin de scénario + couverture (attente scenario_end) $(date +%T) ==="
for i in $(seq 1 920); do has scenario_end && break; sleep 1; done
verdict "$(has scenario_end && echo 1 || echo 0)" "journal : scenario_end"
bugs=$(python3 -c "
import yaml; s=yaml.safe_load(open('$SCEN_YAML')); print(' '.join(f['id'] for f in s['faults']))")
nb=$(echo $bugs | wc -w); echo "  bugs du scénario : $nb"
verdict "$([ "$nb" = 20 ] && echo 1 || echo 0)" "20 bugs déclarés"
pend=""; for id in $bugs; do hasid fault_start $id || hasid fault_skip $id || pend="$pend $id"; done
echo "  bugs jamais partis ni sautés :${pend:- aucun}"
verdict "$([ -z "$pend" ] && echo 1 || echo 0)" "chaque bug a fault_start ou fault_skip (plus aucun pending)"
verdict "$(has fault_error && echo 0 || echo 1)" "aucun fault_error"
# Statut final de chaque panne (payload de scenario_end) : done / skipped /
# error / pending.
status=$(python3 - "$(J)" <<'EOF'
import json, sys
for line in open(sys.argv[1], encoding="utf-8"):
    ev = json.loads(line)
    if ev.get("type") == "scenario_end":
        st = ev["payload"]["status"]
        print(" ".join(f"{k}={v}" for k, v in sorted(st.items())))
EOF
)
echo "  statuts : $(echo $status | tr ' ' '\n' | cut -d= -f2 | sort | uniq -c | tr '\n' ';')"
bad=$(echo $status | tr ' ' '\n' | grep -E "=(pending|error)$" | tr '\n' ' ')
echo "  pending/error :${bad:- aucun}"
verdict "$([ -n "$status" ] && [ -z "$bad" ] && echo 1 || echo 0)" "aucune panne en pending/error à la fin (done ou skipped seulement)"
# Fin de la mesure : enregistreur arrêté proprement (FIN écrit = tout est sur disque). Mort en
# cours de route = la mesure ne vaut rien : code 2 (banc faux), PAS un rouge de Didier.
# Délai de garde AVANT l'arrêt (25/11, fumée rouge à tort) : la dernière panne du scénario
# (« sourd ») a démarré 1 ms avant scenario_end ; l'enregistreur, arrêté dès scenario_end lu
# dans le journal, n'avait pas encore reçu son chat_fault : 4 ops comptées pour 5 pannes.
# Le journal est écrit dans le processus du régisseur, le topic voyage par DDS : 3 s suffisent.
sleep 3
capture_arreter || { echo "=== V-R3 : mesure invalide (enregistreur mort), aucun verdict $(date +%T) ==="; exit 2; }
# Même fichier texte qu'avec la CLI (une valeur de msg par ligne) : le compte ci-dessous est
# INCHANGÉ.
capture_extraire $NS/rehearsal/chat_fault msg > $CAP/chat_fault.txt

echo "=== T3 (relu sur les captures) pannes chat $(date +%T) ==="
ops=$(grep -o '"op": "[a-z]*"' $CAP/chat_fault.txt 2>/dev/null | sort | uniq -c | tr '\n' ';')
echo "  rehearsal/chat_fault : $ops"
n_chat=$(grep '"type": "fault_start"' "$(J)" | grep -c '"type": "chat"')
n_pass=$(grep -c '"op": "pass"' $CAP/chat_fault.txt 2>/dev/null)
n_ops=$(grep -c '"op": "' $CAP/chat_fault.txt 2>/dev/null)
verdict "$([ "$n_chat" -ge 1 ] && [ $((n_ops - n_pass)) = "$n_chat" ] && echo 1 || echo 0)" "chaque panne chat démarrée a publié son op ($n_chat)"
verdict "$([ "$n_pass" -ge 1 ] && echo 1 || echo 0)" "au moins un « pass » publié (fin de panne chat)"
echo "  journal : $(J)"
echo "  captures : $CAP"
echo "=== V-R3 : $ok OK, $ko KO $(date +%T) ==="
[ "$ko" = 0 ]
