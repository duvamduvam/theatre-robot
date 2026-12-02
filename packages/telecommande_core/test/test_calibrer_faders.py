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


def test_zone_morte_300_admise_301_arret():
    assert calibrer.resultat_faders({"gauche": [0] * 9 + [250], "droite": [0] * 10})[0] == {
        "centre": [0, 0], "zone_morte": 300}
    resultat, arret = calibrer.resultat_faders({"gauche": [0] * 9 + [251], "droite": [0] * 10})
    assert resultat is None and arret.startswith("zone morte 301 > 300")


def test_centre_hors_de_300_arret():
    resultat, arret = calibrer.resultat_faders({"gauche": [301] * 10, "droite": [0] * 10})
    assert resultat is None and "hors de ±300" in arret
