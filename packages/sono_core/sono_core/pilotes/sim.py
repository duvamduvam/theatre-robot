"""Pilote `sim` de la sono (geste G5, spec L3 décision 15) : muet, état en mémoire, stdlib,
horloge injectée. Domaine 43 seulement (theatre_gabarit.pilotes.choisir refuse ailleurs).

- audio : « joue » pendant la durée du manifeste (aucun fichier lu, aucun son sur le PC : en sim
  on VOIT la sono, on ne l'entend pas). Durée inconnue au manifeste (236 mp3 le 28/11) : la
  lecture dure jusqu'à "stop" ou un autre ordre — la sim ne sait pas quand elle finirait.
- relais : un dictionnaire canal -> actif ; adresse et polarité ignorées.
"""
import time

from theatre_gabarit.pilotes import OK

from sono_core.pilotes.base import Pilotes


def horloge_ms():
    return int(time.monotonic() * 1000)


class AudioSim:
    def __init__(self, horloge=horloge_ms):
        self.horloge = horloge
        self.durees = {}
        self.piste = None
        self.debut_ms = None

    def preparer(self, reglages, manifeste):
        self.durees = dict(manifeste)

    def disponible(self, chemin):
        return True

    def jouer(self, chemin):
        self.piste, self.debut_ms = chemin, self.horloge()

    def arreter(self):
        self.piste = None

    def en_cours(self):
        if self.piste is None:
            return False
        duree = self.durees.get(self.piste)
        return duree is None or self.horloge() - self.debut_ms < duree

    def sante(self):
        return OK


class RelaisSim:
    def __init__(self):
        self.canaux = {}

    def preparer(self, reglages, manifeste):
        pass

    def ecrire(self, canal, actif):
        self.canaux[canal] = actif

    def sante(self):
        return OK


def fabrique(config, horloge=horloge_ms):
    """`config` = (réglages, manifeste), lue par theatre_gabarit.noeud avant le pilote."""
    pilotes = Pilotes(AudioSim(horloge), RelaisSim())
    pilotes.preparer(*config)
    return pilotes
