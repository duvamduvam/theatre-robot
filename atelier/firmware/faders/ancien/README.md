# Ancien firmware du boîtier à faders (copie, ne plus flasher)

Relu le 01/12/2026 sur le Pico du boîtier, en lecture seule, avant le flash de L4d-1b (spec L4
décision 35) : Waveshare RP2040-Zero (USB `2e8a:101f`, UID `E66138935F269628`), CircuitPython
8.2.6. La bibliothèque `lib/neopixel.mpy` (Adafruit) n'est pas recopiée.

Ce qu'il fait : deux faders sur A0/A1 ramenés à 10-99, un inverseur sur GP3 (deux faders) et GP5
(un seul). Il n'émet que si l'inverseur est fermé, à 5 Hz, `<GGDD>` ou `<GG>` : ni émission au
repos, ni numéro de séquence, ni CRC (fait 8 de la spec). Relevé ce soir : `<4366>` en continu.
