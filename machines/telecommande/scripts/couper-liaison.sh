#!/bin/bash
# Coupures C3b et C3c du protocole caméra (docs/operations.md, « Protocole caméra »), à lancer sur le Pi de
# la télécommande quand machines/robot/scripts/validate-cmdvel-protocol.sh le demande :
#   sudo couper-liaison.sh reseau  IP_DU_ROBOT    l'interface qui mène au robot, coupée 10 s puis rétablie
#   sudo couper-liaison.sh service IP_DU_ROBOT    le conteneur de la télécommande, arrêté
#
# Le délai d'arrêt des roues se compte depuis la coupure, à l'heure du ROBOT (T305) : ce script attend 5 s (le
# temps de pousser les faders), se connecte au robot, qui note son heure puis répond « ok », et ne coupe
# qu'APRÈS ce ok. Sans lui, il ne coupe RIEN. La coupure tourne détachée : lancée par SSH à travers
# l'interface qu'elle coupe, elle la rétablit quand même.
PORT_COUPURE=${PORT_COUPURE:-8799}              # le même dans validate-cmdvel-protocol.sh
CONTENEUR=dadou-telecommande-container          # docker/arm/docker-compose-arm.yml
refus() { echo "RIEN N'EST COUPÉ : $1" >&2; exit 1; }

quoi=$1; robot=$2
[[ "$quoi" =~ ^(reseau|service)$ ]] && [ -n "$robot" ] || refus "usage : couper-liaison.sh reseau|service IP_DU_ROBOT"
[ "$(id -u)" = 0 ] || refus "à lancer avec sudo"
if [ "$quoi" = reseau ]; then
  interface=$(ip route get "$robot" | sed -n 's/.* dev \([^ ]*\).*/\1/p' | head -n 1)
  [ -n "$interface" ] && [ "$interface" != lo ] || refus "aucune interface ne mène à $robot"
fi

echo "Coupure ($quoi${interface:+, $interface}) dans 5 s : POUSSER les faders et les TENIR"
sleep 5
exec 3<>"/dev/tcp/$robot/$PORT_COUPURE" || refus "le robot n'écoute pas (protocole pas à cette étape ?)"
echo "$quoi" >&3
read -r -t 5 reponse <&3
exec 3>&-
[ "$reponse" = ok ] || refus "pas de « ok » du robot"

if [ "$quoi" = reseau ]; then
  # La coupure détachée dit « coupee » quand elle a réussi. PIPE ignoré : si ce script est mort avant de la
  # lire, elle rétablit l'interface quand même.
  read -r fait < <(setsid bash -c 'trap "" PIPE; ip link set "$1" down || exit 1; echo coupee; exec >/dev/null
    sleep 10; until ip link set "$1" up; do sleep 1; done' coupure "$interface" </dev/null 2>/dev/null)
  [ "$fait" = coupee ] || { echo "ÉCHEC : $interface pas coupée" >&2; exit 1; }
  echo "$interface coupée, rétablie dans 10 s"
else
  docker stop "$CONTENEUR" || { echo "ÉCHEC : $CONTENEUR pas arrêté" >&2; exit 1; }
  echo "arrêté ; pour le relancer : docker start $CONTENEUR"
fi
