"""Règles PURES de l'appareil (geste G4) : stdlib, horloge passée en argument, pilotes injectés.

Le nœud (noeud.py) appelle `etat(t_ms)`, `repos()`, `tic(t_ms)` et une méthode par topic
d'ordre ; il ne décide rien. `pilotes` : une famille par attribut (pilotes/base.py, ex.
`pilotes.organe`) ; `config` : ce que rend `reglages.charger` (la sono y joint son manifeste :
`(réglages, manifeste)`). APPAREIL : écrire les règles du README (§ Comportement).
"""


class Logique:
    def __init__(self, pilotes, config):
        self.pilotes = pilotes
        self.config = config

    def etat(self, t_ms):
        """(organes, refus) de l'enveloppe d'état (theatre_contrats.appareils)."""
        return [], None

    def repos(self):
        """Tous les pilotes au repos (démarrage, arrêt, exception)."""

    def tic(self, t_ms):
        """Appelé à 20 Hz : fins de lecture, fins d'impulsion…"""
