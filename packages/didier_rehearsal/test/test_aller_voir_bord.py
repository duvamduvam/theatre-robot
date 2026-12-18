"""« Aller voir » au BORD de l'emprise de l'objet (lot S4-f, 14/12, T118) — valeurs GRAVÉES, calculées
à la main sur les emprises de config/chantiers.yaml (point du rectangle le plus proche par bornage de
x et de y sur ses côtés — cap 0 sur le Mail —, puis hypot), jamais par theatre_contrats.emprise.bord.

Séance du 14/12 : à 3,43 m de l'ANCRE des Nefs (4 ; 2), Didier était à 6,86 m de leur porte (y = 6,86) ;
« aller voir » visait l'ancre, arrêt à 2,9 m : 0,24 m parcourus, « je suis tout contre le hangar ».
Depuis S4-f : distance et point visé au bord, arrêt compté depuis le bord. « Déjà là » est décidé par le
sélecteur seul (relecture adverse C2) : le régisseur exécute la demande marquée en arrivée à 0 m.

Mutations vérifiées à la main (14/12), chacune fait rougir au moins un test :
  - decide_goto ignore les emprises (centre / ancre)          -> test_nefs_a_3_43_m_de_l_ancre_avance_vers_la_facade
  - objet visé non ramené au bord (x, y du tableau gardés)     -> test_nefs_a_3_43_m_de_l_ancre_avance_vers_la_facade
  - emprise de l'objet visé gardée (arrêt 2,9 au lieu de 1,5)  -> test_objet_loin_arret_au_bord_plus_marge
  - deja_la marqué ignoré (trajet normal)                      -> test_node_deja_la_marque_arrivee_a_0_m
  - ordre_deja_la : arrêt plancher oublié, « devant » qui pivote -> test_ordre_deja_la_arrivee_a_0_m
  - garde du corps sûr oubliée depuis le bord                  -> test_garantie_hors_bande_d_arret_depuis_le_bord
Relecture adverse (B1, 14/12) : le point d'arrêt reste dans le COULOIR du tracé (COULOIR_M), sinon
Didier se garait à 0,1-0,4 m du bord des dalles (le vide). Mutants vérifiés, chacun rougit :
  - couloir ignoré (COULOIR_M = 100)                           -> test_balayage_jamais_a_moins_de_0_8_m_du_bord_des_dalles
  - limite = distance de départ seule (couloir oublié)         -> idem
  - tronqué sans reste (« bord_du_chemin »)                    -> test_nefs_a_3_43_m_de_l_ancre_avance_vers_la_facade
  - étape tronquée pas la dernière                             -> test_etape_tronquee_devient_la_derniere
  - couloir non branché dans director_node                     -> test_node_arret_tronque_au_bord_du_chemin
"""
import json
import math
import os

import pytest
import yaml

import test_director_node
from didier_rehearsal.contracts import GOTO_STANDOFF_M
from didier_rehearsal.decisions_gestes import (COULOIR_M, arret_aller_voir, decide_forward, decide_goto,
                                              decide_turn_to, etape_aller_voir, goto_order, ordre_deja_la)
from didier_rehearsal.route import load_route
from theatre_contrats import objets
from theatre_contrats.objets import Objet, Tableau

from test_director_node import _creer, _recevoir, regisseur  # noqa: F401 (fixture)
from test_director_node_goto import _aller_voirs, _intention, _odom, _ordres, _reponses

CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "chantiers.yaml")
GARDE = 0.90   # sim : caisse.x_avant 0,30 + zones.marge_arret_m 0,60 (machines/sim/robot/corps_sur.yaml)

with open(CONFIG, encoding="utf-8") as _f:
    ROUTE = load_route(yaml.safe_load(_f))
POIS = {p.name: p for p in ROUTE.pois}
EMPRISES = {p.name: p.emprise for p in ROUTE.pois}


def _objet(nom):
    """L'objet de carte tel que le tableau le publie (position = ancre : peu importe ici)."""
    return Objet(id="carte/" + nom, nom=nom, x=POIS[nom].x, y=POIS[nom].y)


def _goto(nom, pose, emprises=EMPRISES):
    return decide_goto({"cmd": "aller_voir", "objet": nom, "id": "carte/" + nom},
                       tableau=Tableau((_objet(nom),)), pose=pose, off_by_david=False, emprises=emprises)


def test_nefs_a_3_43_m_de_l_ancre_avance_vers_la_facade():
    # Didier sur le tracé à (1,21 ; 0) : à hypot(2,79 ; 2) = 3,43 m de l'ancre (4 ; 2). Le rectangle bas des
    # Nefs (hall et porte, élargis de 2 cm) couvre x de -0,02 à 30,02 et y de 6,86 à 19,02 : le bord le plus
    # proche est (1,21 ; 6,86), à 6,86 m. Pas « déjà là » : il AVANCE vers la façade.
    d = _goto("nefs", (1.21, 0.0))
    assert (d.effect, round(d.distance, 3), d.objet.x, round(d.objet.y, 3), d.objet.emprise_m) == (
        "accepted", 6.86, 1.21, 6.86, 0.0)
    # Couloir (B1) : arrêt normal à 1,5 m de la porte, en (1,21 ; 5,36), à hypot(0,79 ; 5,36) = 5,42 m du
    # tracé (qui commence en (2 ; 0)) — hors couloir. Il s'arrête au dernier point à 5,0 m au plus :
    # hypot(0,79 ; t) ≤ 5 -> t ≤ 4,937, soit 4,90 au pas de 0,05 ; arrêt à 6,86 − 4,90 = 1,96 m de la porte,
    # « au bord du chemin ». En étape (rang 1), l'étape tronquée est la DERNIÈRE.
    assert arret_aller_voir(d.objet, d.distance, (1.21, 0.0), GARDE, None, ROUTE.waypoints) == (1.96, None, 1.96)
    assert arret_aller_voir(d.objet, d.distance, (1.21, 0.0), GARDE, 1, ROUTE.waypoints) == (1.96, True, 1.96)
    assert json.loads(goto_order(d.objet, GARDE, 1.96)) == {"name": "nefs", "x": 1.21, "y": 6.86, "standoff": 1.96}
    # Sans emprise (calcul d'avant) : l'ancre à 3,43 m, et c'était « déjà là » à tort.
    avant = _goto("nefs", (1.21, 0.0), emprises={})
    assert (round(avant.distance, 2), avant.objet.x, avant.objet.y) == (3.43, 4.0, 2.0)


def test_flaque_a_2_m_de_son_centre_au_bord():
    # Flaque centrée en (40,8 ; 0), bord mouillé 1,35 m devant (+ 2 cm) : x de 39,43 à 42,17. Didier à 2,0 m
    # du centre, en (38,8 ; 0) : le bord est à 0,63 m (le sélecteur dira « déjà là », règle objets.deja_la).
    d = _goto("flaque", (38.8, 0.0))
    assert (d.effect, round(d.distance, 3), d.objet.x, d.objet.y) == ("accepted", 0.63, 39.43, 0.0)
    # Dans la flaque (Didier roule dedans) : distance 0.
    assert _goto("flaque", (40.8, 0.5)).distance == 0.0


def test_objet_loin_arret_au_bord_plus_marge():
    # Banc : x de 35,28 à 37,12, y de 2,155 à 2,665. Depuis (20 ; 0), son coin (35,28 ; 2,155) à
    # hypot(15,28 ; 2,155) = 15,431 m. Arrêt à 1,5 m de ce coin (et non 2,9 m d'un centre), dans le couloir.
    d = _goto("banc", (20.0, 0.0))
    assert (d.effect, round(d.distance, 3), d.objet.x, d.objet.y) == ("accepted", 15.431, 35.28, 2.155)
    assert json.loads(goto_order(d.objet, GARDE)) == {"name": "banc", "x": 35.28, "y": 2.155, "standoff": 1.5}
    assert arret_aller_voir(d.objet, d.distance, (20.0, 0.0), GARDE, None, ROUTE.waypoints) == (1.5, None, None)
    # En étapes (T115) : une étape s'arrête à 15,431 − 10 = 5,43 m du bord, pas la dernière.
    assert etape_aller_voir(d.objet, d.distance, GARDE) == (5.43, False)
    assert etape_aller_voir(d.objet, 11.0, GARDE) == (1.5, True)


@pytest.mark.parametrize("garde, attendu", [(0.5, 1.5), (0.9, 1.5), (1.2, 1.7), (2.0, 2.5)])
def test_garantie_hors_bande_d_arret_depuis_le_bord(garde, attendu):
    # Depuis le BORD, l'arrêt reste au moins garde du corps sûr + GOTO_MARGE_M (0,5) : l'avant de Didier
    # (x_avant) ne finit jamais dans la bande ARRET de son corps sûr, tolérance d'arrivée comprise.
    d = _goto("banc", (20.0, 0.0))
    arret = json.loads(goto_order(d.objet, garde))["standoff"]
    assert arret == attendu and arret >= garde + 0.5


def test_ordre_deja_la_arrivee_a_0_m():
    # C2 : arrêt = la distance actuelle (au moins 0,8 m, plancher de route_driver) : goto.py ne roule pas,
    # pivote (FACE) et finit « arrived ». « pivot » vise le point du bord ; « devant », droit devant au même
    # éloignement : (10 ; 0) cap 90°, 1,8 m -> (10 ; 1,8), aucun pivot.
    banc = Objet(id="carte/banc", nom="banc", x=11.0, y=1.5, emprise_m=0.0)
    assert json.loads(ordre_deja_la(banc, 1.8, "pivot", (10.0, 0.0, 0.0))) == {
        "name": "banc", "x": 11.0, "y": 1.5, "standoff": 1.8}
    assert json.loads(ordre_deja_la(banc, 1.8, "devant", (10.0, 0.0, math.pi / 2))) == {
        "name": "banc", "x": 10.0, "y": 1.8, "standoff": 1.8}
    assert json.loads(ordre_deja_la(banc, 0.2, "devant", (10.0, 0.0, 0.0))) == {
        "name": "banc", "x": 10.8, "y": 0.0, "standoff": 0.8}
    # Sans cap frais : le bord (un pivot plutôt qu'un cap deviné).
    assert json.loads(ordre_deja_la(banc, 1.8, "devant", None))["x"] == 11.0


def test_seuil_deja_la_egal_a_l_arret_le_plus_court_plus_marge():
    # objets.DEJA_LA_M (règle du sélecteur) = arrêt d'« aller voir » le plus court (1,5) + 0,5.
    assert objets.DEJA_LA_M == GOTO_STANDOFF_M + objets.DEJA_LA_MARGE_M == 2.0


def _route_avec_emprise():
    """Le banc du banc de test du nœud, avec une emprise : x de 4,5 à 5,5, y de -0,5 à 0,5."""
    route = json.loads(json.dumps(test_director_node.ROUTE))
    route["pois"][0]["emprise"] = {"cx": 5.0, "cy": 0.0, "demi_x": 0.5, "demi_y": 0.5, "cap": 0.0}
    return route


def test_node_deja_la_marque_arrivee_a_0_m(regisseur, monkeypatch, tmp_path):
    # Demande marquée par le sélecteur (C2) : acceptée, ordre d'arrivée à 0 m — pivot face au bord (4,5 ; 0),
    # arrêt = 1,5 m (la distance actuelle), pas de trajet ni de couloir ; journal et réponse le portent.
    monkeypatch.setattr(test_director_node, "ROUTE", _route_avec_emprise())
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 3.0, 0.0, cap_deg=90.0)                     # bord du banc en x = 4,5 : 1,5 m
    intent = dict(_intention(n, "aller_voir", "banc"), deja_la="pivot")
    _recevoir(n, "jeu/chat_move", json.dumps(intent))
    assert _aller_voirs(n) == [{"objet": "banc", "id": "carte/banc", "effect": "accepted", "name": "banc",
                                "distance": 1.5, "deja_la": "pivot"}]
    assert _ordres(n) == [{"name": "banc", "x": 4.5, "y": 0.0, "standoff": 1.5}]
    assert _reponses(n) == [{"demande": intent, "effect": "accepted", "reason": None, "name": "banc",
                             "source": "director"}]
    # « devant » : cible droit devant (cap 90° : (3 ; 1,5)), aucun pivot.
    _recevoir(n, "jeu/chat_move", json.dumps(dict(intent, deja_la="devant")))
    assert _ordres(n)[-1] == {"name": "banc", "x": 3.0, "y": 1.5, "standoff": 1.5}


# ================================================================ balayage (relecture adverse B1)
# Dalles de `chantiers` (mêmes valeurs que didier_core/test/unit/test_chantiers_world.py) : le Mail,
# x de -5 à 71,89, y de -6 à 6 ; le quai, 104,19 x 12 centré en (111,126 ; 28,796), cap 35°.
DALLES = (((33.445, 0.0), 76.89 / 2, 6.0, 0.0), ((111.125528, 28.796405), 104.19 / 2, 6.0, 0.610865))
MARGE_MIN = 0.8              # centre de Didier -> bord des dalles (décision du 14/12)


def _locale(dalle, x, y):
    (cx, cy), _dx, _dy, cap = dalle
    c, s = math.cos(cap), math.sin(cap)
    return (x - cx) * c + (y - cy) * s, -(x - cx) * s + (y - cy) * c


def _bords(dalle):
    """Les 4 côtés de la dalle, en coordonnées du monde."""
    (cx, cy), dx, dy, cap = dalle
    c, s = math.cos(cap), math.sin(cap)
    coins = [(cx + u * c - v * s, cy + u * s + v * c) for u, v in ((-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy))]
    return list(zip(coins, coins[1:] + coins[:1]))


def _partie_dedans(dalle, a, b):
    """[t0, t1] du segment a -> b contenu dans la dalle (Liang-Barsky), ou None."""
    (ua, va), (ub, vb) = _locale(dalle, *a), _locale(dalle, *b)
    _c, dx, dy, _cap = dalle
    t0, t1 = 0.0, 1.0
    for p, q in ((ua - ub, ua + dx), (ub - ua, dx - ua), (va - vb, va + dy), (vb - va, dy - va)):
        if p == 0.0:
            if q < 0.0:
                return None
        elif p < 0.0:
            t0 = max(t0, q / p)
        else:
            t1 = min(t1, q / p)
    return (t0, t1) if t0 <= t1 else None


def marge_aux_dalles(x, y):
    """Plus grand disque centré en (x, y) contenu dans l'UNION des dalles (< 0 dehors). Relecture adverse
    T132 (17/12) : mesurée dalle par dalle, la marge était sous-estimée au coude (les deux dalles sont
    coplanaires, coins joints en (71,89 ; −6,00)) : on n'y compte que les bords de l'union, c'est-à-dire
    les morceaux du bord d'une dalle qui ne sont pas dans l'autre."""
    dehors = -math.inf
    for dalle in DALLES:
        u, v = _locale(dalle, x, y)
        dehors = max(dehors, min(dalle[1] - abs(u), dalle[2] - abs(v)))
    if dehors < 0.0:
        return dehors
    meilleure = math.inf
    for i, dalle in enumerate(DALLES):
        for a, b in _bords(dalle):
            morceaux = [(0.0, 1.0)]
            for autre in DALLES[:i] + DALLES[i + 1:]:
                dedans = _partie_dedans(autre, a, b)
                if dedans is not None:
                    morceaux = [m for t0, t1 in morceaux
                                for m in ((t0, min(t1, dedans[0])), (max(t0, dedans[1]), t1)) if m[0] < m[1]]
            for t0, t1 in morceaux:
                ex, ey = b[0] - a[0], b[1] - a[1]
                t = max(t0, min(t1, ((x - a[0]) * ex + (y - a[1]) * ey) / (ex * ex + ey * ey)))
                meilleure = min(meilleure, math.hypot(x - a[0] - t * ex, y - a[1] - t * ey))
    return meilleure


def test_helper_marge_aux_dalles():
    assert tuple(round(marge_aux_dalles(*p), 6) for p in ((20.0, 0.0), (20.0, 5.2), (20.0, -6.5), (-4.5, 0.0))) == (
        6.0, 0.8, -0.5, 0.5)
    # Coude : en (71 ; −4), le bout du Mail (x = 71,89, à 0,89 m) est DANS le quai, ce n'est pas un bord ;
    # le bord le plus proche est le bas du Mail (y = −6) : 2,0 m. Mesurée sur le Mail seul : 0,89.
    assert round(marge_aux_dalles(71.0, -4.0), 6) == 2.0


def test_balayage_jamais_a_moins_de_0_8_m_du_bord_des_dalles():
    """Comme la relecture : tous les POI à emprise, départs tous les 2 m sur le tracé (pose de spawn
    comprise), « aller voir » ordinaire et première étape. Le point d'arrêt (là où goto.py arrête le
    centre de Didier : à `standoff` du point visé sur la droite de départ, ou sur place s'il y est déjà)
    garde au moins MARGE_MIN jusqu'au bord des dalles."""
    trace = ((0.0, 0.0),) + ROUTE.waypoints
    departs = []
    for (ax, ay), (bx, by) in zip(trace, trace[1:]):
        n = max(1, int(math.dist((ax, ay), (bx, by)) // 2.0))
        departs += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n)]
    pires, vus = [], 0
    for nom, emprise in EMPRISES.items():
        if emprise is None:
            continue
        for pose in departs:
            d = _goto(nom, pose)
            if d.effect != "accepted":
                continue
            for rang in (None, 1):
                arret = arret_aller_voir(d.objet, d.distance, pose, GARDE, rang, ROUTE.waypoints)[0]
                k = max(0.0, (d.distance - arret) / d.distance) if d.distance > 0 else 0.0
                sx, sy = pose[0] + k * (d.objet.x - pose[0]), pose[1] + k * (d.objet.y - pose[1])
                pires.append((round(marge_aux_dalles(sx, sy), 3), nom, pose, rang))
                vus += 1
    assert vus > 1000
    pires.sort(key=lambda p: p[0])
    assert pires[0][0] >= MARGE_MIN, pires[:5]
    assert COULOIR_M == 5.0


def test_t132_a11_balayage_avancer_jamais_a_moins_de_0_8_m_du_bord_des_dalles():
    """T132 (A11, remis après la relecture adverse) : départs tous les 2 m du tracé (pose de spawn
    comprise), décalés de 0 ; ±2,5 ; ±4,9 m à sa perpendiculaire, caps tous les 30°, « avancer » 1 et 5 m.
    Point d'arrivée (forward_m sur le cap de l'ordre) à au moins MARGE_MIN du bord des dalles. Pire
    arrivée relevée par la relecture le 17/12 : 0,998 m (gravée)."""
    trace = ((0.0, 0.0),) + ROUTE.waypoints
    departs = []
    for (ax, ay), (bx, by) in zip(trace, trace[1:]):
        n = max(1, int(math.dist((ax, ay), (bx, by)) // 2.0))
        nx, ny = -(by - ay) / math.dist((ax, ay), (bx, by)), (bx - ax) / math.dist((ax, ay), (bx, by))
        departs += [(ax + (bx - ax) * k / n + o * nx, ay + (by - ay) * k / n + o * ny)
                    for k in range(n) for o in (0.0, 2.5, -2.5, 4.9, -4.9)]
    pires, vus = [], 0
    for x, y in departs:
        for degres in range(0, 360, 30):
            for metres in (1.0, 5.0):
                d = decide_forward({"cmd": "avancer", "metres": metres}, pose=(x, y, math.radians(degres)),
                                   trace=ROUTE.waypoints, off_by_david=False)
                if d.effect != "accepted":
                    continue
                ordre = json.loads(d.order)
                ax, ay = (x + ordre["forward_m"] * math.cos(ordre["heading_rad"]),
                          y + ordre["forward_m"] * math.sin(ordre["heading_rad"]))
                pires.append((round(marge_aux_dalles(ax, ay), 3), (x, y), degres, metres))
                vus += 1
    assert vus > 5000
    pires.sort(key=lambda p: p[0])
    assert pires[0][0] >= MARGE_MIN, pires[:5]
    assert pires[0][0] == 0.998, pires[:5]


def test_etape_tronquee_devient_la_derniere():
    # Nefs depuis (40 ; 0) : coin de la porte (30,02 ; 6,86), à hypot(9,98 ; 6,86) = 12,11 m. Étape 1 :
    # arrêt à 12,11 − 10 = 2,11 m, pas la dernière. Mais la droite de départ s'écarte du tracé de 0,566 m
    # par mètre (6,86 / 12,11) : 5,0 m d'écart à 8,83 m, soit 8,80 au pas de 0,05 ; arrêt à 12,11 − 8,80 =
    # 3,31 m, au bord du chemin — l'étape est la DERNIÈRE (il ne s'approchera pas plus).
    d = _goto("nefs", (40.0, 0.0))
    assert (round(d.distance, 2), d.objet.x, d.objet.y) == (12.11, 30.02, 6.86)
    assert etape_aller_voir(d.objet, d.distance, GARDE) == (2.11, False)
    assert arret_aller_voir(d.objet, d.distance, (40.0, 0.0), GARDE, 1, ROUTE.waypoints) == (3.31, True, 3.31)


def _route_hors_couloir():
    """Banc de test du nœud, plus un hangar dont la façade (y = 7) est à 7 m du tracé (y = 0)."""
    route = json.loads(json.dumps(test_director_node.ROUTE))
    route["pois"].append({"name": "hangar", "x": 10.0, "y": 3.0, "radius": 4.0,
                          "emprise": {"cx": 10.0, "cy": 9.0, "demi_x": 3.0, "demi_y": 2.0, "cap": 0.0}})
    return route


def test_node_arret_tronque_au_bord_du_chemin(regisseur, monkeypatch, tmp_path):
    # Depuis (10 ; 0) : façade en (10 ; 7), arrêt normal à 5,5 m du tracé, hors couloir. Il s'arrête à
    # y = 5,0 : 7 − 5 = 2,0 m de la façade, et la réponse le dit (bord_du_chemin).
    monkeypatch.setattr(test_director_node, "ROUTE", _route_hors_couloir())
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 10.0, 0.0)
    intent = _intention(n, "aller_voir", "hangar")
    _recevoir(n, "jeu/chat_move", json.dumps(intent))
    assert _ordres(n) == [{"name": "hangar", "x": 10.0, "y": 7.0, "standoff": 2.0}]
    assert _reponses(n)[-1]["bord_du_chemin"] == 2.0 and _reponses(n)[-1]["effect"] == "accepted"
    assert _aller_voirs(n)[-1]["bord_du_chemin"] == 2.0


def test_c1_se_tourner_vers_la_facade_pas_vers_l_ancre():
    # Relecture adverse C1 : en (20 ; 0), cap est, « tourne-toi vers les Nefs » vise (20 ; 6,86), +90° ;
    # vers l'ancre (4 ; 2) c'était atan2(2 ; -16) = +172,9°. Mutant : emprises ignorées -> rougit.
    intent = {"cmd": "tourner_vers", "objet": "nefs", "id": "carte/nefs"}
    d = decide_turn_to(intent, tableau=Tableau((_objet("nefs"),)), pose=(20.0, 0.0, 0.0), off_by_david=False,
                       emprises=EMPRISES)
    assert (d.effect, d.angle_deg, d.name) == ("accepted", 90.0, "pivot +90°")
    avant = decide_turn_to(intent, tableau=Tableau((_objet("nefs"),)), pose=(20.0, 0.0, 0.0), off_by_david=False)
    assert avant.angle_deg == 172.9
    # Dans la flaque : trop près de son bord pour viser un cap (refus « trop_pres »).
    f = decide_turn_to({"cmd": "tourner_vers", "objet": "flaque", "id": "carte/flaque"},
                       tableau=Tableau((_objet("flaque"),)), pose=(40.8, 0.5, 0.0), off_by_david=False, emprises=EMPRISES)
    assert f.effect == "trop_pres"


def test_node_se_tourner_vers_le_bord(regisseur, monkeypatch, tmp_path):
    # Hangar du banc (x de 7 à 13, y de 7 à 11) depuis (14 ; 0), cap est : coin (13 ; 7), atan2(7 ; -1) =
    # 98,1° ; vers l'ancre (10 ; 3) ce serait 143,1°.
    monkeypatch.setattr(test_director_node, "ROUTE", _route_hors_couloir())
    n = _creer(regisseur, monkeypatch, tmp_path, [])
    _odom(n, 14.0, 0.0, cap_deg=0.0)
    _recevoir(n, "jeu/chat_move", json.dumps(_intention(n, "tourner_vers", "hangar")))
    assert [round(math.degrees(o["turn_rad"]), 1) for o in _ordres(n)] == [98.1]
