"""Contrat de `follow_state` (person_follower, sim) : son état réel, latché et republié chaque seconde.

Muet depuis PEREMPTION_S, le suiveur est mort ou figé : ses roues s'arrêtent par le deadman, et plus
personne ne doit lire « il te suit » dans son dernier message (T236).
"""
ON, OFF, ATTENTE = "on", "off", "attente"
PEREMPTION_S = 3.0


class Lecture:
    """Le dernier `follow_state` reçu, horloge du lecteur (s)."""

    def __init__(self):
        self._etat, self._t = None, None

    def recevoir(self, etat: str, now: float) -> None:
        self._etat, self._t = etat, now

    def suit(self, now: float) -> bool:
        return self._etat == ON and now - self._t <= PEREMPTION_S
