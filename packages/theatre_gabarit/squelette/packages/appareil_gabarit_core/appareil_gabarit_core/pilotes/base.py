"""Un Protocol par FAMILLE de matériel (geste G5) : ce que la logique appelle, rien de plus.

`Pilotes` (theatre_gabarit.pilotes.Familles) est LE pilote vu du gabarit : un attribut par
famille (la sono : `audio` + `relais`), que la fabrique prépare avec la configuration qu'elle
reçoit (`preparer(config)`, avant le premier repos). Modèle : packages/sono_core/sono_core/pilotes/.
APPAREIL : les familles (renommer `organe`) et leurs méthodes (ex. jouer, arreter, en_cours) ;
santé = ok / absent / erreur.
"""
from typing import Protocol

from theatre_gabarit.pilotes import Familles


class PiloteOrgane(Protocol):
    def preparer(self, config) -> None: ...
    def sante(self) -> str: ...


class Pilotes(Familles):
    def __init__(self, organe: PiloteOrgane) -> None:
        super().__init__(organe=organe)
