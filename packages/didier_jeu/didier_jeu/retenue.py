"""Ce que le corps sûr RETIENT, vu du sélecteur (T90-a, 06/12, étude T90 §7) — pur, sans ROS.

Un geste de David que le corps sûr couperait est refusé TOUT DE SUITE (au lieu de caler 2 s plus
tard en « stalled »), avec pour code la cause de corps/etat :
- corps sûr VERROUILLÉ (ou pas encore armé) : « corps_sur » (lot S2a) ;
- zone ARRET, pivot possible : « avancer » est refusé (« corps_sur_zone ») ; le pivot part, et
  les autres gestes aussi (aller voir, tour de : le régisseur tourne d'abord) — sauf, depuis S4-b
  (T97), un aller voir ou un tour de vers une cible du tableau des objets pas déjà tout contre,
  QUEL QUE SOIT SON CÔTÉ : le régisseur devra avancer, et la zone ARRET ne dépend pas du cap
  (d_min = distance à la caisse, tout autour : didier_corps_sur.balayage), donc le corps sûr le
  couperait même après le pivot (« stalled » 2 s plus tard) ; refusé d'emblée, même code
  (relecture Fable de S4-b : la première version ne refusait que les cibles DEVANT). Tout contre
  (distance ≤ emprise + corps_etat.SUR_MARGE_M) : la régie ne fait que se tourner face à lui, il
  part ;
- zone ARRET sans pivot possible : tout geste de roues, « corps_sur_attente », puis
  « corps_sur_coince » après corps_etat.COINCE_APRES_S.
`Retenue` compte aussi depuis quand Didier est retenu sans pivot possible : une republication
du corps sûr (d_min qui glisse) ne relance pas ce compte.
"""
from typing import Optional

from theatre_contrats import corps_etat

VERROUILLE = "corps_sur"


class Retenue:

    def __init__(self) -> None:
        self.immobile_t: Optional[float] = None

    def observer(self, cs: corps_etat.CorpsSur, now: float) -> None:
        """Un corps_sur/etat lisible reçu à `now`."""
        if not (cs.etat == "ARME" and cs.zone == "ARRET" and not cs.pivot_possible):
            self.immobile_t = None
        elif self.immobile_t is None:
            self.immobile_t = now

    def immobile_depuis_s(self, now: float) -> Optional[float]:
        return None if self.immobile_t is None else now - self.immobile_t

    def refus(self, cs: Optional[corps_etat.CorpsSur], demande: dict, now: float,
              tableau=None) -> Optional[str]:
        """Code de refus d'un geste de David, ou None s'il peut partir. Jamais reçu : rien n'est
        refusé (les règles du corps sûr s'appliquent quand même aux roues). `tableau` : le tableau
        des objets lu par le sélecteur (T97) ; None ou objet inconnu : pas de refus de plus."""
        if cs is None:
            return None
        if cs.verrouille:
            return VERROUILLE
        if cs.etat != "ARME" or cs.zone != "ARRET":
            return None
        if cs.pivot_possible and demande.get("cmd") != "avancer" and not _vers_cible_a_distance(demande, tableau):
            return None
        return corps_etat.cause_zone(cs, self.immobile_depuis_s(now))


def _vers_cible_a_distance(demande: dict, tableau) -> bool:
    """T97 : aller voir / tour de vers un objet du tableau (son `id`) pas tout contre, de
    n'importe quel côté — le régisseur devra avancer."""
    if demande.get("cmd") not in ("aller_voir", "tour_de") or tableau is None:
        return False
    o = tableau.par_id(demande.get("id"))
    if o is None or o.distance_m is None:
        return False
    return o.distance_m > (o.emprise_m or 0.0) + corps_etat.SUR_MARGE_M


def pourquoi(cs: corps_etat.CorpsSur, code: str) -> str:
    """La raison d'un refus, pour le journal du jeu."""
    if code == VERROUILLE:
        return f"son corps est verrouillé par sécurité ({cs.etat}{' ' + cs.cause if cs.cause else ''})"
    return f"sa sécurité le retient ({code})"
