"""Les deux familles de matériel de la sono (geste G5, spec L3 décision 15) : ce que la logique
appelle, rien de plus. Santé = ok / absent / erreur (theatre_contrats.appareils.SANTES).

Un appareil du gabarit n'a qu'UN pilote (`NoeudAppareil.pilote`) : pour la sono, c'est le
composite `Pilotes` (un pilote par famille), préparé par le nœud une fois les réglages et le
manifeste lus (la fabrique du gabarit ne prend pas d'argument).
"""
from typing import Protocol


class PiloteAudio(Protocol):
    def preparer(self, reglages: dict, manifeste: dict) -> None: ...
    def disponible(self, chemin: str) -> bool: ...   # le fichier est-il là (sim : toujours)
    def jouer(self, chemin: str) -> None: ...        # chemin relatif du manifeste
    def arreter(self) -> None: ...
    def en_cours(self) -> bool: ...
    def sante(self) -> str: ...


class PiloteRelais(Protocol):
    def preparer(self, reglages: dict, manifeste: dict) -> None: ...
    def ecrire(self, canal: int, actif: bool) -> None: ...   # actif LOGIQUE (polarité : pilote)
    def sante(self) -> str: ...


class Pilotes:
    """Le pilote de la sono vu du gabarit : `audio` + `relais`."""

    def __init__(self, audio: PiloteAudio, relais: PiloteRelais) -> None:
        self.audio = audio
        self.relais = relais

    def preparer(self, reglages: dict, manifeste: dict) -> None:
        self.audio.preparer(reglages, manifeste)
        self.relais.preparer(reglages, manifeste)
