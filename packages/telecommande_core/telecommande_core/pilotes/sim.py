"""Pilote `sim` de la télécommande (geste G5, spec L4 décision 23) : en mémoire, stdlib (+ Pillow,
par ecran.rendre). Domaine 43 seulement (theatre_gabarit.pilotes.choisir refuse ailleurs).

- ecran : dessine la vue et écrit le PNG COURANT (atomique : écrit à côté puis renomme — un
  navigateur ou la page scène ne lit jamais un fichier à moitié écrit) ; sans chemin, ne garde que la
  dernière image en mémoire ;
- toucher : une file de touchers d'essai, alimentée par le topic de sim (`injecter`) ;
- gant : MUET (aucune touche ne vient jamais) ; manche : santé ok, rien à lire en L4a.
"""
import os

from theatre_gabarit.pilotes import OK

from telecommande_core import ecran
from telecommande_core.pilotes.base import Pilotes


class EcranSim:
    def __init__(self):
        self.png = ""
        self.derniere = None

    def preparer(self, config):
        self.png = config["ecran"]["png"]

    def afficher(self, vue):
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


class GantSim:
    def preparer(self, config):
        pass

    def lire(self):
        return []

    def sante(self):
        return OK


class MancheSim:
    def preparer(self, config):
        pass

    def sante(self):
        return OK


def fabrique(config):
    """`config` : ce que rend reglages.charger, lu par theatre_gabarit.noeud AVANT le pilote."""
    pilotes = Pilotes(EcranSim(), ToucherSim(), GantSim(), MancheSim())
    pilotes.preparer(config)
    return pilotes
