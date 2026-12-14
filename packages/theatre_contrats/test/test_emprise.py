"""Emprise au sol et distance au BORD (lot S4-f, 14/12, T118) — valeurs GRAVÉES, calculées à la main
(projection sur les axes du rectangle, bornage, hypot), jamais par la fonction testée. Avec, au même
lot : la garde « deja_la » de la bouche, sa phrase, et « tu n'as presque pas bougé ».

Mutations vérifiées à la main (14/12), chacune fait rougir au moins un test :
  - bord : cap ignoré (rectangle toujours aligné)            -> test_bord_rectangle_tourne
  - bord : distance au centre au lieu du bord                -> test_bord_rectangle_aligne
  - bord : point le plus proche = centre                     -> test_bord_rectangle_aligne
  - emprise_depuis accepte une demi-longueur nulle / un bool -> test_emprise_depuis_refuse_le_faux
  - garde_geste : deja_la retiré                             -> test_garde_geste_deja_la
  - garde_geste : seuil < au lieu de <=                      -> test_garde_geste_deja_la
  - reponse_corps : deja_la lu comme un refus                -> test_phrase_deja_la
  - presque_immobile : seuil 0,3 oublié / « avancer » compris -> test_presque_pas_bouge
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


def test_garde_geste_deja_la():
    # Bord à 2,0 m (DEJA_LA_M, plancher du seuil du régisseur) : aucun geste publié ; à 2,1 m, il part.
    g = objets.garde_geste
    pres, loin = _objet(2.0), _objet(2.1)
    assert g(Tableau((pres,)), {"cmd": "aller_voir", "objet": "flaque"}) == objets.Garde("deja_la", None, pres)
    assert g(Tableau((loin,)), {"cmd": "aller_voir", "objet": "flaque"}) == objets.Garde(None, None, loin)
    # Les autres gestes vers un objet ne sont pas concernés (se tourner, en faire le tour).
    assert g(Tableau((pres,)), {"cmd": "tourner_vers", "objet": "flaque"}) == objets.Garde(None, None, pres)
    assert (objets.DEJA_LA_M, objets.DEJA_LA_MARGE_M) == (2.0, 0.5)


def test_phrase_deja_la():
    demande = {"cmd": "aller_voir", "objet": "hangar_bleu"}
    assert rc.resultat("aller_voir", {"demande": demande, "effect": "deja_la", "distance_m": 1.6}) == (
        "Rien n'est parti : tu y es déjà, hangar bleu est à 2 m de toi ; tu n'as pas bougé.")
    assert rc.resultat("aller_voir", {"demande": demande, "effect": "deja_la", "distance_m": 0.0}) == (
        "Rien n'est parti : tu y es déjà, hangar bleu est à moins d'un mètre de toi ; tu n'as pas bougé.")
    assert rc.resultat("aller_voir", {"effect": "deja_la"}) == (
        "Rien n'est parti : tu y es déjà, cet objet est tout près de toi ; tu n'as pas bougé.")
    # Fin de geste refusée au tableau de bord du corps (corps/etat) : la raison en clair.
    assert ce.raison_dite("deja_la") == "tu y étais déjà"


AV = {"cmd": "aller_voir", "objet": "nefs", "origine": "david"}


@pytest.mark.parametrize("demande, parcouru, phrase", [
    (AV, 0.2, "Ton dernier geste (aller voir « nefs ») est fini : tu n'as presque pas bougé (0,2 m)."),
    (AV, 0.0, "Ton dernier geste (aller voir « nefs ») est fini : tu n'as presque pas bougé (0,0 m)."),
    (AV, 0.3, "Ton dernier geste (aller voir « nefs ») est fini : tu es arrivé après 0,3 m."),
    (AV, None, "Ton dernier geste (aller voir « nefs ») est fini : tu es arrivé."),
    ({"cmd": "avancer", "metres": 0.2}, 0.2, "Ton dernier geste (avancer de 0,2 m) est fini : tu es arrivé après 0,2 m."),
])
def test_presque_pas_bouge(demande, parcouru, phrase):
    assert ce._phrase_geste(ce.Geste(demande, "arrive", None, parcouru)) == phrase
    assert ce.PRESQUE_IMMOBILE_M == 0.3


def test_bord_du_chemin_jamais_arrive():
    """Relecture adverse B1 : arrêté au bord du couloir du tracé, l'objet encore à reste_m — la fin le dit,
    jamais « tu es arrivé ». reste_m n'est sur le fil que s'il existe (mutant : phrase d'arrivée gardée)."""
    g = ce.Geste(AV, "arrive", None, 4.9, 2.0)
    assert ce._phrase_geste(g) == (
        "Ton dernier geste (aller voir « nefs ») est fini : tu t'es arrêté au bord du chemin après 4,9 m, "
        "il est encore à 2,0 m.")
    assert ce._geste_lu({"demande": AV, "etat": "arrive", "raison": None, "parcouru_m": 4.9, "reste_m": 2.0}) == g
    assert ce._geste_lu({"demande": AV, "etat": "arrive", "raison": None, "parcouru_m": 4.9}).reste_m is None
