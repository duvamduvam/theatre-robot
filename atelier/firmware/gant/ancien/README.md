# Ancien firmware du gant (copie, ne plus flasher)

Relu le 01/12/2026 sur le Pico du gant, en lecture seule (spec L4 décision 36) : Raspberry Pi
Pico (USB `239a:80f4`, UID `E462785763442E33`), CircuitPython 9.2.4. C'est cette version, et non
`controller/circuit_py/` de l'ancienne télécommande (qui lit `adafruit_matrixkeypad` ; supprimée avec
elle en L4d-1c c-3), qui tourne
sur le gant : clavier matriciel 3 × 4 par `keypad` (lignes GP10-12, colonnes GP6-9), vibreur GP14,
une ligne `<touche>` par appui. Le `bno055.py` du Pico n'est pas recopié (jamais appelé).

Le Pico se présente aussi en clavier et souris USB (CircuitPython par défaut) : sur le Pi, la
console voit un « Raspberry Pi Pico Keyboard » (ticket T26).
