"""Contrat du TABLEAU DES OBJETS (lot O0, 18/11) — ce que Didier sait des objets EN CE MOMENT.

Étude : docs/etudes/etude-objets-vus-et-carte.md §6 (modèle cible), décisions de David du 18/11.
Panne d'origine (séance du 15/11, 21:29) : Didier vers x = 14 dit « le banc est là » et roule
22 m — la bouche, le sélecteur et la régie avaient chacun SA représentation des objets, sans
identifiant commun. Désormais : UN tableau, UN écrivain (`didier_perception/objets_node`),
quatre lecteurs (bouche, réflexion, sélecteur, régie) qui parlent du même objet par son `id`.

Ce module porte ce que tout le monde doit lire PAREIL : la forme d'un objet, l'encodage du
topic `scene/objets` (topics.SCENE_OBJETS), la clé de correspondance des noms
(`normaliser_nom`, LA seule du dépôt) et la résolution d'un nom dit (`resoudre`, §6.3). La
logique de l'ÉCRIVAIN (fusion des sources, noms uniques, péremption, champ de la caméra,
règle `atteignable`) vit dans `didier_perception.tableau` : les lecteurs ne recalculent
JAMAIS une distance, un azimut ni l'atteignabilité — ils lisent les champs.

Encodage : StringTime LATCHÉ (qos.latched() des DEUX côtés), msg = JSON
    {"v": 1, "t_ms": <horloge murale de l'écrivain>,
     "pose": {"repere", "x", "y", "cap_deg"} | null,
     "objets": [<objet>, …]}   trié par distance croissante (inconnue en dernier)
Pourquoi du JSON et pas un message typé (règle du 11/11, README) : le tableau est un ÉTAT
SÉMANTIQUE (noms, descriptions, sources) destiné à des modèles de langage et au sélecteur, de
même nature que `rehearsal/objects` ; les MESURES (pose, et demain lidar et caméra) restent
typées en amont de l'écrivain. Un message typé imposerait de reconstruire theatre_interfaces
partout pour un état que personne ne trace. À rouvrir si un outil doit le tracer.

Un objet (§6.2) : {"id", "nom", "desc", "alias", "sources", "repere", "x", "y", "sigma_m",
"emprise_m", "azimut_deg", "distance_m", "cote", "en_vue", "vu_il_y_a_s", "tour", "atteignable",
"par_etapes"} ;
`x`, `y`, `emprise_m`, `azimut_deg`, `distance_m`, `cote`, `vu_il_y_a_s` peuvent valoir null
(position tombée, taille inconnue, pose inconnue, jamais vu). `emprise_m` = rayon d'EMPRISE au
sol de l'objet autour de (x, y) — majorant de sa géométrie de collision — ; null = taille
inconnue (la régie prend alors une borne prudente pour s'arrêter devant, revue O1 du 19/11).
Lot S4-f (14/12, T118) : un objet de carte qui a une emprise RECTANGLE (theatre_contrats.emprise)
a `distance_m` prise à son BORD (0 dessus) et `emprise_m` = 0 : il ne reste rien à retrancher —
les lecteurs qui jugent « sur l'objet » par distance_m ≤ emprise_m + marge restent justes.
`distance_m` est publiée au cm (relecture adverse C2 : le sélecteur juge « déjà là » dessus, `deja_la`).
`atteignable` = position sûre ET à portée (≤ PORTEE_M) : un seul geste ; `par_etapes` (S4-d suite,
10/12) = position sûre, AU-DELÀ de la portée et pas plus loin que GOTO_MAX_DISTANCE_M : on y va par
étapes (cf. ETAPE_MAX_M). Les deux
s'excluent ; absents ou faux sur le fil -> False (défaut sûr : refusé comme avant).

Robustesse du décodeur (revue O1, 19/11) : le payload vient d'un autre processus ; un nombre
absurde (entier de 400 chiffres : `math.isfinite` lève OverflowError ; NaN, infini ; au-delà de
NOMBRE_MAX en valeur absolue) n'est JAMAIS une exception : le champ retombe sur sa valeur SÛRE
et il est COMPTÉ (`Tableau.anomalies`) ; `avertissement(tableau)` rend la phrase que chaque
lecteur journalise. Python PUR, stdlib seulement.
"""
import json
import math
import unicodedata
from dataclasses import dataclass, field
from typing import Optional, Tuple

from theatre_contrats import stringtime


VERSION = 1
SOURCES = ("carte", "vu")
# monde = carte (sim, lieu préparé) ; odom = vu, robot doté d'une odométrie ; robot = vu, robot
# SANS odométrie (position relative au robot tant qu'il ne bouge pas — jamais une cible).
REPERES = ("monde", "odom", "robot")
COTES = ("devant", "gauche", "droite", "derriere")
# Portée d'un déplacement vers un objet (m) : la borne posée le 15/11, désormais À UN SEUL
# ENDROIT (§6.5) — l'écrivain s'en sert pour `atteignable`, `resoudre` pour « à portée ».
PORTEE_M = 10.0

# Approche PAR ÉTAPES d'un objet connu au-delà de la portée (S4-d suite, 10/12 ; étude S4 §10).
# Décision du 09/12 au soir : plus de refus a priori — Didier y va, par étapes bornées, et
# RÉÉVALUE à chaque étape (le tableau relu : objet toujours là, position toujours sûre, plus
# proche qu'avant). La borne de 10 m était une précaution de précision de visée, pas de sécurité :
# les roues restent gardées par le corps sûr et par les bornes de goto.py (40 m, délai
# max(60 s, distance / 0,1 m/s) depuis T157, 1,5 ×). Chaque étape est un « aller voir » ordinaire au régisseur, marqué `etape` (son rang,
# 1, 2…) : le régisseur s'arrête alors à max(arrêt normal, distance − ETAPE_MAX_M) de l'objet —
# une étape avance d'au plus ETAPE_MAX_M, la dernière finit devant lui. Le sélecteur est seul
# à enchaîner (didier_jeu.selecteur, `approche`) ; ces bornes sont lues là, jamais recopiées.
# Borne de distance d'un « aller voir » au régisseur (m) : au-delà, goto.py refuse (« too_far »).
# SOURCE UNIQUE (relecture Fable T115, point 2) : didier_rehearsal.contracts.GOTO_MAX_DISTANCE_M la
# reprend telle quelle, et l'écrivain du tableau ne dit `par_etapes` qu'en deçà — un objet plus
# loin est refusé d'emblée (« pas_ici ») au lieu d'un « j'y vais » suivi de « too_far » en boucle.
GOTO_MAX_DISTANCE_M = 40.0
ETAPE_MAX_M = PORTEE_M        # une étape avance d'au plus 10 m
ETAPES_MAX = 5                # déplacements d'une suite, la dernière étape comprise (40 m / 10 + 1)
ETAPES_DUREE_MAX_S = 300.0    # aucune étape ne part plus de 300 s après le début de la suite
ETAPE_PROGRES_MIN_M = 1.0     # une étape qui ne rapproche pas d'au moins 1 m arrête la suite

# « Aller voir » DÉJÀ À PORTÉE (lot S4-f, 14/12, T118 ; chat_move.CHAT_MOVE_REPLY_DEJA_LA) : la règle
# UNIQUE (`deja_la`), lue par le sélecteur seul (décision du 14/12, plus de garde dans la bouche). Bord à
# DEJA_LA_M au plus = l'arrêt d'« aller voir » le plus court (didier_rehearsal.contracts.GOTO_STANDOFF_M,
# 1,5 m) + DEJA_LA_MARGE_M (il roulerait moins de 0,5 m) ; égalité gravée en test. Pas devant lui (azimut
# au-delà de DEJA_LA_FACE_DEG) : il se tourne seulement vers lui ; à moins de DEJA_LA_DESSUS_M du bord
# (dessus), aucun cap n'a de sens : pas de pivot.
DEJA_LA_MARGE_M = 0.5
DEJA_LA_M = 2.0
DEJA_LA_FACE_DEG = 30.0
DEJA_LA_DESSUS_M = 0.3

# « Vu de ses yeux » (§6.2) : observé par la caméra il y a moins de VU_RECENT_S secondes. LA valeur
# unique : l'écrivain en tire `en_vue` pour un objet vu (didier_perception.tableau.EN_VUE_VU_S), les
# lecteurs `Objet.vu_de_ses_yeux` — la bouche ne dit « tu vois » QUE de ceux-là (lot S4-c, T93 :
# en sim, `en_vue` d'un objet de carte veut dire « dans le cône de la caméra d'après la carte »,
# pas « reconnu dans l'image »).
VU_RECENT_S = 3.0

# Statuts de `resoudre` (§6.3).
ICI = "ici"            # en vue ou à portée : on peut en parler comme de « celui-là »
PAS_ICI = "pas_ici"    # connu (carte, ou vu plus tôt) mais ni en vue ni à portée
INCONNU = "inconnu"

# Péremption du tableau CHEZ LES LECTEURS (s) : l'écrivain republie toutes les secondes
# (objets_node.PERIODE_S) ; trois publications manquées = écrivain mort ou figé -> tableau VIDE,
# jamais un azimut ni une position d'il y a longtemps (revue O1, 19/11). LA valeur unique : bouche,
# réflexion, sélecteur et régie la lisent ici.
PEREMPTION_S = 3.0

# Plafonds du décodeur : le tableau part au LLM, un écrivain fou ne doit pas le noyer.
OBJETS_MAX = 64
# Au-delà (m, °, s), un nombre du fil est absurde : champ ramené à son défaut sûr et compté.
NOMBRE_MAX = 1.0e6
NOM_MAX_CHARS = 40
DESC_MAX_CHARS = 60

# Articles retirés EN TÊTE par normaliser_nom (« les anneaux », « l'eau ») — jamais au milieu.
ARTICLES = frozenset(("le", "la", "les", "l", "un", "une", "des", "du", "de", "d", "au", "aux"))


def normaliser_nom(texte) -> str:
    """Clé de correspondance d'un nom d'objet : minuscules, sans accents, ponctuation et `_` en
    espaces, articles de tête retirés. « Les Anneaux ! » -> "anneaux" ; "table_basse" ->
    "table basse" ; « l'eau » -> "eau". Non-chaîne -> "" (le texte vient souvent d'un LLM).
    LA clé du dépôt : route.normalize_name (régie) et stage.normalize_object_name (bouche) en
    sont des alias depuis O0 — deux copies avaient fini « gravées des deux côtés »."""
    if not isinstance(texte, str):
        return ""
    decompose = unicodedata.normalize("NFKD", texte.lower())
    plat = "".join(c for c in decompose if not unicodedata.combining(c))
    mots = "".join(c if c.isalnum() else " " for c in plat).split()
    while mots and mots[0] in ARTICLES:
        mots.pop(0)
    return " ".join(mots)


def cote(azimut_deg: float) -> str:
    """Côté d'un azimut RELATIF (°, + = gauche, REP 103) : devant si |a| ≤ 45, gauche jusqu'à
    135, droite jusqu'à −135, derrière sinon. Le même découpage pour l'écrivain et les phrases."""
    if abs(azimut_deg) <= 45.0:
        return "devant"
    if 45.0 < azimut_deg <= 135.0:
        return "gauche"
    if -135.0 <= azimut_deg < -45.0:
        return "droite"
    return "derriere"


# Les mots pour les gens : alias des passants, et refus qui le dit quand aucun n'est situé.
GENS = ("passant", "gens", "personne", "personnes", "quelqu'un", "passants", "passante", "public", "monsieur", "dame")
PASSANT = "passant/"      # début d'`id` d'une personne vue par la caméra (didier_perception.tableau)


@dataclass(frozen=True)
class Objet:
    id: str
    nom: str
    desc: str = ""
    alias: Tuple[str, ...] = ()
    sources: Tuple[str, ...] = ("carte",)
    repere: str = "monde"
    x: Optional[float] = None
    y: Optional[float] = None
    sigma_m: float = 0.0
    emprise_m: Optional[float] = None
    azimut_deg: Optional[float] = None
    distance_m: Optional[float] = None
    cote: Optional[str] = None
    en_vue: bool = False
    vu_il_y_a_s: Optional[float] = None
    tour: bool = False
    atteignable: bool = False
    par_etapes: bool = False          # position sûre, au-delà de PORTEE_M : par étapes (S4-d suite)

    @property
    def passant(self) -> bool:
        """Quelqu'un que la caméra voit (T282), pas un objet."""
        return self.id.startswith(PASSANT)

    @property
    def a_portee(self) -> bool:
        """À portée d'un déplacement (distance connue ≤ PORTEE_M), qu'il soit en vue ou non."""
        return self.distance_m is not None and self.distance_m <= PORTEE_M

    @property
    def ici(self) -> bool:
        return self.en_vue or self.a_portee

    @property
    def arret_compris(self) -> bool:
        """S'arrêter pour lui se comprend-il de l'extérieur ? À portée et pas derrière (T161, T130 : arrêts
        du 25/12 pour un pigeon à 17 m, du 17/12 pour un éléphant dépassé). Distance ou côté inconnu : non."""
        return self.a_portee and self.cote in ("devant", "gauche", "droite")

    @property
    def vu_de_ses_yeux(self) -> bool:
        """Reconnu par la caméra il y a moins de VU_RECENT_S s ; un objet de carte « en vue »
        (dans le champ d'après la carte) ne l'est PAS (lot S4-c, T93)."""
        return "vu" in self.sources and self.vu_il_y_a_s is not None and self.vu_il_y_a_s < VU_RECENT_S

    def cles(self) -> frozenset:
        """Clés normalisées par lesquelles on peut le désigner (nom + alias)."""
        return frozenset(k for k in (normaliser_nom(t) for t in (self.nom,) + self.alias) if k)

    def en_dict(self) -> dict:
        return {"id": self.id, "nom": self.nom, "desc": self.desc, "alias": list(self.alias),
                "sources": list(self.sources), "repere": self.repere, "x": self.x, "y": self.y,
                "sigma_m": self.sigma_m, "emprise_m": self.emprise_m, "azimut_deg": self.azimut_deg, "distance_m": self.distance_m,
                "cote": self.cote, "en_vue": self.en_vue, "vu_il_y_a_s": self.vu_il_y_a_s,
                "tour": self.tour, "atteignable": self.atteignable, "par_etapes": self.par_etapes}


@dataclass(frozen=True)
class Pose:
    repere: str
    x: float
    y: float
    cap_deg: float


@dataclass(frozen=True)
class Resolution:
    statut: str                       # ICI | PAS_ICI | INCONNU
    objet: Optional[Objet] = None


@dataclass(frozen=True)
class Tableau:
    objets: Tuple[Objet, ...] = ()
    pose: Optional[Pose] = None
    t_ms: int = 0
    rejetes: int = 0                  # objets illisibles écartés au décodage (journalisés par le lecteur)
    anomalies: int = 0                # champs absurdes ramenés à leur défaut sûr (idem)
    _par_id: dict = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self):
        self._par_id.update({o.id: o for o in self.objets})

    def par_id(self, id_) -> Optional[Objet]:
        return self._par_id.get(id_) if isinstance(id_, str) else None

    def resoudre(self, texte) -> Resolution:
        return resoudre(self, texte)


VIDE = Tableau()


def resoudre(tableau: Tableau, texte) -> Resolution:
    """Règle UNIQUE « le banc dont on parle, c'est lequel ? » (§6.3, étapes 1, 3 et 4 ; l'étape 2,
    la désignation à la demande par la caméra, arrive avec O2) :
      1. correspondance normalisée EXACTE sur le nom et les alias (ou l'`id` tel quel), parmi les
         objets en vue ou à portée ; plusieurs -> ceux À PORTÉE d'abord (S4-d suite, séance du
         09/12 : « regarde le banc » visait un banc lointain seulement « dans le champ » d'après
         la carte), puis le plus proche de l'axe du regard ;
      3. sinon, connu mais loin ou hors champ -> PAS_ICI avec le plus proche (sa distance et son
         côté sont dans l'objet : Didier peut le DIRE, il ne part pas) ;
      4. sinon INCONNU. Rien de flou : un nom mal compris n'est jamais deviné."""
    if isinstance(texte, str) and texte in tableau._par_id:
        o = tableau._par_id[texte]
        return Resolution(ICI if o.ici else PAS_ICI, o)
    cle = normaliser_nom(texte)
    if not cle:
        return Resolution(INCONNU)
    candidats = [o for o in tableau.objets if cle in o.cles()]
    if not candidats:
        return Resolution(INCONNU)
    ici = [o for o in candidats if o.ici]
    if ici and all(o.passant for o in ici):
        # « Les gens » : le plus proche, jamais passer à côté de lui pour un autre plus loin (T282). Son nom exact d'abord.
        return Resolution(ICI, min(ici, key=lambda o: (normaliser_nom(o.nom) != cle, o.distance_m is None, o.distance_m or 0.0, o.id)))
    if ici:
        return Resolution(ICI, min(ici, key=lambda o: (not o.a_portee, abs(o.azimut_deg) if o.azimut_deg
                                                        is not None else 999.0, o.id)))
    return Resolution(PAS_ICI, min(candidats, key=lambda o: (o.distance_m if o.distance_m is not None
                                                             else math.inf, o.id)))


# ================================================================ garde des gestes
GESTES_VERS_UN_OBJET = ("aller_voir", "tour_de", "tourner_vers")
# « Se tourner vers » (lot S2c) ne DÉPLACE pas Didier : il peut regarder un objet qu'il
# n'irait pas voir. La garde « atteignable » (10 m) ne s'y applique donc pas — seules
# « inconnu » et « pas ici » valent (on ne se tourne pas vers ce qu'on ne situe pas).
GESTES_SANS_DEPLACEMENT = ("tourner_vers",)
# « Regarde <objet> » = la pause du sélecteur, objet nommé (chat_move.CHAT_MOVE_PAUSE, champ
# CHAT_MOVE_PAUSE_OBJET) : seule la garde « inconnu » s'y applique (lot S4-a).
REGARD_VERS_UN_OBJET = "pause"


@dataclass(frozen=True)
class Garde:
    """Verdict de `garde_geste` : `effect` None = le geste PASSE (il part avec `objet.id`) ;
    sinon le refus au contrat rehearsal/chat_move_reply (`effect`, `reason`) et l'objet résolu
    s'il y en a un (sa distance et son côté se disent)."""
    effect: Optional[str] = None
    reason: Optional[str] = None
    objet: Optional[Objet] = None


def deja_la(o: Objet) -> Optional[str]:
    """« Aller voir » `o` alors qu'il y est déjà (cf. DEJA_LA_M) : "pivot" (pas devant lui) ou "devant" ;
    None s'il doit y aller (ou distance inconnue). LA règle, lue par le sélecteur seul (S4-f, C2)."""
    if o.distance_m is None or o.distance_m > DEJA_LA_M:
        return None
    pas_devant = o.azimut_deg is not None and abs(o.azimut_deg) > DEJA_LA_FACE_DEG
    return "pivot" if pas_devant and o.distance_m >= DEJA_LA_DESSUS_M else "devant"


def garde_geste(tableau: Tableau, intent) -> Garde:
    """LA garde déterministe de la bouche (séance du 15/11 21:21 ; lot O1) : un aller_voir /
    tour_de vers un objet inconnu (« unknown »), pas ici (« dropped »/« pas_ici »), sans tour
    (« no_tour ») ou hors d'atteinte (« dropped »/« hors_atteinte ») n'est jamais publié.
    S4-d suite (10/12) : un aller_voir vers un objet `par_etapes` (connu, position sûre, au-delà
    de la portée) PASSE — le sélecteur l'approche par étapes ; « faire le tour » reste refusé.
    Appelée par chat_node (ConversationEngine._local_refusal) ET par l'épreuve sim
    validate-objets.sh : l'épreuve éprouve CE code, pas une copie (revue O1, 19/11). Les autres
    commandes passent (Garde() sans objet)."""
    cmd = intent.get("cmd") if isinstance(intent, dict) else None
    if cmd == REGARD_VERS_UN_OBJET and intent.get("objet"):
        # Lot S4-a (outil `regarder`) : un regard vers un objet que le tableau ne connaît pas est
        # REFUSÉ (« unknown »), jamais remplacé par un autre (séance du 06/12 : « regarde le
        # tabouret » regardait la table basse). Connu, il passe, où qu'il soit : se tourner la
        # tête ne déplace rien.
        r = resoudre(tableau, intent.get("objet"))
        return Garde("unknown", None, r.objet) if r.statut == INCONNU or r.objet is None \
            else Garde(None, None, r.objet)
    if cmd not in GESTES_VERS_UN_OBJET:
        return Garde()
    r = resoudre(tableau, intent.get("objet"))
    o = r.objet
    if r.statut == INCONNU or o is None:
        dit = normaliser_nom(intent.get("objet")) + " "
        if any(dit.startswith(normaliser_nom(mot) + " ") for mot in GENS):       # « passant 2 » disparu, ou « les gens » que rien ne situe
            return Garde("dropped", "gens_pas_situes", o)
        return Garde("unknown", None, o)
    if cmd == "aller_voir" and o.par_etapes:
        return Garde(None, None, o)
    if r.statut == PAS_ICI:
        return Garde("dropped", "pas_ici", o)
    if cmd == "tour_de" and not o.tour:
        return Garde("no_tour", None, o)
    if cmd not in GESTES_SANS_DEPLACEMENT and not o.atteignable:
        return Garde("dropped", "hors_atteinte", o)
    return Garde(None, None, o)


# ================================================================ encodage
def encoder(objets, pose: Optional[Pose], t_ms: int) -> str:
    """Payload StringTime de `scene/objets` (forme en tête de module). `objets` : Objet."""
    return json.dumps({"v": VERSION, "t_ms": int(t_ms),
                       "pose": None if pose is None else {"repere": pose.repere, "x": pose.x, "y": pose.y,
                                                          "cap_deg": pose.cap_deg},
                       "objets": [o.en_dict() for o in objets]}, ensure_ascii=False)


def nombre_fini(v) -> Optional[float]:
    """Nombre fini et raisonnable (|v| ≤ NOMBRE_MAX) en float, sinon None — JAMAIS d'exception :
    un entier JSON de 400 chiffres faisait lever OverflowError à math.isfinite (revue O1)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        f = float(v)
    except OverflowError:
        return None
    return f if math.isfinite(f) and abs(f) <= NOMBRE_MAX else None


class _Compteur:
    """Champs numériques PRÉSENTS mais illisibles (absurdes) : ramenés au défaut sûr, comptés."""

    def __init__(self):
        self.n = 0

    def nombre(self, d: dict, cle: str) -> Optional[float]:
        v = d.get(cle)
        f = nombre_fini(v)
        if f is None and v is not None and not isinstance(v, str):
            self.n += 1     # une chaîne (« 4 ») reste un défaut sûr silencieux, comme avant
        return f


def _texte(v, plafond) -> Optional[str]:
    return v.strip()[:plafond] if isinstance(v, str) and v.strip() else None


def _objet(d, compteur: _Compteur) -> Optional[Objet]:
    """dict du fil -> Objet, ou None si un champ OBLIGATOIRE est faux. Les champs facultatifs
    faux retombent sur leur valeur SÛRE (pas de position, pas en vue, pas atteignable, taille
    inconnue) ; un nombre absurde est en plus compté dans `compteur`."""
    if not isinstance(d, dict):
        return None
    id_, nom = _texte(d.get("id"), 80), _texte(d.get("nom"), NOM_MAX_CHARS)
    sources = d.get("sources")
    if id_ is None or nom is None or d.get("repere") not in REPERES or not isinstance(sources, list) \
            or not sources or any(s not in SOURCES for s in sources):
        return None
    alias = d.get("alias")
    alias = tuple(a.strip()[:NOM_MAX_CHARS] for a in alias if isinstance(a, str) and a.strip()) \
        if isinstance(alias, list) else ()
    x, y = compteur.nombre(d, "x"), compteur.nombre(d, "y")
    if x is None or y is None:
        x = y = None
    sigma = compteur.nombre(d, "sigma_m")
    emprise = compteur.nombre(d, "emprise_m")
    distance = compteur.nombre(d, "distance_m")
    azimut = compteur.nombre(d, "azimut_deg")
    if distance is None or distance < 0 or azimut is None:
        distance = azimut = None
    vu = compteur.nombre(d, "vu_il_y_a_s")
    return Objet(id=id_, nom=nom, desc=_texte(d.get("desc"), DESC_MAX_CHARS) or "", alias=alias,
                 sources=tuple(sources), repere=d["repere"], x=x, y=y,
                 sigma_m=sigma if sigma is not None and sigma >= 0 else math.inf,
                 emprise_m=emprise if emprise is not None and emprise >= 0 else None,
                 azimut_deg=azimut, distance_m=distance,
                 cote=d.get("cote") if d.get("cote") in COTES and distance is not None else None,
                 en_vue=d.get("en_vue") is True, vu_il_y_a_s=vu if vu is not None and vu >= 0 else None,
                 tour=d.get("tour") is True,
                 # Défaut SÛR : atteignable exige une position et une distance lisibles.
                 atteignable=d.get("atteignable") is True and x is not None and distance is not None,
                 # Idem, et jamais avec `atteignable` (un écrivain qui dirait les deux : un seul geste).
                 par_etapes=d.get("par_etapes") is True and x is not None and distance is not None
                 and d.get("atteignable") is not True)


def decoder(raw) -> Tableau:
    """Payload de `scene/objets` -> Tableau. ValueError si l'ENVELOPPE est fausse (le lecteur
    garde alors son tableau précédent et le journalise) ; un objet illisible est écarté et
    compté (`rejetes`), les autres passent. Ids en double : le premier gagne (compté). Un nombre
    absurde ne lève jamais : défaut sûr, compté (`anomalies`) — cf. tête de module."""
    try:
        v = stringtime.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"scene/objets illisible (objet JSON attendu) : {raw!r:.120}") from exc
    if not isinstance(v, dict) or v.get("v") != VERSION or not isinstance(v.get("objets"), list):
        raise ValueError(f"scene/objets : enveloppe v{VERSION} attendue : {raw!r:.120}")
    compteur = _Compteur()
    p = v.get("pose")
    pose = None
    if isinstance(p, dict) and p.get("repere") in REPERES:
        px, py, pcap = (compteur.nombre(p, k) for k in ("x", "y", "cap_deg"))
        if px is not None and py is not None and pcap is not None:
            pose = Pose(p["repere"], px, py, pcap)
    objets, vus, rejetes = [], set(), 0
    for d in v["objets"][:OBJETS_MAX]:
        o = _objet(d, compteur)
        if o is None or o.id in vus:
            rejetes += 1
            continue
        vus.add(o.id)
        objets.append(o)
    rejetes += max(0, len(v["objets"]) - OBJETS_MAX)
    t_ms = v.get("t_ms")
    if isinstance(t_ms, bool) or not isinstance(t_ms, int) or not 0 <= t_ms < 2 ** 63:
        compteur.n += t_ms is not None
        t_ms = 0
    return Tableau(tuple(objets), pose, t_ms, rejetes, compteur.n)


def avertissement(tableau: Tableau) -> Optional[str]:
    """La phrase que CHAQUE lecteur journalise (warning) après decoder, ou None si tout était
    lisible : objets écartés, champs absurdes ramenés à leur défaut sûr."""
    morceaux = []
    if tableau.rejetes:
        morceaux.append(f"{tableau.rejetes} objet(s) illisible(s) écarté(s)")
    if tableau.anomalies:
        morceaux.append(f"{tableau.anomalies} nombre(s) absurde(s) ramené(s) à leur défaut sûr")
    return " ; ".join(morceaux) or None


# ================================================================ phrases (bouche, réflexion, refus)
COTES_PHRASE = {"devant": "devant toi", "gauche": "sur ta gauche", "droite": "sur ta droite",
                "derriere": "derrière toi"}


def ou(distance_m, cote_) -> str:
    """« à 22 m devant toi » / « à moins d'un mètre sur ta gauche » ; "" si la distance ou le
    côté manque ou est faux (un refus venu du fil : jamais d'exception ici)."""
    if isinstance(distance_m, bool) or not isinstance(distance_m, (int, float)) \
            or not 0 <= distance_m < 1e6 or cote_ not in COTES_PHRASE:
        return ""
    loin = "à moins d'un mètre" if distance_m < 1.0 else f"à {round(distance_m):d} m"
    return f"{loin} {COTES_PHRASE[cote_]}"


def ou_dit(o: Objet) -> str:
    """Où est l'objet, vu de Didier, en clair ; "" sans distance connue."""
    return ou(o.distance_m, o.cote)
