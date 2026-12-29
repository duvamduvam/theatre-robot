#!/usr/bin/env bash
# Séance « Chantiers » en UNE commande (15/11, demande de David : « go » et « parole on »
# retombaient parce que la régie et la tête n'étaient pas lancées par le compose).
# Lance : corps (monde + robot + télécommande), tête (vision, surcouche banc, chat ON),
# régie (rehearsal + sélecteur de jeu) et gaze_follower. SIM-ONLY (domaine 43).
# Ensuite, page scène http://localhost:8765/scene : Route ON, GO (il lance la séance, 09/12).
#   machines/sim/seance-chantiers.sh          # lance
#   machines/sim/seance-chantiers.sh --muet   # lance SANS AUCUN SON (17/12) : micro et haut-parleur factices
#   machines/sim/seance-chantiers.sh [--muet] --scenario NOM   # scénario de la régie (défaut jeu-a1, SANS panne, T163 ;
#                                       chantiers = 20 pannes TECHNIQUES, pour les tests ; T139 : chantiers-conversation = sans pannes motrices) ; après --muet si les deux
#   machines/sim/seance-chantiers.sh [...] --monde nantes --depart elephant  # un autre départ (défaut : anneaux)
#   machines/sim/seance-chantiers.sh [...] --monde chantiers   # l'ancien décor stylisé, celui des épreuves
#   machines/sim/seance-chantiers.sh --stop   # éteint tout (séance muette ou non)
set -euo pipefail
cd "$(dirname "$0")"
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.banc.yml)
# Carte NVIDIA connue de Docker (CDI) : Gazebo dessine dessus, vues à 20 images/s (28/12).
if docker info 2>/dev/null | grep -q 'nvidia.com/gpu=all'; then COMPOSE+=(-f docker-compose.rtx.yml); fi
# --muet : surcouche des faux arecord/aplay ; ni choix audio ni veille audio (rien ne doit sonner).
MUET=false
if [ "${1:-}" = "--muet" ]; then MUET=true; COMPOSE+=(-f docker-compose.muet.yml); shift; fi
# --scenario NOM (après --muet éventuel) : scénario de la régie, config/scenarios/NOM.yaml (T139).
# Défaut SANS panne technique (David, 25/12) : une panne discrète qu'il ne comprend pas ne sert
# à rien au théâtre ; les tests demandent « chantiers » explicitement (seance-synthetique.py).
SCENARIO=jeu-a1
if [ "${1:-}" = "--scenario" ]; then SCENARIO="${2:?--scenario veut un nom}"; shift 2; fi
# --monde NOM [--depart POINT] (après les autres) : nantes = l'île à l'échelle 1 (défaut depuis le
# 28/12, David), départs dans packages/didier_sim/worlds/nantes.departs.yaml ; la seance synthétique
# demande « chantiers ». La route de la régie porte le nom du monde.
MONDE=nantes
if [ "${1:-}" = "--monde" ]; then MONDE="${2:?--monde veut un nom}"; shift 2; fi
if [ "${1:-}" = "--depart" ]; then export DEPART="${2:?--depart veut un point}"; shift 2; fi
if [ "$MONDE" = nantes ]; then export DEPART="${DEPART:-anneaux}"; fi
export HEADLESS=true WORLD="$MONDE" REHEARSAL=true FACE=true DATA_EDIT=true CHAT=true
# Journaux de la sim hors du dépôt et de Nextcloud (16/11) : même expression que le compose ;
# créés par l'utilisateur (sinon Docker les crée root).
export DIDIER_SIM_JOURNAUX="${DIDIER_SIM_JOURNAUX:-$HOME/tmp/didier/sim}"
# Les dossiers : ceux que monte le compose (fumee/banc.py, journaux_du_compose ; bilan L3d du
# 28/11 — la liste était écrite ici, dans l'ancien fumee.sh et dans le programme de fumée).
journaux="$(python3 -c 'from fumee.banc import journaux_du_compose; print(*journaux_du_compose())')"
for d in $journaux; do mkdir -p "$DIDIER_SIM_JOURNAUX/$d"; done

# Veille audio du banc (22/11, onglet « Audio » de la page scène) : service HÔTE (PipeWire et
# Bluetooth ne sont que sur le PC), lu par le pont web en local. Un seul exemplaire, PID noté.
VEILLE_PID="$DIDIER_SIM_JOURNAUX/audio-veille.pid"
arreter_veille() {
  if [ -f "$VEILLE_PID" ] && kill -0 "$(cat "$VEILLE_PID")" 2>/dev/null; then kill "$(cat "$VEILLE_PID")"; fi
  rm -f "$VEILLE_PID"
}

# Journaux de la séance gardés AVANT le down (S0, 25/11) : la tête n'écrit que sur sa sortie
# standard, effacée avec le conteneur ; le 24/11, la panne du micro (5 phrases jetées) n'a
# plus pu être relue. Un dossier par séance ; jamais de secret dans ces sorties (la tête ne
# journalise aucune clé). Un conteneur absent est sauté sans erreur.
garder_journaux() {
  local d="$DIDIER_SIM_JOURNAUX/seances/$(date +%Y-%m-%d_%H%M)"
  mkdir -p "$d"
  for c in didier-sim-monde didier-sim-robot didier-sim-vision didier-sim-telecommande; do
    docker logs "$c" >"$d/$c.log" 2>&1 || rm -f "$d/$c.log"
  done
  docker cp didier-sim-monde:/tmp/rehearsal.log "$d/rehearsal.log" >/dev/null 2>&1 || true
  docker cp didier-sim-robot:/tmp/gaze.log "$d/gaze.log" >/dev/null 2>&1 || true
  echo "journaux de la séance gardés dans $d"
}

# T219 : la vraie télécommande laissée sur la sim (témoin de telecommande-reelle.sh) revient d'abord au vrai
# robot. Sans témoin, aucun accès au Pi ; Pi éteint, c'est dit et --stop va au bout.
rendre_telecommande() { [ ! -e "$DIDIER_SIM_JOURNAUX/telecommande-reelle" ] || ./telecommande-reelle.sh --rendre; }

if [ "${1:-}" = "--stop" ]; then rendre_telecommande || true; arreter_veille; garder_journaux; "${COMPOSE[@]}" down; exit 0; fi

# Micro + sortie de la tête choisis d'après ce qui est RÉELLEMENT branché (18/11 : le M50 codé
# en dur était éteint, PipeWire retombait en silence sur le micro du PC qui entendait Didier).
# AVANT le compose : la tête ouvre micro et sortie à son démarrage.
if [ "$MUET" = false ]; then
  python3 banc-vision/audio_banc.py choisir auto --sans-redemarrer \
    || echo "⚠️ choix audio automatique en échec : asound-pc.conf inchangé"

  # Détachée (setsid) : elle survit au terminal de la séance ; --stop l'arrête par son PID.
  arreter_veille
  setsid nohup python3 banc-vision/audio_veille.py > "$DIDIER_SIM_JOURNAUX/audio-veille.log" 2>&1 < /dev/null &
  echo $! > "$VEILLE_PID"
fi

# Jamais deux télécommandes dans la sim : au doute, la simulée n'est pas créée.
SANS_SIMULEE=()
rendre_telecommande || {
  SANS_SIMULEE=(--scale telecommande=0)
  echo "⚠️ séance SANS télécommande simulée. Pi éteint, vérifié : machines/sim/telecommande-reelle.sh --fin --simulee, puis relancer la séance."
}
"${COMPOSE[@]}" up -d "${SANS_SIMULEE[@]}"
ros() { docker exec "$1" bash -c "source /opt/ros/\$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && $2"; }

# Attendre que colcon ait fini dans chaque conteneur (install/setup.bash présent) et que le
# corps tourne (route_driver est lancé par la régie, donc on guette un node du robot).
for c in didier-sim-monde didier-sim-robot didier-sim-vision; do
  echo -n "attente $c "
  for _ in $(seq 1 120); do docker exec "$c" test -f /home/ros2_ws/install/setup.bash 2>/dev/null && break; echo -n .; sleep 5; done; echo
done
echo -n "attente des nodes du robot "
for _ in $(seq 1 60); do ros didier-sim-monde "ros2 node list 2>/dev/null" | grep -q "/didier/" && break; echo -n .; sleep 5; done; echo

docker exec -d didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 launch didier_jeu jeu.launch.py route:='"$MONDE"' scenario:='"$SCENARIO"' > /tmp/rehearsal.log 2>&1'
docker exec -d didier-sim-robot bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 run didier_core gaze_follower --ros-args -r __ns:=/didier > /tmp/gaze.log 2>&1'
echo "Séance prête : http://localhost:8765/scene → Route ON, GO lance la séance (journal régie : docker exec didier-sim-monde tail -f /tmp/rehearsal.log)"
