#!/bin/bash
# V-R2 — vérification REJOUABLE du régisseur de pannes (étude §11.5), DANS le
# conteneur sim : monde `rue`, chaîne roues + jeu.launch.py (scénario
# demo, autostart false) déjà lancés, route OFF. Sortie : table + code retour.
#
# T1 départ + start    : téléportation, route on, speed 1, « start » au régisseur
# T2 régisseur muet    : pendant la panne zero1 (t=50..58), on GÈLE le régisseur
#                        (SIGSTOP). Les « stop » de David passent par lui : le pilote
#                        coupe la route en 1 s (T274, cause « muet »), et Didier reste
#                        immobile même après le SIGCONT (< 5 cm). Seul le GO de David
#                        le relance. (Le relais qui retombe en passant est prouvé par
#                        test_fault_relay ; ici, la route coupée le rend invisible.)
# T3 reboot            : STOP de David AVANT « reboot » (kill route_driver ; si le
#                        STOP arrive après le kill, c'est la variante « STOP pendant
#                        la mort », même attendu). Relecture adverse du 28/11 :
#                        route_driver renaît à la vitesse de son launch ; sous l'arrêt,
#                        le régisseur ne renvoie PAS route on (route_reenable_held,
#                        aucun route_reenable) et Didier ne bouge pas (< 5 cm en 10 s,
#                        vérité terrain). Puis le GO de David -> route_reenable, un
#                        route_driver vivant, Didier repart (cmd_vel_follow non nul)
# T4 couverture        : chaque id du scénario a fault_start ET fault_stop au
#                        journal (aucun fault_error), et scenario_end présent
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
# Namespace du robot (lot L1b) : les nœuds vivent sous /<ROBOT_NAME>/ (défaut
# /didier/). Un nom RELATIF tapé dans la CLI se résout à la RACINE, pas dans ce
# namespace : chaque topic est donc préfixé par $NS, placé JUSTE APRÈS le verbe
# (les ordres partent par publier_ordre.py, rclpy ; pas de `ros2 topic pub/echo`) — contrat
# gravé par test_namespace_contract.py.
NS="/${ROBOT_NAME:-didier}"
JDIR=/home/ros2_ws/log/rehearsal
# MESURES (lot fiabilité des épreuves, 16/11) : lectures par un enregistreur rclpy PRÊT avant
# l'épreuve (captures.sh -> capture_topics.py), plus par la CLI `ros2 topic echo` (découverte
# lente, best-effort, pertes sous charge). Captures conservées sous log/captures/.
source /home/ros2_ws/captures.sh
# num <topic préfixé $NS/…, enregistré en --dernier> <champ> : première valeur reçue APRÈS
# l'appel, 12 s au plus (budget des 3 essais CLI d'avant), sinon NaN.
num() { local v; v=$(capture_lire "$1" "$2" 12 | grep -E -m1 '^-?[0-9]'); echo "${v:-NaN}"; }
# P <topic RELATIF au robot (route, rehearsal/cmd…)> <msg> : UN seul envoi (publier_ordre.py, rclpy, D29),
# parti quand l'abonné est découvert ; échec explicite sur stderr (code 1) s'il n'en vient aucun en 10 s.
# Plus de salve `-t 10 -r 2` : elle masquait les défauts d'idempotence des nœuds. Les renvois qui
# restent (ROUTE, START, les « stop »/« go » de T3) sont des BOUCLES FERMÉES : l'ordre n'est renvoyé que
# tant que l'effet n'est pas lu (état latché, journal, voice_move), jamais en aveugle.
P() { python3 /home/ros2_ws/publier_ordre.py "$NS" "$1" "$2"; }
ok=0; ko=0
# PRÉCONDITIONS (vérifiées avant de dérouler : un processus absent donnerait un
# fault_error légitime du régisseur, mais ce serait le banc qui est faux, pas
# le code — vécu le 2026-10-07 : sim lancée sans FACE=true -> « visage_fige » KO).
for proc in face_sim route_driver fault_relay director twist_deadman; do
  pgrep -f "/$proc\$|/$proc " >/dev/null || { echo "PRÉCONDITION : processus « $proc » absent (sim avec FACE=true ? chaîne roues ? jeu.launch.py ?)"; exit 2; }
done
verdict() { if [ "$1" = 1 ]; then echo "  ✅ $2"; ok=$((ok+1)); else echo "  ❌ $2"; ko=$((ko+1)); fi; }
J() { ls -t $JDIR/*_demo.jsonl 2>/dev/null | head -1; }
capture_demarrer vr2 --dernier $NS/cmd_vel_follow=geometry_msgs/msg/Twist \
  --dernier $NS/ground_truth/odom=nav_msgs/msg/Odometry \
  --dernier $NS/route_state=theatre_interfaces/msg/StringTime,latche \
  --dernier $NS/route_speed_state=theatre_interfaces/msg/StringTime,latche \
  --dernier $NS/route_state_cause=theatre_interfaces/msg/StringTime,latche
has() { grep -q "\"type\": \"$1\"" "$(J)" 2>/dev/null; }
# Mise en route en BOUCLE FERMÉE (fumée F2 du 28/11 : le « start » `-1` s'est perdu à la
# découverte, aucun scenario_start, Didier jamais parti, 4/12 sans rien dire de Didier ; même
# piège que V-R3 le 14/10). `route` est renvoyée jusqu'à ce que route_state (latché) la confirme,
# « start » jusqu'à ce que le journal porte scenario_start (idempotent : « scénario déjà
# démarré »). Les verdicts ne changent pas : un start jamais vu reste ❌.
ROUTE() { for i in 1 2 3; do P route "$1"; capture_lire $NS/route_state msg 6 --tout-age --valeur "$1" >/dev/null && return 0; done
  echo "  ⚠️ route_state ≠ $1 après 3 envois (dernier : $(capture_lire $NS/route_state msg 0 --tout-age))"; }
START() { for i in 1 2 3; do P rehearsal/cmd start; for j in 1 2 3; do has scenario_start && return 0; sleep 1; done; done; }
hasid() { grep "\"type\": \"$1\"" "$(J)" 2>/dev/null | grep -q "\"id\": \"$2\""; }
# DIDIER ARRÊTÉ PAR LE JEU (fumée du 15/12 : 7/12 sans défaut de Didier). Le sélecteur tire ses lubies
# au hasard : s'il arrête Didier devant un objet au moment d'une panne, T2 n'a plus de cmd_vel_follow
# à lire (deux lectures de 12 s, régisseur gelé 14,5 s au lieu de 2,5) et le kill de T3 n'arme aucune
# relance (route pas ON : `route_reenable_skipped`). L'épreuve ne peut alors rien dire : MESURE
# INVALIDE, sans compteur, et la fumée la rejoue seule (verdict_script, marque ci-dessous).
# Un ❌ déjà rendu l'emporte : l'épreuve reste ROUGE (31/12 : T2 rouge à chaque essai, le pilote coupait la
# route faute de régisseur, et la fumée accusait trois fois une lubie).
INVALIDE() { [ "$ko" = 0 ] || { echo "  ⚠️ $1, après un ❌ : l'épreuve continue, son verdict reste rouge"; return; }
  capture_arreter >/dev/null 2>&1; echo "=== V-R2 : MESURE INVALIDE, DIDIER ARRÊTÉ PAR LE JEU ($1), aucun verdict $(date +%T) ==="; exit 2; }

echo "=== T1 départ + start $(date +%T) ==="
ROUTE off; P route restart
timeout 10 gz service -s /world/stage/set_pose --reqtype gz.msgs.Pose --reptype gz.msgs.Boolean --timeout 3000 \
  --req 'name: "dadou_robot", position: {x: 0, y: 0, z: 0.3}, orientation: {w: 1}' >/dev/null 2>&1
sleep 2; P route_speed 1.0; ROUTE on; T0=$(date +%s); START; sleep 3
verdict "$(has scenario_start && echo 1 || echo 0)" "journal : scenario_start"

echo "=== T2 régisseur muet (attente de zero1, t≈50 s) $(date +%T) ==="
for i in $(seq 1 70); do hasid fault_start zero1 && break; sleep 1; done
capture_lire $NS/route_state msg 0 --tout-age --valeur on >/dev/null || INVALIDE "route pas ON à zero1 : $(capture_lire $NS/route_state msg 0 --tout-age)"
v=$(capture_lire $NS/route_speed_state msg 0 --tout-age); echo "  vitesse de la route : $v"      # à 0, le pilote ne coupe rien, exprès
python3 -c "import json,sys; sys.exit(not json.loads(sys.argv[1])['vitesse'] > 0)" "$v" 2>/dev/null || INVALIDE "vitesse tenue à 0 à zero1 : $v"
sleep 1.5; c0=$(num $NS/cmd_vel_follow linear.x); echo "  cmd_vel_follow pendant zero : $c0"
x0=$(num $NS/ground_truth/odom pose.pose.position.x)
pkill -STOP -f "[d]irector$|[d]irector "; echo "  régisseur gelé $(date +%T.%3N)"
sleep 2.5; r1=$(capture_lire $NS/route_state msg 0 --tout-age); m1=$(capture_lire $NS/route_state_cause msg 0 --tout-age)
pkill -CONT -f "[d]irector$|[d]irector "; echo "  2,5 s après le gel : route $r1, cause $m1 ; régisseur réveillé"
sleep 3; x1=$(num $NS/ground_truth/odom pose.pose.position.x); r2=$(capture_lire $NS/route_state msg 0 --tout-age)
echo "  x du gel à 3 s après le réveil : $x0 -> $x1 ; route $r2"
verdict "$(python3 -c "print(1 if '$c0'!='NaN' and abs(float('$c0'))<1e-6 else 0)")" "zero1 : cmd_vel_follow nul pendant la panne"
verdict "$([ "$r1" = off ] && [ "$r2" = off ] && [ "$m1" = '"muet"' ] && python3 -c "print(1 if 'NaN' not in ('$x0','$x1') and abs(float('$x1')-float('$x0'))<0.05 else 0)" || echo 0)" "régisseur gelé -> route coupée (muet), Didier immobile, même au réveil"
for i in 1 2 3; do P rehearsal/chat_move go; capture_lire $NS/route_state msg 3 --tout-age --valeur on >/dev/null && break; done
for i in $(seq 1 15); do hasid fault_stop zero1 && break; sleep 1; done
sleep 2; c1=$(num $NS/cmd_vel_follow linear.x); echo "  cmd_vel_follow après le GO : $c1"
verdict "$(python3 -c "print(1 if '$c1'!='NaN' and abs(float('$c1'))>1e-3 else 0)")" "GO de David après le régisseur muet -> Didier repart"

echo "=== T3 reboot sous un STOP de David (t≈70 s) $(date +%T) ==="
# voix <effet> : combien de voice_move de cet effet (hold, resume) d'ORIGINE DAVID le régisseur a journalisés ;
# voice <effet> <n> : un de plus que n, relevé avant l'envoi (T2 en a déjà laissé un de chaque)
# (ligne du journal : json.dumps trié, `"origine": "david"` dans le payload). Sinon un stop de Didier
# (le sélecteur en publie) passerait pour le STOP de David.
voix() { grep '"type": "voice_move"' "$(J)" 2>/dev/null | grep "\"effect\": \"$1\"" | grep -c '"origine": "david"'; }
voice() { [ "$(voix "$1")" -gt "$2" ]; }
# Forme brute « stop » / « go » = origine david (theatre_contrats.chat_move.lire_chat_move). Un message `-1` peut
# se perdre à la découverte : renvoyé jusqu'à ce que le journal l'ait vu (stop idempotent ;
# go espacé de plus que l'anti-rebond de 2 s).
n=$(voix hold); for i in 1 2 3; do P rehearsal/chat_move stop; sleep 1; voice hold $n && break; done
verdict "$(voice hold $n && echo 1 || echo 0)" "STOP de David reçu (voice_move hold)"
hasid fault_start reboot && echo "  STOP arrivé APRÈS le kill (variante « STOP pendant la mort »)"
for i in $(seq 1 30); do hasid fault_start reboot && break; sleep 1; done
has route_reenable_skipped && INVALIDE "route pas ON au kill de reboot"
for i in $(seq 1 15); do pgrep -f '/route_driver$|/route_driver ' >/dev/null && break; sleep 1; done
sleep 8   # au-delà de reenable_min_delay_s (6 s) : la relance serait partie
x0=$(num $NS/ground_truth/odom pose.pose.position.x); sleep 10; x1=$(num $NS/ground_truth/odom pose.pose.position.x)
echo "  x sous le STOP : $x0 -> $x1"
verdict "$(has route_reenable_held && ! has route_reenable && echo 1 || echo 0)" "sous le STOP : relance retenue (route_reenable_held, aucun route_reenable)"
verdict "$(python3 -c "print(1 if 'NaN' not in ('$x0','$x1') and abs(float('$x1')-float('$x0'))<0.05 else 0)")" "sous le STOP : Didier immobile après le reboot (< 5 cm en 10 s)"
n=$(voix resume); for i in 1 2 3; do P rehearsal/chat_move go; sleep 3; voice resume $n && break; done
for i in $(seq 1 40); do has route_reenable && break; sleep 1; done
verdict "$(has route_reenable && echo 1 || echo 0)" "journal : route_reenable après le GO de David"
verdict "$(pgrep -f '/route_driver$|/route_driver ' >/dev/null && echo 1 || echo 0)" "route_driver respawné et vivant"
sleep 2; c2=$(num $NS/cmd_vel_follow linear.x); echo "  cmd_vel_follow après le GO : $c2"
verdict "$(python3 -c "print(1 if '$c2'!='NaN' and abs(float('$c2'))>1e-3 else 0)")" "GO de David -> Didier repart"

echo "=== T4 couverture (fin du scénario, t=170 s) $(date +%T) ==="
for i in $(seq 1 150); do has scenario_end && break; sleep 1; done
verdict "$(has scenario_end && echo 1 || echo 0)" "journal : scenario_end"
manq=""; for id in batterie freeze1 visage_fige zero1 lubie reboot acoups liaison retard; do
  hasid fault_start $id && hasid fault_stop $id || manq="$manq $id"; done
echo "  ids sans start+stop :${manq:- aucun}"
verdict "$([ -z "$manq" ] && echo 1 || echo 0)" "chaque panne a fault_start et fault_stop"
verdict "$(has fault_error && echo 0 || echo 1)" "aucun fault_error"
echo "  journal : $(J)"
capture_arreter || { echo "=== V-R2 : mesure invalide (enregistreur mort), aucun verdict $(date +%T) ==="; exit 2; }
echo "  captures : $CAP"
echo "=== V-R2 : $ok OK, $ko KO $(date +%T) ==="
[ "$ko" = 0 ]
