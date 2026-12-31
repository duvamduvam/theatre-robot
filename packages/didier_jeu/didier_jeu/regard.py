"""Le REGARD demandé par la bouche, vu du sélecteur (lot S4-b, 09/12, étude S4 §6) — pur, sans ROS.

Avant S4-b, le regard avait deux auteurs (la bouche publiait `look` pour un côté, le sélecteur pour
la pause) et aucune réponse : le regard « devant » du sélecteur écrasait celui de la bouche (T100),
un objet derrière Didier n'était jamais regardé (T95), une séquence avalait le regard en silence
(T94). Le sélecteur est désormais le seul auteur ; ce module dit, pour une pause de la bouche :
- vers où regarder (`cible`) : `cote` (gauche, droite, devant ; « personne » = la piste vue,
  sinon le partenaire du tableau quand sa position est connue — sim, T131 —, regardé comme un
  objet), sinon `objet` résolu dans le tableau, sinon devant ;
- si la tête suffit : au-delà de regard.course_cou_deg, c'est le CORPS qui pivote (T95 ; décisions
  du 08/12 : « regarder pour voir » = orienter le buste, « regarde » peut pivoter, règles T90-a) ;
- si la tête est libre (`tete`) : repos ou parole (T94 : gaze_follower laisse passer le regard
  au-dessus de « parle ») oui ; une séquence lancée par le sélecteur se coupe (T110 : même pas
  encore dite par animation_state, ou finie pour lui mais pas encore pour animation_state) ; une
  autre (spectacle de David) refuse le regard.
`Attente` retient le `look` d'un regard dont la séquence coupée n'est pas encore finie :
gaze_follower l'ignorerait tant qu'animation_state la dit en cours.
"""
from dataclasses import dataclass
from typing import Optional

from theatre_contrats import partenaire
from theatre_contrats.donnees import LOOK_DEMANDE, SEQUENCE_PAROLE

PERSONNE = "personne"
LIBRE, COUPER, OCCUPEE = "libre", "couper", "sequence"


@dataclass(frozen=True)
class Cible:
    """Ce que la pause demande : `angle_deg` (regard de la tête, + = gauche) ; `objet` (T95 : objet
    du tableau hors de la course du cou, vers lequel le corps pivote) ; `code` (refus) ; `piste`
    (la personne regardée) ; `non_situe` (nom demandé que le tableau ne situe pas : devant)."""
    angle_deg: float = 0.0
    objet: object = None
    code: Optional[str] = None
    piste: Optional[str] = None
    non_situe: Optional[str] = None


def cible(objet, cote, tableau, piste, r) -> Cible:
    """La cible d'une pause (champs `objet` et `cote` du contrat chat_move) ; `piste` = la piste vue
    (ou None), prioritaire sur le partenaire du tableau (T131), `r` = les réglages (regard.*)."""
    if cote == PERSONNE:
        if piste is not None:
            return Cible(angle_deg=round(-piste.azimut * r.get("regard.demi_champ_deg"), 1), piste=piste.id)
        # T131 : personne de vu, mais le partenaire au tableau (sim) — on le regarde comme un objet.
        o = tableau.par_id(partenaire.ID)
        if o is None or o.azimut_deg is None:
            return Cible(code="personne_absente")
        return _vers_objet(o, r)
    if cote in ("gauche", "droite"):
        return Cible(angle_deg=r.get("regard.cote_deg") * (1 if cote == "gauche" else -1))
    if not isinstance(objet, str):
        return Cible()
    o = tableau.resoudre(objet).objet
    if o is None or o.azimut_deg is None:
        return Cible(non_situe=objet)
    return _vers_objet(o, r)


def _vers_objet(o, r) -> Cible:
    """Un objet situé (azimut connu) : la tête dans la course du cou, sinon le corps pivote (T95)."""
    angle = round(o.azimut_deg, 1)
    if abs(angle) > r.get("regard.course_cou_deg") + 1e-6:
        return Cible(angle_deg=angle, objet=o)
    return Cible(angle_deg=angle)


def look(angle_deg: float, hold_ms: int) -> dict:
    """Le payload `look` d'un regard DEMANDÉ (T107) : marqué LOOK_DEMANDE, il est le seul à passer
    au-dessus de « parle » (gaze_follower le joue, animations_node lui rend le cou et les yeux)."""
    return {"angle_deg": angle_deg, "hold_ms": hold_ms, LOOK_DEMANDE: True}


def tete(animation_state: str, sa_sequence: Optional[str]) -> str:
    """LIBRE (repos, parole), COUPER (la séquence en cours est celle que le sélecteur a lancée,
    `sa_sequence`), ou OCCUPEE (une séquence que Didier n'a pas lancée : spectacle de David).
    T110 : sa séquence lancée mais pas encore dite par animation_state (repos, ~100 ms) est déjà à
    couper — sinon le regard partait, puis la séquence le coupait."""
    if sa_sequence is not None and animation_state in ("", sa_sequence):
        return COUPER
    if not animation_state or animation_state == SEQUENCE_PAROLE:
        return LIBRE
    return OCCUPEE


class Attente:
    """Le `look` d'un regard qui attend la fin de la séquence que le sélecteur vient de couper."""

    def __init__(self) -> None:
        self._t: Optional[float] = None
        self._look: Optional[dict] = None
        self._tenu = float("-inf")          # fin de la tenue du dernier regard parti

    def armer(self, now: float) -> None:
        self._t, self._look = now, None

    def oublier(self) -> None:
        self._t, self._look = None, None

    def tient(self, now: float) -> bool:
        """Un regard demandé tient la tête, ou attend de partir (lot L2b : aucun geste composé dessus)."""
        return self._look is not None or now < self._tenu

    def retenir(self, look: dict, now: float) -> bool:
        """-> True si `look` est retenu (une attente est armée), False s'il part tout de suite."""
        if self._t is None or self._look is not None:
            self._tenu = now + look["hold_ms"] / 1000.0
            return False
        self._look = look
        return True

    def due(self, now: float, fini: bool, delai_s: float) -> Optional[dict]:
        """Le `look` retenu, à publier maintenant : la séquence est finie (`fini`), ou elle dure
        depuis plus de `delai_s` (il part quand même) ; sinon None."""
        if self._look is None or (not fini and now - self._t < delai_s - 1e-6):
            return None
        look = self._look
        self._tenu = now + look["hold_ms"] / 1000.0
        self.oublier()
        return look
