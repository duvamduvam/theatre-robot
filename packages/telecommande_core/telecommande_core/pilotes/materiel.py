"""Pilote `materiel` de la télécommande (geste G5) : L4a n'en a pas encore — l'écran du Pi
(framebuffer), le toucher (evdev), le gant et le manche (séries : faders en L4d-1, boîtier en L4d-2)
sont le lot L4d. Les quatre familles sont donc `absent` : le nœud reste vivant, la santé le dit
(diagnostics en ERROR), rien ne s'affiche et rien n'est lu — un manche qui ne rend rien est MUET,
l'armement est refusé. Les bibliothèques de L4d seront importées À L'APPEL, ici.
"""
from theatre_gabarit.pilotes import ABSENT

from telecommande_core.pilotes.base import Pilotes


class AbsentMateriel:
    """Une famille dont le matériel n'est pas branché : ne fait rien, rend rien."""

    def preparer(self, config):
        pass

    def afficher(self, vue):
        pass

    def lire(self):
        return []

    def injecter(self, a, b):
        """Un toucher ou une position d'essai n'a de sens qu'en sim : ignoré sur le matériel."""

    def figer(self, ms):
        """Figer l'écran est une épreuve de sim : ignoré sur le matériel."""

    def sante(self):
        return ABSENT


def fabrique(config):
    """`config` : ce que rend reglages.charger, lu par theatre_gabarit.noeud AVANT le pilote."""
    pilotes = Pilotes(AbsentMateriel(), AbsentMateriel(), AbsentMateriel(), AbsentMateriel())
    pilotes.preparer(config)
    return pilotes
