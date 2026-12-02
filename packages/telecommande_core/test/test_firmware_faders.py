"""Le firmware des faders (L4d-1c c-2) : ce qui se vérifie sans Pico. Le script de pose refuse un autre
Pico que celui des faders et pose LA copie du protocole ; l'UID qu'il attend est celui de la règle udev."""
import ast
import re
import subprocess

from conftest import MONO

FADERS = MONO / "atelier" / "firmware" / "faders"
TRAMES = MONO / "packages" / "telecommande_core" / "telecommande_core" / "pilotes" / "trames.py"


def _poser(cible):
    return subprocess.run(["bash", str(FADERS / "poser.sh"), str(cible)], capture_output=True, text=True)


def test_poser_refuse_un_autre_pico(tmp_path):
    (tmp_path / "boot_out.txt").write_text("Board ID:raspberry_pi_pico\nUID:E462785763442E33\n")
    assert _poser(tmp_path).returncode == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["boot_out.txt"]


def test_poser_refuse_ce_qui_n_est_pas_circuitpy(tmp_path):
    assert _poser(tmp_path).returncode == 1


def test_poser_pose_les_trois_fichiers_et_retire_l_ancien(tmp_path):
    (tmp_path / "boot_out.txt").write_text("Board ID:waveshare_rp2040_zero\nUID:E66138935F269628\n")
    (tmp_path / "buildinLed.py").write_text("")
    assert _poser(tmp_path).returncode == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["boot.py", "boot_out.txt", "code.py", "trames.py"]
    assert (tmp_path / "trames.py").read_bytes() == TRAMES.read_bytes()


def test_l_uid_attendu_est_celui_de_la_regle_udev():
    regle = (MONO / "machines/telecommande/udev/99-didier-telecommande.rules").read_text(encoding="utf-8")
    (uid,) = re.findall(r'ATTRS\{serial\}=="(\w+)", SYMLINK\+="didier-manche"', regle)
    assert f"UID_FADERS={uid}" in (FADERS / "poser.sh").read_text(encoding="utf-8")


def _appels(fichier):
    """Les appels écrits dans un fichier du firmware (non importable sur l'hôte), lus dans son arbre."""
    arbre = ast.parse((FADERS / fichier).read_text(encoding="utf-8"))
    return [ast.unparse(n) for n in ast.walk(arbre) if isinstance(n, ast.Call)], arbre


def test_boot_un_seul_port_de_donnees_sans_console():
    appels, _ = _appels("boot.py")
    assert sorted(appels) == ["usb_cdc.enable(console=False, data=True)", "usb_hid.disable()", "usb_midi.disable()"]


def test_code_emet_a_50_hz_sans_condition_ni_centre():
    appels, arbre = _appels("code.py")
    (periode,) = [ast.literal_eval(n.value) for n in arbre.body if isinstance(n, ast.Assign)
                  and [getattr(c, "id", None) for c in n.targets] == ["PERIODE_NS"]]
    assert periode == 20_000_000
    trames = [a for a in appels if a.startswith("encode_frame(") and not a.endswith(".encode()")]
    assert trames == ["encode_frame(seq, brut(gauche.value), brut(65535 - droite.value), 0)"]
    noms = {n.id for n in ast.walk(arbre) if isinstance(n, ast.Name)} | {
        n.attr for n in ast.walk(arbre) if isinstance(n, ast.Attribute)}
    assert not noms & {"DigitalInOut", "apply_deadzone"}                 # ni inverseur, ni zone morte à bord
