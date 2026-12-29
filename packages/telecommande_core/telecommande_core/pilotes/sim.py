"""Pilote `sim` de la télécommande (geste G5, spec L4 décision 23) : en mémoire, stdlib (+ Pillow,
par ecran.rendre). Domaine 43 seulement (theatre_gabarit.pilotes.choisir refuse ailleurs).

- ecran : dessine la vue et écrit le PNG COURANT (atomique : écrit à côté puis renomme — un
  navigateur ou la page scène ne lit jamais un fichier à moitié écrit) ; sans chemin, ne garde que la
  dernière image en mémoire ;
- toucher : une file de touchers d'essai, alimentée par le topic de sim (`injecter`) ;
- gant : MUET (aucune touche ne vient jamais) ; sa table se lit et se change comme la vraie (décision 79) ;
- manche : une file de positions d'essai, alimentée par le topic de sim (`injecter`) ; l'épreuve qui
  se tait rend le manche muet ;
- hote : NOTE la demande d'extinction (`demandes`, leur nombre), n'éteint rien (spec L4 décision 40) ;
- figer : le prochain rendu dort `ms` millisecondes, DANS le fil du tic, comme un framebuffer bloqué.
"""
import os
import time

from theatre_gabarit.pilotes import OK

from telecommande_core import ecran
from telecommande_core.pilotes.base import Pilotes
from telecommande_core.pilotes.table_gant import TableGant


class EcranSim:
    def __init__(self):
        self.png = ""
        self.derniere = None
        self._fige_ms = 0

    def preparer(self, config):
        self.png = config["ecran"]["png"]

    def figer(self, ms):
        self._fige_ms = ms

    def afficher(self, vue):
        fige, self._fige_ms = self._fige_ms, 0
        time.sleep(fige / 1000)
        self.derniere = ecran.rendre(vue)
        if self.png:
            os.makedirs(os.path.dirname(self.png) or ".", exist_ok=True)
            provisoire = self.png + ".tmp"
            self.derniere.save(provisoire, format="PNG")
            os.replace(provisoire, self.png)

    def sante(self):
        return OK


class ToucherSim:
    def __init__(self):
        self._file = []

    def preparer(self, config):
        pass

    def lire(self):
        touchers, self._file = self._file, []
        return touchers

    def injecter(self, x, y):
        self._file.append((x, y))

    def sante(self):
        return OK


class GantSim(TableGant):
    def preparer(self, config):
        self.charger(config.get("gant", {}))

    def lire(self):
        return []

    lire_fronts = tenues = lire

    def sante(self):
        return OK


class MancheSim(ToucherSim):
    """Même file que le toucher : des paires, (x, y) ou (gauche, droite) selon le modèle."""


class HoteSim:
    def __init__(self):
        self.demandes = 0

    def preparer(self, config):
        pass

    def eteindre(self):
        self.demandes += 1
        return True

    def sante(self):
        return OK


def fabrique(config):
    """`config` : ce que rend reglages.charger, lu par theatre_gabarit.noeud AVANT le pilote."""
    pilotes = Pilotes(EcranSim(), ToucherSim(), GantSim(), MancheSim(), HoteSim())
    pilotes.preparer(config)
    return pilotes
