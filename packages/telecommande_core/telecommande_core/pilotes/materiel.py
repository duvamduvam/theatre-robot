"""Pilote `materiel` de la télécommande (geste G5) : n'ASSEMBLE que les pilotes de chaque famille
(spec L4 décision 44), un module par famille dans pilotes/. Depuis L4d-1c c-1 : l'écran
(`ecran_fb`, framebuffer) et le toucher (`toucher_evdev`) ; c-2 : le manche à faders (`serie`, port
série) ; c-3 : l'hôte (`hote_fichier`, la demande d'extinction) ; c-4 : le gant (`serie`, port série).
Une famille sans chemin dans les réglages est `absent` : le nœud reste vivant, la santé le dit
(diagnostics en ERROR), rien n'est lu. Un manche sans port (`manche.port` vide) ne rend rien, il est
MUET, l'armement est refusé ; un gant sans port ne rend rien non plus, et ne bloque rien (décision 57).
Les bibliothèques matérielles sont importées À L'APPEL, dans chaque pilote (le paquet s'importe sur le
PC et en CI sans elles).
"""
from telecommande_core.pilotes.base import Pilotes
from telecommande_core.pilotes.ecran_fb import EcranFb
from telecommande_core.pilotes.hote_fichier import HoteFichier
from telecommande_core.pilotes.serie import Gant, MancheFaders
from telecommande_core.pilotes.toucher_evdev import ToucherEvdev


def fabrique(config):
    """`config` : ce que rend reglages.charger, lu par theatre_gabarit.noeud AVANT le pilote."""
    pilotes = Pilotes(EcranFb(), ToucherEvdev(), Gant(), MancheFaders(), HoteFichier())
    pilotes.preparer(config)
    return pilotes
