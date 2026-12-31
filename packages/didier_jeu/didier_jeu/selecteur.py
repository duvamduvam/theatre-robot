"""Le SÉLECTEUR de jeu — logique PURE (aucun import ROS), testée sans ROS.

Spec : theatre-robot/docs/spec-A1-selecteur-de-jeu.md (§3 l'arbre et le score,
§8 les précisions du 02/11), RÉVISÉE par docs/spec-S1-ordres-propositions.md (lot S1,
25/11 : ordres et propositions, une seule reprise). Le node (jeu_node.py) appelle les `sur_*` à chaque
message, `tick(now)` à ~10 Hz, puis VIDE `sorties` et publie. Horloge
injectée (secondes, monotone) : aucun sleep dans les tests.

Sorties (tuples, dans l'ordre où elles doivent partir) :
  ("chat_move", payload)       -> jeu/chat_move (régisseur), json.dumps(payload) ;
                                  marche = {"cmd", "origine"} (relais.marche), geste =
                                  dict du contrat, `origine` comprise (lot S1)
  ("chat_move_reply", payload) -> rehearsal/chat_move_reply (chat_node) : une
                                  demande de geste de la bouche NON transmise
                                  (« dropped » + code) ou restée sans réponse
                                  du régisseur (« no_reply ») — 15/11
  ("animation", nom)           -> animation (nom de séquence)
  ("look", {"angle_deg", "hold_ms"}) -> look (gaze_follower, « regarder » M2)
  ("intention", dict)          -> jeu/intention (latché)
  ("journal", type, payload)   -> fichier JSONL + jeu/journal ; payload porte
                                  TOUJOURS un `pourquoi` non vide (porte T6)
  ("corps_etat", texte)        -> corps/etat (latché) : l'état du corps encodé par
                                  theatre_contrats.corps_etat (lot S2a, 27/11) ; produit
                                  par rafraichir_corps(now), que le node appelle avant
                                  chaque vidage
  ("impro_state", texte)       -> jeu/impro_state (latché), encodé par theatre_contrats.impro

RÈGLES GRAVÉES (chiffres : config/reglages.yaml ; tests : test/test_selecteur.py,
test/test_ordres_propositions.py pour le lot S1) :
- ORIGINE (lot S1) : chaque demande de la bouche dit qui la porte (relais.lire) —
  « david » = un ORDRE (mot d'arrêt, geste né d'un tour humain ; la console est
  toujours David), « didier » = une PROPOSITION (le « marche: stop » du LLM) ;
- « stop » (toute origine) : relayé À LA RÉCEPTION, sans score (porte T5 :
  < 200 ms) — un arrêt n'est jamais refusé. D'origine « david » : VERROU de tout
  déplacement jusqu'au « go » de David, et jamais de reprise seule (31/10) ;
  d'origine « didier » : AUCUN verrou, la reprise s'arme ; pendant un geste de
  David, l'ordre est SUSPENDU et ré-émis à la reprise (R4). Le verrou n'a qu'une
  source, David, à trois GENRES (R3) : « console » (STOP console), levé par le GO console seul ;
  « route » (Route OFF), levé quand la route revient à « on » ; « voix » (mot d'arrêt),
  levé aussi par un go de tour humain. L'ordre suspendu (R4) n'est rejoué que s'il
  vise un objet, a moins de reprise.ordre_suspendu_max_s, passe les contrôles d'un
  ordre neuf, et qu'aucun nouvel ordre de David n'est venu (seconde relecture, 26/11) ;
- « go » : d'origine « david » (console, tour humain) il lève le verrou et part
  tout de suite ; d'origine « didier » il est ignoré et journalisé (seule la
  reprise relance ce que Didier a arrêté) ;
- un ORDRE n'est refusé que pour : verrou de David (« arrete »), superviseur absent
  (« sans_superviseur »), impossible (« pas_ici », « hors_atteinte » ; « inconnu » et
  sécurité : dits par le régisseur). Un geste de la bouche d'origine « david » part
  TOUT DE SUITE, sans score ; un ordre de la console part au tick suivant (R6, 26/11),
  devant toute initiative, sans score ni écart minimal ; engagé, le score ne
  l'interrompt pas. Fatigue et réfractaires ne s'appliquent plus à un ordre : ils bornent les
  initiatives de Didier. Les refus « qui donnent du jeu » (étude assainissement §8.1,
  réponse 2) ne sont PAS ici : ils reviendront avec le régisseur LLM (S4) ;
- deux décisions différentes jamais à moins de changement.min_s (porte T1) ;
- hystérésis : le meilleur doit dépasser le second de marge pendant duree_s ;
- engagement : une action engagée se finit, sauf offre >= seuil_rupture ;
- naissance d'une offre de personne OU d'objet -> ligne de décision (choix OU
  maintien) en <= 1 s (T3) ;
- initiatives spontanées >= 8 s ; arrêts de Didier >= 120 s — tout arrêt de
  route qu'il cause (lubie, approche de lui-même ; PAS une demande de geste de
  la bouche, qui vient d'un humain : décision de David du 15/11) ; un
  ordre de David n'en est jamais un ; une lubie est RÉCLAMÉE (intention) ET
  AMORCÉE (regard ; à défaut de pose/objet, l'intention seule, 3 s) puis son arrêt
  n'est demandé que si la console n'a dit ni ignore ni va_la entre-temps. Lot S2c
  (relecture adverse du 28/11) : cet arrêt EST un pivot du corps vers l'objet
  (`tourner_vers` d'origine « didier », une manœuvre ordinaire : Didier quitte la route,
  pivote, finit à l'arrêt face à l'objet) ; objet non situé dans le tableau, ou pivot
  refusé (« deja_face », « no_pose », …) ou laissé sans réponse par le régisseur au-delà
  de durees_s.deplacement_accuse : repli sur l'arrêt d'avant S2c, un « stop » « didier » ;
- UNE SEULE REPRISE (lot S1), après un arrêt décidé par Didier — lubie, « stop » d'origine « didier », pause
  « regarde ça », fin (réussie ou non) d'un geste de la bouche ou de son propre
  déplacement — il repart seul (« go » d'origine « didier ») après D s de
  SILENCE, D tiré AU MOMENT DE L'ARRÊT dans [reprise.min_s, reprise.max_s] par le
  générateur semé du sélecteur (journalisé « il repartira après … de silence »).
  Toute parole entendue (chat_transcript, rôle david) remet le silence à zéro
  sans retirer le tirage (règle du 02/11). Attend qu'aucun geste ne roule ; celle
  d'une lubie attend aussi la fin de son pivot (route_state « goto » : un « go »
  pendant une manœuvre est sans effet au régisseur, « deja_en_marche », et Didier
  resterait planté à son arrivée).
  Annulée par un stop de David, une Route OFF de David, un « ignore » de la
  console, un « go » de David ; STOP IMPRO, si l'arrêt était son initiative. Arrêt posé par David : jamais de reprise seule ;
- HORS SÉANCE (rehearsal/state ≠ « en_cours », ou inconnu — R2) : aucune initiative
  de mouvement (ni lubie, ni approche de son initiative), ni reprise d'un arrêt qu'il
  n'a pas posé (la fin d'un geste de David) ;
- « regarde ça » = PAUSE de la bouche (lot « texte raccord », séance du 18/11
  21:35 : « il y a une lettre sur le banc, tu pourrais regarder » finissait en
  « aller voir » d'un banc à 20 m, refusé, et le corps continuait sa route) :
  Didier en marche -> « stop » d'origine « didier » relayé tout de suite, SANS verrou, puis la
  reprise ; déjà arrêté (verrou, reprise armée) ou pas en route : rien ne bouge,
  jamais de « go » qu'il n'aurait pas eu sans elle ;
- fatigue > seuil : aucun déplacement DE SON INITIATIVE ; « ignore » : rien vers la
  cible pendant console.ignore_s (un « va là » de David vers elle lève l'ignore) ;
- RÉPONSE À LA BOUCHE (15/11, séance : « fais le tour de l'éléphant », la
  demande morte en silence au bout de son TTL, Didier affirmait le tour) :
  toute demande de GESTE de la bouche finit par une issue — transmise au
  régisseur (qui répond lui-même au chat), ou NON transmise : ligne `refus`
  + réponse « dropped » au chat avec son code (arrete, sans_superviseur,
  pas_ici, hors_atteinte ; pas_retenu pour une proposition de geste d'origine
  « didier », qu'aucun producteur n'émet en S1) ; transmise mais régisseur muet
  au-delà de durees_s.deplacement_accuse : réponse « no_reply ». Un
  déplacement REFUSÉ ou sans suite n'a pas eu lieu : ses périodes
  réfractaires et sa fatigue sont RENDUES.
- ÉTAT DU CORPS (lot S2a, 27/11, spec-S2 §2) : le sélecteur est le SEUL écrivain de
  corps/etat. Il RASSEMBLE les faits (route, corps sûr, séance et arrêt vocal, verrou,
  reprise et sa cause, dernier geste, tableau des objets) ; la marche, l'unique cause et
  la phrase sont décidées par theatre_contrats.corps_etat (pur, gravé). Republié à chaque
  changement et au plus tard toutes les 2 s ; un changement de marche ou de cause est une
  ligne `corps_etat` du journal (son `pourquoi` = la phrase) ;
- RÉPONSE À TOUTE DEMANDE DE DAVID (lot S2a, spec-S2 §3) : go, stop, pause et gestes de la
  bouche d'origine « david » ont TOUS une réponse sur chat_move_reply — « accepted », ou
  « dropped » + raison (« arrete » avec le genre du verrou, « sans_superviseur », « pas_ici »,
  « hors_atteinte », « corps_sur »). Un stop n'est jamais refusé ni retardé : sa réponse part
  APRÈS lui. Celle d'un geste accepté part AVANT sa transmission au régisseur : elle précède
  toujours le verdict du régisseur (la bouche actuelle prend le `name` de la DERNIÈRE réponse
  acceptée — l'inverse le lui ferait perdre). Ce que le corps sûr ne laisserait pas faire (verrou,
  zone ARRET : T90-a) est refusé d'emblée, ni relayé ni transmis : didier_jeu.retenue ;
- STOP IMPRO (I1a, 28/12) : éteinte, aucune initiative ; règles dans didier_jeu/impro.py, tests dans test/test_impro.py ;
- PROPOSITION DU RÉGISSEUR (S4-d, T111) : « s_arreter » seule, un arrêt, jamais un départ
  (sur_proposition, test/test_proposition_arret.py) ;
- APPROCHE PAR ÉTAPES (S4-d suite, 10/12) : un « aller voir » de David (bouche, ou va_la de la console
  depuis T158) vers un objet `par_etapes` passe (bouche : « accepted » + par_etapes) puis part en étapes, tableau relu à chaque arrêt ; règles dans
  didier_jeu/approche.py, tests dans test/test_approche_par_etapes.py ; après une suite, aucune
  reprise automatique tant que la route n'est pas revenue à « on » (loin_de_sa_route) ;
- BUGS JOUÉS (I1b, 25/12 ; B5b, 26/12) : l'ennui peut servir un faux bug, annoncé 2 s puis joué ; s'il roule sur sa
  route, il l'arrête d'abord et la reprise attend la fin du bug ; tout stop, ordre ou parole le coupe ; règles dans didier_jeu/bug.py, tests dans test/test_bug.py ;
- GESTE COMPOSÉ (L2b, 30/12) : « jouer » du scénariste, joué tout de suite, ou une fois arrêté s'il pivote en route (L4b), ou refusé ; règles dans didier_jeu/geste.py, tests dans test/test_geste.py ;
- TRAJET PROPOSÉ (L4c, 30/12) : « aller_voir » du scénariste, un objet à portée ou la personne vue ; règles dans didier_jeu/trajet.py, tests dans test/test_trajet.py ;
SÉCURITÉ : ce module ne produit AUCUN Twist ; ses seuls effets sur les roues
sont des DEMANDES au régisseur (jeu/chat_move), qui arbitre (spec-aller-voir §3).
"""
import random
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional

from didier_jeu import approche, arbre, bug, geste, phrases, regard, retenue, trajet
from theatre_contrats import corps_etat, geste_libre, impro, seance, suivi
from didier_jeu.impro import COUPEE, MARQUEURS, Impro
from theatre_contrats import objets as tableau_objets
from didier_jeu.phrases import n as num
from didier_jeu.manoeuvre import Manoeuvre, Ordres
from didier_jeu.offres import Offre, Offres
from didier_jeu.pistes import Pistes
from didier_jeu.pulsions import Pulsions
from didier_jeu.relais import (DAVID, DIDIER, GO, PAUSE, PAUSE_COTE, PAUSE_OBJET, STOP, VERROU_CONSOLE, VERROU_ROUTE,
                               VERROU_VOIX, dater, lire, marche, reponse_bouche, suites_du_stop)
from theatre_contrats.chat_move import (
    CHAT_MOVE_NUMERO, CHAT_MOVE_REPLY_BORD_DU_CHEMIN, CHAT_MOVE_REPLY_DEJA_LA, CHAT_MOVE_REPLY_DERNIERE,
    CHAT_MOVE_REPLY_OBSTACLE, CHAT_MOVE_REPLY_OBSTACLE_M, CHAT_MOVE_REPLY_VALEUR, Dates)
from theatre_contrats.console import CMDS as CONSOLE_CMDS   # commandes de la console (spec §4), le contrat seul (L5-2a)
from didier_jeu.repertoire import COMMANDES_REGISSEUR, commande
from didier_jeu.scores import ARRET_DIDIER, RIEN, Candidat, Contexte, classer

# Gestes de David qu'un stop de Didier suspend puis REJOUE (R4) : ceux qui visent un objet. Les
# gestes RELATIFS (avancer, tourner) ne se rejouent jamais : depuis une autre pose, ils
# mèneraient ailleurs (seconde relecture, 26/11).
GESTES_REJOUABLES = ("aller_voir", "tour_de")
# Ordres de la console qui peuvent mettre Didier en mouvement : ils portent leur heure (T207).
ORDRES_CONSOLE_QUI_BOUGENT = (GO, "reviens", "va_la", "joue_avec")
# « reviens » pendant une manœuvre : attente maximale (s) que le régisseur ait confirmé
# l'annulation (route_state quitte « goto ») avant d'envoyer le « go ».
REVIENS_ATTENTE_MAX_S = 5.0
# Reprise après un geste : attente maximale (s) que route_state sorte de « goto » (T77 : l'état
# « arrived » suit l'issue de 0,7 ms). Au-delà, l'état est figé (route_driver muet) : la reprise
# tombe et le dit, au lieu de rester armée sans fin (relecture Fable de S4-b, C1).
REPRISE_GOTO_MAX_S = 2.0
# Deux messages venus de deux topics ne se croisent pas au-delà (coupure « muet » et go, ou état de la route, T274).
CROISE_MAX_S = 2.0
SANS_SUPERVISEUR = "sans_superviseur"
# Angle sous lequel « se tourner vers » une piste est inutile avant d'avancer (°).
ANGLE_MIN_TOURNER_DEG = 5.0
# Actions dont l'effet est une séquence : animation_state dit leur fin.
SEQUENCES = ("accueil", "spontanee", bug.ACTION, geste.ACTION)
# Tolérance des comparaisons d'échéances : 5,6 − 5,0 vaut 0,5999… en flottant,
# un délai de 0,6 s tomberait un tick trop tard (vu en test).
EPS = 1e-6


@dataclass
class Decision:
    action: str
    cible: Optional[str]
    pourquoi: str


@dataclass
class Engagement:
    candidat: Candidat
    t_debut: float
    fin_prevue: float                 # échéance (s) ; l'action peut finir avant
    origine: str                      # DIDIER (initiative) | DAVID (ordre : console ou geste de la bouche)
    etapes: List[dict] = field(default_factory=list)   # chat_move restants (approcher)
    accuse: bool = False              # route_state « goto » vu pour l'étape en cours
    t_etape: float = 0.0
    t_vue: float = 0.0                # approche : dernier tick où la personne était vue pendant qu'il avance
    anim_vue: int = 0                 # fois où animation_state a montré NOTRE séquence ; 2 : un autre l'a relancée
    remplacee: Optional[str] = None   # geste composé : l'expression à lui dont il prend la place, jusqu'à l'état suivant
    stop_envoye: bool = False         # lubie, bug joué ou geste composé en route : son arrêt est demandé (pivot, halte ou « stop »)
    # Lubie (S2c) : le pivot `tourner_vers` demandé comme arrêt, tant que le régisseur ne l'a
    # pas accepté (None ensuite, ou s'il n'y en a pas) ; refusé ou sans suite -> « stop ».
    pivot: Optional[dict] = None
    t_pivot: float = 0.0
    etape: Optional[dict] = None      # chat_move de l'étape EN COURS (appariement des réponses)
    nom_ordre: Optional[str] = None   # `name` de l'ordre ACCEPTÉ (seule son issue finit l'étape)
    reste_m: Optional[float] = None   # S4-f : arrêt au bord du chemin, l'objet encore à reste_m (régisseur)
    # Instant de l'ordre de David D'ORIGINE (R4, 3e relecture) : l'âge d'un ordre suspendu se
    # compte depuis lui, jamais remis à zéro par une ré-émission ou une nouvelle suspension.
    t_ordre: Optional[float] = None
    # Réfractaires d'avant la décision (catégorie -> t | None) : rendus si le
    # régisseur refuse ou se tait (le déplacement n'a pas eu lieu).
    derniers_avant: Dict[str, Optional[float]] = field(default_factory=dict)
    # Approche PAR ÉTAPES (S4-d suite) : {"rang" (étapes envoyées), "distance" (m, au départ de
    # l'étape en cours), "parcouru" (m, étapes finies), "derniere" (verdict du régisseur pour
    # l'étape : True, False, None = pas dit -> dernière, sens sûr), "demande" (geste suivi)} ; None sinon.
    approche: Optional[dict] = None
    lance: bool = False               # bug joué (I1b) : annoncé, puis sa séquence est partie ; geste composé : faux tant qu'il attend l'arrêt (L4b)


class Selecteur:
    def __init__(self, reglages, pools: Dict[str, list], deplacements: Dict[str, dict],
                 graine: Optional[int] = None):
        self.r = reglages
        # Générateur du sélecteur (lot S1) : il tire la durée de silence de chaque reprise.
        # SEMÉ par le node (graine journalisée au démarrage) : une séance se rejoue à
        # l'identique, et un test grave la durée tirée.
        self.graine = graine
        self.hasard = random.Random(graine)
        self.pools = pools
        self.deplacements = deplacements
        self.offres = Offres()
        self.pistes = Pistes(reglages.get("pistes.perte_s"), reglages.get("pistes.nouvelle_apres_s"),
                             reglages.get("pistes.confiance_min"))
        self.pulsions = Pulsions(reglages)
        self.sorties: List[tuple] = []
        # Tableau des objets (scene/objets, lot O1, 18/11) : le sélecteur le LIT (distance,
        # côté, azimut, atteignable), il n'en calcule rien — plus de pose ni de carte ici.
        # PÉRIMÉ après tableau_objets.PEREMPTION_S sans republication (revue O1, 19/11 : le
        # regard d'une lubie restait sur l'azimut d'un tableau figé) : lu via tableau(now).
        self.tableau_recu = None               # dernier Tableau reçu (peut être périmé)
        self._tableau_t: Optional[float] = None
        self.route_state: Optional[str] = None
        self._t_go: Optional[float] = None        # dernier « go » parti, tant que route_state n'a pas changé depuis
        self._t_stop: Optional[float] = None      # dernier « stop » parti, tant qu'aucun « go » ne l'a suivi
        self._cause_lue = False         # première route_state_cause lue ?
        self._muet_relu: Optional[Dates] = None     # c'était « muet » : l'état de la route dira si elle est encore coupée
        self._go_lu = None              # (Dates, source, lu à) du dernier « go » de David relayé, tant que rien ne l'arrête
        self.manoeuvre = Manoeuvre()
        self.ordres = Ordres()                    # les déplacements partis au régisseur : rien ne roule sans suivi
        self.animation_state = ""
        self._sa_sequence: Optional[str] = None   # T110 : la séquence qu'IL a lancée, tant qu'animation_state la dit
        self.joues: Dict[str, float] = {}      # séquence -> dernier t joué (rotation)
        self.en_cours: Optional[Engagement] = None
        self.courante = (RIEN, None)           # (action, cible) affichée
        self.pourquoi_courant = "il vient d'arriver : rien ne se passe encore"
        self.t_derniere_decision: Optional[float] = None
        self.derniers: Dict[str, float] = {}   # catégorie réfractaire -> t
        self.derniere_spontanee: Optional[float] = None
        self.leader: Optional[str] = None
        self.leader_depuis = 0.0
        # Verrou d'arrêt de DAVID SEUL (lot S1), à trois GENRES (R3, 25-26/11) : None (pas de
        # verrou) | VERROU_CONSOLE (STOP de la console : levé par un GO console SEUL) |
        # VERROU_ROUTE (Route OFF : levé quand la route revient à « on », ou par un GO console) |
        # VERROU_VOIX (mot d'arrêt : levé par un go de David en tour humain ou un GO console ;
        # dit sous une Route OFF, il prend sa place, T276).
        self.verrou: Optional[str] = None
        self._route_vue_off = False                # Route OFF : l'état « off », ou l'ordre « on », vu depuis le verrou ?
        self._david_a_coupe = False    # la coupure de David, même sous un autre verrou (T276) ; levée avec elle, ou par un go
        self._ordre_route: Optional[str] = None    # dernier ordre lu sur `route` (T261), None = aucun
        self._dernier_ordre: Optional[tuple] = None  # (cmd, cible, t) : rebond des ordres console ACCEPTÉS
        # « reviens » a posé un arrêt d'origine « david » (son stop d'annulation) : tant que son go
        # n'est pas parti, il faudra le lever d'un go de David (3e relecture, m2).
        self._arret_reviens = False
        # Séance du régisseur (rehearsal/state, règle R2) : hors séance — ou état inconnu —
        # Didier ne prend AUCUNE initiative de mouvement (lubie, approche, reprise d'un arrêt
        # qu'il n'a pas posé).
        self.en_seance = False
        # LA reprise (lot S1) : {"t", "silence_depuis", "delai", "pourquoi", "cible",
        # "apres_geste", "ordre"} — Didier s'est arrêté de lui-même et repartira seul
        # (_reprise_due) ; `ordre` : le geste de David suspendu par son arrêt (règle R4), ré-émis
        # à la place du « go ».
        self.reprise: Optional[dict] = None
        # Une approche PAR ÉTAPES l'a mené loin de sa route (relecture Fable T115, point 3, décision
        # prudence roues) : aucune reprise automatique (ni après la suite, arrivée ou abandon, ni après
        # un arrêt de lui-même ou un geste qui suit) tant que la route n'est pas revenue à « on » —
        # c'est David qui le relance. Posé au départ de la suite, levé par sur_route_state.
        self.loin_de_sa_route = False
        self.presence_t: Optional[float] = None
        self.suivi = suivi.Lecture()               # follow_state : « Suis-moi » (T232)
        self.ordre: Optional[dict] = None          # {"action", "cible", "cmd"} : ordre de la console, part au tick (R6)
        self.ignores: Dict[str, float] = {}        # cible -> t de fin
        self.joue_avec: Optional[dict] = None      # {"cible", "fin"}
        self.plus_lent_fin: Optional[float] = None
        self.piste_regardee: Optional[str] = None
        # Regard demandé qui attend la fin de la séquence que le sélecteur vient de couper (S4-b).
        self._attente_regard = regard.Attente()
        self.reaction_due: List[dict] = []         # [{"cible", "kind", "t"}] : offres nées sans réponse
        # État du corps (lot S2a) : faits que seul le sélecteur rassemble. `corps_sur` : dernier
        # corps_sur/etat LISIBLE (None = jamais reçu) ; `seance_connue` : rehearsal/state lu
        # (sinon l'état du corps est INCONNU, jamais deviné) ; `arret_vocal` : son badge.
        self.corps_sur: Optional[corps_etat.CorpsSur] = None
        self.retenue = retenue.Retenue()                # T90-a : refus d'emblée, « coincé » après 10 s
        self.seance_connue = False
        self.arret_vocal = False
        self.dit_a: Optional[float] = None              # heure où David a dit son dernier ordre de bouger (T207)
        self._stop_lu = Dates()     # dernier « stop » de David lu ailleurs qu'à la console : dit à la bouche, ou « muet »
        self._t_halte_tardive: Optional[float] = None   # halte abandonnée, arrivée quand même : son issue, l'état attendu
        self.bugs = bug.Bugs(reglages)                  # I1b : son inventaire est posé par le node
        self.gestes = geste.Gestes(reglages)            # L2b : ses références sont posées par le node
        self.impro = Impro(self)
        self.sur_impro, self.sur_e_stop = self.impro.sur_commande, self.impro.sur_e_stop    # entrées du node
        # Le dernier geste (spec-S2 §2) : {"demande", "etat", "raison", "parcouru_m", "t"} — dit
        # pendant corps_etat.GESTE_MEMOIRE_S après son issue.
        self.geste_corps: Optional[dict] = None
        self._corps_cle: Optional[tuple] = None        # clé du dernier corps/etat publié
        self._corps_t: Optional[float] = None          # et son instant
        self._corps_marche_cause: Optional[tuple] = None   # dernière (marche, cause) journalisée
        self._t_prec: Optional[float] = None
        self._now = 0.0
        self._decision_tick: Optional[Decision] = None
        self.arbre = arbre.construire(self)

    # ================================================================ sorties
    def _journal(self, type_: str, pourquoi: str, **payload) -> None:
        payload["pourquoi"] = pourquoi
        self.sorties.append(("journal", type_, payload))

    def intention(self, now: float) -> dict:
        """État courant pour jeu/intention (republié par le node toutes les 0,5 s)."""
        action, cible = self.courante
        fin = self.en_cours.fin_prevue if self.en_cours else None
        out = {"action": action, "cible": cible, "pourquoi": self.bugs.pourquoi(self.pourquoi_courant, self.verrou_david),
               "t_ms": int(now * 1000), "fin_prevue_ms": int(fin * 1000) if fin else None,
               "reste_ms": int(max(0.0, fin - now) * 1000) if fin else None,
               "verrou": self.verrou_david, "jauges": self.pulsions.jauges()}
        if self.reprise is not None:
            out["proposition"] = "repartir ?"
        return out

    def _publier_intention(self, now: float) -> None:
        self.sorties.append(("intention", self.intention(now)))

    def vider_sorties(self) -> List[tuple]:
        out, self.sorties = self.sorties, []
        return [(s[0], dater(s[1], self.dit_a)) if s[0] == "chat_move" else s for s in out]

    # ================================================================ prédicats de l'arbre
    @property
    def verrou_david(self) -> bool:
        return self.verrou is not None

    def verrouille(self) -> bool:
        return self.verrou_david

    def superviseur_absent(self) -> bool:
        if self.r.get("superviseur.mode") != "exigeant":
            return False
        return self.presence_t is None or self._now - self.presence_t > self.r.get("superviseur.silence_max_s")

    def engagee(self) -> bool:
        return self.en_cours is not None

    # ================================================================ entrées
    def sur_person_box(self, azimut: float, hauteur: float, confiance: float, now: float) -> None:
        nee = self.pistes.update(azimut, hauteur, confiance, now)
        if nee is None:
            return
        self.offres.naitre(Offre("personne", nee, self.r.get("offres.valeur.personne"), now,
                                 self.r.get("offres.ttl_s")))
        self.pulsions.sur_piste_nee()
        self.reaction_due.append({"cible": nee, "kind": "personne", "t": now})
        self._journal("naissance_piste", f"une nouvelle personne apparaît ({nee})",
                      piste=nee, azimut=round(azimut, 2), hauteur=round(hauteur, 2))

    def sur_poi_event(self, payload, now: float) -> None:
        if not isinstance(payload, dict) or payload.get("event") != "enter" or not payload.get("poi"):
            return
        poi = str(payload["poi"])
        self.offres.naitre(Offre("objet", poi, self.r.get("offres.valeur.objet"), now, self.r.get("offres.ttl_s")))
        self.pulsions.sur_poi()
        self.reaction_due.append({"cible": poi, "kind": "objet", "t": now})
        self._journal("offre", f"il passe près de « {poi} » (lubie +{num(self.r.get('pulsions.lubie.par_poi'))})",
                      kind="objet", piste=poi)

    def sur_chat_move_bouche(self, valeur, now: float, dates: Dates = Dates()) -> None:
        """La bouche (rehearsal/chat_move), lue par son ORIGINE (lot S1, relais.lire) :
        stop / go / pause relayés à la réception (relayer_stop, relayer_go, pause_regard) ;
        un geste d'origine « david » est un ORDRE, exécuté tout de suite (_ordre_bouche) ;
        une proposition de geste (« didier ») n'est pas retenue en S1 (aucun producteur :
        la bouche ne décide aucun mouvement, §8 bis) — le chat le sait.
        Lot S2a : toute demande lue « david » a sa réponse (`valeur` telle quelle : la bouche
        apparie par égalité) ; cf. docstring de module, RÉPONSE À TOUTE DEMANDE DE DAVID."""
        demande, origine = lire(valeur)
        if origine == DAVID:
            # Règle de la 3e relecture : TOUTE action de David efface l'ordre suspendu, acceptée
            # ou refusée — donc ici, avant le moindre refus (hors d'atteinte, verrou, superviseur).
            self._oublier_suspendu("David demande autre chose à Didier")
            self.bugs.ordre(now)
            self.dit_a = dates.dit if demande != STOP else self.dit_a       # T207 : relais.dater
        if demande == STOP:
            self.relayer_stop(origine, "bouche", now, dates.emis)
            if origine == DAVID:
                self._stop_lu = self._stop_lu.dernier(dates)
                self._repondre(valeur, "accepted")      # APRÈS le stop : il n'attend jamais
            return
        if demande == PAUSE and origine is None:
            # Une pause contient un arrêt : d'origine inconnue, c'est un stop (lu « david »,
            # comme le stop d'origine inconnue — sens sûr).
            self.relayer_stop(DAVID, "bouche", now)
            self._repondre(valeur, "accepted")
            return
        if demande == GO and origine is None:
            self._journal("refus", f"« go » d'origine inconnue ({valeur!r}) : ignoré", source="bouche")
            return
        if origine == DAVID and demande != PAUSE and dates.avant(self._stop_lu):
            self._repondre(valeur, "dropped", "arrete", verrou=self.verrou or VERROU_VOIX)
            self._journal("refus", f"{phrases.demande(demande)} — dit avant la coupure, lu après : ignoré", source="bouche")
            return
        if demande == GO:
            if origine == DAVID and self._corps_verrouille():
                self._refus_corps_sur(valeur, "« go »")
                return
            genre = self.relayer_go(origine, "bouche", now, dates)
            if origine == DAVID:
                if genre is None:
                    self._repondre(valeur, "accepted")
                elif genre == SANS_SUPERVISEUR:
                    self._repondre(valeur, "dropped", SANS_SUPERVISEUR)
                else:
                    self._repondre(valeur, "dropped", "arrete", verrou=genre)
            return
        if demande == PAUSE:
            self._pause(valeur, origine, now)
            return
        if not isinstance(demande, dict) or demande.get("cmd") not in COMMANDES_REGISSEUR:
            self._journal("refus", f"demande de mouvement incompréhensible ({valeur!r})", source="bouche")
            return
        if origine != DAVID:
            # La réponse « dropped » va au chat : Didier ne doit jamais affirmer ce geste.
            self.sorties.append(("chat_move_reply", reponse_bouche(demande, "dropped", "pas_retenu")))
            self._journal("refus", f"proposition de geste ({phrases.demande(demande)}, origine {origine!r}) : "
                          "non retenue — la bouche ne décide aucun mouvement", source="bouche",
                          demande=demande, code="pas_retenu", origine=origine)
            return
        code = self.retenue.refus(self.corps_sur, demande, now, self.tableau(now))
        if code is not None:
            self._refus_corps_sur(demande, phrases.demande(demande), geste=True, now=now, code=code)
            return
        if self._hors_atteinte(demande, now):
            return
        self._ordre_bouche(demande, now, repondre=True)

    def _pause(self, valeur, origine: str, now: float) -> None:
        """« Regarde » de la bouche (lot S4-b, étude S4 §6 ; règles dans didier_jeu.regard) : le sélecteur est le
        SEUL auteur du regard demandé et répond comme pour les roues (David : « accepted », ou « dropped » +
        raison). Objet hors de la course du cou : le corps pivote (_pause_pivot, T95). Sa séquence (ennui, accueil ;
        T110 : même pas encore dite, ou finie pour lui) est coupée, le regard attend sa fin ; une séquence de
        spectacle refuse (« sequence ») ; « regarde-moi » : piste vue, sinon partenaire du tableau (sim, T131),
        sinon « personne_absente ». Sinon : pause_regard (regard, arrêt sans verrou, reprise)."""
        champs = valeur if isinstance(valeur, dict) else {}
        self._attente_regard.oublier()          # un regard plus ancien, encore en attente, est périmé
        c = regard.cible(champs.get(PAUSE_OBJET), champs.get(PAUSE_COTE), self.tableau(now),
                         self.pistes.courante(now), self.r)
        if c.non_situe is not None:
            self._journal("pause_regard", f"« regarde » vers « {c.non_situe} » : objet non situé dans le tableau "
                          "→ il regarde devant", objet=c.non_situe)
        if c.objet is not None:
            self._pause_pivot(valeur, origine, c.objet, c.angle_deg, now)
            return
        code = c.code
        tete = regard.tete(self.animation_state, self._sa_sequence) if code is None else None
        if tete == regard.OCCUPEE:
            code = "sequence"
        if code is not None:
            if origine == DAVID:
                self._repondre(valeur, "dropped", code)
            self._journal("refus", f"« regarde » refusé ({code})", source="bouche", demande=valeur, code=code)
            return
        if tete == regard.COUPER:
            if self.en_cours is None or not self.en_cours.lance:   # un bug joué : coupé par _annuler
                self.sorties.append(("animation", False))
            if self.en_cours is not None and self.en_cours.candidat.action in SEQUENCES:   # T110
                self._annuler(now, f"« regarde » : il coupe sa séquence « {self._sa_sequence} » pour regarder")
            self._attente_regard.armer(now)
        if c.piste is not None:
            self.piste_regardee = c.piste
        self.pause_regard(origine, now, regard.look(c.angle_deg,
                                                    int(self.r.get("durees_s.regarder") * 1000)))
        if origine == DAVID:
            # Toujours tenue : en marche il s'arrête pour regarder, déjà arrêté il regarde.
            self._repondre(valeur, "accepted")

    def _pause_pivot(self, valeur, origine: str, o, angle: float, now: float) -> None:
        """T95 : l'objet nommé est hors de la course du cou — le corps pivote pour lui faire face.
        Un ORDRE de David comme un geste de la bouche : mêmes refus d'emblée (corps sûr T90-a,
        verrou, superviseur), même engagement, même reprise à sa fin ; la réponse porte le geste
        (la bouche suit sa fin), la demande porte le numéro de la pause (T105). D'une autre
        origine que « david » : rien ne bouge."""
        if origine != DAVID:
            self._journal("refus", f"« regarde » vers « {o.nom} » derrière lui, d'origine {origine!r} : "
                          "pas de pivot (seul un ordre de David fait pivoter)", source="bouche", demande=valeur)
            return
        pivot = dict(commande(self.deplacements, "tourner_vers", objet=o.nom, id=o.id), origine=DAVID)
        if isinstance(valeur, dict) and CHAT_MOVE_NUMERO in valeur:
            pivot[CHAT_MOVE_NUMERO] = valeur[CHAT_MOVE_NUMERO]
        code, verrou = self.retenue.refus(self.corps_sur, pivot, now), {}
        if code is None and self.verrou_david:
            code, verrou = "arrete", {"verrou": self.verrou}
        elif code is None and self.superviseur_absent():
            code = "sans_superviseur"
        if code is not None:
            self._repondre(valeur, "dropped", code, **verrou)
            self._journal("refus", f"« regarde » vers « {o.nom} » ({angle:g}°, hors de la course du cou) : "
                          f"il faudrait pivoter, mais non ({code})", source="bouche", demande=valeur, code=code)
            return
        self._repondre(valeur, "accepted", geste=pivot)
        self._journal("pause_regard", f"« regarde » vers « {o.nom} » ({angle:g}°) : hors de la course du cou → "
                      "il pivote pour lui faire face", objet=o.nom, angle_deg=angle, demande=pivot)
        self._ordre_bouche(pivot, now)

    def _regard_du(self, now: float, fini: bool) -> None:
        """Le regard retenu part : séquence coupée finie, ou après regard.attente_sequence_s."""
        look = self._attente_regard.due(now, fini, self.r.get("regard.attente_sequence_s"))
        if look is None:
            return
        if not fini:
            self._journal("pause_regard", f"la séquence coupée joue encore ({self.animation_state}) : le regard "
                          "part quand même", sequence=self.animation_state)
        self.sorties.append(("look", look))

    def _repondre(self, demande, effet: str, code=None, **extra) -> None:
        """Réponse du sélecteur à une demande de la bouche (rehearsal/chat_move_reply)."""
        self.sorties.append(("chat_move_reply", reponse_bouche(demande, effet, code, **extra)))

    def _corps_verrouille(self) -> bool:
        """Corps sûr VERROUILLÉ ou pas encore armé : rien ne bougera (S2a). Jamais reçu : rien."""
        return self.corps_sur is not None and self.corps_sur.verrouille

    def _refus_corps_sur(self, demande, quoi: str, geste=False, now=0.0, code=retenue.VERROUILLE) -> None:
        """Go ou geste de David que le corps sûr ne laisserait pas faire : dit au chat (T90-a)."""
        self._repondre(demande, "dropped", code)
        if geste:
            self._noter_geste(demande, corps_etat.GESTE_REFUSE, code, 0.0, now)
        self._journal("refus", f"David voulait {quoi}, mais non : {retenue.pourquoi(self.corps_sur, code)}",
                      source="bouche", demande=demande, code=code)

    def _ordre_bouche(self, demande: dict, now: float, t_ordre: Optional[float] = None,
                      repondre: bool = False) -> None:
        """Un geste demandé par David à la bouche (tour humain ou continuation de SA tâche) :
        un ORDRE (lot S1, étude assainissement règle 1). Il part TOUT DE SUITE, sans score ni
        hystérésis, et n'est refusé que sous le verrou de David ou sans superviseur (l'objet
        hors d'atteinte est déjà refusé par _hors_atteinte, la sécurité par le régisseur).
        L'action engagée cède (un ordre passe devant) ; un ordre macro de la console en
        attente aussi (le plus récent de David gagne). Fatigue et réfractaire « deplacement »
        sont COMPTÉS (ses propres envies attendront) et rendus si le régisseur refuse.
        `repondre` (lot S2a) : la demande vient de la bouche à l'instant — « accepted » part AVANT
        la transmission (cf. docstring de module) ; une ré-émission R4 n'a personne à qui répondre."""
        code = texte = None
        if self.verrou_david:
            code, texte = "arrete", "il est arrêté jusqu'au go de David"
        elif self.superviseur_absent():
            code, texte = "sans_superviseur", "personne ne surveille (page fermée)"
        if code is not None:
            self._repondre(demande, "dropped", code, **({"verrou": self.verrou} if code == "arrete" else {}))
            self._noter_geste(demande, corps_etat.GESTE_REFUSE, code, 0.0, now)
            self._journal("refus", f"David voulait {phrases.demande(demande)}, mais non : {texte}",
                          source="bouche", demande=demande, code=code)
            return
        mode = approche.deja_la(demande, self.tableau(now)) if repondre else None
        if mode is not None:   # S4-f (C2) : déjà là, dit tel quel ; transmis quand même (arrivée à 0 m, _executer)
            self._repondre(demande, CHAT_MOVE_REPLY_DEJA_LA, distance_m=self.tableau(now).par_id(demande["id"]).distance_m,
                           pivot=mode == "pivot")
        elif repondre:
            loin = self._objet_par_etapes(demande, now)
            self._repondre(demande, "accepted", **({} if loin is None else
                                                   {"par_etapes": True, "distance_m": loin.distance_m}))
        c = Candidat("bouche", demande.get("objet") or demande.get("cmd"), None, None, {"demande": demande})
        self.ordre = None
        self._oublier_suspendu("David donne un nouvel ordre")
        self._executer_ordre(c, now, f"David : {phrases.demande(demande)} → il y va tout de suite",
                             f"David demande : {phrases.demande(demande)}", t_ordre=t_ordre, source="bouche",
                             demande=demande)

    def _executer_ordre(self, c: Candidat, now: float, pourquoi: str, annulation: str,
                        t_ordre: Optional[float] = None, **journal) -> None:
        """Un ORDRE de David part (geste de la bouche, ordre de la console au tick) : il passe devant toute
        initiative — l'action engagée cède — sans score, sans hystérésis ni écart minimal entre décisions (règle
        R6, fumée du 26/11 : « va_la p1 » mort de vieillesse derrière une expression spontanée). Fatigue et
        réfractaire « deplacement » sont COMPTÉS (ses propres envies attendront) et rendus si le régisseur refuse."""
        if self.en_cours is not None:
            self._annuler(now, annulation)
            self.rafraichir_corps(now)   # T109 : l'abandon dit à corps/etat AVANT le geste neuf, qui l'effacerait
        if c.deplacement and self.reprise is not None and self.reprise["apres_geste"]:
            # Relecture Fable de S4-b (C1) : la reprise d'un geste FINI ne survit pas à un nouvel
            # ordre de déplacement (« va là banc ») — à son arrivée, le « go » d'origine
            # « didier » partait aussitôt et lui faisait quitter le banc. Une reprise de la
            # bouche se ré-arme à la fin du nouveau geste (_finir) ; celle de la console non.
            self._desarmer_reprise("David donne un nouvel ordre de déplacement")
        self.leader = None
        avant = {cat: self.derniers.get(cat) for cat in c.categories}
        self._executer(c, now, DAVID)
        if c.deplacement:
            self.en_cours.t_ordre = now if t_ordre is None else t_ordre
            self.en_cours.derniers_avant = avant      # rendus si le régisseur refuse
            self.pulsions.sur_action(True)
            for cat in c.categories:
                self.derniers[cat] = now
        self.courante = (c.action, c.cible)
        self.pourquoi_courant = pourquoi
        self._journal("ordre", pourquoi, origine=DAVID, action=c.action, cible=c.cible, **journal)
        self._publier_intention(now)

    def _hors_atteinte(self, demande: dict, now: float, par_etapes_permis: bool = True) -> bool:
        """aller_voir / tour_de de la bouche vers un objet du tableau (désigné par son `id`) qui
        n'est pas `atteignable` : refusé tout de suite, distance et côté dits au chat (séance du
        15/11 21:29). La règle (≤ 10 m, position sûre) est calculée par l'écrivain du tableau,
        à un seul endroit (lot O1) : ici on LIT le drapeau. Objet absent du tableau : la régie
        juge (« unknown »). Remplace le refus « > 10 m » du 15/11 (geste.distance_max_chat_m).
        S4-d suite : un « aller voir » vers un objet `par_etapes` passe (approche par étapes),
        sauf `par_etapes_permis` False — la ré-émission R4, qui ne lance jamais une suite seule."""
        if demande.get("cmd") not in ("aller_voir", "tour_de"):
            return False
        o = self.tableau(now).par_id(demande.get("id"))
        if o is None or o.atteignable:
            return False
        if par_etapes_permis and self._objet_par_etapes(demande, now) is not None:
            return False
        code = "hors_atteinte" if o.ici else "pas_ici"
        self.sorties.append(("chat_move_reply", reponse_bouche(demande, "dropped", code, distance_m=o.distance_m,
                                                               cote=o.cote)))
        self._noter_geste(demande, corps_etat.GESTE_REFUSE, code, 0.0, now)
        ou = tableau_objets.ou_dit(o) or "on ne sait pas où"
        self._journal("refus", f"il voulait {phrases.demande(demande)}, mais non : « {o.nom} » est {ou}, "
                      f"hors d'atteinte", source="bouche", demande=demande, code=code, id=o.id)
        return True

    def _objet_par_etapes(self, demande, now: float):
        """L'objet d'un « aller voir » (par son `id`) connu AU-DELÀ de la portée, position sûre
        (`par_etapes`, écrit par l'écrivain du tableau), ou None."""
        if not isinstance(demande, dict) or demande.get("cmd") != "aller_voir":
            return None
        o = self.tableau(now).par_id(demande.get("id"))
        return o if o is not None and o.par_etapes else None

    def sur_console(self, payload, now: float, dates: Dates = Dates()) -> None:
        if not isinstance(payload, dict):
            self._journal("refus", f"ordre de la console illisible ({payload!r})", source="console")
            return
        if payload.get("presence") is True:
            self.presence_t = now
        cmd = payload.get("cmd")
        if cmd is None:
            return
        if cmd not in CONSOLE_CMDS:
            self._journal("refus", f"ordre de la console inconnu ({cmd!r})", source="console")
            return
        cible = payload.get("cible")
        cible = str(cible) if isinstance(cible, (str, int)) and str(cible) else None
        if cmd in ORDRES_CONSOLE_QUI_BOUGENT:
            if dates.avant(self._stop_lu):
                self._journal("refus", f"David : {cmd} — arrivé avant son « stop », lu après : ignoré",
                              source="console", cmd=cmd)      # deux topics, lus dans le désordre (T207)
                return
            self.dit_a = dates.dit
        self._oublier_suspendu("David donne un nouvel ordre")   # n'importe lequel (seconde relecture)
        self.bugs.ordre(now)
        if cmd == STOP:
            self.relayer_stop(DAVID, "console", now, dates.emis)
        elif cmd == GO:
            self.relayer_go(DAVID, "console", now, dates)
        elif cmd == "ignore":
            self._ignorer(cible, now)
        elif cmd == "plus_lent":
            self.plus_lent_fin = now + self.r.get("console.plus_lent_s")
            self._journal("console", f"David : plus lent → il agit {self.r.get('console.plus_lent_facteur'):g} fois "
                          f"moins souvent pendant {self.r.get('console.plus_lent_s'):g} s", cmd=cmd)
        elif cmd == "reviens":
            self.joue_avec = None
            self._ordre({"action": "repartir", "cible": None, "cmd": cmd}, now, "David : reviens → rejoindre la route")
        elif cmd == "joue_avec":
            piste = cible or self._piste_regardee(now)
            if piste is None:
                self._journal("refus", "David : joue avec lui — mais il ne voit personne", source="console", cmd=cmd)
                return
            self.joue_avec = {"cible": piste, "fin": now + self.r.get("console.joue_avec_s")}
            self._journal("console", f"David : joue avec {piste} → il s'occupe d'elle pendant "
                          f"{self.r.get('console.joue_avec_s'):g} s", cmd=cmd, cible=piste)
        elif cmd == "va_la":
            self._va_la(cible, now)

    def sur_tableau(self, tableau, now: float) -> None:
        """scene/objets décodé (theatre_contrats.objets.Tableau), reçu à `now`."""
        if self._tableau_t is None and self.tableau_recu is not None:
            self._journal("tableau", f"tableau des objets revenu ({len(tableau.objets)} objet(s))")
        self.tableau_recu = tableau
        self._tableau_t = now

    def tableau(self, now: float):
        """Le tableau des objets À LIRE à `now` : le dernier reçu s'il a moins de
        tableau_objets.PEREMPTION_S (même valeur que la bouche, la réflexion et la régie), sinon
        le tableau VIDE — aucun objet, aucun azimut : pas de regard ni de « va là » sur une
        donnée figée. Le passage au périmé est journalisé une fois."""
        if self._tableau_t is not None and now - self._tableau_t > tableau_objets.PEREMPTION_S:
            self._tableau_t = None
            self._journal("tableau", f"tableau des objets muet depuis plus de "
                          f"{tableau_objets.PEREMPTION_S:g} s : objets oubliés")
        return self.tableau_recu if self._tableau_t is not None else tableau_objets.VIDE

    def sur_route_state(self, etat, now: float) -> None:
        if etat == "on" and self.route_state != "on":
            # La route repart (Route ON de David, ou relance) : l'ordre suspendu tombe. (Le « off »
            # qui suit l'annulation d'une manœuvre par un stop de Didier n'est PAS une action de
            # David — l'effacer là rendrait R4 inopérant ; la Route OFF de David arrive par sa
            # cause, sur_route_cause.)
            self._oublier_suspendu("la route repart")
            if self.loin_de_sa_route:
                self.loin_de_sa_route = False
                self._journal("approche", "la route repart : il peut de nouveau reprendre de lui-même")
            if self.reprise is not None and self.reprise["halte"]:      # T259 ; un « stop », lui, tient encore la vitesse à 0
                self._desarmer_reprise("la route repart")
        if etat != self.route_state:
            self._t_go = None
        self.bugs.route(self.route_state, etat)
        self.route_state = etat
        self._coupee_a_la_naissance(now)
        e = self.en_cours
        sien = etat == "goto" and self.ordres.goto(e)       # sinon c'est l'ordre qu'il remplace qui roule
        if e is not None and etat == "goto":
            e.accuse = e.accuse or sien
            self._pivot_parti(e)       # le pivot d'une lubie roule : accusé, comme un déplacement
        if etat == "off":
            self._route_vue_off = True
        self._lever_verrou_route()
        if etat == "arrived":
            self._rendre_halte(now)
        self.manoeuvre.etat(etat, e)
        self._manoeuvre_morte(now)

    def _lever_verrou_route(self) -> None:
        """La route revient à « on » APRÈS avoir été vue « off », ou après l'ordre « on » (route_driver publie la
        cause avant l'état : l'ancien « on » latché ne lève rien) : David l'a relancée. Jamais si son dernier ordre
        lu est « off » : ce « on » est alors en retard sur lui (T261)."""
        if self.route_state != "on" or not self._route_vue_off or self._ordre_route == "off":
            return
        self._david_a_coupe = False
        if self.verrou == VERROU_ROUTE:
            self.verrou = None
            self._journal("verrou", "David a remis la route → verrou de la route levé", genre=VERROU_ROUTE)

    def sur_parole(self, texte, now: float) -> None:
        """Une parole ENTENDUE (chat_transcript, rôle david : ce que Didier a
        compris, de David ou du public). Arrêté par lui-même, Didier attend D s
        de SILENCE : le compteur repart de zéro (David, 02/11), le tirage reste."""
        self.bugs.parole(now)
        if self.reprise is None:
            return
        self.reprise["silence_depuis"] = now
        self._journal("parole", f"on lui parle → il attend encore {phrases.s(self.reprise['delai'])} de "
                      "silence avant de repartir", texte=str(texte)[:80])

    def sur_chat_state(self, etat, now: float) -> None:
        """chat_state (latché, chat_node) : listening | thinking | speaking | off (bugs joués, I1b)."""
        self.bugs.chat_state = etat if isinstance(etat, str) else None

    def sur_route_cause(self, cause, now: float, dates: Dates = Dates()) -> None:
        """route_state_cause (latché, régisseur) : « cmd » = David a coupé la
        route — verrou « route » (R3, seconde relecture du 26/11 : route_driver publie
        la cause à chaque `off` et RIEN au `on`, un verrou « console » restait donc
        posé après OFF/ON), levé quand la route revient à « on » ; un STOP console
        posé avant garde le sien. Reprise désarmée, lubie en attente annulée (revue
        A1, bloquant 3). « boot » : route_driver renaît, le geste qu'il roulait est mort avec
        lui (_manoeuvre_morte, T160) ; hors manœuvre, rien. « muet » : le pilote a coupé faute de régisseur (T274) ; un « stop » de David,
        sinon un geste ou une reprise le feraient repartir seul. La première lue est latchée d'avant sa naissance, un
        go a pu suivre : elle ne vaut que si la route est encore éteinte (_coupee_a_la_naissance)."""
        self.manoeuvre.cause(cause)
        self._manoeuvre_morte(now)
        relue, self._cause_lue = not self._cause_lue, True
        self._muet_relu = (dates, now) if cause == "muet" and relue else None
        self._coupee_a_la_naissance(now)
        if cause == "muet" and not relue:
            self._coupee(now, dates)
        if cause == "cmd":
            self._route_coupee(now)

    def _coupee(self, now: float, dates: Dates) -> None:
        """La coupure du pilote, un « stop » de David. Son go dit après elle, mais lu avant (deux topics) : redit
        derrière elle, dans l'ordre où tout est arrivé ; un seul go suffit."""
        go, self._stop_lu = self._go_lu, self._stop_lu.dernier(dates)     # un « stop » dit depuis compte toujours
        self._journal("verrou", "le régisseur s'est tu, la route est coupée → comme un « stop » de David")
        self.relayer_stop(DAVID, "pilote", now, dates.emis)
        if (go is not None and now - go[2] <= CROISE_MAX_S and None not in (go[0].arrive, dates.arrive)
                and not go[0].avant(dates)):
            self.dit_a = go[0].dit
            self.relayer_go(DAVID, go[1], now, go[0])

    def _coupee_a_la_naissance(self, now: float) -> None:
        """« muet » relu à sa naissance : la route encore « off » dit qu'aucun go ne l'a suivi."""
        if self._muet_relu is None or self.route_state in (None, "on"):
            return      # « on » : relancée, ou l'état d'avant la coupure, dont l'« off » arrive
        (dates, lu), self._muet_relu = self._muet_relu, None
        if self.route_state == "off" and now - lu <= CROISE_MAX_S:      # plus tard, c'est un autre « off »
            self._coupee(now, dates)

    def _route_coupee(self, now: float) -> None:
        """David a coupé la route : par sa cause ou par l'ordre lui-même, le premier lu."""
        self.bugs.ordre(now)        # coupe tout bug, même sous un verrou déjà posé
        self._go_lu = None
        # (L'ordre suspendu tombe avec la reprise, désarmée ci-dessous : Route OFF = action de David.)
        e = self.en_cours
        if e is not None and e.candidat.action == "lubie" and not e.stop_envoye:
            self._annuler(now, "David a coupé la route")
        self._desarmer_reprise("David a coupé la route")
        self.ordre = None
        if not self._david_a_coupe:
            self._david_a_coupe, self._route_vue_off = True, self.route_state == "off"
        if self.verrou is None:
            # Jamais au-dessus d'un verrou déjà posé (voix ou console) : il reste le sien
            # (3e relecture, m3).
            self.verrou = VERROU_ROUTE
            self._journal("verrou", "David a coupé la route → verrou de la route, levé quand il la remet",
                          genre=VERROU_ROUTE)

    def sur_route_off(self, now: float) -> None:
        """L'ordre `route` « off » lui-même, toujours de David (T195 : pilote de route mort, sa cause ne viendra
        pas ; T261 : OFF, ON, OFF rapprochés, l'état et la cause se croisent)."""
        self._ordre_route = "off"
        self._route_coupee(now)

    def sur_route_on(self, now: float) -> None:
        """L'ordre `route` « on » : il ne lève le verrou que si la route roule, sinon son état s'en charge."""
        self._ordre_route = "on"
        self._route_vue_off = True
        self._lever_verrou_route()

    def _manoeuvre_morte(self, now: float) -> None:
        """Pilote de route mort en manœuvre (règle : manoeuvre.py, T160) : le geste est abandonné, et
        aucune reprise, lubie comprise — c'est David qui relance (docs/operations.md)."""
        mort, e = self.manoeuvre.morte(self.route_state), self.en_cours
        if mort is None:
            return
        self.ordres.clore(mort[0])
        # L'ordre accepté pendant que le pilote était mort l'est aussi (T275) : personne ne l'a lu.
        if e is not None and (e is mort[0] or e.accuse) and e.candidat.deplacement and e.candidat.action != "repartir":
            if e.approche is not None:      # distance de l'étape inconnue : ne pas dire « 0 m »
                self._issue_geste(corps_etat.GESTE_ABANDONNE, corps_etat.raison_etape("corps_indisponible"),
                                  e.approche["parcouru"] or None, now)
            self.ordres.clore(e)
            self._issue(e, {"name": e.nom_ordre, "result": "aborted", "reason": "corps_indisponible"}, now)
        self._desarmer_reprise("la route a redémarré en pleine manœuvre")

    def sur_seance(self, etat, now: float) -> None:
        """rehearsal/state (latché, régisseur) : {"seance": "attente"|"en_cours"|"terminee", …}.
        Seule « en_cours » est une séance ; tout le reste (illisible compris) = hors séance
        (règle R2, sens sûr : pas d'initiative). Lot S2a : `arret_vocal` (badge du régisseur)
        est retenu pour l'état du corps ; illisible -> état du corps INCONNU."""
        en = isinstance(etat, dict) and etat.get("seance") == seance.EN_COURS
        self.seance_connue = isinstance(etat, dict) and isinstance(etat.get("seance"), str)
        self.arret_vocal = isinstance(etat, dict) and etat.get("arret_vocal") is True
        if self.seance_connue:      # relancé, il y retrouve le STOP et le curseur de David (T194)
            if not self.bugs.etat_vu and etat.get("arret_david") is True:
                # Un geste dit avant ce STOP ne le lève pas (T207), une Route ON non plus (T276).
                self.verrou = VERROU_CONSOLE if self.verrou == VERROU_CONSOLE else VERROU_VOIX
            self.bugs.etat_regisseur(self.arret_vocal, etat.get("curseur_a_zero") is True, etat.get("arret_david") is True)
        if en != self.en_seance:
            if not en:
                self._oublier_suspendu("la séance est finie")
            self.en_seance = en
            self._journal("seance", "séance lancée : il peut prendre des initiatives" if en else
                          "hors séance : aucune initiative de mouvement (ni lubie, ni approche)", en_seance=en)

    def sur_corps_sur(self, payload, now: float) -> None:
        """corps_sur/etat (latché) : état du corps et refus (S2a, T90-a). Illisible : le précédent reste."""
        lu = corps_etat.lire_corps_sur(payload)
        if lu is None:
            self._journal("corps_sur", f"état du corps sûr illisible ({str(payload)[:80]!r}) : le précédent est gardé")
            return
        if lu.verrouille or (self.corps_sur is not None and self.corps_sur.verrouille):
            self.bugs.corps_verrouille(now)     # publié au changement seul : le calme part aussi de la levée
        self.corps_sur = lu
        self.impro.veiller(now)
        self.retenue.observer(lu, now)

    def sur_goto_result(self, payload, now: float) -> None:
        e = self.en_cours
        nom = payload.get("name") if isinstance(payload, dict) else None
        if e is None or e.nom_ordre is None or nom == e.nom_ordre:
            self.manoeuvre.issue()
        if nom == bug.HALTE["cmd"]:
            # Jamais l'arrivée d'un geste, même parti juste derrière. En retard, déjà abandonnée : la reprise est rendue,
            # sauf si la route roule de nouveau : rien à reprendre, et armée elle interdirait la halte suivante. « on » peut
            # être en retard sur l'issue : jugée quand « arrived » arrive (sur_route_state).
            if payload.get("result") == "arrived" and self.reprise is None:
                self._t_halte_tardive = now
                if self.route_state != "on":
                    self._rendre_halte(now)
            return
        sienne = self.ordres.issue(payload, e)
        if e is None or not e.candidat.deplacement or e.candidat.action == "repartir":
            return
        if not sienne:
            # Issue d'un ordre ANTÉRIEUR (séance du 15/11 21:21) : pas la nôtre ; ou lue avant son accord, gardée jusque-là.
            self._journal("issue_ignoree", f"issue de « {nom} » ignorée : il attend celle de « {e.nom_ordre or 'son ordre'} »",
                          nom=nom, attendu=e.nom_ordre)
            return
        self._issue(e, payload, now)

    def _rendre_halte(self, now: float) -> None:
        if self.reprise is None and self._t_halte_tardive is not None and now - self._t_halte_tardive <= REPRISE_GOTO_MAX_S + EPS:
            self._armer_reprise(now, "sa halte est arrivée en retard", genre=corps_etat.DIDIER_STOP,
                                sienne=not self.bugs.halte_a_la_main, halte=True)
        self._t_halte_tardive = None

    def _issue(self, e: Engagement, payload, now: float) -> None:
        """L'issue de l'étape engagée."""
        resultat = payload.get("result") if isinstance(payload, dict) else None
        if resultat == "arrived" and e.etapes:
            # Il s'est tourné : la personne a pu venir à lui ou partir, David couper la route, la page se fermer.
            if self._superviseur_perdu(now):
                return
            arret = self._refus_deplacement(now, ordre=True)
            refus = arret or self._refus_approche(e.candidat.cible, now)
            if refus is None:
                self._etape_suivante(e, now)
                return
            self._journal("refus", f"tourné vers {e.candidat.cible}, il n'avance pas : {refus}", source="jeu", cible=e.candidat.cible)
            if arret is not None:
                self._annuler(now, arret)        # la reprise est tombée avec le verrou
                return
        # La reprise après le déplacement (le sien ou un geste de la bouche) s'arme dans _finir.
        raison = payload.get("reason") if isinstance(payload, dict) else None
        parcouru = tableau_objets.nombre_fini(payload.get("travelled")) if isinstance(payload, dict) else None
        if e.approche is not None:
            # S4-d suite : ce qu'a fait la suite entière ; une étape arrivée qui n'est pas la
            # dernière (dit par le régisseur, False explicite) -> réévaluation, étape suivante.
            e.approche["parcouru"] += parcouru or 0.0
            if resultat == "arrived" and e.approche["derniere"] is False:
                self._approche_suivante(e, now)
            elif resultat == "arrived" and e.approche["derniere"] is True:
                self._issue_geste(corps_etat.GESTE_ARRIVE, None, e.approche["parcouru"], now)
                self._finir(now, "il est arrivé")
            elif resultat == "arrived":
                # Relecture Fable T115 : « dernière » jamais dite -> abandon, jamais « arrivé ».
                self._abandonner_approche(e, "derniere_inconnue", now, f"étape {e.approche['rang']} arrivée sans "
                                          "que le régisseur dise si c'était la dernière")
            else:
                # Étape abandonnée par la route : raison PRÉFIXÉE, la bouche ferme sa tâche (point 1).
                code = "corps_sur" if self._corps_verrouille() else corps_etat.raison_etape(raison or resultat)
                self._abandonner_approche(e, code, now, f"étape {e.approche['rang']} abandonnée en route "
                                          f"({raison or resultat})")
            return
        if resultat == "arrived":
            self._issue_geste(corps_etat.GESTE_ARRIVE, None, parcouru, now)
        else:
            # Corps sûr verrouillé pendant le geste : c'est LUI la raison (spec-S2 §2, exemple 5).
            self._issue_geste(corps_etat.GESTE_ABANDONNE, "corps_sur" if self._corps_verrouille()
                              else (raison or resultat), parcouru, now)
        self._finir(now, "il est arrivé" if resultat == "arrived" else f"il a renoncé ({raison or resultat})")

    def sur_move_reply(self, payload, now: float) -> None:
        """Réponse du RÉGISSEUR à un geste (rehearsal/chat_move_reply, source
        « director » ; nos propres réponses, source « jeu », reviennent aussi
        sur ce topic : ignorées). Appariée à l'étape EN COURS (égalité de la
        demande) : acceptée -> accusée (pas de faux « sans suite ») ; refusée
        -> l'engagement finit tout de suite, réfractaires et fatigue rendus. Celle d'un ordre qui n'est
        plus l'engagement en cours : _arreter_sans_suivi."""
        if not isinstance(payload, dict) or payload.get("source") != "director":
            return
        if payload.get("demande") == bug.CURSEUR:
            self.bugs.curseur(tableau_objets.nombre_fini(payload.get(CHAT_MOVE_REPLY_VALEUR)), now)
            return
        if payload.get("demande") == bug.HALTE:
            # Un ordre de David efface la halte (Bugs.ordre), pas sa reprise : il roule toujours, elle tombe aussi.
            if payload.get("effect") != "accepted" and (self.bugs.en_halte or (
                    self.route_state == "on" and self.reprise is not None and self.reprise["halte"])):
                raison = payload.get("reason") or payload.get("effect")
                self._halte_sans_effet(f"halte refusée par le régisseur ({raison})", now)
            return
        e, effet, nom = self.en_cours, payload.get("effect"), payload.get("name")
        a_qui, issue = self.ordres.repondu(payload.get("demande"), effet == "accepted", nom)
        if e is not None and e.pivot is not None and payload.get("demande") == e.pivot:
            # Le pivot qui sert d'arrêt à la lubie (S2c) : accepté, il roule ; sinon repli.
            if effet == "accepted":
                self._pivot_parti(e)
            else:
                self._arret_lubie_sans_pivot(e, f"pivot refusé par le régisseur ({effet})", now)
            return
        if e is None or a_qui is not e:
            return
        if effet == "accepted":
            e.accuse = True
            e.nom_ordre = nom if isinstance(nom, str) else None
            e.reste_m = tableau_objets.nombre_fini(payload.get(CHAT_MOVE_REPLY_BORD_DU_CHEMIN))
            if e.approche is not None:
                derniere = payload.get(CHAT_MOVE_REPLY_DERNIERE)
                e.approche["derniere"] = derniere if isinstance(derniere, bool) else None
            if issue is not None:
                self._issue(e, issue, now)
            return
        raison = payload.get("reason")
        if effet == CHAT_MOVE_REPLY_OBSTACLE and self.geste_corps is not None:
            self.geste_corps.update({c: payload.get(c) for c in (CHAT_MOVE_REPLY_OBSTACLE, CHAT_MOVE_REPLY_OBSTACLE_M)})
        arrete = None
        if e.approche is None or e.approche["rang"] <= 1:    # étape suivante : la précédente est arrivée, rien ne roule
            arrete = self._arreter_precedent("ordre refusé", now)
        if e.approche is not None:
            if e.approche["rang"] <= 1:       # T166 : jamais parti, il n'est pas plus loin de sa route qu'avant
                self._rendre_depart(e, now)
            # Étape refusée : la suite, déjà « acceptée » pour la bouche, est ABANDONNÉE (elle a pu rouler).
            self._abandonner_approche(e, corps_etat.raison_etape(effet), now,
                                      f"le régisseur refuse l'étape {e.approche['rang']} ({effet})", arrete)
            return
        self._issue_geste(corps_etat.GESTE_REFUSE, effet if isinstance(effet, str) else None, 0.0, now)
        self._rendre_refractaires(e)
        self._finir(now, f"le régisseur refuse ({effet}{' : ' + raison if raison else ''}) : "
                         "il n'a pas bougé", arrete)

    def sur_animation_state(self, nom, now: float) -> None:
        self.animation_state = nom if isinstance(nom, str) else ""
        self.bugs.observer(self.animation_state, now)
        if self.bugs.a_couper(self.animation_state, now):
            self.sorties.append(("animation", False))
        self._suivre_bug_a_la_main(now)         # tout de suite : il roule peut-être encore
        e = self.en_cours
        if e is not None and e.lance:   # vu, même si un état plus ancien a croisé son lancement ; ou refusé, l'ennui continue
            self._sa_sequence = self.animation_state if self.animation_state in (e.candidat.cible, e.remplacee) else None
            e.remplacee = None
        elif self.gestes.attend is not None:    # rien de lui n'est parti : son ennui a fini, ou c'est la page qui joue
            self._sa_sequence = e.remplacee = None
        elif self.animation_state != self._sa_sequence:   # T110 : finie, ou remplacée (parole, spectacle)
            self._sa_sequence = None
        self._regard_du(now, fini=regard.tete(self.animation_state, None) == regard.LIBRE)
        if e is None or e.candidat.action not in SEQUENCES:
            return
        if self.gestes.attend is not None:
            if self.animation_state:    # elle peut finir avant le tick : il tombe tout de suite (Gestes._chute)
                self._suivre_engagement(now)
            return
        seq = e.candidat.detail.get("sequence")
        if self.animation_state == seq:
            e.anim_vue += 1
            self.gestes.paru(now)
        elif e.anim_vue:
            self._finir(now, f"séquence « {seq} » terminée")

    # ================================================================ relais et ordres
    def relayer_stop(self, origine: str, source: str, now: float, emis: Optional[float] = None) -> None:
        """« stop » : relayé TOUT DE SUITE (premier effet, avant tout journal), sans score,
        quelle que soit son origine — un arrêt n'est jamais refusé. Le déplacement engagé et
        l'ordre en attente tombent (sens sûr : rien ne repart derrière un arrêt). Origine
        « david » : verrou jusqu'à SON go, reprise désarmée (jamais de « go » automatique
        après un stop de David, 31/10). « didier » (§8.1) : la reprise s'arme, hors ce verrou. `emis` : son heure (T207)."""
        tenu = self._attend_un_go(now)      # avant ce stop-ci (T268) : aucune reprise ne s'arme derrière lui
        self.envoyer_stop(origine, now, emis if origine == DAVID else None)
        coupee_plus_bas = self.bugs.a_la_main(now) or (self.en_cours and self.en_cours.lance and self._sa_sequence)
        self.sorties += suites_du_stop(origine, source, bool(self.animation_state) and not coupee_plus_bas)
        if source != bug.ACTION:        # l'arrêt demandé POUR un bug ne le coupe pas
            self.bugs.stop(now, origine == DAVID)
        qui = phrases.qui(origine)
        self.ordre = None
        self.leader = None
        e = self.en_cours
        # R4 : un stop de Didier pendant un ORDRE de David engagé (geste de la bouche ou de la
        # console) le SUSPEND ; un second stop de Didier garde l'ordre déjà suspendu.
        garde = self.reprise.get("ordre") if (origine == DIDIER and self.reprise is not None) else None
        suspendu = None
        if (origine == DIDIER and e is not None and e.origine == DAVID and e.candidat.deplacement
                and e.etape is not None):
            if e.approche is not None:
                # S4-d suite : une suite d'étapes coupée ne reprend JAMAIS seule (ni R4, ni autre).
                self._journal("ordre_suspendu", f"suite d'étapes coupée ({phrases.demande(e.approche['demande'])}"
                              f", étape {e.approche['rang']}) : jamais reprise seule", demande=e.approche["demande"])
            elif e.etape.get("cmd") in GESTES_REJOUABLES:
                suspendu = {"demande": e.etape, "t": e.t_ordre if e.t_ordre is not None else now}
            else:
                self._journal("ordre_suspendu", f"geste relatif non repris ({phrases.demande(e.etape)}) : il ne "
                              "mènerait plus au même endroit", demande=e.etape)
        if e is not None and (e.candidat.deplacement or e.candidat.action == "lubie"):
            self._annuler(now, f"stop de {qui}")
        if origine == DAVID:
            self._go_lu = None
            self._arret_reviens = False        # l'arrêt est désormais le sien
            # Genre (R3) : la console est la plus forte, un mot d'arrêt ne la rabaisse jamais. Il passe devant celui
            # d'une Route OFF (T276) : sinon la Route ON lèverait aussi le « stop », que le régisseur tient encore.
            self.verrou = VERROU_CONSOLE if VERROU_CONSOLE in (source, self.verrou) else VERROU_VOIX
            self._desarmer_reprise("stop de David")
            self._journal("relais_stop", f"David « stop » ({source}) → il s'arrête tout de suite, jusqu'au go "
                          "de David", source=source, origine=origine)
            self.pourquoi_courant = "David « stop » : arrêté jusqu'à son go"
        else:
            reste = " ; David a déjà posé le verrou : il attend son go" if self.verrou_david else (
                " ; loin de sa route après une approche par étapes : il attend le go de David"
                if self.loin_de_sa_route else " ; il attendait déjà un go de David" if tenu else "")
            self._journal("relais_stop", f"Didier « stop » → il s'arrête tout de suite, sans verrou{reste}",
                          source=source, origine=origine)
            if not tenu:
                self._armer_reprise(now, "il s'est arrêté de lui-même", genre=corps_etat.DIDIER_STOP, sienne=source != "bouche")
            if self.reprise is not None and (suspendu or garde) is not None:
                self.reprise["ordre"] = suspendu or garde
                if suspendu is not None:
                    self._journal("ordre_suspendu", f"ordre de David suspendu ({phrases.demande(suspendu['demande'])}) "
                                  ": il le reprendra après le silence", demande=suspendu["demande"])
            self.pourquoi_courant = f"Didier « stop » : arrêté{reste or ', il repartira seul'}"
        self._publier_intention(now)

    def _son_trajet(self) -> bool:
        """Un déplacement de SON initiative est engagé, sa demande à peine partie comprise."""
        e = self.en_cours
        return e is not None and e.origine == DIDIER and e.candidat.deplacement and e.candidat.action != "repartir"

    def _arreter_son_trajet(self, now: float, pourquoi: str) -> None:
        """Stop, et aucune reprise : il reste là jusqu'au go de David."""
        self.envoyer_stop(DIDIER, now)
        self._annuler(now, pourquoi)
        self._desarmer_reprise(pourquoi)

    def pause_regard(self, origine: str, now: float, look: dict) -> None:
        """« Regarde ça » de la bouche (cf. docstring de module) : en marche, « stop » relayé tout de suite SANS
        verrou (ce n'est pas un ordre d'arrêt : il repartira seul), puis la reprise s'arme. Le stop part d'origine
        « didier » (révision R1 du 25/11) : c'est un arrêt que Didier relancera lui-même — d'origine « david »,
        son propre « go » ne le lèverait pas au régisseur. Ce n'est pas un arrêt « de Didier » au sens du
        réfractaire de 120 s : la demande vient d'un humain, comme un geste de la bouche. Dans les trois cas il
        REGARDE, et c'est le corps qui le fait (fumée du 28/11, D4 rouge : le seul `look` venait de la bouche, 3,1
        s plus tard, au gré du LLM) : `look` (calculé par _pause) publié ici, dans le même tick que le stop.
        Depuis S4-b, c'est le seul regard demandé : la bouche n'en publie plus (T100)."""
        if not self._attente_regard.retenir(look, now):
            self.sorties.append(("look", look))
        if self.gestes.attend is not None:
            self._annuler(now, "« regarde » : son geste laisse la place")
        trajet_en_cours = self._son_trajet()    # parti d'un arrêt, il garde sa reprise armée : il n'est pas arrêté
        if not trajet_en_cours and (self.verrou_david or self.reprise is not None or self._attend_un_go(now)):
            self._journal("pause_regard", "« regarde » : il est déjà arrêté → il regarde sans repartir "
                          "de lui-même", arrete=True)
            return
        loin = self.loin_de_sa_route     # point 3 (relecture Fable T115) : il ne repartira pas seul
        if not trajet_en_cours and self.route_state not in ("on", "goto"):
            self._journal("pause_regard", f"« regarde » : il n'est pas en route ({self.route_state or 'inconnu'})"
                          " → il regarde sur place", arrete=True)
            return
        self.envoyer_stop(DIDIER, now)
        self.ordre = None
        e = self.en_cours
        if e is not None and (e.candidat.deplacement or e.candidat.action == "lubie"):
            self._annuler(now, "« regarde » : il s'arrête pour regarder")
        suite = ", David le relancera (loin de sa route)" if loin else ", il repartira seul"
        self._journal("pause_regard", f"« regarde » → il s'arrête et regarde{suite}", arrete=False,
                      origine=origine)
        self._armer_reprise(now, "regard terminé", genre=corps_etat.DIDIER_PAUSE, sienne=False)
        self.pourquoi_courant = f"il s'arrête pour regarder{suite.replace(',', ' ;', 1)}"
        self._publier_intention(now)

    def sur_proposition(self, raw, now: float) -> None:
        """jeu/proposition du régisseur : « jouer » (geste composé, L2b) va à _proposer_geste, « aller_voir » numéroté
        (L4c) à _proposer_trajet. « s_arreter »
        (S4-d, T111, décision du 09/12 sur E5) est relayée comme un « stop » d'origine « didier » (sans verrou, LA reprise s'arme)
        si la route ROULE, en séance, sans arrêt déjà posé ni ordre de David engagé (une idée du
        régisseur ne coupe jamais une demande d'un humain, étude improvisation §3.2). T161 / T130 : le
        délai entre deux arrêts de Didier vaut aussi pour lui, et l'objet nommé doit être à portée et pas
        derrière (Objet.arret_compris). Tout autre
        `quoi` est refusé et journalisé : il n'a pas d'exécuteur ici."""
        p = impro.decoder_proposition(raw)
        if p is None:
            self._journal("refus", f"proposition du régisseur illisible ({str(raw)[:80]!r}) : ignorée", source="regisseur")
            return
        if p.quoi == impro.PROPOSITION_JOUER:
            self._proposer_geste(p, now)
            return
        if p.quoi == impro.PROPOSITION_ALLER_VOIR and p.n is not None:
            self._proposer_trajet(p, now)
            return
        if not self.impro.allumee or p.quoi != impro.PROPOSITION_ARRET:
            non, code = (COUPEE, impro.REFUS_IMPRO_COUPEE) if not self.impro.allumee else (
                f"inconnue, seule « {impro.PROPOSITION_ARRET} » est retenue", impro.REFUS_INCONNU)
            self._journal("refus", f"proposition du régisseur « {p.quoi} » : {non}", source="regisseur",
                          quoi=p.quoi, code=code)
            return
        raison = None
        if not self.en_seance:
            raison = "hors séance"
        elif self.verrou_david or self.reprise is not None or self._attend_un_go(now):
            raison = "il est déjà arrêté"
        elif self.route_state != "on":
            raison = f"la route ne roule pas ({self.route_state or 'inconnue'})"
        elif self.en_cours is not None and self.en_cours.origine == DAVID:
            raison = "un ordre de David est en cours"
        elif now - self.derniers.get(ARRET_DIDIER, -1e9) < self.r.get("refractaire_s.arret_didier"):
            raison = f"il s'est déjà arrêté il y a moins de {self.r.get('refractaire_s.arret_didier'):g} s"
        elif p.cible is not None:
            objet = self.tableau(now).resoudre(p.cible).objet
            if objet is None or not objet.arret_compris:
                raison = f"« {p.cible} » est trop loin, derrière lui ou pas situé"
        if raison is not None:
            self._journal("refus", f"le régisseur propose de s'arrêter ({p.pourquoi or 'sans raison'}) : {raison}"
                          " → rien", source="regisseur", quoi=p.quoi, cible=p.cible)
            return
        self.relayer_stop(DIDIER, "regisseur", now)
        self.derniers[ARRET_DIDIER] = now      # un arrêt de route qu'il cause (une lubie ne suit pas aussitôt)
        self._journal("arret_didier", f"le régisseur l'arrête ({p.pourquoi or 'sans raison'})", cible=p.cible,
                      kind="regisseur")

    def _ordre_de_david(self) -> bool:
        """Un ordre de David est engagé, suspendu ou en attente."""
        return (self.ordre is not None or self.joue_avec is not None
                or (self.en_cours is not None and self.en_cours.origine == DAVID)
                or (self.reprise is not None and self.reprise["ordre"] is not None))

    def _go_recent(self, now: float) -> bool:
        """Un « go » est parti : route_state est en retard sur lui."""
        return self._t_go is not None and now - self._t_go < self.r.get("durees_s.relais") - EPS

    def _attend_un_go(self, now: float) -> bool:
        """T264 : sur sa route, tenu par un arrêt sans reprise (STOP IMPRO, « ignore ») : seul un go de David le relance. Rien de
        ce qui l'arrête n'arme alors une reprise. L'état du régisseur est en retard sur un « stop » comme sur un « go »."""
        stop_recent = self._t_stop is not None and now - self._t_stop < self.r.get("durees_s.relais") - EPS
        return self.reprise is None and self.route_state == "on" and (
            stop_recent or (self.arret_vocal and not self._go_recent(now)))

    def _proposer_trajet(self, p: impro.Proposition, now: float) -> None:
        """« aller_voir » du scénariste (L4c ; règles dans didier_jeu/trajet.py) : refusé avec un code, au journal seul, ou
        parti comme tout déplacement de son initiative (_executer), compté au départ, rendu si le régisseur refuse."""
        c, code, texte = trajet.juger(self, p, now)
        if c is None:
            self._journal("refus", f"trajet proposé (« {p.cible} ») : {texte}", source="scenariste", code=code, n=p.n)
            return
        self._executer(c, now, DIDIER)
        self.en_cours.derniers_avant = {cat: self.derniers.get(cat) for cat in ("deplacement", ARRET_DIDIER)}
        self.pulsions.sur_action(True)
        self.derniers["deplacement"] = now
        self._noter_arret_didier(c, now)
        self.leader, self.courante = None, (c.action, c.cible)
        self.pourquoi_courant = f"{trajet.MARQUEUR} : {phrases.action(c.action, c.cible, c.detail)}"
        self._journal("trajet_propose", self.pourquoi_courant, n=p.n, motif=p.pourquoi)
        self._publier_intention(now)

    def _proposer_geste(self, p: impro.Proposition, now: float) -> None:
        """Geste composé par le scénariste (L2b ; règles dans didier_jeu/geste.py) : refusé avec un code, parti, ou en attente de sa
        halte (L4b) : _suivre_engagement le lance alors, ou le fait tomber."""
        e, faits, remplacee = self.en_cours, self._faits_bug(), None
        if e is not None and e.candidat.action == "spontanee" and e.origine == DIDIER \
                and self.animation_state == e.candidat.detail["sequence"] and e.anim_vue == 1:
            # Son petit mouvement d'ennui cède la place ; redit, c'est David qui vient de le lancer.
            e, faits, remplacee = None, replace(faits, occupe=False, sequence=""), self.animation_state
        go_recent = self._go_recent(now)
        if go_recent:
            faits = replace(faits, a_l_arret=False)
        v = self.gestes.juger(
            p, now, self.bugs, faits, allumee=self.impro.allumee, ordre_david=self._ordre_de_david(),
            occupe=e is not None or self._attente_regard.tient(now),
            # Reprise armée : il est déjà arrêté, ou va l'être ; la halte serait refusée et cette reprise perdue.
            # Dit loin de sa route alors qu'il y roule (ordre resté sans effet) : la halte n'aurait pas de reprise.
            arret_permis=self.seance_connue and not go_recent and self.reprise is None and not self.loin_de_sa_route
            and not self._arret_recent(now))
        if v.sequence is None:
            self.gestes.refuser(p, v, now, self.bugs)
            self._journal("refus", f"geste proposé ({v.desc}) : {v.texte}", source="scenariste", code=v.code, n=p.n)
            return
        c = Candidat(geste.ACTION, geste_libre.NOM, None, None, {"sequence": geste_libre.NOM, "desc": v.desc})
        self.en_cours = Engagement(c, now, now + self.r.get("bug.arret_max_s"), DIDIER, remplacee=remplacee)
        self.courante = (c.action, c.cible)
        if v.attend:
            self.gestes.attend = geste.Attente(p, v, now)
            self.en_cours.stop_envoye, self.derniers[ARRET_DIDIER] = True, now
            self._arreter_pour_un_bug(v.desc, now, geste.ACTION)
        else:
            self._lancer_geste(p, v, now)

    def _lancer_geste(self, p: impro.Proposition, v: geste.Verdict, now: float) -> None:
        self.sorties.append(("animation", {geste_libre.CLE: v.sequence}))
        self.en_cours.lance = True
        self.en_cours.fin_prevue = now + self.gestes.lancer(p, v, now, self.bugs) + self.r.get("durees_s.expression_marge")
        self._sa_sequence, self.derniere_spontanee = geste_libre.NOM, now
        self.bugs.lancer(geste_libre.NOM, now)
        self.pourquoi_courant = f"{geste.MARQUEUR} : {v.desc}"
        self._journal("geste_joue", self.pourquoi_courant, n=p.n, motif=p.pourquoi, corrections=v.corrections[:5])
        self._publier_intention(now)

    def envoyer_stop(self, origine: str, now: float, emis: Optional[float] = None) -> None:
        """TOUT « stop » part d'ici : il couvre les ordres partis avant lui (manoeuvre.Ordres), et rend un « go » caduc."""
        self.sorties.append(("chat_move", marche(STOP, origine, emis)))
        self.ordres.stop()
        self._t_go, self._t_stop = None, now
        if self.reprise is not None:
            self.reprise["halte"] = False       # la vitesse est tenue à 0 : la route rallumée ne suffit plus

    def _envoyer_go(self, origine: str, now: float) -> None:
        self.sorties.append(("chat_move", marche(GO, origine)))
        self._t_go, self._t_stop = now, None

    def relayer_go(self, origine: str, source: str, now: float, dates: Dates = Dates()) -> Optional[str]:
        """« go » d'origine « david » (console, tour humain) : lève le verrou, repart tout de
        suite (sans score : sinon il mourait au réfractaire de 10 s), la reprise devient
        caduque. D'origine « didier » : ignoré et journalisé — la bouche n'en émet plus en S1,
        et ce que Didier a arrêté, seule SA reprise le relance.
        -> le genre du verrou qui le REFUSE (lot S2a : la réponse « arrete » le dit), sinon None."""
        if origine != DAVID:
            self._journal("refus", "« go » proposé par Didier : ignoré (seule sa reprise, après le "
                          "silence, le relance)", source=source, origine=origine)
            return None
        if source != "console" and self.verrou == VERROU_CONSOLE:
            # R3 : ce que David a arrêté à la CONSOLE, seul son GO console le relance — un « en
            # route » interprété par la bouche ne suffit pas.
            self._journal("refus", "« go » dit à Didier, mais David a arrêté à la console : seul un GO "
                          "console le relance", source=source, origine=origine)
            return VERROU_CONSOLE
        if source != "console" and (
                self.verrou == VERROU_ROUTE or self._ordre_route == "off"
                or self._david_a_coupe and self.route_state != "on"):      # « on » : une cause relue, dépassée
            # Même sous le verrou d'un « stop » dit avant (R3) : il garde le sien, qu'un « go » dit lèvera la route remise.
            self._journal("refus", "« go » dit à Didier, mais David a coupé la route : elle se relance par la "
                          "route (ou le GO console)", source=source, origine=origine)
            return VERROU_ROUTE
        if source != "console" and self.superviseur_absent():
            self._journal("refus", "« go » dit à Didier, mais personne ne surveille (page fermée)", source=source, origine=origine)
            return SANS_SUPERVISEUR
        self.verrou, self._david_a_coupe = None, False
        self.bugs.go()
        self.reprise = None
        self._arret_reviens = False
        self._envoyer_go(DAVID, now)
        self._go_lu, self._muet_relu = (dates, source, now), None
        self._journal("relais_go", f"David « go » ({source}) → il repart", source=source, origine=origine)
        self.pourquoi_courant = "David « go »"
        self._publier_intention(now)
        return None

    def _ignorer(self, cible: Optional[str], now: float) -> None:
        dite = cible
        cible = cible or self.courante[1] or (self.en_cours.candidat.cible if self.en_cours else None)
        if cible is not None:
            self.ignores[cible] = now + self.r.get("console.ignore_s")
            self.offres.tuer_cible(cible)
        pivot = self.impro.pivot_de_lubie() and (dite is None or cible == self.reprise["cible"])     # sans cible, même s'il regarde quelqu'un
        if pivot:
            self.envoyer_stop(DIDIER, now)      # il survit à son engagement : _arreter_sans_suivi ne le voit pas
        e = self.en_cours
        if e is not None and (cible is None or e.candidat.cible == cible):
            (self._arreter_son_trajet if self._son_trajet() else self._annuler)(now, f"David dit d'ignorer {cible or 'ça'}")
        # Reprise armée : « ignore » (sans cible, ou sur la cible de l'arrêt) la coupe.
        if self.reprise is not None and (pivot or cible in (None, self.reprise["cible"])):
            self._desarmer_reprise("David dit d'ignorer")
        self._journal("console", f"David : ignorer {cible or 'ça'} pendant {self.r.get('console.ignore_s'):g} s",
                      cmd="ignore", cible=cible)

    def _va_la(self, cible: Optional[str], now: float) -> None:
        # Une lubie en attente de son délai de refus : va_la la refuse.
        if self.en_cours is not None and self.en_cours.candidat.action == "lubie" and not self.en_cours.stop_envoye:
            self._annuler(now, "David l'envoie ailleurs")
        objet = self.tableau(now).resoudre(cible).objet if cible is not None else None
        if objet is not None:
            # Un ordre de DAVID : pas soumis à « atteignable » (il voit ce qu'il désigne) ; ni
            # atteignable ni par_etapes : bornes de la régie (40 m, route). Cible = NOM du tableau. Son
            # « ignore » d'avant sur cet objet tombe : son ordre le plus récent gagne (S1).
            self.ignores.pop(objet.nom, None)
            self._ordre({"action": "aller_voir", "cible": objet.nom, "cmd": "va_la"}, now,
                        f"David : va voir « {objet.nom} »")
            return
        piste = self.pistes.courante(now)
        if piste is not None and cible == piste.id:
            # Une PISTE : se tourner vers elle puis avancer <= 1 m (§8.2), si
            # superviseur présent et fatigue sous le seuil — vérifié au choix —
            # et JAMAIS trop près (approche.hauteur_max, David 02/11).
            if not self._assez_loin(piste):
                self._journal("refus", f"David : va vers {cible} — déjà trop près (hauteur "
                              f"{num(piste.hauteur)} ≥ {num(self.r.get('approche.hauteur_max'))})",
                              source="console", cmd="va_la", cible=cible)
                return
            self.ignores.pop(cible, None)
            self._ordre({"action": "approcher", "cible": cible, "cmd": "va_la"}, now, f"David : va vers {cible}")
            return
        self._journal("refus", f"David : va là « {cible} » — inconnu (ni objet connu, ni personne vue)",
                      source="console", cmd="va_la", cible=cible)

    def _ordre(self, ordre: dict, now: float, pourquoi: str) -> None:
        """Ordre macro de la console (va là, reviens) : refusé tout de suite s'il ne peut pas
        partir, sinon il PART AU PROCHAIN TICK (_ordre_console), sans score (règle R6)."""
        cle = (ordre["cmd"], ordre.get("cible"))
        if self._dernier_ordre is not None and self._dernier_ordre[:2] == cle \
                and now - self._dernier_ordre[2] < self.r.get("console.rebond_s") - EPS:
            self._journal("console", f"{pourquoi} — reçu deux fois en moins de "
                          f"{self.r.get('console.rebond_s'):g} s : le doublon est ignoré", cmd=ordre["cmd"],
                          cible=ordre.get("cible"), doublon=True)
            return
        refus = self._refus_deplacement(now, ordre=True)
        if refus:
            self._journal("refus", f"{pourquoi} — impossible : {refus}", source="console", cmd=ordre["cmd"],
                          cible=ordre.get("cible"))
            return
        self._dernier_ordre = cle + (now,)        # seuls les ordres ACCEPTÉS comptent (m4)
        ordre["pourquoi"] = pourquoi
        ordre["t"] = now
        self.ordre = ordre
        self._journal("console", pourquoi, cmd=ordre["cmd"], cible=ordre.get("cible"))

    def _ordre_console(self, now: float) -> None:
        """L'ordre de la console en attente part (R6) : avant l'arbre, devant toute initiative.
        Une piste visée doit encore être vue (et assez loin) : sinon refus dit, jamais deviné."""
        o, self.ordre = self.ordre, None
        if o is None:
            self._lever_arret_reviens(now)
            return
        if o["action"] == "repartir" and self._reviens_annule_la_manoeuvre(o, now):
            return
        refus = self._refus_deplacement(now, ordre=True)
        piste = self.pistes.courante(now)
        if refus is None and o["action"] == "approcher":
            refus = self._refus_approche(o["cible"], now)
        if refus:
            self._journal("refus", f"{o['pourquoi']} — impossible : {refus}", source="console", cmd=o["cmd"],
                          cible=o["cible"])
            return
        detail = {"azimut": piste.azimut} if o["action"] == "approcher" else {}
        self._executer_ordre(Candidat(o["action"], o["cible"], None, None, detail), now, o["pourquoi"],
                             o["pourquoi"], t_ordre=o["t"], source="console", cmd=o["cmd"])

    def _reviens_annule_la_manoeuvre(self, o: dict, now: float) -> bool:
        """« reviens » pendant une manœuvre (geste en cours, route « goto ») : la reprendre au
        régisseur exige de l'ANNULER d'abord — son seul moyen est le « stop », qui publie
        « cancel » sur route_goto ; le « go » ne relance la route qu'une fois l'état sorti de
        « goto » (GotoPolicy.rejoin_allowed). Le sélecteur envoie donc « stop » (origine david :
        c'est l'ordre de David, le go de David le lèvera) puis garde l'ordre jusqu'à ce que la
        route quitte « goto » (au plus REVIENS_ATTENTE_MAX_S). -> True si l'ordre attend."""
        if "annule_t" not in o:
            e = self.en_cours
            if e is None or not e.candidat.deplacement or e.candidat.action == "repartir":
                return False
            # Un geste DEMANDÉ s'annule toujours, même si la route n'est pas encore « goto »
            # (le régisseur l'a peut-être accepté sans que l'état ait suivi : 3e relecture, m1).
            self.envoyer_stop(DAVID, now)
            self._arret_reviens = True
            self._annuler(now, "David : reviens → la manœuvre en cours est annulée")
            o["annule_t"] = now
        if self.route_state == "goto" and now - o["annule_t"] < REVIENS_ATTENTE_MAX_S - EPS:
            self.ordre = o
            return True
        return False

    def _lever_arret_reviens(self, now: float) -> None:
        """Le go du « reviens » n'est pas parti (son ordre est tombé : stop de Didier, regard,
        Route OFF, autre ordre…) : Didier ne doit jamais rester sous un arrêt « david » que
        David n'a pas donné (3e relecture, m2). Une reprise armée s'en charge (elle partira en
        « david », _reprise_due) ; sinon, dès que plus rien ne l'empêche — aucun déplacement en
        cours, ni verrou ni superviseur absent —, un go de David le lève."""
        if not self._arret_reviens or self.reprise is not None or self.verrou_david or self.superviseur_absent():
            return
        if self.en_cours is not None and self.en_cours.candidat.deplacement:
            return
        self._arret_reviens = False
        self._envoyer_go(DAVID, now)
        self._journal("reprise", "l'arrêt posé pour « reviens » est levé : rien ne le retient plus", origine=DAVID)
        self.pourquoi_courant = "David : reviens"
        self._publier_intention(now)

    def _refus_deplacement(self, now: float, ordre: bool = False) -> Optional[str]:
        """Pourquoi un déplacement ne peut pas partir (None = il peut). `ordre` : un ordre de
        David (lot S1) — la fatigue ne borne que les initiatives de Didier."""
        if self.verrou_david:
            return "il est arrêté jusqu'au go de David"
        if self.superviseur_absent():
            return "personne ne surveille (page fermée)"
        if not ordre and self.pulsions.deplacement_interdit():
            return f"il est fatigué ({num(self.pulsions.fatigue)} > {num(self.pulsions.fatigue_seuil)})"
        return None

    def _assez_loin(self, piste) -> bool:
        """Garde de distance de toute approche : hauteur de boîte < hauteur_max."""
        return piste.hauteur < self.r.get("approche.hauteur_max")

    def _refus_approche(self, cible: Optional[str], now: float) -> Optional[str]:
        """Pourquoi il ne peut pas avancer vers cette piste (None = il peut) : plus vue, une autre, ou trop près."""
        piste = self.pistes.courante(now)
        if piste is None or piste.id != cible:
            return f"il ne voit plus {cible}"
        return None if self._assez_loin(piste) else f"déjà trop près de {cible}"

    def _approche_a_couper(self, e: Engagement, now: float) -> Optional[str]:
        """Pendant qu'il avance vers quelqu'un : trop près, tout de suite ; plus vu, au-delà du trou qu'une piste comble seule."""
        if e.candidat.action != "approcher" or e.etape is None or e.etape.get("cmd") != "avancer":
            return None
        refus, piste = self._refus_approche(e.candidat.cible, now), self.pistes.courante(now)
        if refus is None or (piste is not None and piste.id == e.candidat.cible):
            e.t_vue = now
            return refus
        trou = self.r.get("pistes.nouvelle_apres_s") - self.r.get("pistes.perte_s")     # la piste a déjà tenu perte_s sans boîte
        return refus if now - max(e.t_vue, e.t_etape) > trou else None

    def _piste_regardee(self, now: float) -> Optional[str]:
        p = self.pistes.courante(now)
        if p is None:
            return None
        return self.piste_regardee if self.piste_regardee == p.id else p.id

    # ================================================================ état du corps (lot S2a, 27/11)
    def _noter_geste(self, demande, etat: str, raison: Optional[str], parcouru_m: Optional[float],
                     now: float) -> None:
        """Le dernier geste (spec-S2 §2) devient `demande` : en cours, ou refusé avant de partir."""
        self.geste_corps = {"demande": demande, "etat": etat, "raison": raison, "parcouru_m": parcouru_m, "t": now}

    def _issue_geste(self, etat: str, raison: Optional[str], parcouru_m: Optional[float], now: float) -> None:
        """Issue du geste EN COURS (arrivé, abandonné, refusé par le régisseur) ; la première dite
        gagne (une annulation suivie de l'issue « cancelled » du même ordre ne la réécrit pas)."""
        g = self.geste_corps
        if g is not None and g["etat"] == corps_etat.GESTE_EN_COURS:
            g.update(etat=etat, raison=raison, parcouru_m=None if parcouru_m is None else round(parcouru_m, 1), t=now,
                     reste_m=self.en_cours.reste_m if etat == corps_etat.GESTE_ARRIVE and self.en_cours else None)

    def etat_corps(self, now: float) -> corps_etat.EtatCorps:
        """Les FAITS du sélecteur, tels quels, donnés à la règle unique (corps_etat.etablir)."""
        e, rep, g = self.en_cours, self.reprise, self.geste_corps
        geste = None
        if g is not None and (g["etat"] == corps_etat.GESTE_EN_COURS
                              or now - g["t"] <= corps_etat.GESTE_MEMOIRE_S + EPS):
            geste = corps_etat.Geste(g["demande"], g["etat"], g["raison"], g["parcouru_m"], g.get("reste_m"),
                                     g.get("obstacle"), g.get("obstacle_m"))
        return corps_etat.etablir(corps_etat.Faits(
            route_state=self.route_state, corps_sur=self.corps_sur, seance_connue=self.seance_connue,
            en_seance=self.en_seance, arret_vocal=self.arret_vocal, verrou=self.verrou,
            reprise=rep["genre"] if rep is not None else None,
            reprise_cible=rep["cible"] if rep is not None else None,
            repart_dans_s=rep["delai"] - (now - rep["silence_depuis"]) if rep is not None else None,
            geste_en_cours=e is not None and e.candidat.deplacement and e.candidat.action != "repartir",
            geste=geste, ici=corps_etat.ici_depuis(self.tableau(now)),
            immobile_depuis_s=self.retenue.immobile_depuis_s(now), jeu=self.gestes.jeu(now, self.bugs),
            suit=self.suivi.suit(now)))

    def rafraichir_corps(self, now: float) -> None:
        """Republie corps/etat s'il a CHANGÉ (corps_etat.cle) ou s'il date de PERIODE_MAX_S ; un
        changement de marche ou de cause est une ligne `corps_etat` du journal — c'est elle qui
        dit « il a décidé » ou « David a arrêté ». Appelé par le node avant chaque vidage : après
        un stop, l'état part dans le même lot de sorties que lui, derrière lui."""
        etat = self.etat_corps(now)
        cle = corps_etat.cle(etat)
        if cle == self._corps_cle and self._corps_t is not None \
                and now - self._corps_t < corps_etat.PERIODE_MAX_S - EPS:
            return
        if (etat.marche, etat.cause) != self._corps_marche_cause:
            self._corps_marche_cause = (etat.marche, etat.cause)
            self._journal("corps_etat", etat.phrase, marche=etat.marche, cause=etat.cause,
                          qui_relance=etat.qui_relance)
        self._corps_cle, self._corps_t = cle, now
        self.sorties.append(("corps_etat", corps_etat.encoder(etat, int(now * 1000))))

    # ================================================================ tick
    def tick(self, now: float) -> Optional[Decision]:
        self._now = now
        self._decision_tick = None
        self._superviseur_perdu(now)
        self.impro.veiller(now)
        dt = 0.0 if self._t_prec is None else max(0.0, now - self._t_prec)
        self._t_prec = now
        vivantes = self.offres.vivantes(now)
        self.pulsions.avancer(dt, calme=not vivantes and self.en_cours is None)
        if self.bugs.en_scene(now):     # le sien ou celui de la page : coupé, il ne s'ennuie pas aussitôt
            self.pulsions.ennui = 0.0
        if self.reprise is not None:
            # Jauge AFFICHÉE (intention, journal) : la reprise ne passe plus par le score.
            silence = now - self.reprise["silence_depuis"]
            self.pulsions.pression_route = min(1.0, silence / self.reprise["delai"])
        else:
            self.pulsions.pression_route = 0.0
        self._expirer(now)
        self._regard_du(now, fini=False)
        self.tableau(now)          # péremption du tableau journalisée à l'heure, pas à la 1re lecture
        if self.bugs.halte_sans_suite(now):
            self._halte_sans_effet("il ne s'est pas arrêté à temps", now)
        self._suivre_engagement(now)
        issue = self.ordres.route(self.route_state, self.en_cours, now)
        if issue is not None:
            self._issue(self.en_cours, issue, now)
        self._arreter_sans_suivi(now)
        self._suivre_bug_a_la_main(now)
        self._dire_le_bug(now)          # après les deux suivis : coupé à ce tick, il ne dit rien
        self._ordre_console(now)
        self._reprise_due(now)
        self.arbre.tick_once()
        self._reaction(now)
        return self._decision_tick

    def _superviseur_perdu(self, now: float) -> bool:
        """Superviseur exigé, disparu pendant un déplacement (toute origine, sa route seule, pivot d'une lubie et
        « reviens » en attente compris) : un « stop » de David, un seul. Son retour ne relance rien, seul le go de David. -> True s'il vient de partir."""
        self._now, e = now, self.en_cours       # hors du tick aussi (_issue)
        if not self.superviseur_absent():
            return False
        if self.reprise is not None:        # revenue, la page ne le relance pas
            self._desarmer_reprise("personne ne surveille (page fermée)")
        sur_sa_route = not self.verrou_david and (self._faits_bug().en_route or self._go_recent(now))
        if not (sur_sa_route or self._arret_reviens or self.ordres.en_vol() or (e is not None and e.candidat.deplacement)):
            return False
        self._issue_geste(corps_etat.GESTE_ABANDONNE, "sans_superviseur", None, now)
        self.relayer_stop(DAVID, "superviseur", now)
        self._journal("superviseur", "personne ne surveille plus (page fermée) pendant un déplacement → comme un "
                      "« stop » de David")
        return True

    def _expirer(self, now: float) -> None:
        self.ignores = {c: fin for c, fin in self.ignores.items() if fin > now}
        if self.joue_avec is not None and now >= self.joue_avec["fin"]:
            self.joue_avec = None
        if self.plus_lent_fin is not None and now >= self.plus_lent_fin:
            self.plus_lent_fin = None

    def _suivre_engagement(self, now: float) -> None:
        e = self.en_cours
        if e is None:
            return
        action = e.candidat.action
        if action == bug.ACTION and self._suivre_bug(e, now):
            return
        coupe = self.gestes.arret(now, self.bugs, self._faits_bug(), self.impro.allumee) if action == geste.ACTION else None
        if coupe is not None:
            self._annuler(now, f"{geste.MARQUEUR} {'coupé' if e.lance else 'annulé'} : {coupe[1]}")
            return
        refus = self._approche_a_couper(e, now)
        if refus is not None:                       # _arreter_sans_suivi arrête ce qui roule, à ce même tick
            self._journal("refus", f"en avançant vers {e.candidat.cible} : {refus} → il s'arrête", source="jeu", cible=e.candidat.cible)
            self._annuler(now, refus)
            return
        attend = self.gestes.attend
        if attend is not None:
            if self.bugs.pret(now, self._faits_bug()):
                self._lancer_geste(attend.p, attend.v, now)
            return
        if action == "lubie" and not e.stop_envoye and now - e.t_debut >= self.r.get("lubie.delai_refus_s") - EPS:
            # Ni ignore ni va_la pendant le délai de refus (ils auraient annulé
            # la lubie) : Didier demande l'arrêt au régisseur.
            e.stop_envoye = True
            # Lot S2c (séance du 26/11, « il n'a pas cadré le banc ») : il s'arrêtait DEVANT
            # l'objet de sa lubie mais lui parlait de profil — seule sa TÊTE était tournée
            # (`look`), et la caméra est fixée au BUSTE. Son arrêt est désormais un pivot du
            # CORPS vers l'objet (`tourner_vers`, l'angle est calculé par la régie, jamais
            # deviné ici) : une manœuvre ordinaire, qui quitte la route et finit à l'arrêt.
            # Jamais « stop » PUIS pivot (relecture adverse du 28/11) : sous l'arrêt, le pivot
            # restait retenu (facteur 0) et partait au « go » de la reprise — Didier planté.
            # Le pivot DÉPLACE le corps : mêmes gardes qu'un déplacement de son initiative
            # (2e relecture adverse du 28/11 : superviseur absent, fatigue). Refusé -> « stop ».
            refus = self._refus_deplacement(now)
            e.pivot = None if refus else self._pivot_vers(e.candidat.cible, now)
            if e.pivot is None:
                self.envoyer_stop(DIDIER, now)
                if refus:
                    self._journal("lubie_sans_pivot", f"lubie « {e.candidat.cible} » : pas de pivot, {refus} → "
                                  "il s'arrête sans se tourner", cible=e.candidat.cible, raison=refus)
            else:
                e.t_pivot = now
                self._envoyer_ordre(e, e.pivot)
            regard = bool(e.candidat.detail.get("regard"))
            self._journal("arret_didier", f"lubie « {e.candidat.cible} » réclamée"
                          + (", regard tourné vers elle" if regard else " (sans regard : position inconnue)")
                          + f", pas de refus en {self.r.get('lubie.delai_refus_s'):g} s → il s'arrête",
                          cible=e.candidat.cible, kind="lubie", regard=regard, pivot=e.pivot is not None)
            self._armer_reprise(now, f"lubie « {e.candidat.cible} »", cible=e.candidat.cible,
                                genre=corps_etat.DIDIER_LUBIE)
            self.pourquoi_courant = f"arrêté devant « {e.candidat.cible} »" + (
                f" ; repartir ? (après {phrases.s(self.reprise['delai'])} de silence)" if self.reprise else "")
            self._publier_intention(now)
        if e.pivot is not None and now - e.t_pivot > self.r.get("durees_s.deplacement_accuse") + EPS:
            self._arret_lubie_sans_pivot(e, "le régisseur n'a pas répondu au pivot", now)
        if e.candidat.deplacement and e.candidat.action != "repartir" and not e.accuse \
                and now - e.t_etape > self.r.get("durees_s.deplacement_accuse") + EPS:
            # Un « va là » de la console n'a pas de reprise à lui ; ici ce « stop » arrête peut-être sa route, ou le go que David
            # a donné depuis : elle est due. Déjà arrêté sans reprise, ou en plein « va là », il attend son go.
            roulait = self._go_recent(now) or self._faits_bug().en_route
            arrete = self._arreter_precedent("ordre sans réponse du régisseur", now, muet=True) or e
            if e.approche is not None:
                self._abandonner_approche(e, "sans_suite", now, f"le régisseur n'a pas donné suite à l'étape "
                                          f"{e.approche['rang']}", arrete)
                return
            self._rendre_refractaires(e)
            if e.candidat.action == "bouche":
                # Le régisseur s'est tu (sa réponse aurait accusé ou fini) : le
                # chat doit le savoir, sinon Didier affirme le geste.
                self.sorties.append(("chat_move_reply", reponse_bouche(e.etape, "no_reply", None)))
            self._issue_geste(corps_etat.GESTE_REFUSE, "sans_suite", 0.0, now)
            self._finir(now, "le régisseur n'a pas donné suite (voir son journal) : il s'arrête", arrete, roulait)
            return
        # Une lubie dont le pivot attend sa réponse ne finit pas : son repli sur « stop »
        # (refus, silence du régisseur) mourrait avec elle, et Didier ne s'arrêterait pas.
        if now >= e.fin_prevue - EPS and e.pivot is None:
            if (e.candidat.deplacement and e.accuse and self.route_state == "goto"
                    and now - e.t_debut < self.r.get("durees_s.deplacement_plafond") - EPS):
                # Séance du 29/11 : le tour du banc (14 m, 130 s) était déclaré fini à 70 s
                # pendant que les roues tournaient encore — tête et roues en désaccord une minute.
                # Tant que la route roule le geste, c'est SA fin qui compte (route_goto_result,
                # bornée par goto.py) ; le plafond ne sert que si la route se taisait.
                return
            self._finir(now, "c'est fini")

    # ================================================================ bugs joués (I1b ; règles dans didier_jeu/bug.py)
    def _faits_bug(self) -> bug.Faits:
        e = self.en_cours
        return bug.Faits(
            seance=self.en_seance, verrou=self.verrou_david,
            # Un arrêt posé laisse route_state à « on » : c'est arret_vocal (régisseur) qui le dit. « Suis-moi » roule route coupée.
            a_l_arret=self.route_state not in (None, "goto") and (self.route_state != "on" or self.arret_vocal) and (
                not self.suivi.suit(self._now)),
            en_route=(self.route_state == "on" and not self.arret_vocal) or (
                self.route_state == "goto" and self.bugs.en_halte),
            retenu=self.route_state == "on" and self.arret_vocal,
            sans_superviseur=self.superviseur_absent(),
            corps_libre=self.corps_sur is not None and not self.corps_sur.verrouille,
            occupe=self.ordre is not None or self.joue_avec is not None or (
                e is not None and e.candidat.action != bug.ACTION),
            # Son mouvement d'ennui cède la place au geste composé, qui attend peut-être encore.
            sequence="" if e is not None and e.remplacee is not None else self.animation_state)

    def _arret_recent(self, now: float) -> bool:
        """Il s'est déjà arrêté de lui-même il y a peu."""
        return now - self.derniers.get(ARRET_DIDIER, float("-inf")) < \
            self.r.get("refractaire_s.arret_didier") * self._contexte(now).tempo

    def _candidat_bug(self, now: float) -> Optional[Candidat]:
        faits = self._faits_bug()
        if self.bugs.refus(now, faits, en_route=faits.en_route) is not None:
            return None
        if faits.en_route and (self.loin_de_sa_route or self._arret_recent(now)):    # loin : aucune reprise ne suivrait
            return None
        rep = self.reprise
        b = self.bugs.suivant(float("inf") if rep is None else rep["delai"] - (now - rep["silence_depuis"]),
                              self.ignores)
        return None if b is None else Candidat(bug.ACTION, b.id, None, "ennui", {
            "sequence": b.id, "desc": b.desc, "duree_s": self.bugs.duree_s(b), "en_route": faits.en_route})

    def _suivre_bug(self, e: Engagement, now: float) -> bool:
        """L'annonce tombe ou le bug est coupé (-> True) ; annonce finie, il s'arrête s'il roule, puis,
        immobile, la séquence part."""
        faits, detail = self._faits_bug(), e.candidat.detail
        raison = self.bugs.arret(now, faits, e.t_debut) if e.lance else self.bugs.refus(
            now, faits, e.t_debut, detail["en_route"])
        annonce = now - e.t_debut >= self.r.get("bug.annonce_s") - EPS
        if raison is None and not e.lance and annonce and not self.bugs.pret(now, faits):
            if not e.stop_envoye:
                e.stop_envoye, e.t_etape = True, now
                if faits.en_route:
                    self.derniers[ARRET_DIDIER] = now
                    self._arreter_pour_un_bug(detail["desc"], now)
                return False
            if now - e.t_etape < self.r.get("bug.arret_max_s") - EPS:
                return False
            raison = "il ne s'est pas arrêté à temps"
        if raison is not None:
            self._annuler(now, f"{bug.MARQUEUR} {'coupé' if e.lance else 'annulé'} : {raison}")
            return True
        if not e.lance and annonce:
            e.lance = True
            e.fin_prevue = now + detail["duree_s"] - self.r.get("bug.annonce_s")
            self._sa_sequence = e.candidat.cible
            self.bugs.lancer(e.candidat.cible, now)
            self.sorties.append(("animation", e.candidat.cible))
            self.pourquoi_courant = f"{bug.MARQUEUR} : {detail['desc']}"
            self._journal("bug_joue", self.pourquoi_courant, sequence=e.candidat.cible)
            self._publier_intention(now)
        return False

    def _arreter_pour_un_bug(self, desc: str, now: float, action: str = bug.ACTION) -> None:
        """Ou pour un geste composé (`action`, L4b). Sans verrou, reprise armée (elle attend la fin du bug). La route roule : une HALTE (règle dans bug.py) ;
        un geste, une manœuvre, ou un état de séance illisible (sous un arrêt ? on ne sait pas) : un « stop »."""
        e = self.en_cours
        if self.bugs.en_halte:
            return      # déjà demandée (un bug en remplace un autre)
        manoeuvre = e is not None and (e.candidat.deplacement or (e.candidat.action == "lubie" and e.stop_envoye))
        if self._faits_bug().en_route and self.seance_connue and not manoeuvre:
            self.sorties.append(("chat_move", dict(bug.HALTE)))
            self.bugs.halte_demandee(now)
            self.ordre = self.leader = None
            if e is not None and e.candidat.action == "lubie":
                self._annuler(now, "un bug joué passe devant")
            self._armer_reprise(now, "il s'est arrêté pour " + ("un bug joué" if action == bug.ACTION else "un geste inventé"),
                                genre=corps_etat.DIDIER_STOP, halte=True)
        else:
            self.relayer_stop(DIDIER, bug.ACTION, now)
        self.pourquoi_courant = f"{MARQUEURS[action]} : il s'arrête d'abord ({desc})"
        self._journal("arret_didier", self.pourquoi_courant, kind=action)
        self._publier_intention(now)

    def _halte_sans_effet(self, pourquoi: str, now: float) -> None:
        """Halte refusée ou sans suite : ni bug ni geste, il continue sa route, et rien n'est à reprendre."""
        self.bugs.halte_finie()
        if self.route_state == "on":
            self._desarmer_reprise(pourquoi)
        e = self.en_cours
        if e is not None and e.candidat.action in MARQUEURS and not e.lance:
            self._annuler(now, f"{MARQUEURS[e.candidat.action]} annulé : {pourquoi}")
        self._couper_bug_a_la_main(pourquoi, now)

    def _couper_bug_a_la_main(self, raison: str, now: float) -> None:
        b = self.bugs.a_la_main(now)
        if b is not None:
            self.bugs.coupe(now)
            self.sorties.append(("animation", False))
            self._journal("annulation", f"{bug.MARQUEUR} coupé : {raison}", action=bug.ACTION, cible=b.id)

    def _suivre_bug_a_la_main(self, now: float) -> None:
        """Bug lancé hors du sélecteur (page) : coupé par tout stop ou ordre, s'il avance, si la route repart ou le retient ;
        s'il roulait à son lancement, route ou geste, l'arrêt est demandé (Bugs.depart)."""
        b, e = self.bugs.a_la_main(now), self.en_cours
        if b is None or (e is not None and e.lance):
            return
        raison = "son corps est verrouillé par sécurité" if self._corps_verrouille() else (
            "personne ne surveille (page fermée)" if self.superviseur_absent() else
            "David l'a arrêté : son go d'abord" if self.bugs.arrete_par_david else
            "le curseur de vitesse est à 0" if self.bugs.curseur_a_zero else
            self.bugs.cause_coupe if self.bugs.interrompu() else
            bug.ROUES_RETENUES if self._faits_bug().retenu else None)
        if raison is None:
            depart = self.bugs.depart(self.route_state == "goto" or self._faits_bug().en_route, now)
            if depart == bug.ARRETER:
                self._arreter_pour_un_bug(b.desc, now)
            # État de séance illisible : on ne sait pas s'il est retenu, seule la mesure le dit.
            repart = depart == bug.COUPER and self.seance_connue
            raison = "sa route repart" if repart else "il avance ou recule" if self.bugs.avance(now) else None
        if raison is not None:
            self._couper_bug_a_la_main(raison, now)

    def _dire_le_bug(self, now: float) -> None:
        b = self.bugs.consigne_due(now)
        if b is not None:
            du = self.bugs.a_la_main(now) is not None      # David l'a lancé : la bouche le dit, impro éteinte comprise
            self.sorties.append(("consigne_bug", b.direction, b.id, du))
            self._journal("consigne_bug", f"{bug.MARQUEUR} : à Didier de le dire ({b.direction})", sequence=b.id)

    def _etape_suivante(self, e: Engagement, now: float) -> None:
        etape = e.etapes.pop(0)
        e.accuse, e.t_etape, e.etape, e.nom_ordre = False, now, etape, None
        self._noter_geste(etape, corps_etat.GESTE_EN_COURS, None, None, now)
        self._envoyer_ordre(e, etape)

    def _envoyer_ordre(self, e: Engagement, etape: dict) -> None:
        self.sorties.append(("chat_move", etape))
        self.ordres.parti(etape, e, self._now, lubie=e.candidat.action == "lubie")

    def _rendre_refractaires(self, e: Engagement) -> None:
        """Le déplacement n'a pas eu lieu (refus, régisseur muet) : ses périodes
        réfractaires reprennent leur valeur d'avant la décision, et la fatigue
        comptée est rendue. Une seule fois par engagement."""
        if not e.derniers_avant:
            return
        for cat, t in e.derniers_avant.items():
            if t is None:
                self.derniers.pop(cat, None)
            else:
                self.derniers[cat] = t
        e.derniers_avant = {}
        self.pulsions.sur_deplacement_refuse()

    # ================================================================ la reprise (une seule, lot S1)
    def _armer_reprise(self, now: float, pourquoi: str, cible: Optional[str] = None,
                       apres_geste: bool = False, *, genre: str, sienne: bool = True, halte: bool = False) -> None:
        """Didier vient de s'arrêter de lui-même (cf. docstring de module, UNE SEULE REPRISE) :
        il repartira seul après D s de SILENCE, D tiré MAINTENANT dans [reprise.min_s,
        reprise.max_s] par le générateur semé (self.hasard), au dixième de seconde. Un nouvel
        arrêt retire. Jamais sous le verrou de David (règle du 31/10). `apres_geste` : arrêt
        de fin de déplacement — si la route a repris entre-temps, rien à relancer. `genre` : la
        cause de l'arrêt dans l'état du corps (corps_etat.REPRISES, lot S2a). `sienne` : voir Impro.retient.
        `halte` : arrêté par une halte, qui ne tient pas la vitesse : la route rallumée, il roule."""
        if self.verrou_david:
            return
        if self.loin_de_sa_route:
            # Point 3 (relecture Fable T115) : loin de sa route après une approche par étapes, il ne
            # repart jamais seul vers elle (30-40 m d'une traite) — David le relance.
            self.reprise = None
            self._journal("reprise_annulee", f"{pourquoi}, loin de sa route après une approche par étapes → "
                          "il ne repartira pas de lui-même, David le relance")
            return
        if apres_geste and not self.en_seance:
            # R2 : l'arrêt de fin de geste n'est pas le sien — hors séance, David relance. La
            # reprise précédente et son ordre suspendu tombent aussi (rien de périmé ne repart).
            self.reprise = None
            self._journal("reprise_annulee", f"{pourquoi}, hors séance → il ne repartira pas de lui-même")
            return
        delai = round(self.hasard.uniform(self.r.get("reprise.min_s"), self.r.get("reprise.max_s")), 1)
        self.reprise = {"t": now, "silence_depuis": now, "delai": delai, "pourquoi": pourquoi,
                        "cible": cible, "apres_geste": apres_geste, "ordre": None, "genre": genre, "halte": halte, "trajet": False,
                        "sienne": sienne and self.bugs.a_la_main(now) is None}
        self._journal("reprise_armee", f"{pourquoi} → il repartira après {phrases.s(delai)} de silence",
                      cause=pourquoi, delai_s=delai, cible=cible)

    def _oublier_suspendu(self, pourquoi: str) -> None:
        """Tout NOUVEL ordre de David efface l'ordre suspendu (seconde relecture, 26/11) : son
        ordre le plus récent gagne, l'ancien ne doit jamais repartir derrière lui."""
        if self.reprise is not None and self.reprise.get("ordre") is not None:
            demande = self.reprise["ordre"]["demande"]
            self.reprise["ordre"] = None
            self._journal("ordre_suspendu", f"ordre de David suspendu oublié ({phrases.demande(demande)}) : "
                          f"{pourquoi}", demande=demande)

    def _reprendre_suspendu(self, rep: dict, now: float) -> bool:
        """R4 : ré-émet l'ordre suspendu s'il a moins de reprise.ordre_suspendu_max_s et passe
        les contrôles d'un ordre neuf (objet atteignable, verrou, superviseur). -> True s'il
        est reparti ; sinon la reprise fait un simple « go »."""
        o = rep["ordre"]
        ordre = dict(o["demande"], origine=DAVID)
        if now - o["t"] > self.r.get("reprise.ordre_suspendu_max_s") + EPS:
            self._journal("ordre_suspendu", f"ordre de David abandonné : trop ancien ({phrases.demande(ordre)}, "
                          f"donné il y a plus de {self.r.get('reprise.ordre_suspendu_max_s'):g} s)", demande=ordre)
            return False
        if self._hors_atteinte(ordre, now, par_etapes_permis=False):
            return False
        self._journal("reprise", f"ordre de David suspendu, repris après {phrases.s(rep['delai'])} de silence "
                      f"({phrases.demande(ordre)})", cause=rep["pourquoi"], delai_s=rep["delai"], demande=ordre)
        self._ordre_bouche(ordre, now, t_ordre=o["t"])
        return True

    def _desarmer_reprise(self, pourquoi: str) -> None:
        if self.en_cours is not None and self.en_cours.approche is not None:    # T166 : ni celle qu'un refus rendrait
            self.en_cours.approche["avant"] = (self.en_cours.approche["avant"][0], None)
        if self.reprise is not None:
            self.reprise = None
            self._journal("reprise_annulee", f"{pourquoi} → il ne repartira pas de lui-même")

    def _reprise_due(self, now: float) -> None:
        """« go » d'origine « didier » quand le silence a duré D s, qu'aucun déplacement ne
        roule (un geste en cours : elle l'attend) et que le superviseur est là — ou, si son
        arrêt avait suspendu un geste de David (R4), ce geste ré-émis à la place."""
        rep = self.reprise
        if rep is None:
            return
        if rep["apres_geste"] and self.route_state == "on":
            self.reprise = None        # la route a repris sans lui : rien à relancer
            self._journal("reprise_annulee", "la route a repris sans lui → rien à relancer")
            return
        if self.impro.retient(rep, now):
            return
        if rep["apres_geste"] and self.route_state == "goto":
            # T77 (fumée du 06/12, 01:59) : route_driver publie l'issue du geste AVANT l'état
            # « arrived » ; entre les deux, l'état « goto » du geste fini est encore là. Il
            # l'annulait (« la route a repris »), en silence, et Didier restait planté. On attend,
            # le temps de l'issue seulement : un « goto » figé (route_driver muet) la fait tomber.
            if now - rep["t"] > REPRISE_GOTO_MAX_S + EPS:
                self._desarmer_reprise(f"la route reste en manœuvre {REPRISE_GOTO_MAX_S:g} s après la fin du geste")
            return
        if rep["apres_geste"] and not self.en_seance:
            self._desarmer_reprise("la séance s'est arrêtée")      # R2
            return
        if self.en_cours is not None and self.en_cours.candidat.deplacement:
            return
        if rep["genre"] == corps_etat.DIDIER_LUBIE and self.route_state == "goto":
            # Le pivot de la lubie roule (S2c) : un « go » maintenant serait « deja_en_marche »
            # au régisseur, et Didier resterait planté à son arrivée. On attend son issue
            # (arrived / off) : le « go » part alors en reprise (« rejoin » au régisseur).
            return
        e = self.en_cours
        if self.bugs.en_scene(now) or (e is not None and (e.lance or (e.candidat.action in MARQUEURS and e.stop_envoye))):
            return      # la route reste arrêtée jusqu'à la fin du bug (B5b), ou du geste composé
        if self.superviseur_absent() or self.bugs.curseur_a_zero:      # à 0, le « go » serait perdu
            return
        if now - rep["silence_depuis"] < rep["delai"] - EPS:
            return
        self.reprise = None
        if rep["ordre"] is not None and (
                self._reprendre_suspendu(rep, now) or (rep["sienne"] and not self.impro.allumee)):
            return
        # Sous l'arrêt « david » d'un « reviens » dont le go n'est pas parti, seul un go de David
        # le lève au régisseur (R1) : la reprise part alors en « david » (3e relecture, m2).
        origine = DAVID if self._arret_reviens else DIDIER
        self._arret_reviens = False
        self._envoyer_go(origine, now)
        self._journal("reprise", f"reprise : il repart de lui-même ({rep['pourquoi']}, après "
                      f"{phrases.s(rep['delai'])} de silence)", cause=rep["pourquoi"], delai_s=rep["delai"],
                      origine=origine)
        self.pourquoi_courant = f"il repart de lui-même ({rep['pourquoi']})"
        self._publier_intention(now)

    def _armer_fin(self, e: Engagement, now: float, pourquoi: str, arrete: bool = False, muet: bool = False) -> None:
        """Geste de la bouche (15/11) ou déplacement de son initiative, fini OU échoué hors de sa route : il la reprendra
        seul. Refusé sans l'avoir quittée (« on ») : rien n'a changé, une reprise déjà armée (lubie, stop de Didier)
        reste. `arrete` : un « stop » vient de partir, « on » ne dit plus qu'il roule. `muet` : il part du silence du régisseur, alors
        qu'il roulait, sur sa route si ce n'est pas une manœuvre (un « go » vient de partir, l'état est en retard) : un « va là » de la
        console a aussi sa reprise, `sienne` (impro éteinte, il attend un go)."""
        c, en_route = e.candidat, self.route_state == "on" or (muet and self.route_state != "goto")
        if c.deplacement and c.action != "repartir" and (c.action == "bouche" or e.origine == DIDIER or muet) and (
                arrete or not en_route):
            self._armer_reprise(now, pourquoi, apres_geste=not en_route, sienne=e.origine == DIDIER or c.action != "bouche",
                                genre=corps_etat.DIDIER_STOP if en_route else corps_etat.GESTE_FINI)
            if self.reprise is not None:
                self.reprise["trajet"] = trajet.PROPOSE in c.detail      # sa route d'abord (trajet.juger)

    def _finir(self, now: float, pourquoi: str, arrete: Optional[Engagement] = None, muet: bool = False) -> None:
        """`arrete` : l'engagement que son échec vient de faire arrêter (_arreter_precedent), le sien ou celui qu'il remplaçait."""
        e = self.en_cours
        fini = e.candidat
        if fini.deplacement:
            self._armer_fin(arrete or e, now, "geste terminé" if pourquoi == "il est arrivé" else "geste échoué", arrete is not None, muet)
        # Fin sans issue dite (échéance du geste) : abandonné. Une issue déjà notée reste.
        self._issue_geste(corps_etat.GESTE_ABANDONNE, "timeout", None, now)
        self.en_cours = None
        self.courante = (RIEN, None)
        self.pourquoi_courant = f"{phrases.action(fini.action, fini.cible, fini.detail)} : {pourquoi}"
        if self.reprise is not None:
            self.pourquoi_courant += " ; repartir ?"
        self._journal("fin", f"{phrases.action(fini.action, fini.cible, fini.detail)} : {pourquoi}", action=fini.action,
                      cible=fini.cible, **(self.gestes.fini(now, self.bugs) if fini.action == geste.ACTION else {}))
        self._publier_intention(now)

    def _annuler(self, now: float, pourquoi: str) -> None:
        """Interruption imposée (stop, ignore, va_la) : PAS une décision (porte T1)."""
        fini, code = self.en_cours.candidat, {}
        if fini.action == geste.ACTION:
            code = self.gestes.coupe(now, self.bugs, self._faits_bug(), self.impro.allumee)
            if self.en_cours.lance and not self.en_cours.anim_vue:      # pas encore vu : recoupé s'il paraît (tous portent le même nom)
                self.bugs.annule_en_vol(fini.cible, now)
        if self.en_cours.lance and self._sa_sequence is not None:
            self.sorties.append(("animation", False))   # bug joué coupé ; l'engagement tombe ici : une seule fois
            self.bugs.coupe()
            if not self.en_cours.anim_vue:
                self._sa_sequence = None    # jamais paru : relancé ensuite de la page, il est à David (T256)
        elif self.en_cours.lance:       # une autre séquence est en scène : ne pas la couper à l'aveugle
            self.bugs.annule_en_vol(fini.cible, now)
        self._issue_geste(corps_etat.GESTE_ABANDONNE, "annule", None, now)
        self.en_cours, self.courante = None, (RIEN, None)
        phrase = f"{pourquoi} → il arrête de {phrases.action(fini.action, fini.cible, fini.detail)}"
        self.pourquoi_courant = phrase
        self._journal("annulation", phrase, action=fini.action, cible=fini.cible, **code)
        self._publier_intention(now)

    def _reaction(self, now: float) -> None:
        """Porte T3 : toute offre née (personne ou objet) a sa ligne de décision
        en <= 1 s — un choix (taggé dans _decider) ou, faute de choix, un
        MAINTIEN qui dit pourquoi il ne réagit pas."""
        dus = [d for d in self.reaction_due if now - d["t"] >= self.r.get("reaction.maintien_apres_s") - EPS]
        if not dus:
            return
        self.reaction_due = [d for d in self.reaction_due if d not in dus]
        action, cible = self.courante
        fait = phrases.action(action, cible, self.en_cours.candidat.detail if self.en_cours else None)
        for due in dus:
            offre = next((o for o in self.offres.vivantes(now) if o.piste == due["cible"]), None)
            valeur = offre.valeur if offre else 0.0
            if self.en_cours is not None:
                raison = (f"il continue ({fait}) : la nouvelle offre ({num(valeur)}) ne suffit pas à "
                          f"l'interrompre (il faut {num(self.r.get('engagement.seuil_rupture'))})")
            elif due["cible"] in self.ignores:
                raison = f"il continue ({fait}) : David a dit d'ignorer {due['cible']}"
            elif self.t_derniere_decision is not None and now - self.t_derniere_decision < self.r.get("changement.min_s"):
                raison = (f"il continue ({fait}) : il vient de changer d'action il y a "
                          f"{phrases.s(now - self.t_derniere_decision)} (< {self.r.get('changement.min_s'):g} s)")
            elif due["kind"] == "objet" and self.route_state != "on":
                raison = f"il continue ({fait}) : « {due['cible']} », mais il n'est pas en route"
            elif due["kind"] == "objet" and (self.reprise is not None or self.verrou_david):
                raison = f"il continue ({fait}) : « {due['cible']} », mais il est déjà arrêté"
            elif due["kind"] == "objet" and now - self.derniers.get(ARRET_DIDIER, -1e9) < \
                    self.r.get("refractaire_s.arret_didier"):
                raison = (f"il continue ({fait}) : « {due['cible']} », mais il s'est déjà arrêté il y a moins de "
                          f"{self.r.get('refractaire_s.arret_didier'):g} s")
            else:
                raison = f"il continue ({fait}) : " + ("rien ne l'attire assez pour changer" if self.impro.allumee else COUPEE)
            self._journal("maintien", raison, action=action, cible=cible, reaction_a=[due["cible"]])

    # ================================================================ choix (feuilles de l'arbre)
    def _candidats(self, now: float, deplacement_permis: bool) -> List[Candidat]:
        cands = [Candidat(RIEN)]
        vivantes = self.offres.vivantes(now)
        piste = self.pistes.courante(now)
        if piste is not None:
            o = next((x for x in vivantes if x.kind == "personne" and x.piste == piste.id), None)
            cands.append(Candidat("regarder", piste.id, o, "curiosite", {"azimut": piste.azimut}))
            if o is not None and self.pools.get("accueil"):
                cands.append(Candidat("accueil", piste.id, o, "curiosite"))
            if self._assez_loin(piste):
                cands.append(Candidat("approcher", piste.id, o, "curiosite", {"azimut": piste.azimut}))
        faux_bug = self._candidat_bug(now)
        if faux_bug is not None:
            cands.append(faux_bug)      # dû et permis : à la place de l'expression, qui passerait toujours avant
        elif self.pools.get("spontanee"):
            cands.append(Candidat("spontanee", None, None, "ennui"))
        if self.en_seance and self.route_state == "on" and not self.verrou_david and self.reprise is None \
                and not self._attend_un_go(now):
            for o in vivantes:
                if o.kind == "objet":
                    cands.append(Candidat("lubie", o.piste, o, "lubie"))
        return [c for c in cands if self._permis(c, deplacement_permis)]

    def _permis(self, c: Candidat, deplacement_permis: bool) -> bool:
        if c.action == RIEN:
            return True
        if not self.impro.permet(c) or (c.cible is not None and c.cible in self.ignores):
            return False
        if c.deplacement and (not deplacement_permis or self._refus_deplacement(self._now)):
            return False
        if c.action == "approcher" and not self.en_seance and not (
                self.joue_avec is not None and self.joue_avec["cible"] == c.cible):
            return False   # R2 : hors séance, pas d'approche de son initiative (« joue avec » : David)
        if c.action in ("accueil", "spontanee") and self.animation_state:
            return False   # une séquence a déjà la main (arbitrage actionneurs)
        return True

    def _contexte(self, now: float) -> Contexte:
        console = None
        if self.joue_avec is not None:
            console = {"action": None, "cible": self.joue_avec["cible"], "cmd": "joue avec"}
        tempo = self.r.get("console.plus_lent_facteur") if self.plus_lent_fin is not None else 1.0
        return Contexte(now=now, jauges=self.pulsions.jauges(), console=console,
                        derniers=dict(self.derniers), derniere_spontanee=self.derniere_spontanee, tempo=tempo)

    def choisir(self, branche: str, deplacement_permis: bool) -> None:
        if self.gestes.attend is not None:
            self.leader = None
            return      # il s'arrête pour son geste : rien ne le remplace
        now = self._now
        cands = self._candidats(now, deplacement_permis)
        if self.en_cours is not None and self.en_cours.origine == DAVID:
            # Un ORDRE de David engagé (ou « joue avec ») : le score ne l'interrompt jamais
            # (lot S1) ; seul un autre ordre passe devant (_executer_ordre).
            self.leader = None
            return
        if self.en_cours is not None:
            # Engagée : seules les offres de valeur >= seuil de rupture concourent.
            seuil = self.r.get("engagement.seuil_rupture")
            cands = [c for c in cands if c.offre is not None and c.offre.valeur >= seuil]
            if not cands:
                self.leader = None
                return
        scores = classer(cands, self._contexte(now), self.r)
        meilleur = scores[0]
        second = scores[1].total if len(scores) > 1 else 0.0
        if meilleur.candidat.cle() == f"{self.courante[0]}:{self.courante[1] or ''}" or meilleur.total <= 0.0:
            self.leader = None
            return
        if meilleur.candidat.action == RIEN and self.en_cours is not None:
            # « Rien » n'interrompt jamais une action engagée : elle se finit.
            self.leader = None
            return
        if meilleur.total < second * (1.0 + self.r.get("hysteresis.marge")):
            self.leader = None
            return
        if self.leader != meilleur.candidat.cle():
            self.leader, self.leader_depuis = meilleur.candidat.cle(), now
            return
        if now - self.leader_depuis < self.r.get("hysteresis.duree_s") - EPS:
            return
        if self.t_derniere_decision is not None and now - self.t_derniere_decision < self.r.get("changement.min_s") - EPS:
            return
        self._decider(meilleur, scores, branche, now)

    def _decider(self, s, scores, branche: str, now: float) -> None:
        c = s.candidat
        origine = DAVID if s.considerations.get("console") else DIDIER
        # PHOTOGRAPHIE avant toute mutation (revue A1, point 6) : pulsions et
        # offres de la ligne sont celles qui ont fait le `pourquoi` (calculé
        # au même instant), pas l'état d'après (ennui remis à 0, offre prise).
        jauges = self.pulsions.jauges()
        offres = [o.resume(now) for o in self.offres.vivantes(now)]
        if self.en_cours is not None:
            self._annuler(now, f"plus pressant : {phrases.action(c.action, c.cible, c.detail)}")
        sortie_ok = self._executer(c, now, origine)
        if not sortie_ok:
            return
        self.leader = None
        self.t_derniere_decision = now
        self.courante = (c.action, c.cible)
        pourquoi = s.pourquoi
        if c.detail.get("sequence"):
            pourquoi += f" « {c.detail['sequence']} »"
        if c.action == bug.ACTION:
            pourquoi = f"{bug.MARQUEUR} dans {self.r.get('bug.annonce_s'):g} s : {pourquoi}"
        self.pourquoi_courant = pourquoi
        if c.action != RIEN:
            if c.deplacement and self.en_cours is not None:
                # Photographie AVANT de compter : rendue si le régisseur refuse.
                self.en_cours.derniers_avant = {cat: self.derniers.get(cat) for cat in c.categories}
            self.pulsions.sur_action(c.deplacement)
            for cat in c.categories:
                if cat != ARRET_DIDIER:
                    self.derniers[cat] = now
                elif origine == DIDIER:
                    self._noter_arret_didier(c, now)
            if s.spontanee:
                self.derniere_spontanee = now
            if c.offre is not None:
                self.offres.prendre(c.offre)
        payload = {
            "action": c.action, "cible": c.cible, "branche": branche, "score": round(s.total, 3),
            "considerations": s.considerations, "spontanee": s.spontanee, "deplacement": c.deplacement,
            "top3": [{"action": x.candidat.action, "cible": x.candidat.cible, "score": round(x.total, 3)}
                     for x in scores[:3]],
            "offres": offres,
            "pulsions": jauges,
        }
        if c.detail.get("sequence"):
            payload["sequence"] = c.detail["sequence"]
        if self.reaction_due:
            payload["reaction_a"] = [d["cible"] for d in self.reaction_due]
            self.reaction_due = []
        self._journal("decision", pourquoi, **payload)
        self._decision_tick = Decision(c.action, c.cible, pourquoi)
        self._publier_intention(now)

    def _pivot_vers(self, cible, now: float) -> Optional[dict]:
        """Le `tourner_vers` d'origine « didier » qui tourne le CORPS vers un objet nommé (lot
        S2c), à publier tel quel ; le régisseur calcule l'angle depuis sa pose.

        L'`id` du tableau est JOINT, comme pour « aller voir » : depuis le lot O1 (18/11) la
        régie ne résout plus aucun nom, elle ne connaît que l'id (`_target`). Sans objet
        résolu -> None : on ne se tourne pas vers ce qu'on ne situe pas, et un geste sans id
        serait de toute façon refusé « unknown »."""
        if cible is None:
            return None
        objet = self.tableau(now).resoudre(cible).objet
        if objet is None:
            return None
        return dict(commande(self.deplacements, "tourner_vers", objet=cible, id=objet.id), origine=DIDIER)

    def _arret_lubie_sans_pivot(self, e: Engagement, pourquoi: str, now: float) -> None:
        """Le pivot de la lubie n'a pas lieu (refusé : « deja_face », « no_pose », … ; ou sans
        réponse) : Didier roule encore, il s'arrête comme avant S2c, par un « stop » « didier ».
        La reprise, déjà armée, reste celle de la lubie."""
        e.pivot = None
        self.envoyer_stop(DIDIER, now)
        self._journal("lubie_sans_pivot", f"lubie « {e.candidat.cible} » : {pourquoi} → il s'arrête sans se "
                      "tourner", cible=e.candidat.cible, raison=pourquoi)

    def _pivot_parti(self, e: Engagement) -> None:
        """Le pivot l'arrête comme une halte, sans tenir la vitesse : la route rallumée par David, il roule (T263)."""
        if e.pivot is not None and self.reprise is not None:
            self.reprise["halte"] = True
        e.pivot = None

    def _noter_arret_didier(self, c: Candidat, now: float) -> None:
        """Un arrêt de route causé par Didier (revue A1, point 11). Lubie : l'arrêt
        tombera après le délai de refus (le stop est noté là, ligne arret_didier) ;
        approche : il quitte sa route MAINTENANT. (Un geste de la bouche est un ordre de
        David, jamais un arrêt de Didier : décision du 15/11, lot S1.)"""
        if c.action == "lubie":
            self.derniers[ARRET_DIDIER] = now + self.r.get("lubie.delai_refus_s")
            return
        self.derniers[ARRET_DIDIER] = now
        self._journal("arret_didier", f"il quitte sa route pour {phrases.action(c.action, c.cible, c.detail)}",
                      cible=c.cible, kind=c.action)

    def _executer(self, c: Candidat, now: float, origine: str) -> bool:
        """Effets d'une action choisie ; False si elle ne peut pas partir."""
        r = self.r
        if c.action == RIEN:
            return True
        if c.action == "regarder":
            angle = -c.detail["azimut"] * r.get("regard.demi_champ_deg")
            hold = r.get("durees_s.regarder")
            self.sorties.append(("look", {"angle_deg": round(angle, 1), "hold_ms": int(hold * 1000)}))
            self.piste_regardee = c.cible
            self.en_cours = Engagement(c, now, now + hold, origine)
            return True
        if c.action == bug.ACTION:     # l'annonce seule : _suivre_bug lance la séquence
            self.en_cours = Engagement(c, now, now + c.detail["duree_s"], origine)
            return True
        if c.action in ("accueil", "spontanee"):
            seq = self._prochaine_sequence(c.action)
            c.detail["sequence"] = seq.nom
            self.joues[seq.nom] = now
            self._sa_sequence = seq.nom
            self.sorties.append(("animation", seq.nom))
            duree = (seq.duree_s or r.get("durees_s.expression_defaut")) + r.get("durees_s.expression_marge")
            self.en_cours = Engagement(c, now, now + duree, origine)
            return True
        if c.action == "lubie":
            # RÉCLAMÉ (intention publiée par _decider) ET AMORCÉ (regard vers l'objet).
            objet = self.tableau(now).resoudre(c.cible).objet
            if objet is not None and objet.azimut_deg is not None:
                angle = objet.azimut_deg
                hold = r.get("lubie.delai_refus_s") + r.get("durees_s.arret")
                self.sorties.append(("look", {"angle_deg": round(angle, 1), "hold_ms": int(hold * 1000)}))
                c.detail["regard"] = True
            fin = now + r.get("lubie.delai_refus_s") + r.get("durees_s.arret")
            self.en_cours = Engagement(c, now, fin, origine)
            return True
        if c.action == "repartir":
            self._envoyer_go(origine, now)
            if origine == DAVID:
                self._arret_reviens = False   # le go du « reviens » est parti
            self.reprise = None        # il repart : la reprise est caduque
            self.en_cours = Engagement(c, now, now + r.get("durees_s.relais"), origine, accuse=True)
            return True
        # Déplacements via le régisseur (étapes = chat_move successifs).
        if c.action == "approcher":
            etapes = []
            angle = -c.detail["azimut"] * r.get("regard.demi_champ_deg")
            if abs(angle) >= ANGLE_MIN_TOURNER_DEG:
                etapes.append(commande(self.deplacements, "se_tourner_vers", angle_deg=round(angle, 1)))
            etapes.append(commande(self.deplacements, "approcher"))
        elif c.action == "aller_voir":
            objet = self.tableau(now).resoudre(c.cible).objet
            etapes = [commande(self.deplacements, "aller_voir", objet=c.cible,
                               **({"id": objet.id} if objet is not None else {}))]
        elif c.action == "bouche":
            etapes = [c.detail["demande"]]   # TELLE QUELLE (origine comprise) : le chat apparie la réponse
        else:
            return False
        if c.action != "bouche":
            # Lot S1 : la demande au régisseur porte l'origine de qui la fait.
            n = {CHAT_MOVE_NUMERO: c.detail[trajet.PROPOSE]} if trajet.PROPOSE in c.detail else {}
            etapes = [dict(etape, origine=origine, **n) for etape in etapes]
        # Un « aller voir » de DAVID (bouche, ou va_la de la console depuis T158) vers un objet par_etapes.
        loin = self._objet_par_etapes(etapes[-1], now) if origine == DAVID else None
        if loin is not None:
            return self._commencer_approche(c, loin, etapes[-1], now, origine)
        etapes = [approche.marquer_deja_la(etape, self.tableau(now)) for etape in etapes]
        # Une reprise déjà armée ATTEND la fin du geste (_reprise_due) ; sa fin la ré-arme.
        e = Engagement(c, now, now + r.get("durees_s.deplacement_max") * len(etapes), origine, etapes=etapes)
        self.en_cours = e
        self._etape_suivante(e, now)
        return True

    # ================================================================ approche par étapes (S4-d suite)
    def _commencer_approche(self, c: Candidat, o, demande: dict, now: float, origine: str) -> bool:
        """« Aller voir » de David (bouche, ou va_la de la console depuis T158) au-delà de la portée : la suite
        commence (docstring de module, APPROCHE PAR ÉTAPES). Le geste suivi reste `demande`, origine comprise."""
        e = Engagement(c, now, now, origine, approche={"rang": 0, "dit_a": self.dit_a, "distance": o.distance_m, "parcouru": 0.0,
                                                       "derniere": None, "demande": demande,
                                                       "avant": (self.loin_de_sa_route, self.reprise)})
        self._desarmer_reprise("approche par étapes : seul David le relancera")
        self.en_cours = e
        self.loin_de_sa_route = True
        self._noter_geste(demande, corps_etat.GESTE_EN_COURS, None, None, now)
        self._journal("approche", f"« {o.nom} » est {tableau_objets.ou_dit(o) or 'loin'}, au-delà de "
                      f"{tableau_objets.PORTEE_M:g} m : il y va par étapes d'au plus {tableau_objets.ETAPE_MAX_M:g} m, "
                      "et regarde où il en est à chaque arrêt", id=o.id, distance_m=o.distance_m)
        self._envoyer_etape(e, o, now)
        return True

    def _envoyer_etape(self, e: Engagement, o, now: float) -> None:
        a = e.approche
        a["rang"] += 1
        self.dit_a = a["dit_a"]     # l'heure de SON ordre, pas celle d'un autre refusé depuis (T207)
        a["distance"], a["derniere"] = o.distance_m, None
        etape = approche.marquer_deja_la(approche.etape(a["demande"], a["rang"]), self.tableau(now))
        e.accuse, e.t_etape, e.etape, e.nom_ordre = False, now, etape, None
        e.fin_prevue = now + self.r.get("durees_s.deplacement_max")    # borne de CETTE étape
        self._envoyer_ordre(e, etape)

    def _arreter_precedent(self, pourquoi: str, now: float, muet: bool = False) -> Optional[Engagement]:
        """T166 : l'ordre sans effet en remplaçait un autre, qui roule encore, ou va rouler : stop. `muet` : sans réponse, le
        régisseur le lira peut-être encore : stop aussi. -> l'engagement arrêté, que _finir reprend."""
        o = self.ordres.precedent(self.en_cours)
        roulait = o is not None or self.route_state == "goto"
        if not roulait and not muet:
            return None
        self.envoyer_stop(DIDIER, now)
        self._journal("relais_stop", f"{pourquoi}{' alors que le précédent roulait encore' if roulait else ''} → il s'arrête",
                      source="refus", origine=DIDIER)
        return None if o is None else o.engagement

    def _arreter_sans_suivi(self, now: float) -> None:
        """RIEN NE ROULE SANS SUIVI (règle dans didier_jeu/manoeuvre.py) : à chaque tick, le dernier ordre parti n'est plus
        l'engagement en cours (abandonné, ignoré) → stop, et la reprise de ce qui est arrêté. Une manœuvre qu'il ne connaît pas
        (il vient d'être relancé, T270) → un stop, sans reprise : elle peut être un ordre de David, à lui de relancer. Une halte
        n'a pas d'ordre non plus, mais ne dure qu'un tick."""
        o = self.ordres.sans_suivi(self.en_cours)
        if self.ordres.inconnue(self.route_state == "goto", now):
            self.envoyer_stop(DIDIER, now)
            self.pourquoi_courant = "il roulait vers un but qu'il ne connaît pas (relancé ?) : arrêté — dis go"
            self._journal("relais_stop", self.pourquoi_courant, source="suivi", origine=DIDIER)
            self._publier_intention(now)
        if o is None:
            return
        self.envoyer_stop(DIDIER, now)
        self._journal("relais_stop", f"{phrases.demande(o.demande)} : plus suivi → il s'arrête", source="suivi", origine=DIDIER)
        self._armer_fin(o.engagement, now, "déplacement abandonné", arrete=True)

    def _rendre_depart(self, e: Engagement, now: float) -> None:
        """Première étape refusée par le régisseur (T166) : loin_de_sa_route et la reprise d'avant la suite
        reviennent, comme pour un geste simple refusé (silence recompté ; jamais sous un verrou de David)."""
        self.loin_de_sa_route, reprise = e.approche["avant"]
        if reprise is not None and self.reprise is None and not self.verrou_david:
            self.reprise = dict(reprise, silence_depuis=now)

    def _approche_suivante(self, e: Engagement, now: float) -> None:
        """Une étape (pas la dernière) est arrivée : le tableau est RELU, et la suite ne continue
        que si toutes les gardes passent (approche.raison_d_arret)."""
        a, demande = e.approche, e.approche["demande"]
        tableau = self.tableau(now)
        o = tableau.par_id(demande.get("id"))
        raison = approche.raison_d_arret(
            verrou=self.verrou_david, superviseur_absent=self.superviseur_absent(),
            code_corps_sur=self.retenue.refus(self.corps_sur, demande, now, tableau), objet=o, rang=a["rang"],
            ecoule_s=now - e.t_debut, distance_avant=a["distance"])
        if raison is not None:
            self._abandonner_approche(e, raison, now, f"après l'étape {a['rang']}, il renonce ({raison})")
            return
        self._journal("approche", f"étape {a['rang']} finie : « {o.nom} » est {tableau_objets.ou_dit(o)}, "
                      f"il repart vers lui (étape {a['rang'] + 1})", id=o.id, distance_m=o.distance_m,
                      etape=a["rang"] + 1)
        self._envoyer_etape(e, o, now)

    def _abandonner_approche(self, e: Engagement, raison: Optional[str], now: float, pourquoi: str,
                             arrete: Optional[Engagement] = None) -> None:
        """Fin d'une suite sans arriver : ABANDONNÉE (la bouche l'a crue partie, elle a pu rouler),
        avec ce qu'elle a parcouru ; réfractaires et fatigue rendus si rien n'a roulé (1re étape).
        `raison` ne poursuit JAMAIS la tâche de la bouche : codes de la suite (approche.raison_d_arret,
        « sans_suite », « derniere_inconnue », « corps_sur ») ou raison du régisseur préfixée
        (corps_etat.raison_etape). Aucune reprise ne s'arme (loin_de_sa_route)."""
        if e.approche["rang"] <= 1 and not e.approche["parcouru"]:
            self._rendre_refractaires(e)
        self._issue_geste(corps_etat.GESTE_ABANDONNE, raison, e.approche["parcouru"], now)
        self._journal("approche", pourquoi, raison=raison, etape=e.approche["rang"])
        self._finir(now, f"il renonce en route ({raison})", arrete)

    def _prochaine_sequence(self, emploi: str):
        """Rotation déterministe : la séquence jouée il y a le plus longtemps
        (jamais jouée d'abord, dans l'ordre du répertoire)."""
        pool = self.pools[emploi]
        return min(pool, key=lambda s: (self.joues.get(s.nom, -1.0), pool.index(s)))
