"""Contrat de l'ÉTAT DU CORPS (lot S2a, 27/11) — ce que le corps de Didier fait EN CE MOMENT, et pourquoi.

Spec : docs/spec-S2-le-corps-raconte.md §2. Vécu d'origine (séances des 24-26/11) : la bouche disait
« ça y est, je fonce vers la grue » après un go refusé, « la flaque est derrière moi » à tort, parlait
de la grue au banc — chacun devinait l'état du corps depuis SES abonnements (route_state, vitesse,
POI). Désormais : UN état, UN écrivain (le sélecteur de jeu, didier_jeu), des lecteurs (bouche,
réflexion, page scène, journal du jeu) qui lisent la même phrase.

Ce module porte ce que tout le monde doit lire PAREIL : les valeurs du contrat, la RÈGLE qui choisit
la marche et l'unique cause (`etablir`), le lieu (`ici_depuis`, depuis le tableau des objets), la
phrase (`composer`, textes GRAVÉS en test) et l'encodage du topic `corps/etat`
(topics.CORPS_ETAT). L'écrivain ne fait que rassembler les faits (`Faits`) ; il ne compose rien.

Encodage : StringTime LATCHÉ (qos.latched() des DEUX côtés, profondeur 1), msg = JSON
    {"v": 2, "t_ms": <horloge de l'écrivain>, "marche", "cause", "qui_relance", "repart_dans_s",
     "geste": null | {"demande", "etat", "raison", "parcouru_m"[, "reste_m"][, "obstacle"]},
     "ici": {"sur": <nom> | null, "proches": [{"nom", "cote", "distance_m"}]}[,
     "jeu": {"genre": "bug"|"geste", "quoi", "desc", "etat": "en_cours"|"fini"|"coupe"}], "phrase"}
`jeu` (lot I1b, spec I3 §3.3) est FACULTATIF, sans changement de version (comme `reste_m`) : absent ou
null = rien de joué ces JEU_MEMOIRE_S dernières secondes ; un lecteur ancien l'ignore. Genre « geste » (geste
composé, lot L2b) : c'est aussi la RÉPONSE au scénariste, avec `n` (sa proposition ; null si elle vient d'ailleurs),
`raison` (code de theatre_contrats.impro, null sinon) et l'état « refuse », jamais dit dans la phrase ; `ampute`: true si
le corps en a retiré une part, absent sinon.
`suit` (T232) est FACULTATIF de même : true pendant « Suis-moi », absent sinon.
republié à chaque changement (`cle`) et AU PLUS TARD toutes les PERIODE_MAX_S : un lecteur qui
n'a rien reçu depuis PEREMPTION_S tient l'état pour INCONNU (`lire`), jamais pour le dernier vu.

Règles (spec §2, gravées par test) : jamais deux causes (un seul champ, choisi par priorité) ;
le corps sûr passe avant tout le reste ; une source qui manque -> état INCONNU (`marche: empeche`,
`cause: aucune`, « Tu ne sais pas où en est ton corps. ») — jamais un état deviné.

Interprétations écrites (S2a, 27/11 ; la spec ne les tranche pas, sens le plus sûr) :
- « source muette plus de 3 s » : `corps_sur/etat`, `route_state` et `rehearsal/state` ne sont
  publiés qu'au CHANGEMENT (latchés) — leur silence ne prouve rien. La péremption de 3 s porte donc
  sur `corps/etat` lui-même, chez ses lecteurs (`lire`) ; chez l'écrivain, une source JAMAIS reçue
  (ou illisible) rend l'état inconnu, et le tableau des objets garde sa propre péremption
  (objets.PEREMPTION_S, déjà appliquée par le sélecteur : `ici` vide) ;
- les noms d'objets n'ont pas d'article (« flaque », « grue_jaune ») : la phrase les cite entre
  guillemets (« Tu traverses : « flaque ». ») plutôt que d'inventer un genre (« le flaque ») ;
- `qui_relance` vaut null quand rien n'est à relancer (en route, en plein geste) ;
- `sur` : objet dont la distance au centre est ≤ son emprise + SUR_MARGE_M ; emprise inconnue -> 0
  (on ne prétend être sur un objet que de près) ; `proches` : à portée (objets.PORTEE_M), côté connu.
Python PUR, stdlib seulement.
"""
import json
import math
from dataclasses import dataclass, replace
from typing import Optional, Tuple

from theatre_contrats import objets, stringtime
from theatre_contrats.bugs_joues import DESC_MAX_CHARS
from theatre_contrats.chat_move import CHAT_MOVE_DEJA_LA, CHAT_MOVE_DEJA_LA_MODES

VERSION = 2   # T90-a (07/12) : causes corps_sur_attente|coince|pause, phrase de corps_sur_zone

# ---------------------------------------------------------------- valeurs du contrat
EN_ROUTE, ARRETE, GESTE, EMPECHE = "en_route", "arrete", "geste", "empeche"
MARCHES = (EN_ROUTE, ARRETE, GESTE, EMPECHE)

DAVID_STOP_VOIX = "david_stop_voix"
DAVID_STOP_CONSOLE = "david_stop_console"
DAVID_ROUTE_OFF = "david_route_off"
DIDIER_LUBIE = "didier_lubie"
DIDIER_PAUSE = "didier_pause"
DIDIER_STOP = "didier_stop"
GESTE_FINI = "geste_fini"
CORPS_SUR_VERROU = "corps_sur_verrou"
CORPS_SUR_ZONE = "corps_sur_zone"
# T90-a (06/12, étude T90 §7) : la zone ARRET n'est plus une seule situation. CORPS_SUR_ZONE = retenu
# devant, il peut se tourner ; ATTENTE = rien ne bouge (cercle de pivot occupé, ou pivots fermés sur
# cette machine) depuis moins de COINCE_APRES_S ; COINCE = depuis plus, seul David le sort ;
# PAUSE = la durée bornée d'un mouvement (une seconde de calme le relance).
CORPS_SUR_ATTENTE = "corps_sur_attente"
CORPS_SUR_COINCE = "corps_sur_coince"
CORPS_SUR_PAUSE = "corps_sur_pause"
SEANCE_NON_LANCEE = "seance_non_lancee"
AUCUNE = "aucune"
CAUSES = (DAVID_STOP_VOIX, DAVID_STOP_CONSOLE, DAVID_ROUTE_OFF, DIDIER_LUBIE, DIDIER_PAUSE, DIDIER_STOP,
          GESTE_FINI, CORPS_SUR_VERROU, CORPS_SUR_ZONE, CORPS_SUR_ATTENTE, CORPS_SUR_COINCE, CORPS_SUR_PAUSE,
          SEANCE_NON_LANCEE, AUCUNE)
# Causes d'une REPRISE armée du sélecteur (Didier s'est arrêté de lui-même et repartira seul).
REPRISES = (DIDIER_LUBIE, DIDIER_PAUSE, DIDIER_STOP, GESTE_FINI)

QUI_DAVID_CONSOLE, QUI_DAVID, QUI_DIDIER, QUI_PERSONNE = "david_console", "david", "didier", "personne"
QUI_RELANCE = (QUI_DAVID_CONSOLE, QUI_DAVID, QUI_DIDIER, QUI_PERSONNE)

GESTE_EN_COURS, GESTE_ARRIVE, GESTE_ABANDONNE, GESTE_REFUSE = "en_cours", "arrive", "abandonne", "refuse"
GESTE_ETATS = (GESTE_EN_COURS, GESTE_ARRIVE, GESTE_ABANDONNE, GESTE_REFUSE)

# Ce que Didier JOUE (lot I1b) : un bug joué n'est pas une panne, et il le sait. Genre -> état -> phrase (None :
# aucune, ce que le corps n'a pas fait n'est pas à raconter).
JEU_BUG, JEU_GESTE = "bug", "geste"
JEU_EN_COURS, JEU_FINI, JEU_COUPE, JEU_REFUSE = "en_cours", "fini", "coupe", "refuse"
JEU_ANNONCE = "annonce"         # geste accepté en roulant (L4b) : il s'arrête d'abord, rien n'est encore joué
PHRASES_JEU = {
    JEU_BUG: {
        JEU_EN_COURS: "Tu es en train de jouer un faux bug : {desc}.",
        JEU_FINI: "Tu viens de jouer un faux bug : {desc}.",
        JEU_COUPE: "Tu jouais un faux bug ({desc}), coupé avant la fin.",
    },
    JEU_GESTE: {
        JEU_ANNONCE: "Tu t'arrêtes pour jouer : {desc}.",
        JEU_EN_COURS: "Tu es en train de jouer : {desc}.",
        JEU_FINI: "Tu viens de jouer : {desc}.",
        JEU_COUPE: "Tu jouais ({desc}), coupé avant la fin.",
        JEU_REFUSE: None,
    },
}

# Genres du verrou de David (lot S1, R3) : littéraux GRAVÉS avec didier_jeu.relais (test du jeu).
VERROU_CONSOLE, VERROU_ROUTE, VERROU_VOIX = "console", "route", "voix"
VERROU_CAUSE = {VERROU_CONSOLE: (DAVID_STOP_CONSOLE, QUI_DAVID_CONSOLE),
                VERROU_ROUTE: (DAVID_ROUTE_OFF, QUI_DAVID_CONSOLE),
                VERROU_VOIX: (DAVID_STOP_VOIX, QUI_DAVID)}
# « STOP ou GO allumé » (lot L5-2a, D37) : les causes qui disent Didier RETENU PAR DAVID jusqu'au GO,
# et le mot qui les dit. Une seule table pour ses deux lecteurs, la paire STOP / GO de la page scène
# (didier_web.paire_jeu) et le pied de l'écran de la télécommande (telecommande_core.logique).
CAUSES_VERROU = {DAVID_STOP_CONSOLE: "console", DAVID_STOP_VOIX: "voix", DAVID_ROUTE_OFF: "route off"}
# T59 : les causes qui disent Didier RETENU PAR LE CORPS SÛR (verrou ou zone), et le mot qui les dit,
# pour les deux mêmes lecteurs : ni GO (« en route » serait faux) ni STOP (un GO ne le lèverait pas).
CAUSES_CORPS_SUR = (CORPS_SUR_VERROU, CORPS_SUR_ZONE, CORPS_SUR_ATTENTE, CORPS_SUR_COINCE, CORPS_SUR_PAUSE)
MOT_CORPS_SUR = "corps sûr"
# Séance du 09/12 : un arrêt DÉCIDÉ PAR DIDIER (reprise armée) s'affichait « en route » sur la paire et au
# pied ; le mot de sa raison, pour les deux mêmes lecteurs (`arret_de_didier`).
MOTS_REPRISE = {DIDIER_LUBIE: "lubie", DIDIER_PAUSE: "pause", DIDIER_STOP: "il s'est arrêté",
                GESTE_FINI: "geste fini"}

# Corps sûr (`corps_sur/etat`, didier_corps_sur.moteur.etat) : littéraux GRAVÉS avec
# didier_corps_sur.garde et .zones (test qui relit les vrais fichiers). VERROU et DEMARRAGE : rien
# ne bouge tant qu'il n'est pas armé ; zone ARRET (obstacle trop près) ou PAUSE_DUREE (mouvement trop
# long) : il retient les roues, l'état restant ARME.
CORPS_SUR_ETATS = ("DEMARRAGE", "ARME", "VERROU")
CORPS_SUR_ETATS_VERROU = ("DEMARRAGE", "VERROU")
CORPS_SUR_ZONES = ("LIBRE", "RALENTI", "ARRET", "PAUSE_DUREE")
CORPS_SUR_ZONES_ARRET = ("ARRET", "PAUSE_DUREE")
# « Je suis coincé » : retenu en zone ARRET sans pivot possible depuis 10 s (décidé le 06/12).
COINCE_APRES_S = 10.0
# Un objet en travers à cette distance ou plus : dit « plus loin », avec ses mètres (T199).
OBSTACLE_LOIN_M = 5.0

# Chiffres du contrat (spec §2).
PHRASE_MAX_CHARS = 300
PHRASES_MAX = 3
PEREMPTION_S = 3.0          # lecteurs : plus rien reçu depuis -> INCONNU
PERIODE_MAX_S = 2.0         # écrivain : republication au plus tard
GESTE_MEMOIRE_S = 60.0      # le dernier geste fini reste dit pendant
JEU_MEMOIRE_S = 20.0        # un bug joué fini ou coupé reste dit pendant
SUR_MARGE_M = 0.5           # « sur » un objet : distance ≤ emprise + marge
PROCHES_MAX = 2
# Un « aller voir » ARRIVÉ après moins de ce trajet (m) n'est pas dit « arrivé » mais « tu n'as
# presque pas bougé (X m) » (lot S4-f, T118 ; séance du 14/12 : « tout contre le hangar » après
# 0,24 m). « avancer » de 0,2 m demandé n'est pas concerné : il a fait ce qu'on lui demandait.
PRESQUE_IMMOBILE_M = 0.3
# Fin d'un « aller voir » déjà à portée avec pivot (S4-f, C2 : chat_move.CHAT_MOVE_DEJA_LA = "pivot").
DEJA_LA_TOURNE = ", tu t'es seulement tourné vers lui"

PHRASE_INCONNU = "Tu ne sais pas où en est ton corps."


# ---------------------------------------------------------------- formes
@dataclass(frozen=True)
class Proche:
    nom: str
    cote: str                       # objets.COTES
    distance_m: float


@dataclass(frozen=True)
class Ici:
    sur: Optional[str] = None
    proches: Tuple[Proche, ...] = ()


@dataclass(frozen=True)
class Geste:
    """Le dernier geste (spec §2) : `demande` = le payload chat_move tel qu'il est parti."""
    demande: object
    etat: str                       # GESTE_ETATS
    raison: Optional[str] = None
    parcouru_m: Optional[float] = None
    # Lot S4-f (B1) : arrivé au BORD DU CHEMIN (couloir du tracé), l'objet est encore à reste_m (m) ;
    # absent du fil sinon (chat_move.CHAT_MOVE_REPLY_BORD_DU_CHEMIN).
    reste_m: Optional[float] = None
    # T166 : l'objet en travers, quand la raison est CHAT_MOVE_REPLY_OBSTACLE ; absent du fil sinon.
    obstacle: Optional[str] = None
    obstacle_m: Optional[float] = None      # T199 : à combien de mètres, quand on le sait


@dataclass(frozen=True)
class Jeu:
    """La séquence que Didier joue ou vient de jouer (bug joué, geste composé), ou le geste qu'il a refusé."""
    genre: str                      # clés de PHRASES_JEU
    quoi: str                       # id de la séquence
    desc: str                       # ce que le public voit
    etat: str                       # clés de PHRASES_JEU[genre]
    n: Optional[int] = None         # geste : la proposition à laquelle il répond
    raison: Optional[str] = None    # geste : code du refus ou de la coupure
    vu_en_scene: bool = True        # geste coupé sans avoir paru : aucune phrase (pas sur le fil, la phrase y est)
    ampute: bool = False            # geste joué sans une part demandée : la parole qui l'accompagnait ne vaut plus


@dataclass(frozen=True)
class CorpsSur:
    """Ce que le sélecteur retient de `corps_sur/etat`. `pivot_possible` (T90-a) : un pivot pur
    passerait maintenant (cercle de pivot libre, pivots permis sur cette machine) ; absent ou
    illisible = faux (on ne promet jamais un geste)."""
    etat: str
    zone: Optional[str] = None
    cause: str = ""
    pivot_possible: bool = False

    @property
    def verrouille(self) -> bool:
        """Rien ne bouge (VERROU, ou pas encore armé) : un ordre de David y est refusé « corps_sur »."""
        return self.etat in CORPS_SUR_ETATS_VERROU

    @property
    def retient(self) -> bool:
        return self.zone in CORPS_SUR_ZONES_ARRET


@dataclass(frozen=True)
class Faits:
    """Ce que l'écrivain sait, rassemblé tel quel (aucune déduction chez lui) :
    `route_state` None = jamais reçu ; `corps_sur` None = jamais reçu ou illisible ;
    `seance_connue` False = rehearsal/state jamais reçu ou illisible ; `verrou` = genre du verrou
    de David (VERROU_*) ou None ; `reprise` = cause de la reprise armée (REPRISES) ou None ;
    `geste_en_cours` = un déplacement engagé roule ou attend sa réponse ; `immobile_depuis_s` (T90-a) =
    depuis combien de secondes le corps sûr le retient en zone ARRET SANS pivot possible (None sinon)."""
    route_state: Optional[str] = None
    corps_sur: Optional[CorpsSur] = None
    seance_connue: bool = False
    en_seance: bool = False
    arret_vocal: bool = False
    verrou: Optional[str] = None
    reprise: Optional[str] = None
    reprise_cible: Optional[str] = None
    repart_dans_s: Optional[float] = None
    geste_en_cours: bool = False
    geste: Optional[Geste] = None
    ici: Ici = Ici()
    immobile_depuis_s: Optional[float] = None
    jeu: Optional[Jeu] = None
    suit: bool = False              # T232 : le suiveur (follow_state, frais) conduit


@dataclass(frozen=True)
class EtatCorps:
    marche: str
    cause: str
    qui_relance: Optional[str]
    repart_dans_s: Optional[float]
    geste: Optional[Geste]
    ici: Ici
    phrase: str
    jeu: Optional[Jeu] = None
    suit: bool = False              # « Suis-moi » conduit, même route coupée, hors séance ou retenu par le corps sûr

    def en_dict(self) -> dict:
        g = self.geste
        return {"marche": self.marche, "cause": self.cause, "qui_relance": self.qui_relance,
                "repart_dans_s": self.repart_dans_s,
                "geste": None if g is None else {"demande": g.demande, "etat": g.etat, "raison": g.raison,
                                                 "parcouru_m": g.parcouru_m,
                                                 **({} if g.reste_m is None else {"reste_m": g.reste_m}),
                                                 **({} if g.obstacle is None else {"obstacle": g.obstacle}),
                                                 **({} if g.obstacle_m is None else {"obstacle_m": g.obstacle_m})},
                "ici": {"sur": self.ici.sur, "proches": [{"nom": p.nom, "cote": p.cote, "distance_m": p.distance_m}
                                                         for p in self.ici.proches]},
                **({} if self.jeu is None else {"jeu": {"genre": self.jeu.genre, "quoi": self.jeu.quoi,
                                                        "desc": self.jeu.desc, "etat": self.jeu.etat,
                                                        **({} if self.jeu.genre == JEU_BUG else
                                                           {"n": self.jeu.n, "raison": self.jeu.raison}),
                                                        **({"ampute": True} if self.jeu.ampute else {})}}),
                **({"suit": True} if self.suit else {}),
                "phrase": self.phrase}


INCONNU = EtatCorps(EMPECHE, AUCUNE, None, None, None, Ici(), PHRASE_INCONNU)


# ---------------------------------------------------------------- la règle
def etablir(f: Faits) -> EtatCorps:
    """Marche et UNIQUE cause, par priorité (spec §2) : source manquante -> INCONNU ; corps sûr
    (verrou, puis zone) ; suivi de David (`suit`) ; verrou de David (son genre) ; geste en cours (un ordre de David peut
    partir sur une reprise armée : il roule, il n'attend plus) ; reprise armée ; hors séance et à
    l'arrêt ; en route ; sinon arrêté sans cause connue (seul un go de David le relance).
    ValueError sur un genre de verrou ou une reprise hors contrat (erreur de l'écrivain)."""
    if f.route_state is None or f.corps_sur is None or not f.seance_connue:
        # La réponse au scénariste part quand même (le geste y est refusé « corps » ou « en_route »).
        return replace(INCONNU, jeu=f.jeu) if f.jeu is not None and f.jeu.genre == JEU_GESTE else INCONNU
    repart = None
    if f.corps_sur.verrouille:
        marche, cause, qui = EMPECHE, CORPS_SUR_VERROU, QUI_PERSONNE
    elif f.corps_sur.retient:
        marche, cause, qui = EMPECHE, cause_zone(f.corps_sur, f.immobile_depuis_s), QUI_PERSONNE
        if cause == CORPS_SUR_COINCE:
            qui = QUI_DAVID
    elif f.suit:
        # Avant le verrou : « Suis-moi » coupe la route, et tout STOP coupe le suivi. S'il suit, David l'a voulu depuis.
        marche, cause, qui = EN_ROUTE, AUCUNE, None
    elif f.verrou is not None:
        if f.verrou not in VERROU_CAUSE:
            raise ValueError(f"genre de verrou hors contrat : {f.verrou!r}")
        marche, (cause, qui) = ARRETE, VERROU_CAUSE[f.verrou]
    elif f.geste_en_cours or f.route_state == "goto":
        marche, cause, qui = GESTE, AUCUNE, None
    elif f.reprise is not None:
        if f.reprise not in REPRISES:
            raise ValueError(f"cause de reprise hors contrat : {f.reprise!r}")
        marche, cause, qui = ARRETE, f.reprise, QUI_DIDIER
        repart = None if f.repart_dans_s is None else round(max(0.0, f.repart_dans_s), 1)
    elif f.route_state == "on" and not f.arret_vocal:
        marche, cause, qui = EN_ROUTE, AUCUNE, None
    elif not f.en_seance:
        marche, cause, qui = ARRETE, SEANCE_NON_LANCEE, QUI_DAVID_CONSOLE
    else:
        marche, cause, qui = ARRETE, AUCUNE, QUI_DAVID
    phrase = composer(marche, cause, repart, f.geste, f.ici, f.reprise_cible, f.jeu, suit=f.suit)
    return EtatCorps(marche, cause, qui, repart, f.geste, f.ici, phrase, f.jeu, f.suit)


def exploitable(etat: EtatCorps) -> bool:
    """Faux pour INCONNU (illisible, périmé, source manquante, avec ou sans `jeu`) : `empeche` a toujours
    une cause, sauf quand l'écrivain ne sait pas. Un lecteur ne doit pas le lire « arrêté »."""
    return not (etat.marche == EMPECHE and etat.cause == AUCUNE)


def arret_de_didier(etat: EtatCorps) -> Optional[str]:
    """Didier arrêté DE LUI-MÊME (cause de REPRISES) -> « par Didier (lubie) · repart seul dans 4 s »
    (« · repart seul » sans délai connu, rien si personne ne le relance), sinon None. Lu par la paire
    STOP / GO de la page scène et le pied de la télécommande : jamais « en route » quand il est arrêté."""
    if etat.cause not in MOTS_REPRISE:
        return None
    texte = "par Didier (" + MOTS_REPRISE[etat.cause] + ")"
    if etat.qui_relance == QUI_DIDIER:
        texte += " · repart seul" + ("" if etat.repart_dans_s is None else f" dans {math.ceil(etat.repart_dans_s)} s")
    return texte


def cause_zone(corps_sur: CorpsSur, immobile_depuis_s: Optional[float]) -> str:
    """Retenu par le corps sûr armé (`retient` vrai ; T90-a, étude T90 §7) : pause de durée ;
    retenu devant mais libre de se tourner ; tout près depuis moins de 10 s ; coincé depuis 10 s
    ou plus. Lue aussi par le sélecteur pour refuser d'emblée un geste que le corps couperait."""
    if corps_sur.zone == "PAUSE_DUREE":
        return CORPS_SUR_PAUSE
    if corps_sur.pivot_possible:
        return CORPS_SUR_ZONE
    if immobile_depuis_s is not None and immobile_depuis_s >= COINCE_APRES_S:
        return CORPS_SUR_COINCE
    return CORPS_SUR_ATTENTE


def ici_depuis(tableau) -> Ici:
    """`ici` depuis un objets.Tableau (déjà PÉRIMÉ par son lecteur s'il le faut) : `sur` = le plus
    proche objet à moins de son emprise + SUR_MARGE_M ; `proches` = les PROCHES_MAX plus proches
    autres objets à portée dont le côté est connu. Rien n'est recalculé : distances et côtés sont
    ceux de l'écrivain du tableau."""
    connus = sorted((o for o in tableau.objets if o.distance_m is not None),
                    key=lambda o: (o.distance_m, o.id))
    sur = next((o for o in connus if o.distance_m <= (o.emprise_m or 0.0) + SUR_MARGE_M), None)
    proches = tuple(Proche(o.nom, o.cote, round(o.distance_m, 1)) for o in connus
                    if o is not sur and o.a_portee and o.cote in objets.COTES)[:PROCHES_MAX]
    return Ici(sur.nom if sur is not None else None, proches)


def cle(etat: EtatCorps) -> tuple:
    """Ce dont un CHANGEMENT republie tout de suite : tout sauf les nombres qui glissent (reste de
    la reprise, distances, parcours) — ceux-là suivent à la republication suivante (≤ 2 s)."""
    g = etat.geste
    return (etat.marche, etat.cause, etat.qui_relance,
            None if g is None else (json.dumps(g.demande, sort_keys=True, ensure_ascii=False), g.etat, g.raison),
            etat.ici.sur, tuple((p.nom, p.cote) for p in etat.ici.proches), etat.jeu, etat.suit)


# ---------------------------------------------------------------- la phrase (textes gravés en test)
REPART = "Tu repars dans {n} s si personne ne parle."
REPART_SANS_DELAI = "Tu repartiras seul après un silence."
PHRASES_CAUSE = {
    DAVID_STOP_VOIX: ("Tu es arrêté : David t'a dit stop.", "Seul un go de David te relance."),
    DAVID_STOP_CONSOLE: ("Tu es arrêté : David t'a arrêté.", "Seul David te relance ; te dire de continuer ne suffit pas."),
    DAVID_ROUTE_OFF: ("Tu es arrêté : David a coupé ta route.", "Seul David la rouvre ; te dire de continuer ne suffit pas."),
    DIDIER_LUBIE: ("Tu es arrêté, attiré par « {cible} » : c'est toi qui t'es arrêté.", REPART),
    DIDIER_PAUSE: ("Tu es arrêté pour regarder : c'est toi qui t'es arrêté.", REPART),
    DIDIER_STOP: ("Tu es arrêté : c'est toi qui t'es arrêté.", REPART),
    GESTE_FINI: ("Tu es arrêté : ton geste est fini.", REPART),
    CORPS_SUR_VERROU: ("Tu ne peux pas bouger : ton corps est verrouillé par sécurité.",
                       "Il faut le réarmer avant tout."),
    # T90-a (06/12, étude T90 §7) : « Tu repars dès qu'elle te laisse » était FAUX devant un meuble
    # (rien ne s'écarte, il attendait pour rien). Les textes d'ATTENTE et de COINCE sont ceux validés
    # par David ; la pause de durée garde l'ancien sens, vrai pour elle.
    CORPS_SUR_ZONE: ("Tu ne peux pas avancer, quelque chose est trop près devant.", "Tu peux te tourner."),
    CORPS_SUR_ATTENTE: ("Quelque chose est trop près de toi.", "Tu attends que ça s'écarte."),
    CORPS_SUR_COINCE: ("Tu es coincé : quelque chose tout près de toi ne bouge pas.",
                       "Tu ne peux ni avancer, ni tourner, ni reculer.",
                       "Demande à David de te dégager. Ne promets aucun mouvement."),
    CORPS_SUR_PAUSE: ("Tu ne peux pas bouger : ta sécurité t'arrête un instant, tu as bougé trop longtemps "
                      "d'un coup.", "Tu repars dès qu'elle te laisse."),
    # Séance du 29/11 : « tu ne peux pas bouger » était FAUX — hors séance, le sélecteur accepte
    # les ordres de David (aller voir, tour, go) ; il ne prend seulement aucune initiative (R2).
    SEANCE_NON_LANCEE: ("Tu es arrêté : la séance n'est pas lancée.",
                        "Tu ne bouges que si David te le demande."),
}
PHRASE_SUIT = "Tu suis David : il t'a demandé de le suivre."
PHRASE_EN_ROUTE = "Tu roules sur ta route."
PHRASE_GESTE = "Tu es en plein geste : {geste}."
PHRASE_GESTE_SANS_DEMANDE = "Tu es en pleine manœuvre."
PHRASE_ARRETE = ("Tu es arrêté.", "Seul un go de David te relance.")
# Début de la phrase du DERNIER geste fini (`phrase_geste`) ; nommé pour que la porte du vérificateur de
# répliques (didier_vision.ai.verificateur, lot S4-g) s'appuie dessus et non sur une chaîne recopiée.
DEBUT_DERNIER_GESTE = "Ton dernier geste ("
# Raison d'un geste fini sans arriver (codes de chat_move_reply et de route_goto_result, et ceux du
# sélecteur : « annule », « sans_suite », « timeout ») ; inconnue -> RAISON_INCONNUE.
RAISONS_GESTE = {
    "corps_sur": "ton corps est verrouillé par sécurité",
    CORPS_SUR_ZONE: "quelque chose était trop près devant toi",
    CORPS_SUR_ATTENTE: "quelque chose était trop près de toi",
    CORPS_SUR_COINCE: "tu étais coincé",
    "arrete": "tu étais arrêté par David",
    "arret_de_david": "tu étais arrêté par David",
    "sans_superviseur": "personne ne te surveillait",
    "pas_ici": "ce n'est pas ici",
    "hors_atteinte": "c'est trop loin pour un seul geste",
    "hors_seance": "la séance n'était pas lancée",
    "sans_suite": "personne n'a donné suite",
    "annule": "on t'a arrêté en route",
    "cancelled": "on t'a arrêté en route",
    "unknown": "tu ne connais pas cet objet ici",
    "no_position": "tu ne sais pas où il est",
    "no_tour": "il n'y a pas la place d'en faire le tour",
    "too_far": "c'est trop loin",
    "obstacle": "quelque chose est en travers du chemin, et tu ne sais pas contourner",
    "no_pose": "tu ne savais pas où tu étais",
    "route_off_by_david": "David a coupé ta route",
    "corps_indisponible": "ton corps redémarrait",
    "invalid": "la demande était incompréhensible",
    "timeout": "il a duré trop longtemps",
    "stalled": "tu étais bloqué",
    "off_track": "tu étais sorti de ta route",
    "max_travel": "tu as fait trop de chemin sans arriver",
    # Approche par étapes d'un objet lointain (S4-d suite, 10/12) : la suite s'arrête en route.
    "objet_perdu": "tu ne sais plus où il est",
    "sans_progres": "tu ne t'en rapprochais plus",
    "etapes_max": "c'était plus loin que prévu, tu t'es arrêté en route",
    "etapes_duree": "c'était plus loin que prévu, tu t'es arrêté en route",
    # Le régisseur n'a pas dit si l'étape arrivée était la dernière (relecture Fable T115) : sens
    # sûr, la suite s'arrête là, jamais « arrivé ».
    "derniere_inconnue": "tu ne savais plus si tu étais arrivé",
    # « Aller voir » déjà à portée (S4-f, chat_move.CHAT_MOVE_REPLY_DEJA_LA).
    "deja_la": "tu y étais déjà",
}
RAISON_INCONNUE = "pour une raison que tu ne connais pas"
# Abandon d'une ÉTAPE d'approche par le régisseur ou la route (relecture Fable T115, point 1) : la
# raison du régisseur (« stalled », « timeout », « too_far »…) est PRÉFIXÉE. Sans préfixe, la bouche
# (didier_vision MoveTask.CONTINUE_REASONS) poursuivait sa tâche : le LLM réémettait « aller voir »,
# lu comme un ordre neuf de David, et la suite repartait seule, compteurs (étapes, durée) remis à
# zéro. Préfixée, la raison FERME la tâche (abandon dit une fois) ; son texte reste celui de la
# raison d'origine (raison_dite).
PREFIXE_ETAPE = "etape_"


def raison_etape(raison) -> str:
    """La raison d'abandon d'une suite par étapes pour une raison venue du régisseur ou de la
    route : « stalled » -> « etape_stalled » ; illisible -> « etape_inconnue »."""
    return PREFIXE_ETAPE + (raison if isinstance(raison, str) and raison else "inconnue")


def raison_dite(code) -> str:
    """Une raison de fin de geste en clair (RAISONS_GESTE), préfixe d'étape compris (raison_etape :
    le texte de la raison d'origine) ; inconnue -> RAISON_INCONNUE."""
    if not isinstance(code, str):
        return RAISON_INCONNUE
    if code.startswith(PREFIXE_ETAPE) and code not in RAISONS_GESTE:
        code = code[len(PREFIXE_ETAPE):]
    return RAISONS_GESTE.get(code, RAISON_INCONNUE)
COTES_TETE = {"devant": "devant toi", "gauche": "sur ta gauche", "droite": "sur ta droite",
              "derriere": "derrière toi"}


def nom_plat(nom) -> str:
    """Un nom d'objet en mots : « grue_jaune » -> « grue jaune » ; plafonné comme un nom du tableau
    (objets.NOM_MAX_CHARS) : il peut venir d'un autre processus (demande d'un geste)."""
    return str(nom).replace("_", " ").strip()[:objets.NOM_MAX_CHARS]


def nom_dit(nom) -> str:
    """Un nom d'objet tel que la phrase le cite, entre guillemets (pas d'article inventé)."""
    return f"« {nom_plat(nom)} »"


def _nombre(v) -> Optional[float]:
    return objets.nombre_fini(v)


def _metres(v: float) -> str:
    return f"{v:.1f}".replace(".", ",") + " m"


def obstacle_dit(nom, metres=None) -> str:
    """La raison d'un refus « obstacle », l'objet nommé (T166) : la même pour la bouche et pour corps/etat.
    Loin (OBSTACLE_LOIN_M), il se dit avec sa distance, jamais comme s'il était devant lui (T199)."""
    metres = _nombre(metres)
    if metres is not None and metres >= OBSTACLE_LOIN_M:
        return (f"{nom_dit(nom)} est sur le trajet, plus loin, à environ {round(metres):d} m, sans doute hors de ta vue, "
                "et tu ne sais pas contourner")
    return f"{nom_dit(nom)} est en travers du chemin, et tu ne sais pas contourner"


def geste_dit(demande) -> str:
    """La demande d'un geste en mots (« aller voir « banc » », « tourner de 90° à gauche ») ;
    "un geste" si elle est illisible (le payload vient d'un autre processus)."""
    if not isinstance(demande, dict):
        return "un geste"
    cmd, objet = demande.get("cmd"), demande.get("objet")
    if cmd == "aller_voir" and isinstance(objet, str):
        return f"aller voir {nom_dit(objet)}"
    if cmd == "tour_de" and isinstance(objet, str):
        return f"faire le tour de {nom_dit(objet)}"
    if cmd == "tourner_vers" and isinstance(objet, str):
        return f"te tourner vers {nom_dit(objet)}"
    angle = _nombre(demande.get("angle_deg"))
    if cmd == "tourner" and angle is not None and angle != 0:
        return f"tourner de {abs(angle):g}° à {'gauche' if angle > 0 else 'droite'}"
    metres = _nombre(demande.get("metres"))
    if cmd == "avancer" and metres is not None:
        return f"avancer de {_metres(metres)}"
    return "un geste"


def presque_immobile(demande, parcouru_m) -> bool:
    """Un « aller voir » arrivé après moins de PRESQUE_IMMOBILE_M (S4-f) : à dire comme tel, jamais
    comme une arrivée simple. Parcours inconnu ou autre geste : False."""
    return (isinstance(demande, dict) and demande.get("cmd") == "aller_voir"
            and isinstance(parcouru_m, (int, float)) and not isinstance(parcouru_m, bool)
            and 0 <= parcouru_m < PRESQUE_IMMOBILE_M)


def phrase_geste(g: Geste) -> Optional[str]:
    """Le dernier geste FINI en une phrase (le geste en cours est dit par la marche). SEULE rédaction
    d'une fin de geste : la bouche la reçoit telle quelle (MoveTask, T135). Un pivot ne dit pas de
    distance : le chemin parcouru n'a pas de sens pour lui."""
    quoi = f"{DEBUT_DERNIER_GESTE}{geste_dit(g.demande)})"
    raison = raison_dite(g.raison) if g.obstacle is None else obstacle_dit(g.obstacle, g.obstacle_m)
    pivot = isinstance(g.demande, dict) and g.demande.get("cmd") in ("tourner", "tourner_vers")
    apres = "" if g.parcouru_m is None or pivot else f" après {_metres(g.parcouru_m)}"
    mode = g.demande.get(CHAT_MOVE_DEJA_LA) if isinstance(g.demande, dict) else None
    if g.etat == GESTE_ARRIVE and mode in CHAT_MOVE_DEJA_LA_MODES:
        # S4-f (C2) : « aller voir » déjà à portée, une arrivée à 0 m — jamais « tu n'as presque pas bougé ».
        return f"{quoi} est fini : tu y étais déjà{DEJA_LA_TOURNE if mode == 'pivot' else ''}."
    if g.etat == GESTE_ARRIVE and g.reste_m is not None:
        # S4-f (B1) : arrêté au bord du couloir du tracé, l'objet est plus loin — jamais « arrivé ».
        # T132 : « avancer » raccourci au même bord, reste_m = les mètres non faits.
        manque = (f"il te manquait {_metres(g.reste_m)}" if isinstance(g.demande, dict)
                  and g.demande.get("cmd") == "avancer" else f"il est encore à {_metres(g.reste_m)}")
        return f"{quoi} est fini : tu t'es arrêté au bord du chemin{apres}, {manque}."
    if g.etat == GESTE_ARRIVE and presque_immobile(g.demande, g.parcouru_m):
        return f"{quoi} est fini : tu n'as presque pas bougé ({_metres(g.parcouru_m)})."
    if g.etat == GESTE_ARRIVE:
        return f"{quoi} est fini : tu es arrivé{apres}."
    if g.etat == GESTE_ABANDONNE:
        return f"{quoi} a été abandonné{apres} : {raison}."
    if g.etat == GESTE_REFUSE:
        return f"{quoi} a été refusé, tu n'as pas bougé : {raison}."
    return None


def _phrases_ici(ici: Ici, en_mouvement: bool) -> list:
    out = []
    if ici.sur is not None:
        out.append(f"{'Tu traverses' if en_mouvement else 'Tu es dessus ou tout contre'} : {nom_dit(ici.sur)}.")
    morceaux = []
    for p in ici.proches:
        loin = "à moins d'un mètre" if p.distance_m < 1.0 else f"à {round(p.distance_m):d} m"
        morceaux.append(f"{COTES_TETE.get(p.cote, 'près de toi')} {loin} : {nom_dit(p.nom)}")
    if morceaux:
        texte = " ; ".join(morceaux)
        out.append(texte[0].upper() + texte[1:] + ".")
    return out


def composer(marche: str, cause: str, repart_dans_s: Optional[float] = None, geste: Optional[Geste] = None,
             ici: Ici = Ici(), reprise_cible: Optional[str] = None, jeu: Optional[Jeu] = None, suit: bool = False) -> str:
    """La phrase (spec §2) : une à PHRASES_MAX phrases, PHRASE_MAX_CHARS au plus. Ordre de
    priorité : l'état et sa cause, le bug EN COURS, le dernier geste fini, le bug fini ou coupé, l'objet sous
    Didier, les objets proches — ce qui déborde est retiré par la FIN, jamais coupé au milieu d'une phrase."""
    if marche not in MARCHES or cause not in CAUSES:
        raise ValueError(f"marche/cause hors contrat : {marche!r}/{cause!r}")
    if cause in PHRASES_CAUSE:
        n = None if repart_dans_s is None else max(0, round(repart_dans_s))
        cible = nom_plat(reprise_cible) if reprise_cible else "quelque chose"
        phrases = [p.replace("{cible}", cible) for p in PHRASES_CAUSE[cause]]
        if phrases[-1] == REPART:
            phrases[-1] = REPART_SANS_DELAI if n is None else REPART.format(n=n)
    elif marche == EN_ROUTE:
        phrases = [PHRASE_SUIT if suit else PHRASE_EN_ROUTE]
    elif marche == GESTE:
        en_cours = geste is not None and geste.etat == GESTE_EN_COURS
        phrases = [PHRASE_GESTE.format(geste=geste_dit(geste.demande)) if en_cours else PHRASE_GESTE_SANS_DEMANDE]
    else:
        phrases = list(PHRASE_ARRETE)
    dit = phrase_geste(geste) if geste is not None and marche != GESTE else None
    modele = None if jeu is None or not jeu.vu_en_scene else PHRASES_JEU[jeu.genre][jeu.etat]
    joue = None if jeu is None or modele is None else modele.format(desc=jeu.desc)
    # Pendant qu'il le joue, le bug passe avant le dernier geste (à l'arrêt, l'état prend déjà deux phrases).
    suite = (joue, dit) if jeu is not None and jeu.etat == JEU_EN_COURS else (dit, joue)
    phrases += [p for p in suite if p is not None]
    phrases += _phrases_ici(ici, marche in (EN_ROUTE, GESTE))
    phrases = phrases[:PHRASES_MAX]
    while len(phrases) > 1 and len(" ".join(phrases)) > PHRASE_MAX_CHARS:
        phrases.pop()
    texte = " ".join(phrases)
    return texte if len(texte) <= PHRASE_MAX_CHARS else texte[:PHRASE_MAX_CHARS - 1] + "…"


# ---------------------------------------------------------------- encodage
def encoder(etat: EtatCorps, t_ms: int) -> str:
    """Payload StringTime de `corps/etat` (forme en tête de module)."""
    return json.dumps(dict({"v": VERSION, "t_ms": int(t_ms)}, **etat.en_dict()), ensure_ascii=False)


def _geste_lu(d) -> Optional[Geste]:
    if not isinstance(d, dict) or d.get("etat") not in GESTE_ETATS:
        return None
    raison = d.get("raison") if isinstance(d.get("raison"), str) else None
    parcouru, reste = _nombre(d.get("parcouru_m")), _nombre(d.get("reste_m"))
    return Geste(d.get("demande"), d["etat"], raison, parcouru if parcouru is not None and parcouru >= 0 else None,
                 reste if reste is not None and reste >= 0 else None,
                 d["obstacle"] if isinstance(d.get("obstacle"), str) and d["obstacle"].strip() else None,
                 _nombre(d.get("obstacle_m")))


def _jeu_lu(d) -> Optional[Jeu]:
    if not isinstance(d, dict) or not isinstance(d.get("genre"), str) or not isinstance(d.get("etat"), str) \
            or d["etat"] not in PHRASES_JEU.get(d["genre"], {}):
        return None
    quoi, desc = d.get("quoi"), d.get("desc")
    if not (isinstance(quoi, str) and quoi and isinstance(desc, str) and desc.strip()):
        return None
    n, raison = d.get("n"), d.get("raison")
    return Jeu(d["genre"], quoi, desc[:DESC_MAX_CHARS], d["etat"], n if type(n) is int else None,
               raison if isinstance(raison, str) else None, ampute=d.get("ampute") is True)


def _ici_lu(d) -> Ici:
    if not isinstance(d, dict):
        return Ici()
    sur = d.get("sur") if isinstance(d.get("sur"), str) and d.get("sur").strip() else None
    proches = []
    for p in d.get("proches") if isinstance(d.get("proches"), list) else []:
        if not isinstance(p, dict) or not isinstance(p.get("nom"), str) or p.get("cote") not in objets.COTES:
            continue
        dist = _nombre(p.get("distance_m"))
        if dist is not None and dist >= 0:
            proches.append(Proche(p["nom"][:objets.NOM_MAX_CHARS], p["cote"], dist))
    return Ici(sur[:objets.NOM_MAX_CHARS] if sur else None, tuple(proches[:PROCHES_MAX]))


def decoder(raw) -> EtatCorps:
    """Payload de `corps/etat` -> EtatCorps, TOLÉRANT : il ne lève jamais. Enveloppe, marche ou
    cause illisibles -> INCONNU (jamais un état deviné) ; champ facultatif faux -> sa valeur sûre
    (pas de geste, rien autour, pas de délai) ; phrase absente, trop longue ou vide -> recomposée
    depuis les champs lus."""
    try:
        v = stringtime.loads(raw)
    except (ValueError, TypeError):
        return INCONNU
    if not isinstance(v, dict) or v.get("v") != VERSION or v.get("marche") not in MARCHES \
            or v.get("cause") not in CAUSES:
        return INCONNU
    qui = v.get("qui_relance") if v.get("qui_relance") in QUI_RELANCE else None
    repart = _nombre(v.get("repart_dans_s"))
    repart = repart if repart is not None and repart >= 0 else None
    geste, ici, jeu = _geste_lu(v.get("geste")), _ici_lu(v.get("ici")), _jeu_lu(v.get("jeu"))
    suit, phrase = v.get("suit") is True, v.get("phrase")
    if not isinstance(phrase, str) or not phrase.strip() or len(phrase) > PHRASE_MAX_CHARS:
        phrase = composer(v["marche"], v["cause"], repart, geste, ici, jeu=jeu, suit=suit)
    return EtatCorps(v["marche"], v["cause"], qui, repart, geste, ici, phrase, jeu, suit)


def lire(raw, recu_t: Optional[float], now: float) -> EtatCorps:
    """Ce qu'un LECTEUR doit croire à `now` : le dernier `corps/etat` reçu à `recu_t` s'il a
    moins de PEREMPTION_S (l'écrivain republie au plus tard toutes les PERIODE_MAX_S), sinon
    INCONNU — un écrivain mort ou figé ne laisse jamais un vieil état passer pour l'actuel."""
    if raw is None or recu_t is None or now - recu_t > PEREMPTION_S:
        return INCONNU
    return decoder(raw)


def lire_corps_sur(payload) -> Optional[CorpsSur]:
    """`corps_sur/etat` (dict JSON du nœud corps_sur, déjà décodé) -> CorpsSur, ou None s'il est
    illisible (état hors contrat) : l'écrivain garde alors le précédent et le journalise."""
    if not isinstance(payload, dict) or payload.get("etat") not in CORPS_SUR_ETATS:
        return None
    zone = payload.get("zone") if payload.get("zone") in CORPS_SUR_ZONES else None
    cause = payload.get("cause") if isinstance(payload.get("cause"), str) else ""
    return CorpsSur(payload["etat"], zone, cause, payload.get("pivot_possible") is True)
