"""Emprise au sol et distance au BORD (lot S4-f, 14/12, T118) — valeurs GRAVÉES, calculées à la main
(projection sur les axes du rectangle, bornage, hypot), jamais par la fonction testée. Avec, au même
lot : la garde « deja_la » de la bouche, sa phrase, et « tu n'as presque pas bougé ».

Mutations vérifiées à la main (14/12), chacune fait rougir au moins un test :
  - bord : cap ignoré (rectangle toujours aligné)            -> test_bord_rectangle_tourne
  - bord : distance au centre au lieu du bord                -> test_bord_rectangle_aligne
  - bord : point le plus proche = centre                     -> test_bord_rectangle_aligne
  - emprise_depuis accepte une demi-longueur nulle / un bool -> test_emprise_depuis_refuse_le_faux
  - deja_la : seuil < au lieu de <=, 30° ou dessus oubliés   -> test_regle_deja_la
  - reponse_corps : deja_la lu comme un refus, pivot tu      -> test_phrase_deja_la
  - corps_etat : fin d'un deja_la dite « presque pas bougé »  -> test_fin_d_un_deja_la_jamais_presque_pas_bouge
  - presque_immobile : seuil 0,3 oublié / « avancer » compris -> test_presque_pas_bouge
T132 (17/12), mutations vérifiées à la main :
  - phrase « il est encore à » gardée pour « avancer »       -> test_t132_a12_avancer_raccourci_dit_ce_qui_manquait
  - raison bord_du_chemin absente de REFUS_PHRASES            -> test_t132_a13_refus_au_bord_du_chemin_en_clair
"""
import math

import pytest

from theatre_contrats import corps_etat as ce
from theatre_contrats import objets
from theatre_contrats import reponse_corps as rc
from theatre_contrats.emprise import Emprise, bord, emprise_depuis
from theatre_contrats.objets import Objet, Tableau

NEFS = Emprise(15.0, 13.0, 15.4, 6.4, 0.0)               # chantiers.yaml : x -0,4..30,4, y 6,6..19,4


def test_bord_rectangle_aligne():
    # Devant la façade : point (1,21 ; 6,6), à 6,6 m.
    d, px, py = bord(NEFS, 1.21, 0.0)
    assert (round(d, 6), round(px, 6), round(py, 6)) == (6.6, 1.21, 6.6)
    # Coin : depuis (-3,4 ; 2,6), le coin (-0,4 ; 6,6) à hypot(3 ; 4) = 5.
    d, px, py = bord(NEFS, -3.4, 2.6)
    assert (round(d, 6), round(px, 6), round(py, 6)) == (5.0, -0.4, 6.6)
    # Dedans : 0, et le point lui-même.
    assert bord(NEFS, 15.0, 10.0) == (0.0, 15.0, 10.0)


def test_bord_rectangle_tourne():
    # Rectangle 2 x 1 (demi 1 et 0,5) centré en (0 ; 0), tourné de 90° : il couvre x de -0,5 à 0,5 et
    # y de -1 à 1. Depuis (2 ; 0) : bord à 1,5 m, point (0,5 ; 0). Sans le cap : 1,0 m, point (1 ; 0).
    d, px, py = bord(Emprise(0.0, 0.0, 1.0, 0.5, math.pi / 2), 2.0, 0.0)
    assert (round(d, 6), round(px, 6), round(py, 6)) == (1.5, 0.5, 0.0)
    # Le cap du quai (0,610865 rad = 35°) : lampadaire, carré de 0,3 m de demi-côté, vu à 1 m dans
    # l'axe de son x local : bord à 0,7 m.
    c, s = math.cos(0.610865), math.sin(0.610865)
    d, _, _ = bord(Emprise(72.436, 4.629, 0.3, 0.3, 0.610865), 72.436 + c, 4.629 + s)
    assert round(d, 6) == 0.7


def test_emprise_depuis_refuse_le_faux():
    bon = {"cx": 1, "cy": 2.5, "demi_x": 0.5, "demi_y": 0.25, "cap": 0.0}
    assert emprise_depuis(bon) == Emprise(1.0, 2.5, 0.5, 0.25, 0.0)
    assert emprise_depuis(bon).en_dict() == {"cx": 1.0, "cy": 2.5, "demi_x": 0.5, "demi_y": 0.25, "cap": 0.0}
    for faux in (None, [], {**bon, "demi_x": 0}, {**bon, "demi_y": -1.0}, {**bon, "cap": True},
                 {**bon, "cx": float("nan")}, {**bon, "cy": 10 ** 400}, {k: v for k, v in bon.items() if k != "cap"},
                 {**bon, "cx": "1"}):
        assert emprise_depuis(faux) is None, faux


def _objet(distance_m):
    return Objet(id="carte/flaque", nom="flaque", x=40.8, y=0.0, distance_m=distance_m, emprise_m=0.0,
                 azimut_deg=0.0, cote="devant", en_vue=True, atteignable=True)


def test_garde_geste_ne_tranche_plus_deja_la():
    # Décision du 14/12 (C2) : la bouche ne décide plus « déjà là » (un seul endroit : le sélecteur).
    pres = _objet(1.0)
    assert objets.garde_geste(Tableau((pres,)), {"cmd": "aller_voir", "objet": "flaque"}) == objets.Garde(None, None, pres)


def _vu(distance, azimut):
    return Objet(id="carte/banc", nom="banc", x=0.0, y=0.0, distance_m=distance, azimut_deg=azimut)


def test_regle_deja_la():
    """LA règle (objets.deja_la, lue par le sélecteur seul) : bord à 2,0 m au plus ; pas devant lui
    (|azimut| > 30°) -> pivot ; dessus (< 0,3 m) -> jamais de pivot ; distance inconnue -> il y va."""
    r = objets.deja_la
    assert [r(_vu(d, a)) for d, a in ((2.0, 0.0), (2.01, 0.0), (2.0, 30.0), (2.0, -30.1), (0.29, 90.0),
                                      (0.3, 90.0), (1.0, None), (None, 0.0))] == [
        "devant", None, "devant", "pivot", "devant", "pivot", "devant", None]
    assert (objets.DEJA_LA_M, objets.DEJA_LA_MARGE_M, objets.DEJA_LA_FACE_DEG, objets.DEJA_LA_DESSUS_M) == (
        2.0, 0.5, 30.0, 0.3)


def test_phrase_deja_la():
    demande = {"cmd": "aller_voir", "objet": "hangar_bleu"}
    assert rc.resultat("aller_voir", {"demande": demande, "effect": "deja_la", "distance_m": 1.6, "pivot": True}) == (
        "Tu y es déjà : hangar bleu est à 2 m de toi. Tu n'avances pas, tu t'arrêtes là et tu te tournes "
        "seulement vers lui.")
    assert rc.resultat("aller_voir", {"demande": demande, "effect": "deja_la", "distance_m": 0.0, "pivot": False}) == (
        "Tu y es déjà : hangar bleu est à moins d'un mètre de toi. Tu n'avances pas, tu t'arrêtes là.")
    assert rc.resultat("aller_voir", {"effect": "deja_la"}) == (
        "Tu y es déjà : cet objet est tout près de toi. Tu n'avances pas, tu t'arrêtes là.")
    assert ce.raison_dite("deja_la") == "tu y étais déjà"


def test_fin_d_un_deja_la_jamais_presque_pas_bouge():
    """C2 : l'arrivée à 0 m d'une demande marquée deja_la se dit « tu y étais déjà » (+ pivot)."""
    av = {"cmd": "aller_voir", "objet": "nefs"}
    assert ce.phrase_geste(ce.Geste(dict(av, deja_la="pivot"), "arrive", None, 0.0)) == (
        "Ton dernier geste (aller voir « nefs ») est fini : tu y étais déjà, tu t'es seulement tourné vers lui.")
    assert ce.phrase_geste(ce.Geste(dict(av, deja_la="devant"), "arrive", None, 0.0)) == (
        "Ton dernier geste (aller voir « nefs ») est fini : tu y étais déjà.")


AV = {"cmd": "aller_voir", "objet": "nefs", "origine": "david"}


@pytest.mark.parametrize("demande, parcouru, phrase", [
    (AV, 0.2, "Ton dernier geste (aller voir « nefs ») est fini : tu n'as presque pas bougé (0,2 m)."),
    (AV, 0.0, "Ton dernier geste (aller voir « nefs ») est fini : tu n'as presque pas bougé (0,0 m)."),
    (AV, 0.3, "Ton dernier geste (aller voir « nefs ») est fini : tu es arrivé après 0,3 m."),
    (AV, None, "Ton dernier geste (aller voir « nefs ») est fini : tu es arrivé."),
    ({"cmd": "avancer", "metres": 0.2}, 0.2, "Ton dernier geste (avancer de 0,2 m) est fini : tu es arrivé après 0,2 m."),
])
def test_presque_pas_bouge(demande, parcouru, phrase):
    assert ce.phrase_geste(ce.Geste(demande, "arrive", None, parcouru)) == phrase
    assert ce.PRESQUE_IMMOBILE_M == 0.3


def test_bord_du_chemin_jamais_arrive():
    """Relecture adverse B1 : arrêté au bord du couloir du tracé, l'objet encore à reste_m — la fin le dit,
    jamais « tu es arrivé ». reste_m n'est sur le fil que s'il existe (mutant : phrase d'arrivée gardée)."""
    g = ce.Geste(AV, "arrive", None, 4.9, 2.0)
    assert ce.phrase_geste(g) == (
        "Ton dernier geste (aller voir « nefs ») est fini : tu t'es arrêté au bord du chemin après 4,9 m, "
        "il est encore à 2,0 m.")
    assert ce._geste_lu({"demande": AV, "etat": "arrive", "raison": None, "parcouru_m": 4.9, "reste_m": 2.0}) == g
    assert ce._geste_lu({"demande": AV, "etat": "arrive", "raison": None, "parcouru_m": 4.9}).reste_m is None


def test_t132_a12_avancer_raccourci_dit_ce_qui_manquait():
    """T132 (A12) : « avancer 1 m » raccourci au bord du couloir après 0,3 m — reste_m = les mètres non
    faits, dits « il te manquait », jamais « il est encore à » (ce n'est pas un objet)."""
    g = ce.Geste({"cmd": "avancer", "metres": 1.0}, "arrive", None, 0.3, 0.7)
    assert ce.phrase_geste(g) == ("Ton dernier geste (avancer de 1,0 m) est fini : tu t'es arrêté au bord du "
                                   "chemin après 0,3 m, il te manquait 0,7 m.")


def test_t132_a13_refus_au_bord_du_chemin_en_clair():
    """T132 (A13) : « avancer » refusé par le régisseur, invalid / bord_du_chemin."""
    assert rc.raison({"effect": "invalid", "reason": "bord_du_chemin"}) == (
        "tu es au bord du chemin : tu ne vas pas plus loin par là")


def test_entree_dans_le_rectangle():
    """T166 : mètres avant d'entrer dans le rectangle élargi ; None si la droite passe à côté."""
    from theatre_contrats.emprise import entree
    e = Emprise(5.0, 0.0, 1.0, 0.5, 0.0)                                   # x de 4 à 6, y de -0,5 à 0,5
    assert entree(e, 0.0, 0.0, 10.0, 0.0) == pytest.approx(4.0)
    assert entree(e, 0.0, 0.0, 10.0, 0.0, 0.5) == pytest.approx(3.5)
    assert entree(e, 0.0, 0.0, 3.9, 0.0) is None                           # s'arrête avant
    assert entree(e, 0.0, 0.8, 10.0, 0.8) is None                          # parallèle, à côté
    assert entree(e, 0.0, 0.8, 10.0, 0.8, 0.5) == pytest.approx(3.5)       # la largeur touche
    assert entree(e, 5.0, 0.0, 10.0, 0.0) == 0.0                           # déjà dedans
    assert entree(e, 10.0, 0.0, 20.0, 0.0) is None                         # derrière lui
    assert entree(Emprise(5.0, 0.0, 1.0, 0.5, math.pi / 2), 0.0, 0.0, 10.0, 0.0) == pytest.approx(4.5)   # tourné
    assert entree(e, 3.0, -3.0, 6.0, 3.0) == pytest.approx(math.hypot(1.25, 2.5))   # en biais, entre en (4,25 ; -0,5)
