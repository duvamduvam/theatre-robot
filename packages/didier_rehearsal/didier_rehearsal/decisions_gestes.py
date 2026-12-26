"""Arbitrage des gestes demandés au régisseur — logique PURE : « aller voir » (lot M1),
« tourner » / « avancer » (lot M2), « faire le tour » (lot M3), « se tourner vers » (lot S2c),
le vocabulaire latché des objets (objects_payload) et la réponse au geste (move_reply).

Sorti de director.py le 05/12 (lot L5-7b, dette D11) sans rien changer : fonctions, décisions et
constantes déplacées telles quelles (AST identique à l'original). director.py les ré-exporte
par leur nom pour ses importeurs (tests). Ce module ne dépend que des contrats du paquet, des
noms d'ordres de goto.py et de la géométrie de route.py : ni le Director, ni la voix, ni rclpy.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace

from didier_rehearsal.contracts import (FORWARD_MAX_M, FORWARD_MIN_M, GOTO_DIDIER_RAYON_M, GOTO_EMPRISE_INCONNUE_M,
                                       GOTO_MARGE_M, GOTO_MAX_DISTANCE_M, GOTO_MIN_STANDOFF_M, GOTO_STANDOFF_M,
                                       TOUR_CLEARANCE_M,
                                       TOUR_SENS, TOUR_SENS_DEFAUT, TURN_DEG_COMPAT, TURN_MAX_DEG)
from didier_rehearsal.goto import forward_name, tour_name, turn_name
from didier_rehearsal.route import Tour, wrap_angle, yaw_from_quaternion
from theatre_contrats.chat_move import (CHAT_MOVE_ETAPE, CHAT_MOVE_ORIGINE_DIDIER, CHAT_MOVE_REPLY_BORD_DU_CHEMIN,
                                        CHAT_MOVE_REPLY_OBSTACLE, CHAT_MOVE_REPLY_OBSTACLE_M,
                                        CHAT_MOVE_REPLY_DERNIERE)
from theatre_contrats.emprise import EMPRISE_RECT, bord, entree
from theatre_contrats.objets import ETAPE_MAX_M


# --- « Aller voir » (lot M1, spec-aller-voir.md) -------------------------------------

def objects_payload(pois, tours=()) -> str:
    """Payload LATCHÉ de rehearsal/objects (spec §2.1) : JSON liste
    [{"name", "desc", "x", "y", "tour"}] dans l'ordre de l'itinéraire, desc =
    nom si absente. Les alias n'y sont PAS : ils servent à la résolution ici,
    pas au prompt. x, y (m, repère du monde = ANCRE du POI, pas le centre de
    l'objet) ajoutés au lot A1 (02/11) pour que le sélecteur de jeu oriente le
    regard vers l'objet d'une lubie (SIM-ONLY). `tour` (15/11) : True si le
    POI a un tour dans `tours` (noms -> Tour, fichier généré) — chat_node le
    dit au LLM, qui ne propose plus un tour que le régisseur refuserait
    (« no_tour » : Didier annonçait le tour de l'éléphant, collé à la Loire).
    Lot O1 (18/11) : le SEUL lecteur est désormais l'écrivain du tableau des objets
    (didier_perception, carte_depuis_payload), qui reçoit aussi `alias` (la résolution d'un nom
    dit vit dans le tableau, theatre_contrats.objets.resoudre) et, pour un POI qui a un tour,
    `cx`, `cy` = CENTRE de la géométrie de collision (l'ancre du banc est à 1,1 m de l'objet,
    « aller voir » doit viser l'objet : étude objets §4.1, épreuve 1) et `emprise` = rayon
    d'emprise au sol autour de ce centre. Le fichier des tours ne garde que le rayon de l'ORBITE,
    arrondi au 0,1 m SUPÉRIEUR de emprise + TOUR_CLEARANCE_M (tools/compute_tours.py) : orbite −
    dégagement est donc un MAJORANT de l'emprise (exact à 0,1 m près) — revue O1 du 19/11 : c'est
    l'emprise, pas l'orbite, qui règle la distance d'arrêt (standoff_pour) et la fusion caméra.
    Lot S4-f (T118) : `EMPRISE_RECT` = le rectangle de l'objet (Poi.emprise), pour un POI qui en a
    un : l'écrivain du tableau prend alors toutes les distances à son BORD."""
    out = []
    for p in pois:
        o = {"name": p.name, "desc": p.shown_desc, "alias": list(p.alias), "x": p.x, "y": p.y,
             "tour": p.name in tours}
        tour = tours.get(p.name) if isinstance(tours, dict) else None
        if tour is not None:
            o.update(cx=tour.x, cy=tour.y, emprise=round(tour.radius - TOUR_CLEARANCE_M, 3))
        if p.emprise is not None:
            o[EMPRISE_RECT] = p.emprise.en_dict()
        out.append(o)
    return json.dumps(out, ensure_ascii=False)


def move_reply(demande, effect: str, reason: str | None = None, name: str | None = None, **extra) -> str:
    """Payload de rehearsal/chat_move_reply (topics.REHEARSAL_CHAT_MOVE_REPLY)
    pour un geste arbitré ICI : la demande TELLE QUE REÇUE (le chat apparie par
    égalité avec ce qu'il a émis), l'effet du journal, la sous-raison, et
    `name` = nom de l'ORDRE parti sur route_goto quand il est accepté (celui que
    route_goto_result renverra : « tour de elephant » ≠ « elephant ») — le chat
    et le sélecteur n'attribuent à une demande que l'issue de SON ordre. `extra` : champs de plus
    (S4-d suite : "derniere" d'une étape d'approche acceptée, cf. etape_aller_voir)."""
    return json.dumps({"demande": demande, "effect": effect, "reason": reason, "name": name,
                       "source": "director", **extra}, ensure_ascii=False)


# Préfixe des ids d'objets de CARTE dans le tableau des objets (didier_perception :
# ObjetCarte.id = "carte/<nom du POI>") : la régie relie un id à SON POI (tours).
CARTE_ID_PREFIX = "carte/"


def poi_name_of(objet) -> str | None:
    """Nom du POI de la carte derrière un objet du tableau, ou None (objet vu par la caméra)."""
    id_ = getattr(objet, "id", None)
    return id_[len(CARTE_ID_PREFIX):] if isinstance(id_, str) and id_.startswith(CARTE_ID_PREFIX) else None


def _target(intent, tableau):
    """Objet du tableau visé par un geste, par son `id` SEULEMENT (lot O1, 18/11 : la régie ne
    cherche plus de nom dans son YAML — le nom dit a été résolu UNE fois, dans le tableau, par
    la bouche ou le sélecteur). None : id absent, inconnu, ou tableau pas encore reçu."""
    id_ = intent.get("id") if isinstance(intent, dict) else None
    return tableau.par_id(id_) if tableau is not None else None


@dataclass(frozen=True)
class GotoDecision:
    # "accepted" | "unknown" | "no_position" | "route_off_by_david" | "no_pose" | "too_far"
    # | "invalid" (rang d'étape illisible, décidé par director_node avant decide_goto)
    # | "obstacle" (objet_en_travers, jugé par director_node une fois le point d'arrêt connu)
    effect: str
    objet: object | None = None   # theatre_contrats.objets.Objet
    distance: float | None = None


def decide_goto(intent, *, tableau, pose, off_by_david: bool, emprises=None) -> GotoDecision:
    """Arbitrage d'un « aller voir » (spec §3, lot O1), dans cet ordre : objet introuvable
    dans le tableau par son id -> « unknown » ; sans position en repère monde (la pose de la
    régie est la vérité terrain) -> « no_position » ; route OFF par David ->
    « route_off_by_david » (jamais de mouvement contre lui) ; pas de pose fraîche -> « no_pose »
    (jamais deviné) ; distance pose -> objet > GOTO_MAX_DISTANCE_M -> « too_far » (borne PROPRE
    de la régie ; « atteignable », la borne de 10 m, est jugée par les lecteurs du tableau).
    `pose` : (x, y) ou None.

    Lot S4-f (14/12, T118) : `emprises` = {nom de POI: theatre_contrats.emprise.Emprise}. Pour un
    objet de carte qui en a une, la distance est prise à son BORD et l'objet rendu est l'objet
    RAMENÉ au point du bord le plus proche (x, y) avec une emprise nulle : goto_order,
    etape_aller_voir et standoff_pour visent alors ce point, arrêt compté depuis le bord, sans autre
    changement (séance du 14/12 : à 3,43 m de l'ancre des Nefs, Didier était à plus de 5 m de la
    façade et « aller voir » s'arrêtait à 2,9 m de l'ancre). Sans emprise : calcul d'avant."""
    objet = _target(intent, tableau)
    if objet is None:
        return GotoDecision("unknown")
    if objet.x is None or objet.repere != "monde":
        return GotoDecision("no_position", objet)
    if off_by_david:
        return GotoDecision("route_off_by_david", objet)
    if pose is None:
        return GotoDecision("no_pose", objet)
    emprise = (emprises or {}).get(poi_name_of(objet))
    if emprise is not None:
        distance, px, py = bord(emprise, pose[0], pose[1])
        objet = replace(objet, x=round(px, 3), y=round(py, 3), emprise_m=0.0)   # au mm, comme le tableau
    else:
        distance = math.hypot(objet.x - pose[0], objet.y - pose[1])
    if distance > GOTO_MAX_DISTANCE_M:
        return GotoDecision("too_far", objet, distance)
    return GotoDecision("accepted", objet, distance)


def ordre_deja_la(objet, distance: float, mode: str, pose_cap) -> str:
    """route_goto d'un « aller voir » DÉJÀ LÀ (lot S4-f, relecture adverse C2 ; décidé par le sélecteur seul,
    demande marquée chat_move.CHAT_MOVE_DEJA_LA) : une ARRIVÉE à 0 m. Arrêt = la distance actuelle (au
    moins GOTO_MIN_STANDOFF_M) : goto.py, déjà à distance de jeu, ne roule pas, pivote face à la cible
    (FACE) puis finit « arrived » — la route qui roulait s'arrête, la reprise suit comme après toute
    arrivée. "pivot" : cible = le point du bord (objet visé par decide_goto) ; "devant" (il lui fait déjà
    face à 30° près, ou il est dessus) : cible droit devant, au même éloignement, aucun pivot. Sans cap
    frais : cible = le bord (un pivot plutôt qu'un cap deviné)."""
    arret = round(min(GOTO_MAX_DISTANCE_M, max(GOTO_MIN_STANDOFF_M, distance)), 2)
    x, y = objet.x, objet.y
    if mode == "devant" and pose_cap is not None and all(_number(v) is not None for v in pose_cap):
        x, y = round(pose_cap[0] + arret * math.cos(pose_cap[2]), 3), round(pose_cap[1] + arret * math.sin(pose_cap[2]), 3)
    return json.dumps({"name": objet.nom, "x": x, "y": y, "standoff": arret})


def garde_corps_sur_m(reglages) -> float:
    """Ce que l'avant de Didier doit laisser libre devant un objet pour rester HORS de la bande
    d'arrêt de son corps sûr (A0-4, décision du 22/11) : `caisse.x_avant` (de `base_link` à la
    face avant du rectangle du corps sûr) + `zones.marge_arret_m` (la bande ARRET), lus dans les
    réglages du corps sûr (`didier_corps_sur.reglages.Reglages`), jamais recopiés ici.

    Pourquoi : CONV D5 (fumée 2026-11-21-2149). Garé par « va voir la table basse » à 0,55 m de la
    table, Didier était DANS sa zone ARRET ; le corps sûr met alors tout à zéro, pivot compris, et
    Didier ne repartait plus seul. Sortir de l'ARRET par recul ou pivot : non (relecture A0-8)."""
    garde = float(reglages.caisse.x_avant) + float(reglages.zones.marge_arret_m)
    if not (math.isfinite(garde) and garde > 0):
        raise ValueError(f"garde du corps sûr non valide : {garde!r}")
    return garde


def standoff_pour(emprise_m, garde_corps_m: float) -> float:
    """Distance d'arrêt (m, centre de Didier -> CENTRE de l'objet, ou -> point de son BORD avec
    une emprise nulle pour un objet à emprise rectangle, S4-f) d'un « aller voir » :
    max(GOTO_STANDOFF_M,
        emprise + GOTO_DIDIER_RAYON_M + GOTO_MARGE_M,   # revue O1 (19/11) : la roulette qui pivote
        emprise + garde_corps_m + GOTO_MARGE_M)         # A0-4 (22/11) : hors de la bande ARRET
    `garde_corps_m` = garde_corps_sur_m(réglages du corps sûr) ; GOTO_MARGE_M couvre la tolérance
    d'arrivée de goto.py (0,3) + 0,2 m de jeu. Emprise inconnue (None), négative, non finie ou
    absurde -> GOTO_EMPRISE_INCONNUE_M (borne prudente). Bornée à GOTO_MAX_DISTANCE_M (le plafond
    de parse_order) : un objet plus gros que ça n'est de toute façon jamais approché."""
    garde = _number(garde_corps_m)
    if garde is None or garde <= 0:
        raise ValueError(f"standoff_pour : garde du corps sûr manquante ou non valide ({garde_corps_m!r})")
    emprise = _number(emprise_m)
    if emprise is None or emprise < 0:
        emprise = GOTO_EMPRISE_INCONNUE_M
    return round(min(GOTO_MAX_DISTANCE_M,
                     max(GOTO_STANDOFF_M, emprise + GOTO_DIDIER_RAYON_M + GOTO_MARGE_M,
                         emprise + garde + GOTO_MARGE_M)), 2)


def goto_order(objet, garde_corps_m: float, standoff: float | None = None) -> str:
    """Payload route_goto (spec §2.3) : la position du TABLEAU (centre de l'objet quand la
    carte le connaît ; point du BORD le plus proche, emprise 0, pour un objet à emprise rectangle :
    decide_goto, S4-f), nommée comme l'objet du tableau, arrêt à standoff_pour(emprise, garde) —
    ou à `standoff` (étape d'approche, cf. etape_aller_voir)."""
    return json.dumps({"name": objet.nom, "x": objet.x, "y": objet.y,
                       "standoff": standoff_pour(objet.emprise_m, garde_corps_m) if standoff is None else standoff})


# Champ OPTIONNEL d'un « aller voir » (S4-d suite, 10/12) : rang de l'ÉTAPE d'une approche par
# étapes (entier ≥ 1), posé par le sélecteur seul (theatre_contrats.objets, ETAPE_MAX_M), et le
# champ "derniere" de la réponse acceptée (contrat chat_move).
ETAPE, DERNIERE, BORD_DU_CHEMIN = CHAT_MOVE_ETAPE, CHAT_MOVE_REPLY_DERNIERE, CHAT_MOVE_REPLY_BORD_DU_CHEMIN


def rang_etape(intent) -> int | None | bool:
    """Rang d'étape d'un « aller voir » : None = aller voir ordinaire (champ absent) ; un entier
    ≥ 1 ; False = champ PRÉSENT mais illisible (booléen, flottant, ≤ 0) -> refus « invalid »."""
    if not isinstance(intent, dict) or ETAPE not in intent:
        return None
    v = intent[ETAPE]
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 1 else False


def etape_aller_voir(objet, distance: float, garde_corps_m: float) -> tuple[float, bool]:
    """Arrêt d'une ÉTAPE d'approche (S4-d suite) : (standoff, derniere).
    standoff = max(arrêt normal de l'objet, distance − ETAPE_MAX_M) — Didier vise toujours le
    même point qu'un « aller voir » ordinaire, mais s'arrête au plus ETAPE_MAX_M plus près qu'au
    départ : une étape ne peut que RACCOURCIR un aller voir, jamais l'allonger. `derniere` : cette
    étape finit devant l'objet (l'arrêt normal l'emporte) ; le sélecteur n'en enchaîne plus.
    Bornes de goto.py inchangées : distance ≤ GOTO_MAX_DISTANCE_M (sinon « too_far » avant), donc
    standoff ≤ GOTO_MAX_DISTANCE_M − ETAPE_MAX_M."""
    final = standoff_pour(objet.emprise_m, garde_corps_m)
    etape = round(distance - ETAPE_MAX_M, 2)
    return (final, True) if etape <= final else (etape, False)


# COULOIR DU TRACÉ (relecture adverse de S4-f, B1, 14/12) : le point d'arrêt d'un « aller voir » (et
# de chaque étape) reste à COULOIR_M au plus de la polyligne de l'itinéraire. Viser le bord d'un gros
# objet (Nefs, hangar à bananes, grue jaune) garait Didier à 0,1-0,4 m du bord des dalles : au-delà,
# le vide (ressaut du quai, monde sans sol), qu'aucun lidar 2D ne voit. Les dalles de `chantiers` font
# 12 m de large autour du tracé : 5,0 m laisse au moins 0,8 m entre le centre de Didier et leur bord
# (gravé par le balayage de test_aller_voir_bord.py). Règle générique : tout itinéraire (rue compris).
COULOIR_M = 5.0
COULOIR_PAS_M = 0.05        # pas de l'examen du trajet (m)


def distance_au_trace(trace, x: float, y: float) -> float:
    """Distance (m) du point (x, y) à la polyligne `trace` ([(x, y), …], au moins 2 points)."""
    meilleure = math.inf
    for (ax, ay), (bx, by) in zip(trace, trace[1:]):
        dx, dy = bx - ax, by - ay
        t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        meilleure = min(meilleure, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return meilleure


def parcours_dans_le_couloir(trace, x: float, y: float, ux: float, uy: float, trajet: float) -> float:
    """Mètres (au plus `trajet`) que Didier fait en ligne droite de (x, y), selon le vecteur unitaire
    (ux, uy), sans sortir du couloir, examinés au pas de COULOIR_PAS_M : `trajet` s'il y reste
    entier, sinon le DERNIER point qui y reste. Limite = COULOIR_M, ou la distance de départ au tracé
    si Didier en est déjà plus loin (il ne s'en éloigne jamais plus). Règle commune à « aller voir »
    et « avancer » (T132, 17/12). `trace` : au moins 2 points."""
    limite = max(COULOIR_M, distance_au_trace(trace, x, y))
    fait = 0.0
    while fait < trajet:
        t = min(trajet, fait + COULOIR_PAS_M)
        if distance_au_trace(trace, x + t * ux, y + t * uy) > limite:
            return fait
        fait = t
    return trajet


def arret_dans_le_couloir(pose, objet, standoff: float, trace) -> tuple[float, bool]:
    """(standoff, tronqué) : Didier va tout droit de `pose` vers (objet.x, objet.y) et s'arrête à
    `standoff` m de lui (goto.py) ; si ce trajet sort du couloir, il s'arrête au DERNIER point qui y
    reste (décision du 14/12, troncature) : standoff allongé d'autant, tronqué True. Limite = COULOIR_M,
    ou la distance de départ au tracé si Didier en est déjà plus loin (il ne s'en éloigne jamais plus).
    Sans tracé (moins de 2 points) : inchangé."""
    d = math.hypot(objet.x - pose[0], objet.y - pose[1])
    trajet = d - standoff
    if len(trace) < 2 or trajet <= 0:
        return standoff, False
    fait = parcours_dans_le_couloir(trace, pose[0], pose[1], (objet.x - pose[0]) / d, (objet.y - pose[1]) / d,
                                    trajet)
    return (standoff, False) if fait >= trajet else (round(d - fait, 2), True)


def arret_aller_voir(objet, distance: float, pose, garde_corps_m: float, rang, trace):
    """(standoff, derniere, reste_au_bord_du_chemin) d'un « aller voir » accepté : arrêt normal
    (standoff_pour) ou d'étape (etape_aller_voir, `rang` non None), puis le couloir. Tronqué : il ne
    s'approchera pas plus (l'étape est la DERNIÈRE) et `reste` = sa distance à l'objet à l'arrêt, que
    la phrase de fin dit (« tu t'es arrêté au bord du chemin ») ; sinon None."""
    if rang is None:
        standoff, derniere = standoff_pour(objet.emprise_m, garde_corps_m), None
    else:
        standoff, derniere = etape_aller_voir(objet, distance, garde_corps_m)
    standoff, tronque = arret_dans_le_couloir(pose, objet, standoff, trace)
    return standoff, (True if tronque and derniere is False else derniere), (standoff if tronque else None)


def flanc_corps_sur_m(reglages) -> float:
    """Ce que Didier doit garder libre de chaque côté pour ne pas être arrêté en passant devant un objet :
    `caisse.demi_largeur` + `zones.marge_arret_m`, lus comme garde_corps_sur_m, jamais recopiés (T166)."""
    flanc = float(reglages.caisse.demi_largeur) + float(reglages.zones.marge_arret_m)
    if not (math.isfinite(flanc) and flanc > 0):
        raise ValueError(f"flanc du corps sûr non valide : {flanc!r}")
    return flanc


def objet_en_travers(pose, objet, standoff: float, pois, flanc_m: float) -> dict | None:
    """T166 (séance du 25/12) : les champs de réponse (nom, et mètres avant lui) du premier objet connu que la ligne droite d'un « aller voir » accepté
    (de `pose` au point d'arrêt FINAL, à `standoff` m de `objet`) approcherait à moins de `flanc_m`
    (flanc_corps_sur_m : son corps sûr l'y arrêterait), ou None. Vers le carrousel, elle passait dans
    l'éléphant : Didier l'a accroché, et a accusé le manège. Ne fait que REFUSER : ni contournement, ni
    trajet changé. Déjà à moins de `flanc_m` d'un objet au départ : seul son rectangle nu compte (sinon il ne
    pourrait plus en repartir). Ignorés : l'objet visé, un objet `plat`, un objet dont le rectangle contient
    déjà Didier (herbe, tas de sable : il est dessus), un objet sans emprise (la Loire : le couloir la garde),
    ce qui n'est pas sur la carte."""
    d = math.hypot(objet.x - pose[0], objet.y - pose[1])
    if d <= standoff:
        return None
    part = (d - standoff) / d
    fin = pose[0] + part * (objet.x - pose[0]), pose[1] + part * (objet.y - pose[1])
    vise = poi_name_of(objet)
    touches = []
    for p in pois:
        if p.emprise is None or p.plat or p.name == vise or entree(p.emprise, *pose, *pose) == 0:
            continue
        m = entree(p.emprise, *pose, *fin, flanc_m)
        if m == 0:
            m = entree(p.emprise, *pose, *fin)
        if m is not None:
            touches.append((m, p.name))
    if not touches:
        return None
    metres, nom = min(touches)
    return {CHAT_MOVE_REPLY_OBSTACLE: nom, CHAT_MOVE_REPLY_OBSTACLE_M: round(metres, 1)}


def refus_halte(origine, *, off_by_david: bool, arret_pose: bool, latched_state, manoeuvre) -> str | None:
    """Raison de refuser une HALTE (bugs joués B5b, 26/12 ; CHAT_MOVE_REPLY_HALTE_RAISONS), ou None : elle ne
    sert qu'à Didier, et seulement quand sa route roule. Pas de condition de séance : un bug lancé de la page
    hors séance l'arrête aussi, et elle n'est qu'un arrêt. `arret_pose` : la vitesse TENUE est nulle (arrêt vocal,
    curseur à 0, panne `speed` à 0) ; elle rendrait les roues au bug alors qu'on les veut immobiles.
    `manoeuvre` : celle déjà ordonnée (GotoPolicy.owned), dont l'état « goto » n'est peut-être pas encore arrivé — la halte l'abandonnerait."""
    if origine != CHAT_MOVE_ORIGINE_DIDIER:
        return "origine"
    if off_by_david:
        return "route_off_par_david"
    if arret_pose:
        return "arret_pose"
    if latched_state != "on":
        return "pas_en_route"
    return None if manoeuvre is None else "manoeuvre"


@dataclass(frozen=True)
class GestureDecision:
    # "accepted" | "invalid" | "route_off_by_david" | "no_pose"
    effect: str
    reason: str | None = None   # invalid : "illisible" | "hors_bornes" | "recul" | "bord_du_chemin"
    name: str | None = None     # nom de la manœuvre — MÊME texte que route_driver (goto.*_name)
    order: str | None = None    # payload route_goto, si accepté
    reste_m: float | None = None  # « avancer » raccourci au bord du couloir : mètres non faits (T132)


def _number(value) -> float | None:
    """Nombre fini (jamais un booléen), sinon None — jamais d'exception : un entier JSON de 400
    chiffres faisait lever OverflowError à math.isfinite (revue O1, 19/11)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None


def _gesture(name: str, order: dict, *, pose_known: bool, off_by_david: bool) -> GestureDecision:
    """Refus communs à « aller voir », dans le même ordre (spec §7.2) : route
    OFF par David, puis pas de pose fraîche (route_driver resterait à zéro,
    mais le refus est DIT au journal plutôt que de laisser croire qu'il part)."""
    if off_by_david:
        return GestureDecision("route_off_by_david", name=name)
    if not pose_known:
        return GestureDecision("no_pose", name=name)
    return GestureDecision("accepted", name=name, order=json.dumps(order))


def decide_turn(intent: dict, *, pose_known: bool, off_by_david: bool) -> GestureDecision:
    """« Tourner » (spec §7.2) : {"angle_deg": a} signé, + = GAUCHE (ROS), ou
    compat {"sens": "gauche"|"droite"|"demi_tour"} (= +90 / −90 / +180).
    "angle_deg" présent fait foi (illisible -> refus, pas de repli sur "sens").
    0 < |a| ≤ TURN_MAX_DEG, sinon refus « hors_bornes » — jamais saturé : un
    pivot faux ne tourne pas. Ordre : {"turn_rad": radians(a)}."""
    if "angle_deg" in intent:
        angle = _number(intent["angle_deg"])
    else:
        sens = intent.get("sens")
        angle = TURN_DEG_COMPAT.get(sens.strip().lower()) if isinstance(sens, str) else None
    if angle is None:
        return GestureDecision("invalid", "illisible")
    if not 0.0 < abs(angle) <= TURN_MAX_DEG:
        return GestureDecision("invalid", "hors_bornes")
    rad = math.radians(angle)
    return _gesture(turn_name(rad), {"turn_rad": rad}, pose_known=pose_known, off_by_david=off_by_david)


def decide_forward(intent: dict, *, pose, trace, off_by_david: bool) -> GestureDecision:
    """« Avancer » (spec §7.3) : {"metres": m}, FORWARD_MIN_M ≤ m ≤ FORWARD_MAX_M.
    Négatif -> refus « recul » (on ne recule pas), sous 0,1 m ou trop loin ->
    « hors_bornes ». Puis route OFF par David ; pas de pose fraîche ou cap refusé
    (cap_odometrie) -> « no_pose ». Ordre : {"forward_m": m, "heading_rad": cap}.

    CAP DE L'ORDRE (relecture adverse T132 C1, 17/12) : l'ordre porte le cap lu ICI, et goto suit
    ce cap (il s'y aligne d'abord si Didier a tourné entre-temps) : le couloir est jugé sur la ligne
    droite réellement faite, pas sur un cap que la pose aura changé à l'exécution.
    COULOIR DU TRACÉ (T132, 17/12) : la ligne droite part sur ce cap ; si
    elle sort du couloir, elle est raccourcie au dernier point qui y reste (parcours_dans_le_couloir,
    la règle d'« aller voir ») — nom de l'ordre d'après la distance PERMISE (route_driver nomme
    l'ordre d'après ce qu'il reçoit), `reste_m` = mètres non faits. Moins de FORWARD_MIN_M permis ->
    refus « bord_du_chemin », aucun ordre. Sans tracé (moins de 2 points) : inchangé.
    `pose` : (x, y, cap_rad | None) ou None."""
    metres = _number(intent.get("metres"))
    if metres is None:
        return GestureDecision("invalid", "illisible")
    if metres < 0.0:
        return GestureDecision("invalid", "recul")
    if not FORWARD_MIN_M <= metres <= FORWARD_MAX_M:
        return GestureDecision("invalid", "hors_bornes")
    # Cap à 1e-4 rad (0,5 mm d'écart à 5 m) : le couloir est jugé sur la valeur EXACTE de l'ordre.
    cap = None if pose is None or pose[2] is None else round(pose[2], 4)
    decision = _gesture(forward_name(metres), {"forward_m": metres, "heading_rad": cap},
                        pose_known=cap is not None, off_by_david=off_by_david)
    if decision.effect != "accepted" or len(trace) < 2:
        return decision
    permis = parcours_dans_le_couloir(trace, pose[0], pose[1], math.cos(cap), math.sin(cap), metres)
    if permis >= metres:
        return decision
    permis = round(permis, 2)
    if permis < FORWARD_MIN_M:
        return GestureDecision("invalid", BORD_DU_CHEMIN)
    return GestureDecision("accepted", name=forward_name(permis),
                           order=json.dumps({"forward_m": permis, "heading_rad": cap}),
                           reste_m=round(metres - permis, 2))


@dataclass(frozen=True)
class TourDecision:
    # "accepted" | "unknown" | "no_tour" | "invalid" | "route_off_by_david" | "no_pose" | "too_far"
    effect: str
    objet: object | None = None   # theatre_contrats.objets.Objet
    reason: str | None = None     # invalid : "sens"
    name: str | None = None       # « tour de <poi> » — MÊME texte que route_driver (goto.tour_name)
    distance: float | None = None  # pose -> CENTRE du tour
    order: str | None = None      # payload route_goto, si accepté
    poi: str | None = None        # nom du POI tourné (None : objet vu)


def decide_tour(intent: dict, *, tableau, tours, pose, off_by_david: bool) -> TourDecision:
    """« Faire le tour de X » (spec §8.2-§8.3, lot O1), dans cet ordre : objet introuvable dans
    le tableau par son id -> « unknown » ; objet sans tour (objet vu, ou POI absent du fichier
    généré) -> « no_tour » ; sens autre que TOUR_SENS -> « invalid » (jamais deviné ; absent =
    TOUR_SENS_DEFAUT) ; puis comme « aller voir » : route OFF par David, pas de pose fraîche,
    centre du tour à plus de GOTO_MAX_DISTANCE_M. `tours` : {nom de POI: Tour} (la géométrie
    de l'orbite reste à la régie : objets de carte seulement, §6.5) ; `pose` : (x, y) ou None.
    Ordre : {"name", "orbit_x", "orbit_y", "orbit_r", "orbit_dir"}."""
    objet = _target(intent, tableau)
    if objet is None:
        return TourDecision("unknown")
    poi = poi_name_of(objet)
    name = tour_name(poi or objet.nom)
    tour: Tour | None = tours.get(poi) if poi is not None else None
    if tour is None:
        return TourDecision("no_tour", objet, name=name, poi=poi)
    sens = intent.get("sens", TOUR_SENS_DEFAUT)
    direction = TOUR_SENS.get(sens.strip().lower()) if isinstance(sens, str) else None
    if direction is None:
        return TourDecision("invalid", objet, reason="sens", name=name, poi=poi)
    if off_by_david:
        return TourDecision("route_off_by_david", objet, name=name, poi=poi)
    if pose is None:
        return TourDecision("no_pose", objet, name=name, poi=poi)
    distance = math.hypot(tour.x - pose[0], tour.y - pose[1])
    if distance > GOTO_MAX_DISTANCE_M:
        return TourDecision("too_far", objet, name=name, distance=distance, poi=poi)
    order = json.dumps({"name": name, "orbit_x": tour.x, "orbit_y": tour.y, "orbit_r": tour.radius,
                        "orbit_dir": direction})
    return TourDecision("accepted", objet, name=name, distance=distance, order=order, poi=poi)


@dataclass(frozen=True)
class TurnToDecision:
    """« Se tourner vers <objet> » (lot S2c)."""
    # "accepted" | "unknown" | "no_position" | "route_off_by_david" | "no_pose"
    # | "trop_pres" | "deja_face"
    effect: str
    objet: object | None = None   # theatre_contrats.objets.Objet
    angle_deg: float | None = None  # angle calcule (signe, + = gauche), pour le journal
    name: str | None = None       # « pivot +37° » — MÊME texte que route_driver (goto.turn_name)
    order: str | None = None      # payload route_goto, si accepte


# Sous cet ecart de cap, Didier regarde DEJA l'objet : pas de pivot (le corps sur interdit
# les micro-pivots aveugles, et un pivot de 2° ne se voit pas). Memes 10° que la tolerance
# d'ajustement de la spec S2c §5.
TURN_TO_TOL_DEG = 10.0
# Objet à moins de cette distance du CENTRE de Didier (m) : refus « trop_pres » (relecture
# adverse S2c, 28/11). Le cap vers un point quasi confondu avec la pose tient au bruit de
# l'odométrie — à 5 cm près, l'angle calculé peut valoir n'importe quoi. 0,3 m = la tolérance
# d'arrivée de goto.py (arrive_tol_m) : en deçà, la régie ne sait déjà plus où est l'objet.
TURN_TO_MIN_DISTANCE_M = 0.3
# Écart toléré à la norme 1 du quaternion de l'odométrie : au-delà (quaternion nul, abîmé), le
# cap qu'on en tirerait est faux SANS le dire (un quaternion nul donne un cap de 0) — refus.
QUATERNION_NORM_TOL = 0.01


def cap_odometrie(qx, qy, qz, qw) -> float | None:
    """Cap (rad) d'un quaternion de l'odométrie, par la MÊME formule que route_driver
    (route.yaw_from_quaternion), ou None s'il n'est pas un quaternion unitaire fini : nul,
    NaN, infini, de norme ≠ 1 à QUATERNION_NORM_TOL près (relecture adverse S2c, 28/11 :
    « se tourner vers » publiait un pivot calculé sur un cap inventé)."""
    q = [_number(v) for v in (qx, qy, qz, qw)]
    if any(v is None for v in q):
        return None
    norme = math.sqrt(sum(v * v for v in q))
    if not abs(norme - 1.0) <= QUATERNION_NORM_TOL:
        return None
    return yaw_from_quaternion(*q)


def decide_turn_to(intent: dict, *, tableau, pose, off_by_david: bool, emprises=None) -> TurnToDecision:
    """« Se tourner vers un objet NOMMÉ » (spec S2c §5), dans l'ordre de `decide_goto` :
    objet introuvable par son id -> « unknown » ; sans position FINIE en repère monde ->
    « no_position » ; route OFF par David -> « route_off_by_david » ; pas de pose fraîche, ou
    pose / cap non finis ou absents (quaternion refusé par cap_odometrie) -> « no_pose » (jamais
    un angle deviné : c'est TOUT le point du lot, et jamais de `turn_rad: NaN` publié) ; objet à
    moins de TURN_TO_MIN_DISTANCE_M du centre de Didier -> « trop_pres ».

    L'angle est CALCULÉ depuis la pose (x, y, cap) et la position de l'objet, jamais lu dans
    l'intention : le LLM nomme l'objet, il n'invente plus de valeur (séance du 25/11, « regarde
    l'éléphant à droite » -> pivot fixe de −90°). Déjà face à moins de TURN_TO_TOL_DEG ->
    « deja_face » (aucun ordre). Pas de refus « hors bornes » : l'angle, replié dans ]−180°,
    180°], est toujours dans TURN_MAX_DEG (180°) — la branche, inatteignable, est retirée.

    `pose` : (x, y, cap_rad) ou None ; cap_rad None = cap refusé — la SEULE décision qui a
    besoin du cap. Ordre : {"turn_rad": ...}, celui de `decide_turn` (même chemin, mêmes bornes)."""
    objet = _target(intent, tableau)
    if objet is None:
        return TurnToDecision("unknown")
    if objet.repere != "monde" or _number(objet.x) is None or _number(objet.y) is None:
        return TurnToDecision("no_position", objet)
    if off_by_david:
        return TurnToDecision("route_off_by_david", objet)
    pose = tuple(_number(v) for v in pose) if pose is not None else None
    if pose is None or len(pose) != 3 or any(v is None for v in pose):
        return TurnToDecision("no_pose", objet)
    x, y, yaw = pose
    # Relecture adverse de S4-f (C1) : un objet à emprise se vise au point de son BORD le plus proche,
    # comme « aller voir » (decide_goto), pas à son ancre — la façade des Nefs, pas un point devant elle.
    emprise = (emprises or {}).get(poi_name_of(objet))
    cx, cy = (objet.x, objet.y) if emprise is None else bord(emprise, x, y)[1:]
    if math.hypot(cx - x, cy - y) < TURN_TO_MIN_DISTANCE_M:
        return TurnToDecision("trop_pres", objet)
    rad = wrap_angle(math.atan2(cy - y, cx - x) - yaw)
    angle_deg = round(math.degrees(rad), 1)
    if abs(angle_deg) < TURN_TO_TOL_DEG:
        return TurnToDecision("deja_face", objet, angle_deg=angle_deg)
    return TurnToDecision("accepted", objet, angle_deg=angle_deg, name=turn_name(rad),
                          order=json.dumps({"turn_rad": rad}))
