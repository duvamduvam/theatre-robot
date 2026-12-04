# Firmware du gant (L4d-1c c-4)

Raspberry Pi Pico (USB `239a:80f4`, UID `E462785763442E33`), CircuitPython 9.2.4. Spec :
[`docs/spec-L4-telecommande.md`](../../../docs/spec-L4-telecommande.md) §13.5, décisions 36 et 57.

| Fichier | Rôle |
|---|---|
| `code.py` | trame `G;seq;masque;crc8` à 20 Hz, sans condition : les **douze touches brutes** du clavier 3 × 4 (bit n = touche n), trois chiffres hexadécimaux, chacune à 1 si elle est tenue OU a été enfoncée depuis la trame précédente (décision 76 : une tape plus courte que 50 ms part quand même) ; n'émet que port ouvert par un lecteur ; un appui fait vibrer et flasher la LED de la carte 100 ms (demande du 04/12), sur place ; toute exception = silence pour de bon, vibreur coupé |
| `boot.py` | le même que celui des faders : un seul port série, de **données**, sans console ni REPL ; clavier, souris, MIDI coupés (T26) ; `CIRCUITPY` gardé |
| `poser.sh` | pose `boot.py`, `code.py`, `trames.py` (la copie unique du protocole, `packages/telecommande_core/telecommande_core/pilotes/trames.py`) et `ancien/vibrator.py` tel quel ; retire les modules de l'ancien firmware ; refuse un Pico dont l'UID n'est pas celui du gant |
| `ancien/` | l'ancien firmware (`<n>` par appui, répété toutes les 250 ms), copie ; seul son `vibrator.py` est encore posé |

Le gant ne sait pas ce que fait une touche : la table touche → action est `gant.touches` de
`machines/telecommande/telecommande.yaml` (`suivant`, `stop`, `stop_impro`, `c_est_moi`,
`regard_libre`), relevée par `calibrer.py gant`. Le pilote hôte (`pilotes/serie.py`, `Gant`) rend une
action par front montant, `stop` en tête ; une touche tenue au branchement n'envoie rien.

Clavier : lignes GP6 à GP9, colonnes GP10 à GP12, repris du **code** de l'ancien firmware
(`ancien/code.py:10-11`) ; le README de `ancien/` les dit à l'envers. Vibreur : GP14.

Ce qui se vérifie sans Pico : `test_firmware_gant.py` JOUE `code.py` sur l'hôte (modules CircuitPython
factices, horloge simulée) — 20 trames par seconde au repos, bit n pour la touche n, rien sans lecteur,
écriture sans attente, toute exception tait le gant et coupe le vibreur, aucune tape de 20, 40 ou 60 ms
perdue sur cent phases.

## Poser (David devant, jamais un agent seul)

1. Brancher le Pico sur le PC : le volume `CIRCUITPY` apparaît (sinon : tenir BOOT en le branchant,
   poser CircuitPython pour Raspberry Pi Pico, puis rebrancher).
2. `atelier/firmware/gant/poser.sh /run/media/$USER/CIRCUITPY` (sur le PC de l'atelier ; `/media/$USER/` ailleurs, `lsblk` le dit)
3. Débrancher, rebrancher (`boot.py` n'est lu qu'au démarrage) ; le remettre sur le Pi `c`.
4. Sur le Pi `c` : `udevadm info -q property -n /dev/didier-gant` — un seul `ttyACM` pour ce Pico
   (`ls /dev/serial/by-id/`), le lien vise le port de données.

## À constater en E4 (non vérifiable sans le Pico)

- la trame arrive à 20 Hz (`seq` qui avance de 1), masque `000` au repos ;
- chaque touche enfoncée allume son bit, et un seul ; le vibreur et la LED répondent à l'appui ; une tape sèche
  part au moins une fois (dix STOP en tapes sèches, comptés au PC) ;
- l'ouverture par le pilote (DTR levé) ne relance pas `code.py` et le pilote n'écrit rien.
