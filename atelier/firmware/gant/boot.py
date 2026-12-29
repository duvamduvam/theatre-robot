# boot.py du gant (L4d-1c c-4, spec L4 décision 57, T26) : le même que celui des faders
# (atelier/firmware/faders/boot.py, test_firmware_gant.py compare leurs appels). Lu au DÉMARRAGE du Pico
# seulement : après une pose, débrancher et rebrancher.
#
# Un seul port série, de DONNÉES, sans console : le lien udev /dev/didier-gant (numéro de série du Pico)
# ne peut viser qu'un port, et aucun octet reçu ne peut arrêter code.py (pas de REPL : un 0x03 sur la
# console l'arrêterait). Clavier, souris et MIDI coupés (le Pi voyait un « Pico Keyboard »). CIRCUITPY
# reste monté : c'est par lui qu'on repose le firmware. Pour retrouver la console (dépannage), démarrer
# en mode sans échec (appui sur RESET pendant le clignotement jaune du démarrage) : boot.py n'est alors
# pas lu.
import usb_cdc
import usb_hid
import usb_midi

usb_hid.disable()
usb_midi.disable()
usb_cdc.enable(console=False, data=True)
