"""BUGS JOUÉS par le sélecteur (lot I1b réduit, 25/12 ; B5b, 26/12) — règles PURES : quand Didier peut jouer un
faux bug de lui-même, lequel, ce qui l'annule ou le coupe, et ce que corps/etat en dit.

Un bug joué = une séquence qui pivote sur place, sans relais (theatre_contrats.bugs_joues), servie par l'ENNUI
comme une expression, à sa place quand il est dû : annonce de bug.annonce_s sur jeu/intention, puis
jeu, puis retour au repos. Le sélecteur ne garde que le branchement (Selecteur._candidat_bug,
_suivre_bug, _suivre_bug_a_la_main).

- JAMAIS PENDANT QUE LA ROUTE OU UN GESTE ROULE (B5b, étude bugs §11.3). En route, l'annonce finie, le
  sélecteur demande au régisseur la HALTE (theatre_contrats.chat_move.CHAT_MOVE_HALTE_CMD : la route est quittée,
  comme pour le pivot d'une lubie ; sous un « stop » elle tiendrait les roues à zéro et le bug jouerait
  sans elles), attend l'immobilité MESURÉE, puis lance ; refus, ou rien au bout de bug.arret_max_s : pas de
  bug, il continue sa route. La reprise armée par cette halte attend la fin du bug. Un geste (route_state
  « goto ») n'est jamais arrêté pour un bug choisi ici.
  Cet arrêt compte parmi les arrêts de Didier (refractaire_s.arret_didier).

- STOP IMPRO (didier_jeu.impro) : éteinte, le sélecteur ne propose aucun bug et coupe le sien ; rien ici.
- PERMIS (`refus`) : séance en cours, superviseur présent s'il est exigé,
  roulant sur sa route (ci-dessus) ou route quittée ET immobile d'après la vitesse MESURÉE
  (`mesurer` : route_state ne voit ni la télécommande, ni le pilotage web, ni le suivi de personne),
  ni verrou de David ni corps sûr verrouillé (arrêt d'urgence compris), bug.calme_stop_s après un « stop » de David ou la levée du corps sûr,
  bug.silence_parole_s après une parole entendue, rien d'engagé, aucune séquence, Didier ne parle ni ne réfléchit ; et la
  FRÉQUENCE (intervalle, plafond par fenêtre). Relu à chaque tick de l'annonce : il tombe, elle
  est annulée.
- COUPÉ en plein jeu (`arret`) : tout stop, corps sûr verrouillé, ordre de David (même refusé),
  parole entendue, départ de la route ou d'un geste, avance ou recul mesuré (bug.avance_max_ms ; tourner
  est attendu : le bug pivote), fin de séance.
- SUR SA ROUTE, SOUS UN ARRÊT POSÉ (`retenu`, T238 ; Didier s'est posé de lui-même, lubie trop proche pour pivoter) :
  aucun bug, celui de la page compris (coupé dès qu'il est vu). La route allumée tient ses roues à zéro et la halte y
  est refusée : le bug jouerait sans elles. Il attend que Didier reparte ; rien ici ne lève l'arrêt.
  Un geste composé sans pivot n'a pas besoin d'elles : didier_jeu.geste ignore cette ligne-là (L4a).
- LANCÉ À LA MAIN (page scène), vu par animation_state : si la route roule, la même halte est demandée tout de
  suite (refusée ou sans suite, le bug est coupé) ; pendant un geste de David, un « stop » (suspendu, repris
  après). Coupé si la route repart ensuite (curseur, Route ON) : jamais rouler en jouant. Coupé par tout
  stop, ordre de David (Route OFF et curseur de vitesse compris) ou verrou du corps sûr reçu depuis son début, ou
  dans les STOP_AVANT_S d'avant : le stop et le lancement ont pu se croiser. Coupé aussi par une avance ou un
  recul mesuré, sauf le temps du freinage
  qu'on vient de demander (bug.arret_max_s au plus) ; sans mesure (vrai robot), cette coupure-là n'existe pas.
  Ni l'impro coupée, ni la parole, ni la fin de séance ne le coupent.
- APRÈS UN STOP DE DAVID (`sous_stop`), aucun bug avant son go, celui de la page compris : coupé tout de suite, sans
  halte, quel que soit l'état de la route. Une Route OFF seule coupe le bug en cours, elle n'interdit pas le
  suivant : route éteinte = repos, c'est David qui clique. Son verrou peut tomber avant ce go (Route ON) : la
  page le lit alors dans le `pourquoi` de jeu/intention (`pourquoi`, T192). Tout bug, d'où qu'il vienne, compte dans la fréquence et
  corps/etat le dit pareil.
- PAROLE (B5d, `consigne_due`) : la consigne de jeu du bug (`direction`) part à la bouche bug.avance_parole_s avant
  `direction_ms`, comptés depuis que le bug est VU en scène ; au plus tôt tout de suite ; une fois par bug, le
  sien ou celui de la page. Il est coupé, il finit, ou on parle à Didier avant : elle ne part pas. Bouche coupée,
  en panne ou lente : rien n'attend, le bug joue sans paroles. Sa propre phrase (chat_state) ne le coupe pas.
- CURSEUR DE VITESSE À 0 (`curseur_a_zero`, dit par le régisseur) : Didier ne tourne pas, donc aucun bug, d'où
  qu'il vienne et quel que soit l'état de la route ; celui de la page est coupé dès qu'il est vu. Jamais dit : ne
  bloque pas. Valeur illisible : la dernière connue reste.
- SÉLECTEUR RELANCÉ (`etat_regisseur`, T194) : il a oublié le STOP et le curseur de David, l'état latché du régisseur
  (rehearsal/state) les lui redit. Au PREMIER état lu, un arrêt posé vaut un STOP de David (l'auteur n'y est pas
  écrit : sens sûr), donc aucun bug avant son go ; un curseur à 0 bloque jusqu'à ce qu'il le relève. Ensuite, non :
  un arrêt posé par Didier lui-même interdirait ses bugs. L'arrêt posé par DAVID, lui (`arret_david`, T207), compte
  à chaque état : tant que le dernier lu le dit, aucun bug, celui en scène est coupé ; il tombe avec l'état, sans
  attendre de go. Un « stop » dit pendant que le sélecteur redémarre n'est donc plus perdu. Un « stop » dit pendant que le sélecteur est mort est posé
  par le régisseur, qui le lit en direct (T190) : le bug en scène tombe donc à la relance, pas avant.
- ROUTE OFF (`Selecteur.sur_route_off`, T195) : lue sur l'ordre `route` lui-même, en plus de sa cause (route_state_cause),
  que seul route_driver publie : mort, il laissait le bug pivoter jusqu'à sa fin. Un « off » n'y vient que de David (page,
  STOP de la régie, ou le sien redit par le régisseur) : la halte et l'abandon d'un geste passent par `route_goto`.
- Choix : le bug joué il y a le plus longtemps, jamais le dernier, et seulement s'il FINIT avant la
  reprise automatique déjà armée (il ne la retarde pas).
- GESTE COMPOSÉ (L2b, didier_jeu.geste) : celui d'ailleurs (page, sélecteur relancé) est surveillé ici comme un bug
  lancé à la main, sous son nom réservé, dossier des bugs lu ou pas. Il ne compte pas dans la fréquence des bugs.
  STOP IMPRO, lui, le coupe (didier_jeu.impro) : relancé, le sélecteur ne sait plus si c'était le sien.
- DANSE (27/12) : surveillée et coupée comme un bug, jamais choisie ici : David la lance de la page.
- AVIS DE DAVID (B2 bis) : un bug « à refaire » n'est plus choisi ; relu au moment de choisir (`a_refaire`,
  posé par le node), jamais mis en mémoire. Registre illisible = aucun bug seul : on ne sait plus lesquels
  il a écartés. Un lancement à la main n'est pas concerné.

Sens choisis : chat_state JAMAIS REÇU ne bloque pas (pas de bouche en marche, donc personne ne
parle ; il est latché, une bouche vivante le dit dès l'abonnement) ; route ou corps sûr jamais reçus
bloquent (on ne sait pas s'il est à l'arrêt, ni si l'arrêt d'urgence est levé) ; vitesse jamais reçue ou
vieille de plus de bug.vitesse_perimee_s bloque et coupe de même (le vrai robot n'a pas d'odométrie).
"""
import math
from collections.abc import Collection
from dataclasses import dataclass
from typing import Callable, FrozenSet, List, Optional, Tuple

from theatre_contrats import corps_etat, geste_libre, impro
from theatre_contrats.bugs_joues import DANSE_DUREE_MAX_MS, BugJoue
from theatre_contrats.chat_move import (CHAT_MOVE_CURSEUR_CMD, CHAT_MOVE_HALTE_CMD, CHAT_MOVE_ORIGINE_DAVID,
                                        CHAT_MOVE_ORIGINE_DIDIER)

ACTION = "bug"
MARQUEUR = "BUG JOUÉ"                         # page (jeu/intention) et journal : jamais pris pour une panne
HALTE = {"cmd": CHAT_MOVE_HALTE_CMD, "origine": CHAT_MOVE_ORIGINE_DIDIER}   # au régisseur, telle quelle
CURSEUR = {"cmd": CHAT_MOVE_CURSEUR_CMD, "origine": CHAT_MOVE_ORIGINE_DAVID}  # dit par le régisseur, tel quel
ARRETER, COUPER = "arreter", "couper"        # bug lancé à la main : que faire s'il roule (Bugs.depart)
CHAT_OCCUPE = ("thinking", "speaking")       # chat_state (chat_node) ; listening et off laissent jouer
# Fin vue un peu avant la durée du fichier (transport, tick de 50 ms) : fini, pas coupé.
FIN_TOLERANCE_S = 0.5
# animations_node mort en plein bug : sa fin ne viendra pas, on ne dit plus que Didier le joue.
FIN_ATTENDUE_S = 2.0
ROUES_RETENUES = "sa route retient ses roues : dire GO (impro allumée, il peut repartir seul)"
RETENUS = "bugs retenus : dire GO"             # page : aucun bug, alors que « arrêté jusqu'au go » n'y est plus
STOP_AVANT_S = 1.0                           # stop reçu juste avant que le bug paraisse : il le coupe aussi
EPS = 1e-6


@dataclass(frozen=True)
class Faits:
    """Ce que le sélecteur sait à cet instant."""
    seance: bool
    a_l_arret: bool
    en_route: bool                # la route roule, sans arrêt posé (ni geste, ni manœuvre), ou la halte se fait
    retenu: bool                  # sur sa route sous un arrêt posé : elle tient ses roues à zéro
    verrou: bool                  # verrou de David (stop, Route OFF)
    corps_libre: bool             # corps sûr reçu et armé
    occupe: bool                  # action ou ordre engagé, hors ce bug
    sequence: str                 # animation_state
    sans_superviseur: bool        # superviseur exigé et absent


class Bugs:
    def __init__(self, reglages) -> None:
        self.r = reglages
        self.inventaire: Tuple[BugJoue, ...] = ()   # posé par le node (repertoire.bugs_joues)
        # Noms des fichiers de bugs-joues/ vus depuis le démarrage, refusés compris (posé par le node) : jamais
        # proposés s'ils sont refusés, mais animations_node peut les jouer à la demande, donc surveillés (T196).
        self.surveilles: FrozenSet[str] = frozenset({geste_libre.NOM})
        # Ids marqués « à refaire » par David, None = illisible (posé par le node : jeu_node._bugs_a_refaire).
        self.a_refaire: Callable[[], Optional[Collection[str]]] = tuple
        self.sous_stop = False                      # « stop » de David (console ou voix) que son go n'a pas levé
        self._arret_david = False                   # arrêt de David tenu par le régisseur, au dernier état lu
        self._curseur: Optional[float] = None       # curseur de vitesse, au dernier geste de David (None : jamais dit)
        self.etat_vu = False                       # premier état du régisseur lu (etat_regisseur)
        self.chat_state: Optional[str] = None
        self._vitesse: Optional[Tuple[float, float, float, float]] = None   # (m/s, rad/s, t, m/s dans l'axe), mesurée
        self.tourne_deg = 0.0                       # rotation mesurée depuis le démarrage, tous sens ajoutés (T253)
        self._joues: List[Tuple[float, str]] = []   # (t, id), les siens et ceux de la page
        self._t_stop: Optional[float] = None        # dernier « stop » de David, ou levée du corps sûr
        self._t_parole: Optional[float] = None
        self._t_coupe: Optional[float] = None       # dernier stop (toute origine) ou ordre de David
        self.cause_coupe = ""                       # et ce que c'était, pour le journal
        self._lance: Optional[Tuple[str, float]] = None    # lancé par le sélecteur, pas encore vu en scène : (id, t)
        self._en_vol: Optional[Tuple[str, float]] = None   # annulé sans avoir été vu : (id, t)
        self._en_scene: Optional[Tuple[BugJoue, float]] = None
        self._dernier: Optional[Tuple[corps_etat.Jeu, float]] = None   # ce qui est dit de fini, coupé ou refusé, et t
        self._consigne: Optional[Tuple[BugJoue, float]] = None      # celle du bug en scène, et quand l'envoyer
        self._a_la_main = False                     # celui en scène ne vient pas du sélecteur, et n'est pas coupé
        self._remplace: Optional[float] = None      # premier venu d'ailleurs depuis le dernier lancé par le sélecteur
        self._roulait: Optional[bool] = None        # bug lancé à la main : roulait-il (None : à son lancement)
        self._freine: Optional[float] = None        # le même : t de l'arrêt demandé, tant qu'il n'est pas arrêté
        self._halte: Optional[float] = None         # t de la halte demandée, tant que la route n'est pas quittée
        self.halte_a_la_main = False                # la dernière demandée l'était pour un bug lancé par David

    # ---------------------------------------------------------------- ce qui arrive
    def stop(self, now: float, de_david: bool) -> None:
        self.ordre(now)
        if de_david:
            self._t_stop, self.sous_stop = now, True

    def go(self) -> None:
        """Go de David, accepté."""
        self.sous_stop = False

    @property
    def arrete_par_david(self) -> bool:
        return self.sous_stop or self._arret_david

    def pourquoi(self, texte: str, verrou: bool) -> str:
        """Le `pourquoi` de jeu/intention ; `verrou` : la page dit déjà « arrêté jusqu'au go »."""
        return f"{RETENUS} — {texte}" if self.arrete_par_david and not verrou else texte

    def etat_regisseur(self, arret_pose: bool, curseur_a_zero: bool, arret_david: bool = False) -> None:
        """rehearsal/state lisible : `arret_david` vaut à chaque état, le reste au premier seulement (en-tête,
        SÉLECTEUR RELANCÉ)."""
        self._arret_david = arret_david
        if self.etat_vu:
            return
        self.etat_vu, self.sous_stop = True, self.sous_stop or arret_pose
        if curseur_a_zero and self._curseur is None:
            self._curseur = 0.0

    def corps_verrouille(self, now: float) -> None:
        """Corps sûr verrouillé, ou levé : le bug est coupé, et le calme repart d'ici."""
        self.ordre(now)
        self._t_stop = now

    def ordre(self, now: float, cause: str = "un stop ou un ordre est arrivé") -> None:
        """Coupe le bug ; ce qui suit (état, refus) n'est plus l'affaire d'une halte demandée avant."""
        self._t_coupe, self.cause_coupe, self._halte = now, cause, None

    def curseur(self, valeur: Optional[float], now: float) -> None:
        """David a bougé le curseur de vitesse : un ordre, et sa position."""
        if valeur is not None:
            self._curseur = valeur
        self.ordre(now, "David a bougé le curseur de vitesse")

    @property
    def curseur_a_zero(self) -> bool:
        return self._curseur is not None and self._curseur <= 0

    def halte_demandee(self, now: float) -> None:
        self._halte, self.halte_a_la_main = now, self.a_la_main(now) is not None

    def halte_finie(self) -> None:
        self._halte = None

    @property
    def en_halte(self) -> bool:
        return self._halte is not None

    def halte_sans_suite(self, now: float) -> bool:
        return self._halte is not None and now - self._halte >= self.r.get("bug.arret_max_s") - EPS

    def route(self, avant: Optional[str], etat: Optional[str]) -> None:
        """route_state : la halte est faite dès que la route est quittée (`arrived`, `off`), ou qu'on l'a
        rallumée pendant elle ; un « on » redit avant elle ne dit rien. Entre deux ticks, elle a pu être quittée
        PUIS rallumée : `depart` doit voir ce second départ."""
        if etat != "goto" and (etat != "on" or avant == "goto"):
            self._halte, self._roulait = None, False

    def parole(self, now: float) -> None:
        self._t_parole, self._consigne = now, None

    def mesurer(self, lineaire_ms: float, angulaire_rads: float, now: float, axe_ms: Optional[float] = None) -> None:
        """Vitesse mesurée du robot (odométrie), qui que ce soit qui le conduise ; `axe_ms` : sa part
        dans l'axe du corps (non dite : toute la vitesse, sens sûr). Un trou de mesure ne compte pas dans la rotation."""
        if self._sans_mesure(now) is None and self._vitesse is not None and math.isfinite(angulaire_rads):
            self.tourne_deg += math.degrees(abs(angulaire_rads)) * (now - self._vitesse[2])
        self._vitesse = (abs(lineaire_ms), abs(angulaire_rads), now, abs(lineaire_ms if axe_ms is None else axe_ms))

    def lancer(self, id_: str, now: float) -> None:
        self._compter(id_, now)
        self._lance, self._remplace = (id_, now), None

    def _compter(self, id_: str, now: float) -> None:
        if id_ != geste_libre.NOM:
            self._joues.append((now, id_))

    def observer(self, nom: str, now: float) -> None:
        """animation_state : seule source de « en cours », « fini » et « coupé »."""
        if self._en_scene is not None and self._en_scene[0].id != nom:
            bug, debut = self._en_scene
            fini = now - debut >= bug.duree_s - FIN_TOLERANCE_S
            # animations_node relancé dit sa fin longtemps après : le souvenir date de la fin attendue.
            if bug.id != geste_libre.NOM:       # un geste : dit par Gestes, ou durée inconnue
                self.noter(self._dit(bug, corps_etat.JEU_FINI if fini else corps_etat.JEU_COUPE),
                           min(now, debut + bug.duree_s + FIN_ATTENDUE_S))
            self._en_scene = self._consigne = None
        bug = next((b for b in self.inventaire if b.id == nom), None)
        if bug is None and nom in self.surveilles:     # durée inconnue : la plus longue qu'animations_node accepte
            duree_ms = geste_libre.DUREE_MAX_MS if nom == geste_libre.NOM else DANSE_DUREE_MAX_MS
            bug = BugJoue(id=nom, chemin="", desc=nom, apres_protocole_camera=True, duree_s=duree_ms / 1000.0,
                          direction=None, direction_ms=None, pistes=())
        if bug is None:
            return
        self._en_scene = (bug, now)     # même nom redit : relancé (animations_node republie chaque départ)
        self._consigne = None if bug.direction_ms is None else (
            bug, now + max(0.0, bug.direction_ms / 1000.0 - self.r.get("bug.avance_parole_s")))
        # Un lancement jamais vu se périme : le même bug, lancé plus tard de la page, est à la main.
        le_sien = self._lance is not None and self._lance[0] == nom and now - self._lance[1] < FIN_ATTENDUE_S
        self._a_la_main, self._roulait, self._freine = not le_sien, None, None
        if self._a_la_main:
            self._compter(nom, now)
            self._remplace = now if self._remplace is None else self._remplace
        self._lance = None

    def en_scene(self, now: float) -> bool:
        """Un bug joue, le sien ou celui de la page (animations_node mort : au plus sa durée et sa marge)."""
        return self._en_scene is not None and now - self._en_scene[1] <= self._en_scene[0].duree_s + FIN_ATTENDUE_S

    def geste_en_scene(self, now: float) -> bool:
        return self._en_scene is not None and self._en_scene[0].id == geste_libre.NOM and self.en_scene(now)

    def sortie_du_sien(self, now: float) -> Optional[float]:
        """Quand le geste composé qu'il a lancé a quitté la scène : remplacé (la page le relance sous le même nom),
        sinon à l'instant ; None : il y est encore, sans péremption (animations_node mort ne finit rien)."""
        if self._remplace is not None:
            return self._remplace
        return None if self._en_scene is not None and self._en_scene[0].id == geste_libre.NOM else now

    def a_la_main(self, now: float) -> Optional[BugJoue]:
        return self._en_scene[0] if self._a_la_main and self._en_scene is not None and self.en_scene(now) else None

    def interrompu(self) -> bool:
        """Un stop, un ordre ou un verrou du corps sûr est arrivé depuis le début du bug en scène, ou juste avant."""
        return self._en_scene is not None and self._t_coupe is not None \
            and self._t_coupe >= self._en_scene[1] - STOP_AVANT_S

    def depart(self, roule: bool, now: float) -> Optional[str]:
        """Bug lancé à la main : ARRETER s'il roulait (route ou geste) à son lancement, une fois ; COUPER si la
        route repart ensuite. La route quittée, il roule encore un instant : `_freine` le laisse freiner."""
        avant, self._roulait = self._roulait, roule
        if not roule or avant:
            return None
        if avant is None:
            self._freine = now
            return ARRETER
        return COUPER

    def avance(self, now: float) -> bool:
        """Bug lancé à la main : il avance ou recule, mesuré, alors qu'il s'est arrêté ou aurait dû."""
        if self._vitesse is None or self._sans_mesure(now) is not None:
            return False
        if self._vitesse[3] <= self.r.get("bug.avance_max_ms"):
            if self._freine is not None and self._vitesse[2] > self._freine:
                self._freine = None
            return False
        return self._freine is None or now - self._freine >= self.r.get("bug.arret_max_s") - EPS

    def coupe(self, now: Optional[float] = None) -> None:
        """Le `false` du bug en scène est parti : ne pas le redire, et ne plus rien en dire. `now` : bug de la
        page ; coupé à l'instant où il paraît, il n'a pas joué, il ne compte pas dans la fréquence."""
        if now is not None and self._en_scene is not None and now <= self._en_scene[1] \
                and self._en_scene[0].id != geste_libre.NOM:
            self._joues.pop()
        self._a_la_main, self._consigne = False, None

    def consigne_due(self, now: float) -> Optional[BugJoue]:
        """Le bug en scène dont la consigne part maintenant à la bouche, une seule fois."""
        if self._consigne is None or now < self._consigne[1] - EPS:
            return None
        bug, self._consigne = self._consigne[0], None
        return bug

    def annule_en_vol(self, id_: str, now: float) -> None:
        self._en_vol = (id_, now)

    def a_couper(self, nom: str, now: float) -> bool:
        """La séquence d'un bug annulé avant d'avoir été vue paraît enfin (un autre état avait croisé
        son lancement) : à couper, une fois. Au-delà de FIN_ATTENDUE_S, ce n'est plus la sienne : elle reste
        surveillée comme venue d'ailleurs."""
        if self._en_vol is None or self._en_vol[0] != nom:
            return False
        t, self._en_vol = self._en_vol[1], None
        if now - t >= FIN_ATTENDUE_S:
            return False
        self.coupe()
        return True

    # ---------------------------------------------------------------- ce qui est permis
    def arret(self, now: float, f: Faits, depuis: Optional[float] = None) -> Optional[str]:
        """Ce qui COUPE le sien, qui joue (None = rien)."""
        return self._interdit(now, f, depuis) or self.bouge(now, f, en_jeu=True)

    def _interdit(self, now: float, f: Faits, depuis: Optional[float]) -> Optional[str]:
        """Ce qui vaut avant comme pendant : la première interdiction."""
        return next((texte for _, texte in self.interdits(now, f, depuis)), None)

    def interdits(self, now: float, f: Faits, depuis: Optional[float] = None) -> List[Tuple[str, str]]:
        """Toutes les interdictions, (code de theatre_contrats.impro, texte), dans l'ordre des bugs ; un geste composé
        les lit dans le sien (didier_jeu.geste). `depuis` : début de son engagement ; tout stop ou ordre
        reçu depuis l'arrête, même déjà levé ou refusé."""
        return [(code, texte) for vrai, code, texte in (
            (not f.corps_libre, impro.REFUS_CORPS, "son corps est verrouillé par sécurité"),
            (f.verrou or self.arrete_par_david, impro.REFUS_CORPS, "David l'a arrêté"),
            (self._moins_de(self._t_stop, "bug.calme_stop_s", now), impro.REFUS_CALME, "David l'a arrêté"),
            (self.curseur_a_zero, impro.REFUS_CORPS, "le curseur de vitesse est à 0"),
            (f.retenu, impro.REFUS_EN_ROUTE, ROUES_RETENUES),
            (not f.seance, impro.REFUS_CORPS, "hors séance"),
            (f.sans_superviseur, impro.REFUS_CORPS, "personne ne surveille (page fermée)"),
            (depuis is not None and self._t_coupe is not None and self._t_coupe >= depuis,
             impro.COUPE_ORDRE, self.cause_coupe),
            (self._moins_de(self._t_parole, "bug.silence_parole_s", now), impro.REFUS_PAROLE, "on lui parle"),
        ) if vrai]

    def _sans_mesure(self, now: float) -> Optional[str]:
        perimee = self._vitesse is None or now - self._vitesse[2] > self.r.get("bug.vitesse_perimee_s") + EPS
        return "sa vitesse n'est pas mesurée" if perimee else None

    def bouge(self, now: float, f: Faits, en_jeu: bool) -> Optional[str]:
        """Avant le lancement : immobilité complète. En jeu, il pivote : seule l'avance (ou le recul) compte."""
        if not f.a_l_arret:
            return "il roule"
        raison = self._sans_mesure(now)
        if raison is not None or self._vitesse is None:
            return raison
        lin, ang, _, axe = self._vitesse
        # Une valeur illisible (NaN) n'est jamais <= : elle bloque.
        if en_jeu:
            return None if axe <= self.r.get("bug.avance_max_ms") else "il bouge"
        immobile = lin <= self.r.get("bug.immobile_ms") and ang <= self.r.get("bug.immobile_rads")
        return None if immobile else "il bouge"

    def pret(self, now: float, f: Faits) -> bool:
        """À l'arrêt et immobile, d'après la mesure : la séquence peut partir."""
        return self.bouge(now, f, en_jeu=False) is None

    def refus(self, now: float, f: Faits, depuis: Optional[float] = None, en_route: bool = False) -> Optional[str]:
        """Pourquoi un bug ne peut pas être annoncé, ou pourquoi son annonce tombe (None = permis).
        `en_route` : choisi pendant qu'il roule sur sa route, l'arrêt viendra avant le lancement (`pret`)."""
        raison = self._interdit(now, f, depuis)
        if raison is None:
            raison = self._sans_mesure(now) if en_route and (f.en_route or f.a_l_arret) else self.bouge(now, f, False)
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
        jouables = [b for b in self.inventaire if not b.danse and b.id != dernier and self.duree_s(b) <= libre_s + EPS]
        a_refaire = self.a_refaire() if jouables else ()
        if a_refaire is None:
            return None
        jouables = [b for b in jouables if b.id not in a_refaire]
        return min(jouables, key=lambda b: joue_a.get(b.id, float("-inf")), default=None)

    # ---------------------------------------------------------------- ce que Didier en sait
    def jeu(self, now: float) -> Optional[corps_etat.Jeu]:
        """Le champ `jeu` de corps/etat ; un geste EN SCÈNE est dit par Gestes.jeu."""
        if self._en_scene is not None and self._en_scene[0].id != geste_libre.NOM:
            return self._dit(self._en_scene[0], corps_etat.JEU_EN_COURS) if self.en_scene(now) else None
        if self._dernier is None or now - self._dernier[1] >= corps_etat.JEU_MEMOIRE_S - EPS:
            return None
        return self._dernier[0]

    @staticmethod
    def _dit(bug: BugJoue, etat: str) -> corps_etat.Jeu:
        return corps_etat.Jeu(corps_etat.JEU_BUG, bug.id, bug.desc, etat)

    def noter(self, jeu: corps_etat.Jeu, t: float) -> None:
        """Fini, coupé ou refusé : dit JEU_MEMOIRE_S ; le dernier noté remplace."""
        self._dernier = (jeu, t)
