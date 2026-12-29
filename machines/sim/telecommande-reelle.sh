#!/bin/bash
# La VRAIE télécommande (Pi `c` : écran, faders, gant) pilote la sim, à la place de la simulée (T219).
#   ./telecommande-reelle.sh                  sim lancée : le Pi passe en domaine 43, la télécommande simulée s'arrête
#   ./telecommande-reelle.sh --fin            le Pi revient au vrai robot (domaine 42), la simulée repart
#   ./telecommande-reelle.sh --fin --simulee  Pi ÉTEINT, vérifié de tes yeux : la simulée repart quand même
#   ./telecommande-reelle.sh --rendre         le Pi revient en 42, rien d'autre (seance-chantiers.sh l'appelle)
# ATTENTION, UN REDÉMARRAGE DU PI LE REND AU VRAI ROBOT, même en pleine séance de sim : son service recrée
# le conteneur en 42 à chaque démarrage et à chaque déploiement. La pastille « SIM » de son écran dit où il
# est : sans elle, il conduit le vrai robot.
# Les deux télécommandes portent le même nom de nœud et écrivent cmd_vel_remote : jamais ensemble. Tant que
# le retour en 42 n'est pas CONFIRMÉ, la simulée reste arrêtée et le témoin reste posé.
set -euo pipefail
NS="/${ROBOT_NAME:-didier}"
SIMULEE=didier-sim-telecommande
HOTES="$(dirname "$0")/../../deploy/hosts"
PI="${TELECOMMANDE_PI:-pi@$(sed -n '/^control:/,/^$/s/.*ansible_host: *\([0-9.]*\).*/\1/p' "$HOTES")}"
COMPOSE=ros2_ws/src/telecommande/conf/docker/arm/docker-compose-arm.yml
# Le témoin « le Pi est peut-être en 43 », lu par seance-chantiers.sh.
JOURNAUX="${DIDIER_SIM_JOURNAUX:-$HOME/tmp/didier/sim}"
TEMOIN="$JOURNAUX/telecommande-reelle"

# Vrai si le conteneur du Pi est en domaine $1, relu après coup. Borné : un Pi éteint ou figé ne bloque pas.
# sudo -n : jamais de question de mot de passe ; la variable passe par `env`. flock : une liaison coupée
# laisse le premier `up` finir seul sur le Pi, le retour en 42 passe APRÈS lui, jamais avant. Sa sortie va
# dans un fichier du Pi : écrite dans une liaison coupée, elle le tuerait (SIGPIPE). Montrée s'il échoue.
sur_domaine() {
    local sortie="/tmp/telecommande-domaine-$1.log"
    echo "Je demande au Pi le domaine $1 : jusqu'à 60 s…"
    timeout --foreground 60 ssh -n -i "$HOME/.ssh/keys/didier" -o BatchMode=yes -o ConnectTimeout=5 "$PI" \
        "sudo -n flock /run/telecommande-domaine.lock env ROS_DOMAIN_ID=$1 docker compose -f $COMPOSE up -d --no-build >$sortie 2>&1 ||
         { code=\$?; tail -n 20 $sortie; exit \$code; }
         sudo -n docker inspect dadou-telecommande-container --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -qx ROS_DOMAIN_ID=$1"
}

# Vrai si la VRAIE télécommande parle dans la sim : son état porte le pilote `materiel`, la simulée `sim`.
# Le type est donné : sans lui, `ros2 topic echo` sort aussitôt quand le nœud n'est pas encore là.
noeud_repond() {
    echo "J'attends la vraie télécommande dans la sim : jusqu'à 90 s…"
    # shellcheck disable=SC2016  # $ROS_DISTRO est celui du conteneur
    docker exec didier-sim-monde timeout 90 bash -c 'NS='"$NS"'
        source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash
        until ros2 topic echo $NS/telecommande/etat theatre_interfaces/msg/StringTime --once --full-length \
              --qos-reliability reliable --field msg 2>/dev/null | grep -q materiel
        do sleep 1; done'
}

# Ctrl-C ou `kill` pendant une attente : rien n'est défait, on dit où ça en est. Le signal est renvoyé :
# seance-chantiers.sh, qui appelle --rendre, s'arrête aussi au lieu de continuer.
interrompu() {
    echo "INTERROMPU : le Pi est peut-être en 43 (sur la sim), la télécommande simulée n'est pas relancée. Lancer : $0 --fin"
    trap - "$1"
    kill -s "$1" $$
}
surveiller() { trap 'interrompu INT' INT; trap 'interrompu TERM' TERM; }

rendre() {
    surveiller
    if sur_domaine 42; then
        rm -f "$TEMOIN"
        trap - INT TERM     # le Pi est rendu : plus rien à dire
        echo "La télécommande revient en domaine 42 (son écran redémarre)."
    else
        echo "ATTENTION : retour au vrai robot NON CONFIRMÉ (Pi éteint ou injoignable ?), la télécommande est" \
             "peut-être encore sur la sim. Allumer ou redémarrer le Pi la rend au vrai robot."
        return 1
    fi
}

relancer_simulee() {
    if [ -n "$(docker ps -aq --filter name="^$SIMULEE\$")" ]; then
        docker start "$SIMULEE" >/dev/null
        echo "La télécommande simulée est relancée."
    else
        echo "Pas de télécommande simulée à relancer : elle repart avec seance-chantiers.sh."
    fi
}

case "$*" in
"")
    [ -n "$(docker ps -q --filter name='^didier-sim-monde$')" ] || { echo "La sim ne tourne pas."; exit 1; }
    mkdir -p "$JOURNAUX"
    surveiller
    touch "$TEMOIN"         # AVANT le passage en 43 : coupé en route, le doute reste écrit
    if [ -n "$(docker ps -q --filter name="^$SIMULEE\$")" ]; then docker stop "$SIMULEE" >/dev/null; fi
    if sur_domaine 43 && noeud_repond; then
        echo "La vraie télécommande pilote la sim (pastille « SIM » sur son écran)."
        exit 0
    fi
    echo "ÉCHEC : la vraie télécommande ne répond pas dans la sim."
    if rendre; then relancer_simulee; else
        echo "La télécommande simulée reste ARRÊTÉE (jamais deux ensemble). Ensuite : $0 --fin"
    fi
    exit 1 ;;
--fin)
    if rendre; then relancer_simulee; else
        echo "La télécommande simulée reste ARRÊTÉE. Le Pi est éteint, tu l'as vu : $0 --fin --simulee"
        exit 1
    fi ;;
"--fin --simulee")
    rendre || { rm -f "$TEMOIN"; echo "Relance demandée quand même : le Pi doit être ÉTEINT."; }
    relancer_simulee ;;
--rendre)
    rendre ;;
*)
    sed -n '2,6p' "$0"; exit 2 ;;
esac
