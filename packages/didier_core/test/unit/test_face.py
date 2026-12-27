"""Tests de caractérisation de Face : figent le comportement ACTUEL du rendu
d'expressions AVANT le refactoring prévu des pistes de keyframes.

On exerce le VRAI code de prod : vrais json/expressions.json, vrais PNG de
medias/visuals (via imageio), vraie table ImageMapping. Seuls le strip LED
(matériel) et l'horloge sont doublés. Si un de ces tests casse après un
refactoring, c'est que le comportement observable du visage a bougé -- à
reconfirmer à la caméra sur le robot avant de « corriger » le test.
"""

import pytest

from dadou_utils_ros.utils.time_utils import TimeUtils
from theatre_contrats.organs import FACE
from didier_core.robot_static import LIGHTS_PIN
from didier_core.robot_config import config
from didier_core.files.robot_json_manager import RobotJsonManager
from didier_core.actions.face import Face

# LIGHTS_PIN n'est peuplé que sur le Pi (board.D18) : Face.__init__ le lit dans
# un log debug. Hors matériel on pose une valeur neutre pour pouvoir construire.
config.setdefault(LIGHTS_PIN, None)


class FakeStrip:
    """Ruban LED factice : 600 pixels (comme le vrai strip global) + compteur
    d'appels show(). Face n'écrit que par __setitem__ (via ImageMapping) et
    déclenche l'affichage par show()."""

    def __init__(self, size=600):
        self.pixels = [None] * size
        self.show_calls = 0

    def __setitem__(self, index, value):
        self.pixels[index] = value

    def __getitem__(self, index):
        return self.pixels[index]

    def __len__(self):
        return len(self.pixels)

    def show(self):
        self.show_calls += 1


@pytest.fixture(scope="module")
def json_manager():
    # Charge réellement expressions.json + colors.json + ... du dépôt.
    return RobotJsonManager(config)


@pytest.fixture
def clock(monkeypatch):
    state = {"now": 1_000_000}
    monkeypatch.setattr(TimeUtils, "current_milli_time", staticmethod(lambda: state["now"]))
    return state


def make_face(json_manager, strip):
    return Face(config, json_manager, strip)


def non_black_pixels(strip):
    return [i for i, v in enumerate(strip.pixels) if v is not None]


def snapshot(strip):
    # Les pixels imageio sont des arrays numpy : on fige en tuples pour pouvoir
    # comparer deux états sans ambiguïté de vérité (numpy lève sinon).
    return [None if v is None else tuple(int(c) for c in v) for v in strip.pixels]


# --- a) construction : l'expression default est chargée et show() appelé ---

def test_construction_charge_default_et_affiche(json_manager):
    strip = FakeStrip()
    face = make_face(json_manager, strip)

    assert face.current_face == "default"
    assert strip.show_calls >= 1
    # La default écrit bouche + deux yeux : le strip n'est pas resté vierge.
    assert len(non_black_pixels(strip)) > 0


# --- b) update calib : ancres du câblage connu (cohérent test_image_mapping) ---

def test_update_calib_ecrit_les_ancres_connues(json_manager):
    strip = FakeStrip()
    face = make_face(json_manager, strip)
    strip.show_calls = 0

    face.update({FACE: "calib"})

    # calib-bouche.png : pixel fichier (0,0) est blanc. La table bouche envoie
    # le pixel image (0,0) sur l'index 192 (coin haut-gauche de la matrice
    # haut-gauche, montée à l'endroit) -- même ancre que test_image_mapping.
    assert strip[192] is not None
    assert tuple(strip[192]) != (0, 0, 0)
    # Les deux yeux (œil droit à 384, œil gauche à 448 -- câblage contigu) sont
    # aussi peints par la mire.
    assert strip[384] is not None
    assert strip[448] is not None
    assert strip.show_calls >= 1


# --- c) avancement temporel d'une expression multi-frames (joie) ---

def test_avancement_temporel_change_le_contenu(json_manager, clock):
    strip = FakeStrip()
    face = make_face(json_manager, strip)

    face.update({FACE: "joie"})  # duration 2000, loop, bouche 2 frames (0.55 / 1.0)
    show_after_load = strip.show_calls
    snapshot_initial = snapshot(strip)  # bouche = joie-sourire.png

    # Sémantique documentée : la frame [t, image] est affichée JUSQU'À
    # t*duration -> joie-rire.png (frame 2) apparaît à 0.55*2000 = 1100 ms.
    # (L'ancien moteur l'émettait à SON t = 2000 ms : un éclair en fin de
    # cycle au lieu de 45 % du temps — bug corrigé au refactoring Track.)
    clock["now"] += 1101
    face.process()

    assert strip.show_calls > show_after_load  # show() rappelé par process()
    assert snapshot(strip) != snapshot_initial  # la bouche est passée au rire

    # Au wrap du cycle (2000 ms), la frame 1 (sourire) revient.
    clock["now"] += 1000
    face.process()
    assert snapshot(strip) == snapshot_initial


# --- d) update stop -> retour à l'expression default ---

def test_update_stop_revient_au_default(json_manager):
    strip = FakeStrip()
    face = make_face(json_manager, strip)
    face.update({FACE: "calib"})
    assert face.current_face == "calib"

    face.update({FACE: "stop"})

    assert face.current_face == "default"


def test_corps_et_compteur_suivent_l_expression(json_manager):
    """Le champ `corps` de l'expression en cours est exposé, et chaque VRAI changement
    d'expression incrémente le compteur lu par lights_node (étude visage §12.6)."""
    face = make_face(json_manager, FakeStrip())
    depart = face.changements
    face.update({FACE: "calib"})          # les mires n'ont pas de corps
    assert face.corps is None
    assert face.changements == depart + 1
    face.update({FACE: "calib"})          # même expression : chrono relancé, pas un changement
    assert face.changements == depart + 1
    face.update({FACE: "stop"})
    assert face.current_face == "default"
    assert face.corps == "default"
    assert face.changements == depart + 2


# --- e) expression inconnue : pas d'exception, strip inchangé ---

def test_expression_inconnue_ne_change_rien(json_manager):
    strip = FakeStrip()
    face = make_face(json_manager, strip)
    before = list(strip.pixels)
    show_before = strip.show_calls

    result = face.update({FACE: "nexistepas"})

    assert strip.pixels == before
    assert strip.show_calls == show_before
    assert result == {FACE: "nexistepas"}  # msg renvoyé tel quel


# --- séance du 09/12 : visage noir ---

def test_off_et_fuzz_ne_deviennent_jamais_le_repos(json_manager, clock):
    """Séance du 09/12 (« visage toujours noir ») : `off` et `fuzz` (bugs joués, I0) portaient
    `"default": true` ; joués une fois, ils devenaient le visage de repos et tout STOP rendait un
    visage noir. Seule `default` est le repos ; un STOP après `off` ou `fuzz` y revient."""
    for nom in ("off", "fuzz"):
        face = make_face(json_manager, FakeStrip())
        face.update({FACE: nom})
        assert face.current_face == nom
        face.update({FACE: "stop"})
        assert face.default == "default" and face.current_face == "default", nom


# --- T198 : la bouche suit la voix, quelle que soit l'expression ----------------------------
# Zones du ruban : bouche 0-383, yeux 384-511. Images attendues GRAVÉES, lues dans les PNG.

def image_bouche(json_manager, nom):
    """La zone bouche telle que la peint l'image `nom`, sur un ruban vierge."""
    face = make_face(json_manager, FakeStrip())
    strip = FakeStrip()
    face.mouth_image_mapping.mapping(strip, face.visuals[nom + ".png"].rgb, 0)
    return snapshot(strip)[:384]


def bouche(strip):
    return snapshot(strip)[:384]


def yeux(strip):
    return snapshot(strip)[384:512]


def avancer(face, clock, ms, pas=50):
    for _ in range(ms // pas):
        clock["now"] += pas
        face.process()


def en_expression(json_manager, nom):
    strip = FakeStrip()
    face = make_face(json_manager, strip)
    face.update({FACE: nom})
    return face, strip


def test_bouche_parle_pendant_un_bug_et_les_yeux_ne_bougent_pas(json_manager, clock):
    face, strip = en_expression(json_manager, "404")
    yeux_bug = yeux(strip)
    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-404")

    face.parler(True, 15000)

    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-parle-petit")
    assert yeux(strip) == yeux_bug
    assert face.current_face == "404"
    avancer(face, clock, 100)      # 0,12 x 800 ms = 96 ms
    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-parle-grand")


def test_l_image_suivante_de_l_expression_n_ecrase_pas_la_parole(json_manager, clock):
    face, strip = en_expression(json_manager, "mise a jour")
    face.parler(True, 15000)

    avancer(face, clock, 5200)     # « mise a jour » passe à sa 3e image ; « parle » ne change pas

    assert face.mouth.last_value == "v2-bouche-maj-5.png"
    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-parle-moyen")


def test_changer_d_expression_pendant_la_parole_change_les_yeux_pas_la_bouche(json_manager, clock):
    face, strip = en_expression(json_manager, "404")
    face.parler(True, 15000)
    avancer(face, clock, 100)
    yeux_bug = yeux(strip)

    face.update({FACE: "colere"})

    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-parle-grand")
    assert yeux(strip) != yeux_bug


def test_une_expression_qui_parle_garde_sa_bouche_puis_la_parole_revient(json_manager, clock):
    face, strip = en_expression(json_manager, "404")
    face.parler(True, 15000)
    avancer(face, clock, 100)

    face.update({FACE: "speak red"})
    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-diable-parle-1")

    face.update({FACE: "colere"})
    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-parle-grand")


@pytest.mark.parametrize("fin", ["arret", "echeance"])
def test_arret_et_echeance_rendent_la_bouche_de_l_expression(json_manager, clock, fin):
    face, strip = en_expression(json_manager, "mise a jour")
    face.parler(True, 4000)
    avancer(face, clock, 4000)
    assert face.parole is not None          # à 4000 ms tout juste, elle parle encore
    assert bouche(strip) != image_bouche(json_manager, "v2-bouche-maj-4")
    if fin == "arret":
        face.parler(False)
    else:
        avancer(face, clock, 50)

    # « mise a jour » (8 s) : deuxième image de 3200 à 5200 ms. Ni la première, ni plus tard.
    assert face.parole is None
    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-maj-4")


def test_redire_qu_il_parle_prolonge_sans_repartir_du_debut(json_manager, clock):
    face, strip = en_expression(json_manager, "404")
    face.parler(True, 1000)
    avancer(face, clock, 250)      # 3e image : de 0,30 à 0,40 x 800 = 240 à 320 ms

    face.parler(True, 1000)

    assert bouche(strip) == image_bouche(json_manager, "v2-bouche-parle-ferme")
    avancer(face, clock, 1000)     # 1250 ms : au-delà de la première échéance
    assert face.parole is not None
    avancer(face, clock, 50)
    assert face.parole is None


def test_sans_expression_parle_rien_ne_casse_et_on_le_dit_une_fois(json_manager, clock, caplog):
    face, strip = en_expression(json_manager, "404")
    del face.sequences_name["parle"]
    face.signature_json = None
    face.relire_si_modifie = lambda msg: None
    avant = snapshot(strip)

    face.parler(True, 15000)
    face.parler(True, 15000)
    face.parler(False)

    assert snapshot(strip) == avant
    assert caplog.text.count("pas d'expression « parle »") == 1
