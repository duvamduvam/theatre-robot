"""L'écrivain du tableau des objets (lot O0) — valeurs GRAVÉES (relevées à la main le 18/11 sur
config/chantiers.yaml et chantiers_tours.yaml : hypot/atan2 à la calculette, pas par le code testé).
Distances publiées au cm depuis S4-f (C2 : le sélecteur juge « déjà là » dessus, à 2,00 m pile).
Lot S4-f (14/12, T118) : distances au BORD de l'emprise rectangle (chantiers.yaml), recalculées à la
main : point du rectangle le plus proche (bornage de x et y sur ses côtés, cap 0 sur le Mail), puis
hypot. Ex. banc depuis (14 ; 0) : (35,28 ; 2,155) -> hypot(21,28 ; 2,155) = 21,39 (22,3 au centre).
Relecture adverse B1 : emprises « basses » (collisions coupant 0,02-1,0 m, élargies de 2 cm).

Porte du lot O0 : la séance du 15/11 rejouée en test pur — Didier à x = 14, « banc » -> « connu,
pas ici, 21 m » (test_seance_15_11_banc_pas_ici).

Mutants vérifiés à la main (18/11), chacun fait rougir au moins un test :
  - VUE_MAX_M ignoré (en vue = seulement l'angle)            -> test_seance_15_11_banc_pas_ici
  - champ : <= champ_demi_deg devenu < 45                     -> test_seance_15_11_en_vue
  - atteignable : PORTEE_M ignorée                            -> test_seance_15_11_en_vue
  - atteignable : repère robot accepté                        -> test_repere_robot_jamais_cible
  - centre (cx, cy) ignoré au profit de l'ancre               -> test_carte_depuis_payload_centre
  - péremption 120 s supprimée                                -> test_peremption_vu
  - sigma : croissance par mètre supprimée                    -> test_sigma_grandit_et_tombe
  - noms uniques : suffixe donné au plus proche               -> test_noms_uniques_le_plus_proche_garde
  - fusion vu<->carte : seuil emprise + 1 m remplacé par 1 m  -> test_fusion_vu_carte
Revue O1 (19/11) :
  - fusion sur le rayon de l'ORBITE (2,1) au lieu de l'emprise (1,1) -> test_fusion_vu_carte
  - emprise inconnue : défaut 1 m oublié (seuil = 2·sigma seul)       -> test_fusion_emprise_inconnue_un_metre
  - emprise lue sur le rayon d'orbite / perdue à la publication       -> test_carte_depuis_payload_centre,
                                                                         test_emprise_publiee
  - _fini qui laisse passer l'OverflowError                            -> test_carte_depuis_payload_nombre_geant
S4-d suite (10/12, approche par étapes) :
  - par_etapes sans la position sûre (repère, sigma, âge du vu)        -> test_par_etapes_au_dela_de_la_portee,
                                                                         test_par_etapes_vu_doit_etre_revu
"""
import json
import math
import os

import pytest
import yaml

from didier_perception import tableau as tb
from didier_perception.tableau import ObjetCarte, TableauObjets, carte_depuis_payload, sigma_creation
from didier_rehearsal.director import objects_payload
from didier_rehearsal.route import load_route, load_tours
from theatre_contrats import objets
from theatre_contrats.objets import ICI, PAS_ICI, decoder, encoder

CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                      "didier_rehearsal", "config")


def _carte_chantiers():
    """La VRAIE carte, par le VRAI payload de la régie (director.objects_payload)."""
    with open(os.path.join(CONFIG, "chantiers.yaml"), encoding="utf-8") as f:
        route = load_route(yaml.safe_load(f))
    with open(os.path.join(CONFIG, "chantiers_tours.yaml"), encoding="utf-8") as f:
        tours = load_tours(yaml.safe_load(f), route.pois)
    return carte_depuis_payload(json.loads(objects_payload(route.pois, tours)))


def _tableau_a(x, y, cap_deg):
    t = TableauObjets()
    t.poser_carte(_carte_chantiers())
    t.poser_pose("monde", x, y, math.radians(cap_deg))
    # Par le fil, comme le lit un lecteur.
    return decoder(encoder(t.instantane(0.0), None, 0))


# ================================================================ la séance du 15/11
def test_seance_15_11_banc_pas_ici():
    lu = _tableau_a(14.0, 0.0, 0.0)
    r = lu.resoudre("le banc")
    assert r.statut == PAS_ICI
    o = r.objet
    assert (o.id, o.x, o.y, o.distance_m, o.azimut_deg, o.cote) == ("carte/banc", 36.2, 2.496, 21.39, 5.8, "devant")
    assert (o.en_vue, o.atteignable) == (False, False)
    assert objets.ou_dit(o) == "à 21 m devant toi"


def test_seance_15_11_en_vue():
    lu = _tableau_a(14.0, 0.0, 0.0)
    en_vue = [(o.nom, o.distance_m, o.azimut_deg, o.atteignable) for o in lu.objets if o.en_vue]
    # Au bord (S4-f, emprises basses B1) : table (17,18 ; 1,78) -> 3,64 ; poster (21,83 ; -2,65) -> 8,27 ;
    # poubelle (25,945 ; 2,095) -> 12,13 ; carrousel : x dans [11,88 ; 14,52], bord y = -3,28 -> 3,28 ;
    # éléphant (11,074 ; -2,28) -> 3,71 ; Nefs : x dans [-0,02 ; 30,02], porte y = 6,86 -> 6,86 (10,2 à
    # l'ancre : hors de portée avant S4-f).
    # Azimut vers ce même point du bord (relecture adverse C1) : table atan2(1,78 ; 3,18) = 29,2° ; poster
    # atan2(-2,65 ; 7,83) = -18,7° ; poubelle atan2(2,095 ; 11,945) = 9,9° ; carrousel (14 ; -3,28) : -90° ;
    # éléphant atan2(-2,28 ; -2,926) = -142,1° ; Nefs (14 ; 6,86) : 90°, à GAUCHE (vers l'ancre : derrière).
    assert en_vue == [("table_basse", 3.64, 29.2, True), ("poster_bizarre", 8.27, -18.7, True),
                      ("poubelle_tri", 12.13, 9.9, False)]
    a_portee = [(o.nom, o.distance_m, o.cote) for o in lu.objets if o.a_portee and not o.en_vue]
    assert a_portee == [("carrousel", 3.28, "droite"), ("elephant", 3.71, "derriere"), ("nefs", 6.86, "gauche")]
    assert [round(o.azimut_deg, 1) for o in lu.objets if o.nom in ("carrousel", "elephant")] == [-90.0, -142.1]
    # Ce que David regardait à gauche : la table basse, à portée, résolue par un alias.
    assert lu.resoudre("la table").statut == ICI
    assert lu.resoudre("la table").objet.id == "carte/table_basse"
    # Trié par distance, tous là (30 POI), noms uniques.
    assert [o.nom for o in lu.objets[:3]] == ["carrousel", "table_basse", "elephant"]
    assert len(lu.objets) == 30 and len({o.nom for o in lu.objets}) == 30


def test_carte_depuis_payload_centre():
    carte = {o.nom: o for o in _carte_chantiers()}
    # Emprise = orbite 2,1 − dégagement 1,0 (majorant de la collision, à 0,1 m près).
    assert (carte["banc"].x, carte["banc"].y, carte["banc"].emprise_m, carte["banc"].tour) == (36.2, 2.496, 1.1, True)
    # Sans tour : l'ancre, emprise INCONNUE (jamais un défaut inventé).
    assert (carte["flaque"].x, carte["flaque"].y, carte["flaque"].emprise_m, carte["flaque"].tour) == (40.8, 0.0, None,
                                                                                                      False)
    assert carte["pigeon"].emprise_m == 0.5      # orbite au plancher 1,5 -> emprise ≤ 0,5
    assert carte["carrousel"].alias == ("carrousel", "manège", "chevaux de bois")
    assert carte["banc"].id == "carte/banc"
    assert (carte["pigeon"].x, carte["pigeon"].y) == (31.545, -2.4)    # centre ≠ ancre (31,6 ; -1,4)


def test_champ_bord_et_portee_de_vue():
    t = TableauObjets()
    # Objets à 5 m, azimuts 29,9° / 30,1° / -30,1°, puis un dans l'axe à 15,0 et 15,1 m.
    t.poser_carte([ObjetCarte("a", 4.331, 2.492), ObjetCarte("b", 4.323, 2.508), ObjetCarte("c", 4.323, -2.508),
                   ObjetCarte("d", 15.0, 0.0), ObjetCarte("e", 15.1, 0.0)])
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    assert [(o.nom, o.azimut_deg, o.en_vue) for o in t.instantane(0.0)] == [
        ("a", 29.9, True), ("b", 30.1, False), ("c", -30.1, False), ("d", 0.0, True), ("e", 0.0, False)]


def test_carte_depuis_payload_tolerant():
    assert [o.nom for o in carte_depuis_payload([{"name": "a", "x": 1, "y": 2}, {"name": "a", "x": 0, "y": 0},
                                                 {"name": "", "x": 1, "y": 1}, {"name": "b", "x": "1", "y": 1},
                                                 {"name": "c", "x": 1, "y": float("nan")}, 3])] == ["a"]
    with pytest.raises(ValueError):
        carte_depuis_payload({"name": "a"})


def test_sans_pose_rien_n_est_ici():
    t = TableauObjets()
    t.poser_carte(_carte_chantiers())
    o = {x.id: x for x in t.instantane(0.0)}["carte/banc"]
    assert (o.distance_m, o.azimut_deg, o.cote, o.en_vue, o.atteignable) == (None, None, None, False, False)


def test_pose_dans_un_autre_repere_ne_compare_pas():
    t = TableauObjets()
    t.poser_carte([ObjetCarte("banc", 1.0, 0.0)])
    t.poser_pose("odom", 0.0, 0.0, 0.0)
    assert t.instantane(0.0)[0].distance_m is None


# ================================================================ objets vus (sources pour O2)
def test_fusion_vu_carte():
    t = TableauObjets()
    t.poser_carte([ObjetCarte("banc", 36.2, 2.5, alias=("banc en bois",), emprise_m=1.1)])
    t.poser_pose("monde", 32.5, 0.0, 0.0)
    # « banc en bois » vu à 2,0 m du centre : sous emprise + 1 m = 2,1 (2·sigma = 0,6) -> c'est
    # le banc de la carte.
    assert t.observer("Banc en bois", "monde", 36.2, 4.5, 0.3, 10.0) == "carte/banc"
    o = t.instantane(11.0)[0]
    assert (o.sources, o.x, o.y, o.vu_il_y_a_s, o.en_vue) == (("carte", "vu"), 36.2, 2.5, 1.0, True)
    # À 2,2 m : un autre objet (le sac posé par un passant… nommé banc).
    assert t.observer("banc", "monde", 36.2, 4.7, 0.3, 12.0) == "vu/1"
    # Incertain (sigma 1,5 -> 2·sigma = 3,0 > 2,1) : à 2,9 m, c'est encore le banc.
    assert t.observer("banc", "monde", 36.2, 5.4, 1.5, 12.0) == "carte/banc"
    # Nom incompatible tout près : un autre objet aussi.
    assert t.observer("vélo orange", "monde", 36.0, 2.5, 0.3, 12.0) == "vu/2"


def test_fusion_emprise_inconnue_un_metre():
    t = TableauObjets()
    t.poser_carte([ObjetCarte("borne", 10.0, 0.0)])          # emprise inconnue -> 1 m + 1 m = 2 m
    assert t.observer("borne", "monde", 11.9, 0.0, 0.3, 1.0) == "carte/borne"
    assert t.observer("borne", "monde", 12.1, 0.0, 0.3, 1.0) == "vu/1"


def test_emprise_publiee():
    t = TableauObjets()
    t.poser_carte([ObjetCarte("banc", 5.0, 0.0, emprise_m=1.1), ObjetCarte("flaque", 8.0, 0.0)])
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    t.observer("sac", "monde", 3.0, 0.0, 0.3, 0.0)
    assert [(o.id, o.emprise_m) for o in t.instantane(0.0)] == [("vu/1", None), ("carte/banc", 1.1),
                                                                ("carte/flaque", None)]


def test_carte_depuis_payload_nombre_geant():
    # Revue O1 (19/11) : math.isfinite(10**400) lève OverflowError — jamais ici : élément sauté
    # (position illisible) ou emprise inconnue, jamais d'exception dans le callback de l'écrivain.
    carte = carte_depuis_payload([{"name": "a", "x": 10 ** 400, "y": 0.0},
                                  {"name": "b", "x": 1.0, "y": 2.0, "emprise": 10 ** 400},
                                  {"name": "c", "x": 1e7, "y": 0.0}])
    assert [(o.nom, o.x, o.y, o.emprise_m) for o in carte] == [("b", 1.0, 2.0, None)]


def test_noms_uniques_le_plus_proche_garde():
    t = TableauObjets()
    t.poser_carte([ObjetCarte("banc", 20.0, 0.0)])
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    t.observer("banc", "monde", 5.0, 0.0, 0.3, 0.0)
    t.observer("Banc", "monde", 8.0, 0.0, 0.3, 0.0)
    assert [(o.id, o.nom) for o in t.instantane(0.0)] == [("vu/1", "banc"), ("vu/2", "Banc 2"),
                                                          ("carte/banc", "banc 3")]


def test_revu_meme_objet():
    t = TableauObjets()
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    assert t.observer("vélo", "monde", 5.0, 1.0, 0.3, 0.0) == "vu/1"
    assert t.observer("vélo", "monde", 5.4, 1.2, 0.3, 4.0) == "vu/1"     # 0,45 m < 1 m : le même
    o = t.instantane(4.0)[0]
    assert (o.x, o.y, o.vu_il_y_a_s) == (5.4, 1.2, 0.0)


def test_vu_en_vue_puis_cible_puis_rien():
    t = TableauObjets()
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    t.observer("vélo", "monde", 5.0, 0.0, 0.3, 0.0)
    assert [(o.en_vue, o.atteignable) for o in t.instantane(2.9)] == [(True, True)]
    assert [(o.en_vue, o.atteignable) for o in t.instantane(3.0)] == [(False, True)]
    assert [(o.en_vue, o.atteignable) for o in t.instantane(9.9)] == [(False, True)]
    assert [(o.en_vue, o.atteignable) for o in t.instantane(10.0)] == [(False, False)]


def test_peremption_vu():
    t = TableauObjets()
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    t.observer("vélo", "monde", 5.0, 0.0, 0.3, 0.0)
    assert len(t.instantane(120.0)) == 1
    assert t.instantane(120.1) == []


def test_sigma_grandit_et_tombe():
    t = TableauObjets()
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    t.observer("vélo", "monde", 5.0, 0.0, 0.8, 0.0)
    t.deplacement(4.0, 1.0)                     # +0,2 m -> 1,0 : encore une cible
    assert [(o.sigma_m, o.atteignable) for o in t.instantane(1.0)] == [(1.0, True)]
    t.deplacement(1.0, 1.5)                     # 1,05 : plus une cible
    assert [(o.sigma_m, o.atteignable) for o in t.instantane(1.5)] == [(1.05, False)]
    t.deplacement(19.0, 2.0)                    # 2,0 : gardé
    assert len(t.instantane(2.0)) == 1
    t.deplacement(0.2, 2.5)                     # 2,01 : tombe
    assert t.instantane(2.5) == []


def test_repere_robot_jamais_cible():
    t = TableauObjets()
    t.observer("vélo", "robot", 4.0, 3.0, 0.3, 0.0)        # sans pose : relatif au robot
    o = t.instantane(1.0)[0]
    assert (o.distance_m, o.azimut_deg, o.cote, o.en_vue, o.atteignable) == (5.0, 36.9, "devant", True, False)
    t.deplacement(0.1, 2.0)                  # il bouge : la position tombe, le nom reste 30 s
    o = t.instantane(3.0)[0]
    assert (o.x, o.distance_m, o.en_vue, o.atteignable, o.nom) == (None, None, False, False, "vélo")
    assert len(t.instantane(32.0)) == 1
    assert t.instantane(32.1) == []


def test_sigma_creation():
    # §6.4 : max(0,3 ; 4 % de d) + d²/h × σ_incl ; h = 1,06 m.
    assert sigma_creation(5.0, 1.06, 0.0) == pytest.approx(0.3)
    assert sigma_creation(10.0, 1.06, 0.0) == pytest.approx(0.4)
    assert sigma_creation(6.0, 1.06, 0.5) == pytest.approx(0.3 + 0.2964, abs=1e-3)
    assert sigma_creation(10.0, 1.06, 0.5) == pytest.approx(0.4 + 0.8233, abs=1e-3)


def test_constantes_gravees():
    assert (tb.CHAMP_DEMI_DEG, tb.VUE_MAX_M, tb.EN_VUE_VU_S, tb.ATTEIGNABLE_VU_S, tb.SIGMA_ATTEIGNABLE_M,
            tb.SIGMA_MAX_M, tb.SIGMA_PAR_METRE, tb.VU_PEREMPTION_S, tb.NOM_APRES_MOUVEMENT_S) == (
        30.0, 15.0, 3.0, 10.0, 1.0, 2.0, 0.05, 120.0, 30.0)


# ================================================================ approche par étapes (S4-d suite)
def test_par_etapes_au_dela_de_la_portee():
    """Séance du 09/12 : le banc à 21,4 m (bord, S4-f) n'est pas atteignable d'un geste mais l'est par
    étapes ; la poubelle en vue à 12,1 m aussi ; la table basse à 3,6 m est atteignable, pas « par
    étapes » (les deux s'excluent)."""
    lu = _tableau_a(14.0, 0.0, 0.0)
    par_id = {o.id: (o.distance_m, o.atteignable, o.par_etapes) for o in lu.objets}
    assert par_id["carte/banc"] == (21.39, False, True)
    assert par_id["carte/poubelle_tri"] == (12.13, False, True)
    assert par_id["carte/table_basse"] == (3.64, True, False)
    assert not any(o.atteignable and o.par_etapes for o in lu.objets)


def test_par_etapes_vu_doit_etre_revu():
    """Un objet VU au-delà de la portée n'est « par étapes » que revu depuis moins de 10 s
    (ATTEIGNABLE_VU_S) et en repère fixe : sans carte, il devra être revu à chaque étape."""
    t = TableauObjets()
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    t.observer("vélo", "monde", 14.0, 0.0, 0.3, 0.0)
    assert [(o.atteignable, o.par_etapes) for o in t.instantane(9.9)] == [(False, True)]
    assert [(o.atteignable, o.par_etapes) for o in t.instantane(10.0)] == [(False, False)]
    r = TableauObjets()
    r.observer("vélo", "robot", 14.0, 0.0, 0.3, 0.0)        # repère robot : jamais une cible
    assert [(o.distance_m, o.atteignable, o.par_etapes) for o in r.instantane(1.0)] == [(14.0, False, False)]
    s = TableauObjets()
    s.poser_pose("monde", 0.0, 0.0, 0.0)
    s.observer("vélo", "monde", 14.0, 0.0, 1.2, 0.0)        # sigma 1,2 > 1 m : pas une cible
    assert [o.par_etapes for o in s.instantane(1.0)] == [False]


def test_par_etapes_jamais_au_dela_de_la_borne_du_regisseur():
    """Relecture Fable T115, point 2 : au-delà de 40 m (GOTO_MAX_DISTANCE_M, la borne de goto.py), le
    régisseur refuse (« too_far ») — l'écrivain ne dit donc PAS `par_etapes` : la bouche refuse
    d'emblée (« pas_ici ») au lieu de « j'y vais » suivi de « too_far » en boucle. Depuis (14 ; 0),
    au bord (S4-f, emprises basses B1) : la grue jaune — ses pieds seuls —, coin (48,58 ; -8,58) ->
    35,6 m, l'est ; le vélo, (58,29 ; 2,13) -> 44,3 m, non."""
    lu = _tableau_a(14.0, 0.0, 0.0)
    par_id = {o.id: (o.distance_m, o.atteignable, o.par_etapes) for o in lu.objets}
    assert par_id["carte/grue_jaune"] == (35.63, False, True)
    assert par_id["carte/velo_cadenas"] == (44.34, False, False)
    assert objets.GOTO_MAX_DISTANCE_M == 40.0
    # Vu à 55 m (repère fixe, revu) : pas par étapes ; 40 m pile l'est, 40,1 m non.
    for d, attendu in ((55.0, False), (40.0, True), (40.1, False)):
        t = TableauObjets()
        t.poser_pose("monde", 0.0, 0.0, 0.0)
        t.observer("vélo", "monde", d, 0.0, 0.3, 0.0)
        assert [(o.distance_m, o.par_etapes) for o in t.instantane(1.0)] == [(d, attendu)], d


# ================================================================ distance au BORD (S4-f, T118)
def test_s4f_flaque_dite_a_son_bord():
    """Séance du 14/12 : la flaque dite « à deux mètres », bord mouillé vu à 30 cm. Didier à 2,0 m
    de son centre (40,8 ; 0), en (38,8 ; 0) : bord mouillé en x = 39,43 -> 0,63 m, « à moins d'un
    mètre » ; emprise publiée 0 (rien à retrancher : « sur » = distance ≤ 0,5). Mutant : distance au
    centre gardée -> 2,0, rougit."""
    lu = _tableau_a(38.8, 0.0, 0.0)
    f = lu.par_id("carte/flaque")
    # Dans le repère du rectangle : |38,8 − 40,8| − 1,37 = 0,63 (au cm depuis C2).
    assert (f.distance_m, f.emprise_m, objets.ou_dit(f)) == (0.63, 0.0, "à moins d'un mètre devant toi")
    # Dedans : 0, il roule dedans.
    assert _tableau_a(40.8, 0.5, 0.0).par_id("carte/flaque").distance_m == 0.0


def test_s4f_rectangle_lu_du_payload_et_faux_ignore():
    rect = {"cx": 5.0, "cy": 0.0, "demi_x": 0.5, "demi_y": 0.5, "cap": 0.0}
    bon, faux = carte_depuis_payload([{"name": "a", "x": 5.0, "y": 0.0, "emprise_rect": rect},
                                      {"name": "b", "x": 5.0, "y": 0.0, "emprise_rect": {**rect, "demi_x": 0}}])
    assert (bon.rect is not None, faux.rect) == (True, None)
    t = TableauObjets()
    t.poser_carte([bon, faux])
    t.poser_pose("monde", 0.0, 0.0, 0.0)
    # « a » au bord (x = 4,5) ; « b » sans rectangle valide : au centre, comme avant.
    assert {o.nom: (o.distance_m, o.emprise_m) for o in t.instantane(0.0)} == {"a": (4.5, 0.0), "b": (5.0, None)}


def test_c1_direction_vers_le_bord_pas_vers_l_ancre():
    """Relecture adverse de S4-f (C1) : en (20 ; 0), cap nord, face à la porte des Nefs (y = 6,86), on
    disait « à gauche » (azimut vers l'ancre (4 ; 2) : atan2(2 ; -16) − 90° = 82,9°). Vers le point du bord
    le plus proche, (20 ; 6,86) : droit devant, en vue, à 6,9 m. Mutant : azimut vers l'ancre -> rougit."""
    n = _tableau_a(20.0, 0.0, 90.0).par_id("carte/nefs")
    assert (n.distance_m, n.azimut_deg, n.cote, n.en_vue) == (6.86, 0.0, "devant", True)
    # Dans la flaque (sur elle) : vers sa position, pas un azimut au hasard.
    f = _tableau_a(40.8, 0.5, 0.0).par_id("carte/flaque")
    assert (f.distance_m, f.azimut_deg) == (0.0, -90.0)


# ================================================================ partenaire de scène (lot T101)
# Mutants visés : paramètre vide qui laisse entrer le partenaire, fraîcheur 2 s ignorée ou
# changée, emprise perdue (la régie s'arrêterait à 2,9 m, borne prudente) ou rectangle (perdue à la
# régie), source hors contrat (objet rejeté au décodage), alias « moi » oublié.
def _avec_partenaire(nom, x, y, t_position, t):
    tab = TableauObjets(partenaire_nom=nom)
    tab.poser_pose("monde", 0.0, 0.0, 0.0)
    tab.poser_partenaire(x, y, t_position)
    return decoder(encoder(tab.instantane(t), None, 0))     # par le fil, comme le lit un lecteur


@pytest.mark.parametrize("nom", ["", "   "])
def test_partenaire_parametre_vide_rien_n_entre(nom):
    assert _avec_partenaire(nom, 4.0, 0.0, 10.0, 10.0).objets == ()


def test_partenaire_perime_apres_2_s():
    assert [o.id for o in _avec_partenaire("David", 4.0, 0.0, 10.0, 11.99).objets] == ["partenaire"]
    assert _avec_partenaire("David", 4.0, 0.0, 10.0, 12.0).objets == ()
    assert _avec_partenaire("David", 4.0, 0.0, 10.0, 15.0).objets == ()


def test_partenaire_a_4_m_objet_de_carte_atteignable_avec_l_emprise_d_une_personne():
    p = _avec_partenaire(" David ", 4.0, 0.0, 10.0, 10.0).par_id("partenaire")
    assert (p.nom, p.desc, p.alias, p.sources, p.repere, p.x, p.y) == \
        ("David", "ton partenaire", ("moi",), ("carte",), "monde", 4.0, 0.0)
    assert (p.emprise_m, p.distance_m, p.azimut_deg, p.cote, p.en_vue, p.atteignable, p.par_etapes, p.tour) == \
        (0.25, 4.0, 0.0, "devant", True, True, False, False)


def test_partenaire_au_depart_hors_du_champ():
    # Le départ de la sim, (-3 ; -3), vu de (0 ; 0) cap 0 : hypot = 4,24 ; atan2(-3 ; -3) = -135° -> « droite »
    # (borne incluse de contrat.cote : [-135 ; -45[), hors champ, atteignable.
    p = _avec_partenaire("David", -3.0, -3.0, 0.0, 0.0).par_id("partenaire")
    assert (p.distance_m, p.azimut_deg, p.cote, p.en_vue, p.atteignable) == (4.24, -135.0, "droite", False, True)


@pytest.mark.parametrize("dit", ["David", "david", "moi", "Moi !", "partenaire"])
def test_partenaire_resolu_par_son_nom_et_par_moi(dit):
    r = _avec_partenaire("David", 4.0, 0.0, 10.0, 10.0).resoudre(dit)
    assert (r.statut, r.objet.id) == (ICI, "partenaire")


def test_partenaire_passe_la_garde_de_la_bouche():
    """La garde de chat_node (objets.garde_geste) laisse partir « aller voir » du partenaire."""
    g = objets.garde_geste(_avec_partenaire("David", 4.0, 0.0, 10.0, 10.0), {"cmd": "aller_voir", "objet": "moi"})
    assert (g.effect, g.objet.id) == (None, "partenaire")
