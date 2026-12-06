"""zones : entrée immédiate, sortie retardée par hystérésis (§5.1, §6.2)."""
import math

import pytest

from didier_corps_sur.zones import ARRET, LIBRE, RALENTI, ParametresZones, Zones


def zones():
    return Zones(ParametresZones(marge_arret_m=0.60, marge_ralenti_m=1.20,
                                 hysteresis_m=0.05, balayages_de_sortie=3))


def test_suite_gravee_de_la_spec():
    z = zones()
    suite = [1.30, 1.10, 0.59, 0.62, 0.66, 0.66, 0.64, 0.66, 0.66, 0.66]
    attendu = [LIBRE, RALENTI, ARRET, ARRET, ARRET, ARRET, ARRET, ARRET, ARRET, RALENTI]
    assert [z.observer(d) for d in suite] == attendu


def test_sortie_de_ralenti_vers_libre():
    z = zones()
    assert [z.observer(d) for d in (1.10, 1.24, 1.26, 1.26, 1.26)] == \
        [RALENTI, RALENTI, RALENTI, RALENTI, LIBRE]


def test_sortie_d_arret_directement_vers_libre():
    z = zones()
    assert [z.observer(d) for d in (0.50, 2.0, 2.0, 2.0)] == [ARRET, ARRET, ARRET, LIBRE]


def test_libre_vers_arret_immediat():
    z = zones()
    assert [z.observer(d) for d in (math.inf, 0.0)] == [LIBRE, ARRET]


def test_seuils_exacts():
    z = zones()
    assert z.observer(0.60) == RALENTI      # 0,60 ≤ d < 1,20
    z = zones()
    assert z.observer(1.20) == LIBRE


def test_sortie_d_arret_a_la_limite_exacte_de_l_hysteresis():
    # 0,60 + 0,05 = 0,65 pile en flottant : d = 0,65 compte pour sortir (`≥`, §5.1, T64),
    # au 3e balayage valide de suite, pas avant ; 0,6499 ne fait jamais sortir.
    z = zones()
    assert [z.observer(d) for d in (0.50, 0.65, 0.65, 0.65, 0.65)] == \
        [ARRET, ARRET, ARRET, RALENTI, RALENTI]
    z = zones()
    assert [z.observer(d) for d in (0.50, 0.6499, 0.6499, 0.6499, 0.6499, 0.6499)] == [ARRET] * 6


def test_sortie_de_ralenti_a_la_limite_exacte_de_l_hysteresis():
    # 1,20 + 0,05 = 1,25 pile : d = 1,25 compte (`≥`) ; 1,2499 jamais.
    z = zones()
    assert [z.observer(d) for d in (1.10, 1.25, 1.25, 1.25, 1.25)] == \
        [RALENTI, RALENTI, RALENTI, LIBRE, LIBRE]
    z = zones()
    assert [z.observer(d) for d in (1.10, 1.2499, 1.2499, 1.2499, 1.2499)] == [RALENTI] * 5
    # Depuis ARRET, à la limite exacte des deux seuils à la fois : directement LIBRE.
    z = zones()
    assert [z.observer(d) for d in (0.50, 1.25, 1.25, 1.25)] == [ARRET, ARRET, ARRET, LIBRE]


def test_un_balayage_invalide_coupe_la_sortie():
    z = zones()
    z.observer(0.50)
    assert [z.observer(0.70), z.observer(0.70, valide=False), z.observer(0.70), z.observer(0.70)] == \
        [ARRET, ARRET, ARRET, ARRET]
    assert z.observer(0.70) == RALENTI


def test_un_balayage_invalide_fait_entrer_en_arret():
    z = zones()
    z.observer(2.0)
    assert z.observer(0.30, valide=False) == ARRET


@pytest.mark.parametrize("d, attendu", [(2.0, ARRET), (0.30, ARRET)])
def test_avant_tout_balayage_valide(d, attendu):
    z = zones()
    assert z.zone == ARRET
    assert z.observer(d, valide=False) == attendu


# --- Relecture du lot corps sûr A (06/12) : mutants écrits à la main, comportement gravé ------

def test_balayages_invalides_vides_tiennent_ralenti():
    # Obstacle à 1,0 m (RALENTI), puis trois balayages invalides sans aucun point (d = inf) :
    # ils ne comptent pas pour sortir. LIBRE au 3e balayage VALIDE seulement (zones.py:59).
    z = zones()
    suite = [(1.0, True), (math.inf, False), (math.inf, False), (math.inf, False),
             (1.30, True), (1.30, True), (1.30, True)]
    assert [z.observer(d, v) for d, v in suite] == [RALENTI] * 6 + [LIBRE]


def test_obstacle_d_un_premier_balayage_invalide_memorise():
    # Avant tout balayage valide, un obstacle vu sur un balayage invalide fixe ARRET ; la sortie
    # est ensuite RETARDÉE (3 balayages valides), pas fixée d'office par le premier valide.
    z = zones()
    assert [z.observer(0.30, valide=False), z.observer(2.0), z.observer(2.0), z.observer(2.0)] == \
        [ARRET, ARRET, ARRET, LIBRE]


# --- T87 (06/12) : une mesure illisible (NaN) arrête ; inf (aucun point) reste LIBRE ----------

def test_t87_nan_arrete():
    z = zones()
    assert [z.observer(d) for d in (2.0, math.nan)] == [LIBRE, ARRET]


def test_t87_nan_au_premier_balayage_arrete():
    assert zones().observer(math.nan) == ARRET


def test_t87_inf_garde_son_sens_libre():
    assert zones().observer(math.inf) == LIBRE
