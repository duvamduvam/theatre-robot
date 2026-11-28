"""Pilote `sim` (geste G5) : état en mémoire, stdlib, horloge injectée. Domaine 43 seulement
(theatre_gabarit.pilotes.choisir refuse ailleurs). APPAREIL : l'état simulé de chaque famille."""
from theatre_gabarit.pilotes import OK

from appareil_gabarit_core.pilotes.base import Pilotes


class OrganeSim:
    def preparer(self, config):
        pass

    def sante(self):
        return OK


def fabrique(config):
    """`config` : ce que rend reglages.charger, lu par theatre_gabarit.noeud AVANT le pilote."""
    pilotes = Pilotes(OrganeSim())
    pilotes.preparer(config)
    return pilotes
