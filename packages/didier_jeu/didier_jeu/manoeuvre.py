"""Ce que deviennent les ordres de déplacement partis au régisseur — règles PURES.

RIEN NE ROULE SANS SUIVI (`Ordres`, 30/12, spec S1 §7 quinquies). Le régisseur répond à chaque ordre, dans l'ordre où il les a lus, et
le pilote dit une issue par ordre accepté. Un « stop » suit les ordres sur le même topic : il les couvre tous, même lus après
lui. D'où :
  - le plus récent, pas couvert, n'est plus à l'engagement en cours : `sans_suivi`, le sélecteur l'arrête. Suivi, il a
    remplacé celui d'avant, ou le remplacera ; refusé, il sort de la file et la question se repose ;
  - une issue va au plus ancien ordre accepté de ce nom : celle de l'ordre REMPLACÉ ne clôt jamais le neuf. Lue avant
    son accord (deux topics), elle l'attend, et ne vaut que si l'accord porte son nom. Le pilote n'a qu'une manœuvre à la fois : elle ferme
    aussi tous ceux d'avant, finis, ou continués sans « goto » à eux.

PILOTE DE ROUTE MORT en pleine manœuvre (`Manoeuvre`, T160, séance du 25/12).

Un route_driver tué pendant un geste ne publie jamais son issue (route_goto_result) : le corps
restait « en plein geste » jusqu'au plafond, immobile, et la bouche le répétait. La mort se
reconnaît à trois faits, reçus dans n'importe quel ordre (deux topics, deux nœuds) :
  - une manœuvre a été vue rouler (« goto ») et son issue manque ;
  - la cause « boot » est arrivée (route_driver renaît) ;
  - la route est SORTIE de « goto » : un « goto » après la renaissance est un geste neuf, vivant.
« arrived » n'est jamais l'état d'un pilote qui renaît, même reçu avant l'issue ou avec un « boot »
en retard : il efface tout."""
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

# Le même objet redemandé pendant qu'il y va : le pilote continue ce trajet, un seul « goto » et une seule issue pour les
# deux. S'il venait de finir, il en commence un neuf : un second « goto » le dit.
CONTINUES = ("aller_voir", "tour_de")
ISSUE_MAX_S = 2.0       # la route a quitté la manœuvre depuis ce temps, issue jamais dite : l'ordre n'est plus rien
# Arrêté, et toujours sans réponse : perdu (régisseur absent). Gardé, il prendrait la réponse du même ordre redit plus tard. Lu
# après ce délai quand même, le « stop » qui le suit l'arrête. Plus long que toute pause vue du régisseur.
PERDU_S = 10.0
INCONNU_S = 1.0         # manœuvre qu'aucun ordre n'explique : le temps que l'état rattrape l'issue (deux topics)


@dataclass
class Ordre:
    demande: dict
    engagement: Any
    t: float                          # parti à
    nom: Optional[str] = None         # rendu par l'accord
    accepte: bool = False             # faux : pas encore de réponse
    couvert: bool = False             # un « stop » est parti derrière lui
    roule: bool = False               # son « goto » a été lu
    fin: Optional[dict] = None        # redemande : l'issue de l'ordre d'avant, la sienne aussi si aucun « goto » ne suit
    lubie: bool = False               # le pivot d'une lubie : il lui survit, sa reprise en répond


class Ordres:
    def __init__(self) -> None:
        self._file: List[Ordre] = []            # du plus ancien au plus récent, jusqu'au refus ou à l'issue
        self._issues: List[dict] = []           # lues avant l'accord de leur ordre
        self._hors_goto: Optional[float] = None     # depuis quand la route n'est plus en manœuvre
        self._inconnu: Optional[float] = None       # depuis quand elle y est sans aucun ordre ; inf : déjà dit

    def parti(self, demande: dict, engagement: Any, now: float, lubie: bool = False) -> None:
        self._file.append(Ordre(demande, engagement, now, lubie=lubie))

    def stop(self) -> None:
        for o in self._file:
            o.couvert = True

    def en_vol(self) -> bool:
        """Un ordre parti roule ou va rouler : aucun « stop » ne le couvre."""
        return any(not o.couvert for o in self._file)

    def precedent(self, engagement: Any) -> Optional[Ordre]:
        """Le plus récent qui ne soit pas à cet engagement : il roule, ou va rouler."""
        o = next((o for o in reversed(self._file) if o.engagement is not engagement), None)
        return None if o is None or o.couvert or o.lubie else o

    def sans_suivi(self, engagement: Any) -> Optional[Ordre]:
        """Le plus récent de tous n'est à personne. Sinon il a remplacé, ou va remplacer, ceux d'avant."""
        return self.precedent(engagement) if self._file and self._file[-1].engagement is not engagement else None

    def goto(self, engagement: Any) -> bool:
        """La route entre en manœuvre, une fois par ordre et dans leur ordre ; -> celui de cet engagement ?"""
        o = next((o for o in self._file if not o.roule), None)
        if o is not None:
            o.roule = True
        return o is None or o.engagement is engagement

    def repondu(self, demande: dict, accepte: bool, nom: Optional[str]) -> Tuple[Any, Optional[dict]]:
        """La réponse du régisseur ; -> (l'engagement dont c'est l'ordre, son issue si elle est arrivée avant)."""
        i = next((i for i, o in enumerate(self._file) if not o.accepte and o.demande == demande), None)
        if i is None:
            return None, None
        ordre = self._file[i]
        avant = [o for o in self._file[:i] if o.accepte]       # sans réponse, dépassé par une réponse : il n'en aura pas
        self._file[:i] = avant
        if not accepte:
            self._file.remove(ordre)
            if not self._attend():
                self._issues = []       # gardées, elles vaudraient pour un ordre du même nom, plus tard
            return ordre.engagement, None
        ordre.accepte, ordre.nom = True, nom
        self._hors_goto = None                  # la route ne le dit pas encore
        issue = next((p for p in self._issues if p.get("name") == nom), None)
        if issue is not None:
            self._fermer(ordre, issue)
        self._issues = [p for p in self._issues if p is not issue] if self._attend() else []
        return ordre.engagement, issue

    def _attend(self) -> bool:
        return any(not o.accepte for o in self._file)

    def _du_nom(self, nom) -> Optional[Ordre]:
        return next((o for o in self._file if o.accepte and o.nom == nom), None)

    def _fermer(self, ordre: Ordre, payload: dict) -> None:
        """Son issue est dite : lui et tous ceux d'avant sont finis. Le même objet redemandé derrière lui : la sienne aussi,
        si aucun autre « goto » ne suit ; sûrement si un « stop » le couvre, qu'il est accepté et n'a pas eu le sien."""
        del self._file[:self._file.index(ordre) + 1]
        for o in list(self._file):
            if o.demande.get("cmd") not in CONTINUES or any(
                    o.demande.get(c) != ordre.demande.get(c) for c in ("cmd", "id", "sens")):
                break
            o.fin = payload
            if o.couvert and o.accepte and not o.roule:
                self._file.remove(o)

    def issue(self, payload: dict, engagement: Any) -> bool:
        """Cette issue (route_goto_result) est-elle celle de l'engagement ? Sans nom : oui (contrat d'avant le 15/11)."""
        if payload.get("name") is None:
            self.clore(engagement)
            return True
        ordre = self._du_nom(payload.get("name"))
        if ordre is not None:
            self._fermer(ordre, payload)
            return ordre.engagement is engagement
        if self._attend():
            self._issues.append(payload)
        return False

    def clore(self, engagement: Any) -> None:
        """Ses ordres sont finis : issue sans nom, ou pilote mort en route."""
        self._file = [o for o in self._file if o.engagement is not engagement]

    def route(self, etat, engagement: Any, now: float) -> Optional[dict]:
        """À chaque tick ; -> l'issue de l'engagement, restée en doute (`fin`). Un ordre accepté, plus engagé, que le pilote n'a pas pris (Route OFF) ou qui est mort avec lui n'a pas d'issue."""
        self._file = [o for o in self._file if o.accepte or not o.couvert or now - o.t < PERDU_S]
        self._hors_goto = None if etat == "goto" else now if self._hors_goto is None else self._hors_goto
        if self._hors_goto is not None and now - self._hors_goto > ISSUE_MAX_S and not self._attend():
            self._file = [o for o in self._file if o.engagement is engagement]
            if self._file and self._file[0].fin is not None:
                return self._file.pop(0).fin
        return None

    def inconnue(self, en_manoeuvre: bool, now: float) -> bool:
        """La route est en manœuvre et aucun ordre ne l'explique (sélecteur relancé, T270) : vrai une seule fois."""
        if not en_manoeuvre or self._file:
            self._inconnu = None
        elif self._inconnu is None:
            self._inconnu = now
        elif now - self._inconnu > INCONNU_S:
            self._inconnu = float("inf")
            return True
        return False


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
        if cause == "muet":         # coupée sans issue dite : le « stop » de David qui suit la solde
            self._roulait = None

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
