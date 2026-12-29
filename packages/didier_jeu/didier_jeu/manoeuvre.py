"""Pilote de route mort en pleine manœuvre (T160, séance du 25/12) — règle PURE.

Un route_driver tué pendant un geste ne publie jamais son issue (route_goto_result) : le corps
restait « en plein geste » jusqu'au plafond, immobile, et la bouche le répétait. La mort se
reconnaît à trois faits, reçus dans n'importe quel ordre (deux topics, deux nœuds) :
  - une manœuvre a été vue rouler (« goto ») et son issue manque ;
  - la cause « boot » est arrivée (route_driver renaît) ;
  - la route est SORTIE de « goto » : un « goto » après la renaissance est un geste neuf, vivant.
« arrived » n'est jamais l'état d'un pilote qui renaît, même reçu avant l'issue ou avec un « boot »
en retard : il efface tout."""
from typing import Any, Optional, Tuple


class Manoeuvre:
    def __init__(self):
        self._roulait: Optional[Tuple[Any]] = None   # (engagement en cours au « goto »,) : issue attendue
        self._boot = False

    @property
    def engagement(self) -> Any:
        """Celui dont la manœuvre a été vue rouler, issue pas encore dite ; None sinon."""
        return None if self._roulait is None else self._roulait[0]

    def etat(self, etat, engagement) -> None:
        """route_state reçu."""
        if etat == "goto":
            self._roulait, self._boot = (engagement,), False
        elif etat == "arrived":
            self._roulait, self._boot = None, False

    def cause(self, cause) -> None:
        """route_state_cause reçue."""
        self._boot = cause == "boot"

    def issue(self) -> None:
        """L'issue est dite : la manœuvre n'est pas morte sans un mot."""
        self._roulait = None

    def morte(self, etat) -> Optional[Tuple[Any]]:
        """(engagement,) UNE fois si la manœuvre vient d'être reconnue morte, sinon None ; `etat` =
        route_state courant."""
        if not self._boot or self._roulait is None or etat == "goto":
            return None
        mort, self._roulait, self._boot = self._roulait, None, False
        return mort
