# code.py du gant (L4d-1c c-4, spec L4 décisions 36 et 57). Copié sur le Pico avec boot.py, trames.py et
# vibrator.py par poser.sh ; jamais importé sur l'hôte (board, keypad n'y existent pas).
#
# Émet `G;seq;masque;crc8` à 20 Hz, SANS CONDITION : l'ÉTAT des douze touches BRUTES (bit n = touche n,
# numéro de keypad), pas une ligne par appui. Le gant ne sait pas ce que fait une touche : la table
# touche -> action est dans gant.touches de telecommande.yaml (calibrer.py gant), le pilote hôte en tire
# une action par front montant.
#
# Décision 76 (relecture adverse de c-4) : le masque émis est « touches tenues OU enfoncées depuis la
# dernière trame ». Une tape plus courte que la période (50 ms) part donc au moins une fois : sans cela,
# rejouée sur l'hôte, 63 tapes de STOP sur 100 à 20 ms vibraient sans jamais partir. Les « enfoncées »
# sont remises à zéro à chaque échéance de trame, émise ou non : rien ne s'entasse sans lecteur.
#
# Le clavier est celui de l'ancien firmware (ancien/code.py:10-11 : lignes GP6 à GP9, colonnes GP10 à
# GP12 ; son README les dit à l'envers, le code est ce qui tournait). Le vibreur reste LOCAL (décision 57) :
# un appui fait vibrer, comme avant (ancien/vibrator.py, posé tel quel), sans rien demander à l'hôte.
# Demandé par David le 04/12 (E4) : un appui fait aussi FLASHER la LED de la carte (board.LED) 100 ms,
# local lui aussi.
#
# N'émet que si un lecteur tient le port ouvert (DTR levé : pyserial le lève à l'ouverture) ; écriture sans
# attente (write_timeout 0). Toute exception arrête l'émission pour de bon, vibreur coupé : un firmware
# arrêté se TAIT (santé `erreur` puis `absent` côté hôte, la coche « gant » tombe).
import time

import board
import digitalio
import keypad
import supervisor
import usb_cdc

from trames import encode_gant
from vibrator import Vibrator

PERIODE_NS = 50000000          # 20 Hz
FLASH_NS = 100000000           # flash de la LED de la carte à chaque appui
BOUCLE_S = 0.01                # le clavier et le vibreur sont servis toutes les 10 ms, comme l'ancien


def emettre(vibreur, led):
    supervisor.runtime.autoreload = False      # une écriture sur CIRCUITPY ne relance pas l'émission
    clavier = keypad.KeyMatrix(row_pins=(board.GP6, board.GP7, board.GP8, board.GP9),
                               column_pins=(board.GP10, board.GP11, board.GP12))
    port = usb_cdc.data
    port.write_timeout = 0
    tenues, enfoncees, seq, fin_flash = 0, 0, 0, 0
    prochain = time.monotonic_ns()
    while True:
        evenement = clavier.events.get()
        while evenement is not None:
            bit = 1 << evenement.key_number
            if evenement.pressed:
                tenues |= bit
                enfoncees |= bit
                vibreur.click()
                led.value = True
                fin_flash = time.monotonic_ns() + FLASH_NS
            else:
                tenues &= ~bit
            evenement = clavier.events.get()
        vibreur.process()
        if led.value and time.monotonic_ns() >= fin_flash:
            led.value = False
        if time.monotonic_ns() >= prochain:
            if port.connected:
                port.write(encode_gant(seq, tenues | enfoncees).encode())
                seq = (seq + 1) % 256
            enfoncees = 0
            prochain += PERIODE_NS
            if prochain < time.monotonic_ns():
                prochain = time.monotonic_ns() + PERIODE_NS     # en retard : on repart, sans rafale
        time.sleep(BOUCLE_S)


vibreur = led = None
try:
    vibreur = Vibrator(board.GP14)
    led = digitalio.DigitalInOut(board.LED)
    led.direction = digitalio.Direction.OUTPUT
    emettre(vibreur, led)
except Exception:                              # noqa : tout, et pour de bon
    try:
        vibreur.vibrator.duty_cycle = 0
    except Exception:                          # noqa : pas de vibreur, rien à couper
        pass
    try:
        led.value = False
    except Exception:                          # noqa : pas de LED, rien à éteindre
        pass
    while True:
        time.sleep(1)
