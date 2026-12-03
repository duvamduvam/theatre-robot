# Firmware du boîtier à faders (L4d-1c c-2)

Waveshare RP2040-Zero (USB `2e8a:101f`, UID `E66138935F269628`), CircuitPython 8.2.6. Spec :
[`docs/spec-L4-telecommande.md`](../../../docs/spec-L4-telecommande.md) §13.4, décisions 54 à 56.

| Fichier | Rôle |
|---|---|
| `code.py` | trame `R;seq;gauche;droite;00;crc8` à 50 Hz, sans condition, faders en **brut** (-1000 … +1000 autour du milieu de l'ADC, le droit inversé) ; n'émet que port ouvert par un lecteur ; toute exception = silence pour de bon |
| `echelle.py` | la conversion ADC → brut (et l'inversion du fader droit), PURE, jouée par les tests du dépôt (`test_firmware_faders.py`) |
| `boot.py` | un seul port série, de **données**, sans console ni REPL ; clavier, souris, MIDI coupés (T26) ; `CIRCUITPY` gardé |
| `poser.sh` | pose `boot.py`, `code.py`, `echelle.py` et `trames.py` (la copie unique du protocole, `packages/telecommande_core/telecommande_core/pilotes/trames.py`) ; refuse un Pico dont l'UID n'est pas celui des faders |
| `ancien/` | l'ancien firmware (`<GGDD>` à 5 Hz, inverseur), copie, ne plus poser |

Le centre et la zone morte ne vivent PAS ici : `manche.centre` et `manche.zone_morte` de
`machines/telecommande/telecommande.yaml`, mesurés par `calibrer.py faders` (T4), appliqués par le
pilote hôte (`pilotes/serie.py`).

## Poser (David devant, jamais un agent seul)

1. Brancher le Pico sur le PC : le volume `CIRCUITPY` apparaît (sinon : tenir BOOT en le branchant,
   poser CircuitPython 8.2.6 pour RP2040-Zero, puis rebrancher).
2. `atelier/firmware/faders/poser.sh /media/$USER/CIRCUITPY`
3. Débrancher, rebrancher (`boot.py` n'est lu qu'au démarrage) ; le remettre sur le Pi `c`.
4. Sur le Pi `c` : `udevadm info -q property -n /dev/didier-manche` — un seul `ttyACM` pour ce Pico
   (`ls /dev/serial/by-id/`), le lien vise le port de données (revue 5 §5 point 6).

## À constater en E2 (non vérifiable sans le Pico)

- l'ouverture par le pilote (DTR levé) ne relance pas `code.py` et le pilote n'écrit rien ;
- la trame arrive à 50 Hz (`seq` qui avance de 1) ;
- Pico débranché puis à moitié enfiché : le tic de la télécommande ne gèle pas (l'ouverture est dans
  un fil à part) ; noter la durée de l'ouverture si elle dépasse la seconde.
