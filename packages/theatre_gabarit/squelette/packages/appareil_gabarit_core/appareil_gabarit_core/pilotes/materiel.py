"""Pilote `materiel` (geste G5) : importe ses bibliothèques À L'APPEL (le module s'importe sur le
PC). Matériel absent : santé `absent`, jamais d'exception (le nœud reste vivant).
APPAREIL : le matériel et son câblage (README § Pilotes)."""
from theatre_gabarit.pilotes import ABSENT

from appareil_gabarit_core.pilotes.base import Pilotes


class OrganeMateriel:
    def preparer(self, config):
        pass

    def sante(self):
        return ABSENT


def fabrique(config):
    """`config` : ce que rend reglages.charger, lu par theatre_gabarit.noeud AVANT le pilote."""
    pilotes = Pilotes(OrganeMateriel())
    pilotes.preparer(config)
    return pilotes
