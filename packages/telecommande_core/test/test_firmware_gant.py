"""Le firmware du gant (L4d-1c c-4, spec L4 décision 57) : ce qui se vérifie sans Pico. Le script de pose
refuse un autre Pico que celui du gant et pose LA copie du protocole ; l'UID qu'il attend est celui de la
règle udev ; `boot.py` est celui des faders ; la trame part à 20 Hz, sans condition, masque brut.

La seconde moitié JOUE `code.py` sur l'hôte (relecture adverse de c-4, `sim_fw.py` du relecteur) : modules
CircuitPython factices fournis par un `__import__` propre à l'exécution, horloge simulée (10 ms de boucle
plus 0,3 ms de travail), clavier qui rend des évènements datés. Mutants joués, tous rouges :
  - émission seulement si le masque change      -> test_au_repos_vingt_trames_par_seconde
  - relâchement jamais retiré                   -> test_appui_tenu_puis_relache
  - émission sans lecteur                       -> test_sans_lecteur_rien_n_est_ecrit
  - write_timeout retiré                        -> test_ecriture_sans_attente
  - bit décalé d'une touche                     -> test_bit_n_pour_la_touche_n
  - except réduit à une seule exception         -> test_toute_exception_tait_le_gant_vibreur_coupe
  - tape oubliée entre deux trames (décision 76) -> test_aucune_tape_perdue_quelle_que_soit_sa_duree
"""
import ast
import builtins
import importlib.util
import re
import subprocess
import types

import pytest

from conftest import MONO

GANT = MONO / "atelier" / "firmware" / "gant"
FADERS = MONO / "atelier" / "firmware" / "faders"
TRAMES = MONO / "packages" / "telecommande_core" / "telecommande_core" / "pilotes" / "trames.py"


def _poser(cible):
    return subprocess.run(["bash", str(GANT / "poser.sh"), str(cible)], capture_output=True, text=True)


def test_poser_refuse_un_autre_pico(tmp_path):
    (tmp_path / "boot_out.txt").write_text("Board ID:waveshare_rp2040_zero\nUID:E66138935F269628\n")
    assert _poser(tmp_path).returncode == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["boot_out.txt"]


def test_poser_refuse_ce_qui_n_est_pas_circuitpy(tmp_path):
    assert _poser(tmp_path).returncode == 1


def test_poser_pose_les_quatre_fichiers_et_retire_l_ancien(tmp_path):
    (tmp_path / "boot_out.txt").write_text("Board ID:raspberry_pi_pico\nUID:E462785763442E33\n")
    for ancien in ("buildinLed.py", "glove_keys.py", "bno055.py", "vibrator.py"):
        (tmp_path / ancien).write_text("")
    assert _poser(tmp_path).returncode == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["boot.py", "boot_out.txt", "code.py", "trames.py",
                                                          "vibrator.py"]
    assert (tmp_path / "trames.py").read_bytes() == TRAMES.read_bytes()
    assert (tmp_path / "vibrator.py").read_bytes() == (GANT / "ancien" / "vibrator.py").read_bytes()


def test_l_uid_attendu_est_celui_de_la_regle_udev():
    regle = (MONO / "machines/telecommande/udev/99-didier-telecommande.rules").read_text(encoding="utf-8")
    (uid,) = re.findall(r'ATTRS\{serial\}=="(\w+)", SYMLINK\+="didier-gant"', regle)
    assert f"UID_GANT={uid}" in (GANT / "poser.sh").read_text(encoding="utf-8")


def _appels(dossier, fichier):
    """Les appels écrits dans un fichier du firmware (non importable sur l'hôte), lus dans son arbre."""
    arbre = ast.parse((dossier / fichier).read_text(encoding="utf-8"))
    return [ast.unparse(n) for n in ast.walk(arbre) if isinstance(n, ast.Call)], arbre


def test_boot_le_meme_que_celui_des_faders_un_seul_port_de_donnees():
    """T26 : « même `boot.py` » (décision 57) — mêmes appels, un port de données, sans console."""
    appels, _ = _appels(GANT, "boot.py")
    assert sorted(appels) == ["usb_cdc.enable(console=False, data=True)", "usb_hid.disable()", "usb_midi.disable()"]
    assert sorted(appels) == sorted(_appels(FADERS, "boot.py")[0])


def test_code_emet_a_20_hz_le_masque_brut_du_clavier_de_l_ancien():
    appels, arbre = _appels(GANT, "code.py")
    (periode,) = [ast.literal_eval(n.value) for n in arbre.body if isinstance(n, ast.Assign)
                  and [getattr(c, "id", None) for c in n.targets] == ["PERIODE_NS"]]
    assert periode == 50_000_000
    assert [a for a in appels if a.startswith("encode_gant(") and not a.endswith(".encode()")] == [
        "encode_gant(seq, tenues | enfoncees)"]                          # décision 76
    # Le clavier de l'ancien firmware (ancien/code.py:10-11 : GloveKeys(colonnes, lignes)), lu dans l'arbre.
    (matrice,) = [n for n in ast.walk(arbre) if isinstance(n, ast.Call) and ast.unparse(n.func) == "keypad.KeyMatrix"]
    broches = {k.arg: ast.unparse(k.value) for k in matrice.keywords}
    assert broches == {"row_pins": "(board.GP6, board.GP7, board.GP8, board.GP9)",
                       "column_pins": "(board.GP10, board.GP11, board.GP12)"}
    appels_ancien, arbre_ancien = _appels(GANT / "ancien", "code.py")
    (clavier,) = [n for n in ast.walk(arbre_ancien) if isinstance(n, ast.Call) and ast.unparse(n.func) == "GloveKeys"]
    assert [ast.unparse(a) for a in clavier.args] == [broches["column_pins"], broches["row_pins"]]
    assert "Vibrator(board.GP14)" in appels and "Vibrator(board.GP14)" in appels_ancien
    # Aucune action à bord : la table touche -> action vit dans telecommande.yaml.
    texte = (GANT / "code.py").read_text(encoding="utf-8")
    assert not re.search(r'"(suivant|stop|stop_impro|c_est_moi|regard_libre)"', texte)


# ---------------------------------------------------------------- code.py JOUÉ sur l'hôte
class _Fin(BaseException):
    """Fin de la simulation : levée par le faux `sleep`, hors de portée du `except Exception` du firmware."""


def _jouer(evenements=(), duree_ms=600, connecte=True, panne=None):
    """Joue code.py : `evenements` = [(t_ms, touche, enfoncée)] ; `panne` = exception levée par la 3e
    écriture. Rend (trames écrites, nombre de vibrations, port factice, vibreur factice)."""
    t = {"ns": 1_000_000_000}
    fin_ns = t["ns"] + duree_ms * 1_000_000
    ecrit, clics, led_journal = [], [], []

    def sleep(s):
        t["ns"] += int(s * 1e9) + 300_000
        if t["ns"] > fin_ns:
            raise _Fin()

    file = sorted(evenements)

    class Evenements:
        def get(self):
            if file and t["ns"] >= 1_000_000_000 + file[0][0] * 1_000_000:
                _, touche, enfoncee = file.pop(0)
                return types.SimpleNamespace(key_number=touche, pressed=enfoncee, released=not enfoncee)
            return None

    class Port:
        connected, write_timeout = connecte, None

        def write(self, octets):
            if panne is not None and len(ecrit) == 2:
                raise panne("panne factice")
            ecrit.append(octets.decode())

    class Vibreur:
        def __init__(self, broche):
            self.vibrator = types.SimpleNamespace(duty_cycle=65535)

        def click(self):
            clics.append(t["ns"])

        def process(self):
            pass

    class Led:
        def __init__(self, broche):
            self.broche, self.direction, self._valeur = broche, None, False

        @property
        def value(self):
            return self._valeur

        @value.setter
        def value(self, v):
            self._valeur = v
            led_journal.append((t["ns"], v))

    port, vibreurs, leds = Port(), [], []
    spec = importlib.util.spec_from_file_location("trames_pico", TRAMES)
    trames = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trames)
    faux = {
        "time": types.SimpleNamespace(monotonic_ns=lambda: t["ns"], sleep=sleep),
        "board": types.SimpleNamespace(LED="LED", **{f"GP{n}": f"GP{n}" for n in range(29)}),
        "digitalio": types.SimpleNamespace(Direction=types.SimpleNamespace(OUTPUT="sortie"),
                                           DigitalInOut=lambda broche: leds.append(Led(broche)) or leds[-1]),
        "keypad": types.SimpleNamespace(KeyMatrix=lambda **broches: types.SimpleNamespace(events=Evenements())),
        "supervisor": types.SimpleNamespace(runtime=types.SimpleNamespace(autoreload=True)),
        "usb_cdc": types.SimpleNamespace(data=port),
        "trames": trames,
        "vibrator": types.SimpleNamespace(Vibrator=lambda broche: vibreurs.append(Vibreur(broche)) or vibreurs[-1]),
    }

    def importer(nom, *args, **kwargs):
        return faux[nom] if nom in faux else builtins.__import__(nom, *args, **kwargs)

    code = compile((GANT / "code.py").read_text(encoding="utf-8"), "code.py", "exec")
    try:
        exec(code, {"__name__": "__main__", "__builtins__": {**vars(builtins), "__import__": importer}})
    except _Fin:
        pass
    _jouer.led = leds[0] if leds else None
    _jouer.led_journal = led_journal
    return ecrit, len(clics), port, vibreurs[0]


def _masques(trames):
    return [trame.split(";")[2] for trame in trames]


def test_au_repos_vingt_trames_par_seconde():
    """20 Hz sans condition : une seconde au repos, vingt trames `000` (seq qui avance de 1)."""
    trames, _, _, _ = _jouer(duree_ms=1000)
    assert len(trames) == 20 and set(_masques(trames)) == {"000"}
    assert [trame.split(";")[1] for trame in trames[:3]] == ["0", "1", "2"]
    assert trames[0] == "G;0;000;3a\n"


def test_appui_tenu_puis_relache():
    """Touche 2 tenue de 100 à 400 ms : `004` pendant l'appui, `000` après ; une vibration."""
    trames, clics, _, _ = _jouer([(100, 2, True), (400, 2, False)], duree_ms=800)
    masques = _masques(trames)
    assert masques[:2] == ["000", "000"] and masques[-4:] == ["000"] * 4
    assert masques.count("004") == 6 and set(masques) == {"000", "004"} and clics == 1


def test_bit_n_pour_la_touche_n():
    for touche, masque in ((0, "001"), (2, "004"), (5, "020"), (11, "800")):
        trames, _, _, _ = _jouer([(100, touche, True)], duree_ms=300)
        assert _masques(trames)[-1] == masque


def test_sans_lecteur_rien_n_est_ecrit():
    trames, clics, _, _ = _jouer([(100, 2, True)], connecte=False)
    assert trames == [] and clics == 1                     # le vibreur répond, sans hôte


def test_ecriture_sans_attente():
    _, _, port, _ = _jouer(duree_ms=100)
    assert port.write_timeout == 0


@pytest.mark.parametrize("panne", [OSError, RuntimeError, ValueError])
def test_toute_exception_tait_le_gant_vibreur_coupe(panne):
    """La 3e écriture lève : plus rien n'est écrit, le vibreur est coupé, le firmware dort pour de bon
    (aucune exception ne sort de code.py)."""
    trames, _, _, vibreur = _jouer([(60, 2, True)], duree_ms=1000, panne=panne)
    assert len(trames) == 2 and vibreur.vibrator.duty_cycle == 0
    assert _jouer.led.value is False                       # la LED éteinte aussi


@pytest.mark.parametrize("duree_ms", [20, 40, 60])
def test_aucune_tape_perdue_quelle_que_soit_sa_duree(duree_ms):
    """Décision 76 : une tape de STOP (touche 2) de 20, 40 ou 60 ms, à cent phases différentes de la
    trame : chaque tape vibre une fois ET part dans au moins une trame (avant : 63 perdues sur 100 à 20 ms)."""
    perdues = 0
    for debut in range(100, 200):
        trames, clics, _, _ = _jouer([(debut, 2, True), (debut + duree_ms, 2, False)], duree_ms=400)
        assert clics == 1
        perdues += "004" not in _masques(trames)
    assert perdues == 0


def test_un_appui_flashe_la_led_100_ms():
    """Demande de David (04/12) : chaque appui allume la LED de la carte, éteinte 100 ms plus tard (à 10 ms
    près, la boucle), même touche tenue ; sans lecteur aussi (local, comme le vibreur)."""
    for connecte in (True, False):
        _jouer([(100, 2, True), (400, 2, False), (500, 5, True)], duree_ms=800, connecte=connecte)
        assert _jouer.led.broche == "LED" and _jouer.led.direction == "sortie"
        allumages = [ns for ns, v in _jouer.led_journal if v]
        extinctions = [ns for ns, v in _jouer.led_journal if not v]
        assert len(allumages) == 2 and len(extinctions) == 2
        for on, off in zip(allumages, extinctions):
            assert 100_000_000 <= off - on <= 112_000_000
        assert _jouer.led.value is False
