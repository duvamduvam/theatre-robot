"""Les cinq familles de matériel de la télécommande (geste G5) : ce que la logique appelle, rien de
plus. Santé = ok / absent / erreur (theatre_contrats.appareils.SANTES).

Un appareil du gabarit n'a qu'UN pilote (`NoeudAppareil.pilote`) : ici le composite `Pilotes`
(theatre_gabarit.pilotes.Familles), que la fabrique prépare avec la configuration reçue.
- `ecran` : dessine la vue (sim : écrit le PNG courant ; réel, L4d : le framebuffer) ; `figer` = le
  prochain rendu bloque (sim seulement : l'épreuve « rendu bloqué » ; le pilote réel l'ignore) ;
- `toucher` : les touchers depuis le dernier appel (réel, L4d : evdev) ; `injecter` = un toucher d'essai
  (sim seulement : le pilote réel l'ignore) ;
- `gant` : les touches du gant depuis le dernier appel, par leur nom d'action (réel, L4d : série) ;
  `touches`, `affecter`, `origine` : la table action -> touche (table_gant.py), que l'écran réassigne en
  écoutant les touches BRUTES (`lire_fronts`, à la place de `lire`) — spec L4 décision 79 ;
  `tenues` : les touches encore enfoncées, pour dater leur relâchement et voir une touche collée (filtre_gant.py) ;
- `manche` : les positions lues depuis le dernier appel, [(a, b)] en [-1, 1] — (x, y) du boîtier ou
  (gauche, droite) des faders, selon `manche.modele` des réglages (spec L4 décision 22 bis : deux
  pilotes de la même famille, même interface) ; la logique en fait le Twist. Aucune position depuis
  200 ms = manche muet. `injecter` = une position d'essai (sim seulement : le pilote réel l'ignore) ;
- `hote` (L4d-1c c-3, spec L4 décisions 40 et 58) : `eteindre` demande l'extinction de l'hôte et rend
  vrai si la demande est posée (sim : notée en mémoire ; réel : un fichier dans un dossier monté).
"""
from typing import Protocol

from theatre_gabarit.pilotes import Familles


class PiloteEcran(Protocol):
    def preparer(self, config: dict) -> None: ...
    def afficher(self, vue: dict) -> None: ...
    def figer(self, ms: int) -> None: ...
    def sante(self) -> str: ...


class PiloteToucher(Protocol):
    def preparer(self, config: dict) -> None: ...
    def lire(self) -> list: ...                     # [(x, y)] en pixels de l'écran 480 x 320
    def injecter(self, x: int, y: int) -> None: ...
    def sante(self) -> str: ...


class PiloteGant(Protocol):
    def preparer(self, config: dict) -> None: ...
    def lire(self) -> list: ...                     # ["suivant", "stop", …]
    def lire_fronts(self) -> list: ...              # [4, 1, …], les numéros des touches enfoncées
    def tenues(self) -> list: ...                   # [4], les numéros enfoncés à la dernière trame
    touches: dict                                   # {"stop": 1, …}
    origine: str                                    # d'où vient la table, dit au journal du nœud
    refusee: bool                                   # le fichier de la table changée est refusé
    def affecter(self, touches: dict) -> bool: ...  # vrai si gardée au redémarrage
    def sante(self) -> str: ...


class PiloteManche(Protocol):
    def preparer(self, config: dict) -> None: ...
    def lire(self) -> list: ...                     # [(a, b)] en [-1, 1], la plus récente en dernier
    def injecter(self, a: float, b: float) -> None: ...
    def sante(self) -> str: ...


class PiloteHote(Protocol):
    def preparer(self, config: dict) -> None: ...
    def eteindre(self) -> bool: ...
    def sante(self) -> str: ...


class Pilotes(Familles):
    """Le pilote de la télécommande vu du gabarit : `ecran`, `toucher`, `gant`, `manche`, `hote`."""

    def __init__(self, ecran: PiloteEcran, toucher: PiloteToucher, gant: PiloteGant,
                 manche: PiloteManche, hote: PiloteHote) -> None:
        super().__init__(ecran=ecran, toucher=toucher, gant=gant, manche=manche, hote=hote)
