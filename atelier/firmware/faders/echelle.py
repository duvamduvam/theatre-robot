# echelle.py du boîtier à faders (L4d-1c c-2, relecture adverse) : la conversion ADC -> brut de la trame,
# PURE, sans aucun import, pour que les tests du dépôt la jouent sur l'hôte (code.py, lui, importe
# board et analogio, qui n'existent que sur le Pico). Posée à côté de code.py par poser.sh.
#
# CircuitPython : pas d'annotations, pas de f-strings, aucun import (même règle que trames.py).

MILIEU = 32768                 # milieu de l'échelle 0 … 65535 d'AnalogIn
AXE = 1000
ADC_MAX = 65535


def brut(valeur):
    """0 … 65535 -> -1000 … +999, signé autour du milieu de l'ADC (999 en butée haute : encode_frame
    borne de toute façon)."""
    return (valeur - MILIEU) * AXE // MILIEU


def faders(gauche, droite):
    """Les deux lectures d'ADC -> (gauche, droite) bruts de la trame. Le DROIT est inversé, comme
    l'ancien firmware (ancien/code.py:40, `65535 - right.value`) : monté tête-bêche, il donne une
    valeur haute là où le gauche donne une valeur haute. Un signe perdu ici fait reculer Didier
    quand on pousse (E2, consigne 8 : arrêt de l'essai)."""
    return brut(gauche), brut(ADC_MAX - droite)
