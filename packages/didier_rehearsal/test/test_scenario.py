"""Scénario de pannes (didier_rehearsal.scenario) — validation à refus explicite,
expansion déterministe par graine. Valeurs gravées : random.Random(42)
.uniform(0, 90) = 57.548 puis .uniform(0, 100) = 2.501 ; Random(7).uniform(0, 90)
= 29.145 (calculées UNE fois hors de la fonction testée, le 2026-10-08).
Mutation : retirer une borne de validation -> test_refus ; ne pas trier ->
test_timeline_triee ; ignorer la graine -> test_graine_deterministe.

Revue adversariale R3 (2026-10-14) : cible propre `chat:phantom`, durée 0
refusée pour un chat hors phantom — mutations listées dans le rapport du lot.
L5-3b (05/12, T55) : type `lubie`, déclencheur POI et tirage `p` supprimés, leurs tests avec."""
import pytest

from didier_rehearsal.scenario import ScenarioError, load_scenario

BASE = {"name": "demo", "seed": 42, "duration_s": 100.0}


def _sc(*faults, **over):
    d = dict(BASE); d.update(over); d["faults"] = list(faults); return d


def test_graine_deterministe():
    a = {"type": "pause", "process": "face_sim", "t": "random", "duration_s": 10.0}
    b = {"type": "instruction", "text": "tu boudes", "t": "random"}
    sc = load_scenario(_sc(a, b))
    assert [(f.id, f.t_s) for f in sc.faults] == [("f1", 2.501), ("f0", 57.548)]
    assert load_scenario(_sc(a, b)) == sc                       # rejouable
    sc7 = load_scenario(_sc(a, b), seed=7)
    assert sc7.seed == 7 and sc7.faults[-1].t_s == 29.145         # la graine en argument écrase


def test_timeline_triee_et_cibles():
    sc = load_scenario(_sc(
        {"id": "b", "type": "speed", "value": 0.3, "t": 50, "duration_s": 20},
        {"id": "a", "type": "relay", "relay": "cmd_vel_follow", "op": "drop", "p": 0.5, "t": 10, "duration_s": 5},
        {"id": "k", "type": "kill", "process": "route_driver", "t": 10},
    ))
    assert [f.id for f in sc.faults] == ["a", "k", "b"]
    assert sc.faults[0].target == "relay:cmd_vel_follow"
    assert sc.faults[0].params == {"relay": "cmd_vel_follow", "op": "drop", "p": 0.5}
    assert sc.faults[1].params == {"process": "route_driver", "reenable": True}
    assert sc.faults[2].params == {"value": 0.3, "restore": 1.0}


@pytest.mark.parametrize("fault, fragment", [
    ({"type": "pause", "process": "twist_deadman", "t": 0, "duration_s": 1}, "process"),
    ({"type": "pause", "process": "face_sim", "t": 0, "duration_s": 31}, "maximum 30"),
    ({"type": "kill", "process": "route_driver", "t": 0, "duration_s": 5}, "ponctuelle"),
    ({"type": "relay", "relay": "cmd_vel", "op": "zero", "t": 0, "duration_s": 1}, "relay"),
    ({"type": "relay", "relay": "cmd_vel_follow", "op": "pass", "t": 0, "duration_s": 1}, "op"),
    ({"type": "relay", "relay": "cmd_vel_follow", "op": "delay", "t": 0, "duration_s": 1}, "delay_ms"),
    ({"type": "relay", "relay": "cmd_vel_follow", "op": "drop", "p": 1.5, "t": 0, "duration_s": 1}, "p"),
    ({"type": "speed", "value": 2, "t": 0, "duration_s": 1}, "value"),
    ({"type": "instruction", "text": "  ", "t": 0}, "text"),
    ({"type": "explosion", "t": 0}, "type"),
    ({"type": "pause", "process": "face_sim", "t": -1, "duration_s": 1}, ".t"),
    ({"type": "pause", "process": "face_sim", "t": 101, "duration_s": 1}, ".t"),
    ({"type": "pause", "process": "face_sim", "t": 0, "duration_s": 1, "bonus": 1}, "inconnues"),
])
def test_refus(fault, fragment):
    with pytest.raises(ScenarioError) as exc:
        load_scenario(_sc(fault))
    assert fragment in str(exc.value)


def test_refus_racine():
    with pytest.raises(ScenarioError):
        load_scenario(_sc(duration_s=0.5))
    with pytest.raises(ScenarioError):
        load_scenario(_sc(name=""))
    with pytest.raises(ScenarioError):
        load_scenario(_sc(seed="42"))
    with pytest.raises(ScenarioError) as exc:
        load_scenario(_sc({"id": "x", "type": "instruction", "text": "a", "t": 0},
                          {"id": "x", "type": "instruction", "text": "b", "t": 1}))
    assert "double" in str(exc.value)


def test_scenario_vide_valide():
    sc = load_scenario(_sc())
    assert sc.faults == () and sc.seed == 42


# --- Lot R3 : chat, instruction bornée (lubie et déclencheur POI supprimés en L5-3b) -----

def test_chat_params_graves():
    sc = load_scenario(_sc(
        {"id": "d", "type": "chat", "op": "delay", "params": {"delay_ms": 6000}, "t": 0, "duration_s": 40},
        {"id": "g", "type": "chat", "op": "garble", "t": 1, "duration_s": 30},
        {"id": "h", "type": "chat", "op": "garble", "params": {"texts": ["Astérix"]}, "t": 2, "duration_s": 30},
        {"id": "f", "type": "chat", "op": "phantom", "params": {"text": "Amara.org"}, "t": 3},
        {"id": "m", "type": "chat", "op": "mute", "t": 4, "duration_s": 60},
    ))
    assert [(f.id, f.params, f.target) for f in sc.faults] == [
        ("d", {"op": "delay", "params": {"delay_ms": 6000}}, "chat"),
        ("g", {"op": "garble", "params": {}}, "chat"),
        ("h", {"op": "garble", "params": {"texts": ["Astérix"]}}, "chat"),
        ("f", {"op": "phantom", "params": {"text": "Amara.org"}}, "chat:phantom"),   # cible propre (revue R3)
        ("m", {"op": "mute", "params": {}}, "chat"),
    ]


def test_bornes_de_duree_r3_acceptees():
    sc = load_scenario(_sc(
        {"id": "i", "type": "instruction", "text": "boude", "t": 0, "duration_s": 120},
        {"id": "i0", "type": "instruction", "text": "ponctuelle", "t": 0},
        {"id": "c", "type": "chat", "op": "deaf", "t": 0, "duration_s": 60},
    ))
    assert {f.id: f.duration_s for f in sc.faults} == {"i": 120.0, "i0": 0.0, "c": 60.0}


@pytest.mark.parametrize("fault, fragment", [
    # anciens champs du déclencheur POI et de la lubie (supprimés en L5-3b) : refusés
    ({"type": "pause", "process": "face_sim", "t": 0, "duration_s": 5, "poi": "banc"}, "inconnues"),
    ({"type": "lubie", "poi": "banc", "t": 0, "duration_s": 5}, ".type : attendu parmi"),
    ({"type": "kill", "process": "route_driver", "t": "poi", "poi": "banc"}, "inconnues"),
    ({"type": "kill", "process": "route_driver", "t": "poi"}, ".t : nombre fini attendu"),
    # chat
    ({"type": "chat", "op": "pass", "t": 0, "duration_s": 5}, ".op"),
    ({"type": "chat", "op": "explose", "t": 0, "duration_s": 5}, ".op"),
    ({"type": "chat", "op": "delay", "t": 0, "duration_s": 5}, "delay_ms"),
    ({"type": "chat", "op": "delay", "params": {"delay_ms": 0}, "t": 0, "duration_s": 5}, "delay_ms"),
    ({"type": "chat", "op": "delay", "params": {"delay_ms": 1.5}, "t": 0, "duration_s": 5}, "delay_ms"),
    ({"type": "chat", "op": "delay", "params": {"delay_ms": True}, "t": 0, "duration_s": 5}, "delay_ms"),
    ({"type": "chat", "op": "garble", "params": {"texts": []}, "t": 0, "duration_s": 5}, "texts"),
    ({"type": "chat", "op": "garble", "params": {"texts": ["a", ""]}, "t": 0, "duration_s": 5}, "texts"),
    ({"type": "chat", "op": "phantom", "t": 0}, ".text"),
    ({"type": "chat", "op": "phantom", "params": {"text": "x"}, "t": 0, "duration_s": 1}, "ponctuelle"),
    ({"type": "chat", "op": "deaf", "params": {"delay_ms": 5}, "t": 0, "duration_s": 5}, "inconnues"),
    ({"type": "chat", "op": "deaf", "params": [1], "t": 0, "duration_s": 5}, "dictionnaire"),
    ({"type": "chat", "op": "mute", "t": 0, "duration_s": 60.5}, "maximum 60"),
    # instruction bornée
    ({"type": "instruction", "text": "boude", "t": 0, "duration_s": 120.5}, "maximum 120"),
])
def test_refus_r3(fault, fragment):
    with pytest.raises(ScenarioError) as exc:
        load_scenario(_sc(fault))
    assert fragment in str(exc.value)
    assert "faults[0]" in str(exc.value)                         # OÙ, toujours


# --- Revue adversariale R3 (2026-10-14) ---------------------------------------------

@pytest.mark.parametrize("raw", [
    {"type": "chat", "op": "delay", "params": {"delay_ms": 6000}, "t": 0},          # durée absente = 0
    {"type": "chat", "op": "garble", "t": 0, "duration_s": 0},
    {"type": "chat", "op": "deaf", "t": 0, "duration_s": 0.0},
    {"type": "chat", "op": "mute", "t": "random", "duration_s": 0},
])
def test_chat_duree_zero_refusee_hors_phantom(raw):
    """0 côté chat_node = SON plafond de 60 s, pas « ponctuel » : refusé."""
    with pytest.raises(ScenarioError) as exc:
        load_scenario(_sc(raw))
    assert f"faults[0].duration_s : 0 refusé pour chat {raw['op']}" in str(exc.value)


def test_phantom_ponctuel_sur_sa_propre_cible():
    sc = load_scenario(_sc(
        {"id": "p", "type": "chat", "op": "phantom", "params": {"text": "Amara.org"}, "t": 0},
        {"id": "g", "type": "chat", "op": "garble", "t": 1, "duration_s": 30},
    ))
    assert [(f.id, f.duration_s, f.target) for f in sc.faults] == [
        ("p", 0.0, "chat:phantom"), ("g", 30.0, "chat")]
