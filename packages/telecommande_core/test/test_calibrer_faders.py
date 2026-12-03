"""`calibrer.py faders` (L4d-1c c-2, spec L4 décision 55, T4) : le calcul du centre et de la zone morte,
valeurs gravées. Le script lit les bruts par le pilote du nœud (`MancheFaders.lire_bruts`), testé dans
test_pilotes_serie.py ; la séance à l'écran se joue en E2, Pico branché."""
import importlib.util

from conftest import MONO

_spec = importlib.util.spec_from_file_location("calibrer", MONO / "machines/telecommande/scripts/calibrer.py")
calibrer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calibrer)

GAUCHE = [-180, -170, -169, -169, -165, -160, -175, -169, -150, -172]


def test_centre_median_et_zone_morte_au_moins_100():
    assert calibrer.resultat_faders({"gauche": GAUCHE, "droite": [-146] * 10}) == (
        {"centre": [-169, -146], "zone_morte": 100}, None)


def test_zone_morte_plus_grand_ecart_plus_50():
    droite = [-146] * 9 + [-14]                                      # 132 du centre : 182
    assert calibrer.resultat_faders({"gauche": GAUCHE, "droite": droite}) == (
        {"centre": [-169, -146], "zone_morte": 182}, None)


def test_zone_morte_400_admise_401_arret():
    """Décision 75 (E2 du 03/12) : le plafond passe de 300 à 400."""
    assert calibrer.resultat_faders({"gauche": [0] * 9 + [350], "droite": [0] * 10})[0] == {
        "centre": [0, 0], "zone_morte": 400}
    resultat, arret = calibrer.resultat_faders({"gauche": [0] * 9 + [351], "droite": [0] * 10})
    assert resultat is None and arret.startswith("zone morte 401 > 400")


def test_retours_mesures_en_e2_rendent_357():
    """Les vingt retours au repère de l'essai E2 du 03/12, tels que lus."""
    gauche = [-152, -162, -294, -179, 54, -9, -102, 0, -108, 18]
    droite = [-95, -236, -163, -20, 89, 189, -168, -205, -142, 20]
    assert calibrer.resultat_faders({"gauche": gauche, "droite": droite}) == (
        {"centre": [-105, -118], "zone_morte": 357}, None)


def test_centre_hors_de_300_arret():
    resultat, arret = calibrer.resultat_faders({"gauche": [301] * 10, "droite": [0] * 10})
    assert resultat is None and "hors de ±300" in arret


def test_centre_excentre_un_retour_mesure_au_bord_de_la_zone_reste_a_0():
    """Relecture adverse de c-2 : zone morte calculée en brut par le calibrage, appliquée en brut par le
    pilote. Centre 300 (le bord admis), un retour à 250 du repère -> zone morte 300 ; un retour à 270
    du centre, de chaque côté, rend 0 (appliquée après l'échelle, 270 / 700 = 385 millièmes > 300)."""
    from telecommande_core.pilotes.serie import MancheFaders
    resultat, arret = calibrer.resultat_faders({"gauche": [300] * 9 + [50], "droite": [0] * 10})
    assert arret is None and resultat == {"centre": [300, 0], "zone_morte": 300}
    manche = MancheFaders()
    manche.zone_morte = resultat["zone_morte"]
    assert manche.convertir(300 - 270, 300) == 0.0 and manche.convertir(300 + 270, 300) == 0.0
    assert manche.convertir(300 + 301, 300) == 0.002 and manche.convertir(1000, 300) == 1.0
