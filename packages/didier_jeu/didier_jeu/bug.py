"""BUGS JOUÉS par le sélecteur (lot I1b réduit, 25/12) — règles PURES : quand Didier peut jouer un
faux bug de lui-même, lequel, ce qui l'annule ou le coupe, et ce que corps/etat en dit.

Un bug joué = une séquence sans roues ni relais (theatre_contrats.bugs_joues), servie par l'ENNUI
comme une expression, à sa place quand il est dû : annonce de bug.annonce_s sur jeu/intention, puis
jeu, puis retour au repos. Rien d'autre ne change : ni reprise, ni verrou, ni demande au régisseur.
Le sélecteur ne garde que le branchement (Selecteur._candidat_bug, _suivre_bug).

- INTERRUPTEUR (`allume`, décision de David du 22/11) : éteint au démarrage et à tout verrou du corps
  sûr ; éteint, rien n'est annoncé ni lancé d'ici, et ce qui l'était s'arrête. Ce n'est pas un ordre.
- PERMIS (`refus`) : interrupteur allumé, séance en cours, à l'arrêt ET immobile d'après la vitesse MESURÉE
  (`mesurer` : route_state ne voit ni la télécommande, ni le pilotage web, ni le suivi de personne),
  ni verrou de David ni corps sûr verrouillé (arrêt d'urgence compris), bug.calme_stop_s après un « stop » de David ou la levée du corps sûr,
  bug.silence_parole_s après une parole entendue, rien d'engagé, aucune séquence, Didier ne parle ni ne réfléchit ; et la
  FRÉQUENCE (intervalle, plafond par fenêtre). Relu à chaque tick de l'annonce : il tombe, elle
  est annulée.
- COUPÉ en plein jeu (`arret`) : interrupteur éteint, tout stop, corps sûr verrouillé, ordre de David (même refusé),
  parole entendue, départ ou mouvement mesuré, fin de séance. Un bug lancé à la main n'est pas coupé
  d'ici, sauf s'il porte le nom du sien : relancé pendant celui-ci, ou moins de 2 s après l'annulation de celui-ci.
- Choix : le bug joué il y a le plus longtemps, jamais le dernier, et seulement s'il FINIT avant la
  reprise automatique, qui part toujours à son heure (elle couperait le bug en roulant).
- AVIS DE DAVID (B2 bis) : un bug « à refaire » n'est plus choisi ; relu au moment de choisir (`a_refaire`,
  posé par le node), jamais mis en mémoire. Registre illisible = aucun bug seul : on ne sait plus lesquels
  il a écartés. Un lancement à la main n'est pas concerné.
- Un bug lancé à la main (page scène) est vu par animation_state : il compte dans la fréquence et
  corps/etat le dit pareil.

Sens choisis : chat_state JAMAIS REÇU ne bloque pas (pas de bouche en marche, donc personne ne
parle ; il est latché, une bouche vivante le dit dès l'abonnement) ; route ou corps sûr jamais reçus
bloquent (on ne sait pas s'il est à l'arrêt, ni si l'arrêt d'urgence est levé) ; vitesse jamais reçue ou
vieille de plus de bug.vitesse_perimee_s bloque et coupe de même (le vrai robot n'a pas d'odométrie).
"""
from collections.abc import Collection
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

from theatre_contrats import corps_etat
from theatre_contrats.bugs_joues import BugJoue

ACTION = "bug"
MARQUEUR = "BUG JOUÉ"                         # page (jeu/intention) et journal : jamais pris pour une panne
CHAT_OCCUPE = ("thinking", "speaking")       # chat_state (chat_node) ; listening et off laissent jouer
# Fin vue un peu avant la durée du fichier (transport, tick de 50 ms) : fini, pas coupé.
FIN_TOLERANCE_S = 0.5
# animations_node mort en plein bug : sa fin ne viendra pas, on ne dit plus que Didier le joue.
FIN_ATTENDUE_S = 2.0
EPS = 1e-6


@dataclass(frozen=True)
class Faits:
    """Ce que le sélecteur sait à cet instant."""
    seance: bool
    a_l_arret: bool
    verrou: bool                  # verrou de David (stop, Route OFF)
    corps_libre: bool             # corps sûr reçu et armé
    occupe: bool                  # action ou ordre engagé, hors ce bug
    sequence: str                 # animation_state


class Bugs:
    def __init__(self, reglages) -> None:
        self.r = reglages
        self.inventaire: Tuple[BugJoue, ...] = ()   # posé par le node (repertoire.bugs_joues)
        # Ids marqués « à refaire » par David, None = illisible (posé par le node : jeu_node._bugs_a_refaire).
        self.a_refaire: Callable[[], Optional[Collection[str]]] = tuple
        self.allume = False                         # interrupteur « Bugs tout seuls »
        self.chat_state: Optional[str] = None
        self._vitesse: Optional[Tuple[float, float, float]] = None   # (m/s, rad/s, t), mesurée
        self._joues: List[Tuple[float, str]] = []   # (t, id), les siens et ceux de la page
        self._t_stop: Optional[float] = None        # dernier « stop » de David, ou levée du corps sûr
        self._t_parole: Optional[float] = None
        self._t_coupe: Optional[float] = None       # dernier stop (toute origine) ou ordre de David
        self._lance: Optional[str] = None           # lancé par le sélecteur, pas encore vu en scène
        self._en_vol: Optional[Tuple[str, float]] = None   # annulé sans avoir été vu : (id, t)
        self._en_scene: Optional[Tuple[BugJoue, float]] = None
        self._dernier: Optional[Tuple[BugJoue, str, float]] = None   # (bug, fini | coupe, t)

    # ---------------------------------------------------------------- ce qui arrive
    def stop(self, now: float, de_david: bool) -> None:
        self._t_coupe = now
        if de_david:
            self._t_stop = now

    def basculer(self, actif) -> Tuple[str, str]:
        """L'interrupteur de la page -> ligne du journal (type, pourquoi)."""
        if not isinstance(actif, bool):
            return "refus", f"interrupteur « bugs tout seuls » illisible ({actif!r}) : rien ne change"
        self.allume = actif
        return "interrupteur", f"David : bugs tout seuls {'allumés' if actif else 'éteints'}"

    def corps_verrouille(self, now: float) -> bool:
        """Corps sûr verrouillé, ou levé : calme, et interrupteur éteint (-> True s'il était allumé)."""
        self.stop(now, True)
        etait, self.allume = self.allume, False
        return etait

    def ordre(self, now: float) -> None:
        self._t_coupe = now

    def parole(self, now: float) -> None:
        self._t_parole = now

    def mesurer(self, lineaire_ms: float, angulaire_rads: float, now: float) -> None:
        """Vitesse mesurée du robot (odométrie), qui que ce soit qui le conduise."""
        self._vitesse = (abs(lineaire_ms), abs(angulaire_rads), now)

    def lancer(self, id_: str, now: float) -> None:
        self._joues.append((now, id_))
        self._lance = id_

    def observer(self, nom: str, now: float) -> None:
        """animation_state : seule source de « en cours », « fini » et « coupé »."""
        if self._en_scene is not None and self._en_scene[0].id != nom:
            bug, debut = self._en_scene
            fini = now - debut >= bug.duree_s - FIN_TOLERANCE_S
            # animations_node relancé dit sa fin longtemps après : le souvenir date de la fin attendue.
            self._dernier = (bug, corps_etat.JEU_FINI if fini else corps_etat.JEU_COUPE,
                             min(now, debut + bug.duree_s + FIN_ATTENDUE_S))
            self._en_scene = None
        bug = next((b for b in self.inventaire if b.id == nom), None)
        if bug is None:
            return
        self._en_scene = (bug, now)     # même nom redit : relancé (animations_node republie chaque départ)
        if self._lance != nom:
            self._joues.append((now, nom))
        self._lance = None

    def annule_en_vol(self, id_: str, now: float) -> None:
        self._en_vol = (id_, now)

    def a_couper(self, nom: str, now: float) -> bool:
        """La séquence d'un bug annulé avant d'avoir été vue paraît enfin (un autre état avait croisé
        son lancement) : à couper, une fois. Au-delà de FIN_ATTENDUE_S, ce n'est plus la sienne."""
        if self._en_vol is None or self._en_vol[0] != nom:
            return False
        t, self._en_vol = self._en_vol[1], None
        return now - t < FIN_ATTENDUE_S

    # ---------------------------------------------------------------- ce qui est permis
    def arret(self, now: float, f: Faits, depuis: Optional[float] = None) -> Optional[str]:
        """Ce qui interdit un bug et COUPE celui qui joue (None = rien). `depuis` : début de son
        engagement ; tout stop ou ordre reçu depuis l'arrête, même déjà levé ou refusé."""
        if not f.corps_libre:
            return "son corps est verrouillé par sécurité"
        if not self.allume:
            return "les bugs tout seuls sont éteints"
        if f.verrou or self._moins_de(self._t_stop, "bug.calme_stop_s", now):
            return "David l'a arrêté"
        if not f.seance:
            return "hors séance"
        if depuis is not None and self._t_coupe is not None and self._t_coupe >= depuis:
            return "un stop ou un ordre est arrivé"
        if self._moins_de(self._t_parole, "bug.silence_parole_s", now):
            return "on lui parle"
        return self._bouge(now) if f.a_l_arret else "il roule"

    def _bouge(self, now: float) -> Optional[str]:
        if self._vitesse is None or now - self._vitesse[2] > self.r.get("bug.vitesse_perimee_s") + EPS:
            return "sa vitesse n'est pas mesurée"
        lin, ang, _ = self._vitesse
        # Une valeur illisible (NaN) n'est jamais <= : elle bloque.
        immobile = lin <= self.r.get("bug.immobile_ms") and ang <= self.r.get("bug.immobile_rads")
        return None if immobile else "il bouge"

    def refus(self, now: float, f: Faits, depuis: Optional[float] = None) -> Optional[str]:
        """Pourquoi un bug ne peut pas être annoncé, ou pourquoi son annonce tombe (None = permis)."""
        raison = self.arret(now, f, depuis)
        if raison is not None:
            return raison
        if f.occupe or f.sequence:
            return "il fait déjà autre chose"
        if self.chat_state in CHAT_OCCUPE:
            return "il parle ou réfléchit"
        fenetre = [t for t, _ in self._joues if now - t < self.r.get("bug.fenetre_s") - EPS]
        if fenetre and now - fenetre[-1] < self.r.get("bug.intervalle_min_s") - EPS:
            return "trop tôt après le précédent"
        return "assez de bugs pour l'instant" if len(fenetre) >= self.r.get("bug.max_par_fenetre") else None

    def _moins_de(self, t: Optional[float], reglage: str, now: float) -> bool:
        return t is not None and now - t < self.r.get(reglage) - EPS

    def duree_s(self, bug: BugJoue) -> float:
        """De l'annonce à la fin attendue, marge comprise."""
        return self.r.get("bug.annonce_s") + bug.duree_s + self.r.get("durees_s.expression_marge")

    def suivant(self, libre_s: float, ignores: Collection[str]) -> Optional[BugJoue]:
        """Le bug joué il y a le plus longtemps parmi ceux qui tiennent dans `libre_s` (temps avant la
        reprise) et que David n'a pas dits « à refaire » ; jamais le dernier joué. Un bug
        « ignoré » par David les fait tous attendre."""
        if any(b.id in ignores for b in self.inventaire):
            return None
        dernier = self._joues[-1][1] if self._joues else None
        joue_a = {id_: t for t, id_ in self._joues}
        jouables = [b for b in self.inventaire if b.id != dernier and self.duree_s(b) <= libre_s + EPS]
        a_refaire = self.a_refaire() if jouables else ()
        if a_refaire is None:
            return None
        jouables = [b for b in jouables if b.id not in a_refaire]
        return min(jouables, key=lambda b: joue_a.get(b.id, float("-inf")), default=None)

    # ---------------------------------------------------------------- ce que Didier en sait
    def jeu(self, now: float) -> Optional[corps_etat.Jeu]:
        """Le champ `jeu` de corps/etat."""
        if self._en_scene is not None:
            bug, debut = self._en_scene
            if now - debut > bug.duree_s + FIN_ATTENDUE_S:
                return None
            return corps_etat.Jeu(corps_etat.JEU_BUG, bug.id, bug.desc, corps_etat.JEU_EN_COURS)
        if self._dernier is None or now - self._dernier[2] >= corps_etat.JEU_MEMOIRE_S - EPS:
            return None
        bug, etat, _ = self._dernier
        return corps_etat.Jeu(corps_etat.JEU_BUG, bug.id, bug.desc, etat)
