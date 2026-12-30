"""Contrat de l'IMPROVISATION (lot I0, 22/11) — STOP IMPRO, propositions du scénariste, palette.

Étude : docs/etudes/etude-improvisation.md §3.2 (la boucle scénariste -> sélecteur) et §4.1
(STOP IMPRO). Quatre topics StringTime (noms dans topics.py) :

| topic                | QoS      | écrivain                 | payload                                      |
|----------------------|----------|--------------------------|----------------------------------------------|
| `jeu/impro`          | volatile | page scène, télécommande | "on" | "off" (JSON ou brut)                  |
| `jeu/impro_state`    | latché   | le sélecteur SEUL        | {"impro", "cause", "t_ms"}                   |
| `jeu/proposition`    | volatile | la réflexion             | {"quoi", "cible", "pourquoi"[, "n", "geste"]} |
| `jeu/repertoire`     | latché   | le sélecteur SEUL        | {"visage": {nom: desc}, "lumieres", "son"}   |

Même forme que `route` / `route_state` : la COMMANDE est un geste, l'ÉTAT est la vérité, la page
n'affiche que l'état. L'état est republié au plus tard toutes les PERIODE_MAX_S : la réflexion et la
bouche tiennent pour ÉTEINTE une impro dont le dernier « on » a plus de PEREMPTION_S (sélecteur mort ou
figé : plus personne ne l'éteindrait). La commande est volatile : un sélecteur relancé ne doit jamais relire un
« on » périmé (option écartée au §4.1).

Règle des décodeurs : le payload vient d'un autre processus (et, pour la proposition, d'un LLM).
Ils ne lèvent JAMAIS ; un payload illisible rend None. Le sens sûr est celui de l'appelant : un état d'impro
illisible se lit OFF (`impro_allumee`). Les encodeurs, eux, lèvent ValueError : c'est le code du
dépôt qui se trompe, pas le fil.

Python PUR, stdlib seulement.
"""
import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

from theatre_contrats import corps_etat

ON = "on"
OFF = "off"
ETATS = (ON, OFF)
# Pourquoi l'impro est dans son état (§4.1) : démarrage (toujours OFF), commande de David,
# STOP CONTENUS (réservée : `jeu/impro` ne dit pas quel bouton l'a envoyé, le sélecteur écrit « cmd »),
# plus de battement de superviseur depuis 3 s, arrêt d'urgence, corps verrouillé par sécurité.
CAUSES = ("demarrage", "cmd", "stop_contenus", "sans_superviseur", "e_stop", "corps_sur")

# Battement de l'état : celui de `corps/etat` (même écrivain, mêmes lecteurs).
PERIODE_MAX_S = corps_etat.PERIODE_MAX_S
PEREMPTION_S = corps_etat.PEREMPTION_S

# Familles de la palette : les clés du geste composé qui prennent un NOM (theatre_contrats.geste_libre).
FAMILLES = ("visage", "lumieres", "son")
FAMILLE_MAX = 40            # noms par famille (coût LLM)

# Bornes des textes du fil (le scénariste est un LLM : un texte trop long est tronqué, jamais
# refusé — la proposition reste lisible).
ID_MAX_CHARS = 64
POURQUOI_MAX_CHARS = 120
DESC_MAX_CHARS = 80


def _texte(valeur: object, maximum: int) -> Optional[str]:
    """Chaîne non vide après strip, tronquée à `maximum` ; None sinon."""
    if not isinstance(valeur, str):
        return None
    propre = valeur.strip()
    return propre[:maximum] if propre else None


def _id(valeur: object) -> Optional[str]:
    """Un identifiant : chaîne non vide, sans espace autour, au plus ID_MAX_CHARS (JAMAIS
    tronquée : un id coupé en désignerait un autre)."""
    if not isinstance(valeur, str):
        return None
    propre = valeur.strip()
    return propre if propre and len(propre) <= ID_MAX_CHARS else None


def _charger(raw: object) -> Any:
    """json.loads sans exception (RecursionError comprise : payload hostile)."""
    if not isinstance(raw, (str, bytes, bytearray)):
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        return None


# ================================================================ jeu/impro (commande)
def encoder_commande(etat: str) -> str:
    if etat not in ETATS:
        raise ValueError("commande d'impro {!r} : attendu {}".format(etat, ETATS))
    return json.dumps(etat)


def decoder_commande(raw: object) -> Optional[str]:
    """"on" | "off", ou None. JSON ('"on"') ou brut ('on', tapé à la main), casse et espaces
    ignorés, comme la commande de route."""
    valeur: Any = _charger(raw) if isinstance(raw, str) else None
    if valeur is None and isinstance(raw, str):
        valeur = raw
    if not isinstance(valeur, str):
        return None
    valeur = valeur.strip().lower()
    return valeur if valeur in ETATS else None


# ================================================================ jeu/impro_state (état latché)
@dataclass(frozen=True)
class EtatImpro:
    impro: str
    cause: str
    t_ms: int


def encoder_etat(impro: str, cause: str, t_ms: int) -> str:
    if impro not in ETATS:
        raise ValueError("état d'impro {!r} : attendu {}".format(impro, ETATS))
    if cause not in CAUSES:
        raise ValueError("cause {!r} : attendue parmi {}".format(cause, CAUSES))
    if isinstance(t_ms, bool) or not isinstance(t_ms, int) or t_ms < 0:
        raise ValueError("t_ms {!r} : entier >= 0 attendu".format(t_ms))
    return json.dumps({"impro": impro, "cause": cause, "t_ms": t_ms})


def decoder_etat(raw: object) -> Optional[EtatImpro]:
    """L'état publié par le sélecteur, ou None si illisible (champ manquant, valeur hors
    liste). Un lecteur qui reçoit None tient l'impro pour ÉTEINTE (`impro_allumee`)."""
    data = _charger(raw)
    if not isinstance(data, dict):
        return None
    impro, cause, t_ms = data.get("impro"), data.get("cause"), data.get("t_ms")
    if impro not in ETATS or cause not in CAUSES:
        return None
    if isinstance(t_ms, bool) or not isinstance(t_ms, int) or t_ms < 0:
        return None
    return EtatImpro(impro, cause, t_ms)


def impro_allumee(etat: Optional[EtatImpro]) -> bool:
    """Le sens sûr : seul un état LISIBLE qui dit "on" allume l'impro."""
    return etat is not None and etat.impro == ON


def encore_allumee(on_recu_s: Optional[float], now_s: float) -> bool:
    """`on_recu_s` : heure de réception du dernier état, s'il disait « on » ; None sinon."""
    return on_recu_s is not None and now_s - on_recu_s <= PEREMPTION_S


# ================================================================ jeu/proposition (scénariste)
# Lot S4-d (T111, décision du 09/12 sur E5) : la seule proposition que le sélecteur retient
# aujourd'hui, « s'arrêter » — un ARRÊT de la route, relayé comme un « stop » d'origine
# « didier ». Jamais un départ. Les autres `quoi` (bugs, lubies : lot I3) sont refusés.
PROPOSITION_ARRET = "s_arreter"
# Lot L2b (30/12, spec I3 R2 ter) : « jouer » le geste composé `geste` (theatre_contrats.geste_libre.composer) ; le
# sélecteur répond par corps/etat.jeu, avec le `n` reçu.
PROPOSITION_JOUER = "jouer"
# Lot L4c (30/12, spec I3 R3 quinquies) : « aller_voir » l'objet du tableau dont `cible` est le nom exact, ou la personne
# qu'il voit. Ni mètre ni angle : le régisseur calcule. La réponse est corps/etat.geste, dont la demande porte `n` ; un refus
# du sélecteur n'y est pas dit (la bouche le raconterait), son silence en tient lieu.
PROPOSITION_ALLER_VOIR = "aller_voir"
CIBLE_PERSONNE = "personne"
PROPOSITION_MAX_OCTETS = 16 * 1024      # au-delà : illisible, sans être décodée

@dataclass(frozen=True)
class Proposition:
    quoi: str
    cible: Optional[str]
    pourquoi: str
    n: Optional[int] = None         # numéro de la proposition ; None = absent ou pas un entier
    geste: Any = None               # le formulaire du LLM, TEL QUEL


def encoder_proposition(quoi: str, cible: Optional[str], pourquoi: str, n: Optional[int] = None,
                        geste: Any = None) -> str:
    """`n` et `geste` (« jouer ») n'entrent au payload que s'ils sont donnés. Lève aussi sur ce que decoder_proposition
    refuserait en entier : trop long, ou un demi-caractère."""
    if _id(quoi) is None:
        raise ValueError("quoi {!r} : identifiant non vide de {} caractères au plus".format(quoi, ID_MAX_CHARS))
    if cible is not None and _id(cible) is None:
        raise ValueError("cible {!r} : identifiant ou None".format(cible))
    if not isinstance(pourquoi, str):
        raise ValueError("pourquoi : chaîne attendue")
    if n is not None and type(n) is not int:
        raise ValueError("n {!r} : entier attendu".format(n))
    texte = json.dumps({"quoi": quoi.strip(), "cible": cible.strip() if cible else None,
                        "pourquoi": pourquoi.strip()[:POURQUOI_MAX_CHARS], **({} if n is None else {"n": n}),
                        **({} if geste is None else {"geste": geste})}, ensure_ascii=False)
    if len(texte.encode("utf-8")) > PROPOSITION_MAX_OCTETS:
        raise ValueError("proposition de plus de {} octets".format(PROPOSITION_MAX_OCTETS))
    return texte


def decoder_proposition(raw: object) -> Optional[Proposition]:
    """La proposition, ou None : `quoi` absent ou hors forme, ou plus de PROPOSITION_MAX_OCTETS = rien à peser. Une
    cible hors forme retombe à None (la proposition reste, sans cible) ; `pourquoi` est tronqué. Un demi-caractère
    (« \\ud800 ») rend tout illisible : recopié dans un message ROS, il ferait tomber le node."""
    if not isinstance(raw, str) or len(raw.encode("utf-8", "replace")) > PROPOSITION_MAX_OCTETS:
        return None
    data = _charger(raw)
    if not isinstance(data, dict):
        return None
    try:
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        return None
    quoi = _id(data.get("quoi"))
    if quoi is None:
        return None
    n = data.get("n")
    return Proposition(quoi=quoi, cible=_id(data.get("cible")),
                       pourquoi=_texte(data.get("pourquoi"), POURQUOI_MAX_CHARS) or "",
                       n=n if type(n) is int else None, geste=data.get("geste"))


# ================================================================ jeu/repertoire (la palette)
# Lot L3 (30/12, spec I3 R2 quater) : ce que le scénariste peut NOMMER dans un geste composé, et ce qu'on en voit ou
# entend. Des moyens, jamais des idées de gestes. La vision n'a pas les données du robot : elle ne connaît que ces noms.
Palette = Dict[str, Dict[str, str]]


def _valider_palette(data: object) -> Palette:
    """`data`, ou ValueError : les trois familles, chacune de 1 à FAMILLE_MAX noms décrits."""
    if not isinstance(data, dict) or set(data) != set(FAMILLES):
        raise ValueError("palette : objet {} attendu".format(FAMILLES))
    for famille, noms in data.items():
        if not isinstance(noms, dict) or not 0 < len(noms) <= FAMILLE_MAX:
            raise ValueError("palette, {} : de 1 à {} noms attendus".format(famille, FAMILLE_MAX))
        for nom, desc in noms.items():
            if _id(nom) != nom or _texte(desc, DESC_MAX_CHARS) != desc:
                raise ValueError("palette, {} : {!r} illisible, trop long ou sans description".format(famille, nom))
    json.dumps(data, ensure_ascii=False).encode("utf-8")        # demi-caractère : UnicodeEncodeError, une ValueError
    return data


def encoder_palette(palette: object) -> str:
    return json.dumps(_valider_palette(palette), ensure_ascii=False)


def decoder_palette(raw: object) -> Optional[Palette]:
    """La palette, ou None (illisible ou hors bornes) : aucun geste n'est alors offert."""
    try:
        return _valider_palette(_charger(raw))
    except ValueError:
        return None


# Raisons d'un refus de proposition (journal du sélecteur, retour par jeu/intention).
REFUS_INCONNU = "inconnu"
REFUS_IMPRO_COUPEE = "impro_coupee"      # STOP IMPRO : aucune proposition n'est pesée
# Refus d'un geste composé (spec I3 R2 ter ; `raison` de corps/etat.jeu), dans l'ordre : le premier qui s'applique.
REFUS_CORPS, REFUS_ORDRE_DAVID, REFUS_CALME, REFUS_PAROLE = "corps", "ordre_david", "calme", "parole"
REFUS_EN_ROUTE, REFUS_OCCUPE, REFUS_MOUVEMENT, REFUS_TROP_TOT = "en_route", "occupe", "mouvement", "trop_tot"
REFUS_GESTE = (REFUS_IMPRO_COUPEE, REFUS_INCONNU, REFUS_CORPS, REFUS_ORDRE_DAVID, REFUS_CALME, REFUS_PAROLE,
               REFUS_EN_ROUTE, REFUS_OCCUPE, REFUS_MOUVEMENT, REFUS_TROP_TOT)
REFUS_CIBLE = "cible"           # « aller_voir » seul : pas au tableau, hors d'atteinte, déjà là, ignorée, trop près
# Coupure d'un geste parti : un code ci-dessus, ou un stop ou un ordre reçu depuis (toute origine), jamais vu en
# scène, ou arrêté ailleurs que chez le sélecteur (page, autre séquence, arrêt d'urgence).
COUPE_ORDRE, COUPE_SANS_SUITE, COUPE_INTERROMPU = "ordre", "sans_suite", "interrompu"
# T253 : allé à son terme, mais le corps n'a pas tourné comme demandé (corps sûr, curseur) : pas « fini ».
COUPE_EMPECHE = "empeche"
