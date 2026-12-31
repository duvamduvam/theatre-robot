#!/bin/bash
# Protocole caméra de la chaîne roues (spec L4 décision 33, lot L4d-1a ; joué en L4d-1b).
# À exécuter DANS le conteneur robot, ROUES HORS SOL, caméra en face, David aux FADERS de la
# télécommande neuve. Ce script ne publie AUCUN mouvement (§7 de la spec) : il annonce chaque geste,
# David le fait, puis le script lit robot.log (« cmd left … » = PWM posé par update_cmd, « wheels
# stopped » = coupure) et les topics, et rend le verdict. Il garde ce qui n'est pas un mouvement :
# le verrou e_stop (C3 a) et la mort du deadman (C4).
#
# Jusqu'à L4d-1a, ses quatre épreuves publiaient des `wheels` hors animation que wheels_bridge
# convertissait sur cmd_vel_remote : cette branche est supprimée (D24), l'ancienne télécommande ne
# conduit plus. Texte complet du protocole : docs/operations.md § « Protocole caméra ».
#
# C0 précondition : roues/battement à 5 Hz (twist_deadman vivant)
# C1 conduire     : armer, pousser, croiser, lâcher ; puis à 40 % -> PWM posés, arrêt au lâcher
# C2 repos        : dix retours au centre sans regarder, ne plus toucher -> rien ne tourne au repos
# C3 on coupe     : (a) e_stop verrouillé puis levé ; (b) Wi-Fi de la télécommande coupé 10 s ;
#                   (c) service de la télécommande arrêté -> arrêt < 1 s, pas de reprise
# C4 (DERNIER, destructif) twist_deadman tué en plein mouvement -> coupure LOCALE de wheels_node
#    < 1 s ; puis relancer le service du robot.
#
# T305 (31/12) : un délai d'arrêt se compte depuis la COUPURE de la source, jamais depuis le dernier PWM
# (des PWM posés 4,9 s après la coupure, puis l'arrêt à 5 s, s'affichaient « 100 ms »). C4 coupe lui-même :
# il date son signal. En C3b et C3c c'est David qui coupe, sur un autre appareil : le robot ne connaît pas
# cet instant (la touche Entrée vient après le geste), donc le script REFUSE DE CONCLURE sur le délai.
# Journal illisible, tourné ou raccourci depuis le repère : KO, jamais « 0 PWM ».
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
# Namespace du robot (lot L1b) : les nœuds vivent sous /<ROBOT_NAME>/ (défaut
# /didier/). Un nom RELATIF tapé dans la CLI se résout à la RACINE, pas dans ce
# namespace : chaque topic est donc préfixé par $NS, placé JUSTE APRÈS le verbe
# (`ros2 topic pub $NS/x …`, options après) — forme gravée par
# robot/tests/unit/test_namespace_contract.py.
NS="/${ROBOT_NAME:-didier}"
LOG=/home/ros2_ws/log/robot.log
ok=0; ko=0; nc=0

# --- lecture des preuves (testée sans lancer ce script : test_protocole_camera.py) ---
# repere : « lignes:inode » du journal (les preuves se lisent APRÈS lui), ou « illisible ».
repere() { local n; n=$(wc -l 2>/dev/null < "$LOG") && echo "$n:$(stat -c %i "$LOG")" || echo illisible; }
# lisible <repère> : le journal est toujours celui du repère, et pas plus court.
lisible() { [ -r "$LOG" ] && [ "$(stat -c %i "$LOG")" = "${1#*:}" ] && [ "$(wc -l < "$LOG")" -ge "${1%:*}" ]; }
# preuves <repère> : « N_pwm N_stop dernier_évènement écart_ms » des lignes écrites depuis le repère
# (écart = du dernier PWM posé à l'arrêt qui le suit, -1 sans arrêt : PAS un délai de réaction, voir
# delai_coupure). Journal illisible : « -1 -1 illisible -1 », que tout verdict refuse.
preuves() {
  lisible "$1" || { echo "-1 -1 illisible -1"; return; }
  tail -n +"$(( ${1%:*} + 1 ))" "$LOG" | python3 -c '
import re, sys
from datetime import datetime
evts = []
for l in sys.stdin:
    m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3})", l)
    if m and ("cmd left" in l or "wheels stopped" in l):
        evts.append((datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S,%f"), "pwm" if "cmd left" in l else "stop"))
pwm = [t for t, k in evts if k == "pwm"]
stops = [t for t, k in evts if k == "stop" and pwm and t >= pwm[-1]]
ecart = round((stops[0] - pwm[-1]).total_seconds() * 1000) if stops else -1
print(len(pwm), sum(1 for _t, k in evts if k == "stop"), evts[-1][1] if evts else "rien", ecart)'
}
# delai_coupure <repère> <instant « AAAA-MM-JJ hh:mm:ss,mmm » de la coupure> : millisecondes de la
# coupure au premier arrêt, si les roues tournaient à la coupure et ne repartent pas ensuite. Sinon un MOT
# (aucun délai n'est mesuré) : illisible, sans_instant, immobile, jamais, reprise.
delai_coupure() {
  lisible "$1" || { echo illisible; return; }
  tail -n +"$(( ${1%:*} + 1 ))" "$LOG" | python3 -c '
import re, sys
from datetime import datetime
FORMAT = "%Y-%m-%d %H:%M:%S,%f"
if not sys.argv[1]:
    sys.exit(print("sans_instant"))
coupure = datetime.strptime(sys.argv[1], FORMAT)
evts = []
for l in sys.stdin:
    m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3})", l)
    if m and ("cmd left" in l or "wheels stopped" in l):
        evts.append((datetime.strptime(m.group(1), FORMAT), "pwm" if "cmd left" in l else "stop"))
avant = [k for t, k in evts if t <= coupure]
apres = [(t, k) for t, k in evts if t > coupure]
arret = next((i for i, (_t, k) in enumerate(apres) if k == "stop"), None)
if not avant or avant[-1] != "pwm":
    print("immobile")
elif arret is None:
    print("jamais")
elif any(k == "pwm" for _t, k in apres[arret:]):
    print("reprise")
else:
    print(round((apres[arret][0] - coupure).total_seconds() * 1000))' "$2"
}
# sous_1s <délai> : vrai pour un nombre de 0 à 999, faux pour un mot ou rien.
sous_1s() { [[ "$1" =~ ^[0-9]+$ ]] && [ "$1" -lt 1000 ]; }
# --- fin de la lecture des preuves ---
geste() { echo; echo ">>> $1"; read -r -p "    (Entrée quand c'est fait) " _; }
# verdict 1|nc|0 : nc = NON CONCLU, jamais compté comme réussi.
verdict() {
  case "$1" in
    1) ok=$((ok + 1)); echo "  ✅ $2" ;;
    nc) nc=$((nc + 1)); echo "  ⚠️ NON CONCLU $2" ;;
    *) ko=$((ko + 1)); echo "  ❌ $2" ;;
  esac
}

echo "=== C0 battement de la chaîne roues $(date +%T.%3N) ==="
# Les 3 s partent du PREMIER battement reçu (horodatage de réception, -i), pas du lancement de la
# CLI : son démarrage et la découverte en mangeaient une partie (faux KO, T20). 10 s au plus en tout.
n=$(timeout 10 ros2 topic echo $NS/roues/battement std_msgs/msg/Empty --qos-reliability best_effort -i 2>/dev/null \
  | python3 -c '
import sys
t = [int(l.split(":")[1]) for l in sys.stdin if l.startswith("received_timestamp:")]
print(sum(1 for x in t[1:] if x - t[0] <= 3_000_000_000))')
verdict "$([ "$n" -ge 12 ] && echo 1 || echo 0)" "C0 roues/battement : $n en 3 s (≥ 12)"

echo "=== C1 conduire $(date +%T.%3N) ==="
r=$(repere)
geste "Armer, pousser les deux faders, les croiser dans un sens puis dans l'autre, tirer en arrière, LÂCHER (faders au centre)"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
verdict "$([ "$pwm" -ge 1 ] && [ "$fin" = stop ] && echo 1 || echo 0)" "C1 pleine vitesse : $pwm PWM posés, fin « $fin » (sens des roues : à la caméra)"
r=$(repere)
geste "Réglages : vitesse manuelle à 40 %, puis Conduire, armer, pousser les deux faders, LÂCHER"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
verdict "$([ "$pwm" -ge 1 ] && [ "$fin" = stop ] && echo 1 || echo 0)" "C1 à 40 % : $pwm PWM posés, fin « $fin » (PWM réduit : à comparer dans $LOG)"

echo "=== C2 repos des faders $(date +%T.%3N) ==="
geste "Armer, faire dix allers et retours au centre SANS REGARDER, puis ne plus toucher"
r=$(repere); sleep 12
read -r pwm stops fin ecart <<< "$(preuves "$r")"
verdict "$([ "$pwm" = 0 ] && echo 1 || echo 0)" "C2 faders lâchés 12 s : $pwm PWM posés (0) ; « 10 s au centre » désarme : à l'écran"

echo "=== C3 on coupe, faders poussés $(date +%T.%3N) ==="
# T20 : le verrou n'est levé que s'il a été reçu (sinon la CLI échoue au bout de 5 s, erreur
# affichée) et que tout est OK jusque-là ; sinon il RESTE posé et le protocole s'arrête.
arret() {
  echo "=== PROTOCOLE ARRÊTÉ ($1) : $ok OK, $ko KO $(date +%T.%3N) — e_stop NON levé ; à la main :" \
    "ros2 topic pub $NS/e_stop std_msgs/msg/Bool \"{data: false}\" --once ==="
  exit 1
}
ros2 topic pub $NS/e_stop std_msgs/msg/Bool "{data: true}" --once --max-wait-time-secs 5 >/dev/null \
  || { verdict 0 "C3a e_stop non posé (aucun abonné en 5 s)"; arret "verrou non posé"; }
r=$(repere)
geste "(a) e_stop VERROUILLÉ : armer, pousser les deux faders 3 s, lâcher"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
verdict "$([ "$pwm" = 0 ] && echo 1 || echo 0)" "C3a sous e_stop : $pwm PWM posés (0)"
[ "$ko" = 0 ] || arret "un KO avant de lever le verrou"
ros2 topic pub $NS/e_stop std_msgs/msg/Bool "{data: false}" --once --max-wait-time-secs 5 >/dev/null \
  || arret "levée du verrou non reçue"
echo "  verrou levé $(date +%T.%3N)"
r=$(repere)
geste "(b) Armer, pousser, COUPER le Wi-Fi de la télécommande 10 s (faders toujours poussés), le rétablir, attendre « liaison » verte"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
r2=$(repere); sleep 5
read -r pwm2 _s2 _f2 _e2 <<< "$(preuves "$r2")"
verdict "$([ "$fin" = stop ] && [ "$ecart" -ge 0 ] && [ "$ecart" -lt 1000 ] && [ "$pwm2" = 0 ] && echo nc || echo 0)" \
  "C3b Wi-Fi coupé : fin « $fin », $ecart ms après le dernier PWM, $pwm2 PWM dans les 5 s après le retour (0) ; délai depuis la COUPURE (< 1 000) non mesuré : instant inconnu du robot ; « liaison perdue » à l'écran"
geste "Toucher STOP puis GO si besoin, réarmer à la main (faders au centre), pousser"
r=$(repere)
geste "(c) Faders poussés : ARRÊTER le service de la télécommande sur son Pi"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
verdict "$([ "$fin" = stop ] && [ "$ecart" -ge 0 ] && [ "$ecart" -lt 1000 ] && echo nc || echo 0)" \
  "C3c service arrêté : fin « $fin », $ecart ms après le dernier PWM ; délai depuis la COUPURE (< 1 000) non mesuré : instant inconnu du robot"

echo "=== C4 (DERNIER) twist_deadman tué en plein mouvement $(date +%T.%3N) ==="
r=$(repere)     # AVANT le geste : il faut voir les roues tourner à l'instant de la coupure
geste "Relancer le service de la télécommande, armer, POUSSER les deux faders et les tenir"
coupure=$(date "+%F %T,%3N")   # même machine, même heure locale que robot.log
if pkill -f twist_deadman; then echo "twist_deadman tué $coupure"; else coupure=""; fi
sleep 2
delai=$(delai_coupure "$r" "$coupure")
verdict "$(sous_1s "$delai" && echo 1 || echo 0)" \
  "C4 deadman tué : arrêt local « $delai » (ms depuis le signal, < 1 000) ; « liaison perdue » à l'écran"
echo "=== PROTOCOLE : $ok OK, $ko KO, $nc non conclu(s) $(date +%T.%3N) — restaurer : systemctl restart robot.service ==="
[ "$ko" = 0 ] && [ "$nc" = 0 ]   # code de sortie : un délai non mesuré n'autorise aucun roulage
