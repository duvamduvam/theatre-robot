"""Geste composé (lot L2a, theatre_contrats.geste_libre, spec I3 R1 et R2 bis) : ce que `composer` rend, au millième
près ; ce que `verifier` refuse d'une séquence écrite à la main ; et, sur des gestes au hasard, une seconde mesure
des bornes qui n'appelle ni bugs_joues ni geste_libre. Toutes les valeurs attendues sont écrites EN DUR."""
import copy
import json
import math
import random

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
])
def test_jamais_un_bras_seul_leve(gauche, droit, attendu_g, attendu_d):
    sequence = jouer(*([{"a": a, "bras_g": v} for a, v in gauche] + [{"a": a, "bras_d": v} for a, v in droit]))
    assert (sequence["left_arm"], sequence.get("right_arm")) == (attendu_g, attendu_d)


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
    ({"audios": [[0, "bref.wav"], [0.3, "bref.wav"]]}, "il serait ignoré"),
])
def test_une_sequence_hostile_est_refusee(champs, faute):
    erreurs = geste_libre.verifier(dict(BASE, **champs), REFS)
    assert any(faute in e for e in erreurs), erreurs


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


def test_la_seconde_mesure_mord():
    """Témoin : sans lui, la propriété ne prouverait rien."""
    for champs in ({"neck": [[0, 0.7], [0.5, "stop"]]}, {"left_arm": [[0, 0.1], [0.5, "stop"]]},
                   {"audios": [[0, "court.wav"], [0.6, "court.wav"]]},
                   {"duration": 10_000, "wheels": [[0.1, [-0.29, 0.29]], [0.79, [0, 0]]]}):
        with pytest.raises(AssertionError):
            mesurer(dict(BASE, **champs))
    mesurer(BASE)
