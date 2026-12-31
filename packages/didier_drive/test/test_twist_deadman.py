"""Tests du deadman logiciel cmd_vel (didier_drive.deadman).

Horloge passée en paramètre : pas besoin de monkeypatcher le temps réel.
"""

import pytest

from didier_drive.deadman import TwistDeadman, choisir_horloge, refuser_sim_hors_43


def test_never_fed_is_expired():
    deadman = TwistDeadman(timeout_ms=400)
    assert deadman.is_expired(0) is True
    assert deadman.is_expired(10_000) is True


def test_fed_not_expired_before_timeout():
    deadman = TwistDeadman(timeout_ms=400)
    deadman.feed(1000)
    assert deadman.is_expired(1399) is False
    assert deadman.is_expired(1400) is False


def test_expired_after_timeout():
    deadman = TwistDeadman(timeout_ms=400)
    deadman.feed(1000)
    assert deadman.is_expired(1401) is True


def test_delai_par_defaut_400_ms_strict():
    """T61 (T60 suite) : `TwistDeadman()` sans argument (le nœud passe son propre paramètre, 400
    aussi, mais le défaut de la classe est le contrat de MOVE_TIMEOUT). Délai 400 ms STRICT :
    encore vivant à 400, coupé à 401 (un défaut passé à 401 survivait à la mutation du 06/12)."""
    deadman = TwistDeadman()
    assert deadman.timeout_ms == 400
    deadman.feed(1000)
    assert deadman.is_expired(1400) is False
    assert deadman.is_expired(1401) is True


def test_re_feed_rearms():
    deadman = TwistDeadman(timeout_ms=400)
    deadman.feed(1000)
    assert deadman.is_expired(1401) is True
    deadman.feed(1401)
    assert deadman.is_expired(1500) is False


def test_choisir_horloge_monotone_hors_sim_celle_du_noeud_en_sim():
    """T18 (L5-1) : hors sim, jamais l'horloge du nœud (l'heure système, qu'un recul fige)."""
    noeud, monotone = object(), object()
    assert choisir_horloge(False, noeud, monotone) is monotone
    assert choisir_horloge(True, noeud, monotone) is noeud


@pytest.mark.parametrize("domaine", ["42", None, "", "0", "44", "4_3", "+43", "43.0", "043"])
def test_use_sim_time_refuse_hors_du_domaine_43(domaine):
    """T33 (L5-1b) : sur le vrai robot (42), sans /clock, le deadman ne couperait plus rien."""
    with pytest.raises(ValueError, match="use_sim_time refusé hors ROS_DOMAIN_ID=43"):
        refuser_sim_hors_43(True, domaine)


# D12 (L5-2b) : le domaine est lu par le contrat — blancs autour acceptés, « 043 » refusé (octal = 35 pour rcl).
@pytest.mark.parametrize("use_sim_time, domaine", [(True, "43"), (True, " 43\n"), (False, "42"),
                                                   (False, None), (False, "43")])
def test_use_sim_time_en_43_et_horloge_monotone_partout_acceptes(use_sim_time, domaine):
    refuser_sim_hors_43(use_sim_time, domaine)


def test_une_horloge_qui_recule_expire_le_deadman():
    """T310 : /clock repart de zéro (sim relancée) ; l'âge devenait négatif, plus rien ne coupait."""
    d = TwistDeadman(timeout_ms=400)
    d.feed(100_000)
    assert d.is_expired(99_999) is True
    d.feed(10)
    assert (d.is_expired(410), d.is_expired(411)) == (False, True)
