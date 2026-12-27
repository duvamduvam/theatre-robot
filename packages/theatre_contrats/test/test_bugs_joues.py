"""Garanties des bugs joués (lot I0, theatre_contrats.bugs_joues, étude improvisation §2.1) :
une séquence fautive par règle, message GRAVÉ ; l'inventaire RÉEL de data/ gravé ; une
séquence piégée déposée dans une copie du vrai dossier est refusée, les autres restent."""
import json
import math
import os
import shutil

import pytest

from theatre_contrats import bugs_joues, donnees

MONO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DATA = os.path.join(MONO, "data")


def ecrire(racine, relatif, valeur):
    chemin = racine / relatif
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(valeur, indent=4))


@pytest.fixture
def data_dir(tmp_path):
    ecrire(tmp_path, "json/audios-prives.json", {"version": 1, "audios": {
        "bref.wav": {"sha256": "0" * 64, "taille": 1, "duree_s": 0.2},
        "court.wav": {"sha256": "0" * 64, "taille": 1, "duree_s": 3.0},
        "pile.wav": {"sha256": "0" * 64, "taille": 1, "duree_s": 4.0},
        "long.wav": {"sha256": "0" * 64, "taille": 1, "duree_s": 4.01},
        "chanson.mp3": {"sha256": "0" * 64, "taille": 1, "duree_s": None}}})
    expression = {"duration": 1000, "loop": True, "mouths": [], "left_eyes": [], "right_eyes": []}
    ecrire(tmp_path, "json/expressions.json", {"default": dict(expression, default=True),
                                               "off": dict(expression, default=True), "joie": expression})
    lumiere = {"duration": 1000, "loop": True, "keys": [], "sequences": {}}
    ecrire(tmp_path, "json/robot_lights.json", {"default": dict(lumiere, default=True),
                                                "default dark": dict(lumiere, default=True), "trip": lumiere})
    return tmp_path


BUG = {"keys": "", "duration": 4000, "types": ["bug-joue"], "apres_protocole_camera": True, "desc": "il se fige",
       "faces": [[0, "joie"]], "robot_lights": [[0, "trip"]], "neck": [[0, 0.6], [0.5, 0.5]],
       "audios": [[0, "court.wav"]],
       "wheels": [[0.6, [-0.2, 0.2]], [0.7, [0.2, -0.2]], [0.8, [0, 0]]]}

PAS_DE_MOUVEMENT = ("mouvement obligatoire : aucune piste neck, left_arm ou right_arm ne bouge "
                    "(une piste qui reste au repos ne compte pas)")
PAS_DE_ROUES = "roues obligatoires : la piste wheels ne fait tourner aucune roue"
PAS_DE_SON = "son obligatoire : la piste audios ne joue aucun fichier"
PAS_DE_LUMIERE = "lumière obligatoire : ni faces ni robot_lights n'affiche autre chose que « default »"
MARQUE = "apres_protocole_camera : true ou false attendu (true = pas sur le vrai robot avant le protocole caméra)"
FIN_COU = "neck : la dernière image doit ramener le cou au centre (0.5 ou « stop »)"
ALEA_COU = ("neck[0] : mode \"random\" avec « random move min/max » entiers de 33 à 66 attendu "
            "(30° de chaque côté du centre)")


ENSEMBLE = "direction et direction_ms : les deux ensemble, ou aucun"
DIRECTION = "direction : texte non vide de 300 caractères au plus, ou absente"


def alea(mn, mx, **plus):
    return dict({"mode": "random", "random move min": mn, "random move max": mx,
                 "random time min": 200, "random time max": 500}, **plus)


def erreurs(data_dir, **champs):
    sequence = {k: v for k, v in dict(BUG, **champs).items() if v is not None}
    return bugs_joues.verifier_bug_joue(sequence, donnees.charger_references(data_dir, "/nulle-part"))


def test_constantes_gravees():
    assert bugs_joues.DOSSIER == "bugs-joues"
    assert bugs_joues.TYPE == "bug-joue"
    assert bugs_joues.DUREE_MAX_MS == 30_000
    assert bugs_joues.SON_MAX_S == 4.0
    assert bugs_joues.PISTES_INTERDITES == ("relay",)
    assert (bugs_joues.ROUES_MAX, bugs_joues.ROTATION_MAX_DEG) == (0.29, 365.0)
    assert (bugs_joues.ROUES_DEBUT_MS, bugs_joues.ROUES_FIN_MS, bugs_joues.ROUES_PAS_MIN_MS) == (1000, 200, 100)
    assert (bugs_joues.VOIE_M, bugs_joues.VITESSE_ROUE_MS) == (0.58, 1.0)
    assert bugs_joues.PISTES_MOUVEMENT == ("neck", "left_arm", "right_arm")
    assert bugs_joues.PISTES_LUMIERE == ("faces", "robot_lights")
    assert bugs_joues.MARQUE_VRAI_ROBOT == "apres_protocole_camera"
    assert (bugs_joues.COU_MIN, bugs_joues.COU_MAX) == (0.33, 0.66)
    assert (bugs_joues.COU_MIN_CONSIGNE, bugs_joues.COU_MAX_CONSIGNE) == (33, 66)
    assert bugs_joues.PISTES_BRAS == ("left_arm", "right_arm")
    assert (bugs_joues.BRAS_HAUT_AVANT, bugs_joues.BRAS_HAUT_ARRIERE, bugs_joues.BRAS_SEUL_MAX_MS) == (16, 83, 500)


def test_bug_conforme(data_dir):
    assert erreurs(data_dir) == []
    assert erreurs(data_dir, duration=30_000, audios=[[0, "pile.wav"]]) == []


@pytest.mark.parametrize("champs,attendu", [
    # Roues (B5b) : obligatoires, pivots purs, 0,29 au plus.
    ({"wheels": None}, [PAS_DE_ROUES]),
    ({"wheels": []}, [PAS_DE_ROUES]),
    ({"wheels": [[0, [0, 0]], [0.9, [0, 0]]]}, [PAS_DE_ROUES]),
    ({"wheels": [[0.3, [0.2, 0.2]], [0.5, [0, 0]]]},
     ["wheels[0] : [0.2, 0.2] n'est pas un pivot (gauche = -droite, ni avance ni recul)"]),
    ({"wheels": [[0.3, [-0.2, 0.2]], [0.4, [-0.2, 0]], [0.5, [0, 0]]]},
     ["wheels[1] : [-0.2, 0] n'est pas un pivot (gauche = -droite, ni avance ni recul)"]),
    # 0,29 pour chaque roue, dans chaque sens.
    ({"wheels": [[0.3, [0.291, -0.291]], [0.4, [0, 0]]]},
     ["wheels[0] : consigne [0.291, -0.291] au-delà de 0.29 (ROUES_MAX)"]),
    ({"wheels": [[0.3, [-0.4, 0.4]], [0.4, [0, 0]]]}, ["wheels[0] : consigne [-0.4, 0.4] au-delà de 0.29 (ROUES_MAX)"]),
] + [
    ({"wheels": [[0.3, paire], [0.4, [0, 0]]]},
     ["wheels[0] : {} n'est pas un pivot (gauche = -droite, ni avance ni recul)".format(paire),
      "wheels[0] : consigne {} au-delà de 0.29 (ROUES_MAX)".format(paire)])
    for paire in ([0.4, 0], [-0.4, 0], [0, 0.4], [0, -0.4])
] + [    ({"relay": [[0, "on"]]}, ["piste relay interdite dans un bug joué (même vide)"]),
    ({"duration": 30_001}, ["duration 30001 ms au-delà de 30000 ms (DUREE_MAX_MS) : au-delà, c'est une panne"]),
    ({"types": ["random"]}, ["types : 'bug-joue' absent (tout fichier de bugs-joues/ est un bug joué)"]),
    ({"apres_protocole_camera": None}, [MARQUE]),
    ({"apres_protocole_camera": "oui"}, [MARQUE]),
    # Les trois canaux.
    ({"neck": None}, [PAS_DE_MOUVEMENT]),
    ({"neck": []}, [PAS_DE_MOUVEMENT]),
    ({"neck": [[0, 0.5], [0.5, "stop"]]}, [PAS_DE_MOUVEMENT]),
    ({"neck": None, "left_arm": [[0, "stop"]], "right_arm": [[0, "stop"]]}, [PAS_DE_MOUVEMENT]),
    ({"neck": [[0, alea(50, 50)], [0.5, "stop"]]}, [PAS_DE_MOUVEMENT]),
    ({"audios": None}, [PAS_DE_SON]),
    ({"audios": [[0, "stop"]]}, [PAS_DE_SON]),
    ({"faces": None, "robot_lights": None}, [PAS_DE_LUMIERE]),
    ({"faces": [[0, "default"]], "robot_lights": [[0, "default"]]}, [PAS_DE_LUMIERE]),
    # Cou : 30° de chaque côté (0,33 à 0,66).
    ({"neck": [[0, 0.67], [0.5, 0.5]]}, ["neck[0] : 0.67 hors de 0.33..0.66 (30° de chaque côté du centre)"]),
    ({"neck": [[0, 0.32], [0.5, 0.5]]}, ["neck[0] : 0.32 hors de 0.33..0.66 (30° de chaque côté du centre)"]),
    ({"neck": [[0, 1], [0.5, 0.5]]}, ["neck[0] : 1 hors de 0.33..0.66 (30° de chaque côté du centre)"]),
    ({"neck": [[0, "up"], [0.5, "stop"]]}, ["neck[0] : 'up' interdit (ni « up » ni « down » : leur course "
                                           "n'est pas bornée)"]),
    ({"neck": [[0, "down"], [0.5, "stop"]]}, ["neck[0] : 'down' interdit (ni « up » ni « down » : leur course "
                                             "n'est pas bornée)"]),
    ({"neck": [[0, alea(32, 66)], [0.5, 0.5]]}, [ALEA_COU]),
    ({"neck": [[0, alea(33, 67)], [0.5, 0.5]]}, [ALEA_COU]),
    ({"neck": [[0, alea(0.4, 0.6)], [0.5, 0.5]]}, [ALEA_COU]),
    ({"neck": [[0, {"mode": "random"}], [0.5, 0.5]]}, [ALEA_COU]),
    ({"neck": [[0, alea(40, 60, default=0.9)], [0.5, 0.5]]},
     ["neck : « default » interdit (il déplace le repos du servo après le bug)"]),
    ({"left_arm": [[0, alea(5, 60, default=10)], [0.5, "stop"]]},
     ["left_arm : « default » interdit (il déplace le repos du servo après le bug)"]),
    # Fin : cou au centre, bras au repos (0,5 n'est pas le repos d'un bras).
    ({"neck": [[0, 0.6]]}, [FIN_COU]),
    ({"neck": [[0, alea(33, 66)]]}, [FIN_COU]),
    ({"left_arm": [[0, 0.2]]}, ["left_arm : la dernière image doit ramener le bras au repos (« stop »)"]),
    ({"right_arm": [[0, 0.2], [0.5, 0.5]]}, ["right_arm : la dernière image doit ramener le bras au repos (« stop »)"]),
    ({"desc": None}, ["desc : texte non vide de 80 caractères au plus"]),
    ({"desc": " "}, ["desc : texte non vide de 80 caractères au plus"]),
    ({"desc": "x" * 81}, ["desc : texte non vide de 80 caractères au plus"]),
    # Parole (B5d) : BUG dure 4 s, son seul son (3 s) part à 0.
    ({"direction": 3}, [ENSEMBLE, DIRECTION]),
    ({"direction": "tu râles"}, [ENSEMBLE]),
    ({"direction_ms": 0, "audios": [[0, "bref.wav"]]}, [ENSEMBLE]),
    ({"direction": " ", "direction_ms": 0, "audios": [[0, "bref.wav"]]}, [DIRECTION]),
    ({"direction": "x" * 301, "direction_ms": 0, "audios": [[0, "bref.wav"]]}, [DIRECTION]),
    ({"direction": "tu râles", "direction_ms": 1.0}, ["direction_ms : entier attendu, en millisecondes"]),
    ({"direction": "tu râles", "direction_ms": True}, ["direction_ms : entier attendu, en millisecondes"]),
    ({"direction": "tu râles", "direction_ms": 0},
     ["direction_ms : un son de 3 s, à 0 ms, recouvre la voix (2000 ms à partir de 0 ms)"]),
    ({"audios": [[0, "long.wav"]]}, ["audios[0] : long.wav dure 4.01 s, au-delà de 4.0 s (SON_MAX_S)"]),
    ({"audios": [[0, "chanson.mp3"]]}, ["audios[0] : durée de chanson.mp3 inconnue au manifeste (wav attendu) : "
                                        "un bug joué ne cite que des sons de 4.0 s au plus"]),
    # Deux sons de 3 s collés (le second part à 0,75 × 4 s = 3 s) : 6 s de porte audio fermée.
    ({"audios": [[0, "court.wav"], [0.75, "court.wav"]]}, ["audios : 6 s de son d'affilée, au-delà de 4.0 s (SON_MAX_S)"]),
    # Anti-rebond d'audio_node : redemandé 1,999 s après lui-même, un son est ignoré.
    ({"duration": 1999, "audios": [[0, "bref.wav"], [1, "bref.wav"]]},
     ["audios : bref.wav redemandé moins de 2.0 s après lui-même, il serait ignoré (alterner deux fichiers)"]),
    ({"faces": [[0, "off"]]}, ["faces : « off » devient le repos (\"default\": true) et rien ne rejoue « default » "
                               "après lui — Didier resterait ainsi après le bug"]),
    ({"robot_lights": [[0, "default"], [0.5, "default dark"]]},
     ["robot_lights : « default dark » devient le repos (\"default\": true) et rien ne rejoue « default » "
      "après lui — Didier resterait ainsi après le bug"]),
])
def test_chaque_garantie_mord(data_dir, champs, attendu):
    assert erreurs(data_dir, **champs) == attendu


@pytest.mark.parametrize("debut,son,attendu", [
    # Durée 20 s : de 0 à 16 s.
    (0, None, []), (16_000, None, []),
    (-1, None, ["direction_ms : -1 hors de 0..16000 (la durée moins PAROLE_MIN_MS)"]),
    (16_001, None, ["direction_ms : 16001 hors de 0..16000 (la durée moins PAROLE_MIN_MS)"]),
    # Un son de 3 s à 8 s : libre de 6 s à 11 s exclus. Bords compris : la voix finit où il part, part où il finit.
    (6000, "court.wav", []), (11_000, "court.wav", []),
    (6001, "court.wav", ["direction_ms : un son de 3 s, à 8000 ms, recouvre la voix (2000 ms à partir de 6001 ms)"]),
    (10_999, "court.wav", ["direction_ms : un son de 3 s, à 8000 ms, recouvre la voix (2000 ms à partir de 10999 ms)"]),
    (7000, "demi.wav", []),                                     # 0,5 s juste : passe sous la voix
    (7000, "demi-et-plus.wav",
     ["direction_ms : un son de 0.51 s, à 8000 ms, recouvre la voix (2000 ms à partir de 7000 ms)"]),
])
def test_la_voix_a_sa_place(data_dir, debut, son, attendu):
    manifeste = data_dir / "json/audios-prives.json"
    audios = json.loads(manifeste.read_text())
    audios["audios"].update({n: {"sha256": "0" * 64, "taille": 1, "duree_s": d}
                             for n, d in (("demi.wav", 0.5), ("demi-et-plus.wav", 0.51))})
    manifeste.write_text(json.dumps(audios))
    piste = [[0.9, "bref.wav"]] if son is None else [[0.4, son]]
    assert erreurs(data_dir, duration=20_000, direction="x" * 300, direction_ms=debut, audios=piste) == attendu


UN_TOUR_DE_TROP = "à plus d'un tour de son cap de départ (ROTATION_MAX_DEG)"


@pytest.mark.parametrize("wheels,attendu", [
    # À 0,29 : 1 rad/s, soit 57,3° par seconde. Durée 20 s : 0,315 = 6,3 s = 361° ; 0,32 = 6,4 s = 366,7°.
    ([[0.05, [-0.29, 0.29]], [0.365, [0, 0]]], []),
    ([[0.05, [-0.29, 0.29]], [0.37, [0, 0]]], ["wheels[0] : " + UN_TOUR_DE_TROP]),
    ([[0.05, [0.29, -0.29]], [0.37, [0, 0]]], ["wheels[0] : " + UN_TOUR_DE_TROP]),
    # Redit image par image, à une autre vitesse : le cap s'additionne ; dit une seule fois.
    ([[0.05, [-0.29, 0.29]], [0.15, [-0.29, 0.29]], [0.25, [-0.2, 0.2]], [0.35, [-0.2, 0.2]], [0.55, [-0.2, 0.2]],
      [0.6, [0, 0]]], ["wheels[3] : " + UN_TOUR_DE_TROP]),
    # Un zéro ne remet rien à zéro : 286° + 286° du même sens.
    ([[0.05, [-0.29, 0.29]], [0.3, [0, 0]], [0.35, [-0.29, 0.29]], [0.6, [0, 0]]], ["wheels[2] : " + UN_TOUR_DE_TROP]),
    # Un tour à gauche puis un tour à droite (court_circuit), avec ou sans arrêt entre les deux.
    ([[0.05, [-0.29, 0.29]], [0.36, [0.29, -0.29]], [0.67, [0, 0]]], []),
    ([[0.05, [-0.29, 0.29]], [0.36, [0, 0]], [0.4, [0.29, -0.29]], [0.71, [0, 0]]], []),
    # Revenu à son cap de départ, mais passé à 401° en route.
    ([[0.05, [-0.29, 0.29]], [0.4, [0.29, -0.29]], [0.75, [0, 0]]], ["wheels[0] : " + UN_TOUR_DE_TROP]),
])
def test_jamais_a_plus_d_un_tour_du_cap_de_depart(data_dir, wheels, attendu):
    assert erreurs(data_dir, duration=20_000, wheels=wheels) == attendu


def crans(n):
    """n crans de 30° du même sens (0,5236 s à 0,29), un toutes les 1,2 s, dans 20 s."""
    return [image for i in range(n) for image in ([0.05 + 0.06 * i, [-0.29, 0.29]], [0.05 + 0.06 * i + 0.02618, [0, 0]])]


def test_douze_crans_de_trente_degres_font_un_tour_le_treizieme_est_de_trop(data_dir):
    assert erreurs(data_dir, duration=20_000, wheels=crans(12)) == []
    assert erreurs(data_dir, duration=20_000, wheels=crans(13)) == ["wheels[24] : " + UN_TOUR_DE_TROP]


@pytest.mark.parametrize("wheels,attendu", [
    # Images à 100 ms au moins l'une de l'autre (durée 4 s).
    ([[0.6, [-0.2, 0.2]], [0.625, [0, 0]]], []),
    ([[0.6, [-0.2, 0.2]], [0.62475, [0, 0]]], ["wheels[1] : à moins de 100 ms de la précédente (ROUES_PAS_MIN_MS)"]),
    # Rien pendant la première seconde, sauf un zéro.
    ([[0, [0, 0]], [0.25, [-0.2, 0.2]], [0.3, [0, 0]]], []),
    ([[0.24975, [-0.2, 0.2]], [0.3, [0, 0]]],
     ["wheels[0] : roues à 999 ms, avant 1000 ms : un bug commence par l'arrêt (ROUES_DEBUT_MS)"]),
    # Le zéro final 200 ms au moins avant la fin.
    ([[0.6, [-0.2, 0.2]], [0.95, [0, 0]]], []),
    ([[0.6, [-0.2, 0.2]], [0.95025, [0, 0]]],
     ["wheels : la dernière image doit tomber 200 ms au moins avant la fin (ROUES_FIN_MS)"]),
])
def test_les_roues_ecrites_sont_celles_qui_jouent(data_dir, wheels, attendu):
    assert erreurs(data_dir, wheels=wheels) == attendu


@pytest.mark.parametrize("fin,attendu", [
    ([0.5, [0.2, -0.2]], ["wheels : la dernière image doit valoir [0, 0] (arrêt final), reçu [0.5, [0.2, -0.2]]"]),
    ([1.01, [0, 0]], ["wheels[1] : temps hors [0,1] : 1.01",
                      "wheels : la dernière image doit tomber 200 ms au moins avant la fin (ROUES_FIN_MS)"]),
])
def test_les_roues_finissent_a_zero_au_plus_tard_a_la_fin(data_dir, fin, attendu):
    """Règle de toute piste roues (donnees), que l'inventaire et l'écrivain appliquent aux bugs."""
    refs = donnees.charger_references(data_dir, "/nulle-part")
    assert donnees.verifier_sequence(BUG, refs) == []
    assert donnees.verifier_sequence(dict(BUG, wheels=[[0.3, [-0.2, 0.2]], fin]), refs) == attendu


def test_le_repos_rejoue_et_les_sons_separes_passent(data_dir):
    assert erreurs(data_dir, faces=[[0, "off"], [0.5, "default"]]) == []
    # Un bras seul suffit au mouvement ; une seule des deux lumières suffit ; bornes du cou incluses.
    assert erreurs(data_dir, neck=None, left_arm=[[0, 0.2], [0.5, "stop"]]) == []
    assert erreurs(data_dir, faces=None) == []
    assert erreurs(data_dir, robot_lights=None) == []
    assert erreurs(data_dir, neck=[[0, 0.33], [0.3, 0.66], [0.6, alea(33, 66)], [0.9, "stop"]]) == []
    assert erreurs(data_dir, apres_protocole_camera=False) == []
    # Deux sons de 3 s séparés d'une seconde : jamais plus de 3 s d'affilée.
    assert erreurs(data_dir, duration=8000, audios=[[0, "court.wav"], [0.5, "court.wav"]]) == []
    # Même son deux secondes après, ou alterné avec un autre : entendu.
    assert erreurs(data_dir, duration=2000, audios=[[0, "bref.wav"], [1, "bref.wav"]]) == []
    assert erreurs(data_dir, duration=2000, audios=[[0, "bref.wav"], [0.4, "court.wav"], [0.8, "bref.wav"]]) == []


def seul(piste, ms, depuis=0):
    return ["{} : levé seul à l'horizontale pendant {} ms à partir de {} ms, au-delà de 500 ms "
            "(BRAS_SEUL_MAX_MS)".format(piste, ms, depuis)]


@pytest.mark.parametrize("gauche,droit,attendu", [
    # Durée 4 s : 0,125 = 500 ms, la limite.
    ([[0, 0.05], [0.125, "stop"]], None, []),
    ([[0, 0.05], [0.12525, "stop"]], None, seul("left_arm", 501)),
    (None, [[0.25, 0.05], [0.9, "stop"]], seul("right_arm", 2600, 1000)),
    # À moins de 30° de l'horizontale : consignes 16 (-60,9°) et 83 (+60,9°) comprises ; 17 et 82 (59,1°), non.
    ([[0, 0.17], [0.5, "stop"]], None, []),
    ([[0, 0.82], [0.5, "stop"]], None, []),
    ([[0, 0.16], [0.5, "stop"]], None, seul("left_arm", 2000)),
    ([[0, 0.83], [0.5, "stop"]], None, seul("left_arm", 2000)),
    ([[0, 5], [0.5, "stop"]], None, seul("left_arm", 2000)),          # consigne 0..99
    # Les deux levés : permis, devant ou derrière.
    ([[0, 0.05], [0.5, "stop"]], [[0, 0.95], [0.5, "stop"]], []),
    # L'autre arrive à temps ; puis il repart et le premier reste seul.
    ([[0, 0.05], [0.9, "stop"]], [[0.125, 0.05], [0.9, "stop"]], []),
    ([[0, 0.05], [0.9, "stop"]], [[0, 0.05], [0.5, "stop"]], seul("left_arm", 1600, 2000)),
    # Redire la même hauteur ne remet pas le compte à zéro ; redescendre, si.
    ([[0, 0.05], [0.1, 0.04], [0.2, "stop"]], None, seul("left_arm", 800)),
    ([[0, 0.05], [0.1, 0.5], [0.15, 0.05], [0.25, "stop"]], None, []),
    # Mode aléatoire : il bouge, sauf si toute sa plage est à l'horizontale.
    ([[0, alea(1, 60)], [0.5, "stop"]], None, []),
    ([[0, alea(1, 5)], [0.5, "stop"]], None, seul("left_arm", 2000)),
])
def test_jamais_un_bras_seul_tenu_leve(data_dir, gauche, droit, attendu):
    assert erreurs(data_dir, left_arm=gauche, right_arm=droit) == attendu


# ---------------------------------------------------------------- les quatre partitions (étude chorégraphies §3)
def bug_reel(nom):
    with open(os.path.join(DATA, "json", "sequences", "bugs-joues", nom + ".json"), encoding="utf-8") as f:
        return json.load(f)


def pivots(sequence):
    """[(début_s, angle_deg signé, + à gauche)] : consigne × durée, jusqu'au zéro qui le ferme."""
    duree = sequence["duration"] / 1000.0
    resultat, debut, angle, avant = [], None, 0.0, None
    for t, (gauche, droite) in sequence["wheels"]:
        t = t * duree
        if debut is not None:
            angle += math.degrees((avant[1][1] - avant[1][0]) / 0.58) * (t - avant[0])
            assert t - avant[0] < 0.4             # redite avant le deadman des roues
        if gauche or droite:
            debut = t if debut is None else debut
        else:
            resultat.append((round(debut, 2), round(angle)))
            debut, angle = None, 0.0
        avant = (t, (gauche, droite))
    assert debut is None                          # chaque pivot finit sur un zéro
    return resultat


@pytest.mark.parametrize("nom,duree_ms,attendu", [
    ("coupure", 16_000, [(6.0, 20), (6.45, -20), (7.0, 90), (9.1, -180), (12.6, 90)]),
    ("court_circuit", 23_000, [(1.02, -20), (2.0, 60), (3.2, -60), (6.6, 360), (13.1, -360), (19.6, 30),
                               (20.3, -10)]),
    ("faux_redemarrage", 20_000, [(5.6, 46), (6.8, -46), (9.6, 86), (11.4, -172), (14.7, 86)]),
    ("begaiement", 19_000, [(2.4, 20), (3.5, 20), (4.6, 20), (6.4, -60), (9.0, 29), (9.7, 29), (10.4, 29),
                            (11.3, -172), (14.6, 86)]),
    ("tete_figee", 20_000, [(3.0, -30), (5.0, -60), (7.0, -120), (13.2, 210)]),
    ("mise_a_jour", 20_000, [(1.5 + i, 32) for i in range(8)] +
     [(9.6, 6), (9.85, -6), (10.5, 6), (10.75, -6), (11.4, 6), (11.65, -6), (13.6, 112)]),
])
def test_les_pivots_des_partitions(nom, duree_ms, attendu):
    sequence = bug_reel(nom)
    assert sequence["duration"] == duree_ms
    assert pivots(sequence) == attendu
    assert sum(angle for _, angle in attendu) == {"mise_a_jour": 368, "begaiement": 1}.get(nom, 0)   # retour au cap (364° et 0° sans les arrondis)


@pytest.mark.parametrize("nom,debut,fin,pistes", [
    # Le vrai silence de chaque scène : ni son ni image de ces pistes.
    ("coupure", 2.0, 5.9, ("audios", "wheels", "neck", "left_arm", "right_arm", "faces", "robot_lights")),
    ("court_circuit", 4.6, 6.4, ("audios", "wheels", "neck", "left_arm", "right_arm")),
    ("tete_figee", 10.2, 11.9, ("audios", "wheels", "neck", "left_arm", "right_arm")),
    ("mise_a_jour", 11.9, 12.4, ("audios", "wheels", "neck", "left_arm", "right_arm")),
])
def test_chaque_scene_a_son_silence(nom, debut, fin, pistes):
    sequence = bug_reel(nom)
    duree = sequence["duration"] / 1000.0
    assert [(p, t * duree) for p in pistes for t, _ in sequence.get(p, []) if debut <= t * duree <= fin] == []


def test_le_deroule_se_juge_sans_reference():
    """T196 : ce qu'animations_node rejuge au moment de jouer. Pas ce qui demande une référence : le son existe-t-il, `desc`."""
    assert bugs_joues.verifier_deroule(BUG) == []
    assert bugs_joues.verifier_deroule(dict(BUG, audios=[[0, "inconnu.wav"]], desc="")) == []
    assert bugs_joues.verifier_deroule({"wheels": "avance"})[:4] == [
        "types : 'bug-joue' absent (tout fichier de bugs-joues/ est un bug joué)",
        "champ 'duration' (ms > 0) obligatoire", "piste wheels : liste attendue", PAS_DE_ROUES]
    assert bugs_joues.verifier_deroule(dict(BUG, duration=30_001)) == [
        "duration 30001 ms au-delà de 30000 ms (DUREE_MAX_MS) : au-delà, c'est une panne"]
    assert bugs_joues.verifier_deroule(dict(BUG, relay=[])) == ["piste relay interdite dans un bug joué (même vide)"]
    assert bugs_joues.verifier_deroule(dict(BUG, neck=[[0, 0.9], [0.5, 0.5]])) == [
        "neck[0] : 0.9 hors de 0.33..0.66 (30° de chaque côté du centre)"]
    assert bugs_joues.verifier_deroule(dict(BUG, right_arm=[[0, 99], [0.9, "stop"]])) == [
        "right_arm : levé seul à l'horizontale pendant 3600 ms à partir de 0 ms, au-delà de 500 ms (BRAS_SEUL_MAX_MS)"]


def test_une_faute_de_forme_des_roues_n_est_dite_qu_une_fois(data_dir):
    refs = donnees.charger_references(data_dir, "/nulle-part")
    assert donnees.verifier_sequence(dict(BUG, wheels=BUG["wheels"][:2]), refs) == [
        "wheels : la dernière image doit valoir [0, 0] (arrêt final), reçu [0.7, [0.2, -0.2]]"]


def test_fichiers_dit_ce_qui_a_change_sans_rien_lire(data_dir):
    dossier = data_dir / "json" / "sequences" / "bugs-joues"
    shutil.rmtree(dossier, ignore_errors=True)
    assert bugs_joues.fichiers(data_dir) == {}
    dossier.mkdir(parents=True)
    (dossier / "tic.json").write_text("{")              # illisible : son nom compte quand même
    (dossier / "note.txt").write_text("")
    avant = bugs_joues.fichiers(data_dir)
    assert list(avant) == ["tic"] and bugs_joues.fichiers(data_dir) == avant
    (dossier / "tic.json").write_text("{}")
    assert bugs_joues.fichiers(data_dir)["tic"] != avant["tic"]


def test_seul_un_bug_valide_au_protocole_passe_sur_le_vrai_robot():
    assert bugs_joues.bloque_hors_sim({"types": ["bug-joue"], "apres_protocole_camera": True})
    assert bugs_joues.bloque_hors_sim({"types": ["bug-joue"]})                                  # sans marque
    assert bugs_joues.bloque_hors_sim({"types": ["bug-joue"], "apres_protocole_camera": 0})     # pas un false
    assert not bugs_joues.bloque_hors_sim({"types": ["bug-joue"], "apres_protocole_camera": False})
    assert not bugs_joues.bloque_hors_sim({"types": ["random"]})


def test_le_contrat_general_applique_les_garanties(data_dir):
    """donnees.verifier_sequence juge un bug joué COMME un bug joué : l'écrivain du robot
    (data_edit) refuse donc une retouche qui ferait avancer un bug."""
    refs = donnees.charger_references(data_dir, "/nulle-part")
    sequence = dict(BUG, wheels=[[0.3, [0.2, 0.2]], [0.9, [0, 0]]])
    assert donnees.verifier_sequence(sequence, refs) == [
        "wheels[0] : [0.2, 0.2] n'est pas un pivot (gauche = -droite, ni avance ni recul)"]
    # Une séquence ordinaire garde ses roues (aucune régression du contrat général).
    ordinaire = dict(sequence, types=["random"])
    del ordinaire["apres_protocole_camera"], ordinaire["desc"]
    assert donnees.verifier_sequence(ordinaire, refs) == []


# ---------------------------------------------------------------- les danses (27/12)
def test_danse_plus_longue_mais_jamais_sur_le_vrai_robot(data_dir):
    danse = {"types": ["bug-joue", "danse"], "audios": [[0, "refrain.wav"]]}
    manifeste = json.loads((data_dir / "json/audios-prives.json").read_text())
    manifeste["audios"].update({"refrain.wav": {"sha256": "0" * 64, "taille": 1, "duree_s": 43.0},
                                "trop.wav": {"sha256": "0" * 64, "taille": 1, "duree_s": 43.1}})
    ecrire(data_dir, "json/audios-prives.json", manifeste)
    assert erreurs(data_dir, duration=45_000, **danse) == []
    assert erreurs(data_dir, duration=45_001, **danse) == [
        "duration 45001 ms au-delà de 45000 ms (DUREE_MAX_MS) : au-delà, c'est une panne"]
    assert erreurs(data_dir, **dict(danse, audios=[[0, "trop.wav"]])) == [
        "audios[0] : trop.wav dure 43.1 s, au-delà de 43.0 s (SON_MAX_S)"]
    seulement_sim = "apres_protocole_camera : true exigé d'une danse (micro sourd pendant la chanson : simulation seulement)"
    assert erreurs(data_dir, apres_protocole_camera=False, **danse) == [seulement_sim]
    assert bugs_joues.verifier_deroule(dict(BUG, apres_protocole_camera=False, **danse)) == [seulement_sim]
    # Mêmes roues qu'un bug ; et « danse » seule ne donne aucun droit.
    assert erreurs(data_dir, wheels=[[0.3, [0.2, 0.2]], [0.5, [0, 0]]], **danse) == [
        "wheels[0] : [0.2, 0.2] n'est pas un pivot (gauche = -droite, ni avance ni recul)"]
    assert not bugs_joues.est_danse({"types": ["danse"]}) and bugs_joues.bloque_hors_sim(dict(BUG, **danse))


# ---------------------------------------------------------------- l'inventaire réel de data/
INVENTAIRE_25_12 = {
    # id : (durée s, pistes) — les 7 bugs de l'étude bugs théâtraux §5.
    "begaiement": (19.0, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye", "robot_lights", "wheels")),
    "coupure": (16.0, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye", "robot_lights",
                       "wheels")),
    "court_circuit": (23.0, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye",
                            "robot_lights", "wheels")),
    "danse_reality": (41.0, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye",
                             "robot_lights", "wheels")),
    "danse_staying_alive": (43.5, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye",
                                   "robot_lights", "wheels")),
    "faux_redemarrage": (20.0, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye",
                                "robot_lights", "wheels")),
    "mise_a_jour": (20.0, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye",
                          "robot_lights", "wheels")),
    "tete_figee": (20.0, ("audios", "faces", "left_arm", "left_eye", "neck", "right_arm", "right_eye",
                         "robot_lights", "wheels")),
    "tic": (4.0, ("audios", "faces", "left_eye", "neck", "right_arm", "right_eye", "robot_lights", "wheels")),
}


def test_la_consigne_des_bugs_reels():
    """court_circuit : dans le faux calme, avant les vrilles."""
    bugs = bugs_joues.lire(DATA, "/nulle-part").acceptes
    assert {b.id: b.direction_ms for b in bugs} == {
        "begaiement": 5400, "coupure": 6500, "court_circuit": 4500, "danse_reality": None, "danse_staying_alive": None, "faux_redemarrage": 8600,
        "mise_a_jour": 1500, "tete_figee": 3000, "tic": 0}
    assert next(b for b in bugs if b.id == "faux_redemarrage").direction == (
        "Tu viens de redémarrer : cinq pièces sur cinq répondent, tu n'en reviens pas. Tu les nommes, bras, tête, "
        "roues, tu les essaies toutes en même temps, tu es ravi, puis tu ne les tiens plus. À la fin, il y en a une "
        "qui retombe.")


def test_le_compteur_du_faux_redemarrage_va_au_bout():
    """David, 26/12 : « ça s'arrête avant ». 1/5 à 5/5, une pièce essayée par chiffre, barre pleine avant la suite."""
    sequence = bug_reel("faux_redemarrage")
    with open(os.path.join(DATA, "json/expressions.json"), encoding="utf-8") as f:
        compteur = json.load(f)["redemarrage"]
    assert [image for _, image in compteur["mouths"]] == ["v2-bouche-compte-{}.png".format(n) for n in range(1, 6)]
    duree = sequence["duration"] / 1000.0
    debut, suite = [round(t * duree, 3) for t, _ in sequence["faces"][1:3]]
    assert sequence["faces"][1][1] == "redemarrage"
    changements = [round(debut + t * compteur["duration"] / 1000.0, 2) for t, _ in compteur["mouths"]]
    assert changements == [3.19, 4.38, 5.57, 6.76, 9.0] and suite == 9.0
    assert sequence["direction_ms"] >= changements[3] * 1000 + 1500      # 5/5 se lit avant que la bouche parle


def test_inventaire_reel_grave():
    inventaire = bugs_joues.lire(DATA, donnees.dossier_audios_prives())
    assert inventaire.refuses == ()
    assert {b.id: (b.duree_s, b.pistes) for b in inventaire.acceptes} == INVENTAIRE_25_12
    assert all(b.apres_protocole_camera for b in inventaire.acceptes)
    assert all(b.chemin == "bugs-joues/{}.json".format(b.id) for b in inventaire.acceptes)


def _copie_des_donnees(tmp_path):
    """Les références et les séquences RÉELLES, copiées : seul le piège diffère."""
    racine = tmp_path / "data"
    (racine / "json").mkdir(parents=True)
    for fichier in ("expressions.json", "robot_lights.json", "audios-prives.json"):
        shutil.copy(os.path.join(DATA, "json", fichier), racine / "json" / fichier)
    shutil.copytree(os.path.join(DATA, "json", "sequences", "bugs-joues"),
                    racine / "json" / "sequences" / "bugs-joues")
    return racine


def test_sequence_piegee_refusee_au_chargement(tmp_path):
    racine = _copie_des_donnees(tmp_path)
    piege = json.loads((racine / "json/sequences/bugs-joues/tic.json").read_text())
    piege["wheels"] = [[0.3, [0.3, 0.3]], [0.5, [0, 0]]]
    ecrire(racine, "json/sequences/bugs-joues/piege.json", piege)
    # Un bug joué rangé ailleurs, et un homonyme d'un vrai bug : refusés aussi.
    ecrire(racine, "json/sequences/random/egare.json", dict(BUG, audios=[[0, "bugs-joues/tic-bzzt.wav"]], robot_lights=[]))
    ecrire(racine, "json/sequences/random/coupure.json", {"keys": "", "duration": 1000, "types": ["random"]})
    inventaire = bugs_joues.lire(racine, "/nulle-part")
    assert dict(inventaire.refuses) == {
        "bugs-joues/coupure.json": ("nom « coupure » en double (bugs-joues/coupure.json, "
                                       "random/coupure.json) : animations_node n'en jouerait qu'un",),
        "bugs-joues/piege.json": ("wheels[0] : [0.3, 0.3] n'est pas un pivot (gauche = -droite, ni avance ni recul)",
                                  "wheels[0] : consigne [0.3, 0.3] au-delà de 0.29 (ROUES_MAX)"),
        "random/egare.json": ("type 'bug-joue' hors du dossier bugs-joues/",),
    }
    assert sorted(b.id for b in inventaire.acceptes) == sorted(set(INVENTAIRE_25_12) - {"coupure"})


def test_fichier_illisible_refuse_sans_faire_tomber_les_autres(tmp_path):
    racine = _copie_des_donnees(tmp_path)
    (racine / "json/sequences/bugs-joues/casse.json").write_text("{")
    inventaire = bugs_joues.lire(racine, "/nulle-part")
    assert [c for c, _ in inventaire.refuses] == ["bugs-joues/casse.json"]
    assert len(inventaire.acceptes) == 9


# ---------------------------------------------------------------- avis de David (lot B2 bis)
FIGE = {cle: valeur for cle, valeur in BUG.items() if cle != "wheels"}   # l'avis porte sur le fichier, conforme ou non
EMPREINTE_BUG = "51bcb42807dcbdee52adbfa3ccb614c45a5fccc0c58e28415fa464a9b37013a7"
AVIS_REFAIRE = {"valeur": "a_refaire", "note": "trop lent", "empreinte": EMPREINTE_BUG}


def registre_avis(data_dir, avis):
    ecrire(data_dir, "json/validations-sim.json", {"version": 1, "sequence": {"bugs-joues/fige": {
        "rejeu": "R", "avis": avis}}})


def test_avis_attache_a_l_empreinte_du_fichier(data_dir):
    ecrire(data_dir, "json/sequences/bugs-joues/fige.json", FIGE)
    ecrire(data_dir, "json/sequences/bugs-joues/autre.json", FIGE)
    assert bugs_joues.lire_avis(data_dir, ["fige"]) == {"fige": None}               # registre absent
    registre_avis(data_dir, AVIS_REFAIRE)
    assert bugs_joues.lire_avis(data_dir, ["autre", "fige"]) == {"autre": None, "fige": AVIS_REFAIRE}
    ecrire(data_dir, "json/sequences/bugs-joues/fige.json", dict(FIGE, duration=4001))   # modifié : à revoir
    assert bugs_joues.lire_avis(data_dir, ["fige"]) == {"fige": None}


def test_un_avis_n_est_ni_un_tampon_ni_un_manque(data_dir):
    ecrire(data_dir, "json/sequences/bugs-joues/fige.json", FIGE)
    ecrire(data_dir, "json/expressions.json", {})
    ecrire(data_dir, "json/robot_lights.json", {})
    registre_avis(data_dir, AVIS_REFAIRE)
    assert donnees.non_validees(data_dir) == ["à rejouer en sim : sequence bugs-joues/fige"]   # rejeu "R" périmé
    for avis in (None, AVIS_REFAIRE, dict(AVIS_REFAIRE, valeur="garder")):
        ecrire(data_dir, "json/validations-sim.json", {"version": 1, "sequence": {"bugs-joues/fige": {
            "rejeu": EMPREINTE_BUG, "avis": avis}}})
        assert donnees.non_validees(data_dir) == []


@pytest.mark.parametrize("avis", [
    "garder", dict(AVIS_REFAIRE, valeur="bof"), dict(AVIS_REFAIRE, note="x" * 121), dict(AVIS_REFAIRE, note=None),
    dict(AVIS_REFAIRE, empreinte=None), {"valeur": "a_refaire"}])
def test_avis_hors_forme_jamais_devine(data_dir, avis):
    ecrire(data_dir, "json/sequences/bugs-joues/fige.json", FIGE)
    registre_avis(data_dir, avis)
    with pytest.raises(ValueError, match="avis illisible au registre : bugs-joues/fige"):
        bugs_joues.lire_avis(data_dir, ["fige"])


@pytest.mark.parametrize("brut", ["{", "[]", '{"sequence": []}', '{"sequence": {"bugs-joues/fige": 3}}'])
def test_registre_illisible_leve_valueerror(data_dir, brut):
    ecrire(data_dir, "json/sequences/bugs-joues/fige.json", FIGE)
    (data_dir / "json/validations-sim.json").write_text(brut)
    with pytest.raises(ValueError):
        bugs_joues.lire_avis(data_dir, ["fige"])


def test_garde_par_david_le_doute_refuse():
    def garde(avis, empreinte="E"):
        return bugs_joues.garde_par_david({"sequence": {"bugs-joues/fige": {"avis": avis}}}, "bugs-joues/fige", empreinte)
    garder = {"valeur": "garder", "note": "", "empreinte": "E"}
    assert garde(garder) is True
    assert garde(garder, "modifié") is False
    assert garde(dict(garder, valeur="a_refaire")) is False
    assert garde(None) is False
    assert garde(dict(garder, note=3)) is False
    assert bugs_joues.garde_par_david(donnees.registre_vide(), "bugs-joues/fige", "E") is False
