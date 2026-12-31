"""Les lubies du soir : inventées par l'IA à l'ouverture, rappelées de temps en temps à la bouche.

Aucune lubie n'est écrite ici ni dans les textes (décision du 08/12 : pas de liste d'avance). L'IA en invente
une dizaine, on en tire trois au hasard : sans tirage, elle propose les mêmes d'un soir à l'autre. Rappelée à
chaque réplique, une lubie est récitée (banc du 30/12) : elle ne revient qu'une fois sur RAPPEL_TOUS_LES.
"""
from __future__ import annotations

import json
import logging
import random
import re
from typing import Callable, Optional

from didier_vision.textes import texte

logger = logging.getLogger(__name__)

RAPPEL_TOUS_LES = 4         # répliques
RAPPELS_PAR_LUBIE = 4       # puis il passe à la suivante
GARDEES = 3
MAX_TOKENS = 2000


def lire(brut: str) -> list:
    """Les phrases du tableau JSON rendu par l'IA ; [] si illisible."""
    trouve = re.search(r"\[.*\]", brut or "", re.S)
    try:
        lues = json.loads(trouve.group(0)) if trouve else []
    except ValueError:
        lues = []
    return [x.strip() for x in lues if isinstance(x, str) and x.strip()]


class Lubies:
    def __init__(self, tirer: Callable[[list, int], list] = random.sample):
        self._tirer = tirer
        self._lubies: list = []
        self._repliques = 0

    def inventer(self, demander: Callable[[str], str], personnalite: str) -> None:
        """`demander(consigne)` -> réponse de l'IA. En panne : pas de lubie, le jeu continue."""
        self._lubies, self._repliques = [], 0
        try:
            lues = lire(demander(texte("lubies", "inventer").format(personnalite=personnalite)))
        except Exception as exc:  # noqa: BLE001 - une lubie ne vaut pas un Didier muet
            logger.warning("Lubies : l'IA n'a pas répondu (%s)", type(exc).__name__)
            return
        self._lubies = self._tirer(lues, min(GARDEES, len(lues)))
        logger.info("lubies du soir : %s", self._lubies or "(aucune)")

    def rappel(self) -> Optional[str]:
        """À appeler une fois par réplique : le rappel de la lubie du moment, le plus souvent None."""
        lubies = self._lubies
        if not lubies:
            return None
        self._repliques += 1
        rang, reste = divmod(self._repliques + 2, RAPPEL_TOUS_LES)     # la première dès la 2e réplique
        if reste:
            return None
        return texte("lubies", "rappel") + " " + lubies[(rang - 1) // RAPPELS_PAR_LUBIE % len(lubies)]
