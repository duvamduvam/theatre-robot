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
# C1 conduire     : armer, pousser, croiser, lâcher ; un seul fader, puis l'autre (T31) ; puis à 40 %
#                   -> PWM posés, roue du fader au centre à 0, PWM réduits à 40 %, arrêt au lâcher
# C2 repos        : dix retours au centre sans regarder, ne plus toucher -> rien ne tourne au repos
# C3 on coupe     : (a) e_stop verrouillé puis levé ; (b) réseau de la télécommande coupé 10 s ;
#                   (c) service de la télécommande arrêté -> arrêt < 1 s, pas de reprise
# C4 (DERNIER, destructif) twist_deadman tué en plein mouvement -> coupure LOCALE de wheels_node
#    < 1 s ; puis relancer le service du robot.
#
# T305 (31/12) : un délai d'arrêt se compte depuis la COUPURE de la source, jamais depuis le dernier PWM
# (des PWM posés 4,9 s après la coupure, puis l'arrêt à 5 s, s'affichaient « 100 ms »). C4 coupe lui-même :
# il date son signal. En C3b et C3c la coupure se fait sur le Pi de la télécommande, par
# machines/telecommande/scripts/couper-liaison.sh : il prévient ce script (TCP, ouvert pendant l'étape
# seulement), qui note SA propre heure puis répond « ok » ; l'autre ne coupe qu'après ce ok.
# « 0 PWM » ne prouve rien si rien n'a été demandé : C2 et C3a comptent les cmd_vel_remote reçus.
# NON CONCLU = pas mesuré : jamais compté comme réussi. Journal illisible, tourné ou raccourci depuis le
# repère : KO, jamais « 0 PWM ».
# 2e relecture (31/12) : en C3b et C3c, un arrêt jamais vu ou une reprise pose l'e_stop et finit là (C4 tuerait
# le garde qui reste). En C4, l'e_stop, en amont du deadman tué, n'arrête plus rien : couper la puissance.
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
PORT_COUPURE=${PORT_COUPURE:-8799}                  # le même dans couper-liaison.sh
ATTENTE_COUPURE_S=${ATTENTE_COUPURE_S:-180}
IP_TELECOMMANDE=${IP_TELECOMMANDE:-}                # demandée avant C3b : elle seule fait dater une coupure

# --- lecture des preuves (testée sans lancer ce script : test_protocole_camera.py) ---
# repere : « lignes:inode » du journal (les preuves se lisent APRÈS lui), ou « illisible ».
repere() { local n; n=$(wc -l 2>/dev/null < "$LOG") && echo "$n:$(stat -c %i "$LOG")" || echo illisible; }
# lisible <repère> : le journal est toujours celui du repère, et pas plus court.
lisible() { [ -r "$LOG" ] && [ "$(stat -c %i "$LOG")" = "${1#*:}" ] && [ "$(wc -l < "$LOG")" -ge "${1%:*}" ]; }
# journal_entier : vrai si robot.log porte encore tous les nœuds. Chaque nœud tourne lui-même le journal à
# minuit : le dernier à le faire laisse les autres écrire dans l'ancien fichier, et « 0 PWM » ne prouve plus
# rien. Vrai seulement si le conteneur (PID 1) a démarré aujourd'hui, et qu'aucun fichier tourné n'a été
# renommé ni écrit depuis.
journal_entier() {
  local age debut f
  age=$(ps -o etimes= -p 1) && [[ "$age" =~ ^\ *[0-9]+$ ]] || return 1
  debut=$(( EPOCHSECONDS - age ))
  [ "$(printf '%(%F)T' "$debut")" = "$(printf '%(%F)T' -1)" ] || return 1
  for f in "$LOG".*; do
    [ ! -e "$f" ] || [ "$(stat -c %Z "$f")" -lt "$debut" ] || return 1
  done
}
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
# instant : l'heure d'ici, comme robot.log l'écrit. Par bash, pas par `date` : le `date` d'uutils (le PC, pas le
# Pi) écrit 34,073 s « 34,734 » avec %3N, il mange le zéro.
instant() { local t=${EPOCHREALTIME/[.,]/}; printf '%(%F %T)T,%s\n' "${t:0:-6}" "${t: -6:3}"; }
# juger_delai <délai ou mot> <0|nc> : le verdict ; le second argument est celui d'un délai de 1 s ou plus.
juger_delai() {
  case "$1" in
    immobile|sans_instant) echo nc ;;               # rien à mesurer : les roues ne tournaient pas, ou pas de coupure
    ''|*[!0-9]*) echo 0 ;;                          # jamais, reprise, illisible
    *) if [ "$1" -lt 1000 ]; then echo 1; else echo "$2"; fi ;;
  esac
}
# vivant <nom> : un processus de ce nom tourne (ni mort, ni zombie, ni figé).
vivant() { pgrep -r R,S,D -f "$1" >/dev/null; }
# juger_sans_pwm <PWM posés> <consignes reçues> : 0 PWM ne vaut que si une consigne arrivait et que
# wheels_node était là pour la refuser.
juger_sans_pwm() {
  if [ "$1" != 0 ]; then echo 0
  elif [ "$2" -ge 1 ] && vivant wheels_node; then echo 1
  else echo nc; fi
}
# maxima <repère> : « gauche droite », les plus grands PWM posés depuis le repère (0 0 sans PWM).
maxima() {
  lisible "$1" || { echo "-1 -1"; return; }
  tail -n +"$(( ${1%:*} + 1 ))" "$LOG" | python3 -c '
import re, sys
poses = re.findall(r"cmd left \S+ duty cycle (\d+) .*?cmd right \S+ duty cycle (\d+)", sys.stdin.read())
print(max((int(g) for g, _d in poses), default=0), max((int(d) for _g, d in poses), default=0))'
}
# plafond_40 <PWM à 100 %> : le plus grand PWM admis à 40 % de vitesse. Le PWM part de MIN_PWM (Wheels.duty) :
# seul ce qui le dépasse est réduit. 160 : la consigne est tronquée au pour cent (137), le PCA9685 au pas de 16.
MIN_PWM=5000      # Wheels.MIN_PWM (didier_core/actions/wheels.py)
plafond_40() { echo $(( MIN_PWM + ($1 - MIN_PWM) * 40 / 100 + 160 )); }
# recus <fichier> <lignes à sauter> : « N_reçus N_non_nuls » des Twist écrits par ecouter_remote (CSV, six nombres).
recus() {
  tail -n +"$(( $2 + 1 ))" "$1" | awk -F, 'NF == 6 { n++; if ($1 + 0 != 0 || $6 + 0 != 0) m++ } END { print n + 0, m + 0 }'
}
# attendre_coupure <reseau|service> : attend couper-liaison.sh, note l'heure d'ICI (celle de robot.log), PUIS
# répond « ok » ; écrit cet instant, ou rien. Un autre mot, ou une autre adresse que $IP_TELECOMMANDE (le port est
# ouvert à tout le réseau), ne reçoit pas de ok : l'autre côté ne coupe rien. L'appelant est affiché.
attendre_coupure() {
  python3 -c '
import socket, sys, time
from datetime import datetime
mot, fin = sys.argv[1].encode(), time.monotonic() + float(sys.argv[3])
with socket.create_server(("", int(sys.argv[2]))) as ecoute:
    while (reste := fin - time.monotonic()) > 0:
        ecoute.settimeout(reste)
        try:
            lien, (adresse, _port) = ecoute.accept()
        except TimeoutError:
            break
        with lien:
            if adresse != sys.argv[4]:
                print(f"    coupure demandée par {adresse} : REFUSÉE (attendue de « {sys.argv[4]} »)", file=sys.stderr)
                continue
            print(f"    coupure demandée par {adresse}", file=sys.stderr)
            lien.settimeout(2)
            try:
                if lien.recv(64).strip() != mot:
                    continue
                instant = datetime.now().strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]
                lien.sendall(b"ok\n")
            except OSError:
                continue
        print(instant)
        break' "$1" "$PORT_COUPURE" "$ATTENTE_COUPURE_S" "$IP_TELECOMMANDE"
}
# verdict 1|nc|0 : nc = NON CONCLU, jamais compté comme réussi.
verdict() {
  case "$1" in
    1) ok=$((ok + 1)); echo "  ✅ $2" ;;
    nc) nc=$((nc + 1)); echo "  ⚠️ NON CONCLU $2" ;;
    *) ko=$((ko + 1)); echo "  ❌ $2" ;;
  esac
}
# --- fin de la lecture des preuves ---
geste() { echo; echo ">>> $1"; read -r -p "    (Entrée quand c'est fait) " _; }
# ecouter_remote : les cmd_vel_remote reçus, un par ligne, dans $TRACE (lecture seule) ; fin_ecoute l'arrête.
ecouter_remote() { ecouter cmd_vel_remote geometry_msgs/msg/Twist; }
ecouter() {
  TRACE=$(mktemp)
  PYTHONUNBUFFERED=1 ros2 topic echo $NS/$1 "$2" --csv >> "$TRACE" 2>/dev/null &
  ECOUTE=$!
  disown "$ECOUTE"
  trap fin_ecoute EXIT
}
fin_ecoute() { trap - EXIT; kill "$ECOUTE" 2>/dev/null; rm -f "$TRACE"; }
# consigne_coupure <reseau|service> : la commande à lancer sur le Pi de la télécommande.
consigne_coupure() {
  echo "    sur le Pi de la télécommande : sudo ~/ros2_ws/src/telecommande/conf/scripts/couper-liaison.sh $1 IP_DU_ROBOT"
  echo "    (IP de ce robot : $(hostname -I)) — attendue pendant $ATTENTE_COUPURE_S s ; elle coupe 5 s après son lancement"
}
# Tous les abonnés doivent être là (T177) : --once seul se contente du premier, qui peut être un servo
# et pas le mux. Mux, corps sûr, animations_node et les cinq servo_node.
ABONNES_E_STOP=8
arret() {
  echo "=== PROTOCOLE ARRÊTÉ ($1) : $ok OK, $ko KO, $nc non conclu(s) $(date +%T) — e_stop NON levé ; à la main :" \
    "ros2 topic pub $NS/e_stop std_msgs/msg/Bool \"{data: false}\" --once -w $ABONNES_E_STOP ==="
  exit 1
}
# poser_e_stop [abonnés exigés, défaut 1]
poser_e_stop() { ros2 topic pub $NS/e_stop std_msgs/msg/Bool "{data: true}" --once -w "${1:-1}" --max-wait-time-secs 5 >/dev/null; }
# tourne_encore <délai ou mot> : l'arrêt n'a pas été vu, ou n'a pas tenu.
tourne_encore() { [[ "$1" =~ ^(jamais|reprise|illisible)$ ]]; }
couper_puissance() {
  echo; echo "  ################################################"
  echo "  ###   ROUES EN MARCHE : COUPER LA PUISSANCE   ###"
  echo "  ################################################"; echo "  $1"
}
# finir_si_tourne <délai ou mot> <étape> : e_stop posé et protocole fini, avant l'étape qui tue le deadman.
finir_si_tourne() {
  tourne_encore "$1" || return 0
  couper_puissance "sans attendre l'e_stop, qui part maintenant"
  poser_e_stop      # tout de suite, au premier abonné trouvé ; puis à tous, le mux compris
  if poser_e_stop "$ABONNES_E_STOP"; then echo "  e_stop posé ; si elles tournent encore, il n'a pas suffi"
  else echo "  e_stop NON posé partout (moins de $ABONNES_E_STOP abonnés en 5 s)"; fi
  arret "$2 : arrêt « $1 »"
}

echo "=== C0 battement de la chaîne roues $(date +%T) ==="
journal_entier || {
  echo "=== PROTOCOLE REFUSÉ : conteneur démarré avant minuit, ou robot.log tourné depuis ; des nœuds peuvent écrire" \
    "dans l'ancien. Sur le Pi du robot : sudo systemctl restart robot.service, puis relancer ce script ==="
  exit 1
}
# Les 3 s partent du PREMIER battement reçu (horodatage de réception, -i), pas du lancement de la
# CLI : son démarrage et la découverte en mangeaient une partie (faux KO, T20). 10 s au plus en tout.
n=$(timeout 10 ros2 topic echo $NS/roues/battement std_msgs/msg/Empty --qos-reliability best_effort -i 2>/dev/null \
  | python3 -c '
import sys
t = [int(l.split(":")[1]) for l in sys.stdin if l.startswith("received_timestamp:")]
print(sum(1 for x in t[1:] if x - t[0] <= 3_000_000_000))')
verdict "$([ "$n" -ge 12 ] && echo 1 || echo 0)" "C0 roues/battement : $n en 3 s (≥ 12)"

echo "=== C1 conduire $(date +%T) ==="
r=$(repere)
geste "Armer, pousser les deux faders À FOND, les croiser dans un sens puis dans l'autre, tirer en arrière, LÂCHER (faders au centre)"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
read -r g100 d100 <<< "$(maxima "$r")"
verdict "$([ "$pwm" -ge 1 ] && [ "$fin" = stop ] && echo 1 || echo 0)" "C1 pleine vitesse : $pwm PWM posés, fin « $fin » (sens des roues : à la caméra)"
r=$(repere)
geste "UN SEUL fader : pousser le GAUCHE, le droit reste au centre, LÂCHER"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
read -r g d <<< "$(maxima "$r")"
verdict "$([ "$g" -ge 1 ] && [ "$d" = 0 ] && [ "$fin" = stop ] && echo 1 || echo 0)" "C1 fader gauche seul : PWM gauche $g, droite $d (0), fin « $fin »"
r=$(repere)
geste "L'inverse : pousser le DROIT, le gauche reste au centre, LÂCHER"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
read -r g d <<< "$(maxima "$r")"
verdict "$([ "$d" -ge 1 ] && [ "$g" = 0 ] && [ "$fin" = stop ] && echo 1 || echo 0)" "C1 fader droit seul : PWM droite $d, gauche $g (0), fin « $fin »"
r=$(repere)
geste "Réglages : vitesse manuelle à 40 %, puis Conduire, armer, pousser les deux faders À FOND, LÂCHER"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
read -r g40 d40 <<< "$(maxima "$r")"
verdict "$([ "$g40" -ge 1 ] && [ "$d40" -ge 1 ] && [ "$g40" -le "$(plafond_40 "$g100")" ] && [ "$d40" -le "$(plafond_40 "$d100")" ] && [ "$fin" = stop ] && echo 1 || echo 0)" \
  "C1 à 40 % : $pwm PWM posés, au plus $g40 à gauche et $d40 à droite (≤ $(plafond_40 "$g100") et $(plafond_40 "$d100"), pour $g100 et $d100 à 100 %), fin « $fin »"

echo "=== C2 repos des faders $(date +%T) ==="
ecouter_remote
geste "Armer, faire dix allers et retours au centre SANS REGARDER, puis ne plus toucher ; Entrée AUSSITÔT (à 10 s au centre, la télécommande se désarme et se tait)"
r=$(repere); deja=$(wc -l < "$TRACE"); sleep 12
read -r pwm stops fin ecart <<< "$(preuves "$r")"
read -r n _non_nuls <<< "$(recus "$TRACE" "$deja")"
fin_ecoute
verdict "$(juger_sans_pwm "$pwm" "$n")" \
  "C2 faders lâchés 12 s : $pwm PWM posés (0), $n cmd_vel_remote reçus (≥ 1, wheels_node vivant) ; « 10 s au centre » désarme : à l'écran"

echo "=== C3 on coupe, faders poussés $(date +%T) ==="
# T20 : le verrou n'est levé que s'il a été reçu (sinon la CLI échoue au bout de 5 s, erreur
# affichée) et que tout est OK jusque-là ; sinon il RESTE posé et le protocole s'arrête.
poser_e_stop "$ABONNES_E_STOP" || { verdict 0 "C3a e_stop non posé (moins de $ABONNES_E_STOP abonnés en 5 s)"; arret "verrou non posé"; }
ecouter_remote
r=$(repere)
geste "(a) e_stop VERROUILLÉ : armer, pousser les deux faders 3 s, lâcher"
read -r pwm stops fin ecart <<< "$(preuves "$r")"
read -r n non_nuls <<< "$(recus "$TRACE" 0)"
fin_ecoute
bon=$(juger_sans_pwm "$pwm" "$non_nuls")
verdict "$bon" "C3a sous e_stop : $pwm PWM posés (0), $non_nuls cmd_vel_remote non nuls reçus sur $n (≥ 1, wheels_node vivant)$(
  [ "$bon" = nc ] && echo " : l'e_stop n'est PAS prouvé")"
[ "$ko" = 0 ] && [ "$nc" = 0 ] || arret "un KO ou un non conclu avant de lever le verrou"
ros2 topic pub $NS/e_stop std_msgs/msg/Bool "{data: false}" --once -w $ABONNES_E_STOP --max-wait-time-secs 5 >/dev/null \
  || arret "levée du verrou non reçue"
echo "  verrou levé $(date +%T)"

echo "=== C3b réseau de la télécommande coupé 10 s $(date +%T) ==="
while [ -z "$IP_TELECOMMANDE" ] && read -r -p "    IP du Pi de la télécommande (hostname -I, là-bas) : " IP_TELECOMMANDE; do :; done
ecouter telecommande/etat theatre_interfaces/msg/StringTime      # publié toutes les 2 s, même manche désarmé
r=$(repere); revenus=0
echo ">>> (b) Préparer la commande, armer, la lancer, puis POUSSER les deux faders et les TENIR jusqu'au retour de la liaison :"
consigne_coupure reseau
coupure=$(attendre_coupure reseau)
if [ -n "$coupure" ]; then
  echo "  coupure annoncée $coupure, réseau rétabli dans 10 s"
  sleep 12      # une reprise ne se cherche qu'APRÈS le retour, même si Entrée vient trop tôt
  deja=$(wc -l < "$TRACE")
  geste "Faders TOUJOURS poussés : attendre « liaison » verte à l'écran de la télécommande"
  sleep 5
  revenus=$(( $(wc -l < "$TRACE") - deja ))
fi
fin_ecoute
delai=$(delai_coupure "$r" "$coupure")
read -r pwm stops fin ecart <<< "$(preuves "$r")"
bon=$(juger_delai "$delai" 0); motif=""
# Liaison perdue, l'arrêt vient d'un délai de 400 ms ; plus tôt, un zéro est arrivé (faders lâchés, liaison pas
# coupée). Et sans rien reçu de la télécommande après le retour, « pas de reprise » n'a pas été mis à l'épreuve.
if [ "$bon" = 1 ] && [ "$ecart" -lt 390 ]; then
  bon=nc; motif=" : arrêté par un zéro reçu, PAS par la perte de la liaison"
elif [ "$bon" = 1 ] && [ "$revenus" -lt 1 ]; then
  bon=nc; motif=" : liaison pas revenue, l'absence de reprise n'est PAS prouvée"
fi
verdict "$bon" "C3b réseau coupé : arrêt « $delai » (ms depuis la coupure, < 1 000), $ecart ms après le dernier PWM (≥ 390), $revenus message(s) de la télécommande au retour (≥ 1), pas de reprise$motif ; « liaison perdue » à l'écran"
finir_si_tourne "$delai" C3b

echo "=== C3c service de la télécommande arrêté $(date +%T) ==="
geste "Faders au centre, toucher STOP puis GO si besoin"
r=$(repere)
echo ">>> (c) Préparer la commande, armer, la lancer, puis POUSSER les deux faders et les TENIR :"
consigne_coupure service
coupure=$(attendre_coupure service)
[ -n "$coupure" ] && { echo "  coupure annoncée $coupure"; sleep 5; }
delai=$(delai_coupure "$r" "$coupure")
# L'arrêt du service prend lui-même un temps que rien ne mesure : 1 s ou plus ne dit pas à qui il revient.
verdict "$(juger_delai "$delai" nc)" "C3c service arrêté : arrêt « $delai » (ms depuis la demande d'arrêt, < 1 000)"
finir_si_tourne "$delai" C3c

echo "=== C4 (DERNIER) twist_deadman tué en plein mouvement $(date +%T) ==="
r=$(repere)     # AVANT le geste : il faut voir les roues tourner à l'instant de la coupure
geste "Relancer le service de la télécommande (docker start dadou-telecommande-container), armer, POUSSER les deux faders et les tenir"
coupure=$(instant)
if pkill -f twist_deadman; then echo "twist_deadman tué $coupure"; else coupure=""; fi
sleep 2
delai=$(delai_coupure "$r" "$coupure")
read -r pwm stops fin ecart <<< "$(preuves "$r")"
bon=$(juger_delai "$delai" 0); motif=""
# Le garde LOCAL (wheels.py) coupe 400 ms après le dernier PWM : plus tôt, ou twist_deadman encore là, l'arrêt
# est venu d'un zéro reçu et ne dit rien du garde.
if [[ "$delai" =~ ^[0-9]+$ ]] && { [ "$ecart" -lt 390 ] || vivant twist_deadman; }; then
  bon=nc; motif=" : ce n'est PAS le garde local qui a été vu"
fi
verdict "$bon" "C4 deadman tué : arrêt « $delai » (ms depuis le signal, < 1 000), $ecart ms après le dernier PWM (≥ 390)$motif ; « liaison perdue » à l'écran"
tourne_encore "$delai" && couper_puissance "l'e_stop n'y peut rien : il agit avant le twist_deadman tué"
# Minuit passé pendant le protocole : le contrôle du départ ne vaut plus.
journal_entier || verdict nc "robot.log tourné pendant le protocole : des preuves ont pu partir dans l'ancien ; tout rejouer"
echo "=== PROTOCOLE : $ok OK, $ko KO, $nc non conclu(s) $(date +%T) — restaurer : systemctl restart robot.service ==="
[ "$ko" = 0 ] && [ "$nc" = 0 ]   # code de sortie : une épreuve non conclue n'autorise aucun roulage
