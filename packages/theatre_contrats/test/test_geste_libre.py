"""Geste composé (lot L2a, theatre_contrats.geste_libre, spec I3 R1 et R2 bis) : ce que `composer` rend, au millième
près ; ce que `verifier` refuse d'une séquence écrite à la main ; et, sur des gestes au hasard, une seconde mesure
des bornes qui n'appelle ni bugs_joues ni geste_libre. Toutes les valeurs attendues sont écrites EN DUR."""
import copy
import json
import math
import pathlib
import random
import re

import pytest

from theatre_contrats import donnees, geste_libre

EXPRESSION = {"duration": 1000, "loop": True}
REFS = {
    "data_dir": "/nulle-part", "dossier_audios": "/nulle-part", "audios_verifiables": False, "sha_audios": {},
    "lights_base": {}, "colors": {},
    "expressions": {"default": {"default": True}, "off": {"default": True}, "joie": EXPRESSION, "ko": EXPRESSION},
    "robot_lights": {"default": {"default": True}, "default dark": {"default": True}, "trip": EXPRESSION,
                     "scan": EXPRESSION},
    "audios_manifeste": {"bref.wav": {"duree_s": 0.2}, "court.wav": {"duree_s": 3.0}, "pile.wav": {"duree_s": 4.0},
                         "long.wav": {"duree_s": 4.01}, "chanson.mp3": {"duree_s": None}},
}

SERVO = pathlib.Path(__file__).resolve().parents[2] / "didier_core" / "didier_core" / "actions" / "servo.py"
RAMPE = int(re.search(r"^    RAMP_SPEED = (\d+)$", SERVO.read_text(encoding="utf-8"), re.MULTILINE).group(1))


def composer(*temps, **champs):
    return geste_libre.composer(dict({"desc": "il cherche", "temps": list(temps)}, **champs), REFS)


def jouer(*temps):
    """La séquence composée, pistes en ms."""
    sequence, _ = composer(*temps)
    assert sequence is not None and geste_libre.verifier(sequence, REFS) == []
    return en_ms(sequence)


def en_ms(sequence):
    return {k: [[round(t * sequence["duration"], 3), x] for t, x in v] if k in geste_libre.bugs_joues.PISTES else v
            for k, v in sequence.items()}


# ================================================================ composer
def test_constantes_gravees():
    assert (geste_libre.CLE, geste_libre.NOM, geste_libre.TYPE) == ("geste_libre", "geste-libre", "geste-libre")
    assert (geste_libre.TEMPS_MAX, geste_libre.DUREE_MAX_MS, geste_libre.LUMIERE_PAS_MS) == (8, 10_000, 300)
    assert (geste_libre.IMAGES_MAX, geste_libre.SON_REDIT_MS, geste_libre.bugs_joues.BRAS_REPOS_MIN_MS) == (101, 2100, 500)


def test_un_geste_complet_au_millieme():
    sequence, corrections = composer(
        {"a": 0, "tete": -100, "visage": "joie", "son": "court.wav"},
        {"a": 1.0, "bras_g": 100, "bras_d": 100, "lumieres": "trip"},
        {"a": 2, "tourne": 90},
        {"a": 4, "tete": 50, "bras_g": 0, "bras_d": 0, "yeux_g": -100, "yeux_d": 100})
    assert corrections == []
    gauche = [-0.29, 0.29]
    assert en_ms(sequence) == {
        "name": "geste-libre", "types": ["geste-libre"], "duration": 5700, "desc": "il cherche",
        "neck": [[0, 0.33], [4000, 0.58], [5500, "stop"]],
        "left_arm": [[1000, 0.01], [4000, "stop"], [5500, "stop"]],
        "right_arm": [[1000, 0.01], [4000, "stop"], [5500, "stop"]],
        "left_eye": [[4000, 0.99], [5500, "stop"]],
        "right_eye": [[4000, 0.01], [5500, "stop"]],
        "faces": [[0, "joie"], [5500, "default"]],
        "robot_lights": [[1000, "trip"], [5500, "default"]],
        "audios": [[0, "court.wav"]],
        "wheels": [[2000, gauche], [2200, gauche], [2400, gauche], [2600, gauche], [2800, gauche], [3000, gauche],
                   [3200, gauche], [3400, gauche], [3570, [0, 0]]]}
    assert json.loads(json.dumps(sequence)) == sequence


@pytest.mark.parametrize("cle, piste, valeur, consigne", [
    ("tete", "neck", 100, 0.66), ("tete", "neck", -100, 0.33), ("tete", "neck", 999, 0.66), ("tete", "neck", -1e300, 0.33),
    ("yeux_g", "left_eye", 100, 0.01), ("yeux_g", "left_eye", -100, 0.99), ("yeux_d", "right_eye", -999, 0.99),
    ("bras_g", "left_arm", 50, 0.255), ("bras_g", "left_arm", -50, 0.745), ("bras_d", "right_arm", -999, 0.99),
])
def test_sens_et_course_de_chaque_servo(cle, piste, valeur, consigne):
    """Droite = cou haut, yeux bas ; avant = bras bas."""
    assert jouer({"a": 0, cle: valeur})[piste][0] == [0, consigne]


@pytest.mark.parametrize("gauche, droit, attendu_g, attendu_d", [
    # Seul : rabaissé à 500 ms.
    ([(0, 100)], [], [[0, 0.01], [500, "stop"], [1500, "stop"]], None),
    ([(0, -100)], [], [[0, 0.99], [500, "stop"], [1500, "stop"]], None),
    # À 30° et plus de l'horizontale : pas levé (0,162 et 0,838 encadrent la borne).
    ([(0, 69)], [], [[0, 0.162], [1500, "stop"]], None),
    ([(0, 70)], [], [[0, 0.157], [500, "stop"], [1500, "stop"]], None),
    # Les deux levés : tenus ; l'un redescend, l'autre a 500 ms.
    ([(0, 100)], [(0, 100), (2, 0)], [[0, 0.01], [2500, "stop"], [3500, "stop"]],
     [[0, 0.01], [2000, "stop"], [3500, "stop"]]),
    # L'autre le rejoint à temps, ou trop tard : l'image de trop près de la descente tombe.
    ([(0, 100)], [(0.4, 100)], [[0, 0.01], [1900, "stop"]], [[400, 0.01], [1900, "stop"]]),
    ([(0, 100), (0.45, 90), (0.55, 80)], [], [[0, 0.01], [500, "stop"], [2050, "stop"]], None),
    # Relevé après 499 ms de repos : il tombe ; après 500 : une nouvelle tenue.
    ([(0, 100), (0.999, 100)], [], [[0, 0.01], [500, "stop"], [2499, "stop"]], None),
    ([(0, 100), (1, 100)], [], [[0, 0.01], [500, "stop"], [1000, 0.01], [1500, "stop"], [2500, "stop"]], None),
    # Un repos trop court compte dans la tenue : 200 ms levé, 100 ms baissé, 200 ms levé.
    ([(0, 100), (0.2, 0), (0.3, 100)], [],
     [[0, 0.01], [200, "stop"], [300, 0.01], [500, "stop"], [1800, "stop"]], None),
    # L'autre se lève 499 ms : la tenue du premier court toujours, il descend avec lui ; 500 ms : elle repart de zéro.
    ([(0, 100)], [(0.1, 100), (0.599, 0)], [[0, 0.01], [599, "stop"], [2099, "stop"]],
     [[100, 0.01], [599, "stop"], [2099, "stop"]]),
    ([(0, 100)], [(0.1, 100), (0.6, 0)], [[0, 0.01], [1100, "stop"], [2100, "stop"]],
     [[100, 0.01], [600, "stop"], [2100, "stop"]]),
    # Levés ensemble, mais l'autre renonce à 200 ms : la tenue court depuis le début.
    ([(0, 100)], [(0, 100), (0.2, 0)], [[0, 0.01], [500, "stop"], [1700, "stop"]],
     [[0, 0.01], [200, "stop"], [1700, "stop"]]),
    # Lever et fin de renversement au même instant (0,9 s) : l'arrondi en faisait deux, et tout le geste tombait.
    ([(0, 100), (0.4, -100), (0.9, -100), (1.5, 0), (1.6, 0)], [(0, 100), (0.9, -100), (1.5, 0)],
     [[0, 0.01], [400, 0.99], [900, 0.99], [1500, "stop"], [1600, "stop"], [3100, "stop"]],
     [[0, 0.01], [500, "stop"], [900, 0.99], [1500, "stop"], [3100, "stop"]]),
    # L'autre, renversé d'avant en arrière, repasse par le bas : 500 ms sans lui, puis les deux sont levés.
    ([(0, 100)], [(0, 100), (1, -100)], [[0, 0.01], [2500, "stop"]], [[0, 0.01], [1000, 0.99], [2500, "stop"]]),
    ([(0, 100)], [(0, 100), (1, -100), (1.4, 100)], [[0, 0.01], [1500, "stop"], [2900, "stop"]],
     [[0, 0.01], [1000, 0.99], [1400, 0.01], [2000, "stop"], [2900, "stop"]]),
])
def test_jamais_un_bras_seul_leve(gauche, droit, attendu_g, attendu_d):
    sequence = jouer(*([{"a": a, "bras_g": v} for a, v in gauche] + [{"a": a, "bras_d": v} for a, v in droit]))
    assert (sequence["left_arm"], sequence.get("right_arm")) == (attendu_g, attendu_d)


def test_un_bras_releve_trop_tot_le_dit():
    _, corrections = composer({"a": 0, "bras_g": 100}, {"a": 0.6, "bras_g": 100})
    assert corrections == ["left_arm levé seul : rabaissé à 0.5 s", "left_arm relevé trop tôt à 0.6 s : ignoré"]


def leve_seul_ms(sequence):
    """Plus long temps passé levé SEUL par un bras, la rampe du servo rejouée (10 ms), départ au repos (50). Une
    sortie de la zone de moins de 100 ms ne coupe pas : à l'œil, le bras y est resté."""
    pistes = {p: [(t * sequence["duration"], 50 if v == "stop" else v * 100) for t, v in sequence.get(p, [])]
              for p in ("left_arm", "right_arm")}
    position, cible = dict.fromkeys(pistes, 50.0), dict.fromkeys(pistes, 50.0)
    tenue, dehors, plus_long = dict.fromkeys(pistes, 0), dict.fromkeys(pistes, 0), 0
    for t in range(0, sequence["duration"] + 1000, 10):
        for p, images in pistes.items():
            while images and images[0][0] <= t + 0.001:
                cible[p] = images.pop(0)[1]
            pas = RAMPE / 100
            position[p] += max(-pas, min(pas, cible[p] - position[p]))
        leves = [p for p in pistes if not 16.001 < position[p] < 82.999]
        for p in pistes:
            if leves == [p]:
                tenue[p], dehors[p] = tenue[p] + 10 + dehors[p], 0
            else:
                dehors[p] += 10
                if dehors[p] >= 100:
                    tenue[p], dehors[p] = 0, 0
                elif not tenue[p]:
                    dehors[p] = 0
            plus_long = max(plus_long, tenue[p])
    return plus_long


@pytest.mark.parametrize("temps", [
    [{"a": 0.6 * n, "bras_g": 100} for n in range(8)],
    [{"a": 0.6 * n, "bras_d": -100} for n in range(8)],
    # L'autre bras se lève un instant, à chaque fois trop peu pour monter vraiment.
    [{"a": 0, "bras_g": 100}] + [{"a": 0.4 + 0.2 * n, "bras_d": 100 * (n % 2 == 0)} for n in range(7)],
    # L'autre reste « levé » en consigne, mais d'avant en arrière : il ne sort jamais du bas.
    [{"a": 0, "bras_g": 100}] + [{"a": 0.2 + 0.4 * n, "bras_d": 100 * (-1) ** n} for n in range(7)],
    [{"a": 0, "bras_g": 100}] + [{"a": 0.2 + 0.2 * n, "bras_d": 100 * (-1) ** n} for n in range(7)],
])
def test_la_rampe_reelle_ne_laisse_pas_un_bras_leve_seul(temps):
    """T250 : rabaissé puis relevé 100 ms après, il restait levé 90 % du temps."""
    assert RAMPE == 160
    assert 250 < leve_seul_ms(composer(*temps)[0]) <= 610


def bornes_pivots(sequence):
    """[(début, fin, consigne gauche)] de chaque pivot."""
    pivots, debut = [], None
    for t, (gauche, _) in sequence["wheels"]:
        if gauche and debut is None:
            debut, consigne = t, gauche
        if not gauche:
            pivots.append((debut, t, consigne))
            debut = None
    return pivots


@pytest.mark.parametrize("temps, attendu, duree", [
    ([{"a": 0, "tourne": -45}], [(1000, 1785, 0.29)], 1985),                                # repoussé à 1 s, à droite
    ([{"a": 1.5, "tourne": 45}], [(1500, 2285, -0.29)], 3200),
    ([{"a": 0, "tourne": 720}], [(1000, 7370, -0.29)], 7570),                               # un tour (365°)
    ([{"a": 1, "tourne": 90}, {"a": 1.2, "tourne": -90}],                                   # un à la fois
     [(1000, 2570, -0.29), (2670, 4240, 0.29)], 4440),
    ([{"a": 1, "tourne": 300}, {"a": 1, "tourne": 300}], [(1000, 6235, -0.29), (6335, 7470, -0.29)], 7670),
    ([{"a": 9, "tourne": 1e308}], [(9000, 9800, -0.29)], 10_000),                           # la fin permise
])
def test_pivots(temps, attendu, duree):
    sequence = jouer(*temps)
    assert (bornes_pivots(sequence), sequence["duration"]) == (attendu, duree)


def test_un_pivot_est_redit_avant_le_deadman():
    for degres in range(6, 366):
        instants = [t for t, _ in jouer({"a": 1, "tourne": degres})["wheels"]]
        ecarts = [b - a for a, b in zip(instants, instants[1:])]
        assert min(ecarts) >= 100 and max(ecarts) < 300


@pytest.mark.parametrize("sons, attendu, duree", [
    ([(0, "pile.wav")], [[0, "pile.wav"]], 4200),
    ([(0, "long.wav"), (1, "bref.wav")], [[1000, "bref.wav"]], 2700),
    ([(0, "court.wav"), (3, "court.wav"), (3.1, "bref.wav")], [[0, "court.wav"], [3100, "bref.wav"]], 4800),
    ([(0, "bref.wav"), (1.999, "bref.wav"), (4, "bref.wav")], [[0, "bref.wav"], [4000, "bref.wav"]], 5700),
    # 2,1 s entre deux fois le même : les ticks de 50 ms rognent l'écart réel, audio_node l'ignorerait sous 2 s.
    ([(0, "bref.wav"), (2.099, "bref.wav")], [[0, "bref.wav"]], 3799),
    ([(0, "bref.wav"), (2.1, "bref.wav")], [[0, "bref.wav"], [2100, "bref.wav"]], 3800),
    ([(0, "bref.wav"), (0.5, "court.wav"), (1, "bref.wav")], [[0, "bref.wav"], [500, "court.wav"], [1000, "bref.wav"]], 3700),
    ([(0, "bref.wav"), (0.05, "court.wav")], [[0, "bref.wav"]], 1750),
    ([(0, "chanson.mp3"), (0, "stop"), (0, "inconnu.wav"), (0, "bref.wav")], [[0, "bref.wav"]], 1700),
    ([(0, "bref.wav"), (7, "court.wav")], [[0, "bref.wav"]], 8700),                  # finirait à 10 s
])
def test_sons(sons, attendu, duree):
    sequence = jouer(*[{"a": a, "son": s} for a, s in sons])
    assert (sequence["audios"], sequence["duration"]) == (attendu, duree)


@pytest.mark.parametrize("instant", [5.207, 5.513, 5.579])
def test_un_son_de_quatre_secondes_pile_passe_ou_qu_il_soit(instant):
    """Vu au hasard : l'arrondi en faisait 4,000000000000001 s « d'affilée », et tout le geste tombait."""
    assert jouer({"a": instant, "son": "pile.wav"})["audios"] == [[instant * 1000, "pile.wav"]]


@pytest.mark.parametrize("cle, piste, noms, attendu", [
    ("visage", "faces", [(0, "joie"), (0.299, "ko"), (0.3, "ko")], [[0, "joie"], [300, "ko"], [1800, "default"]]),
    ("lumieres", "robot_lights", [(0, "trip"), (1, "default dark"), (1, "zut"), (1, "scan")],
     [[0, "trip"], [1000, "scan"], [2500, "default"]]),
    ("visage", "faces", [(0, "off"), (0, "joie")], [[0, "joie"], [1500, "default"]]),
])
def test_visage_et_lumieres(cle, piste, noms, attendu):
    assert jouer(*[{"a": a, cle: nom} for a, nom in noms])[piste] == attendu


def test_ce_qui_est_illisible_tombe_seul():
    sequence, corrections = composer(
        {"a": 0, "tete": "gauche", "yeux_g": True, "bras_g": float("nan"), "bras_d": float("inf"), "visage": 3,
         "lumieres": ["trip"], "son": None, "tourne": [90], "avance": 1, "yeux_d": 10 ** 400},
        "zut", {"tete": 100}, {"a": "1", "tete": 100}, {"a": -3, "visage": "joie"}, desc="  " + "x" * 90)
    assert en_ms(sequence) == {"name": "geste-libre", "types": ["geste-libre"], "duration": 1700, "desc": "x" * 80,
                               "faces": [[0, "joie"], [1500, "default"]]}
    assert corrections == [
        "tete : valeur illisible, ignorée", "yeux_g : valeur illisible, ignorée", "bras_g : valeur illisible, ignorée",
        "bras_d : valeur illisible, ignorée", "visage : valeur illisible, ignorée",
        "lumieres : valeur illisible, ignorée", "son : valeur illisible, ignorée", "tourne : valeur illisible, ignorée",
        "clé « avance » inconnue", "yeux_d : valeur illisible, ignorée", "temps 2 : « a » illisible, temps ignoré",
        "temps 3 : « a » illisible, temps ignoré", "temps 4 : « a » illisible, temps ignoré",
        "a ramené entre 0 et 10"]


def test_huit_temps_au_plus_tries_et_dix_secondes():
    temps = [{"a": 8 - n, "tete": 10 * n} for n in range(9)]            # le neuvième, à 0 s, tombe
    sequence = jouer(*temps)
    assert sequence["neck"] == [[1000, 0.612], [2000, 0.596], [3000, 0.58], [4000, 0.564], [5000, 0.548],
                                [6000, 0.532], [7000, 0.516], [8000, 0.5], [9500, "stop"]]
    sequence = jouer({"a": 0, "visage": "joie"}, {"a": 9.5, "visage": "ko"}, {"a": 60, "tete": 100})
    assert (sequence["duration"], sequence["faces"]) == (10_000, [[0, "joie"], [9500, "ko"], [9800, "default"]])
    assert "neck" not in sequence                                       # à 10 s, plus le temps de le voir


@pytest.mark.parametrize("geste", [
    None, [], "tete", 3, {}, {"temps": None}, {"temps": []}, {"temps": {"a": 0}}, {"temps": [None, 3, []]},
    {"temps": [{"a": 0}]}, {"temps": [{"tete": 50}]}, {"temps": [{"a": 0, "avance": 50}]},
    {"temps": [{"a": 0, "tete": 0, "bras_g": 0, "yeux_d": 0, "visage": "default", "lumieres": "default"}]},
    {"temps": [{"a": 0, "son": "long.wav", "tourne": 3}]},
])
def test_illisible_ou_vide_rend_none(geste):
    sequence, corrections = geste_libre.composer(geste, REFS)
    assert sequence is None and corrections[-1].startswith(("geste illisible", "geste vide"))


# ================================================================ vérifier
BASE = {"name": "geste-libre", "types": ["geste-libre"], "duration": 5000, "desc": "",
        "neck": [[0, 0.6], [0.5, "stop"]], "left_eye": [[0, 0.9], [0.5, "stop"]], "faces": [[0, "joie"], [0.9, "default"]],
        "audios": [[0, "court.wav"]], "wheels": [[0.2, [-0.29, 0.29]], [0.25, [0, 0]]]}


def test_la_base_est_conforme():
    assert geste_libre.verifier(BASE, REFS) == []


@pytest.mark.parametrize("champs, faute", [
    ({"relay": []}, "clé « relay » interdite"),
    ({"keys": ""}, "clé « keys » interdite"),
    ({"direction": "tu râles"}, "clé « direction » interdite"),
    ({"name": "tic"}, "name 'geste-libre'"), ({"name": None}, "name 'geste-libre'"),
    ({"types": ["geste-libre", "bug-joue"]}, "types ['geste-libre']"),      # une danse aurait 45 s et 43 s de son
    ({"types": "geste-libre"}, "types ['geste-libre']"),
    ({"desc": None}, "desc"), ({"desc": "x" * 81}, "desc"),
    ({"duration": 10_001}, "duration"), ({"duration": 0}, "duration"), ({"duration": True}, "duration"),
    ({"duration": 5000.0}, "duration"), ({"duration": 4999.5}, "duration"),       # int64 du message ROS
    ({"duration": float("nan")}, "duration"), ({"duration": 10 ** 400}, "duration"), ({"duration": "5000"}, "duration"),
    # Roues.
    ({"wheels": [[0.2, [0.2, 0.2]], [0.3, [0, 0]]]}, "n'est pas un pivot"),
    ({"wheels": [[0.2, [-0.3, 0.3]], [0.3, [0, 0]]]}, "ROUES_MAX"),
    ({"wheels": [[0.19, [-0.2, 0.2]], [0.3, [0, 0]]]}, "ROUES_DEBUT_MS"),
    ({"wheels": [[0.2, [-0.2, 0.2]], [0.97, [0, 0]]]}, "ROUES_FIN_MS"),
    ({"wheels": [[0.2, [-0.2, 0.2]], [0.21, [0, 0]]]}, "ROUES_PAS_MIN_MS"),
    ({"wheels": [[0.2, [-0.2, 0.2]]]}, "[0, 0]"),
    ({"wheels": [[0.2, [-0.2, float("nan")]], [0.3, [0, 0]]]}, "wheels[0]"),
    ({"wheels": [[0.2, [-(10 ** 400), 10 ** 400]], [0.3, [0, 0]]]}, "wheels[0]"),
    ({"wheels": [[0.2, "forward"], [0.3, [0, 0]]]}, "wheels[0]"),
    ({"wheels": 3}, "liste attendue"),
    ({"duration": 10_000, "wheels": [[0.1, [-0.29, 0.29]], [0.74, [0, 0]]]}, "ROTATION_MAX_DEG"),
    # Cou, yeux, bras.
    ({"neck": [[0, 0.67], [0.5, "stop"]]}, "neck[0]"),
    ({"neck": [[0, float("nan")], [0.5, "stop"]]}, "neck[0]"),
    ({"neck": [[0, {"mode": "random", "random move min": 40, "random move max": 60}], [0.5, "stop"]]}, "neck : position"),
    ({"neck": [[0, 0.6]]}, "ramener le cou"),
    ({"neck": [[0, 0.6], [float("nan"), "stop"]]}, "temps hors"),
    ({"neck": 3}, "liste attendue"), ({"left_arm": 3}, "liste attendue"), ({"audios": 3}, "liste attendue"),
    ({"left_eye": [[0, "up"], [0.5, "stop"]]}, "left_eye : position"),
    ({"left_eye": [[0, {"mode": "random"}], [0.5, "stop"]]}, "left_eye : position"),
    ({"left_eye": [[0, 0.9]]}, "ramener l'œil"),
    ({"left_arm": [[0, 0.1], [0.5, "stop"]]}, "BRAS_SEUL_MAX_MS"),
    ({"left_arm": [[0, 0.1], [0.05, 0.3]]}, "le bras au repos"),
    ({"left_arm": [[0, 0.1], [0.1, "stop"], [0.18, 0.1], [0.28, "stop"]]}, "BRAS_SEUL_MAX_MS"),     # 400 ms de repos
    # 0 ne part pas au servo : le bras droit resterait en bas, le gauche levé seul.
    ({"left_arm": [[0, 0.1], [0.5, "stop"]], "right_arm": [[0, 0], [0.5, "stop"]]}, "right_arm : position"),
    # Serrées, elles joueraient une par tick : le bras tiendrait bien plus que ses 500 ms.
    ({"left_arm": [[n / 1000, 0.1] for n in range(90)] + [[0.09, "stop"]]}, "left_arm : deux images à moins de 100 ms"),
    # Visage, lumières, sons.
    ({"faces": [[0, "zut"], [0.9, "default"]]}, "zut"),
    ({"faces": [[0, ["joie"]], [0.9, "default"]]}, "faces[0]"),
    ({"faces": [[0, "joie"], [0.05, "default"]]}, "faces : deux images à moins de 300 ms"),
    ({"faces": [[0, "joie"]]}, "faces : la dernière image"),
    ({"faces": [[0, "off"], [0.9, "default"]]}, "« off » devient le repos"),
    ({"robot_lights": [[0, "default dark"], [0.9, "default"]]}, "« default dark » devient le repos"),
    ({"audios": [[0, "long.wav"]]}, "SON_MAX_S"), ({"audios": [[0, "chanson.mp3"]]}, "inconnue au manifeste"),
    ({"audios": [[0, "court.wav"], [0.6, "court.wav"]]}, "SON_MAX_S"),
    # Finirait après le geste : lancé par sa fin, hors de portée de l'arrêt d'urgence.
    ({"audios": [[0.401, "court.wav"]]}, "après la fin du geste"), ({"audios": [[1, "bref.wav"]]}, "après la fin du geste"),
    ({"audios": [[0, "bref.wav"], [0.3, "bref.wav"]]}, "il serait ignoré"),
])
def test_une_sequence_hostile_est_refusee(champs, faute):
    erreurs = geste_libre.verifier(dict(BASE, **champs), REFS)
    assert any(faute in e for e in erreurs), erreurs


@pytest.mark.parametrize("champs", [
    {"left_arm": [[0, 0.1], [0.1, "stop"], [0.2, 0.1], [0.3, "stop"]]},          # 500 ms de repos
    {"audios": [[0.4, "court.wav"]]},                                          # finit avec le geste
    {"left_eye": [[0, 0.9], [0.5, 0.5]]},                                      # ramené au centre, sans « stop »
    {"audios": [[0.02, "bref.wav"], [0.42, "bref.wav"]]},                      # 2 s, l'arrondi en fait 1,9999999999999998
    {"duration": 10_000, "neck": [[n / 100, "stop"] for n in range(101)]},      # 10 s à 100 ms
])
def test_a_la_limite_exacte_c_est_permis(champs):
    assert geste_libre.verifier(dict(BASE, **champs), REFS) == []


@pytest.mark.parametrize("piste, image", [("neck", [0, 3]), ("wheels", [0, "zut"]), ("faces", [0, "zut"]), ("audios", 3)])
def test_une_piste_demesuree_est_refusee_en_un_mot(piste, image):
    """Avant toute boucle : une seule erreur, pas une par image."""
    assert geste_libre.verifier(dict(BASE, **{piste: [image] * 102}), REFS) == ["{} : 101 images au plus".format(piste)]


@pytest.mark.parametrize("piste", ["neck", "left_arm", "left_eye", "faces", "robot_lights", "audios", "wheels"])
@pytest.mark.parametrize("instant", [-(10 ** 400), 10 ** 400])
def test_un_instant_geant_est_refuse_sans_lever(piste, instant):
    valeur = {"wheels": [-0.2, 0.2], "faces": "joie", "robot_lights": "trip", "audios": "bref.wav"}.get(piste, 0.5)
    for images in ([[instant, valeur]], [[instant, valeur], [0.5, valeur]], [[0.2, valeur], [instant, valeur]]):
        sequence = dict(BASE, **{piste: images})
        for erreurs in (geste_libre.verifier(sequence, REFS), donnees.verifier_sequence(sequence, REFS)):
            assert any("temps hors [0,1]" in e for e in erreurs)


@pytest.mark.parametrize("sequence", [None, [], "geste-libre", 3, {}])
def test_pas_une_sequence(sequence):
    assert geste_libre.verifier(sequence, REFS) != []


def test_le_nom_est_reserve_aucun_fichier_ne_le_porte():
    assert donnees.nom_valide("sequence", "essai/geste-libre") is False
    assert donnees.nom_valide("sequence", "geste-libre/essai") is True
    assert donnees.nom_valide("image", "eye/geste-libre") is True


# ================================================================ propriété, mesurée à part
def mesurer(sequence):
    """Les bornes, rejouées tick par tick (10 ms) sans rien appeler du code jugé. Lève au premier écart."""
    duree = sequence["duration"]
    assert set(sequence) <= {"name", "types", "duration", "desc", "neck", "left_arm", "right_arm", "left_eye",
                             "right_eye", "faces", "robot_lights", "audios", "wheels"}
    assert 0 < duree <= 10_000
    pistes = {p: [(t * duree, v) for t, v in sequence.get(p, [])] for p in
              ("neck", "left_arm", "right_arm", "left_eye", "right_eye", "faces", "robot_lights", "audios", "wheels")}
    for piste, images in pistes.items():
        ecart = 300 if piste in ("faces", "robot_lights") else 100
        assert all(b[0] - a[0] > ecart - 0.001 for a, b in zip(images, images[1:]))
    for piste in ("neck", "left_arm", "right_arm", "left_eye", "right_eye"):
        assert all(v == "stop" or 0 < v < 1 for _, v in pistes[piste])
        assert not pistes[piste] or pistes[piste][-1][1] == "stop"
    assert all(v == "stop" or 0.33 <= v <= 0.66 for _, v in pistes["neck"])
    for piste in ("faces", "robot_lights"):
        assert not pistes[piste] or pistes[piste][-1][1] == "default"
        assert not {"off", "default dark"} & {v for _, v in pistes[piste]}

    # Roues : cap intégré, 1 rad/s à 0,29.
    assert all(g == -d and abs(g) in (0, 0.29) for _, (g, d) in pistes["wheels"])
    assert not pistes["wheels"] or (pistes["wheels"][0][0] > 999.999 and pistes["wheels"][-1][1] == [0, 0]
                                    and pistes["wheels"][-1][0] < duree - 199.999)
    # Bras : seul à moins de 30° de l'horizontale.
    cap, seul_ms, seul = 0.0, 0, None
    etat = {p: "stop" for p in ("left_arm", "right_arm", "wheels")}
    attente = {p: list(pistes[p]) for p in etat}
    for t in range(0, duree, 10):
        for p in etat:
            while attente[p] and attente[p][0][0] <= t + 0.001:
                etat[p] = attente[p].pop(0)[1]
        if etat["wheels"] != "stop":
            cap += math.degrees((etat["wheels"][1] - etat["wheels"][0]) / 0.58) * 0.01
        assert abs(cap) < 365 + 6                                    # l'échantillonnage : 0,6° par bord, 8 pivots au plus
        leves = [p for p in ("left_arm", "right_arm") if etat[p] != "stop" and not 0.16 < etat[p] < 0.83]
        seul_ms = seul_ms + 10 if len(leves) == 1 and leves[0] == seul else 10
        seul = leves[0] if len(leves) == 1 else None
        assert seul_ms <= 510                                        # une tenue par bras, à un échantillon près
    # 500 ms et 94 pour quitter la zone ; un peu plus quand l'autre bras vient de loin (510 ms d'une zone à l'autre).
    assert leve_seul_ms(sequence) <= 830
    # Son : sourd 4 s au plus d'affilée.
    fin = debut = -1.0
    for t, nom in pistes["audios"]:
        assert nom != "stop"
        if t > fin:
            debut = t
        fin = max(fin, t + REFS["audios_manifeste"][nom]["duree_s"] * 1000)
        assert fin - debut < 4000.001 and fin < duree
    return cap


HOSTILES = [None, True, "stop", "", [], {}, float("nan"), float("inf"), -float("inf"), 1e308, 10 ** 400, "x" * 200]


def geste_au_hasard(alea):
    def nombre(borne):
        return alea.choice([alea.uniform(-borne, borne), alea.randint(-borne, borne), borne, -borne, 0, 3 * borne])

    def temps():
        t = {"a": alea.choice([alea.uniform(0, 10), alea.uniform(0, 2), alea.randint(0, 11), alea.uniform(-1, 12)])}
        for cle in alea.sample(["tete", "bras_g", "bras_d", "yeux_g", "yeux_d", "visage", "lumieres", "son", "tourne"],
                               alea.randint(1, 6)):
            t[cle] = {"visage": lambda: alea.choice(["joie", "ko", "off", "default", "zut"]),
                      "lumieres": lambda: alea.choice(["trip", "scan", "default dark", "default"]),
                      "son": lambda: alea.choice(["bref.wav", "court.wav", "pile.wav", "long.wav", "chanson.mp3", "stop"]),
                      "tourne": lambda: nombre(200)}.get(cle, lambda: nombre(100))()
        if alea.random() < 0.2:
            t[alea.choice(list(t) + ["avance", "relay"])] = alea.choice(HOSTILES)
        return t if alea.random() > 0.03 else alea.choice(HOSTILES)
    return {"desc": alea.choice(["il cherche"] + HOSTILES), "temps": [temps() for _ in range(alea.randint(1, 10))]}


def test_aucun_geste_au_hasard_ne_sort_des_bornes():
    alea = random.Random(28)
    joues, tours, rabaisses = 0, 0, 0
    for _ in range(3000):
        geste = geste_au_hasard(alea)
        copie = copy.deepcopy(geste)
        sequence, corrections = geste_libre.composer(geste, REFS)
        assert repr(geste) == repr(copie)                            # l'entrée n'est pas touchée
        assert not any("hors contrat" in c for c in corrections), (geste, corrections)
        if sequence is None:
            continue
        joues += 1
        assert geste_libre.verifier(sequence, REFS) == []
        tours += abs(mesurer(sequence)) > 300
        rabaisses += any("rabaissé" in c for c in corrections)
    assert joues > 2500 and tours > 100 and rabaisses > 1000           # les bornes ont bien été atteintes


def test_des_bras_agites_au_pas_serre():
    """Levers, rabais et renversements tombent aux mêmes instants : ce que `composer` rabaisse, `verifier` l'admet, à
    l'arrondi près. Pire tenue seule vue sur 120 000 de ces gestes : 1,6 s, un bras croisant l'autre sans s'arrêter."""
    alea = random.Random(5)
    for _ in range(1000):
        a, temps = 0, []
        for _ in range(8):
            temps.append(dict({"a": a / 1000}, **{b: alea.choice([100, -100, 0, 66, -64, 69, -69, 68])
                                                  for b in alea.sample(["bras_g", "bras_d"], alea.choice([1, 1, 2]))}))
            a += alea.choice([100, 150, 200, 300, 400, 490, 500, 600, 800])
        sequence, corrections = composer(*temps)
        assert not any("hors contrat" in c for c in corrections), (temps, corrections)
        assert sequence is None or leve_seul_ms(sequence) <= 1610


def test_la_seconde_mesure_mord():
    """Témoin : sans lui, la propriété ne prouverait rien."""
    for champs in ({"neck": [[0, 0.7], [0.5, "stop"]]}, {"left_arm": [[0, 0.1], [0.5, "stop"]]},
                   {"left_arm": [[0, 0.01], [0.1, "stop"], [0.12, 0.01], [0.22, "stop"]]},
                   {"audios": [[0, "court.wav"], [0.6, "court.wav"]]},
                   {"duration": 10_000, "wheels": [[0.1, [-0.29, 0.29]], [0.79, [0, 0]]]}):
        with pytest.raises(AssertionError):
            mesurer(dict(BASE, **champs))
    mesurer(BASE)


# ================================================================ rotation demandée (T253, lot L3)
@pytest.mark.parametrize("temps,degres", [
    ([{"a": 1, "tourne": 45}], 45), ([{"a": 1, "tourne": -90}], 90),
    ([{"a": 1, "tourne": 45}, {"a": 3, "tourne": -45}], 90), ([{"a": 0, "tete": 50}], 0)])
def test_rotation_demandee_tous_sens_ajoutes(temps, degres):
    sequence, _ = composer(*temps)
    assert geste_libre.rotation_demandee(sequence) == pytest.approx(degres, abs=0.2)


# ================================================================ geste amputé (lot L3, relecture adverse du 30/12)
@pytest.mark.parametrize("temps,attendu", [
    ([{"a": 0, "tete": 50}, {"a": 1, "tourne": "360"}], True),              # nombre en texte : aucun pivot
    ([{"a": 0, "tete": 50}, {"a": 1, "tourne": "demi-tour"}], True),
    ([{"a": 0, "tete": 50, "bras": 100}], True),                             # clé inconnue : aucun bras
    ([{"a": 0, "tete": 50}, {"a": 9.9, "tourne": 180}], True),               # plus de place : aucun pivot
    ([{"a": 0, "tete": 50}, {"a": 8.5, "tourne": 180}], True),               # raccourci à 74 degrés
    ([{"a": 0, "tete": 50}, {"a": 7.8, "tourne": 180}], False),              # à 114
    ([{"a": 0, "tourne": 20}, {"a": 2, "tourne": "300"}], True),             # un pivot sur deux, 20 degrés sur 320
    ([{"a": 0, "tete": 50, "son": "inconnu.wav"}], True),
    ([{"a": 0, "tete": "gauche", "bras_g": 50}], True),                      # tête illisible, le bras reste
    ([{"a": 0, "tête": 50, "bras_g": 50}], True),
    ([{"a": 0, "tete": "gauche", "bras_g": 50}, {"a": 1, "tete": 50}], False),
    ([{"a": "x", "bras_g": 100}, {"a": 0, "tete": 50}], True),               # temps illisible, le bras avec
    ([{"a": n / 2, "tete": 50 - n} for n in range(8)] + [{"a": 5, "bras_g": 100}], True),       # neuvième temps
    ([{"a": 0, "son": "bref.wav"}, {"a": 1, "son": "inconnu.wav"}], False),  # la famille reste
    ([{"a": 0, "bras_g": 100}], False),                                      # rabaissé, mais levé
    ([{"a": 0, "bras_g": 100, "bras_d": "haut"}], False),
    ([{"a": 0, "tete": 50, "visage": "inconnu", "lumieres": "inconnue", "yeux_g": "x"}], False),
    ([{"a": 0, "tete": 50, "tourne": 0, "bras_g": 0, "bras_d": None, "son": None}], False),     # rien demandé
    ([{"a": 1, "tourne": -90}, {"a": 5, "tourne": 90}], False)])
def test_ampute_une_famille_perdue_ou_la_rotation_sous_la_moitie(temps, attendu):
    geste = {"desc": "il cherche", "temps": temps}
    sequence, _ = geste_libre.composer(geste, REFS)
    assert geste_libre.ampute(geste, sequence) is attendu


@pytest.mark.parametrize("dit, garde", [
    ("  Didier\n salue ", "Didier salue"),
    ("Il se tourne, bras levés, visage d'idée.", "Il se tourne, bras levés, visage d'idée"),
    ("Didier se redresse, yeux écarquillés, bras qui s'ouvrent comme pour accueillir une foule.",
     "Didier se redresse, yeux écarquillés"),
    ("Didier lève les deux bras vers l'avant, tête tournée vers la grue, yeux qui brillent.",
     "Didier lève les deux bras vers l'avant, tête tournée vers la grue"),
    ("Il salue, " + "a" * 40 + " " + "b" * 40, "Il salue, " + "a" * 40),       # la virgule est trop tôt
    ("a" * 29 + ", " + "b" * 9 + " " + "c" * 50, "a" * 29 + ", " + "b" * 9),    # 30e caractère : trop tôt
    ("a" * 30 + ", " + "b" * 9 + " " + "c" * 50, "a" * 30),
    ("a" * 40 + " ; " + "b" * 9 + " " + "c" * 50, "a" * 40), ("a" * 40 + " : " + "b" * 9 + " " + "c" * 50, "a" * 40),
    ("a" * 40 + ". " + "b" * 9 + " " + "c" * 50, "a" * 40),
    ("a" * 40 + " " + "b" * 39 + ", " + "c" * 9, "a" * 40 + " " + "b" * 39),    # la virgule juste après 80 : rien de perdu
    ("a" * 40 + " " + "b" * 39, "a" * 40 + " " + "b" * 39),     # 80 pile : entier
    ("a" * 40 + " " + "b" * 40, "a" * 40),
    ("x" * 81, "x" * 80), ("...", ""), (None, ""), (3, ""),
])
def test_decrire_coupe_a_la_ponctuation_sinon_au_mot_et_sans_point_final(dit, garde):
    assert geste_libre.decrire({"desc": dit}) == garde
    assert geste_libre.decrire(None) == ""
