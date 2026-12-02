# code.py du boîtier à faders (L4d-1c c-2, spec L4 décisions 35 et 54). Copie sur le Pico avec boot.py
# et trames.py par poser.sh ; jamais importé sur l'hôte (board, analogio n'y existent pas).
#
# Émet `R;seq;gauche;droite;00;crc8` à 50 Hz, SANS CONDITION (l'inverseur n'est plus lu : armer se fait
# à l'écran), chaque fader en BRUT : -1000 … +1000 autour du milieu de l'ADC, le droit inversé comme
# l'ancien firmware (ancien/code.py:40). Ni centre ni zone morte ici : le pilote hôte les applique
# depuis telecommande.yaml (décision 54, T4), réglables sans reposer le firmware.
#
# N'émet que si un lecteur tient le port ouvert (DTR levé : pyserial le lève à l'ouverture) : sans
# lecteur, rien ne s'entasse dans le tampon USB, aucune vieille position n'attend le prochain lecteur.
# Écriture sans attente (write_timeout 0) : une trame qui ne passe pas est perdue, la suivante suit.
# Toute exception arrête l'émission pour de bon : un firmware arrêté se TAIT, et le silence est le cas
# sûr (« manche muet » côté hôte, deadman du robot en aval).
import time

import board
import supervisor
import usb_cdc
from analogio import AnalogIn

from trames import encode_frame

PERIODE_NS = 20000000          # 50 Hz
MILIEU = 32768                 # milieu de l'échelle 0 … 65535 d'AnalogIn
AXE = 1000


def brut(valeur):
    """0 … 65535 -> -1000 … +1000 (999 en butée haute : encode_frame borne de toute façon)."""
    return (valeur - MILIEU) * AXE // MILIEU


def emettre():
    supervisor.runtime.autoreload = False      # une écriture sur CIRCUITPY ne relance pas l'émission
    gauche, droite = AnalogIn(board.A0), AnalogIn(board.A1)
    port = usb_cdc.data
    port.write_timeout = 0
    seq = 0
    prochain = time.monotonic_ns()
    while True:
        if port.connected:
            port.write(encode_frame(seq, brut(gauche.value), brut(65535 - droite.value), 0).encode())
            seq = (seq + 1) % 256
        prochain += PERIODE_NS
        attente = prochain - time.monotonic_ns()
        if attente > 0:
            time.sleep(attente / 1e9)
        else:
            prochain = time.monotonic_ns()     # en retard : on repart de maintenant, sans rafale


try:
    emettre()
except Exception:                              # noqa : tout, et pour de bon
    while True:
        time.sleep(1)
