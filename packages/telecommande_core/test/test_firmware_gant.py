"""Le firmware du gant (L4d-1c c-4, spec L4 décision 57) : ce qui se vérifie sans Pico. Le script de pose
refuse un autre Pico que celui du gant et pose LA copie du protocole ; l'UID qu'il attend est celui de la
règle udev ; `boot.py` est celui des faders ; la trame part à 20 Hz, sans condition, masque brut."""
import ast
import re
import subprocess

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
        "encode_gant(seq, masque)"]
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
