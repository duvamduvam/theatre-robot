#!/bin/bash
# La VRAIE télécommande (Pi `c` : écran, faders, gant) pilote la sim, à la place de la simulée (T219).
#   ./telecommande-reelle.sh        sim lancée : le Pi passe en domaine 43, la télécommande simulée s'arrête
#   ./telecommande-reelle.sh --fin  le Pi revient au vrai robot (domaine 42), la simulée repart
# Rien n'est écrit sur le Pi : son conteneur est seulement recréé avec ROS_DOMAIN_ID=43. Son service le
# recrée en 42 à chaque redémarrage du Pi et à chaque déploiement : il ne reste jamais sur la sim par oubli.
# Les deux télécommandes portent le même nom de nœud et écrivent cmd_vel_remote : jamais ensemble.
set -euo pipefail
SIMULEE=didier-sim-telecommande
HOTES="$(dirname "$0")/../../deploy/hosts"
PI="${TELECOMMANDE_PI:-pi@$(sed -n '/^control:/,/^$/s/.*ansible_host: *\([0-9.]*\).*/\1/p' "$HOTES")}"
COMPOSE=ros2_ws/src/telecommande/conf/docker/arm/docker-compose-arm.yml

sur_domaine() {   # sudo -n : jamais de question de mot de passe ; la variable passe par `env`
    ssh -i "$HOME/.ssh/keys/didier" -o BatchMode=yes -o ConnectTimeout=8 "$PI" \
        "sudo -n env ROS_DOMAIN_ID=$1 docker compose -f $COMPOSE up -d --no-build &&
         sudo -n docker inspect dadou-telecommande-container --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -qx ROS_DOMAIN_ID=$1"
}

case "${1:-}" in
"")
    docker ps --format '{{.Names}}' | grep -qx didier-sim-monde || { echo "La sim ne tourne pas."; exit 1; }
    docker stop "$SIMULEE" >/dev/null
    sur_domaine 43 || { docker start "$SIMULEE" >/dev/null; echo "ÉCHEC : la télécommande simulée est relancée."; exit 1; }
    echo "La vraie télécommande pilote la sim." ;;
--fin)
    sur_domaine 42 || { echo "ÉCHEC : le Pi n'est PAS revenu en domaine 42 (redémarre-le)."; exit 1; }
    if docker ps -a --format '{{.Names}}' | grep -qx "$SIMULEE"; then docker start "$SIMULEE" >/dev/null; fi
    echo "La télécommande est revenue au vrai robot." ;;
*)
    sed -n '2,4p' "$0"; exit 2 ;;
esac
