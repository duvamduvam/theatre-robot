#!/bin/bash
# poser.sh — pose le firmware du gant sur le Pico (L4d-1c c-4, spec L4 décision 57).
#
#   ./poser.sh <point de montage de CIRCUITPY>      ex. ./poser.sh /run/media/$USER/CIRCUITPY
#
# Copie boot.py, code.py, trames.py (LA copie du protocole : packages/telecommande_core/
# telecommande_core/pilotes/trames.py, jamais recopiée à la main) et vibrator.py (celui de l'ancien
# firmware, ancien/vibrator.py, tel quel : le vibreur reste local). Refuse un Pico qui n'est pas celui du
# gant (UID lu dans boot_out.txt, le même que la règle udev) : les faders sont un autre Pico. Retire les
# modules de l'ancien firmware. Puis : débrancher, rebrancher (boot.py n'est lu qu'au démarrage). Aucun
# Pico flashé sans David devant (spec L4 §13.8).
set -eu
ICI=$(dirname "$(readlink -f "$0")")
DEPOT=$(readlink -f "$ICI/../../..")
UID_GANT=E462785763442E33                    # machines/telecommande/udev/99-didier-telecommande.rules
CIBLE=${1:?usage : $0 <point de montage de CIRCUITPY>}
[ -f "$CIBLE/boot_out.txt" ] || { echo "ARRÊT : $CIBLE/boot_out.txt absent, ce n'est pas un CIRCUITPY" >&2; exit 1; }
grep -q "UID:$UID_GANT" "$CIBLE/boot_out.txt" || {
    echo "ARRÊT : ce Pico n'est pas celui du gant (UID $UID_GANT attendu) :" >&2
    cat "$CIBLE/boot_out.txt" >&2
    exit 1
}
cp "$DEPOT/packages/telecommande_core/telecommande_core/pilotes/trames.py" "$CIBLE/trames.py"
cp "$ICI/ancien/vibrator.py" "$CIBLE/vibrator.py"
cp "$ICI/code.py" "$CIBLE/code.py"
cp "$ICI/boot.py" "$CIBLE/boot.py"
rm -f "$CIBLE/buildinLed.py" "$CIBLE/glove_keys.py" "$CIBLE/bno055.py"
sync
echo "posé sur $CIBLE : boot.py, code.py, trames.py, vibrator.py — débrancher puis rebrancher le Pico."
