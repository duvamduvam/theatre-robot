"""Pilote `materiel` de la télécommande (geste G5) : n'ASSEMBLE que les pilotes de chaque famille
(spec L4 décision 44), un module par famille dans pilotes/. Depuis L4d-1c c-1 : l'écran
(`ecran_fb`, framebuffer) et le toucher (`toucher_evdev`) ; c-2 : le manche à faders (`serie`, port
série) ; c-3 : l'hôte (`hote_fichier`, la demande d'extinction). Le gant (série, c-4) est encore `absent` : le nœud reste vivant, la santé le dit (diagnostics
en ERROR), rien n'est lu. Un manche sans port (`manche.port` vide) est `absent` lui aussi : il ne rend
rien, il est MUET, l'armement est refusé. Les bibliothèques matérielles
sont importées À L'APPEL, dans chaque pilote (le paquet s'importe sur le PC et en CI sans elles).
"""
from theatre_gabarit.pilotes import ABSENT

from telecommande_core.pilotes.base import Pilotes
from telecommande_core.pilotes.ecran_fb import EcranFb
from telecommande_core.pilotes.hote_fichier import HoteFichier
from telecommande_core.pilotes.serie import MancheFaders
from telecommande_core.pilotes.toucher_evdev import ToucherEvdev


class AbsentMateriel:
    """Une famille dont le pilote n'est pas encore écrit : ne fait rien, rend rien."""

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
    pilotes = Pilotes(EcranFb(), ToucherEvdev(), AbsentMateriel(), MancheFaders(), HoteFichier())
    pilotes.preparer(config)
    return pilotes
