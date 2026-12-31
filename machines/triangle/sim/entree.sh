#!/bin/bash
# Entrée du conteneur : trouve le monde Gazebo déjà lancé, y pose le robot triangle, l'en retire à la fin.
set -e
if [ "${ROS_DOMAIN_ID:-}" != 43 ]; then
    echo "REFUS : ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-absent}, simulation = 43 seulement"
    exit 2
fi
source /opt/ros/jazzy/setup.bash
source /triangle_ws/install/setup.bash

retrait=""
for _ in $(seq 15); do
    retrait=$(gz service -l 2>/dev/null | grep -m1 -E '^/world/[^/]+/remove$' || true)
    [ -n "$retrait" ] && break
    sleep 1
done
if [ -z "$retrait" ]; then
    echo "REFUS : aucun monde Gazebo trouvé. Lancer d'abord la sim (machines/sim/README.md)."
    exit 1
fi

retirer() {
    gz service -s "$retrait" --reqtype gz.msgs.Entity --reptype gz.msgs.Boolean --timeout 3000 \
        --req 'name: "triangle", type: MODEL' >/dev/null 2>&1 || true
}

read -r x y lacet <<< "${TRIANGLE_POSE:-0 2 0}"
if [ -n "${TRIANGLE_PRES_DE:-}" ]; then
    # Deux lignes entre crochets : « [x y z] » puis « [roulis tangage lacet] ».
    pose=$(gz model -m "$TRIANGLE_PRES_DE" -p | grep -oE '\[[-0-9.e]+ [-0-9.e]+ [-0-9.e]+\]' | tr -d '[]' | head -2 | tr '\n' ' ')
    if [ "$(wc -w <<< "$pose")" != 6 ]; then
        echo "REFUS : pas de modèle « $TRIANGLE_PRES_DE » dans le monde"
        exit 1
    fi
    read -r x y lacet <<< "$(awk '{print $1 - 2*sin($6), $2 + 2*cos($6), $6}' <<< "$pose")"
fi
echo "robot triangle posé en x=$x y=$y lacet=$lacet"

retirer                                     # un reste d'un arrêt brutal : `create` refuserait le nom
ros2 launch triangle_sim triangle.launch.py "x:=$x" "y:=$y" "lacet:=$lacet" &
lancement=$!
trap 'kill -INT $lancement 2>/dev/null || true' TERM INT
wait $lancement || true
trap '' TERM INT
retirer                                     # AVANT d'attendre la fin : sans conduite, il garderait son élan
wait $lancement || true
