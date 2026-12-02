#!/bin/bash
# poser.sh — pose le firmware des faders sur le Pico (L4d-1c c-2, spec L4 décision 54).
#
#   ./poser.sh <point de montage de CIRCUITPY>      ex. ./poser.sh /media/$USER/CIRCUITPY
#
# Copie boot.py, code.py, echelle.py et trames.py (LA copie du protocole : packages/telecommande_core/
# telecommande_core/pilotes/trames.py, jamais recopiée à la main). Refuse un Pico qui n'est pas celui
# des faders (UID lu dans boot_out.txt, le même que la règle udev) : le gant est un autre Pico.
# Retire buildinLed.py, que l'ancien firmware importait. Puis : débrancher, rebrancher (boot.py n'est
# lu qu'au démarrage). Aucun Pico flashé sans David devant (spec L4 §13.8).
set -eu
ICI=$(dirname "$(readlink -f "$0")")
DEPOT=$(readlink -f "$ICI/../../..")
UID_FADERS=E66138935F269628                  # machines/telecommande/udev/99-didier-telecommande.rules
CIBLE=${1:?usage : $0 <point de montage de CIRCUITPY>}
[ -f "$CIBLE/boot_out.txt" ] || { echo "ARRÊT : $CIBLE/boot_out.txt absent, ce n'est pas un CIRCUITPY" >&2; exit 1; }
grep -q "UID:$UID_FADERS" "$CIBLE/boot_out.txt" || {
    echo "ARRÊT : ce Pico n'est pas celui des faders (UID $UID_FADERS attendu) :" >&2
    cat "$CIBLE/boot_out.txt" >&2
    exit 1
}
cp "$DEPOT/packages/telecommande_core/telecommande_core/pilotes/trames.py" "$CIBLE/trames.py"
cp "$ICI/echelle.py" "$CIBLE/echelle.py"
cp "$ICI/code.py" "$CIBLE/code.py"
cp "$ICI/boot.py" "$CIBLE/boot.py"
rm -f "$CIBLE/buildinLed.py"
sync
echo "posé sur $CIBLE : boot.py, code.py, echelle.py, trames.py — débrancher puis rebrancher le Pico."
