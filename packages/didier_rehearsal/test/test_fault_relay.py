"""Relais de pannes (didier_rehearsal.fault_relay) — valeurs gravées, graine 0.
Mutation (2026-10-08) : inverser la condition de drop -> test_drop ; retirer le
chien de garde -> test_watchdog_retombe_en_passant ; retirer l'échéance ->
test_expiration ; mettre à jour _last_msg pendant freeze -> test_freeze."""
from didier_rehearsal.contracts import HEARTBEAT_TIMEOUT_MS
from didier_rehearsal.fault_relay import DELAY_QUEUE_MAX, ZERO, FaultRelay


def _relay(op=None, params=None, until=10_000):
    r = FaultRelay("cmd_vel_follow", seed=0)
    r.heartbeat(0)
    if op:
        r.set_op(op, params, 0, until)
    return r


def test_passant_par_defaut():
    r = _relay()
    assert r.op == "pass" and r.process("m1", 10) == ["m1"]


def test_drop():
    assert _relay("drop", {"p": 1.0}).process("m", 10) == []
    assert _relay("drop", {"p": 0.0}).process("m", 10) == ["m"]
    # p = 0,5, graine 0 : tirages random.Random(0).random() = 0.844, 0.758, 0.421, 0.259, 0.511
    r = _relay("drop", {"p": 0.5})
    assert [r.process(i, 10 + i) for i in range(5)] == [[0], [1], [], [], [4]]


def test_delay_horodatages():
    r = _relay("delay", {"delay_ms": 300})
    assert r.process("a", 100) == []
    assert r.process("b", 200) == []
    assert r.tick(399) == []
    assert r.tick(400) == ["a"]
    assert r.process("c", 500) == ["b"]
    assert r.tick(800) == ["c"]


def test_delay_file_bornee():
    r = _relay("delay", {"delay_ms": 50_000})
    for i in range(DELAY_QUEUE_MAX + 50):
        r.process(i, 1)
    assert len(r._queue) == DELAY_QUEUE_MAX


def test_freeze():
    r = _relay()
    r.process("avant", 10)
    r.set_op("freeze", {}, 20, 10_000)
    assert r.process("pendant1", 30) == ["avant"]
    assert r.process("pendant2", 40) == ["avant"]
    r.set_op("pass", {}, 50, None)
    assert r.process("apres", 60) == ["apres"]


def test_freeze_sans_historique_laisse_passer_le_premier():
    assert _relay("freeze").process("m", 10) == ["m"]


def test_zero():
    assert _relay("zero").process("m", 10) == [ZERO]


def test_expiration():
    r = _relay("zero", until=500)
    assert r.process("m", 499) == [ZERO]
    assert r.process("m", 500) == ["m"] and r.op == "pass"


def test_watchdog_retombe_en_passant():
    r = _relay("zero", until=100_000)
    r.heartbeat(100)
    assert r.process("m", 100 + HEARTBEAT_TIMEOUT_MS) == [ZERO]
    assert r.process("m", 101 + HEARTBEAT_TIMEOUT_MS) == ["m"] and r.op == "pass"
    # et sans AUCUN battement jamais reçu : passant d'office
    s = FaultRelay("x")
    s.set_op("zero", {}, 0, 10_000)
    assert s.process("m", 1) == ["m"]


def test_operation_inconnue_refusee():
    import pytest
    with pytest.raises(ValueError):
        _relay().set_op("explose", {}, 0, 10)


# --- revue adversariale du 2026-10-08 : trous de mutation fermés -------------

def test_duree_max_imposee_par_le_relais():
    from didier_rehearsal.fault_relay import RELAY_MAX_MS
    assert RELAY_MAX_MS == 60_000
    r = _relay(); r.heartbeat(0)
    r.set_op("zero", {}, 1000, None)                 # sans échéance -> la borne
    assert r._until_ms == 61_000
    r.set_op("zero", {}, 1000, 10**12)               # échéance absurde -> bornée
    assert r._until_ms == 61_000
    r.set_op("pass", {}, 1000, 5000)                 # pass n'a JAMAIS d'échéance
    assert r._until_ms is None


def test_params_valides_avant_effet():
    import pytest
    r = _relay("zero")
    for op, params in [("drop", {"p": "0.5"}), ("drop", {"p": 1.5}), ("drop", {"p": True}),
                       ("delay", {}), ("delay", {"delay_ms": 0}), ("delay", {"delay_ms": 10**9})]:
        with pytest.raises(ValueError):
            r.set_op(op, params, 0, 1000)
        assert r.op == "zero"                       # l'état courant n'a pas bougé
    r.set_op("drop", {}, 0, 1000)
    assert r._params == {"p": 1.0}                  # défaut gravé : tout jeter


def test_file_de_retard_videe_au_changement_et_a_la_revocation():
    r = _relay("delay", {"delay_ms": 5000})
    r.process("ancien", 100)
    r.set_op("drop", {"p": 0.0}, 200, 10_000)       # changement d'opération
    assert r.tick(6000) == [] and len(r._queue) == 0
    s = _relay("delay", {"delay_ms": 5000}, until=1000)
    s.process("ancien", 100)
    s.process("x", 1000)                             # expiration -> revert
    assert s.op == "pass" and len(s._queue) == 0


def test_route_coupee_les_ordres_retardes_deviennent_un_zero():
    """T233 : ils se mêlaient 1,5 s à ceux du suivi de personne."""
    r = _relay("delay", {"delay_ms": 300})
    r.process("a", 100)
    r.process("b", 200)
    assert r.purger() == [ZERO]
    assert r.purger() == [] and r.tick(900) == []
    assert r.op == "delay"                       # la panne, elle, continue


def test_route_coupee_sous_un_gel_c_est_un_zero_qu_il_repete():
    r = _relay("freeze", None)
    r.process("0.3 m/s", 100)
    assert r.purger() == [ZERO]
    assert r.process("suivant", 200) == [ZERO]


def test_un_gel_pose_apres_la_coupure_ne_rejoue_pas_l_ancien_conducteur():
    r = FaultRelay("test")
    r.heartbeat(0)
    r.process("0.3 m/s", 0)
    assert r.purger() == []
    r.set_op("freeze", {}, 10, 1000)
    assert r.process("suivant", 20) == [ZERO]
